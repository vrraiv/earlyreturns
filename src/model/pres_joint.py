"""EC-10: the joint Bayesian model J of the 56 presidential contests (ELECTORAL_COLLEGE.md, section 23).

One probability model of every poll and every result, fitted in one pass with NumPyro's NUTS on the CPU. For the
forecast of election y at d days out, every election from 2000 to y - 4 is in the same fit with its polls and its
results; y enters with the polls that ended before the date. e is an election, s one of the 51 states, t days before
election day, i a poll. Margins are Democratic minus Republican, two-party, in points.

  election day   r_es = alpha_e + b1 lean1_es + b2 lean2_es + sigma_T U^T_es
  polls' miss    m_es = beta_e + sigma_B U^B_es
  the path       p_es(t) = r_es + m_es + sigma_W B_e(t) + sigma_w sqrt(lam_es) B_es(t)     (walks on a 7-day grid)
  a state poll   y_i ~ N(p_es(t_i) + h_ef + pi_g + gamma a_i, se_i^2 + sigma_x^2)
  national poll  y_i ~ N(sum_s v_es p_es(t_i) + omega_e + h_ef + pi_g + gamma a_i, se_i^2 + sigma_xN^2)
  shared/own     U^c_es = (a^c G^c - sum_t v_t a^c_t G^c_t)_s + a^c_s sqrt(lam_es) eps^c_es,
                 G^c = sqrt(rho_k) K^(1/2) z_k + sqrt(rho_b) ltil z_b + sqrt(rho_w) w z_w,
                 a^c_s = 1 / sqrt(1 + rho_k + rho_b ltil_s^2 + rho_w w_s^2)
  tails          lam_es = (nu - 2) / nu * InvGamma(nu / 2, nu / 2), nu > NU_FLOOR = 5
  fundamentals   F_y(d) ~ N(sum_s v_ys (r_ys - its own part), V_F(d))           (the forecast's election only)
                 JF, the revision round (inputs(..., fade=True)): the variance is V_F(d) 150 / min(d, 150) for
                 d >= 1, and at d = 0 there is no reading at all (fund_variance; section 23, the revision round)
  districts      r_ej = r_e,s(j) + lean_ej + sigma_D eps_ej
  1980 to 1996   M_e ~ N(0, sigma_beta^2 + sigma_omega^2 + 1)                    (question 3)
  se_i           100 sqrt((1 - (y_i / 100)^2) / n_i)

For the forecast's election the sampler draws each state's three own parts (election day, the polls' miss, the own
walk from election day to the date) as one sum q_s ~ N(0, lam_s tau_s^2), tau_s^2 = (sigma_T a^T_s)^2 +
(sigma_B a^B_s)^2 + d sigma_w^2, and the split is exact afterwards (23.5):
  k_s = (sigma_T a^T_s)^2 / tau_s^2,  mu_s = level_s + k_s q_s,  psi_s^2 = lam_s k_s (tau_s^2 - (sigma_T a^T_s)^2).

Optionally (PARAM["level"] = "sum", 23.3 item 3) the forecast's alpha, beta and national walk to the date are drawn
as their sum S, which is all the polls see, and split exactly afterwards given S and the fundamentals' reading
(level_split gives the algebra). Optionally (PARAM["centre_min"]) heavily polled states are drawn centred. Both
leave the posterior unchanged and are checked to.

Nothing here prints a forecast, a margin or a probability, for any election, made-up or real. 2024 is refused by
every loader.

Run:  python src/model/pres_joint.py checks       (inputs, leak tests, counts, the gradient, the conditional form;
                                                  pass or fail only; reads the recovery summary if it exists)
      python src/model/pres_joint.py recovery     (23.7: 20 made-up histories at the reduced size, resumable;
                                                  writes ci_out/ec10/recovery/, prints pass or fail lines and counts)
      python src/model/pres_joint.py level_compare  (one reduced made-up history fitted with the level split and as a sum)
      python src/model/pres_joint.py checks_fade    (the revision round: JF's checks on made-up data; reads the two
                                                  below; J's own checks are unchanged)
      python src/model/pres_joint.py recovery fade  (23.7's recovery with the fade on; writes ci_out/ec10/recovery_fade/)
      python src/model/pres_joint.py level_compare fade   (the same comparison with the fade on)
      python src/model/pres_joint.py timing [L0|L1] (23.4: one made-up fit at the largest cell's size; prints the
                                                  wall time, effective draws per minute and the diagnostics)
"""
import json
import os
import sys
import time
from pathlib import Path

CHAINS = 4
os.environ.setdefault("XLA_FLAGS", f"--xla_force_host_platform_device_count={CHAINS}")
os.environ.setdefault("JAX_PLATFORMS", "cpu")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import norm  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
from common import ROOT  # noqa: E402
import pres_prior as PP  # noqa: E402
import pres_nowcast as PN  # noqa: E402
import pres_thin_states as TS  # noqa: E402
import pres_errors as PE  # noqa: E402
import pres_sim as S  # noqa: E402
import pres_fund_blend as FB  # noqa: E402

INTERIM = ROOT / "data" / "interim"
CI = ROOT / "ci_out" / "ec10"

# ------------------------------------------------------------------------------------------------ registered constants
FIRST = 2000                            # every election from 2000 to y - 4 is in the fit
LAST = 2020                             # no row after 2020 is read: 2024 is sealed
YEARS = (2000, 2004, 2008, 2012, 2016, 2020)
CELLS = [(2008, d) for d in (30, 7, 0)] + [(y, d) for y in (2012, 2016, 2020) for d in (100, 60, 30, 7, 0)]
BUILD_CELLS = [(2004, 30), (2004, 7)]   # 2004, the one real election for building (Phase 5, after S2)
MAX_DAYS = 308                          # polls with mid more than 308 days out are left out
KNOT = 7                                # knots every 7 days
L1_KNOT, L1_NEAR = 14, 56               # ladder step L1: every 14 days beyond 56 days before the date
POP_EFFECTS = ("rv", "a", "u")          # lv and v are the reference
DISTRICTS = list(S.DISTRICTS)
NAT_HISTORY = True                      # question 3: the 1980 to 1996 national misses are in
NAT_HISTORY_YEARS = (1980, 1984, 1988, 1992, 1996)
NAT_HISTORY_READINGS = 7                # the mean of the last 7 readings before election day
NAT_HISTORY_ALLOWANCE = 1.0             # squared points for the series being a plain average
NU_FLOOR = 5.0                          # question 5, confirmed 2026-11-29
FADE_DAYS = 150                         # JF (the revision round): the fundamentals' variance times 150 / min(d, 150)
# the priors (23.1); half-normal scales
PRIOR_ALPHA = 20.0
PRIOR_B1 = (1.0, 0.5)
PRIOR_B2 = (0.0, 0.5)
SCALE_PRIORS = {"sigma_T": 8.0, "sigma_B": 4.0, "sigma_beta": 4.0, "sigma_omega": 2.0, "sigma_W": 0.5,
                "sigma_w": 0.5, "sigma_h": 3.0, "sigma_x": 3.0, "sigma_xN": 3.0, "sigma_D": 5.0}
PRIOR_RHO = 1.0                         # half-normal(1) for each of rho_T[k, b, w] and rho_B[k, b, w]
PRIOR_PI = 2.0
PRIOR_GAMMA = 3.0
PRIOR_NU = (2.0, 0.1)                   # Gamma(shape 2, rate 0.1), kept above NU_FLOOR
# the sampler (23.3)
WARMUP, SAMPLES, TARGET_ACCEPT, MAX_TREE_DEPTH = 1000, 2000, 0.90, 10
BUDGET_MIN = 60.0                       # 23.4: a fit must finish inside 60 minutes
# parameterization switches (23.3, item 3: changes that leave the posterior unchanged)
PARAM = {"house": "noncentred", "tails": "standardized", "centre_min": None, "level": "sum"}       # level: the user's decision of 2026-11-29 (section 23); "split" is kept for the checks
CENTRE_MIN = 20                         # state polls in an election for its state to be drawn centred (a candidate setting)
# made-up data (23.7)
RECOVERY_HISTORIES = 20
RECOVERY_NEED = 17                      # the rule before the correction (2026-11-29), reported only
RECOVERY_EACH_MIN = 14                  # amended rule: no quantity inside its 90% range in fewer than 14 of 20
RECOVERY_DESIGN = (2020, 7)             # the reduced size: the last three elections of this cell's design ...
RECOVERY_ELECTIONS = 3
RECOVERY_FRAC = 1.0 / 3.0               # ... and a third of the polls (one fixed subset)
RECOVERY_WARMUP, RECOVERY_SAMPLES = 1000, 1000
COVER_LO, COVER_HI = 0.75, 0.85         # the band before the correction, reported only; amended: within 2 standard errors of 80%
LOGLOSS_Z = 2.0                         # "within simulation error": |realized - expected| <= 2 standard errors
CONDITIONAL_DRAWS = 400_000
CONDITIONAL_TOL = 0.005
TIMING_DESIGN = (2020, 0)               # the largest cell

MONITOR_SCALARS = list(SCALE_PRIORS) + ["b1", "b2", "nu", "gamma"]
MONITOR_VECTORS = {"rho_T": 3, "rho_B": 3, "pi": 3}
REPORTED = "reported"                   # the status of a line that is reported and decides nothing (never a pass)
RECOVERY_SCALES = list(SCALE_PRIORS) + ["nu"] + [f"rho_T[{i}]" for i in range(3)] + [f"rho_B[{i}]" for i in range(3)]


# ------------------------------------------------------------------------------------------------ Phase 1: inputs
def knots(start, maxday, ladder="L0"):
    """Knot times from the date (election day for an earlier election) back to the first knot at or beyond the
    election's earliest poll (no poll is more than MAX_DAYS out)."""
    end = min(float(maxday), MAX_DAYS) if maxday is not None else start
    t = [float(start)]
    while t[-1] < end:
        step = L1_KNOT if (ladder in ("L1", "L3") and t[-1] - start >= L1_NEAR) else KNOT
        t.append(t[-1] + step)
    return np.array(t)


def _national_history():
    d = pd.read_csv(INTERIM / "president_national_poll_days.csv", parse_dates=["date", "election_date"])
    d = d[d.cycle.isin(NAT_HISTORY_YEARS)]
    out = []
    for y in NAT_HISTORY_YEARS:
        x = d[(d.cycle == y) & (d.date < d.election_date)].sort_values("date")
        out.append(float(x.margin_2p.tail(NAT_HISTORY_READINGS).mean() - x.result_margin_2p.iloc[0]))
    return np.array(out)


_CACHE = {}


def _sources():
    """The loaders, read once: polls, results, leans, shares, demographics, districts. All refuse 2024."""
    if not _CACHE:
        q = PP.load_polls()
        assert q.cycle.max() <= LAST and 2024 not in set(q.cycle), "2024 is held out"
        R = TS.load_results()
        assert max(y for y, _ in R) <= LAST
        L = PP.load_leans(R)
        sh, marg, nat = S.shares()
        pop, vint = S.populations()
        D = S.district_table()
        assert D.year.max() <= LAST
        _CACHE.update(q=q, R=R, L=L, sh=sh, pop=pop, vint=vint, D=D, demo=PE.Demo(),
                      states=sorted({s for (_, s) in R if s != "US"}), weights={})
    return _CACHE


def turnout_weights(e):
    """v_e: T1 through pres_sim.asof_weights for 2008 to 2020; the previous election's two-party vote shares for 2000
    and 2004 (23.2)."""
    c = _sources()
    if e not in c["weights"]:
        if e in (2000, 2004):
            v = c["sh"][e - 4].values
            v = v / v.sum()
        else:
            v, _ = S.asof_weights("T1", e, c["sh"], c["pop"], c["vint"])
        assert list(c["sh"].index) == c["states"]
        c["weights"][e] = np.asarray(v, float)
    return c["weights"][e]


def poll_pool(q, e, t):
    """The polls of election e admitted at date t: ended before t, thinned, mid at most MAX_DAYS out."""
    x = q[q.cycle == e]
    x = x[x.end < t]
    x = PN.thin(x)
    el = x.election.iloc[0] if len(x) else None
    if el is not None:
        day = (el - pd.to_datetime(x.mid)).dt.days
        x = x.assign(day=day.values)
        x = x[x.day <= MAX_DAYS]
    return x


def inputs(y, d, polls=None, results=None, districts=None, first=FIRST, ladder="L0", frac=None, frac_seed=0,
           fade=False):
    """The arrays J is given for the forecast of election y at d days out, with the elections from `first` to y - 4
    stacked in. `polls` and `results` replace the loaders' frames (the leak tests plant rows this way). `frac` keeps
    a fixed random share of each election's admitted polls (the reduced size of 23.7). `fade` = True gives JF, the
    revision round's model: the same arrays, with the fundamentals' variance widened as fund_variance says (off by
    default, which is J)."""
    assert y <= LAST and 2024 not in (y,), "2024 is held out"
    c = _sources()
    q = c["q"] if polls is None else polls
    R = c["R"] if results is None else results
    assert q.cycle.max() <= LAST and max(yy for yy, _ in R) <= LAST, "2024 is held out"
    states = c["states"]
    D = c["D"] if districts is None else districts
    years = [e for e in YEARS if first <= e <= y]
    E = len(years)
    el_dates = q.groupby("cycle").election.first()
    sidx = {s: i for i, s in enumerate(states)}
    rng = np.random.default_rng(frac_seed)

    lean1, lean2, v, ltil, wz, Ksqrt, Kmat, leanD = [], [], [], [], [], [], [], []
    tk, polls_e, counts = [], [], {}
    for e in years:
        el = el_dates[e]
        start = d if e == y else 0
        t = el - pd.Timedelta(days=start)
        allq = q[(q.cycle == e) & (q.end < t)]
        dist = allq.geo.isin(DISTRICTS)
        counts[e] = {"state": int((~dist & (allq.geo != "US")).sum()), "national": int((allq.geo == "US").sum()),
                     "district": int(dist.sum())}
        x = poll_pool(q, e, t)
        if frac is not None and len(x):
            x = x.iloc[np.sort(rng.choice(len(x), int(round(frac * len(x))), replace=False))]
        counts[e]["admitted"] = int(len(x))
        polls_e.append(x)
        tk.append(knots(start, x.day.max() if len(x) else None, ladder))
        l1 = np.array([c["L"][(e - 4, s)] for s in states]); l2 = np.array([c["L"][(e - 8, s)] for s in states])
        lean1.append(l1); lean2.append(l2)
        v.append(turnout_weights(e))
        feat = c["demo"].features(e, "year_before", states)
        K = PE.kernel(feat["M"])
        lam_, U = np.linalg.eigh(K)
        Ksqrt.append(U * np.sqrt(np.clip(lam_, 0.0, None)) @ U.T)
        Kmat.append(K)
        ltil.append((l1 - l1.mean()) / PE.LEAN_SCALE)
        wz.append(feat["z_w"])
        leanD.append(np.array([S.district_lean(D, e, j) for j in DISTRICTS]))

    K_e = [len(t_) for t_ in tk]
    base = np.cumsum([0] + [51 * k for k in K_e])[:-1]          # flat offsets of each election's (51, K) path
    nbase = np.cumsum([0] + K_e)[:-1]                            # flat offsets of each election's national path
    off = np.cumsum([0] + [k - 1 for k in K_e])                  # column offsets of each election's walk steps
    gaps = np.concatenate([np.diff(t_) for t_ in tk]) if off[-1] else np.zeros(0)
    step_e = np.concatenate([np.full(k - 1, i) for i, k in enumerate(K_e)]).astype(int)

    # polls, flat
    rows = []
    firm_of = {}
    for i, (e, x) in enumerate(zip(years, polls_e)):
        for r in x.itertuples(index=False):
            kind = 1 if r.geo == "US" else (2 if r.geo in DISTRICTS else 0)
            st = sidx[r.geo[:2]] if kind != 1 else -1
            jd = DISTRICTS.index(r.geo) if kind == 2 else -1
            fk = (e, r.pkey)
            if fk not in firm_of:
                firm_of[fk] = len(firm_of)
            tt = tk[i]
            j0 = int(np.searchsorted(tt, r.day, side="right") - 1)
            j0 = min(max(j0, 0), len(tt) - 2)
            f = (r.day - tt[j0]) / (tt[j0 + 1] - tt[j0])
            rows.append((i, kind, st, jd, float(r.day), float(r.m), float(r.n), POP_EFFECTS.index(r.pop) + 1
                         if r.pop in POP_EFFECTS else 0, firm_of[fk], int(r.sg), j0, f, r.poll_id))
    P = pd.DataFrame(rows, columns=["e", "kind", "s", "j", "day", "y", "n", "pop", "firm", "sg", "j0", "f", "poll_id"])
    se = 100.0 * np.sqrt((1.0 - (P.y.values / 100.0) ** 2) / P.n.values)
    st_ = P.kind.values != 1
    i0 = np.where(st_, base[P.e.values] + np.maximum(P.s.values, 0) * np.array(K_e)[P.e.values] + P.j0.values,
                  nbase[P.e.values] + P.j0.values)
    dk = np.where(P.kind.values == 2, P.e.values * 5 + np.maximum(P.j.values, 0), E * 5)

    # results of the earlier elections; the forecast's election's result is never read
    r = np.array([[R[(e, s)][0] for s in states] for e in years[:-1]])
    rD = np.array([[float(D[(D.year == e) & (D.contest == j)].margin_2p.iloc[0]) for j in DISTRICTS] for e in years[:-1]])
    fb = FB.table()[str(y)][str(max(int(d), 7))]
    I = {
        "y": y, "d": float(d), "years": years, "E": E, "ladder": ladder, "states": states, "K": K_e, "tk": tk,
        "base": base, "nbase": nbase, "off": off, "gaps": gaps, "step_e": step_e, "counts": counts,
        "lean1": np.array(lean1), "lean2": np.array(lean2), "v": np.array(v), "ltil": np.array(ltil), "w": np.array(wz),
        "Ksqrt": np.array(Ksqrt), "K_kernel": np.array(Kmat), "leanD": np.array(leanD),
        "Dstate": np.array([sidx[j[:2]] for j in DISTRICTS]),
        "polls": P, "nfirm": len(firm_of),
        "S_mask": st_, "i0": i0, "f": P.f.values, "dk": dk,
        "obs": {"y": P.y.values.astype(float), "se": se, "r": r, "rD": rD, "F": float(fb["fund"]),
                "M": _national_history()},
        "Vf": float(fb["Vf"]),
        "fade": bool(fade),
        "ev": S.electoral_votes(y),
    }
    return I


