"""FiveThirtyEight's presidential endorsement trackers as one table (PP-13; PRIMARIES.md section 7, rules 1 to 10 as
amended after the raw data was first read).

Reads the raw captures that endorsements_538.py saved and writes:

    data/interim/primary_endorsements.csv      one row per named endorsement (kind `endorsement`: 2016, 2020, 2024)
                                               or per published entry of the 2016 tracker's historical part (kind
                                               `points`: 1980-2012, dated net points with a running total)
    data/interim/primary_endorser_pool.csv     every potential endorser in the 2020 and 2024 files, endorsed or not
    data/interim/primary_endorsers_tracked.csv the categories tracked in each contest, with points and pool counts
    data/interim/primary_endorsement_checks/   the checks of rules 5, 6, 7, 8 and 9 and the reconciliation

Sources by cycle:
    1980-2012  the historical part of the 2016 tracker's script (identical in every capture)
    2016       the 2016 page's table of endorsements (names), checked against the script's counts by office and date
    2020       the 2020 CSV, JSON and script, pooled over all captures (the tracker overwrites a switched endorsement,
               so earlier captures are the only record of the first)
    2024       the 2024 JSON and CSV (the last file keeps a switched endorser's earlier row)

Nothing here reads a result.

    python -m src.collect.primary_endorsements
"""
import csv
import datetime as dt
import glob
import html
import io
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from src.collect.common import RAW, ROOT
from src.collect.jsliteral import module_exports

OPEN = {(2008, "D"), (2008, "R"), (2012, "R"), (2016, "D"), (2016, "R"), (2020, "D"), (2024, "R")}   # PRIMARIES R11
INTERIM = ROOT / "data" / "interim"
CHECKS = INTERIM / "primary_endorsement_checks"
OFFICE = {"Governors": "governor", "Senators": "senator", "Representatives": "representative",
          "Gov.": "governor", "Sen.": "senator", "Rep.": "representative",
          "Del.": "representative"}   # a non-voting delegate (D.C., Guam), counted with the House as 538 does
SCALE_2016 = {"governor": 10, "senator": 5, "representative": 1}
STATES = {"Ala.": "AL", "Alaska": "AK", "Ariz.": "AZ", "Ark.": "AR", "Calif.": "CA", "Colo.": "CO", "Conn.": "CT",
          "Del.": "DE", "Fla.": "FL", "Ga.": "GA", "Hawaii": "HI", "Idaho": "ID", "Ill.": "IL", "Ind.": "IN",
          "Iowa": "IA", "Kan.": "KS", "Ky.": "KY", "La.": "LA", "Maine": "ME", "Md.": "MD", "Mass.": "MA",
          "Mich.": "MI", "Minn.": "MN", "Miss.": "MS", "Mo.": "MO", "Mont.": "MT", "Neb.": "NE", "Nev.": "NV",
          "N.H.": "NH", "N.J.": "NJ", "N.M.": "NM", "N.Y.": "NY", "N.C.": "NC", "N.D.": "ND", "Ohio": "OH",
          "Okla.": "OK", "Ore.": "OR", "Pa.": "PA", "R.I.": "RI", "S.C.": "SC", "S.D.": "SD", "Tenn.": "TN",
          "Texas": "TX", "Utah": "UT", "Vt.": "VT", "Va.": "VA", "Wash.": "WA", "W.Va.": "WV", "Wis.": "WI",
          "Wyo.": "WY", "D.C.": "DC", "P.R.": "PR", "Guam": "GU", "V.I.": "VI", "A.S.": "AS", "N.M.I.": "MP"}


def raw_base():
    return sorted((RAW / "538_wayback").glob("*/endorsements/manifest.json"))[-1].parent


SERVED = {}   # saved file -> the capture the archive actually served (endorsements_538.served)


def cap_date(path):
    p = Path(path)
    ts = SERVED.get(f"{p.parent.name}/{p.name}", p.name[:14])
    return dt.datetime.strptime(ts, "%Y%m%d%H%M%S").date().isoformat()


def read_text(path):
    t = Path(path).read_bytes().decode("utf-8")   # strict: a bad byte stops the build
    if "�" in t:
        raise ValueError(f"replacement character in {path}")
    return t


SHA = {}   # saved file -> sha256 of its bytes (manifest)


