"""PP-14: ageing polls out smoothly (PRIMARIES.md section 6). Run once, in this order, one process at a time:

    PRIMARY_TAPER=off python src/model/primary_taper.py repro   taper off: today's rule rebuilt at the committed
                                                         values must reproduce primary_state_forecasts.csv exactly
    PRIMARY_TAPER=R python src/model/primary_taper.py rlambda    rule 8: lambda alone refitted for R, every fold
    PRIMARY_TAPER=T python src/model/primary_taper.py forecasts  rule 9: the table rebuilt under T (model and baseline)
    PRIMARY_TAPER=R python src/model/primary_taper.py forecasts  rule 8: R's model rows, with the committed baseline
    PRIMARY_TAPER=off python src/model/primary_taper.py daily   rule 10, under today's rule (T and R likewise)
    python src/model/primary_taper.py report             rules 10 and 11: the stability tables
    python src/model/primary_taper.py selftest           the registered formulas on synthetic inputs

Since the adoption (2026-12-02) T is the default, so today's rule needs PRIMARY_TAPER=off. Set PRIMARY_STATE_CACHE
(averages; under T they go to files of their own). Every output ends _pp14 (rule 13). The fit
measures (rule 9) come from primary_backtest.py run with PRIMARY_BACKTEST_SUFFIX=_T_pp14 or _R_pp14.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import primary_avg as pa  # noqa: E402
import primary_state as ps  # noqa: E402

OUT = ps.OUT
MODE = ps.TAPER or "today"
COMMITTED = OUT / "primary_state_forecasts.csv"
VALUES = OUT / "primary_state_values.csv"
VALUES_R = OUT / "primary_state_values_R_pp14.csv"
ROUND = (("W", 2), ("other", 2), ("share", 2), ("p10", 2), ("p90", 2), ("win", 4))
DAY = pd.Timedelta(days=1)


def values():
    return pd.read_csv(VALUES_R if ps.TAPER == "R" else VALUES)


def rebuild(races, vals, models):
    """Section 3's table (rule 17) at the given values, no refit: as primary_state.build() writes it."""
    out = []
    for (cycle, party), race in races.items():
        print(cycle, party, flush=True)
        for model in models:
            v = ps.values_for(vals, model, cycle, party)
            for d, only in ps.forecast_dates(race).items():
                fc = race.forecast(d, v.to_dict(), only)
                if len(fc):
                    out.append(fc.assign(model=model, values=v["left_out"]))
        race.save_cache()
    out = pd.concat(out, ignore_index=True)
    for col, places in ROUND:
        out[col] = out[col].astype(float).round(places)
    return out


def repro():
    assert ps.TAPER == "", "the reproduction check runs with the taper off"
    races = {k: ps.Race(*k) for k in pa.CYCLES}
    new = rebuild(races, pd.read_csv(VALUES), ("state_model", "baseline"))
    old = pd.read_csv(COMMITTED)
    new.to_csv(OUT / "primary_state_forecasts_today_pp14.csv", index=False, date_format="%Y-%m-%d")
    new = pd.read_csv(OUT / "primary_state_forecasts_today_pp14.csv")
    key = ["model", "cycle", "party", "as_of", "state", "candidate_key"]
    assert list(new.columns) == list(old.columns), (list(new.columns), list(old.columns))
    m = old.merge(new, on=key, how="outer", suffixes=("_old", "_new"), indicator=True)
    print("rows: committed", len(old), "rebuilt", len(new), m["_merge"].value_counts().to_dict())
    worst = {}
    for col in old.columns:
        if col in key:
            continue
        a, b = m[f"{col}_old"], m[f"{col}_new"]
        if a.dtype.kind in "fi" and b.dtype.kind in "fi":
            worst[col] = float((a - b).abs().max())
        else:
            worst[col] = int((a.astype(str) != b.astype(str)).sum())
    print("largest difference by column:", worst)
    ok = (m["_merge"] == "both").all() and all(v == 0 for v in worst.values())
    print("REPRODUCED EXACTLY" if ok else "NOT REPRODUCED")
    return ok


