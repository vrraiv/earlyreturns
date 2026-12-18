"""FEC reports of presidential primary candidates' campaign committees (DA-14; PRIMARIES.md section 9).

    python -m src.collect.fec_presidential map      draft candidate -> FEC candidate and committee map, for checking
                                                     by hand: data/supplement/primary_fec_committees_draft.csv
    python -m src.collect.fec_presidential check    the map cut to each campaign's committees, with hand decisions:
                                                     data/supplement/primary_fec_committees.csv
    python -m src.collect.fec_presidential fetch    every version of every report of each committee in the checked
                                                     map (data/supplement/primary_fec_committees.csv), raw

Raw responses go to data/raw/fec/<date>/presidential/, one JSON file per request, with manifest.json (endpoint,
parameters without the key, time, bytes, sha256). The API key never enters a saved URL or file: requests are built
here, not through common.fetch, whose manifest logs the full URL. Whole responses are kept, every version of every
report (originals and amendments, each with the date it was filed), since a forecast may see only what had been filed
by its own date. Nothing here reads a result.
"""
import datetime as dt
import hashlib
import json
import sys
import time

import pandas as pd

from src.collect.common import RAW, ROOT, SESSION, env_key

API = "https://api.open.fec.gov/v1"
OPEN = {(2008, "D"), (2008, "R"), (2012, "R"), (2016, "D"), (2016, "R"), (2020, "D"), (2024, "R")}   # PRIMARIES R11
SUPP = ROOT / "data" / "supplement"


def key():
    k = env_key("fec_api_key")
    if not k or k == "DEMO_KEY":
        raise SystemExit("set fec_api_key in .env (DEMO_KEY is too slow for this)")
    return k


def out_dir():
    d = RAW / "fec" / dt.date.today().isoformat() / "presidential"
    d.mkdir(parents=True, exist_ok=True)
    return d


