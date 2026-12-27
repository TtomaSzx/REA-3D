"""Rule-based Portuguese intake and optional, local target selection."""
import base64
from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata

from .outputs import check_batch, check_previews, private_dir, write_private
from . import __version__

GOALS = {
    "visual": (r"visual\w*|3d|render\w*|aparencia|model\w*", "Descreva as faces visíveis e marque as ocultas como desconhecidas."),
    "assembly": (r"mont\w*|desmont\w*|encaix\w*|articul\w*|movimento|gira\w*", "Separe peças e poses. Verifique cada interface em vistas complementares."),
    "modification": (r"adicion\w*|adaptar|retrofit|modific\w*|incluir|acrescent\w*", "Mantenha a alteração proposta em uma variante separada da peça original."),
    "dimensions": (r"medir|medidas?|dimens\w*|tamanho|escala real|largura|altura", "Vincule cada cota à fonte, ao plano e à incerteza."),
    "fabrication": (r"fabric\w*|imprim\w*|impressao|usin\w*|prototipo", "Exija cotas críticas, tolerâncias e controle independente antes de fabricar."),
}


def intake(request, goal, no_recapture, count):
    # Hints only. Never turn text into an observed dimension or object label.
    text = unicodedata.normalize("NFKD", request.casefold()).encode("ascii", "ignore").decode()
    positive = re.sub(r"\b(?:nao(?:\s+(?:quero|preciso|desejo|gostaria))?|sem|nem)\b.*?(?=\b(?:mas|porem|quero|preciso|desejo|gostaria)\b|[,.;!?\n]|$)", " ", text)
    hints = [k for k, (pattern, _) in GOALS.items() if re.search(rf"\b(?:{pattern})\b", positive)]
    goals = [goal] if goal != "auto" else hints or ["visual"]
    limited = no_recapture or bool(re.search(
        r"\b(?:sem (?:novas|mais) fotos|(?:so|apenas) (?:estas|essas|as) (?:imagens|fotos)|"
        r"nao (?:posso|consigo|da|sera possivel|tenho como|vou conseguir).{0,48}(?:fotograf|fotos|recaptur))", text))
    measurements = re.findall(r"\b\d+(?:[.,]\d+)?\s*(?:mm|cm|m|pol)\b", text)
    clutter = bool(re.search(r"\b(?:mao|maos|dedos?|estamp\w*|apoiad[oa]s?|segurando|segurad[oa]s?|oclus\w*|cobrindo|fundo confuso)\b", positive))
    actions = [GOALS[g][1] for g in goals]
    if measurements:
        actions.append("Confira unidade e origem de cada valor mencionado. O texto pode conter exemplos ou negações.")
    if clutter:
        actions.append("Delimite o alvo e exclua interferências. Não complete a área coberta por simetria sem identificá-la como hipótese.")
    if not count:
        actions.append("Organize os relatos e separe componentes existentes de modificações propostas. Não há análise visual.")
    elif count == 1:
        actions.append("Use a vista isolada como referência 2D. Não há triangulação.")
    else:
        actions.append("Revise os pontos sobre o alvo antes de associar vistas.")
    if limited:
        actions.append("Use apenas o acervo disponível. Registre lacunas sem exigir recaptura.")
    question = None
    if goal == "auto" and not hints:
        question = "Qual peça e qual resultado você quer priorizar?"
    elif ("dimensions" in goals or "fabrication" in goals) and not measurements:
        question = "Há alguma medida verificável já disponível para a região de interesse?"
    elif count == 1 and not limited and "assembly" in goals:
        question = "Existe outra vista da interface de encaixe?"
    return {"mode": ("mixed" if request.strip() else "photos") if count else "text",
            "unique_photos": count, "goals": goals, "goal_hints": hints,
            "goal_source": "explicit" if goal != "auto" else "keywords" if hints else "default",
            "measurement_mentions": measurements, "scale_verified": False,
            "possible_obstruction_reported": clutter, "existing_only": limited,
            "actions": actions, "question": question}


