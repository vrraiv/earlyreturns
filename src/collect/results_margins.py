"""Stage 2 of the results collector: vote counts from the per-state Wikipedia pages -> margins.

Pages: every "2026 United States Senate (special) election in X" and "2026 United States House of Representatives
election(s) in X" page linked from the overview snapshots. They are 1-5 MB each (~150 MB per full snapshot), so they
are stored under data/raw/wikipedia_results_pages/ (gitignored). The parsed tables record each page's revision id,
which pins the exact version used (https://en.wikipedia.org/w/index.php?oldid=<id>).

From each page, the general-election result box (inside a "General election" section; caption not a primary, runoff
or convention): party, candidate and votes per row. Ranked-choice boxes (Alaska; Maine if needed) have one Votes
column per round: both the first choice and the final round are kept.

Margins, matching the forecast's definitions (src/model/forecast.py):
  - two-party: 100*(D side - R)/(D side + R). D side = the frozen forecast's D-side nominee (an independent in NE, ID,
    SD), matched by last name; otherwise the leading Democrat. R = the leading Republican (CA-6: Kiley, I, ex-R).
  - three or more significant candidates (THIRD_SIG): a candidate outside the major parties with 10%+ of the vote is
    counted with whichever of the Democrat and the Republican trails, so the race scores as the two-way race the model
    was built for (AK-AL 2026: Hill (I) with Hafner (D) against Begich (R)). The margin's sign can then disagree with
    the winner where the two trailing candidates together out-poll the leader; scorecard.py's sign check reports it.
  - MT Senate (MULTI_CANDIDATE in forecast.py): raw margin, best non-Republican minus Republican as % of all votes.
  - Ranked choice: the final round (a Democrat eliminated earlier leaves the surviving significant independent as the
    D side). Georgia: the Nov 3 count (no runoff).
Checks per box: candidate votes add up to the box's total (within 0.5%), listed % match the votes (within 0.3 pts). The
sign of each margin is checked against the called winner in scorecard.py.

Run:  python src/collect/results_margins.py          (snapshot every state page + parse; ~5 min, rate-limited)
      python src/collect/results_margins.py resume   (finish an interrupted snapshot: skip pages already fetched today)
      python src/collect/results_margins.py parse    (re-parse the latest snapshot)
Writes data/scorecard/margins_senate.csv, margins_house.csv (one row per race), candidates_*.csv (one row per candidate).
"""
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, RAW, fetch, latest  # noqa: E402
from results import FINAL, OUT, PAGES, SOURCE, clean, col, fold, grid, header_labels, text  # noqa: E402
from wiki import STATE_ABBR, party_code  # noqa: E402

PAGE_SOURCE = "wikipedia_results_pages"
MULTI_CANDIDATE = {"MT"}
# A candidate outside the two major parties with at least this share of a round's votes is a third side, folded into
# the trailing major-party candidate (margins()). In 2026 the shares jump from 7.8% (MT-2, Eisenhauer) to 41.7%
# (AK-AL, Hill): any cut between the two gives the same result; below 7.8% it would start moving two-way races.
THIRD_SIG = 0.10
WRITE_IN = re.compile(r"^\s*(write-?ins?|scattering|others?|all others)\b", re.I)   # never a third side
# Margin definition written into margins_history_*.csv. Bump it when the definition changes: the "margin swung with no
# new votes" tripwire (settledness) only compares margins computed under the same rule.
MARGIN_RULE = "fold-third"
# Summary lines in a result box, not candidates. "margin": NC-S's box gained a "Margin of victory" row (831,782 votes,
# 19.7%) on Dec 6, 2026; at over THIRD_SIG it was folded into Whatley's side and the margin read 0.0 instead of +20.1.
SKIP_ROW = re.compile(r"^(total|turnout|registered|majority|plurality|margin|blank|void|invalid|rejected|over ?votes|under ?votes|"
                      r"inactive|exhausted|continuing|.*\b(hold|gain)\b)", re.I)   # continuing: ME-2's RCV box
ORD = re.compile(r"(\d+)(?:st|nd|rd|th)\s+congressional district", re.I)


# ---------------- page list + snapshot ----------------
def page_titles():
    """Per-state result pages linked from the latest overview snapshots: {"senate": {race_key: title}, "house": {ST: title}}."""
    titles = set()
    for p in PAGES.values():
        s = BeautifulSoup(latest(SOURCE, p + ".html").read_text(encoding="utf-8"), "lxml")
        titles |= {a["href"][2:].split("#")[0] for a in s.find_all("a", href=True)
                   if re.match(r"\./2026_United_States_(Senate|House_of_Representatives)_(special_)?elections?_in_", a["href"])}
    sen, hou = {}, {}
    for t in sorted(titles):
        m = re.match(r"2026_United_States_(Senate|House_of_Representatives)_(special_)?elections?_in_(.+)$", t)
        st = STATE_ABBR.get(m.group(3).replace("_", " "))
        if not st:
            continue  # territories
        if m.group(1) == "Senate":
            sen[f"2026|{st}|S|{'special' if m.group(2) else 'regular'}"] = t
        else:
            hou[st] = t
    return {"senate": sen, "house": hou}


