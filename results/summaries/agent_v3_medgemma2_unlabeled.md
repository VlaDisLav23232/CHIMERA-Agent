# Run `agent_v3_medgemma2_unlabeled`

System `agent_v3`, model `medgemma2:e4b-q8_0`, temperature 1.0, seed None, split `unlabeled` (104 cases), labels `pseudo_task1`, judge `none`, evaluator `92365b9`, 2026-12-13.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.706 (0.634–0.772) | 0.600 | 0.813 | 0.721 | 0.955 | 0.316 | 0.708 | 0.800 | 0 |

Confusion: TP 63, FP 26, TN 12, FN 3.

Case score components (correct decisions only): confidence 0.687, variable_weight 0.818, important_decisive_factor 0.756, tool 0.969, section_grounding 1.000, rationale —.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 12 | 0.917 | 0.947 | 0.900 | 1.000 |
| None | 25 | 0.920 | 0.947 | 0.947 | 0.833 |
| Positive | 67 | 0.612 | 0.735 | 0.973 | 0.167 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 104 | 0.721 |
| borderline | 0 | — |
| uncertain | 0 | — |

Confidence equal to the reference: 0.548.

Tools per case 3.00 (reference 3.54), recall of the reference's tools 0.850. Share of cases: previous_notes 1.00, radiology_report 1.00, psa_trend 1.00.
