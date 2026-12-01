"""EC-10: the scenario tool (ELECTORAL_COLLEGE.md, section 23: 23.11 and "the scenario tool, settled before it is
built"). Built on JF, the version that meets 2024. No score is involved and nothing is adopted: the tool is checked
against refits only.

The sampler (Han, Gelman and Vehtari's Algorithm 1, as the entry fixes it). A scenario multiplies the baseline's
posterior by g(Theta; u), u from 0 to 1 in L = 30 equal steps:

  W_l^(r)  propto  W_(l-1)^(r) g(Theta^(r); u_l) / g(Theta^(r); u_(l-1)),    ESS_l = 1 / sum_r (W_l^(r))^2

  - R = 1,000 draws; when ESS_l < 500, systematic resampling, then 3 Hamiltonian refreshes at u_l (the baseline's
    mean diagonal inverse mass matrix over its four chains, the smallest of its four step sizes, each refresh's
    number of leapfrog steps drawn uniformly between half the baseline's median and the median; no adaptation),
    and the weights reset to equal.
  - Pareto k-hat of each step's incremental weights; above 0.7 is a warning (and fails the check).

  The scenarios' g:
    a shared miss       log g = [beta b0 u - (b0 u)^2 / 2] / sigma_beta^2          (the forecast election's beta)
    the fundamentals    log g = log N(F; alpha + c, c_V^u V_F) - log N(F; alpha + c, V_F)   (the variance scaled
                                geometrically along the path; the end point is V_F times c_V)
    polls               log g = u [sum_added log L_i - sum_dropped log L_j]; a firm new to the fit enters through
                                its house effect integrated out (new_firm_loglik)

The check (the entry's, at each end point): two independent runs (the baseline's draws from chains 0 and 1, and
from chains 2 and 3, every 4th draw), their mean against a refit of the changed model:

  d = mean - refit,  d12 = run1 - run2,  S = the refit's covariance of the 56 conditional means (eigenvalues below
  1e-8 of the largest dropped, k reduced to match)
  kappa = d12' S+ d12 / (2k);  noise = kappa / 2 + 1 / ESS_refit;  F = (d' S+ d / k) / noise ~ F(k, nu),
  nu = k (1 + 2 / (kappa ESS_refit))^2;  the same over the model probabilities in [0.01, 0.99];
  t = (mean P270 - refit P270) / sqrt(noise V) ~ t(nu).  Pass: every p >= 0.001 and no k-hat above 0.7.

Run:  python src/model/pres_joint_scenario.py <step>     (see STEPS; run_all.sh runs them in order, one process at
                                                       a time, skipping finished outputs)
Outputs go to ci_out/ec10/scenario/ (git-ignored), each written to a temporary name and renamed; a plain progress
log is kept there. Nothing here prints a forecast before the results entry. 2024 is never read.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
import pres_joint as J  # noqa: E402  (sets the JAX environment first)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

OUT = J.CI / "scenario"
LOG = OUT / "progress.log"
R_DRAWS = 1000
L_STEPS = 30
ESS_MIN = 500
REFRESHES = 3
KHAT_WARN = 0.7
P_MIN = 0.001
P270_SD_FLOOR = 0.001                    # the P(270) guard (amended 2026-11-30)
P270_ABS = 0.001
EIG_FLOOR = 1e-8
PROB_BAND = (0.01, 0.99)
THIN = 4                                 # every 4th draw of a chain
BETA_SHIFT = 0.75                        # scenario 1: +-0.75 of sigma_beta's posterior median
VF_SCALES = (0.5, 2.0)                   # scenario 4
MI_MARGIN = -0.24                        # scenario 2: Michigan's 2016 two-party result (state_presidential.csv)
BATCH = int(os.environ.get("EC10_SCEN_BATCH", "250"))   # particles per vectorized batch (peak memory)
REMEDIES = [{"target_accept": 0.95}, {"target_accept": 0.99}, {"target_accept": 0.99, "warmup": 2000}]   # 23.3


# ------------------------------------------------------------------------------------------------ bookkeeping
def log(msg):
    OUT.mkdir(parents=True, exist_ok=True)
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def save_json(path, obj):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=float))
    os.replace(tmp, path)


def save_npz(path, **arrays):
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez_compressed(tmp, **arrays)
    os.replace(tmp, path)


def peak_gb():
    import pres_joint_revision as RV
    return RV.peak_memory_gb()


# ------------------------------------------------------------------------------------------------ the changed pool
def _firm_map(I, q):
    """(election index, pkey) -> the baseline's firm index, rebuilt from its polls and the source table."""
    pk = q.set_index("poll_id").pkey
    P = I["polls"]
    return {(int(e), pk[pid]): int(f) for e, pid, f in zip(P.e, P.poll_id, P.firm)}


def poll_rows(I, x, q=None):
    """Rows of J's poll table for polls `x` (the source table's columns) of the forecast election, placed on the
    baseline's grid exactly as inputs() places them. A firm not in the baseline gets firm -1 (its house effect is
    integrated out by the tool, and sampled as a new firm by the refit)."""
    q = J._sources()["q"] if q is None else q
    e = I["E"] - 1
    tt = I["tk"][e]
    sidx = {s: i for i, s in enumerate(I["states"])}
    fmap = _firm_map(I, q)
    el = q[q.cycle == I["y"]].election.iloc[0]
    rows = []
    for r in x.itertuples(index=False):
        day = float((el - pd.to_datetime(r.mid)).days)
        assert day <= J.MAX_DAYS and day > I["d"] - 1e-9
        kind = 1 if r.geo == "US" else (2 if r.geo in J.DISTRICTS else 0)
        st = sidx[r.geo[:2]] if kind != 1 else -1
        jd = J.DISTRICTS.index(r.geo) if kind == 2 else -1
        j0 = int(np.searchsorted(tt, day, side="right") - 1)
        j0 = min(max(j0, 0), len(tt) - 2)
        f = (day - tt[j0]) / (tt[j0 + 1] - tt[j0])
        pop = J.POP_EFFECTS.index(r.pop) + 1 if r.pop in J.POP_EFFECTS else 0
        rows.append((e, kind, st, jd, day, float(r.m), float(r.n), pop, fmap.get((e, r.pkey), -1), int(r.sg), j0, f,
                     r.poll_id, r.pkey))
    return pd.DataFrame(rows, columns=["e", "kind", "s", "j", "day", "y", "n", "pop", "firm", "sg", "j0", "f",
                                       "poll_id", "pkey"])


