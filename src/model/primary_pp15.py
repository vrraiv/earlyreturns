"""PP-15: money and endorsements in the primaries model (PRIMARIES.md section 10). Run in this order, one process at
a time:

    python src/model/primary_pp15.py exit-inputs     the inputs of the 291 exit rows, frozen and committed before any fit
                                                     (no withdrawal column), with the leak test and the counts of
                                                     floors, caps, fills and bounds
    python src/model/primary_pp15.py selftest        the line-search fitter on synthetic data with known values
    python src/model/primary_pp15.py exit-gate       readings: the current rule refitted with the line-search fitter
                                                     must equal primary_exit_values_pp14.csv in every fold
    python src/model/primary_pp15.py momentum-inputs e, lambda_e and r on every forecast date of the seven open
                                                     contests, frozen before any fit, with the leak test
    python src/model/primary_pp15.py momentum-gate   readings: the switch on at gamma = (0, 0) must reproduce the
                                                     committed state-model forecasts exactly
    python src/model/primary_pp15.py momentum-fit    rule 13: the grid, each open contest left out
    python src/model/primary_pp15.py momentum-table  the state-model forecasts with each fold's fitted pair, for PP-6's
                                                     first reading (primary_backtest.py, PRIMARY_BACKTEST_SUFFIX=_pp15)
    python src/model/primary_pp15.py exit-fit        rules 6 to 11 and 17: the four inputs, the two-input rule if due,
                                                     the recommendation, and the inputs' correlations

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


# ---------------------------------------------------------------- momentum (rules 12 to 14)

MOM_INPUTS = OUT / "primary_momentum_inputs_pp15.csv"
MOM_VALUES = OUT / "primary_momentum_values_pp15.csv"
GRID_G = [0.0, 0.025, 0.05, 0.1, 0.15, 0.2]
KEY = ["cycle", "party", "as_of", "candidate_key"]


def momentum_inputs():
    frames = []
    for cycle, party in pn.OPEN:
        race = ps.Race(cycle, party)
        for d in ps.forecast_dates(race):
            field = list(race.field(d))
            if not field:
                continue
            inp = pin.field_inputs(cycle, party, pd.Timestamp(d).date().isoformat(), field)
            frames.append(inp[["candidate_key", "k", "points", "field_points", "lam_e", "e", "r", "r_defined",
                               "r_fill", "latest_endorsement_read", "latest_filing_read"]]
                          .assign(cycle=cycle, party=party, as_of=pd.Timestamp(d).date().isoformat()))
        race.save_cache()
        print(cycle, party, flush=True)
    df = pd.concat(frames, ignore_index=True)
    leak = int(((df.latest_endorsement_read.notna() & (df.latest_endorsement_read >= df.as_of))
                | (df.latest_filing_read.notna() & (df.latest_filing_read >= df.as_of))).sum())
    counts = {"rows": len(df), "dates": int(df.groupby(["cycle", "party", "as_of"]).ngroups), "leak": leak,
              "e_undefined": int(df.e.isna().sum()), "lam_e_below_1": int((df.lam_e < 1).sum()),
              "r_undefined": int((~df.r_defined).sum()), "r_fill": int(df.r_fill.sum())}
    df[KEY + [c for c in df.columns if c not in KEY]].to_csv(MOM_INPUTS, index=False, float_format="%.6g")
    (OUT / "primary_momentum_inputs_pp15_counts.json").write_text(json.dumps(counts, indent=1))
    print(json.dumps(counts, indent=1))
    if leak:
        raise SystemExit("leak test failed")


def _mom_parts(comp, inputs):
    """Per components() row: L = min(h, 30) / 30, and the two log ratios of rule 12 (0 where the part is off)."""
    c = comp[KEY + ["date_known", "nat"]].copy()
    c["as_of"] = pd.to_datetime(c["as_of"]).dt.date.astype(str)
    m = c.merge(inputs, on=KEY, how="left")
    h = (pd.to_datetime(m["date_known"]) - pd.to_datetime(m["as_of"])).dt.days.clip(lower=0)
    L = np.minimum(h, 30) / 30
    n = np.maximum(m["nat"].to_numpy(float), 1.0)
    le = np.where(m["e"].notna(), m["lam_e"].fillna(0) * np.log(np.maximum(m["e"].fillna(1.0), 1.0) / n), 0.0)
    rdef = m["r_defined"].fillna(False).astype(bool).to_numpy()
    lr = np.where(rdef, np.log(np.maximum(m["r"].fillna(1.0), 1.0) / n), 0.0)
    return L.to_numpy(float), le, lr


def _factor(L, le, lr, ge, gm):
    return np.clip(np.exp(L * (ge * le + gm * lr)), 0.5, 2.0)


def _inputs():
    return pd.read_csv(MOM_INPUTS)


def set_momentum(pairs):
    """pairs: {(cycle, party): (gamma_e, gamma_m)}; other contests get 1 (no inputs)."""
    inputs = _inputs()

    def hook(comp):
        L, le, lr = _mom_parts(comp, inputs)
        out = np.ones(len(comp))
        for (cy, pa_), (ge, gm) in pairs.items():
            sel = ((comp["cycle"] == cy) & (comp["party"] == pa_)).to_numpy()
            out[sel] = _factor(L[sel], le[sel], lr[sel], ge, gm)
        return out
    ps.MOMENTUM = hook


def _state_rows(races, pairs):
    vals = pd.read_csv(OUT / "primary_state_values.csv")
    set_momentum(pairs)
    out = []
    for (cycle, party), race in races.items():
        print(cycle, party, flush=True)
        v = ps.values_for(vals, "state_model", cycle, party)
        for d, only in ps.forecast_dates(race).items():
            fc = race.forecast(d, v.to_dict(), only)
            if len(fc):
                out.append(fc.assign(model="state_model", values=v["left_out"]))
        race.save_cache()
    ps.MOMENTUM = None
    out = pd.concat(out, ignore_index=True)
    for col, places in (("W", 2), ("other", 2), ("share", 2), ("p10", 2), ("p90", 2), ("win", 4)):
        out[col] = out[col].astype(float).round(places)
    return out


def momentum_gate():
    import primary_avg as pa
    races = {k: ps.Race(*k) for k in pa.CYCLES}
    new = _state_rows(races, {k: (0.0, 0.0) for k in pn.OPEN})
    tmp = OUT / "primary_state_forecasts_gate_pp15.csv"
    new.to_csv(tmp, index=False, date_format="%Y-%m-%d")
    new = pd.read_csv(tmp)
    old = pd.read_csv(OUT / "primary_state_forecasts.csv")
    old = old[old.model == "state_model"].reset_index(drop=True)
    key = ["model", "cycle", "party", "as_of", "state", "candidate_key"]
    m = old.merge(new, on=key, how="outer", suffixes=("_old", "_new"), indicator=True)
    worst = {}
    for col in old.columns:
        if col in key:
            continue
        a_, b_ = m[f"{col}_old"], m[f"{col}_new"]
        worst[col] = float((a_ - b_).abs().max()) if a_.dtype.kind in "fi" and b_.dtype.kind in "fi" \
            else int((a_.astype(str) != b_.astype(str)).sum())
    ok = (m["_merge"] == "both").all() and all(v == 0 for v in worst.values())
    print("rows", len(old), len(new), m["_merge"].value_counts().to_dict(), worst)
    print("momentum gate passed" if ok else "MOMENTUM GATE FAILED")
    if not ok:
        raise SystemExit(1)
    tmp.unlink()


def _grid_fit(sc, inputs, vals, pairs_grid):
    """Rule 13 for each fold: the pair with the least squared error over the six other races' contests, with fold
    k's committed values held (and the all-seven values for 'all')."""
    fk = ["cycle", "party", "state", "horizon"]
    fid = sc.groupby(fk, sort=False).ngroup().to_numpy()
    f = sc.drop_duplicates(fk)[fk].reset_index(drop=True)
    L, le, lr = _mom_parts(sc, inputs)
    actual = sc["actual"].to_numpy()
    rows = []
    for _, v in vals[vals.model == "state_model"].iterrows():
        per = np.empty((fid.max() + 1, len(pairs_grid)))
        for j, (ge, gm) in enumerate(pairs_grid):
            s = ps.shares(sc.assign(mom=_factor(L, le, lr, ge, gm)), v["beta"], v["kappa"], v["lambda"])
            per[:, j] = np.bincount(fid, (s - actual) ** 2) / np.bincount(fid)
        contests, loss = ps._by_contest(f, per)
        race = [f"{c} {p_}" for c, p_ in zip(contests["cycle"], contests["party"])]
        keep = np.array([r != v["left_out"] for r in race]) if v["left_out"] != "all" else np.ones(len(race), bool)
        j, mse = ps._argmin(loss, keep)
        j0 = pairs_grid.index((0.0, 0.0))
        ge, gm = pairs_grid[j]
        rows.append({"left_out": v["left_out"], "gamma_e": ge, "gamma_m": gm, "fit_mse": mse,
                     "fit_mse_at_zero": float(loss[keep, j0].mean()),
                     "bound_rows": int(((_factor(L, le, lr, ge, gm) <= 0.5) | (_factor(L, le, lr, ge, gm) >= 2.0)).sum()),
                     "on_grid_edge": ",".join(n for n, x in (("gamma_e", ge), ("gamma_m", gm)) if x == GRID_G[-1])})
    return pd.DataFrame(rows)


