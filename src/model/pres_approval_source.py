"""Which series replaces Gallup's presidential approval for 2028 (Gallup stopped publishing in February 2026).

A choice of source, run once (2026-11-29); not a candidate under ELECTORAL_COLLEGE.md section 21. The standard was
put to the user before any value was read:

  gap_P(m)    = Gallup(m) - P(m), one value per pollster per calendar month (mean of polls ending in the month)
  o_T, o_B    = mean gap over Trump's months, over Biden's months (538 archive, polls ending before 2024-06-08,
                months January 2017 to May 2024)
  carry-over  = |o_B - o_T|                                   limit 1.5 approval points
  month error = RMS over Biden's months of (gap_P(m) - o_T)   limit 3.0 approval points

Populations follow the future feed (Wikipedia's poll tables): Gallup adults, Reuters/Ipsos adults, Economist/YouGov
registered voters. The 2025 overlap (VoteHub; Gallup published through 2025) is a separate check outside the fit and
decides nothing. Correlation of monthly changes is reported and decides nothing.

  python src/model/pres_approval_source.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed" / "pres_approval_source.json"
CUTOFF = pd.Timestamp("2024-06-08")      # 150 days before election day 2024: nothing ending on or after it is loaded
LAST_MONTH = pd.Period("2024-05", "M")
LIMIT_CARRY, LIMIT_MONTH = 1.5, 3.0
SOURCES = {"Reuters/Ipsos": ("Ipsos", "Reuters", "a"), "Economist/YouGov": ("YouGov", "Economist", "rv")}


def latest(src, name):
    return sorted((ROOT / "data" / "raw" / src).glob(f"*/{name}"))[-1]


def archive():
    h = pd.read_csv(latest("538_wayback", "president_approval_polls_historical.csv"), low_memory=False)
    h["end"] = pd.to_datetime(h.end_date, format="%m/%d/%y", errors="coerce")
    h = h[h.end < CUTOFF].copy()
    h["m"] = h.end.dt.to_period("M")
    return h[h.m <= LAST_MONTH]


def monthly(d):
    return d.groupby(["politician", "m"]).yes.mean()


def votehub_2025():
    vh = json.loads(latest("votehub", "polls.json").read_text(encoding="utf-8"))
    rows = []
    for x in vh:
        if x.get("poll_type") != "approval" or x.get("subject") != "Donald Trump":
            continue
        ap = [a["pct"] for a in x["answers"] if a["choice"] == "Approve"]
        if not ap:
            continue
        rows.append({"pollster": x.get("pollster"), "sponsors": "|".join(x.get("sponsors") or []),
                     "pop": str(x.get("population")).lower(), "end": pd.Timestamp(x["end_date"]), "yes": float(ap[0])})
    d = pd.DataFrame(rows)
    d = d[d.end.dt.year == 2025].copy()
    d["m"] = d.end.dt.to_period("M")
    return d


def run():
    h = archive()
    G = monthly(h[h.pollster.eq("Gallup") & h.population.eq("a")])
    v = votehub_2025()
    G25 = v[v.pollster.eq("Gallup")].groupby("m").yes.mean()
    out = {"cutoff": str(CUTOFF.date()), "limits": {"carry_over": LIMIT_CARRY, "month_error": LIMIT_MONTH}, "sources": {}}
    for name, (pollster, sponsor, pop) in SOURCES.items():
        P = monthly(h[h.pollster.eq(pollster) & h.sponsors.astype(str).eq(sponsor) & h.population.eq(pop)])
        gap = (G - P).dropna()
        gT, gB = gap["Donald Trump"], gap["Joe Biden"]
        oT, oB, oAll = float(gT.mean()), float(gB.mean()), float(gap.mean())
        carry = abs(oB - oT)
        month_err = float(np.sqrt(((gB - oT) ** 2).mean()))
        both = pd.concat([G, P], axis=1, keys=["g", "p"]).dropna()
        chg = both.groupby(level=0).diff().dropna()
        vp = v[v.pollster.eq(pollster) & v.sponsors.str.contains(sponsor) & v["pop"].eq(pop)]
        g25 = (G25 - vp.groupby("m").yes.mean()).dropna()
        out["sources"][name] = {
            "population": pop, "months_trump": int(len(gT)), "months_biden": int(len(gB)),
            "offset_trump": round(oT, 2), "offset_biden": round(oB, 2), "offset_pooled": round(oAll, 2),
            "gap_sd_trump": round(float(gT.std()), 2), "gap_sd_biden": round(float(gB.std()), 2),
            "carry_over": round(carry, 2), "month_error": round(month_err, 2),
            "month_error_reverse": round(float(np.sqrt(((gT - oB) ** 2).mean())), 2),
            "corr_monthly_changes": round(float(chg.g.corr(chg.p)), 2),
            "corr_levels_trump": round(float(both.loc["Donald Trump"].corr().iloc[0, 1]), 2),
            "corr_levels_biden": round(float(both.loc["Joe Biden"].corr().iloc[0, 1]), 2),
            "passes": bool(carry <= LIMIT_CARRY and month_err <= LIMIT_MONTH),
            "check_2025": {"months": int(len(g25)), "polls": int(len(vp)),
                           "mean_gap": round(float(g25.mean()), 2) if len(g25) else None,
                           "mean_error_with_pooled_offset": round(float((g25 - oAll).mean()), 2) if len(g25) else None,
                           "mean_error_with_trump_offset": round(float((g25 - oT).mean()), 2) if len(g25) else None,
                           "rms_error_with_pooled_offset": round(float(np.sqrt(((g25 - oAll) ** 2).mean())), 2) if len(g25) else None},
        }
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    run()
