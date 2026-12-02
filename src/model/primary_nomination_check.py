"""PP-7's check (PRIMARIES.md section 5, rule 19), reported with no pass mark. Run once.

    python src/model/primary_nomination_check.py            (everything; set PRIMARY_STATE_CACHE)
    python src/model/primary_nomination_check.py run2       (the second run, after the review's fixes; its files end
                                                             _run2, beside the first run's)

Writes data/processed/primary_nomination_check_*.csv and prints the tables for the note. The three checked contests
use the exit rule and sigma_d fitted with them left out (rules 9 and 13).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import primary_avg as pa  # noqa: E402
import primary_calendar as pc  # noqa: E402
import primary_delegates as pdl  # noqa: E402
import primary_nomination as pn  # noqa: E402
import primary_state as ps  # noqa: E402

CHECKED = [(2008, "D"), (2016, "D"), (2016, "R")]
OUT = ps.OUT
LABEL = f"_{sys.argv[1]}" if len(sys.argv) > 1 else ""


def final_target(cycle, party):
    """(target by candidate, the places it covers or None for all). As seated on the last contest's date (rule 16). Rule 19's target: the Green Papers' first
    allocations for 2016 on, over the places whose table accounts for all their pledged delegates (R1, so the
    projection is summed over the same places); the hard totals for 2008, every place (declared)."""
    if cycle >= 2016:
        t = pdl.target(cycle, party)
        k = pc.contests(cycle, party).set_index("state")["pledged"]
        per = t.groupby("state")["delegates"].sum()
        complete = {st for st, v in per.items() if st in k.index and abs(v - k[st]) < 0.5}
        print(f"  target {cycle} {party}: {len(complete)} of {len(k)} places complete, "
              f"{per[list(complete)].sum():.0f} of {k.sum():.0f} pledged delegates")
        t = t[t["state"].isin(complete)]
        return t.groupby("candidate_key")["delegates"].sum(), complete
    d = pd.read_csv(ps.ROOT / "data/interim/primary_delegates.csv")
    d = d[(d.cycle == cycle) & (d.party == party) & (d.line == "candidate")]
    # rule 16 as amended: seated as known on the last contest's date (2008 D: Florida and Michigan at half, as split)
    last = max(ps.Race(cycle, party).held.values())
    d = pdl.seated(d.rename(columns={"delegates": "allocated"}), cycle, party, last)
    t = d.groupby("candidate_key")["allocated"].sum()
    bar = pdl.seated_pledged(pc.contests(cycle, party), cycle, party, last) / 2
    print(f"  target {cycle} {party} as seated on {last.date()}: bar {bar:.2f}; "
          + ", ".join(f"{c} {v:.1f}" for c, v in t.sort_values(ascending=False).head(3).items()))
    return t, None


def nominee(cycle, party):
    t = pd.read_csv(ps.ROOT / "data/interim/primary_candidates.csv")
    t = t[(t.cycle == cycle) & (t.party == party) & t.secured.notna()]
    return t["candidate_key"].iat[0]


def c1():
    rows = []
    for k in CHECKED[1:] + [(2020, "D"), (2024, "R")]:
        m, by = pdl.check_c1(*k)
        by = by.assign(cycle=k[0], party=k[1], complete=(by["target"] - by["allocated"]).abs() < 0.5)
        rows.append(by.reset_index())
    return pd.concat(rows, ignore_index=True)


def c4(all_rows, vals):
    """Left-out exit chances against real withdrawals, by voting day; and log loss against intercept-only."""
    by_day, ll = [], []
    for k in pn.OPEN:
        key = f"{k[0]} {k[1]}"
        v = vals[vals.left_out == key].iloc[0]
        rows = all_rows[(all_rows.cycle == k[0]) & (all_rows.party == k[1])]
        p = pn.p_exit(v, rows["g"], rows["logv"], rows["w"], rows["logn"])
        rest = all_rows[~((all_rows.cycle == k[0]) & (all_rows.party == k[1]))]
        p0 = rest["event"].mean()
        y = rows["event"].astype(float)
        eps = 1e-9
        ll.append(dict(contest=key, rows=len(rows), events=int(y.sum()),
                       loss_rule=float(-(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps)).mean()),
                       loss_intercept=float(-(y * np.log(p0) + (1 - y) * np.log(1 - p0)).mean())))
        if k in CHECKED:
            d = rows.assign(p=p).groupby("day").agg(expected=("p", "sum"), real=("event", "sum"))
            by_day.append(d.reset_index().assign(contest=key))
    return pd.concat(by_day, ignore_index=True), pd.DataFrame(ll)


def run_contest(cycle, party, vals, path=False, horizons=False):
    """C2, C3 (and with path=True, C6) on every voting day; with horizons=True, C5's records."""
    race = ps.Race(cycle, party)
    ev = vals[vals.left_out == f"{cycle} {party}"].iloc[0]
    sig, _ = pdl.sigma_d(party, leave_out=cycle)
    tgt, places = final_target(cycle, party)
    nom = nominee(cycle, party)
    c2, c3 = [], []
    for d in sorted(set(race.held.values())):
        sim = pn.simulate(race, d, ev, sig, path=path, places=places)
        if sim is None:
            continue
        t, half = sim["totals"], sim["pledged_total"] / 2
        maj = t > half
        proj = sim["sub"] if places is not None else t
        for i, c in enumerate(sim["cands"]):
            real = float(tgt.get(c, 0.0))
            lo, hi = np.percentile(proj[:, i], [10, 90])
            c2.append(dict(contest=f"{cycle} {party}", as_of=d, candidate_key=c, real=real, expected=proj[:, i].mean(),
                           p10=lo, p90=hi, where="below" if real < lo else "above" if real > hi else "within",
                           down_to_three=len(sim["field"]) <= 3))
            c3.append(dict(contest=f"{cycle} {party}", as_of=d, candidate_key=c, nominee=c == nom,
                           majority=maj[:, i].mean(), no_majority=(~maj.any(axis=1)).mean()))
    race.save_cache()
    return pd.DataFrame(c2), pd.DataFrame(c3)