def extend_inputs(I, add=None, drop=(), obs=None):
    """The baseline's inputs with rows `add` appended (J's poll-table columns; firm -1 = a firm new to the fit, given
    the next firm index) and the rows at positions `drop` removed. The knots, d, the fade and everything else are the
    baseline's. `obs` gives made-up observations for the baseline's rows (the added rows' y are their own)."""
    P = I["polls"].copy()
    o = dict(I["obs"] if obs is None else obs)
    y, se = np.asarray(o["y"], float), np.asarray(o["se"], float)
    keep = np.setdiff1d(np.arange(len(P)), np.asarray(drop, int))
    P, y, se = P.iloc[keep].reset_index(drop=True), y[keep], se[keep]
    nfirm = I["nfirm"]
    if add is not None and len(add):
        A = add.copy()
        new_keys = sorted({k for k, f in zip(A.pkey, A.firm) if f < 0})
        for k in new_keys:
            A.loc[(A.pkey == k) & (A.firm < 0), "firm"] = nfirm
            nfirm += 1
        se_a = 100.0 * np.sqrt((1.0 - (A.y.values / 100.0) ** 2) / A.n.values)
        P = pd.concat([P, A[P.columns]], ignore_index=True)
        y, se = np.concatenate([y, A.y.values.astype(float)]), np.concatenate([se, se_a])
    E, K = I["E"], I["K"]
    st_ = P.kind.values != 1
    i0 = np.where(st_, I["base"][P.e.values] + np.maximum(P.s.values, 0) * np.array(K)[P.e.values] + P.j0.values,
                  I["nbase"][P.e.values] + P.j0.values)
    dk = np.where(P.kind.values == 2, P.e.values * 5 + np.maximum(P.j.values, 0), E * 5)
    J2 = dict(I)
    J2.update(polls=P, nfirm=nfirm, S_mask=st_, i0=i0, f=P.f.values.astype(float), dk=dk,
              obs=dict(o, y=y, se=se))
    return J2


# ------------------------------------------------------------------------------------------------ the scenario's terms
def rows_arrays(I, idx):
    """The arrays rows_moments needs for the rows at positions idx of I's poll table."""
    P = I["polls"].iloc[np.asarray(idx, int)]
    return {"nat": (P.kind.values == 1), "i0": I["i0"][idx], "f": I["f"][idx], "firm": P.firm.values.astype(int),
            "pop": P["pop"].values.astype(int), "sg": P.sg.values.astype(float), "dk": I["dk"][idx],
            "e": P.e.values.astype(int), "y": I["obs"]["y"][idx], "se": I["obs"]["se"][idx]}


def rows_moments(p, C, st, data, R, jnp, new_firm=False):
    """Each row's mean and variance as J.poll_moments gives them; with new_firm the house effect is left out (it is
    integrated out by new_firm_loglik)."""
    doff = jnp.concatenate([(data["rD"] - data["r"][:, st["Dstate"]]).ravel(),
                            st["leanD"][-1] + p["sigma_D"] * p["eps_D"], jnp.zeros(1)])
    pi0 = jnp.concatenate([jnp.zeros(1), p["pi"]])
    h = 0.0 if new_firm else (p["sigma_h"] * p["z_h"])[np.maximum(R["firm"], 0)]
    omega = p["sigma_omega"] * p["z_omega"]
    path, npath = C["path"], C["npath"]
    i0 = np.where(R["nat"], 0, R["i0"]); n0 = np.where(R["nat"], R["i0"], 0)
    mu_s = (1.0 - R["f"]) * path[i0] + R["f"] * path[i0 + 1] + doff[R["dk"]]
    mu_n = (1.0 - R["f"]) * npath[n0] + R["f"] * npath[n0 + 1] + omega[R["e"]]
    mu = jnp.where(R["nat"], mu_n, mu_s) + h + pi0[R["pop"]] + p["gamma"] * R["sg"]
    var = R["se"] ** 2 + jnp.where(R["nat"], p["sigma_xN"] ** 2, p["sigma_x"] ** 2)
    return mu, var


def new_firm_loglik(e, v, sigma_h, jnp):
    """log of the joint normal of one new firm's m polls with covariance diag(v) + sigma_h^2 1 1' (its house effect
    integrated out): -1/2 [sum log 2 pi v + log(1 + sh2 P) + sum p e^2 - sh2 S^2 / (1 + sh2 P)], p = 1/v."""
    p_ = 1.0 / v
    P, S = jnp.sum(p_), jnp.sum(p_ * e)
    s2 = sigma_h ** 2
    return -0.5 * (jnp.sum(jnp.log(2 * jnp.pi * v)) + jnp.log1p(s2 * P) + jnp.sum(p_ * e * e) - s2 * S * S / (1.0 + s2 * P))


def _normal_logpdf(x, m, v, jnp):
    return -0.5 * (jnp.log(2 * jnp.pi * v) + (x - m) ** 2 / v)


class Scenario:
    """One scenario on a baseline: kind 'beta' (b0), 'vf' (c), or 'polls' (rows added from I2, rows dropped from I)."""

    def __init__(self, name, kind, I, Iref=None, b0=None, c=None, added=None, dropped=None, new_firm_rows=None):
        self.name, self.kind, self.I, self.Iref = name, kind, I, Iref
        self.b0, self.c = b0, c
        self.added, self.dropped, self.new_rows = added, dropped, new_firm_rows

    def logg(self, p, C, st, data, u, jnp):
        if self.kind == "beta":
            beta = p["z_beta"][-1] * p["sigma_beta"]
            return (beta * self.b0 * u - 0.5 * (self.b0 * u) ** 2) / p["sigma_beta"] ** 2
        if self.kind == "beta_sd":                      # scenario 1 as amended (2026-11-30): z_beta ~ N(m u, 1)
            z = p["z_beta"][-1]
            return self.b0 * u * z - 0.5 * (self.b0 * u) ** 2
        if self.kind == "vf":
            V = J.fund_variance(self.I)
            cc = jnp.sum(st["v"][-1] * (p["b1"] * st["lean1"][-1] + p["b2"] * st["lean2"][-1]))
            mean = p["alpha"][-1] + cc
            return (_normal_logpdf(data["F"], mean, V * self.c ** u, jnp) - _normal_logpdf(data["F"], mean, V, jnp))
        out = 0.0
        if self.added is not None:
            mu, var = rows_moments(p, C, st, data, self.added, jnp)
            out = out + jnp.sum(_normal_logpdf(self.added["y"], mu, var, jnp))
        if self.new_rows is not None:
            mu, var = rows_moments(p, C, st, data, self.new_rows, jnp, new_firm=True)
            out = out + new_firm_loglik(self.new_rows["y"] - mu, var, p["sigma_h"], jnp)
        if self.dropped is not None:
            mu, var = rows_moments(p, C, st, data, self.dropped, jnp)
            out = out - jnp.sum(_normal_logpdf(self.dropped["y"], mu, var, jnp))
        return u * out


def poll_scenario(name, I, add_rows=None, drop_idx=(), obs=None):
    """A poll scenario on baseline I: the refit's inputs (I2) and the tool's rows. Added rows of known firms and of a
    new firm are kept apart; dropped rows are read from the baseline."""
    I2 = extend_inputs(I, add_rows, drop_idx, obs=obs)
    Ib = I if obs is None else dict(I, obs=obs)
    n_keep = len(I["polls"]) - len(drop_idx)
    added_idx = np.arange(n_keep, len(I2["polls"]))
    firms = I2["polls"].firm.values[added_idx]
    known, new = added_idx[firms < I["nfirm"]], added_idx[firms >= I["nfirm"]]
    assert len(set(firms[firms >= I["nfirm"]])) <= 1, "one new firm per scenario"
    sc = Scenario(name, "polls", Ib, Iref=I2,
                  added=rows_arrays(I2, known) if len(known) else None,
                  new_firm_rows=rows_arrays(I2, new) if len(new) else None,
                  dropped=rows_arrays(Ib, np.asarray(drop_idx, int)) if len(drop_idx) else None)
    return sc, I2