def rlambda():
    """Rule 8: R's lambda alone, refitted by rule 16's squared error in every fold; the other five held."""
    assert ps.TAPER == "R"
    races = {k: ps.Race(*k) for k in ps.OPEN}
    vals = pd.read_csv(VALUES)
    sc, _ = ps.scored_set(races)
    fk = ["cycle", "party", "state", "horizon"]
    fid = sc.groupby(fk, sort=False).ngroup().to_numpy()
    f = sc.drop_duplicates(fk)[fk].reset_index(drop=True)
    contests, _ = ps._by_contest(f, np.zeros((len(f), 1)))
    race_of = list(zip(contests["cycle"], contests["party"]))
    rows = []
    for _, row in vals.iterrows():
        row = row.to_dict()
        if row["model"] == "state_model":
            per = np.empty((fid.max() + 1, len(ps.GRID_LAMBDA_R)))
            for j, lam in enumerate(ps.GRID_LAMBDA_R):
                err = (ps.shares(sc, row["beta"], row["kappa"], lam) - sc["actual"].to_numpy()) ** 2
                per[:, j] = np.bincount(fid, err) / np.bincount(fid)
            _, loss = ps._by_contest(f, per)
            k = row["left_out"]
            keep = np.ones(len(contests), bool) if k == "all" else \
                np.array([f"{c} {p}" != k for c, p in race_of])
            j, mse = ps._argmin(loss, keep)
            row["lambda_committed"], row["lambda"], row["fit_mse"] = row["lambda"], ps.GRID_LAMBDA_R[j], mse
            row["on_grid_edge"] = "lambda" if j in (0, len(ps.GRID_LAMBDA_R) - 1) else ""
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(VALUES_R, index=False, float_format="%.4f")
    print(out[out["model"] == "state_model"][["left_out", "beta", "kappa", "lambda_committed", "lambda",
                                               "fit_mse", "on_grid_edge"]].to_string(index=False))


def forecasts():
    assert ps.TAPER in ("T", "R")
    races = {k: ps.Race(*k) for k in pa.CYCLES}
    if ps.TAPER == "T":
        out = rebuild(races, values(), ("state_model", "baseline"))
    else:                                           # rule 8: R is model-only, beside the committed baseline
        out = rebuild(races, values(), ("state_model",))
        base = pd.read_csv(COMMITTED)
        out = pd.concat([out.astype({"as_of": str, "date_known": str}),
                         base[base["model"] == "baseline"]], ignore_index=True)
    out.to_csv(OUT / f"primary_state_forecasts_{ps.TAPER}_pp14.csv", index=False, date_format="%Y-%m-%d")
    print(len(out), "rows")


# ---------------------------------------------------------------- rule 10: the daily runs

