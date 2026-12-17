"""FiveThirtyEight's presidential endorsement trackers (PP-13; PRIMARIES.md section 7), raw copies only.

Every distinct Internet Archive capture of each tracker's data, script and page is saved, not only the last: the
trackers show endorsements as they stood on the day of capture, so earlier captures are the only record of an
endorsement later switched, or dropped when the endorser left office (section 7, questions about dating).

    2016  projects.fivethirtyeight.com/2016-endorsement-primary/          page and js/bundle.js (data built in;
          2016 D and R, and 1980-2012 as dated weighted points)
    2020  projects.fivethirtyeight.com/endorsements-2020-data/endorsements-2020.csv, and the tracker's
          endorsements.json, page and js/bundle.js under 2020-endorsements/democratic-primary/
    2024  projects.fivethirtyeight.com/2024-election-endorsements/         endorsements.json, candidates.json, page
          and js/bundle.js; endorsements-2024-data/endorsements-2024.csv
    the methodology pages for 2020 and 2024 (latest capture)

Files land in data/raw/538_wayback/<date>/endorsements/<group>/<timestamp>_<digest prefix><ext>, with manifest.json beside the
groups (URL, capture timestamp, archive digest, bytes, sha256). A capture that comes back empty or as the archive's
"Temporarily Offline" page is not saved and is listed in failed.json; rerunning on the same day fetches only what
is missing. Nothing here parses an endorsement.

The June 30 file (endorsements-june-30.csv, FiveThirtyEight's GitHub repository, CC BY 4.0) is saved to
data/raw/538_github/<date>/.

    python -m src.collect.endorsements_538             fetch
    python -m src.collect.endorsements_538 --served    record the capture each saved file really came from
"""
import hashlib
import json
import re
import sys
import time

from src.collect.common import RAW, SESSION, TODAY, fetch

HOST = "projects.fivethirtyeight.com/"
TARGETS = [   # group, url, match type, extension
    ("2016_page", HOST + "2016-endorsement-primary/", "exact", ".html"),
    ("2016_bundle", HOST + "2016-endorsement-primary/js/bundle.js", "prefix", ".js"),
    ("2020_csv", HOST + "endorsements-2020-data/endorsements-2020.csv", "exact", ".csv"),
    ("2020_json", HOST + "2020-endorsements/democratic-primary/endorsements.json", "exact", ".json"),
    ("2020_page", HOST + "2020-endorsements/democratic-primary/", "exact", ".html"),
    ("2020_bundle", HOST + "2020-endorsements/democratic-primary/js/bundle.js", "prefix", ".js"),
    ("2024_json", HOST + "2024-election-endorsements/endorsements.json", "exact", ".json"),
    ("2024_candidates", HOST + "2024-election-endorsements/candidates.json", "exact", ".json"),
    ("2024_csv", HOST + "endorsements-2024-data/endorsements-2024.csv", "exact", ".csv"),
    ("2024_page", HOST + "2024-election-endorsements/", "exact", ".html"),
    ("2024_bundle", HOST + "2024-election-endorsements/js/bundle.js", "prefix", ".js"),
]
LATEST_ONLY = [
    ("method_2024", "fivethirtyeight.com/methodology/how-our-presidential-endorsement-tracker-works/", ".html"),
    ("method_2020", "fivethirtyeight.com/methodology/how-our-presidential-endorsement-tracker-worked/", ".html"),
]
JUNE30 = "https://raw.githubusercontent.com/fivethirtyeight/data/master/endorsements-june-30/endorsements-june-30.csv"
OFFLINE = b"Internet Archive: Temporarily Offline"


def cdx(url, match):
    """Every 200 capture of url, one per archive digest (the earliest), oldest first."""
    for attempt in range(6):
        try:
            r = SESSION.get("https://web.archive.org/cdx/search/cdx", timeout=300,
                            params={"url": url, "matchType": match, "filter": "statuscode:200",
                                    "fl": "timestamp,original,digest", "output": "json"})
            if r.status_code == 200 and r.text.lstrip().startswith("["):
                rows = r.json()[1:]
                break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(20 * (attempt + 1))
    else:
        raise RuntimeError(f"CDX failed for {url}")
    seen, out = set(), []
    for ts, orig, dig in sorted(rows):
        if match == "prefix" and not orig.split("?")[0].endswith(url.rsplit("/", 1)[-1]):
            continue
        if dig not in seen:
            seen.add(dig)
            out.append({"timestamp": ts, "original": orig, "digest": dig})
    return out