# ------------------------------------------------------------------------------------------------ the target
class Target:
    """The baseline's potential on its unconstrained space, flattened in the order of its inverse mass matrix, plus a
    scenario's tempered log g; the forecast's conditional means and variances from a flat point."""

    def __init__(self, I, scenario=None, cfg=None):
        jax, jnp, numpyro, dist, constraints = J._jax()
        from numpyro.infer.util import initialize_model
        from numpyro.handlers import seed as seed_h, trace
        from numpyro.distributions.transforms import biject_to
        self.jax, self.jnp = jax, jnp
        self.I, self.sc = I, scenario
        self.model, self.st = J.make_model(I, cfg)
        self.data = {k: jnp.asarray(v) for k, v in J.data_arrays(I).items()}
        info = initialize_model(jax.random.PRNGKey(0), self.model, model_args=(self.data,))
        self._pot, self._post = info.potential_fn, info.postprocess_fn
        z0 = info.param_info.z
        self.keys = sorted(z0)
        self.shapes = {k: np.shape(z0[k]) for k in self.keys}
        self.sizes = {k: int(np.prod(self.shapes[k])) for k in self.keys}
        self.D = sum(self.sizes.values())
        from numpyro.handlers import substitute
        tr = trace(substitute(seed_h(self.model, 0), data=self._post(z0))).get_trace(self.data)
        self.tf = {k: biject_to(tr[k]["fn"].support) for k in self.keys}

    def unravel(self, x):
        out, i = {}, 0
        for k in self.keys:
            out[k] = x[i:i + self.sizes[k]].reshape(self.shapes[k])
            i += self.sizes[k]
        return out

    def ravel(self, z):
        return self.jnp.concatenate([self.jnp.reshape(z[k], (-1,)) for k in self.keys])

    def unconstrain(self, cons):
        """Constrained sample-site values (one draw) -> the flat unconstrained point."""
        return np.concatenate([np.asarray(self.tf[k].inv(np.asarray(cons[k]))).reshape(-1) for k in self.keys])

    def constrained(self, x):
        return self._post(self.unravel(x))

    def logg(self, x, u):
        if self.sc is None:
            return 0.0 * x[0]
        p = self.constrained(x)
        C = J.core(p, self.st, self.data, self.jnp)
        return self.sc.logg(p, C, self.st, self.data, u, self.jnp)

    def U(self, x, u):
        return self._pot(self.unravel(x)) - self.logg(x, u)

    def forecast(self, x):
        p = self.constrained(x)
        C = J.core(p, self.st, self.data, self.jnp)
        muD = C["mu"][self.st["Dstate"]] + self.st["leanD"][-1] + p["sigma_D"] * p["eps_D"]
        return C["mu"], C["psi2"], muD

    def compile(self):
        """The vectorized pieces, jitted once."""
        jax, jnp = self.jax, self.jnp
        self.v_logg = jax.jit(jax.vmap(self.logg, in_axes=(0, None)))
        self.v_forecast = jax.jit(jax.vmap(self.forecast))
        vg = jax.vmap(jax.value_and_grad(self.U), in_axes=(0, None))

        def leapfrog(x, pm, n, u, eps, minv):
            U0, g0 = vg(x, u)

            def body(i, c):
                x_, p_, g_ = c
                p_ = p_ - 0.5 * eps * g_
                x_ = x_ + eps * minv * p_
                _, g_ = vg(x_, u)
                p_ = p_ - 0.5 * eps * g_
                return x_, p_, g_
            x1, p1, _ = jax.lax.fori_loop(0, n, body, (x, pm, g0))
            U1, _ = vg(x1, u)
            H0 = U0 + 0.5 * jnp.sum(minv * pm * pm, axis=1)
            H1 = U1 + 0.5 * jnp.sum(minv * p1 * p1, axis=1)
            return x1, H0 - H1
        self.leapfrog = jax.jit(leapfrog)
        return self


def batched(fn, X, *args):
    outs = [fn(X[i:i + BATCH], *args) for i in range(0, len(X), BATCH)]
    if isinstance(outs[0], tuple):
        return tuple(np.concatenate([np.asarray(o[k]) for o in outs]) for k in range(len(outs[0])))
    return np.concatenate([np.asarray(o) for o in outs])


# ------------------------------------------------------------------------------------------------ the sampler
def systematic(w, rng):
    """Systematic resampling: indices with expected counts R w."""
    R = len(w)
    pos = (rng.uniform() + np.arange(R)) / R
    cum = np.cumsum(w)
    cum[-1] = 1.0
    return np.searchsorted(cum, pos)


def khat(logw):
    """Pareto k-hat of log weights (arviz_stats' PSIS); -inf for equal weights; a failed fit reads as +inf."""
    from arviz_stats.base import array_stats
    lw = np.asarray(logw, float)
    if np.ptp(lw) < 1e-12:
        return -np.inf
    _, k = array_stats.psislw(lw - lw.max(), r_eff=1.0)
    k = float(k)
    return k if np.isfinite(k) else np.inf


def hmc_refresh(T, X, u, rng, eps, minv, med):
    """One Hamiltonian refresh of every particle at u: momenta from the baseline's mass, a leapfrog count drawn
    uniformly between ceil(med / 2) and med (one count for all particles), Metropolis acceptance."""
    jnp = T.jnp
    n = int(rng.integers(int(math.ceil(med / 2)), int(med) + 1))
    pm = rng.normal(size=X.shape) / np.sqrt(minv)[None, :]
    outs = [T.leapfrog(jnp.asarray(X[i:i + BATCH]), jnp.asarray(pm[i:i + BATCH]), n, u, eps, jnp.asarray(minv))
            for i in range(0, len(X), BATCH)]
    X1 = np.concatenate([np.asarray(o[0]) for o in outs])
    dH = np.concatenate([np.asarray(o[1]) for o in outs])
    acc = np.where(np.isfinite(dH), np.minimum(1.0, np.exp(np.minimum(dH, 0.0))), 0.0)
    take = rng.uniform(size=len(X)) < acc
    X = np.where(take[:, None], X1, X)
    return X, float(take.mean()), n


def run_path(T, X0, seed, eps, minv, med, L=L_STEPS):
    """The sequential sampler from particles X0 (R x D, equal weights) along u = 0, 1/L, ..., 1."""
    rng = np.random.default_rng(seed)
    X = np.array(X0, float)
    R = len(X)
    logW = np.zeros(R)
    us = np.linspace(0.0, 1.0, L + 1)
    lg = batched(T.v_logg, X, us[0])
    rec = {"ess": [], "khat": [], "khat_cumulative": [], "refreshes": []}
    for l in range(1, L + 1):
        lg_new = batched(T.v_logg, X, us[l])
        inc = lg_new - lg
        logW = logW + inc
        rec["khat"].append(khat(inc))
        rec["khat_cumulative"].append(khat(logW))
        w = np.exp(logW - logW.max()); w /= w.sum()
        ess = float(1.0 / np.sum(w * w))
        rec["ess"].append(ess)
        lg = lg_new
        if ess < ESS_MIN:
            idx = systematic(w, rng)
            X = X[idx]
            info = {"step": l, "ess_before": ess, "distinct_after_resampling": int(len(np.unique(idx))), "moves": []}
            for _ in range(REFRESHES):
                X, acc, n = hmc_refresh(T, X, us[l], rng, eps, minv, med)
                info["moves"].append({"acceptance": acc, "leapfrog": n,
                                      "distinct": int(len(np.unique(X.round(12), axis=0)))})
            rec["refreshes"].append(info)
            logW = np.zeros(R)
            lg = batched(T.v_logg, X, us[l])
    w = np.exp(logW - logW.max()); w /= w.sum()
    return X, w, rec


