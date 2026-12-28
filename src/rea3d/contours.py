"""Auxiliary image-plane shape proposals. No point matches or graph edges."""
from itertools import combinations
from math import ceil

import cv2
import numpy as np

LIMIT = 10
MIN_SPAN = 24
TOLERANCE = 0.04
MIN_FRACTION = 0.60


def _classify(contour, area):
    perimeter = cv2.arcLength(contour, True)
    if perimeter == 0 or area < .89 * cv2.contourArea(cv2.convexHull(contour)):
        return None
    center, sides, _ = cv2.minAreaRect(contour)
    if min(sides) < 10:
        return None
    aspect = min(sides) / max(sides)
    polygon = cv2.approxPolyDP(contour, .035 * perimeter, True)
    fill = area / (sides[0] * sides[1])
    if len(polygon) == 4 and fill >= .87:
        kind = "rectangle"
    elif len(polygon) >= 5 and .68 <= fill <= .87 and aspect >= .44:
        # Reject polygons with corners far from the fitted ellipse.
        center, axes, angle = cv2.fitEllipse(contour)
        if min(axes) < 9:
            return None
        theta = np.deg2rad(angle)
        c, s = np.cos(theta), np.sin(theta)
        local = (contour[:, 0] - center) @ np.array([[c, -s], [s, c]])
        radii = np.linalg.norm(2 * local / axes, axis=1)
        if np.mean(np.abs(radii - 1)) > .065:
            return None
        kind = "ellipse"
    else:
        return None
    outline = cv2.approxPolyDP(contour, .009 * perimeter, True)[:, 0].tolist()
    if not 4 <= len(outline) <= 48:
        return None
    if not np.isfinite(center).all():
        return None
    return dict(kind=kind, center=list(center), area=area, aspect=aspect, outline=outline)


def extract(rgb, mask):
    """Use image edges well inside the selection. Never trace the mask itself."""
    if mask is None or not mask.any():
        return []
    interior = cv2.erode(mask, np.ones((11, 11), np.uint8),
                         borderType=cv2.BORDER_CONSTANT, borderValue=0)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gray[mask == 0] = 0
    smooth = cv2.GaussianBlur(gray, (5, 5), 1.1)
    edges = cv2.Canny(smooth, 14, 36, L2gradient=True)
    edges[interior == 0] = 0
    # Inner edges remain detectable even inside a larger outline.
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    ranked = sorted(((cv2.contourArea(c), c) for c in contours if len(c) >= 4),
                    key=lambda row: -row[0])
    result = []
    for area, contour in ranked[:256]:
        if area < 80 or len(result) == LIMIT:
            break
        if len(contour) > 2048:
            continue
        item = _classify(contour, area)
        if item is None:
            continue
        x, y = item["center"]
        # Suppress the other side of a rim and concentric duplicates.
        if any((x-a["center"][0])**2 + (y-a["center"][1])**2 <= max(16, .03*area)
               for a in result):
            continue
        result.append(item)
    return result


def _arrays(items):
    centers = np.array([complex(*item["center"]) for item in items])
    return (centers, np.array([i["kind"] for i in items]),
            np.sqrt([i["area"] for i in items]), np.array([i["aspect"] for i in items]))


def compare(first, second):
    """Find distinct layouts supported by at least three non-collinear centers."""
    if min(len(first), len(second)) < 3:
        return dict(status="insufficient", links=[])
    a, kind_a, size_a, aspect_a = _arrays(first)
    b, kind_b, size_b, aspect_b = _arrays(second)
    compatible = ((kind_a[:, None] == kind_b) &
                  (np.abs(aspect_a[:, None] - aspect_b) <= .19))
    ratios = size_b / size_a[:, None]
    # Two anchors determine a direct similarity (translation, rotation, scale).
    # Use a long baseline, then require additional support away from that line.
    best = set()
    # Do not cherry-pick a tiny triangle out of many unrelated features.
    count = max(3, ceil(MIN_FRACTION * min(len(a), len(b))))
    for i, j in combinations(range(len(a)), 2):
        delta = a[j] - a[i]
        if abs(delta) < MIN_SPAN:
            continue
        relative = (a - a[i]) / delta
        support = (np.abs(relative.imag) >= .12) & (np.abs(relative) <= 1.01) & (np.abs(relative-1) <= 1.01)
        if not support.any():
            continue
        left, right = np.nonzero(compatible[i, :, None] & compatible[j, None, :])
        span = b[right] - b[left]
        scale = np.abs(span / delta)
        valid = np.abs(span) >= MIN_SPAN
        for index, targets in ((i, left), (j, right)):
            valid &= (scale >= .76 * ratios[index, targets]) & (scale <= 1.32 * ratios[index, targets])
        if not valid.any():
            continue
        projection = b[left[valid], None] + span[valid, None] * relative
        errors = np.abs(projection[:, :, None] - b)
        ratio = scale[valid, None, None] / ratios
        allowed = compatible & (ratio >= .76) & (ratio <= 1.32)
        errors[~allowed] = np.inf
        nearest = errors.argmin(axis=2)
        reverse = errors.argmin(axis=1)
        mutual = np.take_along_axis(reverse, nearest, axis=1) == np.arange(len(a))
        good = mutual & (errors.min(axis=2) <= TOLERANCE * np.abs(span[valid, None]))
        for idx in np.flatnonzero((good.sum(axis=1) >= count) & (good & support).any(axis=1)):
            links = tuple((int(k), int(nearest[idx, k])) for k in np.flatnonzero(good[idx]))
            if len(links) == 3 and min(len(a), len(b)) > 3:
                indices = [k for k, _ in links]
                groups = (size_a[indices], size_b[[k for _, k in links]])
                if len(set(kind_a[indices])) == 1 and any(max(g) < 1.25 * min(g) for g in groups):
                    continue
            if len(links) > count:
                best.clear()
                count = len(links)
            if len(links) == count:
                best.add(links)
    if len(best) != 1:
        return dict(status="ambiguous" if best else "inconsistent", links=[])
    return dict(status="similar", links=[list(link) for link in best.pop()])
