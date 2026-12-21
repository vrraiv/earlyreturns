"""SC-4: the figures the lessons list (LESSONS.md) quotes that no other committed file holds. Rules in README.md
("lessons_checks.py (SC-4)"), written on December 20, 2026 AFTER the figures had been seen in two reviews' scratch
computations, and agreed with the owner before this script was written. Describes; adopts nothing.

  gates            eight stored numbers this script must reproduce from its own frames before it writes anything
  independents     Senate races with an independent on the Democratic side; House races with one in the top two
  chamber_scale    each chamber's mean error per point of error on the national House margin, against the assumed scale
  house_shared     mean House error = g * E + c; the history of c; loading by lean; 2026 by lean band and by incumbency
  spread           realised residual RMS against the assumed race SD, and interval coverage, in four groups
  polled           forecast, plain poll average and prior in polled House districts and in Senate races with 2+ polls
  fundamentals     leave-one-out error of the fundamentals against the generic-ballot miss by cycle
  national_miss    the national miss over each version's SD, and against the 1998-2024 series of misses
  scoring          scored margins against party-total margins; official against Wikipedia counts; Louisiana's row
  poll_audit       the Senate poll audit's change in squared error, by race
  direction        Democratic wins against expected by probability band; ordering pairs for the forecast and for Cook
  outliers         does each finding rest on a few races? outlier_audit.py, about a minute (added December 21, 2026)
  scratch          the reviews' scratch figures beside this script's (a difference is reported, not tuned away)

Reads data/final/, data/scorecard/, data/postmortem/, data/interim/ and the frozen VoteHub snapshot. No simulation and
no import of forecast.py. Writes data/postmortem/lessons_checks.json (built after the election).

    python src/postmortem/lessons_checks.py
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frozen as F  # noqa: E402
import outlier_audit  # noqa: E402

V = "polls_fundamentals"
TOL = 1e-6
SNAPSHOT = F.ROOT / "data" / "raw" / "votehub" / "2026-11-03" / "polls.json"
HOUSE_WINDOW = "2026-07-01"                      # the forecast's window for district polls
LEAN_CUT, LEAN_CUT_BESIDE = 20, (12, 30)         # lean = 2 x PVI; 20 chosen after the results, 12 and 30 beside it
LEAN_EDGES = [-80, -24, -16, -10, -4, 4, 16, 80]  # state_error.py's bands of lean toward the wave (2026: toward D)
BAND_PVI = (-12, -2)                             # R+12 to R+2, house_2026_breakdown.py's band
LEFT_OUT = ["2026|LA|H|3", "2026|LA|H|4", "2026|LA|H|5", "2026|LA|H|6", "2026|AK|H|0"]
SCORE_GAP, OFFICIAL_GAP = 5.0, 0.5               # both chosen after the results
P_EDGES = [0.0, 0.02, 0.10, 0.50, 0.90, 0.98, 1.0001]   # 2% and 98% are the contested rule's; 10% and 90% post hoc
COOK = {"Solid D": 3, "Safe D": 3, "Likely D": 2, "Lean D": 1, "Tilt D": 0.5, "Toss-up": 0, "Tossup": 0, "Tilt R": -0.5,
        "Lean R": -1, "Likely R": -2, "Solid R": -3, "Safe R": -3}   # as in scorecard_margins.py
INDEPENDENT_SENATE = ["ID", "NE", "SD"]          # checked against dside == "I" in the frozen table
THREE_WAY_SENATE = ["MT"]                        # forecast.py:86 MULTI_CANDIDATE: best non-Republican, raw polls, no prior


def rnd(x, k=4):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), k)


def rmse(x):
    return float(np.sqrt((np.asarray(x, float) ** 2).mean()))


def two_party(d, r):
    return 100 * (d - r) / (d + r)


def lastname(s):
    """As src/model/pollavg.py matches candidates to poll answers."""
    s = re.sub(r"\s+(Jr|Sr|III|II|IV)\.?\s*$", "", str(s)).replace(".", " ").strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s.split()[-1].lower() if s else ""


def half_width(level, sd):
    """Half-width of the central interval of the race-level error, as scorecard_margins.layers()."""
    return stats.t.ppf(1 - (1 - level) / 2, F.DF_T) * sd * F.T_SCALE


# ---------------------------------------------------------------------------------------------------------- frames
def frames():
    sc = F.scorecard()
    sf = F.races(V, "senate")
    sm = pd.read_csv(F.SCORECARD / "margins_senate.csv")   # unrounded; scorecard.json's copy is to two decimals
    sr = pd.DataFrame(sc["senate"]["races"]).set_index("race_key")
    sen = sf.merge(sm[["race_key", "margin", "settled", "dside_candidate"]], on="race_key", how="left")
    sen["actual"] = sen.margin.where(sen.settled.fillna(False).astype(bool))
    sen["contested"] = sen.race_key.map(sr.contested).astype(bool)
    sen["y"], sen["p"] = sen.race_key.map(sr.y), sen.race_key.map(sr[V])
    sen["lean"] = 2.0 * sen.pvi
    sen["err"] = sen.actual - sen.mu
    sen["err_poll"], sen["err_prior"] = sen.actual - sen.poll_avg, sen.actual - sen.prior
    sen["cook"] = sen.rating_cook.map(COOK)

    hf = F.races(V, "house")
    hm = pd.read_csv(F.SCORECARD / "margins_house.csv")
    hr = pd.DataFrame(sc["house"]["races"]).set_index("race_key")
    hou = hf.merge(hm[["race_key", "margin", "settled", "d_votes_all", "r_votes_all", "source", "certified",
                       "dside_candidate"]], on="race_key", how="left")
    hou["contested"] = hou.race_key.map(hr.contested).astype(bool)
    hou["y"], hou["p"] = hou.race_key.map(hr.y), hou.race_key.map(hr[V])
    hou["lean"] = 2.0 * hou.pvi
    hou["actual"] = hou.margin.where(hou.settled.fillna(False).astype(bool))
    hou["err"] = hou.actual - hou.mu
    hou["err_poll"], hou["err_prior"] = hou.actual - hou.poll_avg, hou.actual - hou.prior
    hou["unfixed"] = hou.fixed.isna()
    return sen, hou, sc


def audit_races():
    """The Senate poll audit, all 35 races (scorecard.json embeds only the races with a Wikipedia table)."""
    return F._j(F.SCORECARD / "poll_audit.json")["senate"]["races"]


def fundamentals_loo():
    """Leave-one-out error of each stored specification, and their weighted mean signed toward the Democrats."""
    spec = F._j(F.FINAL / "fundamentals.json")["all_1962_2022"]
    d = pd.read_csv(F.INTERIM / "fundamentals_dataset.csv")
    d = d[(d.year >= 1962) & (d.year <= 2022)]
    allv = sorted({v for t in spec["top"] for v in t["vars"]})
    d = d.dropna(subset=allv + ["outcome"]).reset_index(drop=True)
    wsum = sum(t["weight"] for t in spec["top"])
    err, loo = np.zeros(len(d)), []
    y = d.outcome.values.astype(float)
    for t in spec["top"]:
        X = np.column_stack([np.ones(len(d))] + [d[v].values.astype(float) for v in t["vars"]])
        e = np.zeros(len(d))
        for i in range(len(d)):
            k = np.arange(len(d)) != i
            e[i] = y[i] - X[i] @ np.linalg.lstsq(X[k], y[k], rcond=None)[0]
        loo.append({"vars": t["vars"], "loo_rmse": rmse(e), "stored": t["loo_rmse"]})
        err += t["weight"] / wsum * e
    d["fund_err_d"] = np.where(d.pres_party == "D", err, -err)   # outcome is the president's party's margin
    return d, loo, spec


def history():
    d = pd.read_csv(F.INTERIM / "house_history.csv")
    return d[d.contested].copy()


def loading(d):
    m = smf.ols("margin ~ lean2 + nat + inc", d).fit(cov_type="cluster", cov_kwds={"groups": d.year})
    return float(m.params["nat"]), float(m.bse["nat"])


def slope(df):
    res = stats.linregress(df.lean, df.err - df.err.mean())
    return float(res.slope), float(res.stderr)


def pairs(f, a):
    """Concordant, discordant and tied-in-the-forecast pairs, and the scorecard's share (a tie counts half)."""
    f, a = np.asarray(f, float), np.asarray(a, float)
    i, j = np.triu_indices(len(f), 1)
    da, df_ = np.sign(a[i] - a[j]), np.sign(f[i] - f[j])
    keep = da != 0
    conc, tied = int((df_[keep] == da[keep]).sum()), int((df_[keep] == 0).sum())
    n = int(keep.sum())
    return {"pairs": n, "concordant": conc, "discordant": n - conc - tied, "tied": tied,
            "share_right": (conc + 0.5 * tied) / n, "share_right_untied": conc / (n - tied)}


