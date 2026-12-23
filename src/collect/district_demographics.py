"""Demographics of every congressional district on the lines each House election used, 2006 to 2026 (work plan card DA-4).

This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau.

  survey     the American Community Survey's one-year tables by district, 2005 to 2025 (none for 2020), each year on the
             lines of a Congress that the table names
  small      the nine states that drew new lines for 2026, built from the 2020-24 five-year tables for block groups and
             tracts and the Bureau's block file for the 120th Congress, since no survey table is on those lines yet
  build      data/interim/district_demographics_by_year.csv   every survey year, as published
             data/interim/house_district_demographics.csv     one row per district and House election
  check      data/checks/district_demographics_check.json

Which survey year an election uses follows DA-11's rule: the year before the election, the latest one published before
its final forecast. The exception is a state whose lines were new at that election. The year before is then on the old
lines, so the election's own year is used, which was published only after the vote. See OWN_YEAR.

What a reader should know:
- 2026 uses the 2020-24 five-year tables in every state, so that all 435 districts are measured the same way.
- A district cut out of small areas is an estimate. A block group or tract that a line splits is shared out by the 2020
  census population of its blocks. `check` builds the 2024 lines the same way and compares them with published tables.
- North Carolina's 2020 lines are in no survey table (2019 and 2021 are both on the 2018 lines). Its 13 districts are
  built from the 2015-19 five-year tables and the General Assembly's published map of the plan, with each 2010 census
  block placed by its internal point, then moved by the state's gap between the 2019 one-year and five-year figures, so
  that they sit on the same footing as the other states.
- Race shares come from the collapsed table (C03002), because the full one is suppressed in up to ten districts a year.
- Citizens of voting age by ethnicity are suppressed where the group is small. Those cells are left blank.
- The survey left out dormitories, prisons and nursing homes in 2005. From 2021 its race question changed.
- Rural share is a census figure: the 2010 census for elections to 2020 and the 2020 census, with its new definition of
  urban, from 2022.

Run:  python src/collect/district_demographics.py [survey|small|build|check|all]
      Files already held are not fetched again. Small-area and block files stay in data/raw/census_small/ (gitignored).
"""
import json
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import census_demographics as C  # noqa: E402
from common import RAW, SESSION, env_key  # noqa: E402

YEARS = [y for y in range(2005, 2026) if y != 2020]
ELECTIONS = list(range(2006, 2027, 2))
TABLES = {"education": "B15002", "education_white": "B15002H", "race": "C03002", "age": "B01001", "income": "B19013",
          "citizens": "B05003", "citizens_white": "B05003H", "citizens_latino": "B05003I"}
FIVE = {**TABLES, "education_white": "C15002H", "race": "B03002"}      # the five-year set has only these forms
FIVE_YEAR = 2024

# states whose lines were new at an election: that election's own survey year, on the new lines. "all" after a census.
OWN_YEAR = {2006: ("GA", "TX"), 2012: "all", 2016: ("FL", "NC", "VA"), 2018: ("PA",), 2022: "all",
            2024: ("AL", "GA", "LA", "NC", "NY")}
OWN_SURVEY = {2006: 2007}                                  # the 2006 table is still on the 109th Congress's lines
# the General Assembly's own layer of the plan used in 2020 only (Session Law 2019-249), marked "117th"
NC_PLAN = ("https://services5.arcgis.com/gRcZqepTaRC6tVZL/arcgis/rest/services/NCGA_Congress_2019/FeatureServer/0/query"
           "?where=1%3D1&outFields=District,Congress&returnGeometry=true&outSR=4269&f=json")
NC_2010 = "https://www2.census.gov/census_2010/01-Redistricting_File--PL_94-171/North_Carolina/nc2010.pl.zip"
REDRAWN_2026 = {"AL": "01", "CA": "06", "FL": "12", "LA": "22", "NC": "37", "OH": "39", "TN": "47", "TX": "48", "UT": "49"}

