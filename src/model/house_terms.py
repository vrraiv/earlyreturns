"""SC-6, step A: three candidate terms for the House district prior. Rules in BACKTEST.md, last section.

    par      A1 (CM-11)  rho_y o_{i,y-2}: the district's last result against par, for returning incumbents on unchanged lines
    regions  A3 (CM-5)   delta_{r,y}: the region's effect beside lean and incumbency, averaged over earlier cycles, each counting once
    traits   A4 (CM-5)   gamma_y' z_{i,y}: five demographic traits, standardized within the cycle, fitted beside lean and incumbency

For regions and traits the points are what is left of delta or gamma' z after the target cycle's own regression on (1, lean, incumbency). The prior's lean slope and
premium were fitted without these terms, so they already hold the part of a region or a trait that goes with lean, and adding all of it would count that part twice.

    hist = History(hh, jac, nat); fitted = fit(("par", "regions"), hist, y); points = add(fitted, hist, rows)

    python src/model/house_terms.py --check    simulated results on the real districts, and counts: no real margin is fitted or scored

Every result comes from the frames passed in, and anything for year y reads cycles before y only. Jacobson's file (not in the repo) supplies the cycles before 1998.
"""
import copy
import hashlib
import sys
import time
from functools import lru_cache
from types import SimpleNamespace

import numpy as np
import pandas as pd

import backtest_asof as B

TERMS = ("par", "regions", "traits")                    # the order of BACKTEST.md; each is fitted on top of those before it
FIRST, NEAR, REC, MIN_TRAITS, MIN_DISTRICTS = 1998, 20, 4, 3, 100
OLD = tuple(range(1954, FIRST, 2))                      # Jacobson's cycles before the harness's first
TRAITS = ("latino_citizen_share", "white_citizen_share", "degree_share", "age_65_plus_share", "rural_share")
STAND_IN = {"latino_citizen_share": "latino_share", "white_citizen_share": "white_share"}   # where the survey withheld the citizen share
REDRAWN_2026 = {"AL", "CA", "FL", "LA", "NC", "OH", "TN", "TX", "UT"}                       # as in house_history_tests.py; his flag ends in 2024


# ---------------------------------------------------------------- data that holds no results of the harness's cycles
@lru_cache(None)
def trait_table():
    x = pd.read_csv(B.ROOT / "data/interim/house_district_demographics.csv")
    for a, b in STAND_IN.items():
        x[a] = x[a].fillna(x[b])
    return x.assign(key=x.state + "-" + x.cd.astype(int).astype(str)).set_index(["election", "key"])[list(TRAITS)]


_JAC = {}


def jacobson_part(jac):
    """(districts before 1998, {(year, key)} on unchanged lines). Kept by content, since a simulation passes the same table thousands of times."""
    h = hashlib.blake2b(jac.to_numpy(float).tobytes()).digest()
    if h not in _JAC:
        old = B.jacobson_house(jac, OLD)
        old = old[old.fit & (old.actual.abs() < 100)]
        j = jac[jac.redist == 0]
        same = {(int(y), f"{B.JACOBSON_STATES[int(k) // 100 - 1]}-{max(int(k) % 100, 1)}") for y, k in zip(j.year, j.stcd)}
        _JAC.clear()                                    # one table is enough
        _JAC[h] = old, same
    return _JAC[h]


def lines_key(state, key):
    """An at-large seat is district 0 in the harness and 1 in the demographics and in T5."""
    return [s + "-1" if k.endswith("-0") else k for s, k in zip(state, key)]


