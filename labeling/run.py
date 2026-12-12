import argparse
import hashlib
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from chimera_agent.config import ROOT
from chimera_agent.inputs import PROMPT
from labeling.prompt import JSON_SCHEMA, SYSTEM_PROMPT, Label, case_text, examples_block

DATA_DIR = ROOT / "data" / "task1"
LABELS_DIR = ROOT / "results" / "labels"
DECISION_FILE = "prostate-biopsy-decision.json"
REASONING_FILE = "prostate-biopsy-decision-reasoning.json"
CALL_TIMEOUT = 600


def dev_cases() -> list[str]:
    return sorted(json.loads((ROOT / "splits/task1.json").read_text())["dev"])


@dataclass(frozen=True)
class ClaudeCLI:
    """Claude through its command-line client: no tools, no project context, schema-constrained output."""
    model: str
    effort: str
    # The 60 dev cases with the clinicians' forms as worked examples; such a labeler never labels a dev case.
    examples: bool = False

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT + (examples_block([DATA_DIR / c for c in dev_cases()]) if self.examples else "")

    def __call__(self, text: str, system: str) -> tuple[dict, dict]:
        # An empty working directory keeps project instruction files out of the labeler's context.
        with tempfile.TemporaryDirectory() as empty:
            (Path(empty) / "system.txt").write_text(system)
            done = subprocess.run(
                ["claude", "-p", "--model", self.model, "--effort", self.effort, "--system-prompt-file", "system.txt",
                 "--json-schema", json.dumps(JSON_SCHEMA), "--output-format", "json", "--tools", "",
                 "--no-session-persistence", "--strict-mcp-config"],
                input=text, capture_output=True, text=True, cwd=empty, timeout=CALL_TIMEOUT)
        if done.returncode:
            raise RuntimeError(f"claude exited {done.returncode}: {done.stderr[-500:]}")
        out = json.loads(done.stdout)
        if out.get("is_error") or "structured_output" not in out:
            raise RuntimeError(f"claude returned no structured output: {out.get('subtype')}")
        meta = {"models": sorted(out.get("modelUsage", {})), "cost_usd": out.get("total_cost_usd"),
                "duration_ms": out.get("duration_ms")}
        return out["structured_output"], meta


LABELERS = {
    "claude-opus": ClaudeCLI(model="opus", effort="high"),
    "claude-opus-dev-examples": ClaudeCLI(model="opus", effort="high", examples=True),
}


def write_label(run_dir: Path, case_id: str, label: Label, meta: dict) -> None:
    case_dir = run_dir / "output" / "task1" / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    reasoning = label.model_dump(exclude={"biopsy_decision"})
    (case_dir / REASONING_FILE).write_text(json.dumps(reasoning, indent=2))
    (case_dir / DECISION_FILE).write_text(json.dumps(label.biopsy_decision))
    (run_dir / "meta" / f"{case_id}.json").write_text(json.dumps(meta, indent=1))


def label_case(labeler, system: str, run_dir: Path, case_id: str) -> str:
    raw, meta = labeler(case_text(DATA_DIR / case_id), system)
    write_label(run_dir, case_id, Label.model_validate(raw), meta)
    return case_id


def main() -> None:
    p = argparse.ArgumentParser(description="Label Task 1 cases with a frontier model from the agent inputs only.")
    p.add_argument("--labeler", choices=sorted(LABELERS), required=True)
    p.add_argument("--case", action="append", default=[])
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args()

    labeler = LABELERS[a.labeler]
    cases = a.case or sorted(d.name for d in DATA_DIR.iterdir() if (d / PROMPT).exists())
    if labeler.examples:
        # A dev case is one of the examples, so its label would only repeat the clinician's form.
        cases = [c for c in cases if c not in set(dev_cases())]
    system = labeler.system_prompt()
    run_dir = LABELS_DIR / a.labeler
    (run_dir / "meta").mkdir(parents=True, exist_ok=True)
    (run_dir / "run_info.json").write_text(json.dumps(
        {"labeler": a.labeler, **vars(labeler), "system_prompt_sha256": hashlib.sha256(system.encode()).hexdigest(),
         "system_prompt_chars": len(system)}, indent=1))
    # Resumable: a case with both output files is done.
    todo = [c for c in cases if not (run_dir / "output/task1" / c / DECISION_FILE).exists()]
    print(f"{a.labeler}: {len(cases) - len(todo)} done, {len(todo)} to label")
    failed = []
    with ThreadPoolExecutor(a.workers) as pool:
        futures = {pool.submit(label_case, labeler, system, run_dir, c): c for c in todo}
        for i, future in enumerate(as_completed(futures), 1):
            try:
                future.result()
            except Exception as error:
                failed.append(futures[future])
                print(f"FAILED {futures[future]}: {error}")
            if i % 10 == 0:
                print(f"{i}/{len(todo)}")
    print(f"finished: {len(todo) - len(failed)} labeled, {len(failed)} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
