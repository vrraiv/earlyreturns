"""The national range, the 1980 rung (ELECTORAL_COLLEGE.md, section 22), judged under section 21.

The range model is section 15's: sigma_N^2(d) = max(a + b * d, 1), fitted on days 7 to 150 of the elections before the
scored one. Two candidates, each against the baseline, Y first:
  baseline   least squares on the squared misses, elections from 1952
  Y          the same least squares, elections from 1980 (the start year alone)
  YL         the estimator rung's likelihood fit (the line written by its two ends), elections from 1980; its starts are
             Y's line, half of it and twice it. Declared as suggested by results.
Scored: 1996 to 2020 (seven elections: a minimum of four fitting elections from 1980). The score, the gates and the
flags are the estimator rung's (pres_national_range.py). The 7-day guard is computed here if every gate passes; the
state-odds guard is a module of its own and is run only then.

Run:  python src/model/pres_national_range_1980.py checks   (prints pass or fail only)
      python src/model/pres_national_range_1980.py run      (writes data/processed/pres_national_range_1980.json)
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
from common import ROOT  # noqa: E402
import pres_reversion as RV  # noqa: E402
import pres_sim as S  # noqa: E402
import pres_national_range as NR  # noqa: E402

OUT = ROOT / "data" / "processed"
START = 1980
MIN_FIT = 4
SCORED = tuple(range(START + 4 * MIN_FIT, 2021, 4))   # 1996 to 2020: seven elections
DAYS, EARLY = NR.DAYS, NR.EARLY
KINDS = ("Y", "YL")
GUARD7_TOL = 0.20


def from_start(nat_err):
    return {k: v for k, v in nat_err.items() if k[0] >= START}


def fit(nat_err, kind, before):
    if kind == "base":
        return S.national_range_ls(nat_err, before)
    sub = from_start(nat_err)
    return S.national_range_ls(sub, before) if kind == "Y" else NR.fit_L(sub, before)


def fits(nat_err, years=SCORED):
    return {y: {k: tuple(float(x) for x in fit(nat_err, k, y)) for k in ("base",) + KINDS} for y in years}


def score(nat_err, F, kind, y, days=DAYS):
    return float(np.mean([NR.logdens(F[y][kind], d, nat_err[(y, d)]) for d in days]))


def judge(nat_err, F, kind):
    g = np.array([score(nat_err, F, kind, y) - score(nat_err, F, "base", y) for y in SCORED])
    n = len(g)
    order = np.argsort(-g)
    early = float(np.mean([score(nat_err, F, kind, y, EARLY) - score(nat_err, F, "base", y, EARLY) for y in SCORED]))
    out = {"gain": float(g.mean()), "p_signflip": NR.signflip(g), "elections_better": int((g > 1e-12).sum()), "elections": n,
           "by_election": {int(y): {"base": score(nat_err, F, "base", y), "cand": score(nat_err, F, kind, y), "gain": float(x)}
                           for y, x in zip(SCORED, g)},
           "best_election": int(SCORED[order[0]]), "gain_without_best": float(np.delete(g, order[0]).mean()),
           "gain_without_best_two_reported": float(np.delete(g, order[:2]).mean()),
           "gain_early_dates": early,
           "gain_by_date": {int(d): float(np.mean([NR.logdens(F[y][kind], d, nat_err[(y, d)]) - NR.logdens(F[y]["base"], d, nat_err[(y, d)])
                                                   for y in SCORED])) for d in DAYS}}
    out["gate_positive"] = bool(out["gain"] > 0)
    out["gate_signflip"] = bool(out["p_signflip"] <= NR.P_PASS)
    out["passes_gates"] = bool(out["gate_positive"] and out["gate_signflip"])
    out["flag_one_election"] = bool(out["gain_without_best"] <= 0)
    out["flag_early_dates"] = bool(early < 0)
    if out["passes_gates"]:
        g7 = np.array([NR.logdens(F[y][kind], 7, nat_err[(y, 7)]) - NR.logdens(F[y]["base"], 7, nat_err[(y, 7)]) for y in SCORED])
        fall = float(-g7.mean())
        out["guard_7_day"] = {"mean_change": float(g7.mean()), "elections_worse": int((g7 < -1e-12).sum()),
                              "flagged": bool(fall > 0), "fails": bool(fall > GUARD7_TOL or (g7 < -1e-12).sum() >= n - 1),
                              "by_election": {int(y): float(x) for y, x in zip(SCORED, g7)}}
    else:
        out["guard_7_day"] = "not run: a gate failed"
    return out


def floor_report(F, years):
    """Where a + b * d is below the floor of 1, by side: (election, date) pairs among the scored dates."""
    return {k: [[int(y), int(d)] for y in years for d in DAYS if F[y][k][0] + F[y][k][1] * d < S.NAT_FLOOR] for k in ("base",) + KINDS}


def coverage(nat_err, F, years):
    out = {}
    for k in ("base",) + KINDS:
        z = np.array([abs(nat_err[(y, d)]) / S.sigma_nat(F[y][k], d) for y in years for d in DAYS])
        out[k] = {"p50": float(np.mean(z <= norm.ppf(0.75))), "p80": float(np.mean(z <= norm.ppf(0.90))), "n": int(len(z))}
    return out


# ------------------------------------------------------------------------------------------------ checks
def checks():
    ok = {}
    E = RV.load()
    nat_err = S.national_errors(E)
    ok["no 2024 in the national series"] = 2024 not in E and max(y for y, _ in nat_err) <= 2020
    ok["seven scored elections, 1996 to 2020, each fitted on at least four elections from 1980"] = (
        SCORED == (1996, 2000, 2004, 2008, 2012, 2016, 2020)
        and all(len({y for y, _ in from_start(nat_err) if y < e}) >= MIN_FIT for e in SCORED))
    F = fits(nat_err)
    stored = json.loads((OUT / "pres_national_range.json").read_text())
    ok["the baseline's lines and scores for the scored elections equal the estimator rung's stored ones"] = all(
        np.allclose(F[y]["base"], stored["fits"][str(y)]["base"], atol=1e-9)
        and abs(score(nat_err, F, "base", y) - stored["by_election"][str(y)]["base"]) < 1e-9 for y in SCORED)
    rng = np.random.default_rng(1980)
    a_t, b_t = 4.0, 0.10
    planted = {(y, d): float(rng.normal(0, np.sqrt(a_t + b_t * d))) for y in range(2000, 6000, 4) for d in RV.RANGE_DAYS}
    aY, bY = fit(planted, "Y", 10 ** 6); aL, bL = fit(planted, "YL", 10 ** 6)
    ok["planted misses from a known line: Y and YL both recover it"] = (
        abs(aY - a_t) < 0.3 and abs(bY - b_t) < 0.006 and abs(aL - a_t) < 0.15 and abs(bL - b_t) < 0.004)
    ne2 = {k: (v + 40.0 if k[0] < START else v) for k, v in nat_err.items()}
    ok["a fit from 1980 reads no earlier election: changing every earlier miss changes nothing"] = all(
        np.allclose(fit(ne2, k, y), F[y][k], atol=1e-9) for y in SCORED for k in KINDS)
    y0 = 2004
    ne3 = {k: (v + 30.0 if k[0] >= y0 else v) for k, v in nat_err.items()}
    ok["changing an election's own miss, and later ones, changes no range fitted before it"] = all(
        np.allclose(fit(ne3, k, y0), F[y0][k], atol=1e-9) for k in ("base",) + KINDS)
    good = True
    sub = from_start(nat_err)
    for y in SCORED:
        D, X = NR.rows(sub, y)
        good &= NR.nll(F[y]["YL"], D, X) <= NR.nll(F[y]["Y"], D, X) + 1e-6
        good &= F[y]["YL"][0] + F[y]["YL"][1] * NR.D_LO > 0 and F[y]["YL"][0] + F[y]["YL"][1] * NR.D_HI > 0
    ok["each YL fit is at least as likely as Y's line on its rows, and positive at both ends"] = bool(good)
    # added after the run (section 22): the check above is empty where Y's line is negative, so each fit is tested as a maximum
    top = True
    for y in SCORED + (2024,):
        a, b = fit(nat_err, "YL", y)
        D, X = NR.rows(sub, y)
        v = a + b * D
        g = np.array([np.sum((X ** 2 - v) / v ** 2), np.sum((X ** 2 - v) * D / v ** 2)])
        f0 = NR.nll((a, b), D, X)
        top &= bool(np.all(np.abs(g) / np.array([np.sum(1 / v), np.sum(D / v)]) < 1e-4))
        top &= all(NR.nll((a + da, b + db), D, X) >= f0 - 1e-9 for da in (-0.05, 0.05) for db in (-0.002, 0.002))
    ok["each YL fit, and the fit through 2020, is a maximum of the likelihood (score equations zero; small moves lower it)"] = bool(top)
    for k, v in ok.items():
        print(("pass  " if v else "FAIL  ") + k)
    print(f"{sum(ok.values())} of {len(ok)} checks pass")
    if not all(ok.values()):
        raise SystemExit("a check failed")


# ------------------------------------------------------------------------------------------------ the run
def run():
    E = RV.load()
    nat_err = S.national_errors(E)
    assert 2024 not in E
    F = fits(nat_err)
    res = {"scored": SCORED, "start": START, "min_fit": MIN_FIT, "candidates": {k: judge(nat_err, F, k) for k in KINDS}}
    res["fits"] = {int(y): {k: list(v) for k, v in F[y].items()} for y in SCORED}
    res["sigma_by_date"] = {int(y): {k: {int(d): S.sigma_nat(F[y][k], d) for d in DAYS} for k in F[y]} for y in SCORED}
    res["miss_by_date"] = {int(y): {int(d): float(nat_err[(y, d)]) for d in DAYS} for y in SCORED}
    res["coverage"] = coverage(nat_err, F, SCORED)
    res["floor_binds_at"] = floor_report(F, SCORED)
    F28 = {2024: {k: tuple(float(x) for x in fit(nat_err, k, 2024)) for k in ("base",) + KINDS}}     # fitted through 2020: what 2028 would use
    res["fit_through_2020"] = {k: {"a": F28[2024][k][0], "b": F28[2024][k][1],
                                   "sigma": {int(d): S.sigma_nat(F28[2024][k], d) for d in DAYS + (0,)},
                                   "floor_binds_at": [int(d) for d in DAYS + (0,) if F28[2024][k][0] + F28[2024][k][1] * d < S.NAT_FLOOR]}
                               for k in F28[2024]}
    day0 = json.loads((OUT / "pres_day0.json").read_text())
    res["day0_reported"] = {}
    for y in (2008, 2012, 2016, 2020):
        err = float(day0[f"{y}/0"]["day0"]["natF"]) - float(E[y]["result"])
        res["day0_reported"][y] = {"miss": err, **{f"sigma_{k}": S.sigma_nat(F[y][k], 0) for k in F[y]},
                                   **{f"gain_{k}": NR.logdens(F[y][k], 0, err) - NR.logdens(F[y]["base"], 0, err) for k in KINDS}}
    (OUT / "pres_national_range_1980.json").write_text(json.dumps(res, indent=1, default=float))
    for k in KINDS:
        c = res["candidates"][k]
        print(f"\n{k}: gain {c['gain']:+.4f} per election; better in {c['elections_better']} of {c['elections']}; sign-flip p {c['p_signflip']:.4f}"
              f" -> gates {'PASS' if c['passes_gates'] else 'FAIL'}")
        print(f"   flags: one election ({c['best_election']}; without it {c['gain_without_best']:+.4f}) {c['flag_one_election']}; "
              f"early dates ({c['gain_early_dates']:+.4f}) {c['flag_early_dates']}; without the best two (reported) {c['gain_without_best_two_reported']:+.4f}")
        print("   gain by date:", {d: round(v, 4) for d, v in c["gain_by_date"].items()})
        print("   by election:", {y: round(v["gain"], 3) for y, v in c["by_election"].items()})
        print("   7-day guard:", json.dumps(c["guard_7_day"], default=float))
    print("\nfitted (a, b) and sigma at 150 / 7 days: base | Y | YL")
    for y in SCORED:
        print(f"  {y}: " + " | ".join(f"({res['fits'][y][k][0]:6.2f}, {res['fits'][y][k][1]:.3f}) {res['sigma_by_date'][y][k][150]:5.2f}/{res['sigma_by_date'][y][k][7]:4.2f}"
                                     for k in ("base",) + KINDS))
    print("coverage:", json.dumps(res["coverage"], default=float))
    print("floor binds at:", json.dumps(res["floor_binds_at"]))
    print("fit through 2020:", json.dumps(res["fit_through_2020"], default=float))
    print("day 0, reported:", json.dumps(res["day0_reported"], default=float))
    print("written: pres_national_range_1980.json")


if __name__ == "__main__":
    {"checks": checks, "run": run}[sys.argv[1] if len(sys.argv) > 1 else "checks"]()
