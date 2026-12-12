# Run `labeler_claude_opus_dev_examples_test`

System `labeler_claude_opus_dev_examples`, model `unknown`, temperature 1.0, seed None, split `test` (31 cases), labels `clinicians`, judge `none`, evaluator `92365b9`, 2026-12-12.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.749 (0.617–0.855) | 0.649 | 0.850 | 0.806 | 0.895 | 0.667 | 0.810 | 0.800 | 0 |

Confusion: TP 17, FP 4, TN 8, FN 2.

Case score components (correct decisions only): confidence 0.760, variable_weight 0.869, important_decisive_factor 0.770, tool 0.923, section_grounding 0.692, rationale —.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 6 | 0.667 | 0.800 | 1.000 | 0.000 |
| None | 8 | 1.000 | 1.000 | 1.000 | 1.000 |
| Positive | 17 | 0.765 | 0.750 | 0.750 | 0.778 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 20 | 0.900 |
| borderline | 9 | 0.556 |
| uncertain | 2 | 1.000 |

Confidence equal to the reference: 0.645.

Tools per case 3.35 (reference 3.19), recall of the reference's tools 0.942. Share of cases: psa_trend 1.00, radiology_report 1.00, previous_notes 0.94, laboratory_results 0.42.
