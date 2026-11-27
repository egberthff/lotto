# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040433Z-deep-a5cc2b-facd39`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2025-11-11 · **Mode:** deep · **Seed:** 658  
**Generated:** 2026-11-27T04:04:33+00:00 · **Data fingerprint:** `facd397316416100` · **Config fingerprint:** `a5cc2bbdd757`

## Methods investigated

| Model | Family | Hypothesis tested | Parameters |
|---|---|---|---|
| uniform | uniform | Fair draw: every number has inclusion probability k/N; every combination 1/C(N,k). | {"shrink": 0.0} |
| anti_frequency | anti_frequency | Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). | {"window": 200, "strength": 0.25, "shrink": 0.0} |
| window | window | Locally stationary bias over the last `window` draws. | {"window": 200, "alpha": "auto", "shrink": 0.0} |
| markov | markov | Number-to-number transition dependence at a fixed lag. | {"lag": 2, "alpha": 1000, "shrink": 0.0} |
| frequency | frequency | Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). | {"alpha": "auto", "shrink": 0.0} |
| ewma | ewma | Slowly drifting per-number bias with exponential memory (half-life in draws). | {"half_life": 100, "alpha": "auto", "shrink": 0.0} |
| gap_hazard | gap_hazard | Reappearance probability depends on time since last appearance (renewal process). | {"max_gap": 20, "beta": 1500, "shrink": 0.0} |
| analog_knn | analog_knn | Low-dimensional deterministic dynamics: similar recent histories precede similar draws. | {"embed": 3, "neighbors": 25, "alpha": 200, "lag_decay": 0.7, "shrink": 0.0} |
| spectral | spectral | Each number's indicator series contains a stable periodic component. | {"amplitude_shrink": 0.25, "n_grid": 400, "shrink": 0.0} |
| logistic | logistic | Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. | {"l2": 1000, "min_history": 30, "shrink": 0.0} |
| gbm | gbm | Inclusion depends on nonlinear interactions among causal features. | {"max_iter": 150, "learning_rate": 0.02, "max_leaf_nodes": 7, "min_samples_leaf": 200, "l2": 1.0, "shrink": 0.0} |
| mlp | mlp | A smooth nonlinear function of causal features predicts inclusion. | {"hidden": [32, 16], "l2": 0.1, "lr": 0.001, "max_iter": 40, "shrink": 0.0} |

Analytical (non-predictive) investigations — distributional, temporal, number-theoretic, positional, information-theoretic, periodicity, drift, nonlinear-dynamics and chaos diagnostics — are reported in Report A.

## Model comparison (holdout segment, never used for tuning or selection)

| Model | LogLik gain/draw (nats) | 95% block-bootstrap CI | DM p | DM p (Holm) | Top-6 hits | Expected | Set log-lik gain | ECE | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| uniform | -5.365e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.6200 | 0.6207 | -3.553e-15 | 2.776e-17 | 0.0300 |
| frequency | -9.845e-05 | [-0.0002, -0.0000] | 0.9898 | 1.0000 | 0.6256 | 0.6207 | -9.676e-05 | 0.0010 | 0.2277 |
| logistic | -9.762e-04 | [-0.0076, 0.0049] | 0.6184 | 1.0000 | 0.6411 | 0.6207 | -9.595e-04 | 0.0032 | 5.1524 |
| window | -0.0017 | [-0.0059, 0.0007] | 0.8215 | 1.0000 | 0.6400 | 0.6207 | -0.0017 | 0.0022 | 0.1074 |
| markov | -0.0018 | [-0.0042, 0.0005] | 0.9307 | 1.0000 | 0.6000 | 0.6207 | -0.0018 | 0.0029 | 0.1816 |
| ewma | -0.0027 | [-0.0055, -0.0013] | 0.9871 | 1.0000 | 0.6189 | 0.6207 | -0.0026 | 0.0025 | 0.2616 |
| gap_hazard | -0.0041 | [-0.0112, 0.0029] | 0.8682 | 1.0000 | 0.6511 | 0.6207 | -0.0040 | 0.0040 | 0.3091 |
| anti_frequency | -0.0072 | [-0.0149, 0.0033] | 0.9328 | 1.0000 | 0.6144 | 0.6207 | -0.0071 | 0.0040 | 0.0856 |
| gbm | -0.0182 | [-0.0280, -0.0090] | 0.9999 | 1.0000 | 0.5878 | 0.6207 | -0.0179 | 0.0058 | 15.3519 |
| analog_knn | -0.0210 | [-0.0302, -0.0112] | 1.0000 | 1.0000 | 0.5767 | 0.6207 | -0.0207 | 0.0070 | 0.3743 |
| spectral | -0.0538 | [-0.0752, -0.0345] | 1.0000 | 1.0000 | 0.6200 | 0.6207 | -0.0529 | 0.0104 | 1.7746 |
| mlp | -0.1296 | [-0.1672, -0.0971] | 1.0000 | 1.0000 | 0.6233 | 0.6207 | -0.1272 | 0.0162 | 79.1168 |

