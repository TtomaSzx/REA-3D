"""Synthetic reference labels stay independent of the matching algorithm."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest

import numpy as np
from PIL import Image

from rea3d.cli import main
from rea3d.evaluation import _compare, _mask_scores, _scores, evaluate
from rea3d.adaptive import _pack


class Metrics(unittest.TestCase):
    def test_scores_missing_and_zero_denominators(self):
        result = _scores({1: True, 2: False, 3: False, 4: True, 5: False},
                         {1: True, 2: True, 3: False, 4: False, 6: True})
        self.assertEqual(result, dict(tp=1, tn=1, fp=1, fn=1, labelled=4,
                                      precision=.5, recall=.5, f1=.5))
        self.assertIsNone(_scores({}, {})["f1"])
        missed = _scores({1: False}, {1: True})
        self.assertIsNone(missed["precision"])
        self.assertEqual(missed["recall"], 0)
        self.assertEqual(missed["f1"], 0)

    def test_exclude_errors_from_both_modes(self):
        key = ("a", "b")
        full = {key: {"status": "candidate"}}
        marked = {key: {"status": "error"}}
        summary = _compare(dict(full=full, marked=marked), {key: True})
        self.assertEqual(summary["error_pairs"], 1)
        self.assertEqual(summary["modes"]["full"]["overlap_scores"]["labelled"], 0)
        self.assertEqual(summary["labels_without_comparison"], 1)
        with self.assertRaises(ValueError):
            _compare(dict(full=full, marked={}), {})

    def test_binary_iou_and_absent_masks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a", "b"):
                Image.fromarray(np.uint8([[255, 0], [255, 0]])).save(root / (name + ".png"))
            items = {"a": {"mask": _pack(np.array([[1, 1], [0, 0]], bool))},
                     "b": {"mask": None}}
            results = _mask_scores(root, items)
            self.assertAlmostEqual(results["mean_iou"], 1/3)
            self.assertEqual(results["missing"], 1)
            items["a"]["mask"] = None
            self.assertIsNone(_mask_scores(root, items)["mean_iou"])
            Image.new("L", (2, 2), 128).save(root / "b.png")
            with self.assertRaises(ValueError):
                _mask_scores(root, items)


class Evaluate(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        generate = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                      "examples/vision-synthetic/evaluation.py"))["generate"]
        generate(self.root)
        self.photos = self.root / "photos"
        self.regions = self.root / "regions.json"
        self.labels = self.root / "pairs.json"
        self.output = self.root / "results"

    def test_known_background_and_target_motion(self):
        args = ["vision", "evaluate", str(self.photos), "--output", str(self.output),
                "--regions", str(self.regions), "--labels", str(self.labels),
                "--truth-masks", str(self.root / "truth")]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(args), 0)
            self.assertEqual(main(args), 1)
        path = self.output / "evaluation-report.json"
        report = json.loads(path.read_bytes())
        self.assertFalse(report["incomplete"])
        self.assertEqual(set(report["detectors"]), {"sift", "orb"})
        self.assertEqual(report["segmentation"]["evaluated"] + report["segmentation"]["missing"], 3)
        self.assertNotIn("base64", path.read_text())
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        for detector, data in report["detectors"].items():
            self.assertEqual(data["evaluated_in_both"], 3)
            self.assertGreater(data["modes"]["full"]["all_outside"], 0)
            self.assertEqual(data["modes"]["marked"]["overlap_scores"]["f1"], 1.)
            self.assertEqual(data["modes"]["marked"]["candidates"], 1)
            self.assertGreater(data["pairs"][0]["marked"]["both_inside"], 10)
            self.assertTrue((self.output / f"{detector}-full/match-report.json").exists())

    def test_window_and_unlabelled(self):
        report = evaluate(self.photos, self.output, self.regions, detector="orb", window=1)
        row = report["detectors"]["orb"]
        self.assertEqual(row["coverage"]["marked"]["outside_window"], 1)
        self.assertEqual(row["evaluated_in_both"], 2)
        self.assertIsNone(row["modes"]["marked"]["overlap_scores"]["precision"])

    def test_groups_and_exclusions(self):
        selection = json.loads(self.regions.read_bytes())
        selection["images"]["2.png"]["group"] = "other"
        self.regions.write_text(json.dumps(selection))
        report = evaluate(self.photos, self.output, self.regions, labels=self.labels, detector="sift")
        row = report["detectors"]["sift"]
        self.assertEqual(row["labels_without_comparison"], 2)
        self.assertEqual(row["evaluated_in_both"], 1)
        self.assertEqual(row["coverage"]["full"]["different_groups_in_window"], 2)
        self.assertEqual(row["coverage"]["full"], row["coverage"]["marked"])

    def test_invalid_labels_and_output(self):
        with self.assertRaises(ValueError):
            evaluate(self.photos, self.photos / "out", self.regions)
        for bad in (["unknown", "1.png"], ["1.png", "1.png"], [{}, "1.png"],
                    ["1.png", "0.png"]):
            data = {"version": 1, "pairs": [{"images": ["0.png", "1.png"], "overlap": True},
                                            {"images": bad, "overlap": False}]}
            self.labels.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                evaluate(self.photos, self.output, self.regions, labels=self.labels)
        self.assertFalse(self.output.exists())

    def test_missing_target_and_changed_photo(self):
        with self.assertRaisesRegex(ValueError, "Marque"):
            evaluate(self.photos, self.output, self.root / "plan/regions.json")
        Image.new("RGB", (96, 96)).save(self.photos / "0.png")
        with self.assertRaisesRegex(ValueError, "alteradas"):
            evaluate(self.photos, self.output, self.regions)
        self.assertFalse((self.output / "evaluation-report.json").exists())
