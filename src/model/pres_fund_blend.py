"""The national centre blended with the fundamentals (adopted 2026-11-29, ELECTORAL_COLLEGE.md section 22).

  N(d)  = w'(d) * P(d) + (1 - w'(d)) * F(d)
  w'(d) = 1 - (1 - w(d)) * min(d, 150) / 150,   w(d) = (1/V_P(d)) / (1/V_P(d) + 1/V_F(d))

P(d) is the polls' national forecast (stage 3's), F(d) the fundamentals' prediction, V_P(d) the least-squares range
line from 1952 on the polls' own misses, V_F(d) the fundamentals' nested leave-one-out squared error. Every day d
has its own as-of inputs (at election day less d) and its own fit on the elections before the forecast one. At
day 0 the weight on the fundamentals is zero and the centre is the polls'.

`build` writes data/processed/pres_fund_blend.json for 1980 to 2020, days 7 to 150 (a few minutes). pres_sim and
pres_election_day read the centre through `centre`, which refuses a stale file.

  python src/model/pres_fund_blend.py build
  python src/model/pres_fund_blend.py checks
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import pres_fundamentals as F

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed"
FILE = OUT / "pres_fund_blend.json"
DAYS = tuple(range(7, 151))
FADE = 150.0
_CACHE = {}


def weight_on_polls(w, d):
    """w'(d): the precision weight w on the polls, with the fundamentals' share faded by min(d, 150) / 150."""
    return 1.0 - (1.0 - w) * min(float(d), FADE) / FADE


def inputs(days=DAYS, years=F.YEARS):
    """pres_fundamentals.load's rows for any days: the as-of inputs at election day less d."""
    h = pd.read_csv(F.INTERIM / "state_presidential_history.csv")
    nat = h.groupby("year").national_margin_2p.first()
    d = pd.read_csv(F.INTERIM / "president_national_poll_days.csv", parse_dates=["election_date"])
    assert 2024 not in set(d.cycle) and max(years) <= 2020, "2024 is held out"
    eldate = d.groupby("cycle").election_date.first()
    g = pd.read_csv(F.INTERIM / "gallup_approval.csv", parse_dates=["end"]).sort_values("end")
    M = F.monthly_changes()
    rows = []
    for y in years:
        sg = 1.0 if F.PARTY[y] == "D" else -1.0
        for dd in days:
            date = eldate[y] - pd.Timedelta(days=int(dd))
            z = F.econ_inputs(M, date)
            rows.append({"year": y, "d": int(dd), "sign": sg, "y": sg * float(nat[y]), "approval": F.approval_on(g, date) - 50,
                         "term": float(y in F.TERM_LIMITED), **z})
    return pd.DataFrame(rows)


def blend_at(X, NF, RES, y, dd):
    """One election at one day, fitted on the elections before it: the pieces and the blended centre."""
    earlier = [e for e in F.YEARS if e < y]
    pts = [(k, (NF[e][k] - RES[e]) ** 2) for e in earlier for k in range(7, 151) if np.isfinite(NF[e][k])]
    b, a = np.polyfit([p[0] for p in pts], [p[1] for p in pts], 1)
    D = X[(X.d == dd) & X.year.isin(earlier)].reset_index(drop=True)
    T = X[(X.d == dd) & (X.year == y)].iloc[0]
    f, pen, Vf, _ = F.fund_fit_and_var(D[F.PRIMARY].values.astype(float), D.y.values.astype(float), F.PEN_FLAGS)
    Fd = float(T.sign * F._pred_np(f, T[F.PRIMARY].values.astype(float)))
    Vp = max(a + b * dd, 1.0)
    P = float(NF[y][dd])
    w = (1 / Vp) / (1 / Vp + 1 / Vf)
    w2 = weight_on_polls(w, dd)
    return {"polls": P, "fund": Fd, "w_fund": 1.0 - w2, "centre": w2 * P + (1.0 - w2) * Fd, "pen": float(pen), "Vf": float(Vf), "Vp": float(Vp)}


def build(days=DAYS):
    X = inputs(days)
    assert not X[["approval", "term"] + [c for c in F.PRIMARY if c in X]].isna().any().any(), "a missing input"
    NF, RES = F.national_forecasts()
    out = {}
    for y in F.SCORED:
        out[str(y)] = {str(dd): blend_at(X, NF, RES, y, dd) for dd in days}
        print("  built", y, flush=True)
    FILE.write_text(json.dumps(out, indent=0), encoding="utf-8")
    _CACHE.clear()
    return out


def table():
    if "t" not in _CACHE:
        _CACHE["t"] = json.loads(FILE.read_text())
    return _CACHE["t"]


