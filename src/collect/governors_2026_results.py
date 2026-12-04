"""GV-5: the 2026 governor results, collected once after every state has certified.

The rules are fixed in BACKTEST.md, "The 2026 score (GV-5), fixed now", in the note added 2026-12-03:

  - the margin is defined as the training target is: Wikipedia's "2026 United States gubernatorial elections" page,
    parsed by governors.py (overview_rows, parse_candidates, outcome). It is two-party, the top Democrat against the
    top Republican, with fusion lines counted for their candidate and third candidates left out;
  - Rhode Island is Foulkes against Block, the independent the three-way rule named;
  - Alaska is the final ranked-choice round between Kreiss-Tomkins and the Republican left in it, from the "2026
    Alaska gubernatorial election" page. If he is out before the final round, the last round in which he and a
    Republican both remain, against the leading Republican. The first round is kept beside it;
  - a hand-kept table, data/raw/governors_2026/certification.csv, holds each state's certification date, a link to
    its official canvass and the certified votes of the two candidates scored. Each margin is checked against the
    certified one, and a gap of more than 0.5 points means the certified count is used.

Nothing here runs daily (it is not part of run_scorecard.py), so no uncertified 2026 governor number is committed.

Run:  python src/collect/governors_2026_results.py template   write the certification table to fill in; reads no result
      python src/collect/governors_2026_results.py selftest   the parsing on 2022 and 2024 and on a past Alaska
                                                              ranked-choice page; reads no 2026 governor result
      python src/collect/governors_2026_results.py collect    fetch both pages once and write
                                                              data/processed/governor_2026_results.csv; refuses until
                                                              every row of the certification table is complete
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, SESSION, fetch  # noqa: E402
from governors import INTERIM, get_page, outcome, overview_rows  # noqa: E402
from results import fold  # noqa: E402
from results_margins import WRITE_IN, candidate_rows, general_boxes, page_meta  # noqa: E402

OVERVIEW = "2026_United_States_gubernatorial_elections"
ALASKA = "2026_Alaska_gubernatorial_election"
REST = "https://en.wikipedia.org/api/rest_v1/page/html/{}"   # the page format results_margins reads (sections kept)
CERT = ROOT / "data/raw/governors_2026/certification.csv"
OUT = ROOT / "data/processed/governor_2026_results.csv"
CERT_TOL = 0.5          # points of two-party margin between Wikipedia and the certified count
CERT_COLS = ["state", "dem_cand", "opp_cand", "certified_date", "canvass_url", "dem_votes_certified", "opp_votes_certified", "note"]
OPPONENT = {"RI": "block"}          # the three-way rule's opponent (BACKTEST.md, GV-4): an independent, not the Republican
RCV_STATES = {"AK"}


def surname(s):
    """As pollavg.lastname: the key the 2026 inputs use for each nominee (lower case, no accents or suffixes)."""
    s = re.sub(r"\s+(Jr|Sr|III|II|IV)\.?\s*$", "", str(s)).replace(".", " ").strip()
    return fold(s).split()[-1] if s else ""


def margin_2p(d, r):
    return 100 * (d - r) / (d + r) if d + r > 0 else np.nan


def nominees():
    """The 36 races and their nominees as the forecast saw them (surnames), with the opponent each is scored against."""
    t = pd.read_csv(INTERIM / "governor_2026_inputs.csv")[["state", "dem", "rep"]]
    t["opp"] = [OPPONENT.get(s, r) for s, r in zip(t.state, t.rep)]
    assert len(t) == 36 and t.state.is_unique
    return t


# ---------------------------------------------------------------- the overview page
def overview_margin(cands, dem, opp=None, rep=None):
    """{dem_cand, opp_cand, dem_pct, opp_pct, margin} from one overview row's candidates [(name, code, party, pct)].

    With no named opponent this is governors.outcome() (top Democrat against top Republican), unchanged. The names
    must match the forecast's nominees by surname, or the race stops: a mismatch is reported, not guessed."""
    if opp is None:
        o = outcome(cands)
        if not o or not o.get("contested"):
            raise ValueError("no Democrat and Republican with vote shares")
        got = (surname(o["dem_cand"]), surname(o["rep_cand"]))
        if dem and got[0] != dem or rep and got[1] != rep:
            raise ValueError(f"top Democrat and Republican are {got}, the forecast's nominees ({dem}, {rep})")
        return {"dem_cand": o["dem_cand"], "opp_cand": o["rep_cand"], "dem_pct": o["d_pct"], "opp_pct": o["r_pct"], "margin": o["margin_2p"]}
    with_pct = [c for c in cands if c[3] is not None]
    d = [c for c in with_pct if surname(c[0]) == dem]
    x = [c for c in with_pct if surname(c[0]) == opp]
    if len(d) != 1 or len(x) != 1:
        raise ValueError(f"expected one {dem} and one {opp} with vote shares, found {len(d)} and {len(x)}")
    return {"dem_cand": d[0][0], "opp_cand": x[0][0], "dem_pct": d[0][3], "opp_pct": x[0][3], "margin": margin_2p(d[0][3], x[0][3])}


