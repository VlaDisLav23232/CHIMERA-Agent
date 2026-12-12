import json
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from chimera_agent.inputs import CLINICAL, PROMPT, unlabeled_cases
from evaluation.agreement import kappa
from labeling.prompt import DOCUMENTS, JSON_SCHEMA, VARIABLES, Label, case_text

WEIGHTS = {v: "noted" for v in VARIABLES}


def label(**changes) -> dict:
    return {"biopsy_decision": "yes", "confidence": "clear", "variable_weights": WEIGHTS,
            "reveal_sequence": ["radiology_report"], "free_text": "PI-RADS 5 lesion.", **changes}


class LabelTest(unittest.TestCase):
    def test_valid_label(self):
        self.assertEqual(Label.model_validate(label()).biopsy_decision, "yes")

    def test_invalid_labels_rejected(self):
        for changes in ({"biopsy_decision": "maybe"}, {"confidence": "sure"},
                        {"variable_weights": {**WEIGHTS, "extra": "noted"}},
                        {"variable_weights": {k: v for k, v in WEIGHTS.items() if k != "bx"}},
                        {"reveal_sequence": ["pathology_report"]},
                        {"reveal_sequence": ["psa_trend", "psa_trend"]}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                Label.model_validate(label(**changes))

    def test_schema_matches_label_vocabulary(self):
        self.assertEqual(set(JSON_SCHEMA["properties"]["variable_weights"]["required"]), set(VARIABLES))
        self.assertEqual(JSON_SCHEMA["properties"]["reveal_sequence"]["items"]["enum"], list(DOCUMENTS))


class CaseTextTest(unittest.TestCase):
    def test_reads_inputs_only(self):
        with tempfile.TemporaryDirectory() as temp:
            case = Path(temp) / "PT-x"
            case.mkdir()
            (case / PROMPT).write_text(json.dumps({"case_id": "PT-x", "task": 1, "age": 70, "pirads": "4"}))
            (case / CLINICAL).write_text(json.dumps({d: f"text of {d}" for d in DOCUMENTS}))
            (case / "prostate-biopsy-decision.json").write_text('"LABEL_SENTINEL"')
            (case / "prostate-biopsy-decision-reasoning.json").write_text('{"free_text": "LABEL_SENTINEL"}')
            text = case_text(case)
            self.assertNotIn("LABEL_SENTINEL", text)
            for d in DOCUMENTS:
                self.assertIn(f"text of {d}", text)

    def test_unexpected_documents_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            case = Path(temp) / "PT-x"
            case.mkdir()
            (case / PROMPT).write_text(json.dumps({"case_id": "PT-x", "task": 1}))
            (case / CLINICAL).write_text(json.dumps({"radiology_report": "r"}))
            with self.assertRaisesRegex(ValueError, "unexpected clinical documents"):
                case_text(case)


class UnlabeledTest(unittest.TestCase):
    def test_cases_outside_the_split(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("a", "b", "c", "d"):
                (root / "data" / name).mkdir(parents=True)
                (root / "data" / name / PROMPT).write_text("{}")
            (root / "data" / "no_prompt").mkdir()
            (root / "split.json").write_text('{"dev": ["a"], "test": ["b"]}')
            self.assertEqual(unlabeled_cases(root / "split.json", root / "data"), ["c", "d"])


class KappaTest(unittest.TestCase):
    def test_kappa(self):
        self.assertEqual(kappa(["yes", "no"] * 5, ["yes", "no"] * 5), 1.0)
        self.assertAlmostEqual(kappa(["yes", "yes", "no", "no"], ["yes", "no", "yes", "no"]), 0.0)
        self.assertIsNone(kappa(["yes"] * 4, ["yes"] * 4))
