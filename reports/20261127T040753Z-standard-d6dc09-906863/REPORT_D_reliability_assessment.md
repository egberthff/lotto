# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040753Z-standard-d6dc09-906863`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** official · **Cutoff:** 2026-11-24 · **Mode:** standard · **Seed:** 658  
**Generated:** 2026-11-27T04:07:53+00:00 · **Data fingerprint:** `90686332a898a9ee` · **Config fingerprint:** `d6dc094ebe76`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 200 draws; tuning segment: 547 draws (hyperparameter search and ensemble eligibility); holdout segment: 820 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| window | -0.0064 | -1.856e-04 | -0.0456 | 0.5182 | 1.0000 | 0.6388 | -3.304e-07 |
| anti_frequency | -0.0159 | -0.0099 | -1.6421 | 0.9497 | 1.0000 | -0.8805 | 3.155e-05 |
| frequency | -0.0013 | -5.299e-15 | -80.2514 | 1.0000 | 1.0000 | 0.6879 | 0.0000 |
| markov | -4.533e-04 | -0.0022 | -1.6285 | 0.9483 | 1.0000 | -0.8315 | 7.084e-06 |
| gap_hazard | -0.0023 | -0.0058 | -2.1281 | 0.9833 | 1.0000 | -0.2924 | 1.856e-05 |
| ewma | -0.0040 | -1.048e-04 | -0.0362 | 0.5144 | 1.0000 | 0.2468 | 3.916e-07 |
| analog_knn | -0.0207 | -0.0209 | -3.4619 | 0.9997 | 1.0000 | -0.1944 | 6.866e-05 |
| spectral | -0.1643 | -0.0502 | -4.8856 | 1.0000 | 1.0000 | -0.5865 | 1.592e-04 |
| logistic | -0.0024 | -0.0046 | -1.2156 | 0.8879 | 1.0000 | -0.2924 | 1.490e-05 |
| ENSEMBLE | — | -5.299e-15 | -80.2514 | 1.0000 | — | 0.6879 | 0.0000 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00000; calibration chi-square p = 1.000.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.1034–0.1034 | 0.1034 | 0.1034 | 47560 |

## Statistical power (what this sample could detect)

| Bias | Detection rate (α=0.05) |
|---|---|
| 5 numbers drawn with weight 1.05x | 0.1100 |
| 5 numbers drawn with weight 1.10x | 0.1100 |
| 5 numbers drawn with weight 1.20x | 0.6100 |
| 5 numbers drawn with weight 1.30x | 1.0000 |
| 5 numbers drawn with weight 1.50x | 1.0000 |

A bias too small to detect at this sample size cannot be exploited reliably either; failing to reject randomness is therefore bounded by this power.

## Model promotion

Promoted: **True** — first registered configuration (does NOT beat uniform; registered as reference only)

## Assessment of genuine predictive advantage

No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals). Ranked numbers and combinations below are therefore effectively equivalent to random selection: every combination retains a probability of about 1 in 40,475,358.
