"""Repeatability in two image planes and closed feature tracks in three views."""
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import __version__
from .adaptive import load_regions
from .matching import MIN_AREA, _coverage, match_directory
from .outputs import private_dir, write_private
from .evaluation import _labels, _scores
from .vision import MAX_BYTES, _inputs

MAX_VIEWS = 16
POINT_RADIUS = 2.5
SHAPE_RADIUS = 4.0
MIN_TRACKS = 12
MAX_AUTO_SIDE = 1536


def _auto_sizes(paths):
    """Three distinct scales for typical small uploads without upsampling."""
    top = MAX_AUTO_SIDE
    for path in paths:
        if path.stat().st_size > MAX_BYTES:
            raise ValueError("Foto acima do limite de 100 MiB.")
        try:
            with Image.open(path) as picture:
                top = min(top, max(picture.size))
        except (Image.DecompressionBombError, SyntaxError, TypeError, OverflowError, IndexError,
                KeyError, OSError) as exc:
            raise ValueError("Não foi possível ler as dimensões da foto.") from exc
    top = max(96, top)
    return (round(top * 2/3), round(top * 5/6), top)


def _reciprocal(small, large, ratio, radius):
    """Compare BOTH endpoints in the smaller pixel grid. Reject tied neighbours."""
    if not len(small) or not len(large):
        return []
    a = np.asarray(small, np.float32)
    b = np.asarray((np.asarray(large) + .5) * ratio - .5, np.float32)
    matcher = cv2.BFMatcher(cv2.NORM_L2)

    def nearest(src, dst):
        return {row[0].queryIdx: row[0].trainIdx
                for row in matcher.knnMatch(src, dst, k=min(2, len(dst)))
                if row and (len(row) == 1 or row[0].distance < .8 * row[1].distance)}

    forward, backward = nearest(a, b), nearest(b, a)
    return [(i, j) for i, j in forward.items() if backward.get(j) == i and
            np.linalg.norm((a[i] - b[j]).reshape(2, 2), axis=1).max() <= radius]


def _shapes(pair, images):
    result = []
    for left, right in pair.get("layout", {}).get("links", []):
        a, b = images[0]["contours"][left], images[1]["contours"][right]
        result.append((a["kind"], a["center"] + b["center"]))
    return result


def _support(rows, sizes):
    if len(rows) < 3:
        return [0.0] * len(sizes)
    points = np.asarray(rows, np.float32).reshape(len(rows), len(sizes), 2)
    return [_coverage(np.ascontiguousarray(points[:, i]), size) for i, size in enumerate(sizes)]


def _check_pair(pair1, pair2, photos1, photos2):
    dims1 = [p["analysis_size_px"] for p in photos1]
    dims2 = [p["analysis_size_px"] for p in photos2]
    result = {"images": pair1["images"], "points": None, "shapes": None}
    if "error" in (pair1["status"], pair2["status"]):
        return dict(result, status="error"), {}
    if any(p["region"] == "empty" for p in photos1 + photos2):
        return dict(result, status="empty_region"), {}
    if any(x == y for x, y in zip(dims1, dims2)):
        return dict(result, status="same_resolution"), {}

    ratio = np.ravel(dims1) / np.ravel(dims2)
    shapes1, shapes2 = _shapes(pair1, photos1), _shapes(pair2, photos2)
    links = _reciprocal([s[1] for s in shapes1], [s[1] for s in shapes2], ratio, SHAPE_RADIUS)
    result["shapes"] = [[i, j] for i, j in links if shapes1[i][0] == shapes2[j][0]]
    if pair1["status"] != "candidate" or pair2["status"] != "candidate":
        status = "one_scale" if pair1["status"] != pair2["status"] else "rejected"
        return dict(result, status=status), {}
    if pair1["model"] != pair2["model"]:
        return dict(result, status="model_change"), {}

    a, b = pair1["inlier_xyxy"], pair2["inlier_xyxy"]
    common = _reciprocal(a, b, ratio, POINT_RADIUS)
    fraction = len(common) / min(len(a), len(b))
    areas = [_support([a[i] for i, _ in common], dims1), _support([b[j] for _, j in common], dims2)]
    result.update(points=len(common), fraction=fraction, support=areas, model=pair1["model"])
    minimum = MIN_TRACKS if pair1["model"] == "homography" else 20
    if len(common) < minimum or fraction < .15 or min(map(min, areas)) < MIN_AREA:
        return dict(result, status="weak"), {}
    # A key identifies the same detector location in BOTH runs. Preserve full
    # precision here, since all pairs of a run share one extraction per photo.
    tracks = {tuple(a[i][:2] + b[j][:2]): tuple(a[i][2:] + b[j][2:]) for i, j in common}
    return dict(result, status="repeated"), tracks


def _cycle(ab, ac, bc, sizes):
    """An A→B→C path must end on the exact direct A→C key at both sizes."""
    paths = [(a, b, ac[a]) for a, b in ab.items() if a in ac and b in bc]
    closed = [(a, b, c) for a, b, c in paths if bc[b] == c]
    areas = [_support([[v[k] for v in row for k in (offset, offset+1)] for row in closed], dims)
             for offset, dims in zip((0, 2), sizes)]
    status = "insufficient"
    if len(paths) >= MIN_TRACKS:
        if len(closed) < .8 * len(paths):
            status = "conflict"
        elif len(closed) >= MIN_TRACKS and min(map(min, areas)) >= MIN_AREA:
            status = "consistent"
    return dict(status=status, paths=len(paths), closed=len(closed), support=areas)


