# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040104Z-quick-a5cc2b-d6967a`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-biased · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:01:04+00:00 · **Data fingerprint:** `d6967a918f8371c4` · **Config fingerprint:** `a5cc2bbdd757`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 150 draws; tuning segment: 540 draws (hyperparameter search and ensemble eligibility); holdout segment: 810 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| markov | 0.0049 | 0.0168 | 3.0907 | 9.984e-04 | 0.0050 | 7.0638 | -5.837e-05 |
| gap_hazard | -0.0068 | -0.0040 | -0.6956 | 0.7567 | 1.0000 | -0.0374 | 1.329e-05 |
| analog_knn | -0.1168 | -0.1137 | -5.7642 | 1.0000 | 1.0000 | 2.9707 | 3.411e-04 |
| frequency | 0.0193 | 0.0233 | 2.9144 | 0.0018 | 0.0071 | 8.1487 | -8.523e-05 |
| ewma | 0.0087 | 0.0136 | 1.9404 | 0.0262 | 0.0785 | 6.4720 | -4.714e-05 |
| ENSEMBLE | — | 0.0186 | 3.3580 | 3.925e-04 | — | 7.8528 | -6.464e-05 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00698; calibration chi-square p = 0.000.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.0848–0.0969 | 0.0945 | 0.1011 | 4698 |
| 0.0969–0.0990 | 0.0980 | 0.1039 | 4698 |
| 0.0990–0.1003 | 0.0997 | 0.0988 | 4698 |
| 0.1003–0.1013 | 0.1008 | 0.1069 | 4698 |
| 0.1013–0.1023 | 0.1018 | 0.0907 | 4698 |
| 0.1023–0.1033 | 0.1028 | 0.0990 | 4698 |
| 0.1033–0.1046 | 0.1039 | 0.1032 | 4698 |
| 0.1046–0.1064 | 0.1054 | 0.0917 | 4698 |
| 0.1064–0.1111 | 0.1082 | 0.1034 | 4698 |
| 0.1111–0.1458 | 0.1194 | 0.1358 | 4698 |

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-biased' is not official; registry untouched

## Assessment of genuine predictive advantage

Evidence of out-of-sample predictive advantage was found for: markov, frequency. The effect size must be judged against the combination odds below; statistical significance does not imply a profitable or reliable edge.