# ----------------------------------------------------------------------------------------------------------- gates
def gates(sen, hou, sc, loo, hist):
    M = sc["margins"]
    sc_ = sen[sen.contested & sen.actual.notna()]
    hc = hou[hou.contested & hou.actual.notna()]
    ha = hou[hou.unfixed & hou.actual.notna()]
    rows = []

    def gate(name, got, want, tol=TOL):
        ok = bool(abs(got - want) <= tol)
        rows.append({"gate": name, "script": float(got), "stored": float(want), "ok": ok})

    gate("mean error, Senate contested", sc_.err.mean(), M["errors"]["senate"][V]["contested"]["mean"])
    gate("mean error, House contested", hc.err.mean(), M["errors"]["house"][V]["contested"]["mean"])
    gate("mean error, House all not fixed", ha.err.mean(), M["errors"]["house"][V]["all"]["mean"])
    b, se = slope(sc_)
    gate("Senate slope on lean", b, M["layers"]["slope"]["senate"]["slope"])
    gate("Senate slope on lean, SE", se, M["layers"]["slope"]["senate"]["se"])
    for ch, d in (("senate", sc_), ("house", hc)):
        inside = ((d.err - d.err.mean()).abs() <= half_width(0.8, d.sd_race)).mean()
        gate(f"share inside 80%, {ch}", inside, M["layers"]["coverage"]["by_chamber_t_used"][ch])
    for g in M["by_polls"]["house"]["groups"]:
        x = hc[(hc.n_polls >= g["polls_min"]) & (hc.n_polls <= g["polls_max"])]
        st = g["versions"][V]
        gate(f"House {g['label']}: residual RMS", rmse(x.err - hc.err.mean()), st["rmse_after_national"])
        gate(f"House {g['label']}: forecast SD", rmse(x.sd_race), st["sd_forecast"])
    gate("Senate pairs right, forecast", pairs(sc_.mu, sc_.actual)["share_right"], M["ordering"]["contested"][V]["pairs_right"])
    ck = sc_[sc_.cook.notna()]
    gate("Senate pairs right, Cook", pairs(ck.cook, ck.actual)["share_right"], M["ordering"]["contested"]["baseline_cook"]["pairs_right"])
    act = sen.set_index("race_key").actual
    for k in ("as_frozen", "plus_probable_gaps"):
        e = [r["what_if"][k][V]["mu"] - act[r["race_key"]] for r in audit_races() if pd.notna(act.get(r["race_key"]))]
        gate(f"poll audit RMSE, {k}", rmse(e), M["poll_audit_scores"]["senate"][k]["rmse"])
    for t in loo:
        gate(f"fundamentals LOO RMSE, {'+'.join(t['vars'])}", t["loo_rmse"], t["stored"])
    gate("House national loading g", loading(hist)[0], F.G_NAT)
    bad = [r for r in rows if not r["ok"]]
    for r in rows:
        print(f"  gate {'ok  ' if r['ok'] else 'FAIL'} {r['gate']}: {r['script']:.6f} against {r['stored']:.6f}")
    if bad:
        sys.exit(f"{len(bad)} gate(s) failed; nothing written")
    return rows