class History:
    """Districts and results by cycle. The design (who ran where, leans, traits) is built once; what depends on results is worked out when first
    asked for, from cycles up to the one asked about, and kept. with_results() swaps the results and shares the design."""

    def __init__(self, hh, jac, nat):
        old, self.same = jacobson_part(jac)
        self.nat, self.D, self.res, self.kept, self.T = nat, {}, {}, {}, {}
        hh = hh.reset_index(drop=True)
        new = hh[hh.modeled & hh.lean2.notna() & hh.actual.notna()]
        for src, d in ((old[old.year < hh.year.min()], None), (new, new.index)):
            for y, k in d_by_year(src):
                if len(k) < MIN_DISTRICTS:              # as Panel does: 1968, 1972 and 1992 have next to no usable leans
                    continue
                self.D[y] = self.design(y, k, None if d is None else k.index.values)
                self.res[y] = k.actual.values.astype(float), k.margin.values.astype(float)[self.D[y].fit]
        self.years = sorted(self.D)
        self.new = [y for y in self.years if y >= FIRST]
        for y, k in d_by_year(hh[hh.modeled & hh.lean2.notna()]):     # every modelled district, whether or not its result is in
            self.T[y] = self.target(y, k.state.to_numpy(object), lines_key(k.state, k.key), k.lean2.values.astype(float), k.inc.values.astype(float))

    def design(self, y, k, at):
        lean, inc, fit = k.lean2.values.astype(float), k.inc.values.astype(float), k.fit.values.astype(bool)
        g, n = pd.factorize(k.state)[0], len(k)
        X = np.column_stack([np.ones(fit.sum()), lean[fit], np.full(fit.sum(), self.nat.get(y, np.nan)), inc[fit]])
        R = region_table(k.state.to_numpy(object))[fit]
        W = np.linalg.pinv(np.column_stack([R, X[:, [1, 3]]]))[:len(B.REGIONS)]      # margins -> region effects beside lean and incumbency
        return SimpleNamespace(at=at, n=n, key=lines_key(k.state, k.key), lean=lean, inc=inc, fit=fit, near=np.abs(lean) <= NEAR, g=g, size=np.bincount(g), M=self.nat.get(y, np.nan),
                               X=X, XX=X.T @ X, Q=np.linalg.qr(X[:, [0, 1, 3]])[0], R=R, W=W - R.mean(0) @ W, row=None, prev=None, Z=None)

    def with_results(self, actual):
        """The same districts with other results; `actual` is aligned with the hh passed in. For simulations."""
        a = np.asarray(actual, float)
        return self.swap({y: a[d.at] for y, d in self.D.items() if d.at is not None})

    def swap(self, res):
        h = copy.copy(self)
        h.kept, h.res = {}, {**self.res, **{y: (a, a[self.D[y].fit]) for y, a in res.items()}}
        return h

    def keep(self, name, y, f):
        if (name, y) not in self.kept:
            self.kept[name, y] = f(y)
        return self.kept[name, y]

    # -------------------------------------------------------- the district's own error, as T5 defines it
    def error(self, y):
        """margin less a + b lean + p inc + g M, with g from every earlier cycle and a, b, p from the last four; None without four earlier cycles."""
        return self.keep("error", y, self._error)

    def _error(self, y):
        past = [t for t in self.years if t < y]
        if len(past) < REC:
            return None
        xy = [self.keep("xy", t, lambda t: self.D[t].X.T @ self.res[t][1]) for t in past]
        g = np.linalg.solve(sum(self.D[t].XX for t in past), sum(xy))[2]
        S, i = sum(self.D[t].XX for t in past[-REC:]), [0, 1, 3]
        a, b, p = np.linalg.solve(S[np.ix_(i, i)], sum(xy[-REC:])[i] - g * S[i, 2])
        d = self.D[y]
        return self.res[y][0] - (a + b * d.lean + p * d.inc + g * d.M)

    def own(self, y):
        """The error net of the state's mean where the state has two or more districts, else net of the cycle's mean."""
        def f(y):
            e, d = self.error(y), self.D[y]
            return None if e is None else e - np.where(d.size >= 2, np.bincount(d.g, e) / d.size, e.mean())[d.g]
        return self.keep("own", y, f)

    def match(self, y, key, inc):
        """Row numbers in the election two years before, and which rows have an incumbent who also ran as one then, on the same lines."""
        d = self.D.get(y - 2)
        if d is None:
            return np.zeros(len(key), int), np.zeros(len(key), bool)
        d.row = d.row or {k: i for i, k in enumerate(d.key)}
        at = np.array([d.row.get(k, -1) for k in key], int)
        same = np.array([k[:2] not in REDRAWN_2026 if y == 2026 else (y, k) in self.same for k in key], bool)
        return at, (at >= 0) & same & (inc != 0) & (d.inc[at] == inc)

    def eligible(self, y, key, inc, match=None):
        at, ok = match or self.match(y, key, inc)
        return at, ok & (np.sign(self.res[y - 2][0][at]) == inc) if ok.any() else ok

    def last(self, y, key, inc, match=None):
        """o_{i,y-2} where the term applies, else 0."""
        at, ok = self.eligible(y, key, inc, match)
        o = self.own(y - 2) if ok.any() else None
        return np.zeros(len(key)) if o is None else np.where(ok, o[at], 0.0)

    def lag(self, y):
        """The same for the cycle's own rows."""
        def f(y):
            d = self.D[y]
            d.prev = d.prev or self.match(y, d.key, d.inc)
            return self.last(y, d.key, d.inc, d.prev)
        return self.keep("lag", y, f)

    def pairs(self, y):
        """(sum o e, sum o o, pairs) over eligible districts within 20 points, e net of the cycle's mean over all districts within 20 points."""
        def f(y):
            d, e, o = self.D[y], self.error(y), self.lag(y)
            if e is None:
                return np.zeros(3)
            u = d.near & (o != 0)
            return np.array([o[u] @ (e[u] - e[d.near].mean()), o[u] @ o[u], u.sum()])
        return self.keep("pairs", y, f)

    # -------------------------------------------------------- residuals of each cycle's own regression
    def resid(self, y, v):
        Q = self.D[y].Q
        return v - Q @ (Q.T @ v)

    def u(self, y, rho, delta=None):
        """Residual of (margin less the earlier terms' points) on lean and incumbency, over the cycle's fit rows. Linear, so its parts are kept."""
        d = self.D[y]
        r = self.keep("u0", y, lambda y: self.resid(y, self.res[y][1]))
        if rho:
            r = r - rho * self.keep("u1", y, lambda y: self.resid(y, self.lag(y)[d.fit]))
        return r if delta is None else r - self.resid(y, d.R @ delta)

    # -------------------------------------------------------- regions and traits, less what goes with lean and incumbency
    def target(self, y, state, key, lean, inc):
        """From a cycle's modelled districts: the traits' means and SDs, and the slopes of the region columns and of the traits on (1, lean, incumbency). No result is used."""
        x = trait_table().reindex(pd.MultiIndex.from_product([[y], key]))
        t = SimpleNamespace(mean=x.mean().values, sd=x.std(ddof=0).values)
        H = np.linalg.pinv(np.column_stack([np.ones(len(key)), lean, inc]))
        t.region, t.trait = H @ region_table(state), H @ self.traits(y, key, t)
        return t

    def traits(self, y, key, t=None):
        t = t or self.T[y]
        if not np.isfinite(t.mean).all():               # no survey before 2006
            return np.zeros((len(key), len(TRAITS)))
        return np.nan_to_num((trait_table().reindex(pd.MultiIndex.from_product([[y], key])).values - t.mean) / t.sd)

    def has_traits(self, y):
        return y in self.T and np.isfinite(self.T[y].mean).all()

    def Z(self, y):
        """The traits of the cycle's fit rows, less their own regression on lean and incumbency, so that gamma is the slope of the joint fit (Frisch-Waugh)."""
        d = self.D[y]
        if d.Z is None:
            d.Z = self.resid(y, self.traits(y, d.key)[d.fit])
        return d.Z


