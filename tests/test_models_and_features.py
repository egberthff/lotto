"""Leakage, causality and coherence tests for features and every model."""
import numpy as np
import pytest

from omniscience.features.engineering import FeatureCache
from omniscience.models import MODEL_CLASSES, DataView, build_model
from omniscience.simulation.generators import uniform_indicator

N, K = 58, 6


@pytest.fixture
def X(rng):
    return uniform_indicator(400, N, K, rng)


def test_features_are_causal(X, rng):
    F = FeatureCache.build(X, K).F
    t = 250
    X2 = X.copy()
    X2[t:] = uniform_indicator(len(X) - t, N, K, rng)    # rewrite the future
    F2 = FeatureCache.build(X2, K).F
    assert np.array_equal(F[: t + 1], F2[: t + 1])         # F[s] depends only on X[:s]
    assert not np.array_equal(F[t + 1:], F2[t + 1:])


def test_dataview_hides_future_and_is_read_only(X):
    feats = FeatureCache.build(X, K)
    v = DataView(X, feats, end=100)
    assert v.X.shape == (100, N)
    with pytest.raises(ValueError):
        v.X[0, 0] = 1


@pytest.mark.parametrize("name", sorted(MODEL_CLASSES))
def test_model_coherent_and_leak_free(name, X, rng):
    params = {"max_iter": 10} if name in ("gbm", "mlp") else {}
    spec = {"class": name, "params": params}
    t = 300
    feats = FeatureCache.build(X, K)
    m = build_model(name, spec, K, N, seed=1)
    v = DataView(X, feats, end=t)
    m.fit(v)
    p = m.predict(v)
    assert p.shape == (N,)
    assert abs(p.sum() - K) < 1e-6
    assert (p > 0).all() and (p < 1).all()
    # changing draws at or after t must not change the prediction for draw t
    X2 = X.copy()
    X2[t:] = uniform_indicator(len(X) - t, N, K, rng)
    feats2 = FeatureCache.build(X2, K)
    m2 = build_model(name, spec, K, N, seed=1)
    v2 = DataView(X2, feats2, end=t)
    m2.fit(v2)
    assert np.allclose(p, m2.predict(v2), atol=1e-10)


def test_uniform_model_is_exact(X):
    feats = FeatureCache.build(X, K)
    p = build_model("uniform", {}, K, N).predict(DataView(X, feats, end=50))
    assert np.allclose(p, K / N)


def test_eb_frequency_shrinks_fully_on_fair_data(rng):
    from omniscience.models.statistical import eb_shrink
    f = rng.binomial(2000, 6 / 58, size=58) / 2000
    shrunk, B = eb_shrink(f, 2000, 6 / 58)
    assert B > 0.5          # most of the observed spread is attributed to chance
    f_b = f.copy()
    f_b[:5] += 0.05         # a real bias is retained
    _, B2 = eb_shrink(f_b, 2000, 6 / 58)
    assert B2 < B