def files(base, group):
    """The group's saved files, one per distinct content. The archive can answer a request for one capture with a
    later one, and not always with a visible redirect, so a file identical to another may hold the later capture's
    data. Of identical files only the one with the latest served date is kept: a row may then be first seen late,
    never early."""
    best = {}
    for f in glob.glob(str(base / group / "*")):
        p = Path(f)
        k = f"{p.parent.name}/{p.name}"
        h = SHA.get(k, k)
        ts = SERVED.get(k, p.name[:14])
        if h not in best or ts > best[h][0]:
            best[h] = (ts, f)
    return sorted((f for _, f in best.values()), key=cap_date)


def load_served(base):
    m = json.loads((base / "manifest.json").read_text())
    missing = [k for k, v in m.items() if "served_timestamp" not in v]
    if missing:
        raise ValueError(f"{len(missing)} files lack served_timestamp: run endorsements_538 --served")
    SERVED.update({k: v["served_timestamp"] for k, v in m.items()})
    SHA.update({k: v["sha256"] for k, v in m.items()})


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s.replace("-", " ")).split()


def display_name(endorsee):
    """'Trump, Donald' (2024) -> 'Donald Trump'; other forms unchanged."""
    e = (endorsee or "").strip()
    if "," in e:
        last, first = [p.strip() for p in e.split(",", 1)]
        return f"{first} {last}"
    return e


# ---------------------------------------------------------------- 1980-2012 and the 2016 script

def bundle_data(base):
    """(historical part, current part by capture date). The historical part is checked identical in every capture."""
    hist, cur, versions = None, {}, set()
    for f in files(base, "2016_bundle"):
        t = read_text(f)
        h = module_exports(t, "[{election:")
        c = module_exports(t, "{endorsements:[{election:")
        if h is not None:
            versions.add(json.dumps(h, sort_keys=True))
            hist = h
        if c is not None:
            cur[cap_date(f)] = c
    if len(versions) != 1:
        raise ValueError(f"the historical part differs between captures ({len(versions)} versions)")
    return hist, cur, [cap_date(f) for f in files(base, "2016_bundle")]


def points_rows(hist, seen):
    rows = []
    for e in hist:
        cycle, party = int(e["election"][:4]), e["election"][4]
        for c in e["endorsements"]:
            pts = c["points"]
            if len(pts) > 1 and pts[0] == pts[1]:   # the opening entry is given twice
                pts = pts[1:]
            prev = 0
            for k, p in enumerate(pts):
                date, day, total, dayp = p[0], p[1], p[2], p[3]
                entry = ""
                if k == 0 and total != dayp:
                    entry = "opening balance"
                if k == len(pts) - 1 and k > 0 and dayp == 0 and total < prev:
                    entry = "closing"
                rows.append({"kind": "points", "cycle": cycle, "party": party, "endorsee": c["endorsee"],
                             "date": date, "day_538": day, "running_total": total, "day_points_538": dayp,
                             "change": total - prev, "entry": entry, "first_seen": seen[0], "last_seen": seen[-1],
                             "n_captures": len(seen), "sources": "2016 script, historical part"})
                prev = total
    return rows


# ---------------------------------------------------------------- 2016 page

TABLE = re.compile(r'<table class="([DR])"><thead><tr><th>Candidate</th>.*?</table>', re.S)
ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
CELL = re.compile(r'<td class="([\w-]+)">(.*?)</td>', re.S)


def strip(h):
    return html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ").strip()