def photo_policy(details):
    q = details["quality"]
    flags = []
    if q["mean_luminance_0_255"] < 80:
        flags.append("dark")
    if q["luminance_stddev"] < 32:
        flags.append("low_contrast")
    if q["dark_pixel_fraction_le_5"] > .05 or q["bright_pixel_fraction_ge_250"] > .05:
        flags.append("extreme_pixels")
    if (q["laplacian_variance"] or 0) < 20:
        flags.append("weak_detail")
    if details["mask"]["status"] != "candidate":
        flags.append("needs_target")
    enhance = bool({"dark", "low_contrast"}.intersection(flags)) and "weak_detail" not in flags
    return flags, enhance


def _obstruction_notes(request, names):
    """Optional [relative/path] notes. Unscoped warnings require individual review."""
    mentioned, general = set(), []
    for line in request.splitlines():
        match = re.fullmatch(r"\s*\[([^]]+)\]\s*(.*)", line)
        if match and match[1] in names:
            if intake(match[2], "auto", False, 1)["possible_obstruction_reported"]:
                mentioned.add(match[1])
        else:
            general.append(line)
    return (set(names) if intake("\n".join(general), "auto", False, 1)["possible_obstruction_reported"]
            else mentioned)


def _pack(candidate):
    import numpy as np
    if candidate is None:
        return None
    h, w = candidate.shape
    return {"width": w, "height": h, "bits": base64.b64encode(np.packbits(candidate)).decode()}


def unpack(data, size):
    """Reuse the actual proposal shown for review, including across OpenCV versions."""
    import cv2
    import numpy as np
    if data is None:
        return None
    if (not isinstance(data, dict) or set(data) != {"width", "height", "bits"}
            or not all(type(data[k]) is int and 1 <= data[k] <= 1024 for k in ("width", "height"))
            or not isinstance(data["bits"], str) or len(data["bits"]) > 175000):
        raise ValueError("invalid mask")
    h, w = data["height"], data["width"]
    packed = base64.b64decode(data["bits"], validate=True)
    if len(packed) != (h*w + 7)//8:
        raise ValueError("incorrect mask length")
    raw = np.unpackbits(np.frombuffer(packed, dtype=np.uint8), count=h*w).reshape(h, w)
    return cv2.resize(raw, tuple(size), interpolation=cv2.INTER_NEAREST).astype(bool)


def _overlay(candidate, size):
    from PIL import Image
    if candidate is None:
        return None
    alpha = Image.fromarray(candidate.astype("uint8") * 96).resize(size, Image.Resampling.NEAREST)
    overlay = Image.new("RGBA", size, (64, 203, 255, 0))
    overlay.putalpha(alpha)
    buf = BytesIO()
    overlay.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def adapt(source, output, request="", goal="auto", no_recapture=False, *,
          semantic=False, target=None, reference=None, hands=False):
    output = Path(output)
    if source is None and not request.strip():
        raise ValueError("provide photos or --request")
    paths, root = [], None
    if source is not None:
        from .vision import _inputs
        paths, root = _inputs(Path(source))
        if output.resolve().is_relative_to(root.resolve()):
            raise ValueError("output directory must be outside the input directory")
        check_batch(len(paths))
    from .context import configure
    with configure(source, semantic, target, reference, hands, request) as context:
        return _adapt(paths, root, output, request, goal, no_recapture, context, target)


