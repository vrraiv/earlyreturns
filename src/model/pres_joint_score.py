"""EC-10: the scoring of the joint model J against the assembled model (ELECTORAL_COLLEGE.md, section 23.6).

Run once, after all 18 fits exist and pass their diagnostics (23.3) and the user opens the run (S3). Until then only
`checks` runs, on planted files and on the assembled model's stored outputs.

  primary score   loss_e = sum_c (EV_c / 538) * -log(P_c if the Democrat won c else 1 - P_c), at 7 days, clipped to
                  1e-6 (pres_state_odds_guard.loss); g_e = loss_e(assembled) - loss_e(J); the gain is mean_e g_e
  gates (21.1)    positive gain; simulation noise: gain > (the baseline's largest difference in pooled loss across its
                  five seeds) + (the range of J's pooled gain recomputed from each of its four chains alone); the
                  sign-flip p over the four elections (no shuffle: p <= 2/16 passes only as flagged); flags: one
                  election carries the gain (pooled gain not positive with the best election left out); early dates
                  (J worse at both 100 and 60 days on 2012 to 2020)
  guardrail       ld_e = -1/2 [50 log 2 pi + log det S + (Q (r - mu))' S^-1 Q (r - mu)], S = Q Cov Q', Q the 50 contrasts
                  of pres_errors.contrast_basis(51). Assembled: Cov = Model.cov; J: Cov = mean_r diag(psi_r^2) + cov_r(mu_r).
                  Any worsening (ld_assembled - ld_J > 0) is flagged; > 0.50 in the mean, or in 3 or 4 of 4, fails
  bias            a covariance estimated from n draws lowers the expected ld by about 50^2 / (4 n); measured exactly on
                  planted draws with tails at the floor (nu = 5) before the run; above 0.10 means more draws are kept
  section 16      pres_backtest.py run on pres_joint_asof.json (unchanged scorer); day 0: pres_election_day.score and
                  against_b3 on pres_joint_day0.json
  early calls     L_M(c, e) = the earliest date from which model M's call (the sign of its centre) is right at every
                  later date; Delta = |r - mu_A(d*)| - |r - mu_J(d*)| at d* = L_J = L_A; five classes, groups, the mean
                  lead in days and the reversals (the confirmation entry of section 23)

Run:  python src/model/pres_joint_score.py checks   (planted files; the baseline against its stored forecasts; the
                                                     guardrail's planted density and its bias; pass or fail lines)
      python src/model/pres_joint_score.py run      (refuses until all 18 fits pass and both outputs files exist)
      python src/model/pres_joint_score.py dry_run  (the whole scoring path on a planted world of made-up draws;
                                                     writes only under ci_out/ec10/dryrun; then the revision round's
                                                     scoring, pres_joint_revision.dry_run, under dryrun_revision)
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import multivariate_normal, norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
from common import ROOT  # noqa: E402
import pres_sim as S  # noqa: E402
import pres_errors as PE  # noqa: E402
import pres_backtest as BT  # noqa: E402
import pres_election_day as ED  # noqa: E402
import pres_state_odds_guard as G  # noqa: E402
import pres_national_range as NR  # noqa: E402
import pres_nowcast as PN  # noqa: E402
import pres_joint as J  # noqa: E402

OUT = ROOT / "data" / "processed"
SCORED = (2008, 2012, 2016, 2020)
DAY = 7
EARLY_DAYS = (100, 60)                  # the early-dates flag and the first row of the decision table: 2012 to 2020
EARLY_YEARS = (2012, 2016, 2020)
ASOF_DAYS = (100, 60, 30, 7)
CALL_DATES = {2008: (30, 7, 0), 2012: (100, 60, 30, 7, 0), 2016: (100, 60, 30, 7, 0), 2020: (100, 60, 30, 7, 0)}
GUARD_TOL = 0.50                        # 21.3: the probability guardrail's tolerance per election
GUARD_FAIL_ELECTIONS = 3                # worse in N - 1 = 3 or more of the 4 fails
SIGNFLIP_FLAGGED = 2 / 16               # 21.1, no shuffle, N = 4: p <= 2/16 passes only as flagged to the user
BIAS_LIMIT = 0.10                       # 23.6: the guardrail's bias from an estimated covariance
BIAS_NU = 5.0                           # tails at the floor, the worst case (the confirmation entry, question 5)
BIAS_N = (4000, 8000)                   # J's effective sample sizes: the minimum at 7 days, and all draws
BIAS_REPS = 40
# the early-calls diagnostic's thresholds, confirmed by the user on 2026-11-29
EARLY_LEVEL = 1.0                       # points: |Delta| at most this is "level"
EARLY_CLOSE = 5.0                       # points: a result within this is "close"
CLASSES = ("J earlier", "same date, J closer", "level", "same date, A closer", "A earlier")


# ------------------------------------------------------------------------------------------------ the baseline
class Baseline:
    """The assembled model at commit b8c6407's design, rebuilt cell by cell (pres_election_day.Sim), with its own
    probabilities (pres_state_odds_guard.probabilities). It must give back its stored forecasts by value first."""

    def __init__(self):
        self.sim = ED.Sim()
        self.stored = json.loads((OUT / "pres_sim_asof.json").read_text())
        self.cache = {}

    def model(self, y, d, seed=S.SEED):
        key = (y, d, seed)
        if key not in self.cache:
            m, meta, _ = self.sim.assemble(self.sim.cells[(y, d)], y, d)
            dr = S.draws(len(self.sim.states), m.L.shape[1], S.NSIM, seed)
            self.cache[key] = (m, dr)
        return self.cache[key]

    def parity(self, y, d):
        """The rebuilt cell equals the stored one by value (pres_election_day.same, 1e-8) on the scored fields."""
        m, dr = self.model(y, d)
        o, _, _ = m.outputs(dr)
        st = self.stored[f"{y}/{d}"]
        return all(ED.same(o[k], st[k], 1e-8) for k in ("p_dem_270_exact", "count_pmf", "popular_vote", "contests"))

    def probabilities(self, y, d, seed=S.SEED):
        m, dr = self.model(y, d, seed)
        return G.probabilities(m, dr)

    def guard_inputs(self, y):
        m, _ = self.model(y, DAY)
        return np.asarray(m.mu, float), np.asarray(m.cov, float)


# ------------------------------------------------------------------------------------------------ the primary score and the gates
def losses(p_by_year, T):
    return {y: G.loss(p, T[y])[0] for y, p in p_by_year.items()}


def gains(pA, pJ, T):
    lA, lJ = losses(pA, T), losses(pJ, T)
    return {y: lA[y] - lJ[y] for y in pA}


def j_probabilities_from_draws(mu, psi2, muD, Dstate, states):
    """J's own probabilities from draws flat over draws (the same function the outputs use)."""
    p = J.model_probabilities(mu, np.sqrt(psi2), muD, Dstate)
    return dict(zip(list(states) + J.DISTRICTS, map(float, p)))