def snapshot(pause=2.0, resume=False):
    """Fetch every state page. Wikipedia rate-limits uncached page renders (HTTP 429), so go slowly and back off;
    resume=True skips pages already fetched today (to finish an interrupted run)."""
    for chamber, d in page_titles().items():
        for t in d.values():
            for attempt in range(4):
                try:
                    fetch(PAGE_SOURCE, t + ".html", f"https://en.wikipedia.org/api/rest_v1/page/html/{t}", skip_existing=resume)
                    break
                except RuntimeError as e:
                    if "429" not in str(e) or attempt == 3:
                        raise
                    print(f"  rate-limited on {t}; waiting {60 * (attempt + 1)} s")
                    time.sleep(60 * (attempt + 1))
            time.sleep(pause)


# ---------------- parsing ----------------
def section_headings(t):
    """Headings of the sections enclosing a table, innermost first."""
    out = []
    for sec in t.find_parents("section"):
        for child in sec.find_all(recursive=False):
            h = child if re.match(r"^h[1-6]$", child.name or "") else child.find(re.compile(r"^h[1-6]$")) \
                if "mw-heading" in (child.get("class") or []) else None
            if h is not None:
                out.append(h.get_text(" ", strip=True))
                break
    return out


def num(s):
    s = re.sub(r"\[.*?\]", "", str(s)).replace(",", "").replace("%", "").replace("−", "-").strip()
    try:
        return float(s)
    except ValueError:
        return np.nan


def parse_box(t):
    """Rows of one result box: [{party, party_code, candidate, votes_first, votes_final, pct_first}], total, rounds."""
    g = grid(t)
    labels, nh = header_labels(g)
    vcols = [j for j, l in enumerate(labels) if re.search(r"\bvotes\b", l, re.I)]
    ccol = col(labels, "Candidate")
    # "Party", or "<title> Party" when the box's first header row is its title spanning every column (ME-2, 2026-12-15)
    pcols = [j for j, l in enumerate(labels) if l.lower().startswith("party") or re.search(r"\sparty$", l, re.I)]
    if not vcols or ccol is None:
        return None
    rows, total = [], np.nan
    for r in g[nh:]:
        if len(r) <= max(vcols + [ccol]):
            continue
        cand = re.sub(r"\(incumbent\)", "", text(r[ccol]), flags=re.I).strip()
        first_cell = text(r[0]) if r[0] is not None else ""
        if re.match(r"^total", cand, re.I) or re.match(r"^total", first_cell, re.I):
            total = num(text(r[vcols[0]]))
            continue
        if not cand or SKIP_ROW.match(cand) or SKIP_ROW.match(first_cell):
            continue
        party = next((text(r[j]) for j in pcols if r[j] is not None and text(r[j])), "")
        votes = [num(text(r[j])) for j in vcols]
        pct_j = vcols[0] + 1
        rows.append({"party": party, "party_code": party_code(party), "candidate": cand, "votes_by_round": votes,
                     "pct_first": num(text(r[pct_j])) if pct_j < len(r) and r[pct_j] is not None else np.nan})
    if not rows:
        return None
    # final round: the last Votes column in which at least two candidates have a count
    k_final = max((k for k in range(len(vcols)) if sum(np.isfinite(x["votes_by_round"][k]) for x in rows) >= 2), default=0)
    for x in rows:
        x["votes_first"], x["votes_final"] = x["votes_by_round"][0], x["votes_by_round"][k_final]
    return {"rows": rows, "total": total, "n_rounds": len(vcols), "final_round": k_final}


def margins_rcv(rows, first=False, **kw):
    """margins() on the final round, or on the last round where both the D side and the Republican are still in
    (a ranked-choice count can eliminate one of them first; Alaska 2022 Senate ended R vs R)."""
    nr = len(rows[0].get("votes_by_round", [None])) if rows else 0
    rounds = [0] if first or nr <= 1 else range(nr - 1, -1, -1)
    for k in rounds:
        res = margins([{**x, "votes_final": x["votes_by_round"][k] if "votes_by_round" in x else x["votes_final"]}
                       for x in rows], **kw)
        if np.isfinite(res[0]):
            return (*res, k + 1)
    return (np.nan, np.nan, np.nan, "", None)


