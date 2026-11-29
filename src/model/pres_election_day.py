"""EC-12: the assembled model's forecast on election day, 2008 to 2020 (ELECTORAL_COLLEGE.md, section 20).

Day 0 is the design of EC-2 to EC-6 at one more date. No stage's code or stored file is edited: this module calls
their functions, and writes files of its own.

  per date      built here at day 0 by the other dates' recipe: the state poll averages and counts, the national
                average (in each state's prior and in the national forecast), the undecided share, V's two numbers and
                F's weight for a polled district (fitted on earlier elections at day 0, 2000 among them), the even shift.
  the lag       zero at day 0: a national reading dated before election day is read (3 days at every other date). The
                undecided share's polls (2008 to 2016) must also have ended before election day.
  pooled        read, not refitted: the states' range R0 and the national range are evaluated at 0 days; the tails,
                the error structure, the district spread and the turnout weights are the ones of the 7-day forecast.
  scoring       section 16's functions, with the third benchmark B3 (the plain average of the final 7 days) beside it.
                The model wins an election if it is no worse than B3 on both the state error and the count error.

`build(d, lag)` is the one path. At d = 7 with the 3-day lag it must give back the stored 7-day forecast (a check).

Run:  python src/model/pres_election_day.py checks   (prints pass or fail only; no day-0 figure)
      python src/model/pres_election_day.py run      (writes pres_day0.json, pres_day0_backtest.json and two tables)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
from common import ROOT  # noqa: E402
import pres_nowcast as P  # noqa: E402
import pres_prior as PP  # noqa: E402
import pres_reversion as RV  # noqa: E402
import pres_errors as PE  # noqa: E402
import pres_sim as S  # noqa: E402
import pres_fund_blend as FB  # noqa: E402
import pres_backtest as BT  # noqa: E402

INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "data" / "processed"
DAY = 0
LAG0 = 0
FITS = (2000, 2004, 2008, 2012, 2016, 2020)        # elections with a day-0 table; 2000 and 2004 are fitted on only
SCORED = (2008, 2012, 2016, 2020)
HL = RV.HL
B3_DAYS = 7
TOL = 1e-9


# ------------------------------------------------------------------------------------------------ national inputs
def national_inputs():
    """Per election: the national margin series (t days before the election, m) and the undecided share's readings
    (tu, uu) with te, the days before the election their poll ended (the series' own readings have no end: te = tu).
    Mirrors pres_reversion.load and undecided_repo, which do not keep the end dates."""
    d = pd.read_csv(INTERIM / "president_national_poll_days.csv", parse_dates=["date", "election_date"])
    assert 2024 not in set(d.cycle), "2024 is held out"
    p = pd.read_csv(INTERIM / "president_general_polls.csv", low_memory=False)
    p = p[(p.geo == "US") & p.cycle.isin([2008, 2012, 2016]) & ~p.presumptive.astype(bool)].copy()
    p["h2h"] = p.head_to_head.fillna(False).astype(bool)
    p = p[p.h2h == p.groupby("poll_id").h2h.transform("max")]
    rank = {"lv": 0, "v": 1, "rv": 2, "a": 3}
    p["rank"] = p.population.fillna("lv").str.lower().map(rank).fillna(4)
    p = p[p["rank"] == p.groupby("poll_id")["rank"].transform("min")]
    g = p.groupby("poll_id").agg(cycle=("cycle", "first"), mid=("mid_date", "first"), end=("end_date", "first"),
                                 el=("election_date", "first"), d=("d_pct", "mean"), r=("r_pct", "mean")).reset_index()
    el = pd.to_datetime(g.el)
    g["t"] = (el - pd.to_datetime(g.mid)).dt.days.astype(float)
    g["te"] = (el - pd.to_datetime(g.end)).dt.days.astype(float)
    g["u"] = 100 - g.d - g.r
    out = {}
    for y in FITS:
        x = d[d.cycle == y]
        t = (x.election_date.iloc[0] - x.date).dt.days.values.astype(float)
        m = x.margin_2p.values.astype(float)
        if y in (2008, 2012, 2016):
            gy = g[g.cycle == y]
            tu, uu, te = gy.t.values, gy.u.values, gy.te.values
        else:
            tu, uu, te = t, (100 - x.d_pct - x.r_pct).values.astype(float), t
        out[y] = {"t": t, "m": m, "tu": tu, "uu": uu, "te": te}
    return out


def nat_avg(t, v, d, lag, te=None):
    """The national average at d days: readings dated at least `lag` days before the date, and always before it.
    With te (the zero lag only): the reading's poll must also have ended before the date."""
    ok = (t >= d + max(lag, 1)) & ~np.isnan(v)
    if te is not None and lag == 0:
        ok &= te >= d + 1
    if not ok.any():
        return np.nan
    return float(np.average(v[ok], weights=0.5 ** ((t[ok] - d) / HL)))


def national(NI, y, d, lag):
    n = NI[y]
    N = nat_avg(n["t"], n["m"], d, lag)
    u = nat_avg(n["tu"], n["uu"], d, lag, n["te"])
    return N, u, N * (1 - u / 100)


# ------------------------------------------------------------------------------------------------ the state centres
def build(q, R, L, votes, NI, d, lag, years=SCORED):
    """The cells of pres_sim.load for one date, by the other dates' recipe: the adopted blend fitted on the earlier
    elections at this date (from 2000), then the even shift to the national forecast."""
    assert PP.ADOPTED == "V"
    pc = PP.poll_cells(q, [(y, d) for y in FITS])
    A = {}
    for (y, _), c in pc.items():
        N, _, _ = national(NI, y, d, lag)
        l1 = np.array([L[(y - 4, s)] for s in PP.STATES])
        v = np.array([votes[(y - 4, s)] for s in PP.STATES])
        A[(y, d)] = dict(c, N=N, lean1=l1, v=v / v.sum(), prior0=N + l1, result=np.array([R[(y, s)][0] for s in PP.STATES]))
    cells, fits = {}, {}
    for y in years:
        a = A[(y, d)]
        tc = [(e, d) for e in FITS if e < y]
        th = PP.fit_V(A, tc, "prior0")
        w = PP.fit_F(A, tc, "prior0")
        mu = PP.estimate(a, "prior0", PP.w_V(th, a["n"]))
        N, u, natP = national(NI, y, d, lag)
        natF = FB.centre(y, d, natP)                    # the adopted national centre; at day 0 it is the polls'
        C = mu + (natF - float(a["v"] @ mu))
        cells[(y, d)] = {"states": list(PP.STATES), "mu": C, "mu0": np.asarray(mu, float).copy(), "result": a["result"].copy(),
                         "miss": a["result"] - C, "lean": a["lean1"].copy(), "prior0": a["prior0"].copy(), "n": a["n"].copy(),
                         "has": a["has"].copy(), "v": a["v"].copy(), "w": w, "natF": natF, "p": a["p"].copy()}
        fits[y] = {"V": [float(th[0]), float(th[1])], "F_for_districts": float(w), "N": N, "u": u, "natF": natF,
                   "fitted_on": [e for e, _ in tc]}
    return cells, fits


# ------------------------------------------------------------------------------------------------ the simulation
class Sim:
    """The stored design: the existing cells (never changed), the error structure, the national errors, the turnout
    candidate adopted in pres_sim.json."""

    def __init__(self):
        self.cells, self.E, self.q = S.load()
        self.ecells, self.Q, self.states = S.structure_cells(self.cells, PE.Demo())
        self.D = S.district_table()
        self.nat_err = S.range_errors(self.E)           # the blended centre's misses: what the national range is fitted on
        self.nat_err_polls = S.national_errors(self.E)
        self.sh, _, _ = S.shares()
        self.pop, self.vint = S.populations()
        self.turnout = json.loads((OUT / "pres_sim.json").read_text())["turnout"]["adopted"]

    def assemble(self, cell, y, d):
        """One election at one date. Only this election's cell is added, so the range, the tails and every other
        pooled fit see the elections before it exactly as the stored run did."""
        cells = dict(self.cells); cells[(y, d)] = cell
        v_over, lam = S.asof_weights(self.turnout, y, self.sh, self.pop, self.vint) if self.turnout else (None, None)
        m, meta = S.assemble(cells, self.q, self.D, self.ecells, self.Q, self.states, self.nat_err, y, d, "R0", v_override=v_over)
        meta = dict({k: v for k, v in meta.items() if k not in ("C", "C_sh", "c_own")})
        return m, meta, lam

    def outputs(self, cell, y, d):
        m, meta, lam = self.assemble(cell, y, d)
        dr = S.draws(len(self.states), m.L.shape[1], S.NSIM, S.SEED)
        o, _, _ = m.outputs(dr)
        return dict(o, meta=meta, turnout={"weights": self.turnout or "T0", "lambda": lam}), m


def same(a, b, tol=TOL):
    """Two stored structures equal by value."""
    if isinstance(a, dict):
        return isinstance(b, dict) and set(a) == set(b) and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple, np.ndarray)):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (float, int, np.floating, np.integer)) and not isinstance(a, bool) and b is not None:
        return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(a)))
    return a == b


