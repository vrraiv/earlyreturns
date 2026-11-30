"""EC-10: the revision round (ELECTORAL_COLLEGE.md, section 23, "the revision round, pre-registration").

JF is J with the fundamentals faded: pres_joint.inputs(..., fade=True), whose variance is V_F(d) 150 / min(d, 150)
for d >= 1, with no reading on election day. Nothing else changes. This module holds the round's fitting plan, its
outputs and its scoring; pres_joint.py holds the model and JF's checks (checks_fade).

  fits        JF: the run's 18 cells. J again at 7 days, 2008 to 2020. At 7 days both keep LONG_SAMPLES draws a
              chain after the registered 1,000 warm-up; every other cell the registered 2,000. Seeds y * 1000 + d.
              J's long fits must begin with the run's own 2,000 draws by value, or the fit stops before it is stored.
  the rule    loss_d(M) = mean over the date's elections of the primary score (23.6) with M's own probabilities;
              range_d(M) = max_k - min_k of that mean recomputed from chain k alone (chain k of every election);
              g_d = loss_d(J) - loss_d(JF),  noise_d = range_d(J) + range_d(JF).
              JF meets 2024 if g_d >= -noise_d at 7 days (2008 to 2020), 100 and 60 days (2012 to 2020); else J.
              At 7 days J's loss and range come from its long fits; at 100 and 60 days from the run's.
  the flag    any of section 16's six for JF at 7 days: the version goes to the user before it is fixed.
  reported    everything the run reported, for JF beside J and beside the assembled model; JF against the assembled
              model's gates and guardrail is a second look, labelled so, and no verdict.

Run:  python src/model/pres_joint_revision.py parity    (J with the switch off, refitted once at 2008/7 with the
                                                      registered settings; its draws against the run's, by value;
                                                      no score is read)
      python src/model/pres_joint_revision.py prefix    (made-up data: a fit of LONG_SAMPLES draws a chain begins
                                                      with a 2,000-draw fit's draws; time and peak memory)
      python src/model/pres_joint_revision.py cost      (made-up data on 2008's 7-day design: one fit of LONG_SAMPLES
                                                      draws a chain; time and peak memory)
      python src/model/pres_joint_revision.py plan      (the fitting plan and its time; writes the runner; fits nothing)
      python src/model/pres_joint_revision.py fit <JF|J7> <y> <d>    (one fit of the round; refused unless
                                                      EC10_REVISION=1, which the user's go-ahead sets)
      python src/model/pres_joint_revision.py outputs   (after the fits: JF's two outputs files, J's long 7-day file)
      python src/model/pres_joint_revision.py checks    (the round's scoring on planted values and files)
      python src/model/pres_joint_revision.py run       (the round's one scoring run; refused until every fit passes)
      python src/model/pres_joint_revision.py dry_run   (the round's scoring on a planted world; writes only under
                                                      ci_out/ec10/dryrun_revision)

Nothing here prints a forecast, a margin or a probability of a real election before the run. 2024 is never read.
"""
import ctypes
import json
import math
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "collect"))
import pres_joint as J  # noqa: E402  (sets the JAX environment before NumPy's first use)
import numpy as np  # noqa: E402
from common import ROOT  # noqa: E402

CI = J.CI / "revision"
FITS_JF = J.CI / "fits_jf"
FITS_J7 = J.CI / "fits_j7long"
OUT = ROOT / "data" / "processed"
OUT_JF_ASOF = OUT / "pres_joint_fade_asof.json"
OUT_JF_DAY0 = OUT / "pres_joint_fade_day0.json"
OUT_J7 = OUT / "pres_joint_long7.json"
SCORE_JF_A = "pres_joint_fade_score.json"            # JF against the assembled model: a second look
SCORE_ROUND = OUT / "pres_joint_revision.json"
LONG_DAY = 7
LONG_SAMPLES = 8000
PREFIX = J.SAMPLES                                    # 2,000: the run's draws a chain
SCORED = (2008, 2012, 2016, 2020)
JF_CELLS = list(J.CELLS)
J7_CELLS = [(y, LONG_DAY) for y in SCORED]
GATE = "EC10_REVISION"
# the run's files and the assembled model's: the round must leave every one byte for byte as committed
PROTECTED = ["data/processed/" + f for f in (
    "pres_joint_asof.json", "pres_joint_day0.json", "pres_joint_score.json", "pres_backtest_pres_joint_asof.json",
    "pres_backtest_pres_joint_asof_contests.csv", "pres_joint_diag.json", "pres_sim_asof.json", "pres_day0.json",
    "pres_backtest.json", "pres_day0_backtest.json", "pres_sim.json", "pres_fund_blend.json")]


def samples_for(d):
    return LONG_SAMPLES if d == LONG_DAY else J.SAMPLES


def protected_unchanged():
    """Every protected file is tracked and equal to the committed one (git diff on the working tree)."""
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", *PROTECTED], cwd=ROOT, capture_output=True).returncode == 0
    clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *PROTECTED], cwd=ROOT).returncode == 0
    return tracked and clean


