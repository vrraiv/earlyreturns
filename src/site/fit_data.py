"""SI-12: the data behind the model pages' fit charts, gathered from the models' committed outputs into one file,
data/processed/model_fit_charts.json, which src/site/model.py draws. Run by hand when an output changes; the site build
only reads the result, so a rebuild gives the same bytes.

    python src/site/fit_data.py

Sources (planning/plan.js, SI-12):
  primaries        data/processed/primary_fit_daily.csv (src/model/primary_fit_daily.py: every day's chance of a
                   pledged majority under taper T, each race on values fitted without it)
  president        data/processed/pres_sim_asof.json (Stepwise) and pres_joint_fade_asof.json (Joint, JF): the
                   chance the Democrat reaches 270 at 100, 60, 30 and 7 days out, 2008 to 2020; results from
                   pres_backtest.json. Nothing from 2024 (held out until EC-9).
  house, senate    data/processed/backtest_asof_races.csv, polls and fundamentals: one forecast per race
  governors        data/processed/backtest_asof_govdesign_adopted_governor_races.csv, the frozen design's rows
                   (BACKTEST.md, GV-4): the governor rows of `backtest_asof.py --gov-design frozen --tag govdesign_adopted`
                   (the committed backtest_asof_races.csv holds the first design's). Checked on 2026-12-02: that run's
                   governor and Senate scores against the baseline equal backtest_asof_govdesign_adopted_vs_baseline.json
                   exactly (its House scores need the 2004 districts' file, which is not in the repo)
  specials         data/processed/special_polls_house.csv, all 68 races (P1: polls where there are any; the two
                   races the poll comparison excludes keep the prior, as P1 gives them) and
                   senate_specials_races.csv (L1 with F1, the special set)

  primary-endorsements  data/processed/primary_endorsement_cases.csv (src/model/primary_endorsement_cases.py, SI-13):
                   two candidates' share of the live field's endorsement points beside their national average, every
                   day, in 2008 D, 2016 R and 2020 D

Words (headings, labels, notes) are in src/site/model.json under each model's `fit`; only numbers are here.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "data" / "processed"
OUT = P / "model_fit_charts.json"
SHOWN = 0.05          # a candidate is drawn if his or her chance of a majority reaches 5% on some day
BINS = np.linspace(0, 1, 11)


def r4(x):
    return round(float(x), 4)


def primaries():
    d = pd.read_csv(P / "primary_fit_daily.csv")
    names = pd.read_csv(ROOT / "data" / "interim" / "primary_candidates.csv")
    out = []
    for contest, g in d.groupby("contest", sort=False):
        cycle, party = int(contest[:4]), contest[-1]
        nm = names[(names.cycle == cycle) & (names.party == party)]
        full = dict(zip(nm.candidate_key, nm.candidate))
        nominee = nm[nm.secured.notna()]
        days = sorted(g.as_of.unique())
        top = g.groupby("candidate_key")["majority"].max()
        shown = top[top >= SHOWN].sort_values(ascending=False).index.tolist()
        wide = g.pivot(index="as_of", columns="candidate_key", values="majority").reindex(days)
        series = [dict(key=c, name=full.get(c, c).split()[-1], full=full.get(c, c),
                       values=[r4(v) if pd.notna(v) else None for v in wide[c]]) for c in shown]
        none = g.groupby("as_of")["no_majority"].first().reindex(days)
        out.append(dict(contest=contest, days=days, series=series, no_majority=[r4(v) for v in none],
                        others=sorted(full.get(c, c) for c in top.index if c not in shown),
                        nominee=nominee.candidate.iat[0] if len(nominee) else None,
                        secured=nominee.secured.iat[0] if len(nominee) else None))
    return out


def president(asof_file, backtest_file):
    A = json.loads((P / asof_file).read_text(encoding="utf-8"))
    B = json.loads((P / backtest_file).read_text(encoding="utf-8"))["cells"]
    out = []
    for year in (2008, 2012, 2016, 2020):
        pts = [dict(days=d, p_dem=r4(A[f"{year}/{d}"]["p_dem_270_exact"]),
                    median=A[f"{year}/{d}"]["count_median_exact"], p10=A[f"{year}/{d}"]["count_p10_exact"],
                    p90=A[f"{year}/{d}"]["count_p90_exact"])
               for d in (100, 60, 30, 7) if f"{year}/{d}" in A]
        cell = next(B[k] for k in (f"{year}/7", f"{year}/30") if k in B)
        out.append(dict(year=year, points=pts, dem_won=bool(cell["winner"]["dem_won"]), dem_count=int(cell["count"]["actual"])))
    return out


def calibration(df):
    """Races grouped by the forecast chance of a Democratic win, in tenths: the mean forecast, the share won, the count."""
    df = df.dropna(subset=["p_dem", "actual"])
    won = (df["actual"] > 0).astype(float)
    b = np.clip(np.digitize(df["p_dem"], BINS[1:-1]), 0, 9)
    rows = []
    for i in range(10):
        m = b == i
        n = int(m.sum())
        if n:
            rows.append(dict(lo=r4(BINS[i]), hi=r4(BINS[i + 1]), n=n, forecast=r4(df["p_dem"][m].mean()),
                             won=r4(won[m].mean()), wins=int(won[m].sum())))
    return dict(races=int(len(df)), cycles=sorted(int(c) for c in df["cycle"].unique()), bins=rows)


def races(chamber):
    d = pd.read_csv(P / "backtest_asof_races.csv")
    return d[(d.variant == "polls_fundamentals") & (d.chamber == chamber)]


def governors():
    d = pd.read_csv(P / "backtest_asof_govdesign_adopted_governor_races.csv")
    return d[d.variant == "polls_fundamentals"]


def specials():
    h = pd.read_csv(P / "special_polls_house.csv")
    s = pd.read_csv(P / "senate_specials_races.csv")
    s = s[s.set == "special"]
    house = [dict(race=r.key, date=r.date, forecast=round(float(r.P1_mu), 2), actual=round(float(r.actual), 2),
                  polled=bool(r.polled)) for r in h.itertuples()]
    senate = [dict(race=r.race, date=r.date, forecast=round(float(r.mu_L1_F1), 2), actual=round(float(r.actual), 2),
                   polled=False) for r in s.itertuples()]
    return dict(house=house, senate=senate)


def endorsement_cases():
    d = pd.read_csv(P / "primary_endorsement_cases.csv")
    names = pd.read_csv(ROOT / "data" / "interim" / "primary_candidates.csv")
    out = []
    for (cycle, party), g in d.groupby(["cycle", "party"], sort=False):
        nm = names[(names.cycle == cycle) & (names.party == party)]
        full = dict(zip(nm.candidate_key, nm.candidate))
        days = sorted(g.day.unique())
        series = []
        for c in g.candidate_key.unique():
            h = g[g.candidate_key == c].set_index("day").reindex(days)
            r = lambda col: [round(float(v), 1) if pd.notna(v) else None for v in h[col]]   # noqa: E731
            series.append(dict(key=c, name=full.get(c, c).split()[-1], full=full.get(c, c),
                               endorsements=r("endorsement_share"), polls=r("national_average")))
        out.append(dict(contest=f"{cycle} {party}", days=days, series=series))
    return out


def main():
    out = {
        "primaries": primaries(),
        "president": president("pres_sim_asof.json", "pres_backtest.json"),
        "president-joint": president("pres_joint_fade_asof.json", "pres_backtest_pres_joint_fade_asof.json"),
        "house": calibration(races("house")),
        "senate": calibration(races("senate")),
        "governors": calibration(governors()),
        "specials": specials(),
        "primary-endorsements": endorsement_cases(),
    }
    assert all(p["year"] != 2024 for k in ("president", "president-joint") for p in out[k])
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("written", OUT)


if __name__ == "__main__":
    main()