def momentum_fit():
    races = {k: ps.Race(*k) for k in pn.OPEN}
    sc, _ = ps.scored_set(races)
    inputs = _inputs()
    vals = pd.read_csv(OUT / "primary_state_values.csv")
    joint = [(ge, gm) for ge in GRID_G for gm in GRID_G]   # ascending, gamma_e first: ties go to the smaller pair
    res = _grid_fit(sc, inputs, vals, joint).assign(stage="joint")
    folds = res[res.left_out != "all"]
    passes = {p_: int((folds[f"gamma_{p_}"] > 0).sum()) >= 6 for p_ in ("e", "m")}
    print(res.to_string(index=False)); print("parts above 0 in six of seven folds:", passes)
    out = [res]
    if passes["e"] != passes["m"]:   # rule 14: the failing part set to 0, the other refitted alone and tested again
        keep_part = "e" if passes["e"] else "m"
        alone = [(g, 0.0) if keep_part == "e" else (0.0, g) for g in GRID_G]
        res2 = _grid_fit(sc, inputs, vals, alone).assign(stage=f"{keep_part} alone")
        f2 = res2[res2.left_out != "all"]
        ok = int((f2[f"gamma_{keep_part}"] > 0).sum()) >= 6
        print(res2.to_string(index=False)); print(f"gamma_{keep_part} alone above 0 in six of seven folds:", ok)
        out.append(res2.assign(final=ok))
        final = f"{keep_part} alone" if ok else "none"
    else:
        final = "joint" if all(passes.values()) else "none"
    df = pd.concat(out, ignore_index=True)
    df["final_stage"] = final
    df.to_csv(MOM_VALUES, index=False, float_format="%.6g")
    print("final:", final)