def overview_races(html, rev, year, races):
    """One row per race in `races` (state, dem, opp, rep) from an overview page; specials are left out."""
    rows = {r["state"]: r for r in overview_rows(html, year, rev) if not r["special"]}
    out = []
    for _, n in races.iterrows():
        r = rows.get(n.state)
        if r is None:
            raise ValueError(f"{n.state}: not on the {year} overview page")
        opp = n.opp if n.opp != n.rep else None
        out.append({"state": n.state, **overview_margin(json.loads(r["candidates"]), n.dem, opp, n.rep if opp is None else None),
                    "overview_revision": rev})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- ranked choice
def rcv_margin(rows, dem):
    """(final margin, round, opponent, first-round margin, first-round opponent) for the D candidate `dem` (surname)
    from one ranked-choice box's rows (results_margins.parse_box). The final round is the last in which the Democrat
    and a Republican both have a count; the opponent is the leading Republican in that round."""
    rows = [x for x in candidate_rows(rows) if not WRITE_IN.match(str(x["candidate"]))]
    d = [x for x in rows if surname(x["candidate"]) == dem]
    if len(d) != 1:
        raise ValueError(f"expected one {dem} in the box, found {len(d)}")
    d, n = d[0], len(rows[0]["votes_by_round"])

    def at(k):
        reps = [x for x in rows if x["party_code"] == "R" and np.isfinite(x["votes_by_round"][k])]
        if not np.isfinite(d["votes_by_round"][k]) or not reps:
            return None
        r = max(reps, key=lambda x: x["votes_by_round"][k])
        return margin_2p(d["votes_by_round"][k], r["votes_by_round"][k]), r["candidate"]
    final = next(((k + 1, *at(k)) for k in range(n - 1, -1, -1) if at(k)), None)
    first = at(0)
    if final is None or first is None:
        raise ValueError("no round with both the Democrat and a Republican")
    return {"margin": final[1], "round": final[0], "opp_cand": final[2], "margin_first_round": first[0], "opp_first_round": first[1]}


def rest_html(title):
    """A page as the REST API renders it, in memory (for the self-test: nothing is written)."""
    r = SESSION.get(REST.format(title), timeout=120)
    r.raise_for_status()
    return r.text


def alaska_box(html, exclude=r"special"):
    boxes = [(c, b) for _, c, b in general_boxes(BeautifulSoup(html, "lxml"), "governor") if not re.search(exclude, c, re.I)]
    if len(boxes) != 1:
        raise ValueError(f"expected one general-election box, found {len(boxes)}: {[c for c, _ in boxes]}")
    return boxes[0][1]