# ---------------------------------------------------------------------------------------------------------- blocks
def independents(sen, hou):
    ind = sen[sen.dside == "I"]
    assert sorted(ind.state) == INDEPENDENT_SENATE, sorted(ind.state)
    c = sen[sen.contested & sen.actual.notna()]
    cd, ci = c[c.dside == "D"], c[c.dside == "I"]
    out = {"senate_races": [{"race": r.race_key, "candidate": r.dem, "prior": rnd(r.prior, 2), "poll_avg": rnd(r.poll_avg, 2),
                             "n_polls": int(r.n_polls), "poll_weight": rnd(r.poll_weight, 3), "mu": rnd(r.mu, 2),
                             "sd_race": rnd(r.sd_race, 2), "p": rnd(r.p), "actual": rnd(r.actual, 2), "error": rnd(r.err, 2),
                             "error_poll_avg": rnd(r.err_poll, 2), "error_prior": rnd(r.err_prior, 2),
                             "contested": bool(r.contested)} for r in ind.itertuples()],
           "senate_mean_error": {k: {"n": int(len(x)), "mean": rnd(x.err.mean()), "sd": rnd(x.err.std(ddof=1))}
                                 for k, x in (("contested", c), ("without_independents", cd), ("independents", ci))},
           "senate_negative_errors": c[c.err < 0].state.tolist(),
           "senate_slope_on_lean": {k: dict(zip(("slope", "se", "n"), (*map(rnd, slope(x)), int(len(x)))))
                                    for k, x in (("contested", c), ("without_independents", cd), ("without_idaho", c[c.state != "ID"]))}}
    # added December 20, 2026, after the third run: the three-way race the forecast handled by its own rule. It stays
    # inside "without_independents" above (its dside is D in the frozen table); no set defined in the rules changes.
    tw = c[c.state.isin(THREE_WAY_SENATE)]
    rest = cd[~cd.state.isin(THREE_WAY_SENATE)]
    out["senate_three_way"] = {"races": [{"race": r.race_key, "democratic_nominee": r.dem, "scored_against": r.dside_candidate,
                                          "prior": rnd(r.prior, 2), "poll_avg": rnd(r.poll_avg, 2), "n_polls": int(r.n_polls),
                                          "poll_weight": rnd(r.poll_weight, 3), "mu": rnd(r.mu, 2), "actual": rnd(r.actual, 2),
                                          "error": rnd(r.err, 2)} for r in tw.itertuples()],
                               "other_races": {"n": int(len(rest)), "mean": rnd(rest.err.mean()), "sd": rnd(rest.err.std(ddof=1))}}
    es = F._j(F.OUT / "error_split.json")["bias_pieces"]["senate"]
    rr = pd.DataFrame(es["races"])
    rr["dside"] = rr.race.map(sen.set_index("race_key").dside)
    rr["tilt_sq"], rr["tilt_brier"] = rr.d_sq.str[1], rr.d_brier.str[1]
    assert abs(rr.tilt_sq.mean() - es["steps"][2]["d_mse"]) < 1e-9
    out["lean_tilt"] = {k: {"n": int(len(x)), "sum_sq_change": rnd(x.tilt_sq.sum(), 2), "mse_change": rnd(x.tilt_sq.mean(), 3),
                            "brier_change": rnd(x.tilt_brier.mean(), 5)}
                        for k, x in (("contested", rr), ("without_independents", rr[rr.dside == "D"]), ("independents", rr[rr.dside == "I"]))}
    # House: party code I in the top two of the final count
    cand = pd.read_csv(F.SCORECARD / "candidates_house.csv")
    cand["v"] = cand.votes_final.fillna(cand.votes_first)
    cand = cand.sort_values(["race_key", "v"], ascending=[True, False])
    cand["rank"] = cand.groupby("race_key").cumcount() + 1
    cand["share"] = 100 * cand.v / cand.groupby("race_key").v.transform("sum")
    top = cand[(cand.party_code == "I") & (cand["rank"] <= 2)]
    hx = hou.set_index("race_key")
    out["house_races"] = [{"race": r.race_key, "independent": r.candidate, "share": rnd(r.share, 1), "rank": int(r.rank),
                           "mu": rnd(hx.mu[r.race_key], 2), "p_dem": rnd(hx.p[r.race_key]),
                           "fixed": None if pd.isna(hx.fixed[r.race_key]) else hx.fixed[r.race_key],
                           "scored_margin": rnd(hx.margin[r.race_key], 2), "scored_against": hx.dside_candidate[r.race_key]
                           if isinstance(hx.dside_candidate[r.race_key], str) else None,
                           "contested": bool(hx.contested[r.race_key])} for r in top.itertuples()]
    # Alaska: the polls the frozen snapshot held
    ak = hx.loc["2026|AK|H|0"]
    dn, rn, il = lastname(ak.dem_cand), lastname(ak.rep_cand), lastname(ak.ind_cand)
    polls = [x for x in json.loads(SNAPSHOT.read_text(encoding="utf-8"))
             if x["poll_type"] == "us-representative" and x.get("seat_name") == "AK-01" and x["end_date"] >= HOUSE_WINDOW]
    rows = []
    for x in sorted(polls, key=lambda x: x["end_date"]):
        ans = {lastname(a["choice"]): a["pct"] for a in x["answers"]}
        rows.append({"end": x["end_date"], "pollster": x["pollster"], "answers": {a["choice"]: a["pct"] for a in x["answers"]},
                     "matched_by_forecast": dn in ans and rn in ans, "names_independent": il in ans,
                     "independent_minus_republican": rnd(two_party(ans[il], ans[rn]), 2) if il in ans and rn in ans else None,
                     "head_to_head": set(ans) == {il, rn}})
    alla = hou[hou.unfixed & hou.actual.notna()]
    rank = int((alla.err.abs() > abs(ak.err)).sum()) + 1
    out["alaska"] = {"prior": rnd(ak.prior, 2), "poll_avg": rnd(ak.poll_avg, 2), "n_polls_frozen": int(ak.n_polls), "mu": rnd(ak.mu, 2),
                     "scored_margin": rnd(ak.margin, 2), "error": rnd(ak.err, 2), "abs_error_rank": rank, "of": int(len(alla)),
                     "polls_in_window": len(rows), "matched_by_forecast": sum(r["matched_by_forecast"] for r in rows),
                     "naming_independent": sum(r["names_independent"] for r in rows),
                     "head_to_head": sum(r["head_to_head"] for r in rows), "polls": rows}
    return out