def daily():
    """Every day from 30 days before each open contest's first contest to its last vote: the model's expected share
    and chance of winning for every contest still to come, at each race's left-out values, with what rule 10 needs to
    sort the state-days (quiet or not; the three groups; today's exits)."""
    vals = values()
    out, days_out = [], []
    for cycle, party in ps.OPEN:
        race = ps.Race(cycle, party)
        v = ps.values_for(vals, "state_model", cycle, party).to_dict()
        fc = pa.first_contest(cycle, party)
        print(cycle, party, MODE, flush=True)
        polls_end = {g: set(x["end"]) for g, x in race._polls.items()}
        for d in pd.date_range(fc - 30 * DAY, pa.last_vote(cycle, party)):
            comp = race.components(d)
            if comp.empty:
                continue
            contests, cands, D = race.draws(d, v, comp)
            comp = comp.assign(share=ps.shares(comp, v["beta"], v["kappa"], v["lambda"]))
            top = D.max(axis=2, keepdims=True)
            win = ((D == top) / (D == top).sum(axis=2, keepdims=True)).mean(axis=0)
            w = pd.DataFrame(win, index=contests, columns=cands).stack().rename("win")
            comp = comp.merge(w, left_on=["state", "candidate_key"], right_index=True)
            comp = comp[comp["in51"]]
            # the state-day's place: own fading, and whether any other not-yet-voted state of the 51 is fading
            fading_states = {s for s in ps.STATES if (race.held.get(s) is None or race.held[s] >= d)
                             and race.avg(s, d) and race.fades(s, d)[2]}
            st = comp.groupby("state").agg(date_known=("date_known", "first"), polled=("polled", "first"),
                                           own_fading=("own_fading", "first"), own_g=("own_g", "first"),
                                           field=("candidate_key", "size")).reset_index()
            st["other_fading"] = [bool(fading_states - {s}) for s in st["state"]]
            st["new_poll"] = [d in polls_end.get(s, ()) for s in st["state"]]
            # today's exits on d, from the average as of d - 1 (section 6, rule 1)
            exits = []
            for s in st["state"]:
                info = race.place_info(s, d - DAY)
                cause = ""
                if info is not None:
                    d_place, c_min, _, newest, max_d = info
                    ends = d_place == d
                    leaves = round(c_min * ps.FADE) == 1 and (max_d >= d)
                    if ends or leaves:
                        if ends and d_place == newest + pd.Timedelta(days=pa.RECENT_DAYS + 1) and d_place < max_d:
                            cause = "60-day rule"
                        elif d == fc:
                            cause = "switch"
                        else:
                            cause = "window"
                exits.append(cause)
            st["exit_today"] = exits
            days_out.append(st.assign(cycle=cycle, party=party, as_of=d, n_voted=len(race.voted(d)),
                                      field_key="|".join(sorted(race.field(d)))))
            out.append(comp[["state", "candidate_key", "share", "win"]].assign(cycle=cycle, party=party, as_of=d))
        race.save_cache()
    pd.concat(out, ignore_index=True).to_csv(OUT / f"primary_taper_daily_{MODE}_pp14.csv", index=False,
                                             date_format="%Y-%m-%d", float_format="%.5f")
    pd.concat(days_out, ignore_index=True).to_csv(OUT / f"primary_taper_days_{MODE}_pp14.csv", index=False,
                                                  date_format="%Y-%m-%d")
    print("written", MODE)


# ---------------------------------------------------------------- rules 10 and 11: the report

RKEY = ["cycle", "party", "state"]


def moves(mode, meta):
    """m_d and v_d for every state-day with a forecast on d - 1 for the same state, a field of two or more both days."""
    x = pd.read_csv(OUT / f"primary_taper_daily_{mode}_pp14.csv", parse_dates=["as_of"])
    prev = x.assign(as_of=x["as_of"] + DAY)
    j = x.merge(prev, on=RKEY + ["as_of", "candidate_key"], suffixes=("", "_prev"))
    j["dm"], j["dv"] = (j["share"] - j["share_prev"]).abs(), (j["win"] - j["win_prev"]).abs()
    m = j.groupby(RKEY + ["as_of"]).agg(m=("dm", "max"), v=("dv", "max")).reset_index()
    return m.merge(meta, on=RKEY + ["as_of"])


def stats(g):
    return pd.Series({"state-days": len(g), "mean m": g["m"].mean(), "p95 m": g["m"].quantile(0.95),
                      "p99 m": g["m"].quantile(0.99), "max m": g["m"].max(), "m>5": int((g["m"] > 5).sum()),
                      "m>10": int((g["m"] > 10).sum()), "mean v": g["v"].mean(), "p95 v": g["v"].quantile(0.95),
                      "p99 v": g["v"].quantile(0.99), "max v": g["v"].max(), "v>0.10": int((g["v"] > 0.10).sum()),
                      "v>0.20": int((g["v"] > 0.20).sum())})


def show(title, frame, places=3):
    print(f"\n{title}\n" + frame.to_string(float_format=lambda v: f"{v:.{places}f}"), flush=True)


