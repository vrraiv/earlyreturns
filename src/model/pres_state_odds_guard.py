"""The state-odds guard for a national range candidate (ELECTORAL_COLLEGE.md, sections 21.3 and 22).

The candidate's national range replaces the baseline's in the as-of assembly at 7 days, 2008 to 2020, and nothing else
changes. The measure is the state win log loss weighted by electoral votes:

    loss_y = sum over the 56 contests of (EV_c / 538) x -log(p_c if the Democrat won c else 1 - p_c)

with p_c the model's own probability, clipped to 1e-6 and 1 - 1e-6: the conditional probability given the shared draws,
averaged over them. For a state that is cdf(margin before its own error / its own spread). For a Maine or Nebraska
district the state's own error is integrated on the simulation's equal-probability nodes, as the exact count does.

Both sides use the same 40,000 draws. A worsening is one larger than the largest difference across the baseline's five
seeds. Any such worsening in the four-election mean is flagged; worse in 3 of the 4 elections fails. No tolerance is set.

No existing stage or stored file is edited. The baseline here must first give back the stored 7-day forecasts by value.

Run:  python src/model/pres_state_odds_guard.py checks        (prints pass or fail only)
      python src/model/pres_state_odds_guard.py run YL        (writes data/processed/pres_state_odds_guard_YL.json)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.stats import norm, t as student_t

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
from common import ROOT  # noqa: E402
import pres_sim as S  # noqa: E402
import pres_backtest as BT  # noqa: E402
import pres_election_day as ED  # noqa: E402
import pres_national_range_1980 as N80  # noqa: E402

OUT = ROOT / "data" / "processed"
SCORED = (2008, 2012, 2016, 2020)
DAY = 7
CLIP = 1e-6
NEED_WORSE = 3


def with_range(m, sigma_N):
    """The same model with another national range and nothing else changed."""
    return S.Model(m.mu, m.s, m.C_sh, m.c_own, m.v, sigma_N, m.nu, m.ev, m.districts, m.natF, m.states)


def probabilities(m, dr):
    """The model's own win probability for each of the 56 contests: conditional on the shared draws, averaged."""
    sh, eta = m.shared(dr)
    base = m.mu[None, :] + eta[:, None] + sh
    nu = m.nu
    is_t = bool(nu and nu < 1e5)
    cdf = (lambda x: student_t.cdf(x, nu)) if is_t else norm.cdf
    tscale = math.sqrt((nu - 2) / nu) if is_t else 1.0
    p = {st: float(cdf(base[:, i] / (m.own_sd[i] * tscale)).mean()) for i, st in enumerate(m.states)}
    q = (np.arange(S.NODES) + 0.5) / S.NODES
    nodes = student_t.ppf(q, nu) * tscale if is_t else norm.ppf(q)
    for c, spec in m.districts.items():
        si = m.states.index(spec["state"])
        tot = np.zeros(len(eta))
        for z in nodes:
            tot += cdf((base[:, si] + m.own_sd[si] * z + (spec["est"] - m.mu[si])) / (spec["sigma"] * tscale))
        p[c] = float((tot / S.NODES).mean())
    return p


def loss(p, truth):
    """The electoral-vote-weighted state win log loss, and the calls: wrong contests and their electoral votes."""
    ev, mg = truth["ev"], truth["margin"]
    assert len(ev) == 56 and sum(ev.values()) == 538
    tot, wrong, wrong_ev = 0.0, 0, 0
    for c, e in ev.items():
        pc = min(max(p[c], CLIP), 1 - CLIP)
        won = mg[c] > 0
        tot += e / 538.0 * -math.log(pc if won else 1 - pc)
        if (p[c] >= 0.5) != won:
            wrong += 1; wrong_ev += e
    return tot, wrong, wrong_ev


def candidate_sigma(kind, nat_err, y):
    return S.sigma_nat(N80.fit(nat_err, kind, y), DAY)


