"""EC-10: a diagnostic of the registered model J before the revision round (ELECTORAL_COLLEGE.md, section 23, the entry
"EC-10: a diagnostic before the revision round").

Six of the run's fits are repeated with the merged code, the registered settings and the same seeds (2008, 2012, 2016
and 2020 at 7 days; 2008 and 2016 on election day), keeping what the run did not: every draw of the scales, the tail
draws lambda, the levels alpha_e, the shared misses beta_e, the national offsets omega_e and the national walk and
path; posterior means and spreads of the house effects and the states' paths. No changed model is fitted or scored,
and no score of J is recomputed.

Parity comes first: each repeated fit's mu, psi^2 and district draws against the run's stored draws, by value (1e-8);
failing that, within Monte Carlo error (every centre within 3 Monte Carlo standard errors, every model probability
within 0.01), when the repeat is a second sample of the same posterior; failing both, the diagnostic stops.

The readouts (fixed in the entry before the refits):
  1. the national walk: J's weekly national path beside the plain weekly mean of its national polls; the five largest
     weekly steps of each election, with their polls, firms, largest sample and convention flag; step sizes inside
     and outside convention weeks and in the final four weeks; the convention weeks' share of squared steps; excess
     kurtosis; precision shares of polls above 5,000 respondents and of the largest firm; the change in which firms
     polled (precision-weighted house effects, this week against last) behind each large step;
  2. the level in 2008 and 2016 at 7 days and on election day as a five-term sum, with the ten firms carrying the most
     precision in the final 14 days;
  3. the tails: lambda against poll count, path roughness, election-day surprise and own miss; kurtosis by component;
     the number of terms informing nu.

Definitions the entry left open, chosen before any readout (the plainest readings):
  - a week is a knot interval: the step from knot t_{j+1} to knot t_j (days before election day), forward in time;
    a poll belongs to the week whose interval [t_j, t_{j+1}) holds its middle day;
  - a step is a convention step if any day of either party's convention falls in its week or the two weeks before
    it (days before election day in (t_j, t_{j+3}]);
  - the final four weeks are the steps with t_{j+1} <= 28 days;
  - a poll's precision is 1 / (se_i^2 + sigma_xN^2) with sigma_xN at its posterior median; a firm's precision in a
    week is the sum over its polls; the plain weekly mean is the unweighted mean of the week's national margins;
  - step sizes are |step| / sqrt(gap) in points a root-day, summarised as a root mean square; kurtosis is of the
    standardised steps step / sqrt(gap) of the posterior-mean path (and, reported beside it, the mean over draws of
    the excess kurtosis of the national walk's standardised steps z_W);
  - standardised own components divide by their scale and not by lambda: the election-day deviation
    (r - level) / (sigma_T a^T), the polls' own miss sqrt(lambda) eps_B, an own walk step sqrt(lambda) z_w; path
    roughness is the mean square of a state's standardised own steps; "surprise" and "own miss" are the absolute
    values of the first two (posterior means);
  - the level's terms: plain level P = the precision-weighted mean of the national polls of the final 14 days before
    the date; correction C = -(their precision-weighted mean of h_f + pi_g + gamma a_i, posterior means); offset
    O = -E[omega_e]; the polls' corrected level L = P + C + O; the fundamentals' pull F = E[w_F] (fund - L); the
    remainder R = (J's popular vote median) - (L + F).

Run:  python src/model/pres_joint_diag.py fit        (the six fits, resumable; parity; draws under ci_out/ec10/diag/)
      python src/model/pres_joint_diag.py readouts   (writes data/processed/pres_joint_diag.json; prints the readouts)
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
import pres_joint as J  # noqa: E402
import pres_fund_blend as FB  # noqa: E402

DIAG = J.CI / "diag"
OUT = J.ROOT / "data" / "processed" / "pres_joint_diag.json"
CELLS = [(2008, 7), (2012, 7), (2016, 7), (2020, 7), (2008, 0), (2016, 0)]
PARITY_TOL = 1e-8
MC_Z, MC_P = 3.0, 0.01
BIG_N = 5000
LEVEL_DAYS = 14
TOP_STEPS = 5
TOP_FIRMS = 10
FINAL_WEEKS_DAYS = 28
CONVENTIONS = J.INTERIM / "convention_dates.csv"


# ------------------------------------------------------------------------------------------------ the fits
class Keeper:
    """Collects, chunk by chunk, what the run did not keep."""

    def __init__(self, I, chains):
        self.I, self.chains = I, chains
        self.per = {k: [] for k in ("lt", "alpha", "beta", "omega", "inc_nat", "npath", "zW", "zW0")}
        self.sums = {}
        self.n = 0
        self.fn = None

    def _acc(self, k, x):
        s = self.sums.setdefault(k, [0.0, 0.0])
        s[0] = s[0] + x.sum(0)
        s[1] = s[1] + (x ** 2).sum(0)

    def __call__(self, flat, st, data):
        jax, jnp, *_ = J._jax()
        if self.fn is None:
            def one(p):
                C = J.core(p, st, data, jnp)
                lam = C["lam"]
                own = jnp.sqrt(lam[st["step_e"]].T) * p["zw"]                      # standardised own steps, (51, Ktot)
                uT = (data["r"] - C["level"][:-1]) / (p["sigma_T"] * C["aT"][:-1])   # election-day deviation, earlier
                om = jnp.sqrt(lam[:-1]) * p["eps_B"]                                # polls' own miss, earlier
                return C["path"], C["npath"], C["inc_nat"], lam, own, uT, om
            keys = [k for k in flat if k not in ("zeta_lt", "S_level", "z_alpha_f", "z_split_f", "alpha_early",
                                                 "z_beta_early", "eps_B_n", "eps_q_n", "zw_n", "X_c", "eps_B_c", "eps_q_c")]
            self.keys = keys
            self.fn = jax.jit(jax.vmap(one))
        path, npath, inc_nat, lam, own, uT, om = map(np.asarray, self.fn({k: flat[k] for k in self.keys}))
        ch = self.chains
        shp = lambda x: x.reshape((ch, -1) + x.shape[1:])
        self.per["lt"].append(shp(np.asarray(flat["lt"])))
        self.per["alpha"].append(shp(np.asarray(flat["alpha"])))
        self.per["beta"].append(shp(np.asarray(flat["sigma_beta"])[:, None] * np.asarray(flat["z_beta"])))
        self.per["omega"].append(shp(np.asarray(flat["sigma_omega"])[:, None] * np.asarray(flat["z_omega"])))
        self.per["inc_nat"].append(shp(inc_nat))
        self.per["npath"].append(shp(npath))
        self.per["zW"].append(shp(np.asarray(flat["zW"])))
        self.per["zW0"].append(shp(np.asarray(flat["zW0"])))
        h = np.asarray(flat["sigma_h"])[:, None] * np.asarray(flat["z_h"])
        self._acc("h", h)
        self._acc("path", path)
        I = self.I
        rough = np.stack([(own[:, :, int(I["off"][e]):int(I["off"][e + 1])] ** 2).mean(2) for e in range(I["E"])], axis=1)
        self._acc("rough", rough)                 # (draws, E, 51)
        self._acc("own_step", own)                # (draws, 51, Ktot)
        self._acc("lam", lam)
        self._acc("uT", uT)
        self._acc("abs_uT", np.abs(uT))
        self._acc("om", om)
        self._acc("abs_om", np.abs(om))
        self.n += path.shape[0]

    def save(self, f, out):
        mean = lambda k: self.sums[k][0] / self.n
        sd = lambda k: np.sqrt(np.maximum(self.sums[k][1] / self.n - mean(k) ** 2, 0.0))
        arrs = {k: np.concatenate(v, axis=1) for k, v in self.per.items()}
        for k in self.sums:
            arrs[f"mean_{k}"] = mean(k)
            arrs[f"sd_{k}"] = sd(k)
        for k, v in out["draws"].items():
            arrs[f"draw_{k}"] = v
        arrs.update(mu=out["mu"], psi2=out["psi2"], muD=out["muD"])
        np.savez_compressed(f, **arrs)


def parity_draws(out, z, Dstate):
    """Two fits' draws (mu, psi2, muD shaped (chains, draws, contests)) compared: by value, else within Monte Carlo
    error (every contest's mean within MC_Z standard errors, each side's error from that contest's own bulk effective
    sample size, and every model probability within MC_P), else not."""
    gap = max(float(np.abs(np.asarray(out[k]) - np.asarray(z[k])).max()) for k in ("mu", "psi2", "muD"))
    if gap <= PARITY_TOL:
        return {"result": "by value", "max_abs_gap": gap}
    worst_z = 0.0
    for k_mu in ("mu", "muD"):
        A_, B_ = np.asarray(out[k_mu]), np.asarray(z[k_mu])
        a = A_.reshape(-1, A_.shape[-1]); b = B_.reshape(-1, B_.shape[-1])
        ess_a = np.array([J._ess_rhat(A_[:, :, i])[1] for i in range(A_.shape[-1])])
        ess_b = np.array([J._ess_rhat(B_[:, :, i])[1] for i in range(B_.shape[-1])])
        se = np.sqrt(a.var(0) / ess_a + b.var(0) / ess_b)
        worst_z = max(worst_z, float(np.max(np.abs(a.mean(0) - b.mean(0)) / se)))
    flat = lambda s, k, n: np.asarray(s[k]).reshape(-1, n)
    pa = J.model_probabilities(flat(out, "mu", 51), np.sqrt(flat(out, "psi2", 51)), flat(out, "muD", 5), Dstate)
    pb = J.model_probabilities(flat(z, "mu", 51), np.sqrt(flat(z, "psi2", 51)), flat(z, "muD", 5), Dstate)
    worst_p = float(np.abs(pa - pb).max())
    ok = worst_z <= MC_Z and worst_p <= MC_P
    return {"result": "within Monte Carlo error" if ok else "neither", "max_abs_gap": gap, "max_z": worst_z,
            "max_dp": worst_p}


def parity(y, d, out):
    """The repeated fit against the run's stored draws: by value, else within Monte Carlo error, else not."""
    z = np.load(J.FITS / f"{y}_{d}_draws.npz")
    return parity_draws(out, z, J.inputs(y, d)["Dstate"])


