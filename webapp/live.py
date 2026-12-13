"""Live runs of agent_v3 on one case in the challenge's input format.

A case is its two agent-input files: structured-prompt.json (the record shown up front) and the clinical-data file the
tools serve. They are written under data/live/<run>/ and run through the same runner as the Kaggle runs; the worker's
event log (chimera_agent.events) lets the page follow the agent while it works.
"""
import dataclasses
import json
import re
import secrets
import threading
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator

from chimera_agent.config import ROOT, load_settings
from chimera_agent.inputs import CLINICAL, PROMPT
from chimera_agent.run import run

LIVE = ROOT / "data" / "live"
RESULTS = ROOT / "results"
SYSTEM = "agent_v3"
CONFIG = ROOT / "configs" / "agent.json"
CASE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}")


class CaseFiles(BaseModel):
    """The two agent-input files of one case. Answer files are never accepted, so they cannot reach the agent."""
    model_config = ConfigDict(extra="forbid")
    prompt: dict
    clinical: dict

    @model_validator(mode="after")
    def one_task1_case(self) -> "CaseFiles":
        case_id = self.prompt.get("case_id")
        if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id):
            raise ValueError(f"{PROMPT} has no valid case_id")
        if self.prompt.get("task") != 1:
            raise ValueError(f"{PROMPT} is not a Task 1 case")
        if self.clinical.get("case_id", case_id) != case_id:
            raise ValueError(f"{CLINICAL} belongs to another case")
        return self

    @property
    def case_id(self) -> str:
        return self.prompt["case_id"]


def read_events(path: Path) -> list[dict]:
    if not path.exists():
        return []
    # The worker may be mid-write: a last line without its newline is read on the next poll.
    lines = path.read_text().split("\n")[:-1]
    return [json.loads(line) for line in lines if line]


class LiveRuns:
    """Starts one live run at a time: the Modal server holds a single model instance."""

    def __init__(self, live: Path = LIVE, results: Path = RESULTS, runner=run):
        self.live, self.results, self.runner = live, results, runner
        self.lock = threading.Lock()
        self.errors: dict[str, str] = {}

    def start(self, case: CaseFiles) -> dict:
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("Another case is still running")
        try:
            name = f"live_{secrets.token_hex(4)}"
            directory = self.live / name / case.case_id
            directory.mkdir(parents=True)
            (directory / PROMPT).write_text(json.dumps(case.prompt, indent=2))
            (directory / CLINICAL).write_text(json.dumps(case.clinical, indent=2))
            settings = dataclasses.replace(load_settings(CONFIG), data_dir=self.live / name)
            threading.Thread(target=self.execute, args=(settings, name, case.case_id), daemon=True).start()
        except BaseException:
            self.lock.release()
            raise
        return {"run": name, "case_id": case.case_id}

    def execute(self, settings, name: str, case_id: str) -> None:
        try:
            self.runner(settings, name, SYSTEM, [case_id])
        except Exception as error:
            self.errors[name] = str(error)
        finally:
            self.lock.release()

    def status(self, name: str, case_id: str) -> dict:
        # The phase is read from the files the runner writes, so it reflects what actually happened.
        run_dir = self.results / name
        case_dir = run_dir / "cases" / case_id
        events = read_events(case_dir / "work" / "events.jsonl")
        if (run_dir / "trace" / f"{case_id}.json").exists():
            return {"phase": "done", "events": events}
        info = json.loads((run_dir / "run_info.json").read_text()) if (run_dir / "run_info.json").exists() else {}
        # The manifest also records a failure from before a restart of this server, which self.errors does not.
        if name in self.errors or info.get("status") in ("failed", "partial", "interrupted"):
            record = info.get("cases", {}).get(case_id, {})
            log = case_dir / "worker.log"
            return {"phase": "failed", "events": events,
                    "error": record.get("error") or self.errors.get(name) or f"Run {info['status']}",
                    "log": "\n".join(log.read_text().splitlines()[-20:]) if log.exists() else ""}
        if (case_dir / "readiness.json").exists():
            return {"phase": "reasoning", "events": events}
        if (case_dir / "worker.log").exists():
            return {"phase": "connecting", "events": events}
        return {"phase": "starting", "events": events}

    def cases(self) -> list[dict]:
        found = []
        for run_dir in sorted(self.results.glob("live_*"), key=lambda d: d.stat().st_mtime, reverse=True):
            for trace in (run_dir / "trace").glob("*.json"):
                decision = json.loads(trace.read_text())["decision"]["biopsy_decision"]
                found.append({"run": run_dir.name, "case_id": trace.stem, "decision": "yes" if decision else "no"})
        return found
