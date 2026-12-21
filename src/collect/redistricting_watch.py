"""Watch for changes to the states' congressional maps before 2028 (OP-6; SPECIALS.md, section 6).

Two sources, checked weekly:
  - Wikipedia's "2025–2026 United States redistricting" page: each state's own section (its text with the references
    taken out), the group of sections it sits in ("Finalized redistricting plans", ...), and what the page says of
    the state outside that section (every paragraph line and table row that names it);
  - Wikipedia's "2028 United States House of Representatives elections" page, its section "Mid-decade redistricting
    changes" alone: each state's row in the section's table, the row's status ("Pending legislative action", ...) as
    its group, and what the rest of the section says of the state. Until December 15, 2026 this was a page of its
    own, "2027–2028 United States redistricting", which Wikipedia's editors then took down (its columns keep the
    prefix w2728);
  - All About Redistricting (Loyola Law School): the time each state's page was last modified. Only the times and
    the links are kept, never its text: the site states no licence for reuse.

The watch file, data/interim/redistricting_watch.csv, has one row per state. A person owns three columns:
  status   2026_lines (nothing has changed), in_doubt (a new plan has passed but is not in effect, or a court has
           struck the map down or ordered a redraw, stayed or on appeal included), new_lines (a different map is in
           force for the next election). "In force" is the map the next election would be held under today.
  changed, note   the date of the last change of status, and why.
The job owns the rest (what it last saw at each source) and never sets a status (rule 4). A trip (rule 3) is any
change to what it saw for a state: a section added, removed, reworded or moved to another group, a change in what
the page says of it elsewhere, or a newer time at All About Redistricting. The changes, with the sentences added on Wikipedia, go to ci_out/redistricting_watch.md,
and the weekly job opens a pull request with them; whoever merges it sets the status.

A source that fails to load or parse raises, so the run fails instead of writing an empty list (rule 7).
The House lean lookup (src/model/single_race.py, lookup_lean2) reads `status`: it refuses a state on new_lines until
a rebuilt lean is in the repo, and warns for one in_doubt (rule 6). This script never rebuilds lean.

Run:  python src/collect/redistricting_watch.py            (writes the watch file and ci_out/redistricting_watch.md)
      python src/collect/redistricting_watch.py --dry-run  (prints the changes, writes nothing but the raw copies)
      python src/collect/redistricting_watch.py replay     (rule 8: the same reading over past revisions of the
                                                            2025–2026 page, a week apart: every plan that passed
                                                            must be flagged within two weeks; writes nothing)
"""
import datetime as dt
import difflib
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW, ROOT, SESSION, TODAY, fetch  # noqa: E402
from wiki import STATE_ABBR  # noqa: E402

OUT = ROOT / "data/interim/redistricting_watch.csv"
CI = ROOT / "ci_out"
SOURCE = "redistricting_watch"
WIKI_API = "https://en.wikipedia.org/w/api.php"
PAGES = {"w2728": "2028 United States House of Representatives elections", "w2526": "2025–2026 United States redistricting"}
SECTION = {"w2728": "Mid-decade redistricting changes"}                  # read this level-2 section only, by table row
LLS_API = "https://redistricting.lls.edu/wp-json/wp/v2/state?per_page=100&_fields=slug,modified,link"
STATES = [s for s in STATE_ABBR if s != "District of Columbia"]
STATUSES = ("2026_lines", "in_doubt", "new_lines")
OWNED = ["status", "changed", "note"]                                   # a person's columns
SEEN = [f"{p}_{c}" for p in PAGES for c in ("group", "hash", "also")] + ["lls_modified"]   # the job's
COLS = ["state", "name"] + OWNED + SEEN + ["lls_link"]
# The states whose plans passed in 2025 and 2026 (PLAN.md; the 2025–2026 page's "Finalized redistricting plans").
# The replay must flag every one (rule 8).
ENACTED = {"Texas": "2025-08-29", "Missouri": "2025-09-28", "North Carolina": "2025-10-22", "Ohio": "2025-10-31",
           "California": "2025-11-04", "Utah": "2025-11-10", "Virginia": "2026-04-21", "Florida": "2026-05-04",
           "Tennessee": "2026-05-07", "Louisiana": "2026-05-29", "Alabama": "2026-06-02"}   # that page's own table
PASSED_2526 = list(ENACTED)


