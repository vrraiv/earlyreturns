"""Early fundamentals under ELECTORAL_COLLEGE.md section 21 (pre-registered in section 22, 2026-11-29). One round.

The candidate is EC-3's blend with the fundamentals' weight falling in proportion to days:

  N(d)  = w'(d) * P(d) + (1 - w'(d)) * F(d)
  w'(d) = 1 - (1 - w(d)) * min(d, 150) / 150,   w(d) = (1/V_P) / (1/V_P + 1/V_F)

P the polls' national forecast, F the fundamentals' prediction, V_P the least-squares range line from 1952, V_F the
fundamentals' nested leave-one-out squared error; everything fitted on earlier elections only. It is
pres_fundamentals.blend_backtest(gamma=1.0); nothing there is edited.

  score   national squared error, mean of 150, 100 and 60 days, elections equal, 1980 to 2020
  gates   positive gain; above the 95th percentile of 200 shuffles (seed 0, an election's approval, index and
          term-limited flag handed together to another election, the fit redone inside); sign-flip p <= 0.10
  flag    one election carries the gain
  guard   at 30 and at 7 days separately, the root mean square error over the eleven elections: any rise is flagged;
          a rise above 0.20, or a larger absolute error in 10 of 11, fails. Applies as the weight at 7 days <= 0.02.

  python src/model/pres_early_fundamentals.py checks
  python src/model/pres_early_fundamentals.py run
"""
import json
import sys
from pathlib import Path

import numpy as np

import pres_fundamentals as F

OUT = Path(__file__).resolve().parents[2] / "data" / "processed"
SCORE_DAYS, GUARD_DAYS = (150, 100, 60), (30, 7)
N_SHUFFLES, SEED, P_MAX, TOL, W7_MAX = 200, 0, 0.10, 0.20, 0.02


def signflip(g):
    """Exact one-sided p for the mean gain over every sign pattern of the elections (section 21.1)."""
    g = np.asarray(g, float)
    n = len(g)
    signs = 1.0 - 2.0 * ((np.arange(2 ** n)[:, None] >> np.arange(n)[None, :]) & 1)
    return float(np.mean(signs @ g / n >= g.mean() - 1e-12))


def gains(bt):
    sp, sc = F.score(bt, "err_polls", SCORE_DAYS), F.score(bt, "err", SCORE_DAYS)
    return np.array([sp[y] - sc[y] for y in F.SCORED])


def candidate(X, NF, RES):
    return F.blend_backtest(X, NF, RES, gamma=1.0)


def checks():
    ok = []

    def report(name, cond):
        ok.append(bool(cond))
        print(("PASS  " if cond else "FAIL  ") + name, flush=True)

    X = F.load()
    NF, RES = F.national_forecasts()
    report("2024 is in no input (years end at 2020)", max(F.YEARS) == 2020 and 2024 not in set(X.year) and 2024 not in RES)
    bt = candidate(X, NF, RES)
    st = json.loads((OUT / "pres_fundamentals_round2.json").read_text())["fixed_gamma_1"]
    report("the stored fixed-weight row reproduces (pooled gain)", abs(F.summary(bt)["gain"] - st["gain"]) < 1e-9)
    r1 = json.loads((OUT / "pres_fundamentals_test2.json").read_text())["primary"]
    report("round 1's stored row reproduces (pooled gain)", abs(F.summary(F.blend_backtest(X, NF, RES))["gain"] - r1["gain"]) < 1e-9)
    # as-of: a scored election's result and every later one change nothing in its forecast
    y0 = 2000
    X2, RES2 = X.copy(), dict(RES)
    X2.loc[X2.year >= y0, "y"] += 10.0
    for y in RES2:
        if y >= y0:
            RES2[y] = RES2[y] + 7.0
    bt2 = candidate(X2, NF, RES2)
    same = max(abs((bt[y0][d]["err"] + RES[y0]) - (bt2[y0][d]["err"] + RES2[y0])) for d in F.DAYS)
    moved = max(abs((bt[y0 + 4][d]["err"] + RES[y0 + 4]) - (bt2[y0 + 4][d]["err"] + RES2[y0 + 4])) for d in F.DAYS)
    report("as-of: changing 2000's result and later ones leaves 2000's forecast unchanged, and moves 2004's", same < 1e-9 and moved > 1e-6)
    w7 = [1 - bt[y][7]["w_polls"] for y in F.SCORED]
    report(f"the fundamentals' weight at 7 days is at most {W7_MAX} in every fit (max {max(w7):.4f})", max(w7) <= W7_MAX)
    report("at day 0 the forecast is the polls'", F.fall(0.3, 0, 1.0) == 1.0)
    fc, w = F.blend(3.0, -5.0, 1e12, 40.0)
    report("a huge poll variance gives the fundamentals at 150 days", abs(F.fall(w, 150, 1.0) * 3.0 + (1 - F.fall(w, 150, 1.0)) * -5.0 + 5.0) < 1e-6)
    g = np.array([5.0, 3.0, 2.0, -1.0])
    report("sign-flip: one loss, the smallest move, of four gives 2/16", abs(signflip(g) - 2 / 16) < 1e-12)
    rng = np.random.default_rng(1)
    Xs = F.shuffled_inputs(X, rng)
    keep = all(sorted(Xs[Xs.d == d][c]) == sorted(X[X.d == d][c]) for d in F.DAYS for c in ("approval", "index", "term"))
    report("a shuffle moves an election's three inputs together and leaves results in place", keep and (Xs.y.values == X.y.values).all()
           and not (Xs.approval.values == X.approval.values).all())
    print(f"{sum(ok)} of {len(ok)} checks pass")
    return all(ok)


