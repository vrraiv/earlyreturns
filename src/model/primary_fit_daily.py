"""SI-12: the primaries' fit chart data. For four past contests, every day's chance of a pledged majority for each
candidate and of no majority, under the adopted rule (PP-14's taper T). Run once; the site build only reads the file.

    PRIMARY_TAPER=T python src/model/primary_fit_daily.py          writes data/processed/primary_fit_daily.csv
    python src/model/primary_fit_daily.py check                    the checks below, on the written file

Settings are those of PP-7's check under T (PRIMARIES.md section 6, rule 12): the exit rule's values (refitted, equal
to run 4's at four decimals) and sigma_d each with the contest left out; the state values are the committed ones,
fitted with each contest left out.
Days run from 30 days before the first contest to the last voting day, as the chart made for PP-14 did.

Checks, before anything is drawn (SI-12): on each voting day of 2008 D, 2016 D and 2016 R the chances equal
primary_nomination_check_c3_<contest>_pp14.csv to its four decimals. 2020 D has no file of record to check against.
`simulate()` is seeded by contest and date, so a rerun gives the same numbers.
Set PRIMARY_STATE_CACHE (averages are slow to rebuild). One process at a time.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import primary_avg as pa  # noqa: E402
import primary_delegates as pdl  # noqa: E402
import primary_nomination as pn  # noqa: E402
import primary_state as ps  # noqa: E402

OUT = ps.OUT / "primary_fit_daily.csv"
CONTESTS = [(2008, "D"), (2016, "R"), (2016, "D"), (2020, "D")]
CHECKED = [(2008, "D"), (2016, "D"), (2016, "R")]
EXIT_VALUES = ps.OUT / "primary_exit_values_run4.csv"      # equal to primary_exit_values_pp14.csv


def build():
    if ps.TAPER != "T":
        sys.exit("run under the adopted rule: PRIMARY_TAPER=T")
    # the exit rule refitted here as PP-7's check does (rule 9, each contest left out): the committed file holds the
    # values to four decimals only, and rounded values move a draw now and then, so the check of record is matched
    # only at full precision. The refit must round to the committed values.
    vals, _ = pn.exit_values()
    ref = pd.read_csv(EXIT_VALUES).set_index("left_out")
    for k in ("a", "b_g", "b_logv", "b_w", "b_logn"):
        got = vals.set_index("left_out")[k].round(4)
        assert (got - ref[k]).abs().max() < 1e-9, f"exit values differ from {EXIT_VALUES.name}: {k}"
    rows = []
    for cycle, party in CONTESTS:
        race = ps.Race(cycle, party)
        ev = vals[vals.left_out == f"{cycle} {party}"].iloc[0]
        sig, _ = pdl.sigma_d(party, leave_out=cycle)
        fc = pa.first_contest(cycle, party)
        print(cycle, party, flush=True)
        for d in pd.date_range(fc - pd.Timedelta(days=30), pa.last_vote(cycle, party)):
            sim = pn.simulate(race, d, ev, sig)
            if sim is None:
                continue
            maj = sim["totals"] > sim["pledged_total"] / 2
            none = float((~maj.any(axis=1)).mean())
            for i, c in enumerate(sim["cands"]):
                rows.append(dict(contest=f"{cycle} {party}", as_of=d, candidate_key=c, majority=maj[:, i].mean(),
                                 no_majority=none))
        race.save_cache()
    pd.DataFrame(rows).to_csv(OUT, index=False, date_format="%Y-%m-%d", float_format="%.4f")
    print("written", OUT)


def check():
    x = pd.read_csv(OUT)
    bad = 0
    for cycle, party in CHECKED:
        ref = pd.read_csv(ps.OUT / f"primary_nomination_check_c3_{cycle}{party}_pp14.csv")
        m = ref.merge(x, on=["contest", "as_of", "candidate_key"], how="left", suffixes=("_ref", ""))
        miss = int(m["majority"].isna().sum())
        diff = max((m["majority"] - m["majority_ref"]).abs().max(), (m["no_majority"] - m["no_majority_ref"]).abs().max())
        ok = miss == 0 and diff < 5e-5
        bad += not ok
        print(f"{cycle} {party}: {ref.as_of.nunique()} voting days, {len(ref)} rows, missing {miss}, "
              f"largest difference {diff:.4f}: {'equal' if ok else 'NOT EQUAL'}")
    print("2020 D: no file of record to check against")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    check() if sys.argv[1:] == ["check"] else build()