def prose(wikitext):
    """A section's text with references and comments taken out and spaces collapsed, so an edit to a citation
    alone does not trip the check."""
    t = re.sub(r"<!--.*?-->", "", wikitext, flags=re.S)
    t = re.sub(r"<ref\b[^>/]*/>", "", t)
    t = re.sub(r"<ref\b[^>]*>.*?</ref>", "", t, flags=re.S)
    return re.sub(r"\s+", " ", t).strip()


def state_sections(wikitext):
    """{state: (group, text)}: every section headed by a state's name, with the level-2 section it sits under.
    A state's section runs to the next heading of its own level or higher, sub-sections included. A state with
    several sections on a page keeps them all, joined in page order, under its first group."""
    out, group = {}, ""
    state, level, state_group, buf = None, 0, "", []

    def close():
        if state:
            g, t = out.get(state, (state_group, ""))
            out[state] = (g, (t + " " + prose("\n".join(buf))).strip())

    for line in wikitext.split("\n"):
        m = re.match(r"^(={2,6})\s*(.*?)\s*\1\s*$", line)
        if not m:
            buf.append(line)
            continue
        lv, head = len(m.group(1)), re.sub(r"'{2,}|\[\[|\]\]", "", m.group(2)).strip()
        if state and lv <= level:
            close()
            state, buf = None, []
        if lv == 2:
            group = head
        if state:
            buf.append(line)                                             # a sub-heading inside a state's section
        elif head in STATES:
            state, level, state_group, buf = head, lv, group, []
    close()
    return out


def section_text(wikitext, heading):
    """One level-2 section's wikitext, or None if the page has no such section."""
    m = re.search(rf"^==\s*{re.escape(heading)}\s*==\s*$(.*?)(?=^==[^=]|\Z)", wikitext, flags=re.S | re.M)
    return m.group(1) if m else None


def row_state(row):
    """The state a table row is about: the one its first cell, a row header, links to or names."""
    if not row or not row[0].startswith("!"):
        return None
    head = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]", r"\1", prose(row[0]))
    head = head.lstrip("!").split("|")[-1].strip()
    return head if head in STATES else None


def cell_text(cell):
    """What a table cell shows: its attributes, links and templates reduced to their last part."""
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]", r"\1", prose(cell).lstrip("|"))
    while re.search(r"\{\{[^{}]*\}\}", t):
        t = re.sub(r"\{\{([^{}]*)\}\}", lambda m: m.group(1).split("|")[-1], t)
    return re.sub(r"^\s*(?:[\w-]+\s*=\s*(?:\"[^\"]*\"|\S+)\s*)+\|?", "", t).strip()


def state_rows(wikitext):
    """{state: (status, text)}: every table row headed by a state's name, with its second cell as the status."""
    out, row, in_table = {}, [], False
    for line in wikitext.split("\n"):
        s = line.strip()
        if s.startswith("{|"):
            in_table, row = True, []
        elif in_table and (s.startswith("|-") or s.startswith("|}")):
            state = row_state(row)
            if state:
                out[state] = (cell_text(row[1]) if len(row) > 1 else "", prose(" ".join(row)))
            row, in_table = [], not s.startswith("|}")
        elif in_table and s:
            row.append(s)
    return out


def name_pattern(state):
    """The state's name as a whole word; not Virginia in West Virginia, nor Washington, D.C."""
    core = r"\b" + re.escape(state) + r"\b"
    if state == "Virginia":
        core = r"(?<!West )" + core
    if state == "Washington":
        core += r"(?!,? D\.?C)"
    return re.compile(core)


NAMES = {s: name_pattern(s) for s in STATES}


