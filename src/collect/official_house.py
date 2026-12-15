"""Official state results for House races: the state's own count replaces Wikipedia's, district by district.

The same state results systems official_senate.py reads for the Senate also publish every House contest, mostly in the
very same file: Georgia, Iowa, South Carolina, Louisiana and Texas reuse the files official_senate.py already saved that
day (nothing is fetched twice). Montana, Nebraska and Minnesota keep House results in separate files, fetched here into
data/raw/official/<ST>/<date>/. California's House numbers already come from its Secretary of State (results_margins.py).

Margins use the Wikipedia path's House definition (results_margins.margins_rcv): the leading Democrat vs. the leading
Republican, two-party. Every official margin is compared with Wikipedia's from the same run; a difference over 0.5
points is written into the race's `issues`, so check_scorecard.py puts it up for review.

The same rules decide when a count has settled (results_margins.settledness), judged on the official source's own
history: the earlier days' saved files are re-parsed into data/scorecard/margins_history_house.csv, so an official
count is judged on as many days as the files go back, not from the day this script was added. When the state certifies,
the same files carry the certified count, and the race keeps the official source.

Writes data/scorecard/official_house.csv (one row per district: official margin, Wikipedia margin, difference) and
replaces the matching rows of data/scorecard/margins_house.csv.

Run:  python src/collect/official_house.py          (fetch the House-only files, then parse every state)
      python src/collect/official_house.py parse    (re-parse the saved files, fetching nothing)
Run after official_senate.py (src/run_scorecard.py does), which saves the shared files.
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import RAW, ROOT, SESSION, TODAY, raw_dir  # noqa: E402
from official_senate import ADAPTERS, get, norm_title, party_code  # noqa: E402
from results import FINAL, OUT  # noqa: E402
import results_margins as RM  # noqa: E402

DIFF_REVIEW = 0.5   # points: an official margin this far from Wikipedia's is flagged for review
# Louisiana's November House vote is an all-party primary and Georgia requires a majority: a contest where nobody won a
# majority goes to a December runoff, and "leading Democrat vs. leading Republican" in a field of ten says nothing about
# the race. Those stay unscored here (the runoff's count is what the forecast's margin is about).
MAJORITY_STATES = {"LA", "GA"}


def runoff(st, contest):
    v = [c["votes"] for c in contest["candidates"]]
    return st in MAJORITY_STATES and sum(v) > 0 and 2 * max(v) <= sum(v)
ORDINAL = r"(\d+)(?:ST|ND|RD|TH)?"


def cands_total_ok(cands, total):
    return total is None or sum(c["votes"] for c in cands) == int(total)


def strip_suffix(name):
    """'James "Jim" Kingston (Rep)' / 'AUGUST PFLUGER (I)' -> the name alone ((I) = incumbent, not independent)."""
    return re.sub(r"(\s*\([^)]*\))+\s*$", "", str(name)).replace('"', "").strip()


# ---------------- per-state House parsers ----------------
# Each: files -> the raw file names it reads in data/raw/official/<ST>/<date>/; fetch(st) -> fetch any House-only files
# (the shared ones come from official_senate.py); parse(paths) -> {"source", "url", "as_of", "contests": {district:
# {"candidates": [{"name", "party", "votes"}], "reporting", "complete"[, "as_of"]}}}.
HOUSE = {}


def house(*states):
    def deco(cls):
        for s in states:
            HOUSE[s] = cls
        return cls
    return deco


class Shared:
    """Reads the files official_senate.py's adapter for the state saved; fetches nothing of its own."""
    files = []

    @classmethod
    def fetch(cls, st):
        return None

    @classmethod
    def source(cls, st):
        return ADAPTERS[st].name


class Clarity(Shared):
    files = ["summary.json", "electionsettings.json"]
    TITLE = re.compile(r"^(?:U S|UNITED STATES)\s+(?:HOUSE OF REPRESENTATIVES|REPRESENTATIVE)\W*DISTRICT\s+(\d+)$")

    @classmethod
    def parse(cls, paths, st):
        summ = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
        sett = json.loads(Path(paths[1]).read_text(encoding="utf-8"))
        out = {}
        for c in summ:
            m = cls.TITLE.match(norm_title(c.get("C")))
            if not m:
                continue
            d = int(m.group(1))
            if d in out:
                raise ValueError(f"two contests for district {d}")
            cands = []
            for name, p, v in zip(c["CH"], c.get("P") or [""] * len(c["CH"]), c["V"]):
                name = re.sub(rf"^{re.escape(p)}\s+", "", name) if p else name   # SC prefixes the party
                cands.append({"name": name, "party": p, "votes": int(v)})
            if not cands_total_ok(cands, (c.get("T") or [None])[0]):
                raise ValueError(f"district {d}: candidate votes don't add up to the contest total")
            out[d] = {"candidates": cands, "reporting": f"counties reporting {c.get('PR')}/{c.get('TP')}",
                      "complete": bool(c.get("TP")) and c.get("PR") == c.get("TP")
                                  and sett.get("stateprecinctsreporting") == sett.get("stateprecinctsparticipating")}
        return {"as_of": sett.get("websiteupdatedat"), "url": ADAPTERS[st].base, "contests": out}


house("SC", "IA")(Clarity)


