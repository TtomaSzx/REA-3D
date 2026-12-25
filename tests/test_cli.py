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


def dimension(**changes):
    data = {"id": "d1", "name": "width", "value": None, "unit": None,
            "confidence": "unknown", "evidence_ids": []}
    data.update(changes)
    return data


def calibrated():
    data = manifest()
    data["scale"] = "calibrated"
    data["evidence"] = [
        {"id": "e1", "kind": "measurement", "source": "Synthetic primary measurement"},
        {"id": "e2", "kind": "measurement", "source": "Synthetic control measurement"},
    ]
    data["dimensions"] = [dimension(value=100, unit="mm", confidence="observed",
                                    evidence_ids=["e1", "e2"])]
    data["calibration"] = {
        "scope": "Synthetic width only", "dimension_id": "d1",
        "measurement_evidence_id": "e1", "method": "ruler",
        "uncertainty_mm": 0.5,
        "verification": {"evidence_id": "e2", "method": "caliper",
                         "reviewer": "Synthetic reviewer", "value_mm": 100.2,
                         "uncertainty_mm": 0.1, "max_deviation_mm": 0.5},
    }
    return data


class HardeningTests(unittest.TestCase):
    def test_wrong_types_return_errors(self):
        for kind in ([], {}, True, 1, None, "bad"):
            with self.subTest(kind=kind):
                data = manifest()
                data["evidence"] = [{"id": "e1", "kind": kind, "source": "test"}]
                self.assertTrue(validate(data))
        for confidence in ([], {}, True, 1, None, "bad"):
            with self.subTest(confidence=confidence):
                data = manifest()
                data["dimensions"] = [dimension(confidence=confidence)]
                self.assertTrue(validate(data))

    def test_cli_malformed_inputs_no_traceback(self):
        from contextlib import redirect_stdout
        from io import StringIO
        bad = manifest()
        bad["evidence"] = [{"id": "e1", "kind": [], "source": "test"}]
        bad2 = manifest()
        bad2["dimensions"] = [dimension(confidence={})]
        for raw in (json.dumps(bad), json.dumps(bad2), "{", "[]",
                    '{"x": NaN}', '{"x": Infinity}', '{"x": 1e999}',
                    '{"x": 1, "x": 2}', "[" * 3000 + "]" * 3000):
            with self.subTest(raw=raw[:80]), tempfile.TemporaryDirectory() as directory:
                p = Path(directory) / "project.json"
                p.write_text(raw)
                for cmd in ("validate", "report"):
                    out = StringIO()
                    with redirect_stdout(out):
                        self.assertEqual(main([cmd, str(p)]), 1)
                    self.assertIn("ERROR:", out.getvalue())
                    self.assertNotIn("Traceback", out.getvalue())

    def test_numeric_values(self):
        for value in (True, False, 0, -1, [], {}, "10", float("nan"), float("inf")):
            data = manifest()
            data["dimensions"] = [dimension(value=value, unit="relative", confidence="inferred")]
            with self.subTest(value=value):
                self.assertTrue(validate(data))

    def test_semantic_references_and_duplicates(self):
        data = manifest()
        data["components"] = [
            {"id": "c", "name": "C", "confidence": "inferred", "evidence_ids": ["missing"],
             "parent_id": "missing"}]
        errors = validate(data)
        self.assertTrue(any("evidence reference" in e for e in errors))
        self.assertTrue(any("invalid parent" in e for e in errors))
        data["dimensions"] = [dimension(id="c")]
        self.assertTrue(any("duplicate id" in e for e in validate(data)))

    def test_large_assembly(self):
        data = manifest()
        data["components"] = [{"id": str(i), "name": "part", "confidence": "inferred",
                               "evidence_ids": [], "parent_id": str(i+1) if i < 3000 else None}
                              for i in range(3001)]
        self.assertEqual(validate(data), [])
        data["components"][-1]["parent_id"] = "0"
        self.assertTrue(any("cycle" in e for e in validate(data)))

    def test_calibrated_requires_complete_record(self):
        data = manifest()
        data["scale"] = "calibrated"
        data["evidence"] = [{"id": "e1", "kind": "measurement", "source": "test"}]
        self.assertTrue(validate(data))
        self.assertEqual(validate(calibrated()), [])

    def test_calibration_rejects_insufficient_controls(self):
        from copy import deepcopy
        cases = []
        for field in ("scope", "dimension_id", "measurement_evidence_id", "method", "uncertainty_mm", "verification"):
            data = calibrated(); del data["calibration"][field]; cases.append(data)
        for field in ("evidence_id", "method", "reviewer", "value_mm", "uncertainty_mm", "max_deviation_mm"):
            data = calibrated(); del data["calibration"]["verification"][field]; cases.append(data)
        for field, value in (("evidence_id", "e1"), ("evidence_id", "missing"), ("value_mm", 120),
                             ("max_deviation_mm", 0), ("reviewer", [])):
            data = calibrated(); data["calibration"]["verification"][field] = value; cases.append(data)
        data = calibrated(); data["evidence"][1]["source"] = data["evidence"][0]["source"]; cases.append(data)
        data = calibrated(); data["evidence"][1]["kind"] = "photo"; cases.append(data)
        data = calibrated(); data["dimensions"][0]["evidence_ids"] = ["e1"]; cases.append(data)
        data = calibrated(); data["dimensions"][0]["confidence"] = "inferred"; cases.append(data)
        data = calibrated(); data["calibration"]["dimension_id"] = "e1"; cases.append(data)
        for i, data in enumerate(cases):
            with self.subTest(case=i):
                self.assertTrue(validate(deepcopy(data)))


class SchemaParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from jsonschema import Draft202012Validator
        path = Path(__file__).resolve().parents[1] / "schemas/project.schema.json"
        schema = json.loads(path.read_text())
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)

    def test_structural_parity(self):
        from rea3d.cli import structure_errors
        cases = [(manifest(), True), (calibrated(), True)]
        for missing in ("value", "unit", "id", "name", "confidence", "evidence_ids"):
            d = dimension(); del d[missing]
            data = manifest(); data["dimensions"] = [d]; cases.append((data, False))
        for d, expected in [
            (dimension(), True), (dimension(unit="mm"), True),
            (dimension(unit="cm"), False), (dimension(unit=[]), False),
            (dimension(confidence={}), False), (dimension(name="  "), False),
            (dimension(evidence_ids=[{}]), False), (dimension(evidence_ids=[" "]), False),
            (dimension(value=20, unit="relative", confidence="inferred"), True),
            (dimension(value=20, unit="mm", confidence="inferred"), False),
            (dimension(value=20, unit=None, confidence="inferred"), False),
            (dimension(value=20, unit="relative"), False),
            (dimension(value=True, unit="relative", confidence="inferred"), False),
            (dimension(confidence="observed"), False),
        ]:
            data = manifest(); data["dimensions"] = [d]; cases.append((data, expected))
        for kind in ([], {}, None, "bad"):
            data = manifest(); data["evidence"] = [{"id": "e", "kind": kind, "source": "test"}]
            cases.append((data, False))
        data = calibrated(); del data["calibration"]["verification"]["reviewer"]; cases.append((data, False))
        data = calibrated(); data["calibration"]["uncertainty_mm"] = 0; cases.append((data, False))
        data = manifest(); data["calibration"] = {}; cases.append((data, False))
        data = manifest(); data["scale"] = "calibrated"; cases.append((data, False))
        data = manifest(); data["components"] = [{"id":"c","name":"C","confidence":"inferred","evidence_ids":[],"parent_id":[]}]; cases.append((data, False))
        for i, (data, expected) in enumerate(cases):
            with self.subTest(case=i):
                self.assertEqual(self.validator.is_valid(data), expected)
                self.assertEqual(not structure_errors(data), expected)
                self.assertEqual(not validate(data), expected)

    def test_schema_is_not_semantic_validator(self):
        data = manifest()
        data["components"] = [{"id": "c", "name": "C", "confidence": "inferred",
                               "evidence_ids": ["missing"], "parent_id": "c"}]
        self.assertTrue(self.validator.is_valid(data))
        self.assertTrue(validate(data))
