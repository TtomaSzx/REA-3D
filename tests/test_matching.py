"""Ground truth comes from controlled transforms, not a physical object."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

try:
    import cv2
    import numpy as np
    from PIL import Image
except ImportError:
    cv2 = None
else:
    from rea3d.matching import _geometry, match_directory
    from rea3d.cli import main


@unittest.skipIf(cv2 is None, "install the vision extra")
class MatchingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "captures"
        self.src.mkdir()
        self.out = self.root / "out"
        rng = np.random.default_rng(735)
        self.a = rng.integers(0, 256, (320, 420), dtype=np.uint8)
        self.b = np.roll(self.a, (9, 18), (0, 1))
        Image.fromarray(self.a).save(self.src / "a.png")
        Image.fromarray(self.b).save(self.src / "b.png")

    def test_detectors_recover_translation(self):
        for detector in ("orb", "sift"):
            with self.subTest(detector=detector):
                report = match_directory(self.src, self.root / detector, detector)
                pair = report["pairs"][0]
                self.assertEqual(pair["model"], "homography")
                points = np.array(pair["inlier_xyxy"])
                self.assertGreaterEqual(len(points), 12)
                delta = points[:, 2:] - points[:, :2]
                np.testing.assert_allclose(np.median(delta, axis=0), [18, 9], atol=1)
                expected = (420 - 18) * (320 - 9) / (420 * 320)
                np.testing.assert_allclose(pair["planar_frame_overlap_fraction"], expected, atol=0.02)
                self.assertEqual(len(report["graph"]["edges"]), 1)
                self.assertFalse(report["incomplete"])

    def test_blank_duplicate_and_corrupt(self):
        Image.new("L", (120, 100)).save(self.src / "c.png")
        shutil.copyfile(self.src / "a.png", self.src / "d.png")
        (self.src / "e.png").write_bytes(b"broken")
        self.assertEqual(main(["vision", "match", str(self.src), "--output", str(self.out)]), 1)
        report = json.loads((self.out / "match-report.json").read_text())
        self.assertEqual(report["images"][3]["duplicate_of"], "photo-0001")
        self.assertEqual(report["images"][4]["status"], "error")
        self.assertEqual(len(report["pairs"]), 3)
        self.assertEqual(report["graph"]["isolated"], ["photo-0003"])
        self.assertEqual(len(report["graph"]["components"]), 2)
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_duplicate_only(self):
        shutil.copyfile(self.src / "a.png", self.src / "b.png")
        report = match_directory(self.src, self.out)
        self.assertTrue(report["incomplete"])
        self.assertEqual(report["pairs"], [])

    def test_window_and_unrelated_scene(self):
        rng = np.random.default_rng(99)
        Image.fromarray(rng.integers(0, 256, self.a.shape, dtype=np.uint8)).save(self.src / "c.png")
        report = match_directory(self.src, self.out, window=1)
        self.assertEqual(len(report["pairs"]), 2)
        self.assertEqual(report["pairs"][1]["status"], "rejected")
        self.assertFalse(report["incomplete"])

    def test_no_overwrite_and_bad_settings(self):
        for settings in (dict(window=0), dict(detector="bad"), dict(max_side=15)):
            with self.assertRaises(ValueError):
                match_directory(self.src, self.out, **settings)
        with self.assertRaises(ValueError):
            match_directory(self.src, self.src / "out")
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            match_directory(self.src, self.out)

    def test_local_cluster_rejected(self):
        xy = np.random.default_rng(12).uniform(0, 20, (50, 2)).astype(np.float32)
        self.assertEqual(_geometry(xy, xy + 5, [(640, 480)] * 2)["status"], "rejected")

    def test_nonplanar_geometry_with_outliers(self):
        rng = np.random.default_rng(132)
        x, y, z = rng.uniform([-1.2, -1, 2.5], [1.2, 1, 6], (150, 3)).T
        a = np.column_stack((320 + 500*x/z, 240 + 500*y/z)).astype(np.float32)
        b = np.column_stack((320 + 500*(x-.65)/z, 240 + 500*y/z)).astype(np.float32)
        b[:25] = rng.uniform([0, 0], [640, 480], (25, 2))
        result = _geometry(a, b, [(640, 480)] * 2)
        self.assertEqual(result["model"], "fundamental")
        self.assertIsNone(result["planar_frame_overlap_fraction"])
        self.assertGreaterEqual(result["inliers"], 100)
        self.assertLess(result["inliers"], 140)
