"""Build a private, self-contained visual review of existing match reports."""
import base64
import hashlib
from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image

from .outputs import check_batch, check_points, check_previews, private_dir, private_file
from .vision import analyze_image, EXTENSIONS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _outlines(items, dims):
    require(isinstance(items, list) and len(items) <= 10, "invalid contour list")
    result = []
    for item in items:
        require(isinstance(item, dict) and item.get("kind") in ("ellipse", "rectangle"),
                "invalid contour type")
        points = item.get("outline")
        require(isinstance(points, list) and 4 <= len(points) <= 48 and all(
            isinstance(p, list) and len(p) == 2 and all(
                type(n) is int and 0 <= n < limit for n, limit in zip(p, dims)
            ) for p in points), "invalid contour coordinates")
        result.append({"kind": item["kind"], "outline": points})
    return result


def _layout(layout, sides):
    require(isinstance(layout, dict) and layout.get("status") in
            ("insufficient", "inconsistent", "ambiguous", "similar"), "invalid layout")
    links = layout.get("links")
    require(isinstance(links, list) and
            (3 <= len(links) <= 10 if layout["status"] == "similar" else not links),
            "invalid layout count")
    used = [set(), set()]
    for link in links:
        require(isinstance(link, list) and len(link) == 2, "invalid layout link")
        for index, seen, shapes in zip(link, used, sides):
            require(type(index) is int and 0 <= index < len(shapes) and index not in seen,
                    "invalid layout index")
            seen.add(index)
        require(sides[0][link[0]]["kind"] == sides[1][link[1]]["kind"], "invalid layout types")
    return {"status": layout["status"], "links": links}


def load_report(path):
    require(Path(path).stat().st_size <= 64 * 1024 * 1024, "match report exceeds 64 MiB")
    raw = Path(path).read_bytes()
    data = json.loads(raw)
    require(isinstance(data, dict) and data.get("pipeline") == "rea3d.vision.match"
            and data.get("report_version") == "1.0", "expected match-report.json v1.0")
    settings = data.get("settings")
    require(isinstance(settings, dict) and settings.get("detector") in ("sift", "orb", "detail"),
            "invalid detector")
    size = settings.get("max_side")
    require(type(size) is int and 64 <= size <= 2048, "invalid analysis resolution")
    require(isinstance(data.get("images"), list) and isinstance(data.get("pairs"), list),
            "invalid image or pair list")
    images = {}
    outlines = {}
    excluded = 0
    ids = set()
    for item in data["images"]:
        require(isinstance(item, dict) and isinstance(item.get("id"), str)
                and re.fullmatch(r"photo-[0-9]+", item["id"]) and item["id"] not in ids,
                "invalid or repeated photo ID")
        ids.add(item["id"])
        if item.get("status") in ("duplicate", "error"):
            excluded += 1
            continue
        require(item.get("status") == "ok" and isinstance(item.get("path"), str)
                and isinstance(item.get("sha256"), str), "invalid photo record")
        dims = item.get("analysis_size_px")
        require(isinstance(dims, list) and len(dims) == 2
                and all(type(n) is int and 0 < n <= size for n in dims), "invalid dimensions")
        if settings["detector"] == "detail" and "contours" in item:
            outlines[item["id"]] = _outlines(item["contours"], dims)
        images[item["id"]] = [item["path"], item["sha256"], dims]
    check_batch(len(images), len(data["pairs"]))
    total_points = 0
    pairs = []
    seen = set()
    for pair in data["pairs"]:
        require(isinstance(pair, dict), "invalid pair")
        keys = pair.get("images")
        require(isinstance(keys, list) and len(keys) == 2
                and all(isinstance(k, str) and k in images for k in keys)
                and keys[0] != keys[1] and frozenset(keys) not in seen, "invalid pair references")
        seen.add(frozenset(keys))
        status = pair.get("status")
        require(status in ("candidate", "rejected", "error"), "invalid pair status")
        entry = {"ids": keys, "status": status}
        if "layout" in pair:
            require(all(k in outlines for k in keys), "missing layout contours")
            entry["layout"] = _layout(pair["layout"], [outlines[k] for k in keys])
        if settings["detector"] == "detail" and pair.get("silhouette") is not None:
            shape = pair["silhouette"]
            scores = shape.get("iou_by_quarter_turn") if isinstance(shape, dict) else None
            require(isinstance(scores, list) and len(scores) == 4 and all(
                type(n) in (int, float) and 0 <= n <= 1 for n in scores
            ), "invalid silhouette scores")
            entry["silhouette"] = scores
        if status == "candidate":
            points = pair.get("inlier_xyxy")
            limits = images[keys[0]][2] + images[keys[1]][2]
            require(pair.get("model") in ("homography", "fundamental")
                    and isinstance(points, list) and points
                    and type(pair.get("inliers")) is int and len(points) == pair["inliers"],
                    "inconsistent match data")
            total_points += len(points)
            check_points(total_points)
            for row in points:
                require(isinstance(row, list) and len(row) == 4 and all(
                    type(x) in (float, int) and 0 <= x < bound for x, bound in zip(row, limits)
                ), "invalid match coordinates")
            entry.update(points=points, model=pair["model"])
        else:
            entry["reason"] = str(pair.get("reason", ""))
        pairs.append(entry)
    require(pairs, "no evaluated pairs available for review")
    run = {"detector": settings["detector"], "hash": hashlib.sha256(raw).hexdigest(),
           "pairs": pairs, "excluded": excluded, "partial": bool(data.get("incomplete"))}
    if outlines:
        run["contours"] = outlines
    return images, size, run


def build_review(source, report, output, compare=None):
    root = Path(source).resolve()
    output = Path(output)
    require(root.is_dir(), "input must be the original photo directory")
    require(output.suffix.lower() == ".html" and not output.resolve().is_relative_to(root),
            "choose a new .html file outside the photo directory")
    if output.exists():
        raise FileExistsError("review file already exists")
    images, size, primary = load_report(report)
    runs = [primary]
    if compare is not None:
        other, other_size, secondary = load_report(compare)
        require(images == other and size == other_size, "reports must use the same photos and resolution")
        require(primary["detector"] != secondary["detector"], "choose different detectors")
        runs.append(secondary)
    preview_bytes = 0
    photos = {}
    for key, (name, digest, dims) in images.items():
        path = (root / name).resolve()
        require(not Path(name).is_absolute() and path.is_relative_to(root)
                and path.suffix.lower() in EXTENSIONS and path.is_file(),
                f"{key}: missing or unsafe photo path")
        try:
            details, _, rgb = analyze_image(path, "none", 35, size)
        except (Image.DecompressionBombError, SyntaxError, TypeError, OverflowError,
                IndexError, KeyError) as exc:
            raise ValueError(f"{key}: could not read photo") from exc
        require(details["sha256"] == digest and details["analysis_size_px"] == dims,
                f"{key}: image changed, run vision match again")
        buf = BytesIO()
        Image.fromarray(rgb).save(buf, format="JPEG", quality=90)
        photos[key] = {"name": path.name, "size": dims,
                       "src": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}
        preview_bytes += len(photos[key]["src"])
        check_previews(preview_bytes)
    payload = json.dumps({"photos": photos, "runs": runs}, allow_nan=False,
                         separators=(",", ":")).replace("<", r"\u003c")
    template = files("rea3d").joinpath("review.html").read_text(encoding="utf-8")
    private_dir(output.parent, exist_ok=True)
    with private_file(output) as handle:
        handle.write(template.replace("__REVIEW_DATA__", payload))
