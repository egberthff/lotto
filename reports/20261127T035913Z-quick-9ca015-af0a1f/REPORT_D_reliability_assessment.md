# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T035913Z-quick-9ca015-af0a1f`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2020-02-11 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T03:59:13+00:00 · **Data fingerprint:** `af0a1fd97a72d0ba` · **Config fingerprint:** `9ca015a4e3df`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 150 draws; tuning segment: 260 draws (hyperparameter search and ensemble eligibility); holdout segment: 390 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| frequency | -0.0568 | -0.0525 | -4.2066 | 1.0000 | 1.0000 | -0.2892 | 1.705e-04 |
| ewma | -0.1059 | -0.1124 | -5.8662 | 1.0000 | 1.0000 | -2.1370 | 3.585e-04 |
| markov | -0.0011 | -0.0057 | -1.0336 | 0.8493 | 1.0000 | 0.1372 | 1.780e-05 |
| gap_hazard | 0.0021 | -0.0151 | -1.7898 | 0.9633 | 1.0000 | 0.2794 | 4.712e-05 |
| analog_knn | -0.1586 | -0.1467 | -5.1860 | 1.0000 | 1.0000 | -0.9288 | 4.703e-04 |
| ENSEMBLE | — | -0.0029 | -1.0934 | 0.8629 | — | 0.2794 | 9.488e-06 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00687; calibration chi-square p = 0.083.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.0889–0.1012 | 0.0995 | 0.1039 | 2262 |
| 0.1012–0.1020 | 0.1017 | 0.1159 | 2260 |
| 0.1020–0.1026 | 0.1023 | 0.0991 | 2261 |
| 0.1026–0.1029 | 0.1028 | 0.1087 | 2264 |
| 0.1029–0.1032 | 0.1031 | 0.0889 | 2262 |
| 0.1032–0.1037 | 0.1034 | 0.0999 | 2262 |
| 0.1037–0.1043 | 0.1040 | 0.1048 | 2262 |
| 0.1043–0.1049 | 0.1046 | 0.1016 | 2263 |
| 0.1049–0.1061 | 0.1054 | 0.1145 | 2262 |
| 0.1061–0.1212 | 0.1077 | 0.0973 | 2262 |

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-uniform' is not official; registry untouched

## Assessment of genuine predictive advantage

No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals). Ranked numbers and combinations below are therefore effectively equivalent to random selection: every combination retains a probability of about 1 in 40,475,358.
