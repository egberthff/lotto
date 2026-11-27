# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040017Z-quick-9ca015-61d695`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:17+00:00 · **Data fingerprint:** `61d6954be8bdcd41` · **Config fingerprint:** `9ca015a4e3df`

## Methods investigated

| Model | Family | Hypothesis tested | Parameters |
|---|---|---|---|
| uniform | uniform | Fair draw: every number has inclusion probability k/N; every combination 1/C(N,k). | {"shrink": 0.0} |
| frequency | frequency | Stationary per-number bias; posterior mean with prior strength alpha toward k/N. | {"alpha": 50, "shrink": 0.0} |
| ewma | ewma | Slowly drifting per-number bias with exponential memory (half-life in draws). | {"half_life": 100, "alpha": 10, "shrink": 0.0} |
| markov | markov | Number-to-number transition dependence at a fixed lag. | {"lag": 1, "alpha": 200, "shrink": 0.0} |
| gap_hazard | gap_hazard | Reappearance probability depends on time since last appearance (renewal process). | {"max_gap": 40, "beta": 300, "shrink": 0.0} |
| analog_knn | analog_knn | Low-dimensional deterministic dynamics: similar recent histories precede similar draws. | {"embed": 2, "neighbors": 50, "alpha": 50, "lag_decay": 0.7, "shrink": 0.0} |

Analytical (non-predictive) investigations — distributional, temporal, number-theoretic, positional, information-theoretic, periodicity, drift, nonlinear-dynamics and chaos diagnostics — are reported in Report A.

## Model comparison (holdout segment, never used for tuning or selection)

| Model | LogLik gain/draw (nats) | 95% block-bootstrap CI | DM p | DM p (Holm) | Top-6 hits | Expected | Set log-lik gain | ECE | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| uniform | -5.303e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.6259 | 0.6207 | — | 1.388e-17 | 0.0154 |
| markov | -0.0086 | [-0.0181, 0.0001] | 0.9681 | 1.0000 | 0.6383 | 0.6207 | — | 0.0054 | 0.0391 |
| gap_hazard | -0.0097 | [-0.0190, 0.0001] | 0.9766 | 1.0000 | 0.6259 | 0.6207 | — | 0.0052 | 0.0296 |
| frequency | -0.0277 | [-0.0470, -0.0070] | 0.9968 | 1.0000 | 0.6185 | 0.6207 | — | 0.0078 | 0.0738 |
| ewma | -0.0896 | [-0.1189, -0.0644] | 1.0000 | 1.0000 | 0.6074 | 0.6207 | — | 0.0127 | 0.0902 |
| analog_knn | -0.1671 | [-0.2061, -0.1268] | 1.0000 | 1.0000 | 0.6494 | 0.6207 | — | 0.0183 | 0.1290 |

*Log-likelihood gain* is the per-draw improvement of the proper log score over the uniform baseline; positive = better than a fair-draw model. *Set log-lik gain* is log P(actual 6-set) under the model's coherent joint distribution minus log(1/40,475,358).

## Hyperparameter search (tuning segment only)

| Model | Trials | Selected parameters |
|---|---|---|
| uniform | 0 | {} |
| frequency | 0 | {"alpha": 50} |
| ewma | 0 | {"half_life": 100, "alpha": 10} |
| markov | 0 | {"lag": 1, "alpha": 200} |
| gap_hazard | 0 | {"max_gap": 40, "beta": 300} |
| analog_knn | 0 | {"embed": 2, "neighbors": 50, "alpha": 50, "lag_decay": 0.7} |

## Detected relationships

No model produced a validated predictive relationship.

## Failed hypotheses

- **frequency** — Stationary per-number bias; posterior mean with prior strength alpha toward k/N. → not supported out-of-sample (gain -0.0277 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain -0.0896 nats/draw, Holm p = 1.0000)
- **markov** — Number-to-number transition dependence at a fixed lag. → not supported out-of-sample (gain -0.0086 nats/draw, Holm p = 1.0000)
- **gap_hazard** — Reappearance probability depends on time since last appearance (renewal process). → not supported out-of-sample (gain -0.0097 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.1671 nats/draw, Holm p = 1.0000)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform', 'markov']. Excluded: ['frequency', 'ewma', 'gap_hazard', 'analog_knn'].

| Expert | Final weight |
|---|---|
| uniform | 0.8119 |
| markov | 0.1881 |
