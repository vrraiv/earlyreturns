"""The refitted national range against the adopted one, on the blended centre (ELECTORAL_COLLEGE.md section 22,
the early fundamentals' adoption, 2026-11-29). Reported once; it decides nothing unless a guard's line is crossed,
which goes to the user.

Three states:
  A  the polls' centre, the adopted range (the stored outputs before the adoption)
  B  the blended centre, the adopted range fitted on the polls' own misses
  C  the blended centre, the range refitted on the blended centre's misses (the forecast after the adoption)

This compares B with C, at 7 days and at day 0, 2008 to 2020: the same centres, two national ranges. B is built
here and written to no forecast output.

  python src/model/pres_fund_adopt_report.py
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

import pres_sim as S
import pres_prior as PP
import pres_backtest as BT
import pres_election_day as ED
import pres_state_odds_guard as G
import pres_fund_blend as FB

OUT = Path(__file__).resolve().parents[2] / "data" / "processed"
SCORED = (2008, 2012, 2016, 2020)
RANGE_SCORED = (1996, 2000, 2004, 2008, 2012, 2016, 2020)     # the elections the adopted range can be fitted for
DATES = (150, 100, 60, 30, 7, 0)


def lines(sim, y):
    return S.national_range(sim.nat_err_polls, y), S.national_range(sim.nat_err, y)


def run():
    sim = ED.Sim()
    T, states = BT.load_truth()
    q, R, _, L, votes = PP.load_all()
    c0, _ = ED.build(q, R, L, votes, ED.national_inputs(), 0, ED.LAG0)
    out = {"by_election": {}, "lines": {}, "floor": {}}
    for y in RANGE_SCORED + (2024,):
        ab_b, ab_c = lines(sim, y)
        out["lines"][y] = {"B": {"a": ab_b[0], "b": ab_b[1], "sigma": {d: S.sigma_nat(ab_b, d) for d in DATES}},
                           "C": {"a": ab_c[0], "b": ab_c[1], "sigma": {d: S.sigma_nat(ab_c, d) for d in DATES}}}
        out["floor"][y] = {k: [d for d in DATES if ab[0] + ab[1] * d <= S.NAT_FLOOR] for k, ab in (("B", ab_b), ("C", ab_c))}
    # the 7-day guard's measure: the national log density at 7 days, on the blended centre's miss
    g7 = {}
    for y in RANGE_SCORED:
        ab_b, ab_c = lines(sim, y)
        e = sim.nat_err[(y, 7)]
        g7[y] = {"miss": e, "B": float(norm.logpdf(e, 0, S.sigma_nat(ab_b, 7))), "C": float(norm.logpdf(e, 0, S.sigma_nat(ab_c, 7)))}
    ch = np.array([g7[y]["C"] - g7[y]["B"] for y in RANGE_SCORED])
    out["guard_7_day"] = {"by_election": g7, "mean_change": float(ch.mean()), "elections_lower": int((ch < -1e-12).sum()),
                          "flag": bool(ch.mean() < 0), "would_fail": bool(ch.mean() < -0.20 or (ch < -1e-12).sum() >= len(ch) - 1)}
    worse = 0
    for y in SCORED:
        res = {}
        for d, cell in ((7, sim.cells[(y, 7)]), (0, c0[(y, 0)])):
            m, meta, _ = sim.assemble(cell, y, d)
            ab_b, ab_c = lines(sim, y)
            assert abs(meta["sigma_N"] - S.sigma_nat(ab_c, d)) < 1e-12, "the assembly's range is not the refitted one"
            models = {"B": G.with_range(m, S.sigma_nat(ab_b, d)), "C": G.with_range(m, S.sigma_nat(ab_c, d))}
            r = {}
            for k, mk in models.items():
                dr = S.draws(len(sim.states), mk.L.shape[1], S.NSIM, S.SEED)
                o, _, _ = mk.outputs(dr)
                sc = BT.state_scores(pd.DataFrame(BT.contest_rows(o, T[y], states, y, d)))
                loss, wrong, wrong_ev = G.loss(G.probabilities(mk, dr), T[y])
                r[k] = {"sigma_N": mk.sigma_N if hasattr(mk, "sigma_N") else None, "ev_weighted_log_loss": loss, "wrong": wrong,
                        "state_log_loss": sc["logloss"], "cover80": sc["cover80"], "cover50": sc["cover50"],
                        "p_dem_270": float(o["p_dem_270_exact"]), "count_p10": o["count_p10_exact"], "count_p90": o["count_p90_exact"]}
            if d == 7:
                seeds = [G.loss(G.probabilities(models["B"], S.draws(len(sim.states), m.L.shape[1], S.NSIM, s)), T[y])[0] for s in S.MC_SEEDS]
                r["seed_noise"] = max(seeds) - min(seeds)
                r["worse"] = bool(r["C"]["ev_weighted_log_loss"] - r["B"]["ev_weighted_log_loss"] > r["seed_noise"])
                worse += r["worse"]
            res[d] = r
        out["by_election"][y] = res
    ch = [out["by_election"][y][7]["C"]["ev_weighted_log_loss"] - out["by_election"][y][7]["B"]["ev_weighted_log_loss"] for y in SCORED]
    out["guard_state_odds"] = {"change_by_election": dict(zip(SCORED, ch)), "mean_change": float(np.mean(ch)), "elections_worse": int(worse),
                               "flag": bool(worse > 0), "would_fail": bool(worse >= 3)}
    out["pooled"] = {str(d): {k: {m_: float(np.mean([out["by_election"][y][d][k][m_] for y in SCORED])) for m_ in ("ev_weighted_log_loss", "state_log_loss", "cover80", "cover50")}
                              for k in ("B", "C")} for d in (7, 0)}
    out["largest_day_to_day_move"] = FB.jumps()
    (OUT / "pres_fund_adopt_report.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("lines", "floor", "guard_7_day", "guard_state_odds", "pooled", "largest_day_to_day_move")}, indent=1, default=float))


if __name__ == "__main__":
    run()