def centre(y, d, polls):
    """The adopted national centre for election y at d days out, given the polls' forecast there. Day 0 is the
    polls'. Refuses a file built on another polls' forecast."""
    if d == 0:
        return float(polls)
    r = table()[str(y)][str(int(d))]
    assert abs(r["polls"] - float(polls)) < 1e-9, f"pres_fund_blend.json is stale at {y}, {d} days: rebuild it"
    return float(r["centre"])


def errors(results):
    """(election, day) -> blended centre less the result, 1980 to 2020, days 7 to 150: what the national range is fitted on."""
    return {(int(y), int(d)): r["centre"] - float(results[int(y)]) for y, t in table().items() for d, r in t.items()}


def checks():
    ok = []

    def report(name, cond):
        ok.append(bool(cond))
        print(("PASS  " if cond else "FAIL  ") + name, flush=True)

    X5, L5 = inputs(F.DAYS), F.load()
    cols = ["year", "d", "sign", "y", "approval", "term", "index"]
    report("the inputs here equal pres_fundamentals.load on every used column at the five dates, 1952 to 2020",
           len(X5) == len(L5) == 90 and all(np.allclose(X5[c].values, L5[c].values, atol=1e-12, equal_nan=True) for c in cols))
    t = table()
    NF, RES = F.national_forecasts()
    report("the file covers 1980 to 2020 at every day from 7 to 150, with no missing value and no 2024",
           sorted(t) == [str(y) for y in F.SCORED] and all(sorted(map(int, v)) == list(DAYS) for v in t.values())
           and all(np.isfinite(list(r.values())).all() for v in t.values() for r in v.values()))
    bt = F.blend_backtest(L5, NF, RES, gamma=1.0)
    report("at the five dates the centre is the tested blend's, by value",
           max(abs(t[str(y)][str(d)]["centre"] - (bt[y][d]["err"] + RES[y])) for y in F.SCORED for d in F.DAYS) < 1e-9)
    st = json.loads((OUT / "pres_early_fundamentals.json").read_text())["error_by_election_and_day"]
    report("and gives back the stored run's errors (to its two decimals)",
           max(abs(round(t[str(y)][str(d)]["centre"] - RES[y], 2) - st[str(y)][str(d)][1]) for y in F.SCORED for d in F.DAYS) < 1e-9)
    report("the polls' forecast in the file is stage 3's at every day",
           max(abs(t[str(y)][str(d)]["polls"] - float(NF[y][d])) for y in F.SCORED for d in DAYS) < 1e-12)
    report("the weight on the fundamentals is between 0 and 1, and at most 0.02 at 7 days",
           all(0 <= r["w_fund"] <= 1 for v in t.values() for r in v.values()) and max(v["7"]["w_fund"] for v in t.values()) <= 0.02)
    report("the clamp: past 150 days the weight on polls is the precision weight; at day 0 it is 1",
           weight_on_polls(0.25, 260) == 0.25 and weight_on_polls(0.25, 150) == 0.25 and weight_on_polls(0.25, 0) == 1.0
           and centre(2020, 0, 3.21) == 3.21)
    # as-of: one election's line rebuilt after changing its result and every later one
    y0, dd = 2000, 45
    X = inputs((dd,))
    X2, RES2 = X.copy(), dict(RES)
    X2.loc[X2.year >= y0, "y"] += 10.0
    for y in RES2:
        if y >= y0:
            RES2[y] += 7.0
    r1, r2 = blend_at(X, NF, RES, y0, dd), blend_at(X2, NF, RES2, y0, dd)
    report("as-of: changing 2000's result and later ones leaves 2000's centre at 45 days unchanged, and it is the file's",
           abs(r1["centre"] - r2["centre"]) < 1e-9 and abs(r1["centre"] - t[str(y0)][str(dd)]["centre"]) < 1e-9)
    try:
        centre(2020, 7, t["2020"]["7"]["polls"] + 0.01); stale = False
    except AssertionError:
        stale = True
    report("a file built on another polls' forecast is refused", stale)
    print(f"{sum(ok)} of {len(ok)} checks pass")
    return all(ok)


def jumps():
    """Reported: the largest day-to-day move in the fundamentals' prediction and in the centre, by election."""
    t = table()
    return {y: {"fund": max(abs(v[str(d)]["fund"] - v[str(d - 1)]["fund"]) for d in DAYS[1:]),
                "centre_less_polls": max(abs((v[str(d)]["centre"] - v[str(d)]["polls"]) - (v[str(d - 1)]["centre"] - v[str(d - 1)]["polls"])) for d in DAYS[1:])}
            for y, v in t.items()}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "checks"
    if cmd == "build":
        build()
    elif cmd == "checks":
        sys.exit(0 if checks() else 1)
    elif cmd == "jumps":
        print(json.dumps(jumps(), indent=1))