def general_boxes(soup, chamber, year=2026):
    """[(district or None, caption, box)] for the general-election boxes on a page.

    A House box filed outside any "General election" section (WA-3 and WA-4 sat under "Debates", 2026-12-15) is used
    only for a district with no regular box, and only if it is under "Results", captioned "... congressional district
    election" and lists at most two named candidates: a general, never a primary's field."""
    out, misfiled = [], []
    for t in soup.find_all("table"):
        cap = t.find("caption")
        cap = clean(cap.get_text(" ", strip=True)) if cap else ""
        if not cap:   # an empty <caption> with the title as a header row spanning the box (ME-2, 2026-12-15)
            tr = t.find("tr")
            cells = tr.find_all(["th", "td"], recursive=False) if tr else []
            if len(cells) == 1 and cells[0].name == "th" and int(re.match(r"\d*", cells[0].get("colspan", "1")).group() or 1) > 1:
                cap = clean(cells[0].get_text(" ", strip=True))
        if not cap or re.search(r"primary|runoff|convention|caucus|by county|by district", cap, re.I):
            continue
        secs = section_headings(t)
        # a top-level "Results" section also counts for Senate pages: after the election editors fold "General
        # election" into it (OH special on Nov 8). Only top-level: primaries keep their own nested "Results".
        top_results = chamber == "senate" and [s.lower() for s in secs] == ["results"]
        general = top_results or any(re.match(r"general election", s, re.I) for s in secs)
        if not general and not (chamber == "house" and "Results" in secs
                                and re.search(r"congressional district election$", cap, re.I)):
            continue
        if chamber == "senate" and "senate" not in cap.lower():
            continue
        dist, note = None, ""
        if chamber == "house":
            if re.search(r"special", cap, re.I):
                continue
            # the section heading decides; the caption is a fallback (editors copy boxes between districts and forget to
            # update the caption: FL-12's box was captioned "Florida's 8th" on Nov 4)
            h = next((re.match(r"District\s+(\d+)", s) for s in secs if re.match(r"District\s+\d+", s)), None)
            m = ORD.search(cap)
            cap_dist = int(m.group(1)) if m else 0 if re.search(r"at-large", cap, re.I) else None
            dist = int(h.group(1)) if h else cap_dist
            if dist is None:
                continue
            if h and cap_dist is not None and cap_dist != dist:
                note = f"caption says district {cap_dist}, section says {dist}"
        box = parse_box(t)
        if box:
            box["note"] = note
            if general:
                out.append((dist, cap, box))
            elif sum(1 for x in candidate_rows(box["rows"]) if not re.match(r"write-?ins?$", x["candidate"], re.I)) <= 2:
                box["note"] = (note + "; " if note else "") + "box filed outside the General election section"
                misfiled.append((dist, cap, box))
    have = {d for d, _, _ in out}
    return out + [x for x in misfiled if x[0] not in have]


def page_meta(html, path):
    rev = re.search(r"Special:Redirect/revision/(\d+)", html[:2000])
    mod = re.search(r'property="dc:modified" content="([^"]+)"', html[:4000])
    return {"revision": int(rev.group(1)) if rev else None, "page_modified": mod.group(1) if mod else None,
            "snapshot": path.relative_to(ROOT).as_posix() if str(path).startswith(str(ROOT)) else str(path)}


SUMMARY_ROWS = {"total", "valid votes"}   # summary lines some boxes list among the candidates: Connecticut's fusion
                                          # "Total" per candidate, Alaska's "Valid votes"


def candidate_rows(rows):
    return [x for x in rows if str(x.get("party", "")).strip().lower() not in SUMMARY_ROWS]


def cand_sum(rows):
    """Sum of first-round candidate votes: the count-progress measure (the box's "Total votes" row can lag the candidate
    rows when an editor updates one and not the other; AK-H on Nov 4)."""
    v = [x["votes_first"] for x in candidate_rows(rows) if np.isfinite(x["votes_first"])]
    return float(sum(v)) if v else np.nan


# A box whose own numbers disagree by this much is an editing error (a typo in one row, a stale total), not a rounding
# difference: Nov 15, 2026 had MO-3 with 32,308 votes listed as 44.39%, OH-7 with a total half the candidates' sum and
# AL-5 with a total 10,000 short. Such a box is never settled; smaller differences are only noted for review.
BOX_SUM_TOL = 0.02     # candidate votes vs the box's total, relative
BOX_PCT_TOL = 2.0      # a candidate's listed % vs the % from votes, in points


def checks(box):
    """(issues, box_error): every inconsistency in a box (noted for review), and the ones large enough that the box's
    numbers can't be trusted (the race then never settles; see settledness)."""
    rows = candidate_rows(box["rows"])
    s = np.nansum([x["votes_first"] for x in rows])
    issues, errors = [], []
    if np.isfinite(box["total"]) and box["total"] > 0 and s > 0 and abs(s - box["total"]) / box["total"] > 0.005:
        msg = f"candidate votes {s:,.0f} vs total {box['total']:,.0f}"
        issues.append(msg)
        if abs(s - box["total"]) / box["total"] > BOX_SUM_TOL:
            errors.append(msg)
    if s > 0:
        for x in rows:
            if np.isfinite(x["votes_first"]) and np.isfinite(x["pct_first"]):
                base = box["total"] if np.isfinite(box["total"]) and box["total"] > 0 else s
                gap = abs(100 * x["votes_first"] / base - x["pct_first"])
                if gap > 0.3:
                    msg = f"{x['candidate']}: {x['pct_first']}% listed vs {100 * x['votes_first'] / base:.2f}% from votes"
                    issues.append(msg)
                    if gap > BOX_PCT_TOL:
                        errors.append(msg)
    return issues, "; ".join(errors)


