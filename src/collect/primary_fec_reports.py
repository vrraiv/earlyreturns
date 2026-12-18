"""The F3P reports of presidential primary candidates' campaign committees as one table, dated as filed (DA-14;
PRIMARIES.md section 9, rules 1 to 8 as agreed).

Reads the raw copies that fec_presidential.py saved and writes:

    data/interim/primary_fec_reports.csv       one row per version of each report (original or amendment), with the
                                               date it was filed and its figures as published
    data/interim/primary_fec_checks/           cash-on-hand continuity, amendment sizes, and the age of the newest
                                               report each live candidate had filed on each voting day

`as_known(reports, d)` gives the view of a forecast made on the morning of day d (rule 4): for each report, the latest
version filed before d, ties broken by file number. Nothing here reads a withdrawal or a result.

    python -m src.collect.primary_fec_reports
"""
import glob
import json

import numpy as np
import pandas as pd

from src.collect.common import RAW, ROOT

INTERIM = ROOT / "data" / "interim"
CHECKS = INTERIM / "primary_fec_checks"
OPEN = {(2008, "D"), (2008, "R"), (2012, "R"), (2016, "D"), (2016, "R"), (2020, "D"), (2024, "R")}   # PRIMARIES R11
FIELDS = ["total_receipts", "total_contributions", "total_individual_contributions",
          "individual_itemized_contributions", "individual_unitemized_contributions", "candidate_contribution",
          "loans_received_from_candidate", "transfers_from_affiliated_committee", "federal_funds",
          "total_disbursements"]
KEYS = ["cycle", "party", "candidate_key", "committee_id", "report_type", "coverage_end"]


def raw_dir():
    return sorted((RAW / "fec").glob("*/presidential/manifest.json"))[-1].parent


def share(unitem, total):
    return np.where(total > 0, unitem / total.where(total > 0), np.nan)


def build():
    d = raw_dir()
    m = pd.read_csv(ROOT / "data" / "supplement" / "primary_fec_committees.csv")
    m = m[m.kept]
    cands = pd.read_csv(INTERIM / "primary_candidates.csv").set_index(["cycle", "party", "candidate_key"])
    rows = []
    for _, c in m.iterrows():
        cy = int(c.cycle)
        versions = {}
        for f in glob.glob(str(d / f"reports_pres_{c.committee_id}_*.json")):
            for x in json.loads(open(f, encoding="utf-8").read()):
                versions[x["file_number"]] = x
        filings = json.loads(open(d / f"filings_{c.committee_id}.json", encoding="utf-8").read())
        sus = cands.loc[(cy, c.party, c.candidate_key), "suspended"]
        sus = None if pd.isna(sus) else str(sus)
        for x in versions.values():
            end = str(x["coverage_end_date"])[:10]
            if not cy - 3 <= int(end[:4]) <= cy:   # rule 1: the three years up to the election, and that year
                continue
            r = {"cycle": cy, "party": c.party, "candidate_key": c.candidate_key, "committee_id": c.committee_id,
                 "report_type": x["report_type"], "coverage_start": str(x["coverage_start_date"])[:10],
                 "coverage_end": end, "filed": str(x["receipt_date"])[:10], "file_number": x["file_number"],
                 "amendment_indicator": x.get("amendment_indicator"), "form": "F3P", "source": "reports",
                 "cash_on_hand_beginning": x.get("cash_on_hand_beginning_period"),
                 "cash_on_hand_end": x.get("cash_on_hand_end_period"),
                 "debts_owed_by_committee": x.get("debts_owed_by_committee")}
            for fld in FIELDS:
                r[f"{fld}_period"] = x.get(f"{fld}_period")
                r[f"{fld}_ytd"] = x.get(f"{fld}_ytd")
            # PP-15 readings: the candidate's loan repayments (the API spells the year-to-date field differently)
            r["repayments_loans_made_by_candidate_period"] = x.get("repayments_loans_made_by_candidate_period")
            r["repayments_loans_made_by_candidate_ytd"] = x.get("repayments_loans_made_candidate_ytd")
            r["after_withdrawal"] = bool(sus and r["coverage_start"] > sus) or x["report_type"] == "TER"
            rows.append(r)
        # rule 5: a report with no original among the presidential reports counts from its earliest filing under any
        # form; that filing is added as a version, with the few figures the filings list carries
        have = {}
        for r in rows:
            if r["committee_id"] == c.committee_id and r["cycle"] == cy:
                have.setdefault((r["report_type"], r["coverage_end"]), []).append(r)
        for (rt, end), vs in have.items():
            if any(v["amendment_indicator"] == "N" for v in vs):
                continue
            first = min(v["filed"] for v in vs)
            earlier = [f for f in filings if f.get("report_type") == rt and str(f.get("coverage_end_date"))[:10] == end
                       and f.get("form_type") in ("F3", "F3P", "F3X") and str(f.get("receipt_date"))[:10] < first
                       and f.get("file_number") not in versions]
            for v in vs:
                v["no_original"] = True
            for f in earlier:
                r = {k: vs[0][k] for k in ("cycle", "party", "candidate_key", "committee_id", "report_type",
                                           "coverage_start", "coverage_end", "after_withdrawal")}
                r.update({"filed": str(f["receipt_date"])[:10], "file_number": f.get("file_number"),
                          "amendment_indicator": f.get("amendment_indicator"), "form": f.get("form_type"),
                          "source": "filings list", "no_original": True,
                          "cash_on_hand_beginning": f.get("cash_on_hand_beginning_period"),
                          "cash_on_hand_end": f.get("cash_on_hand_end_period"),
                          "debts_owed_by_committee": f.get("debts_owed_by_committee"),
                          "total_receipts_period": f.get("total_receipts"),
                          "total_individual_contributions_period": f.get("total_individual_contributions"),
                          "total_disbursements_period": f.get("total_disbursements")})
                rows.append(r)
    df = pd.DataFrame(rows)
    df["no_original"] = df.get("no_original", False).fillna(False).astype(bool)
    for p in ("period", "ytd"):   # the small-dollar share (rule 3, added at the owner's request)
        df[f"small_dollar_share_{p}"] = share(df[f"individual_unitemized_contributions_{p}"].astype(float),
                                              df[f"total_individual_contributions_{p}"].astype(float))
    df["open_contest"] = [(a, b) in OPEN for a, b in zip(df.cycle, df.party)]
    return df.sort_values(KEYS + ["filed", "file_number"]).reset_index(drop=True)