def page_2016(f):
    """The page's endorsement tables, one dict per row, with the year of each date inferred."""
    t = read_text(f)
    out = []
    for mt in TABLE.finditer(t):
        party, tab = mt.group(1), mt.group(0)
        cand, year, last = None, None, None
        for r in ROW.findall(tab):
            cells = {k: v for k, v in CELL.findall(r)}
            if "date" not in cells:
                continue
            name = strip(cells.get("name", ""))
            if name:
                cand, year, last = name, None, None
            d = strip(cells["date"])
            m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{2}))?", d)
            if not m:
                raise ValueError(f"date {d!r} in {f}")
            mo, da = int(m.group(1)), int(m.group(2))
            if m.group(3):
                year = 2000 + int(m.group(3))
            elif last is not None and (mo, da) > last:   # dates run newest first; a later month means a year back
                year -= 1
            if year is None:
                raise ValueError(f"no year for {cand} in {f}")
            last = (mo, da)
            a = re.search(r'href="([^"]+)"', cells.get("endorsee", ""))
            endorser = strip(re.sub(r'<span class="new-bug">.*?</span>', "", cells.get("endorsee", "")))
            pos = strip(cells.get("rep", ""))
            pm = re.fullmatch(r"(Gov\.|Sen\.|Rep\.|Del\.) \(([DRI])-(.+)\)", pos)
            if not pm:
                raise ValueError(f"position {pos!r} in {f}")
            out.append({"party": party, "endorsee": cand, "date": dt.date(year, mo, da).isoformat(),
                        "endorser": endorser, "office_538": pos, "office": OFFICE[pm.group(1)],
                        "endorser_party": pm.group(2), "state": STATES.get(pm.group(3), pm.group(3)),
                        "points_538": int(strip(cells.get("points", "0")) or 0),
                        "source_url": html.unescape(a.group(1)) if a else ""})
    return out


# ---------------------------------------------------------------- 2020 and 2024

def lower(d):
    return {k.lower(): v for k, v in d.items()}


def captures_2020(base):
    """(capture date, source, endorsed rows, pool rows) for every 2020 capture with data."""
    out = []
    for f in files(base, "2020_csv"):
        rows = [lower(x) for x in csv.DictReader(io.StringIO(read_text(f).lstrip("﻿")))]
        out.append((cap_date(f), "csv", [r for r in rows if (r.get("endorsee") or "").strip()], rows))
    for f in files(base, "2020_json"):
        rows = [lower(x) for x in json.loads(read_text(f))]
        out.append((cap_date(f), "json", [r for r in rows if (r.get("endorsee") or "").strip()], rows))
    for f in files(base, "2020_bundle"):
        d = module_exports(read_text(f), "{endorsements:[")
        if d is None:
            continue
        e = [lower(x) for x in d["endorsements"]]
        o = [lower(x) for x in d.get("others", [])]
        out.append((cap_date(f), "script", [r for r in e if (r.get("endorsee") or "").strip()], e + o))
    return out


def captures_2024(base):
    out = []
    for f in files(base, "2024_csv"):
        rows = [lower(x) for x in csv.DictReader(io.StringIO(read_text(f).lstrip("﻿")))]
        out.append((cap_date(f), "csv", [r for r in rows if (r.get("endorsee") or "").strip()], rows))
    for f in files(base, "2024_json"):
        rows = [lower(x) for x in json.loads(read_text(f))]
        out.append((cap_date(f), "json", [r for r in rows if (r.get("endorsee") or "").strip()], rows))
    return out


def scale_2020(base):
    for f in files(base, "2020_bundle")[::-1]:
        s = module_exports(read_text(f), "{Representatives:")
        if s:
            return s
    raise ValueError("no 2020 points scale found")


def pooled(cycle, party, caps, scale):
    """Named endorsements pooled over captures, keyed by endorser, state, endorsee and date (rule 6)."""
    rows, dup = {}, Counter()
    for when, src, endorsed, _ in sorted(caps, key=lambda c: (c[0], c[1])):
        keys = Counter()
        for r in endorsed:
            k = (r["endorser"].strip(), (r.get("state") or "").strip(), r["endorsee"].strip(), (r.get("date") or "").strip())
            keys[k] += 1
            x = rows.setdefault(k, {"kind": "endorsement", "cycle": cycle, "party": party, "endorsee": k[2],
                                    "endorser": k[0], "state": k[1], "date": k[3], "first_seen": when,
                                    "captures": set(), "sources": set()})
            x["last_seen"] = when
            x["captures"].add(when)
            x["sources"].add(src)
            cat = r.get("category") or ""
            x.update({"office_538": r.get("position") or "", "category_538": cat,
                      "office": OFFICE.get(cat, "other"),
                      "points_538": int(r["points"]) if str(r.get("points") or "").strip() else scale.get(cat),
                      "endorser_party": r.get("endorser party") or r.get("party") or "",
                      "source_url": r.get("source") or x.get("source_url", "")})
            if r.get("timestamp"):
                x["timestamp_538"] = dt.datetime.fromtimestamp(float(r["timestamp"]) / 1000, dt.UTC).date().isoformat()
        dup.update({k: n - 1 for k, n in keys.items() if n > 1})
    for x in rows.values():
        x["n_captures"] = len(x.pop("captures"))
        x["sources"] = ";".join(sorted(x["sources"]))
    return list(rows.values()), dup


