import argparse
import hashlib
import json
import shutil
from pathlib import Path

from chimera_agent.decision import load_calibration
from chimera_agent_baseline.output.schema import normalise_to_full_shape

from evaluation import official, runs

# agent_v3 takes its confidence and weights from the table after the model has answered, and the model's prompt does not
# contain the table, so another table can be applied to a finished run without new model calls.
CALIBRATED = ("agent_v3", "agent_v3_model_decides", "agent_v3_agent_fetches")


def main() -> None:
    p = argparse.ArgumentParser(description="Re-apply another calibration table to a finished agent_v3 run.")
    p.add_argument("run_dir", type=Path)
    p.add_argument("--calibration", type=Path, required=True)
    p.add_argument("--name", required=True, help="new run folder under results/")
    a = p.parse_args()
    runs.check_name(a.name)
    info = runs.read_run_info(a.run_dir)
    if info.get("system") not in CALIBRATED:
        p.error(f"{a.run_dir} is not a calibrated agent_v3 run")
    table = load_calibration(a.calibration)
    target = official.ROOT / "results" / a.name
    target.mkdir()
    for trace_path in sorted((a.run_dir / "trace").glob("*.json")):
        trace = json.loads(trace_path.read_text())
        case_id, record = trace["case_id"], trace["decision"]
        if not trace["calibrated"]:
            p.error(f"{case_id}: trace is not calibrated")
        source = a.run_dir / "output/task1" / case_id
        reasoning = json.loads((source / runs.REASONING_FILE).read_text())
        key = "yes" if record["biopsy_decision"] else "no"
        # The eligible variables (revealed sections only) are the keys the run's decision step weighted.
        weights = {v: table.variable_weights[key][v].value for v in record["variable_weights"]}
        reasoning["confidence"] = table.confidence[key].value
        reasoning["variable_weights"] = normalise_to_full_shape(1, {"variable_weights": weights})["variable_weights"]
        out = target / "output/task1" / case_id
        out.mkdir(parents=True)
        shutil.copyfile(source / runs.DECISION_FILE, out / runs.DECISION_FILE)
        (out / runs.REASONING_FILE).write_text(json.dumps(reasoning, indent=2))
    info["recalibrated_from"] = str(a.run_dir)
    info["calibration"] = json.loads(a.calibration.read_text())
    # Another table is another setting: the leaderboard must not count this run as a repeat of its source.
    encoded = json.dumps({"source": info["config_id"], "calibration": info["calibration"]}, sort_keys=True).encode()
    info["config_id"] = hashlib.sha256(encoded).hexdigest()
    (target / "run_info.json").write_text(json.dumps(info, indent=2))
    print(f"Wrote {target}")


if __name__ == "__main__":
    main()