# ------------------------------------------------------------------------------------------------ B3 and the scoring
def b3(q, T, states, y):
    """B3: the plain mean of the raw margin of every poll of the contest that ended in the final 7 days before the
    election; a contest with none takes the window's plain national average plus its lean four years earlier."""
    qy = q[q.cycle == y]
    el = qy.election.iloc[0]
    w = qy[(qy.end < el) & ((el - qy.end).dt.days <= B3_DAYS)]
    avg = w.groupby("geo").m.mean()
    nat = float(avg["US"])
    return {c: (float(avg[c]) if c in avg.index else nat + T[y - 4]["lean"][c]) for c in states + BT.DISTRICTS}


def score(outputs, T, states, q):
    cells, rows = {}, []
    for y in SCORED:
        cell = outputs[f"{y}/{DAY}"]
        rr = BT.contest_rows(cell, T[y], states, y, DAY)
        rows += rr
        B, binfo = BT.benchmarks(q, T, states, y, DAY)
        B["B3"] = b3(q, T, states, y)
        cells[y] = {"states": BT.groups(pd.DataFrame(rr)), **BT.top_scores(cell, T[y]),
                    "benchmarks": {k: BT.point_scores(B[k], T[y], states, T[y - 4]["votes"]) for k in B}, "B2_ladder": binfo}
    return cells, pd.DataFrame(rows)