def fund_variance(I):
    """The variance of the fundamentals' reading the model uses, or None for no reading.

    J (I["fade"] False): V_F(d) as the table gives it, I["Vf"] itself (the same float, so J's code path is unchanged).
    JF (I["fade"] True; section 23, the revision round):
        V_F(d) * FADE_DAYS / min(d, FADE_DAYS)   for d >= 1
        None                                     for d = 0: no reading, the limit of an infinite variance
    The table's V_F is read at max(d, 7) days (inputs), so below 7 days the widening starts from the 7-day value.
    At FADE_DAYS = 150: 100 days x1.5, 60 x2.5, 30 x5, 7 x21.4."""
    if not I.get("fade", False):
        return I["Vf"]
    d = float(I["d"])
    assert d == 0 or d >= 1, "the fade is defined at d = 0 and at d >= 1"
    return None if d == 0 else I["Vf"] * FADE_DAYS / min(d, FADE_DAYS)


# ------------------------------------------------------------------------------------------------ Phase 2: the model
def _jax():
    import jax
    jax.config.update("jax_enable_x64", True)
    import jax.numpy as jnp
    import numpyro
    import numpyro.distributions as dist
    from numpyro.distributions import constraints
    return jax, jnp, numpyro, dist, constraints


def _static(I, cfg=None):
    """The fixed design the model closes over (index arrays, covariates); data values are passed separately."""
    P = I["polls"]
    sm = I["S_mask"]
    out = {
        "E": I["E"], "d": I["d"], "K": I["K"], "off": I["off"], "nfirm": I["nfirm"],
        "lean1": I["lean1"], "lean2": I["lean2"], "v": I["v"], "ltil": I["ltil"], "w": I["w"], "Ksqrt": I["Ksqrt"],
        "leanD": I["leanD"], "Dstate": I["Dstate"], "sqrtgap": np.sqrt(I["gaps"]), "step_e": I["step_e"],
        "Vf": fund_variance(I),                                  # J: I["Vf"] itself; JF: widened, or None at d = 0
        # state and district polls
        "s_i0": I["i0"][sm], "s_f": I["f"][sm], "s_firm": P.firm.values[sm], "s_pop": P["pop"].values[sm],
        "s_sg": P.sg.values[sm].astype(float), "s_dk": I["dk"][sm],
        # national polls
        "n_i0": I["i0"][~sm], "n_f": I["f"][~sm], "n_firm": P.firm.values[~sm], "n_pop": P["pop"].values[~sm],
        "n_sg": P.sg.values[~sm].astype(float), "n_e": P.e.values[~sm],
        "S_mask": sm,
    }
    # which (election, state) pairs are drawn centred: at least CENTRE_MIN state polls admitted
    cmin = dict(PARAM, **(cfg or {}))["centre_min"]
    E, K, off = I["E"], I["K"], I["off"]
    Ktot = int(off[-1])
    n_es = np.zeros((E, 51), int)
    st_polls = P[P.kind == 0]
    np.add.at(n_es, (st_polls.e.values, st_polls.s.values), 1)
    cen = (n_es >= cmin) if cmin is not None else np.zeros((E, 51), bool)
    out["centred"] = bool(cen.any())
    out["n_centred"] = cen.sum(1).tolist()
    flatB = np.arange((E - 1) * 51).reshape(E - 1, 51)
    out["Bc"], out["Bn"] = flatB[cen[:-1]], flatB[~cen[:-1]]
    out["Qc"], out["Qn"] = np.where(cen[-1])[0], np.where(~cen[-1])[0]
    rows_l, seg_l, used, X_init = [], [], [], []
    pos = 0
    means = st_polls.groupby(["e", "s"]).y.mean() if len(st_polls) else None
    for e in range(E):
        rows = np.where(cen[e])[0] if K[e] > 1 else np.zeros(0, int)
        rows_l.append(rows)
        seg_l.append((pos, pos + len(rows) * (K[e] - 1)))
        pos += len(rows) * (K[e] - 1)
        for s in rows:
            used.extend(s * Ktot + np.arange(off[e], off[e + 1]))
            X_init.extend([float(means[(e, s)])] * (K[e] - 1))
    out["Wc_rows"], out["Wc_seg"], out["nX"] = rows_l, seg_l, pos
    out["Wn"] = np.setdiff1d(np.arange(51 * Ktot), np.array(used, int))
    out["X_init"] = np.array(X_init)
    return out


def data_arrays(I, obs=None):
    o = I["obs"] if obs is None else obs
    sm = I["S_mask"]
    return {"ys": o["y"][sm], "ses": o["se"][sm], "yn": o["y"][~sm], "sen": o["se"][~sm], "r": o["r"], "rD": o["rD"],
            "F": o["F"], "M": o["M"]}


def core(p, st, data, jnp):
    """The deterministic part of J given one draw `p` (constrained values, every standardized draw in full) and the
    data: per election the level, the shared miss, the own shares a^T, a^B and lam; the paths; the forecast's k, mu
    and psi^2."""
    H = core_head(p, st, data, jnp)
    path0 = first_knot(p, H, st, data, jnp)
    return core_tail(p, H, path0, st, jnp)


def core_head(p, st, data, jnp):
    """Everything before the first knot: lam, the level, the shared miss, the own shares, tau^2."""
    d = st["d"]
    sT, sB = p["sigma_T"], p["sigma_B"]
    rT, rB = p["rho_T"], p["rho_B"]
    nu = NU_FLOOR + p["nu_ex"]
    lam = (nu - 2.0) / nu * p["lt"]                                                       # (E, 51)

    def shared(r, zk, zb, zw):
        G = (jnp.sqrt(r[0]) * jnp.einsum("eij,ej->ei", st["Ksqrt"], zk) + jnp.sqrt(r[1]) * st["ltil"] * zb[:, None]
             + jnp.sqrt(r[2]) * st["w"] * zw[:, None])
        a = 1.0 / jnp.sqrt(1.0 + r[0] + r[1] * st["ltil"] ** 2 + r[2] * st["w"] ** 2)
        x = a * G
        return x - jnp.sum(st["v"] * x, axis=1, keepdims=True), a

    shT, aT = shared(rT, p["zT_k"], p["zT_b"], p["zT_w"])
    shB, aB = shared(rB, p["zB_k"], p["zB_b"], p["zB_w"])
    beta = p["sigma_beta"] * p["z_beta"]
    level = p["alpha"][:, None] + p["b1"] * st["lean1"] + p["b2"] * st["lean2"] + sT * shT
    miss = beta[:, None] + sB * shB
    tT2 = (sT * aT[-1]) ** 2
    tau2 = tT2 + (sB * aB[-1]) ** 2 + d * p["sigma_w"] ** 2
    return {"lam": lam, "level": level, "miss": miss, "aT": aT, "aB": aB, "beta": beta, "tT2": tT2, "tau2": tau2,
            "nu": nu, "sd_B": sB * aB[:-1] * jnp.sqrt(lam[:-1]), "sd_q": jnp.sqrt(lam[-1] * tau2),
            "inc_nat": p["sigma_W"] * st["sqrtgap"] * p["zW"]}


def first_knot(p, H, st, data, jnp):
    """The first knot: earlier elections from their results, the forecast's from the collapsed own sum q."""
    path0_early = data["r"] + H["miss"][:-1] + H["sd_B"] * p["eps_B"]
    path0_f = H["level"][-1] + H["miss"][-1] + p["sigma_W"] * np.sqrt(st["d"]) * p["zW0"] + H["sd_q"] * p["eps_q"]
    return jnp.concatenate([path0_early, path0_f[None, :]], axis=0)


def core_tail(p, H, path0, st, jnp):
    """The walks from the first knot, and the forecast's k, mu and psi^2."""
    E = st["E"]
    lam, level, tT2, tau2 = H["lam"], H["level"], H["tT2"], H["tau2"]
    q = H["sd_q"] * p["eps_q"]
    inc_nat = H["inc_nat"]
    inc_own = p["sigma_w"] * jnp.sqrt(lam[st["step_e"]].T) * st["sqrtgap"][None, :] * p["zw"]
    flat, nflat = [], []
    for e in range(E):
        a, b = int(st["off"][e]), int(st["off"][e + 1])
        steps = inc_nat[None, a:b] + inc_own[:, a:b]
        pe = path0[e][:, None] + jnp.concatenate([jnp.zeros((51, 1)), jnp.cumsum(steps, axis=1)], axis=1)
        flat.append(pe.ravel())
        nflat.append(st["v"][e] @ pe)
    path = jnp.concatenate(flat)
    npath = jnp.concatenate(nflat)
    k = tT2 / tau2
    return dict(H, path=path, npath=npath, k=k, mu=level[-1] + k * q, psi2=lam[-1] * k * (tau2 - tT2))


def poll_moments(p, C, st, data, jnp):
    """Each poll's mean and standard deviation given one draw: state and district polls read the state's path
    (plus the district's offset: the earlier elections' known r_j - r_s(j), the forecast's lean_j + sigma_D eps_j),
    national polls the turnout-weighted path plus omega_e; both add the house effect, the population effect and the
    sponsor's lean. Used by the model and by the poll predictive check alike."""
    doff = jnp.concatenate([(data["rD"] - data["r"][:, st["Dstate"]]).ravel(),
                            st["leanD"][-1] + p["sigma_D"] * p["eps_D"], jnp.zeros(1)])
    pi0 = jnp.concatenate([jnp.zeros(1), p["pi"]])
    h = p["h"] if "h" in p else p["sigma_h"] * p["z_h"]
    path, npath = C["path"], C["npath"]
    mu_s = ((1.0 - st["s_f"]) * path[st["s_i0"]] + st["s_f"] * path[st["s_i0"] + 1] + h[st["s_firm"]]
            + pi0[st["s_pop"]] + p["gamma"] * st["s_sg"] + doff[st["s_dk"]])
    omega = p["sigma_omega"] * p["z_omega"]
    mu_n = ((1.0 - st["n_f"]) * npath[st["n_i0"]] + st["n_f"] * npath[st["n_i0"] + 1] + omega[st["n_e"]]
            + h[st["n_firm"]] + pi0[st["n_pop"]] + p["gamma"] * st["n_sg"])
    return (mu_s, jnp.sqrt(data["ses"] ** 2 + p["sigma_x"] ** 2), mu_n, jnp.sqrt(data["sen"] ** 2 + p["sigma_xN"] ** 2))


def poll_pit(samples, st, data):
    """The poll predictive check's ingredient (23.7): for each poll, its predictive distribution function at the
    observed margin, the mean over draws of Phi((y_i - mean_i) / sd_i). A poll is inside its 80% predictive range when
    this lies in [0.1, 0.9]. Returns the per-poll sum over the draws given (state polls, national polls)."""
    jax, jnp, *_ = _jax()

    def one(p):
        C = core(p, st, data, jnp)
        mu_s, sd_s, mu_n, sd_n = poll_moments(p, C, st, data, jnp)
        return (jax.scipy.stats.norm.cdf((data["ys"] - mu_s) / sd_s), jax.scipy.stats.norm.cdf((data["yn"] - mu_n) / sd_n))

    keys = [k for k in samples if k not in ("zeta_lt", "S_level", "z_alpha_f", "z_split_f", "alpha_early", "z_beta_early",
                                            "eps_B_n", "eps_q_n", "zw_n", "X_c", "eps_B_c", "eps_q_c", "nu_prior")]
    a, b = jax.jit(jax.vmap(one))({k: samples[k] for k in keys})
    return np.asarray(a).sum(0), np.asarray(b).sum(0)


def level_split(S, z_a, z_s, f, A, B, W, Vf, jnp):
    """The forecast's national level drawn as one sum and split exactly (23.3, item 3; PARAM["level"] = "sum").

    In the forecast's election the polls see alpha, beta and the national walk to the date w0 = sigma_W sqrt(d) zW0
    only through S = alpha + beta + w0; alpha alone also enters the fundamentals' reading f = F - c, with
    c = sum_s v_s (b1 lean1_s + b2 lean2_s), and the conditional means mu_s. Priors: alpha ~ N(0, A), A = 20^2;
    beta ~ N(0, B), B = sigma_beta^2; w0 ~ N(0, W), W = sigma_W^2 d; f | alpha ~ N(alpha, V_F). With R = beta + w0:

      S ~ N(0, A + B + W)
      f | S ~ N(A S / (A + B + W),  A + V_F - A^2 / (A + B + W))
      alpha | S, f ~ N(m, 1 / P),  P = 1/A + 1/(B + W) + 1/V_F,  m = (S / (B + W) + f / V_F) / P
      beta | R ~ N(R B / (B + W),  B W / (B + W)),  w0 = R - beta,  R = S - alpha

    The sampler draws S (centred: the polls fix it), z_a and z_s ~ N(0, 1), and alpha = m + z_a / sqrt(P),
    beta = R B / (B + W) + z_s sqrt(B W / (B + W)). The Jacobians of the two conditional draws cancel their
    densities, so the posterior of every quantity is unchanged. At d = 0, W = 0: beta = R and w0 = 0.

    JF (the revision round) changes only V_F: at d >= 1 it is V_F(d) 150 / min(d, 150) and the lines above hold as
    written with that V_F. At d = 0 there is no reading (Vf is None, f is None): the model has no F site, and

      S ~ N(0, A + B + W)
      alpha | S ~ N(m, 1 / P),  P = 1/A + 1/(B + W),  m = (S / (B + W)) / P = A S / (A + B + W),
                                1 / P = A (B + W) / (A + B + W)
      beta, w0 as above (at d = 0, W = 0: alpha | S ~ N(A S / (A + B), A B / (A + B)), beta = S - alpha, w0 = 0)

    This is the limit V_F -> infinity of the form with a reading, taken in the algebra and not by a large number:
    1/V_F -> 0 and f/V_F -> 0 in P and m, and the reading's log density, -1/2 log 2 pi (A + V_F - A^2/(A + B + W))
    - (f - A S/(A + B + W))^2 / (2 (A + V_F - A^2/(A + B + W))), tends to -1/2 log 2 pi V_F, a constant: its
    dependence on S, sigma_beta and sigma_W vanishes, so dropping the site leaves the limiting posterior. The same
    holds in the split form, whose F site is simply left out. At 2016's day 0 (sigma_beta = 3.35, so B = 11.2;
    A = 400): with no reading m = 0.973 S; with J's V_F = 62, alpha's weight on the reading was 0.016 / 0.108 = 0.15."""
    if Vf is None:                      # JF at d = 0: no reading (see above); J never takes this branch
        P = 1.0 / A + 1.0 / (B + W)
        alpha = (S / (B + W)) / P + z_a / jnp.sqrt(P)
    else:
        P = 1.0 / A + 1.0 / (B + W) + 1.0 / Vf
        alpha = (S / (B + W) + f / Vf) / P + z_a / jnp.sqrt(P)
    R = S - alpha
    if z_s is None:                     # d = 0: no walk to the date, so beta = R (and no sqrt(0), whose gradient is NaN)
        return alpha, R, 0.0 * R
    beta = R * B / (B + W) + z_s * jnp.sqrt(B * W / (B + W))
    return alpha, beta, R - beta


