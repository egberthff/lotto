# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040104Z-quick-a5cc2b-d6967a`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-biased · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:01:04+00:00 · **Data fingerprint:** `d6967a918f8371c4` · **Config fingerprint:** `a5cc2bbdd757`

## Methods investigated

| Model | Family | Hypothesis tested | Parameters |
|---|---|---|---|
| uniform | uniform | Fair draw: every number has inclusion probability k/N; every combination 1/C(N,k). | {"shrink": 0.0} |
| markov | markov | Number-to-number transition dependence at a fixed lag. | {"lag": 1, "alpha": 200, "shrink": 0.0} |
| gap_hazard | gap_hazard | Reappearance probability depends on time since last appearance (renewal process). | {"max_gap": 40, "beta": 300, "shrink": 0.0} |
| analog_knn | analog_knn | Low-dimensional deterministic dynamics: similar recent histories precede similar draws. | {"embed": 2, "neighbors": 50, "alpha": 50, "lag_decay": 0.7, "shrink": 0.0} |
| frequency | frequency | Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). | {"alpha": "auto", "shrink": 0.0} |
| ewma | ewma | Slowly drifting per-number bias with exponential memory (half-life in draws). | {"half_life": 100, "alpha": "auto", "shrink": 0.0} |

Analytical (non-predictive) investigations — distributional, temporal, number-theoretic, positional, information-theoretic, periodicity, drift, nonlinear-dynamics and chaos diagnostics — are reported in Report A.

## Model comparison (holdout segment, never used for tuning or selection)

| Model | LogLik gain/draw (nats) | 95% block-bootstrap CI | DM p | DM p (Holm) | Top-6 hits | Expected | Set log-lik gain | ECE | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| frequency | 0.0233 | [0.0079, 0.0395] | 0.0018 | 0.0071 | 0.8247 | 0.6207 | — | 0.0075 | 0.0850 |
| markov | 0.0168 | [0.0069, 0.0280] | 9.984e-04 | 0.0050 | 0.7975 | 0.6207 | — | 0.0064 | 0.0000 |
| ewma | 0.0136 | [0.0006, 0.0292] | 0.0262 | 0.0785 | 0.7827 | 0.6207 | — | 0.0054 | 0.1061 |
| uniform | -5.312e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.6481 | 0.6207 | — | 1.388e-17 | 0.0000 |
| gap_hazard | -0.0040 | [-0.0160, 0.0071] | 0.7567 | 1.0000 | 0.6198 | 0.6207 | — | 0.0046 | 0.0000 |
| analog_knn | -0.1137 | [-0.1479, -0.0712] | 1.0000 | 1.0000 | 0.6951 | 0.6207 | — | 0.0152 | 0.0000 |

*Log-likelihood gain* is the per-draw improvement of the proper log score over the uniform baseline; positive = better than a fair-draw model. *Set log-lik gain* is log P(actual 6-set) under the model's coherent joint distribution minus log(1/40,475,358).

## Hyperparameter search (tuning segment only)

| Model | Trials | Selected parameters |
|---|---|---|
| uniform | 0 | {} |
| frequency | 0 | {"alpha": "auto"} |
| ewma | 0 | {"half_life": 100, "alpha": "auto"} |
| markov | 0 | {"lag": 1, "alpha": 200} |
| gap_hazard | 0 | {"max_gap": 40, "beta": 300} |
| analog_knn | 0 | {"embed": 2, "neighbors": 50, "alpha": 50, "lag_decay": 0.7} |

## Detected relationships

Models with Holm-significant, CI-positive holdout gain: ['markov', 'frequency'].

## Failed hypotheses

- **gap_hazard** — Reappearance probability depends on time since last appearance (renewal process). → not supported out-of-sample (gain -0.0040 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.1137 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain +0.0136 nats/draw, Holm p = 0.0785)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform', 'markov', 'frequency', 'ewma']. Excluded: ['gap_hazard', 'analog_knn'].

| Expert | Final weight |
|---|---|
| frequency | 0.4522 |
| uniform | 0.2778 |
| markov | 0.1874 |
| ewma | 0.0827 |
