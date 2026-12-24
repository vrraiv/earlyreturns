"""Checks of the step A options in backtest_asof.py (SC-6; BACKTEST.md, "Step A of the 2026 brainstorm"). Prints pass or
fail, and no score or coefficient. The new options run on simulated results only: every margin in the frames is redrawn
(`world`), and only the polls, leans, incumbents and candidates are real. The default design runs on real results, and
its files must equal the committed ones.

Run:  python src/model/backtest_asof_checks.py                     all checks, about three minutes
      python src/model/backtest_asof_checks.py --only b,f           some of them
      python src/model/backtest_asof_checks.py --only b,e,i --terms par,regions,traits    with house_terms.py in place of the stub
"""
import argparse
import contextlib
import io
import json
import sys
import tempfile
import types
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest_asof as B  # noqa: E402

FAILED = []
OFF = dict(HOUSE_DESIGN="committed", HOUSE_POLL_WEIGHT="by_n", HOUSE_TERMS=(), SENATE_PREMIUM="constant", HOUSE_WIDE=(), HOUSE_SPREAD="five", HOUSE_LAYERS=(), HOUSE_TAILS="statewide")
ON = dict(HOUSE_DESIGN="repaired", HOUSE_POLL_WEIGHT="fitted", HOUSE_TERMS=("a", "b"), SENATE_PREMIUM="window4", HOUSE_WIDE=(), HOUSE_SPREAD="five", HOUSE_LAYERS=(), HOUSE_TAILS="statewide")
READ_CSV = pd.read_csv


def say(ok, text):
    print(("  pass  " if ok else "  FAIL  ") + text, flush=True)
    if not ok:
        FAILED.append(text)


