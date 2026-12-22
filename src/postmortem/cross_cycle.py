"""SC-7: the findings of the lessons list, scored the same way on 2006 to 2024 and on 2026 in the as-of harness. Rules in
README.md ("cross_cycle.py (SC-7)"), agreed with the owner on December 21, 2026 before this script was written. Describes;
adopts nothing.

    python src/postmortem/cross_cycle.py --check    the checks only: simulated results, no real score is computed
    python src/postmortem/cross_cycle.py            the checks, then the scores -> data/postmortem/cross_cycle.json

Needs data/processed/backtest_asof_2026* (src/model/backtest_2026.py --score). Reads committed files only.
"""
import argparse
import sys
import warnings
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
from scipy import stats

import frozen as F

sys.path.insert(0, str(F.ROOT / "src/model"))
import backtest_2026 as T26  # noqa: E402  (also puts src/collect on the path)
import backtest_asof as B  # noqa: E402
from common import latest  # noqa: E402

V, PO, BA = "polls_fundamentals", "polls_only", "polls_fundamentals_biasadj"
PAST = list(range(2006, 2025, 2))
MID = [y for y in PAST if y % 4 == 2]
K, SEED, CAP, MIN_RACES = 10000, 20261222, 3.0, 5
STATE_SD = 3.3                                   # state_error.json's shock, for the second reference
REGIONS = B.REGIONS

# finding: (lesson, decides the label, scored with which run, chamber, claim)
FAULTS = {
    "leftover_size": (3, True, "nat", "house", "size of the House's leftover error"),
    "leftover_toward": (3, False, "nat", "house", "leftover error in the direction of the national error"),
    "ratio_off": (4, True, "nat", "both", "the chambers do not move in the assumed ratio"),
    "senate_short": (4, False, "nat", "both", "the Senate moves less than assumed"),
    "upsets": (6, True, "mean", "house", "more House upsets than expected"),
    "upsets_one_way": (6, False, "mean", "house", "upsets run one way"),
    "incumbents_hit": (6, False, "mean", "house", "incumbents the miss ran against did worse than open seats"),
    "state_cluster": (7, True, "mean", "house", "House errors cluster by state"),
    "wide_unpolled": (8, True, "mean", "house", "spread too wide, unpolled districts"),
    "wide_senate": (8, False, "mean", "senate", "spread too wide, Senate"),
    "narrow_polled": (8, False, "mean", "house", "spread too narrow, polled districts"),
    "fat_tails": (8, False, "mean", "house", "House tails too fat"),
    "senate_slope": (8, False, "mean", "senate", "Senate errors rise with lean"),
    "poll_avg_ahead": (9, True, "mean", "house", "the forecast should have beaten the plain poll average by more"),
}
SECOND = (3, 6, 9)                               # lessons scored against the second reference too
PILOT = ["leftover_size", "state_cluster", "wide_unpolled", "narrow_polled", "poll_avg_ahead", "wide_senate", "fat_tails", "brier_house", "sq_house"]


def rms(x, axis=-1):
    return np.sqrt((np.asarray(x, float) ** 2).mean(axis))


# ---------------------------------------------------------------------------------------------------------- frames
def wide(raw, ch):
    d = raw[raw.chamber == ch]
    w = d.pivot(index="race", columns="variant", values=["p_dem", "mu"])
    x = d[d.variant == V].set_index("race")[["n_polls", "prior", "poll_avg", "mu", "sd_race", "p_dem", "actual"]].copy()
    for v in (V, PO, BA):
        x["p_" + v], x["mu_" + v] = w["p_dem"][v], w["mu"][v]
    x["state"] = x.index.str[:2]
    return x


def contested(x):
    p = x[["p_" + v for v in (V, PO, BA)]]
    return x[((p > 0.02) & (p < 0.98)).any(axis=1) & x.actual.notna()].copy()


