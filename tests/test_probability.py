import itertools
import math

import numpy as np
import pytest

from omniscience.probability.engine import (CBDistribution, cb_inclusion, coherent_marginals, fit_cb_weights,
                                            hypergeom_match_pmf, n_combinations, pairwise_inclusion,
                                            uniform_set_logprob)


def test_ultra_lotto_combination_count():
    assert n_combinations(58, 6) == 40_475_358
    assert math.isclose(math.exp(uniform_set_logprob(58, 6)), 1 / 40_475_358, rel_tol=1e-12)


def test_coherent_marginals_sum_and_bounds(rng):
    p = coherent_marginals(rng.random(58) ** 4 + 1e-3, 6)
    assert math.isclose(p.sum(), 6, rel_tol=1e-9)
    assert (p > 0).all() and (p < 1).all()
    # extreme scores force capping, sum must still be k
    s = np.ones(10)
    s[:3] = 1e6
    p = coherent_marginals(s, 4)
    assert math.isclose(p.sum(), 4, rel_tol=1e-6) and p.max() < 1


def test_cb_fit_reproduces_marginals(rng):
    p = coherent_marginals(0.5 + rng.random(58), 6)
    w = fit_cb_weights(p, 6)
    assert np.max(np.abs(cb_inclusion(w, 6) - p)) < 1e-8


def test_uniform_cb_gives_fair_probabilities():
    d = CBDistribution(np.full(58, 6 / 58), 6)
    assert math.isclose(d.set_prob([0, 1, 2, 3, 4, 5]), 1 / 40_475_358, rel_tol=1e-9)


def test_cb_is_a_distribution_small_case(rng):
    N, k = 9, 3
    p = coherent_marginals(rng.random(N) + 0.2, k)
    d = CBDistribution(p, k)
    subsets = list(itertools.combinations(range(N), k))
    probs = np.array([d.set_prob(s) for s in subsets])
    assert math.isclose(probs.sum(), 1.0, rel_tol=1e-9)
    incl = np.array([sum(pr for s, pr in zip(subsets, probs) if i in s) for i in range(N)])
    assert np.allclose(incl, p, atol=1e-8)
    # exact best-first enumeration agrees with brute force ordering
    top = d.top_combinations(10)
    brute = sorted(zip(subsets, probs), key=lambda x: -x[1])[:10]
    assert [round(math.exp(lp), 12) for _, lp in top] == [round(pr, 12) for _, pr in brute]


def test_sampler_matches_marginals(rng):
    p = coherent_marginals(0.5 + rng.random(20), 4)
    d = CBDistribution(p, 4)
    S = d.sample(20000, rng)
    assert all(len(set(r)) == 4 for r in S[:100])
    freq = np.bincount(S.ravel(), minlength=20) / 20000
    assert np.max(np.abs(freq - p)) < 0.02


def test_pairwise_inclusion_consistent(rng):
    p = coherent_marginals(0.5 + rng.random(12), 3)
    d = CBDistribution(p, 3)
    P2 = pairwise_inclusion(d)
    off = P2 - np.diag(np.diag(P2))
    assert np.allclose(off.sum(axis=1), (3 - 1) * p, atol=1e-8)   # sum_j P(i,j) = (k-1) p_i


def test_hypergeom_match_pmf():
    pmf = hypergeom_match_pmf(58, 6)
    assert math.isclose(pmf.sum(), 1.0, rel_tol=1e-12)
    assert math.isclose(pmf[6], 1 / 40_475_358, rel_tol=1e-9)
