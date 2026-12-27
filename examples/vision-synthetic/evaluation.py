"""Three synthetic views with known foreground, partial occlusion and fixed texture."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from rea3d.adaptive import adapt


def generate(root, plain=False):
    photos, masks = root / "photos", root / "truth"
    photos.mkdir(parents=True, exist_ok=False)
    masks.mkdir()
    rng = np.random.default_rng(571)
    background = rng.integers(0, 256, (400, 500), dtype=np.uint8)
    plane = rng.integers(0, 230, (240, 300), dtype=np.uint8)
    other = rng.integers(0, 230, plane.shape, dtype=np.uint8)
    if plain:
        background.fill(255)
    boxes = {}
    for i, (x, y, texture) in enumerate(((80, 60, plane), (105, 80, plane), (90, 75, other))):
        name = f"{i}.png"
        view = background.copy()
        view[y:y+240, x:x+300] = texture
        view[160:220, 220:270] = 90 + 50*i
        if i == 1:
            view //= 2
        Image.fromarray(view).save(photos / name)
        truth = np.zeros_like(view)
        truth[y:y+240, x:x+300] = 255
        truth[160:220, 220:270] = 0
        Image.fromarray(truth).save(masks / (name + ".png"))
        boxes[name] = [x/500, y/400, (x+300)/500, (y+240)/400]
    # Only the first two views share the foreground plane.
    labels = {"version": 1, "pairs": [
        {"images": ["0.png", "1.png"], "overlap": True},
        {"images": ["0.png", "2.png"], "overlap": False},
        {"images": ["1.png", "2.png"], "overlap": False},
    ]}
    (root / "pairs.json").write_text(json.dumps(labels, indent=2), encoding="utf8")
    adapt(photos, root / "plan")
    regions = json.loads((root / "plan/regions.json").read_bytes())
    for name, item in regions["images"].items():
        item.update(target=boxes[name], exclude=[[.44, .4, .54, .55]], clahe=False)
    (root / "regions.json").write_text(json.dumps(regions), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--plain", action="store_true", help="use a smooth background")
    args = parser.parse_args()
    dest = args.directory
    dest.mkdir(parents=True, exist_ok=False)
    generate(dest, args.plain)
