"""CLI for authoring and checking reconstruction manifests."""
import argparse
import json
from fractions import Fraction
from pathlib import Path

CONFIDENCE = {"observed", "documented", "inferred", "hypothetical", "unknown"}
KINDS = {"photo", "video", "manual", "drawing", "measurement", "cad", "other"}
CATEGORIES = ("evidence", "components", "dimensions")


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def positive_number(value):
    return type(value) in (int, float) and 0 < value < float("inf")


def enum(value, allowed):
    return isinstance(value, str) and value in allowed


def structure_errors(data):
    """Mirror the JSON Schema for JSON values; no reference lookups here."""
    if not isinstance(data, dict):
        return ["manifest must be an object"]
    errors = []

    def require_text(obj, field, loc):
        if not nonblank(obj.get(field)):
            errors.append(f"{loc}.{field}: nonblank string required")

    def require_positive(obj, field, loc):
        if not positive_number(obj.get(field)):
            errors.append(f"{loc}.{field}: positive finite number required")

    if data.get("schema_version") != "1.0":
        errors.append("schema_version must be 1.0")
    require_text(data, "name", "manifest")
    scale = data.get("scale")
    if not enum(scale, ("relative", "calibrated")):
        errors.append("scale must be relative or calibrated")
    for category in CATEGORIES:
        entries = data.get(category)
        if not isinstance(entries, list):
            errors.append(f"{category} must be an array")
            continue
        for i, item in enumerate(entries):
            loc = f"{category}[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{loc} must be an object")
                continue
            require_text(item, "id", loc)
            if category == "evidence":
                if not enum(item.get("kind"), KINDS):
                    errors.append(f"{loc}.kind: invalid evidence kind")
                require_text(item, "source", loc)
                continue
            require_text(item, "name", loc)
            confidence = item.get("confidence")
            if not enum(confidence, CONFIDENCE):
                errors.append(f"{loc}.confidence: invalid confidence")
            ids = item.get("evidence_ids")
            if not isinstance(ids, list) or any(not nonblank(x) for x in ids):
                errors.append(f"{loc}.evidence_ids: array of nonblank strings required")
            elif confidence in ("observed", "documented") and not ids:
                errors.append(f"{loc}: observed/documented item requires evidence")
            if category == "components":
                if item.get("parent_id") is not None and not nonblank(item["parent_id"]):
                    errors.append(f"{loc}.parent_id: nonblank string or null required")
                continue
            val, unit = item.get("value"), item.get("unit")
            if "value" not in item or (val is not None and not positive_number(val)):
                errors.append(f"{loc}.value: required; positive finite number or null")
            if "unit" not in item or (unit is not None and not enum(unit, ("mm", "relative"))):
                errors.append(f"{loc}.unit: required; mm, relative or null")
            if confidence == "unknown" and val is not None:
                errors.append(f"{loc}: unknown dimension requires null")
            if val is not None and not enum(unit, ("mm", "relative")):
                errors.append(f"{loc}: numeric value requires mm or relative unit")
            if scale == "relative" and unit == "mm" and val is not None:
                errors.append(f"{loc}: relative project cannot assert mm dimensions")
    if scale == "relative" and "calibration" in data:
        errors.append("relative project cannot declare calibration")
    if scale == "calibrated":
        cal = data.get("calibration")
        if not isinstance(cal, dict):
            errors.append("calibrated scale requires a calibration object")
        else:
            for field in ("scope", "dimension_id", "measurement_evidence_id", "method"):
                require_text(cal, field, "calibration")
            require_positive(cal, "uncertainty_mm", "calibration")
            verification = cal.get("verification")
            if not isinstance(verification, dict):
                errors.append("calibration.verification: object required")
            else:
                for field in ("evidence_id", "method", "reviewer"):
                    require_text(verification, field, "calibration.verification")
                for field in ("value_mm", "uncertainty_mm", "max_deviation_mm"):
                    require_positive(verification, field, "calibration.verification")
    return errors


