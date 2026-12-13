# CHIMERA-Agent

UCU "Artificial Intelligence" course project, 2026. Oleksii Lasiichuk, Vladyslav Shymanovskyi.

Task 1 of [CHIMERA-agent challenge](https://chimera-agent.grand-challenge.org/): read prostate cancer patient case,
decide biopsy yes/no, explain why. Explanation must be checkable: each claim points to evidence it came from.
Research prototype, not clinical tool.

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

Organizers' parts, reused unchanged: Gemma 4 E2B, MCP tools, EAU guideline index and search, output schema,
evaluator. Rest ours.

## Systems

| System | What |
|---|---|
| baseline | Organizers' agent. Tool loop, then one call fills form from last message. |
| agent_v1 | Evidence list with IDs; separate decision call writes 2-4 claims citing IDs; checks; trace per case. |
| agent_v2 | agent_v1 + our prompts: only real Task 1 tools, prior positive biopsy = known cancer. |
| agent_v3 | Always fetch MRI, PSA, notes; PI-RADS rule decides; confidence and weights from table fitted on dev. |

## Results (dev split, 60 cases)

| System | Task 1 score (95% CI) | F1 yes | Correct "no" (of 23) |
|---|---|---|---|
| baseline | 0.662 (0.571-0.746) | 0.804 | 5 |
| agent_v1 | 0.669 (0.575-0.750) | 0.809 | 6 |
| agent_v2 | 0.660 (0.564-0.745) | 0.795 | 7 |
| agent_v3 | 0.707 (0.614-0.790) | 0.818 | 8 |

- v3 best, not yet significant: gain +0.044, 95% CI -0.002 to +0.091. Its table fitted on dev, so test split decides.
- Without decision rule v3 scores 0.705: gain comes from documents read and fitted fields, not decisions.
- Patients with earlier positive biopsy stay at chance for every method tried.

Details: [results/](results/README.md).

## Results (test split, 31 cases, run once)

| System | Task 1 score (95% CI) | F1 yes | Correct "no" (of 12) |
|---|---|---|---|
| baseline | 0.662 (0.528-0.775) | 0.809 | 3 |
| agent_v3 | 0.692 (0.550-0.815) | 0.809 | 3 |

- v3 keeps its gain on test, +0.031 (95% CI -0.028 to +0.088): same decisions, better weights and key factors.
- Table fitted on pseudo-labels instead of dev: 0.693.

Details: [results/models_and_test.md](results/models_and_test.md).

## Models

Agent runs with one of three models, all q8_0 via Ollama: `gemma4:e2b-it-q8_0` (organizers' choice),
`medgemma2:e4b-q8_0` (MedGemma 2, medical model built on Gemma 4 E4B) and `gemma4:e4b-it-q8_0` (same size, not medical,
control). Configs in `configs/`; Kaggle runs on dev, test or unlabeled cases with
[notebooks/05_model_comparison_run.ipynb](notebooks/05_model_comparison_run.ipynb).

All three score the same on dev, test and unlabeled: in agent_v3 the rule decides and the table fills the form, so
the model only writes the claims. MedGemma 2 is 2.2x slower and more of its numbers are not found in the cited
evidence (0.82-0.84 against 0.88-0.98 for E2B). Details: [results/models_and_test.md](results/models_and_test.md).

## Pseudo-labels

104 of 195 cases have no clinician answer. Frontier model reads same inputs as agent and fills clinician's form.
Zero-shot it is barely better than "biopsy if PI-RADS ≥ 4"; with the 60 dev forms as examples it agrees with
clinicians on 0.81 of test cases (kappa 0.58). Used to score runs on unlabeled cases and to fit confidence and
weights. Details: [results/pseudo_labels.md](results/pseudo_labels.md), [labeling/](labeling/README.md).

## Demo

Case-by-case view of any traced run: record, decision vs clinician, agent steps, cited sources, checks.

```
.venv/bin/python -m uvicorn webapp.app:app --host 127.0.0.1 --port 8000
```

## Run

Python 3.12, [uv](https://docs.astral.sh/uv/). Agent needs Linux/macOS/WSL and GPU; full runs on Kaggle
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
Challenge data goes to `data/task1/` (not in repo).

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

- Agent gets only 3 input files per case. Answer files only for evaluator.
- Dev for development, test only for final comparison. Data analysis saw all 91 labeled cases before split.
- Patient data and raw runs stay local. Only aggregate numbers in repo.

Proposal: [proposal_shymanovskyi_lasiichuk.pdf](proposal_shymanovskyi_lasiichuk.pdf).
