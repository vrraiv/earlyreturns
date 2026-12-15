"""Score the frozen final forecast (data/final/) against 2026 results (data/scorecard/results_*.csv).

Reads only data/final/ and data/scorecard/; writes data/scorecard/scorecard.json. Never touches data/processed/.

Stage 1 (now): winner-based scores, provisional while races are pending.
  - Senate and House: Brier score and log loss per race, for the three published models and the two off-site pocket
    scenarios, on called races; which races each version got wrong; actual vs. expected Brier and upset counts.
  - Seat totals and control: the range the final total can still land in, and where that range sits in each version's
    simulated seat distribution. Not graded as a point until every race is called.
Stage 2 (once vote counts exist): national polling miss, path-to-51 ordering grade, per-layer error diagnostics and
interval coverage. Not written yet.

Contested set: fixed from the frozen forecast alone, before any result is read: races where any of the three published
models gave the Democratic side between 2% and 98%. The same set is used for every version.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
FINAL = ROOT / "data" / "final"
SC = ROOT / "data" / "scorecard"
PUBLISHED = ["polls_only", "polls_fundamentals", "polls_fundamentals_biasadj"]
POCKET = ["pocket_senate_wide_shift", "pocket_full_historical_bias"]
VERSIONS = PUBLISHED + POCKET
LO, HI = 0.02, 0.98
NSIM = 40000
EPS = 0.5 / NSIM            # probabilities are shares of 40,000 simulations: clip at half a simulation for log loss
MULTI_CANDIDATE = {"MT"}    # as in forecast.py: the D side is the best non-Republican
SENATE_NOT_UP = {"R": 31, "D": 34}


def frozen(chamber, v):
    d = FINAL / "pocket" if v in POCKET else FINAL
    return pd.read_csv(d / f"{chamber}_{v}.csv")


def summary(v):
    d = FINAL / "pocket" if v in POCKET else FINAL
    return json.loads((d / f"summary_{v}.json").read_text())


def outcomes(chamber):
    """Frozen race list with each version's P(D side) and, where called, y = 1 if the D side won."""
    pcol = "p_dside" if chamber == "senate" else "p_dem"
    base = frozen(chamber, "polls_fundamentals")
    keep = ["race_key", "state", "pvi"] + (["special", "dem", "rep", "dside", "rating_cook"] if chamber == "senate"
                                           else ["district", "inc_party", "fixed", "dem_cand", "rep_cand"])
    df = base[keep].copy()
    for v in VERSIONS:
        f = frozen(chamber, v).set_index("race_key")
        df[v] = df.race_key.map(f[pcol])
        df[f"mu_{v}"] = df.race_key.map(f["mu"])
        df[f"sd_{v}"] = df.race_key.map(f["sd_race"])
    res = pd.read_csv(SC / f"results_{chamber}.csv").set_index("race_key")
    df["called"] = df.race_key.map(res.called).astype(bool)
    df["winner"] = df.race_key.map(res.winner_name).fillna("")
    df["winner_party"] = df.race_key.map(res.winner_party).fillna("")
    if chamber == "senate":
        y = np.where(df.state.isin(MULTI_CANDIDATE), df.winner_party != "R", df.winner_party == df.dside)
    else:
        y = df.winner_party == "D"
    df["y"] = np.where(df.called, y.astype(float), np.nan)
    pub = df[PUBLISHED]
    df["contested"] = ((pub > LO) & (pub < HI)).any(axis=1)
    if chamber == "house":
        df["contested"] &= df.fixed.isna()
    return df, {k: res[k].iloc[0] for k in ("revision", "page_modified", "snapshot")}


def scores(df, v):
    d = df[df.called]
    p, y = d[v].clip(EPS, 1 - EPS), d.y
    fav_lost = d[(d[v] > 0.5) != (d.y == 1)]
    return {"n": int(len(d)),
            "brier": float(((d[v] - y) ** 2).mean()) if len(d) else None,
            "brier_expected": float((d[v] * (1 - d[v])).mean()) if len(d) else None,   # if the version were calibrated
            "log_loss": float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()) if len(d) else None,
            "upsets": int(len(fav_lost)), "upsets_expected": float(np.minimum(d[v], 1 - d[v]).sum()),
            # direction matters more than the count: a shared national miss shows up as upsets all one way
            "upsets_to_d": int((fav_lost.y == 1).sum()), "upsets_to_r": int((fav_lost.y == 0).sum()),
            "upsets_to_d_expected": float(d.loc[d[v] < 0.5, v].sum()), "upsets_to_r_expected": float((1 - d.loc[d[v] > 0.5, v]).sum()),
            "misses": [{"race": r.race_key, "p_dside": round(float(r[v]), 4), "winner": r.winner,
                        "winner_party": r.winner_party} for _, r in fav_lost.iterrows()]}


