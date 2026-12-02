"""Withdrawals and nomination odds for the primaries (PP-7; PRIMARIES.md section 5).

    exit_rows(cycle, party)       rule 9: one row per candidate live on the morning of a voting day, with g, v, w, n
    fit_exit(rows, ridge=False)   rule 8: the five values by maximum likelihood (rule 9's fallback: ridge)
    exit_values()                 every fold (each open contest left out) and all seven

Readings (not in the rules, written before any fit):
- E1. A voting day, for rule 9, is a day on which a main contest of any place was held. "Live on the morning" is the
  state model's field that morning (section 3, S9).
- E2. Delegates so far (g) are the allocator's on the real results with delta = 0, every place with a result
  (territories included), summed over places whose main contest was held on or before day d.
- E4. On the last voting day only a withdrawal that night is an event: after the last contest an exit changes
  nothing in the simulation (rule 9's "up to the last contest", read so).
- E3. n is the national average on the result scale as of the morning after day d, over the field of day d: each
  candidate's line on d + 1, or on d where it has ended (a candidate who left that night), scaled together so the
  field sums to 100 less that morning's other share.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import primary_avg as pa  # noqa: E402
import primary_calendar as pc  # noqa: E402
import primary_delegates as pdl  # noqa: E402
from primary_state import FLOOR, STATES, Race  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OPEN = sorted(pa.OPEN)
INPUTS = ["g", "logv", "w", "logn"]


def _voting_days(race):
    return sorted(set(race.held.values()))


def exit_rows(cycle, party, race=None):
    race = race or Race(cycle, party)
    alloc = pdl.allocate_results(cycle, party, race)
    alloc["day"] = alloc["state"].map(race.held)
    timeline = pd.read_csv(ROOT / "data/interim/primary_candidates.csv", parse_dates=["suspended"])
    susp = dict(zip(timeline[(timeline.cycle == cycle) & (timeline.party == party)]["candidate_key"],
                    timeline[(timeline.cycle == cycle) & (timeline.party == party)]["suspended"]))
    days = _voting_days(race)
    results = {s: race.result(s) for s in STATES if s in race.held}
    results = {s: r for s, r in results.items() if r is not None and r[1] != "unclear"}
    rows, last_v = [], {}
    for i, d in enumerate(days):
        nxt = days[i + 1] if i + 1 < len(days) else None
        field = list(race.field(d))
        if not field:
            continue
        dels = pdl.seated(alloc[alloc["day"] <= d], cycle, party, d).groupby("candidate_key")["allocated"].sum()
        today = [s for s, r in results.items() if race.held[s] == d]
        so_far = [s for s, r in results.items() if race.held[s] <= d]
        summed = {c: sum(results[s][0].get(c, 0.0) for s in so_far) for c in field}
        for c in field:
            vs = [results[s][0].get(c, 0.0) for s in today]
            if vs:
                last_v[c] = float(np.mean(vs))
        won = {results[s][2] for s in so_far}
        # leader (rule 7): most delegates, ties to the higher summed share
        lead = max(field, key=lambda c: (dels.get(c, 0), summed.get(c, 0.0)))
        top = dels.get(lead, 0)
        nat = _national_after(race, d, field)
        for c in field:
            if c == lead or c not in last_v:
                continue
            s = susp.get(c)
            event = bool(pd.notna(s) and s >= d and (s < nxt if nxt is not None else s == d))   # E4
            rows.append(dict(cycle=cycle, party=party, day=d, candidate_key=c, event=event,
                             g=(dels.get(c, 0) / top) if top > 0 else 0.0,
                             v=last_v[c], w=int(c in won), n=nat.get(c, FLOOR)))
    out = pd.DataFrame(rows)
    out["logv"] = np.log(np.maximum(out["v"], FLOOR))
    out["logn"] = np.log(np.maximum(out["n"], FLOOR))
    return out


def _national_after(race, d, field):
    """E3."""
    nxt = d + pd.Timedelta(days=1)
    a1, a0 = race.avg("US", nxt), race.avg("US", d)
    raw = {c: (a1.get(c) or a0.get(c) or (0.0, 0))[0] for c in field}
    tot = sum(raw.values())
    if tot <= 0:
        return {}
    f = (100 - race.other(nxt)) / tot
    return {c: v * f for c, v in raw.items()}


# ---------------------------------------------------------------- rule 8: the fit

def _nll(beta, X, y, ridge):
    z = X @ beta
    ll = y * z - np.logaddexp(0, z)
    return -ll.sum() + ridge * (beta[1:] ** 2).sum()


def fit_exit(rows, ridge=0.0, standardize=False, max_iter=100, tol=1e-10):
    """Maximum likelihood (or ridge-penalised) logistic fit by Newton's method (IRLS). Returns (values dict on the
    raw inputs, info). Converged when the largest step is below tol."""
    X = rows[INPUTS].to_numpy(dtype=float)
    mu, sd = (X.mean(0), X.std(0, ddof=0)) if standardize else (np.zeros(X.shape[1]), np.ones(X.shape[1]))
    sd = np.where(sd > 0, sd, 1.0)
    Xs = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    y = rows["event"].to_numpy(dtype=float)
    pen = np.diag([0.0] + [2 * ridge] * (Xs.shape[1] - 1))
    b, converged = np.zeros(Xs.shape[1]), False
    for _ in range(max_iter):
        p = 1 / (1 + np.exp(-(Xs @ b)))
        grad = Xs.T @ (y - p) - pen @ b
        H = (Xs * (p * (1 - p))[:, None]).T @ Xs + pen
        step = np.linalg.solve(H, grad)
        b = b + step
        if not np.all(np.isfinite(b)):
            break
        if np.abs(step).max() < tol:
            converged = True
            break
    r = type("R", (), dict(x=b, success=converged, fun=_nll(b, Xs, y, ridge)))
    slopes = b[1:] / sd
    a = b[0] - (slopes * mu).sum()
    std_slopes = b[1:] * (1 if standardize else X.std(0, ddof=0))
    return dict(a=a, **{f"b_{k}": v for k, v in zip(INPUTS, slopes)}), dict(
        converged=bool(r.success), std_slopes=std_slopes, nll=float(r.fun), rows=len(y), events=int(y.sum()))


def fit_rule9(rows):
    """Rule 9 with its fallback: maximum likelihood; if it fails to converge or a standardized slope passes 10,
    the ridge refit (penalty 1 on the slopes, inputs standardized)."""
    v, info = fit_exit(rows)
    if not info["converged"] or np.any(np.abs(info["std_slopes"]) > 10):
        v, info2 = fit_exit(rows, ridge=1.0, standardize=True)
        info2["fallback"] = f"ridge (MLE: converged {info['converged']}, std slopes {np.round(info['std_slopes'], 2)})"
        return v, info2
    info["fallback"] = ""
    return v, info


def p_exit(values, g, logv, w, logn):
    z = values["a"] + values["b_g"] * g + values["b_logv"] * logv + values["b_w"] * w + values["b_logn"] * logn
    return 1.0 / (1.0 + np.exp(-z))


def exit_values(all_rows=None):
    all_rows = all_rows if all_rows is not None else pd.concat([exit_rows(*k) for k in OPEN], ignore_index=True)
    out = []
    for k in OPEN + [None]:
        tr = all_rows if k is None else all_rows[~((all_rows.cycle == k[0]) & (all_rows.party == k[1]))]
        v, info = fit_rule9(tr)
        out.append(dict(left_out="none" if k is None else f"{k[0]} {k[1]}", **v,
                        rows=info["rows"], events=info["events"], nll=info["nll"], fallback=info["fallback"]))
    return pd.DataFrame(out), all_rows


# ---------------------------------------------------------------- rules 5 to 18: the simulation

SIM_SEED = 2029          # the exits' and districts' own stream, apart from the state model's draws (judgment)


def _state_values(cycle, party):
    import primary_state as ps
    v = pd.read_csv(ps.OUT / "primary_state_values.csv")
    row = ps.values_for(v, "state_model", cycle, party)
    return {k: float(row[k]) for k in ("beta", "kappa", "lambda", "tau", "sigma_p", "sigma_u")}


def simulate(race, as_of, exit_vals, sig_d, values=None, path=False, exits=True, record=(), places=None):
    """One forecast date (rules 5 to 18). Returns a dict of arrays over draws:
    cands, totals[draw, cand] (pledged delegates at the end), live[day][draw, cand], days, pledged_total."""
    as_of = pd.Timestamp(as_of)
    values = values or _state_values(race.cycle, race.party)
    comp = race.components(as_of)
    contests, cands, D = race.draws(as_of, values, comp)
    C = len(cands)
    if C == 0:
        return None
    N = D.shape[0]
    # the districts' and exits' stream is the same with and without the path (C6 changes only the national shock)
    rng = np.random.default_rng([SIM_SEED, race.cycle, int(race.party == "R"), as_of.toordinal()])
    info = comp.drop_duplicates("state").set_index("state")
    k = pc.contests(race.cycle, race.party, as_of)
    rows = {r["state"]: r for _, r in k.iterrows()}
    pledged_total = pdl.seated_pledged(k, race.cycle, race.party, as_of)          # rule 16 as amended

    # rule 17: places already voted carry the real results through the allocator (delta = 0)
    totals = np.zeros((N, C))
    sub = np.zeros((N, C))                       # the places in `places` only (rule 19's C2 against its target)
    real = pdl.allocate_results(race.cycle, race.party, race)
    real["day"] = real["state"].map(race.held)
    done = pdl.seated(real[real["day"] < as_of], race.cycle, race.party, as_of)
    done["state"] = done["state"].astype(str)
    for c, v in done.groupby("candidate_key")["allocated"].sum().items():
        if c in cands:
            totals[:, cands.index(c)] += v
    if places is not None:
        for c, v in done[done["state"].isin(places)].groupby("candidate_key")["allocated"].sum().items():
            if c in cands:
                sub[:, cands.index(c)] += v
    summed = np.zeros((N, C))
    won = np.zeros((N, C), dtype=bool)
    last_v, last_day = None, None
    voted = sorted((race.held[s], s) for s in STATES if s in race.held and race.held[s] < as_of)
    for day, s in voted:
        r = race.result(s)
        if r is None or r[1] == "unclear":
            continue
        summed += np.array([r[0].get(c, 0.0) for c in cands])
        if r[2] in cands:
            won[:, cands.index(r[2])] = True
    usable = [(d_, r) for d_, s in voted if (r := race.result(s)) is not None and r[1] != "unclear"]
    if usable:                                 # rule 8's v before the first simulated day: the last usable voting day
        day = usable[-1][0]
        rs = [r for d_, r in usable if d_ == day]
        last_v = np.tile(np.mean([[r[0].get(c, 0.0) for c in cands] for r in rs], axis=0), (N, 1))

    # the national standing for rule 8's n: the forecast date's shares times the draw's national shock (S16), or a
    # path over time for C6
    nat0 = np.array([race.scaled("US", as_of).get(c, FLOOR) for c in cands])
    other0 = race.other(as_of)
    z, _ = race.standard_draws(as_of, C)
    z = z.astype(np.float64)
    incumbent = (race.cycle, race.party) not in pa.OPEN
    live = np.ones((N, C), dtype=bool)
    by_day = {}
    for j, s in enumerate(contests):
        by_day.setdefault(info.loc[s, "date_known"], []).append(j)
    live_on, days, recorded = {}, sorted(by_day), {}
    # C6: the national shock as a path over time. Each voting day's horizon h = days / 30 gets the walk's value, with
    # independent increments; in the shares, tau * (walk_h - sqrt(h) z) replaces the draws' tau * sqrt(h) z.
    walk_at, w, prev = {}, np.zeros((N, C)), 0.0
    if path:
        prng = np.random.default_rng([SIM_SEED, race.cycle, int(race.party == "R"), as_of.toordinal(), 1])
        for d in days:
            h = max((d - as_of).days, 1) / 30.0
            w = w + np.sqrt(max(h - prev, 0.0)) * prng.standard_normal((N, C))
            walk_at[d], prev = w.copy(), h
    for d in days:
        live_on[d] = live.copy()
        vsum = np.zeros((N, C)); vcount = 0
        for j in by_day[d]:
            s = contests[j]
            x = D[:, j, :].astype(np.float64)
            tot = x.sum(axis=1, keepdims=True)
            if path:
                h = info.loc[s, "days"] / 30.0
                x = x * np.exp(values["tau"] * (walk_at[d] - np.sqrt(h) * z))
                x = x / x.sum(axis=1, keepdims=True) * tot
            sh = np.where(live, x, 0.0)
            sh = sh / np.maximum(sh.sum(axis=1, keepdims=True), 1e-12) * tot            # rule 5
            if s in record:
                recorded[s] = np.percentile(sh, [10, 90], axis=0)
            row = rows.get(s)
            if row is not None:
                pl = pdl.pools(race.cycle, race.party, row)
                nd = sum(len(p["n"]) for p in pl if p["unit"] == "district")
                dist = None
                if nd:
                    dist = []
                    for _ in range(nd):
                        y = sh * np.exp(sig_d * rng.standard_normal((N, C)))           # rule 12
                        y = np.where(live, y, 0.0)
                        dist.append(y / np.maximum(y.sum(axis=1, keepdims=True), 1e-12) * tot)
                got = pdl.allocate_place(race.cycle, race.party, row, sh, _per_district(pl, dist)).astype(np.float64)
                wt, split = pdl.seating(race.cycle, race.party, s, as_of)
                if split is not None:
                    got = np.tile([split.get(c, 0.0) for c in cands], (N, 1))
                else:
                    got = got * wt
                totals += got
                if places is not None and s in places:
                    sub += got
            if info.loc[s, "in51"]:
                top = np.argmax(sh, axis=1)                                              # rule 11
                won[np.arange(N), top] = True
                vsum += sh; vcount += 1
                summed += sh
        if not exits or incumbent:
            continue
        # rules 6 to 8: who leaves after day d
        h = max((d - as_of).days, 1) / 30.0
        tau = values["tau"]
        shock = tau * walk_at[d] if path else tau * np.sqrt(h) * z
        n = nat0[None, :] * np.exp(shock)
        n = np.where(live, n, 0.0)
        n = n / np.maximum(n.sum(axis=1, keepdims=True), 1e-12) * (100 - other0)
        if vcount:
            last_v = vsum / vcount
        if last_v is None:
            continue
        key = totals + 1e-6 * summed
        lead = np.argmax(np.where(live, key, -np.inf), axis=1)
        top = totals[np.arange(N), lead][:, None]
        g = np.where(top > 0, totals / np.where(top > 0, top, 1), 0.0)
        p = p_exit(exit_vals, g, np.log(np.maximum(last_v, FLOOR)), won.astype(float), np.log(np.maximum(n, FLOOR)))
        leave = (rng.random((N, C)) < p) & live
        leave[np.arange(N), lead] = False                                                 # rule 7
        live &= ~leave
    return dict(cands=cands, totals=totals, live_on=live_on, days=days, pledged_total=pledged_total,
                field=list(race.field(as_of)), recorded=recorded, sub=sub)


def _per_district(pools, dist):
    """Map the district shares to the pools' districts in order (one list for all district pools of a place)."""
    if dist is None:
        return None
    return dist


def summary(sim):
    """Rule 18 for one forecast date."""
    t, half = sim["totals"], sim["pledged_total"] / 2
    maj = t > half
    out = pd.DataFrame(dict(candidate_key=sim["cands"], expected=t.mean(0), p10=np.percentile(t, 10, axis=0),
                            p90=np.percentile(t, 90, axis=0), majority=maj.mean(0)))
    out["no_majority"] = float((~maj.any(axis=1)).mean())
    for d in sim["days"]:                                  # rule 18: still in on the morning of each later voting day
        out[f"in_{pd.Timestamp(d).date()}"] = sim["live_on"][d].mean(0)
    out["down_to_three"] = len(sim["field"]) <= 3
    return out