def make_model(I, cfg=None):
    jax, jnp, numpyro, dist, constraints = _jax()
    cfg = dict(PARAM, **(cfg or {}))
    st = _static(I, cfg)
    E, Ktot, nfirm = st["E"], int(st["off"][-1]), st["nfirm"]
    hn = dist.HalfNormal

    def std(name, shape):
        return numpyro.sample(name, dist.Normal(0.0, 1.0).expand(list(shape)).to_event(len(shape)))

    def model(data):
        p = {}
        p["b1"] = numpyro.sample("b1", dist.Normal(*PRIOR_B1))
        p["b2"] = numpyro.sample("b2", dist.Normal(*PRIOR_B2))
        for k_, sc in SCALE_PRIORS.items():
            p[k_] = numpyro.sample(k_, hn(sc))
        p["rho_T"] = numpyro.sample("rho_T", hn(PRIOR_RHO).expand([3]).to_event(1))
        p["rho_B"] = numpyro.sample("rho_B", hn(PRIOR_RHO).expand([3]).to_event(1))
        p["pi"] = numpyro.sample("pi", dist.Normal(0.0, PRIOR_PI).expand([3]).to_event(1))
        p["gamma"] = numpyro.sample("gamma", dist.Normal(0.0, PRIOR_GAMMA))
        p["nu_ex"] = numpyro.sample("nu_ex", dist.ImproperUniform(constraints.positive, (), ()))
        numpyro.factor("nu_prior", dist.Gamma(*PRIOR_NU).log_prob(NU_FLOOR + p["nu_ex"]))
        nu = NU_FLOOR + p["nu_ex"]
        if cfg["level"] == "split":
            p["alpha"] = numpyro.sample("alpha", dist.Normal(0.0, PRIOR_ALPHA).expand([E]).to_event(1))
            p["z_beta"] = std("z_beta", (E,))
            p["zW0"] = numpyro.sample("zW0", dist.Normal(0.0, 1.0))
        else:
            # the forecast's national level drawn as the sum the polls see, S = alpha + beta + w0, and split exactly
            # (see level_split); the earlier elections keep alpha and beta as they are
            alpha_e = numpyro.sample("alpha_early", dist.Normal(0.0, PRIOR_ALPHA).expand([E - 1]).to_event(1))
            zb_e = std("z_beta_early", (E - 1,))
            A_, B_, W_ = PRIOR_ALPHA ** 2, p["sigma_beta"] ** 2, p["sigma_W"] ** 2 * st["d"]
            c_ = jnp.sum(st["v"][-1] * (p["b1"] * st["lean1"][-1] + p["b2"] * st["lean2"][-1]))
            b0_ = cfg.get("beta_mean")          # the scenario tool's refit only: the forecast's beta ~ N(b0, B)
            if cfg.get("beta_mean_sd") is not None:      # ... or N(m sigma_beta, B): scenario 1 as amended (option d)
                b0_ = cfg["beta_mean_sd"] * p["sigma_beta"]
            if b0_ is None:
                S_ = numpyro.sample("S_level", dist.Normal(0.0, jnp.sqrt(A_ + B_ + W_)))
                if st["Vf"] is not None:    # JF at d = 0 has no reading (fund_variance, level_split)
                    numpyro.sample("F", dist.Normal(c_ + A_ / (A_ + B_ + W_) * S_, jnp.sqrt(A_ + st["Vf"] - A_ ** 2 / (A_ + B_ + W_))),
                                   obs=data["F"])
                z_a = numpyro.sample("z_alpha_f", dist.Normal(0.0, 1.0))
                z_s = numpyro.sample("z_split_f", dist.Normal(0.0, 1.0)) if st["d"] > 0 else None
                a_f, b_f, w_f = level_split(S_, z_a, z_s, data["F"] - c_ if st["Vf"] is not None else None, A_, B_, W_,
                                            st["Vf"], jnp)
            else:
                # beta's prior mean b0: S ~ N(b0, A + B + W), and the split of S - b0 is level_split's, with b0 added
                # back to beta (a shift, so the Jacobian is unchanged)
                S_ = numpyro.sample("S_level", dist.Normal(b0_, jnp.sqrt(A_ + B_ + W_)))
                if st["Vf"] is not None:
                    numpyro.sample("F", dist.Normal(c_ + A_ / (A_ + B_ + W_) * (S_ - b0_),
                                                    jnp.sqrt(A_ + st["Vf"] - A_ ** 2 / (A_ + B_ + W_))), obs=data["F"])
                z_a = numpyro.sample("z_alpha_f", dist.Normal(0.0, 1.0))
                z_s = numpyro.sample("z_split_f", dist.Normal(0.0, 1.0)) if st["d"] > 0 else None
                a_f, b_f, w_f = level_split(S_ - b0_, z_a, z_s, data["F"] - c_ if st["Vf"] is not None else None, A_, B_,
                                            W_, st["Vf"], jnp)
                b_f = b_f + b0_
            p["alpha"] = numpyro.deterministic("alpha", jnp.concatenate([alpha_e, a_f[None]]))
            p["z_beta"] = numpyro.deterministic("z_beta", jnp.concatenate([zb_e, (b_f / p["sigma_beta"])[None]]))
            p["zW0"] = numpyro.deterministic(
                "zW0", w_f / (p["sigma_W"] * np.sqrt(st["d"])) if st["d"] > 0 else jnp.zeros(()))
        z_omega = std("z_omega", (E,))
        for c in ("T", "B"):
            p[f"z{c}_k"] = std(f"z{c}_k", (E, 51))
            p[f"z{c}_b"] = std(f"z{c}_b", (E,))
            p[f"z{c}_w"] = std(f"z{c}_w", (E,))
        ig = dist.InverseGamma(nu / 2.0, nu / 2.0)
        if cfg["tails"] == "standardized":
            # the same InvGamma(nu/2, nu/2) draw, written as log lt = m(nu) + s(nu) zeta with m and s the mean and
            # standard deviation of log lt given nu; the density carries the Jacobian lt * s, so the posterior is unchanged
            zeta = numpyro.sample("zeta_lt", dist.ImproperUniform(constraints.real, (), (E, 51)))
            m_ = jnp.log(nu / 2.0) - jax.scipy.special.digamma(nu / 2.0)
            s_ = jnp.sqrt(jax.scipy.special.polygamma(1, nu / 2.0))
            log_lt = m_ + s_ * zeta
            lt = jnp.exp(log_lt)
            numpyro.factor("lt_prior", jnp.sum(ig.log_prob(lt) + log_lt + jnp.log(s_)))
            p["lt"] = numpyro.deterministic("lt", lt)
        else:
            p["lt"] = numpyro.sample("lt", ig.expand([E, 51]).to_event(2))
        p["zW"] = std("zW", (Ktot,))
        eps_D = std("eps_D", (5,))
        if cfg["house"] == "noncentred":
            h = p["sigma_h"] * std("z_h", (nfirm,))
        else:
            h = numpyro.sample("h", dist.Normal(0.0, p["sigma_h"]).expand([nfirm]).to_event(1))
        H = core_head(p, st, data, jnp)
        n01 = dist.Normal(0.0, 1.0)
        if not st["centred"]:
            p["eps_B"] = std("eps_B", (E - 1, 51))
            p["eps_q"] = std("eps_q", (51,))
            path0 = first_knot(p, H, st, data, jnp)
            p["zw"] = std("zw", (51, Ktot))
        else:
            # heavily polled states (CENTRE_MIN): the own miss, the own sum q and the walk's knots are drawn as
            # values, centred; the standardized draws are implied and the density carries the Jacobian, so the
            # posterior is unchanged (23.3, item 3). The rest stay non-centred.
            def split(name, n_total, idx_n, idx_c, sd_flat):
                zn = std(f"{name}_n", (len(idx_n),))
                full = jnp.zeros(n_total).at[idx_n].set(zn)
                if len(idx_c):
                    val = numpyro.sample(f"{name}_c", dist.ImproperUniform(constraints.real, (), (len(idx_c),)))
                    zc = val / sd_flat[idx_c]
                    numpyro.factor(f"{name}_c_prior", jnp.sum(n01.log_prob(zc) - jnp.log(sd_flat[idx_c])))
                    full = full.at[idx_c].set(zc)
                return full
            p["eps_B"] = numpyro.deterministic("eps_B", split("eps_B", (E - 1) * 51, st["Bn"], st["Bc"],
                                                              H["sd_B"].ravel()).reshape(E - 1, 51))
            p["eps_q"] = numpyro.deterministic("eps_q", split("eps_q", 51, st["Qn"], st["Qc"], H["sd_q"]))
            path0 = first_knot(p, H, st, data, jnp)
            zw = jnp.zeros(51 * Ktot).at[st["Wn"]].set(std("zw_n", (len(st["Wn"]),)))
            X = numpyro.sample("X_c", dist.ImproperUniform(constraints.real, (), (st["nX"],)))
            logp = 0.0
            for e in range(E):
                rows, seg = st["Wc_rows"][e], st["Wc_seg"][e]
                if not len(rows):
                    continue
                a, b = int(st["off"][e]), int(st["off"][e + 1])
                Xe = X[seg[0]:seg[1]].reshape(len(rows), b - a)
                prev = jnp.concatenate([path0[e][rows][:, None], Xe[:, :-1]], axis=1)
                sd = p["sigma_w"] * jnp.sqrt(H["lam"][e][rows][:, None] * st["sqrtgap"][None, a:b] ** 2)
                z = (Xe - prev - H["inc_nat"][None, a:b]) / sd
                logp = logp + jnp.sum(n01.log_prob(z) - jnp.log(sd))
                zw = zw.at[(rows[:, None] * Ktot + np.arange(a, b)[None, :]).ravel()].set(z.ravel())
            numpyro.factor("X_c_prior", logp)
            p["zw"] = numpyro.deterministic("zw", zw.reshape(51, Ktot))
        C = core_tail(p, H, path0, st, jnp)
        # earlier elections: results and district results are data
        numpyro.sample("r", dist.Normal(C["level"][:-1], p["sigma_T"] * C["aT"][:-1] * jnp.sqrt(C["lam"][:-1])).to_event(2),
                       obs=data["r"])
        numpyro.sample("rD", dist.Normal(data["r"][:, st["Dstate"]] + st["leanD"][:-1], p["sigma_D"]).to_event(2),
                       obs=data["rD"])
        mu_s, sd_s, mu_n, sd_n = poll_moments(dict(p, eps_D=eps_D, z_omega=z_omega, h=h), C, st, data, jnp)
        numpyro.sample("ys", dist.Normal(mu_s, sd_s).to_event(1), obs=data["ys"])
        numpyro.sample("yn", dist.Normal(mu_n, sd_n).to_event(1), obs=data["yn"])
        # fundamentals: a reading of the forecast's shared level
        if cfg["level"] == "split" and st["Vf"] is not None:     # (with level=sum the reading entered above, through S)
            numpyro.sample("F", dist.Normal(jnp.sum(st["v"][-1] * C["level"][-1]), np.sqrt(st["Vf"])), obs=data["F"])
        if NAT_HISTORY:
            sdM = jnp.sqrt(p["sigma_beta"] ** 2 + p["sigma_omega"] ** 2 + NAT_HISTORY_ALLOWANCE)
            numpyro.sample("M", dist.Normal(0.0, sdM).expand([len(NAT_HISTORY_YEARS)]).to_event(1), obs=data["M"])

    return model, st


def forecast_draws(samples, st, data):
    """mu_s, psi_s^2 for the 51 states and mu_j for the five districts, per posterior draw (flat over chains)."""
    jax, jnp, *_ = _jax()

    def one(p):
        C = core(p, st, data, jnp)
        dev = st["leanD"][-1] + p["sigma_D"] * p["eps_D"]
        return C["mu"], C["psi2"], C["mu"][st["Dstate"]] + dev

    keys = ["b1", "b2", "rho_T", "rho_B", "nu_ex", "alpha", "z_beta", "zT_k", "zT_b", "zT_w", "zB_k", "zB_b", "zB_w",
            "lt", "eps_B", "eps_q", "zW0", "zW", "zw", "eps_D"] + list(SCALE_PRIORS)
    sub = {k: samples[k] for k in keys}
    mu, psi2, muD = jax.jit(jax.vmap(one))(sub)
    return np.asarray(mu), np.asarray(psi2), np.asarray(muD)


# ------------------------------------------------------------------------------------------------ made-up data (independent of core)
def prior_draw(rng, E):
    """Planted parameters drawn from the priors of 23.1 (nu by rejection above the floor)."""
    g = {"b1": rng.normal(*PRIOR_B1), "b2": rng.normal(*PRIOR_B2)}
    for k_, sc in SCALE_PRIORS.items():
        g[k_] = abs(rng.normal(0.0, sc))
    g["rho_T"] = np.abs(rng.normal(0.0, PRIOR_RHO, 3)); g["rho_B"] = np.abs(rng.normal(0.0, PRIOR_RHO, 3))
    g["pi"] = rng.normal(0.0, PRIOR_PI, 3); g["gamma"] = rng.normal(0.0, PRIOR_GAMMA)
    while True:
        nu = rng.gamma(PRIOR_NU[0], 1.0 / PRIOR_NU[1])
        if nu > NU_FLOOR:
            break
    g["nu"] = nu
    g["alpha"] = rng.normal(0.0, PRIOR_ALPHA, E)
    g["beta"] = rng.normal(0.0, 1.0, E) * g["sigma_beta"]
    g["omega"] = rng.normal(0.0, 1.0, E) * g["sigma_omega"]
    return g