def cycle(y):
    """Everything the test needs for one cycle, from the committed harness files."""
    if y == 2026:
        raw, js = pd.read_csv(B.OUT / "backtest_asof_2026_races.csv"), F._j(B.OUT / "backtest_asof_2026.json")
        par, nat, act = js["params"], {v: js["forecast"][v]["national"] for v in B.VARIANTS}, js["actual_nat"]
        lean_h = T26.house_races().set_index("key")
        lean_s = T26.senate_races().set_index("key").lean
    else:
        raw = _RAW[_RAW.cycle == y]
        par = _PAR.loc[y].to_dict()
        nat = {v: next(c for c in _JS["scores"][v]["national"]["by_cycle"] if c["cycle"] == y) for v in B.VARIANTS}
        act = nat[V]["actual"]
        lean_h = _HIST[_HIST.year == y].drop_duplicates("key").set_index("key")
        lean_s = None
    H, S = wide(raw, "house"), wide(raw, "senate")
    H["lean"], H["inc"] = lean_h.lean2.reindex(H.index).astype(float), lean_h.inc.reindex(H.index).astype(float)
    S["lean"] = [_LEAN[(B.prior_pres(y), s)] for s in S.state] if lean_s is None else lean_s.reindex(S.index).astype(float)
    assert H[["lean", "inc"]].notna().all().all() and S.lean.notna().all()
    return NS(y=y, H=contested(H), S=contested(S), allH=H, allS=S, g=par["h_g_nat"], sH=nat[V]["sd_nat"], sS=par["sd_nat_senate"], df=par["df_t"],
              s_region=par["sigma_region"], s_slope=par["sigma_lean_slope"], G=nat[V]["G"], E=act - nat[V]["G"], margin=act, premium=par["h_inc"],
              nat={v: {"E": act - nat[v]["G"], "sd": nat[v]["sd_nat"], "E_polls": act - nat[v]["G_polls"]} for v in B.VARIANTS})


def published(c26):
    """The published 2026 forecast on the races the harness covers too, with its own tables and error layers."""
    out = []
    for ch, keys, full in (("house", T26.house_races(), c26.allH), ("senate", T26.senate_races(), c26.allS)):
        k = keys.set_index("race_key").key
        x = F.races(V, ch).set_index("race_key").rename(columns={"p_dside": "p_dem"})
        for v in (V, PO, BA):
            t = F.races(v, ch).set_index("race_key").rename(columns={"p_dside": "p_dem"})
            x["p_" + v], x["mu_" + v] = t.p_dem, t.mu
        x = x[x.index.isin(k.index)]
        x["race"] = x.index.map(k)
        x = x[x.race.isin(full.index)].set_index("race")
        x["actual"], x["lean"] = full.actual, 2.0 * x.pvi
        if ch == "house":
            x["inc"] = full.inc
        out.append(x)
    n = F.national(V)
    G, act = n["G_used"], c26.margin
    return NS(y=2026, H=contested(out[0]), S=contested(out[1]), allH=out[0], allS=out[1], g=F.G_NAT, sH=n["sd_nat_house_used"], sS=n["sd_nat_senate_used"], df=F.DF_T,
              s_region=F.SIGMA_REGION, s_slope=F.SIGMA_SLOPE, G=G, E=act - G, margin=act)


# ---------------------------------------------------------------------------------------------------------- simulation
def layers(c, rng, k):
    """Draws shared by the two chambers: national (in SDs), region, slope on lean."""
    ts = np.sqrt((c.df - 2) / c.df)
    return NS(z=rng.standard_t(c.df, k) * ts, region=rng.standard_normal((k, 4)) * c.s_region, slope=rng.standard_normal(k) * c.s_slope, ts=ts)


def race_part(c, x, L, rng, sd=None, state_sd=0.0):
    """Errors without the national layer, as backtest_asof.simulate(); optionally another race SD and a state shock."""
    k, lean = len(L.z), x.lean.values.astype(float)
    sd = x.sd_race.values.astype(float) if sd is None else sd
    ridx = np.array([REGIONS.index(B.STATE_REGION.get(s, "South")) for s in x.state])
    var = c.s_region ** 2 + (c.s_slope * lean) ** 2 + state_sd ** 2
    idio = np.sqrt(np.maximum(sd ** 2 - var, (0.5 * sd) ** 2))
    e = L.region[:, ridx] + L.slope[:, None] * lean[None, :] + rng.standard_t(c.df, (k, len(x))) * L.ts * idio[None, :]
    if state_sd:
        st = pd.factorize(x.state)[0]
        e = e + rng.standard_normal((k, st.max() + 1))[:, st] * state_sd
    return e


# ---------------------------------------------------------------------------------------------------------- statistics
def group_mean(e, idx):
    n = np.bincount(idx)
    M = np.zeros((len(idx), len(n)))
    M[np.arange(len(idx)), idx] = 1.0
    return (e @ M) / n, n


