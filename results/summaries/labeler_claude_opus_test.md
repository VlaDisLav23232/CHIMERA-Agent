# Run `labeler_claude_opus_test`

System `labeler_claude_opus`, model `unknown`, temperature 1.0, seed None, split `test` (31 cases), labels `clinicians`, judge `none`, evaluator `92365b9`, 2026-12-12.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.695 (0.563–0.807) | 0.572 | 0.818 | 0.742 | 0.947 | 0.417 | 0.720 | 0.833 | 0 |

Confusion: TP 18, FP 7, TN 5, FN 1.

Case score components (correct decisions only): confidence 0.739, variable_weight 0.826, important_decisive_factor 0.670, tool 0.759, section_grounding 0.834, rationale —.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 6 | 0.667 | 0.800 | 1.000 | 0.000 |
| None | 8 | 1.000 | 1.000 | 1.000 | 1.000 |
| Positive | 17 | 0.647 | 0.700 | 0.875 | 0.444 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 21 | 0.905 |
| borderline | 10 | 0.400 |
| uncertain | 0 | — |

Confidence equal to the reference: 0.581.

Tools per case 4.35 (reference 3.19), recall of the reference's tools 0.978. Share of cases: radiology_report 1.00, psa_trend 1.00, previous_notes 0.90, laboratory_results 0.90, family_history 0.55.