PARTY_RANK = {"D": 0, "R": 1, "I": 2, "O": 3}


def merge_lines(rows):
    """One row per candidate. Fusion states (Connecticut, New York) list a candidate once per party line; the lines
    are summed and the candidate keeps the major party among them (CT-5: Hayes, Democratic 139,000 + Working Families
    7,353 = 146,353). Write-in rows are left as they are."""
    add = lambda a, b: a + b if np.isfinite(a) and np.isfinite(b) else (a if np.isfinite(a) else b)  # noqa: E731
    out, by = [], {}
    for x in rows:
        k = fold(x["candidate"])
        if k in by and not WRITE_IN.match(str(x["candidate"])):
            y = by[k]
            for c in ("votes_first", "votes_final"):
                if c in y and c in x:
                    y[c] = add(float(y[c]), float(x[c]))
            if PARTY_RANK.get(x["party_code"], 3) < PARTY_RANK.get(y["party_code"], 3):
                y["party_code"], y["party"] = x["party_code"], x.get("party", "")
            continue
        y = dict(x)
        out.append(y)
        if not WRITE_IN.match(str(x["candidate"])):
            by[k] = y
    return out


def margins(rows, dside_name=None, dside_party="D", multi=False, alt_opponent=None):
    """Margin of the D side over the leading Republican from a box's rows (final-round votes).

    A race with more than two significant candidates is folded to two sides (THIRD_SIG): a candidate outside the two
    major parties with at least that share of the round's votes is counted with whichever of the Democrat and the
    Republican trails, so a three-way race scores like the two-way race the model was built for (AK-AL 2026: Hill (I)
    counted with Hafner (D) against Begich (R)). A Democrat eliminated in an earlier ranked-choice round leaves the
    surviving significant independent as the D side. The named stand-ins (the NE/ID/SD independents, CA-6 Kiley) and
    MT's raw three-way margin are untouched. The D-side name records any fold."""
    rows = merge_lines(candidate_rows(rows))   # one row per candidate; not the fusion "Total" lines or "Valid votes"
    v = [(x, x["votes_final"]) for x in rows if np.isfinite(x["votes_final"])]
    if len(v) < 2:
        return np.nan, np.nan, np.nan, ""
    reps = sorted([(x, n) for x, n in v if x["party_code"] == "R"], key=lambda z: -z[1])
    if not reps and alt_opponent:
        reps = sorted([(x, n) for x, n in v if fold(alt_opponent) in fold(x["candidate"])], key=lambda z: -z[1])
    if multi:
        nonr = sorted([(x, n) for x, n in v if x["party_code"] != "R"], key=lambda z: -z[1])
        tot = sum(n for _, n in v)
        if not reps or not nonr:
            return np.nan, np.nan, np.nan, ""
        return 100 * (nonr[0][1] - reps[0][1]) / tot, nonr[0][1], reps[0][1], nonr[0][0]["candidate"]
    if dside_party == "I" and dside_name:
        last = fold(dside_name.split()[-1])
        ds = sorted([(x, n) for x, n in v if last in fold(x["candidate"])], key=lambda z: -z[1])
    else:
        ds = sorted([(x, n) for x, n in v if x["party_code"] == "D"], key=lambda z: -z[1])
    # significant third candidates: neither side's pick, outside the major parties, THIRD_SIG of this round's votes
    taken = {id(x) for x, _ in ds[:1] + reps[:1]}
    tot = sum(n for _, n in v)
    third = sorted([(x, n) for x, n in v if id(x) not in taken and x["party_code"] not in ("D", "R") and n >= THIRD_SIG * tot
                    and not WRITE_IN.match(str(x["candidate"]))],   # AL-3's box briefly listed 221,726 write-ins (Nov 8)
                   key=lambda z: -z[1])
    label = " + ".join(f"{x['candidate']} ({x['party_code']})" for x, _ in third)
    if third and not ds and reps and dside_party != "I" and any(x["party_code"] == "D" for x in rows):
        d, r = sum(n for _, n in third), reps[0][1]   # the Democrat was eliminated this round: the independent is the D side
        return 100 * (d - r) / (d + r), d, r, label
    if not ds or not reps:
        return np.nan, (ds[0][1] if ds else np.nan), (reps[0][1] if reps else np.nan), ds[0][0]["candidate"] if ds else ""
    d, r, dname = ds[0][1], reps[0][1], ds[0][0]["candidate"]
    if third:
        t = sum(n for _, n in third)
        if d < r:
            d, dname = d + t, f"{dname} + {label}"
        else:
            r, dname = r + t, f"{dname} (vs {reps[0][0]['candidate']} + {label})"
    return 100 * (d - r) / (d + r), d, r, dname


