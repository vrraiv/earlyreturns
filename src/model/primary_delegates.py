"""Delegate allocation for the primaries (PP-7; PRIMARIES.md section 5, rules 11 to 17).

A place's pledged delegates are split into pools (rule 15): Democrats' district delegates, allocated district by
district, and their statewide delegates (at-large and pledged party leaders); Republicans' pools as the hand-entered
file `data/supplement/primary_r_allocation_detail.csv` gives them, or by the allocation class where it has no entry.
Every allocator works on shares[draw, candidate] (points), so one call allocates a pool in all draws at once.
Rounding is by largest remainder in every pool (rule 15).

    allocate_place(cycle, party, state, state_shares, district_shares=None, as_of=None) -> delegates[draw, candidate]
    places(cycle, party, as_of)  -> the places with their pledged delegates and pools
    check_c1(cycle, party)       -> rule 19, C1: real results through the allocator, against the Green Papers' tables

The allocator reads no forecast.
"""
import re
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import primary_calendar as pc  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data/interim"
SUPP = ROOT / "data/supplement"
DETAIL = SUPP / "primary_r_allocation_detail.csv"
D_THRESHOLD = 15.0


# ---------------------------------------------------------------- rounding and the allocators (rule 15)

def largest_remainder(quota, k):
    """quota[draw, cand] >= 0 (fractional seats), k[draw] seats to hand out: floors, then the largest remainders."""
    quota = np.asarray(quota, dtype=np.float64)
    k = np.broadcast_to(np.asarray(k, dtype=np.int64), quota.shape[:1])
    base = np.floor(quota + 1e-9)
    left = (k - base.sum(axis=1)).astype(np.int64)
    rem = np.where(quota > 0, quota - base, -1.0)
    order = np.argsort(-rem, axis=1, kind="stable")
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(quota.shape[1])[None, :].repeat(len(quota), 0), axis=1)
    extra = (rank < left[:, None]) & (rem >= 0)
    return (base + extra).astype(np.int64)


def _top(s):
    """Index of the top candidate in each draw (ties to the lower index, as numpy's argmax)."""
    return np.argmax(s, axis=1)


def _one_hot(idx, c):
    out = np.zeros((len(idx), c), dtype=bool)
    out[np.arange(len(idx)), idx] = True
    return out


def qualifying(s, threshold, fallbacks=()):
    """Mask of candidates at or above the threshold, lowered by the fallbacks in turn wherever no one qualifies."""
    if threshold is None or np.isnan(threshold):
        return s > 0, np.ones(len(s), dtype=bool)
    q = s >= threshold
    for t in fallbacks:
        none = ~q.any(axis=1)
        if not none.any():
            break
        q[none] = s[none] >= t
    return q, q.any(axis=1)


def proportional(s, n, threshold=None, fallbacks=(), trigger=None, sole=False, none_qualify="proportional",
                 denominator="qualified"):
    """n delegates in proportion to the qualifying candidates' shares."""
    n_draw, c = s.shape
    q, anyq = qualifying(s, threshold, fallbacks)
    # no one qualifies and no fallback applies
    if none_qualify == "proportional":
        q[~anyq] = s[~anyq] > 0
    elif none_qualify == "wta":
        q[~anyq] = _one_hot(_top(s[~anyq]), c)
    sq = np.where(q, s, 0.0)
    tot = sq.sum(axis=1, keepdims=True)
    if denominator == "total":
        k = np.rint(n * tot[:, 0] / 100.0).astype(np.int64)
        quota = np.where(tot > 0, sq / np.where(tot > 0, tot, 1) * k[:, None], 0.0)
    else:
        k = np.where(tot[:, 0] > 0, n, 0)
        quota = np.where(tot > 0, sq / np.where(tot > 0, tot, 1) * n, 0.0)
    out = largest_remainder(quota, k)
    if none_qualify == "unbound":
        out[~anyq] = 0
    take = np.zeros(n_draw, dtype=bool)
    if trigger is not None and not np.isnan(trigger):
        take |= s.max(axis=1) > trigger
    if sole:
        take |= q.sum(axis=1) == 1
    if take.any():
        out[take] = 0
        out[take, _top(s[take])] = n
    return out