def validate(data):
    errors = structure_errors(data)
    if errors:
        return errors  # Semantic rules only operate on well-typed data.
    refs = {}
    for category in CATEGORIES:
        for item in data[category]:
            key = item["id"]
            if key in refs:
                errors.append(f"{key}: duplicate id")
            else:
                refs[key] = (category, item)
    if errors:
        return errors

    def is_ref(key, category):
        return key in refs and refs[key][0] == category

    parents = {}
    for key, (category, item) in refs.items():
        if category == "evidence":
            continue
        if any(not is_ref(i, "evidence") for i in item["evidence_ids"]):
            errors.append(f"{key}: invalid evidence reference")
        if category == "components" and item.get("parent_id") is not None:
            parent = item["parent_id"]
            if not is_ref(parent, "components"):
                errors.append(f"{key}: invalid parent")
            else:
                parents[key] = parent

    # Each component is traversed at most once, including long assemblies.
    done = set()
    for key in parents:
        path = set()
        node = key
        while node in parents and node not in done:
            if node in path:
                errors.append(f"{node}: assembly cycle")
                break
            path.add(node)
            node = parents[node]
        done.update(path)

    if data["scale"] == "calibrated":
        cal = data["calibration"]
        check = cal["verification"]
        dim_id = cal["dimension_id"]
        primary = cal["measurement_evidence_id"]
        control = check["evidence_id"]
        for label, key in (("measurement", primary), ("verification", control)):
            if not is_ref(key, "evidence") or refs[key][1]["kind"] != "measurement":
                errors.append(f"calibration.{label}: measurement evidence reference required")
        if primary == control:
            errors.append("calibration: independent verification requires distinct evidence ids")
        elif is_ref(primary, "evidence") and is_ref(control, "evidence"):
            if refs[primary][1]["source"].strip() == refs[control][1]["source"].strip():
                errors.append("calibration: verification must declare a distinct source")
        if not is_ref(dim_id, "dimensions"):
            errors.append("calibration.dimension_id: dimension reference required")
        else:
            dim = refs[dim_id][1]
            if dim["unit"] != "mm" or dim["value"] is None or dim["confidence"] not in ("observed", "documented"):
                errors.append("calibration: anchor must be a measured/documented numeric mm dimension")
            else:
                deviation = abs(Fraction(str(dim["value"])) - Fraction(str(check["value_mm"])))
                if deviation > Fraction(str(check["max_deviation_mm"])):
                    errors.append("calibration: verification exceeds declared maximum deviation")
            if primary not in dim["evidence_ids"] or control not in dim["evidence_ids"]:
                errors.append("calibration: anchor dimension must reference both measurements")
    return errors


def reject_constant(value):
    raise ValueError(f"non-finite JSON number: {value}")