def run():
    X = F.load()
    NF, RES = F.national_forecasts()
    bt = candidate(X, NF, RES)
    g = gains(bt)
    gain, p = float(g.mean()), signflip(g)
    best = int(np.argmax(g))
    rng = np.random.default_rng(SEED)
    null = []
    for i in range(N_SHUFFLES):
        null.append(float(gains(candidate(F.shuffled_inputs(X, rng), NF, RES)).mean()))
        if (i + 1) % 50 == 0:
            print("  shuffles", i + 1, flush=True)
    q95 = float(np.quantile(null, 0.95))
    guard = {}
    for d in GUARD_DAYS:
        ep = np.array([bt[y][d]["err_polls"] for y in F.SCORED])
        ec = np.array([bt[y][d]["err"] for y in F.SCORED])
        rp, rc = float(np.sqrt((ep ** 2).mean())), float(np.sqrt((ec ** 2).mean()))
        worse = int((np.abs(ec) > np.abs(ep) + 1e-12).sum())
        guard[d] = {"rms_polls": rp, "rms_candidate": rc, "change": rc - rp, "elections_worse": worse,
                    "flag": bool(rc > rp + 1e-12), "fails": bool(rc - rp > TOL or worse >= len(F.SCORED) - 1)}
    w7 = max(1 - bt[y][7]["w_polls"] for y in F.SCORED)
    gates = {"positive_gain": bool(gain > 0), "shuffle": bool(gain > q95), "sign_flip": bool(p <= P_MAX)}
    out = {
        "gain": gain, "elections_better": int((g > 1e-12).sum()), "sign_flip_p": p,
        "shuffle_95th": q95, "share_of_shuffles_beaten": float(np.mean(np.array(null) < gain)),
        "gain_by_election": {int(y): round(float(v), 3) for y, v in zip(F.SCORED, g)},
        "flag_one_election": bool(np.delete(g, best).mean() <= 0), "best_election": int(F.SCORED[best]),
        "gain_without_best": float(np.delete(g, best).mean()),
        "gain_without_best_two": float(np.delete(g, np.argsort(g)[-2:]).mean()),
        "guard_applies": bool(w7 <= W7_MAX), "weight_at_7_days_max": float(w7), "guard": guard,
        "gates": gates, "passes": bool(all(gates.values()) and w7 <= W7_MAX and not any(v["fails"] for v in guard.values())),
        "squared_error_by_day": {d: [float(np.mean([bt[y][d]["err_polls"] ** 2 for y in F.SCORED])),
                                     float(np.mean([bt[y][d]["err"] ** 2 for y in F.SCORED]))] for d in F.DAYS},
        "error_by_election_and_day": {int(y): {d: [round(bt[y][d]["err_polls"], 2), round(bt[y][d]["err"], 2)] for d in F.DAYS} for y in F.SCORED},
        "weight_on_fundamentals": {int(y): {d: round(1 - bt[y][d]["w_polls"], 3) for d in F.DAYS} for y in F.SCORED},
        "shuffle_gains": null,
    }
    (OUT / "pres_early_fundamentals.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "shuffle_gains"}, indent=1, default=float))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "checks"
    if cmd == "checks":
        sys.exit(0 if checks() else 1)
    elif cmd == "run":
        assert checks(), "checks fail; nothing is run"
        run()