def statistics(c, eH, eS, E, s, sE):
    """Each fault statistic for a set of results given as errors (k x races). s and sE: the real directions."""
    H, S, k, out = c.H, c.S, len(eH), {}
    lean, inc, p = H.lean.values.astype(float), H.inc.values, H.p_dem.values
    mH, mS = eH.mean(1), eS.mean(1)
    left = mH - c.g * E
    out["leftover_size"], out["leftover_toward"] = left ** 2, sE * left
    if len(S) >= MIN_RACES:
        gap = c.sS / (c.g * c.sH) * mH - mS
        out["ratio_off"], out["senate_short"] = gap ** 2, s * gap
        zS = (eS - mS[:, None]) / S.sd_race.values
        out["wide_senate"] = -np.log(rms(zS))
        lc = S.lean.values.astype(float) - S.lean.mean()
        out["senate_slope"] = eS @ lc / (lc @ lc)
    a = H.mu.values + eH
    ups = (a > 0) != (p > 0.5)
    out["upsets"] = ups.sum(1) - np.minimum(p, 1 - p).sum()
    toward = np.sign(a) == s
    out["upsets_one_way"] = (ups & toward).sum(1) - (ups & ~toward).sum(1).astype(float)
    hit, other = (inc == -s).astype(float), (inc == s).astype(float)
    if hit.sum() >= MIN_RACES and (inc == 0).sum() >= MIN_RACES:
        out["incumbents_hit"] = (s * eH) @ np.linalg.pinv(np.column_stack([np.ones(len(H)), hit, other, lean]))[1]
    lc = lean - lean.mean()
    r = eH - mH[:, None] - (eH @ lc / (lc @ lc))[:, None] * lc
    st, rg = pd.factorize(H.state)[0], pd.factorize(H.state.map(lambda x: B.STATE_REGION.get(x, "South")))[0]
    ms, ns = group_mean(r, st)
    mg, _ = group_mean(r, rg)
    of = np.zeros(len(ns), int)
    of[st] = rg
    out["state_cluster"] = (ns * (ms - mg[:, of]) ** 2).sum(1) / ((r - mg[:, rg]) ** 2).sum(1)
    q = (eH - mH[:, None]) / H.sd_race.values
    pol = H.n_polls.values > 0
    if (~pol).sum() >= MIN_RACES:
        out["wide_unpolled"] = -np.log(rms(q[:, ~pol]))
    if pol.sum() >= MIN_RACES:
        out["narrow_polled"] = np.log(rms(q[:, pol]))
        out["poll_avg_ahead"] = rms(eH[:, pol]) - rms(a[:, pol] - H.poll_avg.values[pol])
    d = q - q.mean(1, keepdims=True)
    out["fat_tails"] = (d ** 4).mean(1) / (d ** 2).mean(1) ** 2 - 3
    return out


def pit(sim, obs):
    u = float((sim < obs).mean() + 0.5 * (sim == obs).mean())
    n = len(sim)
    return u, float(stats.norm.ppf(np.clip(u, 0.5 / n, 1 - 0.5 / n)))


def evaluate(c, eH, eS, E, rng, k=K, second=False):
    """Scores of one set of results (errors by contested race and the error on the national margin) in the three runs."""
    s, sE = (1.0 if eH.mean() > 0 else -1.0), (1.0 if E > 0 else -1.0)
    L = layers(c, rng, k)
    sd, state_sd = None, 0.0
    if second:                                   # race SDs as this cycle showed them, less a state shock
        q, pol, f = (eH - eH.mean()) / c.H.sd_race.values, c.H.n_polls.values > 0, np.ones(len(c.H))
        for m in (pol, ~pol):
            f[m] = rms(q[m]) if m.sum() >= MIN_RACES else rms(q)
        sd, state_sd = c.H.sd_race.values * f, STATE_SD
    bH, bS = race_part(c, c.H, L, rng, sd, state_sd), race_part(c, c.S, L, rng)
    nat = c.sH * L.z
    runs = {"free": (bH + (c.g * nat)[:, None], bS + (c.sS * L.z)[:, None], nat),
            "nat": (bH + c.g * E, bS + c.sS / c.sH * E, np.full(k, E)),
            "mean": (bH - bH.mean(1, keepdims=True) + eH.mean(), bS - bS.mean(1, keepdims=True) + eS.mean(), np.full(k, E))}
    obs = {j: float(v[0]) for j, v in statistics(c, eH[None, :], eS[None, :], np.array([E]), s, sE).items()}
    sims = {r: statistics(c, *x, s, sE) for r, x in runs.items()}
    out = {}
    for j, t in obs.items():
        o = {"T": t}
        for r in runs:
            x = sims[r][j]
            u, z = pit(x, t)
            o[r] = {"u": u, "z": z, "mean": float(x.mean()), "sds": float((t - x.mean()) / x.std()) if x.std() > 1e-9 else 0.0}
        ex = t - o["free"]["mean"]
        for r in ("nat", "mean"):
            same = np.allclose(sims["free"][j], sims[r][j])
            o["share_" + r] = 0.0 if same else float((o[r]["mean"] - o["free"]["mean"]) / ex) if ex > 0 else None
        if FAULTS[j][2] == "nat":                # built on the chamber means, which the mean-fixed run copies from the results
            o["share_mean"] = None
        out[j] = o
    return out


