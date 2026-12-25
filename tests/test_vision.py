"""Deterministic synthetic fixtures, not physical accuracy benchmarks."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

try:
    from PIL import Image, ImageDraw, ImageFilter
    import numpy as np
except ImportError:
    Image = None
else:
    from rea3d.vision import inspect_photo, scan

from rea3d.cli import main


@unittest.skipIf(Image is None, "install the optional vision extra")
class VisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.captures = self.root / "captures"
        self.captures.mkdir()
        self.output = self.root / "artifacts"
        self.photo = self.captures / "object.png"
        self.image = Image.new("RGB", (160, 120), "white")
        ImageDraw.Draw(self.image).rectangle((40, 30, 119, 89), fill="black")
        self.image.save(self.photo)

    def test_actual_metrics_and_hash(self):
        data, mask = inspect_photo(self.photo)
        self.assertEqual(data["raw_size_px"], [160, 120])
        self.assertEqual(data["sha256"], hashlib.sha256(self.photo.read_bytes()).hexdigest())
        self.assertAlmostEqual(data["quality"]["dark_pixel_fraction_le_5"], 0.25)
        self.assertAlmostEqual(data["quality"]["bright_pixel_fraction_ge_250"], 0.75)
        self.assertGreater(data["quality"]["laplacian_variance"], 0)
        self.assertIsNone(mask)

    def test_border_mask_exact_synthetic_rectangle(self):
        report = scan(self.captures, self.output, mask_mode="border")
        entry = report["images"][0]
        self.assertEqual(entry["mask"]["status"], "candidate")
        self.assertEqual(report["summary"]["candidate_masks"], 1)
        self.assertAlmostEqual(entry["mask"]["foreground_fraction"], 0.25)
        with Image.open(self.output / entry["mask"]["path"]) as mask:
            actual = np.asarray(mask)
            expected = np.zeros((120, 160), dtype=np.uint8)
            expected[30:90, 40:120] = 255
            np.testing.assert_array_equal(actual, expected)
        self.assertEqual(json.loads((self.output / "vision-report.json").read_text()), report)

    def test_blur_metric_decreases_for_same_synthetic_scene(self):
        blurry = self.captures / "blur.png"
        self.image.filter(ImageFilter.GaussianBlur(3)).save(blurry)
        sharp, _ = inspect_photo(self.photo)
        blurred, _ = inspect_photo(blurry)
        self.assertGreater(sharp["quality"]["laplacian_variance"], blurred["quality"]["laplacian_variance"])

    def test_nonuniform_border_rejected(self):
        ImageDraw.Draw(self.image).rectangle((0, 0, 79, 119), fill="black")
        self.image.save(self.photo)
        result, mask = inspect_photo(self.photo, mask_mode="border")
        self.assertIsNone(mask)
        self.assertEqual(result["mask"]["status"], "rejected")

    def test_alpha_mask(self):
        image = Image.new("RGBA", (100, 80), (0, 0, 0, 0))
        ImageDraw.Draw(image).rectangle((25, 20, 74, 59), fill=(30, 150, 200, 255))
        image.save(self.photo)
        result, mask = inspect_photo(self.photo, mask_mode="alpha")
        self.assertEqual(result["mask"]["status"], "candidate")
        self.assertAlmostEqual(float(mask.mean()), 0.25)
        result, mask = inspect_photo(self.photo, mask_mode="border")
        self.assertIsNone(mask)
        self.assertEqual(result["mask"]["status"], "rejected")

    def test_exif_orientation_and_privacy(self):
        path = self.captures / "rotated.jpg"
        exif = Image.Exif()
        exif[274] = 6
        exif[271] = "Private camera make"
        exif[272] = "Private camera model"
        exif[36867] = "2026:01:01 01:02:03"
        exif[33434] = 0.01
        self.image.save(path, exif=exif)
        result, _ = inspect_photo(path, max_side=80)
        self.assertEqual(result["raw_size_px"], [160, 120])
        self.assertEqual(result["oriented_size_px"], [120, 160])
        self.assertEqual(result["analysis_size_px"], [60, 80])
        self.assertEqual(result["exif_orientation"], 6)
        self.assertAlmostEqual(result["camera"]["exposure_seconds"], 0.01)
        dumped = json.dumps(result)
        self.assertNotIn("Private camera", dumped)
        self.assertNotIn("2026:01:01", dumped)

    def test_duplicates_corrupt_and_cli_partial_report(self):
        shutil.copyfile(self.photo, self.captures / "z-copy.png")
        (self.captures / "broken.jpg").write_bytes(b"not an image")
        code = main(["vision", "scan", str(self.captures), "--output", str(self.output)])
        self.assertEqual(code, 1)
        report = json.loads((self.output / "vision-report.json").read_text())
        self.assertEqual(report["summary"], {"total": 3, "ok": 2, "errors": 1, "candidate_masks": 0})
        self.assertEqual(report["images"][2]["duplicate_of"], report["images"][1]["id"])
        self.assertNotIn(str(self.root), json.dumps(report))
        self.assertEqual(main(["vision", "scan", str(self.captures), "--output", str(self.output)]), 1)

    def test_scan_single_file_no_overwrite(self):
        original = self.photo.read_bytes()
        self.assertEqual(main(["vision", "scan", str(self.photo), "--output", str(self.output)]), 0)
        self.assertEqual(self.photo.read_bytes(), original)
        self.assertFalse((self.output / "masks").exists())
        with self.assertRaises(FileExistsError):
            scan(self.photo, self.output)

    def test_reject_output_inside_input_and_invalid_settings(self):
        with self.assertRaises(ValueError):
            scan(self.captures, self.captures / "output")
        for config in ({"threshold": 0}, {"max_side": 9999}, {"mask_mode": "unknown"}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                scan(self.captures, self.output, **config)
        self.assertFalse(self.output.exists())

    def test_small_image_has_no_laplacian_or_border_mask(self):
        Image.new("RGB", (2, 2), "white").save(self.photo)
        result, candidate = inspect_photo(self.photo, mask_mode="border")
        self.assertIsNone(candidate)
        self.assertIsNone(result["quality"]["laplacian_variance"])
        self.assertEqual(result["mask"]["reason"], "image_too_small")
