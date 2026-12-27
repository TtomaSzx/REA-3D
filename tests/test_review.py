"""Review existing reports, including invalid and mismatched inputs."""
import base64
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest

from unittest.mock import patch

from rea3d.cli import main
from rea3d.matching import match_directory
from rea3d.review import build_review
from PIL import Image
import numpy as np


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "photos"
        self.src.mkdir()
        self.html = self.root / "report.html"
        pixels = np.random.default_rng(94).integers(0, 255, (280, 320), dtype=np.uint8)
        exif = Image.Exif()
        exif[271] = "Private camera"
        exif[274] = 6
        for i in range(2):
            Image.fromarray(np.roll(pixels, 7*i, 1)).save(self.src / f"{i}.png", exif=exif)
        self.data = match_directory(self.src, self.root / "first")
        self.report = self.root / "first/match-report.json"

    def run_review(self, *options):
        with redirect_stdout(StringIO()) as out:
            result = main(["vision", "review", str(self.src), "--report", str(self.report),
                           "--output", str(self.html), *options])
        return result, out.getvalue()

    def test_offline_payload_and_exif(self):
        before = self.report.read_bytes()
        self.assertEqual(self.run_review()[0], 0)
        html = self.html.read_text(encoding="utf-8")
        payload = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("Private camera", html)
        self.assertIn("default-src 'none'", html)
        self.assertTrue(payload["runs"][0]["pairs"][0]["points"])
        first = payload["photos"]["photo-0001"]
        self.assertEqual(first["size"], [280, 320])
        with Image.open(BytesIO(base64.b64decode(first["src"].split(",")[1]))) as image:
            self.assertEqual(image.size, (280, 320))
            self.assertFalse(image.getexif())
        self.assertEqual(self.report.read_bytes(), before)

    def test_two_detectors(self):
        match_directory(self.src, self.root / "orb", "orb")
        code, message = self.run_review("--compare", str(self.root / "orb/match-report.json"))
        self.assertEqual(code, 0, message)
        self.assertIn('"detector":"orb"', self.html.read_text(encoding="utf-8"))

    def test_reject_wrong_comparison(self):
        self.assertEqual(self.run_review("--compare", str(self.report))[0], 1)
        match_directory(self.src, self.root / "orb", "orb", max_side=128)
        self.assertEqual(self.run_review("--compare", str(self.root / "orb/match-report.json"))[0], 1)
        self.assertFalse(self.html.exists())

    def test_changed_image(self):
        Image.new("L", (320, 280)).save(self.src / "0.png")
        code, message = self.run_review()
        self.assertEqual(code, 1)
        self.assertIn("image changed", message)
        self.assertFalse(self.html.exists())

    def test_invalid_report(self):
        for field, value in (("images", ["unknown", "photo-0001"]),
                             ("inlier_xyxy", [[1, 2, 3, 4]]), ("status", {})):
            with self.subTest(field=field):
                original = self.data["pairs"][0]
                self.report.write_text(json.dumps({**self.data, "pairs": [{**original, field: value}]}))
                self.assertEqual(self.run_review()[0], 1)
        self.data["pairs"][0]["inlier_xyxy"][0][0] = -1
        self.report.write_text(json.dumps(self.data))
        self.assertEqual(self.run_review()[0], 1)
        self.assertFalse(self.html.exists())

    def test_traversal_and_no_overwrite(self):
        (self.root / "outside.png").write_bytes((self.src / "0.png").read_bytes())
        self.data["images"][0]["path"] = "../outside.png"
        self.report.write_text(json.dumps(self.data))
        self.assertIn("unsafe", self.run_review()[1])
        self.html.write_text("preserve")
        self.assertEqual(self.run_review()[0], 1)
        self.assertEqual(self.html.read_text(), "preserve")
        with self.assertRaises(ValueError):
            build_review(self.src, self.report, self.src / "review.html")

    def test_embedded_text_cannot_close_data_script(self):
        pair = self.data["pairs"][0]
        pair.update(status="rejected", reason="</script><script>test()</script>")
        self.report.write_text(json.dumps(self.data))
        self.assertEqual(self.run_review()[0], 0)
        html = self.html.read_text(encoding="utf-8")
        self.assertNotIn("<script>test()", html)
        self.assertIn(r"\u003c/script>", html)

    def test_point_budget(self):
        with patch("rea3d.outputs.MAX_POINTS", 1):
            self.assertEqual(self.run_review()[0], 1)
            with self.assertRaisesRegex(ValueError, "correspondências"):
                match_directory(self.src, self.root / "large")
        self.assertFalse(self.html.exists())
        self.assertFalse((self.root / "large/match-report.json").exists())

    def test_no_evaluated_pairs(self):
        self.data["pairs"] = []
        self.report.write_text(json.dumps(self.data))
        self.assertEqual(self.run_review()[0], 1)
        self.assertFalse(self.html.exists())