def wta(s, n, **_):
    out = np.zeros(s.shape, dtype=np.int64)
    out[np.arange(len(s)), _top(s)] = n
    return out


def two_to_one(s, n, threshold=None, fallbacks=(), trigger=None, sole=False, none_qualify="proportional", **_):
    """A district's n (3) delegates: winner two-thirds, runner-up the rest, unless the trigger or a sole qualifier
    gives all to the winner. Where a threshold is set and no one meets it, none_qualify decides."""
    out = np.zeros(s.shape, dtype=np.int64)
    order = np.argsort(-s, axis=1, kind="stable")
    first, second = order[:, 0], order[:, 1] if s.shape[1] > 1 else order[:, 0]
    r = np.arange(len(s))
    hi = int(np.ceil(2 * n / 3))
    out[r, first] = hi
    out[r, second] += n - hi
    has_thr = threshold is not None and not np.isnan(threshold)
    q, anyq = qualifying(s, threshold, fallbacks)
    take = np.zeros(len(s), dtype=bool)
    if trigger is not None and not np.isnan(trigger):
        take |= s.max(axis=1) > trigger
    if has_thr:
        nq = q.sum(axis=1)
        if sole:
            take |= nq == 1
        none = nq == 0
        if none.any():
            if none_qualify == "unbound":
                out[none] = 0
            elif none_qualify == "wta":
                take |= none
            elif none_qualify == "top3":
                o = np.zeros((none.sum(), s.shape[1]), dtype=np.int64)
                np.put_along_axis(o, order[none][:, :3], n // 3, axis=1)
                out[none] = o
            else:
                out[none] = proportional(s[none], n)
    take |= (s > 0).sum(axis=1) <= 1             # one live candidate left takes the unit
    out[take] = 0
    out[take, first[take]] = n
    return out


def top3_one_each(s, n, threshold=None, fallbacks=(), **kw):
    """Rhode Island's district rule: three or more qualify, one each to the top three; otherwise as two-to-one."""
    out = two_to_one(s, n, threshold=threshold, fallbacks=fallbacks, **kw)
    q, _ = qualifying(s, threshold, fallbacks)
    trig = kw.get("trigger")
    hit = s.max(axis=1) > trig if trig is not None and not np.isnan(trig) else np.zeros(len(s), dtype=bool)
    three = (q.sum(axis=1) >= 3) & ~hit          # a winner over the trigger takes the unit (review, 2026-12-02)
    if three.any():
        order = np.argsort(-np.where(q[three], s[three], -1), axis=1, kind="stable")[:, :3]
        o = np.zeros((three.sum(), s.shape[1]), dtype=np.int64)
        np.put_along_axis(o, order, 1, axis=1)
        out[three] = o * (n // 3)
    return out


# ---- the variants entered in the detail file's `variant` column (rules the five methods do not express)

def _one_each_then_rest(s, n, threshold=15.0, trigger=50.0, **_):
    """Arkansas statewide: one delegate to each candidate at the threshold; a majority winner takes the rest, else
    the rest in proportion among those at the threshold."""
    q = s >= threshold
    out = q.astype(np.int64)
    rest = n - out.sum(axis=1)
    maj = s.max(axis=1) > 50.0
    prop = np.zeros_like(out)
    sq = np.where(q, s, 0.0)
    tot = sq.sum(axis=1, keepdims=True)
    quota = np.where(tot > 0, sq / np.where(tot > 0, tot, 1) * rest[:, None], 0.0)
    prop = largest_remainder(quota, np.where(tot[:, 0] > 0, rest, 0))
    out = out + np.where(maj[:, None], 0, prop)
    top = _top(s)
    out[maj, top[maj]] += rest[maj]
    none = tot[:, 0] <= 0
    out[none] = proportional(s[none], n)
    return out


def _min_qualifiers(m):
    def f(s, n, threshold=None, trigger=None, **_):
        thr = threshold if threshold is not None and not np.isnan(threshold) else 15.0
        q = s >= thr
        use = q.sum(axis=1) >= m
        out = proportional(s, n, threshold=thr, trigger=trigger)
        out[~use] = proportional(s[~use], n, trigger=trigger)
        return out
    return f


def _total_rest_to_winner(floor):
    def f(s, n, threshold=None, **_):
        thr = threshold if threshold is not None and not np.isnan(threshold) else 0.0
        q = s >= thr
        x = n * s / 100.0
        k = np.floor(x + 1e-9) if floor else np.floor(x + 0.5)
        out = np.where(q, k, 0).astype(np.int64)
        over = out.sum(axis=1) > n                       # rounding past n: trim from the smallest qualifier
        while over.any():
            sm = np.argmin(np.where(out > 0, s, np.inf), axis=1)
            out[over, sm[over]] -= 1
            over = out.sum(axis=1) > n
        out[np.arange(len(s)), _top(s)] += n - out.sum(axis=1)
        return out
    return f


def _lone_shares_top2(s, n, threshold=20.0, trigger=50.0, **kw):
    """Texas statewide: a majority takes all; else proportional among those at 20%; a lone qualifier shares with the
    runner-up in proportion; no qualifier, in proportion to all."""
    out = proportional(s, n, threshold=threshold, trigger=trigger, none_qualify="proportional")
    q = s >= threshold
    lone = (q.sum(axis=1) == 1) & (s.max(axis=1) <= trigger)
    if lone.any():
        order = np.argsort(-s[lone], axis=1, kind="stable")[:, :2]
        m = np.zeros((lone.sum(), s.shape[1]), dtype=bool)
        np.put_along_axis(m, order, True, axis=1)
        out[lone] = proportional(np.where(m, s[lone], 0.0), n)
    return out


def _tiered_80_60(s, n, threshold=20.0, **_):
    """Minnesota 2024, per district of 3: 80% takes 3; 60% takes 2 and the next qualifier 1; otherwise one each to the
    highest qualifiers (at 20%). Delegates left over go to the winner (judgment)."""
    out = np.zeros(s.shape, dtype=np.int64)
    order = np.argsort(-s, axis=1, kind="stable")
    q = s >= threshold
    r = np.arange(len(s))
    top = order[:, 0]
    a = s.max(axis=1)
    for i in range(len(s)):
        if a[i] >= 80:
            out[i, top[i]] = n
            continue
        quals = [c for c in order[i] if q[i, c]]
        if a[i] >= 60:
            out[i, top[i]] = 2
            nxt = [c for c in quals if c != top[i]][:1]
            for c in nxt:
                out[i, c] += 1
        else:
            for c in quals[:3]:
                out[i, c] += 1
        out[i, top[i]] += n - out[i].sum()
    return out


VARIANTS = {"one_each_then_rest": _one_each_then_rest, "min_qualifiers_2": _min_qualifiers(2),
            "min_qualifiers_3": _min_qualifiers(3), "total_round_rest_to_winner": _total_rest_to_winner(False),
            "total_floor_rest_to_winner": _total_rest_to_winner(True), "lone_shares_top2": _lone_shares_top2,
            "tiered_80_60": _tiered_80_60}


METHODS = {"wta": wta, "two_to_one": two_to_one, "proportional": proportional, "top3_one_each": top3_one_each,
           "other": proportional}


# ---------------------------------------------------------------- places and pools (rules 14 and 15)

@lru_cache(maxsize=None)
def _units():
    u = pd.read_csv(INTERIM / "primary_delegate_units.csv", low_memory=False)
    return u[u["unit"].astype(str).str.match(r"^CD\d+$") | (u["unit"] == "Total Delegates")]


@lru_cache(maxsize=None)
def _main_table(cycle, party, state):
    """The district table of a place: the table that has a 'Total Delegates' unit and congressional districts."""
    u = _units()
    x = u[(u.cycle == cycle) & (u.party == party) & (u.state == state)]
    for t, g in x.groupby("table", sort=False):
        if (g["unit"] == "Total Delegates").any():
            return g
    return x.iloc[0:0]


def district_delegates(cycle, party, state, total_district):
    """Rule 14: each congressional district's delegates, from the district tables where they give them, else the
    district pool split evenly across the state's districts (remainders to the lowest numbers)."""
    g = _main_table(cycle, party, state)
    cd = g[g["unit"].str.startswith("CD")].drop_duplicates("unit")
    if len(cd) and abs(cd["unit_delegates"].sum() - total_district) < 0.5:
        cd = cd.assign(k=cd["unit"].str[2:].astype(int)).sort_values("k")
        return cd["unit_delegates"].astype(int).tolist()
    n = n_districts(cycle, state)
    if not n or total_district <= 0:
        return []
    base, extra = divmod(int(round(total_district)), n)
    return [base + (1 if i < extra else 0) for i in range(n)]


@lru_cache(maxsize=None)
def _rules_raw():
    return pd.read_csv(INTERIM / "primary_delegate_rules.csv")


def n_districts(cycle, state):
    """Congressional districts in the state that cycle, read from the Republican breakdown text ('re: 7 congressional
    districts'); 2028 uses 2024's (the same apportionment)."""
    cy = pc.STANDIN_CYCLE if cycle > max(pc.PAST) else cycle
    r = _rules_raw()
    x = r[(r.cycle == cy) & (r.party == "R") & (r.state == state)]
    for t in x["delegate_breakdown"].dropna():
        m = re.search(r"re:\s*(\d+)\s+congressional district", t)
        if m:
            return int(m.group(1))
    return 0


@lru_cache(maxsize=None)
def _alloc_d():
    return pd.read_csv(INTERIM / "primary_delegate_allocation_d.csv")


def d_split(cycle, state, pledged):
    """Democrats: (district delegates, statewide delegates). 2016 on from the allocation spreadsheet; before, from
    the breakdown text ('34 district / 11 at large; 7 Pledged PLEOs'). 2028 from the Call's Appendix B has pledged
    only, so 2024's split is scaled to it."""
    if cycle > max(pc.PAST):
        d, s = d_split(pc.STANDIN_CYCLE, state, None)
        if d + s == 0:
            return 0, pledged
        dd = int(round(pledged * d / (d + s)))
        return dd, pledged - dd
    if cycle >= 2016:
        a = _alloc_d()
        x = a[(a.cycle == cycle) & (a.state == state)]
        if len(x):
            x = x.iloc[0]
            return int(x["district"]), int(x["at_large"] + x["pledged_pleo"])
    r = _rules_raw()
    x = r[(r.cycle == cycle) & (r.party == "D") & (r.state == state)]
    t = x["delegate_breakdown"].dropna()
    if len(t):
        t = t.iat[0]
        dist = re.search(r"(\d+)\s+district", t)
        at = re.search(r"(\d+)\s+at large", t)
        pleo = re.search(r"(\d+)\s+Pledged PLEO", t)
        d = int(dist.group(1)) if dist else 0
        s = (int(at.group(1)) if at else 0) + (int(pleo.group(1)) if pleo else 0)
        if d + s:
            return d, s
    return 0, int(pledged or 0)


@lru_cache(maxsize=None)
def _detail():
    if not DETAIL.exists():
        return pd.DataFrame(columns=["cycle", "state", "pool"])
    return pd.read_csv(DETAIL, dtype={"cycle": int}, keep_default_na=False)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def _fallbacks(x):
    return tuple(float(v) for v in str(x).split(";") if v.strip() != "") if x not in (None, "") else ()


def pools(cycle, party, row):
    """The pools of one place (a row of pc.contests): [dict(pool, n, unit, method, params)], unit 'state' or
    'district' (then n is a list of district delegates). Unpooled (unbound) delegates are left out; they still count
    in the place's pledged total (rule 15)."""
    pledged = int(round(row["pledged"])) if pd.notna(row["pledged"]) else 0
    cls = row["allocation_class"]
    if pledged <= 0 or cls in ("unbound", "no_contest"):
        return []
    if party == "D":
        d, s = d_split(cycle, row["state"], pledged)
        if d + s != pledged:                       # the split and the pledged count disagree: trust pledged
            s = pledged - d if d <= pledged else pledged
            d = pledged - s
        thr = dict(threshold=D_THRESHOLD, fallbacks=(), none_qualify="leader_less_10")
        out = []
        dd = district_delegates(cycle, "D", row["state"], d) if d else []
        if dd:
            out.append(dict(pool="district", unit="district", n=dd, method="proportional", params=thr))
        else:
            s += d
        out.append(dict(pool="statewide", unit="state", n=s, method="proportional", params=thr))
        return out
    cy = pc.STANDIN_CYCLE if cycle > max(pc.PAST) else cycle
    det = _detail()
    det = det[(det["cycle"] == cy) & (det["state"] == row["state"])]
    if len(det):
        out = []
        for _, p in det.iterrows():
            n = int(_num(p["delegates"]))
            if p["method"] == "":                    # entered with no method: unbound (Virginia 2024's leaders)
                continue
            params = dict(threshold=_num(p["threshold"]), fallbacks=_fallbacks(p["fallbacks"]),
                          trigger=_num(p["trigger"]), sole=str(p["sole_qualifier_takes_all"]).lower() == "true",
                          none_qualify=p["none_qualify"] or "proportional",
                          denominator=p["denominator"] or "qualified")
            if p.get("trigger_scope", "") == "state":
                params["trigger_scope"] = "state"
            method = p["method"] or "proportional"
            variant = p.get("variant", "")
            if variant == "by_name":                 # delegates elected by name: the unit's winner (judgment)
                method, variant = "wta", ""
            elif variant == "top3_if_none":
                method, variant = "two_to_one", ""
                params["none_qualify"] = "top3"
            if variant:
                params["variant"] = variant
            if p["pool"] == "district":
                dd = district_delegates(cycle, "R", row["state"], n)
                out.append(dict(pool="district", unit="district", n=dd, method=method, params=params))
            else:
                out.append(dict(pool=p["pool"], unit="state", n=n, method=method, params=params))
        return out
    thr = _num(row["threshold_pct"]) if not str(row["threshold_pct"]).count("/") else \
        _num(str(row["threshold_pct"]).split("/")[0])
    if cls == "winner_take_all":
        return [dict(pool="statewide", unit="state", n=pledged, method="wta", params={})]
    return [dict(pool="statewide", unit="state", n=pledged, method="proportional",
                 params=dict(threshold=thr, trigger=_rules_trigger(cycle, row["state"]),
                             unentered=cls == "winner_take_most"))]


def _rules_trigger(cycle, state):
    """Rule 15, a place with no hand entry: the rules file's majority trigger ('majority' is 50; a number is taken
    as given), else none."""
    r = _rules_raw()
    x = r[(r.cycle == cycle) & (r.party == "R") & (r.state == state)]["wta_trigger"].dropna()
    if not len(x):
        return np.nan
    t = str(x.iat[0])
    if "majority" in t.lower():
        return 50.0
    m = re.search(r"(\d+(?:\.\d+)?)", t)
    return float(m.group(1)) if m else np.nan


def _d_proportional(s, n):
    """Democrats: 15 points; if no one reaches it, the leader's share less 10 points (the DNC's rule)."""
    q = s >= D_THRESHOLD
    none = ~q.any(axis=1)
    if none.any():
        q[none] = s[none] >= (s[none].max(axis=1, keepdims=True) - 10.0)
    sq = np.where(q, s, 0.0)
    tot = sq.sum(axis=1, keepdims=True)
    quota = np.where(tot > 0, sq / np.where(tot > 0, tot, 1) * n, 0.0)
    return largest_remainder(quota, np.where(tot[:, 0] > 0, n, 0))


def run_pool(p, s, party):
    """Allocate one pool on shares s[draw, cand] (one unit)."""
    if party == "D":
        return _d_proportional(s, p["n"] if p["unit"] == "state" else None)
    prm = {k: v for k, v in p["params"].items() if k not in ("unentered", "variant", "trigger_scope")}
    v = p["params"].get("variant")
    if v:
        return VARIANTS[v](s, p["n"], **prm)
    return METHODS[p["method"]](s, p["n"], **prm)


def allocate_place(cycle, party, row, state_shares, district_shares=None):
    """Rule 15 for one place: delegates[draw, cand]. state_shares[draw, cand] in points (the live candidates; others
    at 0). district_shares[district][draw, cand], or None for rule 19's delta = 0 (statewide shares everywhere)."""
    out = np.zeros(state_shares.shape, dtype=np.int64)
    for p in pools(cycle, party, row):
        take = None
        if p["params"].get("trigger_scope") == "state":      # a statewide trigger that takes this pool too
            take = state_shares.max(axis=1) > p["params"]["trigger"]
            p = dict(p, params=dict(p["params"], trigger=np.nan))
        part = np.zeros(state_shares.shape, dtype=np.int64)
        if p["unit"] == "state":
            part += run_pool(p, state_shares, party)
        else:
            for i, n in enumerate(p["n"]):
                s = state_shares if district_shares is None else district_shares[i]
                part += run_pool(dict(p, n=n, unit="state"), s, party)
        if take is not None and take.any():
            whole = part[take].sum(axis=1)
            part[take] = 0
            part[take, _top(state_shares[take])] = whole
        out += part
    return out


# ---------------------------------------------------------------- C1 (rule 19): real results through the allocator

def target(cycle, party):
    """Pledged delegates by place and candidate as first allocated: the 'Total Delegates' row of each place's
    district or delegate table (Green Papers), 2016 to 2024."""
    u = pd.read_csv(INTERIM / "primary_delegate_units.csv", low_memory=False)
    u = u[(u.cycle == cycle) & (u.party == party) & (u.unit == "Total Delegates") & (u.line == "candidate")]
    rows = []
    for (st, t), g in u.groupby(["state", "table"], sort=False):
        rows.append(g.assign(table=t))
    if not rows:
        return pd.DataFrame(columns=["state", "candidate_key", "delegates"])
    u = pd.concat(rows)
    first = u.groupby("state")["table"].first()          # one table per place
    u = u[u["table"] == u["state"].map(first)]
    return u.groupby(["state", "candidate_key"], as_index=False)["delegates"].sum(min_count=1).fillna(0)


def allocate_results(cycle, party, race=None):
    """Real results (the main contest's shares, Race.result) through the allocator with delta = 0: one row per place
    and candidate, with its basis. E10 (after the review of 2026-12-02): a place held with no usable result keeps its
    delegates, from the Green Papers' first allocation where a table has the place (basis 'table'), else allocated on
    the national average on the result scale that day (basis 'national')."""
    from primary_state import Race
    race = race or Race(cycle, party)
    k = pc.contests(cycle, party)
    tgt = target(cycle, party) if cycle in pc.PAST and cycle >= 2016 else None
    rows = []
    for _, row in k.iterrows():
        res = race.result(row["state"])
        day = race.held.get(row["state"])
        if res is None or res[1] == "unclear":
            if day is None:
                continue
            t = tgt[tgt["state"] == row["state"]] if tgt is not None else None
            if t is not None and len(t) and abs(t["delegates"].sum() - row["pledged"]) < 0.5:
                for c, v in zip(t["candidate_key"], t["delegates"]):
                    rows.append(dict(state=row["state"], candidate_key=c, allocated=int(v), unentered=False,
                                     pledged=row["pledged"], allocation_class=row["allocation_class"], basis="table"))
                continue
            nat = race.scaled("US", day)
            if not nat:
                continue
            cands = sorted(nat)
            d = allocate_place(cycle, party, row, np.array([[nat[c] for c in cands]]))[0]
            for c, v in zip(cands, d):
                rows.append(dict(state=row["state"], candidate_key=c, allocated=int(v), unentered=False,
                                 pledged=row["pledged"], allocation_class=row["allocation_class"], basis="national"))
            continue
        shares = {c: v for c, v in res[0].items() if c}          # points, as Race.result gives them
        cands = sorted(shares)
        unc = _uncommitted(cycle, party, row["state"], race.held.get(row["state"]))
        s = np.array([[shares[c] for c in cands] + [unc]])        # E5: an uncommitted line's delegates go to no one
        d = allocate_place(cycle, party, row, s)[0][:-1]
        unentered = any(p["params"].get("unentered") for p in pools(cycle, party, row))
        for c, v in zip(cands, d):
            rows.append(dict(state=row["state"], candidate_key=c, allocated=int(v), unentered=unentered,
                             pledged=row["pledged"], allocation_class=row["allocation_class"], basis="result"))
    return pd.DataFrame(rows)


@lru_cache(maxsize=None)
def _raw_results():
    r = pd.read_csv(INTERIM / "primary_results.csv", low_memory=False)
    r = r[r["rcv_round"].isna() | r["rcv_round"].eq("first")]
    return r.assign(date=pd.to_datetime(r["date"]))


def _uncommitted(cycle, party, state, day):
    """E5: the summed share (points) of a contest's uncommitted lines."""
    if day is None:
        return 0.0
    r = _raw_results()
    x = r[(r.cycle == cycle) & (r.party == party) & (r.state == state) & (r.date == day) & (r.line == "uncommitted")]
    return float(100 * x["share"].sum())


def check_c1(cycle, party):
    a = allocate_results(cycle, party)
    a = a[a["basis"] == "result"]
    t = target(cycle, party)
    m = a.merge(t, on=["state", "candidate_key"], how="outer").fillna({"allocated": 0, "delegates": 0})
    m = m[m["state"].isin(set(t["state"]) & set(a["state"]))]
    m["miss"] = (m["allocated"] - m["delegates"]).abs()
    by = m.groupby("state").agg(miss=("miss", "sum"), allocated=("allocated", "sum"), target=("delegates", "sum"),
                                cls=("allocation_class", "first"), unentered=("unentered", "first"))
    return m, by


if __name__ == "__main__":
    for cy, p in [(2016, "D"), (2016, "R"), (2020, "D"), (2024, "R")]:
        m, by = check_c1(cy, p)
        print(f"{cy} {p}: places {len(by)}, delegates targeted {by.target.sum():.0f}, allocated {by.allocated.sum():.0f}, "
              f"absolute miss {by.miss.sum():.0f} ({by.miss.sum() / max(by.target.sum(), 1):.1%})")
        print(by[by.miss > 0].sort_values("miss", ascending=False).head(12).to_string())


# ---------------------------------------------------------------- rule 13: the district spread

def district_lines(party):
    """Every candidate line in the 2016-2024 district tables for the party, with its district share and the main
    contest's statewide share (both in points), for candidates at 5 points or more statewide."""
    from primary_state import Race
    u = pd.read_csv(INTERIM / "primary_delegate_units.csv", low_memory=False)
    u = u[(u.party == party) & u["unit"].astype(str).str.match(r"^CD\d+$") & u["votes"].notna()]
    rows = []
    import primary_avg as pa
    for cy in sorted(u.cycle.unique()):
        if (int(cy), party) not in pa.OPEN:       # rule 13 as amended 2026-12-02: the open contests only (rule 1)
            continue
        race = Race(int(cy), party)
        for st, g in u[u.cycle == cy].groupby("state"):
            res = race.result(st)
            if res is None or res[1] == "unclear":
                continue
            t = g[g["table"] == g["table"].iat[0]]
            tot = t["unit_votes"].where(t["unit_votes"] > 0, t.groupby("unit")["votes"].transform("sum"))
            t = t.assign(dshare=100 * t["votes"] / tot)          # the district's whole vote (2020 on: winners listed only)
            t = t[t["line"] == "candidate"]
            for _, x in t.iterrows():
                s = res[0].get(x["candidate_key"])
                if s is not None and s >= 5:
                    rows.append(dict(cycle=int(cy), state=st, unit=x["unit"], candidate_key=x["candidate_key"],
                                     state_share=s, district_share=x["dshare"]))
    d = pd.DataFrame(rows)
    d["dev"] = np.log(np.maximum(d["district_share"], 1.0) / np.maximum(d["state_share"], 1.0))
    return d


@lru_cache(maxsize=None)
def _lines(party):
    return district_lines(party)


def sigma_d(party, leave_out=None, only=None):
    """Rule 13: the SD of log(district share / state share); leave_out drops that cycle's tables, only keeps one."""
    d = _lines(party)
    if leave_out is not None:
        d = d[d["cycle"] != leave_out]
    if only is not None:
        d = d[d["cycle"] == only]
    return float(d["dev"].std(ddof=1)), len(d)


def sigma_report():
    rows = []
    for p in "DR":
        d = _lines(p)
        for label, x in (("all", d), ("2016 only", d[d.cycle == 2016]), ("without 2016", d[d.cycle != 2016])):
            rows.append(dict(party=p, lines=label, n=len(x), sd=x["dev"].std(ddof=1), mean=x["dev"].mean()))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- rule 16 as amended: delegations seated as known

@lru_cache(maxsize=None)
def _seating():
    f = SUPP / "primary_seating.csv"
    if not f.exists():
        return pd.DataFrame(columns=["cycle", "party", "state", "from_date", "weight", "split"])
    d = pd.read_csv(f, dtype={"cycle": int}, keep_default_na=False)
    return d.assign(from_date=pd.to_datetime(d["from_date"]), weight=d["weight"].astype(float))


def seating(cycle, party, state, as_of):
    """(weight, split or None) for a place as known on a date: the latest decision on or before it; else (1, None)."""
    d = _seating()
    x = d[(d.cycle == cycle) & (d.party == party) & (d.state == state) & (d.from_date <= pd.Timestamp(as_of))]
    if not len(x):
        return 1.0, None
    r = x.sort_values("from_date").iloc[-1]
    split = None
    if r["split"]:
        split = {k: float(v) for k, v in (p.split(":") for p in r["split"].split(";"))}
    return float(r["weight"]), split


def seated(alloc, cycle, party, as_of):
    """Allocations (rows of allocate_results) as seated on a date: weighted, or replaced by a split the party set."""
    out = []
    for st, g in alloc.groupby("state", sort=False):
        w, split = seating(cycle, party, st, as_of)
        if split is not None:
            out.append(pd.DataFrame(dict(state=st, candidate_key=list(split), allocated=list(split.values()))))
        else:
            out.append(g[["state", "candidate_key"]].assign(allocated=g["allocated"] * w))
    return pd.concat(out, ignore_index=True) if out else alloc[["state", "candidate_key", "allocated"]]


def seated_pledged(contests, cycle, party, as_of):
    """The bar's denominator: every place's pledged delegates times its weight as known on the date."""
    return float(sum((r["pledged"] if pd.notna(r["pledged"]) else 0.0) * seating(cycle, party, r["state"], as_of)[0]
                     for _, r in contests.iterrows()))