def fit():
    DIAG.mkdir(parents=True, exist_ok=True)
    for (y, d) in CELLS:
        f = DIAG / f"{y}_{d}.npz"
        pf = DIAG / f"{y}_{d}_parity.json"
        if f.exists() and pf.exists():
            print(f"{y}/{d}: already fitted; parity {json.loads(pf.read_text())['result']}"); continue
        I = J.inputs(y, d)
        keep = Keeper(I, J.CHAINS)
        t0 = time.time()
        out = J.fit(I, seed=y * 1000 + d, log=DIAG / f"{y}_{d}.log", on_chunk=keep)
        par = parity(y, d, out)
        keep.save(f, out)
        par["wall_min"] = (time.time() - t0) / 60
        par["diagnostics_pass"] = bool(out["diag"]["passes"])
        pf.write_text(json.dumps(par, indent=1))
        print(f"{y}/{d}: wall {par['wall_min']:.1f} min; diagnostics {'pass' if par['diagnostics_pass'] else 'FAIL'}; "
              f"parity {par['result']} (largest gap {par['max_abs_gap']:.1e})", flush=True)
        if par["result"] == "neither":
            print("parity fails: the diagnostic stops here"); sys.exit(1)


# ------------------------------------------------------------------------------------------------ the readouts
def _conventions():
    c = pd.read_csv(CONVENTIONS, parse_dates=["start", "end", "election_date"])
    c = c[(c.cycle <= J.LAST)].dropna(subset=["start", "end"])        # no row after 2020 (2028's dates are not set)
    out = {}
    for y, g in c.groupby("cycle"):
        days = set()
        for _, r in g.iterrows():
            for dd in pd.date_range(r.start, r.end):
                days.add(int((r.election_date - dd).days))
        out[int(y)] = days
    return out