def j_chain_gains(pA, chain_probs, T):
    """J's own noise (question 9): the pooled gain recomputed with each chain's probabilities alone; their range."""
    pooled = []
    for k in range(len(next(iter(chain_probs.values())))):
        g = gains(pA, {y: chain_probs[y][k] for y in chain_probs}, T)
        pooled.append(float(np.mean(list(g.values()))))
    return pooled, float(max(pooled) - min(pooled))


def gates(g, seed_range, j_range, early_worse):
    """21.1's gates as 23.6 applies them. g: election -> gain."""
    ys = sorted(g)
    arr = np.array([g[y] for y in ys])
    gain = float(arr.mean())
    p = NR.signflip(arr)
    best = int(np.argmax(arr))
    without_best = float(np.delete(arr, best).mean())
    out = {
        "gain": gain, "by_election": {int(y): float(g[y]) for y in ys},
        "positive_gain": gain > 0,
        "noise": {"baseline_seed_range": seed_range, "j_chain_range": j_range, "threshold": seed_range + j_range,
                  "passes": gain > seed_range + j_range},
        "signflip": {"p": p, "passes_flagged": p <= SIGNFLIP_FLAGGED + 1e-12},
        "flag_one_election": {"without_best": without_best, "fires": not without_best > 0},
        "flag_early_dates": {"fires": bool(early_worse)},
    }
    out["passes_all"] = bool(out["positive_gain"] and out["noise"]["passes"] and out["signflip"]["passes_flagged"])
    return out


# ------------------------------------------------------------------------------------------------ the guardrail
def ld(result, centre, cov, Q):
    """Section 7's joint log density on the 50 contrasts."""
    x = Q @ (np.asarray(result, float) - np.asarray(centre, float))
    Sm = Q @ cov @ Q.T
    sign, logdet = np.linalg.slogdet(Sm)
    assert sign > 0
    return float(-0.5 * (len(x) * math.log(2 * math.pi) + logdet + x @ np.linalg.solve(Sm, x)))


def j_cov(mu, psi2):
    """J's forecast covariance of the 51 states: mean over draws of diag(psi^2) plus the covariance of mu."""
    return np.diag(psi2.mean(0)) + np.cov(mu, rowvar=False)


def guardrail(ldA, ldJ):
    w = {y: ldA[y] - ldJ[y] for y in ldA}                 # positive = J worse
    worse = sum(v > 0 for v in w.values())
    mean = float(np.mean(list(w.values())))
    return {"worsening_by_election": {int(y): float(v) for y, v in w.items()}, "mean_worsening": mean,
            "elections_worse": int(worse), "flag": bool(worse > 0),
            "fails": bool(mean > GUARD_TOL or worse >= GUARD_FAIL_ELECTIONS)}


def bias_measure(Csh, own, n, nu=BIAS_NU, reps=BIAS_REPS, seed=0):
    """The guardrail's bias from J's covariance being estimated (23.6). Planted J-like draws: the means
    mu_r ~ N(0, Csh), each state's remaining variance psi_r^2 = lam_r * own with lam_r the scaled inverse-gamma tail
    draw at nu (the floor, the worst case); n independent draws (J's effective sample size); the covariance J's way
    (mean diag psi^2 + cov mu); then the exact expected change in the guardrail's density over results
    r ~ N(0, Csh + diag(own)):
        E[ld(S_hat)] - E[ld(S)] = -1/2 [log det S_hat - log det S + tr(S_hat^-1 S) - 50]."""
    rng = np.random.default_rng(seed)
    Q = PE.contrast_basis(len(own))
    L = np.linalg.cholesky(Csh + 1e-9 * np.eye(len(own)))
    Strue = Q @ (Csh + np.diag(own)) @ Q.T
    _, ld_true = np.linalg.slogdet(Strue)
    out = []
    for _ in range(reps):
        mu = rng.normal(size=(n, len(own))) @ L.T
        lam = (nu - 2.0) / nu / rng.gamma(nu / 2.0, 2.0 / nu, size=(n, len(own)))
        Sh = Q @ j_cov(mu, lam * own[None, :]) @ Q.T
        _, ld_hat = np.linalg.slogdet(Sh)
        out.append(-0.5 * (ld_hat - ld_true + np.trace(np.linalg.solve(Sh, Strue)) - Strue.shape[0]))
    return float(np.mean(out)), float(np.std(out) / np.sqrt(reps))


BIAS_SOURCE = J.CI / "madeup" / "reduced_fit.npz"     # written by pres_joint.py outputs_test (git-ignored)
BIAS_RECORD = J.CI / "score_checks.json"              # the measured bias, which the run requires