def chamber_scale(sen, hou, sc):
    E = sc["margins"]["national"]["versions"][V]["G_error"]
    cp = F._j(F.OUT / "whatif_environment.json")["coupling"][V]
    c = sen[sen.contested & sen.actual.notna()]
    hc, ha = hou[hou.contested & hou.actual.notna()], hou[hou.unfixed & hou.actual.notna()]
    rows = {"senate_contested": c.err.mean(), "senate_without_independents": c[c.dside == "D"].err.mean(),
            "house_contested": hc.err.mean(), "house_all_not_fixed": ha.err.mean()}
    return {"E_national_house_margin": rnd(E), "assumed": {"senate_per_point": rnd(cp["senate_per_point"]), "house_per_point": rnd(cp["house_per_point"]),
                                                           "senate_over_house": rnd(cp["senate_over_house"])},
            "realised": {k: {"mean_error": rnd(v), "per_point_of_E": rnd(v / E)} for k, v in rows.items()},
            "senate_over_house_realised": {"with_independents": rnd(rows["senate_contested"] / rows["house_contested"]),
                                           "without_independents": rnd(rows["senate_without_independents"] / rows["house_contested"])}}


def clustered(formula, df):
    m = smf.ols(formula, df).fit(cov_type="cluster", cov_kwds={"groups": df.state})
    return {k: {"coef": rnd(m.params[k], 3), "se": rnd(m.bse[k], 3)} for k in m.params.index}


def house_shared(hou, sc, hist):
    E = sc["margins"]["national"]["versions"][V]["G_error"]
    g, sig_g = F.G_NAT, F.national(V)["sd_nat_house_used"]
    hs = F._j(F.FINAL / "house_structure.json")
    mr = np.array(list(hs["mean_resid_by_year"].values()), float)
    lb = np.array([r["bias_free"] for r in hs["loyo"]], float)
    sd_c = float(lb.std(ddof=1))
    shared = float(np.sqrt((g * sig_g) ** 2 + sd_c ** 2))
    hc, ha = hou[hou.contested & hou.actual.notna()], hou[hou.unfixed & hou.actual.notna()]
    out = {"g": rnd(g), "E": rnd(E), "g_times_E": rnd(g * E), "sd_national_used": rnd(sig_g), "z_E": rnd(E / sig_g, 3),
           "split": {k: {"n": int(len(x)), "mean_error": rnd(x.err.mean()), "c": rnd(x.err.mean() - g * E),
                         "z_as_drawn": rnd(x.err.mean() / (g * sig_g), 3), "z_with_c_drawn": rnd(x.err.mean() / shared, 3)}
                     for k, x in (("contested", hc), ("all_not_fixed", ha))},
           "history_c": {"cycles": int(len(mr)), "sd_in_sample": rnd(mr.std(ddof=1), 3), "sd_leave_one_year_out": rnd(sd_c, 3),
                         "in_sample": hs["mean_resid_by_year"], "leave_one_year_out": {str(r["year"]): r["bias_free"] for r in hs["loyo"]}},
           "sd_shared_as_drawn": rnd(g * sig_g, 3), "sd_shared_with_c": rnd(shared, 3)}
    load = {}
    for cut in (LEAN_CUT, *LEAN_CUT_BESIDE):
        lo, hi = hist[hist.lean2.abs() <= cut], hist[hist.lean2.abs() > cut]
        (bl, sl), (bh, sh) = loading(lo), loading(hi)
        load[f"cut_{cut}"] = {"at_or_below": {"n": int(len(lo)), "nat": rnd(bl, 3), "se": rnd(sl, 3)},
                              "above": {"n": int(len(hi)), "nat": rnd(bh, 3), "se": rnd(sh, 3)}}
    b, s = loading(hist)
    out["loading_by_lean"] = {"pooled": {"n": int(len(hist)), "nat": rnd(b, 3), "se": rnd(s, 3)}, "chosen_after_results": f"cut_{LEAN_CUT}", **load}
    t = ha[(ha.d_votes_all > 0) & (ha.r_votes_all > 0) & ~ha.race_key.isin(LEFT_OUT)].copy()
    t["dev"] = t.err - t.err.mean()
    t["band"] = pd.cut(t.lean, LEAN_EDGES).astype(str)
    bands = []
    for iv in pd.cut(t.lean, LEAN_EDGES).cat.categories:
        x = t[t.band == str(iv)]
        m = smf.ols("dev ~ 1", x).fit(cov_type="cluster", cov_kwds={"groups": x.state}) if x.state.nunique() > 1 else None
        bands.append({"lean": str(iv), "n": int(len(x)), "mean_dev": rnd(x.dev.mean(), 3), "se": rnd(m.bse["Intercept"], 3) if m is not None else None})
    out["by_lean_2026"] = {"n": int(len(t)), "mean_error": rnd(t.err.mean()), "left_out": LEFT_OUT, "bands": bands}
    t["inc_r"] = ((t.inc_party == "R") & t.inc_running).astype(float)
    t["inc_d"] = ((t.inc_party == "D") & t.inc_running).astype(float)
    band = hc[(hc.pvi >= BAND_PVI[0]) & (hc.pvi <= BAND_PVI[1])].copy()
    band["inc_r"] = ((band.inc_party == "R") & band.inc_running).astype(float)
    band["inc_d"] = ((band.inc_party == "D") & band.inc_running).astype(float)
    out["by_incumbency_2026"] = {"two_party_set": {"n": int(len(t)), "n_inc_r": int(t.inc_r.sum()), "n_inc_d": int(t.inc_d.sum()), **clustered("err ~ inc_r + inc_d", t)},
                                 "contested_R2_to_R12": {"n": int(len(band)), "n_inc_r": int(band.inc_r.sum()), "n_inc_d": int(band.inc_d.sum()),
                                                         **clustered("err ~ inc_r + inc_d", band)}}
    return out