def region_table(state):
    return np.array([[B.STATE_REGION.get(s) == g for g in B.REGIONS] for s in state], float)


def d_by_year(d):
    return ((int(y), k) for y, k in d.groupby("year"))


# ---------------------------------------------------------------- the terms
def fit(names, hist, y):
    """The coefficients of `names` as of year y, from cycles before y only."""
    names = tuple(names)
    if names != tuple(t for t in TERMS if t in names):
        raise ValueError(f"terms must be a subset of {TERMS}, in that order")
    out, rho, delta, past = {"y": int(y), "names": names}, 0.0, None, [t for t in hist.new if t < y]
    if "par" in names:
        xy, xx, n = sum((hist.pairs(t) for t in past), np.zeros(3))
        rho = float(xy / xx) if xx > 0 else 0.0
        out["par"] = {"rho": rho, "pairs": int(n), "cycles": [t for t in past if hist.pairs(t)[2]]}
    if "regions" in names:
        delta = np.mean([hist.D[t].W @ hist.u(t, rho) for t in past], 0) if past else np.zeros(len(B.REGIONS))
        out["regions"] = {"delta": dict(zip(B.REGIONS, map(float, delta))), "districts": int(sum(hist.D[t].fit.sum() for t in past)), "cycles": past}
    if "traits" in names:
        use = [t for t in past if hist.has_traits(t)]
        ok = len(use) >= MIN_TRAITS
        g = np.linalg.solve(sum(hist.Z(t).T @ hist.Z(t) for t in use), sum(hist.Z(t).T @ hist.u(t, rho, delta) for t in use)) if ok else np.zeros(len(TRAITS))
        out["traits"] = {"gamma": dict(zip(TRAITS, map(float, g))), "districts": int(sum(hist.D[t].fit.sum() for t in use)) if ok else 0, "cycles": use if ok else []}
    return out