def report():
    meta = pd.read_csv(OUT / "primary_taper_days_today_pp14.csv", parse_dates=["as_of", "date_known"])
    meta["group"] = np.where(meta["own_fading"], "a own", np.where(meta["other_fading"], "b other", "c none"))
    p = meta.assign(as_of=meta["as_of"] + DAY)[RKEY + ["as_of", "n_voted", "field_key", "date_known", "field"]]
    meta = meta.merge(p, on=RKEY + ["as_of"], how="left", suffixes=("", "_prev"))
    meta["quiet"] = ((meta["n_voted"] == meta["n_voted_prev"]) & (meta["field_key"] == meta["field_key_prev"])
                     & ~meta["new_poll"] & (meta["date_known"] == meta["date_known_prev"]))
    meta = meta[(meta["field"] >= 2) & (meta["field_prev"] >= 2)]
    modes = [m for m in ("today", "T", "R") if (OUT / f"primary_taper_daily_{m}_pp14.csv").exists()]
    mv = {m: moves(m, meta[RKEY + ["as_of", "quiet", "group", "exit_today"]]) for m in modes}
    quiet = {m: x[x["quiet"]] for m, x in mv.items()}
    print(f"state-days with a move: {len(mv['today'])}, quiet: {len(quiet['today'])}")

    show("quiet state-days, pooled", pd.DataFrame({m: stats(q) for m, q in quiet.items()}).T)
    for m in modes:
        show(f"quiet state-days by race: {m}",
             quiet[m].groupby(["cycle", "party"]).apply(stats, include_groups=False))
    show("quiet state-days by group (a own fading, b another fading, c none)",
         pd.concat({m: q.groupby("group").apply(stats, include_groups=False) for m, q in quiet.items()}))

    # by exit: today's exits, the largest move over [D - 13, D]
    ex = meta[meta["exit_today"].fillna("").ne("")][RKEY + ["as_of", "exit_today"]].rename(columns={"as_of": "D"})
    rows = []
    for m in modes:
        x = mv[m]
        for quiet_only in (True, False):
            y = x[x["quiet"]] if quiet_only else x
            z = ex.merge(y.drop(columns="exit_today"), on=RKEY)
            z = z[(z["as_of"] <= z["D"]) & (z["as_of"] >= z["D"] - 13 * DAY)]
            per = z.groupby(RKEY + ["D", "exit_today"]).agg(m=("m", "max"), v=("v", "max")).reset_index()
            for cause, g in per.groupby("exit_today"):
                rows.append(dict(rule=m, days="quiet" if quiet_only else "all", cause=cause, exits=len(g),
                                 mean_max_m=g["m"].mean(), max_m=g["m"].max(), mean_max_v=g["v"].mean(),
                                 max_v=g["v"].max()))
    show("by exit (today's exits; the largest one-day move over the exit day and the 13 before it)",
         pd.DataFrame(rows).set_index(["rule", "days", "cause"]))

    # unchanged elsewhere: levels on d, T against today, by group
    if "T" in modes:
        a = pd.read_csv(OUT / "primary_taper_daily_today_pp14.csv", parse_dates=["as_of"])
        b = pd.read_csv(OUT / "primary_taper_daily_T_pp14.csv", parse_dates=["as_of"])
        j = a.merge(b, on=RKEY + ["as_of", "candidate_key"], suffixes=("_today", "_T"), how="outer", indicator=True)
        g0 = pd.read_csv(OUT / "primary_taper_days_today_pp14.csv", parse_dates=["as_of"])
        g0["group"] = np.where(g0["own_fading"], "a own", np.where(g0["other_fading"], "b other", "c none"))
        j = j.merge(g0[RKEY + ["as_of", "group"]], on=RKEY + ["as_of"], how="left")
        print("\nrows in one run only:", int((j["_merge"] != "both").sum()))
        j["ds"], j["dw"] = (j["share_T"] - j["share_today"]).abs(), (j["win_T"] - j["win_today"]).abs()
        show("T against today, levels, by group", j.groupby("group").agg(
            rows=("ds", "size"), mean_share=("ds", "mean"), max_share=("ds", "max"), mean_win=("dw", "mean"),
            max_win=("dw", "max")), 4)
        c = j[j["group"] == "c none"]
        print("group (c) exactly unchanged:", bool((c["ds"] == 0).all() and (c["dw"] == 0).all()))

        # rule 11's stability condition
        t0, t1 = quiet["today"], quiet["T"]
        cut = {k: 1 - (t1[col] > thr).sum() / max((t0[col] > thr).sum(), 1)
               for k, col, thr in (("m>5", "m", 5), ("v>0.10", "v", 0.10))}
        p99 = {k: (t1[k].quantile(0.99), t0[k].quantile(0.99)) for k in ("m", "v")}
        ok = all(x >= 0.2 for x in cut.values()) and all(a_ < b_ for a_, b_ in p99.values())
        print(f"\nrule 11, stability: cuts {cut}; p99 (T, today) {p99}; met: {ok}")