def _adapt(paths, root, output, request, goal, no_recapture, context, target):
    records, previews, regions, seen = [], [], {}, {}
    preview_bytes = 0
    if paths:
        import cv2
        from PIL import Image
        from .context import hand_boxes
        from .vision import analyze_image
    warnings = _obstruction_notes(request, {p.relative_to(root).as_posix() for p in paths})
    private_dir(output)
    for path in paths:
        name = path.relative_to(root).as_posix()
        record = {"path": name}
        records.append(record)
        try:
            details, candidate, rgb = analyze_image(path, "adaptive", 35, 1024)
        except (OSError, SyntaxError, ValueError, TypeError, OverflowError,
                KeyError, IndexError, Image.DecompressionBombError) as exc:
            record.update(status="error", error_type=type(exc).__name__)
            continue
        digest = details["sha256"]
        if digest in seen:
            record.update(status="duplicate", duplicate_of=seen[digest])
            continue
        seen[digest] = name
        flags, enhance = photo_policy(details)
        mask = details["mask"]
        if mask["method"] == "grabcut":
            flags.append("complex_scene")
        if mask.get("substantial_components", 0) > 1:
            flags.append("multiple_regions")
        if mask.get("touches_frame"):
            flags.append("touches_frame")
        if name in warnings:
            flags.append("reported_obstruction")
        suggestions = []
        if context:
            detector, key, ref, hands = context
            try:
                if detector:
                    suggestions = detector.predict(rgb, key)
                if hands:
                    suggestions.extend(hand_boxes(hands, rgb, key))
                if ref:
                    proposal, record["reference_status"] = ref.locate(rgb, details)
                    if proposal:
                        suggestions.insert(0, proposal)
            except (ValueError, OSError, cv2.error):
                record.update(status="error", error_type="recognition_failed")
                continue
            suggestions.sort(key=lambda d: not d["requested"])
            record["suggestions"] = suggestions
            if target or key or ref or suggestions:
                flags.append("check_context")
        route = "mark" if candidate is None else (
            "review" if {"multiple_regions", "touches_frame", "reported_obstruction", "complex_scene", "check_context"}.intersection(flags)
            else "candidate")
        record.update(status="ok", flags=flags, route=route, **details)
        regions[name] = {"sha256": digest, "mask": _pack(candidate), "method": mask["method"], "target": None, "exclude": [],
                         "group": "", "clahe": enhance, "allow_auto": route == "candidate"}
        preview = Image.fromarray(rgb)
        preview.thumbnail((768, 768))
        buf = BytesIO()
        preview.save(buf, format="JPEG", quality=85)
        previews.append({"path": name, "flags": flags, "route": route, "suggestions": suggestions,
                         "overlay": _overlay(candidate, preview.size),
                         "src": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()})
        preview_bytes += len(previews[-1]["src"]) + len(previews[-1]["overlay"] or "")
        preview_bytes += len((regions[name]["mask"] or {}).get("bits", ""))
        check_previews(preview_bytes)
    plan = intake(request, goal, no_recapture, len(regions))
    if context:
        detector, key, ref, hands = context
        plan["recognition"] = {
            "runtime": "human-3.3.6/wasm-4.22.0" if detector else None,
            "hands": "mediapipe-0.10.21" if hands else None,
            "class": key, "target_source": "explicit" if target else "keywords" if key else None,
            "reference_sha256": ref.digest if ref else None,
            "label": target,
            "photos_with_suggestions": sum(bool(r.get("suggestions")) for r in records),
            "photos_with_target": sum(any(d["requested"] for d in r.get("suggestions", [])) for r in records),
        }
        if (key or ref) and plan["goal_source"] == "default":
            plan["question"] = "Qual resultado você quer priorizar?"
        plan["actions"].append("Confira as caixas amarelas. Use apenas as que correspondem à peça ou à interferência.")
    if paths and not regions:
        plan["mode"] = "no_readable_photos"
        plan["actions"] = ["Confira os formatos e os arquivos com erro antes de interpretar as imagens."]
    plan["routes"] = {key: sum(r.get("route") == key for r in records)
                      for key in ("candidate", "review", "mark")}
    if plan["routes"]["review"]:
        plan["actions"].append("Confira as áreas azuis pendentes. Aceite ou corrija cada uma no editor.")
    if plan["routes"]["mark"]:
        plan["actions"].append("Marque o alvo nas fotos sem máscara candidata que deseja comparar.")
    if any("extreme_pixels" in r.get("flags", []) for r in records):
        plan["actions"].append("Confira sombras e reflexos em outras vistas disponíveis. Contraste não recupera detalhes perdidos.")
    if any("weak_detail" in r.get("flags", []) for r in records):
        plan["actions"].append("Use as vistas com pouco detalhe como contexto e evite extrair cotas de bordas incertas.")
    report = {"pipeline": "rea3d.vision.adapt", "software": __version__, "plan": plan,
              "images": records, "incomplete": any(r["status"] == "error" for r in records)}
    write_private(output / "adapt-report.json", json.dumps(report, indent=2, ensure_ascii=False))
    if regions:
        selection = {"version": 2, "manual_only": False, "images": regions}
        write_private(output / "regions.json", json.dumps(selection, indent=2))
        template = files("rea3d").joinpath("regions.html").read_text(encoding="utf8")
        payload = json.dumps([selection, previews, plan]).replace("<", r"\u003c")
        write_private(output / "regions.html", template.replace("__DATA__", payload))
    return report