def answer(T, X, w):
    """The weighted centres (56 conditional means), model probabilities and P(270) at the end of a path."""
    mu, psi2, muD = batched(T.v_forecast, X)
    psi = np.sqrt(psi2)
    centres = np.concatenate([w @ mu, w @ muD])
    pr = np.concatenate([stats.norm.cdf(mu / psi), stats.norm.cdf(muD / psi[:, T.I["Dstate"]])], axis=1)
    _, p_dem, _ = J.exact_count(mu, psi, muD, T.I["states"], T.I["Dstate"], T.I["ev"])
    return {"centres": centres, "probs": w @ pr, "p270": float(w @ p_dem), "ess_final": float(1.0 / np.sum(w * w))}


# ------------------------------------------------------------------------------------------------ the check
def _pinv(S):
    lam, U = np.linalg.eigh(S)
    keep = lam > EIG_FLOOR * lam.max()
    return U[:, keep] @ np.diag(1.0 / lam[keep]) @ U[:, keep].T, int(keep.sum())


def f_test(d, d12, S, ess):
    Si, k = _pinv(S)
    kappa = float(d12 @ Si @ d12) / (2 * k)
    noise = kappa / 2 + 1.0 / ess
    F = float(d @ Si @ d) / k / noise
    nu = k * (1.0 + 2.0 / (kappa * ess)) ** 2
    return {"F": F, "k": k, "nu": nu, "kappa": kappa, "noise": noise, "p": float(stats.f.sf(F, k, nu))}


def check(run1, run2, ref, khats, khats_cum=()):
    """The entry's three tests at one end point. ref: the refit's flat draws of mu, psi2, muD, its per-draw P(270),
    and its median bulk ESS of the conditional means."""
    mu, psi2, muD, p_dem, ess = ref["mu"], ref["psi2"], ref["muD"], ref["p_dem"], ref["ess"]
    psi = np.sqrt(psi2)
    M = np.concatenate([mu, muD], axis=1)
    Pr = np.concatenate([stats.norm.cdf(mu / psi), stats.norm.cdf(muD / psi[:, ref["Dstate"]])], axis=1)
    c_ref, p_ref, t_ref = M.mean(0), Pr.mean(0), float(p_dem.mean())
    mean_c = 0.5 * (run1["centres"] + run2["centres"])
    mean_p = 0.5 * (run1["probs"] + run2["probs"])
    mean_t = 0.5 * (run1["p270"] + run2["p270"])
    out = {}
    out["centres"] = f_test(mean_c - c_ref, run1["centres"] - run2["centres"], np.cov(M, rowvar=False), ess)
    band = (p_ref >= PROB_BAND[0]) & (p_ref <= PROB_BAND[1])
    out["probs"] = (f_test((mean_p - p_ref)[band], (run1["probs"] - run2["probs"])[band],
                           np.atleast_2d(np.cov(Pr[:, band], rowvar=False)), ess) if band.sum() >= 1 else None)
    if out["probs"] is not None:
        out["probs"]["contests"] = int(band.sum())
    cen = out["centres"]
    V = float(p_dem.var())
    t = (mean_t - t_ref) / math.sqrt(cen["noise"] * V) if V > 0 else float("inf") * np.sign(mean_t - t_ref)
    out["p270"] = {"t": t, "nu": cen["nu"], "p": float(2 * stats.t.sf(abs(t), cen["nu"])), "V": V,
                   "sd_per_draw": math.sqrt(V), "tool": mean_t, "refit": t_ref}
    # the guard (amended 2026-11-30): with the refit's per-draw SD of P(270) below P270_SD_FLOOR the t-test is
    # reported only, and this part passes if |mean - refit| <= P270_ABS
    guarded = math.sqrt(V) < P270_SD_FLOOR
    out["p270"]["guarded"] = bool(guarded)
    out["p270"]["passes"] = bool(abs(mean_t - t_ref) <= P270_ABS) if guarded else bool(out["p270"]["p"] >= P_MIN)
    kmax = max(khats) if khats else -np.inf
    out["khat_max"] = kmax
    out["khat_cumulative_max"] = max(khats_cum) if khats_cum else -np.inf
    ps = [out["centres"]["p"]] + ([out["probs"]["p"]] if out["probs"] else [])
    out["passes"] = bool(all(p >= P_MIN for p in ps) and out["p270"]["passes"] and kmax <= KHAT_WARN)
    # reported, deciding nothing: 23.11's fixed tolerances, the share within 2 SE, the largest |z|
    sd = np.sqrt(M.var(0) + np.concatenate([psi2.mean(0), psi2[:, ref["Dstate"]].mean(0)]))
    rel = np.abs(mean_c - c_ref) / sd
    z = (mean_c - c_ref) / np.sqrt(cen["noise"] * M.var(0))
    out["reported"] = {
        "centre_over_sd_max": float(rel.max()), "centre_within_0.10": bool(rel.max() <= 0.10),
        "prob_diff_max": float(np.abs(mean_p - p_ref).max()), "prob_within_0.02": bool(np.abs(mean_p - p_ref).max() <= 0.02),
        "p270_diff": float(abs(mean_t - t_ref)), "p270_within_0.02": bool(abs(mean_t - t_ref) <= 0.02),
        "R_to_meet_centre_tolerance": float(R_DRAWS * max(1.0, (rel.max() / 0.10) ** 2)),
        "share_within_2se": float(np.mean(np.abs(z) <= 2)), "largest_abs_z": float(np.abs(z).max()),
        "centres": {"tool": mean_c.tolist(), "refit": c_ref.tolist()}, "p270": {"tool": mean_t, "refit": t_ref}}
    return out


# ------------------------------------------------------------------------------------------------ baselines and refits
class Keeper:
    """fit()'s on_chunk: every THIN-th draw of each chain's sample sites (constrained), by its index in the chain."""

    def __init__(self, keys, chains=J.CHAINS):
        self.keys, self.C, self.n = keys, chains, 0
        self.kept = {k: [] for k in keys}

    def __call__(self, flat, st, data):
        m = len(np.asarray(flat[self.keys[0]])) // self.C
        sel = (np.arange(self.n, self.n + m) % THIN) == 0
        for k in self.keys:
            v = np.asarray(flat[k])
            self.kept[k].append(v.reshape((self.C, m) + v.shape[1:])[:, sel])
        self.n += m

    def arrays(self):
        return {k: np.concatenate(v, axis=1) for k, v in self.kept.items()}


