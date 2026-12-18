"""PP-15: money and endorsements in the primaries model (PRIMARIES.md section 10). Run in this order, one process at
a time:

    python src/model/primary_pp15.py exit-inputs     the inputs of the 291 exit rows, frozen and committed before any fit
                                                     (no withdrawal column), with the leak test and the counts of
                                                     floors, caps, fills and bounds
    python src/model/primary_pp15.py selftest        the line-search fitter on synthetic data with known values
    python src/model/primary_pp15.py exit-gate       readings: the current rule refitted with the line-search fitter
                                                     must equal primary_exit_values_pp14.csv in every fold

Every output ends _pp15; no committed file is overwritten.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import primary_inputs as pin  # noqa: E402
import primary_nomination as pn  # noqa: E402
import primary_state as ps  # noqa: E402

OUT = ps.OUT
EXIT_INPUTS = OUT / "primary_exit_inputs_pp15.csv"


def exit_inputs():
    frames = []
    for cycle, party in pn.OPEN:
        race = ps.Race(cycle, party)
        rows = pn.exit_rows(cycle, party, race).drop(columns=["event"])   # no withdrawal column, ever
        for day, g in rows.groupby("day"):
            d = pd.Timestamp(day).date().isoformat()
            inp = pin.field_inputs(cycle, party, d, list(race.field(day)))
            frames.append(g[["cycle", "party", "day", "candidate_key"]].assign(day=d)
                          .merge(inp.drop(columns=["cycle", "party", "day"]), on="candidate_key", how="left"))
        race.save_cache()
        print(cycle, party, flush=True)
    df = pd.concat(frames, ignore_index=True)
    df = pd.concat([df, pin.exit_x(df)], axis=1)
    # the leak test (rules, intro): nothing read on or after the row's day
    leak_e = (df.latest_endorsement_read.notna() & (df.latest_endorsement_read >= df.day)).sum()
    leak_f = (df.latest_filing_read.notna() & (df.latest_filing_read >= df.day)).sum()
    missing = df.e.isna().sum() + df.w.isna().sum() + df.s.isna().sum()
    counts = {"rows": len(df), "leak_endorsements": int(leak_e), "leak_filings": int(leak_f),
              "rows_missing_an_input": int(missing),
              "lam_e_below_1": int((df.lam_e < 1).sum()), "e_floor": int(df.e_floor.sum()),
              "r_undefined": int((~df.r_defined).sum()), "r_fill": int(df.r_fill.sum()), "r_floor": int(df.r_floor.sum()),
              "w_fill": int(df.w_fill.sum()), "w_flags": df.w_flag.value_counts().to_dict(),
              "s_fill": int(df.s_fill.sum()), "s_clip": int(df.s_clip.sum())}
    df.to_csv(EXIT_INPUTS, index=False, float_format="%.6g")
    (OUT / "primary_exit_inputs_pp15_counts.json").write_text(json.dumps(counts, indent=1))
    print(json.dumps(counts, indent=1))
    if leak_e or leak_f:
        raise SystemExit("leak test failed")


# ---------------------------------------------------------------- the exit rule's fits (rules 6 to 11)

BASE = ["g", "logv", "w", "logn"]   # section 5's inputs; "w" there is w_won, the indicator of having won a contest


def fit(X, y, ridge=0.0, standardize=False, max_iter=200, tol=1e-10):
    """Logistic fit by Newton steps with a backtracking line search (rule 7). Returns raw-scale (a, slopes), and info."""
    mu, sd = (X.mean(0), X.std(0, ddof=0)) if standardize else (np.zeros(X.shape[1]), np.ones(X.shape[1]))
    sd = np.where(sd > 0, sd, 1.0)
    Xs = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    pen = np.diag([0.0] + [2 * ridge] * (Xs.shape[1] - 1))

    def nll(b):
        z = Xs @ b
        return -(y * z - np.logaddexp(0, z)).sum() + ridge * (b[1:] ** 2).sum()

    b, converged, f = np.zeros(Xs.shape[1]), False, None
    f = nll(b)
    for _ in range(max_iter):
        p = 1 / (1 + np.exp(-(Xs @ b)))
        grad = Xs.T @ (y - p) - pen @ b
        H = (Xs * (p * (1 - p))[:, None]).T @ Xs + pen
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:   # a singular Hessian: the exits are separated, so the fit has failed
            break
        t = 1.0
        while t > 1e-8:   # backtracking: halve the step until the objective falls (Armijo, c = 1e-4)
            nb = b + t * step
            nf = nll(nb)
            if np.isfinite(nf) and nf <= f - 1e-4 * t * (grad @ step):
                break
            t /= 2
        else:
            break
        b, f = nb, nf
        if np.abs(t * step).max() < tol:
            converged = True
            break
    slopes = b[1:] / sd
    a = b[0] - (slopes * mu).sum()
    std = b[1:] * (1 if standardize else X.std(0, ddof=0))
    return a, slopes, dict(converged=bool(converged), std_slopes=std, nll=float(f), rows=len(y), events=int(y.sum()))


def fit_rule7(X, y, force_ridge=False):
    """Maximum likelihood with the ridge fallback of section 5, rule 9 (or the ridge forced, for rule 7's matching)."""
    if not force_ridge:
        a, s, info = fit(X, y)
        if info["converged"] and np.all(np.abs(info["std_slopes"]) <= 10):
            return a, s, dict(info, fallback="")
    a, s, info = fit(X, y, ridge=1.0, standardize=True)
    return a, s, dict(info, fallback="ridge" + (" (matched)" if force_ridge else ""))


def selftest():
    rng = np.random.default_rng(15)
    X = rng.normal(size=(4000, 3))
    true = np.array([-1.0, 0.8, -0.5, 0.0])
    y = (rng.random(4000) < 1 / (1 + np.exp(-(true[0] + X @ true[1:])))).astype(float)
    a, s, info = fit(X, y)
    print("intercept", round(a, 3), "slopes", np.round(s, 3), info["converged"])
    assert info["converged"] and abs(a - true[0]) < 0.15 and np.all(np.abs(s - true[1:]) < 0.15)
    Xsep = np.array([[0.0], [1.0], [2.0], [3.0]]); ysep = np.array([0.0, 0.0, 1.0, 1.0])   # separated
    a, s, info = fit_rule7(Xsep, ysep)
    print("separated ->", info["fallback"], round(float(s[0]), 3))
    assert info["fallback"] == "ridge"
    print("selftest ok")


def _all_exit_rows():
    return pd.concat([pn.exit_rows(*k) for k in pn.OPEN], ignore_index=True)


def exit_gate():
    rows = _all_exit_rows()
    ref = pd.read_csv(OUT / "primary_exit_values_pp14.csv").set_index("left_out")
    bad = []
    for k in pn.OPEN + [None]:
        tr = rows if k is None else rows[~((rows.cycle == k[0]) & (rows.party == k[1]))]
        a, s, info = fit_rule7(tr[BASE].to_numpy(float), tr["event"].to_numpy(float))
        lab = "none" if k is None else f"{k[0]} {k[1]}"
        got = np.round([a, *s], 4)
        want = ref.loc[lab, ["a", "b_g", "b_logv", "b_w", "b_logn"]].to_numpy(float)
        ok = np.allclose(got, want, atol=1e-4)
        print(lab, got, "matches" if ok else f"DIFFERS from {want}", info["fallback"])
        if not ok:
            bad.append(lab)
    if bad:
        raise SystemExit(f"exit gate failed: {bad}")
    print("exit gate passed")


if __name__ == "__main__":
    {"exit-inputs": exit_inputs, "selftest": selftest, "exit-gate": exit_gate}[sys.argv[1]]()
