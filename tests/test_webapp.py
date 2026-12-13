import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from chimera_agent.events import EventLog
from webapp import app as web
from webapp import live

TRACE = {"case_id": "PT-a", "system": "agent_v3", "gate": None, "calibrated": True, "evidence": [], "tool_calls": [],
         "agent_message": "", "checks": {"missing_citations": [], "unsupported_numbers": [], "ungrounded_weights": []},
         "decision": {"biopsy_decision": True, "confidence": "clear", "variable_weights": {}, "claims": []},
         "decision_attempts": 1, "escape_repairs": 0, "llm_calls": 2, "timings": {"agent_s": 1, "decision_s": 1, "total_s": 2}}
PROMPT = {"case_id": "PT-a", "task": 1, "pirads": "4", "bx": "None", "age": 70}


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
        case = root / "data/task1/PT-a"
        case.mkdir(parents=True)
        (case / "structured-prompt.json").write_text(json.dumps(PROMPT))
        (case / "prostate-biopsy-decision-clinical-data.json").write_text('{"radiology_report": "r"}')
        (case / "prostate-biopsy-decision.json").write_text('"no"')
        (case / "prostate-biopsy-decision-reasoning.json").write_text('{"confidence": "clear", "free_text": "ref"}')
        for attr, path in (("RESULTS", root / "results"), ("DATA", root / "data/task1"), ("PSEUDO", root / "data/pseudo")):
            patcher = mock.patch.object(web, attr, path)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(web.app)

    def test_case_detail_with_reference(self):
        detail = self.client.get("/api/runs/run1/cases/PT-a").json()
        self.assertEqual(detail["card"]["pirads"], "4")
        self.assertEqual((detail["reference"]["source"], detail["reference"]["decision"]), ("clinician", "no"))

    def test_path_escapes_rejected(self):
        for url in ("/api/runs/..%2Fdata/cases/PT-a", "/api/runs/nope/cases/PT-a", "/api/runs/run1/cases/..%2F..%2Fx"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_examples_come_from_the_release(self):
        (example,) = self.client.get("/api/examples").json()
        self.assertEqual((example["case_id"], example["pirads"]), ("PT-a", "4"))

    def test_example_sends_only_agent_input_files(self):
        with mock.patch.object(web.live, "start", return_value={"run": "live_x", "case_id": "PT-a"}) as start:
            self.assertEqual(self.client.post("/api/live/example/PT-a").status_code, 200)
        (case,), _ = start.call_args
        self.assertEqual((case.prompt, case.clinical), (PROMPT, {"radiology_report": "r"}))
        self.assertEqual(self.client.post("/api/live/example/..%2Fx").status_code, 404)

    def test_live_status_rejects_other_runs(self):
        self.assertEqual(self.client.get("/api/live/run1/PT-a").status_code, 404)


class LiveTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_invalid_case_files_rejected(self):
        for prompt, clinical in (({**PROMPT, "case_id": "../x"}, {}), ({**PROMPT, "task": 2}, {}),
                                 ({k: v for k, v in PROMPT.items() if k != "case_id"}, {}),
                                 (PROMPT, {"case_id": "PT-b"})):
            with self.subTest(prompt=prompt, clinical=clinical), self.assertRaises(ValueError):
                live.CaseFiles(prompt=prompt, clinical=clinical)
        with self.assertRaises(ValueError):
            live.CaseFiles(prompt=PROMPT, clinical={}, label="yes")

    def test_partial_last_event_line_waits(self):
        path = self.root / "events.jsonl"
        path.write_text('{"type": "tool_start"}\n{"type": "tool_')
        self.assertEqual(live.read_events(path), [{"type": "tool_start"}])

    def test_run_lifecycle(self):
        started, release = [], live.threading.Event()

        def runner(settings, name, system, cases):
            started.append((settings.data_dir, system, cases))
            release.wait(5)
            raise RuntimeError("Run failed")

        runs = live.LiveRuns(self.root / "live", self.root / "results", runner)
        case = live.CaseFiles(prompt=PROMPT, clinical={"radiology_report": "r"})
        job = runs.start(case)
        written = json.loads((self.root / "live" / job["run"] / "PT-a" / "structured-prompt.json").read_text())
        self.assertEqual((job["case_id"], written), ("PT-a", PROMPT))
        with self.assertRaises(RuntimeError):
            runs.start(case)
        release.set()
        for _ in range(50):
            if runs.lock.acquire(timeout=0.1):
                runs.lock.release()
                break
        self.assertEqual(started, [(self.root / "live" / job["run"], "agent_v3", ["PT-a"])])
        self.assertEqual(runs.status(job["run"], "PT-a")["phase"], "failed")


class EventLogTest(unittest.TestCase):
    def test_tool_and_model_calls_logged(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "work" / "events.jsonl"
            log, tool, model = EventLog(path), uuid.uuid4(), uuid.uuid4()
            log.on_tool_start({"name": "get_mri_report"}, "", run_id=tool, inputs={"case_id": "PT-a"})
            log.on_chat_model_start({}, [], run_id=model)
            log.on_llm_end(None, run_id=model)
            log.on_tool_end(mock.Mock(content="x" * 2000), run_id=tool)
            events = live.read_events(path)
        self.assertEqual([e["type"] for e in events], ["tool_start", "model_start", "model_end", "tool_end"])
        self.assertEqual((events[3]["tool"], len(events[3]["preview"])), ("get_mri_report", 600))
