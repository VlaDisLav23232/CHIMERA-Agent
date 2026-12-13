import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from webapp import app as web

TRACE = {"case_id": "PT-a", "system": "agent_v3", "gate": None, "calibrated": True, "evidence": [], "tool_calls": [],
         "agent_message": "", "checks": {"missing_citations": [], "unsupported_numbers": [], "ungrounded_weights": []},
         "decision": {"biopsy_decision": True, "confidence": "clear", "variable_weights": {}, "claims": []},
         "decision_attempts": 1, "escape_repairs": 0, "llm_calls": 2, "timings": {"agent_s": 1, "decision_s": 1, "total_s": 2}}


class WebappTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        run = root / "results/run1"
        (run / "trace").mkdir(parents=True)
        (run / "output/task1/PT-a").mkdir(parents=True)
        (run / "run_info.json").write_text(json.dumps({"system": "agent_v3", "ollama_model": "m", "status": "succeeded"}))
        (run / "trace/PT-a.json").write_text(json.dumps(TRACE))
        (run / "output/task1/PT-a/prostate-biopsy-decision.json").write_text('"yes"')
        (run / "output/task1/PT-a/prostate-biopsy-decision-reasoning.json").write_text(json.dumps(
            {"confidence": "clear", "variable_weights": {}, "reveal_sequence": [], "free_text": "x"}))
        for name, decision in (("data/task1/PT-a", "no"),):
            (root / name).mkdir(parents=True)
            (root / name / "structured-prompt.json").write_text('{"pirads": "4", "bx": "None", "age": 70}')
            (root / name / "prostate-biopsy-decision.json").write_text(json.dumps(decision))
            (root / name / "prostate-biopsy-decision-reasoning.json").write_text(
                '{"confidence": "clear", "free_text": "ref"}')
        for attr, path in (("RESULTS", root / "results"), ("DATA", root / "data/task1"), ("PSEUDO", root / "data/pseudo")):
            patcher = mock.patch.object(web, attr, path)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(web.app)

    def test_runs_and_cases(self):
        self.assertEqual([r["name"] for r in self.client.get("/api/runs").json()], ["run1"])
        (case,) = self.client.get("/api/runs/run1/cases").json()
        self.assertEqual((case["decision"], case["reference"]), ("yes", {"source": "clinician", "decision": "no"}))
        detail = self.client.get("/api/runs/run1/cases/PT-a").json()
        self.assertEqual(detail["card"]["pirads"], "4")

    def test_path_escapes_rejected(self):
        for url in ("/api/runs/..%2Fdata/cases", "/api/runs/nope/cases", "/api/runs/run1/cases/..%2F..%2Fx"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