*Log-likelihood gain* is the per-draw improvement of the proper log score over the uniform baseline; positive = better than a fair-draw model. *Set log-lik gain* is log P(actual 6-set) under the model's coherent joint distribution minus log(1/40,475,358).

## Hyperparameter search (tuning segment only)

| Model | Trials | Selected parameters |
|---|---|---|
| uniform | 0 | {} |
| frequency | 6 | {"alpha": "auto"} |
| window | 16 | {"window": 200, "alpha": "auto"} |
| ewma | 14 | {"half_life": 100, "alpha": "auto"} |
| anti_frequency | 13 | {"window": 200, "strength": 0.25} |
| markov | 19 | {"lag": 2, "alpha": 1000} |
| gap_hazard | 10 | {"max_gap": 20, "beta": 1500} |
| spectral | 4 | {"amplitude_shrink": 0.25, "n_grid": 400} |
| analog_knn | 14 | {"embed": 3, "neighbors": 25, "alpha": 200, "lag_decay": 0.7} |
| logistic | 5 | {"l2": 1000, "min_history": 30} |
| gbm | 7 | {"max_iter": 150, "learning_rate": 0.02, "max_leaf_nodes": 7, "min_samples_leaf": 200, "l2": 1.0} |
| mlp | 4 | {"hidden": [32, 16], "l2": 0.1, "lr": 0.001, "max_iter": 40} |

## Detected relationships

No model produced a validated predictive relationship.

## Failed hypotheses

- **anti_frequency** — Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). → not supported out-of-sample (gain -0.0072 nats/draw, Holm p = 1.0000)
- **window** — Locally stationary bias over the last `window` draws. → not supported out-of-sample (gain -0.0017 nats/draw, Holm p = 1.0000)
- **markov** — Number-to-number transition dependence at a fixed lag. → not supported out-of-sample (gain -0.0018 nats/draw, Holm p = 1.0000)
- **frequency** — Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). → not supported out-of-sample (gain -0.0001 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain -0.0027 nats/draw, Holm p = 1.0000)
- **gap_hazard** — Reappearance probability depends on time since last appearance (renewal process). → not supported out-of-sample (gain -0.0041 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.0210 nats/draw, Holm p = 1.0000)
- **spectral** — Each number's indicator series contains a stable periodic component. → not supported out-of-sample (gain -0.0538 nats/draw, Holm p = 1.0000)
- **logistic** — Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. → not supported out-of-sample (gain -0.0010 nats/draw, Holm p = 1.0000)
- **gbm** — Inclusion depends on nonlinear interactions among causal features. → not supported out-of-sample (gain -0.0182 nats/draw, Holm p = 1.0000)
- **mlp** — A smooth nonlinear function of causal features predicts inclusion. → not supported out-of-sample (gain -0.1296 nats/draw, Holm p = 1.0000)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform', 'markov', 'gap_hazard']. Excluded: ['anti_frequency', 'window', 'frequency', 'ewma', 'analog_knn', 'spectral', 'logistic', 'gbm', 'mlp'].

| Expert | Final weight |
|---|---|
| uniform | 0.5385 |
| markov | 0.2376 |
| gap_hazard | 0.2238 |
