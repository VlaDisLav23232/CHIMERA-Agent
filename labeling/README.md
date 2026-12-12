# Pseudo-labels for the unlabeled Task 1 cases

104 of the 195 Task 1 cases have no clinician reference. A frontier model reads the same two agent-input files as the
agent (`structured-prompt.json`, `prostate-biopsy-decision-clinical-data.json`), sees every document at once and fills
in the urologist's form: decision, confidence, variable weights, documents needed and a short rationale. Labelers never
see the answer files of the case they label.

Labelers (`labeling/run.py`):

- `claude-opus`: Claude Opus through the `claude` command-line client, zero-shot, on all 195 cases. It is scored
  against the 91 clinician references like an agent.
- `claude-opus-dev-examples`: the same model with the 60 dev cases and their clinician forms as worked examples in the
  system prompt. It labels only test and unlabeled cases, so its agreement on the 31 test cases is out of sample.

Steps:

    .venv/bin/python -m labeling.run --labeler claude-opus
    .venv/bin/python -m labeling.run --labeler claude-opus-dev-examples
    .venv/bin/python -m evaluation.agreement --labelers claude-opus claude-opus-dev-examples
    .venv/bin/python -m evaluation.score results/labels/claude-opus --name labeler_claude_opus_all \
        --system labeler_claude_opus --temperature 1.0 --split all --confirm-test
    .venv/bin/python -m labeling.consensus --labelers claude-opus-dev-examples [other labelers]

`labeling.consensus` writes `data/pseudo_task1/<case>/` in the reference layout for the unlabeled cases on which all
listed labelers agree; the reasoning fields come from the first one. These folders are used to

- score a run on the unlabeled cases: `evaluation.score <run> --split unlabeled --labels data/pseudo_task1 ...`;
- fit agent_v3's confidence and weight table: `evaluation.calibrate --source pseudo|dev+pseudo --labels data/pseudo_task1`,
  applied to a finished run without new model calls by `evaluation.recalibrate`.

Labels and per-case outputs stay local (`results/labels/`, `data/`): they contain patient information. Only aggregate
agreement tables are committed (`results/summaries/labelers.md`).