def baseline(tag, I, seed, parity_ref=None, cfg=None):
    """One baseline: the fit at the registered settings, its two sets of 1,000 unconstrained draws, the adapted step
    sizes and inverse mass matrices, and (real cells) parity with the run's stored draws."""
    f = OUT / f"{tag}.npz"
    if f.exists():
        log(f"{tag}: already done"); return
    t0 = time.time()
    log(f"{tag}: start")
    T = Target(I, cfg=cfg)
    keep = Keeper(T.keys)
    out = J.fit(I, seed=seed, log=OUT / f"{tag}.log", on_chunk=keep, cfg=cfg)
    dg = out["diag"]
    cons = keep.arrays()
    n_kept = cons[T.keys[0]].shape[1]
    X = np.stack([np.stack([T.unconstrain({k: cons[k][c, i] for k in T.keys}) for i in range(n_kept)])
                  for c in range(J.CHAINS)])
    rt = 0.0                                 # the round trip: the flat points give back the constrained draws
    for c in range(J.CHAINS):
        for i in (0, n_kept - 1):
            back = T.constrained(T.jnp.asarray(X[c, i]))
            rt = max(rt, max(float(np.abs(np.asarray(back[k]) - cons[k][c, i]).max() / (1 + np.abs(cons[k][c, i]).max()))
                             for k in T.keys))
    (key, minv), = out["inverse_mass_matrix"].items()
    assert key.split(",") == T.keys, "the mass matrix's sites are in the flat order"
    med = float(np.median(out["extra"]["num_steps"]))
    res = {"tag": tag, "y": I["y"], "d": I["d"], "fade": I["fade"], "seed": seed, "diag_pass": bool(dg["passes"]),
           "wall_min": (time.time() - t0) / 60, "D": T.D, "kept_per_chain": int(n_kept),
           "step_size": out["step_size"], "median_leapfrog": med, "roundtrip_max_rel": rt,
           "sigma_beta_median": float(np.median(out["draws"]["sigma_beta"])), "peak_gb": peak_gb(),
           "diag": {k: v for k, v in dg.items() if k != "rows"}}
    if parity_ref is not None:
        z = np.load(parity_ref)
        gap = max(float(np.abs(out[k] - z[k][:, :out[k].shape[1]]).max()) for k in ("mu", "psi2", "muD"))
        res["parity_gap"] = gap
        res["parity"] = gap == 0.0
    save_json(OUT / f"{tag}.json", res)
    save_npz(f, xA=X[:2].reshape(-1, T.D), xB=X[2:].reshape(-1, T.D), minv=np.asarray(minv),
             step=np.asarray(out["step_size"]), med=np.asarray(med))
    log(f"{tag}: end; wall {res['wall_min']:.1f} min; diagnostics {'pass' if res['diag_pass'] else 'FAIL'}; round trip "
        f"{rt:.1e}; parity {res.get('parity', 'n/a')} (gap {res.get('parity_gap', float('nan')):.1e}); peak "
        f"{res['peak_gb']:.2f} GB")
    if not res["diag_pass"] or res.get("parity") is False or rt > 1e-8:
        sys.exit(1)


def refit(tag, I2, seed, cfg=None):
    """The changed model refitted at the registered settings, with 23.3's remedies in order if its diagnostics fail."""
    f = OUT / f"{tag}.npz"
    if f.exists():
        log(f"{tag}: already done"); return
    t0 = time.time()
    log(f"{tag}: start")
    used = []
    for rem in [{}] + REMEDIES:
        out = J.fit(I2, seed=seed, log=OUT / f"{tag}.log", cfg=cfg, **rem)
        used.append({"settings": rem, "passes": bool(out["diag"]["passes"])})
        if out["diag"]["passes"]:
            break
        log(f"{tag}: diagnostics fail at {rem or 'the registered settings'}; the next remedy of 23.3")
    dg = out["diag"]
    ess = float(np.median([dg["rows"][k][1] for k in dg["rows"] if k.startswith("mu[")]))
    mu, psi2, muD = (out[k].reshape(-1, out[k].shape[-1]) for k in ("mu", "psi2", "muD"))
    _, p_dem, _ = J.exact_count(mu, np.sqrt(psi2), muD, I2["states"], I2["Dstate"], I2["ev"])
    res = {"tag": tag, "wall_min": (time.time() - t0) / 60, "remedies": used, "diag_pass": bool(dg["passes"]),
           "median_bulk_ess_mu": ess, "peak_gb": peak_gb(), "diag": {k: v for k, v in dg.items() if k != "rows"}}
    save_json(OUT / f"{tag}.json", res)
    save_npz(f, mu=mu, psi2=psi2, muD=muD, p_dem=p_dem, ess=np.asarray(ess))
    log(f"{tag}: end; wall {res['wall_min']:.1f} min; diagnostics {'pass' if res['diag_pass'] else 'FAIL'}; "
        f"remedies used {len(used) - 1}; median ESS of the means {ess:.0f}; peak {res['peak_gb']:.2f} GB")
    if not res["diag_pass"]:
        sys.exit(1)


def path_run(tag, T, base_file, which, seed):
    """One run of a scenario's path from one set of the baseline's draws."""
    f = OUT / f"{tag}.json"
    if f.exists():
        log(f"{tag}: already done"); return
    t0 = time.time()
    log(f"{tag}: start")
    b = np.load(base_file)
    X0 = b["xA"] if which == "A" else b["xB"]
    eps, minv, med = float(np.min(b["step"])), np.asarray(b["minv"]).mean(0), float(b["med"])
    T.compile()
    X, w, rec = run_path(T, X0, seed, eps, minv, med)
    ans = answer(T, X, w)
    res = {"tag": tag, "set": which, "seed": seed, "wall_min": (time.time() - t0) / 60, "peak_gb": peak_gb(),
           "step_size": eps, "median_leapfrog": med, "record": rec,
           "answer": {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in ans.items()},
           "ess_min": float(min(rec["ess"])), "khat_max": float(max(rec["khat"])), "refreshes": len(rec["refreshes"])}
    save_json(f, res)
    acc = [m["acceptance"] for r in rec["refreshes"] for m in r["moves"]]
    log(f"{tag}: end; wall {res['wall_min']:.1f} min; refresh events {len(rec['refreshes'])}; acceptance "
        f"{np.round(acc, 2).tolist() if acc else '-'}; smallest ESS {res['ess_min']:.0f}; final ESS "
        f"{ans['ess_final']:.0f}; largest k-hat {res['khat_max']:.2f}; peak {res['peak_gb']:.2f} GB")


def end_check(tag, refit_tag, run_tags, I2):
    """The amended check (2026-11-30) at one end point, from the stored refit and runs."""
    f = OUT / f"{tag}.json"
    if f.exists():
        r = json.loads(f.read_text())
        log(f"{tag}: already done ({'PASS' if r['passes'] else 'FAIL'})")
        return r["passes"]
    z = np.load(OUT / f"{refit_tag}.npz")
    ref = {"mu": z["mu"], "psi2": z["psi2"], "muD": z["muD"], "p_dem": z["p_dem"], "ess": float(z["ess"]),
           "Dstate": I2["Dstate"]}
    runs = [json.loads((OUT / f"{t}.json").read_text()) for t in run_tags]
    ans = [{k: (np.asarray(v) if isinstance(v, list) else v) for k, v in r["answer"].items()} for r in runs]
    res = check(ans[0], ans[1], ref, [k for r in runs for k in r["record"]["khat"]],
                [k for r in runs for k in r["record"]["khat_cumulative"]])
    rf = json.loads((OUT / f"{refit_tag}.json").read_text())
    res.update(tag=tag, time_tool_min=sum(r["wall_min"] for r in runs), time_refit_min=rf["wall_min"],
               runs={r["tag"]: {k: r[k] for k in ("ess_min", "khat_max", "refreshes", "wall_min", "peak_gb")} for r in runs})
    save_json(f, res)
    pr = res["probs"]
    log(f"{tag}: centres F {res['centres']['F']:.2f} (k {res['centres']['k']}, nu {res['centres']['nu']:.0f}) p "
        f"{res['centres']['p']:.4f}; probabilities p {(pr['p'] if pr else float('nan')):.4f} "
        f"({pr['contests'] if pr else 0} contests); P(270) t {res['p270']['t']:.2f} p {res['p270']['p']:.4f}"
        f"{' (guarded: |diff| ' + format(abs(res['p270']['tool'] - res['p270']['refit']), '.1e') + ')' if res['p270']['guarded'] else ''}; "
        f"largest k-hat {res['khat_max']:.2f} (cumulative {res['khat_cumulative_max']:.2f}); {'PASS' if res['passes'] else 'FAIL'}")
    return res["passes"]


