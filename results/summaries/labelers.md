# Labelers against the clinicians

31 cases with a clinician reference (test), labeled by every labeler listed. Labelers read the agent inputs only.

| Labeler | Accuracy | Cohen's kappa | Says yes | Accuracy, prior biopsy None | Accuracy, prior biopsy Negative | Accuracy, prior biopsy Positive |
|---|---|---|---|---|---|---|
| claude-opus-dev-examples | 0.81 | 0.58 | 21/31 | 1.00 (8) | 0.67 (6) | 0.76 (17) |
| claude-opus | 0.74 | 0.40 | 25/31 | 1.00 (8) | 0.67 (6) | 0.65 (17) |
| rule: PI-RADS >= 4 | 0.71 | 0.29 | 28/31 | 1.00 (8) | 0.83 (6) | 0.53 (17) |

Clinicians say yes in 19/31.

# Labelers against each other

| Pair | Cases | Agreement | Cohen's kappa |
|---|---|---|---|
| claude-opus-dev-examples vs claude-opus, clinician-labeled | 31 | 0.87 | 0.67 |
| claude-opus-dev-examples vs claude-opus, unlabeled | 104 | 0.81 | 0.53 |
