"""GV-5: score the frozen 2026 governor forecasts once, on certified results.

The scores are fixed in BACKTEST.md, "The 2026 score (GV-5), fixed now" (rule 5's, through backtest_asof.score):
log loss, Brier, winner accuracy, margin mean error, MAE and RMSE, and the share of results inside the 80% and 50%
ranges, on all races and on the competitive ones (forecast margin within 15 points), plus the count of Democratic
wins against its 80% range and its percentile (the harness's seat percentile: the share of simulations below the
result plus half the share equal to it).

  - the design (governor_2026_forecast.*) on its 36 races, on its own competitive set and on the baseline's;
  - the baseline (governor_2026_forecast_baseline.*) on its 35 races (no Rhode Island) and its competitive set;
  - the design on the same 35, race scores only: its stored count distribution covers 36 races, and nothing is rerun.

Guards: the four forecast files must match the tag governor-design-2026; every state must be certified (the
certification table complete); the results file must hold all 36 races; and the score is written once (it refuses
if data/processed/governor_2026_score.json exists).

Run:  python src/model/governor_2026_score.py            the score, once (after governors_2026_results.py collect)
      python src/model/governor_2026_score.py selftest   every step on made-up results; reads no 2026 result
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src/model"))
sys.path.insert(0, str(ROOT / "src/collect"))
from backtest_asof import COMP, score  # noqa: E402

TAG = "governor-design-2026"
PROC = ROOT / "data/processed"
FILES = {"design": "governor_2026_forecast", "baseline": "governor_2026_forecast_baseline"}
RESULTS = PROC / "governor_2026_results.csv"
OUT, OUT_RACES = PROC / "governor_2026_score.json", PROC / "governor_2026_score_races.csv"


def unchanged_since_tag():
    """Each forecast file byte for byte as committed at the tag (line endings aside)."""
    for stem in FILES.values():
        for ext in ("csv", "json"):
            rel = f"data/processed/{stem}.{ext}"
            tagged = subprocess.run(["git", "show", f"{TAG}:{rel}"], cwd=ROOT, capture_output=True, check=True).stdout
            if tagged.replace(b"\r\n", b"\n") != (ROOT / rel).read_bytes().replace(b"\r\n", b"\n"):
                raise SystemExit(f"{rel} differs from the tag {TAG}: the frozen forecast is not what is scored")


def load():
    out = {}
    for k, stem in FILES.items():
        f = pd.read_csv(PROC / f"{stem}.csv")
        out[k] = (f, json.loads((PROC / f"{stem}.json").read_text(encoding="utf-8")))
    return out


def count_score(actual, dw):
    """The count of Democratic wins against the stored distribution {count: simulations}."""
    d = pd.Series({int(k): v for k, v in dw["distribution"].items()}).sort_index()
    p = d / d.sum()
    return {"races": dw["races"], "actual": int(actual), "mean": dw["mean"], "p10": dw["p10"], "p90": dw["p90"],
            "inside80": bool(dw["p10"] <= actual <= dw["p90"]),
            "percentile": float(p[p.index < actual].sum() + 0.5 * p.get(actual, 0.0)), "error": float(dw["mean"] - actual)}


def evaluate(res, fc):
    """All the fixed scores, from results (state, actual) and the two forecasts {name: (csv, json)}."""
    res = res.set_index("state").actual
    (f, fj), (b, bj) = fc["design"], fc["baseline"]
    if set(res.index) != set(f.state) or not np.isfinite(res).all():
        raise SystemExit(f"results needed for exactly the design's {len(f)} races, all finite")
    f, b = f.assign(actual=f.state.map(res)), b.assign(actual=b.state.map(res))
    base_comp = set(b[b.competitive].state)
    on35 = f[f.state.isin(set(b.state))]
    out = {
        "design": {"all": score(f), "competitive_own": score(f[f.competitive]),
                   "competitive_baseline_set": score(f[f.state.isin(base_comp)]),
                   "count": count_score((f.actual > 0).sum(), fj["dem_wins"])},
        "baseline": {"all": score(b), "competitive": score(b[b.competitive]),
                     "count": count_score((b.actual > 0).sum(), bj["dem_wins"])},
        "design_on_baseline_races": {"all": score(on35), "competitive_baseline_set": score(on35[on35.state.isin(base_comp)])},
        "sets": {"design_competitive": sorted(f[f.competitive].state), "baseline_competitive": sorted(base_comp),
                 "only_design": sorted(set(f[f.competitive].state) - base_comp),
                 "only_baseline": sorted(base_comp - set(f[f.competitive].state)), "competitive_margin": COMP}}
    races = f[["state", "path", "mu", "p_dem", "q10", "q90", "competitive", "actual"]].merge(
        b[["state", "path", "mu", "p_dem", "q10", "q90", "competitive"]], on="state", how="left", suffixes=("", "_baseline"))
    races["error"], races["error_baseline"] = races.actual - races.mu, races.actual - races.mu_baseline
    return out, races


def report(out):
    rows = [("design, 36", out["design"]["all"]), ("design, own competitive", out["design"]["competitive_own"]),
            ("design, baseline's competitive", out["design"]["competitive_baseline_set"]),
            ("design, 35", out["design_on_baseline_races"]["all"]),
            ("baseline, 35", out["baseline"]["all"]), ("baseline, competitive", out["baseline"]["competitive"])]
    print(f"{'':32s} {'races':>5s} {'logloss':>8s} {'brier':>6s} {'rmse':>6s} {'bias':>6s} {'in80':>5s} {'in50':>5s}")
    for name, s in rows:
        print(f"{name:32s} {s['races']:5d} {s['log_loss']:8.3f} {s['brier']:6.3f} {s['margin_rmse']:6.2f} {s['margin_bias']:+6.2f} "
              f"{s['cover80']:5.0%} {s['cover50']:5.0%}")
    for k in ("design", "baseline"):
        c = out[k]["count"]
        print(f"{k} count: {c['actual']} of {c['races']} won, forecast {c['mean']:.1f} ({c['p10']:.0f} to {c['p90']:.0f}), "
              f"percentile {c['percentile']:.2f}")


def main(results=RESULTS, out=OUT, out_races=OUT_RACES, cert=None, states=None):
    """The score, once. The paths are arguments only for the collector's dry run on 2022 (governors_2026_results.py)."""
    if out.exists() or out_races.exists():
        raise SystemExit(f"{out} or {out_races} exists: the 2026 governor score is run once")
    unchanged_since_tag()
    import governors_2026_results as GR
    c = GR.certification(*(() if cert is None else (cert, states))).set_index("state")
    res = pd.read_csv(results)
    if len(res) != 36 or not res.state.is_unique:
        raise SystemExit(f"{results} must hold the 36 races once each")
    # the results file must come from the certification table as it stands (re-run `collect` after any edit to it)
    r = res.set_index("state")
    stale = sorted(s for s in r.index if abs(r.margin_certified[s] - c.margin_certified[s]) > 1e-3
                   or str(r.certified_date[s]) != str(c.certified_date[s]))
    if stale:
        raise SystemExit(f"{results} does not match the certification table for {stale}: run `collect` again")
    o, races = evaluate(res[["state", "actual"]], load())
    rev = lambda c: int(res[c].dropna().iloc[0]) if res[c].notna().any() else None  # noqa: E731
    rp = Path(results).resolve()
    o["results"] = {"file": (rp.relative_to(ROOT) if rp.is_relative_to(ROOT) else rp).as_posix(),
                    "on_certified_count": sorted(res[res.source == "certified"].state),
                    "overview_revision": rev("overview_revision"), "alaska_revision": rev("alaska_revision")}
    out.write_text(json.dumps(o, indent=1, default=float) + "\n", encoding="utf-8")
    races.round(4).to_csv(out_races, index=False)
    report(o)
    print(f"\nwrote {out} and {out_races}")