def simulate(I, rng, g=None):
    """One made-up history drawn from J's four layers as 23.1 writes them, in plain NumPy and without the collapsed
    form: each state's three own parts are drawn apart; walks are Brownian at the knots. Returns the observed arrays
    (in I["obs"]'s form), the planted parameters and the forecast's planted results. The sampling error of each poll
    is computed from its planted mean (clipped at 99 points) and passed to the model as given."""
    E, d = I["E"], I["d"]
    g = prior_draw(rng, E) if g is None else g
    nu = g["nu"]
    lam = (nu - 2.0) / nu / rng.gamma(nu / 2.0, 2.0 / nu, (E, 51))                     # InvGamma(nu/2, nu/2)
    r_all, path = [], []
    for e in range(E):
        U = {}
        for c in ("T", "B"):
            rho = g[f"rho_{c}"]
            G = (np.sqrt(rho[0]) * I["Ksqrt"][e] @ rng.normal(size=51) + np.sqrt(rho[1]) * I["ltil"][e] * rng.normal()
                 + np.sqrt(rho[2]) * I["w"][e] * rng.normal())
            a = 1.0 / np.sqrt(1.0 + rho[0] + rho[1] * I["ltil"][e] ** 2 + rho[2] * I["w"][e] ** 2)
            x = a * G
            U[c] = (x - I["v"][e] @ x) + a * np.sqrt(lam[e]) * rng.normal(size=51)
        r = g["alpha"][e] + g["b1"] * I["lean1"][e] + g["b2"] * I["lean2"][e] + g["sigma_T"] * U["T"]
        m = g["beta"][e] + g["sigma_B"] * U["B"]
        tk = I["tk"][e]
        # Brownian walks at the knots, zero on election day
        dt = np.diff(np.concatenate([[0.0], tk]))
        BW = np.cumsum(np.sqrt(dt) * rng.normal(size=len(tk)))
        Bs = np.cumsum(np.sqrt(dt)[None, :] * rng.normal(size=(51, len(tk))), axis=1)
        path.append(r[:, None] + m[:, None] + g["sigma_W"] * BW[None, :] + g["sigma_w"] * np.sqrt(lam[e])[:, None] * Bs)
        r_all.append(r)
    r_all = np.array(r_all)
    rD = r_all[:, I["Dstate"]] + I["leanD"] + g["sigma_D"] * rng.normal(size=(E, 5))
    h = g["sigma_h"] * rng.normal(size=I["nfirm"])
    P = I["polls"]
    pi0 = np.concatenate([[0.0], g["pi"]])
    mean = np.empty(len(P))
    for idx, row in enumerate(P.itertuples(index=False)):
        e, j0, f = row.e, row.j0, row.f
        if row.kind == 1:
            nat = I["v"][e] @ path[e]
            base_ = (1 - f) * nat[j0] + f * nat[j0 + 1] + g["omega"][e]
        else:
            base_ = (1 - f) * path[e][row.s, j0] + f * path[e][row.s, j0 + 1]
            if row.kind == 2:
                base_ += rD[e, row.j] - r_all[e, I["Dstate"][row.j]]
        mean[idx] = base_ + h[row.firm] + pi0[row.pop] + g["gamma"] * row.sg
    se = 100.0 * np.sqrt((1.0 - np.minimum((mean / 100.0) ** 2, 0.99 ** 2)) / P.n.values)
    extra = np.where(P.kind.values == 1, g["sigma_xN"], g["sigma_x"])
    y = mean + np.sqrt(se ** 2 + extra ** 2) * rng.normal(size=len(P))
    Fbar = g["alpha"][-1] + I["v"][-1] @ (g["b1"] * I["lean1"][-1] + g["b2"] * I["lean2"][-1])
    Vf_m = fund_variance(I)             # J: I["Vf"]; JF: widened; JF at d = 0: no reading, F drawn as J's and unused
    F = Fbar + np.sqrt(I["Vf"] if Vf_m is None else Vf_m) * rng.normal()
    M = np.sqrt(g["sigma_beta"] ** 2 + g["sigma_omega"] ** 2 + NAT_HISTORY_ALLOWANCE) * rng.normal(size=len(NAT_HISTORY_YEARS))
    obs = {"y": y, "se": se, "r": r_all[:-1], "rD": rD[:-1], "F": float(F), "M": M}
    truth = {"r": r_all[-1], "rD": rD[-1], "params": g}
    return obs, truth


# ------------------------------------------------------------------------------------------------ fitting
def _ess_rhat(x):
    """Split R-hat, bulk and tail effective sample size of draws shaped (chains, draws)."""
    import arviz as az
    x = np.asarray(x, float)
    return (float(az.rhat(x)), float(az.ess(x, method="bulk")), float(az.ess(x, method="tail", prob=(0.05, 0.95))))


