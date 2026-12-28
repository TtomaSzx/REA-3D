"""Local pairwise matching in oriented, downsampled pixel coordinates."""
from collections import deque
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .outputs import check_batch, check_points, private_dir, private_file
from . import __version__
from .vision import _inputs, analyze_image

RATIO = 0.75
LIMIT = 1500
MIN_FRACTION = 0.35
MIN_AREA = 0.02


def _features(rgb, detector, mask=None):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    if min(gray.shape) < 32:
        return np.empty((0, 2), np.float32), None
    keys, descriptors = detector.detectAndCompute(gray, mask)
    points = np.asarray([k.pt for k in keys[:LIMIT]], np.float32).reshape(-1, 2)
    return points, descriptors[:LIMIT] if descriptors is not None else None


def _neighbors(matcher, first, second):
    result = {}
    for pair in matcher.knnMatch(first, second, k=2):
        if len(pair) == 2 and pair[0].distance < RATIO * pair[1].distance:
            result[pair[0].queryIdx] = pair[0].trainIdx
    return result


def _coverage(points, size):
    return cv2.contourArea(cv2.convexHull(points)) / (size[0] * size[1])


def _planar_overlap(matrix, sizes):
    """Project both image footprints. Skip unbounded or degenerate projections."""
    result = []
    for transform, source, target in ((matrix, *sizes), (np.linalg.inv(matrix), *sizes[::-1])):
        w, h = source
        corners = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
        depths = corners @ transform[2, :2] + transform[2, 2]
        if depths.min() <= 0 <= depths.max():
            return None
        projected = cv2.perspectiveTransform(corners[None], transform)[0]
        if not np.isfinite(projected).all() or not cv2.isContourConvex(projected):
            return None
        w, h = target
        frame = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
        area, _ = cv2.intersectConvexConvex(projected, frame)
        fraction = area / (w * h)
        if not 0 < fraction <= 1.00001:
            return None
        result.append(min(fraction, 1.0))
    return result[::-1]


def _geometry(a, b, sizes):
    # Prefer a planar explanation. Epipolar support alone cannot establish depth.
    for model, minimum in (("homography", 12), ("fundamental", 20)):
        if len(a) < minimum:
            continue
        if model == "homography":
            matrix, mask = cv2.findHomography(a, b, cv2.RANSAC, 3.0)
        else:
            matrix, mask = cv2.findFundamentalMat(a, b, cv2.FM_RANSAC, 1.5, 0.99)
        if (matrix is None or matrix.shape != (3, 3) or mask is None
                or not np.isfinite(matrix).all()):
            continue
        keep = mask.ravel() != 0
        count = int(keep.sum())
        if count < minimum or count / len(a) < MIN_FRACTION:
            continue
        left, right = a[keep], b[keep]
        coverage = [_coverage(left, sizes[0]), _coverage(right, sizes[1])]
        if min(coverage) < MIN_AREA:
            continue
        if model == "homography" and np.linalg.matrix_rank(matrix) != 3:
            continue
        overlap = _planar_overlap(matrix, sizes) if model == "homography" else None
        if model == "homography" and overlap is None:
            continue
        return {"status": "candidate", "model": model, "matrix": matrix.tolist(),
                "planar_frame_overlap_fraction": overlap,
                "inliers": count, "inlier_fraction": count / len(a),
                "support_area_fraction": coverage,
                "inlier_xyxy": np.column_stack((left, right)).tolist()}
    return {"status": "rejected", "reason": "insufficient_geometric_support"}


def _compare(first, second, norm):
    a, da = first
    b, db = second
    if da is None or db is None or min(len(da), len(db)) < 2:
        return {"status": "rejected", "reason": "insufficient_features", "mutual": 0}
    matcher = cv2.BFMatcher(norm)
    forward = _neighbors(matcher, da, db)
    backward = _neighbors(matcher, db, da)
    pairs = [(i, j) for i, j in forward.items() if backward.get(j) == i]
    # SIFT can assign multiple orientations to one physical keypoint.
    left_seen, right_seen, unique = set(), set(), []
    for i, j in pairs:
        u, v = tuple(np.rint(a[i])), tuple(np.rint(b[j]))
        if u not in left_seen and v not in right_seen:
            unique.append((i, j))
            left_seen.add(u)
            right_seen.add(v)
    result = {"mutual": len(pairs), "unique_matches": len(unique)}
    if len(unique) < 12:
        return {**result, "status": "rejected", "reason": "too_few_matches"}
    i, j = np.asarray(unique).T
    return {**result, "points": (a[i], b[j])}