def against_b3(cells):
    """The registered criterion, election by election: the model wins if it is no worse on both."""
    out = {}
    for y, c in cells.items():
        b = c["benchmarks"]["B3"]
        ms, bs = c["states"]["all56"]["rmse"], b["all56"]["rmse"]
        mc, bc = abs(c["count"]["error"]), abs(b["count_error"])
        out[int(y)] = {"model_state_error": ms, "B3_state_error": bs, "model_count_error": int(mc), "B3_count_error": int(bc),
                       "model_wrong_calls": c["states"]["all56"]["wrong"], "B3_wrong_calls": b["wrong"],
                       "model_count_median": c["count"]["median"], "B3_count": b["count"], "actual_count": c["count"]["actual"],
                       "wins_state_error": bool(ms <= bs), "wins_count": bool(mc <= bc), "model_wins": bool(ms <= bs and mc <= bc)}
    return out


# ------------------------------------------------------------------------------------------------ checks
def checks():
    ok = {}
    q, R, _, L, votes = PP.load_all()
    NI = national_inputs()
    E = RV.load()
    sim = Sim()
    stored = json.loads((OUT / "pres_sim_asof.json").read_text())
    T, states = BT.load_truth()
    qb = P.load(cycles=BT.SCORED)
    ok["no 2024 in the polls, the results, the national series or the stored outputs"] = (
        2024 not in set(q.cycle) and max(y for y, _ in R) <= 2020 and 2024 not in E and max(T) <= 2020
        and 2024 not in set(qb.cycle) and not any(k.startswith("2024") for k in stored))

    # the same recipe: the path at 7 days with the 3-day lag is the stored 7-day forecast
    ok["at 7 days with the 3-day lag, the national average and the undecided share are stage 3's (2000 to 2020)"] = all(
        abs(national(NI, y, 7, 3)[0] - float(E[y]["N"][7])) < TOL and abs(national(NI, y, 7, 3)[1] - float(E[y]["u"][7])) < TOL
        for y in FITS)
    c7, _ = build(q, R, L, votes, NI, 7, 3)
    ok["at 7 days with the 3-day lag, every state's centre, F's weight and the national forecast are the simulation's"] = all(
        np.allclose(c7[(y, 7)][k], sim.cells[(y, 7)][k], atol=TOL, rtol=0) for y in SCORED for k in ("mu", "mu0", "n", "prior0", "w", "natF"))
    keys = ("p_dem_270_exact", "count_pmf", "count_median_exact", "popular_vote", "gap", "tipping_point", "contests")
    par = True
    for y in SCORED:
        o, _ = sim.outputs(c7[(y, 7)], y, 7)
        s = stored[f"{y}/7"]
        par &= all(same(o[k], s[k], 1e-8) for k in keys) and same(o["meta"], s["meta"], 1e-8)
    ok["at 7 days with the 3-day lag, the simulated outputs are the stored 7-day forecast of each election, by value"] = par

    # day 0: the pooled fits are read, not refitted
    c0, _ = build(q, R, L, votes, NI, DAY, LAG0)
    pooled, ranges = True, True
    for y in SCORED:
        m, meta, lam = sim.assemble(c0[(y, DAY)], y, DAY)
        s = stored[f"{y}/7"]
        pooled &= all(same(meta[k], s["meta"][k], 1e-8) for k in ("rho", "theta", "national_range", "nu", "sigma_D", "district_changes"))
        pooled &= same(lam, s["turnout"]["lambda"], 1e-8)
        th, ab = meta["theta"], meta["national_range"]
        ranges &= bool(np.allclose(m.s ** 2, th[0] + th[1] / (1.0 + c0[(y, DAY)]["n"]), atol=1e-9))
        ranges &= abs(meta["sigma_N"] - math.sqrt(max(ab[0], S.NAT_FLOOR))) < 1e-12
    ok["at day 0 the range numbers, tails, structure, national range, district spread and turnout weight are the 7-day forecast's"] = pooled
    ok["at day 0 a state's range is a + b / (1 + n) and the national range is its intercept or its floor"] = ranges

    # the national figure by hand, one election
    d = pd.read_csv(INTERIM / "president_national_poll_days.csv", parse_dates=["date", "election_date"])
    x = d[(d.cycle == 2020) & (d.date < d.election_date)]
    age = (x.election_date - x.date).dt.days
    hand = float((x.margin_2p * 0.5 ** (age / 60.0)).sum() / (0.5 ** (age / 60.0)).sum())
    ok["the day-0 national average equals the formula applied by hand to 2020's series"] = abs(hand - national(NI, 2020, DAY, LAG0)[0]) < 1e-9

    # planted leaks at day 0
    leak = True
    for y in SCORED:
        el = q[q.cycle == y].election.iloc[0]
        add = q[(q.cycle == y) & (q.geo != "US")].groupby("geo").head(2).copy()
        add["end"] = el; add["m"] = add.m + 50
        if "start" in add:
            add["start"] = el - pd.Timedelta(days=2)
        a, b = PP.poll_cell(q, y, DAY), PP.poll_cell(pd.concat([q, add], ignore_index=True), y, DAY)
        leak &= all(np.array_equal(a[k], b[k], equal_nan=True) for k in ("has", "p", "n", "recent"))
    ok["a planted state poll ending on election day changes no state's average or count"] = leak
    leak = True
    for y in FITS:
        n = NI[y]
        N2 = dict(NI); N2[y] = dict(n, t=np.append(n["t"], [0.0, -1.0]), m=np.append(n["m"], [n["m"].mean() + 50] * 2),
                                    tu=np.append(n["tu"], [0.0, 2.0]), uu=np.append(n["uu"], [90.0, 90.0]),
                                    te=np.append(n["te"], [0.0, 0.0]))
        leak &= same(national(NI, y, DAY, LAG0), national(N2, y, DAY, LAG0), 0.0) if y in (2008, 2012, 2016) else True
        N3 = dict(NI); N3[y] = dict(n, t=np.append(n["t"], [0.0]), m=np.append(n["m"], [n["m"].mean() + 50]),
                                    tu=np.append(n["tu"], [0.0]), uu=np.append(n["uu"], [90.0]), te=np.append(n["te"], [0.0]))
        leak &= same(national(NI, y, DAY, LAG0), national(N3, y, DAY, LAG0), 0.0)
    ok["a planted national reading dated on election day, and a national poll ending on it, change nothing"] = leak
    n12 = NI[2012]
    ok["2012's eight national polls that ended on election day are not read by the undecided share"] = (
        int(((n12["tu"] >= 1) & (n12["te"] <= 0)).sum()) == 8)

    # B3 against the committed diagnostic
    top = json.loads((OUT / "pres_backtest_plain7.json").read_text())["windows"]["B"]["top"]
    okb = True
    for y in SCORED:
        ps = BT.point_scores(b3(qb, T, states, y), T[y], states, T[y - 4]["votes"])
        f = top[str(y)]["filled"]
        okb &= abs(ps["all56"]["rmse"] - f["rmse"]) < 1e-9 and ps["wrong"] == f["wrong"] and ps["count_error"] == f["count_error"]
    ok["B3 equals window B's filled figures in the committed plain-average file"] = okb

    for k, v in ok.items():
        print(("pass  " if v else "FAIL  ") + k)
    print(f"{sum(ok.values())} of {len(ok)} checks pass")
    if not all(ok.values()):
        raise SystemExit("a check failed")