def _poll_frame(I, z):
    """The fit's polls with firm names, precision (sigma_xN at its posterior median) and house effects."""
    q = J._sources()["q"].set_index("poll_id")
    P = I["polls"].copy()
    P["se"] = I["obs"]["se"]
    P["firm_name"] = q.loc[P.poll_id, "pkey"].values
    sxn = float(np.median(z["draw_sigma_xN"]))
    P["prec_nat"] = 1.0 / (P.se ** 2 + sxn ** 2)
    P["h"] = z["mean_h"][P.firm.values]
    P["h_sd"] = z["sd_h"][P.firm.values]
    return P, sxn


def walk_readout(I, z, e, conv):
    """Readout 1 for election e of a fit."""
    y = I["years"][e]
    tk = I["tk"][e]
    K = len(tk)
    nb = int(I["nbase"][e])
    path = z["npath"][:, :, nb:nb + K].reshape(-1, K).mean(0)
    P, _ = _poll_frame(I, z)
    nat = P[(P.e == e) & (P.kind == 1)]
    wk = np.searchsorted(tk, nat.day.values, side="right") - 1
    nat = nat.assign(week=np.clip(wk, 0, K - 2))
    cdays = conv.get(y, set())
    weeks, steps = [], []
    for j in range(K - 1):
        g = tk[j + 1] - tk[j]
        w = nat[nat.week == j]
        prec = w.prec_nat.sum()
        firm_prec = w.groupby("firm_name").prec_nat.sum()
        # its week or the two weeks before it: (t_j, t_j + 21] days before election day (t_{j+3} on the 7-day grid;
        # bounded the same way where the grid ends, as the docstring defines it)
        is_conv = any(tk[j] < dd <= tk[j] + 3 * J.KNOT for dd in cdays)
        rec = {"j": j, "days": [float(tk[j]), float(tk[j + 1])], "path_at_end": float(path[j]), "path_at_start": float(path[j + 1]),
               "step": float(path[j] - path[j + 1]), "per_root_day": float((path[j] - path[j + 1]) / np.sqrt(g)),
               "n_polls": int(len(w)), "plain_mean": float(w.y.mean()) if len(w) else None,
               "big_share": float(w[w.n > BIG_N].prec_nat.sum() / prec) if len(w) else None,
               "largest_firm_share": float(firm_prec.max() / prec) if len(w) else None,
               "house_mean": float((w.prec_nat * w.h).sum() / prec) if len(w) else None,
               "convention": bool(is_conv), "final_four": bool(tk[j + 1] <= FINAL_WEEKS_DAYS)}
        weeks.append(rec)
    s = np.array([w["per_root_day"] for w in weeks])
    conv_mask = np.array([w["convention"] for w in weeks])
    fin_mask = np.array([w["final_four"] for w in weeks])
    order = np.argsort(-np.abs(s))[:TOP_STEPS]
    top = []
    for j in order:
        w, wb = weeks[j], (weeks[j + 1] if j + 1 < len(weeks) else None)
        polls = nat[nat.week.isin([j, j + 1])]
        dplain = (w["plain_mean"] - wb["plain_mean"]) if (wb and w["plain_mean"] is not None and wb["plain_mean"] is not None) else None
        dhouse = (w["house_mean"] - wb["house_mean"]) if (wb and w["house_mean"] is not None and wb["house_mean"] is not None) else None
        big = max([x for x in (w["big_share"], wb["big_share"] if wb else None) if x is not None], default=None)
        top.append({"week_days": w["days"], "step": w["step"], "per_root_day": w["per_root_day"], "convention": w["convention"],
                    "polls_this_and_prior_week": int(len(polls)), "firms": sorted(set(polls.firm_name)),
                    "largest_sample": float(polls.n.max()) if len(polls) else None,
                    "big_share_this_week": w["big_share"], "big_share_prior_week": wb["big_share"] if wb else None,
                    "plain_step": dplain, "house_change": dhouse,
                    "large_poll": bool(big is not None and big > 1 / 3),
                    "firm_change": bool(dplain is not None and dhouse is not None and np.sign(dhouse) == np.sign(dplain)
                                        and abs(dhouse) >= 0.5 * abs(dplain))})
    rms = lambda m: float(np.sqrt(np.mean(s[m] ** 2))) if m.any() else None
    zW = z["zW"][:, :, int(I["off"][e]):int(I["off"][e + 1])].reshape(-1, K - 1)
    out = {"election": y, "weeks": weeks, "top_steps": top,
           "rms_per_root_day": {"convention": rms(conv_mask), "other": rms(~conv_mask), "final_four": rms(fin_mask),
                                "all": rms(np.ones_like(conv_mask))},
           "convention_share_of_squared": float((s[conv_mask] ** 2).sum() / (s ** 2).sum()) if (s ** 2).sum() > 0 else None,
           "convention_share_of_weeks": float(conv_mask.mean()),
           "excess_kurtosis_path_steps": float(kurtosis(s)) if len(s) > 3 else None,
           "excess_kurtosis_zW_mean_over_draws": float(np.mean(kurtosis(zW, axis=1))) if zW.shape[1] > 3 else None,
           "_s": s.tolist(), "_conv": conv_mask.tolist()}
    return out