@house("GA")
class Georgia(Shared):
    files = ["election_data.json"]
    TITLE = re.compile(r"^US HOUSE OF REPRESENTATIVES\s*-\s*DISTRICT\s+(\d+)$")

    @classmethod
    def parse(cls, paths, st):
        d = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
        en = lambda names: next((n["text"] for n in names if n.get("languageCode", n.get("languageId", "en")).startswith("en")),
                                names[0]["text"] if names else "")
        out = {}
        for b in d["ballotItems"]:
            m = cls.TITLE.match(norm_title(en(b["name"])))
            if not m or b.get("parentJurisdictionName"):
                continue
            k = int(m.group(1))
            if k in out:
                raise ValueError(f"two ballot items for district {k}")
            cands = [{"name": strip_suffix(en(o["name"])), "party": (o.get("party") or {}).get("abbreviation", ""),
                      "votes": int(o["voteCount"])} for o in b["summaryResults"]["ballotOptions"]]
            if not cands_total_ok(cands, b.get("voteTotal")):
                raise ValueError(f"district {k}: candidate votes don't add up to the contest total")
            rs = b.get("reportingStatus") or {}
            out[k] = {"candidates": cands, "reporting": f"counties reporting {rs.get('reportingUnits')}/{rs.get('totalUnits')}",
                      "complete": bool(rs.get("totalUnits")) and rs.get("reportingUnits") == rs.get("totalUnits")}
        el = d.get("election", {})
        return {"as_of": el.get("asOf"), "url": ADAPTERS[st].API + "/elections/Georgia", "contests": out,
                "certified": bool(el.get("isOfficialResults"))}


@house("LA")
class Louisiana(Shared):
    """November 3 from the files official_senate.py saved, plus the December 12 runoff, which this class fetches
    itself. A district with no majority on November 3 (LA-5, LA-6) takes its runoff count, the race the forecast's
    margin is about. On a day without the runoff files it keeps the November count, and runoff() leaves it unscored."""
    files = ["RacesCandidates_Multiparish.json", "Votes_Multiparish.json",
             "runoff_RacesCandidates_Multiparish.json", "runoff_Votes_Multiparish.json"]
    TITLE = re.compile(r"^U S REPRESENTATIVE\s*-*\s*" + ORDINAL + r" CONGRESSIONAL DISTRICT$")
    RUNOFF_DAY = "20261212"
    RUNOFF_DATA = "https://voterportal.sos.la.gov/ElectionResults/ElectionResults/Data?blob=" + RUNOFF_DAY + "/{}"

    @classmethod
    def fetch(cls, st):
        for n in ("RacesCandidates_Multiparish", "Votes_Multiparish"):
            get(st, f"runoff_{n}.json", cls.RUNOFF_DATA.format(n + ".htm"))
            time.sleep(1.0)

    @classmethod
    def parse(cls, paths, st):
        res = cls.parse_election(paths[0], paths[1])
        if len(paths) > 3 and Path(paths[2]).exists() and Path(paths[3]).exists():
            ro = cls.parse_election(paths[2], paths[3])
            for k, c in ro["contests"].items():
                if k in res["contests"] and runoff(st, res["contests"][k]):
                    res["contests"][k] = {**c, "as_of": ro["as_of"], "round": f"runoff {cls.RUNOFF_DAY}"}
        return res

    @classmethod
    def parse_election(cls, races_path, votes_path):
        lst = lambda x: x if isinstance(x, list) else [x]
        rc = json.loads(Path(races_path).read_text(encoding="utf-8-sig"))["Races"]
        vt = {r["ID"]: r for r in lst(json.loads(Path(votes_path).read_text(encoding="utf-8-sig"))["Races"]["Race"])}
        out = {}
        for race in lst(rc["Race"]):
            m = cls.TITLE.match(norm_title(race.get("SpecificTitle")))
            if not m:
                continue
            k = int(m.group(1))
            if k in out:
                raise ValueError(f"two races for district {k}")
            votes = vt[race["ID"]]
            vmap = {c["ID"]: int(c["VoteTotal"]) for c in lst(votes["Choice"])}
            cands = []
            for c in lst(race["Choice"]):
                p = re.match(r"^(.*?)\s*\(([^)]+)\)\s*$", c["Desc"])
                cands.append({"name": (p.group(1) if p else c["Desc"]).replace('"', ""), "party": p.group(2) if p else "", "votes": vmap[c["ID"]]})
            out[k] = {"candidates": cands,
                      "reporting": f"precincts {votes.get('PrecinctsReporting')}/{votes.get('PrecinctsExpected')}, absentee "
                                   f"{votes.get('NumAbsenteeReporting')}/{votes.get('NumAbsenteeExpected')}",
                      "complete": votes.get("PrecinctsReporting") == votes.get("PrecinctsExpected")
                                  and votes.get("NumAbsenteeReporting") == votes.get("NumAbsenteeExpected")}
        return {"as_of": f"{rc.get('WriteTime')} (Louisiana time)", "url": "https://voterportal.sos.la.gov/graphical", "contests": out}


@house("TX")
class Texas(Shared):
    files = ["election.json"]
    TITLE = re.compile(r"^U S REPRESENTATIVE DISTRICT\s+(\d+)$")

    @classmethod
    def parse(cls, paths, st):
        T = ADAPTERS[st]
        d = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
        fed, home = T.unwrap(d["Federal"]), T.unwrap(d["Home"])
        cr = home.get("CountiesReporting", {})
        complete = bool(cr.get("CT")) and cr.get("CR") == cr.get("CT")
        out = {}
        for r in fed["Races"]:
            m = cls.TITLE.match(norm_title(r["N"]))
            if not m:
                continue
            k = int(m.group(1))
            if k in out:
                raise ValueError(f"two races for district {k}")
            cands = [{"name": strip_suffix(c["N"]).title(), "party": c.get("P", ""), "votes": int(c["V"])} for c in r.get("C", r.get("Candidates", []))]
            if not cands_total_ok(cands, r.get("T")):
                raise ValueError(f"district {k}: candidate votes don't add up to the race total")
            # the feed's timestamp tracks the server clock, so the evidence is a fingerprint of the district's own numbers
            # (as official_senate.Texas does for the Senate race)
            fp = hashlib.sha1(json.dumps(cands, sort_keys=True).encode()).hexdigest()[:12]
            out[k] = {"candidates": cands, "reporting": f"counties reporting {cr.get('CR')}/{cr.get('CT')} (statewide)",
                      "complete": complete, "as_of": f"district numbers {fp}"}
        return {"as_of": None, "url": "https://goelect.txelections.civixapps.com/ivis-enr-ui/races", "contests": out}


