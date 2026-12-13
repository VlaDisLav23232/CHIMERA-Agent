"""Local demo: run the agent on a new case, and browse the traced runs case by case.

Everything is served from results/ and data/ on this machine, which hold patient information: bind to localhost only.
"""
import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from chimera_agent.config import ROOT
from chimera_agent.evidence import DecisionRecord, EvidenceItem, ToolCallRecord, run_checks
from chimera_agent.inputs import PROMPT
from chimera_agent.run import TRACED
from webapp.live import LIVE, LiveRuns, NewCase

RESULTS = ROOT / "results"
DATA = ROOT / "data" / "task1"
PSEUDO = ROOT / "data" / "pseudo_task1"
STATIC = Path(__file__).parent / "static"
DECISION_FILE = "prostate-biopsy-decision.json"
REASONING_FILE = "prostate-biopsy-decision-reasoning.json"
# Fields of the structured record shown on the case card.
CARD_FIELDS = ("age", "psa", "psad", "psav", "vol", "pirads", "bx", "dre", "cspca", "months")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")

app = FastAPI(title="CHIMERA-Agent demo")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
live = LiveRuns()


def run_dir(name: str) -> Path:
    if not NAME.fullmatch(name) or not (RESULTS / name / "run_info.json").exists():
        raise HTTPException(404, "unknown run")
    return RESULTS / name


def read_json(path: Path):
    return json.loads(path.read_text())


def card(case_id: str) -> dict:
    # Challenge cases live in the release, cases typed into the form under data/live/.
    for root in (DATA, LIVE):
        if (root / case_id / PROMPT).exists():
            return read_json(root / case_id / PROMPT)
    raise HTTPException(404, "unknown case record")


def reference(case_id: str) -> dict | None:
    # The clinician's form where the organizers gave one, else the pseudo-label, else nothing.
    for source, root in (("clinician", DATA), ("pseudo-label", PSEUDO)):
        if (root / case_id / DECISION_FILE).exists():
            return {"source": source, "decision": read_json(root / case_id / DECISION_FILE),
                    **read_json(root / case_id / REASONING_FILE)}
    return None


@app.get("/")
def index() -> FileResponse:
    # Revalidated on every load, so the versioned asset links in it take effect after an update.
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/runs")
def list_runs() -> list[dict]:
    found = []
    for d in sorted(RESULTS.iterdir()):
        if (d / "trace").is_dir() and (d / "run_info.json").exists() and not d.name.startswith("live_"):
            info = read_json(d / "run_info.json")
            if info.get("system") in TRACED:
                found.append({"name": d.name, "system": info["system"], "model": info.get("ollama_model"),
                              "status": info.get("status"), "cases": len(list((d / "trace").glob("*.json")))})
    return found


@app.get("/api/runs/{name}/cases")
def list_cases(name: str) -> list[dict]:
    rows = []
    for path in sorted((run_dir(name) / "trace").glob("*.json")):
        trace = read_json(path)
        record = card(trace["case_id"])
        ref = reference(trace["case_id"])
        rows.append({"case_id": trace["case_id"], "decision": "yes" if trace["decision"]["biopsy_decision"] else "no",
                     "confidence": trace["decision"]["confidence"], "pirads": record.get("pirads"), "bx": record.get("bx"),
                     "reference": ref and {"source": ref["source"], "decision": ref["decision"]}})
    return rows


@app.get("/api/runs/{name}/cases/{case_id}")
def case_detail(name: str, case_id: str) -> dict:
    directory = run_dir(name)
    if not NAME.fullmatch(case_id) or not (directory / "trace" / f"{case_id}.json").exists():
        raise HTTPException(404, "unknown case")
    trace = read_json(directory / "trace" / f"{case_id}.json")
    # Checks are re-run with the current code, so traces recorded before a check was fixed show the fixed result.
    trace["checks"] = run_checks(DecisionRecord.model_validate(trace["decision"]),
                                 [EvidenceItem.model_validate(e) for e in trace["evidence"]],
                                 [ToolCallRecord.model_validate(c) for c in trace["tool_calls"]]).model_dump()
    output = directory / "output" / "task1" / case_id
    record = card(case_id)
    return {"trace": trace,
            "output": {"decision": read_json(output / DECISION_FILE), **read_json(output / REASONING_FILE)},
            "card": {k: record.get(k) for k in CARD_FIELDS}, "reference": reference(case_id),
            "run": {k: v for k, v in read_json(directory / "run_info.json").items() if k in ("system", "ollama_model")}}


@app.post("/api/live")
def start_live(case: NewCase) -> dict:
    try:
        return live.start(case)
    except RuntimeError as error:
        raise HTTPException(409, str(error))


@app.get("/api/live")
def list_live() -> list[dict]:
    return live.cases()


@app.get("/api/live/{name}/{case_id}")
def live_status(name: str, case_id: str) -> dict:
    if not NAME.fullmatch(name) or not name.startswith("live_") or not NAME.fullmatch(case_id):
        raise HTTPException(404, "unknown live run")
    return live.status(name, case_id)
