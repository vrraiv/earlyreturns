"""The national range, the estimator rung (ELECTORAL_COLLEGE.md, section 22), judged under section 21.

The range model is section 15's, unchanged: sigma_N^2(d) = max(a + b * d, 1), fitted on the squared misses of the
national forecast (nowcast x (1 - u / 100)) at every day from 7 to 150, on the elections before the scored one, from 1952.
  baseline   (a, b) by least squares on the squared misses (pres_sim.national_range_ls)
  L          (a, b) by Gaussian likelihood on the same rows. The line is written by its two ends, v7 > 0 and v150 > 0,
             so the variance is positive on the fitted days and nothing else is constrained. The floor is applied after.
Score: for each election 1960 to 2020, the Gaussian log density of the result at 150, 100, 60, 30 and 7 days, averaged
over the dates; the gain is the mean over the 16 elections of L's score less the baseline's.
Gates: positive gain; the exact election-level sign-flip at p <= 0.05 (no shuffle: no feature enters; no simulation).
Flags: the gain is not positive with the best election left out; the gain at 150, 100 and 60 days alone is negative.
The guards (the 7-day guard and the state-odds guard) are computed only if every gate passes.

Run:  python src/model/pres_national_range.py checks   (prints pass or fail only)
      python src/model/pres_national_range.py run      (writes data/processed/pres_national_range.json)
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
from common import ROOT  # noqa: E402
import pres_reversion as RV  # noqa: E402
import pres_sim as S  # noqa: E402

OUT = ROOT / "data" / "processed"
SCORED = tuple(range(1960, 2021, 4))                # 16 elections; 1952 and 1956 are fitted on only
DAYS = (150, 100, 60, 30, 7)
EARLY = (150, 100, 60)
D_LO, D_HI = min(RV.RANGE_DAYS), max(RV.RANGE_DAYS)  # 7 and 150: the ends the line is written by
P_PASS = 0.05
MIN_END = 0.01


# ------------------------------------------------------------------------------------------------ the two fits
def rows(nat_err, before):
    r = [(d, err) for (y, d), err in nat_err.items() if y < before]
    return np.array([x[0] for x in r], float), np.array([x[1] for x in r], float)


def line(ends):
    b = (ends[1] - ends[0]) / (D_HI - D_LO)
    return ends[0] - b * D_LO, b


def nll(ab, D, X):
    v = ab[0] + ab[1] * D
    if (v <= 0).any():
        return np.inf
    return 0.5 * float(np.sum(np.log(2 * np.pi * v) + X ** 2 / v))


def fit_L(nat_err, before):
    """(a, b) by Gaussian likelihood, the line written by its two ends (both positive). Three starts: the baseline's
    line (ends raised to MIN_END if not positive), half of it and twice it; the best likelihood is kept."""
    D, X = rows(nat_err, before)
    a0, b0 = S.national_range_ls(nat_err, before)
    e0 = np.maximum(np.array([a0 + b0 * D_LO, a0 + b0 * D_HI]), MIN_END)
    best = None
    for k in (1.0, 0.5, 2.0):
        o = minimize(lambda z: nll(line(np.exp(z)), D, X), np.log(e0 * k), method="Nelder-Mead",
                     options={"xatol": 1e-10, "fatol": 1e-12, "maxiter": 20000, "maxfev": 20000})
        if best is None or o.fun < best.fun - 1e-12:
            best = o
    a, b = line(np.exp(best.x))
    return float(a), float(b)


def fits(nat_err, years=SCORED):
    return {y: {"base": S.national_range_ls(nat_err, y), "L": fit_L(nat_err, y)} for y in years}


# ------------------------------------------------------------------------------------------------ the score
def logdens(ab, d, err):
    return float(norm.logpdf(err, 0.0, S.sigma_nat(ab, d)))


def scores(nat_err, F, days=DAYS, years=SCORED):
    """Per election: the mean over the dates of the log density, for each side."""
    return {y: {k: float(np.mean([logdens(F[y][k], d, nat_err[(y, d)]) for d in days])) for k in ("base", "L")} for y in years}


def signflip(g):
    """Exact one-sided p for mean gain > 0 over every sign pattern of the elections."""
    g = np.asarray(g, float)
    n = len(g)
    signs = 1.0 - 2.0 * ((np.arange(2 ** n)[:, None] >> np.arange(n)[None, :]) & 1)
    return float(np.mean(signs @ g / n >= g.mean() - 1e-12))


def judge(nat_err, F):
    sc = scores(nat_err, F)
    g = np.array([sc[y]["L"] - sc[y]["base"] for y in SCORED])
    gain, p = float(g.mean()), signflip(g)
    best = int(np.argmax(g))
    without = float(np.delete(g, best).mean())
    se = scores(nat_err, F, days=EARLY)
    early = float(np.mean([se[y]["L"] - se[y]["base"] for y in SCORED]))
    out = {"gain": gain, "p_signflip": p, "elections_better": int((g > 1e-12).sum()), "elections": len(g),
           "by_election": {int(y): {"base": sc[y]["base"], "L": sc[y]["L"], "gain": float(x)} for y, x in zip(SCORED, g)},
           "gate_positive": bool(gain > 0), "gate_signflip": bool(p <= P_PASS),
           "best_election": int(SCORED[best]), "gain_without_best": without, "flag_one_election": bool(without <= 0),
           "gain_early_dates": early, "flag_early_dates": bool(early < 0)}
    out["passes_gates"] = bool(out["gate_positive"] and out["gate_signflip"])
    return out


def coverage(nat_err, F, years):
    out = {}
    for k in ("base", "L"):
        z = np.array([abs(nat_err[(y, d)]) / S.sigma_nat(F[y][k], d) for y in years for d in DAYS])
        out[k] = {"p50": float(np.mean(z <= norm.ppf(0.75))), "p80": float(np.mean(z <= norm.ppf(0.90))), "n": int(len(z))}
    return out


# ------------------------------------------------------------------------------------------------ checks
def checks():
    ok = {}
    E = RV.load()
    nat_err = S.national_errors(E)
    ok["no 2024 in the national series"] = 2024 not in E and max(y for y, _ in nat_err) <= 2020
    ok["18 elections from 1952, each with a national forecast at the five dates and at every fitted day"] = (
        sorted({y for y, _ in nat_err}) == list(range(1952, 2021, 4))
        and all((y, d) in nat_err for y in range(1952, 2021, 4) for d in RV.RANGE_DAYS))
    stored = json.loads((OUT / "pres_sim.json").read_text())["national_range"]
    ok["the baseline's line as of 2008 to 2020 equals the one stored in pres_sim.json"] = all(
        np.allclose(S.national_range_ls(nat_err, y), (stored[str(y)]["a"], stored[str(y)]["b"]), atol=1e-9) for y in (2008, 2012, 2016, 2020))
    # planted misses from a known line: both fits recover it
    rng = np.random.default_rng(22)
    a_t, b_t = 4.0, 0.10
    planted = {(y, d): float(rng.normal(0, np.sqrt(a_t + b_t * d))) for y in range(0, 4000, 4) for d in RV.RANGE_DAYS}
    aL, bL = fit_L(planted, 10 ** 6)
    aB, bB = S.national_range_ls(planted, 10 ** 6)
    ok["planted misses from a known line: the likelihood fit recovers it"] = abs(aL - a_t) < 0.15 and abs(bL - b_t) < 0.004
    ok["planted misses from a known line: the baseline recovers it"] = abs(aB - a_t) < 0.3 and abs(bB - b_t) < 0.006
    # the likelihood fit is at least as likely as the baseline's line wherever that line is positive, and positive at both ends
    F = fits(nat_err)
    good = True
    for y in SCORED:
        D, X = rows(nat_err, y)
        good &= nll(F[y]["L"], D, X) <= nll(F[y]["base"], D, X) + 1e-6
        good &= F[y]["L"][0] + F[y]["L"][1] * D_LO > 0 and F[y]["L"][0] + F[y]["L"][1] * D_HI > 0
    ok["each likelihood fit is at least as likely as the baseline's line on its rows, and positive at both ends"] = bool(good)
    # an election's own result changes no range fitted before it
    y0 = 1988
    ne2 = {k: (v + 30.0 if k[0] >= y0 else v) for k, v in nat_err.items()}
    ok["changing an election's own miss, and later ones, changes no range fitted before it"] = (
        np.allclose(fit_L(ne2, y0), F[y0]["L"], atol=1e-9) and np.allclose(S.national_range_ls(ne2, y0), F[y0]["base"], atol=1e-12))
    g = np.array([3.0, 1.0, 2.0, -0.5])
    ok["the sign-flip test on made-up gains: all positive 1/16; one loss, the smallest move, 2/16"] = (
        abs(signflip(np.abs(g)) - 1 / 16) < 1e-12 and abs(signflip(g) - 2 / 16) < 1e-12)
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
    res = judge(nat_err, F)
    res["fits"] = {int(y): {k: [float(v[0]), float(v[1])] for k, v in F[y].items()} for y in SCORED}
    res["sigma_by_date"] = {int(y): {k: {int(d): S.sigma_nat(F[y][k], d) for d in DAYS} for k in ("base", "L")} for y in SCORED}
    res["miss_by_date"] = {int(y): {int(d): float(nat_err[(y, d)]) for d in DAYS} for y in SCORED}
    res["gain_by_date"] = {int(d): float(np.mean([logdens(F[y]["L"], d, nat_err[(y, d)]) - logdens(F[y]["base"], d, nat_err[(y, d)])
                                                  for y in SCORED])) for d in DAYS}
    res["coverage"] = {"1960_2020": coverage(nat_err, F, SCORED), "1980_2020": coverage(nat_err, F, tuple(range(1980, 2021, 4)))}
    day0 = json.loads((OUT / "pres_day0.json").read_text())
    res["day0_reported"] = {}
    for y in (2008, 2012, 2016, 2020):
        err = float(day0[f"{y}/0"]["day0"]["natF"]) - float(E[y]["result"])
        res["day0_reported"][y] = {"miss": err, "sigma_base": S.sigma_nat(F[y]["base"], 0), "sigma_L": S.sigma_nat(F[y]["L"], 0),
                                   "gain": logdens(F[y]["L"], 0, err) - logdens(F[y]["base"], 0, err)}
    res["guards"] = "not run: a gate failed" if not res["passes_gates"] else "to run: every gate passed"
    (OUT / "pres_national_range.json").write_text(json.dumps(res, indent=1, default=float))
    print(f"gain {res['gain']:+.4f} per election; better in {res['elections_better']} of {res['elections']}; sign-flip p {res['p_signflip']:.4f}")
    print(f"gates: positive {res['gate_positive']}, sign-flip {res['gate_signflip']} -> {'PASSES' if res['passes_gates'] else 'FAILS'}")
    print(f"flags: one election ({res['best_election']}; gain without it {res['gain_without_best']:+.4f}) {res['flag_one_election']}; "
          f"early dates (gain {res['gain_early_dates']:+.4f}) {res['flag_early_dates']}")
    print("gain by date:", {d: round(v, 4) for d, v in res["gain_by_date"].items()})
    print("\nby election: fitted (a, b) base | L; sigma at 150 and 7 base | L; score base, L, gain")
    for y in SCORED:
        f, s, b = res["fits"][y], res["sigma_by_date"][y], res["by_election"][y]
        print(f"  {y}: ({f['base'][0]:6.2f}, {f['base'][1]:.3f}) | ({f['L'][0]:6.2f}, {f['L'][1]:.3f});  {s['base'][150]:5.2f}, {s['base'][7]:5.2f} | "
              f"{s['L'][150]:5.2f}, {s['L'][7]:5.2f};  {b['base']:.3f}, {b['L']:.3f}, {b['gain']:+.3f}")
    print("\ncoverage (50%, 80%):", json.dumps(res["coverage"], default=float))
    print("day 0, reported:", json.dumps(res["day0_reported"], default=float))
    print("guards:", res["guards"])
    print("written: pres_national_range.json")


if __name__ == "__main__":
    {"checks": checks, "run": run}[sys.argv[1] if len(sys.argv) > 1 else "checks"]()
