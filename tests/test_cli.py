import json
import tempfile
import unittest
from pathlib import Path
from rea3d.cli import main, validate

def manifest():
    return {"schema_version": "1.0", "name": "Object", "scale": "relative",
            "evidence": [], "components": [], "dimensions": []}

class ManifestTests(unittest.TestCase):
    def test_init_never_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(main(["init", directory, "--name", "Object"]), 0)
            path = Path(directory) / "project.json"
            self.assertEqual(main(["validate", str(path)]), 0)
            self.assertEqual(main(["init", directory, "--name", "Other"]), 1)
            self.assertEqual(json.loads(path.read_text())["name"], "Object")

    def test_relative_cannot_claim_mm(self):
        data = manifest()
        data["dimensions"] = [{"id":"d1", "name":"width", "value": 50, "unit":"mm", "confidence":"inferred", "evidence_ids":[]}]
        self.assertTrue(any("relative project" in e for e in validate(data)))

    def test_missing_evidence(self):
        data = manifest()
        data["components"] = [{"id":"c1", "name":"base", "confidence":"observed", "evidence_ids":[]}]
        self.assertTrue(any("requires evidence" in e for e in validate(data)))

    def test_assembly_cycle(self):
        data = manifest()
        data["components"] = [{"id":"c1", "name":"base", "confidence":"inferred", "evidence_ids":[], "parent_id":"c2"},
                              {"id":"c2", "name":"arm", "confidence":"inferred", "evidence_ids":[], "parent_id":"c1"}]
        self.assertTrue(any("cycle" in e for e in validate(data)))

    def test_example(self):
        path = Path(__file__).resolve().parents[1] / "examples/nimbo-110/project.json"
        self.assertEqual(validate(json.loads(path.read_text())), [])
