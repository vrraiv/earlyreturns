"""Build the Election data pages (site/history/): historical election and polling data, presented. Sources: DATA.md.
Reads only committed data (data/interim, data/final, data/processed, data/scorecard, data/postmortem);
writes site/history/*.html and one CSV per chart in site/history/data/. Charts are drawn in the browser by
site/assets/charts.js from the specs embedded in each page; styles in site/assets/site.css, shared with every page.

    python src/site/history.py

These pages stand apart from the forecast: no chart or caption compares results with the forecast or the model's
predictions. Where a 2026 or off-cycle result needs a benchmark, it is the polls (each race's late
polls, or the national generic ballot of the time). 2026 figures that depend on the count are marked provisional while
data/scorecard/scorecard.json says so.
"""
import datetime as dt
import html
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "collect"))
from wiki import STATE_ABBR  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import shell  # noqa: E402

I, F, P, SC, PM = (ROOT / "data" / d for d in ("interim", "final", "processed", "scorecard", "postmortem"))
OUT = ROOT / "site" / "history"
DL = OUT / "data"
NAME = {v: k for k, v in STATE_ABBR.items()}
REGION = {st: r for r, sts in json.loads((F / "error_structure.json").read_text())["regions"].items() for st in sts}
REGIONS = ["Northeast", "Midwest", "South", "West"]
REGION_COLOR = {"Northeast": "plum", "Midwest": "tint", "South": "ochre", "West": "teal"}
ELECTION_2026 = pd.Timestamp("2026-11-03")
# presidents' parties by inauguration date (for off-cycle races, which can fall either side of January 20)
PRES_TERMS = [("2001-01-20", "R"), ("2009-01-20", "D"), ("2017-01-20", "R"), ("2021-01-20", "D"), ("2025-01-20", "R")]

SRC = {
    "wiki": "Wikipedia", "538": "FiveThirtyEight", "gallup": "Gallup via the American Presidency Project",
    "vh": "VoteHub", "cook": "Cook PVI via Wikipedia", "fred": "BLS, BEA via FRED", "model": "Early Returns analysis",
}
LICENCE = "CC BY-SA 4.0"
PAGES = [("index", "Overview"), ("votes", "Vote shares"), ("approval", "Approval and incumbency"),
         ("states", "States and regions"), ("polling", "Polling accuracy"), ("offcycle", "Off-cycle elections"), ("sources", "Sources and downloads")]
DOWNLOADS = []