# ------------------------------------------------------------------------------------------------ unit checks (made-up)
class ToyTarget(Target):
    """A posterior N(m, s2) on each of D coordinates, times a tempered g that adds or drops normal observations of the
    first coordinate. For the sampler's own checks."""

    def __init__(self, m, s2, D=2, add=(), drop=(), v=0.25):
        jax, jnp, *_ = J._jax()
        self.jax, self.jnp, self.D = jax, jnp, D
        self.m, self.s2, self.add, self.drop, self.v = m, s2, np.asarray(add, float), np.asarray(drop, float), v

    def logg(self, x, u):
        jnp = self.jnp
        lp = lambda y: jnp.sum(_normal_logpdf(y, x[0], self.v, jnp))
        return u * ((lp(self.add) if len(self.add) else 0.0) - (lp(self.drop) if len(self.drop) else 0.0))

    def U(self, x, u):
        return 0.5 * self.jnp.sum((x - self.m) ** 2 / self.s2) - self.logg(x, u)

    def forecast(self, x):
        return x


def _post_normal(m, s2, ys, v):
    prec = 1.0 / s2 + len(ys) / v
    return (m / s2 + np.sum(ys) / v) / prec, 1.0 / prec


def unit():
    """The unit checks of the entry's step 1, on made-up data. Pass or fail lines; writes unit.json."""
    f = OUT / "unit.json"
    if f.exists():
        r = json.loads(f.read_text())
        log(f"unit: already done ({r['passed']} of {r['n']})")
        if r["passed"] < r["n"]:
            sys.exit(1)
        return
    t0 = time.time()
    log("unit: start")
    jax, jnp, *_ = J._jax()
    lines = []

    def report(name, ok):
        lines.append((name, bool(ok)))
        log(f"  {'pass' if ok else 'FAIL'}  {name}")

    # 1. a new firm's integrated likelihood
    from scipy import integrate
    rng = np.random.default_rng(1)
    worst = 0.0
    for m_ in (1, 2, 5):
        e = rng.normal(0, 4, m_); v = rng.uniform(5, 20, m_); sh = 2.0
        f_ = float(new_firm_loglik(jnp.asarray(e), jnp.asarray(v), sh, jnp))
        mvn = stats.multivariate_normal(np.zeros(m_), np.diag(v) + sh ** 2 * np.ones((m_, m_))).logpdf(e)
        dens = lambda h: np.exp(np.sum(stats.norm.logpdf(e - h, 0, np.sqrt(v))) + stats.norm.logpdf(h, 0, sh))
        brute = math.log(integrate.quad(dens, -60, 60, epsabs=0, epsrel=1e-12, limit=400)[0])
        worst = max(worst, abs(f_ - mvn), abs(f_ - brute))
    report(f"a new firm's integrated likelihood equals the joint normal with covariance diag(v) + sigma_h^2 11' and a "
           f"brute-force integral over h, for 1, 2 and 5 polls (largest gap {worst:.1e})", worst < 1e-8)
    # 2. the toy sampler: adding an observation, and fading one out with L^(-u)
    toyX = lambda m, s2, seed: m + np.sqrt(s2) * np.random.default_rng(seed).normal(size=(R_DRAWS, 2))
    T = ToyTarget(0.0, 1.0, add=[2.5]).compile()
    X, w, rec = run_path(T, toyX(0.0, 1.0, 5), 1, 0.5, np.ones(2), 8)
    m_, v_ = _post_normal(0.0, 1.0, [2.5], 0.25)
    mean, var = float(w @ X[:, 0]), float(w @ (X[:, 0] - w @ X[:, 0]) ** 2)
    report(f"toy, an observation added (posterior N({m_:.2f}, {v_:.2f})): the path ends at mean {mean:.3f}, variance "
           f"{var:.3f}, with {len(rec['refreshes'])} refresh events", abs(mean - m_) < 0.08 and abs(var / v_ - 1) < 0.25
           and len(rec["refreshes"]) > 0)
    m0, v0 = _post_normal(0.0, 1.0, [1.0], 0.25)
    T = ToyTarget(m0, v0, drop=[1.0]).compile()                  # the baseline holds L_j; g = L_j^(-u)
    X, w, rec = run_path(T, toyX(m0, v0, 6), 2, 0.5, np.ones(2), 8)
    mean, var = float(w @ X[:, 0]), float(w @ (X[:, 0] - w @ X[:, 0]) ** 2)
    report(f"toy, a poll faded out with L_j^(-u) from the posterior holding it (N({m0:.2f}, {v0:.2f})): the path ends "
           f"at mean {mean:.3f}, variance {var:.3f}, against the posterior without it, N(0, 1)",
           abs(mean) < 0.12 and abs(var - 1) < 0.25)
    # 3. two runs from the same draws on a path that never resamples come out identical
    T = ToyTarget(0.0, 1.0, add=[0.3], v=400.0).compile()
    X0 = toyX(0.0, 1.0, 7)
    a, wa, ra = run_path(T, X0, 1, 0.5, np.ones(2), 8)
    b, wb, rb = run_path(T, X0, 2, 0.5, np.ones(2), 8)
    report(f"two runs from the same draws with different seeds, on a path that never resamples (smallest ESS "
           f"{min(ra['ess']):.0f}), come out identical: so the check runs from two independent sets of draws",
           not ra["refreshes"] and np.array_equal(a, b) and np.array_equal(wa, wb))
    # 4. systematic resampling keeps the weights' expectation
    w0 = np.random.default_rng(8).dirichlet(np.ones(50) * 0.5)
    reps = 20000
    cnt = np.zeros(50)
    rr = np.random.default_rng(9)
    for _ in range(reps):
        cnt += np.bincount(systematic(w0, rr), minlength=50)
    sd = np.sqrt(50 * w0 * (1 - w0) / reps)
    zmax = float(np.max(np.abs(cnt / reps - 50 * w0) / np.maximum(sd, 1e-12)))
    report(f"systematic resampling: the mean count of each of 50 draws over {reps:,} resamplings equals R w (largest "
           f"gap {zmax:.2f} multinomial standard errors)", zmax < 5)
    # 5. the scenario's rows read the model's own poll moments; the flat round trip; the pool unchanged by no change
    I = J.recovery_design(fade=True)
    obs, _ = J.simulate(I, np.random.default_rng(4242))
    I = dict(I, obs=obs)
    T = Target(I)
    from numpyro.infer.util import initialize_model
    z0 = initialize_model(jax.random.PRNGKey(5), T.model, model_args=(T.data,)).param_info.z
    x0 = T.ravel(z0)
    p = T.constrained(x0)
    C = J.core(p, T.st, T.data, jnp)
    mu_s, sd_s, mu_n, sd_n = J.poll_moments(p, C, T.st, T.data, jnp)
    R_ = rows_arrays(I, np.arange(len(I["polls"])))
    mu, var = rows_moments(p, C, T.st, T.data, R_, jnp)
    sm = I["S_mask"]
    gap = max(float(np.abs(np.asarray(mu)[sm] - np.asarray(mu_s)).max()), float(np.abs(np.asarray(mu)[~sm] - np.asarray(mu_n)).max()),
              float(np.abs(np.sqrt(np.asarray(var))[sm] - np.asarray(sd_s)).max()),
              float(np.abs(np.sqrt(np.asarray(var))[~sm] - np.asarray(sd_n)).max()))
    report(f"the tool's poll rows give the model's own poll moments (state, district and national polls; largest gap "
           f"{gap:.1e})", gap < 1e-10)
    cons = {k: np.asarray(p[k]) for k in T.keys}
    back = T.constrained(jnp.asarray(T.unconstrain(cons)))
    rt = max(float(np.abs(np.asarray(back[k]) - cons[k]).max()) for k in T.keys)
    report(f"the flat unconstrained point gives back the constrained draw (largest gap {rt:.1e})", rt < 1e-8)
    I2 = extend_inputs(I)
    report("the pool extended by nothing is the baseline's pool, by value", J._same_inputs(I, I2)
           and np.array_equal(I["i0"], I2["i0"]) and np.array_equal(I["dk"], I2["dk"]))
    n = sum(ok for _, ok in lines)
    res = {"lines": lines, "passed": n, "n": len(lines), "wall_min": (time.time() - t0) / 60, "peak_gb": peak_gb()}
    save_json(f, res)
    log(f"unit: end; {n} of {len(lines)} pass; wall {res['wall_min']:.1f} min; peak {res['peak_gb']:.2f} GB")
    if n < len(lines):
        sys.exit(1)


