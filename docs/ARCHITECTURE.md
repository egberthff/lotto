# OMNISCIENCE — Architecture

## Data flow

```
PCSO website ──► ingestion/pcso.py ──┐            files (CSV/Excel/JSON/SQLite) ──► ingestion/loaders.py ──┐
 (WebForms search, raw page          │            configurable JSON/CSV API ─────► ingestion/live.py ──────┤
  snapshots, structure checks)       ▼                                                                     ▼
                              ingestion/store.py  (SQLite: draws, audit_log, discrepancies, raw_snapshots)
                                     │
                                     ▼
                     preprocessing/validation.py  ──► DrawHistory (data_model.py)  T×6 draws, dates, sources
                                     │
         ┌───────────────────────────┼─────────────────────────────────────────────┐
         ▼                           ▼                                             ▼
 mathematics/randomness.py   features/engineering.py (causal tensor F[s] from X[:s])   simulation/generators.py
 mathematics/nonlinear.py            │                                             (null models, power, tests)
 (Report A)                          ▼
                     models/  (12 hypotheses, common interface, leak-proof DataView)
                                     │
                     validation/backtest.py  walk-forward [warmup | tuning | holdout]
                     optimization/search.py  tuning segment only, adaptive stop, one-SE rule
                                     │
                     validation/metrics.py + significance.py  (log score, Brier, set log-lik, hits,
                                     │                         calibration, DM-HAC, block bootstrap, Holm, BH)
                     ensemble/adaptive.py  fixed-share Bayesian model averaging, uniform-anchored
                                     │
                     probability/engine.py  conditional-Bernoulli joint law over 6-subsets
                                     │      (coherent marginals, exact set probabilities, top-k enumeration)
                     optimization/promotion.py  champion/challenger registry
                                     │
                     reporting/reports.py  Reports A–E, prediction JSON/CSV
```

`pipeline.py` orchestrates the stages; `experiment.py` provides experiment ids, config snapshots,
logs, stage checkpoints and resource monitoring; `main.py` is the CLI.

## Key design decisions

### 1. Exact combinatorial structure
Ultra Lotto draws a uniformly random 6-subset of 58 numbers. All beliefs are expressed as a
**conditional Bernoulli (CB) distribution** P(S) ∝ ∏_{i∈S} w_i over 6-subsets, with weights
fitted so that inclusion probabilities equal the model's marginals (sum exactly 6). CB is the
maximum-entropy law over fixed-size subsets with given marginals, so it never invents pair
dependence. With uniform marginals it reproduces 1/40,475,358 exactly (unit-tested). Set
probabilities use elementary symmetric polynomials (O(N·k)), exact top-k combinations use
best-first enumeration, and sampling is exact and sequential.

### 2. No leakage by construction
* `FeatureCache.F[s]` is computed only from draws before s (test: rewriting the future leaves
  F[:t+1] unchanged).
* Models see data only through `DataView(X, end=t)`, whose array is a read-only slice.
* Standardisation statistics come from training rows inside `fit`.
* Hyperparameters are chosen on the tuning segment; ensemble eligibility uses the tuning segment;
  ensemble weights at draw t use scores of draws < t; all significance tests use the holdout.

### 3. Models are hypotheses
| Model | Hypothesis |
|---|---|
| uniform | fair draw (baseline) |
| frequency | stationary per-number bias (empirical-Bayes / James–Stein shrinkage) |
| window, ewma | locally stationary / drifting bias |
| anti_frequency | "due numbers" (gambler's-fallacy test) |
| markov (lag 1…7) | number-to-number transition / delayed dependence |
| gap_hazard | renewal process: reappearance depends on gap |
| spectral | hidden periodicity (dense-grid sinusoid, extrapolated) |
| analog_knn | low-dimensional deterministic dynamics (method of analogues) |
| logistic | linear effects of causal features (frequency, gaps, recency, number properties) |
| gbm | nonlinear feature interactions |
| mlp | smooth nonlinear function (neural network) |

### 4. Randomness battery (Report A)
22+ statistics with **Monte Carlo nulls built from simulated fair draws of identical size**
(exact under the without-replacement structure), with gamma/normal tail extrapolation beyond
the simulated range (labelled). Dependence tests (pairs, transitions, positions) are *conditional*
on observed marginal frequencies so that a frequency bias is not double-counted as structure.
Nonlinear statistics (permutation entropy, sample entropy, DFA, Higuchi fractal dimension, RQA
determinism, Rosenstein Lyapunov exponent, BDS, symbolic dynamics) are judged only against
shuffle surrogates. All p-values are Benjamini–Hochberg corrected.

### 5. Ensemble
Fixed-share Bayesian model averaging on the proper log score. The uniform model always
participates with a 50% prior, and fixed share pulls weights back toward that prior each draw.
Complexity has no influence on weight. Only experts with positive tuning-segment gain are eligible.

### 6. Reliability gates
A model counts as having validated predictive value only if its holdout gain over uniform is
significant under a HAC Diebold–Mariano test after Holm correction **and** its block-bootstrap 95%
interval excludes zero. Deep/extended modes add:
* **fair-lottery simulation** — the identical pipeline on simulated fair datasets (accounts for
  picking the best of many models);
* **time-shuffle permutation** — tests whether temporal structure (not just frequency) matters;
* **power analysis** — what bias size this sample could detect;
* **seed stability** — variance of stochastic models across seeds.

### 7. Controlled promotion
`models/registry.json` records each official run as a challenger; it becomes champion only if it
significantly beats both the champion (on common holdout draws) and uniform. History is kept.
The system never edits its own code or configuration.

## Extending

* **New model:** subclass `models.base.Model`, implement `_scores(view)` (and `fit` if needed),
  register it in `models/__init__.py`, add a block in `model_config.yaml`. The parametrised
  leak/coherence test automatically covers it.
* **New statistic:** add a method to `mathematics.randomness.Battery` and register it in `_register`;
  it receives the same Monte Carlo null automatically.
* **New game:** change `game:` in settings (range, numbers per draw, ordered, replacement) and the
  official source `game_pattern`.

## Not implemented (and why)

* **Topological data analysis / persistent homology** — needs an external library (ripser/gudhi) and
  has no established predictive formulation for set-valued draws; recurrence analysis covers
  state-space geometry.
* **Transformer sequence models** — with ~1,500 draws (≈9,000 numbers) a transformer is far
  outside a defensible data/parameter ratio; GBM and MLP already test nonlinear learnability and
  failed validation. The `Model` interface accepts one if a larger dataset justifies it.
* **Reinforcement learning** — there is no sequential decision whose actions influence the draw.
