"""Errors that House districts share beyond the national error, their sizes, and the scores that can see them. Rules in BACKTEST.md.

CM-12, "Step B, first change": one draw C for the whole House.

    size(hist, y)                 sigma_C as of cycle y: the RMS of c_t over 1984 to y - 2, less the noise that state and district errors leave in it
    link(hist, y, gen_miss)       the correlation of c_t with the generic ballot's miss over earlier cycles from 1998, net of the same noise
    fade(hist, y)                 (sigma_C, L) for C exp(-(lean / L)^2), by maximum likelihood on the mean errors of four groups of districts by lean

CM-6 and CM-2, "The district spread, then the region and state layers":

    layers(hist, y, names)        (sigma_R, sigma_S) by restricted maximum likelihood on the errors behind sigma_C; a layer not in `names` is held at zero
    spread(d, cycles, points)     the district SD from the last three cycles, net of each cycle's own mean and of the points that A1 adds
    tails(d, cycles, points)      C2: the degrees of freedom of the district's own error, on the residuals behind spread()
    race_density, group_density   the log density of districts' misses under their spread, and of groups' misses relative to one another

`hist` is house_terms.History. c_t is the mean error over districts within 20 points of even against the prior fitted on the four usable cycles before, with the
real national margin known, as T0 in src/postmortem/HOUSE_HISTORY_TESTS.md. Anything for year y reads cycles before y only. Checks: backtest_asof_checks.py, part j.
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from scipy.optimize import minimize_scalar

START, LINK_START, LINK_MIN = 1984, 1998, 5
BANDS, BAND_MIN = (0, 10, 20, 35, 1e9), 15             # points of lean from even; a group needs 15 districts in a cycle, as in house_error_groups.py
NEAR, WINDOW, V_GRID = 20.0, 3, np.arange(0, 8.01, 0.1) ** 2       # V_GRID: variances tried for the region and state layers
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


# ---------------------------------------------------------------- CM-6 and CM-2
def layer_likelihood(e, state, region):
    """Restricted log likelihood of one cycle's errors on V_GRID x V_GRID (region variance by state variance), its own mean integrated out and its district
    variance set to the variance within states. Districts of a state share S, and states of a region share R, so the state means carry all there is."""
    s, first, g, n = np.unique(state, return_index=True, return_inverse=True, return_counts=True)
    m, reg = np.bincount(g, e) / n, np.unique(np.asarray(region)[first], return_inverse=True)[1]
    sd2 = ((e - m[g]) ** 2).sum() / (len(e) - len(s))
    w = 1 / (V_GRID[:, None] + sd2 / n[None, :])                                                    # state variance by state
    tot = lambda x: np.stack([x[:, reg == k].sum(1) for k in range(reg.max() + 1)], 1)              # noqa: E731  sums over a region's states
    a, b, c = tot(w), tot(w * m), (w * m ** 2).sum(1)
    k = V_GRID[:, None, None] / (1 + V_GRID[:, None, None] * a[None])                               # region variance by state variance by region
    A, Bm, Q = (a - k * a ** 2).sum(2), (b - k * a * b).sum(2), c - (k * b ** 2).sum(2)
    return 0.5 * (np.log(w).sum(1)[None] - np.log1p(V_GRID[:, None, None] * a[None]).sum(2) - np.log(A) - (Q - Bm ** 2 / A))


def layers(hist, y, names):
    from backtest_asof import STATE_REGION

    def one(t):
        d, k = hist.D[t], hist.D[t].near
        st = np.array([x[:2] for x in d.key])[k]
        return layer_likelihood(hist.error(t)[k], st, [STATE_REGION.get(x, "South") for x in st])
    ll = sum(hist.keep("layers", t, one) for t in misses(hist, y))
    ll = ll if "region" in names else ll[:1]
    ll = ll if "state" in names or "region" in names else ll[:, :1]
    i, j = np.unravel_index(ll.argmax(), ll.shape)
    # the two are fitted together, so that a region does not take credit for its states; a layer that is not in the model is then left out
    return float(np.sqrt(V_GRID[i])), float(np.sqrt(V_GRID[j])) if "state" in names else 0.0


NU_GRID = np.append(1 / np.linspace(1 / 3, 0.0025, 133), 1e6)          # degrees of freedom tried for the tails; the last is the normal curve


def residuals(d, cycles, points, band=15.0):
    """What the district model leaves of the last three cycles' margins, near-even districts. `d`: its fit sample; `points`: what A1 adds to each row's prior."""
    r = d.assign(m=d.margin - points)[d.year.isin(sorted(cycles)[-WINDOW:]).values]
    f = smf.ols("m ~ lean2 + inc + C(year)", r).fit()
    return f.resid[(f.fittedvalues + r.margin - r.m).abs() <= band]


def spread(d, cycles, points, band=15.0):
    return float(residuals(d, cycles, points, band).std())


def tails(d, cycles, points, band=15.0):
    """C2: degrees of freedom of the district's own error, by maximum likelihood at the SD that the same residuals show."""
    u = residuals(d, cycles, points, band)
    z = (u / u.std()).values
    return float(NU_GRID[int(np.argmax([log_t(z, v).sum() for v in NU_GRID]))])


