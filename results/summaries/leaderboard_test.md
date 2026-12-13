# Leaderboard: test split, deterministic

Reference for paired comparison: `baseline_scaffold_test`. Difference: paired bootstrap 95% CI of the Task 1 score; p: exact McNemar on decision correctness.

| Run | System | Temp | Task 1 score (95% CI) | Mean case | F1(yes) | Sens | Spec | Tools/case | Invalid | vs reference | p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| labeler_claude_opus_dev_examples_test | labeler_claude_opus_dev_examples | 1.0 | 0.749 (0.617–0.855) | 0.649 | 0.850 | 0.895 | 0.667 | 3.35 | 0 | +0.088 (-0.039…+0.228) | 0.508 |
| labeler_claude_opus_test | labeler_claude_opus | 1.0 | 0.695 (0.563–0.807) | 0.572 | 0.818 | 0.947 | 0.417 | 4.35 | 0 | +0.033 (-0.063…+0.133) | 1.000 |
| agent_v3_test_cal_pseudo | agent_v3 | 1.0 | 0.693 (0.551–0.818) | 0.577 | 0.809 | 1.000 | 0.250 | 3.00 | 0 | +0.031 (-0.029…+0.090) | 1.000 |
| agent_v3_gemma4e4b_test | agent_v3 | 1.0 | 0.692 (0.550–0.815) | 0.576 | 0.809 | 1.000 | 0.250 | 3.00 | 0 | +0.031 (-0.028…+0.088) | 1.000 |
| agent_v3_medgemma2_test | agent_v3 | 1.0 | 0.692 (0.550–0.815) | 0.576 | 0.809 | 1.000 | 0.250 | 3.00 | 0 | +0.031 (-0.028…+0.088) | 1.000 |
| agent_v3_test | agent_v3 | 1.0 | 0.692 (0.550–0.815) | 0.576 | 0.809 | 1.000 | 0.250 | 3.00 | 0 | +0.031 (-0.028…+0.088) | 1.000 |
| agent_v3_test_cal_dev_pseudo | agent_v3 | 1.0 | 0.692 (0.550–0.815) | 0.576 | 0.809 | 1.000 | 0.250 | 3.00 | 0 | +0.031 (-0.028…+0.088) | 1.000 |
| baseline_scaffold_test | baseline | 1.0 | 0.662 (0.528–0.775) | 0.515 | 0.809 | 1.000 | 0.250 | 1.97 | 0 | — | — |

## Tool usage (share of cases)

| Run | family_history | laboratory_results | previous_notes | psa_trend | radiology_report | Recall of reference |
|---|---|---|---|---|---|---|
| agent_v3_gemma4e4b_test | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 0.883 |
| agent_v3_medgemma2_test | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 0.883 |
| agent_v3_test | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 0.883 |
| agent_v3_test_cal_dev_pseudo | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 0.883 |
| agent_v3_test_cal_pseudo | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | 0.883 |
| baseline_scaffold_test | 0.03 | 0.35 | 0.06 | 0.52 | 1.00 | 0.528 |
| labeler_claude_opus_dev_examples_test | 0.00 | 0.42 | 0.94 | 1.00 | 1.00 | 0.942 |
| labeler_claude_opus_test | 0.55 | 0.90 | 0.90 | 1.00 | 1.00 | 0.978 |