def spread(sen, hou):
    c, hc = sen[sen.contested & sen.actual.notna()], hou[hou.contested & hou.actual.notna()]

    def row(x, centre):
        r = x.err - centre
        return {"n": int(len(x)), "centre": rnd(centre), "residual_rms": rnd(rmse(r), 3), "assumed_sd": rnd(rmse(x.sd_race), 3),
                "ratio": rnd(rmse(r) / rmse(x.sd_race), 3),
                "inside": {str(int(lv * 100)): rnd((r.abs() <= half_width(lv, x.sd_race)).mean(), 3) for lv in (0.5, 0.8, 0.95)}}

    cd = c[c.dside == "D"]
    return {"senate_without_independents": row(cd, c.err.mean()), "senate_without_independents_own_mean": row(cd, cd.err.mean()),
            "senate_independents": row(c[c.dside == "I"], c.err.mean()),
            "house_unpolled": row(hc[hc.n_polls == 0], hc.err.mean()), "house_polled": row(hc[hc.n_polls > 0], hc.err.mean())}


def polled(sen, hou):
    hc = hou[hou.contested & hou.actual.notna()]
    s2 = sen[(sen.n_polls >= 2) & sen.actual.notna()]

    def row(x):
        cols = {"forecast": ("err", "mu"), "poll_average": ("err_poll", "poll_avg"), "prior": ("err_prior", "prior")}
        return {"n": int(len(x)),
                **{k: {"rmse": rnd(rmse(x[e]), 3), "mean_error": rnd(x[e].mean(), 3), "sd_error": rnd(x[e].std(ddof=1), 3),
                       "winners_called": int((np.sign(x[m]) == np.sign(x.actual)).sum())} for k, (e, m) in cols.items()},
                "corr_poll_error_prior_error": rnd(x.err_poll.corr(x.err_prior), 3)}

    return {"house_1plus_polls": row(hc[hc.n_polls >= 1]), "house_2plus_polls": row(hc[hc.n_polls >= 2]),
            "senate_2plus_polls": row(s2), "senate_2plus_polls_without_independents": row(s2[s2.dside == "D"])}


def fundamentals(fd, loo, spec, sc):
    cal = pd.DataFrame(F._j(F.FINAL / "calibration.json")["House-G-US"]["cycles"])[["cycle", "mean"]]
    j = fd.merge(cal.rename(columns={"cycle": "year", "mean": "poll_miss"}), on="year")
    ni = F._j(F.FINAL / "national_inputs.json")
    w = ni["fund_weight_on_polls"]
    mt = j[j.midterm == 1]
    r_all = j.fund_err_d.corr(j.poll_miss)
    one_out = [j[j.year != y].fund_err_d.corr(j[j.year != y].poll_miss) for y in j.year]
    half = 1.96 / np.sqrt(len(j) - 3)                    # Fisher z
    actual = sc["margins"]["national"]["house_vote_margin"]
    return {"elections_fitted": int(len(fd)), "specifications": [{"vars": t["vars"], "loo_rmse": rnd(t["loo_rmse"], 3)} for t in loo],
            "cycles": int(len(j)), "corr": rnd(r_all, 3),
            "corr_interval_95": [rnd(np.tanh(np.arctanh(r_all) + k * half), 3) for k in (-1, 1)], "corr_leaving_one_cycle_out": [rnd(min(one_out), 3), rnd(max(one_out), 3)],
            "midterms": int(len(mt)), "corr_midterms": rnd(mt.fund_err_d.corr(mt.poll_miss), 3),
            "rmse": {"polls": rnd(rmse(j.poll_miss), 3), "fundamentals": rnd(rmse(j.fund_err_d), 3),
                     "blend": rnd(rmse(w * j.poll_miss + (1 - w) * j.fund_err_d), 3), "weight_on_polls": rnd(w, 3),
                     "blend_sd_assumed": rnd(ni["sd_nat_fund"], 3)},
            "by_cycle": [{"year": int(r.year), "fundamentals_error": rnd(r.fund_err_d, 2), "poll_miss": rnd(r.poll_miss, 2)} for r in j.itertuples()],
            "miss_2026": {"polls": rnd(actual - ni["G_polls"], 3), "fundamentals": rnd(actual - ni["fundamentals_margin_D"], 3),
                          "blend": rnd(actual - ni["G_fund"], 3)},
            "fundamentals_2026_by_spec": [{"vars": t["vars"], "pred_d_margin": rnd(-t["pred_2026"], 2)} for t in spec["top"]]}


def national_miss(sc):
    N = sc["margins"]["national"]["versions"]
    out = {"by_version": {v: {"G_error": rnd(N[v]["G_error"]), "sd_national_used": rnd(F.national(v)["sd_nat_house_used"]),
                              "z": rnd(N[v]["G_error"] / F.national(v)["sd_nat_house_used"], 3)} for v in F.VERSIONS}}
    ser = F._j(F.FINAL / "bias_confidence.json")["series_with_2024"]
    m = np.array([ser[k] for k in sorted(ser)], float)
    m26 = N["polls_only"]["polling_miss"]
    pred_sd = m.std(ddof=1) * np.sqrt(1 + 1 / len(m))
    t = (m26 - m.mean()) / pred_sd
    out["raw_series"] = {"cycles": int(len(m)), "mean": rnd(m.mean(), 3), "sd": rnd(m.std(ddof=1), 3), "predictive_sd": rnd(pred_sd, 3),
                         "miss_2026": rnd(m26, 3), "t": rnd(t, 3), "df": int(len(m) - 1), "p_two_sided": rnd(2 * stats.t.sf(abs(t), len(m) - 1), 4),
                         "zero_centred_rmse": rnd(F.national("polls_only")["sd_nat_polls"], 3),
                         "miss_over_zero_centred_rmse": rnd(m26 / F.national("polls_only")["sd_nat_polls"], 3)}
    return out