def J(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def dr(v, d=1):
    """D+3.2 / R+3.2 / Even."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    return "Even" if round(abs(v), d) == 0 else f"{'D' if v > 0 else 'R'}+{abs(v):.{d}f}"


def sg(v, d=1):
    return f"{v:+.{d}f}".replace("-", "−")


def more(v, d=1):
    """'5.5 points more Democratic' / '2.1 points more Republican'."""
    return f"{abs(v):.{d}f} points more {'Democratic' if v > 0 else 'Republican'}"


def fit(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    b, a = np.polyfit(x, y, 1)
    return float(a), float(b), float(np.corrcoef(x, y)[0, 1])


def within_slope(df, x, y, by):
    """Slope of y on x after removing each group's mean (a fixed effect per group)."""
    xd = df[x] - df.groupby(by)[x].transform("mean")
    yd = df[y] - df.groupby(by)[y].transform("mean")
    return float((xd * yd).sum() / (xd ** 2).sum())


def pt(x, y, tip, **kw):
    return {"x": float(x), "y": float(y), "tip": tip, **kw}


def president_on(date):
    return [p for d, p in PRES_TERMS if pd.Timestamp(d) <= date][-1]


def two_party(d, r):
    return 100.0 * (d - r) / (d + r)


def final_polls_2026(chamber):
    """Each 2026 race's final-three-week poll average from Wikipedia's polling tables as they stood on election eve
    (data/scorecard/wiki_polls_<chamber>.csv, nominees only): polls ending October 13 to November 3, one version per
    poll (the final ranked-choice round, then likely voters, then the first row), two-party D-R margin, plain mean.
    The same definition as the historical misses on the Polling accuracy page."""
    w = pd.read_csv(SC / f"wiki_polls_{chamber}.csv")
    w["end"] = pd.to_datetime(w.end)
    if "rcv_round" not in w:
        w["rcv_round"] = np.nan
    w = w[(w.end >= ELECTION_2026 - pd.Timedelta(days=21)) & (w.end <= ELECTION_2026)]
    rows = []
    for (key, _, _, _), g in w.groupby(["race_key", "pollster", "start", "end"], dropna=False):
        if g.rcv_round.notna().any():
            g = g[g.rcv_round == g.rcv_round.max()]
        v = g[g.population == "lv"].iloc[0] if (g.population == "lv").any() else g.iloc[0]
        rows.append({"race_key": key, "margin": two_party(v.d, v.r)})
    return pd.DataFrame(rows).groupby("race_key").margin.agg(poll="mean", n_polls="size").reset_index()


def settled_2026(chamber):
    """Settled 2026 counts (data/scorecard/margins_<chamber>.csv): two-party D-R margins of races with both sides on
    the ballot whose winner the results check agrees on."""
    m = pd.read_csv(SC / f"margins_{chamber}.csv")
    res = pd.read_csv(SC / f"results_{chamber}.csv")
    ok = set(res.loc[res.flag.isin(["agree", "confirmed"]), "race_key"])
    m = m[(m.settled == True) & m.margin.notna() & (m.margin_type == "two-party") & m.race_key.isin(ok) & (m.margin.abs() < 100)]  # noqa: E712
    return m[["race_key", "margin"]].rename(columns={"margin": "result"})


def race_label(key):
    _, st, ch, seat = key.split("|")
    if ch == "S":
        return f"{NAME[st]} Senate" + (" (special)" if seat == "special" else "")
    return f"{st}-{'AL' if seat == '0' else seat}"


# ---------------- page assembly ----------------
class Page:
    def __init__(self, key, title, lede, desc):
        self.key, self.title, self.lede, self.desc = key, title, lede, desc
        self.parts, self.charts = [], {}

    def add(self, s):
        self.parts.append(s)
        return self

    def h2(self, t, anchor=None):
        return self.add(f'<h2{f" id={anchor!r}" if anchor else ""}>{t}</h2>')

    def p(self, t):
        return self.add(f"<p>{t}</p>")

    def fig(self, cid, title, spec, csv, sources, caption, prov=False, heat=False):
        """Register a chart (spec + CSV download) and return its HTML."""
        spec = dict(spec, title=title)
        self.charts[cid] = spec
        DL.mkdir(parents=True, exist_ok=True)
        csv.to_csv(DL / f"{cid}.csv", index=False)
        DOWNLOADS.append({"file": f"data/{cid}.csv", "title": title, "page": self.key, "sources": sources})
        return (f'<figure class="fig" id="{cid}"><h3>{title}{" <span class=prov>provisional</span>" if prov else ""}</h3>'
                f'<div class="chart{" heat" if heat else ""}" data-chart="{cid}"></div>'
                f'<figcaption>{caption}</figcaption>'
                f'<div class="src"><span>Sources: {"; ".join(sources)}</span><span>Licence: {LICENCE}</span>'
                f'<a href="data/{cid}.csv" download>Download CSV</a></div></figure>')

    def grid(self, *figs):
        return self.add('<div class="grid2">' + "".join(figs) + "</div>")

    def stats(self, items):
        return self.add('<div class="stats">' + "".join(f'<div class="stat"><div class="v">{v}</div><div class="l">{l}</div></div>' for v, l in items) + "</div>")

    def table(self, head, rows, num=()):
        th = "".join(f'<th{" class=num" if i in num else ""}>{h}</th>' for i, h in enumerate(head))
        tr = "".join("<tr>" + "".join(f'<td{" class=num" if i in num else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
        return self.add(f'<div class="tbl-wrap"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>')

    def html(self, built):
        nav = "".join(f'<a href="{"./" if k == "index" else k + ".html"}"{" class=on" if k == self.key else ""}>{t}</a>' for k, t in PAGES)
        charts = json.dumps(self.charts, separators=(",", ":")).replace("</", "<\\/")
        title = "Election data" if self.key == "index" else f"{self.title} · Election data"
        return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(self.desc)}">
{shell.head("../")}
</head>
<body class="data">
{shell.header("../", "history")}
<header class="top"><div class="wrap">
  <div class="topbar"><h1><a href="./">Election data</a></h1><span class="stamp">Built {built}</span></div>
  <nav class="tabs" aria-label="Sections">{nav}</nav>
</div></header>
<main class="wrap">
{"<p class='lede'>" + self.lede + "</p>" if self.lede else ""}
{chr(10).join(self.parts)}
</main>
<footer><div class="wrap">
  Data: {LICENCE}, with credit to the original sources (<a href="sources.html">sources, licence and downloads</a>).
  Code: MIT (<a href="https://github.com/vrraiv/earlyreturns">GitHub</a>).
{shell.footer()}
</div></footer>
{shell.script()}
<script>window.CHARTS = {charts};</script>
<script src="../assets/charts.js"></script>
</body>
</html>
"""


# ---------------- shared data ----------------
def load():
    fd = pd.read_csv(I / "fundamentals_dataset.csv")
    pres = {**dict(zip(fd.year, fd.pres_party)), 2024: "D"}
    sc = J(SC / "scorecard.json")
    nat = sc["margins"]["national"]
    return {"fd": fd, "pres": pres, "sc": sc, "prov": bool(sc.get("provisional", True)),
            "nat2026": float(nat["house_vote_margin"]), "nat2026_ready": bool(nat.get("ready"))}


# ---------------- A. vote shares ----------------
def page_votes(D):
    pg = Page("votes", "Vote shares", "How the national vote has moved since 1946, how hard midterms punish the president's "
              "party, and how far apart the states have pulled.",
              "National House vote 1946-2026, midterm losses, state presidential leans and polarization.")
    v = pd.read_csv(I / "house_national_vote.csv")
    v["president"] = v.year.map(D["pres"])
    v["midterm"] = v.year % 4 == 2
    pts = [pt(r.year, r.two_party_margin_D, f"<b>{r.year}</b> {'midterm' if r.midterm else 'presidential year'}<br>House vote {dr(r.two_party_margin_D)}"
              f"<br>President: {'Democrat' if r.president == 'D' else 'Republican'}", color="dem" if r.president == "D" else "rep", hollow=not r.midterm)
           for r in v.itertuples()]
    pts.append(pt(2026, D["nat2026"], f"<b>2026</b> midterm<br>House vote {dr(D['nat2026'])} (partial count)", color="rep", label="2026*"))
    csv = v.rename(columns={"two_party_margin_D": "house_two_party_margin_D"})[["year", "house_two_party_margin_D", "president", "midterm"]]
    csv = pd.concat([csv, pd.DataFrame([{"year": 2026, "house_two_party_margin_D": round(D["nat2026"], 2), "president": "R", "midterm": True}])])
    csv["provisional"] = csv.year == 2026
    big = v.loc[v.two_party_margin_D.abs().nlargest(3).index]
    f1 = pg.fig("house_vote", "National House vote, 1946-2026",
                {"type": "xy", "height": 300, "series": [{"pts": pts, "line": False}],
                 "x": {"min": 1944, "max": 2028, "ticks": list(range(1950, 2030, 10)), "fmt": "year"},
                 "y": {"fmt": "dr0", "label": "Two-party margin"}, "refs": [{"y": 0}],
                 "legend": [{"name": "Democratic president", "color": "dem", "dot": True}, {"name": "Republican president", "color": "rep", "dot": True},
                            {"name": "Hollow: presidential year", "color": "text-3", "hollow": True}]},
                csv, [SRC["wiki"]],
                f"Two-party margin of the national House vote. The widest margins were in {', '.join(f'{r.year} ({dr(r.two_party_margin_D)})' for r in big.itertuples())}. "
                f"*2026 is the partial count ({dr(D['nat2026'])}), not yet final.", prov=D["prov"])
    pg.add(f1)

    fd = D["fd"]
    mt = fd[(fd.midterm == 1) & fd.prev.notna() & fd.outcome.notna()].copy()
    mt["change"] = mt.outcome - mt.prev
    p26 = float(fd[fd.year == 2026].prev.iloc[0])
    c26 = -D["nat2026"] - p26
    cats = [str(y) for y in mt.year] + ["2026*"]
    vals = [round(c, 2) for c in mt.change] + [round(c26, 2)]
    colors = ["dem" if p == "D" else "rep" for p in mt.pres_party] + ["rep"]
    tips = [f"<b>{r.year}</b>: president's party {sg(r.change)} pts<br>{dr(r.outcome)} for them, after {dr(r.prev)}<br>Gallup approval {r.approval:.0f}%"
            for r in mt.itertuples()] + [f"<b>2026</b> (partial count): {sg(c26)} pts<br>Gallup-scale approval {fd[fd.year == 2026].approval.iloc[0]:.0f}%"]
    csv = mt[["year", "pres_party", "prev", "outcome", "change", "approval"]].rename(columns={
        "prev": "pres_party_margin_previous", "outcome": "pres_party_margin", "change": "change", "approval": "gallup_approval"})
    csv = pd.concat([csv, pd.DataFrame([{"year": 2026, "pres_party": "R", "pres_party_margin_previous": p26, "pres_party_margin": -D["nat2026"], "change": c26,
                                         "gallup_approval": fd[fd.year == 2026].approval.iloc[0]}])]).round(2)
    worse = (mt.change < c26).sum()
    f2 = pg.fig("midterm_penalty", "The midterm penalty, 1950-2026",
                {"type": "bars", "cats": cats, "series": [{"name": "Change", "values": vals, "colors": colors, "tips": tips, "opacity": [1] * len(mt) + [0.6]}],
                 "y": {"fmt": "signed0", "label": "President's party, change in margin"}, "rotate": True, "height": 280},
                csv, [SRC["wiki"], SRC["gallup"]],
                f"Change in the president's party's House margin from the previous election, in every midterm since 1950. "
                f"The president's party lost ground in {int((mt.change < 0).sum())} of {len(mt)}. "
                f"2026's {sg(c26)} (partial count) is {'the largest' if worse == 0 else f'larger than all but {worse}'}. Approval figures are from Gallup.", prov=D["prov"])
    pg.add(f2)

    sp = pd.read_csv(I / "state_presidential.csv")
    sp = sp[sp.state != "DC"]
    rng = np.random.default_rng(7)
    jit = {s: rng.uniform(-1.2, 1.2) for s in sorted(sp.state.unique())}
    pts = [pt(r.year + jit[r.state], r.lean_2p, f"<b>{NAME[r.state]} {r.year}</b><br>{dr(r.margin_2p)} ({dr(r.lean_2p)} vs the nation)",
              color="dem" if r.lean_2p > 0 else "rep", r=2.6, opacity=0.85) for r in sp.itertuples()]
    nat = sp.drop_duplicates("year")[["year", "national_margin_2p"]]
    f3 = pg.fig("state_leans", "Every state's presidential lean, 1992-2024",
                {"type": "xy", "height": 320, "series": [{"pts": pts}], "refs": [{"y": 0, "label": "the nation"}],
                 "x": {"min": 1989, "max": 2027, "ticks": sorted(sp.year.unique().tolist()), "fmt": "year"},
                 "y": {"fmt": "dr0", "label": "State margin minus national margin"}},
                sp[["year", "state", "margin_2p", "national_margin_2p", "lean_2p"]].round(2), [SRC["wiki"]],
                "Each dot is a state: its two-party presidential margin minus the nation's. National margins: "
                + ", ".join(f"{r.year} {dr(r.national_margin_2p)}" for r in nat.itertuples()) + ".")
    pg.add(f3)

    pol = sp.groupby("year").agg(sd=("lean_2p", "std"), close=("margin_2p", lambda m: int((m.abs() < 5).sum()))).reset_index()
    f4 = pg.fig("polarization", "How far apart the states are",
                {"type": "xy", "width": 420, "height": 280, "series": [{"line": True, "color": "ochre", "pts": [pt(r.year, r.sd, f"<b>{r.year}</b>: spread of state leans {r.sd:.1f} pts") for r in pol.itertuples()]}],
                 "x": {"ticks": pol.year.tolist(), "fmt": "year"}, "y": {"fmt": "int", "label": "Spread (SD) of state leans"}},
                pol.rename(columns={"sd": "sd_state_lean", "close": "states_within_5"}).round(2), [SRC["wiki"]],
                f"Standard deviation of the 50 states' leans: {pol.sd.iloc[0]:.1f} points in {pol.year.iloc[0]}, {pol.sd.iloc[-1]:.1f} in {pol.year.iloc[-1]}.")
    f5 = pg.fig("close_states", "States decided by under 5 points",
                {"type": "bars", "cats": [str(y) for y in pol.year], "series": [{"name": "States", "values": pol.close.tolist(), "color": "tint"}],
                 "y": {"fmt": "int", "label": "States"}, "width": 420, "height": 280},
                pol.rename(columns={"sd": "sd_state_lean", "close": "states_within_5"}).round(2), [SRC["wiki"]],
                f"Presidential two-party margin under 5 points: {pol.close.iloc[0]} states in {pol.year.iloc[0]}, {pol.close.iloc[-1]} in {pol.year.iloc[-1]}.")
    pg.grid(f4, f5)
    return pg


# ---------------- B. approval and incumbency ----------------
def page_approval(D):
    pg = Page("approval", "Approval and incumbency", "What the president's standing does to the president's party, when in the term it bites "
              "hardest, and how much being the incumbent is still worth.",
              "Approval and midterm losses, the term-year effect in off-cycle elections, and incumbency in House and governor races.")
    fd = D["fd"]
    mt = fd[(fd.midterm == 1) & fd.prev.notna() & fd.outcome.notna() & fd.approval.notna()].copy()
    mt["change"] = mt.outcome - mt.prev
    a, b, r = fit(mt.approval, mt.change)
    a26 = float(fd[fd.year == 2026].approval.iloc[0])
    c26 = -D["nat2026"] - float(fd[fd.year == 2026].prev.iloc[0])
    pts = [pt(x.approval, x.change, f"<b>{x.year}</b>: approval {x.approval:.0f}%, change {sg(x.change)}", color="dem" if x.pres_party == "D" else "rep", label=str(x.year))
           for x in mt.itertuples()]
    pts.append(pt(a26, c26, f"<b>2026</b> (partial count): approval {a26:.0f}%, change {sg(c26)}", color="rep", label="2026*", hollow=True))
    csv = mt[["year", "pres_party", "approval", "change"]].rename(columns={"approval": "gallup_approval", "change": "pres_party_margin_change"})
    csv = pd.concat([csv, pd.DataFrame([{"year": 2026, "pres_party": "R", "gallup_approval": a26, "pres_party_margin_change": c26}])]).round(2)
    pg.add(pg.fig("approval_midterm", "Approval and the midterm result",
                  {"type": "xy", "height": 320, "series": [{"pts": pts}], "fits": [{"a": a, "b": b, "color": "text"}],
                   "x": {"fmt": "int", "label": "Gallup approval before the midterm (%)"}, "y": {"fmt": "signed0", "label": "President's party, change in margin"},
                   "refs": [{"y": 0}], "legend": [{"name": "Democratic president", "color": "dem", "dot": True}, {"name": "Republican president", "color": "rep", "dot": True},
                                                  {"name": f"Fit: {b:.2f} pts per point of approval", "color": "text", "line": True}]},
                  csv, [SRC["gallup"], SRC["wiki"]],
                  f"In the midterms of 1950-2022, each point of approval is worth about {b:.2f} points of House margin to the president's party "
                  f"(correlation {r:.2f}). The hollow point is 2026 (partial count), with approval at {a26:.0f}%, the lowest at a midterm since 1946, "
                  f"when it was {fd[fd.year == 1946].approval.iloc[0]:.0f}%. The 1946 midterm is not shown because it has no previous House margin. "
                  "Approval is Gallup's, averaged over mid-July to October.", prov=D["prov"]))

    gm, se = J(P / "governor_model.json"), J(P / "specials_environment.json")
    om, hv = gm["offcycle_m"], se["prospective"]["m_by_half_all_data"]
    cats = ["Governors, year 1 (NJ, VA)", "Governors, year 3 (KY, LA, MS)", "House specials, years 1-2", "House specials, years 3-4"]
    vals = [om["1"], om["3"], hv["years_1_2"], hv["years_3_4"]]
    pg.add(pg.fig("term_year", "When in the term the president's party pays",
                  {"type": "bars", "cats": cats, "series": [{"name": "m", "values": [round(x, 2) for x in vals], "colors": ["tint", "tint", "teal", "teal"]}],
                   "y": {"fmt": "dec1", "label": "Midterm-likeness (m)"}, "refs": [{"y": 1, "label": "a midterm"}, {"y": 0, "label": "a presidential year", "color": "text-3"}],
                   "height": 260},
                  pd.DataFrame({"group": cats, "m": vals}).round(3), [SRC["wiki"], SRC["gallup"], SRC["model"]],
                  "How strongly off-cycle electorates swing against the president, on a scale where 1 is a midterm's swing and 0 a presidential "
                  "year's. Two independent sets of races agree: the first half of a term behaves like a midterm or stronger, the second half barely "
                  "at all. The governor estimate draws on 35 odd-year races in 1999-2025, the specials estimate on 77 House specials in 2007-2026."))

    hs = J(F / "house_structure.json")["chosen"]["inc_by_year"]
    hc = pd.DataFrame(J(PM / "history_context.json")["approval_effects"]["house_incumbency"]["cycles"])
    ser = [{"name": "All incumbents", "line": True, "color": "ochre", "pts": [pt(int(y), v, f"<b>{y}</b>: {v:.1f} pts") for y, v in hs.items()]},
           {"name": "President's party", "line": True, "color": "tint", "dash": "5 4", "r": 2.6,
            "pts": [pt(x.year, x.inc_premium_pres_party, f"<b>{x.year}</b> president's party: {x.inc_premium_pres_party:.1f}") for x in hc.itertuples()]},
           {"name": "Out-party", "line": True, "color": "teal", "dash": "2 4", "r": 2.6,
            "pts": [pt(x.year, x.inc_premium_out_party, f"<b>{x.year}</b> out-party: {x.inc_premium_out_party:.1f}") for x in hc.itertuples()]}]
    csv = pd.DataFrame({"year": [int(y) for y in hs], "all_incumbents": list(hs.values())}).merge(
        hc[["year", "inc_premium_pres_party", "inc_premium_out_party"]], on="year").round(2)
    pg.add(pg.fig("house_incumbency", "What a House incumbent is worth, 2006-2024",
                  {"type": "xy", "height": 270, "series": ser, "x": {"ticks": list(range(2006, 2026, 2)), "fmt": "year"},
                   "y": {"fmt": "int", "label": "Margin points", "zero": True},
                   "legend": [{"name": s["name"], "color": s["color"], "line": True} for s in ser]},
                  csv, [SRC["wiki"], SRC["cook"], SRC["model"]],
                  f"Incumbent's margin over an open seat with the same lean and environment: {hs['2006']:.0f} points in 2006, "
                  f"{hs['2022']:.0f} in 2022. Split by party it is noisier; in this period every midterm had an unpopular president."))

    pg.stats([(f"{gm['prior_coef']['inc']:.0f} pts", "Governor incumbency premium, 1998-2025"),
              (f"{J(F / 'house_structure.json')['chosen']['inc']:.1f} pts", "House incumbency premium, 2018-2024"),
              (f"{hs['2006']:.0f} pts", "House incumbency premium, 2006")])

    hr = pd.read_csv(I / "house_2026_races.csv").merge(pd.read_csv(SC / "results_house.csv")[["race_key", "called", "flag", "winner_party"]], on="race_key")
    band = hr[hr.pvi.between(-12, -2) & (hr.n_dem > 0) & (hr.n_rep > 0) & (hr.called == True) & hr.flag.isin(["agree", "confirmed"])].copy()  # noqa: E712
    band = band.merge(final_polls_2026("house"), on="race_key", how="left")
    band["seat"] = np.where(band.open_seat.astype(bool), "open", "incumbent " + band.inc_party.astype(str))
    band["won"] = band.winner_party == "D"
    rows = []
    short = {}
    for s, lab, sh in (("incumbent R", "Republican incumbent", "R incumbent"), ("open", "Open seat", "Open seat"),
                       ("incumbent D", "Democratic incumbent", "D incumbent")):
        x = band[band.seat == s]
        pol = x[x.poll.notna()]
        short[lab] = sh
        rows.append({"seat": lab, "seats": len(x), "polled": len(pol), "d_led_final_polls": int((pol.poll > 0).sum()),
                     "d_won_polled": int(pol.won.sum()), "d_won_unpolled": int(x[x.poll.isna()].won.sum()), "d_won": int(x.won.sum())})
    bt = pd.DataFrame(rows)
    ri = bt.iloc[0]
    cats = [f"{short[r.seat]} ({r.polled} of {r.seats} polled)" for r in bt.itertuples()]
    pg.add(pg.fig("incumbents_2026", "2026: R+2 to R+12 seats, final polls and results",
                  {"type": "bars", "cats": cats,
                   "series": [{"name": "Democrat led the final polls", "values": bt.d_led_final_polls.tolist(), "color": "neutral",
                               "tips": [f"<b>{r.seat}</b>: the Democrat led the final polls in {r.d_led_final_polls} of {r.polled} polled seats" for r in bt.itertuples()]},
                              {"name": "Democrat won", "values": bt.d_won_polled.tolist(), "color": "dem",
                               "tips": [f"<b>{r.seat}</b>: Democrats won {r.d_won_polled} of {r.polled} polled seats "
                                        f"(and {r.d_won_unpolled} of {r.seats - r.polled} without a final poll)" for r in bt.itertuples()]}],
                   "y": {"fmt": "int", "label": "Polled seats"}, "height": 240, "values": True,
                   "legend": [{"name": "Democrat led the final polls", "color": "neutral"}, {"name": "Democrat won", "color": "dem"}]},
                  bt, [SRC["wiki"], SRC["cook"]],
                  f"2026 House seats with a Cook PVI from R+2 to R+12 and both parties on the ballot, counting the seats with district polls "
                  f"in the final three weeks (Wikipedia's polling tables). Of {ri.seats} held by a Republican incumbent, {ri.polled} were polled: "
                  f"the Democrat led the final polls in {ri.d_led_final_polls} and won {ri.d_won_polled}. Democrats also won {ri.d_won_unpolled} of the "
                  f"{ri.seats - ri.polled} without a final poll, {ri.d_won} in all.", prov=D["prov"]))
    return pg


# ---------------- C. states and regions ----------------
def page_states(D):
    pg = Page("states", "States and regions", "Which states move together, how much of a district's surprise it shares with "
              "the rest of its state, and how far governors run from their state's partisanship.",
              "State swing correlations, the state-level shared House error, 2026 races against their polls, governor and Senate lean.")
    sp = pd.read_csv(I / "state_presidential.csv")
    sp = sp[sp.state != "DC"]
    lean = sp.pivot(index="state", columns="year", values="lean_2p").sort_index(axis=1)
    sw = lean.diff(axis=1).iloc[:, 1:]
    C = sw.T.corr()
    order = sorted(C.index, key=lambda s: (REGIONS.index(REGION.get(s, "South")), s))
    C = C.loc[order, order]
    M = []
    for ra in REGIONS:
        row = []
        for rb in REGIONS:
            a = [s for s in order if REGION.get(s, "South") == ra]
            b = [s for s in order if REGION.get(s, "South") == rb]
            vals = [C.loc[x, y] for x in a for y in b if x != y]
            row.append(round(float(np.mean(vals)), 2))
        M.append(row)
    within = np.mean([M[i][i] for i in range(4)])
    between = np.mean([M[i][j] for i in range(4) for j in range(4) if i != j])
    pg.add(pg.fig("swing_regions", "Do neighbours swing together?",
                  {"type": "heatmap", "labels": REGIONS, "matrix": M, "vmin": -0.4, "vmax": 0.4, "cell": 76, "margin": 100,
                   "tipNote": "mean correlation of state swings"},
                  pd.DataFrame(M, index=REGIONS, columns=REGIONS).reset_index().rename(columns={"index": "region"}), [SRC["wiki"], SRC["model"]],
                  f"Each state's change in presidential lean relative to the nation over the 8 elections from 1996 to 2024, correlated with every other "
                  f"state's, then averaged by Census region. States in the same region correlate {within:.2f} on average; states in different regions "
                  f"{between:.2f}. Eight swings per state make any one pair noisy; the regional averages are steadier.", heat=True))
    top = []
    for s in order:
        o = C.loc[s].drop(s).sort_values(ascending=False)
        top.append([NAME[s], REGION.get(s, "South"), ", ".join(f"{NAME[t]} ({o[t]:.2f})" for t in o.index[:3])])
    full = C.round(3).reset_index().rename(columns={"index": "state"})
    DL.mkdir(parents=True, exist_ok=True)
    full.to_csv(DL / "swing_correlations.csv", index=False)
    DOWNLOADS.append({"file": "data/swing_correlations.csv", "title": "State swing correlations, every pair", "page": "states", "sources": [SRC["wiki"], SRC["model"]]})
    pg.add("<details class='fig'><summary><b>Each state's three closest swing partners</b> "
           "(<a href='data/swing_correlations.csv' download>all pairs, CSV</a>)</summary>")
    pg.table(["State", "Region", "Swings most like"], top)
    pg.add("</details>")

    se = J(PM / "state_error.json")
    comp = pd.DataFrame(se["estimate"]["components"])
    yrs = comp[comp.subset.str.startswith("year ")].copy()
    yrs["year"] = yrs.subset.str[5:].astype(int)
    allc = comp[comp.subset == "all contested"].iloc[0]
    ser = [{"name": "Shared by the state", "line": True, "color": "ochre", "pts": [pt(r.year, r.sd_state_reml, f"<b>{r.year}</b> state-shared SD {r.sd_state_reml:.1f}") for r in yrs.itertuples()]},
           {"name": "District's own", "line": True, "color": "tint", "pts": [pt(r.year, r.sd_idio_reml, f"<b>{r.year}</b> district-specific SD {r.sd_idio_reml:.1f}") for r in yrs.itertuples()]}]
    pg.add(pg.fig("state_shared_error", "A district's surprise: its own, or its state's?",
                  {"type": "xy", "height": 280, "series": ser, "x": {"ticks": yrs.year.tolist(), "fmt": "year"}, "y": {"fmt": "int", "zero": True, "label": "SD of the surprise (pts)"},
                   "legend": [{"name": s["name"], "color": s["color"], "line": True} for s in ser]},
                  yrs[["year", "sd_state_reml", "sd_idio_reml", "share_of_variance"]].round(3), [SRC["wiki"], SRC["cook"], SRC["model"]],
                  f"Once the national and regional environment, lean and incumbency are accounted for in House results of 2006-2024, the part every "
                  f"district in a state shares has held steady at about {allc.sd_state_reml:.1f} points, while each district's own surprise fell from "
                  f"{yrs.sd_idio_reml.iloc[0]:.0f} to {yrs.sd_idio_reml.iloc[-1]:.1f} points."))

    pm = []
    for ch in ("senate", "house"):
        x = settled_2026(ch).merge(final_polls_2026(ch), on="race_key")
        x["chamber"] = ch
        x["miss"] = x.result - x.poll
        x["after_chamber_miss"] = x.miss - x.miss.mean()
        pm.append(x)
    pm = pd.concat(pm)
    pm["state"] = pm.race_key.str.split("|").str[1]
    pm["region"] = pm.state.map(REGION).fillna("South")
    pm["race"] = pm.race_key.map(race_label)
    pm = pm.sort_values("miss", ascending=False)
    cm = pm.groupby("chamber").miss.agg(["mean", "size"])
    rm = pm.groupby("region").after_chamber_miss.agg(["mean", "size"])
    present = [r for r in REGIONS if r in rm.index]
    pg.add(pg.fig("poll_misses_2026", "2026: settled races against their final polls",
                  {"type": "bars", "horizontal": True, "cats": pm.race.tolist(),
                   "series": [{"values": pm.miss.round(2).tolist(), "colors": [REGION_COLOR[r] for r in pm.region],
                               "tips": [f"<b>{r.race}</b> ({r.region})<br>Final polls {dr(r.poll)} ({r.n_polls} poll{'s' if r.n_polls > 1 else ''}), "
                                        f"result {dr(r.result)}<br>Result minus polls: {sg(r.miss)}" for r in pm.itertuples()]}],
                   "x": {"fmt": "signed0", "label": "Result minus final polls (+ = more Democratic)"},
                   "legend": [{"name": r, "color": REGION_COLOR[r]} for r in present]},
                  pm[["race_key", "race", "chamber", "region", "poll", "n_polls", "result", "miss", "after_chamber_miss"]].round(2),
                  [SRC["wiki"]],
                  f"Every settled 2026 race with polls in the final three weeks has a bar showing the count minus the average of those polls in Wikipedia's tables as of "
                  f"election eve. Senate results ran {more(cm.loc['senate', 'mean'])} than their polls on average ({int(cm.loc['senate', 'size'])} races), "
                  f"House districts {more(cm.loc['house', 'mean'])} ({int(cm.loc['house', 'size'])}). Beyond each chamber's average "
                  "(+ = more Democratic): " + ", ".join(f"{r} {sg(rm.loc[r, 'mean'])} ({int(rm.loc[r, 'size'])} races)" for r in present)
                  + (". No Northeastern race with final polls has settled yet." if "Northeast" not in present else "."), prov=D["prov"]))

    b = pd.read_csv(F / "bias_race_level.csv")
    sen = b[b.type_simple == "Sen-G"]
    g = pd.read_csv(I / "governor_dataset.csv")
    g = g[g.contested.astype(bool) & ~g.multi_candidate.astype(bool) & ~g.recall.astype(bool) & g.lean_prev.notna()]
    s_sen = within_slope(sen.rename(columns={"cycle": "year"}), "lean", "act", "year")
    s_gov = within_slope(g, "lean_prev", "margin_2p", "year")
    a1, b1, _ = fit(sen.lean, sen.act)
    a2, b2, _ = fit(g.lean_prev, g.margin_2p)
    pts_s = [pt(r.lean, r.act, f"<b>{NAME.get(r.location, r.location)} Senate {r.cycle}</b><br>lean {dr(r.lean)}, result {dr(r.act)}", color="tint", r=2.4, opacity=0.75) for r in sen.itertuples()]
    pts_g = [pt(r.lean_prev, r.margin_2p, f"<b>{NAME[r.state]} governor {r.year}</b><br>lean {dr(r.lean_prev)}, result {dr(r.margin_2p)}", color="ochre", r=2.4, opacity=0.75) for r in g.itertuples()]
    csv = pd.concat([pd.DataFrame({"office": "Senate", "year": sen.cycle, "state": sen.location, "lean": sen.lean, "result": sen.act}),
                     pd.DataFrame({"office": "Governor", "year": g.year, "state": g.state, "lean": g.lean_prev, "result": g.margin_2p})]).round(2)
    pg.add(pg.fig("lean_offices", "Governors run apart from their states' partisanship",
                  {"type": "xy", "height": 340, "series": [{"name": "Senate", "pts": pts_s}, {"name": "Governor", "pts": pts_g}],
                   "fits": [{"a": a1, "b": b1, "color": "tint", "label": f"Senate {b1:.2f}"}, {"a": a2, "b": b2, "color": "ochre", "label": f"Governor {b2:.2f}"}],
                   "x": {"fmt": "dr0", "label": "State's presidential lean (last election before the race)"}, "y": {"fmt": "dr0", "label": "Result (two-party)"},
                   "refs": [{"y": 0}], "legend": [{"name": "Senate (polled races, 2002-2022)", "color": "tint", "dot": True}, {"name": "Governor (1998-2025)", "color": "ochre", "dot": True}]},
                  csv, [SRC["538"], SRC["wiki"], SRC["model"]],
                  f"Senate results follow presidential lean almost point for point, at {s_sen:.2f} per point within a year, while governors' results follow it far less "
                  f"({s_gov:.2f}). The governor races furthest from their state's lean were " + ", ".join(
                      f"{NAME[x.state]} {x.year} ({dr(x.margin_2p)} in a {dr(x.lean_prev, 0)} state)" for x in
                      g.assign(res=(g.margin_2p - (a2 + b2 * g.lean_prev)).abs()).nlargest(4, "res").itertuples()) + "."))

    yrs_s = sen.groupby("cycle").apply(lambda x: fit(x.lean, x.act)[1] if len(x) >= 8 else np.nan, include_groups=False).dropna()
    gg = g[g.year % 2 == 0]
    yrs_g = gg.groupby("year").apply(lambda x: fit(x.lean_prev, x.margin_2p)[1] if len(x) >= 20 else np.nan, include_groups=False).dropna()
    ser = [{"name": "Senate", "line": True, "color": "tint", "pts": [pt(y, v, f"<b>{y}</b> Senate: {v:.2f}") for y, v in yrs_s.items()]},
           {"name": "Governor", "line": True, "color": "ochre", "pts": [pt(y, v, f"<b>{y}</b> governor: {v:.2f}") for y, v in yrs_g.items()]}]
    pg.add(pg.fig("lean_slope_by_year", "How closely results track lean, by year",
                  {"type": "xy", "height": 250, "series": ser, "x": {"fmt": "year", "ticks": list(range(1998, 2026, 4))},
                   "y": {"fmt": "dec1", "label": "Points of margin per point of lean"}, "refs": [{"y": 1, "label": "one for one"}],
                   "legend": [{"name": s["name"], "color": s["color"], "line": True} for s in ser]},
                  pd.DataFrame({"year": sorted(set(yrs_s.index) | set(yrs_g.index))}).assign(
                      senate=lambda d: d.year.map(yrs_s), governor=lambda d: d.year.map(yrs_g)).round(3), [SRC["538"], SRC["wiki"], SRC["model"]],
                  f"Slope of results on presidential lean in each election year. The Senate slopes use polled races in years with 8 or more; the governor slopes use midterm "
                  f"years with 20 or more races. The Senate has averaged {yrs_s[yrs_s.index >= 2008].mean():.2f} since 2008, against "
                  f"{yrs_s[yrs_s.index < 2008].mean():.2f} in 2002-2006. Governors have averaged {yrs_g.mean():.2f}, ranging from {yrs_g.min():.2f} to {yrs_g.max():.2f}."))

    pairs = b.pivot_table(index=["cycle", "location"], columns="type_simple", values="err").dropna()
    pairs = pairs - pairs.groupby(level=0).transform("mean")
    r_gs = float(np.corrcoef(pairs["Gov-G"], pairs["Sen-G"])[0, 1])
    to = se["test_offices"]
    pg.h2("How surprises travel within a state")
    pg.stats([(f"{r_gs:.2f}", f"Governor and Senate polling misses, same state and year ({len(pairs)} pairs, after national misses)"),
              (f"{to['Sen-G']['corr_house_shock_vs_result_resid']:.2f}", "House state shock vs the same state's Senate result"),
              (f"{to['Gov-G']['corr_house_shock_vs_result_resid']:.2f}", "House state shock vs the governor's result"),
              (f"{se['test_persist']['corr_all']:.2f}", "A state's House shock vs its shock the next cycle")])
    pg.p("Statewide polls of the same state miss together moderately. The House districts' shared surprise barely shows in the statewide "
         "races, so a state's Senate polls say little about its House seats. The House shock does carry partly into the next election.")
    return pg


# ---------------- D. polling accuracy ----------------
def page_polling(D):
    pg = Page("polling", "Polling accuracy", "How far final polls have missed, whether the misses share a direction, and what "
              "makes a poll average more or less reliable.",
              "Final-poll misses 1998-2022 for the generic ballot, Senate and governor; error by number of polls; pollster house effects.")
    cal = J(F / "calibration.json")
    cy = {k: {c["cycle"]: c["mean"] for c in cal[k]["cycles"]} for k in ("House-G-US", "Sen-G", "Gov-G")}
    yrs = sorted(cy["House-G-US"])
    lab = {"House-G-US": ("Generic ballot", "ochre"), "Sen-G": ("Senate", "tint"), "Gov-G": ("Governor", "teal")}
    ser = [{"name": lab[k][0], "line": True, "color": lab[k][1], "pts": [pt(y, cy[k][y], f"<b>{y}</b> {lab[k][0]}: result {dr(cy[k][y])} vs polls") for y in yrs if y in cy[k]]}
           for k in cy]
    csv = pd.DataFrame({"year": yrs, **{lab[k][0].lower().replace(" ", "_"): [cy[k].get(y) for y in yrs] for k in cy}}).round(3)
    over = sum(cy["House-G-US"][y] < 0 for y in yrs)
    pg.add(pg.fig("cycle_misses", "Final polls vs results, 1998-2022",
                  {"type": "xy", "height": 290, "series": ser, "x": {"fmt": "year", "ticks": yrs[::2]}, "y": {"fmt": "dr0", "label": "Result minus final polls"},
                   "refs": [{"y": 0, "label": "polls exactly right"}], "legend": [{"name": s["name"], "color": s["color"], "line": True} for s in ser]},
                  csv, [SRC["538"], SRC["model"]],
                  f"Average miss of the final two months' polls in each election. Below zero, the result was more Republican than the polls. "
                  f"The generic ballot overstated Democrats in {over} of {len(yrs)} elections."))

    S = np.array([cy["Sen-G"][y] for y in yrs]); G = np.array([cy["Gov-G"][y] for y in yrs]); H = np.array([cy["House-G-US"][y] for y in yrs])
    a, b, r = fit(S, G)
    r_sh, r_gh = float(np.corrcoef(S, H)[0, 1]), float(np.corrcoef(G, H)[0, 1])
    f1 = pg.fig("miss_correlation", "Senate and governor polls miss together",
                {"type": "xy", "width": 420, "height": 320, "series": [{"pts": [pt(s, g_, f"<b>{y}</b>: Senate {dr(s)}, governor {dr(g_)}", label=str(y), color="tint") for y, s, g_ in zip(yrs, S, G)]}],
                 "fits": [{"a": a, "b": b, "color": "ochre", "label": f"r = {r:.2f}"}], "refs": [{"y": 0}], "vrefs": [{"x": 0}],
                 "x": {"fmt": "dr0", "label": "Senate polling miss"}, "y": {"fmt": "dr0", "label": "Governor polling miss"}},
                csv, [SRC["538"], SRC["model"]],
                f"Each election's average Senate and governor misses correlate {r:.2f}: statewide polls tend to err together. Against the generic "
                f"ballot's miss, the correlation is weaker ({r_sh:.2f} Senate, {r_gh:.2f} governor).")
    bins = cal["pollavg_sd_by_n"]["bins"]
    f2 = pg.fig("error_by_polls", "More polls, smaller misses",
                {"type": "bars", "cats": [f"{k} polls" for k in bins], "series": [{"name": "SD", "values": [round(v["sd"], 2) for v in bins.values()], "color": "tint",
                                                                                     "tips": [f"{k} polls ({v['n_races']} races): SD {v['sd']:.1f}" for k, v in bins.items()]}],
                 "y": {"fmt": "int", "label": "Race-level SD of the miss (pts)"}, "width": 420, "height": 320, "values": True},
                pd.DataFrame([{"polls": k, **v} for k, v in bins.items()]).round(3), [SRC["538"], SRC["model"]],
                f"Error of a race's average of polls from the final two months beyond the election's shared miss, by how many polls it holds "
                f"({cal['pollavg_sd_by_n']['n_races']} Senate and governor races). A floor of about {cal['pollavg_sd_by_n']['a']:.1f} points remains however many polls there are.")
    pg.grid(f1, f2)

    b = pd.read_csv(F / "bias_race_level.csv")
    b10 = b[b.cycle >= 2010]
    a, bb, r = fit(b10.lean, b10.resid)
    pts = [pt(x.lean, x.resid, f"<b>{NAME.get(x.location, x.location)} {'Senate' if x.type_simple == 'Sen-G' else 'governor'} {x.cycle}</b><br>lean {dr(x.lean)}; result vs polls {sg(x.resid)} (after the year's average miss)",
              color="tint" if x.type_simple == "Sen-G" else "teal", r=2.4, opacity=0.75) for x in b10.itertuples()]
    pg.add(pg.fig("lean_miss", "Results land further toward a state's lean than its polls",
                  {"type": "xy", "height": 300, "series": [{"pts": pts}], "fits": [{"a": a, "b": bb, "color": "ochre", "label": f"{bb:.2f} per point of lean"}],
                   "x": {"fmt": "dr0", "label": "State's presidential lean"}, "y": {"fmt": "signed0", "label": "Result minus polls, after the year's average miss"},
                   "refs": [{"y": 0}], "legend": [{"name": "Senate", "color": "tint", "dot": True}, {"name": "Governor", "color": "teal", "dot": True}]},
                  b10[["cycle", "type_simple", "location", "lean", "poll", "act", "resid"]].round(3), [SRC["538"], SRC["model"]],
                  f"In Senate and governor races of 2010-2022, results in Republican-leaning states ran more Republican than the polls and results in Democratic-leaning "
                  f"states more Democratic, by about {bb:.2f} points per point of lean (correlation {r:.2f})."))

    pe = J(F / "pollster_effects.json")
    t = pd.DataFrame({"pollster": [pe["display"][k] for k in pe["alpha"]], "house_effect": list(pe["alpha"].values()),
                      "polls": [pe["n"][k] for k in pe["alpha"]]})
    t = t[t.pollster.str.strip() != ""]
    show = t[t.polls >= 60].sort_values("house_effect")
    pg.add(pg.fig("house_effects", "Pollster house effects",
                  {"type": "bars", "horizontal": True, "cats": show.pollster.tolist(),
                   "series": [{"values": show.house_effect.round(2).tolist(), "colors": ["dem" if v > 0 else "rep" for v in show.house_effect],
                               "tips": [f"<b>{html.escape(p)}</b>: {sg(v, 2)} pts vs other polls of the same race ({n} polls)" for p, v, n in zip(show.pollster, show.house_effect, show.polls)]}],
                   "x": {"fmt": "signed1", "label": "vs other polls of the race (+ = more Democratic)"}},
                  t.sort_values("polls", ascending=False).round(3), [SRC["538"], SRC["model"]],
                  f"Each pollster's average lean against other polls of the same races, 2010-2022, shrunk toward zero for thin records. The chart shows the {len(show)} "
                  f"pollsters with 60 or more polls; the download has all {len(t)}. Polls paid for by a party or campaign lean about "
                  f"{pe['beta']:.1f} points toward their sponsor beyond the pollster's own effect."))
    return pg


# ---------------- E. off-cycle ----------------
def page_offcycle(D):
    pg = Page("offcycle", "Off-cycle elections", "Governor races in odd years and House special elections, set against their own polls "
              "and the national generic ballot: how they lean against the president, and how the special-election electorate has changed.",
              "Odd-year governor races 1999-2025 against their final polls; House special elections 2007-2026 against the generic ballot.")
    g = pd.read_csv(I / "governor_dataset.csv")
    o = g[(g.year % 2 == 1) & g.poll_avg.notna() & (g.contested == True) & (g.recall != True)].copy()  # noqa: E712
    o["miss"] = o.margin_2p - o.poll_avg
    o["against"] = np.where(o.pres_party == "D", -o.miss, o.miss)       # + = the result ran against the president's party
    o["njva"] = o.state.isin(["NJ", "VA"])
    off = {"NJ": -0.22, "VA": 0.22, "KY": -0.3, "LA": 0.0, "MS": 0.3, "WV": 0.15}
    pts = [pt(r.year + off.get(r.state, 0), r.against,
              f"<b>{NAME[r.state]} {r.year}</b> ({'Democratic' if r.pres_party == 'D' else 'Republican'} president)<br>Final polls {dr(r.poll_avg)} "
              f"({int(r.n_polls)} poll{'s' if r.n_polls > 1 else ''}), result {dr(r.margin_2p)}<br>{abs(r.against):.1f} pts "
              f"{'against' if r.against > 0 else 'toward'} the president's party",
              color="tint" if r.njva else "ochre", r=4 if r.njva else 3.2, label=r.state if r.njva else None, ldy=-6) for r in o.itertuples()]
    nj, rest = o[o.njva], o[~o.njva]
    pg.add(pg.fig("offyear_governors", "Odd-year governor races against their polls",
                  {"type": "xy", "height": 300, "series": [{"pts": pts}], "x": {"fmt": "year", "ticks": list(range(1999, 2026, 2))},
                   "y": {"fmt": "signed0", "label": "Result vs polls, against the president"}, "refs": [{"y": 0}],
                   "legend": [{"name": "New Jersey, Virginia (the year after a presidential election)", "color": "tint", "dot": True},
                              {"name": "Kentucky, Louisiana, Mississippi, West Virginia", "color": "ochre", "dot": True}]},
                  o.rename(columns={"pres_party": "president_party", "margin_2p": "result", "poll_avg": "final_polls", "miss": "result_minus_polls",
                                    "against": "against_president_party"})[["year", "state", "president_party", "final_polls", "n_polls", "result",
                                                                             "result_minus_polls", "against_president_party", "poll_source"]].round(2),
                  [SRC["538"], SRC["vh"], SRC["wiki"]],
                  f"Each odd-year governor race's result minus the average of its late polls, signed so that above zero means the "
                  f"result ran against the president's party. In New Jersey and Virginia, which vote the year after each presidential election, {int((nj.against > 0).sum())} "
                  f"of {len(nj)} races ran against the president's party (average {sg(nj.against.mean())} points). In the other odd-year races, {int((rest.against > 0).sum())} of {len(rest)} "
                  f"did ({sg(rest.against.mean())}). The polls are FiveThirtyEight's from the final two months up to 2023 and VoteHub's from the final three weeks for 2025. "
                  "Races without final polls are left out."))

    gb = pd.read_csv(I / "generic_ballot_daily.csv", parse_dates=["date"])
    gbs = gb.set_index("date").margin_2p
    spec = pd.read_csv(I / "house_specials.csv", parse_dates=["date"])
    spec = spec[~spec.multi_candidate.astype(bool) & spec.pvi.notna() & spec.margin_2p.notna()].sort_values("date").copy()
    spec["president"] = spec.date.map(president_on)
    spec["over"] = spec.margin_2p - 2 * spec.pvi                       # Democratic margin relative to the district's presidential lean
    spec["generic"] = spec.date.map(gbs)
    spec["vs_generic"] = spec.over - spec.generic
    spec["dyear"] = spec.date.dt.year + (spec.date.dt.dayofyear - 1) / 365.25
    spec["trailing_12m"] = [float(spec[(spec.date <= d) & (spec.date > d - pd.Timedelta(days=365))].over.mean()) for d in spec.date]
    months = pd.date_range(spec.date.min() + pd.Timedelta(days=180), spec.date.max(), freq="MS")
    trail = []
    for d in months:
        w = spec[(spec.date <= d) & (spec.date > d - pd.Timedelta(days=365))]
        if len(w) >= 2:
            trail.append(pt(d.year + (d.dayofyear - 1) / 365.25, w.over.mean(), f"{d:%b %Y}: specials' 12-month average {sg(w.over.mean())} ({len(w)} specials)"))
    gm = gbs[(gbs.index >= spec.date.min() - pd.Timedelta(days=60)) & (gbs.index <= spec.date.max())].resample("MS").mean().dropna()
    gline = [pt(d.year + (d.dayofyear + 14) / 365.25, v, f"{d:%b %Y}: generic ballot {dr(v)} (month's average)") for d, v in gm.items()]
    pts = [pt(r.dyear, r.over, f"<b>{r.state}-{'AL' if int(r.district) == 0 else int(r.district)}</b> {r.date.date()}<br>result {dr(r.margin_2p)} in a "
              f"{dr(2 * r.pvi)} seat: {sg(r.over)} vs its lean<br>generic ballot then {dr(r.generic)}: {sg(r.vs_generic)} against it",
              color="dem" if r.president == "D" else "rep", r=3.2, opacity=0.85) for r in spec.itertuples()]
    cut = pd.Timestamp("2017-01-20")
    pre, post = spec[spec.date < cut], spec[spec.date >= cut]
    by_pres = post.groupby("president").vs_generic.agg(["mean", "size"])
    pg.add(pg.fig("specials", "House special elections against the generic ballot, 2007-2026",
                  {"type": "xy", "height": 320, "series": [{"pts": pts},
                                                           {"name": "Generic ballot", "line": True, "markers": False, "color": "text", "width": 1.6, "pts": gline},
                                                           {"name": "Specials, 12-month average", "line": True, "markers": False, "color": "teal", "pts": trail}],
                   "x": {"fmt": "year", "ticks": list(range(2008, 2027, 2))}, "y": {"fmt": "dr0", "label": "Democratic margin vs district lean"},
                   "refs": [{"y": 0}], "vrefs": [{"x": 2017.05, "label": "2017"}],
                   "legend": [{"name": "Democratic president", "color": "dem", "dot": True}, {"name": "Republican president", "color": "rep", "dot": True},
                              {"name": "Generic-ballot polling average", "color": "text", "line": True}, {"name": "Specials, 12-month average", "color": "teal", "line": True}]},
                  spec.assign(date=spec.date.dt.date.astype(str))[["date", "state", "district", "president", "pvi", "margin_2p", "over", "generic",
                                                                     "vs_generic", "trailing_12m"]].rename(columns={
                      "over": "margin_minus_lean", "generic": "generic_ballot_avg", "vs_generic": "vs_generic_ballot"}).round(2),
                  [SRC["wiki"], SRC["cook"], SRC["538"], SRC["vh"]],
                  f"Each House special's Democratic margin minus its district's presidential lean (twice the Cook PVI), against the national "
                  f"generic-ballot polling average of the day. Before 2017, specials ran {more(pre.vs_generic.mean())} than the generic ballot on "
                  f"average ({len(pre)} races). Since 2017 they have run {more(post.vs_generic.mean())} ({len(post)} races): "
                  + " and ".join(f"{more(by_pres.loc[p, 'mean'])} under {'Democratic' if p == 'D' else 'Republican'} presidents ({int(by_pres.loc[p, 'size'])})"
                              for p in ("R", "D") if p in by_pres.index)
                  + ". The generic ballot is FiveThirtyEight's average to 2016, then a plain average of recent polls from FiveThirtyEight's and VoteHub's poll files."))
    DL.mkdir(parents=True, exist_ok=True)
    gb.to_csv(DL / "generic_ballot_daily.csv", index=False)
    DOWNLOADS.append({"file": "data/generic_ballot_daily.csv", "title": "Generic-ballot polling average by day, 1995-2026", "page": "offcycle",
                      "sources": [SRC["538"], SRC["vh"]]})
    pg.stats([(f"{int((nj.against > 0).sum())} of {len(nj)}", "New Jersey and Virginia governor races since 2001 that ran against the president's party, vs their polls"),
              (sg(pre.vs_generic.mean()), f"House specials vs the generic ballot before 2017, after district lean ({len(pre)} races)"),
              (sg(post.vs_generic.mean()), f"The same since 2017 ({len(post)} races)")])
    return pg


# ---------------- index ----------------
def page_index(D, pages):
    pg = Page("index", "Overview", "The historical record of American elections and their polls: eighty years of House votes, three decades of "
              "state results and polls, every governor race since 1998 and every House special since 2007, with downloads.",
              "Historical election data: vote shares, approval and incumbency, state and regional patterns, polling accuracy, off-cycle elections.")
    blurbs = {
        "votes": "The national House vote since 1946, the midterm penalty, and how far apart the states have pulled.",
        "approval": "Approval and midterm losses, when in a term the president's party pays, and the collapse of House incumbency.",
        "states": "Which states swing together, the error a state's districts share, and how governors run apart from partisanship.",
        "polling": "How far final polls have missed since 1998, which misses travel together, and pollster house effects.",
        "offcycle": "Odd-year governor races against their polls, and House special elections against the generic ballot.",
    }
    pg.add('<div class="sections">' + "".join(f'<a class="sec" href="{k}.html"><h3>{t}</h3><p>{blurbs[k]}</p></a>' for k, t in PAGES[1:-1]) + "</div>")
    if D["prov"]:
        pg.add('<p class="note">2026 counts are still being finalized. Charts that use them are marked <span class="prov">provisional</span> '
               "and will be updated when the results are certified.</p>")
    pg.p("Every chart has a download of the numbers it shows. <a href='sources.html'>Sources and downloads</a> sets out where the data "
         "comes from, how to credit it, and every file.")
    return pg


# ---------------- sources and downloads ----------------
def page_sources(D):
    pg = Page("sources", "Sources and downloads", "Where the data on these pages comes from, how to credit it, and every chart's numbers as a CSV.",
              "Data sources, licence and CSV downloads for the Election data pages.")
    pg.h2("Sources", "sources")
    w = "https://en.wikipedia.org/wiki/"
    pg.table(["Source", "What it provides", "Years"], [
        [f"<a href='{w}Main_Page'>Wikipedia</a>", "House, Senate, governor and presidential results; candidates and incumbents; House specials; "
         "2026 race pages and poll tables", "1946-2026"],
        ["<a href='https://www.cookpolitical.com'>Cook Political Report</a>, via Wikipedia", "District and state partisan lean (Cook PVI)", "2006-2026"],
        ["<a href='https://github.com/fivethirtyeight/data'>FiveThirtyEight</a> (ABC News)", "Polls from the final two months, with results; pollster ratings; "
         "generic-ballot average", "1995-2023"],
        ["FiveThirtyEight poll files, via the <a href='https://web.archive.org'>Internet Archive</a>", "Approval, generic-ballot, Senate, House and "
         "governor polls", "2016-2025"],
        ["<a href='https://votehub.com'>VoteHub</a>", "Senate, House, governor, generic-ballot and approval polls", "2025-2026"],
        ["<a href='https://www.presidency.ucsb.edu'>American Presidency Project</a> (UC Santa Barbara)", "Gallup presidential approval, "
         "compiled by Gerhard Peters", "1941-2021"],
        ["<a href='https://fred.stlouisfed.org'>FRED</a> (Federal Reserve Bank of St. Louis)", "Inflation, gas prices, income and unemployment "
         "from the BLS, BEA and EIA", "1946-2026"],
        ["<a href='https://www.fec.gov'>Federal Election Commission</a>", "Candidate fundraising totals", "2002-2026"],
        ["State election offices", "2026 official results", "2026"],
    ], num=(2,))
    pg.p("Each chart names the sources it draws on beside its download link.")
    pg.h2("Licence and credit", "licence")
    pg.p(f"The derived data on these pages and in the downloads is licensed "
         f"<a href='https://creativecommons.org/licenses/by-sa/4.0/'>{LICENCE}</a>. Share-alike follows from the tables adapted from Wikipedia, "
         "which is itself CC BY-SA 4.0. Please credit this site (Early Returns, earlyreturns.vikramrai.com) and the original sources named on each chart.")
    pg.p("Some figures are not this project's to license: Gallup's approval numbers (via the American Presidency Project) and Cook PVI are "
         "their publishers' figures, shown here with credit. Polls belong to the pollsters that conducted them.")
    pg.h2("Downloads", "downloads")
    rows = [[f"<a href='{d['file']}' download>{d['file'].split('/')[-1]}</a>", d["title"], f"<a href='{d['page']}.html'>{dict(PAGES)[d['page']]}</a>",
             "; ".join(d["sources"])] for d in DOWNLOADS]
    pg.table(["File", "Contents", "Page", "Sources"], rows)
    return pg


def main():
    D = load()
    built = dt.date.today().isoformat()
    OUT.mkdir(parents=True, exist_ok=True)
    for f in DL.glob("*.csv"):          # every download is rewritten below; this drops files of charts since removed
        f.unlink()
    pages = [page_votes(D), page_approval(D), page_states(D), page_polling(D), page_offcycle(D)]
    pages.insert(0, page_index(D, pages))
    pages.append(page_sources(D))
    for pg in pages:
        (OUT / ("index.html" if pg.key == "index" else f"{pg.key}.html")).write_text(pg.html(built), encoding="utf-8")
    sizes = {p.name: f"{p.stat().st_size / 1024:.0f} KB" for p in sorted(OUT.glob("*.html"))}
    print(f"site/history/: {len(pages)} pages, {len(DOWNLOADS)} downloads", sizes)


if __name__ == "__main__":
    main()