def selftest():
    """Every step on made-up results (each race's forecast centre plus noise); the files are read, nothing written."""
    unchanged_since_tag()
    fc = load()
    f = fc["design"][0]
    rng = np.random.default_rng(1)
    fake = pd.DataFrame({"state": f.state, "actual": f.mu + rng.normal(0, 1, len(f)) * f.sd_race})
    out, races = evaluate(fake, fc)
    assert out["design"]["all"]["races"] == 36 and out["baseline"]["all"]["races"] == 35
    assert out["design_on_baseline_races"]["all"]["races"] == 35
    assert out["sets"]["only_design"] == ["OR"] and out["sets"]["only_baseline"] == ["NM", "OK", "WY"]
    assert out["design"]["competitive_baseline_set"]["races"] == len(out["sets"]["baseline_competitive"])
    # results exactly at the centres: no margin error, and every result inside both ranges
    exact, _ = evaluate(pd.DataFrame({"state": f.state, "actual": f.mu}), fc)
    assert exact["design"]["all"]["margin_rmse"] < 1e-9 and exact["design"]["all"]["cover80"] == 1.0
    # the percentile on a toy distribution: 2 of 10 below 3, 4 at 3 -> 0.2 + 0.5 * 0.4 = 0.4
    c = count_score(3, {"races": 5, "mean": 3.0, "p10": 2, "p90": 4, "distribution": {"1": 1, "2": 1, "3": 4, "4": 3, "5": 1}})
    assert abs(c["percentile"] - 0.4) < 1e-12 and c["inside80"]
    # a hand check of score() on two races
    s = score(pd.DataFrame({"p_dem": [0.8, 0.3], "actual": [2.0, 1.0], "mu": [4.0, -1.0], "q10": [0, -5], "q90": [8, 0.5],
                            "q25": [2, -3], "q75": [6, 1]}))
    assert abs(s["brier"] - (0.2 ** 2 + 0.7 ** 2) / 2) < 1e-12 and abs(s["margin_bias"] - 0.0) < 1e-12 and s["cover80"] == 0.5
    report(out)
    print("\nselftest passed (made-up results; nothing written)")


if __name__ == "__main__":
    selftest() if sys.argv[1:2] == ["selftest"] else main()