def finite_float(value):
    result = float(value)
    if not -float("inf") < result < float("inf"):
        raise ValueError("non-finite JSON number")
    return result


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="rea3d")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("directory", type=Path)
    init.add_argument("--name", required=True)
    for cmd in ("validate", "report"):
        sub.add_parser(cmd).add_argument("manifest", type=Path)
    vision = sub.add_parser("vision", help="inspect photos locally (optional vision extra)")
    vision_sub = vision.add_subparsers(dest="vision_command", required=True)
    from rea3d.adaptive import GOALS
    adaptive = vision_sub.add_parser("adapt", help="plan from Portuguese text and/or photos")
    adaptive.add_argument("input", type=Path, nargs="?")
    adaptive.add_argument("--output", required=True, type=Path)
    context = adaptive.add_mutually_exclusive_group()
    context.add_argument("--request", default="")
    context.add_argument("--request-file", type=Path, help="private UTF-8 text")
    adaptive.add_argument("--goal", choices=["auto", *GOALS], default="auto")
    adaptive.add_argument("--no-recapture", action="store_true")
    adaptive.add_argument("--semantic", action="store_true", help="run optional local object detector")
    adaptive.add_argument("--hands", action="store_true", help="detect possible hand regions with MediaPipe")
    adaptive.add_argument("--target", help="category in Portuguese or label for a reference crop")
    adaptive.add_argument("--reference", type=Path, help="isolated textured planar crop for SIFT")
    segment_cmd = vision_sub.add_parser("segment", help="refine reviewed boxes into pixel masks offline")
    segment_cmd.add_argument("input", type=Path)
    segment_cmd.add_argument("--regions", type=Path, required=True, help="reviewed boxes from adapt")
    segment_cmd.add_argument("--output", type=Path, required=True)
    scan_cmd = vision_sub.add_parser("scan")
    scan_cmd.add_argument("input", type=Path)
    scan_cmd.add_argument("--output", required=True, type=Path)
    scan_cmd.add_argument("--mask", choices=("none", "border", "alpha"), default="none")
    scan_cmd.add_argument("--threshold", type=int, default=35)
    scan_cmd.add_argument("--max-side", type=int, default=1024)
    match = vision_sub.add_parser("match", help="compare image pairs using OpenCV")
    match.add_argument("input", type=Path)
    match.add_argument("--output", required=True, type=Path)
    match.add_argument("--detector", choices=("sift", "orb", "detail"), default="sift",
                       help="use detail for weak contrast and 2D contours in marked regions")
    match.add_argument("--max-side", type=int, default=1024)
    match.add_argument("--regions", type=Path, help="private regions JSON from vision adapt")
    match.add_argument("--window", type=int, help="compare only the next N unique images")
    verify = vision_sub.add_parser("verify", help="check repeated matches and three-view tracks")
    verify.add_argument("input", type=Path)
    verify.add_argument("--regions", type=Path, required=True)
    verify.add_argument("--output", type=Path, required=True)
    verify.add_argument("--sizes", type=int, nargs="+", default=None,
                        help="two or three increasing pixel limits (default adapts to smallest view)")
    verify.add_argument("--labels", type=Path, help="optional independent overlap labels")
    verify.add_argument("--window", type=int)
    review = vision_sub.add_parser("review", help="create a private offline HTML with photo previews")
    review.add_argument("input", type=Path, help="original image directory")
    review.add_argument("--report", type=Path, required=True)
    review.add_argument("--compare", type=Path, help="second detector report")
    review.add_argument("--output", type=Path, required=True)
    evaluation = vision_sub.add_parser("evaluate", help="compare full-frame and marked-region matches")
    evaluation.add_argument("input", type=Path, help="original image directory")
    evaluation.add_argument("--output", type=Path, required=True)
    evaluation.add_argument("--regions", type=Path, required=True, help="reviewed target boxes from adapt")
    evaluation.add_argument("--labels", type=Path, help="optional independent pair annotations")
    evaluation.add_argument("--truth-masks", type=Path, help="optional independent 0/255 PNGs for IoU")
    evaluation.add_argument("--detector", choices=("both", "sift", "orb", "detail", "all"),
                            default="both", help="both = SIFT + ORB, all includes detail")
    evaluation.add_argument("--max-side", type=int, default=1024)
    evaluation.add_argument("--window", type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == "vision":
            if args.vision_command in ("review", "segment") or (args.vision_command == "adapt" and args.input):
                print("Atenção! O HTML inclui prévias e nomes de fotos. Use uma pasta privada.")
            if getattr(args, "input", None):
                print("Preserve originais e EXIF em local privado. Compartilhe só cópias revisadas.")
            try:
                if args.vision_command == "adapt":
                    from rea3d.adaptive import adapt
                    if args.request_file:
                        args.request = args.request_file.read_text(encoding="utf8")
                    report = adapt(args.input, args.output, args.request, args.goal, args.no_recapture,
                                   semantic=args.semantic, target=args.target, reference=args.reference, hands=args.hands)
                    plan = report["plan"]
                    print(f"Fotos únicas: {plan['unique_photos']} | Objetivos: {', '.join(plan['goals'])}")
                    for action in plan["actions"]:
                        print(action)
                    if "recognition" in plan:
                        result = plan["recognition"]
                        print(f"Fotos com sugestões: {result['photos_with_suggestions']} | "
                              f"Com alvo sugerido: {result['photos_with_target']}")
                    if plan["question"]:
                        print(plan["question"])
                    print(args.output / "adapt-report.json")
                    if plan["unique_photos"]:
                        routes = plan["routes"]
                        print(f"Máscaras candidatas: {routes['candidate']} | "
                              f"Revisar: {routes['review']} | Marcar: {routes['mark']}")
                        print("Editor privado com prévias:", args.output / "regions.html")
                    return int(report["incomplete"])
                if args.vision_command == "segment":
                    from rea3d.segmentation import segment
                    report = segment(args.input, args.output, args.regions)
                    print(f"Propostas: {report['candidates']} | Fotos únicas: {report['unique']}")
                    print("Revise todas as fotos em", args.output / "pixels.html")
                    return 0
                if args.vision_command == "verify":
                    from rea3d.verification import verify
                    report = verify(args.input, args.output, args.regions, sizes=args.sizes,
                                    window=args.window, labels=args.labels)
                    print("Pares fora da janela ou em grupos diferentes:",
                          report["runs"][0]["coverage"]["not_evaluated"])
                    for check in report["comparisons"]:
                        print(*check["sizes"], "px | Pares repetidos:", check["counts"].get("repeated", 0),
                              "| Trios consistentes:", sum(c["status"] == "consistent" for c in check["cycles"]))
                    if report["incomplete"]:
                        print("Verificação incompleta. Confira a cobertura, as regiões e os tamanhos efetivos.")
                    print(args.output / "verification.html")
                    return int(report["incomplete"])
                if args.vision_command == "evaluate":
                    from rea3d.evaluation import evaluate
                    report = evaluate(args.input, args.output, args.regions, labels=args.labels,
                                      truth_masks=args.truth_masks, detector=args.detector,
                                      max_side=args.max_side, window=args.window)
                    for method, result in report["detectors"].items():
                        print(f"{method.upper()} | Pares avaliados nos dois modos: {result['evaluated_in_both']}")
                        for mode, row in result["modes"].items():
                            scores = row["overlap_scores"]
                            title = "Quadro inteiro" if mode == "full" else "Região marcada"
                            print(f"  {title} | Candidatos: {row['candidates']} | "
                                  f"Todos os pontos fora: {row['all_outside']} | "
                                  f"Pares rotulados avaliados: {scores['labelled']}")
                            if scores["labelled"]:
                                values = ["—" if scores[k] is None else f"{scores[k]:.3f}"
                                          for k in ("precision", "recall", "f1")]
                                print("  Precisão / recall / F1 de sobreposição:", " / ".join(values))
                        if result["error_pairs"] or result["labels_without_comparison"]:
                            print(f"  Pares com erro: {result['error_pairs']} | "
                                  f"Rótulos sem comparação: {result['labels_without_comparison']}")
                    if "segmentation" in report:
                        seg = report["segmentation"]
                        score = "—" if seg["mean_iou"] is None else f"{seg['mean_iou']:.3f}"
                        print(f"IoU média: {score} | Máscaras avaliadas: {seg['evaluated']} | "
                              f"Sem proposta: {seg['missing']}")
                    print(args.output / "evaluation-report.json")
                    return int(report["incomplete"])
                if args.vision_command == "review":
                    from rea3d.review import build_review
                    build_review(args.input, args.report, args.output, args.compare)
                    print(f"Private HTML with embedded photos: {args.output}")
                    return 0
                if args.vision_command == "match":
                    from rea3d.matching import match_directory
                    report = match_directory(args.input, args.output, args.detector,
                                             args.max_side, args.window, args.regions)
                    if args.detector == "detail":
                        rows = [r["detail"] for r in report["images"] if "detail" in r]
                        print("Vistas com menos de 12 pontos após filtragem:",
                              sum(r["status"] != "extracted" for r in rows), "de", len(rows))
                        layouts = [p["layout"]["status"] for p in report["pairs"] if "layout" in p]
                        if layouts:
                            print("Disposição de contornos em 2D · pares analisados:", len(layouts),
                                  "| semelhantes:", layouts.count("similar"),
                                  "| ambíguos:", layouts.count("ambiguous"))
                        shapes = [p["silhouette"] for p in report["pairs"] if p.get("silhouette")]
                        if shapes:
                            print("Pares com comparação auxiliar de silhuetas:", len(shapes))
                    if args.regions:
                        print("Fotos sem região utilizável:", report["unlocalized"])
                        if not report["graph"]["edges"]:
                            print("Sem ligações candidatas. Confira grupos, marcações e detalhes comuns. "
                                  "Preserve vistas isoladas para análise visual.")
                    print(f"Pairs: {len(report['pairs'])} | links: {len(report['graph']['edges'])}")
                    counts = report["coverage"]
                    print(f"Avaliados: {counts['evaluated']} | Não avaliados: {counts['not_evaluated']} "
                          f"| Erros: {counts['errors']}")
                    print(args.output / "match-report.json")
                    return int(report["incomplete"])
                from rea3d.vision import scan
            except ImportError:
                print('ERROR: install vision dependencies: python -m pip install -e ".[vision]"')
                return 1
            report = scan(args.input, args.output, args.mask, args.threshold, args.max_side)
            summary = report["summary"]
            print(f"Photos: {summary['total']} | ok: {summary['ok']} | errors: {summary['errors']} | candidate masks: {summary['candidate_masks']}")
            print(args.output / "vision-report.json")
            return int(summary["errors"] > 0)
        if args.command == "init":
            args.directory.mkdir(parents=True, exist_ok=True)
            path = args.directory / "project.json"
            data = {"schema_version": "1.0", "name": args.name, "scale": "relative", "evidence": [], "components": [], "dimensions": []}
            if validate(data):
                raise ValueError("invalid project name")
            with path.open("x", encoding="utf-8") as out:
                json.dump(data, out, indent=2, ensure_ascii=False)
                out.write("\n")
            print(path)
            return 0
        data = json.loads(args.manifest.read_text(encoding="utf-8"),
                          parse_constant=reject_constant, parse_float=finite_float,
                          object_pairs_hook=unique_object)
        errors = validate(data)
        if errors:
            for error in errors:
                print(f"ERROR: {error}")
            return 1
        if args.command == "validate":
            print("Manifest valid (structural and semantic checks; no physical verification).")
        else:
            print(f"{data['name']} | scale: {data['scale']}")
            if data["scale"] == "calibrated":
                print(f"Declared calibration scope: {data['calibration']['scope']}")
            for category in CATEGORIES:
                print(f"{category}: {len(data[category])}")
                if category != "evidence":
                    for confidence in sorted(CONFIDENCE):
                        print(f"  {confidence}: {sum(x['confidence'] == confidence for x in data[category])}")
            print("This report does not establish geometric or manufacturing accuracy.")
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
