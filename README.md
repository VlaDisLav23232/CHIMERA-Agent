# CHIMERA-Agent

UCU "Artificial Intelligence" course project, 2026. Oleksii Lasiichuk, Vladyslav Shymanovskyi.

Task 1 of the [CHIMERA-agent challenge](https://chimera-agent.grand-challenge.org/): the agent reads a prostate
cancer case, decides whether to recommend a biopsy and explains why. The explanation has to be checkable, so each claim
points to the evidence it came from. This is a research prototype, not a clinical tool.

## How agent_v3 works

```mermaid
flowchart LR
    A[Case: 3 input files] --> B[Fetch MRI report,<br>PSA history, notes]
    B --> C[Gemma 4 E2B reads,<br>may search guideline]
    C --> D[Evidence list<br>P, E1.., G1..]
    D --> E[Decision rule<br>PI-RADS, PSA density]
    E --> F[Gemma writes claims<br>citing IDs]
    F --> G[Checks, dev-fitted<br>confidence + weights]
    G --> H[Official JSON<br>+ trace]
```

Reused unchanged from the organizers: Gemma 4 E2B, the MCP tools, the EAU guideline index and search, the output
schema and the evaluator. Everything else is ours.

## Systems

| System | What |
|---|---|
| baseline | The organizers' agent: a tool loop, then one call fills the form from the last message. |
| agent_v1 | Evidence list with IDs; a separate decision call writes 2-4 claims that cite the IDs; checks and a trace per case. |
| agent_v2 | agent_v1 with our prompts: only the real Task 1 tools, and a prior positive biopsy means known cancer. |
| agent_v3 | Always fetches the MRI report, PSA history and notes; a PI-RADS rule decides; confidence and weights come from a table fitted on dev. |

## Results (dev split, 60 cases)

| System | Task 1 score (95% CI) | F1 yes | Correct "no" (of 23) |
|---|---|---|---|
| baseline | 0.662 (0.571-0.746) | 0.804 | 5 |
| agent_v1 | 0.669 (0.575-0.750) | 0.809 | 6 |
| agent_v2 | 0.660 (0.564-0.745) | 0.795 | 7 |
| agent_v3 | 0.707 (0.614-0.790) | 0.818 | 8 |

- agent_v3 is the best, but the gain is not significant: +0.044, 95% CI -0.002 to +0.091. Its table was fitted on
  dev, so the test split is the real check.
- Without the decision rule agent_v3 scores 0.705: the gain comes from the documents it reads and the fitted fields,
  not from the decisions.
- Patients with an earlier positive biopsy stay at chance for every method we tried.

Details: [results/](results/README.md).

## Results (test split, 31 cases, run once)

| System | Task 1 score (95% CI) | F1 yes | Correct "no" (of 12) |
|---|---|---|---|
| baseline (our re-run through the scaffold) | 0.662 (0.528-0.775) | 0.809 | 3 |
| agent_v3 | 0.692 (0.550-0.815) | 0.809 | 3 |

- agent_v3 keeps its gain on test, +0.031 (95% CI -0.028 to +0.088), with the same decisions and better weights and
  key factors.
- With the table fitted on pseudo-labels instead of dev it scores 0.693.

Details: [results/models_and_test.md](results/models_and_test.md).

## Models

The agent runs with one of three models, all q8_0 via Ollama: `gemma4:e2b-it-q8_0` (organizers' choice),
`medgemma2:e4b-q8_0` (MedGemma 2, medical model built on Gemma 4 E4B) and `gemma4:e4b-it-q8_0` (same size, not medical,
control). The configs are in `configs/`; Kaggle runs on dev, test or unlabeled cases use
[notebooks/08_model_comparison_run.ipynb](notebooks/08_model_comparison_run.ipynb).

All three score the same on dev and test (E4B was not run on the unlabeled cases): in agent_v3 the rule decides and
the table fills the form, so the model only writes the claims. MedGemma 2 is 2.2x slower, and fewer of its numbers are
found in the cited evidence (0.81-0.84 against 0.88-0.98 for E2B). Details: [results/models_and_test.md](results/models_and_test.md).

## Pseudo-labels

104 of the 195 cases have no clinician answer. A frontier model reads the same inputs as the agent and fills in the
clinicians' form. Zero-shot it is barely better than "biopsy if PI-RADS ≥ 4"; with the 60 dev forms as examples it
agrees with the clinicians on 0.81 of the test cases (kappa 0.58). The labels are used to score runs on the unlabeled
cases and to fit the confidence and weights. All pseudo-labels come from one model family. Details: [results/pseudo_labels.md](results/pseudo_labels.md), [labeling/](labeling/README.md).

## Demo

A case-by-case view of any traced run: the record, the decision against the clinicians', the agent's steps, the
cited sources and the checks.

```
.venv/bin/python -m uvicorn webapp.app:app --host 127.0.0.1 --port 8000
```

## Run

Python 3.12 and [uv](https://docs.astral.sh/uv/). The agent needs Linux, macOS or WSL and a GPU; full runs are on Kaggle
([notebooks/04_agent_v3_run.ipynb](notebooks/04_agent_v3_run.ipynb)).

```
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
bash scripts/fetch_evaluator.sh
bash scripts/setup_agent.sh
.venv/bin/python -m unittest discover -s tests -t .
.venv/bin/python -m chimera_agent.run --name my_run --system agent_v3 --all-dev
.venv/bin/python -m evaluation.score results/my_run --name my_run --system agent_v3 --temperature 1.0
```

More: [chimera_agent/README.md](chimera_agent/README.md), [evaluation/README.md](evaluation/README.md).
The challenge data goes to `data/task1/` (not in the repository).

## Layout

```
chimera_agent/  agent: runner, graph, decision step, evidence list, prompts
evaluation/     official scorer, statistics, calibration fit, claim audit, labeler agreement
labeling/       pseudo-labels for unlabeled cases
webapp/         demo: FastAPI + one HTML page
configs/        settings per model, calibration tables
splits/         fixed dev/test split
notebooks/      Kaggle runs, data analysis
results/        aggregate reports only
tests/          unit tests, synthetic data
```

## Rules

- The agent gets only the 3 input files of a case. The answer files are read only by the evaluator.
- Dev is for development, test only for the final comparison. The data analysis saw all 91 labeled cases before the
  split.
- Patient data and raw runs stay local; only aggregate numbers are in the repository.

Proposal: [proposal_shymanovskyi_lasiichuk.pdf](proposal_shymanovskyi_lasiichuk.pdf).
