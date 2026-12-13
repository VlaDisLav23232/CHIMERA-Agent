import argparse
import json
import shutil
from collections import Counter
from pathlib import Path

from chimera_agent.config import ROOT
from chimera_agent.inputs import CLINICAL, PROMPT, unlabeled_cases
from labeling.run import DATA_DIR, DECISION_FILE, LABELS_DIR, REASONING_FILE

OUTPUT = ROOT / "data" / "pseudo_task1"


def main() -> None:
    p = argparse.ArgumentParser(description="Pseudo-references for the unlabeled cases: kept where all labelers agree "
                                            "on the decision; the reasoning fields come from the first labeler.")
    p.add_argument("--labelers", nargs="+", required=True)
    p.add_argument("--output", type=Path, default=OUTPUT)
    a = p.parse_args()
    if a.output.exists():
        p.error(f"{a.output} exists; remove it first so labels from different labeler sets never mix")

    cases = unlabeled_cases(ROOT / "splits/task1.json", DATA_DIR)
    kept, dropped = Counter(), Counter()
    for case_id in cases:
        answers = [LABELS_DIR / name / "output/task1" / case_id for name in a.labelers]
        missing = [str(d) for d in answers if not (d / DECISION_FILE).exists()]
        if missing:
            p.error(f"{case_id}: no label from {missing}; finish labeling first")
        bx = json.loads((DATA_DIR / case_id / PROMPT).read_text())["bx"]
        if len({json.loads((d / DECISION_FILE).read_text()) for d in answers}) > 1:
            dropped[bx] += 1
            continue
        target = a.output / case_id
        target.mkdir(parents=True)
        shutil.copyfile(answers[0] / DECISION_FILE, target / DECISION_FILE)
        shutil.copyfile(answers[0] / REASONING_FILE, target / REASONING_FILE)
        # The evaluator's explanation judge reads the case's documents from the reference folder.
        shutil.copyfile(DATA_DIR / case_id / CLINICAL, target / CLINICAL)
        kept[bx] += 1
    info = {"labelers": a.labelers, "unlabeled": len(cases), "kept": sum(kept.values()),
            "kept_by_prior_biopsy": dict(kept), "dropped_by_prior_biopsy": dict(dropped)}
    (a.output / "consensus.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