# ------------------------------------------------------------------------------------------------ the made-up cases
MK = {"mk_base7": {"d": 7, "obs_seed": 4242, "seed": 11}, "mk_base100": {"d": 100, "obs_seed": 4243, "seed": 12}}


def mk_inputs(base):
    spec = MK[base]
    I = J.recovery_design(fade=True, d=spec["d"])
    obs, _ = J.simulate(I, np.random.default_rng(spec["obs_seed"]))
    return dict(I, obs=obs)


def mk_row(I, s, day, y, n, firm, pkey, tag):
    e = I["E"] - 1
    tt = I["tk"][e]
    j0 = int(np.searchsorted(tt, day, side="right") - 1)
    j0 = min(max(j0, 0), len(tt) - 2)
    f = (day - tt[j0]) / (tt[j0 + 1] - tt[j0])
    return (e, 0, int(s), -1, float(day), float(y), float(n), 0, int(firm), 0, j0, f, f"madeup-{tag}", pkey)


def mk_rows(rows):
    return pd.DataFrame(rows, columns=["e", "kind", "s", "j", "day", "y", "n", "pop", "firm", "sg", "j0", "f",
                                       "poll_id", "pkey"])


def mk_case(name):
    """The made-up scenarios: (base, scenario, I2, refit cfg)."""
    base = "mk_base100" if name.startswith("mk_vf") else "mk_base7"
    I = mk_inputs(base)
    P = I["polls"]
    y = I["obs"]["y"]
    e = I["E"] - 1
    cur = P[(P.e == e) & (P.kind == 0)]
    top = cur.s.value_counts().index.tolist()
    if name == "mk_beta":                        # scenario 1 as first defined (failed on k-hat; kept in the record)
        b0 = BETA_SHIFT * json.loads((OUT / f"{base}.json").read_text())["sigma_beta_median"]
        return base, Scenario(name, "beta", I, b0=b0), I, {"beta_mean": b0}
    if name == "mk_beta_d":                      # scenario 1 as amended (option d)
        return base, Scenario(name, "beta_sd", I, b0=BETA_SHIFT), I, {"beta_mean_sd": BETA_SHIFT}
    if name in ("mk_vf_half", "mk_vf_double"):
        c = VF_SCALES[0] if name == "mk_vf_half" else VF_SCALES[1]
        return base, Scenario(name, "vf", I, c=c), dict(I, Vf=I["Vf"] * c), None
    if name == "mk_poll":
        s = top[0]
        firm = int(cur[cur.s == s].firm.value_counts().index[0])
        add = mk_rows([mk_row(I, s, 8.0, float(y[cur.index[cur.s == s]].mean()) + 3.0, 1000, firm, "k", "poll")])
        sc, I2 = poll_scenario(name, I, add_rows=add)
        return base, sc, I2, None
    if name == "mk_polls":
        rows = []
        for s in top[:8]:
            last = cur[cur.s == s].sort_values("day").iloc[0]
            rows.append(mk_row(I, s, 7.5, float(y[last.name]), 800, int(last.firm), "k", f"polls-{s}"))
        sc, I2 = poll_scenario(name, I, add_rows=mk_rows(rows))
        return base, sc, I2, None
    if name == "mk_fade":
        s = top[0]
        firm = int(cur[cur.s == s].firm.value_counts().index[0])
        old = cur[(cur.s == s) & (cur.firm == firm)].sort_values("day").iloc[0]
        add = mk_rows([mk_row(I, s, 8.0, float(y[old.name]) + 2.0, float(old.n), firm, "k", "fade")])
        sc, I2 = poll_scenario(name, I, add_rows=add, drop_idx=[int(old.name)])
        return base, sc, I2, None
    if name == "mk_newfirm":
        rows = [mk_row(I, s, 8.0, float(y[cur.index[cur.s == s]].mean()), 800, -1, "madeup-new-firm", f"new-{s}")
                for s in top[:2]]
        sc, I2 = poll_scenario(name, I, add_rows=mk_rows(rows))
        return base, sc, I2, None
    raise KeyError(name)


MK_CASES = ["mk_beta", "mk_poll", "mk_polls", "mk_vf_half", "mk_vf_double", "mk_fade", "mk_newfirm"]
MK_CASES_AMENDED = ["mk_beta_d", "mk_poll", "mk_polls", "mk_vf_half", "mk_vf_double", "mk_fade", "mk_newfirm"]


# ------------------------------------------------------------------------------------------------ the real cells
BASES = {"base_2020_7": (2020, 7), "base_2016_7": (2016, 7), "base_2020_100": (2020, 100)}
REAL_CASES = ["s1_plus", "s1_minus", "s2_mi2016", "s3_tomorrow", "s4_half", "s4_double"]


def real_inputs(base):
    y, d = BASES[base]
    return J.inputs(y, d, fade=True)


