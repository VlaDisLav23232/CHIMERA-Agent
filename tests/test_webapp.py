import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from webapp import app as web
from webapp import live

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
        for attr, path in (("RESULTS", root / "results"), ("DATA", root / "data/task1"), ("PSEUDO", root / "data/pseudo"),
                           ("LIVE", root / "data/live")):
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

    def test_live_runs_hidden_from_recorded_runs(self):
        hidden = Path(web.RESULTS) / "live_ab"
        (hidden / "trace").mkdir(parents=True)
        (hidden / "run_info.json").write_text(json.dumps({"system": "agent_v3", "status": "succeeded"}))
        self.assertEqual([r["name"] for r in self.client.get("/api/runs").json()], ["run1"])

    def test_live_status_rejects_other_runs(self):
        self.assertEqual(self.client.get("/api/live/run1/PT-a").status_code, 404)


CASE = {"age": 64, "pirads": "3", "vol": 40, "dre": "Normal", "bx": "None", "months": 3, "family_history": "No",
        "psa_trend": [{"date": "Jan 2025", "val": 5.0}, {"date": "Jan 2026", "val": 8.0}],
        "mri_report": "Single PI-RADS 3 lesion in the left peripheral zone.", "previous_note": "Rising PSA, referred."}


class LiveTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_derived_values_follow_the_record(self):
        prompt, clinical = live.case_files("NEW-1", live.NewCase(**CASE), live.date(2026, 3, 5))
        self.assertEqual((prompt["psa"], prompt["psap"], prompt["psad"], prompt["psav"]), (8.0, 5.0, 0.2, 3.0))
        self.assertEqual((prompt["enc_date"], prompt["enc_type"]), ("05 Mar 2026", "Follow-up - PSA + MRI"))
        self.assertEqual(clinical["laboratory_results"][0]["flag"], "H")

    def test_single_psa_has_no_velocity(self):
        prompt, _ = live.case_files("NEW-1", live.NewCase(**{**CASE, "psa_trend": CASE["psa_trend"][:1]}),
                                    live.date(2026, 3, 5))
        self.assertEqual((prompt["psap"], prompt["psav"]), (None, None))

    def test_invalid_cases_rejected(self):
        for change in ({"psa_trend": CASE["psa_trend"][::-1]}, {"psa_trend": [{"date": "2026-01", "val": 5}]},
                       {"pirads": "6"}, {"label": "yes"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                live.NewCase(**{**CASE, **change})

    def test_run_lifecycle(self):
        started, release = [], live.threading.Event()

        def runner(settings, name, system, cases):
            started.append((settings.data_dir, system, cases))
            release.wait(5)
            raise RuntimeError("Run failed")

        runs = live.LiveRuns(self.root / "live", self.root / "results", runner)
        job = runs.start(live.NewCase(**CASE))
        written = json.loads((self.root / "live" / job["case_id"] / "structured-prompt.json").read_text())
        self.assertEqual((written["case_id"], written["task"]), (job["case_id"], 1))
        with self.assertRaises(RuntimeError):
            runs.start(live.NewCase(**CASE))
        release.set()
        for _ in range(50):
            if runs.lock.acquire(timeout=0.1):
                runs.lock.release()
                break
        self.assertEqual(started, [(self.root / "live", "agent_v3", [job["case_id"]])])
        self.assertEqual(runs.status(job["run"], job["case_id"])["phase"], "failed")
