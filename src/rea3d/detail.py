"""Low-contrast SIFT on a locally normalized, mask-aware luminance image."""
import cv2
import numpy as np

RADIUS = 12
GAIN_LIMIT = 8.0
CONTRAST = 0.02
MARGIN = 5.5
MIN_MARGIN = 10


def normalized(rgb, mask):
    """Remove slow illumination changes without using the excluded background."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    active = np.ones_like(gray) if mask is None else (mask != 0).astype(np.float32)
    gray *= active
    side = 2 * RADIUS + 1

    def total(array):
        return cv2.boxFilter(array, -1, (side, side), normalize=False)

    count = np.maximum(total(active), 1)
    mean = total(gray) / count
    variance = np.maximum(total(gray * gray) / count - mean * mean, 0)
    gain = 40 / np.sqrt(variance + (40 / GAIN_LIMIT)**2)
    result = np.clip(128 + (gray - mean) * gain * active, 0, 255)
    return np.rint(result).astype(np.uint8)


def extract(rgb, detector, mask, limit):
    """Filter out descriptors whose scale puts their neighbourhood near a cut."""
    h, w = rgb.shape[:2]
    empty = (np.empty((0, 2), np.float32), None)
    if min(h, w) < 32 or (mask is not None and not mask.any()):
        return empty, {"status": "no_interior", "border_filtered": 0}
    gray = normalized(rgb, mask)
    clearance = None
    if mask is not None:
        padded = np.pad(mask, 1)
        clearance = cv2.distanceTransform(padded, cv2.DIST_L2, 5)[1:-1, 1:-1]
        if clearance.max() < MIN_MARGIN:
            return empty, {"status": "no_interior", "border_filtered": 0}
    keys = detector.detect(gray, mask)
    kept = []
    rejected = 0
    for key in keys:
        x, y = key.pt
        distance = min(x, y, w-1-x, h-1-y)
        if clearance is not None:
            distance = min(distance, clearance[round(y), round(x)])
        if distance < max(MIN_MARGIN, MARGIN * key.size):
            rejected += 1
        else:
            kept.append(key)
    # Apply the output budget after removing boundary responses.
    kept.sort(key=lambda k: -k.response)
    if not kept:
        return empty, {"status": "no_detail", "border_filtered": rejected}
    keys, descriptors = detector.compute(gray, kept[:limit])
    points = np.asarray([k.pt for k in keys], np.float32).reshape(-1, 2)
    return (points, descriptors), {
        "status": "sparse" if len(points) < 12 else "extracted",
        "border_filtered": rejected,
    }


def settings():
    return {"method": "local_sift", "radius_px": RADIUS, "max_gain": GAIN_LIMIT,
            "sift_contrast": CONTRAST, "margin_factor": MARGIN, "min_margin_px": MIN_MARGIN,
            "clahe": False}


def silhouette(mask):
    """Preserve aspect ratio, holes and orientation on a small centred grid."""
    if mask is None or not mask.any():
        return None
    x, y, w, h = cv2.boundingRect(mask)
    cropped = mask[y:y+h, x:x+w]
    if min(w, h) < 8 or np.count_nonzero(cropped) < 64:
        return None
    if np.count_nonzero(cropped) == w * h:
        # A filled target rectangle alone is not a useful contour.
        return None
    width, height = [max(1, round(128 * n / max(w, h))) for n in (w, h)]
    patch = cv2.resize(cropped, (width, height), interpolation=cv2.INTER_AREA)
    shape = patch >= 128
    return shape if shape.any() else None


def _center(shape):
    # Centre after rotation to avoid shifting odd-sized patches by one cell.
    height, width = shape.shape
    left, top = (128-width)//2, (128-height)//2
    grid = np.zeros((128, 128), bool)
    grid[top:top+height, left:left+width] = shape
    return grid


def compare_silhouettes(first, second):
    """Descriptive only. Never generate point matches or change graph edges."""
    if first is None or second is None:
        return None
    first = _center(first)
    scores = []
    for turn in range(4):
        rotated = _center(np.rot90(second, turn))
        scores.append(int((first & rotated).sum()) / int((first | rotated).sum()))
    return {"iou_by_quarter_turn": scores, "best_iou": max(scores)}