def _compare(low, high):
    photos = [{r["id"]: r for r in run["images"] if r["status"] == "ok"} for run in (low, high)]
    indexed = [{tuple(p["images"]): p for p in run["pairs"]} for run in (low, high)]
    if indexed[0].keys() != indexed[1].keys():
        raise ValueError("As duas execuções cobriram pares diferentes.")
    rows, tracks, cycles = [], {}, []
    for ids, first in indexed[0].items():
        sides = [[items[key] for key in ids] for items in photos]
        row, common = _check_pair(first, indexed[1][ids], *sides)
        rows.append(row)
        if common:
            tracks[ids] = common
    for ids in combinations(photos[0], 3):
        keys = list(combinations(ids, 2))
        if all(key in tracks for key in keys):
            sizes = [[items[key]["analysis_size_px"] for key in ids] for items in photos]
            cycles.append(dict(images=list(ids), **_cycle(*(tracks[key] for key in keys), sizes)))
    return {"sizes": [r["settings"]["max_side"] for r in (low, high)],
            "counts": dict(Counter(row["status"] for row in rows)),
            "pairs": rows, "cycles": cycles}


def _identity(run):
    return [(i["id"], i["path"], i["status"], i.get("sha256"), i.get("duplicate_of"),
             i.get("oriented_size_px")) for i in run["images"]]


def _summary(run):
    return {"size": run["settings"]["max_side"], "coverage": run["coverage"],
            "dimensions": {r["id"]: r["analysis_size_px"] for r in run["images"] if r["status"] == "ok"},
            "pairs": [dict(images=p["images"], status=p["status"], model=p.get("model"),
                           inliers=p.get("inliers", 0), reason=p.get("reason"),
                           layout=p.get("layout", {}).get("status"),
                           shapes=len(p.get("layout", {}).get("links", []))) for p in run["pairs"]]}


def _score(check, names, labels):
    predictions = {}
    for pair in check["pairs"]:
        if pair["status"] in ("same_resolution", "empty_region", "error"):
            continue
        key = tuple(sorted(names[k] for k in pair["images"]))
        predictions[key] = pair["status"] == "repeated"
    check["overlap_scores"] = _scores(predictions, labels)
    check["labels_without_comparison"] = len(labels.keys() - predictions.keys())


def verify(source, output, regions, *, sizes=None, window=None, labels=None):
    source, output, regions = map(Path, (source, output, regions))
    if not source.is_dir() or output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Escolha uma pasta de fotos e uma saída nova fora dela.")
    paths, root = _inputs(source)
    if not 2 <= len(paths) <= MAX_VIEWS:
        raise ValueError(f"Use de 2 a {MAX_VIEWS} imagens por lote de verificação.")
    automatic = sizes is None
    if automatic:
        sizes = _auto_sizes(paths)
    if not (2 <= len(sizes) <= 3 and all(type(n) is int and 64 <= n <= 2048 for n in sizes)
            and list(sizes) == sorted(set(sizes))):
        raise ValueError("Use duas ou três resoluções distintas em ordem crescente, de 64 a 2048.")
    if window is not None and (type(window) is not int or window < 1):
        raise ValueError("Use uma janela positiva.")
    selection = load_regions(regions, {p.relative_to(root).as_posix() for p in paths})
    if any(not item["target"] for item in selection["images"].values()):
        raise ValueError("Marque a peça em cada vista antes de verificar.")
    expected = _labels(Path(labels) if labels else None, selection["images"])
    label_digest = hashlib.sha256(Path(labels).read_bytes()).hexdigest() if labels else None
    digest = hashlib.sha256(regions.read_bytes()).hexdigest()
    private_dir(output)
    runs = []
    for size in sizes:
        run = match_directory(source, output / str(size), "detail", size, window, regions)
        if any(i["status"] == "error" for i in run["images"]):
            raise ValueError(f"Erro de foto ou região em {size}/match-report.json. Verificação interrompida.")
        if runs and _identity(runs[0]) != _identity(run):
            raise ValueError("As fotos mudaram durante a verificação.")
        if hashlib.sha256(regions.read_bytes()).hexdigest() != digest:
            raise ValueError("As regiões mudaram durante a verificação.")
        runs.append(run)
    checks = [_compare(a, b) for a, b in combinations(runs, 2)]
    names = {p["id"]: p["path"] for p in runs[0]["images"]}
    for check in checks:
        _score(check, names, expected)
    coverage = runs[0]["coverage"]
    report = dict(pipeline="rea3d.vision.verify", report_version="1.0", software=__version__,
                  automatic_sizes=automatic, labels_sha256=label_digest, labels=len(expected),
                  regions_sha256=digest, window=window, runs=[_summary(run) for run in runs],
                  comparisons=checks, incomplete=any(r["incomplete"] for r in runs) or
                  not coverage["evaluated"] or not any(
                      p["points"] is not None or p["shapes"] is not None
                      for check in checks for p in check["pairs"]),
                  limitations=["Repeatability is not accuracy, pose, depth or scale.",
                               "Repeated contours never contribute to geometric tracks."])
    write_private(output/"verification.json", json.dumps(report, ensure_ascii=False,
                                                          allow_nan=False, indent=2))
    from .verification_html import render
    write_private(output/"verification.html", render(report))
    return report