def bias_structure():
    """J's structure for the bias measurement: the covariance of mu and the mean psi^2 of a made-up 7-day fit
    (ci_out/ec10/madeup, written by pres_joint.py outputs_test). Made-up data only."""
    z = np.load(BIAS_SOURCE)
    mu = z["mu"].reshape(-1, 51); psi2 = z["psi2"].reshape(-1, 51)
    return np.cov(mu, rowvar=False), psi2.mean(0)


# ------------------------------------------------------------------------------------------------ which model had the call first
def lock_in(centres, result, dates):
    """The lock-in date: the largest d (days out) such that the call is right at d and at every later (nearer)
    date; None if wrong on election day. `dates` run from early to late (100, ..., 0)."""
    right = [(centres[d] > 0) == (result > 0) for d in dates]
    if not right[-1]:
        return None
    k = len(dates) - 1
    while k > 0 and right[k - 1]:
        k -= 1
    return dates[k]


def reversals(centres, dates):
    signs = [centres[d] > 0 for d in dates]
    return sum(a != b for a, b in zip(signs, signs[1:]))


def classify(cA, cJ, r, dates):
    """One contest in one election: (class or None, L_J - L_A or None, Delta or None)."""
    LA, LJ = lock_in(cA, r, dates), lock_in(cJ, r, dates)
    if LA is None or LJ is None:
        return None, None, None
    if LJ > LA:
        return "J earlier", LJ - LA, None
    if LA > LJ:
        return "A earlier", LJ - LA, None
    delta = abs(r - cA[LJ]) - abs(r - cJ[LJ])
    if delta > EARLY_LEVEL:
        return "same date, J closer", 0, delta
    if delta < -EARLY_LEVEL:
        return "same date, A closer", 0, delta
    return "level", 0, delta


def early_calls(cent_A, cent_J, T, groups_of):
    """cent_M[y][c][d] = model M's centre; groups_of[y][c] = set of group names. Counts and electoral votes per class,
    by election and pooled, for each group; the mean lead in days; the reversals; the contests not classed."""
    groups = ("all", "close", "lightly polled", "hardly polled", "districts")
    res = {}
    for g_ in groups:
        by = {}
        for y in cent_A:
            dates = CALL_DATES[y]
            cnt = {k: 0 for k in CLASSES}; evs = {k: 0 for k in CLASSES}
            leads, unclassed, rev = [], 0, {"J": 0, "A": 0}
            for c in cent_A[y]:
                if g_ not in groups_of[y][c]:
                    continue
                r = T[y]["margin"][c]
                cl, lead, _ = classify(cent_A[y][c], cent_J[y][c], r, dates)
                rev["A"] += reversals(cent_A[y][c], dates) > 1
                rev["J"] += reversals(cent_J[y][c], dates) > 1
                if cl is None:
                    unclassed += 1
                    continue
                cnt[cl] += 1; evs[cl] += T[y]["ev"][c]; leads.append(lead)
            by[int(y)] = {"counts": cnt, "electoral_votes": evs, "not_classed": unclassed,
                          "mean_lead_days": float(np.mean(leads)) if leads else None,
                          "mean_lead_days_where_differ": float(np.mean([l for l in leads if l != 0])) if any(leads) else None,
                          "reversals_more_than_once": rev}
        pooled = {"counts": {k: sum(b["counts"][k] for b in by.values()) for k in CLASSES},
                  "electoral_votes": {k: sum(b["electoral_votes"][k] for b in by.values()) for k in CLASSES},
                  "not_classed": sum(b["not_classed"] for b in by.values()),
                  "reversals_more_than_once": {m: sum(b["reversals_more_than_once"][m] for b in by.values()) for m in ("J", "A")}}
        res[g_] = {"by_election": by, "pooled": pooled}
    return res


def call_groups(T, states, q):
    """Each contest's groups: all; close (result within EARLY_CLOSE); lightly polled (at 7 days not on the first rung of
    section 16's ladder); hardly polled (at 7 days on the last rung); districts."""
    out = {}
    for y in SCORED:
        qy = q[q.cycle == y]
        t = qy.election.iloc[0] - pd.Timedelta(days=DAY)
        qy = qy[qy.end < t]
        out[y] = {}
        for c in list(states) + J.DISTRICTS:
            _, rung = BT.ladder(qy[qy.geo == c], t)
            gs = {"all"}
            if abs(T[y]["margin"][c]) <= EARLY_CLOSE:
                gs.add("close")
            if rung > 1:
                gs.add("lightly polled")
            if rung == 3:
                gs.add("hardly polled")
            if c in J.DISTRICTS:
                gs.add("districts")
            out[y][c] = gs
    return out


# ------------------------------------------------------------------------------------------------ the decision table (question 1)
def decision_table(primary_by_date, winner_ll, rmse, flags, b3, verdict, runnable):
    """The table laid beside the user's decision, J beside the assembled model. Inputs are already computed scores."""
    rows = {}
    for d in EARLY_DAYS:
        pj, pa = primary_by_date[d]["J"], primary_by_date[d]["A"]
        rows[f"{d} days"] = {
            "primary_pooled": {"J": float(np.mean([pj[y] for y in EARLY_YEARS])), "A": float(np.mean([pa[y] for y in EARLY_YEARS]))},
            "primary_by_election": {int(y): {"J": pj[y], "A": pa[y]} for y in EARLY_YEARS},
            "elections_J_better_of_three": int(sum(pj[y] < pa[y] for y in EARLY_YEARS)),
            "winner_logloss": winner_ll[d], "state_rmse": rmse[d]}
    rows["section 16 flags"] = {"at 7 days": flags[7],
                                "elsewhere (counted apart)": {d: flags[d] for d in flags if d != 7}}
    rows["election day against B3"] = b3
    rows["registered verdict"] = verdict
    rows["whether J can be run"] = runnable
    return rows


def flag_count(flags):
    fired = [k for k, v in flags.items() if v["fires"]]
    return {"fired": len(fired), "which": fired}


FLAG_NEED = 3                           # section 16: a count flag fires in 3 elections (at 100 and 60 days, of 3: all)


