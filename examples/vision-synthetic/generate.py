"""Generate synthetic image fixtures, not photographs of a physical object."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
image = Image.new("RGB", (320, 240), "white")
ImageDraw.Draw(image).rectangle((80, 60, 239, 179), fill="black")
image.save(args.output / "sharp.png")
image.filter(ImageFilter.GaussianBlur(5)).save(args.output / "blurred.png")
print(f"Synthetic fixtures written to {args.output}")
