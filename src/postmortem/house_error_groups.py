"""SC-5, exploratory: is the House's leftover error shared by all kinds of seats? Asked after T0 of house_history_tests.py had been read.

    python src/postmortem/house_error_groups.py    -> data/postmortem/house_error_groups.json

Errors are the baseline's, with the real national margin known. For groups of seats, the shared variance is the mean product of two groups' errors in the
same year, and a group's own variance is the spread between groups less state and district noise. Reading fixed before the run: shared if the first exceeds
the second and the mean correlation between groups is above 0.5. Needs Gary Jacobson's House file (not in the repo); writes figures by group and cycle only.
"""
import itertools
import json

import numpy as np
import pandas as pd

import house_history_tests as H

ERAS = {"1984-2024": (1984, 2024), "1984-2004": (1984, 2004), "2006-2024": (2006, 2024), "1962-1982": (1962, 1982)}
SPLITS = {"region": True, "state_size": True, "state_type": True, "lean_side": True, "district_lean": False}      # True: seats within 20 points only


def frame():
    d, v, u, same = H.load()
    P = H.Panel(d)
    pres = pd.read_csv(H.F.INTERIM / "state_presidential_history.csv").set_index(["year", "state"]).lean_2p.to_dict()
    rows = []
    for y in P.years[4:]:
        k = P.by[y].copy()
        k["e"] = H.forecast(P, y)["base"]
        k["region"] = [H.B.STATE_REGION.get(s, "South") for s in k.state]
        n = k.groupby("state").key.transform("size")
        k["state_size"] = np.where(n <= 5, "up to 5", np.where(n <= 15, "6 to 15", "16 or more"))
        last = y - 4 if y % 4 == 0 else y - 2
        s = k.state.map(lambda x: abs(pres.get((last, x), np.nan)))
        k["state_type"] = np.where(s <= 5, "close", np.where(s <= 12, "leaning", "safe"))
        a = k.lean.abs()
        k["district_lean"] = np.where(a <= 10, "0 to 10", np.where(a <= 20, "10 to 20", np.where(a <= 35, "20 to 35", "over 35")))
        k["lean_side"] = np.where(k.lean > 4, "D-leaning", np.where(k.lean < -4, "R-leaning", "even"))
        rows.append(k)
    return pd.concat(rows, ignore_index=True)


def split(A, col, near, lo, hi):
    d = A[A.year.between(lo, hi) & (A.near | (not near))]
    T, N = {}, {}
    for (y, g), q in d.groupby(["year", col]):
        if len(q) < 15 or q.state.nunique() < (1 if col == "state_size" else 3):
            continue
        ss, sd = H.reml(q.e.values, q.state.values)
        T[(y, g)], N[(y, g)] = q.e.mean(), ss ** 2 * (q.state.value_counts(normalize=True).values ** 2).sum() + sd ** 2 / len(q)
    T, noise = pd.Series(T).unstack(), float(np.mean(list(N.values())))
    pairs = list(itertools.combinations(T.columns, 2))
    shared, corr = np.mean([(T[a] * T[b]).mean() for a, b in pairs]), np.mean([T[a].corr(T[b]) for a, b in pairs])
    dev, free = T.sub(T.mean(axis=1), axis=0), T.notna().sum(axis=1) - 1
    own = float(((dev ** 2).sum(axis=1) / free).mean() - noise)
    moving = float((((dev - dev.mean()) ** 2).sum(axis=1) / free).mean() * len(T) / (len(T) - 1) - noise)
    sd = lambda v: float(np.sqrt(max(v, 0)))  # noqa: E731
    slope = {}
    for g in T:
        t = T[T[g].notna()]
        slope[g] = float(np.polyfit(t.drop(columns=g).mean(axis=1), t[g], 1)[0])
    return {"shared_sd": sd(shared), "own_sd": sd(own), "own_sd_without_lasting_offsets": sd(moving), "mean_correlation": float(corr), "shared": bool(shared > own and corr > 0.5),
            "slope_on_the_other_groups": slope, "lasting_offset": dev.mean().to_dict()}, T


if __name__ == "__main__":
    A = frame()
    out = {"about": "SC-5, exploratory: is the House's leftover error shared? See src/postmortem/HOUSE_HISTORY_TESTS.md. District data: Gary Jacobson, UC San Diego."}
    for col, near in SPLITS.items():
        r = {e: split(A, col, near, *ys)[0] for e, ys in ERAS.items()}
        r["mean_error_by_cycle"] = {int(y): {g: round(float(v), 1) for g, v in t.dropna().items()} for y, t in A[A.near | (not near)].groupby(["year", col]).e.mean().unstack().iterrows()}
        out[col] = r
    f = H.F.ROOT / "data/postmortem/house_error_groups.json"
    f.write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    for col in SPLITS:
        print(col, {e: {k: (round(v, 2) if isinstance(v, float) else v) for k, v in out[col][e].items() if not isinstance(v, dict)} for e in ERAS})
    print("region offsets", out["region"]["1984-2024"]["lasting_offset"], "district slopes 2006-2024", out["district_lean"]["2006-2024"]["slope_on_the_other_groups"])