def scoring(hou, sc):
    h = hou[(hou.d_votes_all > 0) & (hou.r_votes_all > 0) & hou.margin.notna()].copy()
    h["party_total_margin"] = two_party(h.d_votes_all, h.r_votes_all)
    gap = h[(h.margin - h.party_total_margin).abs() > SCORE_GAP]
    o = pd.read_csv(F.SCORECARD / "official_house.csv")
    both = o[o.margin_diff_vs_wiki.notna()]
    off = both[both.margin_diff_vs_wiki.abs() > OFFICIAL_GAP]
    la = [s for s in F._j(F.OUT / "error_split.json")["clustering"]["runs"]["all_not_uncontested"]["states"] if s["state"] == "LA"]
    n_out = sum(s["outlier"] for s in F._j(F.OUT / "error_split.json")["clustering"]["runs"]["all_not_uncontested"]["states"])
    return {"scored_against_party_totals": [{"race": r.race_key, "scored_margin": rnd(r.margin, 2), "party_total_margin": rnd(r.party_total_margin, 2),
                                             "mu": rnd(r.mu, 2), "scored_against": r.dside_candidate if isinstance(r.dside_candidate, str) else None,
                                             "contested": bool(r.contested)} for r in gap.itertuples()],
            "official_against_wikipedia": {"compared": int(len(both)), "within": int((both.margin_diff_vs_wiki.abs() <= OFFICIAL_GAP).sum()),
                                           "exceptions": [{"race": r.race_key, "diff": rnd(r.margin_diff_vs_wiki, 2), "official_votes": rnd(r.cand_sum, 0),
                                                           "wikipedia_votes": rnd(r.wiki_cand_sum, 0)} for r in off.itertuples()]},
            "house_counts_certified": int(hou.certified.fillna(False).astype(bool).sum()), "house_count_sources": sc["count_sources"]["house"],
            "senate_official": {"states_tried": len(sc["official_senate"]), "scripted": sum(r["status"] == "ok" for r in sc["official_senate"])},
            "louisiana_in_clustering_all_races": la[0] if la else None, "outlier_states_all_races": int(n_out)}


def poll_audit(sen):
    act = sen.set_index("race_key").actual
    rows = []
    for r in audit_races():
        a = act.get(r["race_key"])
        if pd.isna(a):
            continue
        sq = {k: (a - r["what_if"][k][V]["mu"]) ** 2 for k in ("as_frozen", "plus_probable_gaps", "without_blocklisted")}
        rows.append({"race": r["race_key"], "n_votehub": r["n_votehub"], "n_wikipedia": r["n_wikipedia"], **sq,
                     "d_gaps": sq["plus_probable_gaps"] - sq["as_frozen"], "d_blocklist": sq["without_blocklisted"] - sq["as_frozen"]})
    a = pd.DataFrame(rows).sort_values("d_gaps")
    n, tot = len(a), a.d_gaps.sum()
    base = a.as_frozen.sum()
    top = a.head(4)
    return {"n": int(n), "sum_sq_change_with_gaps": rnd(tot, 1),
            "largest_four": [{"race": r.race, "change": rnd(r.d_gaps, 1), "share": rnd(r.d_gaps / tot, 3), "n_votehub": int(r.n_votehub),
                              "n_wikipedia": int(r.n_wikipedia)} for r in top.itertuples()],
            "largest_four_share": rnd(top.d_gaps.sum() / tot, 3), "gross_fall": rnd(a.d_gaps[a.d_gaps < 0].sum(), 1), "gross_rise": rnd(a.d_gaps[a.d_gaps > 0].sum(), 1),
            "largest_four_share_of_gross_fall": rnd(top.d_gaps.sum() / a.d_gaps[a.d_gaps < 0].sum(), 3),
            "rmse": {"as_frozen": rnd(np.sqrt(base / n), 3), "with_gaps": rnd(np.sqrt((base + tot) / n), 3),
                     "with_gaps_idaho_unchanged": rnd(np.sqrt((base + a[a.race != "2026|ID|S|regular"].d_gaps.sum()) / n), 3),
                     "without_blocklisted": rnd(np.sqrt((base + a.d_blocklist.sum()) / n), 3)},
            "mississippi_without_blocklisted": rnd(a[a.race == "2026|MS|S|regular"].d_blocklist.iloc[0], 1)}


def direction(sen, hou):
    out = {}
    # the House set is the races that were not fixed (chosen December 20, 2026, after the third run, which had counted
    # the 18 fixed seats: they have no forecast to be right or wrong)
    for ch, df in (("house", hou[hou.unfixed]), ("senate", sen)):
        d = df[df.y.notna() & df.p.notna()].copy()
        d["band"] = pd.cut(d.p, P_EDGES, right=False)
        out[ch] = {"n": int(len(d)),
                   "bands": [{"p_dem": f"{iv.left:.2f} to {min(iv.right, 1):.2f}", "n": int(len(x)), "dem_wins": int(x.y.sum()), "expected": rnd(x.p.sum(), 2)}
                             for iv, x in ((iv, d[d.band == iv]) for iv in d.band.cat.categories)],
                   "dem_favourites": {"n": int((d.p > 0.5).sum()), "won": int(d[d.p > 0.5].y.sum())},
                   "rep_favourites": {"n": int((d.p < 0.5).sum()), "won": int((1 - d[d.p < 0.5].y).sum())},
                   "at_or_beyond_2_and_98": {"n": int(((d.p < 0.02) | (d.p >= 0.98)).sum()),
                                             "right": int((((d.p >= 0.98) & (d.y == 1)) | ((d.p < 0.02) & (d.y == 0))).sum())}}
    c = sen[sen.contested & sen.actual.notna()]
    ck = c[c.cook.notna()]
    out["senate_ordering_contested"] = {"n": int(len(c)), "forecast": pairs(c.mu, c.actual), "cook": pairs(ck.cook, ck.actual),
                                        "lean": pairs(c.lean, c.actual),
                                        "tau_b": {"forecast": rnd(stats.kendalltau(c.mu, c.actual).statistic), "cook": rnd(stats.kendalltau(ck.cook, ck.actual).statistic),
                                                  "lean": rnd(stats.kendalltau(c.lean, c.actual).statistic)}}
    return out