def level_readout(y, d):
    """Readout 2 for one fit: J's popular vote median as a five-term sum."""
    I = J.inputs(y, d)
    z = np.load(DIAG / f"{y}_{d}.npz")
    P, sxn = _poll_frame(I, z)
    e = I["E"] - 1
    w = P[(P.e == e) & (P.kind == 1) & (P.day > d) & (P.day <= d + LEVEL_DAYS)].copy()
    pi0 = np.concatenate([[0.0], z["draw_pi"].reshape(-1, 3).mean(0)])
    gam = float(z["draw_gamma"].mean())
    w["effect"] = w.h + pi0[w["pop"].values] + gam * w.sg
    pr = w.prec_nat
    Pl = float((pr * w.y).sum() / pr.sum())
    C = -float((pr * w.effect).sum() / pr.sum())
    O = -float(z["omega"][:, :, e].mean())
    L = Pl + C + O
    fb = FB.table()[str(y)][str(max(d, 7))]
    sb, sW = z["draw_sigma_beta"].ravel(), z["draw_sigma_W"].ravel()
    wF = float(((1 / fb["Vf"]) / (1 / J.PRIOR_ALPHA ** 2 + 1 / (sb ** 2 + sW ** 2 * d) + 1 / fb["Vf"])).mean())
    F = wF * (fb["fund"] - L)
    src = J.OUT_DAY0 if d == 0 else J.OUT_ASOF
    pv = json.loads(src.read_text())[f"{y}/{d}"]["popular_vote"]["median"]
    firms = (w.groupby("firm_name").agg(prec=("prec_nat", "sum"), polls=("y", "size"), h=("h", "first"), h_sd=("h_sd", "first"))
             .sort_values("prec", ascending=False))
    firms["prec_share"] = firms.prec / firms.prec.sum()
    top = firms.head(TOP_FIRMS)
    sm = firms[firms.index.str.contains("surveymonkey", case=False)]
    rows = lambda t: [{"firm": k, "precision_share": float(r.prec_share), "polls": int(r.polls), "house": float(r.h),
                       "house_sd": float(r.h_sd)} for k, r in t.iterrows()]
    return {"cell": f"{y}/{d}", "national_polls_final_14_days": int(len(w)), "sigma_xN_median": sxn,
            "plain_level": Pl, "correction": C, "offset": O, "corrected_level": L, "w_F": wF, "fund": float(fb["fund"]),
            "fundamentals_pull": F, "popular_vote_median": float(pv), "remainder": float(pv - L - F),
            "top_firms": rows(top), "surveymonkey": rows(sm)}