def fit(I, obs=None, seed=0, warmup=WARMUP, samples=SAMPLES, chains=CHAINS, chunk=250, log=None, cfg=None,
        target_accept=TARGET_ACCEPT, keep_full=False, pit=False, on_chunk=None):
    """One fit. Returns the monitored draws (scales, slopes, rho, nu, pi, gamma), the forecast's mu, psi^2 and
    districts' mu, and the diagnostics. Prints timings and diagnostics only."""
    jax, jnp, numpyro, dist, constraints = _jax()
    from numpyro.infer import MCMC, NUTS
    model, st = make_model(I, cfg)
    data = {k: jnp.asarray(v) for k, v in data_arrays(I, obs).items()}

    def say(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        if log:
            with open(log, "a") as fh:
                fh.write(line + "\n")

    from numpyro.infer import init_to_value
    init = {}
    if st["centred"]:                    # centred knot values start at the state's mean poll; centred own parts at 0
        init = {"X_c": jnp.asarray(st["X_init"])}
        if len(st["Bc"]):
            init["eps_B_c"] = jnp.zeros(len(st["Bc"]))
        if len(st["Qc"]):
            init["eps_q_c"] = jnp.zeros(len(st["Qc"]))
    kernel = NUTS(model, target_accept_prob=target_accept, max_tree_depth=MAX_TREE_DEPTH, dense_mass=False,
                  init_strategy=init_to_value(values=init))
    mcmc = MCMC(kernel, num_warmup=warmup, num_samples=chunk, num_chains=chains, chain_method="parallel",
                progress_bar=False)
    fields = ("diverging", "num_steps", "energy", "accept_prob")
    t0 = time.time()
    mcmc.warmup(jax.random.PRNGKey(seed), data, extra_fields=fields, collect_warmup=False)
    ws = jax.block_until_ready(mcmc.last_state)          # JAX dispatches asynchronously: wait for the warm-up itself
    t_warm = time.time() - t0
    say(f"warm-up done: {t_warm / 60:.1f} min (compilation included); step size per chain "
        f"{np.round(np.asarray(ws.adapt_state.step_size), 4).tolist()}")
    mon = {k: [] for k in MONITOR_SCALARS + list(MONITOR_VECTORS)}
    mu_l, psi_l, muD_l, ex = [], [], [], {f: [] for f in fields}
    pit_sum = [0.0, 0.0]
    full = []
    done = 0
    while done < samples:
        mcmc.post_warmup_state = mcmc.last_state
        mcmc.run(mcmc.post_warmup_state.rng_key, data, extra_fields=fields)
        sm = mcmc.get_samples(group_by_chain=True)
        flat = {k: np.asarray(v).reshape((-1,) + v.shape[2:]) for k, v in sm.items()}
        mu, psi2, muD = forecast_draws(flat, st, data)
        if on_chunk is not None:          # EC-10's diagnostic: a caller reads each chunk's samples; the fit is unchanged
            on_chunk(flat, st, data)
        if pit:
            a_, b_ = poll_pit(flat, st, data)
            pit_sum[0] += a_; pit_sum[1] += b_
        nch = chains
        mu_l.append(mu.reshape(nch, -1, 51)); psi_l.append(psi2.reshape(nch, -1, 51)); muD_l.append(muD.reshape(nch, -1, 5))
        for k in MONITOR_SCALARS:
            src = "nu_ex" if k == "nu" else k
            val = np.asarray(sm[src]) + (NU_FLOOR if k == "nu" else 0.0)
            mon[k].append(val)
        for k in MONITOR_VECTORS:
            mon[k].append(np.asarray(sm[k]))
        e_ = mcmc.get_extra_fields(group_by_chain=True)
        for f_ in fields:
            ex[f_].append(np.asarray(e_[f_]))
        if keep_full:
            full.append({k: np.asarray(v) for k, v in sm.items()})
        done += chunk
        el = time.time() - t0
        ns = np.concatenate(ex["num_steps"], axis=1)
        say(f"draws {done}/{samples} per chain: {el / 60:.1f} min elapsed; divergences "
            f"{int(np.concatenate(ex['diverging'], axis=1).sum())}; median leapfrog steps {int(np.median(ns))}; "
            f"at the depth limit {float((ns >= 2 ** MAX_TREE_DEPTH - 1).mean()):.3f}")
        del sm, flat
    wall = time.time() - t0
    draws = {k: np.concatenate(v, axis=1) for k, v in mon.items()}
    out = {"mu": np.concatenate(mu_l, axis=1), "psi2": np.concatenate(psi_l, axis=1), "muD": np.concatenate(muD_l, axis=1),
           "draws": draws, "extra": {f_: np.concatenate(v, axis=1) for f_, v in ex.items()},
           "wall_min": wall / 60, "warmup_min": t_warm / 60, "full": full,
           "step_size": np.asarray(ws.adapt_state.step_size).tolist()}
    # each chain's adapted diagonal inverse mass matrix, keyed by its block of sites (the scenario tool reuses it)
    imm = ws.adapt_state.inverse_mass_matrix
    out["inverse_mass_matrix"] = ({",".join(k): np.asarray(v) for k, v in imm.items()} if isinstance(imm, dict)
                                  else {"": np.asarray(imm)})
    if pit:
        nd = out["mu"].shape[0] * out["mu"].shape[1]
        out["pit"] = (np.asarray(pit_sum[0]) / nd, np.asarray(pit_sum[1]) / nd)
    out["sampler"] = {"chains": chains, "warmup": warmup, "samples": samples, "target_accept": target_accept,
                      "max_tree_depth": MAX_TREE_DEPTH, "dense_mass": False}
    out["diag"] = diagnostics(out, I)
    return out


def diagnostics(out, I):
    """23.3's diagnostics: R-hat and bulk and tail ESS for every scale, slope, rho, nu and the 56 contests'
    conditional means; divergences; E-BFMI per chain; the tree-depth limit; the share of nu within 1 of the floor."""
    rows = {}
    for k, v in out["draws"].items():
        if v.ndim == 2:
            rows[k] = _ess_rhat(v)
        else:
            for i in range(v.shape[2]):
                rows[f"{k}[{i}]"] = _ess_rhat(v[:, :, i])
    for i in range(51):
        rows[f"mu[{I['states'][i]}]"] = _ess_rhat(out["mu"][:, :, i])
    for i in range(5):
        rows[f"mu[{DISTRICTS[i]}]"] = _ess_rhat(out["muD"][:, :, i])
    E_ = out["extra"]["energy"]
    bfmi = (np.sum(np.diff(E_, axis=1) ** 2, axis=1) / np.sum((E_ - E_.mean(1, keepdims=True)) ** 2, axis=1)).tolist()
    ns = out["extra"]["num_steps"]
    n_draws = int(ns.size)
    worst_ess = min(rows, key=lambda k: min(rows[k][1], rows[k][2]))
    worst_rhat = max(rows, key=lambda k: rows[k][0])
    state_ess = min(min(rows[f"mu[{s}]"][1], rows[f"mu[{s}]"][2]) for s in I["states"])
    nu = out["draws"]["nu"]
    d = {
        "wall_min": out["wall_min"], "warmup_min": out["warmup_min"], "draws": n_draws,
        "divergences": int(out["extra"]["diverging"].sum()),
        "bfmi": bfmi, "tree_depth_limit_share": float((ns >= 2 ** MAX_TREE_DEPTH - 1).mean()),
        "median_leapfrog": float(np.median(ns)), "max_tree_depth_seen": int(np.ceil(np.log2(ns.max() + 1))),
        "chains": {"step_size": out.get("step_size"), "median_leapfrog": np.median(ns, axis=1).tolist(),
                   "depth_limit_share": (ns >= 2 ** MAX_TREE_DEPTH - 1).mean(1).tolist(),
                   "leapfrog_total": ns.sum(1).tolist(), "divergences": out["extra"]["diverging"].sum(1).tolist()},
        "max_rhat": rows[worst_rhat][0], "max_rhat_at": worst_rhat,
        "min_ess": min(rows[worst_ess][1], rows[worst_ess][2]), "min_ess_at": worst_ess,
        "min_state_ess": state_ess,
        "ess_per_min": min(rows[worst_ess][1], rows[worst_ess][2]) / out["wall_min"],
        "nu_near_floor": float((nu < NU_FLOOR + 1.0).mean()),
        "rows": rows,
    }
    d7 = I["d"] == 7
    d["passes"] = bool(d["max_rhat"] <= 1.01 and d["min_ess"] >= 1000 and (not d7 or state_ess >= 4000)
                       and d["divergences"] <= 0.001 * n_draws and min(bfmi) >= 0.3 and d["tree_depth_limit_share"] < 0.01)
    return d


def print_diag(dg, label, show_nu=True):
    """show_nu=False for 2004: the share of nu near its floor is a posterior summary, which 23.7 forbids there."""
    nu = f"nu within 1 of the floor {dg['nu_near_floor']:.3f}; " if show_nu else ""
    print(f"{label}: wall {dg['wall_min']:.1f} min (warm-up {dg['warmup_min']:.1f}); draws {dg['draws']}; "
          f"divergences {dg['divergences']}; E-BFMI min {min(dg['bfmi']):.2f}; at the depth limit "
          f"{dg['tree_depth_limit_share']:.3f}; median leapfrog {dg['median_leapfrog']:.0f}; largest R-hat "
          f"{dg['max_rhat']:.3f} ({dg['max_rhat_at']}); smallest ESS {dg['min_ess']:.0f} ({dg['min_ess_at']}); "
          f"ESS per minute {dg['ess_per_min']:.1f}; {nu}diagnostics {'pass' if dg['passes'] else 'FAIL'}", flush=True)


PIT_LO, PIT_HI = 0.70, 0.95             # 23.7: polls inside their 80% predictive range, in each fitted election; the
                                        # ceiling was 0.90 before the user amended it on 2026-11-29 (section 23)
FITS = CI / "fits"


def fit_cell():
    """`fit_cell <y> <d> [target=0.95] [warmup=2000] [samples=N]`: one fit on the project's data, with 23.3's items 1
    and 2 as options (recorded in the diagnostics file). Only 2004's two cells are open before S3; a scored cell
    also needs EC10_RUN=1, set when the user opens the run. Prints diagnostics, timings and pass or fail lines only;
    for 2004 nothing about the posterior is printed or stored, only diagnostics. Resumable: a finished cell is
    skipped."""
    y, d = int(sys.argv[2]), int(sys.argv[3])
    opts = dict(a.split("=", 1) for a in sys.argv[4:])          # 23.3's items 1 and 2: target=0.95, warmup=2000, samples=N
    kw = {"warmup": int(opts.get("warmup", WARMUP)), "samples": int(opts.get("samples", SAMPLES)),
          "target_accept": float(opts.get("target", TARGET_ACCEPT))}
    build = (y, d) in BUILD_CELLS
    assert build or ((y, d) in CELLS and os.environ.get("EC10_RUN") == "1"), \
        f"{y}/{d}: not open (2004 at 30 and 7 days only, before the run)"
    fit_and_store(y, d, FITS, build, kw)


def fit_and_store(y, d, fits, build, kw, fade=False, after_fit=None):
    """One cell fitted on the project's data and stored under `fits` (fit_cell's body; the revision round calls it
    with its own directory and `fade`). `after_fit(out)` may check the fit before anything is written (the revision
    round's long fits of J check their first draws against the run's) and raise to stop."""
    fits.mkdir(parents=True, exist_ok=True)
    tag = f"{y}_{d}"
    if (fits / f"{tag}_diag.json").exists():
        print(f"{tag}: already fitted"); return
    I = inputs(y, d, fade=fade)
    t0 = time.time()
    out = fit(I, seed=y * 1000 + d, log=fits / f"{tag}.log", pit=True, **kw)
    if after_fit is not None:
        after_fit(out)
    dg = dict(out["diag"])
    dg["sampler"] = out["sampler"]                              # the fit's actual settings, for the outputs' meta
    P = I["polls"]
    sm = I["S_mask"]
    pit = np.empty(len(P))
    pit[sm], pit[~sm] = out["pit"]
    inside = (pit >= 0.1) & (pit <= 0.9)
    checks_ = []
    for i, e in enumerate(I["years"]):
        share = float(inside[P.e.values == i].mean())
        checks_.append((e, share, PIT_LO <= share <= PIT_HI))
    # on a failure only the side of the band is recorded and printed, never the share (23.7, as amended)
    side = lambda s: None if PIT_LO <= s <= PIT_HI else ("above" if s > PIT_HI else "below")
    dg["poll_check"] = {str(e): {"passes": bool(p), "side": side(s)} for e, s, p in checks_}
    dg["poll_check_band"] = [PIT_LO, PIT_HI]
    if build:
        dg.pop("nu_near_floor", None)
    else:
        for e, s, p in checks_:
            dg["poll_check"][str(e)]["share"] = s
        np.savez_compressed(fits / f"{tag}_draws.npz", mu=out["mu"], psi2=out["psi2"], muD=out["muD"],
                            **{f"draw_{k}": v for k, v in out["draws"].items()})
    dg["seconds_total"] = time.time() - t0
    dg["parameterization"] = dict(PARAM)
    dg["fade"] = bool(I["fade"])                                # J: False; JF: True
    (fits / f"{tag}_diag.json").write_text(json.dumps(dg, indent=1, default=float))
    print_diag(dg | {"nu_near_floor": out["diag"]["nu_near_floor"]}, tag, show_nu=not build)
    print(f"per chain: step size {np.round(dg['chains']['step_size'], 4).tolist()}; median leapfrog "
          f"{dg['chains']['median_leapfrog']}; at the depth limit {np.round(dg['chains']['depth_limit_share'], 3).tolist()}")
    for e, s, p in checks_:
        where = "" if p else f" ({side(s)} {100 * (PIT_HI if s > PIT_HI else PIT_LO):.0f}%)"
        print(f"  {'pass' if p else 'FAIL'}  poll predictive check, {e}: the share of polls inside their 80% range is "
              f"between {100 * PIT_LO:.0f}% and {100 * PIT_HI:.0f}%{where}")
    print(f"written: {fits.relative_to(ROOT).as_posix()}/{tag}_diag.json" + ("" if build else f", {tag}_draws.npz"))




# ------------------------------------------------------------------------------------------------ checks (23.8)
COUNTS_23_2 = {(2008, 100): (623, 268, 0), (2008, 7): (1414, 495, 0), (2008, 0): (1609, 523, 0),
               (2012, 100): (484, 68, 0), (2012, 7): (1095, 167, 0), (2012, 0): (1254, 183, 0),
               (2016, 100): (295, 457, 2), (2016, 7): (920, 1044, 29), (2016, 0): (1129, 1106, 29),
               (2020, 100): (685, 518, 7), (2020, 7): (2416, 1055, 31), (2020, 0): (3010, 1119, 40)}


def _same_inputs(A, B):
    """Every array the model is given, compared exactly."""
    if A["years"] != B["years"] or A["K"] != B["K"] or A["nfirm"] != B["nfirm"]:
        return False
    if not A["polls"].drop(columns=["poll_id"]).equals(B["polls"].drop(columns=["poll_id"])):
        return False
    keys = ["lean1", "lean2", "v", "ltil", "w", "Ksqrt", "leanD", "gaps", "i0", "f", "dk"]
    if not all(np.array_equal(A[k], B[k]) for k in keys):
        return False
    if not all(np.array_equal(a, b) for a, b in zip(A["tk"], B["tk"])):
        return False
    oa, ob = A["obs"], B["obs"]
    return (all(np.array_equal(np.asarray(oa[k]), np.asarray(ob[k])) for k in oa) and A["Vf"] == B["Vf"]
            and A.get("fade", False) == B.get("fade", False))


def _planted_poll(q, y, d, geo, end_shift):
    """A poll of election y in `geo` by the firm of the latest admitted poll there, starting the day before that
    poll ended (so thinning would drop the admitted poll if the planted one were admitted), ending `end_shift` days
    after the date."""
    x = q[q.cycle == y]
    el = x.election.iloc[0]
    t = el - pd.Timedelta(days=d)
    adm = x[(x.geo == geo) & (x.end < t)].sort_values("end")
    src = adm.iloc[-1]
    row = src.copy()
    row["poll_id"] = f"planted-{geo}-{end_shift}"
    row["start"] = src.end - pd.Timedelta(days=1)
    row["end"] = t + pd.Timedelta(days=end_shift)
    row["mid"] = (row["start"] + (row["end"] - row["start"]) / 2).strftime("%Y-%m-%d")
    row["m"] = 30.0
    row["dte"] = int((el - row["end"]).days)
    return pd.concat([q, row.to_frame().T.astype(q.dtypes.to_dict())], ignore_index=True)


def gradient_check(I, obs, step=1e-4, tol=1e-3, cfg=None):
    """The log density's gradient against a central finite difference at NumPyro's starting point: the first,
    middle and last entry of every sampled site."""
    jax, jnp, *_ = _jax()
    from numpyro.infer.util import initialize_model
    model, _ = make_model(I, cfg)
    data = {k: jnp.asarray(v) for k, v in data_arrays(I, obs).items()}
    info = initialize_model(jax.random.PRNGKey(0), model, model_args=(data,))
    pe = jax.jit(info.potential_fn)
    p0 = info.param_info.z
    _, g = jax.jit(jax.value_and_grad(info.potential_fn))(p0)
    worst = 0.0
    for k in p0:
        x = np.asarray(p0[k]); flat = x.ravel()
        for idx in sorted({0, flat.size // 2, flat.size - 1}):
            def at(delta):
                z = flat.copy(); z[idx] += delta
                return float(pe({**p0, k: jnp.asarray(z.reshape(x.shape))}))
            num = (at(step) - at(-step)) / (2 * step)
            an = float(np.asarray(g[k]).ravel()[idx])
            worst = max(worst, abs(num - an) / max(1.0, abs(an)))
    return worst <= tol, worst


def centring_check(I, obs, cmin=5):
    """The centred parameterization (23.3, item 3) leaves the posterior unchanged: at one point, its log density
    equals the non-centred one less the log Jacobian of the change, and the standardized draws it implies are the
    non-centred ones."""
    jax, jnp, *_ = _jax()
    from numpyro.infer.util import initialize_model, log_density
    from numpyro.handlers import seed as seed_h, trace, substitute
    data = {k: jnp.asarray(v) for k, v in data_arrays(I, obs).items()}
    mA, sA = make_model(I, {"centre_min": None, "level": "split"})
    mB, sB = make_model(I, {"centre_min": cmin, "level": "split"})
    info = initialize_model(jax.random.PRNGKey(1), mA, model_args=(data,))
    tr = trace(substitute(seed_h(mA, 0), data=info.postprocess_fn(info.param_info.z))).get_trace(data)
    cons = {k: v["value"] for k, v in tr.items() if v["type"] == "sample" and not v["is_observed"]}
    lt = tr["lt"]["value"]
    C = core(dict(cons, lt=lt), sA, data, jnp)
    pB = {k: v for k, v in cons.items() if k not in ("eps_B", "eps_q", "zw")}
    pB["eps_B_n"] = cons["eps_B"].ravel()[sB["Bn"]]
    pB["eps_q_n"] = cons["eps_q"][sB["Qn"]]
    pB["zw_n"] = cons["zw"].ravel()[sB["Wn"]]
    sdB, sdq, lam = np.asarray(C["sd_B"]).ravel(), np.asarray(C["sd_q"]), np.asarray(C["lam"])
    pB["eps_B_c"] = (sdB * np.asarray(cons["eps_B"]).ravel())[sB["Bc"]]
    pB["eps_q_c"] = (sdq * np.asarray(cons["eps_q"]))[sB["Qc"]]
    path = np.asarray(C["path"])
    jac = float(np.sum(np.log(sdB[sB["Bc"]])) + np.sum(np.log(sdq[sB["Qc"]])))
    Xs = []
    for e in range(I["E"]):
        rows, K = sB["Wc_rows"][e], I["K"][e]
        Xs.append(path[I["base"][e]: I["base"][e] + 51 * K].reshape(51, K)[rows, 1:].ravel())
        a, b = int(sA["off"][e]), int(sA["off"][e + 1])
        jac += float(np.sum(np.log(float(cons["sigma_w"]) * np.sqrt(lam[e][rows])[:, None] * sA["sqrtgap"][None, a:b])))
    pB["X_c"] = np.concatenate(Xs)
    lA, _ = log_density(mA, (data,), {}, cons)
    lB, trB = log_density(mB, (data,), {}, pB)
    gap = abs(float(lA) - float(lB) - jac) / max(1.0, abs(float(lA)))
    zgap = float(np.abs(np.asarray(trB["zw"]["value"]) - np.asarray(cons["zw"])).max())
    return gap < 1e-12 and zgap < 1e-10 and sB["centred"], gap, zgap, sB["n_centred"]


def level_density_check(I, obs):
    """PARAM["level"] = "sum" leaves the posterior unchanged: at one point (d > 0), the log density of the sum form
    equals the split form's plus log(sigma_a sigma_b) - log(sigma_beta sigma_W sqrt(d)), the two forms' Jacobians
    to (alpha, beta, w0). At d = 0 there is no walk to the date: the split form's unused zW0 carries its own N(0, 1)
    and the sum form has no z_s, so the expected gap is log(sigma_a) - log(sigma_beta) - log N(zW0)."""
    jax, jnp, *_ = _jax()
    from numpyro.infer.util import initialize_model, log_density
    from numpyro.handlers import seed as seed_h, trace, substitute
    data = {k: jnp.asarray(v) for k, v in data_arrays(I, obs).items()}
    mA, sA = make_model(I, {"level": "split"})
    mB, _ = make_model(I, {"level": "sum"})
    info = initialize_model(jax.random.PRNGKey(2), mA, model_args=(data,))
    tr = trace(substitute(seed_h(mA, 0), data=info.postprocess_fn(info.param_info.z))).get_trace(data)
    c = {k: np.asarray(v["value"]) for k, v in tr.items() if v["type"] == "sample" and not v["is_observed"]}
    d, Vf = I["d"], fund_variance(I)    # JF: the widened variance, or None (no reading) at d = 0
    sb, sW = float(c["sigma_beta"]), float(c["sigma_W"])
    A, B, W = PRIOR_ALPHA ** 2, sb ** 2, sW ** 2 * d
    a_f, b_f, w_f = float(c["alpha"][-1]), sb * float(c["z_beta"][-1]), sW * np.sqrt(d) * float(c["zW0"])
    cc = float(I["v"][-1] @ (c["b1"] * I["lean1"][-1] + c["b2"] * I["lean2"][-1]))
    f = float(obs["F"]) - cc
    if Vf is None:                      # written out apart from level_split: P and the reading's term without 1/V_F
        Vf, f = np.inf, 0.0
    P = 1 / A + 1 / (B + W) + 1 / Vf
    S = a_f + b_f + w_f
    R = b_f + w_f
    sa, sbb = 1 / np.sqrt(P), np.sqrt(B * W / (B + W)) if d > 0 else 0.0
    pB = {k: v for k, v in c.items() if k not in ("alpha", "z_beta", "zW0")}
    pB.update(alpha_early=c["alpha"][:-1], z_beta_early=c["z_beta"][:-1], S_level=np.array(S),
              z_alpha_f=np.array((a_f - (S / (B + W) + f / Vf) / P) / sa))
    if d > 0:
        pB["z_split_f"] = np.array((b_f - R * B / (B + W)) / sbb)
    lA, _ = log_density(mA, (data,), {}, c)
    lB, trB = log_density(mB, (data,), {}, pB)
    expect = (np.log(sa * sbb) - np.log(sb * sW * np.sqrt(d)) if d > 0
              else np.log(sa) - np.log(sb) - float(norm.logpdf(c["zW0"])))
    gap = abs(float(lB) - float(lA) - expect) / max(1.0, abs(float(lA)))
    back = max(abs(float(trB["alpha"]["value"][-1]) - a_f), abs(float(trB["zW0"]["value"]) - (float(c["zW0"]) if d > 0 else 0.0)),
               abs(float(trB["z_beta"]["value"][-1]) - float(c["z_beta"][-1])))
    return gap < 1e-12 and back < 1e-9, gap, back


def conditional_check(I, seed=5):
    """23.7, the conditional form: draw each state's three own parts apart (400,000 times, plain NumPy), and compare
    the share with c_s + u^T_s > 0 against the mean of Phi((c_s + k_s q_s) / psi_s) with k and psi^2 from `core`;
    also the regression of u^T on q against k and psi^2. c_s is a test offset within one own spread of zero."""
    jax, jnp, *_ = _jax()
    rng = np.random.default_rng(seed)
    E = I["E"]
    g = prior_draw(rng, E)
    st = _static(I)
    Ktot = int(st["off"][-1])
    nu = g["nu"]
    lt = 1.0 / rng.gamma(nu / 2.0, 2.0 / nu, (E, 51))
    p = {k: g[k] for k in list(SCALE_PRIORS) + ["b1", "b2", "rho_T", "rho_B"]}
    p.update(nu_ex=nu - NU_FLOOR, alpha=g["alpha"], z_beta=rng.normal(size=E), lt=lt, eps_B=rng.normal(size=(E - 1, 51)),
             eps_q=rng.normal(size=51), zW0=rng.normal(), zW=rng.normal(size=Ktot), zw=rng.normal(size=(51, Ktot)))
    for c in ("T", "B"):
        p[f"z{c}_k"] = rng.normal(size=(E, 51)); p[f"z{c}_b"] = rng.normal(size=E); p[f"z{c}_w"] = rng.normal(size=E)
    data = {k: jnp.asarray(v) for k, v in data_arrays(I).items()}
    C = core({k: jnp.asarray(v) for k, v in p.items()}, st, data, jnp)
    k_, psi2 = np.asarray(C["k"]), np.asarray(C["psi2"])
    # independent: the own shares and spreads from 23.1 directly
    lam = (nu - 2.0) / nu * lt[-1]
    a = {c: 1.0 / np.sqrt(1.0 + g[f"rho_{c}"][0] + g[f"rho_{c}"][1] * I["ltil"][-1] ** 2 + g[f"rho_{c}"][2] * I["w"][-1] ** 2)
         for c in ("T", "B")}
    sdT = g["sigma_T"] * a["T"] * np.sqrt(lam)
    sdB = g["sigma_B"] * a["B"] * np.sqrt(lam)
    sdw = g["sigma_w"] * np.sqrt(lam * I["d"])
    worst_p, worst_k, worst_v = 0.0, 0.0, 0.0
    cs = rng.uniform(-1, 1, 51) * sdT
    for s in range(51):
        uT = rng.normal(0, sdT[s], CONDITIONAL_DRAWS)
        q = uT + rng.normal(0, sdB[s], CONDITIONAL_DRAWS) + rng.normal(0, sdw[s], CONDITIONAL_DRAWS)
        plain = float(np.mean(cs[s] + uT > 0))
        model_p = float(np.mean(norm.cdf((cs[s] + k_[s] * q) / np.sqrt(psi2[s]))))
        worst_p = max(worst_p, abs(plain - model_p))
        slope = float(np.dot(q, uT) / np.dot(q, q))
        resid = float(np.var(uT - slope * q))
        worst_k = max(worst_k, abs(slope - k_[s]))
        worst_v = max(worst_v, abs(resid / psi2[s] - 1.0))
    return worst_p, worst_k, worst_v


def checks():
    ok, reported = [], []

    def report(name, passed):
        if passed == REPORTED:          # a reported-only line: printed as such, never counted as a pass
            reported.append(name)
            print(f"  reported  {name}", flush=True)
            return
        ok.append(bool(passed))
        print(f"  {'pass' if passed else 'FAIL'}  {name}", flush=True)

    print("loading (polls, results, leans, shares, demographics, districts)")
    c = _sources()
    q, R, D = c["q"], c["R"], c["D"]
    # 1. 2024
    try:
        inputs(2024, 7)
        refused = False
    except AssertionError:
        refused = True
    report("2024 is absent from the polls, results, leans, shares and districts, and inputs(2024, d) is refused",
           q.cycle.max() <= LAST and max(y for y, _ in R) <= LAST and max(y for y, _ in c["L"]) <= LAST
           and max(c["sh"].columns) <= LAST and D.year.max() <= LAST and refused)
    # 2. counts against 23.2 (polls that ended before the date, before thinning)
    bad = []
    for (y, d), (ns, nn, nd) in COUNTS_23_2.items():
        I = inputs(y, d)
        cc = I["counts"][y]
        if (cc["state"], cc["national"], cc["district"]) != (ns, nn, nd):
            bad.append((y, d))
    report(f"counts before thinning equal 23.2's table in all 12 cells (mismatches: {bad})", not bad)
    # 3. structure of every registered cell
    probs = []
    for (y, d) in CELLS + BUILD_CELLS:
        I = inputs(y, d)
        P = I["polls"]
        tk0 = np.array([I["tk"][e][j] for e, j in zip(P.e, P.j0)])
        tk1 = np.array([I["tk"][e][j + 1] for e, j in zip(P.e, P.j0)])
        if not ((tk0 <= P.day.values) & (P.day.values <= tk1)).all():
            probs.append((y, d, "knots"))
        if not np.allclose(I["v"].sum(1), 1.0, atol=1e-12):
            probs.append((y, d, "weights"))
        if any(sum(S.electoral_votes(e).values()) != 538 for e in I["years"]):
            probs.append((y, d, "votes"))
        if I["years"][-1] != y or I["years"][0] != FIRST or len(I["obs"]["r"]) != I["E"] - 1:
            probs.append((y, d, "elections"))
        if P.day.max() > MAX_DAYS or (P.day.values <= np.where(P.e.values == I["E"] - 1, I["d"], 0.0)).any():
            probs.append((y, d, "days"))
        if not np.isfinite(I["obs"]["se"]).all():
            probs.append((y, d, "se"))
    report(f"every poll sits between two knots; weights sum to one; 538 votes; the date after every poll's middle; "
           f"in all {len(CELLS) + len(BUILD_CELLS)} cells (problems: {probs})", not probs)
    # 4. kernel inputs equal pres_errors's
    I = inputs(2020, 0)
    worst = 0.0
    for i, e in enumerate(I["years"]):
        feat = c["demo"].features(e, "year_before", c["states"])
        comps = PE.comps_for("c3c2", None, I["lean1"][i], feat)
        worst = max(worst, np.abs(comps["sim"] - I["K_kernel"][i]).max(),
                    np.abs(comps["tilt"] - np.outer(I["ltil"][i], I["ltil"][i])).max(),
                    np.abs(comps["feat"] - np.outer(I["w"][i], I["w"][i])).max())
    sq = max(np.abs(I["Ksqrt"][i] @ I["Ksqrt"][i] - I["K_kernel"][i]).max() for i in range(I["E"]))
    report(f"kernel, tilt and white-without-a-degree inputs equal pres_errors.comps_for('c3c2') (largest gap {worst:.1e}); "
           f"the kernel's root squares back to it (largest gap {sq:.1e})", worst < 1e-12 and sq < 1e-8)
    # 5. leak tests on planted rows (2020 at 7 days: districts are polled that year)
    y, d = 2020, 7
    I0 = inputs(y, d)
    for geo, label in (("PA", "state"), ("US", "national"), ("NE-2", "district")):
        same = all(_same_inputs(I0, inputs(y, d, polls=_planted_poll(q, y, d, geo, sh))) for sh in (0, 3))
        report(f"a {label} poll ending on or after the date (same firm and place, overlapping an admitted poll) "
               f"changes nothing", same)
    R2 = {k: ((v[0] + 10.0,) + v[1:]) if k[0] == y else v for k, v in R.items()}
    D2 = D.copy()
    D2.loc[D2.year == y, "margin_2p"] += 10.0
    shares0 = S.shares

    def shares_moved():
        sh_, marg_, nat_ = shares0()
        marg_ = marg_.copy(); marg_[y] = marg_[y] + 10.0
        sh_ = sh_.copy(); sh_[y] = sh_[y][::-1].values
        return sh_, marg_, nat_ + 10.0 * (nat_.index == y)
    c["weights"].clear()
    S.shares = shares_moved
    try:
        I1 = inputs(y, d, results=R2, districts=D2)
    finally:
        S.shares = shares0
        c["weights"].clear()
    report("the forecast's election's results (states, districts, turnout shares) moved by 10 points change nothing",
           _same_inputs(I0, I1))
    # 6. the gradient, on made-up data at the reduced size
    Ir = recovery_design()
    obs, _ = simulate(Ir, np.random.default_rng(11))
    passed, worst = gradient_check(Ir, obs)
    report(f"the log density's gradient (the level as a sum, the default) matches a central finite difference at the starting point (largest relative "
           f"gap {worst:.1e})", passed)
    passed, gap, zgap, ncen = centring_check(Ir, obs)
    report(f"the centred parameterization leaves the log density unchanged up to its Jacobian (relative gap {gap:.1e}; "
           f"standardized draws recovered to {zgap:.1e}; states centred per election {ncen})", passed)
    passed, worst = gradient_check(Ir, obs, cfg={"centre_min": CENTRE_MIN})
    report(f"the same gradient check with heavily polled states centred (largest relative gap {worst:.1e})", passed)
    passed, gap, back = level_density_check(Ir, obs)
    report(f"the forecast's level drawn as a sum leaves the log density unchanged up to its Jacobian (relative gap "
           f"{gap:.1e}; alpha, beta and the walk to the date recovered to {back:.1e})", passed)
    passed, worst = gradient_check(Ir, obs, cfg={"level": "split"})
    report(f"the same gradient check with the level split as first written (largest relative gap {worst:.1e})", passed)
    I0d = inputs(RECOVERY_DESIGN[0], 0, first=YEARS[-RECOVERY_ELECTIONS], frac=RECOVERY_FRAC, frac_seed=2028)
    obs0, _ = simulate(I0d, np.random.default_rng(11))
    p1, gap, back = level_density_check(I0d, obs0)
    p2, worst = gradient_check(I0d, obs0, cfg={"level": "sum"})
    report(f"the same two checks at day 0, where there is no walk to the date (density gap {gap:.1e}, recovered to "
           f"{back:.1e}; gradient gap {worst:.1e})", p1 and p2)
    f = CI / "level_compare.json"
    if f.exists():
        lc = json.loads(f.read_text())
        report(f"the level as a sum against the split form, fitted on one reduced made-up history: largest difference "
               f"{lc['max_abs_z']:.2f} Monte Carlo standard errors over {lc['n']} posterior means (at most "
               f"{LEVEL_COMPARE_Z}); largest gap in a model probability {lc['max_abs_dP']:.4f}", lc["passed"])
    # 7. the conditional form, at 7 and 100 days
    for (yy, dd) in ((2020, 7), (2016, 100)):
        wp, wk, wv = conditional_check(inputs(yy, dd))
        report(f"the conditional form at {dd} days: model probability against {CONDITIONAL_DRAWS:,} plain draws of the "
               f"three own parts, largest gap {wp:.4f} (at most {CONDITIONAL_TOL}); k by regression within {wk:.4f}; "
               f"psi^2 within {100 * wv:.2f}%", wp <= CONDITIONAL_TOL and wk <= 0.01 and wv <= 0.02)
    # 8. recovery (read, not run)
    f = CI / "recovery" / "summary.json"
    if f.exists():
        sm = json.loads(f.read_text())
        for line, passed in sm["lines"]:
            report(line, passed)
    else:
        print("  (recovery not run yet: python src/model/pres_joint.py recovery)")
    print(f"{sum(ok)} of {len(ok)} checks pass" + (f"; {len(reported)} lines reported only" if reported else ""))
    if not all(ok):
        sys.exit(1)


# ------------------------------------------------------------------------------------------------ JF's checks (the revision round)
RUN_COMMIT = "c7f9c9b"                  # the code the run's 18 fits were made with (section 23, the results)


def _point(model, data, key):
    """A point of the model's latent space (NumPyro's starting point drawn with `key`), as constrained values, and
    the trace there."""
    jax, jnp, *_ = _jax()
    from numpyro.infer.util import initialize_model
    from numpyro.handlers import seed as seed_h, trace, substitute
    info = initialize_model(jax.random.PRNGKey(key), model, model_args=(data,))
    tr = trace(substitute(seed_h(model, 0), data=info.postprocess_fn(info.param_info.z))).get_trace(data)
    return {k: v["value"] for k, v in tr.items() if v["type"] == "sample" and not v["is_observed"]}, tr


def _logp(model, data, p):
    from numpyro.infer.util import log_density
    return float(log_density(model, (data,), {}, p)[0])


def _grad(model, data, p):
    jax, jnp, *_ = _jax()
    from numpyro.infer.util import log_density
    g = jax.grad(lambda q: log_density(model, (data,), {}, q)[0])(p)
    return {k: np.asarray(v) for k, v in g.items()}


def _run_module():
    """pres_joint.py as the run's 18 fits were made (commit RUN_COMMIT), loaded beside this one."""
    import importlib.util
    import subprocess
    src = subprocess.run(["git", "show", f"{RUN_COMMIT}:src/model/pres_joint.py"], cwd=ROOT, capture_output=True,
                         text=True, check=True).stdout
    d_ = CI / "revision"
    d_.mkdir(parents=True, exist_ok=True)
    f = d_ / f"pres_joint_{RUN_COMMIT}.py"
    f.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"pres_joint_{RUN_COMMIT}", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def fade_checks():
    """The revision round's checks of JF before any fit of a scored election (section 23, the revision round), on
    made-up data at 23.7's reduced size. J's own checks stay in checks() and are unchanged. Pass or fail lines only.

      1. the formula of fund_variance at plugged days, and J (the switch off) given I["Vf"] itself
      2. with the switch off, J's log density and gradient equal those of the run's code (commit RUN_COMMIT)
      3. d >= 1: JF's log density equals J's on inputs whose V_F is widened by hand (both forms of the level)
      4. d = 0: JF has no reading; its split form's density is J's less the reading's log density written out by
         hand, and moving the reading changes neither form's density nor gradient
      5. the level as a sum against the split form (the Jacobian), and the gradient, with the fade on, at 7 and 0 days
      6. the conditional form with the fade on (it does not read V_F; run as 23.7 runs it)
      7. read, not run: one reduced made-up history fitted both ways with the fade on (level_compare fade), and
         23.7's recovery with the fade on (recovery fade), each against the amended rule"""
    jax, jnp, *_ = _jax()
    ok, reported = [], []

    def report(name, passed):
        if passed == REPORTED:          # a reported-only line: printed as such, never counted as a pass
            reported.append(name)
            print(f"  reported  {name}", flush=True)
            return
        ok.append(bool(passed))
        print(f"  {'pass' if passed else 'FAIL'}  {name}", flush=True)

    # 1. the formula
    vf = 47.3
    want = {0: None, 1: vf * 150, 7: vf * 150 / 7, 30: vf * 5, 60: vf * 2.5, 100: vf * 1.5, 150: vf, 200: vf}
    got = {d: fund_variance({"Vf": vf, "fade": True, "d": float(d)}) for d in want}
    form_ok = all((got[d] is None) if want[d] is None else abs(got[d] - want[d]) < 1e-9 for d in want)
    I7 = recovery_design(fade=True)
    I0 = recovery_design(fade=True, d=0)
    J0 = recovery_design(d=0)
    off_ok = all(_static(I_)["Vf"] is I_["Vf"] for I_ in (recovery_design(), J0)) and fund_variance(J0) is J0["Vf"]
    report(f"the fade's variance: x{got[100] / vf:.2f} at 100 days, x{got[60] / vf:.2f} at 60, x{got[30] / vf:.2f} at 30, "
           f"x{got[7] / vf:.2f} at 7, x{got[1] / vf:.0f} at 1, x1 from 150 days on, no reading at 0; with the switch off "
           f"the model is given V_F itself", form_ok and off_ok)
    # 2. the switch off is the run's model
    old = _run_module()
    worst_l, worst_g, same_in = 0.0, 0.0, True
    for d in (7, 0):
        In = recovery_design(d=d)
        Io = old.inputs(RECOVERY_DESIGN[0], d, first=YEARS[-RECOVERY_ELECTIONS], frac=RECOVERY_FRAC, frac_seed=2028)
        same_in &= _same_inputs(In, Io)
        obs, _ = simulate(In, np.random.default_rng(11))
        obs_o, _ = old.simulate(Io, np.random.default_rng(11))
        same_in &= all(np.array_equal(np.asarray(obs[k]), np.asarray(obs_o[k])) for k in obs)
        for form in ("sum", "split"):
            mn, _ = make_model(In, {"level": form})
            mo, _ = old.make_model(Io, {"level": form})
            dn = {k: jnp.asarray(v) for k, v in data_arrays(In, obs).items()}
            for key in (3, 4):
                p, _ = _point(mn, dn, key)
                worst_l = max(worst_l, abs(_logp(mn, dn, p) - _logp(mo, dn, p)))
                gn, go = _grad(mn, dn, p), _grad(mo, dn, p)
                worst_g = max(worst_g, max(float(np.abs(gn[k] - go[k]).max()) for k in gn))
    report(f"with the switch off J is the run's model: inputs and made-up data equal those of the run's code (commit "
           f"{RUN_COMMIT}), and the log density and its gradient equal the run's at two points, both forms, at 7 and 0 "
           f"days (largest gaps {worst_l:.1e} and {worst_g:.1e})", same_in and worst_l == 0.0 and worst_g == 0.0)
    # 3. d >= 1: JF is J with V_F widened by hand
    worst = 0.0
    for d in (7, 100):
        If = recovery_design(fade=True, d=d)
        Ih = dict(recovery_design(d=d))
        Ih["Vf"] = Ih["Vf"] * 150.0 / min(d, 150)
        obs, _ = simulate(If, np.random.default_rng(12))
        data = {k: jnp.asarray(v) for k, v in data_arrays(If, obs).items()}
        for form in ("sum", "split"):
            mf, _ = make_model(If, {"level": form})
            mh, _ = make_model(Ih, {"level": form})
            for key in (5, 6):
                p, _ = _point(mf, data, key)
                lf = _logp(mf, data, p)
                worst = max(worst, abs(lf - _logp(mh, data, p)) / max(1.0, abs(lf)))
    report(f"at 7 and 100 days JF's log density equals J's on inputs whose V_F is widened by hand (x{150 / 7:.2f}, "
           f"x1.5), both forms, two points each (largest relative gap {worst:.1e})", worst < 1e-12)
    # 4. d = 0: no reading
    obs0, _ = simulate(I0, np.random.default_rng(11))
    data0 = {k: jnp.asarray(v) for k, v in data_arrays(I0, obs0).items()}
    moved = dict(data0, F=data0["F"] + 10.0)
    ms, _ = make_model(I0, {"level": "split"})
    mj, _ = make_model(J0, {"level": "split"})
    gap_f, no_site, still = 0.0, True, 0.0
    for key in (7, 8):
        p, tr = _point(ms, data0, key)
        no_site &= "F" not in tr
        cc = float(I0["v"][-1] @ (float(p["b1"]) * I0["lean1"][-1] + float(p["b2"]) * I0["lean2"][-1]))
        f_term = float(norm.logpdf(float(obs0["F"]), float(p["alpha"][-1]) + cc, np.sqrt(J0["Vf"])))
        gap_f = max(gap_f, abs(_logp(mj, data0, p) - _logp(ms, data0, p) - f_term))
    for form in ("sum", "split"):
        m_, _ = make_model(I0, {"level": form})
        p, tr = _point(m_, data0, 9)
        no_site &= "F" not in tr
        still = max(still, abs(_logp(m_, data0, p) - _logp(m_, moved, p)))
        ga, gb = _grad(m_, data0, p), _grad(m_, moved, p)
        still = max(still, max(float(np.abs(ga[k] - gb[k]).max()) for k in ga))
    _, trj = _point(make_model(J0, {"level": "sum"})[0], data0, 9)
    report(f"on election day JF is the model with no fundamentals term: no reading in either form (J has one: "
           f"{'F' in trj}); the split form's log density equals J's less the reading's log density written out by hand "
           f"(largest gap {gap_f:.1e}); moving the reading by 10 points moves neither form's density nor gradient "
           f"({still:.1e})", no_site and "F" in trj and gap_f < 1e-9 and still == 0.0)
    # 5. the exact split with the widened variance
    obs7, _ = simulate(I7, np.random.default_rng(11))
    p1, g1, b1 = level_density_check(I7, obs7)
    p2, g2, b2 = level_density_check(I0, obs0)
    report(f"with the fade on, the level drawn as a sum leaves the log density unchanged up to its Jacobian at 7 days "
           f"(relative gap {g1:.1e}; alpha, beta and the walk to the date recovered to {b1:.1e}) and on election day "
           f"with no reading ({g2:.1e}; {b2:.1e})", p1 and p2)
    grads = []
    for I_, o_ in ((I7, obs7), (I0, obs0)):
        for form in ("sum", "split"):
            grads.append(gradient_check(I_, o_, cfg={"level": form}))
    report(f"with the fade on, the gradient matches a central finite difference, both forms, at 7 days and on election "
           f"day (largest relative gap {max(w for _, w in grads):.1e})", all(p for p, _ in grads))
    # 6. the conditional form
    wp, wk, wv = conditional_check(inputs(2020, 7, fade=True))
    report(f"the conditional form at 7 days with the fade on (it does not read V_F): largest gap {wp:.4f} (at most "
           f"{CONDITIONAL_TOL}); k within {wk:.4f}; psi^2 within {100 * wv:.2f}%",
           wp <= CONDITIONAL_TOL and wk <= 0.01 and wv <= 0.02)
    # 7. read, not run
    f = CI / "level_compare_fade.json"
    if f.exists():
        lc = json.loads(f.read_text())
        report(f"with the fade on, the level as a sum against the split form, fitted on one reduced made-up history: "
               f"largest difference {lc['max_abs_z']:.2f} Monte Carlo standard errors over {lc['n']} posterior means (at "
               f"most {LEVEL_COMPARE_Z}); largest gap in a model probability {lc['max_abs_dP']:.4f}", lc["passed"])
    else:
        report("level_compare fade has not been run (python src/model/pres_joint.py level_compare fade)", False)
    f = CI / "recovery_fade" / "summary.json"
    if f.exists():
        for line, passed in json.loads(f.read_text())["lines"]:
            report("with the fade on, " + line, passed)
    else:
        report("recovery fade has not been run (python src/model/pres_joint.py recovery fade)", False)
    print(f"{sum(ok)} of {len(ok)} checks of JF pass" + (f"; {len(reported)} lines reported only" if reported else ""))
    if not all(ok):
        sys.exit(1)


# ------------------------------------------------------------------------------------------------ recovery (23.7)
def recovery_design(fade=False, d=None):
    y, d0 = RECOVERY_DESIGN
    return inputs(y, d0 if d is None else d, first=YEARS[-RECOVERY_ELECTIONS], frac=RECOVERY_FRAC, frac_seed=2028,
                  fade=fade)


def _flat_param(g, name):
    if "[" in name:
        k, i = name[:-1].split("[")
        return float(g[k][int(i)])
    return float(g[name])


def recovery_one(I, h, outdir):
    f = outdir / f"h{h:02d}.json"
    if f.exists():
        return json.loads(f.read_text())
    obs, truth = simulate(I, np.random.default_rng(10_000 + h))
    out = fit(I, obs, seed=h, warmup=RECOVERY_WARMUP, samples=RECOVERY_SAMPLES, log=outdir / f"recovery_h{h:02d}.log")
    dr = out["draws"]
    g = truth["params"]
    par = {}
    for name in RECOVERY_SCALES + ["b1", "b2", "gamma", "pi[0]", "pi[1]", "pi[2]"]:
        if "[" in name:
            k, i = name[:-1].split("[")
            x = dr[k][:, :, int(i)].ravel()
        else:
            x = dr[name].ravel()
        lo, hi = np.quantile(x, [0.05, 0.95])
        v = _flat_param(g, name)
        par[name] = {"inside90": bool(lo <= v <= hi), "rank": float(np.mean(x < v))}
    mu = out["mu"].reshape(-1, 51); psi = np.sqrt(out["psi2"].reshape(-1, 51)); muD = out["muD"].reshape(-1, 5)
    rng = np.random.default_rng(h)
    reps = int(np.ceil(CONDITIONAL_DRAWS / mu.shape[0]))
    z = rng.normal(size=(reps,) + mu.shape)
    sims = mu[None] + psi[None] * z                                          # plain draws of the states
    simsD = muD[None] + psi[None][:, :, I["Dstate"]] * z[:, :, I["Dstate"]]
    allsim = np.concatenate([sims, simsD], axis=2).reshape(-1, 56)
    planted = np.concatenate([truth["r"], truth["rD"]])
    lo, hi = np.quantile(allsim, [0.10, 0.90], axis=0)
    P = np.concatenate([norm.cdf(mu / psi).mean(0), norm.cdf(muD / psi[:, I["Dstate"]]).mean(0)])
    share = (allsim > 0).mean(0)
    Pc = np.clip(P, 1e-6, 1 - 1e-6)
    realized = -np.log(np.where(planted > 0, Pc, 1 - Pc))
    expected = -(Pc * np.log(Pc) + (1 - Pc) * np.log(1 - Pc))
    res = {"h": h, "params": par, "inside80": ((planted >= lo) & (planted <= hi)).tolist(),
           "logloss_realized": float(realized.mean()), "logloss_expected": float(expected.mean()),
           "p_vs_plain": float(np.abs(P - share).max()),
           "diag": {k: v for k, v in out["diag"].items() if k != "rows"}}
    f.write_text(json.dumps(res, indent=1, default=float))
    return res


def recovery_summary(outdir):
    rs = [json.loads(f.read_text()) for f in sorted(outdir.glob("h*.json"))]
    n = len(rs)
    lines = []
    if n < RECOVERY_HISTORIES:
        return {"n": n, "lines": [(f"recovery: {n} of {RECOVERY_HISTORIES} histories fitted", False)]}
    counts = {k: sum(r["params"][k]["inside90"] for r in rs) for k in rs[0]["params"]}
    m = n * len(RECOVERY_SCALES)
    pooled = sum(counts[k] for k in RECOVERY_SCALES) / m
    half = 2.0 * np.sqrt(0.9 * 0.1 / m)
    lines.append((f"recovery, pooled (amended rule): {100 * pooled:.1f}% of the {m} quantity-histories inside their 90% "
                  f"ranges (within two standard errors of 90%: {100 * (0.9 - half):.1f}% to {100 * (0.9 + half):.1f}%)",
                  abs(pooled - 0.9) <= half))
    low = {k: v for k, v in counts.items() if k in RECOVERY_SCALES and v < RECOVERY_EACH_MIN}
    lines.append((f"recovery, each quantity (amended rule): none inside its 90% range in fewer than {RECOVERY_EACH_MIN} "
                  f"of {n} (counts: {counts}; below: {low})", not low))
    old = {k: v for k, v in counts.items() if k in RECOVERY_SCALES and v < RECOVERY_NEED}
    lines.append((f"recovery under the rule before the correction (reported as seen): at least {RECOVERY_NEED} of {n} "
                  f"for every scale; short: {old}; the old rule {'fails' if old else 'holds'}", REPORTED))
    covs = np.array([np.mean(r["inside80"]) for r in rs])
    cov = float(covs.mean())
    cse = float(covs.std(ddof=1) / np.sqrt(n))
    lines.append((f"calibration (amended rule): planted election-day margins inside their 80% ranges {100 * cov:.1f}% "
                  f"of the time on average, standard error across histories {100 * cse:.1f} (within two of 80%)",
                  abs(cov - 0.80) <= 2.0 * cse))
    old_cov = COVER_LO <= cov <= COVER_HI
    lines.append((f"calibration under the rule before the correction (reported as seen): {100 * cov:.1f}% against "
                  f"{100 * COVER_LO:.0f}% to {100 * COVER_HI:.0f}%; the old rule {'holds' if old_cov else 'fails'}", REPORTED))
    dl = np.array([r["logloss_realized"] - r["logloss_expected"] for r in rs])
    se = float(dl.std(ddof=1) / np.sqrt(n))
    lines.append((f"calibration: the planted winners' log loss against its expected value, difference {dl.mean():+.4f} "
                  f"with standard error {se:.4f} (within {LOGLOSS_Z:.0f} standard errors)", abs(dl.mean()) <= LOGLOSS_Z * se))
    wp = max(r["p_vs_plain"] for r in rs)
    lines.append((f"the model's own probabilities against {CONDITIONAL_DRAWS:,} plain draws of the fitted posterior: "
                  f"largest gap {wp:.4f} (at most {CONDITIONAL_TOL})", wp <= CONDITIONAL_TOL))
    dg = [r["diag"] for r in rs]
    lines.append((f"recovery fits' diagnostics (reported): divergences {sum(x['divergences'] for x in dg)} in "
                  f"{sum(x['draws'] for x in dg)} draws; largest R-hat {max(x['max_rhat'] for x in dg):.3f}; smallest ESS "
                  f"{min(x['min_ess'] for x in dg):.0f}; median wall {np.median([x['wall_min'] for x in dg]):.1f} min; "
                  f"{sum(not x['passes'] for x in dg)} of {n} short of 23.3's thresholds, by design: a reduced fit keeps "
                  f"{RECOVERY_SAMPLES:,} draws a chain, against 23.3's smallest effective sample of 1,000 (and 4,000 for "
                  f"the states at 7 days), as J's own twenty did", REPORTED))
    sm = {"n": n, "counts": counts, "pooled": pooled, "coverage80": cov, "logloss_diff": float(dl.mean()),
          "logloss_se": se, "p_vs_plain": wp, "lines": lines}
    return sm


def recovery():
    """23.7: 20 made-up histories at the reduced size. Resumable; `recovery <start> <step>` fits h = start, start +
    step, ... so that several processes can share the work. Prints pass or fail lines and counts only."""
    args = sys.argv[2:]
    fade = "fade" in args                # `recovery fade [start step]`: JF's recovery, written apart (recovery_fade/)
    args = [a for a in args if a != "fade"]
    start = int(args[0]) if len(args) > 0 else 0
    step = int(args[1]) if len(args) > 1 else 1
    outdir = CI / ("recovery_fade" if fade else "recovery")
    outdir.mkdir(parents=True, exist_ok=True)
    I = recovery_design(fade=fade)
    print(f"reduced design: elections {I['years']}, {len(I['polls'])} polls, {I['nfirm']} firm-elections, knots {I['K']}")
    for h in range(start, RECOVERY_HISTORIES, step):
        r = recovery_one(I, h, outdir)
        print(f"history {h}: fitted; 23.3's diagnostics {'met' if r['diag']['passes'] else 'not met (expected at this size)'}",
              flush=True)
    sm = recovery_summary(outdir)
    (outdir / "summary.json").write_text(json.dumps(sm, indent=1, default=float))
    for line, passed in sm["lines"]:
        print(f"  {REPORTED if passed == REPORTED else 'pass' if passed else 'FAIL'}  {line}")
    print(f"written: ci_out/ec10/{outdir.name}/summary.json")


# ------------------------------------------------------------------------------------------------ level=sum against split
LEVEL_COMPARE_HISTORY = 0               # the reduced made-up history fitted both ways
LEVEL_COMPARE_Z = 3.5                   # every difference of posterior means within 3.5 Monte Carlo standard errors


def level_compare():
    """One reduced made-up history fitted with the forecast's national level split (as written) and as a sum (item 3):
    the monitored scales, nu, rho, slopes, pi, gamma, the 56 conditional means and the 56 model probabilities agree
    within Monte Carlo error. Prints pass or fail lines and the largest standardized differences only.
    `level_compare fade`: the same with JF (the revision round), written apart (level_compare_fade.json)."""
    fade = "fade" in sys.argv[2:]
    sfx = "_fade" if fade else ""
    I = recovery_design(fade=fade)
    h = LEVEL_COMPARE_HISTORY
    obs, _ = simulate(I, np.random.default_rng(10_000 + h))
    res = {}
    for form in ("split", "sum"):
        out = fit(I, obs, seed=h, warmup=RECOVERY_WARMUP, samples=RECOVERY_SAMPLES, cfg={"level": form},
                  log=CI / f"level_compare{sfx}_{form}.log")
        mu = np.concatenate([out["mu"].reshape(-1, 51), out["muD"].reshape(-1, 5)], axis=1)
        psi = np.sqrt(out["psi2"].reshape(-1, 51))
        psi = np.concatenate([psi, psi[:, I["Dstate"]]], axis=1)
        q = {}
        for k, v in out["draws"].items():
            if v.ndim == 2:
                q[k] = v.ravel()
            else:
                for i in range(v.shape[2]):
                    q[f"{k}[{i}]"] = v[:, :, i].ravel()
        names = I["states"] + DISTRICTS
        for i, s in enumerate(names):
            q[f"mu[{s}]"] = mu[:, i]
            q[f"P[{s}]"] = norm.cdf(mu[:, i] / psi[:, i])
        rows = out["diag"]["rows"]
        ess = {k: rows[k][1] if k in rows else rows[k.replace("P[", "mu[")][1] for k in q}
        res[form] = {"mean": {k: float(v.mean()) for k, v in q.items()}, "sd": {k: float(v.std()) for k, v in q.items()},
                     "ess": ess, "diag": {k: v for k, v in out["diag"].items() if k != "rows"}}
    a, b = res["split"], res["sum"]
    z = {k: (b["mean"][k] - a["mean"][k]) / np.sqrt(a["sd"][k] ** 2 / a["ess"][k] + b["sd"][k] ** 2 / b["ess"][k] + 1e-300)
         for k in a["mean"]}
    dP = max(abs(b["mean"][k] - a["mean"][k]) for k in a["mean"] if k.startswith("P["))
    worst = sorted(z, key=lambda k: -abs(z[k]))[:5]
    passed = all(abs(v) <= LEVEL_COMPARE_Z for v in z.values())
    zs = np.array(list(z.values()))
    sm = {"passed": passed, "max_abs_z": float(np.abs(zs).max()), "worst": {k: z[k] for k in worst},
          "sd_of_z": float(zs.std()), "n": len(zs), "max_abs_dP": dP,
          "diag": {f: res[f]["diag"] for f in res}}
    (CI / f"level_compare{sfx}.json").write_text(json.dumps(sm, indent=1, default=float))
    line = (f"the forecast's level drawn as a sum agrees with the split form on one reduced made-up history: {len(zs)} "
            f"posterior means (scales, nu, rho, slopes, pi, gamma, 56 conditional means, 56 model probabilities), largest "
            f"difference {np.abs(zs).max():.2f} Monte Carlo standard errors (at most {LEVEL_COMPARE_Z}), spread of the "
            f"standardized differences {zs.std():.2f}; largest gap in a model probability {dP:.4f}")
    print(f"  {'pass' if passed else 'FAIL'}  {line}")
    for f in res:
        dg = res[f]["diag"]
        print(f"  level={f}: wall {dg['wall_min']:.1f} min; divergences {dg['divergences']}; median leapfrog "
              f"{dg['median_leapfrog']:.0f}; step sizes {np.round(dg['chains']['step_size'], 4).tolist()}")
    print(f"written: ci_out/ec10/level_compare{sfx}.json")


# ------------------------------------------------------------------------------------------------ timing (23.4)
def timing():
    """One made-up fit at the largest cell's size: the real design of 2020 on election day (who polled where and
    when, sample sizes, firms, covariates) with every margin, result, F and M drawn from J. No real margin is fitted.
    Options after the ladder step: warmup=N (23.3, item 2), and any key of PARAM, e.g. level=sum (item 3)."""
    ladder = sys.argv[2] if len(sys.argv) > 2 else "L0"
    assert ladder in ("L0", "L1"), "L2 and L3 need the check against the full model first"
    opts = dict(a.split("=", 1) for a in sys.argv[3:])
    warmup = int(opts.pop("warmup", WARMUP))
    cfg = {k: (None if v == "None" else int(v) if v.isdigit() else v) for k, v in opts.items()}
    assert set(cfg) <= set(PARAM), f"unknown option {set(cfg) - set(PARAM)}"
    tag = ladder + (f"_w{warmup}" if warmup != WARMUP else "") + "".join(f"_{k}-{v}" for k, v in cfg.items())
    y, d = TIMING_DESIGN
    CI.mkdir(parents=True, exist_ok=True)
    I = inputs(y, d, ladder=ladder)
    obs, _ = simulate(I, np.random.default_rng(2028))
    log = CI / f"timing_{tag}.log"
    msg = (f"timing {tag}: elections {I['years']}, {len(I['polls'])} polls after thinning, knots {I['K']}; "
           f"{CHAINS} chains of {warmup} + {SAMPLES}; parameterization {dict(PARAM, **cfg)}")
    print(msg, flush=True)
    with open(log, "a") as fh:
        fh.write(msg + "\n")
    out = fit(I, obs, seed=y * 1000 + d, warmup=warmup, log=log, cfg=cfg)
    dg = out["diag"]
    print_diag(dg, f"timing {tag}")
    print(f"per chain: step size {np.round(dg['chains']['step_size'], 4).tolist()}; median leapfrog "
          f"{dg['chains']['median_leapfrog']}; at the depth limit {np.round(dg['chains']['depth_limit_share'], 3).tolist()}; "
          f"leapfrog steps in all {dg['chains']['leapfrog_total']}")
    print(f"budget: {dg['wall_min']:.1f} min against {BUDGET_MIN:.0f} ({'met' if dg['wall_min'] <= BUDGET_MIN else 'missed'})")
    (CI / f"timing_{tag}.json").write_text(json.dumps(dg, indent=1, default=float))
    print(f"written: ci_out/ec10/timing_{tag}.json")


# ------------------------------------------------------------------------------------------------ Phase 4: outputs (23.5)
NODES = 64                              # equal-probability normal nodes for Maine's and Nebraska's blocks
PLAIN_REPS = 5                          # plain draws of the remaining errors per posterior draw (8,000 x 5 = 40,000)
TIPPING_LISTED = 12
OUT_ASOF = ROOT / "data" / "processed" / "pres_joint_asof.json"
OUT_DAY0 = ROOT / "data" / "processed" / "pres_joint_day0.json"
SCORED_ASOF = [(y, d) for (y, d) in CELLS if d > 0 and not (y == 2008 and d in (100, 60))]     # the 14 cells
SCORED_DAY0 = [(y, d) for (y, d) in CELLS if d == 0]


def _contests(states):
    return list(states) + DISTRICTS


def model_probabilities(mu, psi, muD, Dstate):
    """23.5: P_s = mean_r Phi(mu_s / psi_s). A district's margin given a draw is mu_j + psi_s(j) z with z the state's
    remaining error (the district's own part sigma_D eps_j is a drawn parameter), so its probability given the draw is
    Phi(mu_j / psi_s(j)) exactly: the limit of the 64-node integral."""
    return np.concatenate([norm.cdf(mu / psi).mean(0), norm.cdf(muD / psi[:, Dstate]).mean(0)])


def exact_count(mu, psi, muD, states, Dstate, ev):
    """The Democratic count's distribution given each draw, averaged over the draws: a running convolution over the
    49 contests outside Maine and Nebraska (independent given the draw), and each of the two blocks integrated on
    NODES equal-probability nodes of the state's remaining error (at a node the state's and its districts' calls are
    fixed). Returns the mean pmf over 0 to 538 and each draw's P(D >= 270) and P(tie)."""
    M = mu.shape[0]
    blocks = {"ME": [0, 1], "NE": [2, 3, 4]}
    pmf = np.zeros((M, 539)); pmf[:, 0] = 1.0
    for i, s in enumerate(states):
        if s in blocks:
            continue
        p = norm.cdf(mu[:, i] / psi[:, i])
        e = ev[s]
        new = pmf * (1 - p)[:, None]
        new[:, e:] += pmf[:, :539 - e] * p[:, None]
        pmf = new
    z = norm.ppf((np.arange(NODES) + 0.5) / NODES)
    for s, js in blocks.items():
        si = states.index(s)
        bev = ev[s] + sum(ev[DISTRICTS[j]] for j in js)
        bp = np.zeros((M, bev + 1))
        for zk in z:
            m = mu[:, si] + psi[:, si] * zk
            k = (m > 0) * ev[s]
            for j in js:
                k = k + ((muD[:, j] + psi[:, si] * zk) > 0) * ev[DISTRICTS[j]]
            bp[np.arange(M), k] += 1.0 / NODES
        new = np.zeros_like(pmf)
        for k in range(bev + 1):
            new[:, k:] += pmf[:, :539 - k] * bp[:, k][:, None]
        pmf = new
    assert np.allclose(pmf.sum(1), 1.0, atol=1e-9)
    return pmf.mean(0), pmf[:, 270:].sum(1), pmf[:, 269]


def plain_simulation(mu, psi, muD, Dstate, reps, rng):
    """reps draws of the remaining errors per posterior draw; a district shares its state's draw."""
    z = rng.normal(size=(reps,) + mu.shape)
    st = (mu[None] + psi[None] * z).reshape(-1, mu.shape[1])
    di = (muD[None] + psi[None][:, :, Dstate] * z[:, :, Dstate]).reshape(-1, muD.shape[1])
    return np.column_stack([st, di])


def cell_outputs(mu, psi2, muD, I, seed, meta=None):
    """One fit's draws (flat over chains) to an outputs cell in the shape of pres_sim_asof.json (23.5), plus each
    contest's p_model and a meta block."""
    states = I["states"]
    contests = _contests(states)
    ev = I["ev"]
    psi = np.sqrt(psi2)
    pmf, p_dem, p_tie = exact_count(mu, psi, muD, states, I["Dstate"], ev)
    p_model = model_probabilities(mu, psi, muD, I["Dstate"])
    allm = plain_simulation(mu, psi, muD, I["Dstate"], PLAIN_REPS, np.random.default_rng(seed))
    v = I["v"][-1]
    pv = allm[:, :51] @ v
    evs = np.array([ev[c] for c in contests])
    dwin = allm > 0
    count = (dwin * evs[None, :]).sum(1)
    # the tipping point and the gap, exactly as pres_sim.Model.outputs defines them
    order_d = np.argsort(-allm, axis=1)
    cum = np.cumsum(evs[order_d], axis=1)
    tp_idx = np.full(len(count), -1)
    dem = count >= 270; rep = count <= 268
    pos = np.argmax(cum >= 270, axis=1)
    tp_idx[dem] = order_d[dem, pos[dem]]
    order_r = np.argsort(allm, axis=1); cum_r = np.cumsum(evs[order_r], axis=1); pos_r = np.argmax(cum_r >= 270, axis=1)
    tp_idx[rep] = order_r[rep, pos_r[rep]]
    has_tp = tp_idx >= 0
    tp_margin = np.where(has_tp, allm[np.arange(len(count)), np.maximum(tp_idx, 0)], np.nan)
    gap = tp_margin - pv
    tp_counts = pd.Series([contests[i] for i in tp_idx[has_tp]]).value_counts(normalize=True)
    q = np.percentile(allm, [10, 25, 75, 90], axis=0)
    centre = np.concatenate([mu.mean(0), muD.mean(0)])
    cum_pmf = np.cumsum(pmf)
    out = {
        "p_dem_270_exact": float(p_dem.mean()), "p_rep_270_exact": float(1 - p_dem.mean() - p_tie.mean()),
        "p_tie_exact": float(p_tie.mean()),
        "count_pmf": [float(x) for x in pmf], "count_mean_exact": float(np.sum(np.arange(539) * pmf)),
        "count_median_exact": int(np.searchsorted(cum_pmf, 0.5)),
        "count_p10_exact": int(np.searchsorted(cum_pmf, 0.10)), "count_p90_exact": int(np.searchsorted(cum_pmf, 0.90)),
        "p_dem_270_sim": float(dem.mean()), "p_tie_sim": float((count == 269).mean()), "count_median_sim": float(np.median(count)),
        "popular_vote": {"median": float(np.median(pv)), "p10": float(np.percentile(pv, 10)),
                         "p90": float(np.percentile(pv, 90)), "sd": float(pv.std())},
        "p_split_dem_pv_rep_ec": float(((pv > 0) & rep).mean()), "p_split_rep_pv_dem_ec": float(((pv < 0) & dem).mean()),
        "tipping_point": {"mode": tp_counts.index[0] if len(tp_counts) else None,
                          "shares": {k: float(x) for k, x in tp_counts.head(TIPPING_LISTED).items()}},
        "gap": ({"median": float(np.nanmedian(gap)), "p10": float(np.nanpercentile(gap, 10)), "p90": float(np.nanpercentile(gap, 90))}
                if has_tp.any() else {"median": None, "p10": None, "p90": None}),
        "contests": {c: {"p_dem": float(dwin[:, i].mean()), "centre": float(centre[i]), "q10": float(q[0, i]),
                         "q25": float(q[1, i]), "q75": float(q[2, i]), "q90": float(q[3, i]), "p_model": float(p_model[i])}
                     for i, c in enumerate(contests)},
        "meta": meta or {},
    }
    return out


def outputs_checks(cell, n_contests=56):
    """23.8's checks on one outputs cell."""
    pm = np.asarray(cell["count_pmf"])
    return {
        "56 contests": len(cell["contests"]) == n_contests,
        "the three outcomes sum to one": abs(cell["p_dem_270_exact"] + cell["p_rep_270_exact"] + cell["p_tie_exact"] - 1) < 1e-9,
        "the count's distribution sums to one over 0 to 538": len(pm) == 539 and abs(pm.sum() - 1) < 1e-9,
        "the count's percentiles are whole numbers": all(type(cell[k]) is int for k in
                                                         ("count_median_exact", "count_p10_exact", "count_p90_exact")),
        "twelve tipping points listed": len(cell["tipping_point"]["shares"]) == TIPPING_LISTED,
        "no 2024": True,
    }


def scale_summary(draws):
    """Each monitored quantity's posterior median and 80% range (for the meta block of a scored cell)."""
    out = {}
    for k, v in draws.items():
        if v.ndim == 2:
            out[k] = [float(x) for x in np.quantile(v.ravel(), [0.5, 0.1, 0.9])]
        else:
            for i in range(v.shape[2]):
                out[f"{k}[{i}]"] = [float(x) for x in np.quantile(v[:, :, i].ravel(), [0.5, 0.1, 0.9])]
    return out


def _commit():
    import subprocess
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except Exception:
        return None


def write_outputs(fits=FITS, cells=None, out_asof=OUT_ASOF, out_day0=OUT_DAY0):
    """After the run: every cell's draws to the two outputs files. Refuses unless all 18 fits exist and pass their
    diagnostics. Prints nothing about any forecast. The revision round passes its own fits directory, cells and
    output files (out_day0 None when it has no day-0 cell); it may not write the run's two files."""
    cells = SCORED_ASOF + SCORED_DAY0 if cells is None else cells
    if fits != FITS:
        assert out_asof not in (OUT_ASOF, OUT_DAY0) and out_day0 not in (OUT_ASOF, OUT_DAY0), "the run's files stay as they are"
    diags = {}
    for (y, d) in cells:
        f = fits / f"{y}_{d}_diag.json"
        assert f.exists(), f"{y}/{d} not fitted"
        diags[(y, d)] = json.loads(f.read_text())
        assert diags[(y, d)]["passes"], f"{y}/{d} does not pass its diagnostics"
    asof, day0 = {}, {}
    for (y, d) in cells:
        z = np.load(fits / f"{y}_{d}_draws.npz")
        I = inputs(y, d)
        mu, psi2, muD = (z[k].reshape(-1, z[k].shape[-1]) for k in ("mu", "psi2", "muD"))
        draws = {k[5:]: z[k] for k in z.files if k.startswith("draw_")}
        dg = {k: v for k, v in diags[(y, d)].items() if k != "rows"}
        assert "sampler" in dg, f"{y}/{d}: the fit did not record its sampler settings"
        meta = {"sampler": dg["sampler"],                       # each cell's own settings (23.3, items 1 and 2)
                "parameterization": dg.get("parameterization"), "ladder": "L0", "diagnostics": dg,
                "scales": scale_summary(draws), "commit": _commit()}
        cell = cell_outputs(mu, psi2, muD, I, seed=y * 1000 + d, meta=meta)
        assert all(outputs_checks(cell).values())
        (day0 if d == 0 else asof)[f"{y}/{d}"] = cell
    assert not any(k.startswith("2024") for k in list(asof) + list(day0))
    assert out_day0 is not None or not day0
    out_asof.write_text(json.dumps(asof, indent=0, default=float))
    if out_day0 is not None:
        out_day0.write_text(json.dumps(day0, indent=0, default=float))
    print(f"written: {out_asof.name} ({len(asof)} cells)" + (f", {out_day0.name} ({len(day0)} cells)" if out_day0 else ""))


def outputs_test():
    """Phase 4 on made-up data only: one made-up fit of the reduced design (its draws kept under ci_out/ec10/madeup),
    planted to be competitive, its outputs cell, and the checks: the exact count against plain simulation (section 15's check), the model's own
    probabilities against plain draws, and 23.8's shape checks. Prints pass or fail lines."""
    d_ = CI / "madeup"
    d_.mkdir(parents=True, exist_ok=True)
    f = d_ / "reduced_fit.npz"
    I = recovery_design()
    if not f.exists():
        rng = np.random.default_rng(20_000)
        g = prior_draw(rng, I["E"])
        # a competitive made-up election: the forecast's national level planted so its expected margin is zero
        g["alpha"][-1] = -float(I["v"][-1] @ (g["b1"] * I["lean1"][-1] + g["b2"] * I["lean2"][-1]))
        g["beta"][-1] = 0.0
        obs, truth = simulate(I, rng, g)
        out = fit(I, obs, seed=1, warmup=RECOVERY_WARMUP, samples=RECOVERY_SAMPLES, log=d_ / "reduced_fit.log")
        np.savez_compressed(f, mu=out["mu"], psi2=out["psi2"], muD=out["muD"], r=truth["r"], rD=truth["rD"])
    z = np.load(f)
    mu, psi2, muD = (z[k].reshape(-1, z[k].shape[-1]) for k in ("mu", "psi2", "muD"))
    cell = cell_outputs(mu, psi2, muD, I, seed=7)
    res = []
    for k, v in outputs_checks(cell).items():
        res.append((f"outputs on a made-up fit: {k}", v))
    # the exact count against a plain count on 400,000 draws
    psi = np.sqrt(psi2)
    allm = plain_simulation(mu, psi, muD, I["Dstate"], 100, np.random.default_rng(8))
    evs = np.array([I["ev"][c] for c in _contests(I["states"])])
    count = ((allm > 0) * evs[None, :]).sum(1)
    p270 = float((count >= 270).mean())
    se = np.sqrt(p270 * (1 - p270) / len(count)) + 1e-4
    res.append((f"exact P(270) {cell['p_dem_270_exact']:.4f} against {len(count):,} plain draws {p270:.4f} "
                f"(within 4 standard errors, {4 * se:.4f})", abs(cell["p_dem_270_exact"] - p270) <= 4 * se))
    hist = np.bincount(count, minlength=539)[:539] / len(count)
    gapc = float(np.abs(np.cumsum(hist) - np.cumsum(cell["count_pmf"])).max())
    res.append((f"exact count's distribution against the plain count's: largest gap between the two distribution "
                f"functions {gapc:.4f} (at most 0.01)", gapc <= 0.01))
    pm = np.array([cell["contests"][c]["p_model"] for c in _contests(I["states"])])
    pp = (allm > 0).mean(0)
    res.append((f"each contest's own probability against {len(count):,} plain draws: largest gap "
                f"{np.abs(pm - pp).max():.4f} (at most {CONDITIONAL_TOL})", np.abs(pm - pp).max() <= CONDITIONAL_TOL))
    mean_count = float((count).mean())
    res.append((f"exact mean count {cell['count_mean_exact']:.2f} against plain {mean_count:.2f} (within 0.5)",
                abs(cell["count_mean_exact"] - mean_count) <= 0.5))
    for line, ok in res:
        print(f"  {'pass' if ok else 'FAIL'}  {line}")
    (d_ / "reduced_cell.json").write_text(json.dumps(cell, indent=0, default=float))
    print("written: ci_out/ec10/madeup/reduced_cell.json")
    return res, cell


# ------------------------------------------------------------------------------------------------ the poll check on made-up data
POLL_CHECK_HISTORIES = 5


def poll_check_madeup():
    """`poll_check_madeup <y> <d>`: how the poll predictive check (23.7) behaves when J is exactly right. Made-up
    histories drawn from J on the real design of cell (y, d), each fitted, and each election's share of polls inside
    its 80% predictive range. Made-up figures only; nothing real is fitted or read."""
    y, d = int(sys.argv[2]), int(sys.argv[3])
    I = inputs(y, d)
    outdir = CI / "poll_check_madeup"
    outdir.mkdir(parents=True, exist_ok=True)
    P = I["polls"]
    sm = I["S_mask"]
    rows = []
    for h in range(POLL_CHECK_HISTORIES):
        f = outdir / f"{y}_{d}_h{h}.json"
        if f.exists():
            rows.append(json.loads(f.read_text())); continue
        obs, _ = simulate(I, np.random.default_rng(30_000 + h))
        out = fit(I, obs, seed=h, log=outdir / f"{y}_{d}_h{h}.log", pit=True)
        pit = np.empty(len(P))
        pit[sm], pit[~sm] = out["pit"]
        inside = (pit >= 0.1) & (pit <= 0.9)
        r = {"h": h, "shares": {str(e): float(inside[P.e.values == i].mean()) for i, e in enumerate(I["years"])},
             "passes_diag": out["diag"]["passes"]}
        f.write_text(json.dumps(r, indent=1))
        rows.append(r)
    for r in rows:
        print(f"made-up history {r['h']} on the design of {y} at {d} days: shares inside their 80% range "
              f"{ {e: round(s, 3) for e, s in r['shares'].items()} }; diagnostics {'pass' if r['passes_diag'] else 'FAIL'}")
    for e in map(str, I["years"]):
        sh = [r["shares"][e] for r in rows]
        print(f"  {e}: in [{PIT_LO}, {PIT_HI}] in {sum(PIT_LO <= s <= PIT_HI for s in sh)} of {len(sh)} made-up histories; "
              f"range {min(sh):.3f} to {max(sh):.3f}")


if __name__ == "__main__":
    {"checks": checks, "checks_fade": fade_checks, "recovery": recovery, "timing": timing, "level_compare": level_compare, "fit_cell": fit_cell,
     "outputs_test": outputs_test, "outputs": write_outputs,
     "poll_check_madeup": poll_check_madeup}[
        sys.argv[1] if len(sys.argv) > 1 else "checks"]()