def _valid_box(box):
    return (isinstance(box, list) and len(box) == 4
            and all(type(x) in (float, int) and 0 <= x <= 1 for x in box)
            and box[0] < box[2] and box[1] < box[3])


def load_regions(path, names):
    from .cli import unique_object
    if Path(path).stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Arquivo de regiões acima de 32 MiB.")
    data = json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique_object)
    if (not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] not in (1, 2, 3)
            or type(data.get("manual_only")) is not bool or not isinstance(data.get("images"), dict)
            or not data["images"] or not data["images"].keys() <= names):
        raise ValueError("invalid regions file or unknown photo")
    fields = {"target", "exclude", "group", "clahe", "sha256", "allow_auto"}
    if data["version"] == 3:
        fields.add("reviewed")
    if data["version"] >= 2:
        fields.update(("mask", "method"))
    for name, item in data["images"].items():
        if (not isinstance(item, dict) or set(item) != fields
                or (data["version"] == 2 and item["method"] not in ("grabcut", "alpha", "border", "gradient"))
                or not isinstance(item["sha256"], str) or not isinstance(item["group"], str)
                or type(item["allow_auto"]) is not bool
                or type(item["clahe"]) is not bool or not isinstance(item["exclude"], list)
                or not all(_valid_box(b) for b in item["exclude"])
                or (item["target"] is not None and not _valid_box(item["target"]))):
            raise ValueError(f"invalid region for {name}")
        if data["version"] == 3:
            packed = item["mask"]
            if (item["reviewed"] is not True or item["method"] != "guided"
                    or item["allow_auto"] or not data["manual_only"] or not item["target"]
                    or not isinstance(packed, dict)):
                raise ValueError(f"Revise os pixels de {name}.")
            size = (packed.get("width"), packed.get("height"))
            pixels = unpack(packed, size)
            box, _ = region_mask(size, None, {**item, "method": "box"}, True)
            if not pixels.any() or (pixels & (box == 0)).any():
                raise ValueError(f"Máscara vazia ou fora da área permitida em {name}.")
    return data


def region_mask(size, candidate, item, manual_only):
    """Rasterize the same target and exclusions for matching and evaluation."""
    import numpy as np

    w, h = size

    def area(box):
        x, y, u, v = box
        return np.s_[round(y*h):round(v*h), round(x*w):round(u*w)]

    mask = np.zeros((h, w), np.uint8)
    if item["target"]:
        mask[area(item["target"])] = 255
        method = "manual"
        if item.get("method") == "guided":
            if candidate is None:
                candidate = unpack(item["mask"], size)
            mask[~candidate] = 0
            method = "pixels"
    elif candidate is not None and not manual_only and item["allow_auto"]:
        mask[candidate] = 255
        method = "candidate"
    else:
        return mask, "unlocalized"
    for box in item["exclude"]:
        mask[area(box)] = 0
    return mask, method if mask.any() else "empty"


def prepare(rgb, candidate, item, manual_only):
    import cv2
    h, w = rgb.shape[:2]
    mask, method = region_mask((w, h), candidate, item, manual_only)
    if method != "unlocalized" and item["clahe"] and min(h, w) >= 32:
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=2, tileGridSize=(8, 8)).apply(lab[:, :, 0])
        rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
    return rgb, mask, method
