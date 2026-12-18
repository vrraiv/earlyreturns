"""PP-15: money and endorsements in the primaries model (PRIMARIES.md section 10). Run in this order, one process at
a time:

    python src/model/primary_pp15.py exit-inputs     the inputs of the 291 exit rows, frozen and committed before any fit
                                                     (no withdrawal column), with the leak test and the counts of
                                                     floors, caps, fills and bounds

Every output ends _pp15; no committed file is overwritten.
"""
import json
import sys
from pathlib import Path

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


if __name__ == "__main__":
    {"exit-inputs": exit_inputs}[sys.argv[1]]()
