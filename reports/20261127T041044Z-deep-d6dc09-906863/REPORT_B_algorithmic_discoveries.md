# REPORT B — ALGORITHMIC DISCOVERIES

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T041044Z-deep-d6dc09-906863`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** official · **Cutoff:** 2026-11-24 · **Mode:** deep · **Seed:** 658  
**Generated:** 2026-11-27T04:10:44+00:00 · **Data fingerprint:** `90686332a898a9ee` · **Config fingerprint:** `d6dc094ebe76`

## Methods investigated

| Model | Family | Hypothesis tested | Parameters |
|---|---|---|---|
| uniform | uniform | Fair draw: every number has inclusion probability k/N; every combination 1/C(N,k). | {"shrink": 0.0} |
| anti_frequency | anti_frequency | Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). | {"window": 200, "strength": 0.25, "shrink": 0.0} |
| window | window | Locally stationary bias over the last `window` draws. | {"window": 100, "alpha": "auto", "shrink": 0.0} |
| frequency | frequency | Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). | {"alpha": "auto", "shrink": 0.0} |
| markov | markov | Number-to-number transition dependence at a fixed lag. | {"lag": 7, "alpha": 1000, "shrink": 0.0} |
| ewma | ewma | Slowly drifting per-number bias with exponential memory (half-life in draws). | {"half_life": 100, "alpha": "auto", "shrink": 0.0} |
| gap_hazard | gap_hazard | Reappearance probability depends on time since last appearance (renewal process). | {"max_gap": 20, "beta": 1500, "shrink": 0.0} |
| analog_knn | analog_knn | Low-dimensional deterministic dynamics: similar recent histories precede similar draws. | {"embed": 1, "neighbors": 25, "alpha": 200, "lag_decay": 0.7, "shrink": 0.0} |
| spectral | spectral | Each number's indicator series contains a stable periodic component. | {"amplitude_shrink": 0.25, "n_grid": 400, "shrink": 0.0} |
| logistic | logistic | Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. | {"l2": 1000, "min_history": 30, "shrink": 0.0} |
| gbm | gbm | Inclusion depends on nonlinear interactions among causal features. | {"max_iter": 150, "learning_rate": 0.02, "max_leaf_nodes": 7, "min_samples_leaf": 200, "l2": 1.0, "shrink": 0.0} |
| mlp | mlp | A smooth nonlinear function of causal features predicts inclusion. | {"hidden": [32, 16], "l2": 0.1, "lr": 0.001, "max_iter": 40, "shrink": 0.0} |

Analytical (non-predictive) investigations — distributional, temporal, number-theoretic, positional, information-theoretic, periodicity, drift, nonlinear-dynamics and chaos diagnostics — are reported in Report A.

## Model comparison (holdout segment, never used for tuning or selection)

| Model | LogLik gain/draw (nats) | 95% block-bootstrap CI | DM p | DM p (Holm) | Top-6 hits | Expected | Set log-lik gain | ECE | Seconds |
|---|---|---|---|---|---|---|---|---|---|
| uniform | -5.299e-15 | [-0.0000, -0.0000] | 1.0000 | — | 0.6378 | 0.6207 | -3.553e-15 | 0.0000 | 0.0242 |
| frequency | -5.299e-15 | [-0.0000, -0.0000] | 1.0000 | 1.0000 | 0.6378 | 0.6207 | -3.553e-15 | 0.0000 | 0.1730 |
| ewma | -1.048e-04 | [-0.0051, 0.0058] | 0.5144 | 1.0000 | 0.6268 | 0.6207 | -1.027e-04 | 0.0013 | 0.2302 |
| window | -1.856e-04 | [-0.0080, 0.0084] | 0.5182 | 1.0000 | 0.6366 | 0.6207 | -1.874e-04 | 0.0014 | 0.0737 |
| markov | -0.0022 | [-0.0049, 0.0005] | 0.9431 | 1.0000 | 0.6049 | 0.6207 | -0.0021 | 0.0034 | 0.1697 |
| logistic | -0.0046 | [-0.0119, 0.0028] | 0.8879 | 1.0000 | 0.6134 | 0.6207 | -0.0045 | 0.0052 | 5.3355 |
| gap_hazard | -0.0060 | [-0.0112, -0.0005] | 0.9857 | 1.0000 | 0.6159 | 0.6207 | -0.0059 | 0.0050 | 0.1849 |
| gbm | -0.0075 | [-0.0163, 0.0011] | 0.9551 | 1.0000 | 0.6329 | 0.6207 | -0.0074 | 0.0046 | 20.3674 |
| anti_frequency | -0.0099 | [-0.0219, 0.0014] | 0.9497 | 1.0000 | 0.5988 | 0.6207 | -0.0097 | 0.0050 | 0.0622 |
| analog_knn | -0.0215 | [-0.0339, -0.0092] | 0.9998 | 1.0000 | 0.6073 | 0.6207 | -0.0211 | 0.0061 | 0.2189 |
| spectral | -0.0502 | [-0.0702, -0.0308] | 1.0000 | 1.0000 | 0.6061 | 0.6207 | -0.0494 | 0.0108 | 1.6833 |
| mlp | -0.1197 | [-0.1569, -0.0807] | 1.0000 | 1.0000 | 0.6427 | 0.6207 | -0.1177 | 0.0148 | 80.8376 |

*Log-likelihood gain* is the per-draw improvement of the proper log score over the uniform baseline; positive = better than a fair-draw model. *Set log-lik gain* is log P(actual 6-set) under the model's coherent joint distribution minus log(1/40,475,358).

## Hyperparameter search (tuning segment only)

| Model | Trials | Selected parameters |
|---|---|---|
| uniform | 0 | {} |
| frequency | 6 | {"alpha": "auto"} |
| window | 15 | {"window": 100, "alpha": "auto"} |
| ewma | 14 | {"half_life": 100, "alpha": "auto"} |
| anti_frequency | 13 | {"window": 200, "strength": 0.25} |
| markov | 17 | {"lag": 7, "alpha": 1000} |
| gap_hazard | 10 | {"max_gap": 20, "beta": 1500} |
| spectral | 4 | {"amplitude_shrink": 0.25, "n_grid": 400} |
| analog_knn | 21 | {"embed": 1, "neighbors": 25, "alpha": 200, "lag_decay": 0.7} |
| logistic | 5 | {"l2": 1000, "min_history": 30} |
| gbm | 7 | {"max_iter": 150, "learning_rate": 0.02, "max_leaf_nodes": 7, "min_samples_leaf": 200, "l2": 1.0} |
| mlp | 4 | {"hidden": [32, 16], "l2": 0.1, "lr": 0.001, "max_iter": 40} |

## Detected relationships

No model produced a validated predictive relationship.

## Failed hypotheses

- **anti_frequency** — Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw). → not supported out-of-sample (gain -0.0099 nats/draw, Holm p = 1.0000)
- **window** — Locally stationary bias over the last `window` draws. → not supported out-of-sample (gain -0.0002 nats/draw, Holm p = 1.0000)
- **frequency** — Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior). → not supported out-of-sample (gain -0.0000 nats/draw, Holm p = 1.0000)
- **markov** — Number-to-number transition dependence at a fixed lag. → not supported out-of-sample (gain -0.0022 nats/draw, Holm p = 1.0000)
- **ewma** — Slowly drifting per-number bias with exponential memory (half-life in draws). → not supported out-of-sample (gain -0.0001 nats/draw, Holm p = 1.0000)
- **gap_hazard** — Reappearance probability depends on time since last appearance (renewal process). → not supported out-of-sample (gain -0.0060 nats/draw, Holm p = 1.0000)
- **analog_knn** — Low-dimensional deterministic dynamics: similar recent histories precede similar draws. → not supported out-of-sample (gain -0.0215 nats/draw, Holm p = 1.0000)
- **spectral** — Each number's indicator series contains a stable periodic component. → not supported out-of-sample (gain -0.0502 nats/draw, Holm p = 1.0000)
- **logistic** — Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features. → not supported out-of-sample (gain -0.0046 nats/draw, Holm p = 1.0000)
- **gbm** — Inclusion depends on nonlinear interactions among causal features. → not supported out-of-sample (gain -0.0075 nats/draw, Holm p = 1.0000)
- **mlp** — A smooth nonlinear function of causal features predicts inclusion. → not supported out-of-sample (gain -0.1197 nats/draw, Holm p = 1.0000)

## Ensemble

Method: fixed-share Bayesian model averaging (η=1.0, share=0.01, uniform prior=0.5). Eligible experts (positive tuning-segment gain): ['uniform']. Excluded: ['anti_frequency', 'window', 'frequency', 'markov', 'ewma', 'gap_hazard', 'analog_knn', 'spectral', 'logistic', 'gbm', 'mlp'].

| Expert | Final weight |
|---|---|
| uniform | 1.0000 |