def mentions(wikitext, own_rows=False):
    """{state: text}: what the page says of a state outside the state's own section: every paragraph line and every
    whole table row that names it, in page order. A state can pass a plan and for months appear only in the page's
    table of passed plans (Ohio did, from October 2025 to May 2026), so its own section is not enough. With own_rows, a
    table row headed by a state counts as that state's own entry, not as a mention (state_rows reads it)."""
    units, owner, level, row, in_table = [], None, 0, [], False
    for line in wikitext.split("\n"):
        m = re.match(r"^(={2,6})\s*(.*?)\s*\1\s*$", line)
        if m:
            lv, head = len(m.group(1)), re.sub(r"'{2,}|\[\[|\]\]", "", m.group(2)).strip()
            if owner and lv <= level:
                owner = None
            if not owner and head in STATES:
                owner, level = head, lv
            continue
        s = line.strip()
        if s.startswith("{|"):
            in_table, row = True, []
        elif in_table and (s.startswith("|-") or s.startswith("|}")):
            if row:
                units.append(((row_state(row) if own_rows else None) or owner, " ".join(row)))
            row, in_table = [], not s.startswith("|}")
        elif in_table:
            row.append(s)
        elif s:
            units.append((owner, s))
    out = {}
    for owner, text in units:
        t = prose(text)
        for s, pat in NAMES.items():
            if s != owner and pat.search(t):
                out[s] = (out.get(s, "") + " ¶ " + t).strip(" ¶")
    return out


def digest(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12] if text else ""


def wiki_page(key):
    """The page's current wikitext and revision, saved to the raw folder."""
    title = PAGES[key]
    path = fetch(SOURCE, f"{key}.json", WIKI_API, skip_existing=False,
                 params={"action": "parse", "page": title, "prop": "wikitext|revid", "format": "json", "formatversion": 2})
    d = json.loads(path.read_text(encoding="utf-8"))
    if "parse" not in d:
        raise RuntimeError(f"Wikipedia gave no page for {title!r}: {str(d)[:200]}")
    text, part = d["parse"]["wikitext"], SECTION.get(key)
    moved = re.match(r"\s*#REDIRECT\s*\[\[(.*?)\]\]", text, flags=re.I)
    if moved:
        raise RuntimeError(f"{title!r} is now a redirect to {moved.group(1)!r}: find where its content went and set PAGES")
    if part:
        text = section_text(text, part)
        if text is None:
            raise RuntimeError(f"{title!r} has no section {part!r}: the page's layout has changed")
    secs = state_rows(text) if part else state_sections(text)
    if not secs:
        raise RuntimeError(f"no states found on {title!r}: the page's layout has changed")
    return secs, mentions(text, own_rows=bool(part)), d["parse"]["revid"]


def lls_states():
    """{state: (modified, link)} from All About Redistricting. The request asks for these three fields only."""
    path = fetch(SOURCE, "lls_states.json", LLS_API, skip_existing=False)
    rows = json.loads(path.read_text(encoding="utf-8"))
    by_slug = {r["slug"]: r for r in rows}
    out = {}
    for s in STATES:
        r = by_slug.get(s.lower().replace(" ", "-"))
        if r:
            out[s] = (r["modified"], r["link"])
    if len(out) < 45:
        raise RuntimeError(f"All About Redistricting listed {len(out)} of 50 states: the list's layout has changed")
    return out


def previous_sections():
    """The sections saved by the last run before today, for showing what was added: {page: {state: text}}."""
    days = sorted(p.name for p in (RAW / SOURCE).glob("*") if p.is_dir() and p.name < TODAY and (p / "sections.json").exists())
    return json.loads((RAW / SOURCE / days[-1] / "sections.json").read_text(encoding="utf-8")) if days else {}


def added(old, new, limit=3, width=320):
    """The sentences in `new` that are not in `old`, the first few, shortened."""
    split = lambda t: [s.strip() for s in re.split(r"(?<=[.!?])\s+", t) if s.strip()]
    a, b = split(old), split(new)
    plus = [s for s in difflib.ndiff(a, b) if s.startswith("+ ")]
    return [s[2:][:width] + ("…" if len(s) - 2 > width else "") for s in plus[:limit]] + \
           ([f"(and {len(plus) - limit} more)"] if len(plus) > limit else [])


def build():
    """What the sources show now: a frame of the job's columns by state, the sections' text, and the revisions."""
    pages, also, revs = {}, {}, {}
    for key in PAGES:
        pages[key], also[key], revs[key] = wiki_page(key)
    lls = lls_states()
    rows = []
    for s in STATES:
        r = {"state": STATE_ABBR[s], "name": s}
        for key in PAGES:
            g, t = pages[key].get(s, ("", ""))
            r[f"{key}_group"], r[f"{key}_hash"] = g, digest(t)
            r[f"{key}_also"] = digest(also[key].get(s, ""))
        r["lls_modified"], r["lls_link"] = lls.get(s, ("", ""))
        rows.append(r)
    texts = {key: {s: t for s, (g, t) in pages[key].items()} for key in PAGES}
    texts.update({f"{key}_also": also[key] for key in PAGES})
    return pd.DataFrame(rows), texts, revs