def _graph(nodes, pairs):
    neighbors = {node: set() for node in nodes}
    edges = []
    for pair in pairs:
        if pair["status"] == "candidate":
            a, b = pair["images"]
            edges.append([a, b])
            neighbors[a].add(b)
            neighbors[b].add(a)
    seen, components = set(), []
    for node in nodes:
        if node in seen:
            continue
        stack, component = [node], []
        while stack:
            current = stack.pop()
            if current not in seen:
                seen.add(current)
                component.append(current)
                stack.extend(neighbors[current])
        components.append(sorted(component))
    return {"nodes": nodes, "edges": edges, "components": components,
            "isolated": [n for n in nodes if not neighbors[n]]}


def pair_budget(count, window):
    """Upper bound before decoding, deduplication and group filtering."""
    if window is not None and window < 1:
        raise ValueError("window must be positive")
    width = min(count - 1, window or count)
    upper = width * count - width * (width + 1) // 2
    check_batch(count, upper)
    return width, upper


def match_directory(source, output, detector="sift", max_side=1024, window=None, regions=None, *, whole_frame=False):
    source, output = Path(source), Path(output)
    if detector not in ("sift", "orb", "detail") or not 64 <= max_side <= 2048:
        raise ValueError("choose sift, orb or detail and a max-side from 64 to 2048")
    paths, root = _inputs(source)
    if len(paths) < 2:
        raise ValueError("matching requires at least two images")
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError("output directory must be outside the input directory")
    width, upper = pair_budget(len(paths), window)
    mask_mode = "none"
    selection = None
    if regions is not None:
        from .adaptive import load_regions, prepare, unpack
        selection = load_regions(regions, {p.relative_to(root).as_posix() for p in paths})
        mask_mode = "none" if selection["version"] >= 2 else "auto"
    compare_shapes = (detector == "detail" and selection is not None
                      and selection["version"] == 3 and not whole_frame)
    private_dir(output)
    if detector == "detail":
        from . import contours, detail
        extractor = cv2.SIFT_create(nfeatures=LIMIT * 2, contrastThreshold=detail.CONTRAST)
        norm = cv2.NORM_L2
    elif detector == "sift":
        extractor, norm = cv2.SIFT_create(nfeatures=LIMIT), cv2.NORM_L2
    else:
        extractor, norm = cv2.ORB_create(nfeatures=LIMIT), cv2.NORM_HAMMING
    images, pairs, nodes, seen = [], [], [], {}
    active = deque(maxlen=width)
    different_groups = 0
    total_points = 0
    failed = False
    for index, path in enumerate(paths, 1):
        key = f"photo-{index:04d}"
        record = {"id": key, "path": path.relative_to(root).as_posix()}
        images.append(record)
        try:
            details, candidate, rgb = analyze_image(path, mask_mode, 35, max_side)
            digest = details["sha256"]
            size = details["analysis_size_px"]
            record.update(sha256=digest, analysis_size_px=size,
                          oriented_size_px=details["oriented_size_px"])
            if digest in seen:
                record.update(status="duplicate", duplicate_of=seen[digest])
                continue
            mask, group, shape = None, "", None
            if regions:
                item = selection["images"].get(record["path"])
                if not item or item["sha256"] != digest:
                    record.update(status="error", error_type="missing_or_changed_region")
                    failed = True
                    continue
                if selection["version"] >= 2:
                    if selection["version"] == 3:
                        original = record["oriented_size_px"]
                        if max(original) <= 1024:
                            expected = original
                        else:
                            # Match Pillow thumbnail aspect rounding without decoding again.
                            expected = [round(axis * 1024 / max(original)) for axis in original]
                        dims = [item["mask"]["width"], item["mask"]["height"]]
                        if max(dims) != min(1024, max(original)) or any(
                                abs(a-b) > 1 for a, b in zip(dims, expected)):
                            raise ValueError("incorrect reviewed mask resolution")
                    candidate = unpack(item["mask"], size)
                group = item["group"].strip()
                if detector == "detail":
                    # Keep CLAHE tiles outside the selection out of the new descriptor.
                    item = {**item, "clahe": False}
                rgb, mask, method = prepare(rgb, candidate, item, selection["manual_only"])
                record["mask_method"] = item.get("method") or details["mask"]["method"]
                record.update(region=method, selection={k: v for k, v in item.items() if k != "mask"},
                              active_fraction=float(mask.mean()/255))
                if whole_frame:
                    # Keep grouping and contrast identical for the paired control.
                    mask = None
                    record.update(region="whole_frame", active_fraction=1.0)
            if detector == "detail":
                if compare_shapes:
                    shape = detail.silhouette(mask)
                if record.get("region") in ("manual", "pixels"):
                    record["contours"] = contours.extract(rgb, mask)
                current, record["detail"] = detail.extract(rgb, extractor, mask, LIMIT)
            else:
                current = _features(rgb, extractor, mask)
        except (OSError, ValueError, SyntaxError, OverflowError, TypeError, KeyError,
                IndexError, Image.DecompressionBombError, cv2.error) as exc:
            record.update(status="error", error_type=type(exc).__name__)
            failed = True
            continue
        seen[digest] = key
        record.update(status="ok", keypoints=len(current[0]))
        nodes.append(key)
        for other, prior, prior_size, prior_group, prior_shape, outlines in active:
            if group != prior_group:
                different_groups += 1
                continue
            pair = {"images": [other, key]}
            if outlines is not None and "contours" in record:
                pair["layout"] = contours.compare(outlines, record["contours"])
            if compare_shapes:
                pair["silhouette"] = detail.compare_silhouettes(prior_shape, shape)
            try:
                matches = _compare(prior, current, norm)
                points = matches.pop("points", None)
                pair.update(matches)
                if points is not None:
                    pair.update(_geometry(*points, (prior_size, size)))
            except (cv2.error, np.linalg.LinAlgError):
                pair.update(status="error", reason="geometry_or_matching_error")
                failed = True
            total_points += len(pair.get("inlier_xyxy", []))
            check_points(total_points)
            pairs.append(pair)
        active.append((key, current, size, group, shape, record.get("contours")))
    possible = len(nodes) * (len(nodes) - 1) // 2
    errors = sum(p["status"] == "error" for p in pairs)
    coverage = {"upper_bound": upper, "possible": possible, "evaluated": len(pairs) - errors,
                "errors": errors, "not_evaluated": possible - len(pairs),
                "outside_window": possible - len(pairs) - different_groups,
                "different_groups_in_window": different_groups}
    report = {"coverage": coverage, "report_version": "1.0", "pipeline": "rea3d.vision.match",
              "software": {"rea3d": __version__, "opencv": cv2.__version__, "numpy": np.__version__},
              "settings": {"detector": detector, "max_side": max_side, "window": window,
                           "feature_limit": LIMIT, "ratio": RATIO, "min_inlier_fraction": MIN_FRACTION,
                           "min_support_area_fraction": MIN_AREA},
              "images": images, "pairs": pairs, "graph": _graph(nodes, pairs),
              "incomplete": failed or len(nodes) < 2,
              "limitations": ["Candidate links can follow the background.",
                              "Hull coverage is not physical overlap, depth or precision."]}
    if detector == "detail":
        report["settings"]["detail"] = detail.settings()
        if any("contours" in image for image in images):
            report["settings"]["contours"] = {"limit": contours.LIMIT, "min_span_px": contours.MIN_SPAN,
                                              "tolerance": contours.TOLERANCE,
                                              "min_fraction": contours.MIN_FRACTION}
            report["limitations"].append("Similar 2D layouts do not confirm components or geometry.")
        if compare_shapes:
            report["limitations"].append("Silhouette IoU describes selected shapes only, never point support.")
        report["limitations"].append("Local contrast may amplify noise, compression and reflections.")
    if regions:
        report["settings"]["regions_version"] = selection["version"]
        report["settings"]["manual_only"] = selection["manual_only"]
        report["unlocalized"] = sum(r.get("region") in ("empty", "unlocalized") for r in images)
        if detector == "detail":
            report["limitations"].append("Interior filtering can remove useful thin features.")
        else:
            report["limitations"].append("Masks constrain keypoint centers only. Inspect the original photos.")
    with private_file(output / "match-report.json") as handle:
        json.dump(report, handle, ensure_ascii=False, allow_nan=False, indent=2)
        handle.write("\n")
    return report