@house("MT")
class Montana:
    """The federal results page (saved by official_senate.py) lists each US House race with the race and office ids its
    county JSON service needs; one JSON per district, saved as house_<n>_by_county.json."""
    TITLE = re.compile(r"^UNITED STATES REPRESENTATIVE " + ORDINAL + r" CONGRESSIONAL$")
    PAGE = "resultsSW_FED.html"

    @classmethod
    def races(cls, html):
        """{district: (race id, office id)} from the page: the race name precedes its BuildCounty('FED', ...) button."""
        out = {}
        text = re.sub(r"\s+", " ", html)
        for m in re.finditer(r"BuildCounty\('FED',\s*'(\d+)',\s*'(\d+)'", text):
            before = re.sub(r"<[^>]+>", " ", text[max(0, m.start() - 20000):m.start()]).upper()
            names = re.findall(r"UNITED STATES (?:SENATOR|REPRESENTATIVE \d+(?:ST|ND|RD|TH) CONGRESSIONAL)", before)
            if names and names[-1].startswith("UNITED STATES REPRESENTATIVE"):
                out[int(re.search(r"(\d+)", names[-1]).group(1))] = (m.group(1), m.group(2))
        return out

    @classmethod
    def files_on(cls, day_dir):
        js = sorted(day_dir.glob("house_*_by_county.json"))
        return [day_dir / cls.PAGE] + js if js else []   # a day with only the Senate's copy of the page has no House data

    @classmethod
    def fetch(cls, st):
        page = get(st, cls.PAGE, ADAPTERS[st].PAGE)   # this day's copy, beside the district files it points to
        time.sleep(1.0)
        for k, (race, osn) in cls.races(page.read_text(encoding="utf-8", errors="replace")).items():
            get(st, f"house_{k}_by_county.json", ADAPTERS[st].DATA.format(race=race, osn=osn))
            time.sleep(1.0)

    @classmethod
    def source(cls, st):
        return ADAPTERS[st].name

    @classmethod
    def parse(cls, paths, st):
        html = Path(paths[0]).read_text(encoding="utf-8", errors="replace")
        out = {}
        for p in paths[1:]:
            rows = json.loads(Path(p).read_text(encoding="utf-8"))["d"] or []
            names = {r.get("RaceName", "").upper() for r in rows}
            m = cls.TITLE.match(norm_title(next(iter(names)))) if len(names) == 1 else None
            if not m:
                raise ValueError(f"{Path(p).name}: county rows aren't one US House contest ({sorted(names)[:3]})")
            k = int(m.group(1))
            tot, party = {}, {}
            for r in rows:
                tot[r["calcCandidate"]] = tot.get(r["calcCandidate"], 0) + int(r["calcCandidateVotes"] or 0)
                party[r["calcCandidate"]] = r.get("PartyName") or r.get("PartyCode")
            cnty = {r["CountyID"]: r for r in rows}
            full = sum(int(r.get("PrecinctsReporting") or 0) for r in cnty.values())
            allp = sum(int(r.get("TotalPrecincts") or 0) for r in cnty.values())
            out[k] = {"candidates": [{"name": n.title(), "party": party[n], "votes": v} for n, v in tot.items()],
                      "reporting": f"precincts fully reporting {full}/{allp}", "complete": allp > 0 and full == allp}
        upd = re.search(r"Results last updated:\s*([^<]+)", html)
        return {"as_of": (upd.group(1).strip() + " (Montana time)") if upd else None, "url": ADAPTERS[st].PAGE, "contests": out}


@house("NE")
class Nebraska:
    """Congressional-district CSV export (type=CG); the data time is read from the results page official_senate.py
    saves (the CSV's CurrentDateTime is the export time)."""
    CSV = "https://electionresults.nebraska.gov/resultsCSV.aspx?text=All&type=CG&map=DIST"

    @classmethod
    def files_on(cls, day_dir):
        return [day_dir / "congress.csv", day_dir / "index.html"]

    @classmethod
    def fetch(cls, st):
        get(st, "congress.csv", cls.CSV)
        if not (raw_dir(f"official/{st}") / "index.html").exists():   # official_senate.py normally saved it already
            get(st, "index.html", ADAPTERS[st].PAGE)

    @classmethod
    def source(cls, st):
        return ADAPTERS[st].name

    @classmethod
    def parse(cls, paths, st):
        import csv
        import io
        rows = list(csv.DictReader(io.StringIO(Path(paths[0]).read_text(encoding="utf-8-sig", errors="replace"))))
        out = {}
        for r in rows:
            if "REPRESENTATIVE IN CONGRESS" not in norm_title(r.get("RaceName")):
                continue
            k = int(re.search(r"(\d+)", r["AreaNum"]).group(1))
            c = out.setdefault(k, {"candidates": [], "race": r["RaceID"], "pr": str(r.get("PrecinctsReporting", "")).strip('="')})
            if c["race"] != r["RaceID"]:
                raise ValueError(f"two races for district {k}")
            c["candidates"].append({"name": " ".join(r["CandidateName"].split()), "party": r.get("PartyCode", ""), "votes": int(r["CandidateVotes"])})
        for k, c in out.items():
            a = c.pop("pr").split("/")
            c.pop("race")
            c.update(reporting=f"precincts {'/'.join(a)}", complete=len(a) == 2 and a[0] == a[1])
        html = Path(paths[1]).read_text(encoding="utf-8", errors="replace") if Path(paths[1]).exists() else ""
        upd = re.search(r"Results last updated:\s*(?:</span>\s*<span>)?\s*([^<]+)", html, re.I)
        return {"as_of": upd.group(1).strip() if upd else None, "url": ADAPTERS[st].PAGE, "contests": out}