def changes(old, new, texts, before):
    """One entry per state whose seen columns changed: what changed, and on Wikipedia the sentences added."""
    out = []
    o = old.set_index("state") if len(old) else None
    for r in new.itertuples(index=False):
        if o is None or r.state not in o.index:
            continue
        p, what = o.loc[r.state], []
        for key, title in PAGES.items():
            g0, h0, g1, h1 = p[f"{key}_group"], p[f"{key}_hash"], getattr(r, f"{key}_group"), getattr(r, f"{key}_hash")
            years = title.split(" ")[0]
            a0, a1 = p[f"{key}_also"], getattr(r, f"{key}_also")
            if a0 != a1:
                what.append(f"what the {years} page says of it outside its own section changed" if a0 and a1 else
                            f"the {years} page now names it outside its own section" if a1 else
                            f"the {years} page no longer names it outside its own section")
                what += [f"  - > {x}" for x in added(before.get(f"{key}_also", {}).get(r.name, "").replace(" ¶ ", ". "),
                                                       texts[f"{key}_also"].get(r.name, "").replace(" ¶ ", ". "))]
            if h0 == h1 and g0 == g1:
                continue
            if not h0:
                what.append(f"new section on the {years} page, under “{g1}”")
            elif not h1:
                what.append(f"its section is gone from the {years} page (it was under “{g0}”)")
            elif g0 != g1:
                what.append(f"moved on the {years} page from “{g0}” to “{g1}”")
            else:
                what.append(f"its section on the {years} page changed (under “{g1}”)")
            if h1:
                what += [f"  - > {s}" for s in added(before.get(key, {}).get(r.name, ""), texts[key].get(r.name, ""))]
        if p["lls_modified"] != r.lls_modified:
            what.append(f"All About Redistricting's page was modified {r.lls_modified[:10]} (was {p['lls_modified'][:10] or 'not seen'}): {r.lls_link}")
        if what:
            out.append((r.name, p["status"], what))
    return out


def main(dry=False):
    new, texts, revs = build()
    seed = not OUT.exists()
    old = pd.DataFrame(columns=COLS) if seed else pd.read_csv(OUT, dtype=str, keep_default_na=False)
    bad = set(old["status"]) - set(STATUSES) if len(old) else set()
    if bad:
        raise RuntimeError(f"{OUT.name}: unknown status {sorted(bad)}; use one of {STATUSES}")
    owned = old.set_index("state")[OWNED] if len(old) else None
    for c, blank in zip(OWNED, ("2026_lines", "", "")):                 # a person's columns are carried over untouched
        new[c] = [owned.loc[s, c] if owned is not None and s in owned.index else blank for s in new["state"]]
    new = new[COLS]
    before = previous_sections()
    (RAW / SOURCE / TODAY / "sections.json").write_text(json.dumps(texts, ensure_ascii=False, indent=1), encoding="utf-8")
    found = changes(old, new, texts, before)
    head = (f"Redistricting watch, {TODAY}: Wikipedia revisions " +
            ", ".join(f"{PAGES[k].split(' ')[0]} page {r}" for k, r in revs.items()) + "; All About Redistricting's state list.")
    lines = [head, ""]
    if seed:
        on = {k: sorted(texts[k]) for k in PAGES}
        lines += ["First run: every state starts on its 2026 lines. States with a section today, for a person to read:", ""]
        lines += [f"- {PAGES[k].split(' ')[0]} page: " + ", ".join(
            f"{s} ({new.loc[new['name'] == s, f'{k}_group'].iloc[0]})" for s in on[k]) for k in PAGES]
    elif found:
        lines += ["**Changed since the last check.** Read each one and set `status` in the watch file before merging "
                  "(2026_lines, in_doubt or new_lines; SPECIALS.md, section 6).", ""]
        for name, status, what in found:
            lines.append(f"- **{name}** (status now `{status}`): {what[0]}")
            lines += [("  " + w if not w.startswith("  ") else w) for w in what[1:]]
    else:
        lines.append("No changes since the last check.")
    flagged = new[new["status"] != "2026_lines"]
    if len(flagged):
        lines += ["", "**Not on their 2026 lines:** " + ", ".join(f"{r.name} ({r.status})" for r in flagged.itertuples())]
    text = "\n".join(lines) + "\n"
    print(text)
    if dry:
        return
    new.to_csv(OUT, index=False, lineterminator="\n")
    CI.mkdir(exist_ok=True)
    (CI / "redistricting_watch.md").write_text(text, encoding="utf-8")
    (CI / "redistricting_watch_changed").write_text("yes" if (found or seed) else "no", encoding="utf-8")