def real(c):
    return (c.H.actual - c.H.mu).values.astype(float), (c.S.actual - c.S.mu).values.astype(float), float(c.E)


# ---------------------------------------------------------------------------------------------------------- labels
def pool(z):
    z = np.clip(np.asarray(z, float), -CAP, CAP)
    m = len(z)
    t = z.mean() / z.std(ddof=1) * np.sqrt(m)
    loo = (z.sum() - z) / np.sqrt(m - 1)
    Z = z.sum() / np.sqrt(m)
    return {"m": m, "Z": float(Z), "t": float(t), "loo_min": float(loo.min()), "loo_max": float(loo.max()),
            "recurs": bool(Z >= 1.96 and loo.min() >= 1.64 and t >= 1.83), "reverses": bool(Z <= -1.96 and loo.max() <= -1.64 and t <= -1.83)}


def label(past, now, run):
    """past: {cycle: evaluate()'s entry}; now: 2026's."""
    p, z = pool([x[run]["z"] for x in past.values()]), now[run]["z"]
    if p["recurs"]:
        return ("standing fault" if z > 0 else "recurs, but not in 2026"), p
    if p["reverses"]:
        return "reverses", p
    for r, name in (("nat", "the national miss again"), ("mean", "the House's leftover error again")):
        sh = now["share_" + r]
        if now["free"]["z"] >= 1 and sh is not None and sh >= 0.5 and abs(now[r]["z"]) < 1.64:
            return name, p
    above = all((z, now[run]["sds"]) > (x[run]["z"], x[run]["sds"]) for x in past.values())
    if z >= 1.96 and above and p["Z"] < 1:
        return "particular to 2026", p
    if abs(z) < 1.64 and abs(p["Z"]) < 1:
        return "within chance", p
    return "cannot tell", p


# ---------------------------------------------------------------------------------------------------------- comparisons
def brier(x, v, a):
    return float(((x["p_" + v] - (a > 0)) ** 2).mean())


def comparisons(c):
    H, S, eH, eS = c.H, c.S, *real(c)[:2]
    pol = (H.n_polls > 0).values
    d = {}
    for ch, x, e, shift in (("house", H, eH, c.g * c.E), ("senate", S, eS, c.sS / c.sH * c.E)):
        dl = (x["mu_" + BA] - x["mu_" + V]).values
        a = x.actual.values
        gap = lambda a: brier(x, BA, a) - brier(x, V, a)  # noqa: E731
        d["brier_" + ch] = {"d": gap(a), "national_error_out": gap(a - shift), "mean_error_out": gap(a - e.mean())}
        d["sq_" + ch] = {"d": float(((e - dl) ** 2).mean() - (e ** 2).mean()), "shift_size": float((dl ** 2).mean()), "national_error": float(-2 * dl.mean() * shift),
                         "rest_of_mean_error": float(-2 * dl.mean() * (e.mean() - shift)), "pattern": float(-2 * np.mean((dl - dl.mean()) * (e - e.mean())))}
        d["fundamentals_brier_" + ch] = {"d": brier(x, PO, a) - brier(x, V, a)}
    d["forecast_over_prior"] = {"d": float(rms((H.actual - H.prior).values[pol]) - rms(eH[pol])), "n": int(pol.sum())}
    d["blend_over_polls"] = {"d": abs(c.nat[V]["E_polls"]) - abs(c.E)}
    d["order_over_lean"] = {"d": float(stats.kendalltau(S.mu, S.actual).statistic - stats.kendalltau(S.lean, S.actual).statistic), "n": len(S)}
    return d


COMPARE = {"brier_house": (2, "the bias-adjusted version scores worse, House Brier"), "sq_house": (2, "the same, House squared error"),
           "brier_senate": (2, "the same, Senate Brier"), "sq_senate": (2, "the same, Senate squared error"),
           "forecast_over_prior": (9, "district polls improve on the prior"), "blend_over_polls": (10, "the fundamentals improve the national margin"),
           "fundamentals_brier_house": (14, "polls and fundamentals beat polls only, House Brier"),
           "fundamentals_brier_senate": (14, "polls and fundamentals beat polls only, Senate Brier"),
           "order_over_lean": (14, "the forecast orders Senate races better than lean")}


