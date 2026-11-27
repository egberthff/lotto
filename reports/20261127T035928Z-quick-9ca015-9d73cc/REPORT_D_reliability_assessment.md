# REPORT D — RELIABILITY ASSESSMENT

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T035928Z-quick-9ca015-9d73cc`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-carryover · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T03:59:28+00:00 · **Data fingerprint:** `9d73cccf586d4c97` · **Config fingerprint:** `9ca015a4e3df`

## Validation design

Walk-forward, expanding window, models refitted on past draws only. Warm-up: 150 draws; tuning segment: 540 draws (hyperparameter search and ensemble eligibility); holdout segment: 810 draws (all significance tests). Features are strictly causal (unit-tested against future-data perturbation).

## Out-of-sample performance vs. uniform (holdout)

| Model | Tuning gain | Holdout gain | DM stat | DM p | Holm p | Top-6 hits z | Brier − uniform |
|---|---|---|---|---|---|---|---|
| frequency | -0.0623 | -0.0241 | -2.8521 | 0.9978 | 1.0000 | 0.9489 | 7.618e-05 |
| ewma | -0.0866 | -0.0586 | -3.2270 | 0.9994 | 1.0000 | 2.3297 | 1.852e-04 |
| markov | 0.0105 | 0.0393 | 7.9191 | 1.197e-15 | 4.787e-15 | 8.4939 | -1.287e-04 |
| gap_hazard | 0.3679 | 0.3328 | 11.0809 | 7.769e-29 | 3.885e-28 | 25.9016 | -0.0013 |
| analog_knn | -0.0451 | -0.0200 | -0.9815 | 0.8368 | 1.0000 | 5.6337 | 2.424e-05 |
| ENSEMBLE | — | 0.3241 | 11.2175 | 1.674e-29 | — | 25.9016 | -0.0013 |

**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but holdout gain is ≤ 0 learned noise.

## Calibration (ensemble, holdout)

Expected calibration error 0.00657; calibration chi-square p = 0.003.

| Bin | Mean predicted | Observed rate | n |
|---|---|---|---|
| 0.0718–0.0856 | 0.0828 | 0.0896 | 4698 |
| 0.0856–0.0882 | 0.0869 | 0.0832 | 4698 |
| 0.0882–0.0908 | 0.0896 | 0.0983 | 4698 |
| 0.0908–0.0928 | 0.0919 | 0.0949 | 4698 |
| 0.0928–0.0940 | 0.0934 | 0.0892 | 4698 |
| 0.0940–0.0952 | 0.0946 | 0.0954 | 4698 |
| 0.0952–0.0966 | 0.0958 | 0.0903 | 4698 |
| 0.0966–0.0989 | 0.0976 | 0.0903 | 4698 |
| 0.0989–0.1646 | 0.1035 | 0.0915 | 4698 |
| 0.1646–0.2078 | 0.1984 | 0.2118 | 4698 |

## Model promotion

Promoted: **False** — dataset 'SYNTHETIC-carryover' is not official; registry untouched

## Assessment of genuine predictive advantage

Evidence of out-of-sample predictive advantage was found for: markov, gap_hazard. The effect size must be judged against the combination odds below; statistical significance does not imply a profitable or reliable edge.