def chamber_scores(df):
    out = {}
    for v in VERSIONS:
        out[v] = {"all": scores(df[df.fixed.isna()] if "fixed" in df else df, v), "contested": scores(df[df.contested], v)}
    return out


def seat_range(hist, lo, hi):
    h = np.array(hist, float)
    cdf = np.cumsum(h) / h.sum()
    below = float(cdf[lo - 1]) if lo > 0 else 0.0
    return {"lo": int(lo), "hi": int(hi), "p_at_or_below_hi": float(cdf[hi]), "p_below_lo": below,
            "p_in_range": float(cdf[hi] - below)}


def senate_seats(df):
    nonind = df.dside != "I"
    d_called = int(((df.y == 1) & nonind & df.called).sum())
    r_called = int(((df.y == 0) & df.called & ~(df.winner_party == "I")).sum())
    pend = df[~df.called]
    lo_d = SENATE_NOT_UP["D"] + d_called
    hi_d = lo_d + int((~pend.dside.eq("I")).sum())
    r_lo = SENATE_NOT_UP["R"] + r_called
    ctrl = "D" if lo_d >= 51 else "R" if r_lo >= 50 else None
    out = {"dem_seats_called": lo_d, "dem_seats_max": hi_d, "rep_seats_called": r_lo, "pending": pend.race_key.tolist(),
           "control_decided": ctrl, "versions": {}}
    for v in VERSIONS:
        s = summary(v)["senate"]
        p_ctrl = {"D": s["p_dem_control_without_osborn"], "R": s["p_rep_control"]}
        out["versions"][v] = {"mean": s["dem_seats_mean"], "p10": s["dem_seats_p10"], "p90": s["dem_seats_p90"],
                              "range": seat_range(s["hist"], lo_d, hi_d),
                              "p_control_outcome": p_ctrl.get(ctrl) if ctrl else None,
                              "log_loss_control": float(-np.log(max(p_ctrl[ctrl], EPS))) if ctrl else None}
    return out


def house_seats(df):
    # seats the forecast already treated as decided (one party on the ballot, or called before Nov 3) count as decided
    # even before Wikipedia ticks them
    fixed_d = ~df.called & df.fixed.eq("D")
    fixed_r = ~df.called & df.fixed.eq("R")
    d_called = int((df.called & (df.y == 1)).sum() + fixed_d.sum())
    r_called = int((df.called & (df.winner_party == "R")).sum() + fixed_r.sum())
    pend = df[~df.called & ~fixed_d & ~fixed_r]
    ctrl = "D" if d_called >= 218 else "R" if r_called >= 218 else None
    out = {"dem_seats_called": d_called, "rep_seats_called": r_called, "n_pending": int(len(pend)),
           "n_pending_contested": int(pend.contested.sum()), "control_decided": ctrl, "versions": {}}
    for v in VERSIONS:
        s = summary(v)["house"]
        p_ctrl = {"D": s["p_dem_majority"], "R": s["p_rep_majority"]}
        out["versions"][v] = {"mean": s["dem_seats_mean"], "p10": s["dem_seats_p10"], "p90": s["dem_seats_p90"],
                              "range": seat_range(s["hist"], d_called, d_called + len(pend)),
                              "p_control_outcome": p_ctrl.get(ctrl) if ctrl else None}
    return out


def races_table(df, chamber):
    cols = ["race_key", "contested", "called", "winner", "winner_party", "y"] + VERSIONS
    return json.loads(df[cols].to_json(orient="records"))


