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
      python src/collect/governors_2026_results.py dryrun DIR the whole chain, scorer included, on 2022 results
                                                              into DIR (outside the repo)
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
from results import clean, fold, grid, header_labels  # noqa: E402
from results_margins import WRITE_IN, candidate_rows, general_boxes, page_meta, parse_box, section_headings  # noqa: E402

OVERVIEW = "2026_United_States_gubernatorial_elections"
ALASKA = "2026_Alaska_gubernatorial_election"
REST = "https://en.wikipedia.org/api/rest_v1/page/html/{}"   # the page format results_margins reads (sections kept)
CERT = ROOT / "data/raw/governors_2026/certification.csv"
OUT = ROOT / "data/processed/governor_2026_results.csv"
CERT_TOL = 0.5          # points of two-party margin between Wikipedia and the certified count
CERT_STOP = 5.0         # a gap this large is taken for a typing error in the table (unless the row's note says checked)
ALWAYS_CERTIFIED = {"GA"}   # Georgia's Nov 3 count: after a runoff, Wikipedia may show the runoff's shares
CERT_COLS = ["state", "dem_cand", "opp_cand", "certified_date", "canvass_url", "dem_votes_certified", "opp_votes_certified", "note"]
OPPONENT = {"RI": "block"}          # the three-way rule's opponent (BACKTEST.md, GV-4): an independent, not the Republican


def words(s):
    """Lower-case words without accents or punctuation; any dash becomes '-' (Kreiss–Tomkins), apostrophes go."""
    s = re.sub(r"[‐-―−]", "-", fold(s)).replace("'", "").replace("’", "")
    return re.sub(r"[^a-z\-\s]", " ", s).split()


def surname(s):
    """As pollavg.lastname: the key the 2026 inputs use for each nominee (lower case, no accents or suffixes)."""
    w = words(re.sub(r"\s+(Jr|Sr|III|II|IV)\.?\s*$", "", str(s)).replace(".", " "))
    return w[-1] if w else ""


def has_name(key, name):
    """Surname `key` is a word of `name`. Alaska's boxes list each ticket in one cell ("Les Gara Jessica Cook"), so the
    last word can be the running mate's."""
    return surname(key) in words(name)


