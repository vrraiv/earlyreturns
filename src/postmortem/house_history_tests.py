"""SC-5: the House ideas tested on 1954 to 2004. Rules in HOUSE_HISTORY_TESTS.md, approved on December 23, 2026 before this script read a result.

    python src/postmortem/house_history_tests.py --check    simulated results only: no real margin is used
    python src/postmortem/house_history_tests.py            the run -> data/postmortem/house_history_tests.json

Needs Gary Jacobson's House file (not in the repo). Writes figures by cycle only.
"""
import json
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar

import cross_cycle as X
import frozen as F

B = X.B
warnings.filterwarnings("ignore")
HL, SEED, NEAR, DRAWS = 8, 20261223, 20, 10000
BREAKS = list(range(1962, 1999, 4))
CARRY_STATE, CARRY_DISTRICT = 0.3, 0.35


# ---------------------------------------------------------------- data
def load():
    J = B.jacobson_raw()
    old = B.jacobson_house(J, list(range(1954, 2005, 2)))
    new = B.house_history_universe()
    d = pd.concat([old, new], ignore_index=True)
    U = d.assign(D=d.fixed.eq("D"), R=d.fixed.eq("R")).groupby("year")[["D", "R"]].sum()
    d = d[d.modeled & d.actual.notna() & (d.actual.abs() < 100) & d.lean2.notna()]
    d = d[["year", "state", "district", "lean2", "inc", "actual"]].rename(columns={"lean2": "lean", "actual": "margin"})
    X._RAW, X._PAR = pd.read_csv(B.OUT / "backtest_asof_races.csv"), pd.read_csv(B.OUT / "backtest_asof_params.csv").set_index("cycle")
    X._JS, X._HIST = F._j(B.OUT / "backtest_asof.json"), new
    c = X.cycle(2026)
    h = c.allH[c.allH.actual.notna() & (c.allH.actual.abs() < 100)]
    d = pd.concat([d, pd.DataFrame({"year": 2026, "state": h.state, "district": h.index.str.replace(r"\D", "", regex=True).astype(int), "lean": h.lean, "inc": h.inc, "margin": h.actual})], ignore_index=True)
    d["key"], d["inc"], d["lean"] = d.state + "-" + d.district.astype(int).clip(lower=1).astype(str), d.inc.astype(float), d.lean.astype(float)
    n = d.groupby("year").margin.size()
    d = d[d.year.isin(n[n >= 100].index)].reset_index(drop=True)
    v = pd.read_csv(F.INTERIM / "house_national_vote.csv").set_index("year").two_party_margin_D.to_dict()
    v[2026] = c.margin
    d["M"], d["near"] = d.year.map(v), d.lean.abs() <= NEAR
    J["state"] = (J.stcd // 100).map(lambda k: B.JACOBSON_STATES[int(k) - 1])
    same = {(int(y), f"{s}-{max(int(k) % 100, 1)}") for y, s, k, r in zip(J.year, J.state, J.stcd, J.redist) if r == 0}
    return d, v, (100 * (U.D - U.R) / 435).to_dict(), same


def planted(d, rng, U):
    """Results in which T4 to T7 have something to find: state and district errors that last, t-shaped districts, and an effect of empty seats."""
    d = d.copy()
    st, cy, fs, ds = (pd.factorize(x)[0] for x in (d.state + d.year.astype(str), d.year, d.state, d.key))
    z = lambda g: rng.standard_normal(g.max() + 1)[g]  # noqa: E731
    d["margin"] = (1 + 0.65 * d.lean + 18 * d.inc + 0.75 * d.M + 2.4 * z(cy) - 0.3 * d.year.map(U).fillna(0) + 2.2 * z(fs) + 2.5 * z(st)
                   + 7 * z(ds) + 9.7 * rng.standard_t(4, len(d)) / np.sqrt(2))
    return d


def simulated(d, rng, k=0.0):
    """Results from a known model on the real design: the check never sees a real margin."""
    d = d.copy()
    st, cy = pd.factorize(d.state + d.year.astype(str))[0], pd.factorize(d.year)[0]
    d["margin"] = (1 + 0.65 * d.lean + 18 * d.inc + 0.75 * d.M + k * d.M * d.near + 2.4 * rng.standard_normal(cy.max() + 1)[cy]
                   + 3.3 * rng.standard_normal(st.max() + 1)[st] + 12 * rng.standard_normal(len(d)))
    return d


# ---------------------------------------------------------------- fits
def ols(y, *x):
    A = np.column_stack([np.ones(len(y)), *x])
    return np.linalg.lstsq(A, y, rcond=None)[0]


def reml(e, state):
    """(state SD, district SD) in one cycle, intercept only."""
    g = pd.factorize(state)[0]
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


class Panel:
    def __init__(self, d):
        self.by = {y: k for y, k in d.groupby("year")}
        self.years = sorted(self.by)
        self.slopes, self.cov = {}, {}
        for y, k in self.by.items():
            self.slopes[y] = ols(k.margin.values, k.lean.values, k.inc.values)[1:]
            A = np.column_stack([np.ones(len(k)), k.lean, k.inc])
            self.cov[y] = np.linalg.inv(A.T @ A)[1:, 1:]

    def before(self, y, n=None):
        p = [q for q in self.years if q < y]
        return p if n is None else p[-n:]

    def stack(self, ys):
        return pd.concat([self.by[y] for y in ys])


def forecast(P, y):
    """The baseline and the rivals for one election, with the real national margin known."""
    all_, w4, k = P.stack(P.before(y)), P.stack(P.before(y, 4)), P.by[y]
    g = ols(all_.margin.values, all_.lean.values, all_.M.values, all_.inc.values)[2]
    adj = (w4.margin - g * w4.M).values
    a, b, p = ols(adj, w4.lean.values, w4.inc.values)
    out = {"g": g, "abp": (a, b, p), "base": k.margin - (a + b * k.lean + p * k.inc + g * k.M)}
    w2 = P.stack(P.before(y, 2))
    p2 = ols((w2.margin - g * w2.M).values, w2.lean.values, w2.inc.values)[2]
    a2, b2 = ols(adj - p2 * w4.inc.values, w4.lean.values)
    out["T2"] = k.margin - (a2 + b2 * k.lean + p2 * k.inc + g * k.M)
    for n in (5, 3):
        r = P.stack(P.before(y, n))
        A = np.column_stack([r.lean, r.M, r.inc])
        f = ols(r.margin.values, *A.T)
        out[f"sd{n}"] = float((r.margin.values - f[0] - A @ f[1:])[r.near.values].std(ddof=1))
    own = {t: float((q.margin - P.slopes[t][0] * q.lean - P.slopes[t][1] * q.inc - g * q.M)[q.near].mean()) for t in P.before(y) for q in [P.by[t]]}
    out["pool_shift"] = float(np.mean([own[t] for t in P.before(y, 4)]) - np.mean(list(own.values())))
    return out


# ---------------------------------------------------------------- breaks
def grid(ys):
    y = np.array(ys)
    one = [d for d in BREAKS if (y < d).sum() >= 4 and (y >= d).sum() >= 4]
    return one, [(a, b) for a in one for b in one if b > a and ((y >= a) & (y < b)).sum() >= 4]


def rss(z, ys, cuts):
    y, e = np.array(ys), [0, *cuts, 9999]
    return sum(((x := z[:, (y >= a) & (y < b)]) - x.mean(1, keepdims=True)).__pow__(2).sum(1) for a, b in zip(e[:-1], e[1:]))


def fstats(bp, ys):
    """bp: (runs, cycles, 2). F for each single break, and for the best second break given the best first."""
    one, two = grid(ys)
    k, Z = len(ys), [bp[..., 0], bp[..., 1]]
    r0 = [rss(z, ys, ()) for z in Z]
    r1 = np.array([[rss(z, ys, (d,)) for d in one] for z in Z])
    F1 = np.mean([(r0[i] - r1[i]) / (r1[i] / (k - 2)) for i in (0, 1)], 0)
    j = F1.argmax(0)
    if not two:
        return one, two, F1, j, None
    r2 = np.array([[rss(z, ys, c) for c in two] for z in Z])
    F2 = np.full((len(two), len(j)), -np.inf)
    for q, c in enumerate(two):
        has = np.isin(np.array(one)[j], c)
        F2[q, has] = np.mean([(r1[i][j, np.arange(len(j))] - r2[i, q])[has] / (r2[i, q] / (k - 3))[has] for i in (0, 1)], 0)
    return one, two, F1, j, F2


def find_breaks(P, ys, rng, draws=DRAWS):
    if not grid(ys)[0]:
        return {"breaks": []}
    L = np.array([np.linalg.cholesky(P.cov[y]) for y in ys])
    null = fstats(np.einsum("tij,rtj->rti", L, rng.standard_normal((draws, len(ys), 2))), ys)
    one, two, F1, j, F2 = fstats(np.array([P.slopes[y] for y in ys])[None], ys)
    cut1 = float(np.quantile(null[2].max(0), .95))
    out = {"F1": float(F1.max()), "cut1": cut1, "p1": float((null[2].max(0) >= F1.max()).mean()), "best_first": int(one[j[0]]), "breaks": []}
    if F1.max() > cut1:
        out["breaks"] = [int(one[j[0]])]
        if two and np.isfinite(F2.max()):
            m = null[4].max(0)
            m = m[np.isfinite(m)]
            out.update(F2=float(F2.max()), cut2=float(np.quantile(m, .95)), p2=float((m >= F2.max()).mean()), best_pair=[int(x) for x in two[int(F2.argmax())]])
            if F2.max() > out["cut2"]:
                out["breaks"] = out["best_pair"]
    return out


def break_forecast(P, y, g, rng):
    ys = P.before(y)
    f = find_breaks(P, ys, rng, 2000)
    r, w4, k = P.stack([t for t in ys if t >= max(f["breaks"], default=0)]), P.stack(P.before(y, 4)), P.by[y]
    _, b, p = ols((r.margin - g * r.M).values, r.lean.values, r.inc.values)
    a = float((w4.margin - g * w4.M - b * w4.lean - p * w4.inc).mean())
    return k.margin - (a + b * k.lean + p * k.inc + g * k.M), f["breaks"]


# ---------------------------------------------------------------- scores
def weights(ys, hl):
    w = np.ones(len(ys)) if hl is None else 0.5 ** ((2004 - np.array(ys)) / hl)
    return w / w.sum()


def wmean(d, ys, hl=HL):
    d, w = np.asarray(d, float), weights(ys, hl)
    m = float(w @ d)
    s = float(np.sqrt((w @ (d - m) ** 2) / (1 - w @ w) * (w @ w)))
    return m, s, m / s


def wslope(c, x, ys, hl=HL):
    c, x, w = np.asarray(c, float), np.asarray(x, float), weights(ys, hl)
    A = np.column_stack([np.ones(len(c)), x])
    H = np.linalg.inv(A.T @ (w[:, None] * A)) @ A.T * w
    b = H @ c
    s2 = (w @ (c - A @ b) ** 2) / (1 - 2 * (w @ w))
    se = float(np.sqrt((H @ H.T)[1, 1] * s2))
    return float(b[1]), se, float(b[1] / se)


def judge(d):
    """d: gain over the baseline by cycle, positive is better."""
    old, late = [y for y in d if y <= 2004], [y for y in d if 1984 <= y <= 2004]
    seen = np.array([d[y] for y in d if 2006 <= y <= 2024])
    m, s, t = wmean([d[y] for y in old], old)
    wins, need = sum(d[y] > 0 for y in late), int(np.ceil(0.7 * len(late)))
    ms, ss = float(seen.mean()), float(seen.std(ddof=1) / np.sqrt(len(seen)))
    r = {"gain": m, "se": s, "t": t, "wins_1984_2004": f"{wins} of {len(late)}", "gain_2006_2024": ms, "se_2006_2024": ss, "d_2026": d.get(2026),
         "t_half_life_10": wmean([d[y] for y in old], old, 10)[2], "t_unweighted": wmean([d[y] for y in old], old, None)[2],
         "marks": {"t": t >= 1.5, "wins": wins >= need, "not_vetoed": ms >= -0.5 * ss}}
    return {**r, "pass": all(r["marks"].values()), "by_cycle": {int(y): round(float(v), 4) for y, v in d.items()}}


def run(d, v, U, same, seed=SEED):
    rng, P = np.random.default_rng(seed), Panel(d)
    S = P.years[4:]
    fc = {y: forecast(P, y) for y in S}
    c = {y: float(fc[y]["base"][P.by[y].near].mean()) for y in S}
    sq = lambda e, y: float((e[P.by[y].near] ** 2).mean())  # noqa: E731
    out = {"cycles": {}}
    noise = {}
    for y in S:
        k = P.by[y][P.by[y].near]
        ss, sd = reml(fc[y]["base"][k.index].values, k.state.values)
        sh = k.state.value_counts(normalize=True).values
        noise[y] = ss ** 2 * (sh ** 2).sum() + sd ** 2 / len(k)
        out["cycles"][int(y)] = {"scored": len(k), "M": round(v[y], 2), "c": round(c[y], 2), "noise_sd": round(float(np.sqrt(noise[y])), 2), "g": round(float(fc[y]["g"]), 3),
                                 "premium": round(float(fc[y]["abp"][2]), 1), "state_sd": round(ss, 2), "district_sd": round(sd, 2), "sd_assumed": round(fc[y]["sd5"], 2)}
    # T0
    era = {"1984-2004": [y for y in S if 1984 <= y <= 2004], "1962-1982": [y for y in S if y <= 1982], "2006-2024": [y for y in S if 2006 <= y <= 2024]}
    out["T0"] = {e: {"cycles": len(q), "rms_c": float(np.sqrt(np.mean([c[y] ** 2 for y in q]))), "mean_c": float(np.mean([c[y] for y in q])),
                     "less_noise": float(np.sqrt(max(0, np.mean([c[y] ** 2 - noise[y] for y in q]))))} for e, q in era.items()}
    z = out["T0"]["1984-2004"]["less_noise"]
    out["T0"]["reading"] = "standing feature" if z >= 1.5 else "new since 2006" if z < 1 else "undecided"
    # breaks
    old = [y for y in P.years if y <= 2004]
    m = find_breaks(P, old, rng)
    Z = np.array([P.slopes[y] for y in old])
    e = [0, *m["breaks"], 9999]
    m["periods"] = [{"from": int(min(q)), "to": int(max(q)), "lean_slope": float(np.mean([P.slopes[y][0] for y in q])), "premium": float(np.mean([P.slopes[y][1] for y in q]))}
                    for a, b in zip(e[:-1], e[1:]) for q in [[y for y in old if a <= y < b]]]
    t = (np.array(old) - 1980) / 10
    share = lambda fit: [round(float(1 - ((Z[:, i] - fit[:, i]) ** 2).sum() / ((Z[:, i] - Z[:, i].mean()) ** 2).sum()), 2) for i in (0, 1)]  # noqa: E731
    poly = lambda n: np.column_stack([np.polyval(np.polyfit(t, Z[:, i], n), t) for i in (0, 1)])  # noqa: E731
    seg = np.array([Z[[(a <= q < b) and (a <= y < b) for q in old for a, b in zip(e[:-1], e[1:]) if a <= y < b]].mean(0) for y in old])
    m["variance_explained_lean_and_premium"] = {"breaks": share(seg), "straight_line": share(poly(1)), "quadratic": share(poly(2))}
    m["slopes_by_cycle"] = {int(y): [round(float(x), 3) for x in P.slopes[y]] for y in P.years}
    out["map"] = m
    found, gain = {}, {}
    for y in S:
        eb, found[int(y)] = break_forecast(P, y, fc[y]["g"], rng)
        gain[y] = sq(fc[y]["base"], y) - sq(eb, y)
    out["contest"] = {**judge(gain), "breaks_used": found}
    # T1 and T7
    for name, var, sign in (("T1", v, 1), ("T7", U, -1)):
        r = {}
        for ver in ("window", "pooled"):
            ref = {y: P.before(y, 4) if ver == "window" else P.before(y) for y in S}
            x = {y: var[y] - np.mean([var[q] for q in ref[y]]) for y in S if y in var}
            cc = {y: c[y] + (fc[y]["pool_shift"] if ver == "pooled" else 0) for y in x}
            get = lambda q, h: dict(zip(("slope", "se", "t"), wslope([cc[y] for y in q], [x[y] for y in q], q, h)))  # noqa: E731,B023
            o, late, seen = [y for y in x if y <= 2004], [y for y in x if 1984 <= y <= 2004], [y for y in x if 2006 <= y <= 2024]
            r[ver] = {**get(o, HL), "from_1984": get(late, HL)["slope"], "t_half_life_10": get(o, 10)["t"], "t_unweighted": get(o, None)["t"], "slope_2006_2024": get(seen, None),
                      "by_cycle": {int(y): [round(float(x[y]), 2), round(float(cc[y]), 2)] for y in x}}
            if name == "T7":
                A = np.column_stack([np.ones(len(o)), [x[y] for y in o], [v[y] - np.mean([v[q] for q in ref[y]]) for y in o]])
                w = weights(o, HL)
                r[ver]["slope_with_M"] = float(np.linalg.solve(A.T @ (w[:, None] * A), A.T @ (w * np.array([cc[y] for y in o])))[1])
        main, other = ("pooled", "window") if name == "T1" else ("window", "pooled")
        r["pass"] = bool(sign * r[main]["t"] >= 1.5 and sign * r[main]["from_1984"] > 0 and sign * r[other]["slope"] > 0)
        out[name] = r
    # T2, T3, T6
    out["T2"] = judge({y: sq(fc[y]["base"], y) - sq(fc[y]["T2"], y) for y in S})
    r = {y: (fc[y]["base"] - c[y])[P.by[y].near].values for y in S}
    ld = lambda x, s: float(stats.norm.logpdf(x, 0, s).mean())  # noqa: E731
    out["T3"] = judge({y: ld(r[y], fc[y]["sd3"]) - ld(r[y], fc[y]["sd5"]) for y in S})
    out["T6"] = judge({y: ld(r[y], r[y].std(ddof=1)) - float((stats.t.logpdf(r[y] / (q := r[y].std(ddof=1) / np.sqrt(2)), 4) - np.log(q)).mean()) for y in S})
    # T4, T5
    g4, g5 = {}, {}
    for y in S:
        if y - 2 not in fc:
            continue
        now, was = P.by[y], P.by[y - 2]
        e0, e1 = fc[y - 2]["base"], fc[y]["base"]
        A = (e0 - c[y - 2])[was.near].groupby(was.state[was.near]).agg(["mean", "size"])
        Bn = (e1 - c[y])[now.near].groupby(now.state[now.near]).agg(["mean", "size"])
        q = A.join(Bn, lsuffix="0", rsuffix="1", how="inner")
        q = q[(q.size0 >= 2) & (q.size1 >= 2)]
        g4[y] = float(np.average(q["mean1"] ** 2 - (q["mean1"] - CARRY_STATE * q["mean0"]) ** 2, weights=q.size1))
        sm = e0.groupby(was.state).transform("mean").where(was.groupby("state").key.transform("size") >= 2, e0.mean())
        t0 = pd.DataFrame({"inc0": was.inc.values, "won": np.sign(was.margin.values), "own": (e0 - sm).values}, index=was.key.values)
        t1 = pd.DataFrame({"inc": now.inc.values, "e": e1.values, "near": now.near.values}, index=now.key.values).join(t0, how="inner")
        t1 = t1[t1.near & (t1.inc != 0) & (t1.inc == t1.inc0) & (t1.won == t1.inc)]
        ok = [(y, k) in same for k in t1.index] if y < 2026 else [k[:2] not in X.F.REDRAWN_2026 for k in t1.index]
        t1 = t1[ok]
        if len(t1) >= 20:
            g5[y] = float((t1.e ** 2 - (t1.e - CARRY_DISTRICT * t1.own) ** 2).mean())
    out["T4"], out["T5"] = judge(g4), judge(g5)
    return out


if __name__ == "__main__":
    F.REDRAWN_2026 = {"AL", "CA", "FL", "LA", "NC", "OH", "TN", "TX", "UT"}
    D, V, UN, SAME = load()
    if "--check" in sys.argv:
        R = np.random.default_rng(1)
        for k in (0.0, 0.25):
            res = [run(simulated(D, R, k), V, UN, SAME, i) for i in range(40)]
            print(f"extra loading in near-even seats {k}: T0 size (true 2.4) {np.mean([r['T0']['1984-2004']['less_noise'] for r in res]):.2f};",
                  "passes:", {n: round(float(np.mean([r[n]["pass"] for r in res])), 2) for n in ("contest", "T1", "T2", "T3", "T4", "T5", "T6", "T7")},
                  "breaks found on the map:", round(float(np.mean([len(r["map"]["breaks"]) > 0 for r in res])), 2))
        res = [run(planted(D, R, UN), V, UN, SAME, i) for i in range(25)]
        print("effects planted for T4, T5 and T7, t-shaped districts for T6; passes:", {n: round(float(np.mean([r[n]["pass"] for r in res])), 2) for n in ("T4", "T5", "T6", "T7")},
              "slope for T7 (planted -0.3):", round(float(np.mean([r["T7"]["window"]["slope"] for r in res])), 2))
        sys.exit()
    res = run(D, V, UN, SAME)
    res = {"about": "SC-5: House ideas tested on 1954 to 2004. Rules in src/postmortem/HOUSE_HISTORY_TESTS.md, approved before the run. District data: Gary Jacobson, UC San Diego.",
           "rules": {"half_life": HL, "seed": SEED, "near": NEAR, "draws": DRAWS, "carry_state": CARRY_STATE, "carry_district": CARRY_DISTRICT}, **res}
    f = F.ROOT / "data/postmortem/house_history_tests.json"
    f.write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)) + "\n", encoding="utf-8")
    print("wrote", f)