# --------------------------------------------------------------------------------------------- scratch comparison
def scratch(R):
    """The figures the two reviews computed by hand on December 20, 2026, beside this script's. Sources: A = the second
    Claude agent's scratch script, N = the Neon review, M = this session. Differences are reported, not tuned away."""
    I, CS, H, S, P, Fd, N, SR, PA, D = (R[k] for k in ("independents", "chamber_scale", "house_shared", "spread", "polled",
                                                        "fundamentals", "national_miss", "scoring", "poll_audit", "direction"))
    la = {r["race"]: r for r in SR["scored_against_party_totals"]}
    band = {b["lean"]: b for b in H["by_lean_2026"]["bands"]}
    hb = {b["p_dem"]: b for b in D["house"]["bands"]}
    four = {r["race"].split("|")[1]: r["change"] for r in PA["largest_four"]}
    rows = [
        ("Senate mean error without the independents", "A", 6.06, I["senate_mean_error"]["without_independents"]["mean"]),
        ("  its SD", "A", 3.28, I["senate_mean_error"]["without_independents"]["sd"]),
        ("Senate mean error, the three independents", "A", -7.15, I["senate_mean_error"]["independents"]["mean"]),
        ("Senate slope without the independents", "A", 0.012, I["senate_slope_on_lean"]["without_independents"]["slope"]),
        ("Senate slope without Idaho", "A", 0.084, I["senate_slope_on_lean"]["without_idaho"]["slope"]),
        ("Tilt, squared-error change, all 27", "A", -76.4, I["lean_tilt"]["contested"]["sum_sq_change"]),
        ("Tilt, squared-error change, the three independents", "A", -56.2, I["lean_tilt"]["independents"]["sum_sq_change"]),
        ("Tilt, MSE change without the independents", "A", -0.84, I["lean_tilt"]["without_independents"]["mse_change"]),
        ("Tilt, Brier change without the independents", "A", 0.0056, I["lean_tilt"]["without_independents"]["brier_change"]),
        ("Alaska, error", "M", 21.1, I["alaska"]["error"]),
        ("Alaska, rank of absolute error", "M", 6, I["alaska"]["abs_error_rank"]),
        ("Alaska, polls naming both Begich and Hill alone", "M", 5, I["alaska"]["head_to_head"]),
        ("Senate per point of E, without the independents", "M", 1.24, CS["realised"]["senate_without_independents"]["per_point_of_E"]),
        ("House contested per point of E", "M", 1.31, CS["realised"]["house_contested"]["per_point_of_E"]),
        ("House all not fixed per point of E", "M", 1.09, CS["realised"]["house_all_not_fixed"]["per_point_of_E"]),
        ("Senate over House, without the independents", "A", 0.94, CS["senate_over_house_realised"]["without_independents"]),
        ("c, contested", "A", 2.60, H["split"]["contested"]["c"]),
        ("c, all not fixed", "A", 1.52, H["split"]["all_not_fixed"]["c"]),
        ("SD of c, in sample", "A", 1.73, H["history_c"]["sd_in_sample"]),
        ("SD of c, leave one year out", "A", 1.55, H["history_c"]["sd_leave_one_year_out"]),
        ("Shared House SD with c drawn", "A", 2.80, H["sd_shared_with_c"]),
        ("z of E alone", "A", 1.65, H["z_E"]),
        ("Loading, lean at or below 20", "N", 0.942, H["loading_by_lean"]["cut_20"]["at_or_below"]["nat"]),
        ("  its SE", "N", 0.093, H["loading_by_lean"]["cut_20"]["at_or_below"]["se"]),
        ("Loading, lean above 20", "N", 0.612, H["loading_by_lean"]["cut_20"]["above"]["nat"]),
        ("  its SE", "N", 0.052, H["loading_by_lean"]["cut_20"]["above"]["se"]),
        ("2026 by lean, districts in the set", "A", 411, H["by_lean_2026"]["n"]),
        ("2026 by lean, -4 to 4", "A", 1.69, band["(-4, 4]"]["mean_dev"]),
        ("2026 by lean, 4 to 16", "A", -2.07, band["(4, 16]"]["mean_dev"]),
        ("2026 by lean, 16 to 80", "A", -0.97, band["(16, 80]"]["mean_dev"]),
        ("Republican incumbents against open seats, two-party set", "A", 0.71, H["by_incumbency_2026"]["two_party_set"]["inc_r"]["coef"]),
        ("Democratic incumbents against open seats, two-party set", "A", -2.18, H["by_incumbency_2026"]["two_party_set"]["inc_d"]["coef"]),
        ("Republican incumbents against open seats, R+2 to R+12", "A", 1.74, H["by_incumbency_2026"]["contested_R2_to_R12"]["inc_r"]["coef"]),
        ("  its SE", "A", 0.99, H["by_incumbency_2026"]["contested_R2_to_R12"]["inc_r"]["se"]),
        ("Senate residual RMS without the independents, own mean", "A", 3.28, S["senate_without_independents_own_mean"]["residual_rms"]),
        ("  assumed SD", "A", 7.52, S["senate_without_independents_own_mean"]["assumed_sd"]),
        ("  share inside 80%", "A", 1.0, S["senate_without_independents_own_mean"]["inside"]["80"]),
        ("House unpolled, share inside 80%", "N", 0.897, S["house_unpolled"]["inside"]["80"]),
        ("House polled, share inside 50%", "N", 0.382, S["house_polled"]["inside"]["50"]),
        ("House polled, share inside 80%", "N", 0.818, S["house_polled"]["inside"]["80"]),
        ("House 1+ polls, RMSE forecast", "A", 9.18, P["house_1plus_polls"]["forecast"]["rmse"]),
        ("House 1+ polls, RMSE poll average", "A", 8.09, P["house_1plus_polls"]["poll_average"]["rmse"]),
        ("House 1+ polls, RMSE prior", "A", 10.87, P["house_1plus_polls"]["prior"]["rmse"]),
        ("House 1+ polls, corr of poll and prior errors", "A", 0.57, P["house_1plus_polls"]["corr_poll_error_prior_error"]),
        ("House 2+ polls, winners called by forecast", "A", 18, P["house_2plus_polls"]["forecast"]["winners_called"]),
        ("House 2+ polls, winners called by poll average", "A", 22, P["house_2plus_polls"]["poll_average"]["winners_called"]),
        ("House 2+ polls, winners called by prior", "A", 17, P["house_2plus_polls"]["prior"]["winners_called"]),
        ("Senate 2+ polls, RMSE forecast", "A", 6.31, P["senate_2plus_polls"]["forecast"]["rmse"]),
        ("Senate 2+ polls, RMSE poll average", "A", 6.38, P["senate_2plus_polls"]["poll_average"]["rmse"]),
        ("Fundamentals against polls, correlation", "N", 0.048, Fd["corr"]),
        ("  midterms", "N", -0.099, Fd["corr_midterms"]),
        ("  blend RMSE", "N", 3.06, Fd["rmse"]["blend"]),
        ("2026 miss against the 1998-2024 series, t", "N", 3.40, N["raw_series"]["t"]),
        ("  p", "N", 0.0048, N["raw_series"]["p_two_sided"]),
        ("2026 miss over the zero-centred RMSE", "N", 1.39, N["raw_series"]["miss_over_zero_centred_rmse"]),
        ("LA-3 scored margin", "A", -44.9, la.get("2026|LA|H|3", {}).get("scored_margin")),
        ("LA-3 party-total margin", "A", -25.5, la.get("2026|LA|H|3", {}).get("party_total_margin")),
        ("LA-4 scored margin", "A", -43.6, la.get("2026|LA|H|4", {}).get("scored_margin")),
        ("Official against Wikipedia, compared", "A", 115, SR["official_against_wikipedia"]["compared"]),
        ("  within 0.5", "A", 111, SR["official_against_wikipedia"]["within"]),
        ("House counts certified", "A", 49, SR["house_counts_certified"]),
        ("Senate states with a scripted source", "A", 8, SR["senate_official"]["scripted"]),
        ("Poll audit, total squared-error change", "A", -358, PA["sum_sq_change_with_gaps"]),
        ("  Idaho", "A", -139, four.get("ID")),
        ("  Louisiana", "A", -85, four.get("LA")),
        ("  Rhode Island", "A", -70, four.get("RI")),
        ("  Kentucky", "A", -61, four.get("KY")),
        ("  share of the four", "N", 0.994, PA["largest_four_share"]),
        ("  RMSE with Idaho unchanged", "A", 6.81, PA["rmse"]["with_gaps_idaho_unchanged"]),
        ("  Mississippi without the blocklisted polls", "A", 43.6, PA["mississippi_without_blocklisted"]),
        ("House 2% to 10%: races", "A", 71, hb["0.02 to 0.10"]["n"]),
        ("House 2% to 10%: Democratic wins", "A", 9, hb["0.02 to 0.10"]["dem_wins"]),
        ("House 2% to 10%: expected", "A", 3.4, hb["0.02 to 0.10"]["expected"]),
        ("Democratic favourites that won, House", "A", 235, D["house"]["dem_favourites"]["won"]),
        ("Races at or beyond 2% and 98% called right, both chambers", "N", 294, D["house"]["at_or_beyond_2_and_98"]["right"] + D["senate"]["at_or_beyond_2_and_98"]["right"]),
        ("Cook: concordant pairs", "N", 291, D["senate_ordering_contested"]["cook"]["concordant"]),
        ("Cook: discordant pairs", "N", 8, D["senate_ordering_contested"]["cook"]["discordant"]),
        ("Cook: tied pairs", "N", 52, D["senate_ordering_contested"]["cook"]["tied"]),
        ("Forecast: discordant pairs", "N", 23, D["senate_ordering_contested"]["forecast"]["discordant"]),
    ]
    out = []
    for label, src, was, now in rows:
        places = max(0, len(str(was).split(".")[1]) if "." in str(was) else 0)
        same = now is not None and round(float(now), places) == round(float(was), places)
        out.append({"figure": label.strip(), "source": src, "scratch": was, "script": now, "agrees_at_scratch_precision": bool(same)})
    return out


