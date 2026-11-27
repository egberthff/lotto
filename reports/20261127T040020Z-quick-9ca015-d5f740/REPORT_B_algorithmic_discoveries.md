# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040020Z-quick-9ca015-d5f740`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:20+00:00 · **Data fingerprint:** `d5f740850fd7fb97` · **Config fingerprint:** `9ca015a4e3df`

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
| uniform | -5.263e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.5926 | 0.6207 | — | 1.388e-17 | 0.0159 |
| markov | -0.0071 | [-0.0157, 0.0008] | 0.9511 | 1.0000 | 0.6222 | 0.6207 | — | 0.0047 | 0.0370 |
| gap_hazard | -0.0143 | [-0.0229, -0.0060] | 0.9994 | 1.0000 | 0.6383 | 0.6207 | — | 0.0051 | 0.0292 |
| frequency | -0.0260 | [-0.0459, -0.0080] | 0.9976 | 1.0000 | 0.6309 | 0.6207 | — | 0.0082 | 0.0715 |
| ewma | -0.1034 | [-0.1363, -0.0761] | 1.0000 | 1.0000 | 0.6037 | 0.6207 | — | 0.0149 | 0.0912 |
| analog_knn | -0.1518 | [-0.1947, -0.1157] | 1.0000 | 1.0000 | 0.6370 | 0.6207 | — | 0.0205 | 0.1238 |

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

- **frequency** — Stationary per-number bias; posterior mean with prior strength alpha toward k/N. → not supported out-of-sample (gain -0.0260 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain -0.1034 nats/draw, Holm p = 1.0000)
- **markov** — Number-to-number transition dependence at a fixed lag. → not supported out-of-sample (gain -0.0071 nats/draw, Holm p = 1.0000)
- **gap_hazard** — Reappearance probability depends on time since last appearance (renewal process). → not supported out-of-sample (gain -0.0143 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.1518 nats/draw, Holm p = 1.0000)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform']. Excluded: ['frequency', 'ewma', 'markov', 'gap_hazard', 'analog_knn'].

| Expert | Final weight |
|---|---|
| uniform | 1.0000 |
