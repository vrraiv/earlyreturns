"""EC-10's toolchain, checked before any design: JAX on the CPU, NumPyro's sampler, ArviZ's diagnostics, and the
log density with its gradient that the meta-posterior's rejuvenation step needs (Han, Gelman and Vehtari,
arXiv 2510.19133). Toy data only; nothing from the project is read.

  python src/model/ec10_smoke.py

The model is the eight-schools example in its non-centred form:

  mu ~ N(0, 5),  tau ~ HalfCauchy(5),  theta_j = mu + tau * z_j,  z_j ~ N(0, 1),  y_j ~ N(theta_j, sigma_j)
"""
import os
import sys
import time

CHAINS = 4
# Chains run in parallel on the CPU only if JAX is told about the devices before it is imported.
os.environ.setdefault("XLA_FLAGS", f"--xla_force_host_platform_device_count={CHAINS}")
os.environ.setdefault("JAX_PLATFORMS", "cpu")

import jax  # noqa: E402
import jax.numpy as jnp  # noqa: E402
import numpy as np  # noqa: E402
import numpyro  # noqa: E402
import numpyro.distributions as dist  # noqa: E402
from numpyro.infer import MCMC, NUTS  # noqa: E402
from numpyro.infer.util import initialize_model  # noqa: E402
import arviz as az  # noqa: E402

jax.config.update("jax_enable_x64", True)   # double precision, as Stan uses

Y = np.array([28.0, 8.0, -3.0, 7.0, -1.0, 1.0, 18.0, 12.0])
SIGMA = np.array([15.0, 10.0, 16.0, 11.0, 9.0, 11.0, 10.0, 18.0])


def model(sigma, y=None):
    mu = numpyro.sample("mu", dist.Normal(0.0, 5.0))
    tau = numpyro.sample("tau", dist.HalfCauchy(5.0))
    with numpyro.plate("school", len(sigma)):
        z = numpyro.sample("z", dist.Normal(0.0, 1.0))
        theta = numpyro.deterministic("theta", mu + tau * z)
        numpyro.sample("y", dist.Normal(theta, sigma), obs=y)


def main():
    ok = []

    def report(name, cond):
        ok.append(bool(cond))
        print(("PASS  " if cond else "FAIL  ") + name, flush=True)

    devs = jax.devices()
    report(f"JAX runs on the CPU with {CHAINS} devices for parallel chains (found {len(devs)}: {devs[0].platform})",
           all(d.platform == "cpu" for d in devs) and len(devs) == CHAINS)
    report("double precision is on", jnp.zeros(1).dtype == jnp.float64)

    # 1. the gradient of a known function
    g = jax.grad(lambda x: jnp.sum(jnp.sin(x) * x))(jnp.arange(3.0))
    x = np.arange(3.0)
    report("jax.grad gives the analytic gradient of sum(x sin x)", np.allclose(g, np.sin(x) + x * np.cos(x), atol=1e-12))

    # 2. the sampler
    t0 = time.time()
    mcmc = MCMC(NUTS(model, target_accept_prob=0.9), num_warmup=1000, num_samples=1000, num_chains=CHAINS,
                chain_method="parallel", progress_bar=False)
    mcmc.run(jax.random.PRNGKey(2028), sigma=SIGMA, y=Y)
    secs = time.time() - t0
    idata = az.from_numpyro(mcmc)
    summ = az.summary(idata, var_names=["mu", "tau", "theta"])
    print(summ.to_string(), flush=True)
    div = int(mcmc.get_extra_fields()["diverging"].sum())
    rhat, ess = float(summ["r_hat"].max()), float(summ["ess_bulk"].min())
    report(f"NUTS, {CHAINS} chains of 1,000 in parallel: largest R-hat {rhat:.3f} (at most 1.01)", rhat <= 1.01)
    report(f"smallest bulk effective sample size {ess:.0f} (at least 400)", ess >= 400)
    report(f"divergent transitions: {div} (at most 1% of draws)", div <= 0.01 * CHAINS * 1000)
    mu_mean = float(idata.posterior["mu"].mean())
    report(f"the posterior mean of mu, {mu_mean:.2f}, is near the textbook 4.4 (within 0.5)", abs(mu_mean - 4.4) < 0.5)
    print(f"  sampling took {secs:.1f} s, compilation included", flush=True)

    # 3. the log density and its gradient on the unconstrained scale (what BridgeStan would have given)
    info = initialize_model(jax.random.PRNGKey(0), model, model_args=(SIGMA,), model_kwargs={"y": Y})
    pe = info.potential_fn                                    # minus the log density, unconstrained
    p0 = info.param_info.z
    val, grad = jax.value_and_grad(pe)(p0)
    eps = 1e-6
    k = "mu"
    num = (pe({**p0, k: p0[k] + eps}) - pe({**p0, k: p0[k] - eps})) / (2 * eps)
    report("the log density's gradient matches a finite difference (in mu)", abs(float(grad[k]) - float(num)) < 1e-6)
    report("the log density is finite at the initial point", bool(np.isfinite(float(val))))

    print(f"{sum(ok)} of {len(ok)} checks pass; jax {jax.__version__}, numpyro {numpyro.__version__}, arviz {az.__version__}")
    return all(ok)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
