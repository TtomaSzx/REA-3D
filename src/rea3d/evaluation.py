"""Paired comparison of full-frame and marked-region matches on one local batch."""
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from . import __version__
from .adaptive import load_regions, region_mask, unpack
from .cli import unique_object
from .matching import match_directory, pair_budget
from .outputs import private_dir, write_private
from .vision import _inputs


def _fraction(a, b):
    return a / b if b else None


def _labels(path, names):
    if path is None:
        return {}
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Arquivo de pares acima de 8 MiB.")
    data = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique_object)
    if (not isinstance(data, dict) or set(data) != {"version", "pairs"}
            or type(data["version"]) is not int or data["version"] != 1
            or not isinstance(data["pairs"], list) or not data["pairs"]):
        raise ValueError("Esperado JSON v1 com pares anotados.")
    labels = {}
    for row in data["pairs"]:
        if (not isinstance(row, dict) or set(row) != {"images", "overlap"}
                or type(row["overlap"]) is not bool or not isinstance(row["images"], list)
                or len(row["images"]) != 2
                or not all(isinstance(n, str) and n in names for n in row["images"])):
            raise ValueError("Par inválido. Informe dois arquivos anotados e overlap booleano.")
        key = tuple(sorted(row["images"]))
        if key[0] == key[1] or key in labels:
            raise ValueError("Par repetido ou com duas fotos iguais.")
        labels[key] = row["overlap"]
    return labels


def _scores(predictions, labels):
    """Only paired, evaluated and explicitly labelled examples count."""
    counts = Counter()
    for key, candidate in predictions.items():
        if key in labels:
            counts[("t" if candidate == labels[key] else "f") + ("p" if candidate else "n")] += 1
    tp, tn, fp, fn = (counts[k] for k in ("tp", "tn", "fp", "fn"))
    return dict(tp=tp, tn=tn, fp=fp, fn=fn, labelled=tp+tn+fp+fn,
                precision=_fraction(tp, tp+fp), recall=_fraction(tp, tp+fn),
                f1=_fraction(2*tp, 2*tp+fp+fn))


