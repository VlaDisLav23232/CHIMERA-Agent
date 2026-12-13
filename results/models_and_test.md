# Test split and model comparison

Runs from [notebooks/08_model_comparison_run.ipynb](../notebooks/08_model_comparison_run.ipynb) on a Kaggle T4, code
commit `8bfcda1` (`c931395` for MedGemma 2 and Gemma 4 E4B: a notebook path fix only), temperature 1.0, every case
succeeded. Deterministic official scoring (evaluator `92365b9`, no LLM judge). The test split was run once, on the
frozen agent_v3: since the dev runs (`ca6a05a`) the agent changed only in comments, the model allowlist and the
number check written to the trace, none of which reaches the official output.

## Test split (31 cases)

| Run | Task 1 score (95% CI) | Mean case score | F1(yes) | Correct "no" (of 12) | vs baseline (95% CI) | McNemar p |
|---|---|---|---|---|---|---|
| baseline | 0.662 (0.528–0.775) | 0.515 | 0.809 | 3 | — | — |
| agent_v3 | 0.692 (0.550–0.815) | 0.576 | 0.809 | 3 | +0.031 (−0.028…+0.088) | 1.000 |
| agent_v3, table fitted on pseudo-labels | 0.693 (0.551–0.818) | 0.577 | 0.809 | 3 | +0.031 (−0.029…+0.090) | 1.000 |
| agent_v3, table fitted on dev + pseudo-labels | 0.692 (0.550–0.815) | 0.576 | 0.809 | 3 | +0.031 (−0.028…+0.088) | 1.000 |
| `claude-opus-dev-examples` labeler, for reference | 0.749 (0.617–0.855) | 0.649 | 0.850 | 8 | +0.088 (−0.039…+0.228) | 0.508 |

- agent_v3 keeps its dev gain on test: +0.031 against +0.044 on dev, again with a CI that includes zero.
- The decisions have the same confusion matrix as the baseline (TP 19, FP 9, TN 3, FN 0); two cases swap. The gain
  is in the reasoning fields of correct decisions: variable weights 0.797 against 0.630, key factors 0.712 against
  0.515, section grounding 1.000 against 0.906; confidence is lower, 0.705 against 0.773.
- By prior biopsy, agent_v3: None 1.000 (8), Negative 0.833 (6), Positive 0.529 (17). The men with a prior positive
  biopsy stay at chance, as on dev.
- The calibration table fitted without any dev reference matches the dev-fitted one out of sample (0.693 against
  0.692; `evaluation.recalibrate`, no new model calls).
- The frontier labeler, which reads every document and saw the 60 dev forms, is the only system that gets most "no"
  cases right; it is a reference point, not a system that could run under the challenge's local-model rules.

Per-run files: `summaries/agent_v3_test*.md`, `summaries/baseline_scaffold_test.md`, `summaries/leaderboard_test.md`.

## Model comparison: agent_v3 with three models

| Model | Dev (60) | Test (31) | Unlabeled (104), vs pseudo-labels | Median s per case |
|---|---|---|---|---|
| `gemma4:e2b-it-q8_0` (organizers') | 0.707 | 0.692 | 0.706 | 65 |
| `medgemma2:e4b-q8_0` (MedGemma 2) | 0.707 | 0.692 | 0.706 | 145 |
| `gemma4:e4b-it-q8_0` (same size as MedGemma 2) | 0.707 | 0.692 | — | 94 |

The three models give identical decisions, confidence and variable weights on every dev and test case; only the free
text differs (all 91 cases). This follows from agent_v3's design: the PI-RADS rule decides (no test case and one dev
case have PI-RADS NA, where the model decides, and there all three agree), the calibration table fills confidence and
weights, and the fixed fetch chooses the documents. The deterministic score does not read the free text, so it
cannot separate the models. What the models write can be compared with the claim checks
(`evaluation.audit checks`):

| Model | Split | Claims | With a citation | Numbers found in the cited evidence |
|---|---|---|---|---|
| Gemma 4 E2B | dev | 200 | 1.00 | 0.875 |
| MedGemma 2 | dev | 201 | 1.00 | 0.816 |
| Gemma 4 E4B | dev | 188 | 0.86 | 0.867 |
| Gemma 4 E2B | test | 105 | 1.00 | 0.981 |
| MedGemma 2 | test | 103 | 1.00 | 0.835 |
| Gemma 4 E4B | test | 99 | 0.98 | 0.929 |
| Gemma 4 E2B | unlabeled | 338 | 1.00 | 0.967 |
| MedGemma 2 | unlabeled | 354 | 1.00 | 0.814 |

- MedGemma 2 is 2.2 times slower per case and states more numbers that the checks cannot find in the evidence it
  cites, on every split. On this harness the medical model does not help.
- Gemma 4 E4B, the same size without medical tuning, writes some claims without a citation on dev.
- The number check is a proxy: it flags a number absent from the cited evidence, which can also be a correct number
  written in another unit or rounded. Free-text quality proper needs the LLM judge, which was not run.
- Whether MedGemma 2 decides better than Gemma 4 E2B cannot be read from these runs: the rule decides for both. That
  needs the `agent_v3_model_decides` ablation with each model, not run.