RURAL = {111: ("2010/dec/sf1", "P002001", "P002005"), 113: ("2010/dec/cd113", "P002001", "P002005"),
         115: ("2010/dec/cd115", "P002001", "P002005"), 116: ("2010/dec/cd116", "P002001", "P002005"),
         118: ("2020/dec/cd118", "P2_001N", "P2_003N"), 119: ("2020/dec/cd119", "P2_001N", "P2_003N")}
RURAL_FOR = {2006: 111, 2008: 111, 2010: 111, 2012: 113, 2014: 113, 2016: 115, 2018: 116, 2020: 116, 2022: 118, 2024: 119}

BEF = "https://www2.census.gov/programs-surveys/decennial/rdo/mapping-files/"
BLOCK_FILES = {120: BEF + "2027/120-congressional-district-befs/cd120.zip", 119: BEF + "2025/119-congressional-district-befs/cd119.zip"}
SMALL = RAW / "census_small"
# small-area table -> (level, block population its split areas are shared out by)
SMALL_TABLES = {"B15002": ("bg", "adults"), "C15002H": ("tract", "white_adults"), "B03002": ("bg", "people"), "B01001": ("bg", "people"),
                "B19001": ("bg", "adults"), "B05003": ("tract", "adults"), "B05003H": ("tract", "white_adults"),
                "B05003I": ("tract", "latino_adults")}
BLOCK_VARS = {"P1_001N": "people", "P3_001N": "adults", "P4_002N": "latino_adults", "P4_005N": "white_adults"}
NC_BLOCK_VARS = {"P001001": "people", "P003001": "adults", "P004002": "latino_adults", "P004005": "white_adults"}

SHARES = ["degree_share", "white_degree_share", "white_no_degree_share", "white_share", "black_share", "latino_share", "asian_share",
          "age_18_29_share", "age_65_plus_share"]
CITIZEN = ["white_citizen_share", "latino_citizen_share"]
COUNTS = ["population", "adults_25_plus", "citizens_18_plus", "median_household_income"]


# ---------------------------------------------------------------- fetching
def need_key():
    key = env_key("census_bureau_api_key")
    if not key:
        raise SystemExit("set census_bureau_api_key in .env (free, from api.census.gov/data/key_signup.html)")
    return key


def fetch_survey():
    key = need_key()
    for y in YEARS:
        for t in TABLES.values():
            C.fetch_table_cd(f"{y}/acs/acs1", t, f"acs1_{y}", key)
    for y in (2019, FIVE_YEAR):
        for t in FIVE.values():
            C.fetch_table_cd(f"{y}/acs/acs5", t, f"acs5_{y}", key)
    for cd, (dataset, tot, rur) in RURAL.items():
        name = f"rural_cd{cd}.json"
        if not C.held(name):
            js, url = C.call(dataset, f"get=NAME,{tot},{rur}" + C.CD_GEO, key)
            C._save(name, (json.dumps(js) + "\n").encode("utf-8"), url)


