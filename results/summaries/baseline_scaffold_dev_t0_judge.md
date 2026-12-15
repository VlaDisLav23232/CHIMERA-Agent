# Run `baseline_scaffold_dev_t0_judge`

System `baseline_scaffold`, model `gemma4:e2b-it-q8_0`, temperature 0.0, seed None, split `dev` (60 cases), labels `clinicians`, judge `gemma4:e4b`, evaluator `92365b9`, 2026-12-15.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.678 (0.589–0.760) | 0.542 | 0.813 | 0.717 | 1.000 | 0.261 | 0.685 | 1.000 | 0 |

Confusion: TP 37, FP 17, TN 6, FN 0.

Case score components (correct decisions only): confidence 0.779, variable_weight 0.645, important_decisive_factor 0.572, tool 0.886, section_grounding 0.957, rationale 0.865.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 12 | 0.833 | 0.900 | 1.000 | 0.333 |
| None | 16 | 1.000 | 1.000 | 1.000 | 1.000 |
| Positive | 32 | 0.531 | 0.667 | 1.000 | 0.118 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 60 | 0.717 |
| borderline | 0 | — |
| uncertain | 0 | — |

Confidence equal to the reference: 0.650.

Tools per case 2.05 (reference 3.10), recall of the reference's tools 0.589. Share of cases: radiology_report 1.00, psa_trend 0.65, laboratory_results 0.30, previous_notes 0.08, family_history 0.02.
