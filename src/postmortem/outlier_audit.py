"""SC-4: does a scorecard finding rest on a few races? Run by lessons_checks.py; rule in README.md ("lessons_checks.py
(SC-4)", third addition). Each finding is a statistic whose sign carries the claim. It is FRAGILE if the sign reverses
on dropping at most 5% of the races, on leaving out any one state, or under a robust version; UNRESOLVED if the 95%
interval from redrawing states includes zero; otherwise it HOLDS. Describes; adopts nothing."""
import math

import numpy as np
import pandas as pd
from scipy import stats

import frozen as F

V, PO, BA = "polls_fundamentals", "polls_only", "polls_fundamentals_biasadj"
N_BOOT, SEED, DROP_SHARE = 2000, 20261221, 0.05
N_PERM = 4000
THREE = ["2026|CA|H|22", "2026|TX|H|15", "2026|TX|H|28"]     # the districts that prompted the audit


def rms(x):
    return float(np.sqrt((np.asarray(x, float) ** 2).mean()))


def mad(x):
    x = np.asarray(x, float)
    return 1.4826 * float(np.median(np.abs(x - np.median(x))))


def ols(d, cols):
    X = np.column_stack([np.ones(len(d))] + [d[c].values.astype(float) for c in cols])
    return np.linalg.lstsq(X, d.err.values.astype(float), rcond=None)[0]


def check(lesson, name, d, f, robust=None, rng=None):
    d = d.reset_index(drop=True)
    full, n = float(f(d)), len(d)
    s, limit = np.sign(full), math.ceil(DROP_SHARE * len(d))
    cur, dropped, k_flip = d, [], None
    for k in range(1, min(max(3 * limit, 8), n - 6) + 1):
        best, i = min((s * f(cur.drop(i)), i) for i in cur.index)
        dropped.append(cur.race_key[i])
        cur = cur.drop(i)
        if best <= 0:
            k_flip = k
            break
    states = d.state.unique()
    worst, worst_state = min((s * f(d[d.state != u]), u) for u in states)
    rows = {u: d.index[d.state == u].values for u in states}
    boot = [f(d.loc[np.concatenate([rows[u] for u in rng.choice(states, len(states))])]) for _ in range(N_BOOT)]
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    rob = None if robust is None else float(robust(d))
    why = [w for w, hit in (("races", k_flip is not None and k_flip <= limit), ("state", worst <= 0),
                            ("robust", rob is not None and np.sign(rob) != s)) if hit]
    verdict = "fragile" if why else "unresolved" if lo <= 0 <= hi else "holds"
    print(f"  {verdict:10s} lesson {lesson}: {name}" + (f" ({', '.join(why)})" if why else ""))
    return {"lesson": lesson, "finding": name, "verdict": verdict, "why": why, "n": n, "statistic": round(full, 4), "interval_95": [round(lo, 4), round(hi, 4)],
            "robust": None if rob is None else round(rob, 4), "races_to_reverse": k_flip, "races_tried": len(dropped), "limit": limit,
            "worst_state": worst_state, "without_worst_state": round(s * worst, 4), "most_influential": dropped[:4]}


def clustering_p(d, rng, m=N_PERM):
    """SC-3's between-state sum of squares within regions, residuals shuffled within region."""
    st, rg, x = pd.factorize(d.state)[0], pd.factorize(d.region)[0], d.resid.values
    ns, nr = np.bincount(st), np.bincount(rg)
    of = np.zeros(len(ns), int)
    of[st] = rg

    def stat(x):
        return (ns * (np.bincount(st, x) / ns - (np.bincount(rg, x) / nr)[of]) ** 2).sum()

    t, blocks, c = stat(x), [np.where(rg == k)[0] for k in range(len(nr))], 0
    for _ in range(m):
        y = x.copy()
        for b in blocks:
            y[b] = x[rng.permutation(b)]
        c += stat(y) >= t
    return round((1 + c) / (1 + m), 5)


