"""Local demo: a chat window where a case is attached, the agent runs on it live and its steps appear as it works.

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
from chimera_agent.inputs import CLINICAL, PROMPT
from webapp.live import CaseFiles, LiveRuns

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


def card(directory: Path, case_id: str) -> dict:
    # The runner keeps a copy of the inputs it staged; runs downloaded from Kaggle have only the release to read.
    for path in (directory / "cases" / case_id / "input/task1/agent_input" / case_id / PROMPT, DATA / case_id / PROMPT):
        if path.exists():
            return read_json(path)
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
    record = card(directory, case_id)
    return {"trace": trace,
            "output": {"decision": read_json(output / DECISION_FILE), **read_json(output / REASONING_FILE)},
            "card": {k: record.get(k) for k in CARD_FIELDS}, "reference": reference(case_id),
            "run": {k: v for k, v in read_json(directory / "run_info.json").items() if k in ("system", "ollama_model")}}


# One case per kind the agent meets: the rule decides at PI-RADS 1-2 and 4-5, the PSA density at PI-RADS 3.
EXAMPLE_KINDS = ((("4", "5"), "None"), (("3",), None), (("1", "2"), None), (("4", "5"), "Positive"))


@app.get("/api/examples")
def examples() -> list[dict]:
    records = [read_json(d / PROMPT) for d in sorted(DATA.iterdir()) if (d / PROMPT).exists()] if DATA.exists() else []
    picked = []
    for pirads, bx in EXAMPLE_KINDS:
        match = next((r for r in records if str(r.get("pirads")) in pirads and (bx is None or r.get("bx") == bx)
                      and r not in picked), None)
        if match:
            picked.append(match)
    return [{"case_id": r["case_id"], **{k: r.get(k) for k in CARD_FIELDS}} for r in picked]


def start(case: CaseFiles) -> dict:
    try:
        return live.start(case)
    except RuntimeError as error:
        raise HTTPException(409, str(error))


@app.post("/api/live")
def start_live(case: CaseFiles) -> dict:
    return start(case)


@app.post("/api/live/example/{case_id}")
def start_example(case_id: str) -> dict:
    # Only the two agent-input files are read; the answer files next to them never reach the agent.
    if not NAME.fullmatch(case_id) or not (DATA / case_id / PROMPT).exists():
        raise HTTPException(404, "unknown case")
    return start(CaseFiles(prompt=read_json(DATA / case_id / PROMPT), clinical=read_json(DATA / case_id / CLINICAL)))


@app.get("/api/live")
def list_live() -> list[dict]:
    return live.cases()


@app.get("/api/live/{name}/{case_id}")
def live_status(name: str, case_id: str) -> dict:
    if not NAME.fullmatch(name) or not name.startswith("live_") or not NAME.fullmatch(case_id):
        raise HTTPException(404, "unknown live run")
    return live.status(name, case_id)