@house("MN")
class Minnesota:
    """Media text file ushouse.txt, the same semicolon layout as ussenate.txt: office name f[4] ('U.S. Representative
    District 1'), name f[7], party f[10], precincts f[11]/f[12], votes f[13], office total f[15]."""
    URL = "https://electionresultsfiles.sos.mn.gov/20261103/ushouse.txt"
    # the district is in the office name ('U.S. Representative District 1') or, failing that, in the district field f[5]
    TITLE = re.compile(r"^U S REPRESENTATIVE(?:\s+DISTRICT)?(?:\s+(\d+))?$")

    @classmethod
    def files_on(cls, day_dir):
        return [day_dir / "ushouse.txt", day_dir / "ushouse.headers.json"]

    @classmethod
    def fetch(cls, st):
        r = SESSION.get(cls.URL, timeout=60)
        r.raise_for_status()
        d = raw_dir(f"official/{st}")
        (d / "ushouse.txt").write_bytes(r.content)
        (d / "ushouse.headers.json").write_text(json.dumps({"Last-Modified": r.headers.get("Last-Modified"), "url": cls.URL}))

    @classmethod
    def source(cls, st):
        return ADAPTERS[st].name

    @classmethod
    def parse(cls, paths, st):
        lines = [l.split(";") for l in Path(paths[0]).read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        out = {}
        for f in lines:
            m = cls.TITLE.match(norm_title(f[4])) if len(f) >= 16 else None
            if not m:
                continue
            k = m.group(1) or (f[5].strip() if f[5].strip().isdigit() else None)
            if k is None:
                raise ValueError(f"no district number for {f[4]!r}")
            c = out.setdefault(int(k), {"candidates": [], "total": int(f[15]), "reporting": f"precincts {f[11]}/{f[12]}",
                                                 "complete": f[11].strip() == f[12].strip()})
            c["candidates"].append({"name": f[7], "party": f[10], "votes": int(f[13])})
        for k, c in out.items():
            if not cands_total_ok(c["candidates"], c.pop("total")):
                raise ValueError(f"district {k}: candidate votes don't add up to the office total")
        h = json.loads(Path(paths[1]).read_text())
        return {"as_of": h.get("Last-Modified"), "url": cls.URL, "contests": out}


# States read only for the districts listed in ONLY: there the official count replaces a Wikipedia box that can never
# settle (box_error: its own numbers don't add up). Settledness is judged per source, so switching a whole state would
# restart every district's clock and un-settle races Wikipedia had already settled. The files below are final counts
# that no longer change, so the races settle SETTLED_DAYS (SLOW_COUNT_DAYS in NY and UT) after their first official day.
# Utah's Wikipedia counts are right but can't settle: they reached the final figures in an edit, and the page has not
# been edited since, so there is no newer evidence to judge them by. MA-1 has no Republican on the
# ballot, so no margin and no score, but its stable count still counts toward the national House vote's readiness.
ONLY = {"AL": {5}, "MA": {1, 3}, "UT": {1, 2, 3}, "IL": {8},
        "NY": set(range(1, 27)) - {11}}   # NY-11 settled from Wikipedia on 2026-12-10


@house("AL")
class Alabama:
    """Alabama Secretary of State: the general election's precinct results, one .xls per county in a zip (columns:
    Contest Title, Party, Candidate, then ABSENTEE and one column per precinct). Over and under votes are dropped,
    write-ins kept. The file is the counties' canvassed count (posted 2026-11-16 and unchanged since; its district
    totals match AP's, e.g. AL-7's 249,076), so it is marked complete."""
    URL = "https://www.sos.alabama.gov/sites/default/files/election-data/2026-11/2026GeneralElectionPrecinctResults.zip"
    TITLE = re.compile(r"^UNITED STATES REPRESENTATIVE,? " + ORDINAL + r" CONGRESSIONAL DISTRICT$")

    @classmethod
    def files_on(cls, day_dir):
        return [day_dir / "2026GeneralElectionPrecinctResults.zip", day_dir / "precinct_results.headers.json"]

    @classmethod
    def fetch(cls, st):
        r = SESSION.get(cls.URL, timeout=120)
        r.raise_for_status()
        d = raw_dir(f"official/{st}")
        (d / "2026GeneralElectionPrecinctResults.zip").write_bytes(r.content)
        (d / "precinct_results.headers.json").write_text(json.dumps({"Last-Modified": r.headers.get("Last-Modified"), "url": cls.URL}))

    @classmethod
    def source(cls, st):
        return "Alabama Secretary of State (precinct results)"

    @classmethod
    def parse(cls, paths, st):
        import zipfile
        import xlrd
        votes, party = {}, {}
        with zipfile.ZipFile(paths[0]) as z:
            for n in z.namelist():
                s = xlrd.open_workbook(file_contents=z.read(n)).sheet_by_index(0)
                for i in range(1, s.nrows):
                    m = cls.TITLE.match(norm_title(s.cell_value(i, 0)))
                    name = " ".join(str(s.cell_value(i, 2)).split())
                    if not m or name in ("Over Votes", "Under Votes"):
                        continue
                    key = (int(m.group(1)), name)
                    party[key] = str(s.cell_value(i, 1)).strip()
                    votes[key] = votes.get(key, 0) + sum(int(float(s.cell_value(i, j) or 0)) for j in range(3, s.ncols))
        out = {}
        for (k, name), v in votes.items():
            out.setdefault(k, {"candidates": [], "reporting": "all counties (canvassed precinct results)", "complete": True})
            out[k]["candidates"].append({"name": name, "party": party[(k, name)], "votes": v})
        h = json.loads(Path(paths[1]).read_text())
        return {"as_of": h.get("Last-Modified"), "url": "https://www.sos.alabama.gov/alabama-votes/voter/election-data",
                "contests": out, "certified": True}


@house("MA")
class Massachusetts:
    """Massachusetts Secretary of the Commonwealth, electionstats.state.ma.us ('Certified Election Results'): one CSV per
    contest, a row per city or town, the party under each candidate's name in the second row, and a TOTALS row.
    'All Others' (write-ins) kept; Blanks and Total Votes Cast dropped. Election ids for the 2026 general, by district."""
    IDS = {1: 173553, 2: 173571, 3: 173537, 4: 173600, 5: 173582, 6: 173565, 7: 173639, 8: 173528, 9: 173546}
    URL = "https://electionstats.state.ma.us/elections/download/{id}/precincts_include:0/"

    @classmethod
    def files_on(cls, day_dir):
        return sorted(day_dir.glob("ushouse_*.csv"))

    @classmethod
    def fetch(cls, st):
        d = raw_dir(f"official/{st}")
        for k in sorted(ONLY.get(st, cls.IDS)):
            r = SESSION.get(cls.URL.format(id=cls.IDS[k]), timeout=60)
            r.raise_for_status()
            if not r.content.startswith(b"City/Town"):
                raise RuntimeError(f"district {k}: not a results CSV")
            (d / f"ushouse_{k}.csv").write_bytes(r.content)

    @classmethod
    def source(cls, st):
        return "Massachusetts Secretary of the Commonwealth (certified)"

    @classmethod
    def parse(cls, paths, st):
        import csv
        import io
        out = {}
        for p in paths:
            k = int(re.search(r"ushouse_(\d+)\.csv$", str(p)).group(1))
            rows = list(csv.reader(io.StringIO(Path(p).read_text(encoding="utf-8-sig"))))
            head, parties = rows[0], rows[1]
            tot = next(r for r in rows if r and r[0].strip().upper() == "TOTALS")
            num = lambda x: int(str(x).replace(",", "") or 0)
            cands = [{"name": head[j].strip(), "party": parties[j].strip() if j < len(parties) else "", "votes": num(tot[j])}
                     for j in range(3, len(head)) if head[j].strip() not in ("Blanks", "Total Votes Cast")]
            blanks = num(tot[head.index("Blanks")]) if "Blanks" in head else 0
            if sum(c["votes"] for c in cands) + blanks != num(tot[head.index("Total Votes Cast")]):
                raise ValueError(f"district {k}: candidate votes and blanks don't add up to Total Votes Cast")
            out[k] = {"candidates": cands, "reporting": "certified", "complete": True}
        return {"as_of": "certified", "url": "https://electionstats.state.ma.us/", "contests": out, "certified": True}


class EnhancedVoting:
    """Enhanced Voting results sites (the platform Georgia's Senate adapter reads too): one JSON for the whole election.
    House ballot items carry summaryResults.ballotOptions (name, party, voteCount) and voteTotal; the election carries
    isOfficialResults, true once the state has canvassed. Subclasses give URL, PAGE, TITLE and NAME."""
    URL = PAGE = NAME = ""
    TITLE = None

    @classmethod
    def files_on(cls, day_dir):
        return [day_dir / "election_data.json"]

    @classmethod
    def fetch(cls, st):
        r = SESSION.get(cls.URL, timeout=120)
        r.raise_for_status()
        if not r.content.lstrip().startswith(b"{"):
            raise RuntimeError("not a JSON response")
        (raw_dir(f"official/{st}") / "election_data.json").write_bytes(r.content)

    @classmethod
    def source(cls, st):
        return cls.NAME

    @classmethod
    def parse(cls, paths, st):
        d = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
        el = d.get("election", {})
        official = bool(el.get("isOfficialResults"))
        text = lambda names: (names or [{}])[0].get("text", "") if isinstance(names, list) else str(names or "")
        out = {}
        for b in d["ballotItems"]:
            m = cls.TITLE.match(norm_title(text(b["name"])))
            if not m:
                continue
            k = int(m.group(1))
            if k in out:
                raise ValueError(f"two ballot items for district {k}")
            cands = []
            for o in b["summaryResults"]["ballotOptions"]:
                party = o.get("party") or {}
                cands.append({"name": strip_suffix(" ".join(text(o["name"]).split())).title(),
                              "party": party.get("abbreviation") or text(party.get("name")), "votes": int(o["voteCount"])})
            if not cands_total_ok(cands, b.get("voteTotal")):
                raise ValueError(f"district {k}: candidate votes don't add up to the contest total")
            rs = b.get("reportingStatus") or {}
            out[k] = {"candidates": cands, "reporting": f"units reporting {rs.get('reportingUnits')}/{rs.get('totalUnits')}",
                      "complete": official and bool(rs.get("totalUnits")) and rs.get("reportingUnits") == rs.get("totalUnits")}
        # lastUpdated moves only when the counts do (asOf and publishDate move on republishing); RI's has none
        return {"as_of": el.get("lastUpdated") or el.get("asOf"), "url": cls.PAGE, "contests": out, "certified": official}


@house("UT")
class Utah(EnhancedVoting):
    """Utah Lieutenant Governor. Official ('FINAL RESULTS') since the state canvass of 2026-11-23."""
    URL = "https://electionresults.utah.gov/results/public/api/elections/Utah/General11032026/data"
    PAGE = "https://electionresults.utah.gov/results/public/Utah/elections/General11032026"
    NAME = "Utah Lieutenant Governor (election results)"
    TITLE = re.compile(r"^U S HOUSE DISTRICT (\d+)$")


@house("RI")
class RhodeIsland(EnhancedVoting):
    """Rhode Island Board of Elections (electionresults.ri.gov). Official since 2026-11-25. Names carry '(DEM)'."""
    URL = "https://electionresults.ri.gov/results/public/api/elections/rhodeisland/2026StatewideGeneralElection/data"
    PAGE = "https://electionresults.ri.gov/results/public/rhodeisland/elections/2026StatewideGeneralElection"
    NAME = "Rhode Island Board of Elections"
    TITLE = re.compile(r"^REPRESENTATIVE IN CONGRESS DISTRICT (\d+)$")


@house("ND")
class NorthDakota:
    """North Dakota Secretary of State (resultsnd.sos.nd.gov, election 348): the statewide-contest results API (votes
    by choice id, isOfficial) and its contest list (choice names). The at-large seat is 'Representative in Congress',
    district 0 here. Official since 2026-11-27."""
    API = "https://api.resultsnd.sos.nd.gov"
    RESULTS = API + "/Contest/GetContestResults?cId=north-dakota&electionID=348&contestType=SW"
    NAMES = API + "/Contest/GetContestSearchList?cid=north-dakota&electionID=348"

    @classmethod
    def files_on(cls, day_dir):
        return [day_dir / "contest_results_sw.json", day_dir / "contest_list.json"]

    @classmethod
    def fetch(cls, st):
        d = raw_dir(f"official/{st}")
        for name, url in (("contest_results_sw.json", cls.RESULTS), ("contest_list.json", cls.NAMES)):
            r = SESSION.get(url, timeout=120)
            r.raise_for_status()
            if not r.content.lstrip().startswith(b"{"):
                raise RuntimeError(f"{name}: not a JSON response")
            (d / name).write_bytes(r.content)

    @classmethod
    def source(cls, st):
        return "North Dakota Secretary of State"

    @classmethod
    def parse(cls, paths, st):
        res = json.loads(Path(paths[0]).read_text(encoding="utf-8"))
        lst = json.loads(Path(paths[1]).read_text(encoding="utf-8"))["response"]["contests"]
        out = {}
        for cid, c in res["response"]["contests"].items():
            meta = lst.get(cid, {})
            if norm_title(meta.get("contestName")) != "REPRESENTATIVE IN CONGRESS":
                continue
            if 0 in out:
                raise ValueError("two at-large House contests")
            names = meta.get("choices", {})
            cands = [{"name": " ".join(str(names.get(ch["choiceID"], {}).get("name", ch["choiceID"])).split()),
                      "party": ch.get("partyID", ""), "votes": int(ch["totalVotes"])} for ch in c["choices"]]
            if not cands_total_ok(cands, c.get("totalVotes")):
                raise ValueError("candidate votes don't add up to the contest total")
            out[0] = {"candidates": cands, "reporting": f"precincts {c.get('precinctsReporting')}/{c.get('totalPrecincts')}",
                      "complete": bool(res.get("isOfficial")) and c.get("precinctsReporting") == c.get("totalPrecincts")}
        return {"as_of": res.get("lastUpdated"), "url": "https://resultsnd.sos.nd.gov/", "contests": out,
                "certified": bool(res.get("isOfficial"))}


@house("IL")
class Illinois:
    """Illinois State Board of Elections: the vote totals page for the 2026 general's federal offices (HTML; the board
    publishes no CSV for 2026). One table per office, headed 'NTH CONGRESS': candidate, party (blank for write-ins),
    total votes, then a 'Vote Totals' row. The figures are the official canvass of 2026-12-02 (its PDF,
    2026GEOfficialVote.pdf, gives the same counts), so they are marked complete. A bad request answers 200 with an
    error page, so the fetch checks the content."""
    URL = ("https://www.elections.il.gov/ElectionOperations/ElectionVoteTotals.aspx"
           "?ID=sejIrI%2bQmww%3d&OfficeType=LpWf6lpbWOfBN3kEuxRi3A%3d%3d")

    @classmethod
    def files_on(cls, day_dir):
        return [day_dir / "vote_totals_federal.html"]

    @classmethod
    def fetch(cls, st):
        r = SESSION.get(cls.URL, timeout=120)
        r.raise_for_status()
        if b"SearchListTable" not in r.content or b"CONGRESS" not in r.content:
            raise RuntimeError("not the vote totals page")
        (raw_dir(f"official/{st}") / "vote_totals_federal.html").write_bytes(r.content)

    @classmethod
    def source(cls, st):
        return "Illinois State Board of Elections (official canvass)"

    @classmethod
    def parse(cls, paths, st):
        import html as H
        t = Path(paths[0]).read_text(encoding="utf-8", errors="replace")
        cell = lambda x: H.unescape(re.sub(r"<[^>]+>", " ", x)).replace("\xa0", " ").strip()
        out = {}
        for m in re.finditer(r">(\d+)(?:ST|ND|RD|TH) CONGRESS</asp:Label>.*?<table[^>]*>(.*?)</table>", t, re.S):
            k = int(m.group(1))
            if k in out:
                raise ValueError(f"two tables for district {k}")
            cands, total = [], None
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(2), re.S):
                tds = [cell(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
                if len(tds) < 3:
                    continue
                if tds[0] == "Vote Totals":
                    total = int(tds[2].replace(",", ""))
                else:
                    cands.append({"name": " ".join(tds[0].split()), "party": tds[1], "votes": int(tds[2].replace(",", ""))})
            if not cands_total_ok(cands, total):
                raise ValueError(f"district {k}: candidate votes don't add up to the vote totals row")
            out[k] = {"candidates": cands, "reporting": "official canvass", "complete": True}
        return {"as_of": "official canvass 2026-12-02", "url": cls.URL, "contests": out, "certified": True}


@house("NY")
class NewYork:
    """New York State Board of Elections, certified results workbook (posted 2026-12-10; the filename carries
    'CERTIFIED 12092026'). One sheet per district, 'CD 1' to 'CD 26': row 2 the header (candidate, one column per
    county, then 'Total Votes by Party' and 'Total Votes by Candidate'), then a row per candidate per party line,
    'Name (CODE)'. Fusion lines are summed per candidate; a candidate with a DEM line is the Democrat, with a REP line the
    Republican. Scattering (write-ins) kept, Blank and Void dropped. The county columns are summed here rather than
    trusting the stored totals, which are formulas. The site sits behind a Cloudflare check that refuses some requests
    and not others, so the fetch retries and keeps only a real workbook; a day it fails falls back to the last copy."""
    URL = "https://elections.ny.gov/certified-november-3-2026-general-election-results"
    LINE = re.compile(r"^(.*?)\s*\(([A-Z]+)\)\s*$")

    @classmethod
    def files_on(cls, day_dir):
        return [day_dir / "general_certified.xlsx", day_dir / "general_certified.headers.json"]

    @classmethod
    def fetch(cls, st):
        last = None
        for i in range(6):
            r = SESSION.get(cls.URL, timeout=120)
            if r.ok and r.content[:2] == b"PK":
                d = raw_dir(f"official/{st}")
                (d / "general_certified.xlsx").write_bytes(r.content)
                (d / "general_certified.headers.json").write_text(json.dumps({"Last-Modified": r.headers.get("Last-Modified"), "url": r.url}))
                return
            last = f"HTTP {r.status_code}, {len(r.content)} bytes"
            time.sleep(10 * (i + 1))
        raise RuntimeError(f"no workbook after 6 tries ({last})")

    @classmethod
    def source(cls, st):
        return "New York State Board of Elections (certified)"

    @classmethod
    def parse(cls, paths, st):
        import openpyxl
        wb = openpyxl.load_workbook(paths[0], read_only=True, data_only=True)
        out = {}
        for name in wb.sheetnames:
            m = re.match(r"^CD (\d+)$", name.strip())
            if not m:
                continue
            rows = list(wb[name].iter_rows(values_only=True))
            head = [str(h or "").strip() for h in rows[1]]
            end = head.index("Total Votes by Party")
            cands, order = {}, []
            for r in rows[2:]:
                label = str(r[0] or "").strip()
                v = sum(int(x or 0) for x in r[1:end])
                ln = cls.LINE.match(label)
                if ln:
                    nm, code = ln.group(1), ln.group(2)
                elif label == "Scattering":
                    nm, code = "Scattering", ""
                else:
                    continue   # Blank, Void, Total Votes by County
                if nm not in cands:
                    cands[nm] = {"votes": 0, "codes": []}
                    order.append(nm)
                cands[nm]["votes"] += v
                cands[nm]["codes"].append(code)
            pick = lambda codes: "DEM" if "DEM" in codes else "REP" if "REP" in codes else (codes[0] if codes else "")
            out[int(m.group(1))] = {"candidates": [{"name": nm, "party": pick(cands[nm]["codes"]), "votes": cands[nm]["votes"],
                                                    "lines": "+".join(c for c in cands[nm]["codes"] if c)} for nm in order],
                                    "reporting": "certified", "complete": True}
        h = json.loads(Path(paths[1]).read_text())
        return {"as_of": h.get("Last-Modified"), "url": "https://elections.ny.gov/election-results", "contests": out, "certified": True}


def files_on(cls, st, day_dir):
    return cls.files_on(day_dir) if hasattr(cls, "files_on") else [day_dir / n for n in cls.files]


def day_dirs(st):
    d = RAW / "official" / st
    return sorted(p for p in d.glob("20??-??-??") if p.is_dir()) if d.exists() else []


def parse_day(cls, st, day_dir):
    paths = files_on(cls, st, day_dir)
    if not paths or not paths[0].exists():
        return None
    return cls.parse(paths, st)


# ---------------- margins ----------------
def race_row(key, res, contest):
    rows = [{"candidate": c["name"], "party_code": party_code(c["party"]), "votes_first": float(c["votes"]),
             "votes_final": float(c["votes"])} for c in contest["candidates"]]
    m, d, r, dname, _ = RM.margins_rcv(rows)
    s = float(sum(x["votes_first"] for x in rows))
    return {"race_key": key, "margin": m, "dside_votes": d, "rep_votes": r, "dside_candidate": dname, "cand_sum": s,
            "d_votes_all": sum(x["votes_first"] for x in rows if x["party_code"] == "D"),
            "r_votes_all": sum(x["votes_first"] for x in rows if x["party_code"] == "R"),
            "as_of": str(contest.get("as_of") or res.get("as_of")), "reporting": contest.get("reporting"),
            "complete": bool(contest.get("complete")), "candidates": json.dumps(contest["candidates"])}


def backfill_history(frozen_keys):
    """Every saved day's official count, per district, into margins_history_house.csv (source 'official'), so an
    official count's settledness is judged on its full history. Days already there are replaced (re-parsing is
    deterministic); today's row is written by settledness() itself."""
    rows = []
    for st, cls in HOUSE.items():
        for dd in day_dirs(st):
            try:
                res = parse_day(cls, st, dd)
            except Exception:  # noqa: BLE001  (a malformed old file just leaves that day out)
                continue
            for k, c in (res or {}).get("contests", {}).items():
                key = f"2026|{st}|H|{k}"
                if key in frozen_keys and c["candidates"] and not runoff(st, c) and (st not in ONLY or k in ONLY[st]):
                    r = race_row(key, res, c)
                    rows.append({"race_key": key, "day": dd.name, "cand_sum": r["cand_sum"], "margin": r["margin"],
                                 "evidence": r["as_of"], "source": "official", "rule": RM.MARGIN_RULE})
    if not rows:
        return
    path = OUT / "margins_history_house.csv"
    hist = pd.read_csv(path, dtype={"evidence": str}) if path.exists() else pd.DataFrame(columns=["race_key", "day", "cand_sum", "margin", "evidence", "source"])
    new = pd.DataFrame(rows)
    idx = ["race_key", "source", "day"]
    hist = pd.concat([hist[~hist.set_index(idx).index.isin(new.set_index(idx).index)], new]).sort_values(idx)
    hist.to_csv(path, index=False)


def merge_into_margins(off):
    """Official numbers replace Wikipedia's rows in margins_house.csv (Wikipedia's margin kept as wiki_margin), then
    each race's settledness is re-judged on its own source."""
    wpath = OUT / "margins_house_wiki.csv"
    if not wpath.exists():
        return
    m = pd.read_csv(wpath)
    m = m[[c for c in m.columns if c not in ("prev_day", "prev_cand_sum", "growth_since_prev", "count_flag", "count_stable",
                                              "held_days", "settled")]].copy()
    m["wiki_margin"] = m.margin.where(m.source.eq("wikipedia"))
    m["complete"] = False
    m["certified"] = False   # a certified official count settles the race on its own (RM.settledness)
    # revision ids come back as floats when some rows (California's) have none: keep them whole, or settledness would
    # read "1384824070.0" as new evidence against the history's "1384824070"
    m["revision"] = pd.Series([int(x) if pd.notna(x) else None for x in pd.to_numeric(m.revision, errors="coerce")], index=m.index, dtype=object)
    for c in ("source", "revision", "page_modified", "snapshot", "caption", "dside_candidate", "issues", "reporting", "box_error"):
        m[c] = m[c].astype(object) if c in m else None
    # rows without a margin (no Republican on the ballot) are taken too: they are never scored, but their count settles,
    # and the national House vote's readiness counts settled districts
    ok = off[off.status == "ok"] if len(off) else off
    for _, o in ok.iterrows():
        i = m.index[m.race_key == o.race_key]
        diff = o.margin_diff_vs_wiki
        issue = "" if not np.isfinite(diff) or abs(diff) <= DIFF_REVIEW else f"official margin differs from Wikipedia by {diff:+.2f}"
        vals = {"source": f"official ({o.source})", "revision": None, "page_modified": o.as_of, "snapshot": o.snapshot,
                "caption": o.url, "reporting": o.reporting, "margin": o.margin, "margin_first_choice": o.margin,
                "dside_votes": o.dside_votes, "rep_votes": o.rep_votes, "dside_candidate": o.dside_candidate,
                "total": o.cand_sum, "cand_sum": o.cand_sum, "n_rounds": 1, "margin_round": 1, "margin_type": "two-party",
                "d_votes_all": o.d_votes_all, "r_votes_all": o.r_votes_all, "complete": bool(o.complete), "issues": issue,
                "certified": o.certified is True or str(o.certified).lower() == "true",
                "box_error": ""}   # the official count replaces the Wikipedia box, and its errors with it
        if len(i):
            m.loc[i, list(vals)] = list(vals.values())
        else:   # no Wikipedia box for this district (an unopposed race Wikipedia lists without a box, say)
            m = pd.concat([m, pd.DataFrame([{"race_key": o.race_key, **vals}])], ignore_index=True)
    # a district the official file says went to a runoff, with no runoff count yet: Wikipedia's box for it is the first
    # round (leading Democrat vs. leading Republican in a field of ten), so it isn't scored either (LA-5, LA-6 were
    # scored that way until 2026-12-15)
    ro = off[off.status.astype(str).str.startswith("no majority")].race_key if len(off) else []
    i = m.index[m.race_key.isin(ro) & m.source.eq("wikipedia")]
    m.loc[i, ["margin", "margin_first_choice"]] = np.nan
    m.loc[i, "issues"] = "first round of a runoff race: not scored"
    m = RM.settledness(m, "house")
    m.to_csv(OUT / "margins_house.csv", index=False)


def main(parse_only=False):
    frozen = pd.read_csv(FINAL / "house_polls_fundamentals.csv")
    keys = set(frozen.race_key)
    wp = OUT / "margins_house_wiki.csv"
    wiki = pd.read_csv(wp).set_index("race_key") if wp.exists() else pd.DataFrame()
    rows = []
    for st, cls in HOUSE.items():
        err = None
        if not parse_only:
            try:
                cls.fetch(st)
            except Exception as e:  # noqa: BLE001  (one state's site failing must not stop the rest)
                err = f"fetch failed: {type(e).__name__}: {str(e)[:160]}"
        # the newest day with the state's House files (a failed fetch today leaves an earlier day's copy in use)
        dd = [d for d in day_dirs(st) if files_on(cls, st, d) and files_on(cls, st, d)[0].exists()]
        res = None
        if not dd:
            err = err or "no saved House file yet"
        else:
            if err or (not parse_only and dd[-1].name != TODAY):
                print(f"  [fallback] {st} House: {err or "no file fetched today"}; using the files saved {dd[-1].name}")
            try:
                res = parse_day(cls, st, dd[-1])
            except Exception as e:  # noqa: BLE001
                err = f"error: {type(e).__name__}: {str(e)[:160]}"
        st_keys = sorted((k for k in keys if k.split("|")[1] == st and (st not in ONLY or int(k.split("|")[3]) in ONLY[st])),
                         key=lambda k: int(k.split("|")[3]))
        for key in st_keys:
            dist = int(key.split("|")[3])
            c = (res or {}).get("contests", {}).get(dist)
            if res is None or c is None or not c["candidates"]:
                rows.append({"race_key": key, "state": st, "status": err or "no contest for this district in the state's file"})
                continue
            if runoff(st, c):
                rows.append({"race_key": key, "state": st, "status": "no majority on November 3: goes to a runoff, not scored from this count"})
                continue
            r = race_row(key, res, c)
            w = wiki.loc[key] if key in wiki.index else None
            wm = float(w["margin"]) if w is not None and pd.notna(w.get("margin")) and w.get("source") == "wikipedia" else np.nan
            snap = files_on(cls, st, dd[-1])[0]
            rows.append({"state": st, "status": "ok", "source": cls.source(st), "url": res.get("url"),
                         "certified": res.get("certified"), "snapshot": snap.relative_to(ROOT).as_posix(), **r,
                         "wiki_margin": wm, "wiki_cand_sum": float(w["cand_sum"]) if w is not None and pd.notna(w.get("cand_sum")) else np.nan,
                         "margin_diff_vs_wiki": (r["margin"] - wm) if np.isfinite(r["margin"]) and np.isfinite(wm) else np.nan})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "official_house.csv", index=False)
    backfill_history(keys)
    merge_into_margins(df)
    ok = df[df.status == "ok"]
    print(f"official House: {len(ok)} of {len(df)} districts in {df.state.nunique()} states")
    for st, g in df.groupby("state", sort=False):
        bad = g[g.status != "ok"]
        print(f"  {st}: {(g.status == 'ok').sum()}/{len(g)} districts" + (f"; {bad.status.iloc[0]}" if len(bad) else ""))
    big = ok[ok.margin_diff_vs_wiki.abs() > DIFF_REVIEW]
    for _, r in big.iterrows():
        print(f"  [review] {r.race_key}: official {r.margin:+.2f} vs Wikipedia {r.wiki_margin:+.2f} "
              f"({r.cand_sum:,.0f} vs {r.wiki_cand_sum:,.0f} votes)")
    return df


if __name__ == "__main__":
    main(parse_only="parse" in sys.argv[1:])
