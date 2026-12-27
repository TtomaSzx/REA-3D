"""Regression checks for batch limits, failed comparisons and private output."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cv2
from PIL import Image

from rea3d.adaptive import adapt
from rea3d.cli import main
from rea3d.matching import match_directory
from rea3d.review import build_review
from rea3d.vision import scan


class VisionLimits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "photos"
        self.src.mkdir()
        self.photo = self.src / "0.png"
        for i in range(3):
            img = Image.new("RGBA", (100, 100))
            img.paste((100+i, 100, 100, 255), (20, 20, 80, 80))
            img.save(self.src / f"{i}.png")
        self.out = self.root / "new" / "output"

    def test_single_file_inside_source(self):
        out = self.src / "nested" / "results"
        self.assertEqual(main(["vision", "scan", str(self.photo), "--output", str(out)]), 1)
        self.assertFalse(out.parent.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX links")
    def test_links(self):
        alias = self.root / "alias"
        alias.symlink_to(self.src, target_is_directory=True)
        with self.assertRaises(ValueError):
            scan(self.photo, alias / "reports")
        file_link = self.root / "alias.png"
        file_link.symlink_to(self.photo)
        with self.assertRaises(ValueError):
            scan(file_link, self.src / "leak")

    @unittest.skipUnless(os.name == "posix", "POSIX file permissions")
    def test_private_creation_including_intermediate_dirs(self):
        previous = os.umask(0)
        try:
            existing = self.root / "shared"
            existing.mkdir(mode=0o755)
            scan(self.photo, self.out, "alpha")
            self.assertTrue(list((self.out / "masks").glob("*.png")))
            adapt(self.src, self.out / "editor")
            match_directory(self.src, self.out / "matches")
            build_review(self.src, self.out / "matches/match-report.json", existing / "a/b/review.html")
            self.assertEqual(existing.stat().st_mode & 0o777, 0o755)
            for folder in (existing, self.out.parent):
                for path in folder.rglob("*"):
                    self.assertEqual(path.stat().st_mode & 0o777, 0o700 if path.is_dir() else 0o600, path)
        finally:
            os.umask(previous)

    def test_limits_before_decoder_and_model(self):
        with patch("rea3d.outputs.MAX_IMAGES", 2), patch("rea3d.context.Detector") as detector:
            with self.assertRaisesRegex(ValueError, "3 fotos"):
                adapt(self.src, self.out, semantic=True)
            detector.assert_not_called()
        with patch("rea3d.outputs.MAX_PAIRS", 2), patch("rea3d.matching.analyze_image") as read:
            with self.assertRaisesRegex(ValueError, "3 pares"):
                match_directory(self.src, self.out)
            read.assert_not_called()
            self.assertFalse(self.out.parent.exists())
        report = match_directory(self.src, self.out, window=1)
        self.assertEqual(report["coverage"], dict(possible=3, upper_bound=2, evaluated=2,
                         not_evaluated=1, outside_window=1, different_groups_in_window=0, errors=0))

    def test_budget_rejects_previews(self):
        match_directory(self.src, self.out)
        with patch("rea3d.outputs.MAX_PREVIEW_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "Prévias"):
                adapt(self.src, self.out / "editor")
            with self.assertRaisesRegex(ValueError, "Prévias"):
                build_review(self.src, self.out / "match-report.json", self.out / "review.html")
        self.assertFalse(list(self.out.rglob("*.html")))

    def test_errors_are_not_rejections_or_skips(self):
        with patch("rea3d.matching._compare", side_effect=cv2.error("error")):
            report = match_directory(self.src, self.out, window=1)
        counts = report["coverage"]
        self.assertEqual((counts["errors"], counts["not_evaluated"], counts["evaluated"]), (2, 1, 0))
        self.assertTrue(report["incomplete"])
        self.assertEqual(counts, json.loads((self.out / "match-report.json").read_bytes())["coverage"])