def parse_senate(paths=None):
    """paths: {race_key: html path}; default = the latest snapshot of every Senate page."""
    frozen = pd.read_csv(FINAL / "senate_polls_fundamentals.csv").set_index("race_key")
    paths = paths or {k: latest(PAGE_SOURCE, t + ".html") for k, t in page_titles()["senate"].items()}
    rows, cands = [], []
    for key, path in paths.items():
        html = Path(path).read_text(encoding="utf-8")
        boxes = general_boxes(BeautifulSoup(html, "lxml"), "senate")
        meta = page_meta(html, Path(path))
        f = frozen.loc[key] if key in frozen.index else None
        row = {"race_key": key, "source": "wikipedia", **meta, "n_boxes": len(boxes)}
        if boxes:
            cap, box = boxes[0][1], boxes[0][2]
            st = key.split("|")[1]
            kw = dict(dside_name=f["dem"] if f is not None else None, dside_party=f["dside"] if f is not None else "D",
                      multi=st in MULTI_CANDIDATE)
            m, d, r, dname, k = margins_rcv(box["rows"], **kw)
            m1 = margins_rcv(box["rows"], first=True, **kw)[0]
            issues, box_error = checks(box)
            row.update(caption=cap, margin=m, margin_first_choice=m1, dside_votes=d, rep_votes=r, dside_candidate=dname,
                       total=box["total"], cand_sum=cand_sum(box["rows"]), n_rounds=box["n_rounds"], margin_round=k,
                       margin_type="raw best non-R minus R" if st in MULTI_CANDIDATE else "two-party",
                       issues="; ".join(issues), box_error=box_error)
            cands += [{"race_key": key, **{k: v for k, v in x.items() if k != "votes_by_round"}} for x in box["rows"]]
        rows.append(row)
    return pd.DataFrame(rows), pd.DataFrame(cands)


def parse_house(paths=None):
    """paths: {state: html path}; default = the latest snapshot of every House state page."""
    frozen = pd.read_csv(FINAL / "house_polls_fundamentals.csv").set_index("race_key")
    paths = paths or {st: latest(PAGE_SOURCE, t + ".html") for st, t in page_titles()["house"].items()}
    rows, cands = [], []
    for st, path in paths.items():
        html = Path(path).read_text(encoding="utf-8")
        meta = page_meta(html, Path(path))
        seen = set()
        for dist, cap, box in general_boxes(BeautifulSoup(html, "lxml"), "house"):
            key = f"2026|{st}|H|{dist}"
            if key in seen:
                continue
            seen.add(key)
            f = frozen.loc[key] if key in frozen.index else None
            alt = "Kiley" if f is not None and isinstance(f.get("special_case"), str) and "Kiley" in f["special_case"] else None
            m, d, r, dname, k = margins_rcv(box["rows"], alt_opponent=alt)
            m1 = margins_rcv(box["rows"], first=True, alt_opponent=alt)[0]
            issues, box_error = checks(box)
            rows.append({"race_key": key, "source": "wikipedia", **meta, "caption": cap, "margin": m, "margin_first_choice": m1,
                         "dside_votes": d, "rep_votes": r, "dside_candidate": dname, "total": box["total"],
                         "cand_sum": cand_sum(box["rows"]), "n_rounds": box["n_rounds"],
                         "margin_round": k, "margin_type": "two-party", "issues": "; ".join(issues + ([box["note"]] if box.get("note") else [])),
                         "box_error": box_error,
                         "d_votes_all": sum(x["votes_first"] for x in box["rows"] if x["party_code"] == "D" and np.isfinite(x["votes_first"])),
                         "r_votes_all": sum(x["votes_first"] for x in box["rows"] if x["party_code"] == "R" and np.isfinite(x["votes_first"]))})
            cands += [{"race_key": key, **{k: v for k, v in x.items() if k != "votes_by_round"}} for x in box["rows"]]
    return pd.DataFrame(rows), pd.DataFrame(cands)


# ---------------- California: the Secretary of State's results API (official) ----------------
# Wikipedia's California page has no per-district result boxes, and the state publishes JSON, so California House
# margins come from the official source. California counts mail ballots for weeks: "Reporting" counts precincts, not
# outstanding ballots, so these numbers keep moving until certification.
CA_API = "https://api.sos.ca.gov/returns/us-rep/district/{d}"
CA_PARTY = {"Dem": "D", "Rep": "R", "NPP": "I"}


def snapshot_ca(pause=0.5, resume=False):
    for d in range(1, 53):
        fetch("ca_sos", f"us-rep-{d}.json", CA_API.format(d=d), skip_existing=resume)
        time.sleep(pause)


