import json
from pathlib import Path
import tempfile
import unittest

from rea3d.adaptive import adapt, intake, load_regions
from rea3d.cli import main

try:
    import cv2
    import numpy as np
    from PIL import Image
except ImportError:
    cv2 = None
else:
    from rea3d.matching import match_directory
    from rea3d.review import build_review


class TextTests(unittest.TestCase):
    def test_short_unknown_and_photo_only(self):
        for text in ("", "isso aqui", "suporte"):
            plan = intake(text, "auto", False, 1)
            self.assertEqual(plan["goal_source"], "default")
            self.assertEqual(plan["mode"], "mixed" if text else "photos")
            self.assertTrue(plan["question"])
            self.assertFalse(plan["scale_verified"])

    def test_negation_multiple_goals_and_explicit_override(self):
        text = "Não quero fabricar. Quero visualizar o encaixe de 2,5 cm com mãos ao fundo."
        plan = intake(text, "auto", False, 2)
        self.assertEqual(plan["goals"], ["visual", "assembly"])
        self.assertEqual(plan["measurement_mentions"], ["2,5 cm"])
        self.assertFalse(plan["scale_verified"])
        self.assertTrue(plan["possible_obstruction_reported"])
        self.assertIsNone(plan["question"])
        self.assertEqual(intake(text, "dimensions", True, 1)["goals"], ["dimensions"])

    def test_request_file_and_proposed_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "pedido.txt").write_text("Sem régua quero adicionar duas portas.", encoding="utf8")
            self.assertEqual(main(["vision", "adapt", "--request-file", str(path / "pedido.txt"),
                                   "--output", str(path / "out")]), 0)
            plan = json.loads((path / "out/adapt-report.json").read_text())["plan"]
            self.assertEqual(plan["goals"], ["modification"])

    def test_text_only_and_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out"
            self.assertEqual(main(["vision", "adapt", "--output", str(path)]), 1)
            text = "Fabricar um suporte. Não consigo fotografar novamente."
            self.assertEqual(main(["vision", "adapt", "--request", text, "--output", str(path)]), 0)
            raw = (path / "adapt-report.json").read_text(encoding="utf8")
            self.assertNotIn(text, raw)
            plan = json.loads(raw)["plan"]
            self.assertEqual(plan["mode"], "text")
            self.assertTrue(plan["existing_only"])
            self.assertIn("medida", plan["question"])
            self.assertFalse((path / "regions.html").exists())