# ------------------------------------------------------------------------------------------------ peak memory (Windows)
def peak_memory_gb():
    """This process's peak working set, in GB (Windows: GetProcessMemoryInfo); None elsewhere."""
    if os.name != "nt":
        return None

    class PMC(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t)]
    c = PMC()
    c.cb = ctypes.sizeof(PMC)
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p            # a 64-bit pseudo-handle, not a 32-bit int
    f = k32.K32GetProcessMemoryInfo
    f.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
    ok = f(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.PeakWorkingSetSize / 1e9 if ok else None


# ------------------------------------------------------------------------------------------------ the parity refit
def parity():
    """The one real refit allowed before the user's word: J with the switch off at 2008/7, the registered settings
    and seed, against the run's stored draws (ci_out/ec10/fits). No score is read; only the parity and diagnostics
    are printed."""
    import pres_joint_diag as D
    y, d = 2008, 7
    CI.mkdir(parents=True, exist_ok=True)
    I = J.inputs(y, d)
    assert not I["fade"]
    out = J.fit(I, seed=y * 1000 + d, log=CI / f"parity_{y}_{d}.log", pit=True)
    z = np.load(J.FITS / f"{y}_{d}_draws.npz")
    res = D.parity_draws(out, z, I["Dstate"])
    mon = max(float(np.abs(out["draws"][k] - z[f"draw_{k}"]).max()) for k in out["draws"])
    res.update(monitored_max_abs_gap=mon, wall_min=out["wall_min"], diagnostics_pass=bool(out["diag"]["passes"]),
               sampler=out["sampler"], commit=J._commit())
    (CI / f"parity_{y}_{d}.json").write_text(json.dumps(res, indent=1, default=float))
    print(f"{y}/{d}, J with the switch off: parity {res['result']} (largest gap {res['max_abs_gap']:.1e}; monitored "
          f"draws {mon:.1e}); diagnostics {'pass' if res['diagnostics_pass'] else 'FAIL'}; wall {out['wall_min']:.1f} min")
    print(f"written: ci_out/ec10/revision/parity_{y}_{d}.json")
    if res["result"] != "by value" or mon > D.PARITY_TOL:
        sys.exit(1)


# ------------------------------------------------------------------------------------------------ longer chains
def same_draws(a, b):
    """Two fits' kept draws, compared by value: the conditional means and variances, the monitored quantities and
    the sampler's own fields."""
    gaps = [float(np.abs(np.asarray(a[k]) - np.asarray(b[k])).max()) for k in ("mu", "psi2", "muD")]
    gaps += [float(np.abs(np.asarray(a["draws"][k]) - np.asarray(b["draws"][k])).max()) for k in a["draws"]]
    gaps += [float(np.abs(np.asarray(a["extra"][k], float) - np.asarray(b["extra"][k], float)).max()) for k in a["extra"]]
    return max(gaps)


def head(out, n):
    """A fit's first n draws a chain."""
    return {"mu": out["mu"][:, :n], "psi2": out["psi2"][:, :n], "muD": out["muD"][:, :n],
            "draws": {k: v[:, :n] for k, v in out["draws"].items()}, "extra": {k: v[:, :n] for k, v in out["extra"].items()}}


def stored(z):
    """A run's stored draws file in fit()'s shape (the sampler's own fields were not stored)."""
    return {"mu": z["mu"], "psi2": z["psi2"], "muD": z["muD"],
            "draws": {k[5:]: z[k] for k in z.files if k.startswith("draw_")}}


def prefix_check(y):
    """For J's long fit of (y, 7): its first PREFIX draws a chain must equal the run's stored draws by value, or the
    fit stops before anything is stored (fit_and_store's after_fit)."""
    import pres_joint_diag as D

    def check(out):
        z = stored(np.load(J.FITS / f"{y}_{LONG_DAY}_draws.npz"))
        h = head(out, PREFIX)
        gap = max(float(np.abs(h[k] - z[k]).max()) for k in ("mu", "psi2", "muD"))
        gap = max([gap] + [float(np.abs(h["draws"][k] - z["draws"][k]).max()) for k in z["draws"]])
        print(f"{y}/{LONG_DAY}: J's long fit against the run's draws, the first {PREFIX} a chain: largest gap {gap:.1e}",
              flush=True)
        if gap > D.PARITY_TOL:
            raise SystemExit(f"{y}/{LONG_DAY}: the long fit does not begin with the run's draws; nothing is stored")
    return check


def prefix():
    """Made-up data at 23.7's reduced size, JF (the fade on): one fit of 2,000 draws a chain and one of LONG_SAMPLES,
    the same seed and warm-up; the longer one's first 2,000 must equal the shorter one's by value. Prints the gap, the
    times and the peak memory."""
    CI.mkdir(parents=True, exist_ok=True)
    I = J.recovery_design(fade=True)
    obs, _ = J.simulate(I, np.random.default_rng(10_000))
    res = {}
    a = J.fit(I, obs, seed=3, samples=PREFIX, log=CI / "prefix_short.log")
    res["short"] = {"wall_min": a["wall_min"], "warmup_min": a["warmup_min"], "peak_gb": peak_memory_gb()}
    b = J.fit(I, obs, seed=3, samples=LONG_SAMPLES, log=CI / "prefix_long.log")
    res["long"] = {"wall_min": b["wall_min"], "warmup_min": b["warmup_min"], "peak_gb": peak_memory_gb()}
    gap = same_draws(a, head(b, PREFIX))
    res.update(gap=gap, passes=gap == 0.0, draws_long=int(b["mu"].shape[1]))
    (CI / "prefix.json").write_text(json.dumps(res, indent=1, default=float))
    print(f"  {'pass' if res['passes'] else 'FAIL'}  made-up data, reduced size, the fade on: a fit of {LONG_SAMPLES:,} "
          f"draws a chain begins with the {PREFIX:,}-draw fit's draws by value (conditional means and variances, "
          f"monitored quantities, sampler fields; largest gap {gap:.1e})")
    print(f"  times: {PREFIX:,} draws {a['wall_min']:.1f} min (warm-up {a['warmup_min']:.1f}); {LONG_SAMPLES:,} draws "
          f"{b['wall_min']:.1f} min (warm-up {b['warmup_min']:.1f}); peak memory {res['long']['peak_gb']}")
    print("written: ci_out/ec10/revision/prefix.json")
    if not res["passes"]:
        sys.exit(1)


def cost():
    """One made-up fit on 2008's 7-day design (every margin, result and reading drawn from JF; nothing real fitted) with
    LONG_SAMPLES draws a chain: wall time, warm-up and peak memory, beside the run's real 2008/7 fit."""
    CI.mkdir(parents=True, exist_ok=True)
    I = J.inputs(2008, LONG_DAY, fade=True)
    obs, _ = J.simulate(I, np.random.default_rng(2028))
    out = J.fit(I, obs, seed=2008 * 1000 + LONG_DAY, samples=LONG_SAMPLES, log=CI / "cost_2008_7.log")
    held = sum(np.asarray(v).nbytes for v in (out["mu"], out["psi2"], out["muD"])) / 1e9
    res = {"wall_min": out["wall_min"], "warmup_min": out["warmup_min"], "peak_gb": peak_memory_gb(),
           "kept_draws_gb": held, "diag_pass": bool(out["diag"]["passes"])}
    (CI / "cost_2008_7.json").write_text(json.dumps(res, indent=1, default=float))
    print(f"made-up fit on 2008's 7-day design, {LONG_SAMPLES:,} draws a chain: wall {out['wall_min']:.1f} min (warm-up "
          f"{out['warmup_min']:.1f}); peak memory {res['peak_gb']:.2f} GB; kept conditional draws {held:.3f} GB; "
          f"diagnostics {'pass' if res['diag_pass'] else 'FAIL'}")
    print("written: ci_out/ec10/revision/cost_2008_7.json")


# ------------------------------------------------------------------------------------------------ the fitting plan
def estimate(y, d, samples):
    """Minutes for one fit: the run's warm-up plus its sampling time scaled by the draws kept (the run's diag files)."""
    g = json.loads((J.FITS / f"{y}_{d}_diag.json").read_text())
    return g["warmup_min"] + (g["wall_min"] - g["warmup_min"]) * samples / J.SAMPLES


def plan_rows():
    rows = [("J7", y, d, LONG_SAMPLES) for (y, d) in J7_CELLS]
    rows += [("JF", y, d, samples_for(d)) for (y, d) in JF_CELLS]
    return rows


def plan():
    """The round's 22 fits, their settings and their estimated time; writes the runner (ci_out/ec10/revision/
    run_fits.sh), which is not started here."""
    CI.mkdir(parents=True, exist_ok=True)
    rows = plan_rows()
    tot = 0.0
    print(f"{'model':5} {'cell':9} {'warm-up':>7} {'draws':>6} {'seed':>8} {'est. min':>8}")
    for m, y, d, n in rows:
        e = estimate(y, d, n)
        tot += e
        print(f"{m:5} {y}/{d:<4} {J.WARMUP:>7} {n:>6} {y * 1000 + d:>8} {e:>8.1f}")
    longest = max(estimate(y, d, n) for _, y, d, n in rows)
    print(f"22 fits, about {tot / 60:.1f} hours one at a time; the longest about {longest:.0f} min (23.4's budget: "
          f"{J.BUDGET_MIN:.0f} min a fit)")
    py = Path(sys.executable).as_posix()
    lines = ["#!/bin/bash", "# EC-10's revision round: the 22 fits, one at a time; a finished fit is skipped (resumable).",
             "# Prepared, not started: it runs only after the user's go-ahead, which sets the gate below.",
             "# It stops at the first fit that exits with an error (pipefail: the filter does not hide the fit's status).",
             "set -eo pipefail", f"export {GATE}=1", f'P="{py}"']
    for m, y, d, n in rows:
        lines.append(f'echo "=== {m} {y} {d} ($(date +%H:%M:%S))"')
        lines.append(f'"$P" -u src/model/pres_joint_revision.py fit {m} {y} {d} 2>&1 | {{ grep -v "draws [0-9]*/[0-9]* per chain" || true; }}')
    lines.append('echo "=== all fits attempted ($(date +%H:%M:%S))"')
    (CI / "run_fits.sh").write_text("\n".join(lines) + "\n")
    print("written: ci_out/ec10/revision/run_fits.sh (not started)")


def fit_cmd():
    """`fit <JF|J7> <y> <d>`: one fit of the round, stored under ci_out/ec10/fits_jf or fits_j7long."""
    m, y, d = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    assert os.environ.get(GATE) == "1", f"the round's fits wait for the user's go-ahead ({GATE}=1)"
    kw = {"warmup": J.WARMUP, "samples": samples_for(d), "target_accept": J.TARGET_ACCEPT}
    if m == "JF":
        assert (y, d) in JF_CELLS, f"{y}/{d} is not one of JF's 18 cells"
        J.fit_and_store(y, d, FITS_JF, False, kw, fade=True)
    elif m == "J7":
        assert (y, d) in J7_CELLS, f"{y}/{d} is not one of J's long 7-day cells"
        J.fit_and_store(y, d, FITS_J7, False, kw, fade=False, after_fit=prefix_check(y))
    else:
        raise SystemExit("model is JF or J7")


def outputs():
    """After all 22 fits pass: JF's two outputs files and J's long 7-day file. The run's files are not touched."""
    assert protected_unchanged()
    J.write_outputs(fits=FITS_JF, cells=J.SCORED_ASOF + J.SCORED_DAY0, out_asof=OUT_JF_ASOF, out_day0=OUT_JF_DAY0)
    J.write_outputs(fits=FITS_J7, cells=J7_CELLS, out_asof=OUT_J7, out_day0=None)
    assert protected_unchanged(), "a protected file changed"


# ------------------------------------------------------------------------------------------------ the version rule
RULE_DATES = {7: SCORED, 100: (2012, 2016, 2020), 60: (2012, 2016, 2020)}


def pooled_loss(p_by_year, T, years):
    """The primary score of 23.6 (EV-weighted state win log loss, clipped at 1e-6), averaged over `years`."""
    import pres_state_odds_guard as G
    return float(np.mean([G.loss(p_by_year[y], T[y])[0] for y in years]))


def chain_range(chain_p, T, years):
    """range_d(M): the pooled loss recomputed from chain k alone (chain k of every election's fit), max - min."""
    n = min(len(chain_p[y]) for y in years)
    pooled = [pooled_loss({y: chain_p[y][k] for y in years}, T, years) for k in range(n)]
    return pooled, float(max(pooled) - min(pooled))


def version_rule(loss, rng):
    """loss[d][M], rng[d][M] for M in J, JF and d in 7, 100, 60. JF meets 2024 only if g_d >= -noise_d at all three."""
    rows = {}
    for d in RULE_DATES:
        g = loss[d]["J"] - loss[d]["JF"]
        noise = rng[d]["J"] + rng[d]["JF"]
        rows[d] = {"elections": list(RULE_DATES[d]), "loss_J": loss[d]["J"], "loss_JF": loss[d]["JF"], "g": g,
                   "range_J": rng[d]["J"], "range_JF": rng[d]["JF"], "noise": noise, "holds": bool(g >= -noise)}
    return {"by_date": rows, "meets_2024": "JF" if all(r["holds"] for r in rows.values()) else "J"}


def decide(rule, flags_7):
    """The rule's reading, held for the user if any of section 16's six fired for JF at 7 days."""
    fired = flags_7["which"] if flags_7["fired"] else []
    if fired:
        return {"outcome": "held for the user", "flags_fired_for_JF_at_7_days": fired,
                "rule_reads": rule["meets_2024"]}
    return {"outcome": rule["meets_2024"], "flags_fired_for_JF_at_7_days": [], "rule_reads": rule["meets_2024"]}


# ------------------------------------------------------------------------------------------------ reported, deciding nothing
def probs_from_file(cells, years, d, T):
    return {y: {c: cells[f"{y}/{d}"]["contests"][c]["p_model"] for c in T[y]["ev"]} for y in years}


def chain_probs(fits, y, d, Dstate, states):
    import pres_joint_score as PS
    z = np.load(fits / f"{y}_{d}_draws.npz")
    return [PS.j_probabilities_from_draws(z["mu"][k], z["psi2"][k], z["muD"][k], Dstate, states)
            for k in range(z["mu"].shape[0])]


def coverage(cells, T, years, d):
    """Results inside each contest's 80% and 50% ranges (all 56; and the competitive ones, the forecast's own
    simulated probability between 5% and 95%), and the 80% range's mean width, by election and pooled."""
    by, pool = {}, {"in80": [], "in50": [], "comp": [], "width": []}
    for y in years:
        cs = cells[f"{y}/{d}"]["contests"]
        in80, in50, comp, width = [], [], [], []
        for c, v in cs.items():
            r = T[y]["margin"][c]
            in80.append(v["q10"] <= r <= v["q90"]); in50.append(v["q25"] <= r <= v["q75"])
            width.append(v["q90"] - v["q10"])
            if 0.05 <= v["p_dem"] <= 0.95:
                comp.append(v["q10"] <= r <= v["q90"])
        by[int(y)] = {"in80": float(np.mean(in80)), "in50": float(np.mean(in50)), "width80": float(np.mean(width)),
                      "competitive_in80": float(np.mean(comp)) if comp else None, "competitive_n": len(comp)}
        pool["in80"] += in80; pool["in50"] += in50; pool["comp"] += comp; pool["width"] += width
    return {"by_election": by, "pooled": {"in80": float(np.mean(pool["in80"])), "in50": float(np.mean(pool["in50"])),
                                         "width80": float(np.mean(pool["width"])),
                                         "competitive_in80": float(np.mean(pool["comp"])) if pool["comp"] else None,
                                         "competitive_n": len(pool["comp"])}}


def fund_weight(sigma_beta, sigma_W, d, Vf):
    """w_F = (1 / V_F) / P, P = 1/20^2 + 1/(sigma_beta^2 + sigma_W^2 d) + 1/V_F, averaged over draws (the results
    entry's definition); 0 with no reading."""
    if Vf is None:
        return 0.0
    P = 1.0 / J.PRIOR_ALPHA ** 2 + 1.0 / (np.asarray(sigma_beta) ** 2 + np.asarray(sigma_W) ** 2 * d) + 1.0 / Vf
    return float(np.mean((1.0 / Vf) / P))


def weights_by_cell(fits_j, fits_jf, cells):
    """The fundamentals' weight in each cell: J's (the run), JF's (its own widened V_F) and the assembled model's
    faded weight (pres_fund_blend.json; 0 on election day)."""
    blend = json.loads((OUT / "pres_fund_blend.json").read_text())
    tab = J.FB.table()
    out = {}
    for (y, d) in cells:
        Vf = float(tab[str(y)][str(max(int(d), 7))]["Vf"])
        row = {}
        for m, fits, fade in (("J", fits_j, False), ("JF", fits_jf, True)):
            z = np.load(fits / f"{y}_{d}_draws.npz")
            row[m] = fund_weight(z["draw_sigma_beta"], z["draw_sigma_W"], d, J.fund_variance({"Vf": Vf, "fade": fade, "d": float(d)}))
        row["A"] = 0.0 if d == 0 else float(blend[str(y)][str(d)]["w_fund"])
        out[f"{y}/{d}"] = row
    return out


def section16_rows(bt):
    """Section 16's pooled rows and each cell's headline scores, from a pres_backtest output."""
    cells = {}
    for k, c in bt["cells"].items():
        cells[k] = {"rmse56": c["states"]["all56"]["rmse"], "wrong": c["states"]["all56"]["wrong"],
                    "logloss": c["states"]["all56"]["logloss"], "cover80": c["states"]["all56"]["cover80"],
                    "pv_error": c["popular_vote"]["error"], "count_error": c["count"]["error"],
                    "winner_logloss": c["winner"]["logloss"], "p_winner": c["winner"]["p_winner"]}
    return {"pooled": bt["pooled"], "cells": cells}


LABEL_SECOND = ("a second look at the same four elections: JF against the assembled model, after J was scored on them; "
                "its gates and guardrail are reported and are not a verdict")


def label_second_look(path):
    """Mark the second-look file as such in the file itself."""
    r = json.loads(path.read_text())
    t = r["decision_table"]
    t["second look, not a verdict"] = t.pop("registered verdict")
    gates, guard = r.pop("gates"), r.pop("guardrail")          # popped first, so the old keys are not copied below
    r = {"label": LABEL_SECOND, **r, "gates_second_look": gates, "guardrail_second_look": guard}
    path.write_text(json.dumps(r, indent=1, default=float))
    return r


REAL = {"fits_j": J.FITS, "fits_jf": FITS_JF, "fits_j7": FITS_J7, "asof_j": J.OUT_ASOF, "day0_j": J.OUT_DAY0,
        "asof_jf": OUT_JF_ASOF, "day0_jf": OUT_JF_DAY0, "j7": OUT_J7, "bt_j": OUT / "pres_backtest_pres_joint_asof.json",
        "out": OUT, "result": SCORE_ROUND, "dry": False}


def ready(w):
    for fits, cells in ((w["fits_jf"], JF_CELLS), (w["fits_j7"], J7_CELLS)):
        for (y, d) in cells:
            f = fits / f"{y}_{d}_diag.json"
            if not f.exists() or not json.loads(f.read_text()).get("passes"):
                return False
    return all(w[k].exists() for k in ("asof_jf", "day0_jf", "j7"))


def run(w=REAL):
    """The round's one scoring run: JF's second look against the assembled model (pres_joint_score.run on JF's
    files), the version rule, the flag, and what is reported beside. Refuses until all 22 fits pass and the outputs
    files exist; the protected files must be unchanged before and after."""
    import pres_joint_score as PS
    import pres_backtest as BT
    import pres_nowcast as PN
    assert ready(w), "the round's scoring waits for all 22 fits to pass and its outputs files to exist"
    if not w["dry"]:
        assert protected_unchanged(), "a protected file differs from the committed one"
    T, states = BT.load_truth()
    # 1. JF against the assembled model: the run's scoring on JF's files, a second look
    w_jf = {"fits": w["fits_jf"], "asof": w["asof_jf"], "day0": w["day0_jf"], "out": w["out"], "dry": w["dry"],
            "name": SCORE_JF_A}
    PS.run(w_jf)
    second = label_second_look(w["out"] / SCORE_JF_A)
    flags_jf = second["decision_table"]["section 16 flags"]
    # 2. the version rule
    asof_j, asof_jf, j7 = (json.loads(w[k].read_text()) for k in ("asof_j", "asof_jf", "j7"))
    Dst = dict.fromkeys(SCORED, J.inputs(2020, LONG_DAY)["Dstate"])     # the same five districts in every election
    loss, rng, detail = {}, {}, {}
    for d, years in RULE_DATES.items():
        src_j, fits_j = (j7, w["fits_j7"]) if d == LONG_DAY else (asof_j, w["fits_j"])
        pj, pf = probs_from_file(src_j, years, d, T), probs_from_file(asof_jf, years, d, T)
        cj = {y: chain_probs(fits_j, y, d, Dst[y], states) for y in years}
        cf = {y: chain_probs(w["fits_jf"], y, d, Dst[y], states) for y in years}
        (pool_j, r_j), (pool_f, r_f) = chain_range(cj, T, years), chain_range(cf, T, years)
        loss[d] = {"J": pooled_loss(pj, T, years), "JF": pooled_loss(pf, T, years)}
        rng[d] = {"J": r_j, "JF": r_f}
        detail[d] = {"J_source": "J's long fits" if d == LONG_DAY else "the run", "chains_J": pool_j, "chains_JF": pool_f,
                     "by_election": {int(y): {"J": pooled_loss(pj, T, [y]), "JF": pooled_loss(pf, T, [y])} for y in years}}
    rule = version_rule(loss, rng)
    outcome = decide(rule, flags_jf["at 7 days"])
    # J's longer fits beside the run's at 7 days (the same posterior, more draws)
    p_run = probs_from_file(asof_j, SCORED, LONG_DAY, T)
    c_run = {y: chain_probs(w["fits_j"], y, LONG_DAY, Dst[y], states) for y in SCORED}
    j_long = {"loss_run": pooled_loss(p_run, T, SCORED), "range_run": chain_range(c_run, T, SCORED)[1],
              "loss_long": loss[LONG_DAY]["J"], "range_long": rng[LONG_DAY]["J"]}
    # 3. reported, deciding nothing
    day0_j, day0_jf = (json.loads(w[k].read_text()) for k in ("day0_j", "day0_jf"))
    a_asof = json.loads((OUT / "pres_sim_asof.json").read_text())
    a_day0 = json.loads((OUT / "pres_day0.json").read_text())
    cov = {}
    for d in (100, 60, 30, 7, 0):
        years = [y for y in SCORED if f"{y}/{d}" in asof_jf or f"{y}/{d}" in day0_jf]
        files = {"J": day0_j if d == 0 else asof_j, "JF": day0_jf if d == 0 else asof_jf, "A": a_day0 if d == 0 else a_asof}
        cov[d] = {m: coverage(f, T, years, d) for m, f in files.items()}
    base = PS.Baseline()
    primary = {}
    for d in (100, 60, 30, 7):
        years = [y for y in SCORED if f"{y}/{d}" in asof_jf]
        pa = {y: base.probabilities(y, d) for y in years}
        pj = probs_from_file(j7 if d == LONG_DAY else asof_j, years, d, T)
        primary[d] = {"elections": years, "J": pooled_loss(pj, T, years), "JF": pooled_loss(probs_from_file(asof_jf, years, d, T), T, years),
                      "A": pooled_loss(pa, T, years), "J_source": "J's long fits" if d == LONG_DAY else "the run"}
    bt_jf_path = (w["out"] / f"pres_backtest_{w['asof_jf'].stem}.json")
    bt_j = json.loads(w["bt_j"].read_text()) if w["bt_j"].exists() else None
    if w["dry"]:
        cells_bt, df_bt = BT.score_file(asof_jf, T, states, PN.load(cycles=SCORED))
        bt_jf = json.loads(json.dumps({"cells": cells_bt, "pooled": BT.pooled(cells_bt, df_bt)}, default=float))
        if bt_j is None:
            cj_, dfj_ = BT.score_file(asof_j, T, states, PN.load(cycles=SCORED))
            bt_j = json.loads(json.dumps({"cells": cj_, "pooled": BT.pooled(cj_, dfj_)}, default=float))
    else:
        bt_jf = json.loads(bt_jf_path.read_text())
    q = PN.load(cycles=SCORED)
    cent = lambda a0, a: {y: {c: {d: (a0 if d == 0 else a)[f"{y}/{d}"]["contests"][c]["centre"] for d in PS.CALL_DATES[y]}
                              for c in list(states) + J.DISTRICTS} for y in SCORED}
    calls_jf_j = PS.early_calls(cent(day0_j, asof_j), cent(day0_jf, asof_jf), T, PS.call_groups(T, states, q))
    nu = {f"{y}/{d}": json.loads((w["fits_jf"] / f"{y}_{d}_diag.json").read_text()).get("nu_near_floor") for (y, d) in JF_CELLS}
    scales = {k: c["meta"].get("scales") for k, c in list(asof_jf.items()) + list(day0_jf.items())}
    res = {
        "decision": outcome, "version_rule": rule, "version_rule_detail": detail, "j_long_beside_run_7d": j_long,
        "reported_deciding_nothing": {
            "primary_by_date": primary,
            "section16_JF": section16_rows(bt_jf), "section16_J": section16_rows(bt_j),
            "flags_JF_by_date": flags_jf,
            "day0_against_B3": second["day0_against_B3"],
            "coverage": cov,
            "fundamentals_weight": weights_by_cell(w["fits_j"], w["fits_jf"], JF_CELLS),
            "early_calls_JF_against_J": {"note": "classes read with JF in J's place and J in the assembled model's",
                                         "result": calls_jf_j},
            "early_calls_JF_against_A": second["early_calls"],
            "scales_JF": scales, "nu_within_1_of_floor_JF": nu,
            "second_look_file": SCORE_JF_A,
        },
    }
    w["result"].write_text(json.dumps(res, indent=1, default=float))
    if not w["dry"]:
        assert protected_unchanged(), "a protected file changed during the round's scoring"
        print(json.dumps({"decision": outcome, "version_rule": rule}, indent=1, default=float))
        print(f"written: {w['result'].name}, {SCORE_JF_A}")
    return res


# ------------------------------------------------------------------------------------------------ checks (planted)
def checks():
    """The round's scoring and plan on planted values: pass or fail lines only."""
    import pres_backtest as BT
    import pres_state_odds_guard as G
    ok, skipped = [], []

    def report(name, passed):
        ok.append(bool(passed))
        print(f"  {'pass' if passed else 'FAIL'}  {name}", flush=True)

    T, states = BT.load_truth()
    # 1. the version rule on planted losses and ranges
    def planted(g7, g100, g60, n=0.002):
        L = {d: {"J": 0.25, "JF": 0.25 - g} for d, g in ((7, g7), (100, g100), (60, g60))}
        R = {d: {"J": n, "JF": n} for d in L}
        return version_rule(L, R)
    edge = planted(-2.0 ** -8, -2.0 ** -8, -2.0 ** -8, n=2.0 ** -9)     # g = -noise exactly (in binary) at every date
    report("the version rule: g_d = -noise_d at every date holds (not worse beyond noise), and JF meets 2024",
           edge["meets_2024"] == "JF" and all(r["holds"] for r in edge["by_date"].values()))
    one = planted(0.015, -0.0041, 0.0)
    ex = planted(0.015, -0.002, -0.002, n=0.003)               # the entry's example: noise 0.006, 0.002 worse at 60 passes
    bad = planted(0.015, -0.010, 0.0, n=0.003)                 # the entry's example: 0.010 worse at 100 fails
    report("the version rule: one date beyond its noise sends J (g_100 = -0.0041 against 0.0040); the entry's two "
           "examples (0.002 worse at 60 with noise 0.006 passes; 0.010 worse at 100 fails)",
           one["meets_2024"] == "J" and not one["by_date"][100]["holds"] and ex["meets_2024"] == "JF"
           and bad["meets_2024"] == "J")
    report("the rule's elections: 2008 to 2020 at 7 days, 2012 to 2020 at 100 and 60 days",
           edge["by_date"][7]["elections"] == list(SCORED) and edge["by_date"][100]["elections"] == [2012, 2016, 2020]
           and edge["by_date"][60]["elections"] == [2012, 2016, 2020])
    # 2. pooled loss and chain range on planted probabilities
    tr = {y: T[y] for y in SCORED}
    right = {y: {c: float(T[y]["margin"][c] > 0) for c in T[y]["ev"]} for y in SCORED}
    coin = {y: {c: 0.5 for c in T[y]["ev"]} for y in SCORED}
    l_r, l_c = pooled_loss(right, tr, SCORED), pooled_loss(coin, tr, SCORED)
    with2008 = dict(coin); with2008[2008] = {c: 1.0 - right[2008][c] for c in T[2008]["ev"]}
    report(f"pooled loss: certain and right about 0 ({l_r:.1e}), a coin log 2 ({l_c:.4f}); at 100 days a 2008 entry "
           f"left in the probabilities is not read", l_r < 1e-5 and abs(l_c - math.log(2)) < 1e-12
           and pooled_loss(with2008, tr, RULE_DATES[100]) == pooled_loss(coin, tr, RULE_DATES[100]))
    same = {y: [right[y]] * 4 for y in SCORED}
    diff = {y: [right[y], coin[y], right[y], right[y]] for y in SCORED}
    _, r0 = chain_range(same, tr, SCORED)
    _, r1 = chain_range(diff, tr, SCORED)
    report(f"chain range: identical chains give 0 ({r0:.1e}); one chain at a coin in every election gives log 2 less "
           f"the right chains' loss ({r1:.4f})", r0 == 0.0 and abs(r1 - (math.log(2) - l_r)) < 1e-9)
    # 3. the flag holds the decision for the user
    passing = planted(0.01, 0.0, 0.0)
    held = decide(passing, {"fired": 1, "which": ["2_winner"]})
    free = decide(passing, {"fired": 0, "which": []})
    report("a flag of section 16 fired for JF at 7 days holds the version for the user (the rule's reading kept beside "
           "it); with none fired the rule decides", held["outcome"] == "held for the user" and held["rule_reads"] == "JF"
           and free["outcome"] == "JF")
    # 4. the fundamentals' weight at plugged values (the results entry: 2008 at 7 days, sigma_beta 3.8, sigma_W 0.76,
    #    V_F 47.3, w_F 0.27; JF widens V_F by 150/7)
    wj = fund_weight(np.array([3.8]), np.array([0.76]), 7, 47.3)
    wf = fund_weight(np.array([3.8]), np.array([0.76]), 7, J.fund_variance({"Vf": 47.3, "fade": True, "d": 7.0}))
    w0 = fund_weight(np.array([3.8]), np.array([0.76]), 0, J.fund_variance({"Vf": 47.3, "fade": True, "d": 0.0}))
    report(f"the fundamentals' weight: J at 2008's 7-day scales {wj:.3f} (the results entry: 0.27); JF {wf:.4f}; JF on "
           f"election day {w0:g}", abs(wj - 0.27) < 0.01 and 0.005 < wf < 0.03 and w0 == 0.0)
    # 5. coverage on planted cells
    cells = {}
    for y in SCORED:
        cs = {}
        for c in T[y]["ev"]:
            r = T[y]["margin"][c]
            cs[c] = {"q10": r - 2, "q25": r + 0.5, "q75": r + 1, "q90": r + 2, "p_dem": 0.5}
        cells[f"{y}/7"] = {"contests": cs}
    cv = coverage(cells, T, SCORED, 7)
    report("coverage on planted cells: every result inside its 80% range and none inside its 50% range; 80% width 4; "
           "all 224 contests competitive", cv["pooled"]["in80"] == 1.0 and cv["pooled"]["in50"] == 0.0
           and abs(cv["pooled"]["width80"] - 4) < 1e-12 and cv["pooled"]["competitive_n"] == 224)
    # 6. the long fits' first draws against the run's: the check stops a fit that differs
    src = J.FITS / f"2008_{LONG_DAY}_draws.npz"
    if not src.exists():
        skipped.append(6)
        print(f"  skip  the long fits' check against the run's stored draws: ci_out/ec10/fits/{src.name} is missing "
              f"(git-ignored; written by the run's fits)", flush=True)
    else:
        st = stored(np.load(src))
        long = {k: np.concatenate([st[k], st[k]], axis=1) for k in ("mu", "psi2", "muD")}
        long["draws"] = {k: np.concatenate([v, v], axis=1) for k, v in st["draws"].items()}
        long["extra"] = {}
        chk = prefix_check(2008)
        try:
            chk(long); passed_same = True
        except SystemExit:
            passed_same = False
        moved = dict(long); moved["mu"] = long["mu"].copy(); moved["mu"][0, 5, 3] += 1e-6
        try:
            chk(moved); stopped = False
        except SystemExit:
            stopped = True
        report("the long fits' check: a fit beginning with the run's stored draws passes; one differing by 1e-6 in one "
               "draw is stopped before it is stored (the run's draws are compared, nothing is scored)",
               passed_same and stopped)
    # 7. the plan and the gate
    rows = plan_rows()
    report(f"the plan: 22 fits (J at 7 days in 2008 to 2020 with {LONG_SAMPLES:,} draws a chain; JF's 18 cells, "
           f"{LONG_SAMPLES:,} at 7 days and {J.SAMPLES:,} elsewhere), the registered warm-up and the seeds y x 1000 + d",
           len(rows) == 22 and sum(m == "J7" for m, *_ in rows) == 4
           and all(n == (LONG_SAMPLES if d == 7 else J.SAMPLES) for _, _, d, n in rows))
    os.environ.pop(GATE, None)
    sys.argv = ["", "fit", "JF", "2008", "7"]
    try:
        fit_cmd(); refused = False
    except AssertionError:
        refused = True
    report(f"a fit of the round is refused without the user's go-ahead ({GATE}=1)", refused)
    # 8. the files
    names = {OUT_JF_ASOF, OUT_JF_DAY0, OUT_J7, OUT / SCORE_JF_A, SCORE_ROUND}
    report("the round writes new files only (JF's outputs, J's long 7-day file, the second look, the round's score); "
           "the run's and the assembled model's files are tracked and unchanged",
           not names & {ROOT / p for p in PROTECTED} and protected_unchanged())
    print(f"{sum(ok)} of {len(ok)} checks of the round's scoring pass"
          + (f"; {len(skipped)} skipped (not passed)" if skipped else ""))
    if not all(ok):
        sys.exit(1)


# ------------------------------------------------------------------------------------------------ the dry run
DRY = J.CI / "dryrun_revision"


def _plant(fits, cells, z, shift, long7, nu=0.5):
    """Planted fits: the made-up draws (4 chains of 1,000), shifted, tiled to LONG_SAMPLES at 7 days when long7, with
    planted scales for the fundamentals' weight, and passing diagnostics files."""
    fits.mkdir(parents=True, exist_ok=True)
    for (y, d) in cells:
        reps = LONG_SAMPLES // z["mu"].shape[1] if (long7 and d == LONG_DAY) else 2
        mu = np.concatenate([z["mu"] + shift + 0.01 * k for k in range(reps)], axis=1)
        psi2 = np.concatenate([z["psi2"]] * reps, axis=1)
        muD = np.concatenate([z["muD"] + shift + 0.01 * k for k in range(reps)], axis=1)
        n = mu.shape[1]
        np.savez_compressed(fits / f"{y}_{d}_draws.npz", mu=mu, psi2=psi2, muD=muD,
                            draw_sigma_beta=np.full((4, n), 3.5), draw_sigma_W=np.full((4, n), 0.7))
        (fits / f"{y}_{d}_diag.json").write_text(json.dumps({"passes": True, "wall_min": 1.0, "nu_near_floor": nu,
                                                             "planted": True, "draws": int(4 * n)}))


def _plant_outputs(fits, cells, path_asof, path_day0):
    asof, day0 = {}, {}
    for (y, d) in cells:
        z = np.load(fits / f"{y}_{d}_draws.npz")
        I = J.inputs(y, d)
        cell = J.cell_outputs(z["mu"].reshape(-1, 51), z["psi2"].reshape(-1, 51), z["muD"].reshape(-1, 5), I,
                              seed=y * 1000 + d, meta={"planted": True})
        (day0 if d == 0 else asof)[f"{y}/{d}"] = cell
    path_asof.write_text(json.dumps(asof, indent=0, default=float))
    if path_day0 is not None:
        path_day0.write_text(json.dumps(day0, indent=0, default=float))


def dry_run():
    """The round's whole scoring path on a planted world of made-up draws: J's run (2,000 a chain), J's long 7-day
    fits (8,000, centred apart from the run's so the two disagree), JF (centred apart again; 8,000 at 7 days).
    Writes only under ci_out/ec10/dryrun_revision. Pass or fail lines."""
    import pres_backtest as BT
    import pres_joint_score as PS
    src = J.CI / "madeup" / "reduced_fit.npz"
    assert src.exists(), "needs ci_out/ec10/madeup/reduced_fit.npz: python src/model/pres_joint.py outputs_test"
    z = np.load(src)
    DRY.mkdir(parents=True, exist_ok=True)
    w = {"fits_j": DRY / "fits_j", "fits_jf": DRY / "fits_jf", "fits_j7": DRY / "fits_j7", "asof_j": DRY / "asof_j.json",
         "day0_j": DRY / "day0_j.json", "asof_jf": DRY / "asof_jf.json", "day0_jf": DRY / "day0_jf.json",
         "j7": DRY / "j7.json", "bt_j": DRY / "no_such_file.json", "out": DRY, "result": DRY / "revision.json", "dry": True}
    _plant(w["fits_j"], JF_CELLS, z, 0.0, long7=False)
    _plant(w["fits_j7"], J7_CELLS, z, -1.5, long7=True)
    _plant(w["fits_jf"], JF_CELLS, z, 1.0, long7=True, nu=0.4)
    _plant_outputs(w["fits_j"], JF_CELLS, w["asof_j"], w["day0_j"])
    _plant_outputs(w["fits_j7"], J7_CELLS, w["j7"], None)
    _plant_outputs(w["fits_jf"], JF_CELLS, w["asof_jf"], w["day0_jf"])
    res = run(w)
    T, _ = BT.load_truth()
    rule = res["version_rule"]["by_date"]
    asof_j, j7 = json.loads(w["asof_j"].read_text()), json.loads(w["j7"].read_text())
    l_long = pooled_loss(probs_from_file(j7, SCORED, 7, T), T, SCORED)
    l_run = pooled_loss(probs_from_file(asof_j, SCORED, 7, T), T, SCORED)
    second = json.loads((DRY / SCORE_JF_A).read_text())
    rep = res["reported_deciding_nothing"]
    zj = np.load(w["fits_jf"] / "2012_7_draws.npz")
    lines = [
        ("the round's scoring completes on a planted world (J's run, J's long 7-day fits, JF), writing only under ci_out: "
         "no file of the round exists under data/processed, and the protected files are unchanged",
         not any(f.exists() for f in (OUT_JF_ASOF, OUT_JF_DAY0, OUT_J7, OUT / SCORE_JF_A, SCORE_ROUND)) and protected_unchanged()),
        (f"JF's planted 7-day fits keep {LONG_SAMPLES:,} draws a chain, and its other cells {J.SAMPLES:,}",
         zj["mu"].shape[1] == LONG_SAMPLES and np.load(w["fits_jf"] / "2012_60_draws.npz")["mu"].shape[1] == J.SAMPLES),
        ("the version rule reads 7 days over four elections and 100 and 60 days over three, with a nonzero g at each date "
         "and both models' chain ranges", [len(rule[d]["elections"]) for d in (7, 100, 60)] == [4, 3, 3]
         and all(rule[d]["g"] != 0 and rule[d]["range_J"] >= 0 and rule[d]["range_JF"] > 0 for d in (7, 100, 60))),
        (f"at 7 days J's loss is its long fits' ({l_long:.4f}), not the run's file's ({l_run:.4f})",
         abs(rule[7]["loss_J"] - l_long) < 1e-12 and abs(l_long - l_run) > 1e-3),
        ("the decision is the rule's reading, or held for the user when a flag fired for JF at 7 days",
         res["decision"]["outcome"] in ("J", "JF", "held for the user")
         and (res["decision"]["outcome"] == "held for the user") == bool(rep["flags_JF_by_date"]["at 7 days"]["fired"])),
        ("JF against the assembled model is labelled a second look in its file: its gates, guardrail and verdict line",
         second["label"] == LABEL_SECOND and "gates_second_look" in second and "guardrail_second_look" in second
         and "gates" not in second and "guardrail" not in second
         and "second look, not a verdict" in second["decision_table"] and "registered verdict" not in second["decision_table"]),
        ("coverage at 100, 60, 30, 7 and 0 days for J, JF and the assembled model (day 0 included)",
         sorted(rep["coverage"]) == [0, 7, 30, 60, 100] and all(set(v) == {"J", "JF", "A"} for v in rep["coverage"].values())
         and len(rep["coverage"][0]["JF"]["by_election"]) == 4),
        ("the fundamentals' weight in all 18 cells for J, JF and the assembled model, JF's 0 on election day and below J's "
         "elsewhere", len(rep["fundamentals_weight"]) == 18
         and all(v["JF"] == 0 for k, v in rep["fundamentals_weight"].items() if k.endswith("/0"))
         and all(v["JF"] < v["J"] for k, v in rep["fundamentals_weight"].items() if not k.endswith("/0"))),
        ("section 16 for JF and J, the flags at every date, election day against B3, the early calls against J and against "
         "the assembled model, the share of nu near its floor in JF's 18 fits",
         len(rep["section16_JF"]["cells"]) == 14 and len(rep["section16_J"]["cells"]) == 14
         and set(rep["flags_JF_by_date"]["elsewhere (counted apart)"]) == {"100", "60", "30", "0"}
         and len(rep["day0_against_B3"]["J"]) == 4 and len(rep["nu_within_1_of_floor_JF"]) == 18
         and {str(k) for k in rep["early_calls_JF_against_J"]["result"]["all"]["by_election"]} == {"2008", "2012", "2016", "2020"}),
    ]
    for line, ok_ in lines:
        print(f"  {'pass' if ok_ else 'FAIL'}  {line}")
    print("written: ci_out/ec10/dryrun_revision/ (planted; no figure read)")
    return lines


if __name__ == "__main__":
    {"parity": parity, "prefix": prefix, "cost": cost, "plan": plan, "fit": fit_cmd, "outputs": outputs,
     "checks": checks, "run": run, "dry_run": dry_run}[sys.argv[1]]()