@contextlib.contextmanager
def patched(**kw):
    """Names in backtest_asof set for a while (its options are module globals)."""
    old = {k: getattr(B, k) for k in kw}
    for k, v in kw.items():
        setattr(B, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(B, k, v)


def stub():
    """house_terms.py's interface with two simple terms, each from results before the target year: a is the mean residual
    of the district's state, b a tenth of the district's last margin over its lean."""
    def past(h, y):
        d = h.hh[(h.hh.year < y) & h.hh.modeled]
        return d.assign(u=d.actual - d.lean2 - d.year.map(h.nat))
    m = types.ModuleType("house_terms")
    m.History = lambda hh, jac, nat: types.SimpleNamespace(hh=hh, jac=jac, nat=nat)
    m.fit = lambda names, h, y: {"names": names, "a": past(h, y).groupby("state").u.mean() / 4, "b": past(h, y).set_index(["year", "key"]).u / 10}
    m.add = lambda f, h, rows: (rows.state.map(f["a"]).fillna(0).values * ("a" in f["names"])
                                + f["b"].reindex(pd.MultiIndex.from_arrays([rows.year - 2, rows.key])).fillna(0).values * ("b" in f["names"]))
    return m


# ---------------------------------------------------------------- simulated results
def frames():
    r = B.load_polls()
    jac = B.jacobson_raw() if B.jacobson_path() else None
    sen = B.senate_universe(r)
    return dict(r=B.link_senate(r, sen), sen=sen, hh=B.house_universe(jac), fund=B.fundamentals_table(), gov=B.governor_universe(), jac=jac)


def world(f, seed, redraw_from=None, seed2=None):
    """The frames with every result redrawn from leans, incumbency, polls and noise. With `redraw_from`, results of that
    year and later take `seed2`: two worlds that agree before it and share nothing after."""
    rng = lambda y, k: np.random.default_rng([seed if redraw_from is None or y < redraw_from else seed2, int(y), k])  # noqa: E731
    r, sen, hh, fund, gov = (f[k].copy() for k in ("r", "sen", "hh", "fund", "gov"))
    years = range(1946, 2027, 2)
    nat = pd.Series({y: rng(y, 0).normal(0, 5) for y in years})
    miss = pd.DataFrame({k: {y: rng(y, 1 + i).normal(0, 2.5) for y in years} for i, k in enumerate(("Sen-G", "House-G", "Gov-G", "House-G-US"))})

    def noise(year, k, sd):
        out = np.zeros(len(year))
        for y in np.unique(year):
            out[year == y] = rng(y, k).normal(0, sd, (year == y).sum())
        return out

    def draw(year, key, prior, kind, k, sd):
        """Halfway between the prior and the race's late poll average, where it has one."""
        p = r[r.late & r.scored & (r.type_simple == kind)]
        avg = p.groupby([p.cycle, p.ukey if kind == "Sen-G" else p.location]).poll2.mean()
        a = avg.reindex(pd.MultiIndex.from_arrays([year, key])).values + miss[kind].reindex(year).values
        return np.clip(np.where(np.isfinite(a), (prior + a) / 2, prior) + noise(np.asarray(year), k, sd), -95, 95)
    sen["actual"] = draw(sen.cycle.values, sen.key.values, (sen.lean + sen.cycle.map(nat) + 4 * sen.inc).values, "Sen-G", 11, 6)
    gov["env"] = gov.cycle.map(nat)
    gov["actual"] = draw(gov.cycle.values, gov.state.values, (gov.lean_avg2 + gov.env + 6 * gov.inc).values, "Gov-G", 12, 8)
    hh["nat"] = hh.year.map(nat)
    lk = np.where(hh.at_large, hh.state + "-1", hh.key)
    m = draw(hh.year.values, lk, (0.95 * hh.lean2.fillna(0) + 0.8 * hh.nat + 7 * hh.inc).values, "House-G", 13, 7)
    hh["actual"] = np.where(hh.actual.notna(), m, np.nan)
    hh["margin"] = np.where(hh.margin.notna(), m, np.nan)
    new = {"Sen-G": sen.set_index(["cycle", "key"]).actual, "Gov-G": gov.set_index(["cycle", "state"]).actual,
           "House-G": pd.Series(m, pd.MultiIndex.from_arrays([hh.year, lk]))}
    other = r.groupby(["cycle", "race_id"]).poll2.transform("mean") + r.cycle.astype(int).map(nat) / 2       # a race outside the universes
    act = other.where(r.type_simple != "House-G-US", r.cycle.astype(int).map(nat))
    for kind, s in new.items():
        k = r.type_simple == kind
        v = s[~s.index.duplicated()].reindex(pd.MultiIndex.from_arrays([r.cycle[k].astype(int), (r.ukey if kind == "Sen-G" else r.location)[k]])).values
        act[k] = np.where(np.isfinite(v), v, act[k])
    r["act2"] = act.where(r.act2.notna())
    prev = fund.year.sub(2).map(nat)
    fund["outcome"], fund["prev"] = fund.year.map(nat).where(fund.outcome.notna()), prev.where(prev.notna(), fund.prev)
    jac = f["jac"]
    if jac is not None:
        jac = jac.copy()
        ok = jac.dv.notna() & jac.year.notna()
        jac.loc[ok, "dv"] = np.clip(50 + noise(jac.year[ok].values.astype(int), 14, 12), 3, 97)
    return dict(r=r, sen=sen, hh=hh, fund=fund, gov=gov, jac=jac, nat=nat)


def repaired(f):
    """The frames with R1 in the House universe."""
    with patched(HOUSE_DESIGN="repaired"):
        return {**f, "hh": B.house_universe(f["jac"])}


def fit(w, y, opts):
    with patched(**opts):
        import house_terms as HT
        t = (HT.History(w["hh"], w["jac"], w["nat"]), y) if opts["HOUSE_TERMS"] else None
        return B.fit_params(w["r"], w["sen"], w["hh"], w["fund"], [c for c in range(1998, y, 2)], gov=w["gov"], terms=t)


def forecast(w, y, p, opts, variant="polls_fundamentals"):
    with patched(**opts):
        return B.forecast_cycle(y, variant, p, w["r"], w["sen"], w["hh"], w["fund"], seed=y * 10 + 1, gov_u=w["gov"], seat_crps=True)


# ---------------------------------------------------------------- the checks
def check_a(f):
    """The default design's files, byte for byte."""
    tag, jp = "tmpcheck", B.jacobson_path()
    mine = [B.OUT / f"backtest_asof_{tag}{x}" for x in ("_races.csv", "_params.csv", ".json")]
    side = [jp.parent / f"backtest_asof_{tag}_races_jacobson.csv"] if jp else []
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            B.main(tag)
        for x in mine:
            ref = B.OUT / x.name.replace(f"_{tag}", "")
            say(x.read_text() == ref.read_text(), f"default run equals the committed {ref.name}")
        say(not (B.OUT / f"backtest_asof_{tag}_seats.json").exists(), "default run writes no seats file")
    finally:
        for x in mine + side:
            x.unlink(missing_ok=True)
    for kw in (dict(house_design="repaired"), dict(house_poll_weight="fitted"), dict(house_terms=("a",)), dict(senate_premium="window4"), dict(seeds=5), dict(seed_shift=1)):
        try:
            B.main(**kw)
            say(False, f"refused without --tag: {kw}")
        except SystemExit:
            say(True, f"refused without --tag: {kw}")
        finally:
            for k, v in OFF.items():
                setattr(B, k, v)


def check_b(f, terms):
    """Results of the target cycle and later are redrawn; its forecasts must not move. Redrawing the cycle before must move them."""
    f, opts = repaired(f), {**ON, "HOUSE_TERMS": terms}
    A = world(f, 1)
    if f["jac"] is not None:                         # a presidential-year row holds that year's own presidential vote, which is a result
        lean = lambda yr: B.house_universe(f["jac"].assign(dpres=f["jac"].dpres.where(f["jac"].year != yr, 50.0))).query("year == 2004").lean2.values  # noqa: E731
        was = B.house_universe(f["jac"]).query("year == 2004").lean2.values
        say(np.array_equal(lean(2004), was, equal_nan=True) and not np.array_equal(lean(2002), was, equal_nan=True), "2004: the lean is read from the 2002 row, not from 2004's own presidential vote")
    for y in (2004, 2006, 2012, 2024):
        W, E = world(f, 1, y, 2), world(f, 1, y - 2, 3)
        say(not np.allclose(A["hh"].actual[A["hh"].year == y].fillna(0), W["hh"].actual[W["hh"].year == y].fillna(0)), f"{y}: the redraw changes the cycle's own results")
        same, moves = True, []
        P, Q, R = (fit(x, y, opts) for x in (A, W, E))
        for v in B.VARIANTS:
            (ra, a), (rb, b), (_, e) = (forecast(x, y, p, opts, v) for x, p in ((A, P), (W, Q), (E, R)))
            cols = [c for c in a if c != "actual"]
            same &= a[cols].equals(b[cols]) and ra["national"] == rb["national"] and all(ra[c][k] == rb[c][k] for c in B.CHAMBERS if c in ra for k in ("seats_mean", "seats_p10", "seats_p90"))
            moves.append({c: bool((a.mu != e.mu)[a.chamber == c].any()) for c in B.CHAMBERS})
        num = lambda p: {k: x for k, x in p.items() if not k.startswith("_") and np.isscalar(x)}  # noqa: E731
        say(same and num(P) == num(Q), f"{y}: no forecast or parameter reads a result of {y} or later, all options on, terms {','.join(terms)}")
        say(all(all(m.values()) for m in moves), f"{y}: results of {y - 2} do reach all three offices (the test can see a change)")


def check_c(f):
    old, new = B.house_history_universe(), B.house_history_universe(True)
    mn = old.state == "MN"
    say(old[~mn].equals(new[~mn]) and old.drop(columns=["fit", "margin", "inc"]).equals(new.drop(columns=["fit", "margin", "inc"])), "R1: nothing changes outside Minnesota, or in another column")
    say(old.fit.equals(old.contested.astype(bool)) and old.modeled.equals(new.modeled), "R1: the default fit sample is the file's `contested`; the seats scored are the same")
    gained, flags = int((new.fit & ~old.fit).sum()), int((new.inc != old.inc).sum())
    say(gained > 0 and new.margin[new.fit].notna().all() and not (old.fit & ~new.fit).any(), f"R1: {gained} of {int(mn.sum())} Minnesota rows join the fit, all with a margin")
    say((new.inc[new.inc != old.inc] == 1).all() and (old.inc[new.inc != old.inc] == 0).all(), f"R1: {flags} open seats become +1 (BACKTEST.md says 41)")
    d = new[(new.inc != old.inc)]
    say((d.inc_ran & d.inc_party.isna() & (d.state == "MN")).all() and (new.inc[mn & (new.inc_party == "R")] == old.inc[mn & (old.inc_party == "R")]).all(), "R1: only DFL incumbents who ran; Republicans keep -1")
    a, b = B.house_universe(f["jac"]), repaired(f)["hh"]
    j = a.source == "jacobson"
    say(a[j].equals(b[j]), "R1: Jacobson's cycles are untouched")
    w = world(f, 1)
    with patched(**OFF):
        base = B.parity(w["r"], w["sen"], w["hh"][w["hh"].source == "house_history"], w["fund"])
    with patched(**ON):
        say(base == B.parity(w["r"], w["sen"], w["hh"][w["hh"].source == "house_history"], w["fund"]), "parity() on the frozen sample is the same with every option on")


def check_d(f):
    """R2's variances and covariances against the formula, on made-up districts."""
    n, w = 400_000, np.array([0.0, 0.0, 0.3, 0.6, 0.6, 0.98])
    p = dict(df_t=8.0, sigma_region=1.5, sigma_lean_slope=0.05, sd_nat_senate=3.0, h_g_nat=0.8)
    q = {**p, "h_sd_D": 3.5, "h_rho_D": 0.4}
    state = ["OH", "TX", "OH", "OH", "TX", "CA"]
    hou = pd.DataFrame({"mu": 0.0, "sd_race": 7.0, "state": state, "lean2": [0.0, 10, -10, 5, 0, 20], "w_spread": w})
    sen = pd.DataFrame({"mu": [1.0, -2], "sd_race": 6.0, "state": ["OH", "TX"], "lean": [-8.0, -14]})
    run = lambda par, h: B.simulate(np.random.default_rng(5), par, sen, h, 2.9, True, np.random.default_rng(6), 4.0)  # noqa: E731
    with patched(NSIM=n):
        a, b, u = run(p, hou), run(q, hou), run(q, hou.assign(w_spread=0.0))
    say(np.array_equal(a["senate"], b["senate"]), "R2: Senate draws identical")
    say(np.array_equal(a["house"][:, :2], b["house"][:, :2]) and np.array_equal(a["house"], u["house"]), "R2: an unpolled district's draws identical")
    G, D, rho = 0.8 * 2.9, 3.5, 0.4 * 2.9 / 4.0                    # the correlation shrinks with the fundamentals' part of H
    shared = np.outer(1 - w, 1 - w) * G ** 2 + np.outer(w, w) * D ** 2 + (np.outer(1 - w, w) + np.outer(w, 1 - w)) * rho * G * D
    reg = np.array([B.STATE_REGION[s] for s in state])
    lay = (reg[:, None] == reg[None, :]) * 1.5 ** 2 + 0.05 ** 2 * np.outer(hou.lean2, hou.lean2)
    want = shared + lay + np.diag(49 - np.diag(lay))
    got = np.cov(b["house"].T)
    say(np.abs(got - want).max() < 0.02 * 49, f"R2: variances and covariances match the formula (largest gap {np.abs(got - want).max():.2f} on a variance near 53)")
    say(abs(np.cov((b["house"] - a["house"])[:, 3], a["house"][:, 0])[0, 1] - (shared[3, 0] - G ** 2)) < 0.25, "R2: the change itself has the covariance expected with an unpolled district")
    # the estimate: a miss of SD 3 shared by 8 districts a cycle, each with 8 points of its own, correlated 0.5 with the generic ballot's
    rng, est = np.random.default_rng(12), []
    for _ in range(400):
        H = pd.Series(rng.normal(0, 1, 40), range(40))
        miss = 3 * (0.5 * H + np.sqrt(0.75) * rng.normal(0, 1, 40))
        c = np.repeat(np.arange(40), 8)
        est.append(B.house_poll_miss(pd.DataFrame({"cycle": c, "poll": 0.0, "act": miss.values[c] + rng.normal(0, 8, 320)}), H, 9.0)[:2])
    v, c = np.mean(np.square(est)[:, 0]), np.mean(est, 0)[1]
    say(abs(v - 9) < 0.5 and 0.45 < c < 0.55, f"R2: a planted miss of SD 3 comes back as {np.sqrt(v):.2f}, and a correlation of 0.50 as {c:.2f} (the raw correlation of the cycle means would give 0.36)")
    few = pd.DataFrame({"cycle": [1] * 6 + [2] * 6 + [3] * 4, "poll": 0.0, "act": 5.0})
    say(B.house_poll_miss(few, pd.Series([1.0, 2, 3], [1, 2, 3]), 9.0) == (9.0, 0.0, 2), "R2: with two cycles of five or more districts, the generic ballot's SD and no correlation")
    # through the harness, on simulated results: only polled districts' ranges move
    W = world(repaired(f), 4)
    opts = {**OFF, "HOUSE_DESIGN": "repaired"}
    for y in (2006, 2022):
        P = fit(W, y, opts)
        say(P["h_D_cycles"] == (y - 1998) // 2 and P["h_sd_D"] > 0 and abs(P["h_rho_D"]) <= 1, f"{y}: the district polls' miss is estimated on {P['h_D_cycles']} earlier cycles")
        (_, a), (_, b) = (forecast(W, y, x, opts) for x in ({k: v for k, v in P.items() if not k.startswith(("h_sd_D", "h_rho_D"))}, P))
        still = (a.chamber != "house") | (a.n_polls == 0)
        say(a[still].equals(b[still]) and a.mu.equals(b.mu) and (a.q10 != b.q10)[~still].all(), f"{y}: Senate, governor and unpolled House rows identical; no expected margin moves; polled districts' ranges do")


def check_e(f, terms):
    """A2's weight, and the frozen spread: with every candidate on, a race's range moves with its centre and keeps its width."""
    W = world(repaired(f), 5)
    base, full = {**OFF, "HOUSE_DESIGN": "repaired"}, {**ON, "HOUSE_TERMS": terms}
    for y in (2012, 2022):
        P, Q = fit(W, y, base), fit(W, y, full)
        say(all(P[k] == Q[k] for k in ("h_sd_district", "h_sd_D", "h_rho_D")) and P["h_sd_poll"] == Q["h_sd_poll_spread"], f"{y}: the baseline's spreads and shared errors are fitted without the terms")
        for v in B.VARIANTS:
            (ra, a), (rb, b) = forecast(W, y, P, base, v), forecast(W, y, Q, full, v)
            k = a.chamber != "governor"
            width = max(np.abs((a[q] - a.mu) - (b[q] - b.mu)).max() for q in ("q10", "q25", "q75", "q90"))
            say(a.sd_race.equals(b.sd_race) and width < 1e-9 and (a.mu != b.mu)[k].any() and a[~k].equals(b[~k]), f"{y}, {v}: every race keeps its spread and its simulated error with all candidates on; only centres move")
    for y in (2010, 2022):
        P = fit(W, y, {**OFF, "HOUSE_POLL_WEIGHT": "fitted"})
        for name, o in (("fitted", "fitted"), ("by_n", "by_n")):
            t = forecast(W, y, P, {**OFF, "HOUSE_POLL_WEIGHT": o})[1]
            t = t[(t.chamber == "house") & (t.n_polls > 0) & ((t.poll_avg - t.prior).abs() > 0.5)]
            w, c = (t.mu - t.prior) / (t.poll_avg - t.prior), np.clip(P["h_poll_w"], 0.02, 0.98)
            say(np.allclose(w, c) if o == "fitted" else (w < c - 1e-6).all(), f"{y}, {name}: every polled district's weight {'equals' if o == 'fitted' else 'is below'} the fitted one ({len(t)} districts)")


def check_f(f):
    """A5 finds a premium planted in simulated results, from the last four cycles only."""
    s, rng, cyc = f["sen"], np.random.default_rng(7), [2010, 2012, 2014, 2016]
    for pi in (0.0, 5.0):
        est = []
        for _ in range(200):
            shift = s.cycle.map({c: rng.normal(0, 5) for c in s.cycle.unique()})
            est.append(B.senate_premium(s.assign(actual=s.lean + shift + pi * s.inc + rng.normal(0, 8, len(s))), cyc))
        se = np.std(est) / np.sqrt(200)
        say(abs(np.mean(est) - pi) < 3.5 * se, f"A5: planted {pi}, mean of 200 estimates {np.mean(est):.2f} (standard error {se:.2f})")
    W = world(f, 6)
    y, o = 2018, {**OFF, "SENATE_PREMIUM": "window4"}
    P, Q = fit(W, y, o), fit(W, y, OFF)
    say(P["s_premium"] == B.senate_premium(W["sen"], cyc) and "s_premium" not in Q and all(P[k] == Q[k] for k in ("sd_senate_prior", "sd_senate_prior_unpolled", "prior_w")),
        "A5: fitted on the last four training cycles; the prior's SDs and weight stay")
    (_, a), (_, b) = forecast(W, y, Q, OFF), forecast(W, y, P, o)
    inc = W["sen"][W["sen"].cycle == y].inc.values
    k = a.chamber == "senate"
    say(np.allclose((b.prior - a.prior)[k], (P["s_premium"] - B.INC_SENATE) * inc) and a[~k].equals(b[~k]) and a.sd_race.equals(b.sd_race), "A5: moves the Senate prior by the change in the premium, and nothing else")


def check_g(f):
    rng = np.random.default_rng(8)
    brute = lambda x, s: np.mean([abs(a - s) for a in x]) - np.mean([abs(a - b) for a in x for b in x]) / 2  # noqa: E731
    ok = all(abs(B.crps(x, s) - brute(x, s)) < 1e-9 for x, s in ((rng.integers(200, 230, 300), 241), (rng.integers(0, 4, 300), 1), (np.full(50, 3), 3), (rng.normal(0, 9, 300), 2.5)))
    say(ok, "CRPS equals the sum over all pairs of draws")
    big = np.random.default_rng(9)
    for wide, s, want in ((23, 241, 20.0), (23, 218, 2.3), (34, 241, 17.8), (34, 218, 3.2)):
        got = B.crps(big.normal(216, wide / 2.5631, 200_000), s)
        say(abs(got - want) < 0.15, f"CRPS of BACKTEST.md's example, {wide} seats wide and a result of {s}: {got:.1f} (there {want})")
    t = pd.DataFrame({"state": ["OH", "OH", "TX", "TX", "TX", "WY", "CA", "CA"], "district": 1})
    live = np.array([1, 1, 1, 1, 0, 1, 1, 0], bool)
    win, won = rng.random((200, 8)) < 0.5, np.array([1, 0, 1, 1, 0, 0, 1, 1], bool)
    win[:, ~live] = won[~live]
    c, got = lambda i: brute(win[:, i].sum(1), won[i].sum()), B.seat_scores(t, win, won, live)
    say(np.allclose([got["total"], got["state"], got["region"]], [c(list(range(8))), np.mean([c([0, 1]), c([2, 3, 4])]), np.mean([c([0, 1]), c([2, 3, 4]), c([5, 6, 7])])]),
        "seat scores: the total, states with two or more modelled districts, and regions with any")


def check_h(f):
    """The adoption rule on made-up gaps, then compare() on made-up files."""
    cyc = list(range(2004, 2025, 2))
    per = lambda g, n=50: pd.DataFrame({"sum": np.array(g) * n, "size": n}, index=cyc)  # noqa: E731
    base = dict(office="house", counted=np.ones(11, bool), cover=(0.78, 0.79), spread=(0.25, 0.26), others={"senate": 0.0, "governor": 0.004}, bar=1.0)
    v = lambda g, **k: B.verdict(per=per(g), **{**base, **k})  # noqa: E731
    r = lambda x: "".join({True: "1", False: "0", None: "-"}[x[f"rule_{k}"]["pass"]] for k in (1, 2, 3, 4)) + str(int(x["all"]))  # noqa: E731
    good, mix = [-0.02] * 11, [-0.03, 0.01] * 5 + [-0.03]
    cases = [("a steady gain", v(good), "11111"), ("a gain of 0.004", v([-0.004] * 11), "01110"), ("carried by the first cycle", v([-0.3] + [-0.001] * 10), "01110"),
             ("6 of 11 cycles", v(mix), "10110"), ("6 of 11 for governors", v(mix, office="governor", others={}), "1-111"),
             ("7 of 11", v([-0.02] * 7 + [0.001] * 4), "10110"), ("8 of 11", v([-0.02] * 8 + [0.001] * 3), "11111"),
             ("3 of 5 counted, 4 needed", v([-0.02] * 9 + [0.001] * 2, counted=np.arange(11) >= 6), "10110"), ("4 of 5 counted", v([-0.02] * 10 + [0.001], counted=np.arange(11) >= 6), "11111"),
             ("no cycle counted", v(good, counted=np.zeros(11, bool)), "10110"),
             ("share inside 80% leaves the band", v(good, cover=(0.78, 0.74)), "11010"), ("outside, moving towards 80%", v(good, cover=(0.70, 0.72)), "11111"),
             ("seat spread off by 0.03 more", v(good, spread=(0.25, 0.28)), "11010"), ("seat spread off by 0.02 more", v(good, spread=(0.27, 0.29)), "11111"),
             ("another office 0.006 worse", v(good, others={"senate": 0.006}), "11100")]
    for name, x, want in cases:
        say(r(x) == want, f"rules 1 to 4 and all, {name}: {r(x)}")
    g = [-0.10, 0.03] * 5 + [-0.10]
    z = v(g)["rule_1"]
    ratio = z["gain"] / z["sd"]
    say(v(g, bar=ratio - 0.1)["rule_1"]["pass"] and not v(g, bar=ratio + 0.1)["rule_1"]["pass"], f"rule 1's bar is in SDs over redrawn cycles (a gain of {ratio:.1f} SD passes below that and fails above)")
    m = lambda e, l, **k: B.verdict(per=per(l), per_margin=per(e), **{**base, **k})  # noqa: E731
    mixed = [-9, 4] * 5 + [-9]
    for name, x, want in (("margin form, a gain and log loss level", m([-2.0] * 11, [0.0] * 11), "11111"), ("margin form, log loss 0.004 worse", m([-2.0] * 11, [0.004] * 11), "11111"), ("margin form, log loss 0.006 worse", m([-2.0] * 11, [0.006] * 11), "01110"),
                          ("margin form, rule 2 by margin error", m([-2.0] * 7 + [0.1] * 4, good), "10110"), ("margin form, 1.5 SD not met", m(mixed, good, bar=9.0), "00110")):
        say(r(x) == want, f"rules 1 to 4 and all, {name}: {r(x)}")
    for name, x, want in (("no harm, a loss within one SD", m([4, -3.5] * 5 + [4], [0.004] * 11, harm=True), "1-111"), ("no harm, a steady loss", m([2.0] * 11, [0.0] * 11, harm=True), "0-110"),
                          ("no harm, log loss 0.006 worse", m([-2.0] * 11, [0.006] * 11, harm=True), "0-110")):
        say(r(x) == want, f"rules 1 to 4 and all, {name}: {r(x)}")
    # made-up files: 30 districts a cycle, two seeds
    rng = np.random.default_rng(10)
    n = 30
    t = pd.DataFrame([dict(cycle=c, variant=x, chamber=ch, race=f"{ch}{i}") for c in cyc for x in B.VARIANTS for ch in ("senate", "house") for i in range(n)])
    t["mu"], t["competitive"] = rng.uniform(-14, 14, len(t)).round(4), True
    t["actual"] = (t.mu + rng.normal(0, 8, len(t))).round(4)
    for s in ("", "_s2"):
        t["p_dem" + s], t["q10" + s], t["q90" + s] = rng.uniform(0.1, 0.9, len(t)).round(4), t.mu - 9, t.mu + 9
    t["q25"], t["q75"] = t.mu - 5, t.mu + 5
    u = t.copy()
    house, k = u.chamber == "house", t.groupby(["cycle", "variant", "chamber"]).cumcount()
    for s, up in (("", 0.06), ("_s2", 0.02)):
        u.loc[house, "p_dem" + s] = (u["p_dem" + s] + np.where(u.actual > 0, up, -up))[house]
    u.loc[house & (k < np.where(u.cycle == 2008, 19, 20)) & (u.cycle <= 2014), "mu"] += 0.1       # 2008 has 19 districts that move, 2016 on none
    seats = lambda s: {"scores": {x: {c: {"house": {"pit": [.3, .4], "total": [s, s + 1], "state": [s, s], "region": [s, s]}, "senate": {"pit": [.3, .4], "total": [2, 2]}} for c in cyc} for x in B.VARIANTS}}  # noqa: E731
    old = {"scores": {x: {ch: {"seats": {"pit_spread": 0.2, "rmse": 1.0}} for ch in ("senate", "house")} for x in B.VARIANTS}}
    with tempfile.TemporaryDirectory() as d, patched(OUT=Path(d), jacobson_path=lambda: None):
        for name, x, s in (("ref", t, 6.0), ("new", u, 5.5)):
            x.to_csv(Path(d) / f"backtest_asof_{name}_races.csv", index=False)
            (Path(d) / f"backtest_asof_{name}_seats.json").write_text(json.dumps(seats(s)))
            (Path(d) / f"backtest_asof_{name}.json").write_text(json.dumps(old))
        with contextlib.redirect_stdout(io.StringIO()) as txt:
            B.compare("new", "ref", 1.5)
            o = json.loads((Path(d) / "backtest_asof_new_vs_ref.json").read_text())
            B.compare("new", "ref", 1.5, "margin")
            o2 = json.loads((Path(d) / "backtest_asof_new_vs_ref.json").read_text())
            B.compare("new", "ref", 1.5, "crps_harm")
            o3 = json.loads((Path(d) / "backtest_asof_new_vs_ref.json").read_text())["verdict"]["house"]
            for name, s in (("ref", 1.0), ("new", 2.0)):
                (Path(d) / f"backtest_asof_{name}_density.json").write_text(json.dumps({"scores": {x: {c: {"spread": 30 * s, "races": 30, "region": s + 0.01 * (c % 8), "state": -s} for c in cyc} for x in B.VARIANTS}}))
            try:
                B.compare("new", "ref", 1.0, "spread")
                refused = False
            except SystemExit:
                refused = True
            u.assign(mu=t.mu).to_csv(Path(d) / "backtest_asof_new_races.csv", index=False)         # the same centres
            o5 = []
            for form in ("spread", "region", "state_harm"):
                B.compare("new", "ref", 1.0, form)
                o5.append(json.loads((Path(d) / "backtest_asof_new_vs_ref.json").read_text())["verdict"]["house"])
            u.to_csv(Path(d) / "backtest_asof_new_races.csv", index=False)
            B.compare("ref", "new", 1.5, "crps")
            o4 = json.loads((Path(d) / "backtest_asof_ref_vs_new.json").read_text())["verdict"]["house"]
    h = (t.variant == "polls_fundamentals") & house
    won = t.actual > 0
    ll = lambda q: -np.log(np.where(won, q, 1 - q))  # noqa: E731
    gap = np.mean([(ll(u["p_dem" + s]) - ll(t["p_dem" + s]))[h].mean() for s in ("", "_s2")])
    w = o["verdict"]["house"]
    say(list(o["verdict"]) == ["house"] and o["seeds"] == 2 and abs(-w["rule_1"]["gain"] - gap) < 1e-9, "compare: the gap is averaged over both seeds, and an office that did not move gets no verdict")
    e = ((t.actual - t.mu) ** 2 - (u.actual - u.mu) ** 2)
    M, late = o["polls_fundamentals/house"]["margin"], h & (t.cycle >= 2014)
    say(abs(M["all"]["squared_error"]["gain"] - e[h].mean()) < 1e-9 and abs(M["2014_on_reported_only"]["squared_error"]["gain"] - e[late].mean()) < 1e-9 and M["2014_on_reported_only"]["squared_error"]["cycles"] == 6
        and M["all"]["winners_called"] == [int(((x.mu > 0) == won)[h].sum()) for x in (t, u)], "compare: the gain in squared margin error and the winners called, on all cycles and on 2014 to 2024")
    say(o2["verdict"]["house"]["rule_1"]["form"] == "margin" and abs(o2["verdict"]["house"]["rule_1"]["gain"] - e[h].mean()) < 1e-9 and w["rule_1"]["form"] == "logloss", "compare: --rule1 margin reads the squared margin error")
    say([(abs(x["rule_1"]["gain"] - g) < 1e-9, x["rule_1"]["form"], x["rule_1"]["pass"], x["rule_2"]["pass"]) for x, g in ((o3, 0.5), (o4, -0.5))]
        == [(True, "seat CRPS, no harm", True, None), (True, "seat CRPS, bar", False, None)], "compare: --rule1 crps_harm and crps read the House total's CRPS, with its sign")
    say(not B.verdict_density(per([0.0] * 11), (0.09, 0.1, None, 11), (0.0, 0.1), (0.8, 0.8), (0.25, 0.25), {}, 1.0, False)["all"], "a gain of 0.9 SD fails a bar of 1")
    say(refused, "compare: these scores are refused between runs whose House centres differ")
    say([(round(x["rule_1"]["gain"], 9), x["rule_1"]["pass"], x["rule_2"]["pass"], x["rule_1"]["house_total_crps"][0]) for x in o5] == [(1.0, True, True, 0.5), (1.0, True, None, 0.5), (-1.0, False, None, 0.5)],
        "compare: --rule1 spread, region and state_harm read the density files, per district and per cycle, with their sign")
    say(w["rule_2"]["cycles_counted"] == [2004, 2006, 2010, 2012, 2014] and w["rule_2"]["needed"] == 4, "compare: rule 2 counts the cycles with 20 districts moved by 0.1, not the one with 19")
    say(np.allclose(w["rule_3"]["seat_spread"], 0.15) and w["rule_1"]["bar_in_sd"] == 1.5, "compare: the seat spread comes from both seeds; the bar is the one asked for")
    say(abs(o["seat_crps"]["house_total"]["gain"] - 0.5) < 1e-9 and o["seat_crps"]["house_total"]["sd"] == 0 and o["seat_crps"]["senate_total"]["gain"] == 0 and "adoption rule" in txt.getvalue(),
        "compare: the CRPS gain is the old score less the new one")


def check_i(f, terms):
    """main() and compare() from end to end on simulated results, with every option on and two seeds, three cycles."""
    w, base = world(repaired(f), 11), {}
    natl = pd.DataFrame({"year": w["nat"].index, "two_party_margin_D": w["nat"].values})
    read = lambda x, *a, **k: natl.copy() if str(x).endswith("house_national_vote.csv") else READ_CSV(x, *a, **k)  # noqa: E731
    cov = B.coverage
    with tempfile.TemporaryDirectory() as d:
        jp = Path(d) / "side" / "x.xlsx"
        jp.parent.mkdir(); jp.write_bytes(b"x")
        fake = dict(OUT=Path(d), jacobson_path=lambda: jp, jacobson_raw=lambda: w["jac"], load_polls=lambda: w["r"].copy(), senate_universe=lambda r: w["sen"].copy(),
                    link_senate=lambda r, u: r, house_universe=lambda j, lean="cook": w["hh"].copy(), fundamentals_table=lambda: w["fund"].copy(), governor_universe=lambda: w["gov"].copy(),
                    coverage=lambda *a: [x for x in cov(*a) if x["cycle"] in (2004, 2014, 2024)], parity_governor=lambda: [], parity=lambda *a: [], wayback_check=lambda r: {})
        pd.read_csv = read
        try:
            with patched(**fake, **OFF), contextlib.redirect_stdout(io.StringIO()):
                B.main("one", house_design="repaired")
                B.main("ref", house_design="repaired", seeds=2)
                B.main("new", house_design="repaired", house_poll_weight="fitted", house_terms=terms, senate_premium="window4", seeds=2)
                B.compare("new", "ref", 1.5)
        finally:
            pd.read_csv = READ_CSV
        get = lambda n: pd.concat([READ_CSV(Path(d) / f"backtest_asof_{n}_races.csv"), READ_CSV(jp.parent / f"backtest_asof_{n}_races_jacobson.csv")])  # noqa: E731
        one, two, seats, o = get("one"), get("ref"), json.loads((Path(d) / "backtest_asof_ref_seats.json").read_text()), json.loads((Path(d) / "backtest_asof_new_vs_ref.json").read_text())
        in_repo = READ_CSV(Path(d) / "backtest_asof_new_races.csv")
    say(one.equals(two[one.columns]) and (two.p_dem != two.p_dem_s2).any(), "the first seed is the one-seed run, and the second differs")
    s = seats["scores"]["polls_fundamentals"]
    say(set(s) == {"2004", "2014", "2024"} and all(len(s[c]["house"][k]) == 2 for c in s for k in ("total", "state", "region", "pit")), "the seats file has every cycle and seed")
    say(not ((in_repo.chamber == "house") & (in_repo.cycle == 2004)).any(), "2004's districts stay beside Jacobson's file")
    say(set(o["verdict"]) == {"house", "senate"} and set(o["seat_crps"]) == {"house_total", "house_state", "house_region", "senate_total"}, "compare gives a verdict on the House and the Senate, and four CRPS gains")



def check_j(f, terms):
    """CM-12, the House-wide error: its estimates on simulated errors, its draws, its verdict, and no reading ahead."""
    import importlib
    stubbed = sys.modules.pop("house_terms", None)
    HT, HW = importlib.import_module("house_terms"), importlib.import_module("house_wide")
    # estimates: errors made up on the real districts, with known sizes
    f = repaired(f)
    w = world(f, 1)
    h, rng = HT.History(w["hh"], w["jac"], w["nat"]), np.random.default_rng(3)
    years = [t for t in h.years if t >= 1984]
    H = pd.Series({t: 0.0 for t in years})
    err, got = {}, {k: [] for k in ("size", "zero", "link", "fade", "L", "flat")}
    h.error = lambda t: err.get(t)
    def play(C, L=None, rho=0.0):  # noqa: E306
        h.kept.clear()
        for t in years:
            d = h.D[t]
            H[t] = rng.normal()
            c = C * (rho * H[t] + np.sqrt(1 - rho ** 2) * rng.normal())
            err[t] = c * (HW.shape(d.lean, L) if L else 1) + rng.normal(0, 3, d.g.max() + 1)[d.g] + rng.normal(0, 8, d.n)
    for _ in range(60):
        play(3.2, rho=0.6); got["size"].append(HW.size(h, 2026)[0]); got["link"].append(HW.link(h, 2026, H)); got["flat"].append(HW.fade(h, 2026)[1])
        play(0.0); got["zero"].append(HW.size(h, 2026)[0])
        play(3.2, L=30); a = HW.fade(h, 2026); got["fade"].append(a[0]); got["L"].append(a[1])
    ms = lambda k: float(np.sqrt(np.mean(np.square(got[k]))))  # noqa: E731
    say(abs(ms("size") - 3.2) < 0.25 and ms("zero") < 0.7, f"a planted size of 3.2 comes back as {ms('size'):.2f}, and one of 0 as {ms('zero'):.2f} (RMS)")
    say(abs(np.mean(got["link"]) - 0.6) < 0.1 and HW.link(h, 2006, H) == 0.0, f"a planted link of 0.60 comes back as {np.mean(got['link']):.2f}, and it is zero with four cycles")
    say(abs(ms("fade") - 3.2) < 0.4 and 24 < np.median(got["L"]) < 37 and np.median(got["flat"]) > 100, f"a planted fade (3.2, L 30) comes back as {ms('fade'):.2f}, L {np.median(got['L']):.0f}; without one L is {np.median(got['flat']):.0f}")
    # T0's figures by cycle are already published: the same estimator on them, compared and not printed
    pub = json.loads((B.ROOT / "data/postmortem/house_history_tests.json").read_text())["cycles"]
    real = HT.History(f["hh"], f["jac"], READ_CSV(B.ROOT / "data/interim/house_national_vote.csv").set_index("year").two_party_margin_D)
    gap = max(abs(HW.misses(real, 2006)[t][0] - pub[str(t)]["c"]) for t in HW.misses(real, 2006))
    say(gap < 0.35, f"the misses to 2004 are T0's (largest gap {gap:.2f} points; Minnesota's repair and rounding)")
    # draws
    base, wide = {**ON, "HOUSE_TERMS": ("par",)}, {**ON, "HOUSE_TERMS": ("par",), "HOUSE_WIDE": ("plain",)}
    fit_ = lambda w, y, o: patched_fit(w, y, o, HT)  # noqa: E731
    P, Q = fit_(w, 2018, base), fit_(w, 2018, wide)
    (ra, a), (rb, b) = forecast(w, 2018, P, base), forecast(w, 2018, Q, wide)
    say(a[a.chamber != "house"].equals(b[b.chamber != "house"]) and a[["mu", "sd_race"]].equals(b[["mu", "sd_race"]]) and not a.equals(b), "Senate and governors identical; House centres and race spreads do not move")
    say(all(P[k] == Q[k] for k in P if np.isscalar(P[k])), "no other parameter changes")
    p = dict(df_t=8.0, sigma_region=0.5, sigma_lean_slope=0.0, sd_nat_senate=3.0, h_g_nat=0.8, h_sd_D=2.5, h_rho_D=0.4)
    wt = np.array([0, 0, 0.6, 0.9])
    hou = pd.DataFrame({"mu": 0.0, "sd_race": 7.0, "state": ["OH", "TX", "CA", "NY"], "lean2": [0.0, 30, 0, 30], "w_spread": wt})
    sen = pd.DataFrame({"mu": [1.0], "sd_race": 6.0, "state": ["OH"], "lean": [-8.0]})
    run = lambda q: B.simulate(np.random.default_rng(5), q, sen, hou, 2.9, True, np.random.default_rng(6), 4.0, np.random.default_rng(7))["house"]  # noqa: E731
    with patched(NSIM=400_000):
        o = run(p)
        for q, r_, L in (({"h_sd_C": 3.2}, 0, None), ({"h_sd_C": 3.2, "h_rho_C": 0.5}, 0.5 * 2.9 / 4.0, None), ({"h_sd_C": 3.2, "h_L_C": 30.0}, 0, 30.0)):
            d = run({**p, **q}) - o
            v = (1 - wt) * (np.exp(-(hou.lean2.values / L) ** 2) if L else 1) * 3.2
            ok = np.abs(np.cov(d.T) - np.outer(v, v)).max() < 0.15 and abs(np.cov(d[:, 0], o[:, 0])[0, 1] - 3.2 * r_ * 0.8 * 2.9) < 0.15
            say(ok, f"draws with {q}: one shared draw at (1 - w){' x fade' if L else ''}, covariance with the national error as planned")
    # no reading ahead
    for y in (2004, 2012, 2024):
        W, E = world(f, 1, y, 2), world(f, 1, y - 2, 3)
        o = {**wide, "HOUSE_WIDE": ("link", "fade")}
        A, Z, R = (fit_(x, y, o) for x in (w, W, E))
        k = ("h_sd_C", "h_rho_C", "h_L_C")
        g = fit_(w, y, wide)["h_sd_C"], fit_(W, y, wide)["h_sd_C"], fit_(E, y, wide)["h_sd_C"]
        say(all(A[x] == Z[x] for x in k) and g[0] == g[1] and g[0] != g[2] and (y == 2004 or all(A[x] != R[x] for x in ("h_sd_C", "h_rho_C"))), f"{y}: the size, link and fade read nothing from {y} or later; they do read {y - 2}")
    say(fit_(w, 2006, {**wide, "HOUSE_WIDE": ("link",)})["h_rho_C"] == 0 and fit_(w, 2008, {**wide, "HOUSE_WIDE": ("link",)})["h_rho_C"] != 0, "the link starts with five cycles, in 2008")
    # through the forecast itself: C has a stream of its own
    seen = {}
    real_sim = B.simulate
    def spy(rng, p, sen, hou, sd_nat, do, rng_d=None, sd_polls=None, rng_c=None, rng_l=None):  # noqa: E306
        seen["u"], seen["c"] = (np.random.default_rng(g.bit_generator.seed_seq.entropy).standard_normal(5) for g in (rng_d, rng_c))
        seen["r"] = np.random.default_rng(rng.bit_generator.seed_seq.entropy).standard_normal(5)
        return real_sim(rng, p, sen, hou, sd_nat, do, rng_d, sd_polls, rng_c, rng_l)
    with patched(simulate=spy):
        forecast(w, 2018, fit_(w, 2018, {**wide, "HOUSE_WIDE": ("link", "fade")}), wide)
    say(not np.allclose(seen["u"], seen["c"]) and not np.allclose(seen["r"], seen["c"]), "C, D and the national draw have separate random streams in the forecast, link and fade together")
    # the verdict
    cyc = list(range(2004, 2025, 2))
    per = lambda v: pd.DataFrame({"sum": np.full(11, v * 50), "size": 50}, index=cyc)  # noqa: E731
    v = lambda ll, seat, harm, cover=(0.81, 0.83), spread=(0.33, 0.27): B.verdict("house", per(ll), np.zeros(11, bool), cover, spread, {}, 1.5, None, harm, seat)["all"]  # noqa: E731
    say([v(0, (-0.09, 0.1), True), v(0, (-0.11, 0.1), True), v(0.006, (0.5, 0.1), True), v(0.004, (0.5, 0.1), True), v(0, (0.5, 0.1), True, (0.81, 0.86)), v(0, (0.5, 0.1), True, spread=(0.26, 0.20)),
         v(0, (0.16, 0.1), False), v(0, (0.14, 0.1), False)] == [True, False, False, True, False, False, True, False], "the verdict on the seat total: each leg of no harm, and the 1.5 SD bar")
    if stubbed is not None:
        sys.modules["house_terms"] = stubbed



def check_k(f, terms):
    """CM-6 and CM-2, the spread and the region and state layers: estimates, draws, scores, verdicts, and no reading ahead."""
    import importlib
    from scipy import stats
    stubbed = sys.modules.pop("house_terms", None)
    HT, HW = importlib.import_module("house_terms"), importlib.import_module("house_wide")
    f = repaired(f)
    w = world(f, 1)
    h, rng = HT.History(w["hh"], w["jac"], w["nat"]), np.random.default_rng(4)
    years, err = [t for t in h.years if t >= 1984], {}
    h.error = lambda t: err.get(t)
    reg = {t: np.array([B.REGIONS.index(B.STATE_REGION.get(k[:2], "South")) for k in h.D[t].key]) for t in years}
    got = {}
    for sr, ss in ((2.0, 3.0), (0.0, 3.0), (0.0, 0.0), (2.0, 0.0)):
        a = []
        for _ in range(60):
            h.kept.clear()
            for t in years:
                d = h.D[t]
                err[t] = rng.normal(0, 5) + rng.normal(0, 1, 4)[reg[t]] * sr + rng.normal(0, 1, d.g.max() + 1)[d.g] * ss + rng.normal(0, 8, d.n)
            a.append((*HW.layers(h, 2026, ("region", "state")), *HW.layers(h, 2026, ("region",)), *HW.layers(h, 2026, ("state",))))
        got[sr, ss] = np.sqrt((np.array(a) ** 2).mean(0))
    x = got[2.0, 3.0]
    say(abs(x[0] - 2) < 0.2 and abs(x[1] - 3) < 0.2 and got[0.0, 3.0][0] < 0.7 and abs(got[0.0, 3.0][1] - 3) < 0.2 and got[0.0, 0.0][:2].max() < 0.8 and abs(got[2.0, 0.0][0] - 2) < 0.2,
        f"planted regions 2 and states 3 come back as {x[0]:.2f} and {x[1]:.2f}; regions of 0 beside states of 3 as {got[0.0, 3.0][0]:.2f}")
    say(x[2] == x[0] and x[3] == 0 and x[4] == 0 and x[5] > x[1], f"regions alone are fitted net of states; states alone take in the regions ({x[5]:.2f})")
    # the restricted likelihood against the full matrices, one small cycle
    st, r0, e = np.array(list("aaabbccccd")), np.array(list("xxxxxyyyyy")), rng.normal(0, 5, 10)
    m_ = pd.Series(e).groupby(st).transform("mean").values
    s2, ll = ((e - m_) ** 2).sum() / 6, HW.layer_likelihood(e, st, r0)
    def full(i, j):  # noqa: E306
        V = HW.V_GRID[i] * (r0[:, None] == r0) + HW.V_GRID[j] * (st[:, None] == st) + s2 * np.eye(10)
        P, one = np.linalg.inv(V), np.ones(10)
        return -0.5 * (np.linalg.slogdet(V)[1] + np.log(one @ P @ one) + e @ P @ e - (one @ P @ e) ** 2 / (one @ P @ one))
    say(abs((ll[20, 30] - ll[0, 0]) - (full(20, 30) - full(0, 0))) < 1e-8 and abs((ll[5, 60] - ll[0, 0]) - (full(5, 60) - full(0, 0))) < 1e-8, "the restricted likelihood equals the one from full matrices")
    # the spread: cycle means and A1's points taken out, three cycles only
    n = 4000
    d = pd.concat([pd.DataFrame({"year": y, "lean2": rng.uniform(-30, 30, n), "inc": rng.integers(-1, 2, n), "c": c, "s": s, "o": rng.normal(0, 4, n)}) for y, c, s in ((2010, 0, 20), (2012, 6, 6), (2014, -6, 6), (2016, 1, 6))], ignore_index=True)
    d["margin"] = d.lean2 + 5 * d.inc + d.c + d.o + rng.normal(0, 1, len(d)) * d.s
    say(abs(HW.spread(d, [2010, 2012, 2014, 2016], d.o.values) - 6) < 0.15 and HW.spread(d, [2010, 2012, 2014, 2016], 0 * d.o.values) > 6.8, "the spread leaves out the fourth cycle back, each cycle's mean and A1's points")
    # through the forecast
    one = {**ON, "HOUSE_TERMS": ("par",), "HOUSE_WIDE": ("plain",)}
    three, lay = {**one, "HOUSE_SPREAD": "three"}, {**one, "HOUSE_SPREAD": "three", "HOUSE_LAYERS": ("region", "state")}
    fit_ = lambda w, y, o: patched_fit(w, y, o, HT)  # noqa: E731
    P, Q, R = (fit_(w, 2018, o) for o in (one, three, lay))
    R.update(h_sd_R=2.0, h_sd_S=3.0)
    keep = {}
    real_sim = B.simulate
    def spy(rng, p, sen, hou, *a):  # noqa: E306
        keep["h"], keep["a"] = hou.copy(), a
        keep["m"] = real_sim(rng, p, sen, hou, *a)
        return keep["m"]
    out = []
    with patched(simulate=spy):
        for p, o in ((P, one), (Q, three), (R, lay)):
            rs, t = forecast(w, 2018, p, o)
            out.append((rs, t, dict(keep)))
    (r1, a, _), (r2, b, _), (r3, c, k3) = out
    hs = a.chamber == "house"
    say(np.allclose(b.sd_race[hs] / a.sd_race[hs], Q["h_sd_district_3"] / Q["h_sd_district"]) and a.mu.equals(b.mu) and a[~hs].equals(b[~hs]), "C1 scales every district's spread alike; centres, Senate and governors stay")
    say(c.sd_race.equals(b.sd_race) and c.mu.equals(b.mu) and c[~hs].equals(b[~hs]) and not c.equals(b), "the layers move no centre, spread, Senate race or governor")
    # the draws of the whole model against covariance(), which the scores use
    H = k3["h"]
    H = H[H.modeled.values].reset_index(drop=True)
    pick = [int(i) for i in np.r_[np.where((H.n > 0).values)[0][:12], np.where((H.n == 0).values)[0][:28]]]
    q = H.iloc[pick]
    with patched(NSIM=300_000):
        seeds = [np.random.default_rng(s) for s in range(20, 25)]
        m = real_sim(seeds[0], R, w["sen"].query("cycle == 2018").assign(mu=0.0, sd_race=5.0), q, k3["a"][0], True, seeds[1], k3["a"][3], seeds[2], seeds[3:])["house"]
    V = HW.covariance(q, R, k3["a"][0], k3["a"][3], np.array([B.STATE_REGION.get(s, "South") for s in q.state]))
    got_, off = np.cov(m.T), ~np.eye(len(q), dtype=bool)
    say(np.abs(got_ - V)[off].max() < 0.6 and np.abs(np.diag(got_) / np.diag(V) - 1).max() < 0.05, f"the simulation's covariances are the ones the scores use (largest gap {np.abs(got_ - V)[off].max():.2f}, polled and unpolled districts, all layers on)")
    old = {k: v for k, v in R.items() if k not in ("h_sd_R", "h_sd_S")} | {"sigma_region": 2.0}
    rg = np.array([B.STATE_REGION.get(s, "South") for s in q.state])
    with patched(NSIM=300_000):
        m = real_sim(np.random.default_rng(30), old, w["sen"].query("cycle == 2018").assign(mu=0.0, sd_race=5.0), q, k3["a"][0], True, np.random.default_rng(31), k3["a"][3], np.random.default_rng(32))["house"]
    say(np.abs(np.cov(m.T) - HW.covariance(q, old, k3["a"][0], k3["a"][3], rg))[off].max() < 0.6, "the same without the House layers and with a statewide region term")
    say(len({tuple(np.random.default_rng(g.bit_generator.seed_seq.entropy).standard_normal(3)) for g in (k3["a"][2], k3["a"][4], *k3["a"][5])}) == 4, "D, C, regions and states each have a random stream of their own")
    G = H[H.actual.notna()].assign(e=lambda x: x.actual - x.mu)
    nr, cp = G[G.lean2.abs() <= 20], G[G.mu.abs() <= 15]
    vv = HW.covariance(nr, R, k3["a"][0], k3["a"][3], np.array([B.STATE_REGION.get(s, "South") for s in nr.state]))
    dn = r3["house"]["density"]
    say(len(set(nr.index) - set(cp.index)) > 0 and abs(dn["state"] - HW.group_density(nr.e.values, nr.state.values, vv, 2)) < 1e-9 and abs(dn["region"] - HW.group_density(nr.e.values, nr.state.map(lambda s: B.STATE_REGION.get(s, "South")).values, vv)) < 1e-9
        and abs(dn["spread"] - stats.t.logpdf(cp.e - cp.e.mean(), R["df_t"], scale=cp.sd_race * np.sqrt((R["df_t"] - 2) / R["df_t"])).sum()) < 1e-9 and dn["races"] == len(cp), "the forecast's three scores equal a direct calculation, each on its own districts")
    say(np.allclose(np.diag(V), np.diag(HW.covariance(q, {**R, "h_sd_R": 0.0, "h_sd_S": 0.0}, k3["a"][0], k3["a"][3], np.zeros(len(q), int)))), "carved out: every race keeps its total variance")
    # the scores
    e, grp = rng.normal(0, 6, 9), np.array(list("aaabbbccd"))
    M = 25 * np.eye(9) + 9
    A = np.array([(grp == g) / (grp == g).sum() for g in "abc"])
    U = np.array([[1, -1, 0], [1, 1, -2]]) / np.sqrt([[2], [6]])
    want = stats.multivariate_normal.logpdf(U @ A @ e, np.zeros(2), U @ A @ M @ A.T @ U.T) + np.log(2 * np.pi)
    say(abs(HW.group_density(e, grp, M, 2) - want) < 1e-9 and abs(HW.group_density(e + 7, grp, M, 2) - want) < 1e-9, "the group score is the density of the differences between groups; a miss they all share does not move it")
    s = rng.uniform(4, 8, 9)
    say(abs(HW.race_density(e, s, 200000.0) - stats.norm.logpdf(e - e.mean(), 0, s).sum()) < 1e-3, "the spread's score is the t density, normal in the limit")
    # the last cycle before the target counts: a large shock by state in 2022 has to move 2024's layers
    hh2 = w["hh"].copy()
    k_ = hh2.year == 2022
    hh2.loc[k_, "actual"] += hh2.state[k_].map(dict(zip(sorted(set(hh2.state)), rng.normal(0, 25, hh2.state.nunique()))))
    hA, hB = HT.History(w["hh"], w["jac"], w["nat"]), HT.History(hh2, w["jac"], w["nat"])
    both = ("region", "state")
    say(HW.layers(hB, 2024, both)[1] > HW.layers(hA, 2024, both)[1] + 0.5 and HW.layers(hB, 2022, both) == HW.layers(hA, 2022, both), "the layers as of 2024 read 2022, and those as of 2022 do not")
    # no reading ahead
    for y in (2004, 2012, 2024):
        W, E = world(f, 1, y, 2), world(f, 1, y - 2, 3)
        A_, Z, X = (fit_(v, y, lay) for v in (w, W, E))
        ks = ("h_sd_R", "h_sd_S", "h_sd_district_3")
        say(all(A_[k] == Z[k] for k in ks) and A_["h_sd_district_3"] != X["h_sd_district_3"], f"{y}: the spread and the layers read nothing from {y} or later; the spread does read {y - 2}")
    # the verdict
    per = lambda v: pd.DataFrame({"sum": np.full(11, v * 50), "size": 50}, index=range(2004, 2025, 2))  # noqa: E731
    v = lambda dens, harm=False, ll=0.0, cr=(0.0, 0.1), cover=(0.83, 0.82): B.verdict_density(per(ll), dens, cr, cover, (0.27, 0.27), {"senate": 0.0}, 1.0, harm)["all"]  # noqa: E731
    say([v((0.11, 0.1, 8, 11)), v((0.11, 0.1, 7, 11)), v((0.09, 0.1, 11, 11)), v((0.11, 0.1, None, 11)), v((-0.09, 0.1, None, 11), True), v((-0.11, 0.1, None, 11), True), v((1, 0.1, 11, 11), ll=0.006), v((1, 0.1, 11, 11), cr=(-0.11, 0.1)),
         v((1, 0.1, 11, 11), cover=(0.83, 0.86))] == [True, False, False, True, True, False, False, False, False], "the verdict: the bar, 8 of 11, no harm, and each limit on harm")
    if stubbed is not None:
        sys.modules["house_terms"] = stubbed



def check_l(f, terms):
    """C2, the tails of House districts: the fitted shape, the draws, the score, and no reading ahead."""
    import importlib
    from scipy import stats
    stubbed = sys.modules.pop("house_terms", None)
    HT, HW = importlib.import_module("house_terms"), importlib.import_module("house_wide")
    rng = np.random.default_rng(6)
    def made(v, n=200, last=None):  # noqa: E306
        y = np.repeat([2010, 2012, 2014, 2016], n)
        d = pd.DataFrame({"year": y, "lean2": rng.uniform(-12, 12, 4 * n), "inc": rng.integers(-1, 2, 4 * n)})
        z = rng.standard_t(v, 4 * n) * np.sqrt((v - 2) / v) if v else rng.standard_normal(4 * n)
        z[:n] = rng.standard_t(3, n) * 20                                       # the fourth cycle back must not count
        return d.assign(margin=d.lean2 + d.inc + 6 * z)
    fit1 = lambda v: np.median([1 / HW.tails((d := made(v)), [2010, 2012, 2014, 2016], np.zeros(len(d))) for _ in range(80)])  # noqa: E731
    a, b, c = fit1(5), fit1(10), fit1(None)
    say(abs(a - 0.2) < 0.04 and abs(b - 0.1) < 0.035 and c < 0.03, f"planted shapes of 5, 10 and normal come back as {1 / a:.1f}, {1 / b:.1f} and {1 / max(c, 1e-6):.0f} degrees of freedom")
    d = made(None)
    o = rng.standard_t(2.5, len(d)) * 8                                         # A1's points, wild, and wild districts outside the band
    far = pd.DataFrame({"year": np.repeat([2012, 2014, 2016], 40), "lean2": np.tile([-60.0, 60.0], 60), "inc": 0})
    far["margin"] = far.lean2 + rng.standard_t(2.5, 120) * 15
    d2, o2 = pd.concat([d.assign(margin=d.margin + o), far], ignore_index=True), np.r_[o, np.zeros(120)]
    yrs = [2010, 2012, 2014, 2016]
    say(HW.tails(d2, yrs, o2) > 25 and HW.tails(d2, yrs, 0 * o2) < 6 and HW.tails(d2, yrs, o2, 1000.0) < 25, "the shape leaves out A1's points and the districts outside the band")
    z = rng.normal(0, 1, 7)
    say(np.allclose(HW.log_t(z, 5), stats.t.logpdf(z, 5, scale=np.sqrt(3 / 5))) and np.allclose(HW.log_t(z, 1e6), stats.norm.logpdf(z), atol=1e-4), "the density is a t with an SD of 1, normal in the limit")
    f = repaired(f)
    w = world(f, 1)
    base = {**ON, "HOUSE_TERMS": ("par",), "HOUSE_WIDE": ("plain",), "HOUSE_SPREAD": "three", "HOUSE_LAYERS": ("region",)}
    new = {**base, "HOUSE_TAILS": "fitted"}
    fit_ = lambda w, y, o: patched_fit(w, y, o, HT)  # noqa: E731
    P, Q = fit_(w, 2018, base), fit_(w, 2018, new)
    say(all(P[k] == Q[k] for k in P if np.isscalar(P[k])) and set(Q) - set(P) == {"h_df"}, "no other parameter changes")
    Q["h_df"] = 12.0
    (r1, s), (r2, t) = forecast(w, 2018, P, base), forecast(w, 2018, Q, new)
    h = s.chamber == "house"
    say(s[~h].equals(t[~h]) and s.mu.equals(t.mu) and s.sd_race.equals(t.sd_race) and not s.equals(t), "Senate, governors, House centres and spreads stay")
    x = t[h & t.competitive & t.actual.notna()]
    e = x.actual - x.mu
    say(abs(r2["house"]["density"]["spread"] - stats.t.logpdf(e - e.mean(), 12, scale=x.sd_race * np.sqrt(10 / 12)).sum()) < 1e-9 and r2["house"]["density"]["region"] == r1["house"]["density"]["region"], "the score takes the new shape, at the same spread; the region score does not move")
    hou = pd.DataFrame({"mu": 0.0, "sd_race": 6.0, "state": ["OH", "CA"], "lean2": 0.0, "w_spread": 0.0})
    sen = pd.DataFrame({"mu": [1.0], "sd_race": 6.0, "state": ["OH"], "lean": [-8.0]})
    p = dict(df_t=4.0, sigma_region=0.0, sigma_lean_slope=0.0, sd_nat_senate=3.0, h_g_nat=0.0)
    with patched(NSIM=400_000):
        o = [B.simulate(np.random.default_rng(5), {**p, **q}, sen, hou, 2.9, True)["house"][:, 0] for q in ({}, {"h_df": 10.0}, {"h_df": 1e6})]
    pol, q = hou.assign(w_spread=1.0, sd_race=0.01), {**p, "h_sd_D": 5.0, "h_rho_D": 0.0}
    with patched(NSIM=200_000):
        m = [B.simulate(np.random.default_rng(5), {**q, **k}, sen, pol, 2.9, True, np.random.default_rng(6), 4.0)["house"][:, 0] for k in ({}, {"h_df": 1e6})]
    say(np.abs(m[0] - m[1]).max() < 1, "the error that district polls share keeps its shape")
    q80 = lambda v: 6 * stats.t.ppf(0.9, v) * np.sqrt((v - 2) / v)  # noqa: E731
    say(all(abs(np.percentile(m, 90) - q80(v)) < 0.06 for m, v in zip(o, (4, 10, 1e6))) and all(abs(m.std() - 6) < 0.05 for m in o[1:]), f"draws: the same SD, and an 80% range that widens from {np.percentile(o[0], 90):.2f} to {np.percentile(o[1], 90):.2f} and {np.percentile(o[2], 90):.2f} points")
    for y in (2004, 2012, 2024):
        W, E = world(f, 1, y, 2), world(f, 1, y - 2, 3)
        E["hh"].loc[E["hh"].year == y - 2, "margin"] += np.where(rng.random((E["hh"].year == y - 2).sum()) < 0.03, 40, 0)
        A, Z, X = (fit_(v, y, new)["h_df"] for v in (w, W, E))
        say(A == Z and A != X, f"{y}: the shape reads nothing from {y} or later; it does read {y - 2}")
    if stubbed is not None:
        sys.modules["house_terms"] = stubbed


def patched_fit(w, y, opts, HT):
    with patched(**opts):
        return B.fit_params(w["r"], w["sen"], w["hh"], w["fund"], [c for c in range(1998, y, 2)], gov=w["gov"], terms=(HT.History(w["hh"], w["jac"], w["nat"]), y))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="a,b,c,d,e,f,g,h,i,j,k,l"); ap.add_argument("--terms", default="", help="house_terms.py's own terms, in b, e and i")
    a = ap.parse_args()
    if a.terms:
        import house_terms  # noqa: F401
    else:
        sys.modules["house_terms"] = stub()
    terms = tuple(a.terms.split(",")) if a.terms else ("a", "b")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        F = frames()
        for k in a.only.split(","):
            fn = globals()[f"check_{k}"]
            print(f"({k}) {(fn.__doc__ or '').splitlines()[0] if fn.__doc__ else ''}")
            fn(F, terms) if k in "beijkl" else fn(F)
    print(f"\n{'all passed' if not FAILED else str(len(FAILED)) + ' FAILED: ' + '; '.join(FAILED)}")
    sys.exit(bool(FAILED))
