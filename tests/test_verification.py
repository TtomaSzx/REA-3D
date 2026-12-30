"""Regression tests for evidence across scales, including abstention."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from rea3d.cli import main
from rea3d.verification import _check_pair, _cycle, _reciprocal, _score, verify


class Tracks(unittest.TestCase):
    def test_centres_ties_and_both_endpoints(self):
        point = [10, 10, 17, 24]
        scaled = [20.5, 20.5, 34.5, 48.5]
        self.assertEqual(_reciprocal([point], [scaled], .5, .01), [(0, 0)])
        self.assertEqual(_reciprocal([point], [scaled, scaled], .5, 3), [])
        self.assertEqual(_reciprocal([point], [[20.5, 20.5, 34.5, 60]], .5, 3), [])

    def test_models_coverage_and_empty_regions(self):
        a = [[x, y, x+1, y+1] for x in range(10, 81, 20) for y in range(10, 81, 20)]
        b = (np.asarray(a)*2 + .5).tolist()
        p = dict(images=["a", "b"], status="candidate", model="homography", inlier_xyxy=a)
        q = dict(p, inlier_xyxy=b)
        small = [dict(region="pixels", analysis_size_px=[100,100])] * 2
        large = [dict(region="pixels", analysis_size_px=[200,200])] * 2

        def status(other):
            return _check_pair(p, other, small, large)[0]["status"]

        self.assertEqual(status(q), "repeated")
        self.assertEqual(status(dict(q, model="fundamental")), "model_change")
        self.assertEqual(status(dict(q, status="rejected")), "one_scale")
        self.assertEqual(status(dict(q, status="error")), "error")
        self.assertEqual(status(dict(q, inlier_xyxy=b[:5])), "weak")
        p["model"] = q["model"] = "fundamental"
        self.assertEqual(status(q), "weak")
        p["model"] = q["model"] = "homography"
        small[0]["analysis_size_px"] = [900,900]
        large[0]["analysis_size_px"] = [1800,1800]
        self.assertEqual(status(q), "weak")
        small[0]["region"] = "empty"
        self.assertEqual(status(q), "empty_region")

    def test_cycles_require_consistent_distributed_tracks(self):
        keys = [(x,y,x*2,y*2) for x in range(10,90,20) for y in range(10,90,20)]
        sizes = [[[s,s]]*3 for s in (100,200)]
        same = dict(zip(keys, keys))
        shifted = dict(zip(keys, keys[1:]+keys[:1]))
        self.assertEqual(_cycle(same, same, same, sizes)["status"], "consistent")
        self.assertEqual(_cycle(same, same, shifted, sizes)["status"], "conflict")
        self.assertEqual(_cycle(same, same, {}, sizes)["status"], "insufficient")
        self.assertEqual(_cycle(same, same, same, [[[999,999]]*3]*2)["status"], "insufficient")

    def test_contours_can_repeat_without_points(self):
        def sample(size):
            return [dict(region="manual", analysis_size_px=[size,size],
                         contours=[dict(kind="ellipse", center=[size/4,size/4])])]*2
        p = dict(images=["a","b"], status="rejected", layout={"links":[[0,0]]})
        row, tracks = _check_pair(p, p, sample(100), sample(200))
        self.assertEqual(row["shapes"], [[0,0]])
        self.assertEqual(row["status"], "rejected")
        self.assertFalse(tracks)

    def test_invalid_pairs_are_not_negatives(self):
        for status in ("error", "same_resolution", "empty_region"):
            check = {"pairs":[dict(images=["a","b"], status=status)]}
            _score(check, dict(a="1", b="2"), {("1","2"):False})
            self.assertEqual(check["overlap_scores"]["labelled"], 0)
            self.assertEqual(check["labels_without_comparison"], 1)


class Verification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.photos = self.root/"photos"
        self.regions = self.root/"regions.json"
        self.labels = self.root/"pairs.json"
        self.out = self.root/"out"
        example = Path(__file__).resolve().parents[1]/"examples/vision-synthetic/verify.py"
        runpy.run_path(str(example))["generate"](self.root)

    def test_cli_perspective_occlusion_and_negative_control(self):
        with redirect_stdout(StringIO()):
            code = main(["vision", "verify", str(self.photos), "--regions", str(self.regions),
                         "--labels", str(self.labels), "--output", str(self.out)])
        self.assertEqual(code, 0)
        summary = json.loads((self.out/"verification.json").read_bytes())
        self.assertEqual([r["size"] for r in summary["runs"]], [640,800,960])
        self.assertEqual(len(summary["comparisons"]), 3)
        for c in summary["comparisons"]:
            s = c["overlap_scores"]
            self.assertEqual((s["tp"],s["tn"],s["fp"],s["fn"]), (3,3,0,0))
            self.assertEqual(len(c["cycles"]), 1)
            self.assertEqual(c["cycles"][0]["status"], "consistent")
        html = (self.out/"verification.html").read_text()
        self.assertNotIn("0.png", html)
        self.assertNotIn("data:image", html)
        if os.name == "posix":
            self.assertEqual((self.out.stat().st_mode & 0o077), 0)
            self.assertEqual(((self.out/"verification.html").stat().st_mode & 0o077), 0)
        for size in (640, 800, 960):
            run = json.loads((self.out/str(size)/"match-report.json").read_bytes())
            for pair in run["pairs"]:
                if "photo-0003" in pair["images"] and pair["status"] == "candidate":
                    j = pair["images"].index("photo-0003") * 2
                    for row in pair["inlier_xyxy"]:
                        x, y = row[j:j+2]
                        self.assertFalse(x < .30*size and .25*.75*size <= y <= .75*.75*size)

    def test_window_group_and_duplicate(self):
        data = json.loads(self.regions.read_bytes())
        data["images"]["3.png"]["group"] = "other"
        self.regions.write_text(json.dumps(data))
        (self.photos/"4.png").write_bytes((self.photos/"0.png").read_bytes())
        report = verify(self.photos, self.out, self.regions, sizes=[320,480],
                        window=1, labels=self.labels)
        self.assertEqual(report["runs"][0]["coverage"]["not_evaluated"], 4)
        self.assertEqual(report["comparisons"][0]["labels_without_comparison"], 4)
        self.assertEqual(report["comparisons"][0]["cycles"], [])

    def test_same_actual_size_is_not_a_repeat(self):
        report = verify(self.photos, self.out, self.regions, sizes=[960,1024], labels=self.labels)
        self.assertTrue(report["incomplete"])
        self.assertEqual(report["comparisons"][0]["counts"], {"same_resolution":6})
        self.assertEqual(report["comparisons"][0]["overlap_scores"]["labelled"], 0)

    def test_limits_and_destinations(self):
        for sizes in ([512], [512,512], [400,300], [20,80], [80,2049], [80,90,100,110]):
            with self.assertRaises(ValueError):
                verify(self.photos, self.out, self.regions, sizes=sizes)
        with self.assertRaises(ValueError):
            verify(self.photos, self.photos/"bad", self.regions)
        self.assertFalse(self.out.exists())
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            verify(self.photos, self.out, self.regions)
        for n in range(13):
            (self.photos/f"x{n}.png").touch()
        with self.assertRaisesRegex(ValueError, "16"):
            verify(self.photos, self.root/"large", self.regions)

    def test_missing_target_and_changed_input(self):
        data = json.loads(self.regions.read_bytes())
        data["images"]["0.png"]["target"] = None
        bad = self.root/"bad.json"
        bad.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Marque"):
            verify(self.photos, self.out, bad)
        with patch("rea3d.verification.match_directory", side_effect=[
                {"images":[{"id":"a","path":"a","status":"ok","sha256":digest}]}
                for digest in ("abc", "def")]):
            with self.assertRaisesRegex(ValueError, "mudaram"):
                verify(self.photos, self.out, self.regions)
        self.assertFalse((self.out/"verification.json").exists())