def flags_over(cells):
    """Section 16's six flags over whatever elections a date has (pres_backtest.flags' rules, which index all four
    elections at 7 days and so cannot be called at 100 or 60 days, where 2008 has no cell). A count flag fires in
    FLAG_NEED elections, which at 100 and 60 days (2012 to 2020) means all three; the winner's flag is the mean log
    loss over the elections present against log 2. Reported and counted apart from the 7-day flags; they decide
    nothing (the entry "the user's first answers")."""
    cs = list(cells)
    out = {}
    n = sum(not c["count"]["in80"] for c in cs)
    out["1_count"] = {"fires": n >= FLAG_NEED, "outside80": int(n)}
    ll = float(np.mean([c["winner"]["logloss"] for c in cs]))
    out["2_winner"] = {"fires": ll > math.log(2), "mean_logloss": ll}
    n = sum(not c["popular_vote"]["in80"] for c in cs)
    out["3_popular_vote"] = {"fires": n >= FLAG_NEED, "outside80": int(n)}
    n1 = sum(not c["gap"]["in80"] for c in cs); n2 = sum(not c["gap"]["sign_right"] for c in cs)
    out["4_gap"] = {"fires": n1 >= FLAG_NEED or n2 >= FLAG_NEED, "outside80": int(n1), "wrong_sign": int(n2)}
    under, undet = 0, 0
    for c in cs:
        t = c["tipping_point"]
        if t["listed"]:
            under += t["share"] < 1 / 56
        elif t["share_bound_if_not_listed"] < 1 / 56:
            under += 1
        else:
            undet += 1
    out["5_tipping_point"] = {"fires": under >= FLAG_NEED, "under_1_in_56": int(under), "undetermined": int(undet)}
    det = {}
    for b in ("B1", "B2"):
        r = sum(c["benchmarks"][b]["all56"]["rmse"] < c["states"]["all56"]["rmse"] for c in cs)
        k = sum(abs(c["benchmarks"][b]["count_error"]) < abs(c["count"]["error"]) for c in cs)
        det[b] = {"smaller_state_rmse": int(r), "smaller_count_error": int(k)}
    out["6_benchmarks"] = {"fires": any(v["smaller_state_rmse"] >= FLAG_NEED or v["smaller_count_error"] >= FLAG_NEED
                                        for v in det.values()), **det}
    out["elections"] = len(cs)
    return out


def flags_by_date(bt_cells, day0_cells):
    """The six flags at 7 days and, counted apart, at 100, 60, 30 and 0 days. bt_cells: pres_backtest's cells keyed
    'y/d'; day0_cells: pres_election_day.score's cells keyed by election."""
    out = {}
    for d in (7, 100, 60, 30):
        f = flags_over([v for k, v in sorted(bt_cells.items()) if k.endswith(f"/{d}")])
        out[d] = dict(flag_count({k: v for k, v in f.items() if k != "elections"}), elections=f["elections"], detail=f)
    f = flags_over([day0_cells[y] for y in sorted(day0_cells)])
    out[0] = dict(flag_count({k: v for k, v in f.items() if k != "elections"}), elections=f["elections"], detail=f)
    return out


# ------------------------------------------------------------------------------------------------ checks (planted)
def planted_j_cell(truth, states, kind):
    """A planted outputs cell of J's shape: section 16's planted cell plus p_model for each contest and a meta block."""
    c = BT._planted_cell(truth, states, kind)
    for k, v in c["contests"].items():
        v["p_model"] = v["p_dem"]
    c["meta"] = {"planted": kind}
    return c