# ------------------------------------------------------------------------------------------------ the run
def run():
    q, R, _, L, votes = PP.load_all()
    NI = national_inputs()
    sim = Sim()
    c0, fits = build(q, R, L, votes, NI, DAY, LAG0)
    outputs, ident, frame = {}, {}, []
    for y in SCORED:
        o, m = sim.outputs(c0[(y, DAY)], y, DAY)
        outputs[f"{y}/{DAY}"] = dict(o, day0=fits[y])
        ident[int(y)] = {"sigma_N": o["meta"]["sigma_N"], "sigma_eta": m.sigma_eta, "eta_flag": bool(m.eta_flag),
                         "pv_sd_sim": o["identities"]["pv_sd"], "nu": o["meta"]["nu"]}
        c = c0[(y, DAY)]
        for i, st in enumerate(c["states"]):
            frame.append({"cycle": y, "d": DAY, "state": st, "has": bool(c["has"][i]), "p": c["p"][i], "n": c["n"][i],
                          "prior0": c["prior0"][i], "V": c["mu0"][i], "centre": float(m.mu[i]), "range_sd": float(m.s[i]),
                          "result": c["result"][i]})
    assert not any(k.startswith("2024") for k in outputs), "2024 is held out"
    (OUT / "pres_day0.json").write_text(json.dumps(outputs, indent=0, default=float))
    pd.DataFrame(frame).to_csv(OUT / "pres_day0_frame.csv", index=False)

    T, states = BT.load_truth()
    qb = P.load(cycles=BT.SCORED)
    cells, df = score(outputs, T, states, qb)
    seven = json.loads((OUT / "pres_backtest.json").read_text())
    flags = BT.flags({f"{y}/{BT.LEAD}": cells[y] for y in SCORED})
    crit = against_b3(cells)
    pooled = {"states": BT.groups(df),
              "seven_days": seven["pooled"][str(BT.LEAD)]["states"]}
    res = {"outputs_file": "pres_day0.json", "fits": {int(y): v for y, v in fits.items()}, "identities": ident,
           "cells": {int(y): v for y, v in cells.items()}, "against_B3": crit,
           "elections_won_of_4": int(sum(v["model_wins"] for v in crit.values())),
           "flags_day0_reported": flags, "pooled": pooled,
           "seven_days_by_election": {int(y): {"state_error": seven["cells"][f"{y}/{BT.LEAD}"]["states"]["all56"]["rmse"],
                                               "wrong": seven["cells"][f"{y}/{BT.LEAD}"]["states"]["all56"]["wrong"],
                                               "count_error": seven["cells"][f"{y}/{BT.LEAD}"]["count"]["error"],
                                               "cover80": seven["cells"][f"{y}/{BT.LEAD}"]["states"]["all56"]["cover80"],
                                               "p_winner": seven["cells"][f"{y}/{BT.LEAD}"]["winner"]["p_winner"],
                                               "popular_vote_error": seven["cells"][f"{y}/{BT.LEAD}"]["popular_vote"]["error"]}
                                      for y in SCORED}}
    (OUT / "pres_day0_backtest.json").write_text(json.dumps(res, indent=1, default=float))
    df.to_csv(OUT / "pres_day0_contests.csv", index=False)

    print("the criterion, by election (model against B3):")
    for y, v in crit.items():
        print(f"  {y}: state error {v['model_state_error']:.2f} against {v['B3_state_error']:.2f}; count error "
              f"{v['model_count_error']} against {v['B3_count_error']} (median {v['model_count_median']}, B3 {v['B3_count']}, "
              f"actual {v['actual_count']}); wrong calls {v['model_wrong_calls']} against {v['B3_wrong_calls']}; "
              f"{'the model wins' if v['model_wins'] else 'B3 wins'}")
    print("elections won:", res["elections_won_of_4"], "of 4")
    print("\nday 0 beside 7 days, by election (state error; wrong calls; count error; 80% coverage; winner's chance; popular vote error):")
    for y in SCORED:
        c, s = cells[y], res["seven_days_by_election"][y]
        print(f"  {y}: day 0  {c['states']['all56']['rmse']:.2f}; {c['states']['all56']['wrong']}; {c['count']['error']:+d}; "
              f"{c['states']['all56']['cover80']:.3f}; {c['winner']['p_winner']:.3f}; {c['popular_vote']['error']:+.2f}"
              f"   | 7 days  {s['state_error']:.2f}; {s['wrong']}; {s['count_error']:+d}; {s['cover80']:.3f}; {s['p_winner']:.3f}; "
              f"{s['popular_vote_error']:+.2f}")
    a, b = pooled["states"]["all56"], pooled["seven_days"]["all56"]
    print(f"\npooled, all 56: day 0 state error {a['rmse']:.2f}, wrong {a['wrong']}, 80% coverage {a['cover80']:.3f}, 50% {a['cover50']:.3f}, "
          f"log loss {a['logloss']:.3f} | 7 days {b['rmse']:.2f}, {b['wrong']}, {b['cover80']:.3f}, {b['cover50']:.3f}, {b['logloss']:.3f}")
    print("\nbenchmarks at day 0 (state error; wrong calls; count error):")
    for y in SCORED:
        print(f"  {y}: " + "; ".join(f"{k} {v['all56']['rmse']:.2f}, {v['wrong']}, {v['count_error']:+d}" for k, v in cells[y]["benchmarks"].items()))
    print("\nthe six flags at day 0 (reported; they decide nothing):", json.dumps(flags, default=float))
    print("\nfits and identities:", json.dumps({"fits": res["fits"], "identities": ident}, indent=1, default=float))
    print("written: pres_day0.json pres_day0_frame.csv pres_day0_backtest.json pres_day0_contests.csv")


if __name__ == "__main__":
    {"checks": checks, "run": run}[sys.argv[1] if len(sys.argv) > 1 else "checks"]()
