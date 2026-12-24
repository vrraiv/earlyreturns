"""2026 through the as-of harness (work plan SC-7, the part of CM-1 left to build): the House and Senate forecast that
backtest_asof.py would have made for 2026, every parameter fitted on 1998 to 2024, from the polls and candidates known
on November 3, 2026. BACKTEST.md, "2026 in the harness", gives the rules.

  polls       the frozen VoteHub snapshot plus the frozen supplement, polls ending in the final 21 days, one version
              per poll (likely voters first), equal weights. A poll counts as sponsored where VoteHub flags it
              for a party, which is how the harness reads 538's flag in earlier cycles.
  generic     the published average, D+9.0 (GV-4's rule: the snapshot holds one generic-ballot poll that late).
  Senate      races between one Democrat and one Republican: Idaho, Nebraska and South Dakota (no Democrat) and
              Montana (three-way) are left out, as the harness leaves such races out of earlier cycles. An appointed
              senator does not count as an incumbent.
  House       districts with one Democrat and one Republican, on the 2026 lines and Cook PVI; a seat with one major
              party is fixed. California's 6th (a special case in the published forecast) and Alaska (an independent as
              main challenger) are left out. A district decided in ranked-choice rounds is dropped at scoring, as the
              parser behind house_history.csv drops one.

Run:  python src/model/backtest_2026.py            the forecast only: reads no result, prints it beside the published one
      python src/model/backtest_2026.py --score    attaches the settled margins and writes data/processed/backtest_asof_2026*
      python src/model/backtest_2026.py --design final [--score]    the model after steps A to C beside the original one, at five seeds, on the original's
                                                   competitive races (BACKTEST.md, "2026, once") -> data/processed/backtest_asof_2026_final*
"""
import argparse
import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest_asof as B  # noqa: E402
from pollavg import lastname  # noqa: E402

ROOT, Y = B.ROOT, 2026
SUPPLEMENT = ROOT / "data/supplement/polls_supplement.json"
APPOINTED = {"FL", "OH", "SC"}                 # Moody, Husted and Graham: appointed, not elected, to the seat
NO_DEMOCRAT_OR_THREE_WAY = {"ID", "NE", "SD", "MT"}
LEFT_OUT = {"AK"}
POP_RANK = {"lv": 0, "v": 0, "rv": 1, "a": 2}
SEED = Y * 10
FINAL = dict(HOUSE_DESIGN="repaired", HOUSE_POLL_WEIGHT="fitted", HOUSE_TERMS=("par",), SENATE_PREMIUM="window4", HOUSE_WIDE=("plain",), HOUSE_SPREAD="three", HOUSE_LAYERS=("region",))


def snapshot():
    d = json.loads(B.VOTEHUB_2026.read_text(encoding="utf-8"))
    key = lambda x: ((x.get("pollster") or "").lower(), x["poll_type"], x.get("subject"), x.get("seat_name"), x["end_date"])  # noqa: E731
    have = {key(x) for x in d}
    return d + [x for x in json.loads(SUPPLEMENT.read_text(encoding="utf-8"))["polls"] if key(x) not in have]


def senate_races():
    f = pd.read_csv(ROOT / "data/final/senate_polls_fundamentals.csv")
    f = f[~f.state.isin(NO_DEMOCRAT_OR_THREE_WAY)]
    assert (f.dside == "D").all() and not f.state.duplicated().any()
    lean = pd.read_csv(ROOT / "data/interim/state_presidential_history.csv").set_index(["year", "state"]).lean_2p
    # the published file's incumbency (+2, -2 or 0 points), without the appointed senators
    inc = np.where(f.state.isin(APPOINTED), 0, np.sign(f.prior_inc)).astype(int)
    return pd.DataFrame({"cycle": Y, "state": f.state.values, "special": f.special.values, "dem": f.dem.values, "rep": f.rep.values, "actual": np.nan,
                         "inc": inc, "lean": [lean[(B.prior_pres(Y), s)] for s in f.state], "key": f.state.values, "race_key": f.race_key.values})


def house_races():
    f = pd.read_csv(ROOT / "data/final/house_polls_fundamentals.csv")
    f = f[~f.state.isin(LEFT_OUT) & f.special_case.isna()]      # California's 6th: a Democrat against an ex-Republican independent
    two = (f.n_dem == 1) & (f.n_rep == 1)
    inc = np.where(f.inc_running & (f.inc_party == "D"), 1, np.where(f.inc_running & (f.inc_party == "R"), -1, 0))
    return pd.DataFrame({"year": Y, "state": f.state.values, "district": f.district.values, "pvi": f.pvi.values, "lean2": 2 * f.pvi.values, "inc": inc,
                         "margin": np.nan, "actual": np.nan, "fit": False, "modeled": two.values, "at_large": f.district.values == 0,
                         "fixed": np.where((f.n_dem > 0) & (f.n_rep == 0), "D", np.where((f.n_rep > 0) & (f.n_dem == 0), "R", None)),
                         "key": f.state.values + "-" + f.district.astype(str).values, "source": "2026", "race_key": f.race_key.values,
                         "dem": f.dem_cand.values, "rep": f.rep_cand.values})