def run(sen, hou, sc, audit, left_out):
    rng = np.random.default_rng(SEED)
    sen, hou = sen.copy(), hou.copy()
    for ch, d in (("senate", sen), ("house", hou)):
        r = pd.DataFrame(sc[ch]["races"]).set_index("race_key")
        for v in F.VERSIONS:
            d[f"b_{v}"] = (d.race_key.map(r[v]) - d.y) ** 2
            d[f"sq_{v}"] = (d.actual - d.race_key.map(F.races(v, ch).set_index("race_key").mu)) ** 2
    S = sen[sen.contested & sen.actual.notna()].copy()
    S1 = S[S.dside == "D"].copy()
    H = hou[hou.contested & hou.actual.notna()].copy()
    A = hou[hou.unfixed & hou.actual.notna()].copy()
    gE, m = F.G_NAT * sc["margins"]["national"]["versions"][V]["G_error"], H.err.mean()
    pol, unp = H[H.n_polls > 0], H[H.n_polls == 0]
    two = pol[pol.n_polls >= 2]
    H["upset_excess"] = ((H.p > 0.5) != (H.y == 1)).astype(float) - np.minimum(H.p, 1 - H.p)
    H["z"] = (H.err - m) / H.sd_race
    t_mid = 1.4826 * stats.t.ppf(0.75, F.DF_T) * F.T_SCALE      # MAD-based SD of a unit-SD draw from the assumed t
    out = []

    def add(*a, **k):
        out.append(check(*a, rng=rng, **k))

    def less(col, k):
        return (lambda d: d[col].mean() - k), (lambda d: d[col].median() - k)

    add(3, "the House missed toward Democrats", H, *less("err", 0))
    add(4, "the Senate missed toward Democrats", S, *less("err", 0))
    add(3, "the House missed by more than g E, contested", H, *less("err", gE))
    add(3, "the House missed by more than g E, all not fixed", A, *less("err", gE))
    for lab, s in (("all races", S), ("without independents", S1)):
        both = pd.concat([H.assign(house=1), s.assign(house=0)])
        add(4, f"the House missed by more than the Senate, {lab}", both, lambda d: d.err[d.house == 1].mean() - d.err[d.house == 0].mean(),
            lambda d: d.err[d.house == 1].median() - d.err[d.house == 0].median())
    for lab, d in (("House", H), ("Senate", S)):
        add(2, f"{lab} Brier: bias-adjusted worse than polls and fundamentals", d, lambda x: (x[f"b_{BA}"] - x[f"b_{V}"]).mean())
        add(2, f"{lab} squared error: bias-adjusted worse than polls and fundamentals", d, lambda x: (x[f"sq_{BA}"] - x[f"sq_{V}"]).mean(),
            lambda x: (x[f"sq_{BA}"] - x[f"sq_{V}"]).median())
        add(14, f"{lab} Brier: polls and fundamentals better than polls only", d, lambda x: (x[f"b_{PO}"] - x[f"b_{V}"]).mean())
    es = F._j(F.OUT / "error_split.json")
    R = pd.DataFrame(es["bias_pieces"]["senate"]["races"]).rename(columns={"race": "race_key"})
    R["state"] = R.race_key.str.split("|").str[1]
    for i, lab in enumerate(("environment in the prior", "lean term's tilt", "lean term's level")):
        for col, what in (("d_brier", "Brier"), ("d_sq", "squared error")):
            add(2, f"Senate, {lab}: change in {what}", R[["race_key", "state"]].assign(x=R[col].str[i]), lambda d: d.x.mean())
    add(6, "more House upsets than expected", H, lambda d: d.upset_excess.sum())
    T = A[(A.d_votes_all > 0) & (A.r_votes_all > 0) & ~A.race_key.isin(left_out)].copy()
    W = H[H.pvi.between(-12, -2)].copy()
    for d in (T, W):
        d["inc_r"] = ((d.inc_party == "R") & d.inc_running).astype(float)
        d["inc_d"] = ((d.inc_party == "D") & d.inc_running).astype(float)

    def against_open(col, i):
        return (lambda d: ols(d, ["inc_r", "inc_d"])[i]), (lambda d: d.err[d[col] == 1].median() - d.err[(d.inc_r == 0) & (d.inc_d == 0)].median())

    add(6, "Republican incumbents worse than open seats, R+2 to R+12", W, *against_open("inc_r", 1))
    add(6, "Republican incumbents worse than open seats, two-party districts", T, *against_open("inc_r", 1))
    add(6, "Democratic incumbents worse than open seats, two-party districts", T, *against_open("inc_d", 2))

    def width(centre):
        return (lambda d: math.log(rms(d.err - (d.err.mean() if centre is None else centre)) / rms(d.sd_race))), (lambda d: math.log(mad(d.err / d.sd_race) / t_mid))

    add(8, "spread too wide, Senate without independents", S1, *width(None))
    add(8, "spread too wide, unpolled districts", unp, *width(m))
    add(8, "spread too narrow, polled districts", pol, *width(m))
    add(8, "Senate error rises with lean, all contested", S, lambda d: ols(d, ["lean"])[1], lambda d: stats.theilslopes(d.err, d.lean).slope)
    add(8, "Senate error rises with lean, without independents", S1, lambda d: ols(d, ["lean"])[1], lambda d: stats.theilslopes(d.err, d.lean).slope)

    def worse(a, b):
        return (lambda d: rms(d[a]) - rms(d[b])), (lambda d: d[a].abs().median() - d[b].abs().median())

    add(9, "polled districts: the prior worse than the forecast", pol, *worse("err_prior", "err"))
    add(9, "polled districts: the forecast worse than the plain poll average", pol, *worse("err", "err_poll"))
    add(9, "two or more polls: the forecast worse than the plain poll average", two, *worse("err", "err_poll"))
    add(9, "the prior's error SD larger in polled districts", H, lambda d: d.err_prior[d.n_polls > 0].std() - d.err_prior[d.n_polls == 0].std(),
        lambda d: mad(d.err_prior[d.n_polls > 0]) - mad(d.err_prior[d.n_polls == 0]))
    add(9, "polled districts: poll and prior errors correlate", pol, lambda d: d.err_poll.corr(d.err_prior), lambda d: d.err_poll.corr(d.err_prior, method="spearman"))
    act = sen.set_index("race_key").actual
    Q = pd.DataFrame([{"race_key": r["race_key"], "x": (act[r["race_key"]] - r["what_if"]["as_frozen"][V]["mu"]) ** 2 - (act[r["race_key"]] - r["what_if"]["plus_probable_gaps"][V]["mu"]) ** 2} for r in audit])
    Q["state"] = Q.race_key.str.split("|").str[1]
    add(11, "a second poll source lowers Senate squared error", Q, lambda d: d.x.mean(), lambda d: d.x[d.x != 0].median())
    add(14, "Senate ordering: the forecast ahead of lean alone, tau-b", S, lambda d: stats.kendalltau(d.mu, d.actual).statistic - stats.kendalltau(d.lean, d.actual).statistic)

    L = sc["margins"]["layers"]
    H["region"] = H.state.map(F.STATE_REGION)
    H["resid"] = H.err - m - H.region.map({g: x["mean"] for g, x in L["region"]["by_region"].items()}) - L["slope"]["pooled"]["slope"] * H.lean
    top = H.resid.abs().sort_values().index[-math.ceil(DROP_SHARE * len(H)):]
    cluster = {"all": clustering_p(H, rng), f"without_{len(top)}_largest_residuals": clustering_p(H.drop(top), rng), "on_ranks": clustering_p(H.assign(resid=stats.rankdata(H.resid)), rng)}
    by_state = {u: clustering_p(H[H.state != u], rng) for u in H.state.unique()}
    cluster["highest_p_without_one_state"] = dict(zip(("state", "p"), max(by_state.items(), key=lambda kv: kv[1])))
    print("  clustering:", cluster)

    rest, prest = H[~H.race_key.isin(THREE)], pol[~pol.race_key.isin(THREE)]
    r = lambda x: round(float(x), 3)  # noqa: E731
    row = lambda d: {"n": len(d), "rmse": {k: r(rms(d[c])) for k, c in (("prior", "err_prior"), ("forecast", "err"), ("poll_average", "err_poll"))},  # noqa: E731
                     "winners_called": {k: int((np.sign(d[c]) == np.sign(d.actual)).sum()) for k, c in (("prior", "prior"), ("forecast", "mu"), ("poll_average", "poll_avg"))},
                     "prior_error_sd": r(d.err_prior.std()), "residual_rms": r(rms(d.err - m)), "assumed_sd": r(rms(d.sd_race))}
    three = {"races": [{"race": x.race_key, "n_polls": int(x.n_polls), "mu": r(x.mu), "actual": r(x.actual), "error": r(x.err), "count_source": x.source} for x in H[H.race_key.isin(THREE)].itertuples()],
             "share_of_house_residual_sq": r(((H.err - m)[H.race_key.isin(THREE)] ** 2).sum() / ((H.err - m) ** 2).sum()),
             "excess_kurtosis": {"contested": r(stats.kurtosis(H.z)), "without_the_three": r(stats.kurtosis(rest.z))},
             "polled": row(pol), "polled_without_the_three": row(prest),
             "prior_error_sd_unpolled": r(unp.err_prior.std()), "prior_error_mad_sd": {"polled": r(mad(pol.err_prior)), "unpolled": r(mad(unp.err_prior))},
             "unpolled_mean_error_beyond_gE": r(unp.err.mean() - gE)}
    mt = sen[(sen.n_polls >= 2) & sen.actual.notna() & (sen.dside == "D") & (sen.state != "MT")]
    x = sen[sen.state == "MT"].iloc[0]
    montana = {"error_prior": r(x.err_prior), "error_poll_avg": r(x.err_poll), "other_races_2plus_polls": {"n": len(mt), "mean_error_poll_avg": r(mt.err_poll.mean())}}
    counts = {v: sum(o["verdict"] == v for o in out) for v in ("holds", "fragile", "unresolved")}
    print("  verdicts:", counts)
    return {"rule": {"drop_share": DROP_SHARE, "bootstrap": N_BOOT, "seed": SEED, "resampled": "states"}, "counts": counts, "findings": out,
            "clustering_p": cluster, "three_districts": three, "montana": montana}