def selftest():
    """The registered formulas on synthetic inputs (section 6, rules 1-4 and 6), against the note's plugged-in values."""
    ps.TAPER = "T"
    one = lambda n_eff, gc: pd.DataFrame(dict(own_neff=[n_eff], own_gc=[gc], own_n=[1], own_nr=[0.0]))
    c35 = 8 / 14
    assert abs(ps.own_weight(one(c35, c35), 0.5)[0] - 0.305) < 5e-4
    assert abs(ps.own_weight(one(2 / 14, 2 / 14), 0.5)[0] - 0.032) < 5e-4
    assert abs(ps.own_weight(one(1 / 14, 1 / 14), 0.5)[0] - 0.009) < 5e-4
    assert abs(ps.own_weight(one(13 / 14 + 1, 1.0), 0.5)[0] - 0.794) < 5e-4
    assert abs(ps.own_weight(one(c35, c35), 0.0)[0] - c35) < 1e-12               # lambda = 0: w = g_c
    assert ps.own_weight(one(1.0, 1.0), np.inf)[0] == 0.0
    row = dict(polled=True, own_g=0.5, own_nr_place=0.0)
    assert abs(ps.state_sd(row, 0.3, 0.4) - 0.354) < 5e-4
    assert abs(ps.state_sd(dict(row, own_g=1 / 14), 0.3, 0.4) - 0.394) < 5e-4
    assert ps.state_sd(dict(row, polled=False), 0.3, 0.4) == 0.4
    # rule 1: exit dates after, before and across the first contest (2016 R: Iowa 1 February)
    fc = pa.first_contest(2016, "R")
    t = pd.DataFrame(dict(end=[fc + 10 * DAY, fc - 50 * DAY - 10 * DAY, fc - 5 * DAY, fc - 200 * DAY]))
    d_i, d_place = pa.exit_dates(2016, "R", t)
    assert list(d_i) == [fc + 53 * DAY, fc, fc + 38 * DAY, fc - 19 * DAY]
    assert d_place == min(t["end"].max() + 61 * DAY, d_i.max())
    # rule 6: k_eff. One pollster, two polls in a state, ages 42 (c = 1/14) and 5 (c = 1), after the first contest
    d = fc + 60 * DAY
    p = pd.DataFrame(dict(cycle=2016, party="R", geo="ZZ", poll=[1, 2], question_id=[1, 2], poll_id=[1, 2],
                          pollster="X", pop="lv", n=600.0, start=[d - 44 * DAY, d - 7 * DAY],
                          end=[d - 42 * DAY, d - 5 * DAY], candidate_key="donald-trump", candidate_name="T", pct=[10.0, 20.0],
                          file="t", file_rule=np.nan))
    pa.place_open = lambda *a: True
    a0, a1 = pa.average(2016, "R", "ZZ", d, poll_rows=p), pa.average(2016, "R", "ZZ", d, poll_rows=p, fade=14)
    w_old, w_new = 0.5 ** 6 / np.sqrt(2), 0.5 ** (5 / 7) / np.sqrt(2)          # today: both divided by sqrt(2)
    assert abs(a0["avg"].iat[0] - (10 * w_old + 20 * w_new) / (w_old + w_new)) < 1e-9
    k = 1 / 14 + 1
    w_old, w_new = 0.5 ** 6 / np.sqrt(k) / 14, 0.5 ** (5 / 7) / np.sqrt(k)       # T: k_eff, and c on the old poll
    assert abs(a1["avg"].iat[0] - (10 * w_old + 20 * w_new) / (w_old + w_new)) < 1e-9
    assert abs(a1["n_eff"].iat[0] - k) < 1e-12 and a1["n_polls"].iat[0] == 2
    print("selftest: all registered values reproduced")


if __name__ == "__main__":
    {"selftest": selftest, "repro": repro, "rlambda": rlambda, "forecasts": forecasts, "daily": daily, "report": report}[sys.argv[1]]()