def momentum_table():
    import primary_avg as pa
    v = pd.read_csv(MOM_VALUES)
    final = v.final_stage.iloc[0]
    if final == "none":
        raise SystemExit("no momentum part passed: nothing to rebuild")
    v = v[v.stage == final].set_index("left_out")
    pairs = {k: (float(v.loc[f"{k[0]} {k[1]}", "gamma_e"]), float(v.loc[f"{k[0]} {k[1]}", "gamma_m"])) for k in pn.OPEN}
    races = {k: ps.Race(*k) for k in pa.CYCLES}
    new = _state_rows(races, pairs)
    old = pd.read_csv(OUT / "primary_state_forecasts.csv")
    out = pd.concat([new, old[old.model == "baseline"]], ignore_index=True)
    out = out[old.columns]
    out.to_csv(OUT / "primary_state_forecasts_pp15.csv", index=False, date_format="%Y-%m-%d")
    print(len(out), "rows -> primary_state_forecasts_pp15.csv")


# ---------------------------------------------------------------- the exit rule's comparison (rules 6 to 11)

X_COLS = {"e": "x_e", "r": "x_r", "w": "x_w", "s": "x_s"}
LATER = [k for k in pn.OPEN if k[0] != 2008]          # the small-dollar rule's five contests (the amendment)
BAR = 0.010


