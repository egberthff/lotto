# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040007Z-quick-9ca015-9d73cc`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-carryover · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:07+00:00 · **Data fingerprint:** `9d73cccf586d4c97` · **Config fingerprint:** `9ca015a4e3df`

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
| gap_hazard | 0.3328 | [0.2749, 0.3930] | 7.769e-29 | 3.885e-28 | 1.2691 | 0.6207 | — | 0.0052 | 0.0000 |
| markov | 0.0393 | [0.0302, 0.0498] | 1.197e-15 | 4.787e-15 | 0.8333 | 0.6207 | — | 0.0076 | 0.0000 |
| uniform | -5.307e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.6210 | 0.6207 | — | 1.388e-17 | 0.0000 |
| analog_knn | -0.0200 | [-0.0580, 0.0208] | 0.8368 | 1.0000 | 0.7617 | 0.6207 | — | 0.0108 | 0.0000 |
| frequency | -0.0241 | [-0.0395, -0.0060] | 0.9978 | 1.0000 | 0.6444 | 0.6207 | — | 0.0072 | 0.0000 |
| ewma | -0.0586 | [-0.0910, -0.0215] | 0.9994 | 1.0000 | 0.6790 | 0.6207 | — | 0.0133 | 0.0000 |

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

Models with Holm-significant, CI-positive holdout gain: ['markov', 'gap_hazard'].

## Failed hypotheses

- **frequency** — Stationary per-number bias; posterior mean with prior strength alpha toward k/N. → not supported out-of-sample (gain -0.0241 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain -0.0586 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.0200 nats/draw, Holm p = 1.0000)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform', 'markov', 'gap_hazard']. Excluded: ['frequency', 'ewma', 'analog_knn'].

| Expert | Final weight |
|---|---|
| gap_hazard | 0.9741 |
| uniform | 0.0178 |
| markov | 0.0080 |
