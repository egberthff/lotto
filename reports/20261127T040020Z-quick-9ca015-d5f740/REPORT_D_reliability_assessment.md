# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040020Z-quick-9ca015-d5f740`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:20+00:00 · **Data fingerprint:** `d5f740850fd7fb97` · **Config fingerprint:** `9ca015a4e3df`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 150 draws; tuning segment: 540 draws (hyperparameter search and ensemble eligibility); holdout segment: 810 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| frequency | -0.0592 | -0.0260 | -2.8239 | 0.9976 | 1.0000 | 0.4064 | 8.230e-05 |
| ewma | -0.0943 | -0.1034 | -6.6168 | 1.0000 | 1.0000 | -0.6785 | 3.259e-04 |
| markov | -0.0055 | -0.0071 | -1.6559 | 0.9511 | 1.0000 | 0.0612 | 2.295e-05 |
| gap_hazard | -0.0111 | -0.0143 | -3.2551 | 0.9994 | 1.0000 | 0.7023 | 4.511e-05 |
| analog_knn | -0.1374 | -0.1518 | -7.5385 | 1.0000 | 1.0000 | 0.6530 | 4.800e-04 |
| ENSEMBLE | — | -5.263e-15 | -73.9960 | 1.0000 | — | -1.1223 | 0.0000 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00000; calibration chi-square p = 1.000.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.1034–0.1034 | 0.1034 | 0.1034 | 46980 |

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-uniform' is not official; registry untouched

## Assessment of genuine predictive advantage

No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals). Ranked numbers and combinations below are therefore effectively equivalent to random selection: every combination retains a probability of about 1 in 40,475,358.
