"""Endorsement and money inputs for the primaries model, as of the morning of a day (PP-15; PRIMARIES.md section 10,
rules 1 to 5 and the readings for the build).

    field_inputs(cycle, party, d, field)   one row per live candidate: e, lam_e, r, w, s, with flags for every floor,
                                           cap, fill and bound, and the latest dates read (for the leak test)

Every endorsement read is dated before d, and every FEC report version read was filed before d. Nothing here reads a
withdrawal, a poll or a result.
"""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.collect.primary_fec_reports import as_known  # noqa: E402

INTERIM = ROOT / "data" / "interim"
PTS = {"governor": 10, "senator": 5, "representative": 1}
THRESHOLD = 20.0          # rule 1: lam_e = min(1, points / 20)
D_FLOOR = 30              # rule 2: days covered, floored
W_LO, W_HI = 0.1, 24.0    # rule 3
S_LO, S_HI = 0.01, 0.99   # rule 4


@lru_cache(None)
def _endorsements():
    return pd.read_csv(INTERIM / "primary_endorsements.csv", low_memory=False)


@lru_cache(None)
def _fec():
    return pd.read_csv(INTERIM / "primary_fec_reports.csv", low_memory=False)


@lru_cache(None)
def _starts(cycle, party):
    c = pd.read_csv(INTERIM / "primary_candidates.csv")
    c = c[(c.cycle == cycle) & (c.party == party)]
    out = {}
    for k, e, a in zip(c.candidate_key, c.exploratory, c.announced):
        dates = [x for x in (e, a) if pd.notna(x)]
        out[k] = min(dates) if dates else None
    return out


def endorsement_points(cycle, party, d, wide=False):
    """{candidate_key: points} from endorsements dated before d (rule 1), and the latest date read. wide: rule 17's
    description, FiveThirtyEight's own points over every category it tracked (2020 and 2024 only)."""
    e = _endorsements()
    e = e[(e.cycle == cycle) & (e.party == party) & (e.date < d)]
    pts = e[e.kind == "points"]
    if len(pts):   # 2008, 2012 (and earlier): the running total at the last entry before d, closing entries out
        pts = pts[pts.entry != "closing"].sort_values("date")
        last = pts.groupby("candidate_key").tail(1)
        return dict(zip(last.candidate_key, last.running_total.astype(float))), (pts.date.max() if len(pts) else None)
    n = e[e.kind == "endorsement"] if wide else e[(e.kind == "endorsement") & e.office.isin(list(PTS))]
    n = n.sort_values(["date", "last_seen"]).groupby(["endorser", "state"]).tail(1)   # the endorser's latest
    if wide:
        out = n.groupby("candidate_key").points_538.sum().astype(float).to_dict()
    else:
        out = n.groupby("candidate_key").office.apply(lambda o: float(sum(PTS[x] for x in o))).to_dict()
    return out, (n.date.max() if len(n) else None)


def _campaign_reports(cycle, party, key, d):
    """The latest version, filed before d, of each usable report (source `reports`) of the candidate's campaign."""
    f = _fec()
    f = f[(f.cycle == cycle) & (f.party == party) & (f.candidate_key == key) & (f.source == "reports")]
    k = as_known(f, d)
    start = _starts(cycle, party).get(key)
    if start is not None:
        k = k[k.coverage_end >= start]
    return k


def _non_overlapping(k):
    """Reports latest first, skipping any whose period overlaps one already taken."""
    taken, keep = [], []
    for i, r in k.sort_values(["coverage_end", "coverage_start"], ascending=False).iterrows():
        if any(not (r.coverage_end < s or r.coverage_start > e) for s, e in taken):
            continue
        taken.append((r.coverage_start, r.coverage_end))
        keep.append(i)
    return k.loc[keep]


def _days(r):
    return max((pd.Timestamp(r.coverage_end) - pd.Timestamp(r.coverage_start)).days + 1, D_FLOOR)


