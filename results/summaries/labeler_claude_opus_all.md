# Run `labeler_claude_opus_all`

System `labeler_claude_opus`, model `unknown`, temperature 1.0, seed None, split `all` (91 cases), labels `clinicians`, judge `none`, evaluator `92365b9`, 2026-12-12.

| Task 1 score (95% CI) | Mean case score | F1(yes) | Accuracy | Sensitivity | Specificity | PPV | NPV | Invalid |
|---|---|---|---|---|---|---|---|---|
| 0.686 (0.610–0.751) | 0.559 | 0.812 | 0.725 | 0.964 | 0.343 | 0.701 | 0.857 | 0 |

Confusion: TP 54, FP 23, TN 12, FN 2.

Case score components (correct decisions only): confidence 0.720, variable_weight 0.844, important_decisive_factor 0.697, tool 0.713, section_grounding 0.847, rationale —.

| Prior biopsy | n | Accuracy | F1(yes) | Sensitivity | Specificity |
|---|---|---|---|---|---|
| Negative | 18 | 0.778 | 0.867 | 1.000 | 0.200 |
| None | 24 | 0.958 | 0.976 | 1.000 | 0.750 |
| Positive | 49 | 0.592 | 0.677 | 0.913 | 0.308 |

| Confidence | n | Accuracy |
|---|---|---|
| clear | 63 | 0.825 |
| borderline | 28 | 0.500 |
| uncertain | 0 | — |

Confidence equal to the reference: 0.516.

Tools per case 4.49 (reference 3.13), recall of the reference's tools 0.976. Share of cases: psa_trend 1.00, radiology_report 1.00, previous_notes 0.90, laboratory_results 0.89, family_history 0.70.