def tails_readout():
    """Readout 3 from the 2020 fit (2000 to 2016 earlier, 2020 the forecast at 7 days)."""
    I = J.inputs(2020, 7)
    z = np.load(DIAG / "2020_7.npz")
    P = I["polls"]
    E = I["E"]
    cnt = np.zeros((E, 51), int)
    sp = P[P.kind == 0]
    np.add.at(cnt, (sp.e.values, sp.s.values), 1)
    lam, rough = z["mean_lam"], z["mean_rough"]
    auT, aom = z["mean_abs_uT"], z["mean_abs_om"]
    rho = lambda a, b: float(spearmanr(a, b).correlation)
    by = {}
    for e in range(E):
        r = {"poll_count": rho(lam[e], cnt[e]), "roughness": rho(lam[e], rough[e])}
        if e < E - 1:
            r.update(surprise=rho(lam[e], auT[e]), own_miss=rho(lam[e], aom[e]))
        by[I["years"][e]] = r
    pooled = {"poll_count": rho(lam.ravel(), cnt.ravel()), "roughness": rho(lam.ravel(), rough.ravel()),
              "surprise": rho(lam[:-1].ravel(), auT.ravel()), "own_miss": rho(lam[:-1].ravel(), aom.ravel())}
    steps_early = z["mean_own_step"][:, :int(I["off"][E - 1])].ravel()
    kurt = {"election_day_deviation": float(kurtosis(z["mean_uT"].ravel())),
            "own_miss": float(kurtosis(z["mean_om"].ravel())),
            "own_walk_step": float(kurtosis(steps_early))}
    Ktot = int(I["off"][-1])
    terms = {"tail_draws": int(E * 51), "election_day_results": int(51 * (E - 1)), "own_misses": int(51 * (E - 1)),
             "forecast_own_sums": 51, "own_walk_steps": int(51 * Ktot)}
    return {"rank_correlations_by_election": by, "rank_correlations_pooled": pooled, "excess_kurtosis_across_states": kurt,
            "terms_informing_nu": terms,
            "lambda_mean_range": [float(lam.min()), float(lam.max())],
            "lambda_by_state_election": {str(I["years"][e]): dict(zip(I["states"], map(float, lam[e]))) for e in range(E)}}


