import argparse
import json
from collections import Counter
from pathlib import Path

from evaluation import official, runs

VARIABLES = ("bx", "fh", "age", "dre", "psa", "vol", "psad", "cspca", "pirads", "comorbidity")
WEIGHTS = ("not_used", "noted", "important", "decisive")
CONFIDENCES = ("clear", "borderline", "uncertain")
OUTPUT = official.ROOT / "configs" / "calibration_task1.json"


def upper_median(levels: list[str]) -> str:
    # The official weight score is a mean absolute ordinal error, which a median minimises; of two middle levels the
    # higher is taken, so the choice does not depend on case order.
    ranks = sorted(WEIGHTS.index(level) for level in levels)
    return WEIGHTS[ranks[len(ranks) // 2]]


def mode(values: list[str], order: tuple[str, ...]) -> str:
    counts = Counter(values)
    return max(order, key=lambda v: (counts[v], -order.index(v)))


def fit(references: list[dict], fitted_on: str = "dev") -> dict:
    table = {"fitted_on": fitted_on, "cases": {}, "confidence": {}, "variable_weights": {}}
    for decision in ("yes", "no"):
        group = [r for r in references if r["biopsy_decision"] == decision]
        if not group:
            raise ValueError(f"no reference with decision {decision!r}")
        table["cases"][decision] = len(group)
        table["confidence"][decision] = mode([r["confidence"] for r in group], CONFIDENCES)
        # A variable the reference left out of its weights counts as not_used, as in the official evaluator.
        table["variable_weights"][decision] = {
            v: upper_median([r["variable_weights"].get(v, "not_used") for r in group]) for v in VARIABLES}
    return table


def main() -> None:
    p = argparse.ArgumentParser(description="Fit agent_v3's confidence and weight table on the dev references, the "
                                            "pseudo-labels of the unlabeled cases (labeling.consensus), or both.")
    p.add_argument("--output", type=Path, help="default: the agent's table for dev, a separate file otherwise")
    p.add_argument("--source", choices=("dev", "pseudo", "dev+pseudo"), default="dev")
    p.add_argument("--labels", type=Path, help="pseudo-label folder, for --source pseudo or dev+pseudo")
    a = p.parse_args()
    if (a.source == "dev") != (a.labels is None):
        p.error("--labels is needed exactly when the source includes pseudo-labels")
    chosen = []
    if "dev" in a.source.split("+"):
        references = official.load_references()
        chosen += [references[c] for c in runs.split_cases("dev")]
    if a.labels:
        pseudo = official.load_references(a.labels)
        # Test cases never get pseudo-labels; a folder that has one was not built by labeling.consensus.
        if overlap := set(pseudo) & set(runs.split_cases("all")):
            p.error(f"{a.labels} has labels for {len(overlap)} cases of the split")
        chosen += list(pseudo.values())
    table = fit(chosen, a.source)
    # agent_v3 reads OUTPUT, so a table fitted on pseudo-labels never replaces it unless asked for explicitly.
    separate = OUTPUT.with_name(f"calibration_task1_{a.source.replace('+', '_')}.json")
    output = a.output or (OUTPUT if a.source == "dev" else separate)
    output.write_text(json.dumps(table, indent=2) + "\n")
    print(json.dumps(table, indent=2))


if __name__ == "__main__":
    main()
