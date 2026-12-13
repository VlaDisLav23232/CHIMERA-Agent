"""Live runs of agent_v3 on a case typed into the demo form.

A new case is written in the challenge's input format (structured-prompt.json and the clinical-data file the tools
serve) under data/live/, then run through the same runner as the Kaggle runs. Values the dataset derives (PSA density,
velocity, prior PSA, the encounter type) are derived here the same way, so the agent sees a record shaped like a real one.
"""
import dataclasses
import json
import re
import secrets
import threading
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from chimera_agent.config import ROOT, load_settings
from chimera_agent.inputs import CLINICAL, PROMPT
from chimera_agent.run import run

LIVE = ROOT / "data" / "live"
RESULTS = ROOT / "results"
SYSTEM = "agent_v3"
CONFIG = ROOT / "configs" / "agent.json"
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MONTH_YEAR = re.compile(rf"({'|'.join(MONTHS)}) (\d{{4}})")
ENCOUNTER = {"None": "Follow-up - PSA + MRI", "Negative": "Re-evaluation - prior negative biopsy",
             "Positive": "Re-evaluation - prior PCa diagnosis"}


class PsaPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: str
    val: float = Field(gt=0, lt=1000)

    @field_validator("date")
    @classmethod
    def month_year(cls, value: str) -> str:
        if not MONTH_YEAR.fullmatch(value):
            raise ValueError("PSA dates are written like 'Mar 2026'")
        return value


class NewCase(BaseModel):
    """What the form collects: the values a urologist sees up front, plus the documents the agent's tools serve."""
    model_config = ConfigDict(extra="forbid")
    age: int = Field(ge=30, le=100)
    pirads: Literal["1", "2", "3", "4", "5"]
    vol: float = Field(gt=0, lt=500)
    dre: Literal["Normal", "Nodus", "Suspicious", "Abnormal", "Not done"]
    bx: Literal["None", "Negative", "Positive"]
    months: int = Field(ge=0, le=240)
    cspca: float | None = Field(default=None, ge=0, le=1)
    family_history: Literal["Yes", "No", "Unknown"]
    medhx: str = Field(default="Not reported", max_length=300)
    meds: str = Field(default="None", max_length=300)
    psa_trend: list[PsaPoint] = Field(min_length=1, max_length=12)
    mri_report: str = Field(min_length=20, max_length=6000)
    previous_note: str = Field(min_length=10, max_length=4000)

    @field_validator("psa_trend")
    @classmethod
    def chronological(cls, points: list[PsaPoint]) -> list[PsaPoint]:
        months = [month_index(p.date) for p in points]
        if months != sorted(months):
            raise ValueError("PSA measurements must be in chronological order")
        return points


def month_index(value: str) -> int:
    month, year = MONTH_YEAR.fullmatch(value).groups()
    return int(year) * 12 + MONTHS.index(month)


def day_month_year(day: date) -> str:
    return f"{day.day:02d} {MONTHS[day.month - 1]} {day.year}"


def derived(case: NewCase) -> dict:
    """The record's computed values: latest and prior PSA, PSA density and velocity over the whole history."""
    first, last = case.psa_trend[0], case.psa_trend[-1]
    years = (month_index(last.date) - month_index(first.date)) / 12
    return {"psa": last.val, "psap": case.psa_trend[-2].val if len(case.psa_trend) > 1 else None,
            "psad": round(last.val / case.vol, 2),
            "psav": round((last.val - first.val) / years, 2) if years > 0 else None}


def case_files(case_id: str, case: NewCase, today: date) -> tuple[dict, dict]:
    values = derived(case)
    stamp = day_month_year(today)
    prompt = {"case_id": case_id, "pid": case_id, "task": 1, "age": case.age, "months": case.months,
              "pirads": case.pirads, "vol": case.vol, "dre": case.dre, "bx": case.bx, "cspca": case.cspca,
              "medhx": case.medhx, "meds": case.meds, "notes": "", "pmhx": [], "allergies": [], "vitals": {},
              "note_sections": [], "recent_other": [], "enc_dept": "Urology - outpatient", "enc_date": stamp,
              "enc_type": ENCOUNTER[case.bx], "active_treatment_flag": 0, **values}
    clinical = {"radiology_report": case.mri_report,
                "previous_notes": [{"date": stamp, "author": "Referring clinician", "text": case.previous_note}],
                "psa_trend": [p.model_dump() for p in case.psa_trend],
                "laboratory_results": [{"name": "PSA", "val": f"{values['psa']} ng/mL", "date": stamp,
                                        "flag": "H" if values["psa"] > 4 else ""}],
                "family_history": case.family_history}
    return prompt, clinical


class LiveRuns:
    """Starts one live run at a time: the Modal server holds a single model instance."""

    def __init__(self, live: Path = LIVE, results: Path = RESULTS, runner=run):
        self.live, self.results, self.runner = live, results, runner
        self.lock = threading.Lock()
        self.errors: dict[str, str] = {}

    def start(self, case: NewCase) -> dict:
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("Another case is still running")
        try:
            token = secrets.token_hex(4)
            case_id, name = f"NEW-{token}", f"live_{token}"
            directory = self.live / case_id
            directory.mkdir(parents=True)
            prompt, clinical = case_files(case_id, case, date.today())
            (directory / PROMPT).write_text(json.dumps(prompt, indent=2))
            (directory / CLINICAL).write_text(json.dumps(clinical, indent=2))
            settings = dataclasses.replace(load_settings(CONFIG), data_dir=self.live)
            threading.Thread(target=self.execute, args=(settings, name, case_id), daemon=True).start()
        except BaseException:
            self.lock.release()
            raise
        return {"run": name, "case_id": case_id}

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
        if (run_dir / "trace" / f"{case_id}.json").exists():
            return {"phase": "done"}
        info = json.loads((run_dir / "run_info.json").read_text()) if (run_dir / "run_info.json").exists() else {}
        # The manifest also records a failure from before a restart of this server, which self.errors does not.
        if name in self.errors or info.get("status") in ("failed", "partial", "interrupted"):
            record = info.get("cases", {}).get(case_id, {})
            log = case_dir / "worker.log"
            return {"phase": "failed", "error": record.get("error") or self.errors.get(name) or f"Run {info['status']}",
                    "log": "\n".join(log.read_text().splitlines()[-20:]) if log.exists() else ""}
        if (case_dir / "readiness.json").exists():
            return {"phase": "reasoning"}
        if (case_dir / "worker.log").exists():
            return {"phase": "connecting"}
        return {"phase": "starting"}

    def cases(self) -> list[dict]:
        found = []
        for run_dir in sorted(self.results.glob("live_*"), key=lambda d: d.stat().st_mtime, reverse=True):
            for trace in (run_dir / "trace").glob("*.json"):
                found.append({"run": run_dir.name, "case_id": trace.stem})
        return found