def verdict(d):
    d = np.asarray(d, float)
    m, t, need = len(d), float(d.mean() / d.std(ddof=1) * np.sqrt(len(d))), int(np.ceil(0.8 * len(d)))
    v = "recurs" if (d > 0).sum() >= need and t >= 1.83 else "reversed" if (d < 0).sum() >= need and t <= -1.83 else "cannot tell"
    return {"cycles": m, "positive": int((d > 0).sum()), "mean": float(d.mean()), "t": t, "verdict": v}


# ---------------------------------------------------------------------------------------------------------- the leftover error
def leftover_regression(cs, now, polled):
    def c_of(c):
        e = real(c)[0]
        return float((e if polled else e[c.H.n_polls.values == 0]).mean() - c.g * c.E)
    X = np.column_stack([np.ones(len(cs)), [c.G for c in cs], [c.E for c in cs]])
    y = np.array([c_of(c) for c in cs])
    b, n, k = np.linalg.lstsq(X, y, rcond=None)[0], *X.shape
    s2 = float(((y - X @ b) ** 2).sum() / (n - k))
    Vb, q = s2 * np.linalg.inv(X.T @ X), stats.t.ppf(0.975, n - k)
    se = np.sqrt(np.diag(Vb))
    x0, w = np.array([1.0, now.G, now.E]), np.array([0, 1.0, -1.0])
    half = q * np.sqrt(s2 + x0 @ Vb @ x0)
    return {"c": {c.y: round(v, 3) for c, v in zip(cs, y)}, "sd_c": float(y.std(ddof=1)), "slope_G": float(b[1]), "ci95_G": [float(b[1] - q * se[1]), float(b[1] + q * se[1])],
            "slope_E": float(b[2]), "ci95_E": [float(b[2] - q * se[2]), float(b[2] + q * se[2])], "p_slopes_equal": float(2 * stats.t.sf(abs(w @ b) / np.sqrt(w @ Vb @ w), n - k)),
            "corr_G_E": float(np.corrcoef(X[:, 1], X[:, 2])[0, 1]), "c_2026": c_of(now), "predicted_2026": float(x0 @ b), "pi95_2026": [float(x0 @ b - half), float(x0 @ b + half)]}


def seats(c, rng):
    """Seats among the modelled races, with the national error fixed at the real one."""
    L, out = layers(c, rng, K), {}
    for ch, x, sh in (("house", c.allH, c.g * c.E), ("senate", c.allS, c.sS / c.sH * c.E)):
        w = ((x.mu.values + race_part(c, x, L, rng) + sh) > 0).sum(1)
        act = int((x.actual > 0).sum())
        out[ch] = {"actual": act, "mean": float(w.mean()), "p10": float(np.percentile(w, 10)), "p90": float(np.percentile(w, 90)), "u": pit(w, act)[0]}
    return out


def spread_steps(cs):
    """After the review of the results, December 21, 2026. The assumed district SD is fitted on fitted margins within 15
    points, and the contested set reaches further, so the realised SD is also given within 15 points. From 2016, when the
    whole five-cycle window is in house_history.csv: that fit's SD, the same with cycle effects and an incumbency term by
    cycle, and the last cycle's alone."""
    import statsmodels.formula.api as smf
    h, out = _HIST[_HIST.fit], {}
    sd = lambda d, f: (lambda m: float((d.margin - m.fittedvalues)[m.fittedvalues.abs() <= B.COMP].std()))(smf.ols(f, d).fit())  # noqa: E731
    for c in cs:
        u = c.allH[(c.allH.n_polls == 0) & (c.allH.mu.abs() <= B.COMP)]
        o = {"assumed": float(c.allH.sd_race[c.allH.n_polls == 0].mean()), "realised": float((u.actual - u.mu).std())}
        if c.y >= 2016:
            w = h[h.year.isin(range(c.y - 10, c.y, 2))]
            o |= {"window": sd(w, "margin ~ lean2 + nat + inc"), "window_with_cycle_effects": sd(w, "margin ~ lean2 + C(year) + inc:C(year)"),
                  "last_cycle": sd(w[w.year == c.y - 2], "margin ~ lean2 + inc")}
        out[c.y] = o
    t = pd.DataFrame(out).T
    late = t[t.index >= 2016]
    return {"by_cycle": out, "realised_over_assumed": {"2006-2014": float((t.realised / t.assumed)[t.index < 2016].mean()), "2016-2026": float((late.realised / late.assumed).mean())},
            "2016-2026": {"cycle_effects_over_assumed": float((late.window_with_cycle_effects / late.assumed).mean()), "last_cycle_over_assumed": float((late.last_cycle / late.assumed).mean()),
                          "realised_over_last_cycle": float((late.realised / late.last_cycle).mean())}}