def poll_audit_summary(a):
    """The poll audit (src/model/poll_audit.py) trimmed for the page: totals, and only the races where something differs."""
    out = {"blocklist": a.get("blocklist", [])}
    for ch in ("senate", "house"):
        if ch not in a:
            continue
        c = a[ch]
        races = []
        for r in c["races"]:
            if not (r["missing"] or r["votehub_only"] or r["number_mismatch"]):
                continue
            wi = r["what_if"]
            races.append({"race": r["race_key"], "wikipedia_table": r["wikipedia_table"], "n_votehub": r["n_votehub"],
                          "n_wikipedia": r["n_wikipedia"], "missing": r["missing"], "votehub_only": r["votehub_only"],
                          "number_mismatch": r["number_mismatch"],
                          "what_if": {k: {v: {"mu": round(x["mu"], 2), "p": None if x["p"] is None else round(x["p"], 3)}
                                          for v, x in wi[k].items()} for k in wi}})
        out[ch] = {"asof_utc": c["asof_utc"], "window_start": c["window_start"], "totals": c["totals"], "races": races}
    return out


# The scorecard is final once every scored race is settled (the owner's rule, 2026-12-15): every race called, every
# Senate and contested House race counted and settled, every House race with a margin settled, and every House race with
# a count of some kind (so a race whose box was never read can't pass as done). A settled count is a certified official
# file, an official count held still, or a Wikipedia count held still with new evidence (a page edit or AP's matching
# total); count_sources says how many of each.
FINAL_RULE = ("final once every race is called, every Senate and contested House race is counted and settled, every "
              "House race with a margin is settled, and every House race has a count")


def still_open(sen, hou, comp):
    """What keeps the scorecard provisional under FINAL_RULE: a list of short reasons (empty = final)."""
    out = []
    for ch, df in (("senate", sen), ("house", hou)):
        pend = df.race_key[~df.called].tolist()
        if pend:
            out.append(f"{ch}: {len(pend)} uncalled ({', '.join(pend[:6])})")
    for k in ("senate", "house_contested"):
        c = comp[k]
        if not c["counted"] == c["settled"] == c["of"]:
            out.append(f"{k}: {c['settled']} of {c['of']} settled ({c['counted']} counted)")
    c = comp["house_all"]
    if c["settled"] != c["counted"]:
        out.append(f"house: {c['counted'] - c['settled']} races with a margin not yet settled")
    m = pd.read_csv(SC / "margins_house.csv")
    have = set(m.race_key[m.cand_sum.fillna(0) > 0])
    # an unopposed candidate some states leave off the ballot has no count to read (FL-10, Frost): one candidate listed
    res = pd.read_csv(SC / "results_house.csv")
    alone = set(res.race_key[res.candidates.fillna("").str.count(";").eq(0) & res.candidates.fillna("").ne("")])
    missing = sorted(set(hou.race_key) - have - alone)
    if missing:
        out.append(f"house: {len(missing)} races with no count at all ({', '.join(missing[:6])})")
    return out


def count_sources():
    """Settled counts by kind: certified official file, other official count, California SOS, Wikipedia confirmed by
    AP's total (accepted_changes.json confirmed_counts), other Wikipedia."""
    conf = {e["race_key"] for e in json.loads((SC / "accepted_changes.json").read_text(encoding="utf-8")).get("confirmed_counts", [])} \
        if (SC / "accepted_changes.json").exists() else set()
    out = {}
    for ch in ("senate", "house"):
        m = pd.read_csv(SC / f"margins_{ch}.csv")
        m = m[m.settled.fillna(False).astype(bool)]
        src = m.source.astype(str)
        cert = m["certified"].astype(str).str.lower().eq("true") if "certified" in m else pd.Series(False, index=m.index)
        kind = pd.Series("wikipedia", index=m.index)
        kind[src.str.startswith("official")] = "official"
        kind[src.str.startswith("official") & cert] = "official, certified"
        kind[src.eq("ca_sos")] = "California SOS"
        kind[src.eq("wikipedia") & m.race_key.isin(conf)] = "wikipedia, matched to AP"
        out[ch] = {k: int(v) for k, v in kind.value_counts().items()}
    return out


