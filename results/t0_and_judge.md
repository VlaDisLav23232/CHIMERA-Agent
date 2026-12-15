# Temperature 0 and the official LLM judge

agent_v3 and the baseline, run again at temperature 0 on dev (60 cases) and test (31 cases), and scored twice: deterministically,
as every earlier run, and with the organizers' LLM judge, which also scores the explanation. Model `gemma4:e2b-it-q8_0`,
code commit `4d87f2c`, Kaggle T4, every case succeeded. Evaluator `92365b9`; judge `gemma4:e4b`, the official judge model,
temperature 0.

Runs: [notebooks/08_model_comparison_run.ipynb](../notebooks/08_model_comparison_run.ipynb) with `TEMPERATURE = 0.0`.
EmbeddingGemma came from the Hugging Face release (`google/embeddinggemma-300m`) instead of the Kaggle model used by the
earlier runs; it is the same model, but identical guideline passages were not checked. Deterministic scores were computed
locally from the run outputs, the judged scores on Kaggle. The test split was run once per system.

## Task 1 score

| Run | Dev, deterministic | Dev, with judge | Test, deterministic | Test, with judge |
|---|---|---|---|---|
| baseline, temperature 0 | 0.676 | 0.678 | 0.643 | 0.648 |
| agent_v3, temperature 0 | 0.707 | 0.703 | 0.692 | 0.684 |
| baseline, temperature 1.0 (earlier) | 0.662 | — | 0.662 | — |
| agent_v3, temperature 1.0 (earlier) | 0.707 | — | 0.692 | — |

Paired difference agent_v3 − baseline at temperature 0 (bootstrap 95% CI, exact McNemar test on decision correctness):

| Split | Deterministic | With judge | Decisions that differ | McNemar p |
|---|---|---|---|---|
| dev | +0.030 (−0.012…+0.070) | +0.025 (−0.017…+0.065) | 3 of 60 | 1.000 |
| test | +0.049 (−0.020…+0.123) | +0.036 (−0.031…+0.108) | 3 of 31 | 1.000 |

- agent_v3 stays ahead of the baseline at temperature 0, with or without the judge, but no interval excludes zero.
- Temperature changes little. agent_v3 scores exactly as at 1.0: its decisions follow the PI-RADS rule and its
  confidence and weights come from the calibration table, so only the wording of the claims can change. The baseline
  changes 1 of 60 dev decisions against its earlier run (+0.014, −0.000…+0.039).
- With the judge, both systems move by less than 0.01: the explanation score enters only cases with a correct decision,
  as one of six components of the case score (weight 0.20; the others are reweighted when it is absent).

## Explanations scored by the judge

The judge compares the free-text explanation with the clinician's on the same decision, the same decisive variables, no
contradiction with the case data, no invented facts, and uncertainty consistent with the stated confidence; a case with a
wrong decision is not judged. Mean rationale score on the cases both systems decided correctly:

| Split | Cases | agent_v3 | baseline | agent_v3 − baseline (95% CI) |
|---|---|---|---|---|
| dev | 42 | 0.850 | 0.862 | −0.012 (−0.069…+0.043) |
| test | 20 | 0.805 | 0.885 | −0.080 (−0.140…−0.025) |

- The judge does not prefer agent_v3's explanations. On dev the two are level; on test the baseline's score higher, and
  that interval excludes zero, though it rests on 20 cases.
- agent_v3 writes 2-4 short claims, each citing evidence IDs, and its claims hold up in the automatic checks: every claim
  cites evidence, and the numbers it states are found in the cited evidence in 0.956 of dev claims and all test claims
  (`evaluation.audit checks`). The judge does not check citations: it compares prose with the clinician's prose.
  agent_v3's explanations are also longer (median 360 characters on dev against 237 for the baseline; the clinicians'
  median is 73). Why the judge prefers the baseline's on test was not analysed. Grounding in the evidence and agreement
  with the reference are different properties; agent_v3 is ahead only on the first.
- agent_v3's gain over the baseline remains in the structured reasoning fields (variable weights 0.780 against 0.645 on
  dev, decisive factors 0.666 against 0.572), not in the decisions and not in the prose.

Per-run files: `summaries/agent_v3_{dev,test}_t0[_judge].md`, `summaries/baseline_scaffold_{dev,test}_t0[_judge].md`.
