# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040433Z-deep-a5cc2b-facd39`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2025-11-11 · **Mode:** deep · **Seed:** 658  
**Generated:** 2026-11-27T04:04:33+00:00 · **Data fingerprint:** `facd397316416100` · **Config fingerprint:** `a5cc2bbdd757`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 200 draws; tuning segment: 600 draws (hyperparameter search and ensemble eligibility); holdout segment: 900 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| anti_frequency | -0.0128 | -0.0072 | -1.4969 | 0.9328 | 1.0000 | -0.2630 | 2.275e-05 |
| window | -9.533e-04 | -0.0017 | -0.9210 | 0.8215 | 1.0000 | 0.8131 | 5.463e-06 |
| markov | 2.367e-04 | -0.0018 | -1.4811 | 0.9307 | 1.0000 | -0.8711 | 5.883e-06 |
| frequency | -0.0023 | -9.845e-05 | -2.3189 | 0.9898 | 1.0000 | 0.2049 | 3.148e-07 |
| ewma | -0.0036 | -0.0027 | -2.2303 | 0.9871 | 1.0000 | -0.0758 | 8.491e-06 |
| gap_hazard | 0.0015 | -0.0041 | -1.1181 | 0.8682 | 1.0000 | 1.2809 | 1.258e-05 |
| analog_knn | -0.0199 | -0.0210 | -4.3579 | 1.0000 | 1.0000 | -1.8536 | 6.911e-05 |
| spectral | -0.1209 | -0.0538 | -5.3411 | 1.0000 | 1.0000 | -0.0290 | 1.714e-04 |
| logistic | -0.0018 | -9.762e-04 | -0.3013 | 0.6184 | 1.0000 | 0.8598 | 3.098e-06 |
| gbm | -0.0277 | -0.0182 | -3.7634 | 0.9999 | 1.0000 | -1.3857 | 5.990e-05 |
| mlp | -0.2208 | -0.1296 | -7.5194 | 1.0000 | 1.0000 | 0.1113 | 4.273e-04 |
| ENSEMBLE | — | -4.551e-04 | -0.4787 | 0.6839 | — | 1.7019 | 1.421e-06 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00333; calibration chi-square p = 0.591.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.0994–0.1021 | 0.1016 | 0.1038 | 5220 |
| 0.1021–0.1025 | 0.1024 | 0.1065 | 5220 |
| 0.1025–0.1028 | 0.1027 | 0.1100 | 5220 |
| 0.1028–0.1030 | 0.1029 | 0.1011 | 5220 |
| 0.1030–0.1033 | 0.1032 | 0.1017 | 5220 |
| 0.1033–0.1035 | 0.1034 | 0.1006 | 5220 |
| 0.1035–0.1037 | 0.1036 | 0.1021 | 5220 |
| 0.1037–0.1041 | 0.1039 | 0.1013 | 5220 |
| 0.1041–0.1051 | 0.1044 | 0.0979 | 5220 |
| 0.1051–0.1114 | 0.1064 | 0.1094 | 5220 |

## Fair-lottery simulation (selection-aware null)

The complete cheap-model pipeline was rerun on 50 simulated fair datasets of identical size. Ensemble holdout gain: observed -0.00046 vs null mean -0.00020 (95th pct +0.00097), p = 0.745. Best single model: observed -0.00010 vs null 95th pct +0.00147, p = 0.588.

## Time-shuffle permutation test (temporal structure)

| Model | Observed gain | Null mean | Null SD | p | Trials |
|---|---|---|---|---|---|
| frequency | -9.845e-05 | -6.483e-04 | 5.816e-04 | 0.1961 | 50 |
| logistic | -9.762e-04 | -0.0025 | 0.0022 | 0.2941 | 50 |
| window | -0.0017 | -0.0023 | 0.0013 | 0.4118 | 50 |

## Statistical power (what this sample could detect)

| Bias | Detection rate (α=0.05) |
|---|---|
| 5 numbers drawn with weight 1.05x | 0.0660 |
| 5 numbers drawn with weight 1.10x | 0.1980 |
| 5 numbers drawn with weight 1.20x | 0.7640 |
| 5 numbers drawn with weight 1.30x | 0.9940 |
| 5 numbers drawn with weight 1.50x | 1.0000 |

A bias too small to detect at this sample size cannot be exploited reliably either; failing to reject randomness is therefore bounded by this power.

## Model stability across random seeds

| Model | Seeds | Mean gain | SD |
|---|---|---|---|
| analog_knn | 3 | -0.0205 | 0.0014 |
| gbm | 3 | -0.0182 | 0.0000 |
| mlp | 3 | -0.1139 | 0.0043 |

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-uniform' is not official; registry untouched

## Assessment of genuine predictive advantage

No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals, and fair-lottery simulations). Ranked numbers and combinations below are therefore effectively equivalent to random selection: every combination retains a probability of about 1 in 40,475,358.