def _exit_table():
    rows = _all_exit_rows()
    rows["day"] = pd.to_datetime(rows["day"]).dt.date.astype(str)
    inp = pd.read_csv(EXIT_INPUTS)
    m = rows.merge(inp[["cycle", "party", "day", "candidate_key"] + list(X_COLS.values())],
                   on=["cycle", "party", "day", "candidate_key"], how="left", validate="one_to_one")
    assert len(m) == len(rows)
    return m


def _logloss(y, p):
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def evaluate(tab, cols, contests, force=None):
    """Left-out fits of BASE + cols over the given contests. force: {fold: True} refits with the ridge (rule 7)."""
    force = force or {}
    sub = tab[[(c, p_) in contests for c, p_ in zip(tab.cycle, tab.party)]]
    fits, ll = [], []
    for k in contests:
        lab = f"{k[0]} {k[1]}"
        test = (sub.cycle == k[0]) & (sub.party == k[1])
        tr, te = sub[~test], sub[test]
        X = tr[BASE + cols].to_numpy(float)
        a, s, info = fit_rule7(X, tr["event"].to_numpy(float), force_ridge=force.get(lab, False))
        z = a + te[BASE + cols].to_numpy(float) @ s
        y = te["event"].to_numpy(float)
        l = _logloss(y, 1 / (1 + np.exp(-z)))
        fits.append({"fold": lab, "a": a, **{f"b_{c}": v for c, v in zip(BASE + cols, s)},
                     "fallback": info["fallback"], "rows": info["rows"], "events": info["events"]})
        ll.append({"contest": lab, "rows": len(te), "withdrawals": int(y.sum()), "log_loss": float(l.mean()),
                   "sum": float(l.sum())})
    fits, ll = pd.DataFrame(fits), pd.DataFrame(ll)
    return fits, ll, float(ll["sum"].sum() / ll["rows"].sum())


def _compare(tab, cols, contests, label):
    """A rule against the current rule on the same folds, the current refitted with the ridge where the rule fell back."""
    fits, ll, pooled = evaluate(tab, cols, contests)
    force = {f: True for f in fits.loc[fits.fallback != "", "fold"]}
    bf, bll, bpooled = evaluate(tab, [], contests, force)
    lower = int((ll["log_loss"].to_numpy() < bll["log_loss"].to_numpy()).sum())
    slopes = {c: fits[f"b_{c}"].to_numpy() for c in cols}
    neg = {c: int((v < 0).sum()) for c, v in slopes.items()}
    need = 4 if len(contests) == 7 else 3
    margin = bpooled - pooled
    ok = margin >= BAR and lower >= need and all(n == len(contests) for n in neg.values())
    return {"rule": label, "contests": len(contests), "rows": int(ll["rows"].sum()), "pooled": pooled,
            "current_pooled": bpooled, "margin": margin, "contests_lower": lower, "need_lower": need,
            "negative_folds": neg, "ridge_folds": sorted(force), "passes": bool(ok)}, fits, ll, bll