def checks():
    ok = []

    skipped = []

    def report(name, passed):
        ok.append(bool(passed))
        print(f"  {'pass' if passed else 'FAIL'}  {name}", flush=True)

    def skip(name, missing, how):
        """A check that cannot run here: printed as skipped, never counted as a pass."""
        skipped.append(name)
        print(f"  skip  {name}: {missing} is missing (git-ignored); produce it with: {how}", flush=True)

    T, states = BT.load_truth()
    report("no row after 2020 in the results the scorer reads", max(T) <= 2020)
    # 1. the primary score on planted probabilities
    tr = T[2012]
    perfect = {c: float(tr["margin"][c] > 0) for c in tr["ev"]}
    coin = {c: 0.5 for c in tr["ev"]}
    l_perfect, _, _ = G.loss(perfect, tr)
    l_coin, _, _ = G.loss(coin, tr)
    report(f"primary score: certain and right scores about 0 ({l_perfect:.1e}), a coin scores log 2 ({l_coin:.4f})",
           l_perfect < 1e-5 and abs(l_coin - math.log(2)) < 1e-12)
    # 2. the sign-flip test and the gates on planted gains
    report("sign-flip: 4 of 4 gives 1/16; 3 of 4 with the loss the smallest move gives 2/16; 2 of 4 does not pass",
           abs(NR.signflip([1, 2, 3, 4]) - 1 / 16) < 1e-12 and abs(NR.signflip([-0.5, 2, 3, 4]) - 2 / 16) < 1e-12
           and NR.signflip([-3, -2, 3, 4]) > SIGNFLIP_FLAGGED)
    gt = gates({2008: 0.01, 2012: 0.02, 2016: 0.03, 2020: 0.20}, 0.001, 0.002, False)
    gf = gates({2008: -0.01, 2012: -0.02, 2016: 0.0, 2020: 0.20}, 0.001, 0.002, True)
    report("gates on planted gains: one passes every gate; one carried by one election fires the flag",
           gt["passes_all"] and not gt["flag_one_election"]["fires"] and gf["flag_one_election"]["fires"]
           and gf["flag_early_dates"]["fires"])
    # 3. J's own noise on planted chains
    pA = {y: coin for y in SCORED}
    same_ch = {y: [perfect] * 4 for y in SCORED}
    _, r0 = j_chain_gains(pA, same_ch, {y: tr for y in SCORED})
    diff_ch = {y: [perfect, coin, perfect, perfect] for y in SCORED}
    _, r1 = j_chain_gains(pA, diff_ch, {y: tr for y in SCORED})
    report(f"J's noise: identical chains give a range of 0 ({r0:.1e}); one chain at a coin gives log 2 ({r1:.4f})",
           r0 < 1e-12 and abs(r1 - (math.log(2) - l_perfect)) < 1e-9)
    # 4. the guardrail against the analytic density on a planted normal
    rng = np.random.default_rng(1)
    A_ = rng.normal(size=(51, 51))
    Sigma = A_ @ A_.T / 51 + np.eye(51)
    Q = PE.contrast_basis(51)
    centre = rng.normal(size=51)
    r = centre + np.linalg.cholesky(Sigma) @ rng.normal(size=51)
    exact = multivariate_normal(np.zeros(50), Q @ Sigma @ Q.T).logpdf(Q @ (r - centre))
    report(f"the guardrail's density equals the analytic Gaussian density on a planted normal (gap "
           f"{abs(ld(r, centre, Sigma, Q) - exact):.1e})", abs(ld(r, centre, Sigma, Q) - exact) < 1e-9)
    # a level shift common to all states does not move it
    report("a shift common to all 51 states leaves the guardrail's density unchanged",
           abs(ld(r + 7.0, centre, Sigma, Q) - ld(r, centre, Sigma, Q)) < 1e-9)
    # J's covariance from draws: the mean of the diagonal plus the covariance of the means
    mu_d = rng.normal(size=(200000, 3)) @ np.array([[1, 0, 0], [0.5, 1, 0], [0, 0, 2]]).T
    ps = np.full((200000, 3), 4.0)
    Cj = j_cov(mu_d, ps)
    Ct = np.array([[1, 0.5, 0], [0.5, 1.25, 0], [0, 0, 4]]) + 4 * np.eye(3)
    report(f"J's covariance (mean psi^2 on the diagonal plus cov of mu) recovers a planted one (largest gap "
           f"{np.abs(Cj - Ct).max():.3f})", np.abs(Cj - Ct).max() < 0.05)
    g_ = guardrail({2008: -10.0, 2012: -10.0, 2016: -10.0, 2020: -10.0}, {2008: -10.6, 2012: -10.1, 2016: -9.0, 2020: -10.2})
    report("guardrail rule on planted densities: worse in 3 of 4 fails, and is flagged",
           g_["fails"] and g_["flag"] and g_["elections_worse"] == 3)
    # 5. the bias of an estimated covariance, at J's effective sample sizes, tails at the floor
    base = Baseline()
    if BIAS_SOURCE.exists():
        Csh, own = bias_structure()
        bias, worst = {}, {}
        for n in BIAS_N:
            bias[n] = bias_measure(Csh, own, n)
            worst[n] = bias_measure(Csh + np.diag(own), np.full(51, 1e-9), n)
        b_ok = abs(bias[BIAS_N[0]][0]) <= BIAS_LIMIT
        report(f"the guardrail's bias from J's estimated covariance, planted draws with tails at nu = {BIAS_NU:.0f} and "
               f"J's structure from a made-up 7-day fit: {bias[BIAS_N[0]][0]:+.3f} at {BIAS_N[0]:,} effective draws, "
               f"{bias[BIAS_N[1]][0]:+.3f} at {BIAS_N[1]:,} (at most {BIAS_LIMIT} in size at {BIAS_N[0]:,}); reported: "
               f"with every state's variance in an unstructured mean, {worst[BIAS_N[0]][0]:+.3f} and "
               f"{worst[BIAS_N[1]][0]:+.3f}", b_ok)
        BIAS_RECORD.write_text(json.dumps(
            {"passes": bool(b_ok), "limit": BIAS_LIMIT, "n": BIAS_N[0],
             "bias_J_structure": {str(n): {"bias": b, "se": se} for n, (b, se) in bias.items()},
             "bias_unstructured": {str(n): {"bias": b, "se": se} for n, (b, se) in worst.items()}}, indent=1))
    else:
        skip("the guardrail's bias from J's estimated covariance (the run refuses until it is measured)",
             "ci_out/ec10/madeup/reduced_fit.npz", "python src/model/pres_joint.py outputs_test")
    # 6. the baseline gives back its stored forecasts by value
    par = {(y, d): base.parity(y, d) for y in SCORED for d in ASOF_DAYS if not (y == 2008 and d in (100, 60))}
    report(f"the baseline gives back its stored forecasts by value in all {len(par)} cells (pres_sim_asof.json; "
           f"failures: {[k for k, v in par.items() if not v]})", all(par.values()))
    # 7. section 16's scorer on a planted file of J's shape
    q = PN.load(cycles=SCORED)
    planted = {f"{y}/{d}": planted_j_cell(T[y], states, "perfect") for y in SCORED for d in ASOF_DAYS
               if not (y == 2008 and d in (100, 60))}
    cells, df = BT.score_file(planted, T, states, q)
    report("section 16's scorer reads a planted file of J's shape (14 cells, p_model and meta added): a perfect file "
           "scores no state error, no wrong call and the right count everywhere",
           len(cells) == 14 and all(c["states"]["all56"]["rmse"] < 1e-12 and c["states"]["all56"]["wrong"] == 0
                                    and c["count"]["error"] == 0 for c in cells.values()))
    planted0 = {f"{y}/0": planted_j_cell(T[y], states, "perfect") for y in SCORED}
    assert ED.DAY == 0
    c0, _ = ED.score(planted0, T, states, q)
    ab = ED.against_b3(c0)
    report("day 0: pres_election_day.score and against_b3 read a planted day-0 file of J's shape; a perfect file wins "
           "all four elections against B3", all(v["model_wins"] for v in ab.values()) and len(ab) == 4)
    # 7b. section 16's six flags at every date (2008 has no cell at 100 or 60 days)
    same7 = True
    for kind in ("perfect", "coin", "wrong"):
        pk = {f"{y}/{d}": planted_j_cell(T[y], states, kind) for y in SCORED for d in ASOF_DAYS
              if not (y == 2008 and d in (100, 60))}
        ck, _ = BT.score_file(pk, T, states, q)
        mine = flags_over([v for k, v in sorted(ck.items()) if k.endswith("/7")])
        theirs = BT.flags(ck)
        same7 &= all(mine[k] == theirs[k] for k in theirs)
    report("the six flags computed over a date's cells equal pres_backtest.flags at 7 days on planted perfect, coin and "
           "wrong files", same7)
    mixed = {k: (planted_j_cell(T[int(k[:4])], states, "wrong") if k.endswith("/100") else v) for k, v in planted.items()}
    cm, _ = BT.score_file(mixed, T, states, q)
    fb = flags_by_date(cm, c0)
    report("the flags are computed at 7, 100, 60, 30 and 0 days, over 4, 3, 3, 4 and 4 elections; a planted failure at "
           f"100 days fires all six there (fired: {fb[100]['fired']}) and leaves the other dates silent",
           [fb[d]["elections"] for d in (7, 100, 60, 30, 0)] == [4, 3, 3, 4, 4] and fb[100]["fired"] == 6
           and all(fb[d]["fired"] == 0 for d in (7, 60, 30, 0)))
    coin100 = {k: (planted_j_cell(T[int(k[:4])], states, "coin") if k.endswith("/100") else v) for k, v in planted.items()}
    cc, _ = BT.score_file(coin100, T, states, q)
    fc = flags_by_date(cc, c0)
    report("a planted forecast that is calibrated (perfect at every date, and a coin at 100 days with ranges that hold "
           "the results) leaves every date's flags silent",
           all(flags_by_date(cells, c0)[d]["fired"] == 0 for d in (7, 100, 60, 30, 0)) and fc[100]["fired"] == 0)
    # 8. the outputs file's own checks, on a made-up cell
    f = J.CI / "madeup" / "reduced_cell.json"
    if f.exists():
        cell = json.loads(f.read_text())
        oc = J.outputs_checks(cell)
        report(f"23.8's outputs checks on a made-up cell of J's ({', '.join(k for k in oc)})", all(oc.values()))
    else:
        skip("23.8's outputs checks on a made-up cell of J's", "ci_out/ec10/madeup/reduced_cell.json",
             "python src/model/pres_joint.py outputs_test")
    # 9. the early-calls diagnostic on planted centres with known lock-in dates
    dates = CALL_DATES[2012]
    cA = {100: -0.8, 60: -0.5, 30: -0.8, 7: 0.5, 0: 1.5}      # right from 7
    cJ = {100: 0.6, 60: 0.9, 30: 0.6, 7: 1.2, 0: 1.4}         # right from 100
    flip = {100: 1.0, 60: -1.0, 30: 1.0, 7: -1.0, 0: 2.0}     # changes four times; locks in on the day
    wrong = {100: 1.0, 60: 1.0, 30: 1.0, 7: 1.0, 0: -0.5}
    t_ok = (lock_in(cA, 2.0, dates) == 7 and lock_in(cJ, 2.0, dates) == 100 and lock_in(flip, 2.0, dates) == 0
            and lock_in(wrong, 2.0, dates) is None and reversals(flip, dates) == 4 and reversals(cA, dates) == 1)
    c1 = classify(cA, cJ, 2.0, dates)
    same_d = classify({d: 9.0 for d in dates}, {d: 5.0 for d in dates}, 4.5, dates)
    lvl = classify({d: 17.4 for d in dates}, {d: 18.0 for d in dates}, 20.0, dates)
    t_ok &= c1[0] == "J earlier" and c1[1] == 93 and same_d[0] == "same date, J closer" and abs(same_d[2] - 4.0) < 1e-12
    t_ok &= lvl[0] == "level" and abs(lvl[2] - 0.6) < 1e-12
    TT = {2012: {"margin": {"X": 2.0, "Y": 2.0, "Z": 4.5}, "ev": {"X": 10, "Y": 5, "Z": 3}}}
    res = early_calls({2012: {"X": cA, "Y": flip, "Z": {d: 9.0 for d in dates}}},
                      {2012: {"X": cJ, "Y": cA, "Z": {d: 5.0 for d in dates}}}, TT,
                      {2012: {"X": {"all", "close"}, "Y": {"all", "close"}, "Z": {"all", "close"}}})
    pa = res["all"]["by_election"][2012]
    t_ok &= (pa["counts"]["J earlier"] == 2 and pa["counts"]["same date, J closer"] == 1 and pa["electoral_votes"]["J earlier"] == 15
             and pa["reversals_more_than_once"] == {"J": 0, "A": 1} and abs(pa["mean_lead_days"] - (93 + 7 + 0) / 3) < 1e-12)
    report(f"the early-calls diagnostic on planted centres: lock-in dates, a call that flips four times, the five "
           f"classes ({EARLY_LEVEL:g} point level, {EARLY_CLOSE:g} points close; confirmed by the user), counts, "
           f"votes, the mean lead and the reversals", t_ok)
    # 10. the run is refused before S3
    try:
        _require_run()
        refused = False
    except AssertionError:
        refused = True
    report("the scoring run refuses to start while any of the 18 fits is missing or failing", refused or _fits_ready())
    print(f"{sum(ok)} of {len(ok)} checks pass" + (f"; {len(skipped)} skipped (not passed)" if skipped else ""))
    if not all(ok):
        sys.exit(1)


