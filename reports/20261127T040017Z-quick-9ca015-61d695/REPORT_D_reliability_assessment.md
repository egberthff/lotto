# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040017Z-quick-9ca015-61d695`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:17+00:00 · **Data fingerprint:** `61d6954be8bdcd41` · **Config fingerprint:** `9ca015a4e3df`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 150 draws; tuning segment: 540 draws (hyperparameter search and ensemble eligibility); holdout segment: 810 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| frequency | -0.0531 | -0.0277 | -2.7217 | 0.9968 | 1.0000 | -0.0867 | 9.067e-05 |
| ewma | -0.1064 | -0.0896 | -6.1780 | 1.0000 | 1.0000 | -0.5305 | 2.831e-04 |
| markov | 0.0020 | -0.0086 | -1.8540 | 0.9681 | 1.0000 | 0.7023 | 2.818e-05 |
| gap_hazard | -0.0136 | -0.0097 | -1.9876 | 0.9766 | 1.0000 | 0.2092 | 3.105e-05 |
| analog_knn | -0.1288 | -0.1671 | -8.0102 | 1.0000 | 1.0000 | 1.1461 | 5.120e-04 |
| ENSEMBLE | — | -0.0017 | -0.8797 | 0.8105 | — | 0.7023 | 5.474e-06 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00335; calibration chi-square p = 0.274.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.0885–0.1006 | 0.0991 | 0.1041 | 4698 |
| 0.1006–0.1017 | 0.1012 | 0.0983 | 4698 |
| 0.1017–0.1024 | 0.1021 | 0.1043 | 4698 |
| 0.1024–0.1030 | 0.1027 | 0.1026 | 4698 |
| 0.1030–0.1034 | 0.1032 | 0.1075 | 4698 |
| 0.1034–0.1039 | 0.1036 | 0.1058 | 4698 |
| 0.1039–0.1044 | 0.1041 | 0.1054 | 4698 |
| 0.1044–0.1051 | 0.1047 | 0.1066 | 4698 |
| 0.1051–0.1063 | 0.1056 | 0.0924 | 4698 |
| 0.1063–0.1180 | 0.1080 | 0.1075 | 4698 |

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-uniform' is not official; registry untouched

## Assessment of genuine predictive advantage

No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals). Ranked numbers and combinations below are therefore effectively equivalent to random selection: every combination retains a probability of about 1 in 40,475,358.
