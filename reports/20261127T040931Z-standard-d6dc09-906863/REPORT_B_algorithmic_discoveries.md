# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040931Z-standard-d6dc09-906863`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** official · **Cutoff:** 2026-11-24 · **Mode:** standard · **Seed:** 658  
**Generated:** 2026-11-27T04:09:31+00:00 · **Data fingerprint:** `90686332a898a9ee` · **Config fingerprint:** `d6dc094ebe76`

## Methods investigated

| Model | Family | Hypothesis tested | Parameters |
|---|---|---|---|
| uniform | uniform | Fair draw: every number has inclusion probability k/N; every combination 1/C(N,k). | {"shrink": 0.0} |
| frequency | frequency | Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). | {"alpha": "auto", "shrink": 0.0} |
| window | window | Locally stationary bias over the last `window` draws. | {"window": 100, "alpha": "auto", "shrink": 0.0} |
| ewma | ewma | Slowly drifting per-number bias with exponential memory (half-life in draws). | {"half_life": 100, "alpha": "auto", "shrink": 0.0} |
| anti_frequency | anti_frequency | Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). | {"window": 200, "strength": 0.25, "shrink": 0.0} |
| markov | markov | Number-to-number transition dependence at a fixed lag. | {"lag": 7, "alpha": 1000, "shrink": 0.0} |
| gap_hazard | gap_hazard | Reappearance probability depends on time since last appearance (renewal process). | {"max_gap": 20, "beta": 1500, "shrink": 0.0} |
| spectral | spectral | Each number's indicator series contains a stable periodic component. | {"amplitude_shrink": 0.25, "n_grid": 400, "shrink": 0.0} |
| analog_knn | analog_knn | Low-dimensional deterministic dynamics: similar recent histories precede similar draws. | {"embed": 5, "neighbors": 25, "alpha": 200, "lag_decay": 0.7, "shrink": 0.0} |
| logistic | logistic | Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. | {"l2": 1000, "min_history": 30, "shrink": 0.0} |

Analytical (non-predictive) investigations — distributional, temporal, number-theoretic, positional, information-theoretic, periodicity, drift, nonlinear-dynamics and chaos diagnostics — are reported in Report A.

## Model comparison (holdout segment, never used for tuning or selection)

| Model | LogLik gain/draw (nats) | 95% block-bootstrap CI | DM p | DM p (Holm) | Top-6 hits | Expected | Set log-lik gain | ECE | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| uniform | -5.299e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.6378 | 0.6207 | -3.553e-15 | 0.0000 | 0.0000 |
| frequency | -5.299e-15 | [-0.0000, -0.0000] | 1.0000 | 1.0000 | 0.6378 | 0.6207 | -3.553e-15 | 0.0000 | 0.0000 |
| ewma | -1.048e-04 | [-0.0055, 0.0059] | 0.5144 | 1.0000 | 0.6268 | 0.6207 | -1.027e-04 | 0.0013 | 0.0000 |
| window | -1.856e-04 | [-0.0080, 0.0084] | 0.5182 | 1.0000 | 0.6366 | 0.6207 | -1.874e-04 | 0.0014 | 0.0000 |
| markov | -0.0022 | [-0.0050, 0.0005] | 0.9483 | 1.0000 | 0.6000 | 0.6207 | -0.0022 | 0.0032 | 0.0000 |
| logistic | -0.0046 | [-0.0119, 0.0028] | 0.8879 | 1.0000 | 0.6134 | 0.6207 | -0.0045 | 0.0052 | 0.0000 |
| gap_hazard | -0.0058 | [-0.0110, -0.0003] | 0.9833 | 1.0000 | 0.6134 | 0.6207 | -0.0057 | 0.0050 | 0.0000 |
| anti_frequency | -0.0099 | [-0.0220, 0.0016] | 0.9497 | 1.0000 | 0.5988 | 0.6207 | -0.0097 | 0.0050 | 0.0000 |
| analog_knn | -0.0209 | [-0.0330, -0.0089] | 0.9997 | 1.0000 | 0.6159 | 0.6207 | -0.0205 | 0.0076 | 0.0000 |
| spectral | -0.0502 | [-0.0709, -0.0306] | 1.0000 | 1.0000 | 0.6061 | 0.6207 | -0.0494 | 0.0108 | 0.0000 |

*Log-likelihood gain* is the per-draw improvement of the proper log score over the uniform baseline; positive = better than a fair-draw model. *Set log-lik gain* is log P(actual 6-set) under the model's coherent joint distribution minus log(1/40,475,358).

## Hyperparameter search (tuning segment only)

| Model | Trials | Selected parameters |
|---|---|---|
| uniform | 0 | {} |
| frequency | 6 | {"alpha": "auto"} |
| window | 7 | {"window": 100, "alpha": "auto"} |
| ewma | 7 | {"half_life": 100, "alpha": "auto"} |
| anti_frequency | 12 | {"window": 200, "strength": 0.25} |
| markov | 8 | {"lag": 7, "alpha": 1000} |
| gap_hazard | 10 | {"max_gap": 20, "beta": 1500} |
| spectral | 4 | {"amplitude_shrink": 0.25, "n_grid": 400} |
| analog_knn | 9 | {"embed": 5, "neighbors": 25, "alpha": 200, "lag_decay": 0.7} |
| logistic | 5 | {"l2": 1000, "min_history": 30} |

## Detected relationships

No model produced a validated predictive relationship.

## Failed hypotheses

- **frequency** — Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). → not supported out-of-sample (gain -0.0000 nats/draw, Holm p = 1.0000)
- **window** — Locally stationary bias over the last `window` draws. → not supported out-of-sample (gain -0.0002 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain -0.0001 nats/draw, Holm p = 1.0000)
- **anti_frequency** — Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). → not supported out-of-sample (gain -0.0099 nats/draw, Holm p = 1.0000)
- **markov** — Number-to-number transition dependence at a fixed lag. → not supported out-of-sample (gain -0.0022 nats/draw, Holm p = 1.0000)
- **gap_hazard** — Reappearance probability depends on time since last appearance (renewal process). → not supported out-of-sample (gain -0.0058 nats/draw, Holm p = 1.0000)
- **spectral** — Each number's indicator series contains a stable periodic component. → not supported out-of-sample (gain -0.0502 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.0209 nats/draw, Holm p = 1.0000)
- **logistic** — Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. → not supported out-of-sample (gain -0.0046 nats/draw, Holm p = 1.0000)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform']. Excluded: ['frequency', 'window', 'ewma', 'anti_frequency', 'markov', 'gap_hazard', 'spectral', 'analog_knn', 'logistic'].

| Expert | Final weight |
|---|---|
| uniform | 1.0000 |