def margin_2p(d, r):
    """100 (d - r) / (d + r), NaN where d + r is not positive; numbers or columns."""
    d, r = np.asarray(d, float), np.asarray(r, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(d + r > 0, 100 * (d - r) / (d + r), np.nan)
    return float(m) if m.ndim == 0 else m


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
    rows = {}
    for r in overview_rows(html, year, rev):          # the first row per state, as governors.history() keeps
        if not r["special"]:
            rows.setdefault(r["state"], r)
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
    d = [x for x in rows if has_name(dem, x["candidate"])]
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
    return {"dem_cand": d["candidate"], "margin": final[1], "round": final[0], "opp_cand": final[2],
            "margin_first_round": first[0], "opp_first_round": first[1]}


def rest_html(title):
    """A page as the REST API renders it, in memory (for the self-test: nothing is written)."""
    r = SESSION.get(REST.format(title), timeout=120)
    r.raise_for_status()
    return r.text


BOX_SKIP = r"special|primary|runoff|convention|by county|by borough|by (state )?house district|by district|by region"


def alaska_box(html, exclude=BOX_SKIP):
    """The general-election result box. Under a "General election" section or, as editors often fold it after the
    election, a top-level "Results" section; when several qualify, those captioned for the governor's race. Anything
    but exactly one stops the run. So does a votes column that is not a round (a "Maximum votes" or transfer column)."""
    soup = BeautifulSoup(html, "lxml")
    boxes = []
    for t in soup.find_all("table"):
        cap = t.find("caption")
        cap = clean(cap.get_text(" ", strip=True)) if cap else ""
        secs = [s.lower() for s in section_headings(t)]
        if not cap or re.search(exclude, cap, re.I) or not (any(s.startswith("general election") for s in secs) or secs == ["results"]):
            continue
        b = parse_box(t)
        if b:
            boxes.append((cap, t, b))
    gov = [x for x in boxes if re.search(r"governor|gubernatorial", x[0], re.I)]
    boxes = gov if len(boxes) > 1 and gov else boxes
    if len(boxes) != 1:
        raise ValueError(f"expected one general-election box, found {len(boxes)}: {[c for c, _, _ in boxes]}")
    labels, _ = header_labels(grid(boxes[0][1]))
    odd = [x for x in labels if re.search(r"\bvotes\b", x, re.I) and re.search(r"maximum|transfer|change", x, re.I)]
    if odd:
        raise ValueError(f"the box has votes columns that are not rounds: {odd}; read it by hand")
    return boxes[0][2]


# ---------------------------------------------------------------- the certification table
TEMPLATE_NOTES = {
    "AK": "final ranked-choice round with Kreiss-Tomkins and a Republican both in, from the state's certified tabulation; "
          "opp_cand is that Republican's surname only (not the ticket)",
    "RI": "Block (independent), the three-way rule's opponent, not the Republican",
    "GA": "the Nov 3 general-election count, not a runoff; always the scored count",
    "VT": "the Nov 3 count, whoever the legislature picks",
    "NY": "each candidate's votes summed over all their party lines (fusion)",
    "CT": "each candidate's votes summed over all their party lines (fusion)",
}


def template(path=CERT):
    if path.exists():
        sys.exit(f"{path} exists; not overwritten")
    t = nominees()
    df = pd.DataFrame({"state": t.state, "dem_cand": t.dem, "opp_cand": np.where(t.state == "AK", "", t.opp),
                       "certified_date": "", "canvass_url": "", "dem_votes_certified": "", "opp_votes_certified": "",
                       "note": t.state.map(TEMPLATE_NOTES).fillna("")})
    path.parent.mkdir(parents=True, exist_ok=True)
    df[CERT_COLS].to_csv(path, index=False)
    print(f"wrote {path}: 36 rows to fill in as each state certifies")


def certification(path=CERT, states=None, today=None):
    """The table, checked complete: every state, a date not after today, a link, two vote counts (each candidate's
    total over all their party lines)."""
    if not path.exists():
        raise SystemExit(f"no {path}: run `template` first")
    c = pd.read_csv(path, dtype=str).fillna("")
    today = today or date.today()
    states = set(nominees().state) if states is None else set(states)
    missing = sorted(states - set(c.state))
    fields = ("dem_cand", "opp_cand", "certified_date", "canvass_url", "dem_votes_certified", "opp_votes_certified")
    bad = [s for s, r in c.set_index("state").iterrows()
           if not all(r[k].strip() for k in fields) or pd.Timestamp(r.certified_date).date() > today]
    if missing or bad or len(c) != len(states) or not c.state.is_unique:
        raise SystemExit(f"not every state is certified: missing {missing}, incomplete or future-dated {bad}")
    for k in ("dem_votes_certified", "opp_votes_certified"):
        c[k] = c[k].str.replace(",", "").astype(int)
    nonpos = sorted(c[(c.dem_votes_certified <= 0) | (c.opp_votes_certified <= 0)].state)
    if nonpos:
        raise SystemExit(f"vote counts must be positive: {nonpos}")
    c["margin_certified"] = margin_2p(c.dem_votes_certified, c.opp_votes_certified)
    return c


def reconcile(w, c):
    """Scored margin per race: Wikipedia's, unless it is more than CERT_TOL from the certified count, or the two give
    different winners (Wikipedia rounds shares to 0.1, so a close race can tie or flip there), or the state is in
    ALWAYS_CERTIFIED. A gap over CERT_STOP is taken for a typing error in the table and stops the run, unless the row's
    note says "gap checked"."""
    m = w.merge(c[["state", "dem_cand", "opp_cand", "certified_date", "canvass_url", "margin_certified", "note"]]
                .rename(columns={"dem_cand": "dem_cert", "opp_cand": "opp_cert"}), on="state", validate="1:1")
    names = [s for s, d, a, dc, b in zip(m.state, m.dem_cand, m.opp_cand, m.dem_cert, m.opp_cert)
             if not (has_name(dc, d) and has_name(b, a))]
    if names:
        raise SystemExit(f"the certification table names other candidates than the page for {names}")
    m["gap"] = m.margin - m.margin_certified
    big = sorted(m[(m.gap.abs() > CERT_STOP) & ~m.note.fillna("").str.contains("gap checked", case=False)].state)
    if big:
        raise SystemExit(f"Wikipedia and the certified count differ by more than {CERT_STOP} points for {big}: check the "
                         "typed votes, and if they are right add 'gap checked' to the row's note")
    flip = np.sign(m.margin) != np.sign(m.margin_certified)
    m["source"] = np.where((m.gap.abs() > CERT_TOL) | flip | m.state.isin(ALWAYS_CERTIFIED), "certified", "wikipedia")
    m["actual"] = np.where(m.source == "certified", m.margin_certified, m.margin)
    for _, r in m[m.source == "certified"].iterrows():
        print(f"  {r.state}: Wikipedia {r.margin:+.2f}, certified {r.margin_certified:+.2f}; the certified count is used")
    return m.drop(columns=["dem_cert", "opp_cert", "note"])


OUT_COLS = ["state", "dem_cand", "opp_cand", "actual", "source", "margin", "margin_certified", "gap", "dem_pct", "opp_pct",
            "round", "margin_first_round", "opp_first_round", "certified_date", "canvass_url", "overview_revision", "alaska_revision"]


def build(c, t, html, rev, year, ak_rows, ak_rev, out):
    """The results file from the overview page, Alaska's ranked-choice box and the certification table."""
    if not any(x[3] is not None for r in overview_rows(html, year, rev) for x in json.loads(r["candidates"])):
        raise SystemExit("the overview page shows no vote shares")
    w = overview_races(html, rev, year, t[t.state != "AK"])
    ak = rcv_margin(ak_rows, t.set_index("state").dem["AK"])
    w = pd.concat([w, pd.DataFrame([{"state": "AK", "overview_revision": rev, "alaska_revision": ak_rev, **ak}])], ignore_index=True)
    m = reconcile(w, c).set_index("state").loc[t.state].reset_index()
    m.reindex(columns=OUT_COLS).round(4).to_csv(out, index=False)
    print(f"wrote {out}: {len(m)} races (overview revision {rev}, Alaska revision {ak_rev}); "
          f"{(m.source == 'certified').sum()} on the certified count")
    return m


def alaska_page():
    """The Alaska page, fetched once: a copy saved on an earlier day is reused, as get_page does."""
    saved = sorted((ROOT / "data/raw/governors_2026").glob(f"*/{ALASKA}.html"))
    path = saved[-1] if saved else fetch("governors_2026", f"{ALASKA}.html", REST.format(ALASKA))
    html = path.read_text(encoding="utf-8")
    return html, page_meta(html, path)["revision"]


def collect():
    c = certification()
    html, rev = get_page(OVERVIEW, cache_name=f"{OVERVIEW}__results")
    ak_html, ak_rev = alaska_page()
    build(c, nominees(), html, rev, 2026, alaska_box(ak_html)["rows"], ak_rev, OUT)


def dryrun(outdir):
    """The whole chain on 2022 (the same 36 states), into `outdir`: a made-up filled certification table (one row
    moved past the 0.5-point check), the results file, then the scorer on it. Then a wrong opponent name, which
    must stop. Nothing in the repo is written."""
    import importlib
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    h = pd.read_csv(INTERIM / "governor_history.csv")
    h = h[(h.year == 2022) & ~h.special].set_index("state")
    t = nominees()[["state"]].assign(dem=lambda x: x.state.map(h.dem_cand).map(surname),
                                     rep=lambda x: x.state.map(h.rep_cand).map(surname))
    t["opp"] = t.rep
    html, rev = get_page("2022_United_States_gubernatorial_elections")
    ak_rows = alaska_box(rest_html("2022_Alaska_gubernatorial_election"))["rows"]
    c = pd.DataFrame({"state": t.state, "dem_cand": t.dem, "opp_cand": t.opp, "certified_date": "2022-12-05",
                      "canvass_url": "https://example.invalid/canvass",
                      "dem_votes_certified": (t.state.map(h.d_pct) * 1000).round().astype(int),
                      "opp_votes_certified": (t.state.map(h.r_pct) * 1000).round().astype(int), "note": ""})
    c.loc[c.state == "AK", "opp_cand"] = "dunleavy"
    c.loc[c.state == "OH", "dem_votes_certified"] += 2000          # two points of share: past the check
    cp = outdir / "certification.csv"
    c.to_csv(cp, index=False)
    m = build(certification(cp, t.state), t, html, rev, 2022, ak_rows, None, outdir / "results.csv")
    assert list(m[m.source == "certified"].state) == ["GA", "OH"], m[m.source == "certified"]
    assert has_name("gara", m.set_index("state").dem_cand["AK"])
    assert (m.drop(columns="alaska_revision").set_index("state").actual.notna()).all() and len(m) == 36
    S = importlib.import_module("governor_2026_score")
    S.main(results=outdir / "results.csv", out=outdir / "score.json", out_races=outdir / "score_races.csv", cert=cp, states=t.state)
    # an edit to the table after `collect`: the scorer refuses the stale results file
    c.loc[c.state == "TX", "opp_votes_certified"] += 100
    c.to_csv(cp, index=False)
    try:
        S.main(results=outdir / "results.csv", out=outdir / "score2.json", out_races=outdir / "score2_races.csv", cert=cp, states=t.state)
        raise AssertionError("a results file older than the table should stop")
    except SystemExit as e:
        print(f"  stopped as it should: {e}")
    c.loc[c.state == "TX", "opp_cand"] = "someone"
    c.to_csv(cp, index=False)
    try:
        build(certification(cp, t.state), t, html, rev, 2022, ak_rows, None, outdir / "results_bad.csv")
        raise AssertionError("a wrong opponent name should stop")
    except SystemExit as e:
        print(f"  stopped as it should: {e}")
    print(f"dry run passed (2022 results into {outdir}; nothing in the repo written)")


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
    assert has_name("palin", r["opp_cand"]) and 9 < r["margin"] < 11 and r["round"] == box["n_rounds"]
    # the Democrat out before the last round: scored on the last round with both in
    rows = [{"party": "Democratic", "party_code": "D", "candidate": "A Smith", "votes_by_round": [30.0, 35.0, np.nan]},
            {"party": "Republican", "party_code": "R", "candidate": "B Jones", "votes_by_round": [40.0, 41.0, 55.0]},
            {"party": "Republican", "party_code": "R", "candidate": "C Brown", "votes_by_round": [30.0, 24.0, 45.0]}]
    r = rcv_margin(rows, "smith")
    assert r["round"] == 2 and surname(r["opp_cand"]) == "jones" and abs(r["margin"] - 100 * (35 - 41) / 76) < 1e-12
    assert abs(r["margin_first_round"] - 100 * (30 - 40) / 70) < 1e-12
    # reconciliation: a tie on Wikipedia's rounded shares, a winner flip within 0.5, Georgia, a typing error
    w = pd.DataFrame({"state": ["AA", "BB", "GA", "CC"], "dem_cand": ["Ann Lee", "Bo Kreiss–Tomkins", "Cy Doe", "Di Fox"],
                      "opp_cand": ["Al Roe", "Bea Ray", "Cal Poe", "Dan Cox"], "margin": [0.0, 0.2, 3.0, 10.0]})
    c = pd.DataFrame({"state": w.state, "dem_cand": ["lee", "kreiss-tomkins", "doe", "fox"], "opp_cand": ["roe", "ray", "poe", "cox"],
                      "certified_date": "2026-12-01", "canvass_url": "x", "margin_certified": [0.03, -0.2, 3.1, 10.3], "note": ""})
    m = reconcile(w, c).set_index("state")
    assert list(m.source) == ["certified"] * 3 + ["wikipedia"] and m.actual["AA"] == 0.03 and m.actual["CC"] == 10.0
    try:
        reconcile(w, c.assign(margin_certified=[0.03, -0.2, 3.1, -10.0]))
        raise AssertionError("a gap over CERT_STOP should stop")
    except SystemExit:
        pass
    assert reconcile(w, c.assign(margin_certified=[0.03, -0.2, 3.1, -10.0], note=["", "", "", "gap checked"])).actual.iloc[3] == -10.0
    print("selftest passed")


if __name__ == "__main__":
    cmd = (sys.argv[1:] or ["selftest"])[0]
    if cmd == "dryrun":
        sys.path.insert(0, str(ROOT / "src/model"))
        dryrun(sys.argv[2])
    else:
        {"template": template, "selftest": selftest, "collect": collect}[cmd]()
