"""Two dim views with a known shift, one unrelated surface and one blank."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def generate(root):
    photos = root / "photos"
    photos.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(605)
    h, w = 360, 480
    y, x = np.indices((h, w))
    background = rng.integers(60, 235, (h, w), dtype=np.uint8)

    def texture():
        noise = rng.standard_normal((220, 320)).astype(np.float32)
        smooth = cv2.GaussianBlur(noise, (9, 9), 1.6)
        return np.clip(smooth / smooth.std(), -2.5, 2.5)

    first = texture()
    images = {}
    for i, surface in enumerate((first, first, texture(), np.zeros_like(first))):
        dx, dy = (21, 13) if i == 1 else (0, 0)
        left, top = 66 + dx, 56 + dy
        rect = np.s_[top:top+220, left:left+320]
        light = 20 + x/75 if i != 1 else 32 - y/45
        frame = background.copy()
        frame[rect] = np.rint(light[rect] + 2 * surface).astype(np.uint8)
        path = photos / f"{i}.png"
        Image.fromarray(frame).save(path)
        images[path.name] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                 target=[left/w, top/h, (left+320)/w, (top+220)/h],
                                 group="", exclude=[], clahe=False, allow_auto=False,
                                 mask=None, method="border")
    pairs = [dict(images=[a, b], overlap=(a, b) == ("0.png", "1.png"))
             for a, b in itertools.combinations(images, 2)]
    (root / "regions.json").write_text(json.dumps(dict(version=2, images=images, manual_only=True)))
    (root / "pairs.json").write_text(json.dumps(dict(version=1, pairs=pairs)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    generate(parser.parse_args().directory)
