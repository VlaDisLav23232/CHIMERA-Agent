# Results

Aggregate results only. Raw runs (`results/<run>/`) and per-case scores (`results/runs/<run>/cases.json`) contain
patient information and stay local.

## Reports

| File | Content |
|---|---|
| [baseline.md](baseline.md) | The organizers' baseline on all 91 labeled cases (first run, 18 Oct 2026). |
| [agent_v1.md](agent_v1.md) | agent_v1 on the dev split: both runs, decision quality vs the baseline, reasoning fields, evidence checks. |
| [agent_v2.md](agent_v2.md) | agent_v2 on the dev split vs agent_v1: decisions, prior-positive cases, confidence, tool use, verdict. |
| [agent_v3.md](agent_v3.md) | agent_v3 on the dev split vs the baseline, v1 and v2, with three ablations; reasoning fields and evidence checks. |
| [pseudo_labels.md](pseudo_labels.md) | Pseudo-labels for the 104 unlabeled cases: labeler agreement with the clinicians, calibration tables fitted on them. |
| [models_and_test.md](models_and_test.md) | agent_v3 on the test split, and agent_v3 with three models on dev, test and the unlabeled cases. |

## Summaries

`summaries/` holds one pair of files per scored run. They are written by `python -m evaluation.score`.
- `<run>.md` is readable: settings, metrics with confidence intervals, a breakdown by prior biopsy, confidence and tool use.
- `<run>.json` holds the same data for scripts.

| Run | System | Split | Notes |
|---|---|---|---|
| `baseline_t1` | baseline | dev (60) | the comparison reference |
| `baseline_t1_all` | baseline | all 91 | context only; includes test cases |
| `agent_v1_dev` | agent_v1 | dev | first run, superseded |
| `agent_v1_fixed` | agent_v1 | dev | re-run with the parsing repair; the agent_v1 result |
| `agent_v2_dev` | agent_v2 | dev | the agent_v2 result |
| `agent_v3_dev` | agent_v3 | dev | the agent_v3 result (calibration fitted on dev) |
| `agent_v3_model_decides_dev` | agent_v3_model_decides | dev | ablation: no decision rule |
| `agent_v3_model_rates_dev` | agent_v3_model_rates | dev | ablation: no calibration |
| `agent_v3_agent_fetches_dev` | agent_v3_agent_fetches | dev | ablation: no fixed retrieval |
| `agent_v3_dev_cal_pseudo`, `agent_v3_dev_cal_dev_pseudo` | agent_v3 | dev | `agent_v3_dev` re-scored with the table fitted on pseudo-labels, or on dev + pseudo-labels |
| `agent_v3_medgemma2_dev`, `agent_v3_gemma4e4b_dev` | agent_v3 | dev | MedGemma 2 and Gemma 4 E4B instead of Gemma 4 E2B |
| `baseline_scaffold_test` | baseline_scaffold | test (31) | the baseline re-run through our scaffold; the test reference |
| `agent_v3_test` | agent_v3 | test | the agent_v3 test result, run once |
| `agent_v3_test_cal_pseudo`, `agent_v3_test_cal_dev_pseudo` | agent_v3 | test | `agent_v3_test` re-scored with the other two tables |
| `agent_v3_medgemma2_test`, `agent_v3_gemma4e4b_test` | agent_v3 | test | the other two models |
| `agent_v3_unlabeled`, `agent_v3_medgemma2_unlabeled` | agent_v3 | unlabeled (104) | scored against the pseudo-labels |
| `labeler_claude_opus_*` | labeler | test or all | the pseudo-labeler scored against the clinicians; see [pseudo_labels.md](pseudo_labels.md) |

`summaries/leaderboard_dev.md` and `summaries/leaderboard_test.md` rank every run of a split, with a paired comparison against the baseline: a bootstrap CI of
the Task 1 score difference, and an exact McNemar test on decision correctness. It is rebuilt with
`python -m evaluation.leaderboard`. Metric definitions are in [evaluation/README.md](../evaluation/README.md).

Unless the run name says otherwise, runs use `gemma4:e2b-it-q8_0`. All agent runs use temperature 1.0 and are scored
deterministically with the official evaluator (no LLM judge). At that temperature, two runs of the same system differ
in about 6 of 60 decisions, so small differences between runs are noise.