@unittest.skipIf(cv2 is None, "install the vision extra")
class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "photos"
        self.src.mkdir()
        self.out = self.root / "plan"
        self.regions = self.out / "regions.json"
        self.rng = np.random.default_rng(571)

    def pair(self):
        # Same busy background, moving target, changing brightness and an occluder.
        bg = self.rng.integers(0, 256, (400, 500), dtype=np.uint8)
        obj = self.rng.integers(0, 230, (240, 300), dtype=np.uint8)
        for i, (x, y) in enumerate(((80, 60), (105, 80))):
            image = bg.copy()
            image[y:y+240, x:x+300] = obj
            image[160:220, 220:270] = 90 + 50*i
            if i:
                image = image // 2
            Image.fromarray(image).save(self.src / f"{i}.png")
        adapt(self.src, self.out, "Montagem com mão e tecido")
        selection = json.loads(self.regions.read_text())
        for item, box in zip(selection["images"].values(), ([.16,.15,.76,.75], [.21,.20,.81,.80])):
            item.update(target=box, exclude=[[.44,.4,.54,.55]])
        return selection

    def test_object_motion_not_background_and_review(self):
        selection = self.pair()
        self.assertEqual([r["clahe"] for r in selection["images"].values()], [False, True])
        raw = match_directory(self.src, self.root / "raw")
        self.assertEqual(raw["pairs"][0]["status"], "candidate")
        self.regions.write_text(json.dumps(selection))
        for detector in ("sift", "orb"):
            out = self.root / detector
            run = match_directory(self.src, out, detector, regions=self.regions)
            self.assertEqual(run["unlocalized"], 0)
            self.assertEqual(run["pairs"][0]["status"], "candidate")
            pts = np.array(run["pairs"][0]["inlier_xyxy"])
            displacement = pts[:, 2:] - pts[:, :2]
            self.assertGreater(np.mean(np.linalg.norm(displacement - [25, 20], axis=1) < 3), .9)
            for x, y in (pts[:, :2].T, pts[:, 2:].T):
                self.assertFalse(np.any((x >= 221) & (x < 269) & (y >= 161) & (y < 219)))
            self.assertEqual(run["images"][0]["sha256"], raw["images"][0]["sha256"])
            build_review(self.src, out / "match-report.json", out / "review.html")

    def test_no_silent_fallback_and_separate_poses(self):
        selection = self.pair()
        run = match_directory(self.src, self.root / "idle", regions=self.regions)
        self.assertEqual(run["unlocalized"], 2)
        self.assertFalse(run["graph"]["edges"])
        selection["images"]["0.png"]["group"] = "desmontado"
        self.regions.write_text(json.dumps(selection))
        run = match_directory(self.src, self.root / "group", regions=self.regions)
        self.assertEqual(run["pairs"], [])
        self.assertEqual(run["coverage"]["different_groups_in_window"], 1)
        self.assertEqual(run["coverage"]["outside_window"], 0)

    def test_stale_and_malformed(self):
        selection = self.pair()
        self.regions.write_text(json.dumps(selection))
        Image.new("L", (50, 50)).save(self.src / "0.png")
        report = match_directory(self.src, self.root / "stale", regions=self.regions)
        self.assertTrue(report["incomplete"])
        self.assertEqual(report["images"][0]["error_type"], "missing_or_changed_region")
        for box in ([1, 1, 0, 0], [False, .1, .3, .5], [0, 0, 1, 2], [], {}):
            selection["images"]["0.png"]["target"] = box
            self.regions.write_text(json.dumps(selection))
            with self.assertRaises(ValueError):
                load_regions(self.regions, {"0.png", "1.png"})

    def test_one_dark_photo_duplicates_and_invalid_input(self):
        name = self.src / "a.png"
        Image.new("L", (80, 80), 2).save(name)
        report = adapt(name, self.out, "encaixe", no_recapture=True)
        self.assertIsNone(report["plan"]["question"])
        self.assertIn("weak_detail", report["images"][0]["flags"])
        self.assertFalse(json.loads(self.regions.read_text())["images"]["a.png"]["clahe"])
        (self.src / "b.png").write_bytes(name.read_bytes())
        (self.src / "c.png").write_bytes(b"broken")
        second = adapt(self.src, self.root / "second")
        self.assertTrue(second["incomplete"])
        self.assertEqual(second["plan"]["unique_photos"], 1)
        self.assertEqual(second["images"][1]["status"], "duplicate")
        with self.assertRaises(FileExistsError):
            adapt(self.src, self.out)
        with self.assertRaises(ValueError):
            adapt(self.src, self.src / "unsafe")

    def test_alpha_border_and_obstruction(self):
        for i, mode in enumerate(("RGBA", "RGB")):
            im = Image.new(mode, (200, 200))
            im.paste("white", (40, 40, 160, 160))
            im.save(self.src / f"{i}.png")
        report = adapt(self.src, self.out)
        self.assertEqual([i["mask"]["method"] for i in report["images"]], ["alpha", "border"])
        result = match_directory(self.src, self.root / "auto", regions=self.regions)
        self.assertEqual([i["region"] for i in result["images"]], ["candidate", "candidate"])
        adapt(self.src, self.root / "manual", "mãos ao fundo")
        run = match_directory(self.src, self.root / "held", regions=self.root / "manual/regions.json")
        self.assertEqual(run["unlocalized"], 2)

    def test_varied_objects_and_lighting(self):
        from rea3d.adaptive import unpack
        y, x = np.indices((180, 240))
        circle = (x-110)**2 + (y-90)**2 <= 55**2
        targets = {
            "ring": circle & ((x-110)**2 + (y-90)**2 >= 26**2),
            "bracket": (x>45) & (x<195) & (y>25) & (y<150) & ((y>125) | (x<70)),
            "bottle": (np.abs(x-130)<np.where(y < 65, 14, 37)) & (y>20) & (y<159),
            "plate": (x>15) & (x<134) & (y>20) & (y<110),
        }
        expected = {}
        for shape, target in targets.items():
            for light, background in [("even", 215), ("dim", 65),
                                      ("side", 120 + x//2), ("diagonal", 230-x//4-y//3)]:
                name = f"{shape}-{light}.png"
                Image.fromarray(np.where(target, 18, background).astype("uint8")).save(self.src/name)
                expected[name] = target
        report = adapt(self.src, self.out)
        self.assertEqual(report["plan"]["routes"], {"candidate": 16, "review": 0, "mark": 0})
        entries = json.loads(self.regions.read_text())["images"]
        for name, target in expected.items():
            with self.subTest(name=name):
                entry = entries[name]
                self.assertTrue(entry["allow_auto"])
                self.assertEqual(entry["method"], "gradient" if "side" in name or "diagonal" in name else "border")
                np.testing.assert_array_equal(unpack(entry["mask"], (240, 180)), target)

    def test_scoped_notes_multiple_objects_and_support(self):
        from PIL import ImageDraw
        for i in range(4):
            im = Image.new("RGB", (240, 180), "white")
            draw = ImageDraw.Draw(im)
            draw.ellipse((55+i, 15, 145, 125), fill="navy")
            if i == 2:
                draw.rectangle((172, 40, 212, 100), fill="orange")
            if i == 3:
                draw.rectangle((99, 110, 101, 179), fill="gray")
            im.save(self.src / f"{i}.png")
        report = adapt(self.src, self.out, "Modelo 3D de um suporte\n[1.png] mão segurando a peça")
        photos = report["images"]
        self.assertEqual([r["route"] for r in photos], ["candidate", "review", "review", "review"])
        for i, flag in enumerate(["reported_obstruction", "multiple_regions", "touches_frame"], 1):
            self.assertIn(flag, photos[i]["flags"])
        selection = json.loads(self.regions.read_text())
        self.assertTrue(selection["images"]["0.png"]["allow_auto"])
        self.assertFalse(selection["images"]["1.png"]["allow_auto"])
        selection["images"]["2.png"]["allow_auto"] = True
        selection["images"]["2.png"]["exclude"] = [[.7, 0, 1, 1]]
        self.regions.write_text(json.dumps(selection))
        result = match_directory(self.src, self.root / "comparison", regions=self.regions)
        self.assertEqual(result["unlocalized"], 2)
        self.assertLess(result["images"][2]["active_fraction"], photos[2]["mask"]["foreground_fraction"])

    def test_complex_background_proposal_needs_review(self):
        y, x = np.indices((180, 240))
        bg = np.where(((x//9+y//9)%2)[..., None], [122,160,183], [194,207,221]).astype("uint8")
        obj = (x-120)**2 + (y-90)**2 <= 53**2
        bg[obj] = [233, 20, 37]
        Image.fromarray(bg).save(self.src / "a.png")
        Image.fromarray(np.roll(bg, 6, axis=0)).save(self.src / "b.png")
        run = adapt(self.src, self.out)
        self.assertEqual(run["plan"]["routes"]["review"], 2)
        for record in run["images"]:
            self.assertIn("complex_scene", record["flags"])
        result = match_directory(self.src, self.root / "pending", regions=self.regions)
        self.assertEqual(result["unlocalized"], 2)
        selection = json.loads(self.regions.read_text())
        from rea3d.adaptive import unpack
        mask = unpack(selection["images"]["a.png"]["mask"], (240,180))
        self.assertGreater((mask & obj).sum()/(mask | obj).sum(), .95)
        selection["images"]["a.png"]["allow_auto"] = True
        self.regions.write_text(json.dumps(selection))
        result = match_directory(self.src, self.root / "reviewed", max_side=120, regions=self.regions)
        self.assertEqual(result["unlocalized"], 1)
        self.assertAlmostEqual(result["images"][0]["active_fraction"], mask.mean(), delta=.01)

    def test_legacy_regions_and_invalid_bitmap(self):
        selection = self.pair()
        selection["images"]["0.png"]["mask"] = {"width": 1024, "height": 40, "bits": "AAAA"}
        self.regions.write_text(json.dumps(selection))
        result = match_directory(self.src, self.root / "bad", regions=self.regions)
        self.assertTrue(result["incomplete"])
        selection["version"] = 1
        for item in selection["images"].values():
            del item["method"], item["mask"]
        self.regions.write_text(json.dumps(selection))
        result = match_directory(self.src, self.root / "legacy", regions=self.regions)
        self.assertEqual(result["pairs"][0]["status"], "candidate")