def parse_ca():
    import json
    frozen = pd.read_csv(FINAL / "house_polls_fundamentals.csv").set_index("race_key")
    rows, cands = [], []
    for d in range(1, 53):
        try:
            path = latest("ca_sos", f"us-rep-{d}.json")
        except FileNotFoundError:
            continue
        j = json.loads(path.read_text(encoding="utf-8"))
        key = f"2026|CA|H|{d}"
        cs = [{"party": c.get("Party", ""), "party_code": CA_PARTY.get(c.get("Party", ""), "O"), "candidate": c.get("Name", ""),
               "votes_first": num(c.get("Votes")), "votes_final": num(c.get("Votes")), "pct_first": num(c.get("Percent"))}
              for c in j.get("candidates", [])]
        f = frozen.loc[key] if key in frozen.index else None
        alt = "Kiley" if f is not None and isinstance(f.get("special_case"), str) and "Kiley" in f["special_case"] else None
        m, dv, rv, dname, k = margins_rcv(cs, alt_opponent=alt)
        issues = []
        if "2026" not in str(j.get("ReportingTime", "")):
            issues.append(f"reporting time {j.get('ReportingTime')!r} is not 2026")
        if not re.search(rf"District {d}\b", str(j.get("raceTitle", ""))):
            issues.append(f"race title {j.get('raceTitle')!r}")
        s = np.nansum([x["votes_first"] for x in cs])
        for x in cs:
            if s > 0 and np.isfinite(x["pct_first"]) and abs(100 * x["votes_first"] / s - x["pct_first"]) > 0.3:
                issues.append(f"{x['candidate']}: {x['pct_first']}% listed vs {100 * x['votes_first'] / s:.2f}% from votes")
        rows.append({"race_key": key, "source": "ca_sos", "revision": None, "page_modified": j.get("ReportingTime"),
                     "snapshot": path.relative_to(ROOT).as_posix(), "caption": j.get("raceTitle"), "reporting": j.get("Reporting"),
                     "margin": m, "margin_first_choice": m, "dside_votes": dv, "rep_votes": rv, "dside_candidate": dname,
                     "total": s, "cand_sum": s, "n_rounds": 1, "margin_round": k, "margin_type": "two-party", "issues": "; ".join(issues),
                     "d_votes_all": sum(x["votes_first"] for x in cs if x["party_code"] == "D" and np.isfinite(x["votes_first"])),
                     "r_votes_all": sum(x["votes_first"] for x in cs if x["party_code"] == "R" and np.isfinite(x["votes_first"]))})
        cands += [{"race_key": key, **x} for x in cs]
    return pd.DataFrame(rows), pd.DataFrame(cands)


SETTLED_GROWTH = 0.01   # a count is stable when its candidate votes grew less than 1% between snapshots on different days
SWING_FLAG = 2.0         # margin moved this many points with almost no new votes: flag, don't trust
# States that count mail ballots for weeks, county by county, or accept them days after Election Day. A day without movement there proves nothing (California
# re-issues its statewide report while a district's counties add nothing; "100% of precincts" is reported on election
# night), so these settle only once the count has held still for SLOW_COUNT_DAYS.
# Every other state also needs the count to have held still for SETTLED_DAYS. A source can be edited many times (new
# page revisions, re-issued reports) without the race's own total moving, and counts arrive in irregular batches: on
# Nov 9, 2026 Colorado's and Idaho's Senate counts, unchanged for 3 and 4 days across several page edits, grew 12% and
# 24% when the page was brought up to date. Five days clears every count in the first week's history that moved
# after sitting still; it was set from that one case, so lengthen it if a count moves after settling again.
SLOW_COUNT = {"CA", "WA", "OR", "NV", "AZ", "UT", "AK",   # all-mail or weeks-long mail counts
              "NJ", "NY", "IL", "MD", "MS"}               # accept mail ballots arriving days after Election Day
SLOW_COUNT_DAYS = 7
SETTLED_DAYS = 5
ACCEPTED = OUT / "accepted_changes.json"


def held_back():
    """Races a person has kept from settling: data/scorecard/accepted_changes.json "hold_unsettled", each with
    until_two_party_votes, a second source's D + R count (AP). A stale box (the Wikipedia total stops moving while the
    state still counts) looks settled; the entry releases itself once the race's own D + R count reaches that figure."""
    if not ACCEPTED.exists():
        return {}
    return {e["race_key"]: e for e in json.loads(ACCEPTED.read_text(encoding="utf-8")).get("hold_unsettled", [])}


def confirmed_counts():
    """{race_key: total}: counts a person has matched to a second source (data/scorecard/accepted_changes.json
    "confirmed_counts", AP's total via NBC). Each stands for new evidence only while the race's candidate votes equal
    that total exactly; once the count moves the entry does nothing."""
    if not ACCEPTED.exists():
        return {}
    return {e["race_key"]: float(e["total"]) for e in json.loads(ACCEPTED.read_text(encoding="utf-8")).get("confirmed_counts", [])}


