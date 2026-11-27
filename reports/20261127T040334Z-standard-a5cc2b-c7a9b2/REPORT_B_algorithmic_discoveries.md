# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040334Z-standard-a5cc2b-c7a9b2`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2025-11-11 · **Mode:** standard · **Seed:** 658  
**Generated:** 2026-11-27T04:03:34+00:00 · **Data fingerprint:** `c7a9b2090b93f56c` · **Config fingerprint:** `a5cc2bbdd757`

## Methods investigated

| Model | Family | Hypothesis tested | Parameters |
|---|---|---|---|
| uniform | uniform | Fair draw: every number has inclusion probability k/N; every combination 1/C(N,k). | {"shrink": 0.0} |
| frequency | frequency | Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). | {"alpha": "auto", "shrink": 0.0} |
| window | window | Locally stationary bias over the last `window` draws. | {"window": 100, "alpha": "auto", "shrink": 0.0} |
| ewma | ewma | Slowly drifting per-number bias with exponential memory (half-life in draws). | {"half_life": 100, "alpha": "auto", "shrink": 0.0} |
| anti_frequency | anti_frequency | Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). | {"window": 200, "strength": 0.25, "shrink": 0.0} |
| markov | markov | Number-to-number transition dependence at a fixed lag. | {"lag": 1, "alpha": 200, "shrink": 0.0} |
| gap_hazard | gap_hazard | Reappearance probability depends on time since last appearance (renewal process). | {"max_gap": 40, "beta": 300, "shrink": 0.0} |
| spectral | spectral | Each number's indicator series contains a stable periodic component. | {"amplitude_shrink": 0.25, "n_grid": 400, "shrink": 0.0} |
| analog_knn | analog_knn | Low-dimensional deterministic dynamics: similar recent histories precede similar draws. | {"embed": 5, "neighbors": 25, "alpha": 200, "lag_decay": 0.7, "shrink": 0.0} |
| logistic | logistic | Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. | {"l2": 1000, "min_history": 30, "shrink": 0.0} |

Analytical (non-predictive) investigations — distributional, temporal, number-theoretic, positional, information-theoretic, periodicity, drift, nonlinear-dynamics and chaos diagnostics — are reported in Report A.

## Model comparison (holdout segment, never used for tuning or selection)

| Model | LogLik gain/draw (nats) | 95% block-bootstrap CI | DM p | DM p (Holm) | Top-6 hits | Expected | Set log-lik gain | ECE | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| ewma | 9.742e-05 | [-0.0042, 0.0036] | 0.4802 | 1.0000 | 0.6500 | 0.6207 | 9.548e-05 | 0.0015 | 0.1374 |
| uniform | -5.357e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.6256 | 0.6207 | -3.553e-15 | 2.776e-17 | 0.0169 |
| frequency | -8.573e-05 | [-0.0002, 0.0000] | 0.9301 | 1.0000 | 0.6222 | 0.6207 | -8.425e-05 | 3.240e-04 | 0.1378 |
| window | -4.588e-04 | [-0.0062, 0.0048] | 0.5657 | 1.0000 | 0.6678 | 0.6207 | -4.504e-04 | 0.0015 | 0.0518 |
| logistic | -0.0068 | [-0.0124, -0.0014] | 0.9928 | 1.0000 | 0.6222 | 0.6207 | -0.0067 | 0.0051 | 3.9209 |
| analog_knn | -0.0097 | [-0.0208, 0.0019] | 0.9567 | 1.0000 | 0.6422 | 0.6207 | -0.0095 | 0.0050 | 0.2053 |
| markov | -0.0100 | [-0.0186, -0.0015] | 0.9893 | 1.0000 | 0.6478 | 0.6207 | -0.0099 | 0.0060 | 0.0644 |
| anti_frequency | -0.0103 | [-0.0199, -0.0017] | 0.9873 | 1.0000 | 0.6678 | 0.6207 | -0.0101 | 0.0049 | 0.0452 |
| gap_hazard | -0.0116 | [-0.0208, -0.0030] | 0.9932 | 1.0000 | 0.5967 | 0.6207 | -0.0114 | 0.0063 | 0.0635 |
| spectral | -0.0456 | [-0.0658, -0.0248] | 1.0000 | 1.0000 | 0.6189 | 0.6207 | -0.0448 | 0.0099 | 1.0227 |

*Log-likelihood gain* is the per-draw improvement of the proper log score over the uniform baseline; positive = better than a fair-draw model. *Set log-lik gain* is log P(actual 6-set) under the model's coherent joint distribution minus log(1/40,475,358).

## Hyperparameter search (tuning segment only)

| Model | Trials | Selected parameters |
|---|---|---|
| uniform | 0 | {} |
| frequency | 6 | {"alpha": "auto"} |
| window | 7 | {"window": 100, "alpha": "auto"} |
| ewma | 7 | {"half_life": 100, "alpha": "auto"} |
| anti_frequency | 12 | {"window": 200, "strength": 0.25} |
| markov | 13 | {"lag": 1, "alpha": 200} |
| gap_hazard | 10 | {"max_gap": 40, "beta": 300} |
| spectral | 4 | {"amplitude_shrink": 0.25, "n_grid": 400} |
| analog_knn | 9 | {"embed": 5, "neighbors": 25, "alpha": 200, "lag_decay": 0.7} |
| logistic | 5 | {"l2": 1000, "min_history": 30} |

## Detected relationships

No model produced a validated predictive relationship.

## Failed hypotheses

- **frequency** — Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). → not supported out-of-sample (gain -0.0001 nats/draw, Holm p = 1.0000)
- **window** — Locally stationary bias over the last `window` draws. → not supported out-of-sample (gain -0.0005 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain +0.0001 nats/draw, Holm p = 1.0000)
- **anti_frequency** — Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). → not supported out-of-sample (gain -0.0103 nats/draw, Holm p = 1.0000)
- **markov** — Number-to-number transition dependence at a fixed lag. → not supported out-of-sample (gain -0.0100 nats/draw, Holm p = 1.0000)
- **gap_hazard** — Reappearance probability depends on time since last appearance (renewal process). → not supported out-of-sample (gain -0.0116 nats/draw, Holm p = 1.0000)
- **spectral** — Each number's indicator series contains a stable periodic component. → not supported out-of-sample (gain -0.0456 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.0097 nats/draw, Holm p = 1.0000)
- **logistic** — Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. → not supported out-of-sample (gain -0.0068 nats/draw, Holm p = 1.0000)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform']. Excluded: ['frequency', 'window', 'ewma', 'anti_frequency', 'markov', 'gap_hazard', 'spectral', 'analog_knn', 'logistic'].

| Expert | Final weight |
|---|---|
| uniform | 1.0000 |
