"""Three views of a textured plane, partial occlusion and a negative control."""
import argparse
import hashlib
from itertools import combinations
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def generate(root):
    photos = root / "photos"
    photos.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(761)
    plane = np.full((720, 960), 184, np.uint8)
    for _ in range(630):
        x, y = rng.integers([40, 40], [920, 680])
        cv2.circle(plane, (int(x), int(y)), int(rng.integers(4, 16)), int(rng.integers(20, 140)), -1)
    items = {}
    for i in range(4):
        matrix = np.array([[1-.023*i, -.044*i, 32*i], [.029*i, 1-.032*i, 13*i],
                           [.000021*i, -.000009*i, 1]])
        frame = cv2.warpPerspective(plane, matrix, (960, 720), borderValue=184)
        cut = []
        if i == 2:
            frame = (frame * .73).astype(np.uint8)
            frame[180:540, :288] = 57
            cut = [[0, .25, .30, .75]]
        if i == 3:
            frame = rng.integers(0, 256, frame.shape, dtype=np.uint8)
        path = photos / f"{i}.png"
        Image.fromarray(frame).save(path)
        items[path.name] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                target=[.04, .04, .96, .96], exclude=cut, group="",
                                clahe=False, allow_auto=False, mask=None, method="border")
    labels = [dict(images=[a, b], overlap="3.png" not in (a, b)) for a, b in combinations(items, 2)]
    (root / "pairs.json").write_text(json.dumps(dict(version=1, pairs=labels)))
    (root / "regions.json").write_text(json.dumps(dict(version=2, manual_only=True, images=items)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    generate(parser.parse_args().directory)