def _mask_scores(root, annotations):
    """Compare saved adapt masks with independently drawn binary PNGs."""
    rows = []
    for name, item in annotations.items():
        path = (root / (name + ".png")).resolve()
        if (not path.is_relative_to(root) or not path.is_file()
                or path.stat().st_size > 8 * 1024 * 1024):
            raise ValueError("Máscara PNG ausente, externa ou acima de 8 MiB.")
        data = item["mask"]
        try:
            with Image.open(path, formats=["PNG"]) as image:
                if max(image.size) > 1024 or image.mode != "L" or image.n_frames != 1:
                    raise ValueError("Use um PNG em cinza na resolução da proposta.")
                truth = np.asarray(image)
        except Image.DecompressionBombError as exc:
            raise ValueError("Máscara grande demais.") from exc
        if not np.all((truth == 0) | (truth == 255)) or not truth.any():
            raise ValueError("A máscara deve conter um alvo e usar somente 0 e 255.")
        if data is None:
            rows.append({"path": name, "iou": None, "status": "no_proposal"})
            continue
        size = (data.get("width"), data.get("height")) if isinstance(data, dict) else ()
        proposal = unpack(data, size)
        if truth.shape != proposal.shape:
            raise ValueError("A resolução da máscara deve ser a mesma da proposta.")
        foreground = truth == 255
        iou = int((foreground & proposal).sum()) / int((foreground | proposal).sum())
        rows.append({"path": name, "iou": iou, "status": "evaluated",
                     "mask_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    values = [r["iou"] for r in rows if r["iou"] is not None]
    return {"evaluated": len(values), "missing": len(rows)-len(values),
            "mean_iou": _fraction(sum(values), len(values)), "images": rows}


def _summarize(report, annotations):
    images = {i["id"]: i for i in report["images"] if i["status"] == "ok"}
    if len(images) != len(annotations) or any(i["status"] == "error" for i in report["images"]):
        raise ValueError("Confira fotos alteradas, ilegíveis ou sem marcação válida.")
    if any(i["region"] in ("empty", "unlocalized") for i in images.values()):
        raise ValueError("Uma região está vazia. Confira o alvo e as exclusões.")

    @lru_cache(maxsize=4)
    def mask(key):
        photo = images[key]
        return region_mask(photo["analysis_size_px"], None, annotations[photo["path"]], True)[0]

    pairs = {}
    for pair in report["pairs"]:
        ids = pair["images"]
        key = tuple(sorted(images[i]["path"] for i in ids))
        if pair["status"] != "candidate":
            pairs[key] = {"status": pair["status"], "reason": pair["reason"]}
            continue
        points = np.asarray(pair["inlier_xyxy"])
        inside = []
        for j, photo_id in enumerate(ids):
            area = mask(photo_id)
            # OpenCV keypoint coordinates refer to pixel centres.
            x, y = np.floor(points[:, 2*j:2*j+2] + .5).astype(int).T
            inside.append(area[y.clip(0, area.shape[0]-1), x.clip(0, area.shape[1]-1)] != 0)
        a, b = inside
        pairs[key] = {"status": "candidate", "inliers": len(points),
                      "both_inside": int((a & b).sum()), "one_inside": int((a ^ b).sum()),
                      "both_outside": int((~a & ~b).sum())}
    mask.cache_clear()
    return pairs


def _compare(runs, labels):
    if runs["full"].keys() != runs["marked"].keys():
        raise ValueError("Os dois modos avaliaram conjuntos de pares diferentes.")
    keys = sorted(runs["full"])
    common = [k for k in keys if all(run[k]["status"] != "error" for run in runs.values())]
    results = {}
    for mode, pairs in runs.items():
        predictions = {key: pairs[key]["status"] == "candidate" for key in common}
        candidates = [pairs[key] for key in common if predictions[key]]
        results[mode] = {
            "candidates": len(candidates),
            "all_outside": sum(p["both_outside"] == p["inliers"] for p in candidates),
            "reasons": dict(Counter(pairs[k]["reason"] for k in common if not predictions[k])),
            "overlap_scores": _scores(predictions, labels),
            "labelled_positive_without_inside_points": sum(
                labels.get(k) is True and predictions[k] and not pairs[k]["both_inside"]
                for k in common),
        }
    return {"evaluated_in_both": len(common), "error_pairs": len(keys)-len(common),
            "labels_without_comparison": len(labels.keys()-set(common)), "modes": results,
            "pairs": [{"images": list(key), "overlap": labels.get(key),
                       **{mode: pairs[key] for mode, pairs in runs.items()}} for key in keys]}


def evaluate(source, output, regions, *, labels=None, truth_masks=None,
             detector="both", max_side=1024, window=None):
    source, output, regions = Path(source), Path(output), Path(regions)
    if not source.is_dir() or output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Escolha uma pasta de fotos e uma saída nova fora dela.")
    if detector not in ("sift", "orb", "both", "detail", "all") or not 64 <= max_side <= 2048:
        raise ValueError("Detector ou resolução inválida.")
    paths, root = _inputs(source)
    if len(paths) < 2:
        raise ValueError("São necessárias duas fotos distintas.")
    pair_budget(len(paths), window)
    if regions.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Arquivo de regiões acima de 32 MiB.")
    data = load_regions(regions, {p.relative_to(root).as_posix() for p in paths})
    annotations = data["images"]
    if len(annotations) < 2 or any(item["target"] is None for item in annotations.values()):
        raise ValueError("Marque o alvo em verde em cada vista única antes da avaliação.")
    expected = _labels(Path(labels) if labels else None, annotations)
    report = {"pipeline": "rea3d.vision.evaluate", "report_version": "1.0", "software": __version__,
              "regions_sha256": hashlib.sha256(regions.read_bytes()).hexdigest(),
              "labels_sha256": hashlib.sha256(Path(labels).read_bytes()).hexdigest() if labels else None,
              "labels": len(expected), "max_side": max_side, "window": window, "detectors": {},
              "incomplete": False, "limitations": [
                  "Point location in a box does not prove object identity or geometry.",
                  "Pair scores measure predicted overlap only on labelled, jointly evaluated pairs.",
                  "The marked run uses the evaluation regions as input."]}

    report["selection"] = "reviewed_pixels" if data["version"] == 3 else "boxes"
    if truth_masks:
        truth = Path(truth_masks).resolve()
        if data["version"] not in (2, 3) or not truth.is_dir() or truth.is_relative_to(root.resolve()):
            raise ValueError("Use regiões v2 ou v3 e uma pasta de máscaras fora das fotos.")
        report["segmentation"] = _mask_scores(truth, annotations)

    private_dir(output)
    methods = {"both": ("sift", "orb"), "all": ("sift", "orb", "detail")}.get(detector, (detector,))
    for method in methods:
        runs, coverage = {}, {}
        for mode in ("full", "marked"):
            match = match_directory(source, output / f"{method}-{mode}", method, max_side,
                                    window, regions, whole_frame=mode == "full")
            if hashlib.sha256(regions.read_bytes()).hexdigest() != report["regions_sha256"]:
                raise ValueError("As regiões mudaram durante o teste.")
            runs[mode] = _summarize(match, annotations)
            coverage[mode] = match["coverage"]
            del match
        summary = _compare(runs, expected)
        summary["coverage"] = coverage
        if not summary["evaluated_in_both"] or summary["error_pairs"]:
            report["incomplete"] = True
        report["detectors"][method] = summary
    write_private(output / "evaluation-report.json", json.dumps(report, ensure_ascii=False,
                                                               allow_nan=False, indent=2))
    return report
