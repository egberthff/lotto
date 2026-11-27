# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T041044Z-deep-d6dc09-906863`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** official · **Cutoff:** 2026-11-24 · **Mode:** deep · **Seed:** 658  
**Generated:** 2026-11-27T04:10:44+00:00 · **Data fingerprint:** `90686332a898a9ee` · **Config fingerprint:** `d6dc094ebe76`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 200 draws; tuning segment: 547 draws (hyperparameter search and ensemble eligibility); holdout segment: 820 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| anti_frequency | -0.0159 | -0.0099 | -1.6421 | 0.9497 | 1.0000 | -0.8805 | 3.155e-05 |
| window | -0.0064 | -1.856e-04 | -0.0456 | 0.5182 | 1.0000 | 0.6388 | -3.304e-07 |
| frequency | -0.0013 | -5.299e-15 | -80.2514 | 1.0000 | 1.0000 | 0.6879 | 0.0000 |
| markov | -4.028e-04 | -0.0022 | -1.5810 | 0.9431 | 1.0000 | -0.6355 | 6.909e-06 |
| ewma | -0.0040 | -1.048e-04 | -0.0362 | 0.5144 | 1.0000 | 0.2468 | 3.916e-07 |
| gap_hazard | -0.0024 | -0.0060 | -2.1880 | 0.9857 | 1.0000 | -0.1944 | 1.911e-05 |
| analog_knn | -0.0217 | -0.0215 | -3.4955 | 0.9998 | 1.0000 | -0.5374 | 6.927e-05 |
| spectral | -0.1643 | -0.0502 | -4.8856 | 1.0000 | 1.0000 | -0.5865 | 1.592e-04 |
| logistic | -0.0024 | -0.0046 | -1.2156 | 0.8879 | 1.0000 | -0.2924 | 1.490e-05 |
| gbm | -0.0271 | -0.0075 | -1.6960 | 0.9551 | 1.0000 | 0.4918 | 2.328e-05 |
| mlp | -0.2831 | -0.1197 | -6.0975 | 1.0000 | 1.0000 | 0.8839 | 3.776e-04 |
| ENSEMBLE | — | -5.299e-15 | -80.2514 | 1.0000 | — | 0.6879 | 0.0000 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00000; calibration chi-square p = 1.000.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.1034–0.1034 | 0.1034 | 0.1034 | 47560 |

## Fair-lottery simulation (selection-aware null)

The complete cheap-model pipeline was rerun on 50 simulated fair datasets of identical size. Ensemble holdout gain: observed -0.00000 vs null mean -0.00014 (95th pct +0.00059), p = 0.529. Best single model: observed -0.00000 vs null 95th pct +0.00218, p = 0.647.

## Time-shuffle permutation test (temporal structure)

| Model | Observed gain | Null mean | Null SD | p | Trials |
|---|---|---|---|---|---|
| frequency | -5.299e-15 | -1.208e-04 | 2.047e-04 | 0.0588 | 50 |
| ewma | -1.048e-04 | -0.0018 | 7.633e-04 | 0.0392 | 50 |
| window | -1.856e-04 | -0.0044 | 0.0018 | 0.0392 | 50 |

## Statistical power (what this sample could detect)

| Bias | Detection rate (α=0.05) |
|---|---|
| 5 numbers drawn with weight 1.05x | 0.0740 |
| 5 numbers drawn with weight 1.10x | 0.1940 |
| 5 numbers drawn with weight 1.20x | 0.7320 |
| 5 numbers drawn with weight 1.30x | 0.9900 |
| 5 numbers drawn with weight 1.50x | 1.0000 |

A bias too small to detect at this sample size cannot be exploited reliably either; failing to reject randomness is therefore bounded by this power.

## Model stability across random seeds

| Model | Seeds | Mean gain | SD |
|---|---|---|---|
| analog_knn | 3 | -0.0244 | 0.0026 |
| gbm | 3 | -0.0067 | 8.674e-19 |
| mlp | 3 | -0.1099 | 0.0107 |

## Model promotion

Promoted: **False** — not significantly better than both champion and uniform; champion retained

## Assessment of genuine predictive advantage

No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals, and fair-lottery simulations). Ranked numbers and combinations below are therefore effectively equivalent to random selection: every combination retains a probability of about 1 in 40,475,358.