def as_known(reports, d):
    """Rule 4: for a forecast on the morning of day d (ISO date), each report's latest version filed before d."""
    r = reports[reports.filed < d]
    return r.sort_values(["filed", "file_number"]).groupby(KEYS, as_index=False).tail(1)


def checks(df):
    CHECKS.mkdir(parents=True, exist_ok=True)
    out = {}
    # amendment sizes: receipts in a report's first and last versions
    g = df[df.source == "reports"].sort_values(["filed", "file_number"]).groupby(KEYS)
    am = g.agg(versions=("file_number", "size"), first_receipts=("total_receipts_period", "first"),
               last_receipts=("total_receipts_period", "last")).reset_index()
    am["change"] = am.last_receipts - am.first_receipts
    am["change_share"] = am.change / am.first_receipts.where(am.first_receipts > 0)
    am.to_csv(CHECKS / "amendment_sizes.csv", index=False)
    out["reports"] = len(am)
    out["reports_amended"] = int((am.versions > 1).sum())
    out["receipt_change_share_abs"] = am[am.versions > 1].change_share.abs().describe(
        percentiles=[.5, .9, .99]).round(4).to_dict()
    # cash-on-hand continuity, in each version as known on the day it was filed
    rows = []
    for _, v in df[df.source == "reports"].iterrows():
        known = as_known(df[(df.committee_id == v.committee_id) & (df.cycle == v.cycle)], v.filed)
        prev = known[known.coverage_end < v.coverage_start].sort_values("coverage_end").tail(1)
        if len(prev) and pd.notna(v.cash_on_hand_beginning) and pd.notna(prev.cash_on_hand_end.iloc[0]):
            rows.append({**{k: v[k] for k in KEYS}, "filed": v.filed, "file_number": v.file_number,
                         "begin": v.cash_on_hand_beginning, "previous_end": prev.cash_on_hand_end.iloc[0],
                         "gap": v.cash_on_hand_beginning - prev.cash_on_hand_end.iloc[0]})
    coh = pd.DataFrame(rows)
    coh.to_csv(CHECKS / "cash_on_hand_continuity.csv", index=False)
    out["coh_compared"] = len(coh)
    out["coh_gap_over_1_dollar"] = int((coh.gap.abs() > 1).sum())
    # staleness: on each voting day, the newest report each live candidate had filed that morning
    cal = pd.read_csv(INTERIM / "primary_calendar.csv").dropna(subset=["date"])
    cands = pd.read_csv(INTERIM / "primary_candidates.csv")
    st = []
    for (cy, pa), days in cal.groupby(["cycle", "party"]):
        if (cy, pa) not in OPEN:
            continue
        for day in sorted(days.date.unique()):
            live = cands[(cands.cycle == cy) & (cands.party == pa) & (cands.announced.fillna("0") < day)
                         & (cands.suspended.fillna("9999") >= day)]
            for _, c in live.iterrows():
                k = as_known(df[(df.cycle == cy) & (df.party == pa) & (df.candidate_key == c.candidate_key)], day)
                newest = k.coverage_end.max() if len(k) else None
                st.append({"cycle": cy, "party": pa, "voting_day": day, "candidate_key": c.candidate_key,
                           "newest_coverage_end": newest,
                           "age_days": (pd.Timestamp(day) - pd.Timestamp(newest)).days if newest else None})
    st = pd.DataFrame(st)
    st.to_csv(CHECKS / "staleness.csv", index=False)
    out["staleness_age_days"] = st.age_days.describe(percentiles=[.5, .9]).round(1).to_dict()
    out["live_candidate_days_with_no_report"] = int(st.newest_coverage_end.isna().sum())
    out["no_original_reports"] = int(df[df.no_original].groupby(KEYS).ngroups)
    out["no_original_with_earlier_filing"] = int(df[df.source == "filings list"].groupby(KEYS).ngroups)
    out["after_withdrawal_versions"] = int(df.after_withdrawal.sum())
    (CHECKS / "summary.json").write_text(json.dumps(out, indent=1, default=str))
    return out


def main():
    df = build()
    df.to_csv(INTERIM / "primary_fec_reports.csv", index=False)
    print(f"{len(df)} versions of {df.groupby(KEYS).ngroups} reports for "
          f"{df.groupby(['cycle', 'party', 'candidate_key']).ngroups} candidates")
    print(json.dumps(checks(df), indent=1, default=str))


if __name__ == "__main__":
    main()
