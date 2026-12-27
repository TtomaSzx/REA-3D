"""Box-guided local pixel proposals and an offline, explicit review step."""
import base64
from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import __version__
from .adaptive import _pack, load_regions, region_mask
from .outputs import check_batch, check_previews, private_dir, private_file, write_private
from .vision import _inputs, analyze_image


def propose(rgb, allowed):
    """Outside the reviewed boxes is known background. No assumed centre pixel."""
    count = int(allowed.sum())
    if min(allowed.shape) < 8 or count < 16 or allowed.size - count < 16:
        return None, "insufficient_samples"
    # Learn the background near the object rather than across the whole room.
    x, y, w, h = cv2.boundingRect(allowed.astype(np.uint8))
    pad = max(10, round(max(w, h) * .18))
    roi = np.s_[max(0, y-pad):y+h+pad, max(0, x-pad):x+w+pad]
    rgb = rgb[roi]
    if np.ptp(rgb, axis=(0, 1)).max() < 4:
        return None, "low_contrast"
    labels = np.where(allowed[roi], cv2.GC_PR_FGD, cv2.GC_BGD).astype(np.uint8)
    try:
        cv2.setRNGSeed(571)
        cv2.grabCut(rgb, labels, None, None, None, 3, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return None, "grabcut_failed"
    candidate = np.zeros_like(allowed)
    candidate[roi] = allowed[roi] & ((labels & 1) != 0)
    if candidate.sum() < 16:
        return None, "insufficient_foreground"
    # A long run on the edge often indicates a selection clipped by the box.
    patch = candidate[y:y+h, x:x+w]
    edges = (patch[0], patch[-1], patch[:, 0], patch[:, -1])
    if candidate.sum() >= .98 * count or max(edge.mean() for edge in edges) > .25:
        return candidate, "check_box"
    return candidate, "review"


def segment(source, output, regions):
    source, output = Path(source), Path(output)
    paths, root = _inputs(source)
    check_batch(len(paths))
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError("Escolha uma saída nova fora da pasta de fotos.")
    selection = load_regions(regions, {p.relative_to(root).as_posix() for p in paths})
    if selection["version"] not in (1, 2):
        raise ValueError("Use as marcações originais do editor de caixas.")
    previews, rows, seen = [], [], set()
    total = 0
    private_dir(output)
    for index, path in enumerate(paths, 1):
        name = path.relative_to(root).as_posix()
        try:
            details, _, rgb = analyze_image(path, "none", 35, 1024)
        except (OSError, ValueError, SyntaxError, OverflowError, KeyError, TypeError,
                IndexError, Image.DecompressionBombError) as exc:
            raise ValueError(f"Falha na leitura de {name}. Confira a foto.") from exc
        digest = details["sha256"]
        if digest in seen:
            rows.append(dict(path=name, status="duplicate"))
            continue
        seen.add(digest)
        item = selection["images"].get(name)
        if not item or item["sha256"] != digest or not item["target"]:
            raise ValueError(f"Foto alterada ou sem caixa verde revisada em {name}.")
        size = details["analysis_size_px"]
        area, _ = region_mask(size, None, item, True)
        allowed = area != 0
        if not allowed.any():
            raise ValueError(f"Área vazia em {name}. Revise as exclusões.")
        candidate, reason = propose(rgb, allowed)
        row = dict(path=name, sha256=digest, analysis_size_px=size, reason=reason,
                   status="manual" if candidate is None else "candidate")
        if candidate is not None:
            row["png"] = f"proposal-{index:04d}.png"
            row["fraction_of_allowed"] = float(candidate.sum()/allowed.sum())
            with private_file(output / row["png"], binary=True) as stream:
                Image.fromarray(candidate.astype(np.uint8)*255).save(stream, format="PNG")
        else:
            candidate = np.zeros_like(allowed)
        rows.append(row)
        item.update(mask=_pack(candidate), method="guided", reviewed=False, allow_auto=False)
        buf = BytesIO()
        Image.fromarray(rgb).save(buf, format="JPEG", quality=90)
        src = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        limit = _pack(allowed)["bits"]
        total += len(src) + len(limit) + len(item["mask"]["bits"])
        check_previews(total)
        previews.append(dict(path=name, src=src, limit=limit, reason=reason))
    if len(previews) != len(selection["images"]):
        raise ValueError("Use uma marcação por foto única.")
    selection = dict(version=3, manual_only=True, images=selection["images"])
    report = dict(pipeline="rea3d.vision.segment", software=__version__, opencv=cv2.__version__,
                  images=rows, unique=len(previews), candidates=sum(r["status"] == "candidate" for r in rows))
    template = files("rea3d").joinpath("pixels.html").read_text(encoding="utf8")
    payload = json.dumps([selection, previews]).replace("<", r"\u003c")
    write_private(output / "pixels.html", template.replace("__DATA__", payload))
    write_private(output / "segment-report.json", json.dumps(report, indent=2, ensure_ascii=False))
    return report
