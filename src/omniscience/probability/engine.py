"""Probability engine for fixed-size draws without replacement.

A draw of exactly k distinct numbers from N is a random k-subset. Treating the
k selections as independent events is incoherent (marginals must sum to k and
the joint must put zero mass on sets of other sizes). We therefore represent
any model's beliefs as a **conditional Bernoulli (CB) distribution**:

    P(S) = prod_{i in S} w_i / e_k(w),        |S| = k,

where e_k is the k-th elementary symmetric polynomial of the weights. Given a
vector of target marginal inclusion probabilities p (sum p = k, 0 < p_i < 1) the
weights are fitted so that the CB inclusion probabilities equal p. The CB law
is the *maximum-entropy* distribution over k-subsets with those marginals, so
it adds no pair/higher-order dependence that the evidence does not support.

Under a fair draw every combination has probability 1 / C(N, k)
(for Ultra Lotto 6/58: 1 / 40,475,358).
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

import numpy as np

EPS = 1e-9


def n_combinations(N: int, k: int) -> int:
    return math.comb(N, k)


def uniform_set_logprob(N: int, k: int) -> float:
    return -math.log(math.comb(N, k))


def hypergeom_match_pmf(N: int, k: int, ticket_size: int | None = None) -> np.ndarray:
    """P(ticket of size k matches exactly m drawn numbers), m = 0..k, under a fair draw."""
    t = ticket_size or k
    tot = math.comb(N, k)
    return np.array([math.comb(t, m) * math.comb(N - t, k - m) / tot for m in range(0, min(t, k) + 1)])


# ---------------------------------------------------------------------------
# Coherent marginals
# ---------------------------------------------------------------------------
def coherent_marginals(scores: np.ndarray, k: int, floor: float = 1e-6, cap: float = 1 - 1e-6) -> np.ndarray:
    """Map non-negative scores to inclusion probabilities with sum = k and each in (0, 1).

    Proportional scaling followed by iterative capping (mass above the cap is
    redistributed proportionally among uncapped numbers).
    """
    s = np.clip(np.asarray(scores, dtype=float), floor, None)
    N = len(s)
    if not (0 < k < N):
        raise ValueError("need 0 < k < N")
    p = s * (k / s.sum())
    for _ in range(N):
        over = p > cap
        if not over.any():
            break
        p[over] = cap
        free = ~over
        remaining = k - p[over].sum()
        p[free] = s[free] * (remaining / s[free].sum())
    return np.clip(p, floor, cap)


# ---------------------------------------------------------------------------
# Conditional Bernoulli machinery
# ---------------------------------------------------------------------------
def elementary_symmetric(w: np.ndarray, k: int) -> np.ndarray:
    """e_0..e_k of the weights (O(N k))."""
    E = np.zeros(k + 1)
    E[0] = 1.0
    for wi in w:
        E[1:] = E[1:] + wi * E[:-1]
    return E


def cb_inclusion(w: np.ndarray, k: int) -> np.ndarray:
    """Inclusion probabilities pi_i = w_i e_{k-1}(w_{-i}) / e_k(w)."""
    w = np.asarray(w, dtype=float)
    w = w / w.mean()  # scale invariance; keeps magnitudes near 1
    E = elementary_symmetric(w, k)
    Em = np.ones_like(w)  # e_0(w_{-i})
    for j in range(1, k):
        Em = E[j] - w * Em
    pi = w * Em / E[k]
    if not np.all(np.isfinite(pi)) or (pi < -1e-9).any():
        pi = _cb_inclusion_exact(w, k)
    return pi


def _cb_inclusion_exact(w: np.ndarray, k: int) -> np.ndarray:
    N = len(w)
    ek = elementary_symmetric(w, k)[k]
    out = np.empty(N)
    for i in range(N):
        out[i] = w[i] * elementary_symmetric(np.delete(w, i), k - 1)[k - 1] / ek
    return out


def fit_cb_weights(p: np.ndarray, k: int, iters: int = 200, tol: float = 1e-10) -> np.ndarray:
    """Find CB weights whose inclusion probabilities equal the target marginals p."""
    p = np.asarray(p, dtype=float)
    w = p / (1 - p)
    for _ in range(iters):
        pi = cb_inclusion(w, k)
        err = np.max(np.abs(pi - p))
        if err < tol:
            break
        w = w * (p / np.clip(pi, 1e-300, None))
        w = w / w.mean()
    return w / w.mean()


def cb_log_normaliser(w: np.ndarray, k: int) -> float:
    return float(np.log(elementary_symmetric(w, k)[k]))


def cb_set_logprob(w: np.ndarray, k: int, subset_idx: np.ndarray) -> float:
    return float(np.sum(np.log(w[subset_idx])) - cb_log_normaliser(w, k))


@dataclass
class CBDistribution:
    """A coherent joint distribution over k-subsets fitted to marginal probabilities."""

    p: np.ndarray
    k: int

    def __post_init__(self) -> None:
        self.p = np.asarray(self.p, dtype=float)
        self.N = len(self.p)
        self.w = fit_cb_weights(self.p, self.k)
        self.log_norm = cb_log_normaliser(self.w, self.k)
        self.logw = np.log(self.w)
        self._suffix: np.ndarray | None = None

    def set_logprob(self, subset_idx) -> float:
        return float(self.logw[np.asarray(subset_idx)].sum() - self.log_norm)

    def set_prob(self, subset_idx) -> float:
        return math.exp(self.set_logprob(subset_idx))

    def lift_vs_uniform(self, subset_idx) -> float:
        """P_model(S) / P_uniform(S)."""
        return math.exp(self.set_logprob(subset_idx) - uniform_set_logprob(self.N, self.k))

    def _suffix_table(self) -> np.ndarray:
        if self._suffix is None:
            N, k, w = self.N, self.k, self.w
            T = np.zeros((N + 1, k + 1))
            T[N, 0] = 1.0
            for i in range(N - 1, -1, -1):
                T[i, 0] = 1.0
                T[i, 1:] = T[i + 1, 1:] + w[i] * T[i + 1, :-1]
            self._suffix = T
        return self._suffix

    def sample(self, n: int, rng: np.random.Generator) -> np.ndarray:
        """Exact sequential sampling of n subsets (returns (n, k) index arrays)."""
        T = self._suffix_table()
        N, k, w = self.N, self.k, self.w
        out = np.empty((n, k), dtype=np.int64)
        U = rng.random((n, N))
        for s in range(n):
            r, pos = k, 0
            for i in range(N):
                if r == 0:
                    break
                prob = w[i] * T[i + 1, r - 1] / T[i, r]
                if U[s, i] < prob:
                    out[s, pos] = i
                    pos += 1
                    r -= 1
        return out

    def top_combinations(self, n: int) -> list[tuple[tuple[int, ...], float]]:
        """The n most probable k-subsets (exact best-first enumeration).

        Returns list of (sorted index tuple, log-probability)."""
        order = np.argsort(-self.logw, kind="stable")
        lw = self.logw[order]
        N, k = self.N, self.k
        start = tuple(range(k))
        heap = [(-float(lw[list(start)].sum()), start)]
        seen = {start}
        out = []
        while heap and len(out) < n:
            neg, state = heapq.heappop(heap)
            out.append((tuple(sorted(int(order[j]) for j in state)), -neg - self.log_norm))
            for pos in range(k):
                nxt_limit = state[pos + 1] if pos + 1 < k else N
                if state[pos] + 1 < nxt_limit:
                    ns = state[:pos] + (state[pos] + 1,) + state[pos + 1:]
                    if ns not in seen:
                        seen.add(ns)
                        heapq.heappush(heap, (-float(lw[list(ns)].sum()), ns))
        return out

    def match_distribution(self, ticket_idx, n_samples: int, rng: np.random.Generator) -> np.ndarray:
        """Monte Carlo P(#matches = m) for a ticket under this model."""
        draws = self.sample(n_samples, rng)
        t = set(int(x) for x in ticket_idx)
        hits = np.array([len(t.intersection(row.tolist())) for row in draws])
        return np.bincount(hits, minlength=self.k + 1) / n_samples


def pairwise_inclusion(dist: CBDistribution) -> np.ndarray:
    """Exact joint inclusion probabilities P(i and j in S) under the CB law (N x N)."""
    w, k, N = dist.w, dist.k, dist.N
    ek = elementary_symmetric(w, k)[k]
    P = np.zeros((N, N))
    for i in range(N):
        wi = np.delete(w, i)
        for jj, j in enumerate([x for x in range(N) if x != i]):
            if j < i:
                continue
            e = elementary_symmetric(np.delete(wi, jj), k - 2)[k - 2]
            P[i, j] = P[j, i] = w[i] * w[j] * e / ek
    np.fill_diagonal(P, dist.p)
    return P
