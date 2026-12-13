# Pseudo-labels for the 104 unlabeled Task 1 cases

Labelers read the two agent-input files of a case (structured record and all five documents) and fill in the
clinician's form; they never see the answer files of the case they label. Model: Claude Opus 5.5 through the `claude`
command-line client, no tools, schema-constrained output. Method and commands: [labeling/README.md](../labeling/README.md).

| Labeler | What it sees besides the case | Cases labeled |
|---|---|---|
| `claude-opus` | nothing (zero-shot) | all 195 |
| `claude-opus-dev-examples` | the 60 dev cases with the clinicians' forms as worked examples | 31 test + 104 unlabeled |

## Agreement with the clinicians

Test split (31 cases), the only cases both labelers labeled and neither saw a clinician form for:

| Labeler | Accuracy | Cohen's kappa | Says yes | Prior biopsy None | Negative | Positive |
|---|---|---|---|---|---|---|
| claude-opus-dev-examples | 0.81 | 0.58 | 21/31 | 1.00 (8) | 0.67 (6) | 0.76 (17) |
| claude-opus | 0.74 | 0.40 | 25/31 | 1.00 (8) | 0.67 (6) | 0.65 (17) |
| rule: PI-RADS ≥ 4 | 0.71 | 0.29 | 28/31 | 1.00 (8) | 0.83 (6) | 0.53 (17) |

Clinicians say yes in 19/31. Scored with the official evaluator as if the labeler were an agent (deterministic, no
judge): `claude-opus-dev-examples` 0.749 (95% CI 0.617–0.855), `claude-opus` 0.695 (0.563–0.807).

Zero-shot on all 91 clinician-labeled cases, `claude-opus`: accuracy 0.73, kappa 0.35, says yes 77/91 (clinicians
56/91), accuracy 0.59 on the 49 men with a prior positive biopsy; the PI-RADS ≥ 4 rule on the same cases: 0.71, kappa
0.32. A frontier model that reads every document is, zero-shot, barely better than the one-line rule and shares its
bias towards biopsy. The worked examples remove most of that bias.

The labelers agree with each other on 0.87 of the test cases (kappa 0.67) and 0.81 of the unlabeled ones (kappa 0.53).

## Pseudo-labels used

`data/pseudo_task1/` (local): `claude-opus-dev-examples` on all 104 unlabeled cases, 67 of them with a prior positive
biopsy. With one model family there is no cross-family consensus yet; a second family is needed before the labels can
be called checked by an independent model.

Limits:

- 31 test cases: one case moves accuracy by 0.03, and the two labelers differ by two correct decisions. The confidence
  intervals overlap.
- Moderate agreement (kappa 0.58) means roughly one pseudo-label in five may differ from what the clinician would decide;
  scores against pseudo-labels measure agreement with the labeler, not with clinicians.
- The labeler learned the clinic's way of filling the form from the dev cases, so anything fitted on its labels is not
  independent of the dev references.

## Calibration fitted on pseudo-labels

agent_v3 takes its confidence and variable weights from a table per decision. Tables fitted on the dev references,
on the pseudo-labels only, and on both differ in two cells of the "no" row (prior biopsy decisive instead of
important; PSA density important in the pseudo-only table). Re-applied to the existing dev run without new model calls
(`evaluation.recalibrate`):

| Table fitted on | Task 1 score on dev (95% CI) | Mean case score |
|---|---|---|
| dev references (in sample) | 0.707 (0.614–0.790) | 0.595 |
| pseudo-labels only | 0.707 (0.614–0.790) | 0.596 |
| dev + pseudo-labels | 0.707 (0.614–0.790) | 0.595 |

The table fitted without the dev references matches the in-sample one on dev. Out of sample, on the test run of
agent_v3: 0.692 with the dev table, 0.693 with the pseudo-label table, 0.692 with both
([models_and_test.md](models_and_test.md)).

## Runs scored against the pseudo-labels

agent_v3 on the 104 unlabeled cases: 0.706 (95% CI 0.634–0.772), accuracy 0.721, says yes far more often than the
labeler (sensitivity 0.955, specificity 0.316), the same pattern as against the clinicians on dev and test. MedGemma
2 in the same agent scores the same, as its decisions come from the same rule.
