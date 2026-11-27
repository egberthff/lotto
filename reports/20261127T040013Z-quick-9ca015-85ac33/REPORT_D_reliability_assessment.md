# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040013Z-quick-9ca015-85ac33`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:13+00:00 · **Data fingerprint:** `85ac3343d485f270` · **Config fingerprint:** `9ca015a4e3df`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 150 draws; tuning segment: 540 draws (hyperparameter search and ensemble eligibility); holdout segment: 810 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| frequency | -0.0526 | -0.0236 | -3.2664 | 0.9995 | 1.0000 | 1.1954 | 7.350e-05 |
| ewma | -0.1093 | -0.0919 | -6.4888 | 1.0000 | 1.0000 | 0.6037 | 2.862e-04 |
| markov | -0.0031 | -0.0060 | -1.4462 | 0.9259 | 1.0000 | 0.8996 | 1.845e-05 |
| gap_hazard | -0.0101 | -0.0085 | -1.6006 | 0.9453 | 1.0000 | 0.1598 | 2.705e-05 |
| analog_knn | -0.1426 | -0.1546 | -7.6981 | 1.0000 | 1.0000 | -0.3826 | 4.881e-04 |
| ENSEMBLE | — | -5.312e-15 | -82.6817 | 1.0000 | — | 0.2092 | 0.0000 |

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