def slope_without_one(cs):
    """The regression of the leftover error on G and E, leaving out each cycle: the slope on E and its 95% interval."""
    c_ = np.array([real(c)[0].mean() - c.g * c.E for c in cs])
    X, out = np.column_stack([np.ones(len(cs)), [c.G for c in cs], [c.E for c in cs]]), {}
    for i, c in enumerate(cs):
        x, y = np.delete(X, i, 0), np.delete(c_, i)
        b = np.linalg.lstsq(x, y, rcond=None)[0]
        n = len(y) - 3
        half = stats.t.ppf(0.975, n) * np.sqrt(((y - x @ b) ** 2).sum() / n * np.linalg.inv(x.T @ x)[2, 2])
        out[c.y] = [float(b[2]), float(b[2] - half), float(b[2] + half)]
    return out


def after_the_fact(cs):
    """Not in the agreed rules: added on December 21, 2026 after the scores were read, to see whether two standing faults
    are fitted values that lag behind a trend. Decides no label.
    spread     SD of the error in unpolled contested districts, beside the SD assumed and the cycle before's own SD
    incumbents how much worse incumbents did for their own party than open seats, by whether the miss ran against them"""
    out, before = {}, None
    for c in cs:
        H, e = c.H, real(c)[0]
        s, un = (1.0 if e.mean() > 0 else -1.0), H.n_polls.values == 0
        X = np.column_stack([np.ones(len(H)), (H.inc == -s).astype(float), (H.inc == s).astype(float), H.lean])
        b = np.linalg.lstsq(X, s * e, rcond=None)[0]
        sd = float(e[un].std(ddof=1))
        out[c.y] = {"unpolled_sd": sd, "assumed_sd": float(H.sd_race.values[un].mean()), "sd_cycle_before": before, "incumbent_premium_assumed": c.premium,
                    "worse_if_miss_against": float(b[1]), "worse_if_miss_for": float(-b[2])}
        before = sd
    t = pd.DataFrame(out).T
    k = [y for y in out if out[y]["sd_cycle_before"]]
    return {"by_cycle": out, "mean_ratio_to_assumed": float((t.unpolled_sd / t.assumed_sd)[k].mean()), "mean_ratio_to_cycle_before": float((t.unpolled_sd / t.sd_cycle_before)[k].astype(float).mean()),
            "ratio_cycles": k, "spread_same_districts": spread_steps(cs), "leftover_slope_without_one_cycle": slope_without_one(cs[:-1]),
            "senate_leftover": {c.y: float(real(c)[1].mean() - c.sS / c.sH * c.E) for c in cs}, "mean_2006_2024": {c: float(t[c][PAST].mean()) for c in ("worse_if_miss_against", "worse_if_miss_for")}}


def independents():
    """Lesson 5: the three closest earlier races, plain 21-day averages against the result (independent less Republican)."""
    r = pd.read_csv(latest("538_github", "raw_polls.csv"), low_memory=False)
    out = []
    for y, st, rep in ((2014, "KS", "Roberts"), (2022, "UT", "Lee")):
        x = r[(r.cycle == y) & (r.location == st) & (r.type_simple == "Sen-G") & (r.time_to_election <= B.LATE_DAYS)].drop_duplicates(["poll_id"])
        first = x.cand1_name.str.contains(rep)
        m = lambda a, b: 100 * (a - b) / (a + b)  # noqa: E731
        pm = np.where(first, m(x.cand2_pct, x.cand1_pct), m(x.cand1_pct, x.cand2_pct))
        am = np.where(first, m(x.cand2_actual, x.cand1_actual), m(x.cand1_actual, x.cand2_actual))
        out.append({"race": f"{y} {st}", "polls": len(x), "poll_average": float(pm.mean()), "result": float(am[0])})
    p = pd.read_csv(latest("538_wayback", "senate_polls_historical.csv"), low_memory=False)
    p = p[(p.cycle == 2024) & (p.state == "Nebraska")]
    p = p[p.question_id.isin(p[p.candidate_name.str.contains("Osborn")].question_id)]
    days = (B.ELECTION[2024] - pd.to_datetime(p.end_date, format="%m/%d/%y")).dt.days
    p = p[days.between(0, B.LATE_DAYS)]
    o, f = (p[p.candidate_name.str.contains(n)].drop_duplicates("poll_id").set_index("poll_id").pct for n in ("Osborn", "Fischer"))
    pm = (100 * (o - f) / (o + f)).dropna()
    m = pd.read_csv(latest("medsl", "1976-2024-senate-state.tab"), low_memory=False)
    m = m[(m.year == 2024) & (m.state_po == "NE") & ~m.special.astype(str).str.lower().eq("true")].groupby("candidate").candidatevotes.sum()
    vo, vf = m[m.index.str.contains("OSBORN")].sum(), m[m.index.str.contains("FISCHER")].sum()
    out.append({"race": "2024 NE", "polls": len(pm), "poll_average": float(pm.mean()), "result": float(100 * (vo - vf) / (vo + vf))})
    return out