def money(cycle, party, key, d):
    """rho (net receipts per day), w (runway, months) and s (small-dollar share) for one candidate, before fills."""
    k = _campaign_reports(cycle, party, key, d)
    if k.empty:
        return {"rho": None, "w": None, "s": None, "latest_filed": None, "w_flag": "no report"}
    latest = k.assign(_len=(pd.to_datetime(k.coverage_end) - pd.to_datetime(k.coverage_start)).dt.days) \
        .sort_values(["coverage_end", "_len", "filed", "file_number"]).iloc[-1]
    num = lambda x: 0.0 if pd.isna(x) else float(x)   # noqa: E731
    D = _days(latest)
    net = (num(latest.total_receipts_period) - num(latest.candidate_contribution_period)
           - num(latest.loans_received_from_candidate_period))
    rho = max(net, 0.0) / D
    nk = _non_overlapping(k)
    loans_out = max(nk.loans_received_from_candidate_period.fillna(0).sum()
                    - nk.repayments_loans_made_by_candidate_period.fillna(0).sum(), 0.0)
    other_debts = max(num(latest.debts_owed_by_committee) - loans_out, 0.0)
    cash = num(latest.cash_on_hand_end) - other_debts
    spend = num(latest.total_disbursements_period) / D * 30.4
    if cash <= 0:
        w, flag = W_LO, "net cash <= 0"
    elif spend <= 0:
        w, flag = W_HI, "spending <= 0"
    else:
        raw = cash / spend
        w, flag = min(max(raw, W_LO), W_HI), ("floor" if raw < W_LO else "cap" if raw > W_HI else "")
    both = nk.dropna(subset=["individual_unitemized_contributions_period", "total_individual_contributions_period"])
    tot = both.total_individual_contributions_period.sum()
    s = None if tot <= 0 or both.empty else both.individual_unitemized_contributions_period.sum() / tot
    return {"rho": rho, "w": w, "s": s, "latest_filed": k.filed.max(), "w_flag": flag}


def field_inputs(cycle, party, d, field):
    """Rules 1 to 5 over the live field on the morning of d (an ISO date string)."""
    field = list(field)
    k = len(field)
    pts, last_end = endorsement_points(cycle, party, d)
    P = {c: pts.get(c, 0.0) for c in field}
    tot = sum(P.values())
    lam = min(1.0, tot / THRESHOLD)
    m = {c: money(cycle, party, c, d) for c in field}
    rows = []
    rhos = [m[c]["rho"] for c in field if m[c]["rho"] is not None]
    r_defined = len(rhos) >= 2 and sum(rhos) > 0
    med_rho = float(np.median(rhos)) if rhos else None
    rho = {c: (m[c]["rho"] if m[c]["rho"] is not None else med_rho) for c in field}
    rsum = sum(v for v in rho.values() if v is not None) if r_defined else 0.0
    ws = [m[c]["w"] for c in field if m[c]["w"] is not None]
    ss = [min(max(m[c]["s"], S_LO), S_HI) for c in field if m[c]["s"] is not None]
    for c in field:
        e = 100.0 * P[c] / tot if tot > 0 else None
        r = 100.0 * rho[c] / rsum if r_defined else None
        w = m[c]["w"] if m[c]["w"] is not None else (float(np.median(ws)) if ws else None)
        s = m[c]["s"]
        s_fill = s is None
        s = (float(np.median(ss)) if ss else None) if s is None else s
        s_clip = s is not None and not s_fill and not (S_LO <= s <= S_HI)
        s = None if s is None else min(max(s, S_LO), S_HI)
        rows.append({"cycle": cycle, "party": party, "day": d, "candidate_key": c, "k": k,
                     "points": P[c], "field_points": tot, "lam_e": lam, "e": e, "r": r, "w": w, "s": s,
                     "e_floor": e is not None and e < 1, "r_defined": r_defined,
                     "r_fill": m[c]["rho"] is None and r_defined, "r_floor": r is not None and r < 1,
                     "w_fill": m[c]["w"] is None, "w_flag": m[c]["w_flag"], "s_fill": s_fill, "s_clip": s_clip,
                     "latest_endorsement_read": last_end, "latest_filing_read": m[c]["latest_filed"]})
    return pd.DataFrame(rows)


def exit_x(df):
    """Rule 6's x for each input, from field_inputs() rows."""
    even = np.log(100.0 / df.k)
    e = np.log(np.maximum(df.e.fillna(100.0 / df.k), 1.0))
    out = pd.DataFrame({
        "x_e": df.lam_e * e + (1 - df.lam_e) * even,
        "x_r": np.where(df.r_defined, np.log(np.maximum(df.r.fillna(1.0), 1.0)), even),
        "x_w": np.log(df.w.astype(float)),
        "x_s": np.log(df.s.astype(float) / (1 - df.s.astype(float))),
    }, index=df.index)
    return out