def polls(sen, hou):
    """The late 2026 polls in load_polls()'s shape, matched to a race by both candidates' last names."""
    state = {v: k for k, v in B.STATE_ABBR.items()}
    names = {("us-senator", f"2026 {state[r.state]}"): (r.key, lastname(r.dem), lastname(r.rep)) for r in sen.itertuples()}
    names |= {("us-representative", f"{r.state}-{max(r.district, 1):02d}"): (r.state + "-1" if r.at_large else r.key, lastname(r.dem), lastname(r.rep))
              for r in hou[hou.modeled].itertuples()}
    rows = []
    for x in snapshot():
        t = x["poll_type"]
        k = names.get((t, x.get("subject") if t == "us-senator" else x.get("seat_name")))
        days = (B.ELECTION_2026 - pd.Timestamp(x["end_date"])).days
        if k is None or not 0 <= days <= B.LATE_DAYS:
            continue
        a = {lastname(y["choice"]): y["pct"] for y in x["answers"]}
        if k[1] not in a or k[2] not in a:
            print("  not matched to both nominees:", x.get("subject"), x["pollster"], [y["choice"] for y in x["answers"]])
            continue
        side = (x.get("partisan") or "").upper()
        rows.append({"cycle": Y, "type_simple": "Sen-G" if t == "us-senator" else "House-G", "location": k[0], "ukey": k[0] if t == "us-senator" else None,
                     "pollster": x["pollster"], "partisan": side if side in ("DEM", "REP") else np.nan, "poll2": 100 * (a[k[1]] - a[k[2]]) / (a[k[1]] + a[k[2]]),
                     "start": x.get("start_date"), "end": x["end_date"], "rank": POP_RANK.get((x.get("population") or "").lower(), 3)})
    d = pd.DataFrame(rows).sort_values("rank", kind="stable").drop_duplicates(["type_simple", "location", "pollster", "start", "end"]).drop(columns=["rank", "start", "end"])
    g = pd.DataFrame([{"cycle": Y, "type_simple": "House-G-US", "location": "US", "pollster": "published average", "partisan": np.nan, "poll2": B.generic_2026("final")[0]}])
    return pd.concat([d, g], ignore_index=True).assign(scored=True, late=True, gov_fb=False, source="votehub", act2=np.nan)


def results(sen, hou):
    """The scorecard's settled margins, by race, with the harness's own exclusions: a Senate race whose top two are not
    a Democrat and a Republican, or with a second candidate of either party at 5%; a district where candidates of
    neither major party took 15%, or one decided in ranked-choice rounds. Returns what it dropped; prints nothing."""
    S, H = (pd.read_csv(ROOT / f"data/scorecard/margins_{c}.csv").set_index("race_key") for c in ("senate", "house"))
    sen, hou, C = sen.copy(), hou.copy(), pd.read_csv(ROOT / "data/scorecard/candidates_senate.csv")
    sen["actual"] = sen.race_key.map(S.margin.where(S.settled.astype(bool)))
    C["side"] = np.where(C.party.str.startswith("Democratic"), "D", np.where(C.party.str.startswith("Republican"), "R", "O"))
    C = C[C.race_key.isin(sen.race_key)].sort_values("votes_first", ascending=False)
    two = C.groupby("race_key").side.apply(lambda x: set(x.head(2)) == {"D", "R"})
    share = C.votes_first / C.groupby("race_key").votes_first.transform("sum")
    second = C[(C.side != "O") & (C.groupby(["race_key", "side"]).cumcount() >= 1) & (share >= 0.05)].race_key
    bad = ~sen.race_key.map(two).eq(True) | sen.race_key.isin(second)
    hou["actual"] = hou.race_key.map(H.margin.where(H.settled.astype(bool))).where(hou.modeled)
    assert (hou.race_key[hou.modeled].map(H.total) > 0).all()
    other = hou.race_key.map(100 * (1 - (H.d_votes_all + H.r_votes_all) / H.total))
    big, rcv = hou.modeled & (other >= 15), hou.modeled & (hou.race_key.map(H.n_rounds) > 1)
    dropped = {"senate, not one Democrat against one Republican": list(sen.key[bad]), "senate, not settled": list(sen.key[~bad & sen.actual.isna()]),
               "house, other candidates at 15% or more": list(hou.key[big]), "house, ranked-choice rounds": list(hou.key[rcv & ~big]),
               "house, not settled": list(hou.key[hou.modeled & ~big & ~rcv & hou.actual.isna()])}
    return sen[~bad & sen.actual.notna()].reset_index(drop=True), hou[~big & ~rcv & (hou.actual.notna() | ~hou.modeled)].reset_index(drop=True), dropped