def get(url):
    for attempt in range(5):
        try:
            r = SESSION.get(url, timeout=180)
            if r.status_code == 200 and r.content and OFFLINE not in r.content[:2000]:
                return r.content
        except Exception:  # noqa: BLE001
            pass
        time.sleep(10 * (attempt + 1))
    return None


def served(base=None):
    """The archive answers a request for a capture it cannot serve with a redirect to the nearest one, which the
    fetch followed. Record, for every saved file, the capture actually served (`served_timestamp`): the requested
    one, or the one the redirect named. Run after main(); rerunning checks only files not yet checked."""
    base = base or sorted((RAW / "538_wayback").glob("*/endorsements/manifest.json"))[-1].parent
    mf = base / "manifest.json"
    manifest = json.loads(mf.read_text())
    for i, (name, v) in enumerate(sorted(manifest.items())):
        if "served_timestamp" in v:
            continue
        for attempt in range(5):
            try:
                r = SESSION.get(v["url"], timeout=120, allow_redirects=False, stream=True)
                r.close()
                if r.status_code in (301, 302):
                    m = re.search(r"/web/(\d{14})id_/", r.headers.get("location", ""))
                    if m:
                        v["served_timestamp"] = m.group(1)
                        break
                elif r.status_code == 200:
                    v["served_timestamp"] = v["timestamp"]
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(10 * (attempt + 1))
        if i % 25 == 0:
            mf.write_text(json.dumps(manifest, indent=1, sort_keys=True))
            print(f"  {i + 1} of {len(manifest)}", flush=True)
        time.sleep(1)
    mf.write_text(json.dumps(manifest, indent=1, sort_keys=True))
    moved = sum(1 for v in manifest.values() if v.get("served_timestamp") not in (None, v["timestamp"]))
    print(f"checked {sum(1 for v in manifest.values() if 'served_timestamp' in v)} of {len(manifest)}; "
          f"{moved} served from another capture", flush=True)


def main():
    base = RAW / "538_wayback" / TODAY / "endorsements"
    base.mkdir(parents=True, exist_ok=True)
    mf, ff = base / "manifest.json", base / "failed.json"
    manifest = json.loads(mf.read_text()) if mf.exists() else {}
    failed = {}
    jobs = []
    for group, url, match, ext in TARGETS:
        caps = cdx(url, match)
        print(f"{group}: {len(caps)} distinct captures")
        jobs += [(group, c, ext) for c in caps]
    for group, url, ext in LATEST_ONLY:
        caps = cdx(url, "exact")
        if caps:
            jobs.append((group, caps[-1], ext))
    for i, (group, c, ext) in enumerate(jobs):
        name = f"{group}/{c['timestamp']}_{c['digest'][:8]}{ext}"
        if name in manifest and (base / name).exists():
            continue
        src = f"https://web.archive.org/web/{c['timestamp']}id_/{c['original']}"
        body = get(src)
        if body is None:
            failed[name] = src
            continue
        (base / group).mkdir(exist_ok=True)
        (base / name).write_bytes(body)
        manifest[name] = {"url": src, "timestamp": c["timestamp"], "original": c["original"], "digest": c["digest"],
                          "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        if i % 20 == 0:
            mf.write_text(json.dumps(manifest, indent=1, sort_keys=True))
            print(f"  {i + 1} of {len(jobs)}")
        time.sleep(1)
    mf.write_text(json.dumps(manifest, indent=1, sort_keys=True))
    ff.write_text(json.dumps(failed, indent=1, sort_keys=True))
    fetch("538_github", "endorsements-june-30.csv", JUNE30)
    print(f"saved {len(manifest)}, failed {len(failed)} -> {base}")


if __name__ == "__main__":
    served() if sys.argv[1:] == ["--served"] else main()
