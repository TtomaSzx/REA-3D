"""Local, evidence-first photo inspection. No camera calibration or 3D reconstruction."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, __version__ as pillow_version

from .outputs import private_dir, private_file
from rea3d import __version__

REPORT_VERSION = "1.0"
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}
MAX_BYTES = 100 * 1024 * 1024
MAX_PIXELS = 50_000_000
CAMERA_FIELDS = {33434: "exposure_seconds", 33437: "f_number",
                 34855: "iso", 37386: "focal_length_mm",
                 41989: "focal_length_35mm_equivalent_mm"}


def _numeric_metadata(value):
    try:
        if isinstance(value, (str, bytes, bool)):
            return None
        value = float(value)
        return value if math.isfinite(value) and value > 0 else None
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        return None


def _camera_metadata(image):
    """Allowlist non-identifying optical metadata; never export raw EXIF."""
    exif = image.getexif()
    try:
        sub = exif.get_ifd(34665)  # EXIF IFD
    except (TypeError, ValueError, KeyError, OSError, SyntaxError):
        sub = {}
    result = {}
    for tag, name in CAMERA_FIELDS.items():
        value = _numeric_metadata(sub.get(tag, exif.get(tag)))
        if value is not None:
            result[name] = value
    return result


def _quality(rgb):
    # Pillow L conversion; sampling resolution is recorded in the report.
    gray = np.asarray(Image.fromarray(rgb).convert("L"), dtype=np.float32)
    if min(gray.shape) >= 3:
        laplacian = (gray[:-2, 1:-1] + gray[2:, 1:-1] +
                     gray[1:-1, :-2] + gray[1:-1, 2:] - 4 * gray[1:-1, 1:-1])
        sharpness = float(laplacian.var())
    else:
        sharpness = None
    return {
        "mean_luminance_0_255": float(gray.mean()),
        "luminance_stddev": float(gray.std()),
        "dark_pixel_fraction_le_5": float(np.mean(gray <= 5)),
        "bright_pixel_fraction_ge_250": float(np.mean(gray >= 250)),
        "laplacian_variance": sharpness,
    }


def _border_mask(rgb, threshold):
    h, w = rgb.shape[:2]
    if min(h, w) < 16:
        return None, {"reason": "image_too_small"}
    band = max(1, round(min(h, w) * 0.04))
    border = np.ones((h, w), dtype=bool)
    border[band:-band, band:-band] = False
    colors = rgb.astype(np.int16)
    background = np.median(colors[border], axis=0)
    distance = np.max(np.abs(colors - background), axis=2)
    spread = float(np.quantile(distance[border], 0.95))
    foreground = distance > threshold
    fraction = float(np.mean(foreground))
    edge_fraction = float(np.mean(foreground[border]))
    details = {"threshold_rgb_max_channel": threshold, "border_p95_distance": spread,
               "foreground_fraction": fraction, "border_foreground_fraction": edge_fraction}
    if spread > threshold / 2 or edge_fraction > 0.03:
        return None, {**details, "reason": "border_background_not_uniform"}
    if not 0.005 <= fraction <= 0.85:
        return None, {**details, "reason": "foreground_area_outside_heuristic_range"}
    return foreground, details


def _mask(sample, rgb, mode, threshold, has_transparency):
    if mode == "none":
        return None, {"status": "not_requested"}
    if mode == "alpha":
        if not has_transparency:
            return None, {"status": "rejected", "method": "alpha", "reason": "no_transparency"}
        alpha = np.asarray(sample.getchannel("A"))
        candidate = alpha > 127
        fraction = float(np.mean(candidate))
        details = {"foreground_fraction": fraction, "alpha_threshold": 127}
        if not 0 < fraction < 1:
            candidate = None
            details["reason"] = "empty_or_full_mask"
    elif has_transparency:
        return None, {"status": "rejected", "method": "border", "reason": "use_alpha_for_transparent_image"}
    else:
        candidate, details = _border_mask(rgb, threshold)
    return candidate, {"status": "candidate" if candidate is not None else "rejected",
                       "method": mode, **details}


def _gradient_mask(rgb, threshold):
    """Model smooth changes in background RGB, only if the perimeter fits."""
    h, w = rgb.shape[:2]
    band = max(1, round(min(h, w) * .04))
    rim = np.ones((h, w), dtype=bool)
    rim[band:-band, band:-band] = False
    y, x = np.nonzero(rim)
    # Fit on a bounded subsample and check residuals on the entire perimeter.
    step = max(1, len(x) // 4096)
    u, v = x[::step], y[::step]
    design = np.column_stack((u / (w - 1), v / (h - 1), np.ones(len(u))))
    plane, _, rank, _ = np.linalg.lstsq(design, rgb[v, u], rcond=None)
    if rank < 3:
        return None, {"reason": "underdetermined_background"}
    a, b, c = plane.astype(np.float32)
    predicted = (np.linspace(0, 1, w, dtype=np.float32)[None, :, None] * a
                 + np.linspace(0, 1, h, dtype=np.float32)[:, None, None] * b + c)
    residual = np.abs(rgb - predicted).max(axis=2)
    spread = float(np.quantile(residual[rim], .95))
    candidate = residual > threshold
    fraction = float(candidate.mean())
    info = {"threshold_rgb_max_channel": threshold, "residual_p95": spread,
            "foreground_fraction": fraction}
    if spread > threshold / 2 or candidate[rim].mean() > .01:
        return None, {**info, "reason": "complex_border"}
    if not .005 <= fraction <= .85:
        return None, {**info, "reason": "foreground_area_outside_heuristic_range"}
    return candidate, info


def _propose_foreground(rgb):
    """A centered initialization is a weak prior. Always require human review."""
    import cv2
    h, w = rgb.shape[:2]
    scale = min(1., 320 / max(h, w))
    sh, sw = round(h * scale), round(w * scale)
    if min(sh, sw) < 32:
        return None
    sample = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)
    dx, dy = max(2, sw // 25), max(2, sh // 25)
    segmentation = np.zeros((sh, sw), np.uint8)
    try:
        cv2.grabCut(sample, segmentation, (dx, dy, sw - 2*dx, sh - 2*dy),
                    None, None, 3, cv2.GC_INIT_WITH_RECT)
    except cv2.error:
        return None
    region = (segmentation & 1)
    if not .01 <= region.mean() <= .8:
        return None
    return cv2.resize(region, (w, h), interpolation=cv2.INTER_NEAREST).astype(bool)


def _adaptive_mask(sample, rgb, threshold, transparent):
    mode = "alpha" if transparent else "border"
    candidate, info = _mask(sample, rgb, mode, threshold, transparent)
    if info.get("reason") == "border_background_not_uniform":
        candidate, meta = _gradient_mask(rgb, threshold)
        info = {"method": "gradient", "status": "candidate" if candidate is not None else "rejected",
                "initial_border_p95": info["border_p95_distance"], **meta}
    if candidate is None and info.get("reason") == "complex_border":
        candidate = _propose_foreground(rgb)
        if candidate is not None:
            info = {"method": "grabcut", "status": "candidate", "foreground_fraction": float(candidate.mean()),
                    "background_test": info}
    if candidate is not None:
        import cv2
        # Distinct islands may be parts of the same object. Never discard one silently.
        _, _, stats, _ = cv2.connectedComponentsWithStats(candidate.astype(np.uint8))
        sizes = stats[1:, cv2.CC_STAT_AREA]
        info["substantial_components"] = int(np.count_nonzero(sizes >= max(1, .05 * sizes.sum())))
        info["touches_frame"] = bool(candidate[[0, -1], :].any() or candidate[:, [0, -1]].any())
    return candidate, info


def inspect_photo(path, mask_mode="none", threshold=35, max_side=1024):
    """Return computed metadata and optionally a candidate mask at analysis resolution."""
    details, candidate, _ = analyze_image(path, mask_mode, threshold, max_side)
    return details, candidate


def analyze_image(path, mask_mode, threshold, max_side):
    """Return inspection results and the same oriented RGB sample for matching."""
    with path.open("rb") as stream:
        if path.stat().st_size > MAX_BYTES:
            raise ValueError("image exceeds file size limit")
        digest = hashlib.sha256()
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
        stream.seek(0)
        with Image.open(stream) as original:
            if original.width * original.height > MAX_PIXELS:
                raise ValueError("image exceeds pixel limit")
            if getattr(original, "n_frames", 1) != 1:
                raise ValueError("multi-frame image not supported")
            camera = _camera_metadata(original)
            orientation = original.getexif().get(274)
            raw_size = list(original.size)
            image_format = original.format
            image = ImageOps.exif_transpose(original)
            oriented_size = list(image.size)
            rgba = image.convert("RGBA")
            rgba.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            has_transparency = rgba.getchannel("A").getextrema()[0] < 255
            composite = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            composite.alpha_composite(rgba)
            rgb = np.asarray(composite.convert("RGB"))
            if mask_mode == "auto":
                mask_mode = "alpha" if has_transparency else "border"
            if mask_mode == "adaptive":
                candidate, mask = _adaptive_mask(rgba, rgb, threshold, has_transparency)
            else:
                candidate, mask = _mask(rgba, rgb, mask_mode, threshold, has_transparency)
            return {
                "sha256": digest.hexdigest(), "format": image_format,
                "raw_size_px": raw_size, "oriented_size_px": oriented_size,
                "analysis_size_px": list(rgba.size),
                "exif_orientation": orientation if type(orientation) is int and 1 <= orientation <= 8 else None,
                "camera": camera, "quality": _quality(rgb),
                "has_transparency": has_transparency,
                "mask": mask,
            }, candidate, rgb


def _inputs(source):
    if source.is_file():
        if source.is_symlink():
            raise ValueError("use the original image path instead of a symbolic link")
        if source.suffix.lower() not in EXTENSIONS:
            raise ValueError("unsupported image extension")
        return [source], source.parent
    if source.is_dir():
        paths = sorted(p for p in source.rglob("*")
                       if p.is_file() and not p.is_symlink() and p.suffix.lower() in EXTENSIONS)
        if not paths:
            raise ValueError("no supported images found")
        return paths, source
    raise ValueError("input must be an image file or directory")


def scan(source, output, mask_mode="none", threshold=35, max_side=1024):
    """Create a new output directory, never overwrite data or embed original photos."""
    if mask_mode not in ("none", "border", "alpha"):
        raise ValueError("invalid mask mode")
    if not 1 <= threshold <= 255 or not 64 <= max_side <= 2048:
        raise ValueError("threshold must be 1–255; max-side must be 64–2048")
    source, output = Path(source), Path(output)
    paths, root = _inputs(source)
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError("output directory must be outside the input image directory")
    private_dir(output)
    report = {"report_version": REPORT_VERSION, "pipeline": "rea3d.vision",
              "software": {"rea3d": __version__, "pillow": pillow_version, "numpy": np.__version__},
              "settings": {"mask": mask_mode, "threshold": threshold, "max_side_px": max_side},
              "limitations": [
                  "Quality metrics are descriptive, not accuracy or success probabilities.",
                  "Masks are unvalidated candidates at analysis resolution, not measured geometry.",
                  "No scale, camera calibration, pose estimation, feature matching or 3D reconstruction.",
                  "Only selected optical EXIF fields are recorded; no raw EXIF, GPS or original images.",
              ], "images": []}
    seen = {}
    for index, path in enumerate(paths, 1):
        identifier = f"photo-{index:04d}"
        record = {"id": identifier, "path": path.relative_to(root).as_posix()}
        try:
            details, candidate = inspect_photo(path, mask_mode, threshold, max_side)
            record.update(details)
            record["status"] = "ok"
            if record["sha256"] in seen:
                record["duplicate_of"] = seen[record["sha256"]]
            else:
                seen[record["sha256"]] = identifier
            if candidate is not None:
                mask_path = f"masks/{identifier}.png"
                private_dir(output / "masks", exist_ok=True)
                with private_file(output / mask_path, binary=True) as stream:
                    Image.fromarray(candidate.astype(np.uint8) * 255).save(stream, format="PNG")
                record["mask"]["path"] = mask_path
        except (OSError, ValueError, SyntaxError, OverflowError, TypeError, KeyError, IndexError, Image.DecompressionBombError) as exc:
            # Do not emit an absolute private path embedded in decoder exceptions.
            record = {**record, "status": "error", "error_type": type(exc).__name__,
                      "error": "Image could not be decoded or processed within supported limits."}
        report["images"].append(record)
    report["summary"] = {"total": len(paths),
                         "ok": sum(r["status"] == "ok" for r in report["images"]),
                         "errors": sum(r["status"] == "error" for r in report["images"]),
                         "candidate_masks": sum(r.get("mask", {}).get("status") == "candidate"
                                                and r["status"] == "ok" for r in report["images"])}
    with private_file(output / "vision-report.json") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    return report