def settledness(df, chamber):
    """Append today's counts to data/scorecard/margins_history_<chamber>.csv (one row per race and snapshot day) and
    judge each race against the latest earlier day's snapshot with different evidence (else the previous day's):
      count_stable  candidate votes moved less than SETTLED_GROWTH, AND there is new evidence: the Wikipedia page was
                    edited (revision changed) or California re-issued its report (report time changed). An unedited page
                    proves nothing about whether counting has stopped.
      count_flag    the count moved the way a count in progress can't: candidate votes fell, or the margin swung more than
                    SWING_FLAG points with under SETTLED_GROWTH new votes. Flagged races are never settled.
                    The count must also have held within SETTLED_GROWTH of today's for SETTLED_DAYS (SLOW_COUNT_DAYS in
                    SLOW_COUNT states).
      box_error     the result box's own numbers disagree beyond BOX_SUM_TOL / BOX_PCT_TOL (a typo or stale total):
                    never count_stable, so never settled, until an editor fixes the box or an official count replaces it.
      settled       count_stable, no flag, and a margin exists (scores use settled races only).
    A certified official count is count_stable on its own, whatever its history (no flag and no box error still needed).
    count_stable doesn't need a margin, so uncontested and same-party races still count toward the national House vote."""
    hist_path = OUT / f"margins_history_{chamber}.csv"
    day = df.snapshot.astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
    evidence = np.where(df.source.eq("wikipedia"), df.revision.astype(str), df.page_modified.astype(str))   # official/CA: report time
    src = df.source.astype(str).str.replace(r"\s*\(.*\)$", "", regex=True) if "source" in df else "wikipedia"
    now = pd.DataFrame({"race_key": df.race_key, "source": src, "day": day, "cand_sum": df.cand_sum, "margin": df.margin, "evidence": evidence,
                        "rule": MARGIN_RULE})
    hist = pd.read_csv(hist_path, dtype={"evidence": str}) if hist_path.exists() else now.iloc[0:0]
    if "cand_sum" not in hist:   # history written before the switch to candidate sums: start over
        hist = now.iloc[0:0]
    if "source" not in hist:
        hist["source"] = np.where(hist.race_key.str.contains(r"\|CA\|H\|"), "ca_sos", "wikipedia")
    if "rule" not in hist:       # margins written before the rule was recorded: the plain two-party definition
        hist["rule"] = "two-party"
    hist["rule"] = hist.rule.fillna(MARGIN_RULE)   # rows other writers add without a rule (official_house backfill)
    idx = ["race_key", "source", "day"]
    hist = pd.concat([hist[~hist.set_index(idx).index.isin(now.set_index(idx).index)], now])
    hist = hist[hist.cand_sum.fillna(0) > 0].sort_values(idx)
    hist.to_csv(hist_path, index=False)
    # compare with an earlier day's count from the SAME source (official vs official, Wikipedia vs Wikipedia): the
    # latest earlier snapshot whose evidence differs from today's, so a finished count stays settled after the source
    # stops being edited (comparing with yesterday alone would un-settle it); with no such snapshot, yesterday's
    prev = hist.merge(now[["race_key", "source", "day", "evidence"]], on=["race_key", "source"], suffixes=("", "_now"))
    prev = prev[prev.day < prev.day_now]
    prev = prev.assign(differs=prev.evidence.astype(str) != prev.evidence_now.astype(str)).sort_values(["race_key", "differs", "day"])
    last = prev.sort_values(["race_key", "day"]).groupby("race_key").last()   # the previous snapshot, whatever its evidence
    prev = prev.groupby("race_key").last()
    df = df.copy()
    complete = df["complete"].fillna(False).astype(bool) if "complete" in df else pd.Series(False, index=df.index)
    # a complete official count needs no new evidence (below), so it is compared with its previous snapshot: comparing
    # with the last snapshot of different evidence would measure the final canvass's own growth for ever (TX-21 grew
    # 1.05% in Texas's canvass on Dec 9 and then never settled; 2026-12-15)
    use_last = (complete & ~df.source.eq("wikipedia")).to_numpy()
    df["prev_day"] = np.where(use_last, df.race_key.map(last.day), df.race_key.map(prev.day))
    df["prev_cand_sum"] = np.where(use_last, df.race_key.map(last.cand_sum), df.race_key.map(prev.cand_sum))
    df["growth_since_prev"] = df.cand_sum / df.prev_cand_sum - 1
    new_evidence = pd.Series(evidence, index=df.index) != df.race_key.map(prev.evidence).astype(str)
    # a second source that matches the count exactly is new evidence too (accepted_changes.json "confirmed_counts"):
    # an unedited page proves nothing, but AP's total equal to ours does (NM-2, 2026-12-15)
    conf = confirmed_counts()
    new_evidence = new_evidence | df.race_key.map(conf).eq(df.cand_sum)
    # a swing against a margin computed under an earlier definition says nothing about the count (NaN: no flag)
    swing = (df.margin - df.race_key.map(prev.margin)).abs().where(df.race_key.map(prev.rule).eq(MARGIN_RULE))
    df["count_flag"] = np.where(df.growth_since_prev < -0.001, "votes fell since the previous snapshot",
                                np.where(swing.gt(SWING_FLAG) & df.growth_since_prev.abs().lt(SETTLED_GROWTH),
                                         "margin swung with almost no new votes", ""))
    # an official source whose own report says the count is complete needs no newer timestamp: a finished count stops
    # updating (Wikipedia pages get no such pass: an unedited page proves nothing)
    df["count_stable"] = df.cand_sum.gt(0) & df.prev_cand_sum.notna() & df.growth_since_prev.abs().lt(SETTLED_GROWTH) \
        & (new_evidence | (complete & ~df.source.eq("wikipedia"))) & df.count_flag.eq("")
    # the count must have held within SETTLED_GROWTH of today's for SETTLED_DAYS (SLOW_COUNT_DAYS in slow-count states)
    same = hist.merge(now[["race_key", "source", "day", "cand_sum"]], on=["race_key", "source"], suffixes=("", "_now"))
    same = same[same.day <= same.day_now]
    moved = same[(same.cand_sum / same.cand_sum_now - 1).abs() >= SETTLED_GROWTH].groupby("race_key").day.max()
    first = same.groupby("race_key").day.min()
    plateau_from = pd.to_datetime(df.race_key.map(moved)).add(pd.Timedelta(days=1)).fillna(pd.to_datetime(df.race_key.map(first)))
    held_days = (pd.to_datetime(day) - plateau_from).dt.days
    slow = df.race_key.str.split("|").str[1].isin(SLOW_COUNT)
    df["held_days"] = held_days
    box_ok = df.box_error.fillna("").astype(str).eq("") if "box_error" in df else pd.Series(True, index=df.index)
    df["count_stable"] = df.count_stable & held_days.ge(np.where(slow, SLOW_COUNT_DAYS, SETTLED_DAYS)) & box_ok
    # a certified official count is the final count: it settles the race without the history or the hold (the user's
    # rule, 2026-12-15; NY's certified file had one day of history because its site refuses most fetches)
    certified = df["certified"].fillna(False).astype(bool) if "certified" in df else pd.Series(False, index=df.index)
    df["count_stable"] = df.count_stable | (certified & ~df.source.eq("wikipedia") & df.cand_sum.gt(0)
                                            & df.count_flag.eq("") & box_ok)
    df["settled"] = df.count_stable & df.margin.notna()
    df["held_back"] = ""
    two = df.dside_votes.fillna(0) + df.rep_votes.fillna(0)
    for key, e in held_back().items():
        i = df.index[df.race_key == key]
        if not len(i):
            continue
        need = float(e["until_two_party_votes"])
        if two[i].iloc[0] >= need:
            print(f"  [held back] {key}: released, D + R {two[i].iloc[0]:,.0f} reached {need:,.0f}; remove it from {ACCEPTED.name}")
            continue
        df.loc[i, ["count_stable", "settled"]] = False
        df.loc[i, "held_back"] = f"held back: D + R {two[i].iloc[0]:,.0f} of {need:,.0f} ({e.get('reason', '')})"
        print(f"  [held back] {key}: not settled, D + R {two[i].iloc[0]:,.0f} of the {need:,.0f} it waits for")
    for _, r in df[~box_ok].iterrows():
        print(f"  [box] {r.race_key}: not settled, the result box doesn't add up ({r.box_error})")
    for _, r in df[df.count_flag != ""].iterrows():
        print(f"  [count] {r.race_key}: {r.count_flag} ({r.prev_cand_sum:,.0f} -> {r.cand_sum:,.0f})")
    return df


