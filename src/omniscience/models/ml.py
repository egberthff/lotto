"""Machine-learning models on causal per-number features.

Training rows are (feature vector of number i before draw s, did i appear in draw s)
for historical draws s inside the training window. Standardisation statistics
come from training rows only. Outputs are mapped to coherent marginals.
"""
from __future__ import annotations

import warnings

import numpy as np
from scipy.optimize import minimize

from .base import DataView, Model


def _standardise(Xtr: np.ndarray):
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd[sd < 1e-8] = 1.0
    return mu, sd


class _FeatureModel(Model):
    heavy = False

    def _select(self, F: np.ndarray, names: list[str]) -> np.ndarray:
        use = self.params.get("features")
        if not use:
            return F
        idx = [names.index(n) for n in use if n in names]
        return F[..., idx]

    def _train_data(self, view: DataView):
        Xtr, ytr, _ = view.training_rows(min_history=int(self.params.get("min_history", 30)),
                                         max_times=self.params.get("max_train_draws"))
        Xtr = self._select(Xtr, view.feats.names)
        return Xtr.astype(np.float64), ytr.astype(np.float64)


class LogisticModel(_FeatureModel):
    """L2-regularised logistic regression (interpretable linear-in-features model)."""

    name = family = "logistic"
    assumptions = "Log-odds of inclusion are linear in causal frequency/gap/recency/number-property features."

    def fit(self, view: DataView) -> None:
        Xtr, y = self._train_data(view)
        lam = float(self.params.get("l2", 10.0))
        self.ok = len(y) > 100 and 0 < y.sum() < len(y)
        if self.ok:
            self.mu, self.sd = _standardise(Xtr)
            Z = (Xtr - self.mu) / self.sd
            n, d = Z.shape
            b0 = np.log(self.base / (1 - self.base))

            def f(theta):
                w, b = theta[:-1], theta[-1]
                eta = Z @ w + b
                ll = np.logaddexp(0, eta) - y * eta
                p = 1 / (1 + np.exp(-eta))
                g_eta = (p - y) / n
                grad = np.concatenate([Z.T @ g_eta + 2 * lam * w / n, [g_eta.sum()]])
                return ll.mean() + lam * (w @ w) / n, grad

            res = minimize(f, np.concatenate([np.zeros(d), [b0]]), jac=True, method="L-BFGS-B",
                           options={"maxiter": 300})
            self.theta = res.x
        super().fit(view)

    def coefficients(self, names: list[str]) -> dict[str, float]:
        if not getattr(self, "ok", False):
            return {}
        use = self.params.get("features") or names
        return {n: float(c) for n, c in zip(use, self.theta[:-1])}

    def _scores(self, view: DataView) -> np.ndarray:
        if not getattr(self, "ok", False):
            return np.full(self.N, self.base)
        Z = (self._select(view.features_now(), view.feats.names) - self.mu) / self.sd
        eta = Z @ self.theta[:-1] + self.theta[-1]
        return 1 / (1 + np.exp(-eta))


class GradientBoostingModel(_FeatureModel):
    """Histogram gradient boosting: captures nonlinear feature interactions."""

    name = family = "gbm"
    heavy = True
    assumptions = "Inclusion depends on nonlinear interactions among causal features."

    def fit(self, view: DataView) -> None:
        from sklearn.ensemble import HistGradientBoostingClassifier
        Xtr, y = self._train_data(view)
        self.ok = len(y) > 500 and 0 < y.sum() < len(y)
        if self.ok:
            self.clf = HistGradientBoostingClassifier(
                max_iter=int(self.params.get("max_iter", 150)),
                learning_rate=float(self.params.get("learning_rate", 0.05)),
                max_leaf_nodes=int(self.params.get("max_leaf_nodes", 15)),
                min_samples_leaf=int(self.params.get("min_samples_leaf", 200)),
                l2_regularization=float(self.params.get("l2", 1.0)),
                early_stopping=False, random_state=self.seed)
            self.clf.fit(Xtr, y)
        super().fit(view)

    def _scores(self, view: DataView) -> np.ndarray:
        if not getattr(self, "ok", False):
            return np.full(self.N, self.base)
        F = self._select(view.features_now(), view.feats.names).astype(np.float64)
        return self.clf.predict_proba(F)[:, 1]


class MLPModel(_FeatureModel):
    """Small feed-forward neural network (regularised, fixed seed)."""

    name = family = "mlp"
    heavy = True
    assumptions = "A smooth nonlinear function of causal features predicts inclusion."

    def fit(self, view: DataView) -> None:
        from sklearn.neural_network import MLPClassifier
        Xtr, y = self._train_data(view)
        self.ok = len(y) > 500 and 0 < y.sum() < len(y)
        if self.ok:
            self.mu, self.sd = _standardise(Xtr)
            hidden = tuple(self.params.get("hidden", [32, 16]))
            self.clf = MLPClassifier(hidden_layer_sizes=hidden, alpha=float(self.params.get("l2", 1e-2)),
                                     learning_rate_init=float(self.params.get("lr", 1e-3)),
                                     max_iter=int(self.params.get("max_iter", 40)), batch_size=512,
                                     early_stopping=False, random_state=self.seed)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.clf.fit((Xtr - self.mu) / self.sd, y)
        super().fit(view)

    def _scores(self, view: DataView) -> np.ndarray:
        if not getattr(self, "ok", False):
            return np.full(self.N, self.base)
        F = self._select(view.features_now(), view.feats.names).astype(np.float64)
        return self.clf.predict_proba((F - self.mu) / self.sd)[:, 1]
