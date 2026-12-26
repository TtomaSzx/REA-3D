"""Region proposals are hypotheses. Use labelled synthetic data for location tests."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from rea3d.cli import main
from rea3d.context import _detections, category, mentioned_category, hand_boxes

try:
    from PIL import Image
    import numpy as np
    import cv2
except ImportError:
    cv2 = None
else:
    from rea3d.adaptive import adapt
    from rea3d.matching import match_directory


class ContextTests(unittest.TestCase):
    def test_portuguese_priority_and_ambiguity(self):
        self.assertEqual(category(" XÍCARA "), "cup")
        self.assertEqual(mentioned_category("Quero modelar esta moto."), "motorcycle")
        self.assertIsNone(mentioned_category("mesa e cadeira"))
        self.assertIsNone(mentioned_category("Não quero a cadeira"))
        self.assertIsNone(mentioned_category("mãos ao fundo"))
        self.assertIsNone(category("suporte articulado"))

    def test_reject_incorrect_semantic_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            for extra in [["--hands"], ["--semantic"], ["--reference", "x"]]:
                self.assertEqual(main(["vision", "adapt", "--request", "peça",
                                       "--output", str(out), *extra]), 1)
            for target in ["", "suporte articulado", "a"*101]:
                self.assertEqual(main(["vision", "adapt", tmp, "--output", str(out), "--target", target]), 1)
            self.assertFalse(out.exists())

    def test_filter_clip_and_rank(self):
        rows = [["chair", .9, [0,0,1,1]], ["cup", .55, [-.1,.4,.6,.9]],
                ["cup", .34, [0,0,1,1]], ["cup", .5, [1.2, 0, .2, .1]]]
        objects = _detections(rows, "cup")
        self.assertEqual([o["class"] for o in objects], ["cup", "chair"])
        self.assertEqual(objects[0]["box"], [0.,.4,.5,1.])
        self.assertTrue(objects[0]["requested"])
        for row in [[[], .7, [0]*4], ["cup", float("nan"), [0]*4], ["cup", .8, [1]], [1]]:
            with self.assertRaises(ValueError):
                _detections([row], None)


@unittest.skipIf(cv2 is None, "requires Vision")
class RecognitionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.photos = self.root / "photos"
        self.photos.mkdir()
        self.out = self.root / "out"
        rng = np.random.default_rng(104)
        patch = rng.integers(0, 256, (160, 200), dtype=np.uint8)
        self.ref = self.root / "crop.png"
        Image.fromarray(patch).save(self.ref)
        for i, (x, y) in enumerate([(30, 60), (90, 100), (None, None)]):
            image = rng.integers(100, 160, (300, 400), dtype=np.uint8)
            if x is not None:
                image[y:y+160, x:x+200] = patch
            Image.fromarray(image).save(self.photos / f"{i}.png")

    def test_transfer_reference_and_abstain(self):
        report = adapt(self.photos, self.out, target="face da peça", reference=self.ref)
        self.assertEqual(report["plan"]["recognition"]["photos_with_target"], 2)
        for entry, (x,y) in zip(report["images"], [(30,60),(90,100)]):
            loc = entry["suggestions"][0]
            self.assertGreaterEqual(loc["inliers"], 12)
            np.testing.assert_allclose(np.array(loc["box"])*[400,300,400,300],
                                       [x,y,x+200,y+160], atol=2)
        self.assertFalse(report["images"][2]["suggestions"])
        pending = match_directory(self.photos, self.root/"pending", regions=self.out/"regions.json")
        self.assertEqual(pending["unlocalized"], 3)
        self.assertEqual(pending["graph"]["edges"], [])

    def test_identical_source_and_featureless_reference(self):
        source = self.photos / "copy.png"
        source.write_bytes(self.ref.read_bytes())
        report = adapt(source, self.out, reference=self.ref)
        self.assertEqual(report["images"][0]["reference_status"], "source_image")
        Image.new("L", (80,80)).save(self.ref)
        with self.assertRaisesRegex(ValueError, "detalhes"):
            adapt(self.photos, self.root/"blank", reference=self.ref)

    def test_detector_failure_is_reported_per_photo(self):
        with patch("rea3d.context.Detector") as detector:
            detector.return_value.predict.side_effect = [ValueError("private"), [], []]
            r = adapt(self.photos, self.out, semantic=True, request="modelo de uma xícara")
            self.assertTrue(r["incomplete"])
            self.assertEqual(r["plan"]["recognition"]["class"], "cup")
            self.assertEqual(r["plan"]["unique_photos"], 2)
            self.assertNotIn("private", json.dumps(r))
            self.assertFalse(any(row["allow_auto"] for row in
                                 json.loads((self.out/"regions.json").read_bytes())["images"].values()))

    def test_optional_dependencies_are_not_required_by_default(self):
        with patch("rea3d.context.shutil.which", return_value=None):
            with self.assertRaisesRegex(ValueError, "Node"):
                adapt(self.photos, self.out, semantic=True)
            self.assertFalse(self.out.exists())
            self.assertFalse(adapt(self.photos, self.out)["incomplete"])

    def test_hand_box_does_not_use_handedness_as_confidence(self):
        points = [SimpleNamespace(x=i/20, y=i/25) for i in range(21)]
        hands = [SimpleNamespace(landmark=points)]
        model = SimpleNamespace(process=lambda rgb: SimpleNamespace(multi_hand_landmarks=hands))
        boxes = hand_boxes(model, np.zeros((120,160,3),np.uint8), None)
        self.assertEqual(boxes[0]["box"], [0.,0.,1.,.8])
        self.assertNotIn("score", boxes[0])
        self.assertFalse(boxes[0]["requested"])