def add(fitted, hist, rows):
    """Points to add to the prior of each of `rows`, with the coefficients as of fitted["y"]. Zero where a term does not apply, and from regions and traits
    where the lean is unknown (a fixed seat)."""
    out, year = np.zeros(len(rows)), rows.year.to_numpy(int)
    for t in np.unique(year):
        if t > fitted["y"]:
            raise ValueError(f"rows of {t} with coefficients as of {fitted['y']}")
        i = np.flatnonzero(year == t)
        st = rows.state.to_numpy(object)[i]
        key = lines_key(st, rows.key.to_numpy(object)[i])
        lean, inc = rows.lean2.to_numpy(float)[i], np.nan_to_num(rows.inc.to_numpy(float)[i])
        if "par" in fitted and fitted["par"]["rho"]:
            out[i] += fitted["par"]["rho"] * hist.last(int(t), key, inc)
        tr = "traits" in fitted and bool(fitted["traits"]["cycles"])
        if not tr and "regions" not in fitted:
            continue
        T, known = hist.T.get(int(t)), np.isfinite(lean)
        if T is None:                                   # a cycle outside hh (2026): its modelled districts are those passed in, so pass them all at once
            m = known & (rows["modeled"].to_numpy(bool)[i] if "modeled" in rows else True)
            T = hist.target(int(t), st[m], [k for k, u in zip(key, m) if u], lean[m], inc[m])
        A = np.column_stack([np.ones(len(i)), np.nan_to_num(lean), inc])
        if "regions" in fitted:
            out[i] += known * ((region_table(st) - A @ T.region) @ np.array(list(fitted["regions"]["delta"].values())))
        if tr:
            out[i] += known * ((hist.traits(int(t), key, T) - A @ T.trait) @ np.array(list(fitted["traits"]["gamma"].values())))
    return out


# ---------------------------------------------------------------- checks, on simulated results only
RHO, DELTA, GAMMA = 0.35, np.array([2.0, -1.0, 1.5, -2.5]), np.array([2.0, -1.5, 1.0, 1.0, -0.5])


def simulate(h, rng, rho=0.0, delta=None, gamma=None, vary=False):
    """Results from a known model in every cycle from 1954, with the terms planted from 1998. The last result is planted cycle by cycle, since it is made of the results before it.
    `vary` gives each cycle its own lean slope and premium."""
    fs = {k: i for i, k in enumerate(sorted({(y, g) for y, d in h.D.items() for g in range(len(d.size))}))}
    z, res = rng.standard_normal(len(fs)), {}
    for y, d in h.D.items():
        m = 1 + 0.65 * d.lean + 18 * d.inc + 0.75 * d.M + 2.4 * rng.standard_normal() + 3.3 * z[[fs[y, g] for g in d.g]] + 12 * rng.standard_normal(d.n)
        m = m + (0.08 * rng.standard_normal() * d.lean + 4 * rng.standard_normal() * d.inc if vary else 0)
        res[y] = m + planted(h, y, delta, gamma) if y >= FIRST else m
    s = h.swap(res)
    for y in s.new if rho else ():
        a = s.res[y][0] + rho * s.lag(y)                # reads y-2 and before only
        s.res[y] = a, a[s.D[y].fit]
    return s