def main():
    sen, hou, sc = frames()
    assert not sc["provisional"], "the scorecard is not final"
    fd, loo, spec = fundamentals_loo()
    hist = history()
    print("gates:")
    G = gates(sen, hou, sc, loo, hist)
    R = {"question": "The figures the SC-4 lessons list quotes that no other committed file holds.",
         "built_after_election": True, "scorecard_stage": sc["stage"], "version": V,
         "rules": "src/postmortem/README.md, 'lessons_checks.py (SC-4)': written after the figures had been seen; not blind",
         "chosen_after_results": {"lean_cut": LEAN_CUT, "lean_cuts_beside": list(LEAN_CUT_BESIDE), "score_gap": SCORE_GAP,
                                  "official_gap": OFFICIAL_GAP, "probability_edges": [0.10, 0.90]},
         "gates": G,
         "independents": independents(sen, hou), "chamber_scale": chamber_scale(sen, hou, sc),
         "house_shared": house_shared(hou, sc, hist), "spread": spread(sen, hou), "polled": polled(sen, hou),
         "fundamentals": fundamentals(fd, loo, spec, sc), "national_miss": national_miss(sc), "scoring": scoring(hou, sc),
         "poll_audit": poll_audit(sen), "direction": direction(sen, hou)}
    print("outlier audit:")
    R["outliers"] = outlier_audit.run(sen, hou, sc, audit_races(), LEFT_OUT)
    R["scratch"] = scratch(R)
    diff = [r for r in R["scratch"] if not r["agrees_at_scratch_precision"]]
    print(f"scratch figures: {len(R['scratch'])} compared, {len(diff)} differ")
    for r in diff:
        print(f"  differs ({r['source']}): {r['figure']}: scratch {r['scratch']}, script {r['script']}")
    F.write("lessons_checks.json", R)


if __name__ == "__main__":
    main()