def pool_rows(cycle, party, caps):
    pool = {}
    for when, src, _, allrows in caps:
        for r in allrows:
            k = (r["endorser"].strip(), (r.get("state") or "").strip(), r.get("position") or "", r.get("category") or "")
            x = pool.setdefault(k, {"cycle": cycle, "party": party, "endorser": k[0], "state": k[1],
                                    "position_538": k[2], "category_538": k[3], "office": OFFICE.get(k[3], "other"),
                                    "first_seen": when, "last_seen": when, "captures": set()})
            x["first_seen"], x["last_seen"] = min(x["first_seen"], when), max(x["last_seen"], when)
            x["captures"].add((when, src))
    for x in pool.values():
        x["n_captures"] = len(x.pop("captures"))
    return list(pool.values())


# ---------------------------------------------------------------- candidates (rule 7)

HAND = {(2008, "R", "Thompson"): ("fred-thompson", "by hand: the series closes on 2008-01-22, Fred Thompson's suspension "
                                                   "date, and stands at 22 points at June 30, 2007, Fred's 22 in the June 30 file")}


def match_candidates(df):
    cands = pd.read_csv(INTERIM / "primary_candidates.csv")
    keys = []
    report = []
    for (cycle, party, endorsee), _ in df.groupby(["cycle", "party", "endorsee"]):
        pool = cands[(cands.cycle == cycle) & (cands.party == party)]
        name = norm(display_name(endorsee))
        full = pool[pool.candidate.map(lambda c: norm(c) == name)]
        how = ""
        if (cycle, party, endorsee) in HAND:
            key, how = HAND[(cycle, party, endorsee)]
        elif len(full) == 1:
            key, how = full.candidate_key.iloc[0], "full name"
        else:
            sur = pool[pool.candidate.map(lambda c: norm(c)[-1:] == name[-1:])] if name else pool.iloc[0:0]
            if len(sur) == 1:
                key, how = sur.candidate_key.iloc[0], "surname"
            else:
                key, how = "", ("not in primary_candidates.csv" if len(pool) else "cycle not in primary_candidates.csv")
        keys.append((cycle, party, endorsee, key))
        report.append({"cycle": cycle, "party": party, "endorsee": endorsee, "candidate_key": key, "matched_by": how})
    m = pd.DataFrame(keys, columns=["cycle", "party", "endorsee", "candidate_key"])
    return df.merge(m, on=["cycle", "party", "endorsee"], how="left"), pd.DataFrame(report)


# ---------------------------------------------------------------- checks

def check_2016(page_rows, cur):
    """At the last capture of the script: for each candidate and each of the script's dates, its running count by
    office against the page rows ever listed for that candidate dated on or before that day. The script keeps a
    dropped candidate's endorsements, while the page moved switched endorsers, hence rows ever listed."""
    when = max(cur)
    off = {"gov": "governor", "sen": "senator", "rep": "representative"}
    out = []
    for e in cur[when]["endorsements"]:
        party = e["election"][4]
        for cand in e["endorsements"]:
            mine = [r for r in page_rows if r["party"] == party and r["endorsee"] == cand["endorsee"]]
            bad = []
            drop = cand.get("dropout")
            # after a drop-out the script's entries are endorsers leaving (points fall while the office counts
            # still rise), so the comparison stops at the drop-out day
            for p in [q for q in cand["points"] if drop is None or q[1] <= drop]:
                for k, n in p[5].items():
                    have = sum(1 for r in mine if r["date"] <= p[0] and r["office"] == off[k])
                    if have != n:
                        bad.append(f"{p[0]} {off[k]}: page {have}, script {n}")
            last = cand["points"][-1][5] if cand["points"] else {}
            out.append({"script_capture": when, "party": party, "endorsee": cand["endorsee"],
                        "script_total": sum(last.values()), "page_rows_ever": len(mine),
                        "script_dates": len(cand["points"]), "date_office_cells_differing": len(bad),
                        "example": "; ".join(bad[:3]), "dropout": cand.get("dropout")})
    return pd.DataFrame(out)