def forecast(sen, hou):
    """backtest_asof's own fit and forecast. The fit drops HELD_OUT. What is fitted to polls ends in 2022, since
    load_polls() carries no result for its 2024 polls."""
    r = B.load_polls()
    sen_u, hh, fund = B.senate_universe(r), B.house_universe(B.jacobson_raw()), B.fundamentals_table()
    r = B.link_senate(r, sen_u)
    hh["nat"] = hh.year.map(pd.read_csv(ROOT / "data/interim/house_national_vote.csv").set_index("year").two_party_margin_D)
    p = B.fit_params(r, sen_u, hh, fund, sorted(int(c) for c in r.cycle.unique()))
    assert Y not in p["train_cycles"] and Y not in set(hh.year)
    out = {v: B.forecast_cycle(Y, v, p, polls(sen, hou), sen, hou, fund, seed=SEED + i) for i, v in enumerate(B.VARIANTS)}
    return p, {v: o[0] for v, o in out.items()}, pd.concat([o[1] for o in out.values()], ignore_index=True)


def fitted(sen_u, r, fund, vote, design):
    """The as-of 2026 parameters of a design (backtest_asof's options)."""
    keep = {k: getattr(B, k) for k in FINAL}
    for k, v in design.items():
        setattr(B, k, v)
    try:
        jac = B.jacobson_raw()
        hh = B.house_universe(jac)
        hh["nat"] = hh.year.map(vote)
        hist = None
        if design:
            import house_terms as HT
            hist = HT.History(hh, jac, vote)
        p = B.fit_params(r, sen_u, hh, fund, sorted(int(c) for c in r.cycle.unique()), terms=(hist, Y))
        assert Y not in p["train_cycles"] and Y not in set(hh.year)
        return p, {k: getattr(B, k) for k in FINAL}
    finally:
        for k, v in keep.items():
            setattr(B, k, v)


def both(sen, hou, seeds=5, scored=False):
    """The original design and the final one on the same races, polls and seeds: polls and fundamentals."""
    r = B.load_polls()
    sen_u, fund = B.senate_universe(r), B.fundamentals_table()
    r, vote = B.link_senate(r, sen_u), pd.read_csv(ROOT / "data/interim/house_national_vote.csv").set_index("year").two_party_margin_D
    vote, now, out = vote[vote.index < Y], polls(sen, hou), {}
    v = "polls_fundamentals"
    for name, design in (("original", {}), ("final", FINAL)):
        p, opts = fitted(sen_u, r, fund, vote, design)
        keep = {k: getattr(B, k) for k in FINAL}
        for k, x in opts.items():
            setattr(B, k, x)
        try:
            runs = [B.forecast_cycle(Y, v, p, now, sen, hou, fund, seed=SEED + B.VARIANTS.index(v) + 1000 * k, seat_crps=scored) for k in range(seeds)]
        finally:
            for k, x in keep.items():
                setattr(B, k, x)
        t = runs[0][1].assign(**{f"{c}_s{k}": x[1][c].values for k, x in enumerate(runs[1:], 2) for c in ("p_dem", "q10", "q90")})
        out[name] = p, [x[0] for x in runs], t
    return out


def score_both(out):
    """Every score of "2026, once", averaged over the seeds, on the original's competitive races."""
    base, res = out["original"][2], {}
    for name, (p, runs, t) in out.items():
        assert (t.race.values == base.race.values).all()
        for ch in ("house", "senate"):
            k = (t.chamber == ch).values
            x = t[k & base.competitive.astype(bool).values]
            s = pd.DataFrame([B.score(x.assign(**{c: x[c + z] for c in ("p_dem", "q10", "q90")})) for z in ["", *(f"_s{i}" for i in range(2, len(runs) + 1))]]).mean()
            a = t[k]
            q = a[[c for c in a if c.startswith("p_dem")]].mean(axis=1)
            fav = a.mu > 0
            res.setdefault(name, {})[ch] = {**s.to_dict(), "winners_called": int(((x.mu > 0) == (x.actual > 0)).sum()), "margin_mse": float(((x.actual - x.mu) ** 2).mean()),
                                            "upsets_expected": float(q.where(~fav, 1 - q).sum()), "upsets_seen": int((fav != (a.actual > 0)).sum()),
                                            "seats": {q: float(np.mean([r[ch][q] for r in runs])) for q in ("seats_actual", "seats_mean", "seats_p10", "seats_p90", "seats_pit")}, "crps": float(np.mean([r[ch]["crps"]["total"] for r in runs]))}
    return res


