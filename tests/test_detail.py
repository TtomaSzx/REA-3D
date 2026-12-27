"""Controlled weak contrast, masked background and silhouette checks."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import runpy
import tempfile
import unittest

import cv2
import numpy as np
from PIL import Image

from rea3d.adaptive import _pack
from rea3d.cli import main
from rea3d.detail import compare_silhouettes, extract, normalized, silhouette
from rea3d.evaluation import evaluate
from rea3d.matching import match_directory, LIMIT
from rea3d.review import load_report


class Detail(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.photos = self.root / "photos"
        self.regions = self.root / "regions.json"

    def demo(self):
        example = Path(__file__).resolve().parents[1] / "examples/vision-synthetic/detail.py"
        runpy.run_path(str(example))["generate"](self.root)

    def test_all_recovers_only_the_shifted_surface(self):
        self.demo()
        result = evaluate(self.photos, self.root/"run", self.regions,
                          labels=self.root/"pairs.json", detector="all")
        self.assertEqual(set(result["detectors"]), {"sift", "orb", "detail"})
        row = result["detectors"]["detail"]
        self.assertEqual(row["evaluated_in_both"], 6)
        scores = row["modes"]["marked"]["overlap_scores"]
        self.assertEqual((scores["tp"], scores["fp"], scores["tn"]), (1, 0, 5))
        report = json.loads((self.root/"run/detail-marked/match-report.json").read_bytes())
        points = np.array(report["pairs"][0]["inlier_xyxy"])
        np.testing.assert_allclose(np.median(points[:, 2:]-points[:, :2], axis=0), [21,13], atol=1)
        self.assertEqual(report["images"][-1]["keypoints"], 0)
        self.assertTrue(all(i["keypoints"] <= LIMIT for i in report["images"]))
        self.assertNotIn("silhouette", report["pairs"][0])

    def test_identical_inside_different_outside(self):
        rng = np.random.default_rng(91)
        rgb = rng.integers(0, 256, (160,201,3), dtype=np.uint8)
        mask = np.zeros(rgb.shape[:2], np.uint8)
        mask[12:145, 15:190] = 255
        mask[58:86, 82:107] = 0
        changed = rgb.copy()
        changed[mask == 0] = 255
        np.testing.assert_array_equal(normalized(rgb, mask), normalized(changed, mask))
        rgb[mask != 0] = 50
        self.assertTrue((normalized(rgb, mask) == 128).all())

    def test_empty_or_narrow_mask_abstains(self):
        mask = np.zeros((100,100), np.uint8)
        rgb = np.zeros((100,100,3), np.uint8)
        for width in (0,5):
            mask[10:10+width] = 255
            (_, desc), info = extract(rgb, None, mask, LIMIT)
            self.assertIsNone(desc)
            self.assertEqual(info["status"], "no_interior")

    def test_rotation_holes_and_rectangles(self):
        a = np.zeros((70,100), np.uint8)
        a[5:66,10:90] = 255
        self.assertIsNone(silhouette(a))
        a[12:28,20:40] = 0
        shape = silhouette(a)
        scores = compare_silhouettes(shape, silhouette(np.rot90(a, -1).copy()))
        self.assertEqual(scores["iou_by_quarter_turn"][1], 1)
        self.assertLess(scores["iou_by_quarter_turn"][0], .9)
        self.assertIsNone(compare_silhouettes(shape, None))

    def test_matching_silhouettes_do_not_create_edges(self):
        self.photos.mkdir()
        items = {}
        for i in range(2):
            p = self.photos / f"{i}.png"
            Image.new("L", (180,170), 10+i).save(p)
            mask = np.zeros((170,180), bool)
            mask[20:130, 8+i:32+i] = True
            mask[107:130, 8+i:150+i] = True
            items[p.name] = dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                                 target=[0,0,1,1], exclude=[], method="guided", group="",
                                 mask=_pack(mask), reviewed=True, clahe=True, allow_auto=False)
        self.regions.write_text(json.dumps(dict(version=3, manual_only=True, images=items)))
        out = self.root/"run"
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["vision", "match", str(self.photos), "--output", str(out),
                                   "--regions", str(self.regions), "--detector", "detail"]), 0)
        path = out/"match-report.json"
        report = json.loads(path.read_bytes())
        pair = report["pairs"][0]
        self.assertEqual(pair["status"], "rejected")
        self.assertEqual(report["graph"]["edges"], [])
        self.assertEqual(pair["silhouette"]["best_iou"], 1)
        self.assertFalse(report["images"][0]["selection"]["clahe"])
        self.assertEqual(load_report(path)[2]["pairs"][0]["silhouette"][0], 1)
        pair["silhouette"]["iou_by_quarter_turn"][1] = 1.2
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, "silhouette"):
            load_report(path)

    def test_window_groups_and_full_frame(self):
        self.demo()
        data = json.loads(self.regions.read_bytes())
        data["images"]["3.png"]["group"] = "other"
        self.regions.write_text(json.dumps(data))
        result = evaluate(self.photos, self.root/"out", self.regions, detector="detail", window=1)
        summary = result["detectors"]["detail"]
        self.assertEqual(summary["evaluated_in_both"], 2)
        self.assertEqual(summary["coverage"]["marked"]["different_groups_in_window"], 1)
        for mode in ("marked", "full"):
            report = self.root/f"out/detail-{mode}/match-report.json"
            self.assertEqual(load_report(report)[2]["detector"], "detail")

    def test_no_regions_and_independent_noise(self):
        self.photos.mkdir()
        rng = np.random.default_rng(929)
        for i in range(2):
            image = rng.integers(25,34,(190,231),dtype=np.uint8)
            Image.fromarray(image).save(self.photos/f"{i}.png")
        report = match_directory(self.photos, self.root/"out", "detail")
        self.assertFalse(report["incomplete"])
        self.assertEqual(report["pairs"][0]["status"], "rejected")
        self.assertNotIn("silhouette", report["pairs"][0])