def planted(h, y, delta=None, gamma=None):
    d, out = h.D[y], 0.0
    if delta is not None:
        out = out + np.array([dict(zip(B.REGIONS, delta))[B.STATE_REGION[k[:2]]] for k in d.key])
    if gamma is not None and h.has_traits(y):
        out = out + h.traits(y, d.key) @ gamma
    return out


def by_formula(h, names, y, v):
    """The region and trait coefficients by another route, statsmodels on the joint regressions; v: {cycle: margins less par's points}."""
    import statsmodels.formula.api as smf
    past, out = [t for t in h.new if t < y], {}
    D = {t: pd.DataFrame({"year": t, "lean": h.D[t].lean, "inc": h.D[t].inc, "v": v[t] + 0.0, "region": [B.STATE_REGION[k[:2]] for k in h.D[t].key], **dict(zip(TRAITS, h.traits(t, h.D[t].key).T))})[h.D[t].fit] for t in past}
    if "regions" in names:
        r = []
        for k in D.values():
            c = smf.ols("v ~ 0 + region + lean + inc", k).fit().params
            c = np.array([c[f"region[{g}]"] for g in B.REGIONS])
            r.append(c - c @ k.region.value_counts(normalize=True)[B.REGIONS].values)
        out["regions"] = np.mean(r, 0)
        for k in D.values():
            k["v"] -= k.region.map(dict(zip(B.REGIONS, out["regions"])))
    if "traits" in names:
        f = smf.ols("v ~ C(year) + C(year):lean + C(year):inc + " + " + ".join(TRAITS), pd.concat([k for t, k in D.items() if h.has_traits(t)]))
        out["traits"] = f.fit().params[list(TRAITS)].values
    return out


def survival(h, name, y, **p):
    """A planted effect with no noise around it: RMS over the near-even districts of cycle y of the effect itself, of what lean and incumbency cannot take up (the most a term
    can add to a prior whose slopes are fitted without it), of the term's points as of y, and of what is still missing with them; and the points' mean there."""
    s, d = h.swap({t: planted(h, t, **p) + np.zeros(k.n) for t, k in h.D.items()}), h.D[y]
    v = s.res[y][0]
    A = np.column_stack([np.ones(d.n), d.lean, d.inc])
    left = v - A @ np.linalg.lstsq(A, v, rcond=None)[0]
    pts = add(fit((name,), s, y), s, pd.DataFrame({"year": y, "state": [k[:2] for k in d.key], "key": d.key, "lean2": d.lean, "inc": d.inc}))
    return [float(np.sqrt((x[d.near] ** 2).mean())) for x in (v - v[d.near].mean(), left, pts, left - pts)] + [float(pts[d.near].mean())]


def frames(h, hh, jac):
    """The simulated results put back into the two tables, so that the leak test goes through the same door as the harness."""
    a, j = hh.actual.to_numpy(float).copy(), jac.copy()
    for y, d in h.D.items():
        if d.at is not None:
            a[d.at] = h.res[y][0]
    r = np.random.default_rng(5)
    j["dv"] = np.where(j.dv.notna(), r.uniform(20, 80, len(j)), np.nan)
    return hh.assign(actual=a, margin=np.where(hh.fit, a, np.nan)), j


def vec(f):
    return np.concatenate([[f["par"]["rho"]] if "par" in f else [], list(f["regions"]["delta"].values()) if "regions" in f else [], list(f["traits"]["gamma"].values()) if "traits" in f else []])


