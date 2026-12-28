"""Image-plane hypotheses must stay independent of geometric evidence."""
import copy
import json
from pathlib import Path
import runpy
import tempfile
import unittest

import cv2
import numpy as np

from rea3d.contours import LIMIT, compare, extract
from rea3d.matching import match_directory
from rea3d.review import load_report


def circles(centers):
    return [dict(kind="ellipse", center=xy, area=300, aspect=1) for xy in centers]


class Contours(unittest.TestCase):
    def demo(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        path = Path(__file__).resolve().parents[1] / "examples/vision-synthetic/contours.py"
        runpy.run_path(str(path))["generate"](root)
        report = match_directory(root/"photos", root/"out", "detail", regions=root/"regions.json")
        return root, report

    def test_rotation_scale_occlusion_and_changed_part(self):
        root, data = self.demo()
        self.assertFalse(data["incomplete"])
        self.assertEqual(data["graph"]["edges"], [])
        self.assertEqual([len(r["contours"]) for r in data["images"]], [4, 4, 4, 2])
        layouts = [pair["layout"] for pair in data["pairs"]]
        self.assertEqual([len(r["links"]) for r in layouts], [4, 3, 3, 0, 0, 0])
        self.assertEqual(layouts[-1]["status"], "insufficient")
        a, b = (r["contours"] for r in data["images"][:2])
        transform = cv2.getRotationMatrix2D((240, 200), 27, .84)
        for i, j in layouts[0]["links"]:
            np.testing.assert_allclose(transform @ [*a[i]["center"], 1], b[j]["center"], atol=1)
        for i, _ in layouts[1]["links"]:
            self.assertLess(a[i]["center"][0], 330)
        self.assertEqual(load_report(root/"out/match-report.json")[2]["pairs"][0]["layout"], layouts[0])

    def test_no_background_or_exclusion_edges(self):
        mask = np.zeros((240, 280), np.uint8)
        mask[10:225, 22:245] = 255
        cv2.circle(mask, (80, 65), 30, 0, -1)
        frame = np.full((240, 280, 3), 127, np.uint8)
        frame[mask == 0] = 240
        self.assertEqual(extract(frame, mask), [])
        cv2.rectangle(frame, (122, 98), (183, 162), (40, 40, 40), -1)
        expected = extract(frame, mask)
        self.assertEqual([item["kind"] for item in expected], ["rectangle"])
        frame[mask == 0] = 0
        self.assertEqual(extract(frame, mask), expected)
        self.assertEqual(extract(frame, np.zeros_like(mask)), [])

    def test_symmetry_reflection_and_degeneracy(self):
        square = circles([(0,0), (100,0), (100,100), (0,100)])
        self.assertEqual(compare(square, square), dict(status="ambiguous", links=[]))
        line = circles([(0,0), (100,0), (200,0)])
        self.assertEqual(compare(line, line)["status"], "inconsistent")
        tri = circles([(0,0), (140,0), (10,70)])
        self.assertEqual(compare(tri, tri)["status"], "similar")
        mirror = circles([(0,0), (140,0), (130,70)])
        self.assertEqual(compare(tri, mirror)["status"], "inconsistent")
        mirror[0]["kind"] = "rectangle"
        self.assertEqual(compare(tri, mirror)["links"], [])

    def test_repeated_triplet_and_unrelated_layouts(self):
        common = [(0, 0), (140, 0), (10, 70)]
        a = circles(common + [(75, 210)])
        b = circles(common + [(240, 260)])
        self.assertEqual(compare(a, b)["links"], [])
        rng = np.random.default_rng(407)
        for n in (4, 7, 10):
            for _ in range(10):
                left, right = rng.uniform(0, 500, (2, n, 2))
                self.assertFalse(compare(circles(left), circles(right))["links"])

    def test_rims_and_budget(self):
        frame = np.zeros((300, 300, 3), np.uint8)
        mask = np.full(frame.shape[:2], 255, np.uint8)
        cv2.circle(frame, (35, 35), 18, (255, 255, 255), 4)
        self.assertEqual(len(extract(frame, mask)), 1)
        for x in range(40, 270, 48):
            for y in range(90, 270, 48):
                cv2.circle(frame, (x, y), 15, (255, 255, 255), -1)
        self.assertEqual(len(extract(frame, mask)), LIMIT)

    def test_no_layout_for_controls_or_other_detectors(self):
        root, _ = self.demo()
        for i, (detector, regions, full) in enumerate((
                ("sift", root/"regions.json", False), ("detail", None, False),
                ("detail", root/"regions.json", True))):
            result = match_directory(root/"photos", root/str(i), detector, regions=regions,
                                     whole_frame=full)
            self.assertFalse(any("contours" in item for item in result["images"]))
            self.assertFalse(any("layout" in pair for pair in result["pairs"]))

    def test_review_rejects_bad_layout_data(self):
        root, report = self.demo()
        path = root/"broken.json"
        for case in ("coordinates", "reused", "boolean", "oversize", "status", "type"):
            with self.subTest(case=case):
                data = copy.deepcopy(report)
                shapes = data["images"][0]["contours"]
                layout = data["pairs"][0]["layout"]
                if case == "coordinates":
                    shapes[0]["outline"][0] = [480, 3]
                if case == "reused":
                    layout["links"][0] = layout["links"][1]
                if case == "boolean":
                    layout["links"][0][0] = False
                if case == "oversize":
                    shapes[0]["outline"] *= 50
                if case == "status":
                    layout["status"] = "ambiguous"
                if case == "type":
                    shapes[0]["kind"] = []
                path.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "layout|contour"):
                    load_report(path)
