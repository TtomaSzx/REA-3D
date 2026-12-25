"""Create two views of a synthetic textured plane and one unrelated image."""
import argparse
import cv2
import numpy as np
from PIL import Image


def texture(seed):
    rng = np.random.default_rng(seed)
    image = np.full((480, 640), 235, np.uint8)
    for _ in range(400):
        x, y = rng.integers([15, 15], [625, 465])
        cv2.circle(image, (int(x), int(y)), int(rng.integers(2, 14)),
                   int(rng.integers(0, 200)), -1)
    return image


if __name__ == "__main__":
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    dest = parser.parse_args().directory
    dest.mkdir(parents=True, exist_ok=False)
    plane = texture(1234)
    matrix = np.array([[0.94, -0.08, 45], [0.05, 0.93, 18], [0.0001, 0.00004, 1]])
    view = cv2.warpPerspective(plane, matrix, (640, 480), borderValue=235)
    for name, image in (("a", plane), ("b", view), ("c", texture(6789))):
        Image.fromarray(image).save(dest / f"{name}.png")