# ------------------------------------------------------------------------------------------------ the run (after S3)
REAL = {"fits": J.FITS, "asof": J.OUT_ASOF, "day0": J.OUT_DAY0, "out": OUT, "dry": False}


def _fits_ready(w=REAL):
    for (y, d) in J.CELLS:
        f = w["fits"] / f"{y}_{d}_diag.json"
        if not f.exists() or not json.loads(f.read_text()).get("passes"):
            return False
    return w["asof"].exists() and w["day0"].exists()


def _require_run(w=REAL):
    assert _fits_ready(w), "the scoring run waits for all 18 fits to pass and both outputs files to exist (23.3)"
    assert BIAS_RECORD.exists() and json.loads(BIAS_RECORD.read_text())["passes"], \
        "the scoring run waits for the guardrail's bias to be measured and within its limit (23.6): run checks"


def run(w=REAL):
    """The one scoring run (23.9). Refuses until all 18 fits exist and pass. Writes pres_joint_score.json and section
    16's files through the unchanged scorer. `w` names the files read and written: the real ones, or a planted world
    for the dry run (dry_run), which scores section 16 in-process and writes nothing under data/processed."""
    _require_run(w)
    T, states = BT.load_truth()
    q = PN.load(cycles=SCORED)
    asof = json.loads(w["asof"].read_text())
    day0 = json.loads(w["day0"].read_text())
    assert not any(k.startswith("2024") for k in list(asof) + list(day0)), "2024 is held out"
    base = Baseline()
    for y in SCORED:
        for d in ASOF_DAYS:
            if not (y == 2008 and d in (100, 60)):
                assert base.parity(y, d), f"the baseline does not give back {y}/{d}"
    pJ = {d: {y: {c: asof[f"{y}/{d}"]["contests"][c]["p_model"] for c in T[y]["ev"]} for y in SCORED if f"{y}/{d}" in asof}
          for d in ASOF_DAYS}
    pA = {d: {y: base.probabilities(y, d) for y in pJ[d]} for d in ASOF_DAYS}
    g7 = gains(pA[DAY], pJ[DAY], T)
    seed_pooled = [float(np.mean([G.loss(base.probabilities(y, DAY, s), T[y])[0] for y in SCORED])) for s in S.MC_SEEDS]
    chain_probs = {}
    for y in SCORED:
        z = np.load(w["fits"] / f"{y}_{DAY}_draws.npz")
        I = J.inputs(y, DAY)
        chain_probs[y] = [j_probabilities_from_draws(z["mu"][k], z["psi2"][k], z["muD"][k], I["Dstate"], states)
                          for k in range(z["mu"].shape[0])]
    _, j_range = j_chain_gains(pA[DAY], chain_probs, T)
    early = {d: gains(pA[d], pJ[d], T) for d in EARLY_DAYS}
    early_worse = all(np.mean([early[d][y] for y in EARLY_YEARS]) < 0 for d in EARLY_DAYS)
    gt = gates(g7, max(seed_pooled) - min(seed_pooled), j_range, early_worse)
    # guardrail
    Q = PE.contrast_basis(51)
    ldA, ldJ = {}, {}
    for y in SCORED:
        r = np.array([T[y]["margin"][s] for s in states])
        mA, cA = base.guard_inputs(y)
        ldA[y] = ld(r, mA, cA, Q)
        z = np.load(w["fits"] / f"{y}_{DAY}_draws.npz")
        mu = z["mu"].reshape(-1, 51); psi2 = z["psi2"].reshape(-1, 51)
        ldJ[y] = ld(r, mu.mean(0), j_cov(mu, psi2), Q)
    gr = guardrail(ldA, ldJ)
    # section 16 through the unchanged scorer; day 0 against B3
    if not w["dry"]:
        subprocess.run([sys.executable, str(HERE / "pres_backtest.py"), "run", str(w["asof"])], check=True)
        bt = json.loads((OUT / f"pres_backtest_{w['asof'].stem}.json").read_text())
    else:                                # the same scorer's functions, in-process, nothing written to data/processed
        cells_bt, df_bt = BT.score_file(asof, T, states, q)
        bt = json.loads(json.dumps({"cells": cells_bt, "pooled": BT.pooled(cells_bt, df_bt),
                                    "flags_7d": BT.flags(cells_bt)}, default=float))
    assert ED.DAY == 0                   # pres_election_day scores day 0
    cJ0, _ = ED.score(day0, T, states, q)
    cA0, _ = ED.score(json.loads((OUT / "pres_day0.json").read_text()), T, states, q)
    b3 = {"J": ED.against_b3(cJ0), "A": ED.against_b3(cA0)}
    b3_row = {"J_elections_won": sum(v["model_wins"] for v in b3["J"].values()),
              "A_elections_won": sum(v["model_wins"] for v in b3["A"].values()),
              "J_against_A": {y: {"state_error": (b3["J"][y]["model_state_error"], b3["A"][y]["model_state_error"]),
                                  "count_error": (b3["J"][y]["model_count_error"], b3["A"][y]["model_count_error"])} for y in b3["J"]}}
    # the decision table
    abt = json.loads((OUT / "pres_backtest.json").read_text())
    winner = {d: {"J": float(np.mean([bt["cells"][f"{y}/{d}"]["winner"]["logloss"] for y in EARLY_YEARS])),
                  "A": float(np.mean([abt["cells"][f"{y}/{d}"]["winner"]["logloss"] for y in EARLY_YEARS]))} for d in EARLY_DAYS}
    rmse = {d: {m_: float(np.sqrt(np.mean([src["cells"][f"{y}/{d}"]["states"]["all56"]["rmse"] ** 2 for y in EARLY_YEARS])))
                for m_, src in (("J", bt), ("A", abt))} for d in EARLY_DAYS}
    primary = {d: {"J": losses(pJ[d], T), "A": losses(pA[d], T)} for d in EARLY_DAYS}
    flags = flags_by_date(bt["cells"], cJ0)
    verdict = {"gates": gt, "guardrail": gr,
               "reading": ("pass, flagged" if gt["passes_all"] and not gr["fails"] else
                           "not shown to be better on the registered score")}
    runnable = {"ladder": "L0", "parameterization": dict(J.PARAM),
                "minutes_per_fit": {f"{y}/{d}": json.loads((w["fits"] / f"{y}_{d}_diag.json").read_text())["wall_min"] for (y, d) in J.CELLS}}
    table = decision_table(primary, winner, rmse, flags, b3_row, verdict, runnable)
    # early calls, from the stored centres of both models
    stored0 = json.loads((OUT / "pres_day0.json").read_text())
    cent_A, cent_J = {}, {}
    for y in SCORED:
        cent_A[y], cent_J[y] = {}, {}
        for c in list(states) + J.DISTRICTS:
            cent_A[y][c] = {d: (stored0 if d == 0 else base.stored)[f"{y}/{d}"]["contests"][c]["centre"] for d in CALL_DATES[y]}
            cent_J[y][c] = {d: (day0 if d == 0 else asof)[f"{y}/{d}"]["contests"][c]["centre"] for d in CALL_DATES[y]}
    calls = early_calls(cent_A, cent_J, T, call_groups(T, states, q))
    res = {"decision_table": table, "primary_7d": {"gains": g7, "losses_J": losses(pJ[DAY], T), "losses_A": losses(pA[DAY], T)},
           "gates": gt, "guardrail": {"ld_A": ldA, "ld_J": ldJ, **gr}, "day0_against_B3": b3, "early_calls": calls,
           "calls_7d": {y: {"J": G.loss(pJ[DAY][y], T[y])[1:], "A": G.loss(pA[DAY][y], T[y])[1:]} for y in SCORED},
           "early_thresholds": {"level": EARLY_LEVEL, "close": EARLY_CLOSE}}
    name = w.get("name", "pres_joint_score.json")     # the revision round names its own file (JF's second look)
    (w["out"] / name).write_text(json.dumps(res, indent=1, default=float))
    if w["dry"]:
        return res
    print(json.dumps({"decision_table": table}, indent=1, default=float))
    print(f"written: {name}")