# ---------------------------------------------------------------------------------------------------------- checks
def checks(cs, n_fake=60, k=2000):
    """No real result is scored here. (1) The simulation gives back each race's committed win probability. (2) On results
    drawn from the forecast itself, every score is standard normal in every run."""
    rng, worst = np.random.default_rng(SEED + 1), 0.0
    for c in cs:
        L = layers(c, rng, 40000)
        for x, sc in ((c.allH, c.g * c.sH), (c.allS, c.sS)):
            for i in range(0, len(x), 100):
                y = x.iloc[i:i + 100]
                p = ((y.mu.values + race_part(c, y, L, rng) + (sc * L.z)[:, None]) > 0).mean(0)
                worst = max(worst, float(np.abs(p - y.p_dem.values).max()))
    print(f"largest gap from a committed win probability: {worst:.4f}")
    assert worst < 0.02
    zs = {}
    for c in cs:
        for _ in range(n_fake):
            L = layers(c, rng, 1)
            E = float(c.sH * L.z[0])
            eH, eS = (race_part(c, x, L, rng)[0] + sc * L.z[0] for x, sc in ((c.H, c.g * c.sH), (c.S, c.sS)))
            for j, o in evaluate(c, eH, eS, E, rng, k).items():
                for r in ("free", "nat", "mean"):
                    if FAULTS[j][2] == "nat" and r == "mean":
                        continue
                    zs.setdefault((j, r), []).append(o[r]["z"])
    out = {}
    for (j, r), z in zs.items():
        z = np.array(z)
        out[f"{j}/{r}"] = {"n": len(z), "mean": float(z.mean()), "sd": float(z.std()), "share_above_1.96": float((z >= 1.96).mean())}
    t = pd.DataFrame(out).T
    print(t.round(3).to_string())
    return {"largest_gap_win_probability": worst, "scores_on_simulated_results": out}