def replay(step_days=7):
    """Rule 8. Reads the 2025–2026 page as it stood every `step_days` days and reports, for each state whose plan
    passed, the first date on or after the plan's enactment at which the check would have tripped for it. Fails if
    any of them took more than two steps. Nothing is saved."""
    title = PAGES["w2526"]
    revs, cont = [], {}
    while True:
        d = SESSION.get(WIKI_API, timeout=120, params={
            "action": "query", "prop": "revisions", "titles": title, "rvprop": "ids|timestamp", "rvlimit": 500,
            "rvdir": "newer", "format": "json", "formatversion": 2, **cont}).json()
        revs += d["query"]["pages"][0]["revisions"]
        if "continue" not in d:
            break
        cont = d["continue"]
    picked, last = [], None
    for r in revs:                                                       # the last revision of each step
        day = dt.date.fromisoformat(r["timestamp"][:10])
        if last is None or (day - last).days >= step_days:
            picked.append(r)
            last = day
    if picked[-1]["revid"] != revs[-1]["revid"]:
        picked.append(revs[-1])
    print(f"{title}: {len(revs)} revisions from {revs[0]['timestamp'][:10]} to {revs[-1]['timestamp'][:10]}; "
          f"reading {len(picked)}, about {step_days} days apart")
    trips, prev, steps, tripped_steps = {}, None, 0, 0
    for r in picked:
        for attempt in range(4):                                         # a pause between reads; an error reply is retried
            time.sleep(1 + 5 * attempt)
            d = SESSION.get(WIKI_API, timeout=120, params={"action": "parse", "oldid": r["revid"], "prop": "wikitext",
                                                           "format": "json", "formatversion": 2}).json()
            if "parse" in d or d.get("error", {}).get("code") == "permissiondenied":
                break
        else:
            raise RuntimeError(f"revision {r['revid']} would not load: {str(d)[:200]}")
        if "parse" not in d:                                             # a revision whose text Wikipedia has removed
            print(f"  skipped {r['timestamp'][:10]} (revision {r['revid']}: its text has been removed)")
            continue
        wt = d["parse"]["wikitext"]
        seen = {s: (g, digest(t), "") for s, (g, t) in state_sections(wt).items()}
        for s, t in mentions(wt).items():
            seen[s] = seen.get(s, ("", "", ""))[:2] + (digest(t),)
        day = r["timestamp"][:10]
        if prev is not None:
            moved = [s for s in set(seen) | set(prev) if seen.get(s) != prev.get(s)]
            for s in moved:
                trips.setdefault(s, []).append(day)
            steps += 1
            tripped_steps += bool(moved)
        prev = seen
    created = revs[0]["timestamp"][:10]
    print(f"\n{'state':16}{'enacted':12}{'first flag on or after':24}{'days'}")
    late = []
    for s in PASSED_2526:
        start = max(ENACTED[s], created)                                 # a plan older than the page: from its first week
        hit = next((x for x in trips.get(s, []) if x >= start), None)
        lag = (dt.date.fromisoformat(hit) - dt.date.fromisoformat(start)).days if hit else None
        print(f"{s:16}{ENACTED[s]:12}{hit or 'never':24}{'' if lag is None else lag}")
        if lag is None or lag > 2 * step_days:
            late.append(s)
    others = sorted(set(trips) - set(PASSED_2526))
    print(f"\nalso flagged at some point (no plan passed): {len(others)} states")
    print(f"{tripped_steps} of {steps} weekly steps had a change for some state")
    if late:
        raise SystemExit(f"FAIL: not flagged within {2 * step_days} days of the plan's enactment: {', '.join(late)}")
    print(f"\nPASS: all {len(PASSED_2526)} states were flagged within {2 * step_days} days of their plan's enactment")


if __name__ == "__main__":
    if sys.argv[1:2] == ["replay"]:
        replay()
    else:
        main(dry="--dry-run" in sys.argv)