def beside_published(p, res, races, sen, hou):
    """The harness's 2026 against the published forecast: expected margins and spreads only, no result."""
    keys = {("senate", k): r for k, r in zip(sen.key, sen.race_key)} | {("house", k): r for k, r in zip(hou.key, hou.race_key)}
    out = {}
    for v in B.VARIANTS:
        n, w = res[v]["national"], json.loads((ROOT / f"data/final/summary_{v}.json").read_text(encoding="utf-8"))["national"]
        out[v] = {"G": [n["G"], w["G_used"]], "sd_nat_house": [n["sd_nat"], w["sd_nat_house_used"]], "sd_nat_senate": [p["sd_nat_senate"], w["sd_nat_senate_used"]]}
        for ch in ("senate", "house"):
            t = races[(races.variant == v) & (races.chamber == ch)]
            f = pd.read_csv(ROOT / f"data/final/{ch}_{v}.csv").set_index("race_key").reindex([keys[(ch, k)] for k in t.race])
            d = t.mu.values - f.mu.values
            out[v][ch] = {"races": len(t), "polled": [int((t.n_polls > 0).sum()), int((f.n_polls > 0).sum())], "mean_gap": float(d.mean()), "rms_gap": B.rms(d),
                          "largest_gaps": {t.race.values[i]: round(float(d[i]), 1) for i in np.argsort(-np.abs(d))[:5]}, "corr": float(np.corrcoef(t.mu, f.mu)[0, 1]),
                          "mean_sd_race": [float(t.sd_race.mean()), float(f.sd_race.mean())]}
    return out


def main(score, design="original"):
    if B.jacobson_path() is None:          # before any result is read
        raise SystemExit(f"data/raw/jacobson/*/{B.JACOBSON} is needed: without it the fit differs from the committed earlier cycles")
    sen, hou, dropped = senate_races(), house_races(), None
    if score:
        sen, hou, dropped = results(sen, hou)
    if design == "final":
        out = both(sen, hou, scored=score)
        o, n = out["original"][2], out["final"][2]
        k = (o.chamber == "house").values
        print("House, final less original, expected margin: mean %.2f, RMS %.2f; mean spread %.2f -> %.2f" % ((n.mu - o.mu)[k].mean(), B.rms((n.mu - o.mu)[k]), o.sd_race[k].mean(), n.sd_race[k].mean()))
        for name, (p, runs, t) in out.items():
            print(name, {ch: [round(float(np.mean([r[ch][q] for r in runs])), 1) for q in ("seats_p10", "seats_mean", "seats_p90")] for ch in ("house", "senate")},
                  {q: round(p[q], 2) for q in ("h_sd_district", "h_sd_district_3", "h_sd_C", "h_sd_R", "h_sd_D", "s_premium", "h_poll_w") if q in p})
        if score:
            res = {"about": "2026, once: the original design and the model after steps A to C, scored on the original's competitive races (SC-6)", "dropped": dropped, "scores": score_both(out),
                   "params": {name: {k: v for k, v in p.items() if not k.startswith("_")} for name, (p, _, _) in out.items()}}
            (B.OUT / "backtest_asof_2026_final.json").write_text(json.dumps(res, indent=1, default=float))
            n.round(4).to_csv(B.OUT / "backtest_asof_2026_final_races.csv", index=False)
            print(json.dumps(res["scores"], indent=1, default=float))
        return
    p, res, races = forecast(sen, hou)
    cmp_ = beside_published(p, res, races, sen, hou)
    print(json.dumps({"parameters": {k: v for k, v in p.items() if isinstance(v, float)}, "harness_then_published": cmp_}, indent=1, default=float))
    if not score:
        return
    actual_nat = json.loads((ROOT / "data/scorecard/scorecard.json").read_text(encoding="utf-8"))["margins"]["national"]["house_vote_margin"]
    out = {"about": "2026 through the as-of harness (SC-7), built after the election", "actual_nat": actual_nat, "dropped": dropped,
           "params": {k: v for k, v in p.items() if not k.startswith("_")}, "forecast": res, "harness_then_published": cmp_,
           "scores": {v: {ch: {"all": B.score(t), "competitive": B.score(t[t.competitive.astype(bool)])} for ch, t in races[races.variant == v].groupby("chamber")} for v in B.VARIANTS}}
    text = json.dumps(out, indent=1, default=float)
    races.round(4).to_csv(B.OUT / "backtest_asof_2026_races.csv", index=False)
    (B.OUT / "backtest_asof_2026.json").write_text(text)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", action="store_true", help="attach the 2026 results and write the files (once the rules are agreed)")
    ap.add_argument("--design", choices=("original", "final"), default="original")
    a = ap.parse_args()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        main(a.score, a.design)
