"""Pixel selection must survive the transition from review to matching."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from rea3d.adaptive import _pack, adapt, load_regions, region_mask
from rea3d.cli import main
from rea3d.evaluation import evaluate
from rea3d.matching import match_directory
from rea3d.segmentation import propose, segment


class Pixels(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.photos = self.root / "photos"
        self.photos.mkdir()
        self.out = self.root / "seg"
        self.boxes = self.root / "boxes.json"
        self.file = self.root / "reviewed.json"
        self.truth = self.root / "truth"
        self.truth.mkdir()
        y, x = np.indices((143, 191))
        for i in range(2):
            d = (x-90-6*i)**2 + (y-70)**2
            ring = (d < 45**2) & (d > 19**2)
            bg = (150 + x//4 + 32*((y//7+x//5)%2))//(i+1)
            Image.fromarray(np.where(ring, 15, bg).astype("uint8")).save(self.photos/f"{i}.png")
            Image.fromarray(ring.astype("uint8")*255).save(self.truth/f"{i}.png.png")
        adapt(self.photos, self.root/"plan")
        self.data = json.loads((self.root/"plan/regions.json").read_bytes())
        for item in self.data["images"].values():
            item.update(target=[.12, .07, .87, .91], exclude=[[.43,.46,.54,.55]])
        self.boxes.write_text(json.dumps(self.data))

    def review(self):
        report = segment(self.photos, self.out, self.boxes)
        self.assertEqual(report["candidates"], 2)
        self.data.update(version=3, manual_only=True)
        for row in report["images"]:
            with Image.open(self.out/row["png"]) as img:
                pixels = np.asarray(img) == 255
            self.assertFalse(pixels[70, 89])
            self.data["images"][row["path"]].update(mask=_pack(pixels), reviewed=True,
                                                    allow_auto=False, method="guided")
        self.file.write_text(json.dumps(self.data))

    def test_ring_under_two_light_levels(self):
        self.review()
        report = evaluate(self.photos, self.root/"evaluation", self.file, truth_masks=self.truth)
        self.assertEqual(report["selection"], "reviewed_pixels")
        self.assertGreater(report["segmentation"]["mean_iou"], .98)
        for size in (100, 1024):
            result = match_directory(self.photos, self.root/str(size), max_side=size, regions=self.file)
            for row in result["images"]:
                self.assertEqual(row["region"], "pixels")
                self.assertLess(row["active_fraction"], .25)
                self.assertNotIn("mask", row["selection"])
        if os.name == "posix":
            for path in (self.out, *self.out.iterdir()):
                self.assertEqual(path.stat().st_mode & 0o077, 0)

    def test_unreviewed_empty_invalid_and_escaping(self):
        self.review()
        item = self.data["images"]["0.png"]
        invalid = (dict(reviewed=False), dict(reviewed=1), dict(mask=None),
                   dict(mask={"bits": "!!", "width": 8, "height": 8}),
                   dict(mask=_pack(np.zeros((143,191), bool))),
                   dict(mask=_pack(np.ones((143,191), bool))))
        for patch in invalid:
            with self.subTest(patch=list(patch)), self.assertRaises(ValueError):
                self.data["images"]["0.png"] = {**item, **patch}
                self.file.write_text(json.dumps(self.data))
                load_regions(self.file, set(self.data["images"]))

    def test_manual_fallback_without_photo_detail(self):
        rgb = np.full((85,100,3), 127, np.uint8)
        area = np.ones(rgb.shape[:2], bool)
        self.assertEqual(propose(rgb, area), (None, "insufficient_samples"))
        area[0] = False
        self.assertEqual(propose(rgb, area), (None, "low_contrast"))

    def test_refuse_changed_missing_and_empty(self):
        with self.assertRaises(ValueError):
            segment(self.photos, self.out, self.root/"plan/regions.json")
        self.data["images"]["0.png"]["exclude"] = [[0,0,1,1]]
        self.boxes.write_text(json.dumps(self.data))
        with self.assertRaisesRegex(ValueError, "vazia"):
            segment(self.photos, self.root/"empty", self.boxes)
        Image.new("RGB", (128,128)).save(self.photos/"0.png")
        with self.assertRaisesRegex(ValueError, "alterada"):
            segment(self.photos, self.root/"changed", self.boxes)

    def test_cli_exclusive_output_and_duplicate(self):
        (self.photos/"copy.png").write_bytes((self.photos/"0.png").read_bytes())
        args = ["vision", "segment", str(self.photos), "--regions", str(self.boxes), "--output"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(args+[str(self.photos/"out")]), 1)
            self.assertEqual(main(args+[str(self.out)]), 0)
            self.assertEqual(main(args+[str(self.out)]), 1)
        report = json.loads((self.out/"segment-report.json").read_bytes())
        self.assertEqual(report["unique"], 2)
        self.assertEqual(report["images"][-1]["status"], "duplicate")
        self.assertNotIn("base64", str(report))

    def test_exclusions_cannot_return_when_resized(self):
        item = self.data["images"]["0.png"]
        item.update(method="guided", mask=_pack(np.ones((19,23), bool)))
        mask, method = region_mask((321,267), None, item, True)
        self.assertEqual(method, "pixels")
        self.assertFalse(mask[130, 158])
        self.assertFalse(mask[5, 5])
        self.assertTrue(mask[65, 70])
