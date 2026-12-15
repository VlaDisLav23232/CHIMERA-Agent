# Run `baseline_scaffold_test_t0_judge`

System `baseline_scaffold`, model `gemma4:e2b-it-q8_0`, temperature 0.0, seed None, split `test` (31 cases), labels `clinicians`, judge `gemma4:e4b`, evaluator `92365b9`, 2026-12-15.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.648 (0.513–0.768) | 0.504 | 0.792 | 0.677 | 1.000 | 0.167 | 0.655 | 1.000 | 0 |

Confusion: TP 19, FP 10, TN 2, FN 0.

Case score components (correct decisions only): confidence 0.762, variable_weight 0.619, important_decisive_factor 0.567, tool 0.863, section_grounding 0.910, rationale 0.886.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 6 | 0.667 | 0.800 | 1.000 | 0.000 |
| None | 8 | 1.000 | 1.000 | 1.000 | 1.000 |
| Positive | 17 | 0.529 | 0.667 | 1.000 | 0.111 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 30 | 0.700 |
| borderline | 1 | 0.000 |
| uncertain | 0 | — |

Confidence equal to the reference: 0.645.

Tools per case 2.23 (reference 3.19), recall of the reference's tools 0.603. Share of cases: radiology_report 1.00, psa_trend 0.68, laboratory_results 0.32, previous_notes 0.16, family_history 0.06.
