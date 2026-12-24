"""CM-12: the size of a House-wide error, one draw C that every House district shares beyond the national error. Rules in BACKTEST.md, "Step B, first change".

    size(hist, y)                 sigma_C as of cycle y: the RMS of c_t over 1984 to y - 2, less the noise that state and district errors leave in it
    link(hist, y, gen_miss)       the correlation of c_t with the generic ballot's miss over earlier cycles from 1998, net of the same noise
    fade(hist, y)                 (sigma_C, L) for C exp(-(lean / L)^2), by maximum likelihood on the mean errors of four groups of districts by lean

`hist` is house_terms.History. c_t is the mean error over districts within 20 points of even against the prior fitted on the four usable cycles before, with the
real national margin known, as T0 in src/postmortem/HOUSE_HISTORY_TESTS.md. Anything for year y reads cycles before y only. Checks: backtest_asof_checks.py, part j.
"""
import numpy as np
from scipy.optimize import minimize_scalar

START, LINK_START, LINK_MIN = 1984, 1998, 5
BANDS, BAND_MIN = (0, 10, 20, 35, 1e9), 15             # points of lean from even; a group needs 15 districts in a cycle, as in house_error_groups.py
L_GRID, S_GRID = np.geomspace(10, 200, 121), np.arange(0, 12.01, 0.05)


def reml(e, g):
    """(state SD, district SD) of one cycle's errors, intercept only: house_history_tests.reml, here so that the model does not import the post-mortem."""
    g = np.unique(g, return_inverse=True)[1]
    n = np.bincount(g)

    def f(lam, full=False):
        th = 1 - 1 / np.sqrt(1 + n * lam)
        ys, xs = e - (th * np.bincount(g, e) / n)[g], 1 - th[g]
        r = ys - xs * (xs @ ys) / (xs @ xs)
        s2 = (r @ r) / (len(e) - 1)
        return s2 if full else (len(e) - 1) * np.log(s2) + np.log(1 + n * lam).sum() + np.log(xs @ xs)
    lam = np.exp(minimize_scalar(lambda v: f(np.exp(v)), bounds=(-9, 2), method="bounded").x)
    s2 = f(lam, True)
    return float(np.sqrt(lam * s2)), float(np.sqrt(s2))


def mean_noise(e, g):
    """The mean of a set of errors, and the variance that state and district errors leave in that mean."""
    ss, sd = reml(e, g)
    share = np.unique(g, return_counts=True)[1] / len(g)
    return float(e.mean()), float(ss ** 2 * (share ** 2).sum() + sd ** 2 / len(e))


def misses(hist, y, start=START):
    """{t: (c_t, noise)} for cycles from `start` to y - 2."""
    out = {}
    for t in hist.years:
        if start <= t < y and hist.error(t) is not None:
            d = hist.D[t]
            out[t] = hist.keep("wide", t, lambda t: mean_noise(hist.error(t)[d.near], d.g[d.near]))  # noqa: B023
    return out


def size(hist, y):
    m = np.array(list(misses(hist, y).values()))
    return float(np.sqrt(max(0.0, (m[:, 0] ** 2 - m[:, 1]).mean()))), len(m)


def link(hist, y, gen_miss):
    m = {t: v for t, v in misses(hist, y, LINK_START).items() if t in gen_miss.index and np.isfinite(gen_miss[t])}
    if len(m) < LINK_MIN:
        return 0.0
    c, noise, g = np.array([v[0] for v in m.values()]), np.mean([v[1] for v in m.values()]), np.array([gen_miss[t] for t in m])
    var = c.var(ddof=1)
    rho = np.corrcoef(c, g)[0, 1] * np.sqrt(var / (var - noise)) if var > noise else 0.0
    return float(np.clip(rho, -1, 1)) if np.isfinite(rho) else 0.0


def shape(lean, L):
    return np.exp(-(np.asarray(lean, float) / L) ** 2)


def fade(hist, y):
    ll = np.zeros((len(L_GRID), len(S_GRID)))
    for t in misses(hist, y):
        def groups(t):
            d, e, a, out = hist.D[t], hist.error(t), np.abs(hist.D[t].lean), []
            for lo, hi in zip(BANDS[:-1], BANDS[1:]):
                k = (a >= lo) & (a < hi)
                if k.sum() >= BAND_MIN and len(np.unique(d.g[k])) >= 3:
                    out.append((*mean_noise(e[k], d.g[k]), np.array([shape(d.lean[k], L).mean() for L in L_GRID])))
            return out
        G = hist.keep("bands", t, groups)
        m, v, F = np.array([x[0] for x in G]), np.array([x[1] for x in G]), np.array([x[2] for x in G])      # F: groups by L
        a, b, s2 = (F ** 2 / v[:, None]).sum(0)[:, None], (F * (m / v)[:, None]).sum(0)[:, None], S_GRID[None, :] ** 2
        ll += -0.5 * (np.log1p(s2 * a) - s2 * b ** 2 / (1 + s2 * a))                                         # one shared draw a cycle: a rank-one covariance
    i, j = np.unravel_index(ll.argmax(), ll.shape)
    return float(S_GRID[j]), float(L_GRID[i])
