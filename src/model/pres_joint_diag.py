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


def parity(y, d, out):
    """The repeated fit against the run's stored draws: by value, else within Monte Carlo error, else not."""
    z = np.load(J.FITS / f"{y}_{d}_draws.npz")
    gap = max(float(np.abs(out[k] - z[k]).max()) for k in ("mu", "psi2", "muD"))
    if gap <= PARITY_TOL:
        return {"result": "by value", "max_abs_gap": gap}
    I = J.inputs(y, d)
    worst_z, worst_p = 0.0, 0.0
    for k_mu, k_ps, D in (("mu", "psi2", None), ("muD", None, I["Dstate"])):
        a = out[k_mu].reshape(-1, out[k_mu].shape[-1]); b = z[k_mu].reshape(-1, z[k_mu].shape[-1])
        se = np.sqrt(a.var(0) / J._ess_rhat(out[k_mu][:, :, 0])[1] + b.var(0) / J._ess_rhat(z[k_mu][:, :, 0])[1])
        worst_z = max(worst_z, float(np.max(np.abs(a.mean(0) - b.mean(0)) / se)))
    pa = J.model_probabilities(out["mu"].reshape(-1, 51), np.sqrt(out["psi2"].reshape(-1, 51)), out["muD"].reshape(-1, 5), I["Dstate"])
    pb = J.model_probabilities(z["mu"].reshape(-1, 51), np.sqrt(z["psi2"].reshape(-1, 51)), z["muD"].reshape(-1, 5), I["Dstate"])
    worst_p = float(np.abs(pa - pb).max())
    ok = worst_z <= MC_Z and worst_p <= MC_P
    return {"result": "within Monte Carlo error" if ok else "neither", "max_abs_gap": gap, "max_z": worst_z,
            "max_dp": worst_p}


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


if __name__ == "__main__":
    {"fit": fit}[sys.argv[1] if len(sys.argv) > 1 else "fit"]()
