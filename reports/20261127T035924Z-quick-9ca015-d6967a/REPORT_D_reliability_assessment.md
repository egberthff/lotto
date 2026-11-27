# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T035924Z-quick-9ca015-d6967a`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-biased · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T03:59:24+00:00 · **Data fingerprint:** `d6967a918f8371c4` · **Config fingerprint:** `9ca015a4e3df`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 150 draws; tuning segment: 540 draws (hyperparameter search and ensemble eligibility); holdout segment: 810 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| frequency | -0.0088 | 0.0121 | 1.0275 | 0.1521 | 0.6084 | 8.1487 | -5.586e-05 |
| ewma | -0.0590 | -0.0444 | -2.5829 | 0.9951 | 1.0000 | 6.4720 | 1.242e-04 |
| markov | 0.0049 | 0.0168 | 3.0907 | 9.984e-04 | 0.0050 | 7.0638 | -5.837e-05 |
| gap_hazard | -0.0068 | -0.0040 | -0.6956 | 0.7567 | 1.0000 | -0.0374 | 1.329e-05 |
| analog_knn | -0.1168 | -0.1137 | -5.7642 | 1.0000 | 1.0000 | 2.9707 | 3.411e-04 |
| ENSEMBLE | — | 0.0137 | 3.2892 | 5.024e-04 | — | 7.0638 | -4.656e-05 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00625; calibration chi-square p = 0.001.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.0878–0.0979 | 0.0961 | 0.1056 | 4698 |
| 0.0979–0.0995 | 0.0988 | 0.0954 | 4698 |
| 0.0995–0.1007 | 0.1001 | 0.1045 | 4698 |
| 0.1007–0.1017 | 0.1012 | 0.0983 | 4698 |
| 0.1017–0.1027 | 0.1022 | 0.0973 | 4698 |
| 0.1027–0.1038 | 0.1033 | 0.0958 | 4698 |
| 0.1038–0.1050 | 0.1044 | 0.1045 | 4698 |
| 0.1050–0.1066 | 0.1057 | 0.0949 | 4698 |
| 0.1066–0.1098 | 0.1080 | 0.1062 | 4698 |
| 0.1098–0.1347 | 0.1146 | 0.1320 | 4698 |

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-biased' is not official; registry untouched

## Assessment of genuine predictive advantage

Evidence of out-of-sample predictive advantage was found for: markov. The effect size must be judged against the combination odds below; statistical significance does not imply a profitable or reliable edge.
