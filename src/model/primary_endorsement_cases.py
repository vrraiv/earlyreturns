"""SI-13: the data behind the primaries page's section on endorsements, three past races (planning/plan.js, SI-13).

For each race and day, two candidates' share of the endorsement points held by the live field (PRIMARIES.md section
10, rule 1: 10 for a governor, 5 for a senator, 1 for a House member, over the field of section 3, rule 5) beside
their national polling average (section 1). A candidate's lines end when they leave the field. The races were chosen
after PP-15's result, to illustrate it; they are not a test.

    python src/model/primary_endorsement_cases.py      writes data/processed/primary_endorsement_cases.csv
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import primary_inputs as pin  # noqa: E402
import primary_state as ps  # noqa: E402

OUT = ps.OUT / "primary_endorsement_cases.csv"
CASES = [   # race, first day, last day, the two candidates
    (2008, "D", "2007-10-01", "2008-06-03", ["barack-obama", "hillary-clinton"]),
    (2016, "R", "2015-10-01", "2016-03-15", ["donald-trump", "marco-rubio"]),   # ends the day Rubio left
    (2020, "D", "2019-11-01", "2020-04-08", ["joe-biden", "bernie-sanders"]),
]


def main():
    nat = pd.read_csv(ps.OUT / "primary_avg_national.csv")
    rows = []
    for cycle, party, first, last, cands in CASES:
        race = ps.Race(cycle, party)
        n = nat[(nat.cycle == cycle) & (nat.party == party)].set_index(["as_of", "candidate_key"])["avg"]
        for d in pd.date_range(first, last, freq="D"):
            iso = d.date().isoformat()
            field = list(race.field(d))
            pts, _ = pin.endorsement_points(cycle, party, iso)
            tot = sum(pts.get(c, 0.0) for c in field)
            for c in cands:
                live = c in field
                rows.append({"cycle": cycle, "party": party, "day": iso, "candidate_key": c, "live": live,
                             "endorsement_share": round(100 * pts.get(c, 0.0) / tot, 2) if live and tot > 0 else None,
                             "points": pts.get(c, 0.0) if live else None, "field_points": tot,
                             "national_average": round(float(n[(iso, c)]), 2) if live and (iso, c) in n.index else None})
        race.save_cache()
        print(cycle, party, flush=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(len(rows), "rows ->", OUT)


if __name__ == "__main__":
    main()
