"""Optional end-to-end test with locally installed models and scikit-image test photos."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from importlib.util import find_spec

from rea3d.cli import main
from rea3d.context import Detector


class ModelSmoke(unittest.TestCase):
    def test_local_categories_and_hand_controls(self):
        data = Path(find_spec("skimage").origin).parent / "data"
        names = ["motorcycle_left.png", "motorcycle_right.png", "coffee.png",
                 "clock_motion.png", "coins.png", "rocket.jpg"]
        with tempfile.TemporaryDirectory() as tmp:
            photos, out = Path(tmp)/"photos", Path(tmp)/"output"
            photos.mkdir()
            for name in names:
                shutil.copyfile(data/name, photos/name)
            with patch.object(Detector, "_start", autospec=True, side_effect=Detector._start) as starts:
                code = main(["vision", "adapt", str(photos), "--output", str(out),
                             "--semantic", "--hands", "--request", "Quero modelar a motocicleta."])
                self.assertEqual(code, 0)
                starts.assert_called_once()
                self.assertIsNone(starts.call_args.args[0].worker)
            report = json.loads((out/"adapt-report.json").read_text(encoding="utf8"))
            self.assertFalse(report["incomplete"])
            views = {r["path"]: r["suggestions"] for r in report["images"]}
            self.assertEqual({name for name, items in views.items() if any(o["requested"] for o in items)},
                             set(names[:2]))
            self.assertTrue(any(o["class"] == "cup" for o in views["coffee.png"]))
            self.assertFalse(any(o["class"] == "hand" for items in views.values() for o in items))
            self.assertEqual(report["plan"]["routes"]["candidate"], 0)


if __name__ == "__main__":
    unittest.main()