# ------------------------------------------------------------------------------------------------ checks
def checks():
    ok = {}
    sim = ED.Sim()
    stored = json.loads((OUT / "pres_sim_asof.json").read_text())
    T, states = BT.load_truth()
    ok["no 2024 in the stored outputs or the results"] = not any(k.startswith("2024") for k in stored) and max(T) <= 2020
    keys = ("p_dem_270_exact", "count_pmf", "popular_vote", "contests")
    par, same_sig, state_p, dist_p, order = True, True, True, True, True
    for y in SCORED:
        m, meta, _ = sim.assemble(sim.cells[(y, DAY)], y, DAY)
        same_sig &= abs(meta["sigma_N"] - S.sigma_nat(N80.fit(sim.nat_err, "base", y), DAY)) < 1e-12
        m2 = with_range(m, meta["sigma_N"])
        dr = S.draws(len(sim.states), m2.L.shape[1], S.NSIM, S.SEED)
        o, allm, _ = m2.outputs(dr)
        par &= all(ED.same(o[k], stored[f"{y}/{DAY}"][k], 1e-8) for k in keys)
        p = probabilities(m2, dr)
        state_p &= all(abs(p[st] - m2.p_state_exact[st]) < 1e-12 for st in sim.states)
        contests = list(sim.states) + list(m2.districts)
        simp = (allm > 0).mean(0)
        dist_p &= all(abs(p[c] - simp[contests.index(c)]) < 0.008 for c in m2.districts)
        # a narrower national range moves a favoured state's probability away from one half
        pn = probabilities(with_range(m, 0.5 * meta["sigma_N"]), dr)
        big = [st for st in sim.states if 0.6 < p[st] < 0.95 or 0.05 < p[st] < 0.4]
        order &= all(abs(pn[st] - 0.5) >= abs(p[st] - 0.5) - 1e-9 for st in big)
    ok["the baseline's national range here is the one the stored forecast used"] = same_sig
    ok["the rebuilt baseline gives back the stored 7-day forecast of each election, by value"] = par
    ok["a state's probability here equals the simulation's own exact one"] = state_p
    ok["a district's probability here agrees with its share of simulated wins"] = dist_p
    ok["halving the national range moves no leaning state's probability toward one half"] = order
    made = {"ev": {f"c{i}": (538 - 55 * 9 if i == 0 else 9) for i in range(56)}, "margin": {f"c{i}": 1.0 for i in range(56)}}
    ok["the loss on made-up odds: all one half gives log 2; certain and right gives zero; certain and wrong is clipped"] = (
        abs(loss({c: 0.5 for c in made["ev"]}, made)[0] - math.log(2)) < 1e-12
        and loss({c: 1.0 for c in made["ev"]}, made)[0] < 2e-6
        and abs(loss({c: 0.0 for c in made["ev"]}, made)[0] + math.log(CLIP)) < 1e-9)
    for k, v in ok.items():
        print(("pass  " if v else "FAIL  ") + k)
    print(f"{sum(ok.values())} of {len(ok)} checks pass")
    if not all(ok.values()):
        raise SystemExit("a check failed")


# ------------------------------------------------------------------------------------------------ the run
def run(kind):
    gates = json.loads((OUT / "pres_national_range_1980.json").read_text())["candidates"][kind]
    assert gates["passes_gates"], "the guard runs only for a candidate that passed every gate"
    sim = ED.Sim()
    T, states = BT.load_truth()
    res = {"candidate": kind, "by_election": {}}
    for y in SCORED:
        m, meta, _ = sim.assemble(sim.cells[(y, DAY)], y, DAY)
        sig_b, sig_c = meta["sigma_N"], candidate_sigma(kind, sim.nat_err, y)
        mb, mc = with_range(m, sig_b), with_range(m, sig_c)
        seeds = {}
        for seed in S.MC_SEEDS:
            dr = S.draws(len(sim.states), mb.L.shape[1], S.NSIM, seed)
            seeds[seed] = loss(probabilities(mb, dr), T[y])[0]
            if seed == S.SEED:
                lb, wb, eb = loss(probabilities(mb, dr), T[y])
                lc, wc, ec = loss(probabilities(mc, dr), T[y])
        noise = max(seeds.values()) - min(seeds.values())
        res["by_election"][y] = {"sigma_base": sig_b, "sigma_cand": sig_c, "sigma_eta_base": mb.sigma_eta, "sigma_eta_cand": mc.sigma_eta,
                                 "eta_flag_cand": bool(mc.eta_flag), "loss_base": lb, "loss_cand": lc, "change": lc - lb,
                                 "seed_noise": noise, "baseline_by_seed": seeds, "worse": bool(lc - lb > noise),
                                 "wrong_calls_base": wb, "wrong_calls_cand": wc, "wrong_ev_base": eb, "wrong_ev_cand": ec}
    by = res["by_election"]
    mean_change = float(np.mean([v["change"] for v in by.values()]))
    mean_noise = (max(np.mean([by[y]["baseline_by_seed"][s] for y in SCORED]) for s in S.MC_SEEDS)
                  - min(np.mean([by[y]["baseline_by_seed"][s] for y in SCORED]) for s in S.MC_SEEDS))
    n_worse = int(sum(v["worse"] for v in by.values()))
    res.update({"mean_change": mean_change, "mean_seed_noise": float(mean_noise), "elections_worse": n_worse,
                "flagged": bool(mean_change > mean_noise), "fails": bool(n_worse >= NEED_WORSE)})
    (OUT / f"pres_state_odds_guard_{kind}.json").write_text(json.dumps(res, indent=1, default=float))
    for y, v in by.items():
        print(f"  {y}: sigma_N {v['sigma_base']:.2f} -> {v['sigma_cand']:.2f} (remainder {v['sigma_eta_base']:.2f} -> {v['sigma_eta_cand']:.2f}, "
              f"negative {v['eta_flag_cand']}); loss {v['loss_base']:.4f} -> {v['loss_cand']:.4f} ({v['change']:+.4f}; seed noise {v['seed_noise']:.4f}; "
              f"worse {v['worse']}); wrong calls {v['wrong_calls_base']} -> {v['wrong_calls_cand']}, their electoral votes {v['wrong_ev_base']} -> {v['wrong_ev_cand']}")
    print(f"four-election mean change {mean_change:+.4f} (seed noise {mean_noise:.4f}); worse in {n_worse} of 4; "
          f"flagged {res['flagged']}; fails {res['fails']}")
    print(f"written: pres_state_odds_guard_{kind}.json")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "run":
        run(sys.argv[2])
    else:
        checks()