def call(path, params, name, d):
    """One request, all pages, saved as name.json; reused if already saved."""
    f = d / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text())
    k, out, page = key(), [], 1
    while True:
        for attempt in range(20):
            try:
                r = SESSION.get(f"{API}{path}", params={**params, "api_key": k, "per_page": 100, "page": page},
                                timeout=120)
                if r.status_code in (200, 404):   # 404: no such committee-cycle (before it existed); saved empty
                    break
                if r.status_code == 429:   # 1,000 calls an hour on a personal key: wait for the window to pass
                    print("rate limited; waiting 5 minutes", flush=True)
                    time.sleep(300)
                    continue
                if r.status_code in (500, 502, 503, 504):
                    time.sleep(15 * (attempt + 1))
                    continue
                r.raise_for_status()
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(15 * (attempt + 1))
        else:
            raise RuntimeError(f"failed {path} {params}")
        if r.status_code == 404:
            break
        j = r.json()
        out += j.get("results", [])
        pages = j.get("pagination", {}).get("pages", 1) or 1
        time.sleep(3.7)   # under 1,000 calls an hour
        if page >= pages:
            break
        page += 1
    body = json.dumps(out, indent=0).encode()
    f.write_bytes(body)
    mf = d / "manifest.json"
    m = json.loads(mf.read_text()) if mf.exists() else {}
    m[f.name] = {"endpoint": path, "params": params, "retrieved": dt.datetime.now().isoformat(timespec="seconds"),
                 "rows": len(out), "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    mf.write_text(json.dumps(m, indent=1, sort_keys=True))
    return out


def candidates():
    c = pd.read_csv(ROOT / "data" / "interim" / "primary_candidates.csv")
    return c[[(a, b) in OPEN for a, b in zip(c.cycle, c.party)]]


def surname(name):
    return name.replace(" Jr.", "").replace(" III", "").split()[-1].upper()


def draft_map():
    """Every committee linked to each candidate's FEC id, kept if it filed at least one F3P (the presidential
    campaign committee's report). Designations are today's (a principal committee later converted to a PAC shows as
    unauthorized), so the F3P filing, not the designation, decides."""
    d = out_dir()
    rows = []
    for _, c in candidates().iterrows():
        res = call("/candidates/search/", {"q": surname(c.candidate), "office": "P", "election_year": int(c.cycle)},
                   f"search_{c.cycle}_{c.candidate_key}", d)
        if not res:
            res = call("/candidates/search/", {"q": surname(c.candidate), "office": "P"},
                       f"search_any_{c.candidate_key}", d)
        first = c.candidate.split()[0].upper()
        hits = [r for r in res if first[:3] in r.get("name", "").upper()] or res
        found = False
        for r in hits:
            comms = call(f"/candidate/{r['candidate_id']}/committees/", {}, f"committees_{r['candidate_id']}", d)
            for m in comms:
                f3p = call("/filings/", {"committee_id": m["committee_id"], "form_type": "F3P"},
                           f"f3p_{m['committee_id']}", d)
                if not f3p:
                    continue
                found = True
                yrs = sorted({str(x.get("receipt_date", ""))[:4] for x in f3p})
                rows.append({"cycle": c.cycle, "party": c.party, "candidate": c.candidate,
                             "candidate_key": c.candidate_key, "fec_candidate_id": r["candidate_id"],
                             "fec_name": r.get("name"), "committee_id": m["committee_id"],
                             "committee_name_now": m.get("name"), "designation_now": m.get("designation_full"),
                             "f3p_filings": len(f3p), "f3p_years": " ".join(yrs), "n_ids": len(hits)})
        if not found:
            rows.append({"cycle": c.cycle, "party": c.party, "candidate": c.candidate,
                         "candidate_key": c.candidate_key, "n_ids": len(hits), "f3p_filings": 0})
    pd.DataFrame(rows).to_csv(SUPP / "primary_fec_committees_draft.csv", index=False)
    print(f"{len(rows)} rows -> {SUPP / 'primary_fec_committees_draft.csv'}")


EXCLUDE_NAME = ("COMPLIANCE", "NOMINEE FUND", "DRAFT", "WE NEED", "PALIN")   # general-election and draft committees
HAND_ADD = {   # committees filed under a congressional id; each filed F3P reports during the campaign
    (2012, "R", "michele-bachmann"): ("C00497511", "BACHMANN FOR PRESIDENT, under her House id; F3P from Q2 2011"),
    (2024, "R", "tim-scott"): ("C00540302", "TIM SCOTT FOR AMERICA, his Senate committee converted; F3P from Q2 2023"),
    (2012, "R", "mitt-romney"): ("C00431171", "ROMNEY FOR PRESIDENT, INC., his 2008 committee reused"),
    (2016, "R", "rick-perry"): ("C00500587", "PERRY FOR PRESIDENT INC, his 2012 committee reused"),
}
HAND_DROP = {   # (cycle, party, candidate, committee): why
    (2020, "D", "kamala-harris", "C00703975"): "Biden for President in 2020 (renamed Harris for President in 2024)",
}


def checked_map():
    """The draft map, cut to each candidate's campaign committee(s) for the cycle:
    - the FEC candidate's name starts with the candidate's surname (drops ticket ids such as Obama/Biden for Biden 2008);
    - the committee's first F3P filing falls in the three years up to the election year, or that year;
    - no general-election, compliance or draft committee (by name);
    then the hand additions and drops above. Every kept committee says how it was kept."""
    d = pd.read_csv(SUPP / "primary_fec_committees_draft.csv")
    rows = []
    for (cy, pa, key_), g in d.groupby(["cycle", "party", "candidate_key"]):
        cand = g.candidate.iloc[0]
        for _, r in g.dropna(subset=["committee_id"]).iterrows():
            first = int(min(r.f3p_years.split()))
            why = []
            if surname(cand) not in str(r.fec_name).upper().split(",")[0]:
                why.append("FEC name is another candidate's")
            if not cy - 3 <= first <= cy:
                why.append(f"first F3P in {first}")
            if any(w in str(r.committee_name_now).upper() for w in EXCLUDE_NAME):
                why.append("general-election, compliance or draft committee")
            if (cy, pa, key_, r.committee_id) in HAND_DROP:
                why.append("by hand: " + HAND_DROP[(cy, pa, key_, r.committee_id)])
            rows.append({"cycle": cy, "party": pa, "candidate": cand, "candidate_key": key_,
                         "fec_candidate_id": r.fec_candidate_id, "committee_id": r.committee_id,
                         "committee_name_now": r.committee_name_now, "first_f3p_year": first,
                         "kept": not why, "how": "; ".join(why) or "window"})
        if (cy, pa, key_) in HAND_ADD and HAND_ADD[(cy, pa, key_)][0] not in set(
                r["committee_id"] for r in rows if r["kept"] and r["candidate_key"] == key_ and r["cycle"] == cy):
            cid, note = HAND_ADD[(cy, pa, key_)]
            rows.append({"cycle": cy, "party": pa, "candidate": cand, "candidate_key": key_,
                         "committee_id": cid, "kept": True, "how": "by hand: " + note})
    m = pd.DataFrame(rows)
    m.to_csv(SUPP / "primary_fec_committees.csv", index=False)
    k = m[m.kept].groupby(["cycle", "party", "candidate_key"]).committee_id.nunique()
    allc = candidates().set_index(["cycle", "party", "candidate_key"]).index
    print(f"{len(k)} of {len(allc)} candidates with a committee; more than one: {k[k > 1].to_dict()}; "
          f"none: {sorted(set(allc) - set(k.index))}")


def fetch():
    d = out_dir()
    m = pd.read_csv(SUPP / "primary_fec_committees.csv")
    k = m[m.kept].dropna(subset=["committee_id"])
    for cid in sorted(k.committee_id.unique()):
        # committee_type=presidential and an explicit two-year cycle: without both, a committee later converted to a
        # PAC returns only its recent PAC reports. Cycles from four years before each election it served to two after.
        cycles = sorted({c for y in k[k.committee_id == cid].cycle for c in range(int(y) - 4, int(y) + 3, 2)})
        for cy in cycles:
            call(f"/committee/{cid}/reports/", {"sort": "coverage_end_date", "committee_type": "presidential",
                                                "cycle": cy}, f"reports_pres_{cid}_{cy}", d)
        call("/filings/", {"committee_id": cid, "sort": "receipt_date"}, f"filings_{cid}", d)
        print(cid, flush=True)


if __name__ == "__main__":
    {"map": draft_map, "check": checked_map, "fetch": fetch}[sys.argv[1]]()