def c5(cycle, party, vals):
    """PP-6's coverage (section 4, D1 and D2) on the shares after rule 5: each contest's forecasts 30 and 7 days
    before it and on its own day, the 50 states and DC, candidates in that forecast's field."""
    race = ps.Race(cycle, party)
    ev = vals[vals.left_out == f"{cycle} {party}"].iloc[0]
    sig, _ = pdl.sigma_d(party, leave_out=cycle)
    sc, _ = ps.scored_set({(cycle, party): race})
    out = []
    for (as_of, horizon), g in sc.groupby(["as_of", "horizon"]):
        states = set(g["state"])
        sim = pn.simulate(race, as_of, ev, sig, record=states)
        if sim is None:
            continue
        cand = sim["cands"]
        for s, (lo, hi) in sim["recorded"].items():
            res = race.result(s)
            if res is None or res[1] == "unclear":
                continue
            field_vote = set(race.field(race.held[s]))
            for i, c in enumerate(cand):
                real = res[0].get(c, 0.0)
                out.append(dict(contest=f"{cycle} {party}", state=s, as_of=as_of, horizon=horizon, candidate_key=c,
                                real=real, p10=lo[i], p90=hi[i], still_in=c in field_vote,
                                where="below" if real < lo[i] else "above" if real > hi[i] else "within"))
    race.save_cache()
    return pd.DataFrame(out)


def main():
    vals, all_rows = pn.exit_values()
    sig = {p: pdl.sigma_d(p) for p in "DR"}
    sig_lo = {f"{c} {p}": pdl.sigma_d(p, leave_out=c) for c, p in CHECKED}
    fmt = dict(index=False, float_format="%.4f")
    vals.to_csv(OUT / f"primary_exit_values{LABEL}.csv", **fmt)
    print("Exit rule (rule 8), every fold:\n", vals.to_string(index=False))
    print("sigma_d (rule 13):", sig, "left out:", sig_lo)
    a = c1()
    a.to_csv(OUT / f"primary_nomination_check_c1{LABEL}.csv", **fmt)
    print("C1:\n", a.groupby(["cycle", "party", "complete"]).agg(places=("state", "size"), target=("target", "sum"),
                                                                 miss=("miss", "sum")).to_string())
    by_day, ll = c4(all_rows, vals)
    by_day.to_csv(OUT / f"primary_nomination_check_c4_days{LABEL}.csv", **fmt)
    ll.to_csv(OUT / f"primary_nomination_check_c4_loss{LABEL}.csv", **fmt)
    print("C4:\n", ll.to_string(index=False))
    print(pdl.sigma_report().to_string(index=False))
    for k in CHECKED:                     # each contest's files as it finishes, so a crash costs no rerun of the rest
        tag = f"{k[0]}{k[1]}"
        done = OUT / f"primary_nomination_check_c5_{tag}{LABEL}.csv"
        if done.exists():
            print("already written:", tag)
            continue
        x2, x3 = run_contest(*k, vals)
        y2, y3 = run_contest(*k, vals, path=True)
        for name, df in (("c2", x2), ("c3", x3), ("c6_c2", y2), ("c6_c3", y3)):
            df.to_csv(OUT / f"primary_nomination_check_{name}_{tag}{LABEL}.csv", date_format="%Y-%m-%d", **fmt)
        c5(*k, vals).to_csv(done, date_format="%Y-%m-%d", **fmt)
        print("written:", tag)


if __name__ == "__main__":
    main()
