# Run `baseline_scaffold_test`

System `baseline`, model `gemma4:e2b-it-q8_0`, temperature 1.0, seed None, split `test` (31 cases), labels `clinicians`, judge `none`, evaluator `92365b9`, 2026-12-13.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.662 (0.528–0.775) | 0.515 | 0.809 | 0.710 | 1.000 | 0.250 | 0.679 | 1.000 | 0 |

Confusion: TP 19, FP 9, TN 3, FN 0.

Case score components (correct decisions only): confidence 0.773, variable_weight 0.630, important_decisive_factor 0.515, tool 0.864, section_grounding 0.906, rationale —.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 6 | 0.667 | 0.800 | 1.000 | 0.000 |
| None | 8 | 1.000 | 1.000 | 1.000 | 1.000 |
| Positive | 17 | 0.588 | 0.696 | 1.000 | 0.222 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 30 | 0.700 |
| borderline | 1 | 1.000 |
| uncertain | 0 | — |

Confidence equal to the reference: 0.645.

Tools per case 1.97 (reference 3.19), recall of the reference's tools 0.528. Share of cases: radiology_report 1.00, psa_trend 0.52, laboratory_results 0.35, previous_notes 0.06, family_history 0.03.