def readouts():
    conv = _conventions()
    res = {"parity": {f"{y}/{d}": json.loads((DIAG / f"{y}_{d}_parity.json").read_text()) for (y, d) in CELLS}}
    assert all(v["result"] != "neither" for v in res["parity"].values()), "parity failed"
    I20 = J.inputs(2020, 7)
    z20 = np.load(DIAG / "2020_7.npz")
    walk = {str(I20["years"][e]): walk_readout(I20, z20, e, conv) for e in range(I20["E"])}
    s_all = np.concatenate([np.array(w["_s"]) for w in walk.values()])
    c_all = np.concatenate([np.array(w["_conv"], bool) for w in walk.values()])
    pooled = {"excess_kurtosis_path_steps": float(kurtosis(s_all)),
              "convention_share_of_squared": float((s_all[c_all] ** 2).sum() / (s_all ** 2).sum()),
              "convention_share_of_weeks": float(c_all.mean()),
              "rms_per_root_day": {"convention": float(np.sqrt(np.mean(s_all[c_all] ** 2))),
                                   "other": float(np.sqrt(np.mean(s_all[~c_all] ** 2)))},
              "top_steps_with_large_poll": int(sum(t["large_poll"] for w in walk.values() for t in w["top_steps"])),
              "top_steps_with_firm_change": int(sum(t["firm_change"] for w in walk.values() for t in w["top_steps"])),
              "top_steps_in_convention_weeks": int(sum(t["convention"] for w in walk.values() for t in w["top_steps"])),
              "top_steps": int(sum(len(w["top_steps"]) for w in walk.values()))}
    own = {}
    for (y, d) in [(2008, 7), (2012, 7), (2016, 7)]:
        I = J.inputs(y, d); z = np.load(DIAG / f"{y}_{d}.npz")
        own[str(y)] = walk_readout(I, z, I["E"] - 1, conv)
    for w in list(walk.values()) + list(own.values()):
        w.pop("_s"); w.pop("_conv")
    level = {f"{y}/{d}": level_readout(y, d) for (y, d) in [(2008, 7), (2008, 0), (2016, 7), (2016, 0)]}
    for y in (2008, 2016):
        a, b = level[f"{y}/7"], level[f"{y}/0"]
        level[f"{y} change, 7 days to election day"] = {k: b[k] - a[k] for k in
            ("plain_level", "correction", "offset", "corrected_level", "fundamentals_pull", "remainder", "popular_vote_median")}
    res.update(walk_2020_fit=walk, walk_pooled=pooled, walk_own_7day_fits=own, level=level, tails=tails_readout())
    OUT.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({"parity": res["parity"], "walk_pooled": pooled,
                      "walk_by_election": {k: {kk: v[kk] for kk in ("rms_per_root_day", "convention_share_of_squared",
                                                                    "convention_share_of_weeks", "excess_kurtosis_path_steps",
                                                                    "excess_kurtosis_zW_mean_over_draws")} for k, v in walk.items()},
                      "level": {k: {kk: v[kk] for kk in v if kk not in ("top_firms", "surveymonkey")} for k, v in level.items()},
                      "tails": {k: v for k, v in res["tails"].items() if k != "lambda_by_state_election"}}, indent=1, default=float))
    print(f"written: {OUT.name}")


if __name__ == "__main__":
    {"fit": fit, "readouts": readouts}[sys.argv[1] if len(sys.argv) > 1 else "fit"]()