def check_june30(hist):
    j = pd.read_csv(sorted((RAW / "538_github").glob("*/endorsements-june-30.csv"))[-1])
    out = []
    for e in hist:
        cycle, party = int(e["election"][:4]), e["election"][4]
        cut = f"{cycle - 1}-06-30"
        jj = j[(j.year == cycle) & (j.party.str[0] == party)]
        for c in e["endorsements"]:
            before = [p for p in c["points"] if p[0] <= cut]
            total = before[-1][2] if before else 0
            sur = norm(c["endorsee"])
            hit = jj[jj.candidate.map(lambda n: norm(n)[-len(sur):] == sur if sur else False)]
            out.append({"cycle": cycle, "party": party, "endorsee": c["endorsee"], "running_total_june30": total,
                        "june30_candidate": hit.candidate.iloc[0] if len(hit) == 1 else
                        ("ambiguous" if len(hit) > 1 else "not in the June 30 file"),
                        "june30_points": hit.endorsement_points.iloc[0] if len(hit) == 1 else None})
        for _, r in jj.iterrows():   # June 30 candidates with no series in the script
            if not any(norm(c["endorsee"]) == norm(r.candidate)[-len(norm(c["endorsee"])):]
                       for c in e["endorsements"] if norm(c["endorsee"])):
                out.append({"cycle": cycle, "party": party, "endorsee": "", "running_total_june30": None,
                            "june30_candidate": r.candidate, "june30_points": r.endorsement_points})
    d = pd.DataFrame(out)
    both = d.running_total_june30.notna() & d.june30_points.notna()
    d["outcome"] = "different"
    d.loc[both & (d.running_total_june30 == d.june30_points), "outcome"] = "same"
    d.loc[d.running_total_june30.isna() & (d.june30_points == 0), "outcome"] = "June 30 zero, no series"
    d.loc[d.running_total_june30.isna() & (d.june30_points > 0), "outcome"] = "June 30 points, no series"
    d.loc[d.june30_candidate == "not in the June 30 file", "outcome"] = "series only"
    d.loc[d.june30_candidate == "ambiguous", "outcome"] = "ambiguous surname"
    d["difference"] = d.running_total_june30 - d.june30_points
    return d


def check_closing(points):
    cands = pd.read_csv(INTERIM / "primary_candidates.csv")
    c = points[points.entry == "closing"]
    out = []
    for _, r in c[c.cycle.isin([2008, 2012])].iterrows():
        pool = cands[(cands.cycle == r.cycle) & (cands.party == r.party)]
        hit = pool[pool.candidate.map(lambda n: norm(n)[-1:] == norm(r.endorsee)[-1:])]
        sus = hit.suspended.iloc[0] if len(hit) == 1 else None
        out.append({"cycle": r.cycle, "party": r.party, "endorsee": r.endorsee, "closing_date": r.date,
                    "suspended": sus, "same_day": sus == r.date})
    return pd.DataFrame(out)