def main(parse_only=False, resume=False):
    if not parse_only:
        snapshot(resume=resume)
        snapshot_ca(resume=resume)
    for chamber, fn in (("senate", parse_senate), ("house", parse_house)):
        df, cands = fn()
        if chamber == "house":   # official California numbers replace any Wikipedia California rows
            ca, ca_c = parse_ca()
            if len(ca):
                df = pd.concat([df[~df.race_key.isin(ca.race_key)], ca], ignore_index=True)
                cands = pd.concat([cands[~cands.race_key.isin(ca.race_key)], ca_c], ignore_index=True)
        frozen = pd.read_csv(FINAL / f"{chamber}_polls_fundamentals.csv")
        missing = sorted(set(frozen.race_key) - set(df.race_key))
        df = settledness(df, chamber)
        df.to_csv(OUT / f"margins_{chamber}.csv", index=False)
        # official_senate.py / official_house.py start from these rows when they swap in official numbers
        df.to_csv(OUT / f"margins_{chamber}_wiki.csv", index=False)
        cands.to_csv(OUT / f"candidates_{chamber}.csv", index=False)
        have = df.margin.notna().sum() if len(df) else 0
        print(f"{chamber}: {len(df)} result boxes, {have} with counts; {len(missing)} frozen races without a box"
              + (f" (e.g. {missing[:6]})" if missing else ""))
        for _, r in df[df.issues.fillna("") != ""].iterrows():
            print(f"  [check] {r.race_key}: {r.issues}")


if __name__ == "__main__":
    main(parse_only=sys.argv[1:] == ["parse"], resume=sys.argv[1:] == ["resume"])