def exit_fit(synthetic=False):
    tab = _exit_table()
    if synthetic:   # a code test only: the real withdrawals replaced by draws in which only endorsements matter
        rng = np.random.default_rng(1515)
        z = -0.5 - 0.8 * tab["logn"] - 1.5 * (tab["x_e"] - tab["x_e"].mean())
        tab["event"] = (rng.random(len(tab)) < 1 / (1 + np.exp(-z))).astype(float)
        global OUT
        out_real, OUT = OUT, OUT / "synthetic_pp15"
        OUT.mkdir(exist_ok=True)
    assert not tab[[c for c in X_COLS.values() if c != "x_s"]].isna().any().any()
    results, allfits, allll = [], [], []
    for name, col in X_COLS.items():
        contests = LATER if name == "s" else pn.OPEN
        res, fits, ll, bll = _compare(tab, [col], contests, name)
        results.append(res)
        allfits.append(fits.assign(rule=name))
        allll.append(ll.assign(rule=name, current_log_loss=bll["log_loss"].to_numpy()))
    single = {r["rule"]: r for r in results}
    money = [r for r in results if r["rule"] != "e" and r["passes"]]
    if single["e"]["passes"] and money:   # rule 10
        best = max(money, key=lambda r: r["margin"])["rule"]
        contests = LATER if best == "s" else pn.OPEN
        res, fits, ll, _ = _compare(tab, ["x_e", X_COLS[best]], contests, f"e+{best}")
        # against both single-input rules, on the same contests
        _, le_, pe = evaluate(tab, ["x_e"], contests)
        _, lb_, pb = evaluate(tab, [X_COLS[best]], contests)
        need = 4 if len(contests) == 7 else 3
        better = min(pe, pb)
        better_ll = (le_ if pe <= pb else lb_)["log_loss"].to_numpy()
        res["margin_over_singles"] = min(pe, pb) - res["pooled"]
        res["contests_lower_than_better_single"] = int((ll["log_loss"].to_numpy() < better_ll).sum())
        res["passes"] = bool(res["margin_over_singles"] >= BAR and res["contests_lower_than_better_single"] >= need
                             and all(n == len(contests) for n in res["negative_folds"].values()))
        results.append(res)
        allfits.append(fits.assign(rule=f"e+{best}"))
        allll.append(ll.assign(rule=f"e+{best}"))
    passing = [r for r in results if r["passes"]]
    rec = max(passing, key=lambda r: r["margin"])["rule"] if passing else "current"
    corr = tab[list(X_COLS.values())].corr().round(3)
    summary = {"results": results, "recommendation": rec,
               "selection_among": len(results) if len(passing) > 1 else None,
               "correlations": corr.to_dict()}
    pd.concat(allfits, ignore_index=True).to_csv(OUT / "primary_exit_fits_pp15.csv", index=False, float_format="%.6g")
    pd.concat(allll, ignore_index=True).to_csv(OUT / "primary_exit_scores_pp15.csv", index=False, float_format="%.6g")
    (OUT / "primary_exit_summary_pp15.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps(summary, indent=1, default=str))
    if synthetic:
        OUT = out_real


def exit_describe():
    """Rule 17, description only: the endorsement rule with FiveThirtyEight's wider scale for 2020 D and 2024 R."""
    tab = _exit_table()
    for (cy, pa_) in [(2020, "D"), (2024, "R")]:
        race = ps.Race(cy, pa_)
        sel = (tab.cycle == cy) & (tab.party == pa_)
        for day in tab.loc[sel, "day"].unique():
            field = list(race.field(pd.Timestamp(day)))
            pts, _ = pin.endorsement_points(cy, pa_, day, wide=True)
            P = {c: pts.get(c, 0.0) for c in field}
            tot = sum(P.values())
            lam = min(1.0, tot / pin.THRESHOLD)
            for i in tab.index[sel & (tab.day == day)]:
                c, k = tab.at[i, "candidate_key"], len(field)
                e = max(100.0 * P.get(c, 0.0) / tot, 1.0) if tot > 0 else 100.0 / k
                tab.at[i, "x_e"] = lam * np.log(e) + (1 - lam) * np.log(100.0 / k)
    res, fits, ll, bll = _compare(tab, ["x_e"], pn.OPEN, "e (wider scale for 2020 D and 2024 R)")
    (OUT / "primary_exit_describe_pp15.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    {"exit-inputs": exit_inputs, "selftest": selftest, "exit-gate": exit_gate, "momentum-inputs": momentum_inputs,
     "momentum-gate": momentum_gate, "momentum-fit": momentum_fit, "momentum-table": momentum_table,
     "exit-fit": exit_fit, "exit-fit-synthetic": lambda: exit_fit(synthetic=True),
     "exit-describe": exit_describe}[sys.argv[1]]()