def main():
    base = raw_base()
    load_served(base)
    CHECKS.mkdir(parents=True, exist_ok=True)

    hist, cur, bundle_seen = bundle_data(base)
    pts = points_rows(hist, bundle_seen)

    # 2016: page rows pooled over captures (rule 6 key)
    p16, page_caps, empty = {}, [], []
    for f in files(base, "2016_page"):
        when = cap_date(f)
        rows = page_2016(f)
        if not rows:
            empty.append(when)
            continue
        page_caps.append((when, len(rows)))
        for r in rows:
            k = (r["endorser"], r["state"], r["endorsee"], r["date"])
            x = p16.setdefault(k, {"kind": "endorsement", "cycle": 2016, "first_seen": when, "captures": 0,
                                   "sources": "2016 page", **r})
            x.update({kk: v for kk, v in r.items() if kk not in ("date",)})
            x["last_seen"] = when
            x["captures"] += 1
    rows16 = list(p16.values())
    for x in rows16:
        x["n_captures"] = x.pop("captures")
        x["category_538"] = x["office"]

    scale = scale_2020(base)
    c20, c24 = captures_2020(base), captures_2024(base)
    e20, dup20 = pooled(2020, "D", c20, scale)
    e24, dup24 = pooled(2024, "R", c24, scale)

    cols = ["kind", "cycle", "party", "open_contest", "endorsee", "candidate_key", "endorser", "state",
            "endorser_party", "office_538", "category_538", "office", "points_538", "date", "day_538",
            "running_total", "day_points_538", "change", "entry", "first_seen", "last_seen", "n_captures",
            "sources", "timestamp_538", "source_url"]
    df = pd.DataFrame(pts + rows16 + e20 + e24)
    df["open_contest"] = [(c, p) in OPEN for c, p in zip(df.cycle, df.party)]
    df, names = match_candidates(df)
    for c in cols:
        if c not in df:
            df[c] = None
    df = df[cols].sort_values(["cycle", "party", "kind", "endorsee", "date", "endorser"], na_position="first")
    df.to_csv(INTERIM / "primary_endorsements.csv", index=False)
    names.to_csv(CHECKS / "names.csv", index=False)

    pool = pd.DataFrame(pool_rows(2020, "D", c20) + pool_rows(2024, "R", c24))
    pool.sort_values(["cycle", "category_538", "state", "endorser"]).to_csv(INTERIM / "primary_endorser_pool.csv", index=False)

    # rule 4: categories tracked
    tr = []
    for (cycle, party), e in [((int(x["election"][:4]), x["election"][4]), x) for x in hist]:
        for off, p in SCALE_2016.items():
            tr.append({"cycle": cycle, "party": party, "category_538": off, "office": off, "points_538": p,
                       "pool_first": None, "pool_last": None, "source": "2016 script (methodology: sitting governors and members of Congress)"})
    for party in "DR":
        for off, p in SCALE_2016.items():
            tr.append({"cycle": 2016, "party": party, "category_538": off, "office": off, "points_538": p,
                       "pool_first": None, "pool_last": None, "source": "2016 page"})
    for cycle, party, caps in ((2020, "D", c20), (2024, "R", c24)):
        first = min(c[0] for c in caps)
        last = max(c[0] for c in caps)
        cats = sorted({r.get("category") or "" for c in caps for r in c[3]})
        for cat in cats:
            n_first = max(sum(1 for r in c[3] if (r.get("category") or "") == cat) for c in caps if c[0] == first)
            n_last = max(sum(1 for r in c[3] if (r.get("category") or "") == cat) for c in caps if c[0] == last)
            tr.append({"cycle": cycle, "party": party, "category_538": cat, "office": OFFICE.get(cat, "other"),
                       "points_538": scale.get(cat), "pool_first": n_first, "pool_last": n_last,
                       "source": f"{cycle} files (pool at the first capture {first} and the last {last})"})
    pd.DataFrame(tr).to_csv(INTERIM / "primary_endorsers_tracked.csv", index=False)

    # checks
    c16 = check_2016(rows16, cur)
    c16.to_csv(CHECKS / "check_2016_page_vs_script.csv", index=False)
    j30 = check_june30(hist)
    j30.to_csv(CHECKS / "check_june30.csv", index=False)
    clo = check_closing(df[df.kind == "points"])
    clo.to_csv(CHECKS / "check_closing_vs_suspended.csv", index=False)

    recon = []
    for cycle, caps, built in ((2020, c20, e20), (2024, c24, e24)):
        for when, src, endorsed, _ in caps:
            keys = {(r["endorser"].strip(), (r.get("state") or "").strip(), r["endorsee"].strip(),
                     (r.get("date") or "").strip()) for r in endorsed}
            recon.append({"cycle": cycle, "capture": when, "source": src, "source_endorsed": len(endorsed),
                          "distinct_keys": len(keys)})
    built = {2020: e20, 2024: e24}
    for r in recon:
        r["built_rows_seen_then"] = sum(1 for x in built[r["cycle"]] if x["first_seen"] <= r["capture"] <= x["last_seen"])
    rc = pd.DataFrame(recon)
    rc.to_csv(CHECKS / "reconciliation.csv", index=False)
    # near-duplicates: same contest, state, office, endorsee and date under different endorser spellings
    nd = []
    for rows in (rows16, e20, e24):
        g = defaultdict(set)
        for x in rows:
            g[(x["cycle"], x["state"], x.get("office_538"), x["endorsee"], x["date"])].add(x["endorser"])
        for k, v in g.items():   # different spellings of one person: same surname within the group
            by_sur = defaultdict(list)
            for name in v:
                by_sur[(norm(name.replace("Jr.", "").replace("III", "")) or [""])[-1]].append(name)
            nd += [{"cycle": k[0], "state": k[1], "office_538": k[2], "endorsee": k[3], "date": k[4],
                    "endorsers": "; ".join(sorted(s))} for s in by_sur.values() if len(s) > 1]
    nd = pd.DataFrame(nd)
    nd.to_csv(CHECKS / "near_duplicates.csv", index=False)
    # 2020: a row's own timestamp should not be later than the capture that holds it
    late = []
    for when, src, endorsed, _ in c20:
        for r in endorsed:
            if r.get("timestamp"):
                ts = dt.datetime.fromtimestamp(float(r["timestamp"]) / 1000, dt.UTC).date().isoformat()
                if ts > when:
                    late.append({"capture": when, "source": src, "endorser": r["endorser"], "timestamp": ts})
    late = pd.DataFrame(late)
    late.to_csv(CHECKS / "timestamps_after_capture_2020.csv", index=False)

    only_script = sum(1 for x in e20 if x["sources"] == "script")
    last24 = max(c[0] for c in c24 if c[1] == "json")
    lost24 = [x for x in e24 if x["last_seen"] < last24]
    switch = {}
    for cycle, rows in ((2016, rows16), (2020, e20), (2024, e24)):
        by = defaultdict(set)
        for x in rows:
            by[(x["endorser"], x["state"])].add(x["endorsee"])
        switch[cycle] = sum(1 for v in by.values() if len(v) > 1)
    named = df[df.kind == "endorsement"].copy()
    named["gap_days"] = (pd.to_datetime(named.first_seen) - pd.to_datetime(named.date)).dt.days
    rep = {
        "points_rows": len(pts), "points_series": sum(len(e["endorsements"]) for e in hist),
        "named_rows": {str(c): int((named.cycle == c).sum()) for c in (2016, 2020, 2024)},
        "page_2016_captures_with_tables": len(page_caps), "page_2016_captures_without": len(empty),
        "duplicate_keys_within_a_capture": {"2020": sum(dup20.values()), "2024": sum(dup24.values())},
        "rows_2020_only_in_script": only_script,
        "rows_2024_missing_from_last_json": len(lost24),
        "endorsers_with_more_than_one_endorsee": switch,
        "june30": j30.outcome.value_counts().to_dict(),
        "june30_differences": j30[j30.outcome == "different"].difference.describe().round(2).to_dict(),
        "closing_entries_2008_2012": len(clo), "closing_on_suspended_date": int(clo.same_day.sum()) if len(clo) else 0,
        "check_2016_candidates": len(c16),
        "check_2016_candidates_differing": int((c16.date_office_cells_differing > 0).sum()),
        "gap_first_seen_minus_date_days": {str(c): named[named.cycle == c].gap_days.describe(percentiles=[.5, .9]).round(1).to_dict()
                                           for c in (2016, 2020, 2024)},
        "reconciliation_captures_differing": int((rc.source_endorsed != rc.built_rows_seen_then).sum()),
        "reconciliation_last": rc.sort_values("capture").groupby("cycle").tail(1)[["cycle", "capture", "source",
                                                                               "source_endorsed", "built_rows_seen_then"]].to_dict("records"),
        "near_duplicate_groups": len(nd),
        "timestamps_after_capture_2020": len(late),
        "unmatched_endorsees": names[names.candidate_key == ""].shape[0],
        "unmatched_in_open_contests": names[(names.candidate_key == "").to_numpy() & np.array([(c, p) in OPEN for c, p in
                                            zip(names.cycle, names.party)])].endorsee.tolist(),
        "rows_dated_after_first_seen": named[named.gap_days < 0][["cycle", "endorser", "endorsee", "date",
                                                                  "first_seen"]].to_dict("records"),
        "pairs_with_more_than_one_date": {str(c): int((named[named.cycle == c].groupby(["endorser", "state", "endorsee"])
                                                       .date.nunique() > 1).sum()) for c in (2016, 2020, 2024)},
    }
    (CHECKS / "summary.json").write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    main()
