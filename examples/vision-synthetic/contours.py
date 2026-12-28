"""A smooth plate, a rotated view, changed layout, and an occlusion."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def generate(root):
    photos = root / "photos"
    photos.mkdir(parents=True, exist_ok=False)
    images = {}
    for i in range(4):
        frame = np.full((400, 480), 74, np.uint8)
        cv2.circle(frame, (135, 111), 24, 25, -1)
        cv2.circle(frame, (317, 133), 15, 26, -1)
        cv2.rectangle(frame, (116, 252), (191, 289), 145, -1)
        cv2.ellipse(frame, (343, 255) if i != 2 else (240, 196),
                    (35, 21), 15, 0, 360, 17, -1)
        if i == 1:
            transform = cv2.getRotationMatrix2D((240, 200), 27, .84)
            frame = cv2.warpAffine(frame, transform, (480, 400), borderValue=74)
            frame += 22
        if i == 3:
            frame[180:] = 74
        # Unrelated shapes outside the selection.
        cv2.circle(frame, (23, 32), 14, 255, -1)
        path = photos / f"{i}.png"
        Image.fromarray(frame).save(path)
        images[path.name] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                 target=[.10, .05, .90, .95], exclude=[], group="",
                                 clahe=False, allow_auto=False, mask=None, method="border")
    (root / "regions.json").write_text(json.dumps(dict(version=2, manual_only=True, images=images)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    generate(parser.parse_args().directory)