def real_case(name):
    """The entry's four scenarios: (base, scenario, I2, refit cfg, note)."""
    q = J._sources()["q"]
    if name in ("s1_plus", "s1_minus"):          # as amended (2026-11-30): z_beta ~ N(+-0.75 u, 1)
        base = "base_2020_7"
        I = real_inputs(base)
        m = (1 if name == "s1_plus" else -1) * BETA_SHIFT
        return base, Scenario(name, "beta_sd", I, b0=m), I, {"beta_mean_sd": m}, {"m": m, "form": "option d"}
    if name in ("s4_half", "s4_double"):
        base = "base_2020_100"
        I = real_inputs(base)
        c = VF_SCALES[0] if name == "s4_half" else VF_SCALES[1]
        return base, Scenario(name, "vf", I, c=c), dict(I, Vf=I["Vf"] * c), None, {"c": c, "Vf": I["Vf"]}
    if name == "s2_mi2016":
        base = "base_2016_7"
        I = real_inputs(base)
        P = I["polls"]
        cur = P[(P.e == I["E"] - 1) & (P.kind == 0)]
        firm = int(cur.firm.value_counts().index[0])
        pid = P[P.firm == firm].poll_id.iloc[0]
        src = q[q.poll_id == pid].iloc[0]
        el = q[q.cycle == 2016].election.iloc[0]
        t = el - pd.Timedelta(days=7)
        end = t - pd.Timedelta(days=1)
        start = end - pd.Timedelta(days=2)
        x = pd.DataFrame([{"poll_id": "scenario-MI-2016", "cycle": 2016, "geo": "MI", "pollster": src.pollster,
                           "pop": "lv", "n": 1000.0, "partisan": np.nan, "start": start, "end": end,
                           "mid": (start + pd.Timedelta(days=1)).strftime("%Y-%m-%d"), "election": el, "m": MI_MARGIN,
                           "dte": int((el - end).days), "pkey": src.pkey, "sg": 0}])
        add = poll_rows(I, x, q)
        assert add.firm.iloc[0] == firm and add.day.iloc[0] == 9.0
        sc, I2 = poll_scenario(name, I, add_rows=add)
        return base, sc, I2, None, {"pollster": src.pollster, "pkey": src.pkey,
                                    "state_polls_of_firm": int((cur.firm == firm).sum()), "day": 9.0, "margin": MI_MARGIN}
    if name == "s3_tomorrow":
        base = "base_2020_7"
        I = real_inputs(base)
        el = q[q.cycle == 2020].election.iloc[0]
        t = el - pd.Timedelta(days=7)
        x0 = q[(q.cycle == 2020) & (q.end == t)]
        x = J.PN.thin(x0)
        add = poll_rows(I, x, q)
        sc, I2 = poll_scenario(name, I, add_rows=add)
        return base, sc, I2, None, {"ending_on_the_date": int(len(x0)), "after_thinning_among_themselves": int(len(x)),
                                    "new_firms": int((add.firm < 0).sum()), "days": [float(add.day.min()), float(add.day.max())],
                                    "kinds": add.kind.value_counts().to_dict()}
    raise KeyError(name)


def same_grid(I, I2):
    return (I["d"] == I2["d"] and I.get("fade") == I2.get("fade") and I["K"] == I2["K"]
            and all(np.array_equal(a, b) for a, b in zip(I["tk"], I2["tk"])))


# ------------------------------------------------------------------------------------------------ the steps
def steps():
    out = [("unit", lambda: unit())]
    for b in MK:
        out.append((b, lambda b=b: baseline(b, mk_inputs(b), MK[b]["seed"])))
    for c in MK_CASES + ["mk_beta_d"]:
        out += [(f"{c}_refit", lambda c=c: _refit_case(c, made_up=True)),
                (f"{c}_r1", lambda c=c: _run_case(c, "A", 1, made_up=True)),
                (f"{c}_r2", lambda c=c: _run_case(c, "B", 2, made_up=True))]
    for c in MK_CASES_AMENDED:
        out.append((f"{c}_check2", lambda c=c: _check_case(c, made_up=True, name=f"{c}_check2")))
    out.append(("mk_gate", gate_made_up))
    for b, (y, d) in BASES.items():
        import pres_joint_revision as RV
        out.append((b, lambda b=b, y=y, d=d: baseline(b, real_inputs(b), y * 1000 + d,
                                                      parity_ref=RV.FITS_JF / f"{y}_{d}_draws.npz")))
    for c in REAL_CASES:
        out.append((f"{c}_refit", lambda c=c: _refit_case(c)))
    for c in REAL_CASES:
        out += [(f"{c}_r1", lambda c=c: _run_case(c, "A", 1)), (f"{c}_r2", lambda c=c: _run_case(c, "B", 2))]
    for c in REAL_CASES:
        out.append((f"{c}_check", lambda c=c: _check_case(c)))
    return out


def _case(c, made_up):
    if made_up:
        base, sc, I2, cfg = mk_case(c)
        note = {}
    else:
        base, sc, I2, cfg, note = real_case(c)
    assert same_grid(sc.I, I2), "the refit's knots, d and fade are the baseline's"
    return base, sc, I2, cfg, note


def _refit_case(c, made_up=False):
    base, sc, I2, cfg, note = _case(c, made_up)
    seed = MK[base]["seed"] + 10 if made_up else int(I2["y"]) * 1000 + int(I2["d"])
    if note:
        save_json(OUT / f"{c}_note.json", note)
    refit(f"{c}_refit", I2, seed, cfg=cfg)


def _run_case(c, which, seed, made_up=False):
    base, sc, I2, cfg, note = _case(c, made_up)
    T = Target(sc.I, scenario=sc)
    path_run(f"{c}_r{1 if which == 'A' else 2}", T, OUT / f"{base}.npz", which, seed)


def _check_case(c, made_up=False, name=None):
    """The amended check. Made-up end points are all checked before the gate decides; a real one's failure is a
    result, recorded, and the work goes on."""
    base, sc, I2, cfg, note = _case(c, made_up)
    end_check(name or f"{c}_check", f"{c}_refit", [f"{c}_r1", f"{c}_r2"], I2)


def gate_made_up():
    """Every made-up end point under the amended rules (2026-11-30); mk_beta, scenario 1 as first defined, is kept
    in the record (failed on k-hat) and is not part of the gate."""
    res = {c: json.loads((OUT / f"{c}_check2.json").read_text())["passes"] for c in MK_CASES_AMENDED}
    log(f"made-up gate (amended rules): {sum(res.values())} of {len(res)} made-up end points pass: {res}")
    if not all(res.values()):
        sys.exit(1)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    allsteps = dict(steps())
    if sys.argv[1] == "list":
        print("\n".join(allsteps)); return
    if sys.argv[1] == "script":
        py = Path(sys.executable).as_posix()
        lines = ["#!/bin/bash", "# EC-10's scenario tool: every step in order, one process at a time; a finished step is",
                 "# skipped (each writes its own output by a rename). Stops at the first failure.", "set -eo pipefail",
                 f'P="{py}"']
        for s in allsteps:
            lines.append(f'"$P" -u src/model/pres_joint_scenario.py step {s} 2>&1 | '
                         '{ grep -v "draws [0-9]*/[0-9]* per chain\\|Warning" || true; }')
        lines.append('echo "=== all steps done"')
        (OUT / "run_all.sh").write_text("\n".join(lines) + "\n")
        print("written: ci_out/ec10/scenario/run_all.sh"); return
    if sys.argv[1] == "step":
        allsteps[sys.argv[2]]()


if __name__ == "__main__":
    main()