def small_file(name: str, url: str, get):
    """A cached download that stays out of git; the manifest beside it is committed."""
    import datetime as dt
    import hashlib
    f = SMALL / name
    if not f.exists():
        SMALL.mkdir(parents=True, exist_ok=True)
        b = get()
        f.write_bytes(b)
        mf = SMALL / "manifest.json"
        m = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
        m[name] = {"url": url, "retrieved": dt.datetime.now().isoformat(timespec="seconds"), "bytes": len(b),
                   "sha256": hashlib.sha256(b).hexdigest()}
        mf.write_text(json.dumps(m, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("fetched", name, len(b), flush=True)
    return f


def fetch_small():
    key = need_key()

    def table(dataset, query):
        js, _ = C.call(dataset, query, key)
        return pd.DataFrame(js[1:], columns=js[0]).to_csv(index=False, lineterminator="\n").encode("utf-8")

    def download(url):
        r = SESSION.get(url, timeout=600)
        r.raise_for_status()
        assert r.content[:2] == b"PK", url
        return r.content

    for cd, url in BLOCK_FILES.items():
        small_file(f"cd{cd}.zip", url, lambda url=url: download(url))
    def small_tables(st, fips, year, tag):
        for t, (level, _) in SMALL_TABLES.items():
            name = f"acs5_{year}_{t}_labels.json"
            if not C.held(name):
                js, url = C.call(f"{year}/acs/acs5/groups/{t}.json")
                slim = {k: {"label": v["label"]} for k, v in js["variables"].items() if "label" in v}
                C._save(name, (json.dumps(slim, indent=1, sort_keys=True) + "\n").encode("utf-8"), url)
            names = list(C.cells(labels(t, year), t))
            geo = "for=block%20group:*&in=state:{}%20county:*%20tract:*" if level == "bg" else "for=tract:*&in=state:{}"
            for i in range(0, len(names), 49):
                q = f"get={','.join(names[i:i + 49])}&" + geo.format(fips)
                small_file(f"{tag}{t}_{st}_p{i // 49 + 1}.csv", f"{C.API}/{year}/acs/acs5?{q}", lambda q=q: table(f"{year}/acs/acs5", q))

    def by_county(dataset, names):
        parts = [C.call(dataset, f"get={','.join(names)}&for=block:*&in=state:37%20county:{c:03d}", key)[0] for c in range(1, 200, 2)]
        return pd.concat([pd.DataFrame(j[1:], columns=j[0]) for j in parts]).to_csv(index=False, lineterminator="\n").encode("utf-8")

    small_file("nc2010.pl.zip", NC_2010, lambda: download(NC_2010))
    small_file("nc_plan_2019.json", NC_PLAN, lambda: SESSION.get(NC_PLAN, timeout=300).content)
    small_file("blocks2010_pl_NC.csv", f"{C.API}/2010/dec/pl (every county)", lambda: by_county("2010/dec/pl", list(NC_BLOCK_VARS)))
    small_file("blocks2010_rural_NC.csv", f"{C.API}/2010/dec/sf1 (every county)", lambda: by_county("2010/dec/sf1", ["P002001", "P002005"]))
    small_tables("NC", "37", 2019, "acs2019_")
    for st, fips in REDRAWN_2026.items():
        for dataset, tag, names in (("2020/dec/pl", "pl", list(BLOCK_VARS)), ("2020/dec/dhc", "rural", ["P2_001N", "P2_003N"])):
            q = f"get={','.join(names)}&for=block:*&in=state:{fips}%20county:*"
            small_file(f"blocks_{tag}_{st}.csv", f"{C.API}/{dataset}?{q}", lambda d=dataset, q=q: table(d, q))
        small_tables(st, fips, FIVE_YEAR, "")


def labels(table, year=FIVE_YEAR):
    return json.loads(C.held(f"acs5_{year}_{table}_labels.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- measures, the same from published and built tables
def one(seg, *want):
    k = [c for c, v in seg.items() if v == list(want)]
    assert len(k) == 1, want
    return k[0]


def citizens(d, seg):
    """Citizens 18 and over: native, and naturalized."""
    k = [c for c, v in seg.items() if "18 years and over" in v and v[-1] in ("Native", "Naturalized U.S. citizen")]
    assert len(k) == 4, k
    return d[k].sum(axis=1, min_count=4)


def measures(read) -> pd.DataFrame:
    """read(role) -> (cells by district, labels). Suppressed cells are missing and stay missing."""
    out = {}
    e, s = read("education")
    tot, ba = one(s, "Total"), [k for k, v in s.items() if C.DEGREE.match(v[-1])]
    assert len(ba) == 8, ba
    a25 = out["adults_25_plus"] = e[tot]
    out["degree_share"] = 100 * e[ba].sum(axis=1, min_count=8) / a25
    w, s = read("education_white")
    tot, ba = one(s, "Total"), [k for k, v in s.items() if C.DEGREE.match(v[-1])]
    assert len(ba) in (2, 4), ba
    degree = w[ba].sum(axis=1, min_count=len(ba))
    out["white_degree_share"] = 100 * degree / w[tot]
    out["white_no_degree_share"] = 100 * (w[tot] - degree) / a25
    r, s = read("race")
    pop = out["population"] = r[one(s, "Total")]
    for name, want in (("white_share", ("Total", "Not Hispanic or Latino", "White alone")), ("latino_share", ("Total", "Hispanic or Latino")),
                       ("black_share", ("Total", "Not Hispanic or Latino", "Black or African American alone")),
                       ("asian_share", ("Total", "Not Hispanic or Latino", "Asian alone"))):
        out[name] = 100 * r[one(s, *want)] / pop
    a, s = read("age")
    leaf = {k: C.lower_age(v[2]) for k, v in s.items() if len(v) == 3}
    adults = a[[k for k, lo in leaf.items() if lo >= 18]].sum(axis=1)
    out["age_18_29_share"] = 100 * a[[k for k, lo in leaf.items() if 18 <= lo < 30]].sum(axis=1) / adults
    out["age_65_plus_share"] = 100 * a[[k for k, lo in leaf.items() if lo >= 65]].sum(axis=1) / adults
    c18 = out["citizens_18_plus"] = citizens(*read("citizens"))
    out["white_citizen_share"] = 100 * citizens(*read("citizens_white")) / c18
    out["latino_citizen_share"] = 100 * citizens(*read("citizens_latino")) / c18
    i, s = read("income")
    out["median_household_income"] = i.iloc[:, 0] if i.shape[1] == 1 else bracket_median(i, s)
    return pd.DataFrame(out)


def bracket_median(d, seg):
    """Median from household counts by income bracket, on a straight line inside the bracket that holds it."""
    b = {k: [int(x.replace(",", "")) for x in re.findall(r"\$([\d,]+)", v[-1])] for k, v in seg.items() if len(v) == 2}
    lo = {k: (0 if seg[k][-1].startswith("Less") else v[0]) for k, v in b.items()}
    hi = {k: (v[0] if seg[k][-1].startswith("Less") else v[1] + 1 if len(v) == 2 else v[0] * 1.25) for k, v in b.items()}
    order = sorted(b, key=lo.get)
    x, e = d[order].values, np.array([[lo[k], hi[k]] for k in order], float)
    c = np.cumsum(x, axis=1)
    half = c[:, -1] / 2
    j = (c < half[:, None]).sum(axis=1)
    n = np.arange(len(d))
    return pd.Series(e[j, 0] + (half - (c[n, j] - x[n, j])) / x[n, j] * (e[j, 1] - e[j, 0]), index=d.index)


def published(tag, tables):
    def read(role):
        d, s = C.read_table_cd(tag, tables[role])
        d = d[~d.index.get_level_values(1).isin(["98", "ZZ"])]
        return d.where(d >= 0), s                          # the API marks a missing estimate with a large negative
    m = measures(read)
    m.index = pd.MultiIndex.from_tuples([(C.FIPS[a], number(b)) for a, b in m.index], names=["state", "cd"])
    assert len(m) == 435, (tag, len(m))
    return m


def number(cd) -> int:
    return max(int(cd), 1)                                 # an at-large seat is 0 in the API and 1 here


def congress(tag) -> int:
    js = json.loads(C.held(f"{tag}_B15002_cd_p1.json").read_text(encoding="utf-8"))
    n = {re.search(r"\((\d+)\w\w Congress", r[0])[1] for r in js[1:]}
    assert len(n) == 1, (tag, n)
    return int(n.pop())


# ---------------------------------------------------------------- districts out of small areas
def blocks(st, cd) -> pd.DataFrame:
    fips = REDRAWN_2026[st]
    geo = {"state": str, "county": str, "tract": str, "block": str}
    b = pd.read_csv(SMALL / f"blocks_pl_{st}.csv", dtype=geo).rename(columns=BLOCK_VARS)
    r = pd.read_csv(SMALL / f"blocks_rural_{st}.csv", dtype=geo)
    b["geoid"], r["geoid"] = (x.state + x.county + x.tract + x.block for x in (b, r))
    b = b.merge(r[["geoid", "P2_001N", "P2_003N"]], on="geoid", validate="1:1")
    with zipfile.ZipFile(SMALL / f"cd{cd}.zip") as z:
        name = [n for n in z.namelist() if re.search(rf"_{fips}\.txt$", n)] or [n for n in z.namelist() if n.startswith("National")]
        parts = [p[p.GEOID.str[:2] == fips] for p in pd.read_csv(z.open(name[0]), dtype=str, chunksize=500000)]
    m = pd.concat(parts)
    col = [c for c in m.columns if c.startswith("CD")]
    assert len(col) == 1 and m.GEOID.is_unique, m.columns
    b["cd"] = b.geoid.map(m.set_index("GEOID")[col[0]])
    lost = b[b.cd.isna() | b.cd.eq("ZZ")]
    assert lost.people.sum() == 0, (st, cd, len(lost), lost.people.sum())
    b = b.drop(lost.index)
    b["cd"] = b.cd.map(number)
    return areas(b)


def areas(b):
    b["tract_id"], b["bg_id"] = b.geoid.str[:11], b.geoid.str[:12]
    return b


def inside(rings, x, y) -> np.ndarray:
    """Which points fall inside a polygon, holes included: an odd number of edges crossed going east."""
    order = np.argsort(y)
    xs, ys, odd = x[order], y[order], np.zeros(len(x), bool)
    for ring in rings:
        r = np.asarray(ring, float)[:, :2]
        for (x0, y0), (x1, y1) in zip(r[:-1], r[1:]):
            if y0 != y1:
                i, j = np.searchsorted(ys, sorted((y0, y1)))
                odd[i:j] ^= xs[i:j] < x0 + (ys[i:j] - y0) / (y1 - y0) * (x1 - x0)
    out = np.zeros(len(x), bool)
    out[order] = odd
    return out


def nc_blocks() -> pd.DataFrame:
    """2010 census blocks of North Carolina in the districts of the 2019 plan, by each block's internal point."""
    geo = {"state": str, "county": str, "tract": str, "block": str}
    b = pd.read_csv(SMALL / "blocks2010_pl_NC.csv", dtype=geo).rename(columns=NC_BLOCK_VARS)
    r = pd.read_csv(SMALL / "blocks2010_rural_NC.csv", dtype=geo).rename(columns={"P002001": "P2_001N", "P002005": "P2_003N"})
    b["geoid"], r["geoid"] = (d.state + d.county + d.tract + d.block for d in (b, r))
    b = b.merge(r[["geoid", "P2_001N", "P2_003N"]], on="geoid", validate="1:1")
    with zipfile.ZipFile(SMALL / "nc2010.pl.zip") as z:
        head = [n for n in z.namelist() if "geo" in n.lower()][0]
        rows = [ln for ln in z.read(head).decode("latin-1").splitlines() if ln[8:11] == "750"]
    at = pd.DataFrame({"geoid": [ln[27:32] + ln[54:60] + ln[61:65] for ln in rows], "pop": [int(ln[318:327]) for ln in rows],
                       "lat": [float(ln[336:347]) for ln in rows], "lon": [float(ln[347:359]) for ln in rows]})
    b = b.merge(at, on="geoid", validate="1:1")
    assert len(b) == len(at) and (b.people == b["pop"]).all()
    plan = json.loads((SMALL / "nc_plan_2019.json").read_text(encoding="utf-8"))["features"]
    assert sorted(f["attributes"]["District"] for f in plan) == list(range(1, 14)) and {f["attributes"]["Congress"] for f in plan} == {"117th"}
    hit = np.column_stack([inside(f["geometry"]["rings"], b.lon.values, b.lat.values) for f in plan])
    n = hit.sum(axis=1)
    assert b.people[n != 1].sum() == 0, b.people[n != 1].sum()
    b["cd"] = np.array([f["attributes"]["District"] for f in plan])[hit.argmax(axis=1)]
    return areas(b[n == 1].copy())


def shares(b, level, weight) -> pd.Series:
    """Each small area's share in each district. An area with none of the group is shared out by people, then by blocks."""
    unit = level + "_id"
    g = b.assign(n=1).groupby([unit, "cd"])[[weight, "people", "n"]].sum() if weight != "people" else \
        b.assign(n=1).groupby([unit, "cd"])[["people", "n"]].sum()
    total = g.groupby(level=0).transform("sum")
    s = g / total.where(total > 0)
    out = s[weight].fillna(s["people"]).fillna(s["n"])
    assert np.allclose(out.groupby(level=0).sum(), 1)
    return out.rename("share")


def built(st, cd) -> pd.DataFrame:
    return from_blocks(blocks(st, cd), st, FIVE_YEAR, "")


def nc_2020(five_year, one_year) -> pd.DataFrame:
    """The 2020 districts, moved by the state's gap between its 2019 one-year and five-year figures on the 2018 lines."""
    m, white = from_blocks(nc_blocks(), "NC", 2019, "acs2019_").drop(columns="split_people_share"), lambda d: d.white_no_degree_share * d.adults_25_plus / (100 - d.white_degree_share)
    weight = {"degree_share": lambda d: d.adults_25_plus, "white_no_degree_share": lambda d: d.adults_25_plus, "white_degree_share": white,
              **{c: (lambda d: d.citizens_18_plus) for c in CITIZEN}}
    for c in SHARES + CITIZEN:
        w = weight.get(c, lambda d: d.population)
        m[c] += np.average(one_year[c], weights=w(one_year)) - np.average(five_year[c], weights=w(five_year))
    for c in COUNTS[:3]:
        m[c] *= one_year[c].sum() / five_year[c].sum()
    m["median_household_income"] *= np.average(one_year.median_household_income, weights=one_year.population) / np.average(five_year.median_household_income, weights=five_year.population)
    return m


def from_blocks(b, st, year, tag) -> pd.DataFrame:

    def read(role):
        t = {**FIVE, "income": "B19001"}[role]
        level, weight = SMALL_TABLES[t]
        seg = C.cells(labels(t, year), t)
        parts = []
        for f in sorted(SMALL.glob(f"{tag}{t}_{st}_p*.csv")):
            d = pd.read_csv(f, dtype={"state": str, "county": str, "tract": str, "block group": str})
            d.index = d.state + d.county + d.tract + (d["block group"] if level == "bg" else "")
            parts.append(d.drop(columns=["state", "county", "tract", "block group"], errors="ignore"))
        d = pd.concat(parts, axis=1)
        assert set(d.columns) == set(seg) and (d.fillna(0) >= 0).all().all(), (t, st)
        s = shares(b, level, weight)
        missing = d.index.difference(s.index.get_level_values(0))
        assert d.loc[missing].sum().sum() == 0, (t, st, len(missing))
        j = s.reset_index().merge(d, left_on=level + "_id", right_index=True, how="inner")
        return j[list(seg)].mul(j.share, axis=0).groupby(j.cd).sum(), seg

    m = measures(read)
    g = b.groupby("cd")[["P2_001N", "P2_003N"]].sum()
    m["rural_share"] = 100 * g.P2_003N / g.P2_001N
    split = shares(b, "bg", "people")
    m["split_people_share"] = 100 * b[b.bg_id.isin(split[(split > 0) & (split < 1)].index.get_level_values(0))].groupby("cd").people.sum() / b.groupby("cd").people.sum()
    m["split_people_share"] = m.split_people_share.fillna(0)
    m.index = pd.MultiIndex.from_product([[st], m.index], names=["state", "cd"])
    return m


# ---------------------------------------------------------------- building
def rural(cd) -> pd.Series:
    _, tot, rur = RURAL[cd]
    js = json.loads(C.held(f"rural_cd{cd}.json").read_text(encoding="utf-8"))
    d = pd.DataFrame(js[1:], columns=js[0])
    d = d[d.state.isin(C.FIPS) & ~d["congressional district"].isin(["98", "ZZ"])]
    d.index = pd.MultiIndex.from_tuples([(C.FIPS[a], number(b)) for a, b in zip(d.state, d["congressional district"])], names=["state", "cd"])
    assert len(d) == 435, (cd, len(d))
    return (100 * d[rur].astype(float) / d[tot].astype(float)).rename("rural_share")


def tidy(d):
    d = d.copy()
    for c in SHARES + CITIZEN + ["rural_share"]:
        if c in d:
            d[c] = d[c].round(2)
    for c in COUNTS:
        d[c] = d[c].round().astype("Int64")
    return d


def survey_year(e, st) -> int:
    new = OWN_YEAR.get(e, ())
    return OWN_SURVEY.get(e, e) if new == "all" or st in new else e - 1


def build():
    by = {y: published(f"acs1_{y}", TABLES) for y in YEARS}
    line = {y: congress(f"acs1_{y}") for y in YEARS}
    t = pd.concat([m.reset_index().assign(year=y, congress=line[y]) for y, m in by.items()])
    front = ["year", "congress", "state", "cd"]
    t = tidy(t)[front + COUNTS[:3] + SHARES + CITIZEN + COUNTS[3:]].sort_values(front)
    t.to_csv(C.INTERIM / "district_demographics_by_year.csv", index=False, lineterminator="\n")
    print("district_demographics_by_year.csv:", len(t), "rows")

    rows = []
    for e in ELECTIONS[:-1]:
        r = rural(RURAL_FOR[e])
        for st in sorted(set(C.FIPS.values()) - {"DC"}):
            y = survey_year(e, st)
            m = by[y].loc[[st]].assign(election=e, survey=str(y), congress=line[y], source="survey_one_year")
            m["rural_share"] = r.loc[[st]]
            if (e, st) == (2020, "NC"):
                m = nc_2020(published("acs5_2019", FIVE).loc[["NC"]], by[2019].loc[["NC"]]).assign(
                    election=e, survey="2015-2019 moved to 2019", congress=117, source="built_from_small_areas")
            rows.append(m.reset_index())
    five = published(f"acs5_{FIVE_YEAR}", FIVE)
    five["rural_share"] = rural(119)
    assert congress(f"acs5_{FIVE_YEAR}") == 119
    five = five[~five.index.get_level_values(0).isin(REDRAWN_2026)].assign(source="survey_five_year")
    new = pd.concat([built(st, 120) for st in REDRAWN_2026]).drop(columns="split_people_share").assign(source="built_from_small_areas")
    rows.append(pd.concat([five, new]).assign(election=2026, survey="2020-2024", congress=120).reset_index())
    h = tidy(pd.concat(rows))
    h["rural_census"] = np.where(h.election >= 2022, 2020, 2010)
    front = ["election", "state", "cd"]
    h = h[front + ["congress", "survey", "source"] + COUNTS[:3] + SHARES + CITIZEN + COUNTS[3:] + ["rural_share", "rural_census"]].sort_values(front)
    h["congress"] = h.congress.astype("Int64")
    assert (h.groupby("election").size() == 435).all() and not h.duplicated(front).any()
    h.to_csv(C.INTERIM / "house_district_demographics.csv", index=False, lineterminator="\n")
    print("house_district_demographics.csv:", len(h), "rows;", h.source.value_counts().to_dict())


# ---------------------------------------------------------------- checks
def gap(a, b, cols) -> dict:
    out = {}
    for c in cols:
        d = 100 * (a[c] / b[c] - 1) if c in COUNTS else a[c] - b[c]
        d = d.dropna()
        out[c] = {"mean": round(float(d.mean()), 2), "mean_abs": round(float(d.abs().mean()), 2), "max_abs": round(float(d.abs().max()), 2),
                  "worst": "-".join(map(str, d.abs().idxmax())), "corr": round(float(a[c].corr(b[c])), 4)}
    return out


def check():
    h = pd.read_csv(C.INTERIM / "house_district_demographics.csv").set_index(["election", "state", "cd"])
    rep = {"note": "Differences across districts. Counts and income in percent, everything else in points."}
    # 1. the small-area build against published tables: the nine states on the 2024 lines, same survey years
    five = published(f"acs5_{FIVE_YEAR}", FIVE)
    five["rural_share"] = rural(119)
    old = pd.concat([built(st, 119) for st in REDRAWN_2026])
    rep["built_2024_lines_minus_published"] = {"districts": len(old), "median_percent_in_split_block_groups": round(float(old.split_people_share.median()), 1),
                                               **gap(old, five.loc[old.index], SHARES + CITIZEN + COUNTS + ["rural_share"])}
    # 2. the new districts add up to their states
    new = h.loc[2026].loc[list(REDRAWN_2026)]
    state = lambda d, c, w: (d[c] * d[w]).groupby(level=0).sum() / d[w].groupby(level=0).sum()  # noqa: E731
    was = five.loc[old.index]
    rep["redrawn_states_2026_minus_published_state"] = {c: round(float((state(new, c, w) - state(was, c, w)).abs().max()), 3) for c, w in
        (("degree_share", "adults_25_plus"), ("latino_share", "population"), ("white_share", "population"), ("latino_citizen_share", "citizens_18_plus"))}
    nc = nc_blocks().groupby("cd").people.sum()
    rep["nc_2020_lines_2010_census_population"] = {"smallest": int(nc.min()), "largest": int(nc.max()), "note": "the plan was drawn to equal population"}
    pop = new.population
    rep["redrawn_2026_population_spread_percent"] = round(float((100 * (pop / pop.groupby(level=0).transform("mean") - 1)).abs().max()), 1)
    # 3. the choice of survey: one year against five on the same lines
    rep["one_year_2024_minus_five_year"] = gap(published("acs1_2024", TABLES), five, SHARES + CITIZEN + ["median_household_income"])
    # 4. every district that had a House race has a row
    hist = pd.read_csv(C.INTERIM / "house_history.csv")
    races = {(y, s, number(d)) for y, s, d in zip(hist.year, hist.state, hist.district)}
    r26 = pd.read_csv(C.INTERIM / "house_2026_races.csv")
    races |= {(2026, s, max(int(re.sub(r"\D", "", str(d)) or 1), 1)) for s, d in zip(r26.state, r26.district)}
    rep["races_without_a_row"] = sorted("-".join(map(str, k)) for k in races - set(h.index))
    rep["blank_cells_by_election"] = {str(e): {c: int(n) for c, n in g[SHARES + CITIZEN + COUNTS + ["rural_share"]].isna().sum().items() if n}
                                      for e, g in h.groupby(level=0)}
    # 5. EC-6's education table, built by census_demographics.py from the same years
    ec6 = pd.read_csv(C.INTERIM / "district_demographics.csv")
    ec6["cd"] = ec6.cd.map(number)
    j = ec6.merge(pd.read_csv(C.INTERIM / "district_demographics_by_year.csv"), on=["year", "state", "cd"], suffixes=("", "_new"), validate="1:1")
    rep["largest_difference_from_ec6_table"] = {c: float((j[c] - j[c + "_new"]).abs().max()) for c in ("degree_share", "white_degree_share", "white_no_degree_share")}
    assert len(j) == len(ec6)
    (C.CHECKS / "district_demographics_check.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    for step, f in (("survey", fetch_survey), ("small", fetch_small), ("build", build), ("check", check)):
        if what in (step, "all"):
            f()