def main(check_only):
    global _RAW, _PAR, _JS, _HIST, _LEAN
    _RAW, _PAR, _JS = pd.read_csv(B.OUT / "backtest_asof_races.csv"), pd.read_csv(B.OUT / "backtest_asof_params.csv").set_index("cycle"), F._j(B.OUT / "backtest_asof.json")
    _HIST = B.house_history_universe()
    _LEAN = pd.read_csv(F.INTERIM / "state_presidential_history.csv").set_index(["year", "state"]).lean_2p
    cs = [cycle(y) for y in PAST]
    ck = checks(cs)
    if check_only:
        return
    now = cycle(2026)
    pub = published(now)
    ev = {c.y: evaluate(c, *real(c), np.random.default_rng(SEED + c.y)) for c in cs + [now]}
    ev2 = {c.y: evaluate(c, *real(c), np.random.default_rng(SEED + 10000 + c.y), second=True) for c in cs + [now]}
    evp = evaluate(pub, *real(pub), np.random.default_rng(SEED + 20000))
    faults = {}
    for j, (lesson, main_, run, ch, claim) in FAULTS.items():
        past = {y: ev[y][j] for y in PAST if j in ev[y]}
        lab, p = label(past, ev[2026][j], run)
        o = {"lesson": lesson, "decides": main_, "claim": claim, "run": run, "label": lab, "pooled": p, "label_first": lab,
             "midterms_Z": pool([past[y][run]["z"] for y in MID if y in past])["Z"], "seen_in_pilot": j in PILOT}
        o["pools_disagree"] = bool(np.sign(o["midterms_Z"]) != np.sign(p["Z"]))
        if lesson in SECOND:
            l2, p2 = label({y: ev2[y][j] for y in past}, ev2[2026][j], run)
            o["second_reference"] = {"label": l2, "pooled": p2, "z_2026": ev2[2026][j][run]["z"], "z_by_cycle": {y: ev2[y][j][run]["z"] for y in past}}
            if l2 != lab:
                o["label"], o["depends_on"] = "cannot tell", "lesson 8 (race spread) or lesson 7 (state error), which the second reference changes"
        zp = evp[j][run]["z"]
        o["published"] = {"T": evp[j]["T"], "z": zp, "flag": bool(np.sign(zp) != np.sign(ev[2026][j][run]["z"]) or abs(zp - ev[2026][j][run]["z"]) > 1)}
        if o["published"]["flag"] and o["label"] in ("the national miss again", "the House's leftover error again", "particular to 2026", "within chance"):
            o["label"] = "cannot tell"
        o["T_by_cycle"], o["z_by_cycle"] = {y: x["T"] for y, x in past.items()}, {y: x[run]["z"] for y, x in past.items()}
        o["2026"] = ev[2026][j]
        faults[j] = o
    cmp_ = {c.y: comparisons(c) for c in cs + [now]}
    comps = {}
    for j, (lesson, claim) in COMPARE.items():
        d = [cmp_[y][j]["d"] for y in PAST]
        o = {"lesson": lesson, "claim": claim, **verdict(d), "d_2026": cmp_[2026][j]["d"], "midterms": verdict([cmp_[y][j]["d"] for y in MID]), "seen_in_pilot": j in PILOT,
             "by_cycle": {y: cmp_[y][j] for y in PAST + [2026]}}
        if j.endswith("senate") and lesson == 2:
            o["from_2012"] = verdict([cmp_[y][j]["d"] for y in PAST if y >= 2012])
        comps[j] = o
    b = cmp_[2026]["brier_house"]
    share = 1 - b["national_error_out"] / b["d"] if b["d"] > 0 else None
    two = comps["brier_house"]["verdict"]
    lesson2 = {"share_removed_by_national_error": share, "share_removed_by_mean_error": 1 - b["mean_error_out"] / b["d"] if b["d"] > 0 else None,
               "label": "standing fault" if two == "recurs" else "the national miss again" if share is not None and share >= 0.5 else two}
    res = {"about": "SC-7: the 2026 findings on 2006 to 2024 and on 2026 in the as-of harness. Built after the election; rules in src/postmortem/README.md",
           "rule": {"draws": K, "seed": SEED, "cap": CAP, "min_races": MIN_RACES, "cycles": PAST, "midterms": MID, "state_shock_second_reference": STATE_SD}, "checks": ck,
           "cycles": {c.y: {"G": c.G, "E": c.E, "national_margin": c.margin, "g": c.g, "contested_house": len(c.H), "polled": int((c.H.n_polls > 0).sum()), "contested_senate": len(c.S),
                            "mean_error_house": float(real(c)[0].mean()), "mean_error_senate": float(real(c)[1].mean()),
                            "E_over_sd": {v: c.nat[v]["E"] / c.nat[v]["sd"] for v in B.VARIANTS}} for c in cs + [now]},
           "published_2026": {"contested_house": len(pub.H), "polled": int((pub.H.n_polls > 0).sum()), "contested_senate": len(pub.S), "E": pub.E, "mean_error_house": float(real(pub)[0].mean())},
           "faults": faults, "comparisons": comps, "lesson_2": lesson2,
           "leftover_regression": {"all_contested": leftover_regression(cs, now, True), "unpolled": leftover_regression(cs, now, False)},
           "seats_given_national_error": {c.y: seats(c, np.random.default_rng(SEED + 30000 + c.y)) for c in cs + [now]}, "independents": independents(),
           "after_the_fact": after_the_fact(cs + [now])}
    F.write("cross_cycle.json", res)
    print("\nFAULTS")
    print(pd.DataFrame([{"lesson": o["lesson"], "finding": ("* " if o["decides"] else "  ") + j, "Z": o["pooled"]["Z"], "t": o["pooled"]["t"], "Z mid": o["midterms_Z"],
                         "z26 free": o["2026"]["free"]["z"], "z26 nat": o["2026"]["nat"]["z"], "z26 mean": o["2026"]["mean"]["z"], "share nat": o["2026"]["share_nat"], "share mean": o["2026"]["share_mean"],
                         "publ z": o["published"]["z"], "first": o["label_first"], "2nd ref": o.get("second_reference", {}).get("label", ""), "LABEL": o["label"]} for j, o in faults.items()]).round(2).to_string(index=False))
    print("\nz by cycle")
    print(pd.DataFrame({j: o["z_by_cycle"] for j, o in faults.items()}).T.round(1).to_string())
    print("\nCOMPARISONS")
    print(pd.DataFrame([{"lesson": o["lesson"], "comparison": j, "positive": o["positive"], "mean": o["mean"], "t": o["t"], "2026": o["d_2026"], "verdict": o["verdict"]} for j, o in comps.items()]).round(4).to_string(index=False))
    print("lesson 2:", lesson2)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pd.set_option("display.width", 260)
        main(ap.parse_args().check)
