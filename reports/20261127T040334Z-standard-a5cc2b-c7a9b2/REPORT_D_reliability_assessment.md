# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040334Z-standard-a5cc2b-c7a9b2`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2025-11-11 · **Mode:** standard · **Seed:** 658  
**Generated:** 2026-11-27T04:03:34+00:00 · **Data fingerprint:** `c7a9b2090b93f56c` · **Config fingerprint:** `a5cc2bbdd757`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 200 draws; tuning segment: 600 draws (hyperparameter search and ensemble eligibility); holdout segment: 900 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| frequency | -1.715e-04 | -8.573e-05 | -1.4768 | 0.9301 | 1.0000 | 0.0645 | 2.741e-07 |
| window | -0.0044 | -4.588e-04 | -0.1654 | 0.5657 | 1.0000 | 1.9826 | 1.560e-06 |
| ewma | -0.0020 | 9.742e-05 | 0.0495 | 0.4802 | 1.0000 | 1.2341 | -3.625e-07 |
| anti_frequency | -0.0039 | -0.0103 | -2.2366 | 0.9873 | 1.0000 | 1.9826 | 3.171e-05 |
| markov | -0.0037 | -0.0100 | -2.3023 | 0.9893 | 1.0000 | 1.1405 | 3.105e-05 |
| gap_hazard | -0.0092 | -0.0116 | -2.4690 | 0.9932 | 1.0000 | -1.0115 | 3.725e-05 |
| spectral | -0.1129 | -0.0456 | -4.4870 | 1.0000 | 1.0000 | -0.0758 | 1.442e-04 |
| analog_knn | -0.0165 | -0.0097 | -1.7140 | 0.9567 | 1.0000 | 0.9066 | 3.134e-05 |
| logistic | -8.874e-04 | -0.0068 | -2.4453 | 0.9928 | 1.0000 | 0.0645 | 2.164e-05 |
| ENSEMBLE | — | -5.357e-15 | -84.4629 | 1.0000 | — | 0.2049 | 0.0000 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00000; calibration chi-square p = 1.000.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.1034–0.1034 | 0.1034 | 0.1034 | 52200 |

## Statistical power (what this sample could detect)

| Bias | Detection rate (α=0.05) |
|---|---|
| 5 numbers drawn with weight 1.05x | 0.1000 |
| 5 numbers drawn with weight 1.10x | 0.1800 |
| 5 numbers drawn with weight 1.20x | 0.7800 |
| 5 numbers drawn with weight 1.30x | 1.0000 |
| 5 numbers drawn with weight 1.50x | 1.0000 |

A bias too small to detect at this sample size cannot be exploited reliably either; failing to reject randomness is therefore bounded by this power.

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-uniform' is not official; registry untouched

## Assessment of genuine predictive advantage

No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals). Ranked numbers and combinations below are therefore effectively equivalent to random selection: every combination retains a probability of about 1 in 40,475,358.