# ---------------------------------------------------------------- the certification table
def template():
    if CERT.exists():
        sys.exit(f"{CERT.relative_to(ROOT)} exists; not overwritten")
    t = nominees()
    note = {"AK": "final ranked-choice round from the state's certified tabulation; opp_cand is the Republican left in it",
            "RI": "Block (independent), the three-way rule's opponent, not the Republican"}
    df = pd.DataFrame({"state": t.state, "dem_cand": t.dem, "opp_cand": np.where(t.state == "AK", "", t.opp),
                       "certified_date": "", "canvass_url": "", "dem_votes_certified": "", "opp_votes_certified": "",
                       "note": t.state.map(note).fillna("")})
    CERT.parent.mkdir(parents=True, exist_ok=True)
    df[CERT_COLS].to_csv(CERT, index=False)
    print(f"wrote {CERT.relative_to(ROOT)}: 36 rows to fill in as each state certifies")


def certification(today=None):
    """The table, checked complete: every state, a date not after today, a link, two vote counts."""
    if not CERT.exists():
        raise SystemExit(f"no {CERT.relative_to(ROOT)}: run `template` first")
    c = pd.read_csv(CERT, dtype=str).fillna("")
    today = today or date.today()
    missing = sorted(set(nominees().state) - set(c.state))
    bad = [s for s, r in c.set_index("state").iterrows()
           if not all(r[k].strip() for k in ("opp_cand", "certified_date", "canvass_url", "dem_votes_certified", "opp_votes_certified"))
           or pd.Timestamp(r.certified_date).date() > today]
    if missing or bad:
        raise SystemExit(f"not every state is certified: missing {missing}, incomplete or future-dated {bad}")
    for k in ("dem_votes_certified", "opp_votes_certified"):
        c[k] = c[k].str.replace(",", "").astype(int)
    c["margin_certified"] = margin_2p(c.dem_votes_certified, c.opp_votes_certified)
    return c


def reconcile(w, c):
    """Scored margin per race: Wikipedia's unless it is more than CERT_TOL from the certified count."""
    m = w.merge(c[["state", "opp_cand", "certified_date", "canvass_url", "margin_certified"]].rename(columns={"opp_cand": "opp_cert"}),
                on="state", validate="1:1")
    names = [s for s, a, b in zip(m.state, m.opp_cand, m.opp_cert) if surname(a) != surname(b)]
    if names:
        raise SystemExit(f"the certification table names another opponent than the page for {names}")
    m["gap"] = m.margin - m.margin_certified
    m["source"] = np.where(m.gap.abs() > CERT_TOL, "certified", "wikipedia")
    m["actual"] = np.where(m.source == "certified", m.margin_certified, m.margin)
    for _, r in m[m.source == "certified"].iterrows():
        print(f"  {r.state}: Wikipedia {r.margin:+.2f}, certified {r.margin_certified:+.2f}; the certified count is used")
    return m


def collect():
    c = certification()
    t = nominees()
    html, rev = get_page(OVERVIEW, cache_name=f"{OVERVIEW}__results")
    if not any(cs for r in overview_rows(html, 2026, rev) for cs in [json.loads(r["candidates"])] if any(x[3] is not None for x in cs)):
        raise SystemExit("the overview page shows no vote shares")
    w = overview_races(html, rev, 2026, t[~t.state.isin(RCV_STATES)])
    ak_path = fetch("governors_2026", f"{ALASKA}.html", REST.format(ALASKA))
    ak_html = ak_path.read_text(encoding="utf-8")
    ak_rev = page_meta(ak_html, ak_path)["revision"]
    ak = rcv_margin(alaska_box(ak_html)["rows"], t.set_index("state").dem["AK"])
    w = pd.concat([w, pd.DataFrame([{"state": "AK", "dem_cand": "Kreiss-Tomkins", "overview_revision": rev, "alaska_revision": ak_rev, **ak}])],
                  ignore_index=True)
    m = reconcile(w, c)
    cols = ["state", "dem_cand", "opp_cand", "actual", "source", "margin", "margin_certified", "gap", "dem_pct", "opp_pct",
            "round", "margin_first_round", "opp_first_round", "certified_date", "canvass_url", "overview_revision", "alaska_revision"]
    m = m.set_index("state").loc[t.state].reset_index()
    m.reindex(columns=cols).round(4).to_csv(OUT, index=False)
    print(f"wrote {OUT.relative_to(ROOT)}: 36 races (overview revision {rev}, Alaska revision {ak_rev}); "
          f"{(m.source == 'certified').sum()} on the certified count")