def check(runs=200):
    fails = []

    def say(ok, text):
        fails.extend([] if ok else [text])
        print("pass " if ok else "FAIL ", text)

    jac, nat = B.jacobson_raw(), pd.read_csv(B.ROOT / "data/interim/house_national_vote.csv").set_index("year").two_party_margin_D
    hh = B.house_universe(jac)
    h, rng, Y = History(hh, jac, nat), np.random.default_rng(20261223), 2024
    show = lambda v: "[" + " ".join(f"{x:+.2f}" for x in np.atleast_1d(v)) + "]"  # noqa: E731

    print(f"(a) means of {runs} simulated histories, as of {Y}")
    # what comes back is held against the values planted, on the real leans: a region's as its effect less the district-weighted mean, cycle by cycle
    dev = DELTA - np.mean([h.D[t].R.mean(0) @ DELTA for t in h.new if t < Y])
    for text, names, p in (("last result, planted", ("par",), dict(rho=RHO)), ("regions, planted", ("regions",), dict(delta=DELTA)), ("traits, planted", ("traits",), dict(gamma=GAMMA)),
                           ("regions, planted, slopes vary by cycle", ("regions",), dict(delta=DELTA, vary=True)), ("traits, planted, slopes vary by cycle", ("traits",), dict(gamma=GAMMA, vary=True)),
                           ("regions and traits fitted, traits planted", ("regions", "traits"), dict(gamma=GAMMA)), ("all three, planted", TERMS, dict(rho=RHO, delta=DELTA, gamma=GAMMA)),
                           ("all three, none planted", TERMS, {})):
        got = np.array([vec(fit(names, simulate(h, rng, **p), Y)) for _ in range(runs)])
        m, sd = got.mean(0), got.std(0, ddof=1)
        want = {"regions": dev if "delta" in p else np.zeros(4), "traits": p.get("gamma", np.zeros(5))}
        note = "planted"
        if "gamma" in p and "regions" in names:         # regions come first, so they take up the part of the traits that goes with them
            want, note = by_formula(h, names, Y, {t: planted(h, t, p.get("delta"), GAMMA) for t in h.new}), "regions first gives"
        want = np.concatenate([[p.get("rho", 0.0)] if "par" in names else [], *[want[k] for k in ("regions", "traits") if k in names]])
        say(bool((np.abs(m - want) <= np.maximum(4 * sd / np.sqrt(runs), 0.01)).all()), f"{text}: got {show(m)}, {note} {show(want)}, one history's SD {show(sd)}")
    s = simulate(h, rng, RHO, DELTA, GAMMA, vary=True)
    gap = 0.0
    for y in (2012, 2018, 2024, 2026):
        f = fit(TERMS, s, y)
        x = by_formula(h, TERMS, y, {t: s.res[t][0] - f["par"]["rho"] * s.lag(t) for t in h.new if t < y})
        gap = max(gap, np.abs(np.concatenate([x["regions"], x["traits"]]) - vec(f)[1:]).max())
    say(gap < 1e-8, f"on a noisy history the coefficients equal the joint regressions fitted by statsmodels (largest gap {gap:.0e})")
    r = np.mean([[np.corrcoef(h.D[t].lean, z)[0, 1] for z in h.traits(t, h.D[t].key).T] for t in h.new if h.has_traits(t)], 0)
    print(f"      correlation of the traits with lean in these districts, 2006 to 2024: {show(r)}")
    gap = 0.0
    for y in h.new[1:]:
        d, f = h.D[y], fit(("regions", "traits"), s, y)
        x = add(f, s, hh[(hh.year == y) & hh.modeled])
        gap = max(gap, np.abs(np.column_stack([np.ones(d.n), d.lean, d.inc]).T @ x / d.n).max())
    say(gap < 1e-9, "the points of regions and traits are orthogonal to 1, lean and incumbency over each cycle's modelled districts")
    print("      a planted effect without noise, RMS in points over near-even districts: planted, what lean and incumbency cannot take up, the term's points, still missing with them")
    for name, p in (("regions", dict(delta=DELTA)), ("traits", dict(gamma=GAMMA))):
        q = np.array([survival(h, name, y, **p) for y in h.new if y >= 2012])
        a, b, c, e = np.sqrt((q[:, :4] ** 2).mean(0))
        say(e < 0.05 * b, f"{name}, 2012 to 2024: {a:.2f}, {b:.2f}, {c:.2f}, {e:.2f}; the term delivers {c / a:.0%} of the planted and {c / b:.0%} of what is left to add; mean of its points {q[:, 4].min():+.2f} to {q[:, 4].max():+.2f}")

    print("(b) leaks: results of y and later replaced")
    base = simulate(h, rng, RHO, DELTA, GAMMA)
    h0, j0 = frames(base, hh, jac)
    A = History(h0, j0, nat)
    ok = moved = same = True
    for y in [*[t for t in h.new if t >= 2004], 2026]:
        h1, j1, n1 = h0.copy(), j0.copy(), nat.copy()
        u = h1.year.values >= y
        h1.loc[u, "actual"] = np.where(h1.actual[u].notna(), rng.uniform(-60, 60, u.sum()), np.nan)
        h1["margin"] = np.where(h1.fit, h1.actual, np.nan)
        j1.loc[j1.year >= y, ["dv", "pwin"]] = np.column_stack([rng.uniform(20, 80, (j1.year >= y).sum()), rng.integers(0, 2, (j1.year >= y).sum())])
        n1[n1.index >= y] = rng.uniform(-10, 10, (n1.index >= y).sum())
        C, rows = History(h1, j1, n1), hh[(hh.year == y) if y < 2026 else (hh.year == 2024)].assign(year=y)
        past = hh[(hh.year >= FIRST) & (hh.year < y)]
        for names in (TERMS, ("par",), ("regions",), ("traits",), ("par", "traits")):
            f, g = fit(names, A, y), fit(names, C, y)
            ok &= f == g and np.array_equal(add(f, A, rows), add(g, C, rows)) and np.array_equal(add(f, A, past), add(g, C, past))
        h2 = h0.copy()
        u = h2.year.values == y - 2
        h2.loc[u, ["actual", "margin"]] = h2.loc[u, ["actual", "margin"]].values + rng.normal(0, 5, (u.sum(), 1))
        moved &= not np.allclose(vec(fit(TERMS, History(h2, j0, nat), y)), vec(fit(TERMS, A, y)))
        same &= fit(TERMS, h_same(A, h, h0), y) == fit(TERMS, A, y)
    say(bool(ok), "coefficients and points are unchanged, to the last bit, for y = 2004 to 2026")
    say(bool(moved), "and they do change when the results of y - 2 change, so the test can see a leak")
    say(bool(same), "with_results() gives what a new History gives")

    print("(c), (d) rows")
    f = fit(TERMS, A, Y)
    rows = hh[hh.year <= Y]
    p, i = add(f, A, rows), rng.permutation(len(rows))
    say(np.allclose(add(f, A, rows.iloc[i]), p[i], rtol=0, atol=1e-10), f"shuffled rows give shuffled points ({len(rows)} rows, 1998 to {Y})")
    r26 = hh[(hh.year == 2024)].assign(year=2026)
    q, k = add(fit(TERMS, A, 2026), A, r26), rng.permutation(len(r26))
    say(np.allclose(add(fit(TERMS, A, 2026), A, r26.iloc[k]), q[k]), "the same for a cycle outside hh")
    bad = sum(np.isnan(add(fit(TERMS, A, y), A, hh[hh.year <= y])).sum() for y in h.new) + np.isnan(q).sum() + sum(np.isnan(vec(fit(TERMS, A, y))).sum() for y in h.new)
    say(bad == 0, "no missing value in any coefficient or point, y = 1998 to 2026, fixed seats included")

    print("(e) T5")
    sys.path.insert(0, str(B.ROOT / "src/postmortem"))
    import house_history_tests as T
    d, _, _, t5 = T.load()
    P, REAL = T.Panel(d.assign(margin=np.sign(d.margin))), h                    # who won, and no margin
    n5, mine = {}, {}
    for y in P.years[4:]:
        if y - 2 not in P.years[4:]:
            continue
        now, was = P.by[y], P.by[y - 2]
        t1 = pd.DataFrame({"inc": now.inc.values, "near": now.near.values}, index=now.key.values).join(pd.DataFrame({"inc0": was.inc.values, "won": was.margin.values}, index=was.key.values), how="inner")
        t1 = t1[t1.near & (t1.inc != 0) & (t1.inc == t1.inc0) & (t1.won == t1.inc)]
        n5[y] = sum(((y, k) in t5) if y < 2026 else k[:2] not in REDRAWN_2026 for k in t1.index)
        r = REAL.D.get(y)
        key, inc, near = (r.key, r.inc, r.near) if r else (now.key.tolist(), now.inc.values, now.near.values)
        mine[y] = int((REAL.eligible(y, key, inc)[1] & near).sum())
    say(n5 == mine, f"eligible districts within 20 points equal T5's in all {len(n5)} cycles that both cover")
    if n5 != mine:
        print("     T5 / here:", {y: (n5[y], mine[y]) for y in n5 if n5[y] != mine[y]})
    wide = History(hh.assign(fit=hh.modeled, margin=hh.actual), jac, nat)
    s = simulate(wide, rng, RHO)                                                # the same fits as T5's own code, on simulated results
    D = pd.concat([pd.DataFrame({"year": y, "state": [k[:2] for k in v.key], "key": v.key, "lean": v.lean, "inc": v.inc, "margin": s.res[y][0], "M": v.M, "near": v.near}) for y, v in s.D.items()], ignore_index=True)
    P, gap = T.Panel(D), 0.0
    for y in P.years[4:]:
        e, k = T.forecast(P, y)["base"], P.by[y]
        o = e - e.groupby(k.state).transform("mean").where(k.groupby("state").key.transform("size") >= 2, e.mean())
        gap = max(gap, np.abs(e.values - s.error(y)).max(), np.abs(o.values - s.own(y)).max())
    say(gap < 1e-6, f"on one simulated history, T5's own code gives the same errors and own errors (largest gap {gap:.0e} points)")

    print("(f) counts: districts within 20 points that each term can move, and the pairs behind rho")
    print("    cycle  modelled  within 20  par (pairs as of the cycle)  par, any lean  regions  traits")
    pairs = {}
    for y in [*h.new, 2026]:
        if y < 2026:
            key, inc, near = h.D[y].key, h.D[y].inc, h.D[y].near
        else:
            k = d[d.year == 2026]
            key, inc, near = k.key.tolist(), k.inc.values, k.near.values
        ok = h.eligible(y, key, inc)[1]
        pairs[y] = int((ok & near).sum())
        before, tr = sum(v for t, v in pairs.items() if t < y), len([t for t in h.new if t < y and h.has_traits(t)]) >= MIN_TRAITS
        print(f"    {y}  {len(key):8d}  {near.sum():9d}  {pairs[y] if before else 0:3d} of {pairs[y]:3d} eligible ({before:4d})  {ok.sum():13d}  {near.sum() if y > FIRST else 0:7d}  {near.sum() if tr else 0:6d}")

    print("time")
    t = time.perf_counter()
    for _ in range(20):
        g = h.with_results(h0.actual)
    a = time.perf_counter()
    for y in range(2004, 2025, 2):
        fit(TERMS, g, y)
    b = time.perf_counter()
    for _ in range(20):
        g = g.with_results(h0.actual)
        for y in range(2004, 2025, 2):
            fit(TERMS, g, y)
    c = time.perf_counter()
    print(f"    with_results {1000 * (a - t) / 20:.2f} ms; 11 fits of all three terms on new results {1000 * (c - b) / 20:.1f} ms, {1000 * (c - b) / 220:.2f} ms each")
    print("ALL PASS" if not fails else f"{len(fails)} FAILED")
    return not fails


def h_same(A, h, h0):
    """A's old cycles with the harness's results swapped in through with_results()."""
    return h.swap({y: A.res[y][0] for y in A.years if y < FIRST}).with_results(h0.actual)


if __name__ == "__main__":
    if "--check" not in sys.argv:
        sys.exit("house_terms.py is read by the harness; run it with --check for its own checks")
    sys.exit(0 if check() else 1)
