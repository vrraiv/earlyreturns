"""SC-3: each chamber's 2026 error split two ways, the bias-adjusted version's gap in pieces, and state clustering in
the House. Rules pre-registered in README.md ("error_split.py (SC-3)") before the first run.

  chamber_split   for each published version and chamber: the scorecard's Brier split by layer (copied from
                  scorecard.json) beside the same Shapley split of the mean squared margin error, exact from the tables.
  bias_pieces     polls + fundamentals -> bias-adjusted, one piece at a time in the card's order (House 4, Senate 3):
                  mean error, RMSE and MSE exactly, Brier through forecast.simulate() on the frozen tables with that
                  step's change, 5 seeds with common random numbers.
  clustering      do 2026 House residuals cluster by state after the national, region and slope layers? Between-state
                  sum of squares within regions, residuals shuffled within region; outlier states named.
  largest_misses  the 20 contested House races with the largest absolute error (polls + fundamentals).

Reads data/final/, data/scorecard/ and data/interim/redistricting_watch.csv; importing forecast also reads its
parameters from data/processed/, which main() checks against data/final/. Writes data/postmortem/error_split.json
(built after the election).

    python src/postmortem/error_split.py              everything (a few minutes: 25 simulations)
    python src/postmortem/error_split.py --no-sim     skips the Brier steps of bias_pieces
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "model"))
import frozen as F  # noqa: E402
import scorecard_margins as SM  # noqa: E402
import forecast  # noqa: E402  (simulate() only; run() is never called: it reads post-election snapshots)

VERSIONS = F.VERSIONS
PF, BA = "polls_fundamentals", "polls_fundamentals_biasadj"
LAYERS = ("national", "region", "slope")
SEEDS = [2026, 2027, 2028, 2029, 2030]
N_PERM, PERM_SEED = 20_000, 20261220
N_MISSES = 20
SHAPLEY_W = {0: 1 / 3, 1: 1 / 6, 2: 1 / 3}   # three players: weight of a coalition of size |S| for a player outside it


def frames():
    """Senate and House frames as scorecard.py builds them: the frozen tables (every version's mu and sd), the
    scorecard's calls and fixed close-race set, and the settled margins through scorecard_margins.add_margins."""
    sc = F.scorecard()
    out = {}
    for ch in ("senate", "house"):
        base = F.races(PF, ch)
        keep = ["race_key", "state", "pvi", "n_polls", "poll_weight", "prior", "sd_race"] + (["fixed"] if ch == "house" else [])
        df = base[keep].copy()
        for v in VERSIONS:
            t = F.races(v, ch).set_index("race_key")
            df[f"mu_{v}"] = df.race_key.map(t.mu)
            df[f"sd_{v}"] = df.race_key.map(t.sd_race)
        r = pd.DataFrame(sc[ch]["races"]).set_index("race_key")
        df["contested"] = df.race_key.map(r.contested).astype(bool)
        df["called"] = df.race_key.map(r.called).astype(bool)
        df["y"] = df.race_key.map(r.y)
        for v in VERSIONS:
            df[v] = df.race_key.map(r[v])
        df, _ = SM.add_margins(df, ch)
        out[ch] = df
    return out["senate"], out["house"], sc


def known_values(df, L, ch, v):
    """Each race's realized value of the three shared layers, as estimated from version v's residuals."""
    nat = L[f"national_{ch}"]["miss"]
    reg = {g: x["mean"] for g, x in L["region"]["by_region"].items()}
    slope = L["slope"]["pooled"]["slope"]
    return {"national": np.full(len(df), nat), "region": df.region.map(reg).fillna(0.0).values,
            "slope": slope * df.lean.values}


def chamber_split(sen, hou, sc):
    """Shapley split of the mean squared margin error by layer, beside the scorecard's Brier split."""
    subsets = [frozenset(c) for k in range(4) for c in itertools.combinations(LAYERS, k)]
    BA_sc = sc["margins"]["brier_attribution"]["versions"]
    out = {}
    for v in VERSIONS:
        L = SM.layers(sen, hou, v)
        out[v] = {}
        for ch, df in (("senate", sen), ("house", hou)):
            d = df[df.contested & df.actual.notna()]
            e = (d.actual - d[f"mu_{v}"]).values
            kv = known_values(d, L, ch, v)
            M = {S: float(np.mean((e - sum(kv[k] for k in S)) ** 2)) if S else float(np.mean(e ** 2)) for S in subsets}
            full = frozenset(LAYERS)
            shap = {k: float(sum(SHAPLEY_W[len(S)] * (M[S] - M[S | {k}]) for S in subsets if k not in S)) for k in LAYERS}
            b = BA_sc[v][ch]
            out[v][ch] = {
                "n": int(len(d)),
                "margin": {"mse": M[frozenset()], "rmse": float(np.sqrt(M[frozenset()])), "mean_error": float(e.mean()),
                           "layers": {k: {"contribution": shap[k], "share": shap[k] / M[frozenset()]} for k in LAYERS},
                           "race": {"contribution": M[full], "share": M[full] / M[frozenset()]}},
                "brier": {"n": b["n"], "reported": b["reported"],
                          "layers": {k: {"contribution": b["layers"][k]["contribution"],
                                         "share": b["layers"][k]["contribution"] / b["reported"]} for k in LAYERS},
                          "race": {"contribution": b["race"]["contribution"], "share": b["race"]["contribution"] / b["reported"]},
                          "mc_gap": b["mc_gap"]},
                "layer_values": {"national": L[f"national_{ch}"]["miss"], "slope": L["slope"]["pooled"]["slope"],
                                 "region": {g: x["mean"] for g, x in L["region"]["by_region"].items()}}}
    return out


def constants():
    pf, ba = F.national(PF), F.national(BA)
    g = F.G_NAT
    b = json.loads((F.FINAL / "bias_analysis.json").read_text())["state"]["post2010_symmetric"]["slope"]
    return {"shift": ba["bias_shift"], "w0": pf["w_polls_national"], "w1": ba["w_polls_national"], "G_polls": pf["G_polls"],
            "F": pf["fundamentals_margin_D"], "dG": ba["G_used"] - pf["G_used"], "g_nat": g, "lean_slope": b,
            "sd_nat_house_pf": pf["sd_nat_house_used"], "sd_nat_house_ba": ba["sd_nat_house_used"],
            "sd_nat_senate": pf["sd_nat_senate_used"], "sigma_region": pf["sigma_region"]}


def piece_steps(C):
    """Cumulative expected margins after each piece, from the frozen polls + fundamentals tables. Asserts that the last
    step reproduces the bias-adjusted tables."""
    hp, hb = F.races(PF, "house"), F.races(BA, "house")
    sp, sb = F.races(PF, "senate"), F.races(BA, "senate")
    wd, s = hp.poll_weight.values, C["shift"]
    h_names = ["polls + fundamentals", "1 shift at the unadjusted weight", "2 higher weight on polls",
               "3 shift on district polls", "4 narrower national spread"]
    h_add = [(1 - wd) * C["g_nat"] * C["w0"] * s,
             (1 - wd) * C["g_nat"] * (C["w1"] - C["w0"]) * (C["G_polls"] + s - C["F"]),
             wd * s]
    h_mu = [hp.mu.values]
    for a in h_add:
        h_mu.append(h_mu[-1] + a)
    h_mu.append(h_mu[-1])                                   # piece 4 moves no expected margin
    assert np.allclose(h_mu[-1], hb.mu.values, atol=1e-9), "House pieces do not reproduce the bias-adjusted table"
    h_sd = [C["sd_nat_house_pf"]] * 4 + [C["sd_nat_house_ba"]]

    w = sp.poll_weight.values
    lean_adj = (sb.poll_avg - sb.poll_avg_raw).fillna(0.0).values
    lean = 2.0 * sp.pvi.values
    # the model gave the term to every polled race outside MULTI_CANDIDATE (forecast.senate_model); Michigan, at PVI 0,
    # carries it at zero. Reported centring: those 26 races. Beside it, the 25-race centring first agreed, which left
    # Michigan out of the mean on a miscount (README).
    term = (sp.n_polls.values > 0) & ~sp.state.isin(forecast.MULTI_CANDIDATE).values
    assert np.allclose(np.where(term, C["lean_slope"] * lean, 0.0), lean_adj, atol=1e-9)
    s_names = ["polls + fundamentals", "1 environment in the prior", "2 lean term: tilt", "3 lean term: level"]
    variants, info = {}, {}
    for lab, centre in (("centred_26", term), ("centred_25", lean_adj != 0)):
        Lbar = float(lean[centre].mean())
        # both pieces only on the races in this centring's set, so the tilt has mean zero over them (the 25-race
        # variant treats Michigan as carrying no term; its term is zero, so the end point is the same)
        tilt = np.where(centre, C["lean_slope"] * (lean - Lbar), 0.0)
        level = np.where(centre, C["lean_slope"] * Lbar, 0.0)
        s_add = [(1 - w) * C["dG"], w * tilt, w * level]
        s_mu = [sp.mu.values]
        for a in s_add:
            s_mu.append(s_mu[-1] + a)
        assert np.allclose(s_mu[-1], sb.mu.values, atol=1e-9), "Senate pieces do not reproduce the bias-adjusted table"
        variants[lab] = s_mu
        info[lab] = {"n_in_centre": int(centre.sum()), "mean_lean": Lbar, "level_on_poll_avg": C["lean_slope"] * Lbar}
    info["n_with_term"] = int(term.sum())
    return {"house": (h_names, h_mu, h_sd), "senate": (s_names, variants["centred_26"]),
            "senate_alt": (s_names, variants["centred_25"]), "senate_lean": info}


def bias_pieces(sen, hou, sc, run_sim=True):
    C = constants()
    P = piece_steps(C)
    hp, sp = F.races(PF, "house"), F.races(PF, "senate")
    out = {"constants": C, "senate_lean": P["senate_lean"], "seeds": SEEDS if run_sim else [], "nsim": forecast.NSIM}
    briers = {"house": [], "senate": [], "senate_alt": []}
    if run_sim:
        h_names, h_mu, h_sd = P["house"]
        s_names, s_mu = P["senate"]
        for seed in SEEDS:
            bh, bs = [], []
            for k in range(len(h_mu)):
                h = hp.copy(); h["mu"] = h_mu[k]
                s = sp.copy(); s["mu"] = s_mu[min(k, len(s_mu) - 1)]
                forecast.RNG = np.random.default_rng(seed)
                h2, s2, _ = forecast.simulate(h, s, h_sd[k], C["sd_nat_senate"], C["sigma_region"])
                bh.append(dict(zip(h2.race_key, h2.p_dem)))
                bs.append(dict(zip(s2.race_key, s2.p_dside)))
            a_mu = P["senate_alt"][1]
            ba_ = bs[:2]
            for k in (2, 3):
                h = hp.copy()
                s = sp.copy(); s["mu"] = a_mu[k]
                forecast.RNG = np.random.default_rng(seed)
                _, s2, _ = forecast.simulate(h, s, h_sd[0], C["sd_nat_senate"], C["sigma_region"])
                ba_.append(dict(zip(s2.race_key, s2.p_dside)))
            briers["house"].append(bh)
            briers["senate"].append(bs[:len(s_mu)])
            briers["senate_alt"].append(ba_)
            print(f"  seed {seed} done")
    for ch, df in (("house", hou), ("senate", sen), ("senate_alt", sen)):
        names, mus = (P["house"][0], P["house"][1]) if ch == "house" else P[ch]
        base = F.races(PF, "house" if ch == "house" else "senate")
        idx = {k: i for i, k in enumerate(base.race_key)}
        st = df[df.contested & df.actual.notna()]
        ii = st.race_key.map(idx).values
        cal = df[df.contested & df.called]
        steps = []
        for k, name in enumerate(names):
            e = st.actual.values - mus[k][ii]
            row = {"step": name, "mean_error": float(e.mean()), "rmse": float(np.sqrt((e ** 2).mean())),
                   "mse": float((e ** 2).mean())}
            if run_sim:
                bb = [float(((cal.race_key.map(seed_p[k]) - cal.y) ** 2).mean()) for seed_p in briers[ch]]
                row.update(brier_mean=float(np.mean(bb)), brier_min=float(np.min(bb)), brier_max=float(np.max(bb)))
            steps.append(row)
        for k in range(1, len(steps)):
            for m in ("mean_error", "mse") + (("brier_mean",) if run_sim else ()):
                steps[k][f"d_{m}"] = steps[k][m] - steps[k - 1][m]
            if run_sim:
                d = [float(((cal.race_key.map(sp_[k]) - cal.y) ** 2).mean() - ((cal.race_key.map(sp_[k - 1]) - cal.y) ** 2).mean())
                     for sp_ in briers[ch]]
                steps[k]["d_brier_min"], steps[k]["d_brier_max"] = float(min(d)), float(max(d))
        rep = {v: float(((cal[v] - cal.y) ** 2).mean()) for v in (PF, BA)}
        out[ch] = {"n_settled": int(len(st)), "n_called": int(len(cal)), "steps": steps, "reported_brier": rep,
                   "reported_gap": rep[BA] - rep[PF]}
        if ch != "house":
            # per-race table: expected margin, five-seed mean probability, and each step's change in squared error and Brier
            rows = []
            for _, r in st.iterrows():
                j = idx[r.race_key]
                row = {"race": r.race_key, "lean": float(r.lean), "poll_weight": float(r.poll_weight), "actual": float(r.actual),
                       "y": None if pd.isna(r.y) else float(r.y), "mu": [float(m[j]) for m in mus]}
                sq = [(r.actual - m[j]) ** 2 for m in mus]
                row["d_sq"] = [float(sq[k] - sq[k - 1]) for k in range(1, len(mus))]
                if run_sim and r.called:
                    pk = [float(np.mean([seed_p[k][r.race_key] for seed_p in briers[ch]])) for k in range(len(mus))]
                    bk = [float(np.mean([(seed_p[k][r.race_key] - r.y) ** 2 for seed_p in briers[ch]])) for k in range(len(mus))]
                    row["p"] = pk
                    row["d_brier"] = [bk[k] - bk[k - 1] for k in range(1, len(mus))]
                rows.append(row)
            out[ch]["races"] = rows
    return out


def lls_flag():
    w = pd.read_csv(F.INTERIM / "redistricting_watch.csv")
    return set(w.loc[w.w2526_group.fillna("") == "Finalized redistricting plans", "state"])


def clustering(hou, sc):
    L = SM.layers(*_sen_hou_cache, PF)
    redraw = lls_flag()
    out = {"version": PF, "n_perm": N_PERM, "seed": PERM_SEED, "lls_2025_26_plan": sorted(redraw), "runs": {}}
    base = hou.copy()
    kv = known_values(base, L, "house", PF)
    base["resid"] = base.actual - base[f"mu_{PF}"] - kv["national"] - kv["region"] - kv["slope"]
    for lab, sel in (("contested", base.contested & base.actual.notna()),
                     ("all_not_uncontested", base.fixed.isna() & base.actual.notna())):
        d = base[sel].reset_index(drop=True)
        rng = np.random.default_rng(PERM_SEED)
        states = sorted(d.state.unique())
        si = d.state.map({s: i for i, s in enumerate(states)}).values
        regs = d.region.values

        # a shuffle within region leaves each region's mean as it is, so the centring is computed once
        reg_mean = d.groupby("region").resid.transform("mean").values

        def stat(r):
            dev = r - reg_mean
            sums = np.bincount(si, dev, len(states))
            n = np.bincount(si, None, len(states))
            means = sums / n
            return float((n * means ** 2).sum()), means
        T, means = stat(d.resid.values)
        n_s = np.bincount(si, None, len(states))
        cnt, cnt_s = 0, np.zeros(len(states))
        groups = [np.where(regs == g)[0] for g in np.unique(regs)]
        r0 = d.resid.values
        for _ in range(N_PERM):
            r = r0.copy()
            for gi in groups:
                r[gi] = r0[rng.permutation(gi)]
            t, m = stat(r)
            cnt += t >= T
            cnt_s += np.abs(m) >= np.abs(means)
        p_state = (1 + cnt_s) / (1 + N_PERM)
        rows = []
        for i, s in enumerate(states):
            x = d[d.state == s]
            rows.append({"state": s, "n": int(n_s[i]), "mean_dev": float(means[i]), "p": float(p_state[i]),
                         "outlier": bool(n_s[i] >= 2 and p_state[i] < 0.05), "region": x.region.iloc[0],
                         "poll_weight_mean": float(x.poll_weight.mean()), "n_polls_mean": float(x.n_polls.mean()),
                         "lean_mean": float(x.lean.mean()), "lls_2025_26_plan": s in redraw})
        rows.sort(key=lambda r: r["p"])
        out["runs"][lab] = {"n": int(len(d)), "n_states": len(states), "T": T, "p": float((1 + cnt) / (1 + N_PERM)),
                            "resid_sd": float(d.resid.std(ddof=1)),
                            "outliers": [r for r in rows if r["outlier"]], "states": rows}
    out["not_separable"] = ("demographic swing: needs district demographics (DA-4)")
    return out


def largest_misses(hou):
    L = SM.layers(*_sen_hou_cache, PF)
    redraw = lls_flag()
    d = hou[hou.contested & hou.actual.notna()].copy()
    global _base_rates
    _base_rates = {"n_contested": int(len(d)), "share_lls_plan": float(d.state.isin(redraw).mean()),
                   "share_unpolled": float((d.n_polls == 0).mean())}
    kv = known_values(d, L, "house", PF)
    d["error"] = d.actual - d[f"mu_{PF}"]
    d["resid"] = d.error - kv["national"] - kv["region"] - kv["slope"]
    d = d.reindex(d.error.abs().sort_values(ascending=False).index).head(N_MISSES)
    return [{"race": r.race_key, "state": r.state, "n_polls": int(r.n_polls), "poll_weight": float(r.poll_weight),
             "prior": float(r.prior), "lean": float(r.lean), "mu": float(r[f"mu_{PF}"]), "actual": float(r.actual),
             "error": float(r.error), "resid_after_layers": float(r.resid), "lls_2025_26_plan": r.state in redraw}
            for _, r in d.iterrows()]


_sen_hou_cache = None
_base_rates = None


def main():
    global _sen_hou_cache
    run_sim = "--no-sim" not in sys.argv
    # forecast reads its error parameters from data/processed, which later cards rewrite: they must equal the frozen ones
    for name, a, b in (("df_t", forecast.DF_T, F.DF_T), ("sigma_region", forecast.SIGMA_REGION, F.SIGMA_REGION),
                       ("sigma_lean_slope", forecast.SIGMA_LEAN_SLOPE, F.SIGMA_SLOPE), ("g_nat", forecast.H_G_NAT, F.G_NAT)):
        assert abs(float(a) - float(b)) < 1e-12, f"forecast.{name} ({a}) differs from data/final ({b})"
    assert forecast.STATE_REGION == F.STATE_REGION, "forecast.STATE_REGION differs from data/final"
    sen, hou, sc = frames()
    _sen_hou_cache = (sen, hou)
    if sc.get("provisional", True):
        print("warning: the scorecard is still provisional")
    # cross-check against the scorecard's own layer table
    L = sc["margins"]["layers"]
    Lm = SM.layers(sen, hou, PF)
    for ch in ("senate", "house"):
        assert abs(Lm[f"national_{ch}"]["miss"] - L[f"national_{ch}"]["miss"]) < 1e-9, f"{ch} national miss differs"
    out = {"question": "SC-3: each chamber's 2026 error split in Brier and in margin terms; the bias-adjusted version's gap "
                       "in pieces; state clustering of House residuals",
           "built_after_election": True, "scorecard_stage": sc["stage"],
           "rules": "src/postmortem/README.md, 'error_split.py (SC-3)', pre-registered 2026-12-20"}
    print("chamber split ...")
    out["chamber_split"] = chamber_split(sen, hou, sc)
    print("bias pieces ...")
    out["bias_pieces"] = bias_pieces(sen, hou, sc, run_sim)
    print("clustering ...")
    out["clustering"] = clustering(hou, sc)
    out["largest_misses"] = largest_misses(hou)
    m = out["largest_misses"]
    out["largest_misses_base_rates"] = {**_base_rates, "n_misses": len(m),
                                        "misses_lls_plan": sum(x["lls_2025_26_plan"] for x in m),
                                        "misses_unpolled": sum(x["n_polls"] == 0 for x in m)}
    runs = out["clustering"]["runs"]
    for r in runs.values():
        r["n_states_2plus"] = sum(1 for x in r["states"] if x["n"] >= 2)
        r["expected_outliers_by_chance"] = 0.05 * r["n_states_2plus"]
    F.write("error_split.json", out)
    report(out)


def report(o):
    print("\nchamber split (share of MSE | share of Brier):")
    for v, chs in o["chamber_split"].items():
        for ch, x in chs.items():
            m, b = x["margin"], x["brier"]
            print(f"  {v:28s} {ch:6s} n={x['n']:3d} RMSE {m['rmse']:.2f} " +
                  " ".join(f"{k} {m['layers'][k]['share']:.0%}/{b['layers'][k]['share']:.0%}" for k in LAYERS) +
                  f" race {m['race']['share']:.0%}/{b['race']['share']:.0%}  (Brier {b['reported']:.4f})")
    bp = o["bias_pieces"]
    for ch in ("house", "senate", "senate_alt"):
        print(f"\nbias pieces, {ch}: reported Brier PF {bp[ch]['reported_brier'][PF]:.4f} BA {bp[ch]['reported_brier'][BA]:.4f}")
        for s in bp[ch]["steps"]:
            print(f"  {s['step']:34s} mean err {s['mean_error']:+.2f} RMSE {s['rmse']:.3f}" +
                  (f"  Brier {s['brier_mean']:.4f} [{s['brier_min']:.4f}, {s['brier_max']:.4f}]" if "brier_mean" in s else "") +
                  (f"  dMSE {s['d_mse']:+.3f}" if "d_mse" in s else "") +
                  (f"  dBrier {s['d_brier_mean']:+.4f} [{s['d_brier_min']:+.4f}, {s['d_brier_max']:+.4f}]" if "d_brier_mean" in s else ""))
    for lab, r in o["clustering"]["runs"].items():
        print(f"\nclustering {lab}: n={r['n']} states={r['n_states']} T={r['T']:.1f} p={r['p']:.4f}; outliers:",
              [(x["state"], x["n"], round(x["mean_dev"], 2), round(x["p"], 4)) for x in r["outliers"]])
    print("\nlargest misses:")
    for m in o["largest_misses"]:
        print(f"  {m['race']:14s} err {m['error']:+6.2f} resid {m['resid_after_layers']:+6.2f} polls {m['n_polls']} "
              f"w {m['poll_weight']:.2f} lean {m['lean']:+.0f} mu {m['mu']:+.1f} actual {m['actual']:+.1f}"
              + (" (2025-26 plan)" if m["lls_2025_26_plan"] else ""))


if __name__ == "__main__":
    main()
