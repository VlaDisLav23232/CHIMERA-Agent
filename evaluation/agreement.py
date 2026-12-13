import argparse
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from evaluation import official, runs

LABELS_DIR = official.ROOT / "results" / "labels"
OUTPUT = runs.SUMMARIES_DIR / "labelers.md"


def decisions(labeler: str) -> dict[str, str]:
    root = LABELS_DIR / labeler / "output" / "task1"
    return {d.name: json.loads((d / runs.DECISION_FILE).read_text()) for d in sorted(root.iterdir())}


def kappa(a: list[str], b: list[str]) -> float | None:
    # Cohen's kappa for two raters over the same cases: agreement corrected for the agreement expected by chance.
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    expected = sum((a.count(v) / n) * (b.count(v) / n) for v in set(a) | set(b))
    return None if expected == 1 else (observed - expected) / (1 - expected)


def fmt(x: float | None) -> str:
    return "—" if x is None else f"{x:.2f}"


def main() -> None:
    p = argparse.ArgumentParser(description="Agreement of each labeler with the clinicians and with each other.")
    p.add_argument("--labelers", nargs="+", required=True)
    a = p.parse_args()

    references = {c: r["biopsy_decision"] for c, r in official.load_references().items()}
    labels = {name: decisions(name) for name in a.labelers}
    # The one-line rule every system has to beat, on the same cases.
    labels["rule: PI-RADS >= 4"] = {c: "yes" if runs.pirads(c) in ("4", "5") else "no" for c in runs.split_cases("all")}
    # Every labeler is compared on the same cases: the clinician-labeled ones all of them labeled. A labeler that
    # learned from the dev forms does not label dev, so with it in the list this is the test split.
    gold = sorted(set(runs.split_cases("all")).intersection(*labels.values()))
    test = set(runs.split_cases("test"))
    scope = "test" if set(gold) <= test else "dev and test"
    lines = ["# Labelers against the clinicians", "",
             f"{len(gold)} cases with a clinician reference ({scope}), labeled by every labeler listed. "
             "Labelers read the agent inputs only.", "",
             "| Labeler | Accuracy | Cohen's kappa | Says yes | " + " | ".join(
                 f"Accuracy, prior biopsy {bx}" for bx in ("None", "Negative", "Positive")) + " |",
             "|---|---|---|---|---|---|---|"]
    for name, answer in labels.items():
        by_bx = defaultdict(list)
        for c in gold:
            by_bx[runs.prior_biopsy(c)].append(answer[c] == references[c])
        accuracy = sum(answer[c] == references[c] for c in gold) / len(gold)
        groups = [f"{fmt(sum(v) / len(v))} ({len(v)})" if (v := by_bx.get(bx)) else "—"
                  for bx in ("None", "Negative", "Positive")]
        lines.append(f"| {name} | {fmt(accuracy)} | {fmt(kappa([answer[c] for c in gold], [references[c] for c in gold]))} "
                     f"| {sum(answer[c] == 'yes' for c in gold)}/{len(gold)} | " + " | ".join(groups) + " |")
    lines += ["", f"Clinicians say yes in {sum(references[c] == 'yes' for c in gold)}/{len(gold)}.", ""]
    labels.pop("rule: PI-RADS >= 4")
    if len(labels) > 1:
        lines += ["# Labelers against each other", "", "| Pair | Cases | Agreement | Cohen's kappa |", "|---|---|---|---|"]
        for (x, ax), (y, ay) in combinations(labels.items(), 2):
            for scope, cases in (("clinician-labeled", gold), ("unlabeled", sorted(set(ax) & set(ay) - set(gold)))):
                if cases:
                    agree = sum(ax[c] == ay[c] for c in cases) / len(cases)
                    lines.append(f"| {x} vs {y}, {scope} | {len(cases)} | {fmt(agree)} | "
                                 f"{fmt(kappa([ax[c] for c in cases], [ay[c] for c in cases]))} |")
    OUTPUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