# ---------------------------------------------------------------- self-test, on past years only
def selftest():
    h = pd.read_csv(INTERIM / "governor_history.csv")
    for y in (2022, 2024):
        hy = h[(h.year == y) & ~h.special & h.contested & h.dem_cand.notna() & h.rep_cand.notna()].copy()
        hy["dem"], hy["rep"] = hy.dem_cand.map(surname), hy.rep_cand.map(surname)
        hy["opp"] = hy.rep
        hy = hy[hy.dside_override.isna()]
        html, rev = get_page(f"{y}_United_States_gubernatorial_elections")
        w = overview_races(html, rev, y, hy[["state", "dem", "rep", "opp"]])
        diff = (w.set_index("state").margin - hy.set_index("state").margin_2p).abs()
        assert diff.max() < 1e-9, diff[diff >= 1e-9]
        print(f"  {y}: {len(w)} races, margins as governor_history.csv (largest difference {diff.max():.1e})")
    # a named opponent (as Rhode Island): the same formula on the named candidate
    cands = [["A Smith", "D", "Democratic", 40.0], ["B Jones", "R", "Republican", 25.0], ["C Block", "I", "Independent", 35.0]]
    assert abs(overview_margin(cands, "smith", opp="block")["margin"] - 100 * 5 / 75) < 1e-12
    try:
        overview_margin(cands, "smith", rep="other")
        raise AssertionError("a nominee mismatch should stop")
    except ValueError:
        pass
    # ranked choice on a past page: Alaska's 2022 at-large House race (Peltola, Palin, Begich, Bye; four rounds)
    html = rest_html("2022_United_States_House_of_Representatives_election_in_Alaska")
    boxes = [(c, b) for _, c, b in general_boxes(BeautifulSoup(html, "lxml"), "governor")]
    box = next(b for c, b in boxes if b["n_rounds"] > 1 and not re.search(r"special", c, re.I))
    r = rcv_margin(box["rows"], "peltola")
    print(f"  Alaska 2022 House: final round {r['round']}, Peltola {r['margin']:+.2f} against {r['opp_cand']}; "
          f"first round {r['margin_first_round']:+.2f} against {r['opp_first_round']}")
    assert surname(r["opp_cand"]) == "palin" and 9 < r["margin"] < 11 and r["round"] == box["n_rounds"]
    # the Democrat out before the last round: scored on the last round with both in
    rows = [{"party": "Democratic", "party_code": "D", "candidate": "A Smith", "votes_by_round": [30.0, 35.0, np.nan]},
            {"party": "Republican", "party_code": "R", "candidate": "B Jones", "votes_by_round": [40.0, 41.0, 55.0]},
            {"party": "Republican", "party_code": "R", "candidate": "C Brown", "votes_by_round": [30.0, 24.0, 45.0]}]
    r = rcv_margin(rows, "smith")
    assert r["round"] == 2 and surname(r["opp_cand"]) == "jones" and abs(r["margin"] - 100 * (35 - 41) / 76) < 1e-12
    assert abs(r["margin_first_round"] - 100 * (30 - 40) / 70) < 1e-12
    print("selftest passed")


if __name__ == "__main__":
    cmd = (sys.argv[1:] or ["selftest"])[0]
    {"template": template, "selftest": selftest, "collect": collect}[cmd]()