def main():
    sen, prov_s = outcomes("senate")
    hou, prov_h = outcomes("house")
    out = {"stage": "winners only (provisional: races are still being called and counted)",
           "provisional": True,   # until FINAL_RULE holds (still_open returns nothing)
           "sources": {"senate": prov_s, "house": prov_h},
           "contested_rule": f"any published model gave the D side between {LO:.0%} and {HI:.0%} (fixed from data/final/)",
           "senate": {"scores": chamber_scores(sen), "seats": senate_seats(sen), "races": races_table(sen, "senate")},
           "house": {"scores": chamber_scores(hou), "seats": house_seats(hou), "races": races_table(hou, "house")}}
    if (SC / "official_senate.csv").exists():
        o = pd.read_csv(SC / "official_senate.csv")
        cols = [c for c in ["race_key", "status", "source", "url", "as_of", "reporting", "complete", "margin", "wiki_margin"] if c in o]
        out["official_senate"] = json.loads(o[cols].to_json(orient="records"))
    if (SC / "official_house.csv").exists():
        o = pd.read_csv(SC / "official_house.csv")
        # per state: districts with an official count, and why the rest have none
        out["official_house"] = [{"state": st, "source": next((s for s in g.get("source", pd.Series(dtype=object)).dropna()), None),
                                  "url": next((s for s in g.get("url", pd.Series(dtype=object)).dropna()), None),
                                  "ok": int((g.status == "ok").sum()), "of": int(len(g)),
                                  "not_ok": sorted({"the state's results file couldn't be fetched or read yet"
                                                    if re.match(r"(fetch failed|error)", x) else x for x in g.status[g.status != "ok"]})}
                                 for st, g in o.groupby("state", sort=False)]
    if (SC / "poll_audit.json").exists():
        out["poll_audit"] = poll_audit_summary(json.loads((SC / "poll_audit.json").read_text()))
    if (SC / "margins_senate.csv").exists() and (SC / "margins_house.csv").exists():
        import scorecard_margins as SM
        out["margins"] = SM.stage2(sen, hou)
        out["stage"] = "winners and vote counts (provisional: counting continues)"
        open_items = still_open(sen, hou, out["margins"]["completeness"])
        out["final_rule"] = FINAL_RULE
        out["open_items"] = open_items
        out["count_sources"] = count_sources()
        if not open_items:
            out["provisional"] = False
            out["stage"] = "final: every race called and every scored count settled"
    (SC / "scorecard.json").write_text(json.dumps(out, indent=1, default=float))
    report(out, sen, hou)
    if "margins" in out:
        SM.report(out["margins"])


def report(out, sen, hou):
    for ch, df in (("senate", sen), ("house", hou)):
        c = out[ch]
        n_cont = int(df.contested.sum())
        print(f"\n===== {ch.upper()}  ({int(df.called.sum())} of {len(df)} called; contested {int((df.contested & df.called).sum())} of {n_cont} called)")
        print(f"{'version':30s} {'set':10s} {'n':>4s} {'Brier':>7s} {'(exp.)':>7s} {'logloss':>8s} {'upsets':>7s} {'(exp.)':>7s}"
              f" {'->D':>4s} {'(exp.)':>7s} {'->R':>4s} {'(exp.)':>7s}")
        for v in VERSIONS:
            for k in ("contested", "all"):
                s = c["scores"][v][k]
                if s["n"]:
                    print(f"{v:30s} {k:10s} {s['n']:4d} {s['brier']:7.4f} {s['brier_expected']:7.4f} {s['log_loss']:8.4f} "
                          f"{s['upsets']:7d} {s['upsets_expected']:7.2f} {s['upsets_to_d']:4d} {s['upsets_to_d_expected']:7.2f}"
                          f" {s['upsets_to_r']:4d} {s['upsets_to_r_expected']:7.2f}")
        for v in PUBLISHED:
            ms = c["scores"][v]["contested"]["misses"]
            print(f"  misses {v}: " + (", ".join(f"{m['race'].split('|')[1]}{'-' + m['race'].split('|')[3] if ch == 'house' else ''}"
                                                 f" (p {m['p_dside']:.2f}, {m['winner_party']} won)" for m in ms) or "none"))
        seats = c["seats"]
        print(f"  seats: {json.dumps({k: v for k, v in seats.items() if k != 'versions'})}")
        for v, s in seats["versions"].items():
            r = s["range"]
            print(f"   {v:30s} mean {s['mean']:.1f} (80% {s['p10']:.0f}-{s['p90']:.0f})  final total in [{r['lo']}, {r['hi']}]: "
                  f"P(in range) {r['p_in_range']:.3f}, P(below {r['lo']}) {r['p_below_lo']:.3f}; P(outcome control) {s['p_control_outcome']}")


if __name__ == "__main__":
    main()
