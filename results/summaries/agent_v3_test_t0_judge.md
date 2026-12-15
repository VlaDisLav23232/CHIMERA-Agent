# Run `agent_v3_test_t0_judge`

System `agent_v3`, model `gemma4:e2b-it-q8_0`, temperature 0.0, seed None, split `test` (31 cases), labels `clinicians`, judge `gemma4:e4b`, evaluator `92365b9`, 2026-12-15.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.684 (0.543–0.808) | 0.559 | 0.809 | 0.710 | 1.000 | 0.250 | 0.679 | 1.000 | 0 |

Confusion: TP 19, FP 9, TN 3, FN 0.

Case score components (correct decisions only): confidence 0.705, variable_weight 0.797, important_decisive_factor 0.712, tool 0.894, section_grounding 1.000, rationale 0.782.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 6 | 0.833 | 0.889 | 1.000 | 0.500 |
| None | 8 | 1.000 | 1.000 | 1.000 | 1.000 |
| Positive | 17 | 0.529 | 0.667 | 1.000 | 0.111 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 31 | 0.710 |
| borderline | 0 | — |
| uncertain | 0 | — |

Confidence equal to the reference: 0.613.

Tools per case 3.00 (reference 3.19), recall of the reference's tools 0.883. Share of cases: psa_trend 1.00, radiology_report 1.00, previous_notes 1.00.