DRY = J.CI / "dryrun"


def dry_run():
    """The whole scoring path on a planted world: all 18 cells' draws are the made-up fit of pres_joint.py
    outputs_test (relabelled to each cell; nothing from a real fit), their diagnostics files planted as passing, and
    the two outputs files built from those draws by pres_joint.cell_outputs. Writes only under ci_out/ec10/dryrun and
    prints pass or fail lines: it checks that run() completes and that its pieces have the expected shape."""
    src = J.CI / "madeup" / "reduced_fit.npz"
    assert src.exists(), "needs ci_out/ec10/madeup/reduced_fit.npz: python src/model/pres_joint.py outputs_test"
    assert BIAS_RECORD.exists(), "needs the bias measurement: python src/model/pres_joint_score.py checks"
    fits = DRY / "fits"
    fits.mkdir(parents=True, exist_ok=True)
    z = np.load(src)
    asof, day0 = {}, {}
    for (y, d) in J.CELLS:
        np.savez_compressed(fits / f"{y}_{d}_draws.npz", mu=z["mu"], psi2=z["psi2"], muD=z["muD"])
        (fits / f"{y}_{d}_diag.json").write_text(json.dumps({"passes": True, "wall_min": 1.0, "planted": True}))
        I = J.inputs(y, d)
        cell = J.cell_outputs(z["mu"].reshape(-1, 51), z["psi2"].reshape(-1, 51), z["muD"].reshape(-1, 5), I,
                              seed=y * 1000 + d, meta={"planted": True})
        (day0 if d == 0 else asof)[f"{y}/{d}"] = cell
    (DRY / "asof.json").write_text(json.dumps(asof, indent=0, default=float))
    (DRY / "day0.json").write_text(json.dumps(day0, indent=0, default=float))
    w = {"fits": fits, "asof": DRY / "asof.json", "day0": DRY / "day0.json", "out": DRY, "dry": True}
    res = run(w)
    t = res["decision_table"]
    fl = t["section 16 flags"]
    lines = [
        ("the scoring run completes on a planted world of 18 cells (made-up draws), writing only under ci_out", True),
        ("the decision table holds the 100- and 60-day rows over 2012 to 2020, the flags at 7 days and, apart, at 100, "
         "60, 30 and 0 days over 3, 3, 4 and 4 elections, day 0 against B3, the verdict and whether J can be run",
         set(t) == {"100 days", "60 days", "section 16 flags", "election day against B3", "registered verdict",
                    "whether J can be run"}
         and all(len(t[f"{d} days"]["primary_by_election"]) == 3 for d in EARLY_DAYS)
         and fl["at 7 days"]["elections"] == 4
         and [fl["elsewhere (counted apart)"][d]["elections"] for d in (100, 60, 30, 0)] == [3, 3, 4, 4]),
        ("the gates, the guardrail and the early calls are computed over the four elections (2008 at 30, 7 and 0 days "
         "only in the early calls)",
         len(res["gates"]["by_election"]) == 4 and len(res["guardrail"]["worsening_by_election"]) == 4
         and set(res["early_calls"]["all"]["by_election"]) == set(SCORED)),
    ]
    for line, ok_ in lines:
        print(f"  {'pass' if ok_ else 'FAIL'}  {line}")
    print("written: ci_out/ec10/dryrun/ (planted; no figure read)")
    # extended for the revision round (section 23): its scoring on a planted world of J, J's long fits and JF
    import pres_joint_revision as RV
    print("the revision round's scoring:")
    lines += RV.dry_run()
    print(f"{sum(ok_ for _, ok_ in lines)} of {len(lines)} dry-run lines pass")
    if not all(ok_ for _, ok_ in lines):
        sys.exit(1)


if __name__ == "__main__":
    {"checks": checks, "run": run, "dry_run": dry_run}[sys.argv[1] if len(sys.argv) > 1 else "checks"]()