def log_t(z, df):
    """Log density of a t scaled to an SD of 1."""
    ts = np.sqrt((df - 2) / df)
    return stats.t.logpdf(z / ts, df) - np.log(ts)


def carve(sd, w, p):
    """Variance that the region and state layers take out of each race's spread."""
    return (1 - w) ** 2 * (p.get("h_sd_R", 0.0) ** 2 + p.get("h_sd_S", 0.0) ** 2)


def race_density(e, sd, df):
    """Sum of log densities of the misses less their mean, each under its race's spread in the simulation's t shape."""
    return float((log_t((e - e.mean()) / sd, df) - np.log(sd)).sum())


def covariance(h, p, sd_nat, sd_polls, region):
    """Covariance of the districts' errors that simulate() implies. `h`: sd_race, w_spread, state, lean2."""
    w, sd, lean = h.w_spread.values, h.sd_race.values, h.lean2.values.astype(float)
    a, st = 1 - w, h.state.to_numpy(object)
    rho = p.get("h_rho_D", 0.0) * sd_nat / sd_polls
    H, D = p["h_g_nat"] * sd_nat, p.get("h_sd_D", 0.0)
    f = a * (shape(lean, p["h_L_C"]) if "h_L_C" in p else 1.0)
    V = H ** 2 * np.outer(a, a) + D ** 2 * np.outer(w, w) + rho * H * D * (np.outer(a, w) + np.outer(w, a)) + p.get("h_sd_C", 0.0) ** 2 * np.outer(f, f)
    if "h_rho_C" in p:
        rc = p["h_rho_C"] * sd_nat / sd_polls
        V = V + rc * p["h_sd_C"] * (H * (np.outer(a, f) + np.outer(f, a)) + rho * D * (np.outer(w, f) + np.outer(f, w)))
    V = V + p["sigma_lean_slope"] ** 2 * np.outer(lean, lean) + np.outer(a, a) * (p.get("h_sd_R", 0.0) ** 2 * (region[:, None] == region[None]) + p.get("h_sd_S", 0.0) ** 2 * (st[:, None] == st[None]))
    old = 0.0 if "h_sd_R" in p else p["sigma_region"] ** 2                                           # the statewide region term, which the House layers replace
    V = V + old * (region[:, None] == region[None])
    own = np.maximum(sd ** 2 - (p["sigma_lean_slope"] * lean) ** 2 - old - carve(sd, w, p), (0.5 * sd) ** 2)
    return V + np.diag(own)


def group_density(e, group, V, least=1):
    """Log density of the groups' mean misses with their common part taken out, for groups with `least` districts or more."""
    g = pd.get_dummies(pd.Series(group)).values.astype(float)
    g = g[:, g.sum(0) >= least]
    A, G = (g / g.sum(0)).T, g.shape[1]
    U = np.linalg.svd(np.eye(G) - 1 / G)[0][:, :G - 1].T @ A                                         # an orthonormal basis of the differences between groups
    L = np.linalg.cholesky(U @ V @ U.T)
    z = np.linalg.solve(L, U @ e)
    return float(-0.5 * z @ z - np.log(np.diag(L)).sum())


def densities(h, p, sd_nat, sd_polls, regions):
    """The three scores of one cycle: over competitive districts, over regions and over states with two or more scored districts."""
    h = h[h.modeled.values & h.actual.notna().values]
    c = h[h.mu.abs() <= 15]
    k = h[h.lean2.abs() <= NEAR]
    reg = np.array([regions.get(s, "South") for s in k.state])
    V, e = covariance(k, p, sd_nat, sd_polls, reg), (k.actual - k.mu).values
    return {"spread": race_density((c.actual - c.mu).values, c.sd_race.values, p.get("h_df", p["df_t"])), "races": int(len(c)), "region": group_density(e, reg, V), "state": group_density(e, k.state.values, V, 2)}
