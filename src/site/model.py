"""Build the model pages (work plan cards SI-5 and SI-11): a main page at /model/ and a page for each model at
/model/<key>/, each model drawn two ways.

    python src/site/model.py                      (src/site/landing.py runs this too, and so does build.py through it)
    python src/site/model.py --preview OUT        writes OUT/model/..., leaving site/ alone

Every word and number on the pages comes from src/site/model.json, and the fit charts' numbers (SI-12) from the committed
data/processed/model_fit_charts.json; nothing is computed here and no model output is read directly, so the pages change
only when those files do. They carry no build date: a rebuild writes the same
bytes, and the daily scorecard job leaves them alone.

The main page carries what the models have in common (`hub` in model.json: the two kinds of model, the shape a
Stepwise model shares, how to read a model page, how a model is tested, and the status labels). Each model has a
`kind`, Stepwise or Joint (`kinds`), shown beside its status and linking to the main page's explanation.

Every page has the same bar under the site's header, as the election data pages do: "The models", linking to the
main page, and a row of tabs, one for the main page and one for each model, the current one marked. A model page
then lists what is on it. Old links to a section of the one page (/model/#senate, SI-5) are forwarded by a short
script on the main page; FORWARD below lists them.

Each model in model.json has:
  flow      the flow chart: `steps` in order (title, text, `fit` = what is estimated or assumed, `reads` = the inputs
            that step takes; an input marked "past" is history used to set the model's numbers, drawn dashed) and
            `outputs`. Drawn as three columns: what goes in, what the model does, what comes out.
  anatomy   in place of `flow`, for a model with no order of steps (President Joint): the model as one box with the data
            on either side of the part it bears on, how it is fitted, and how it differs from the Stepwise model.
            Drawn by src/site/anatomy.py; its `head` is the section's heading.
  compare   optional: the comparison with another model in short, after the flow chart (President Stepwise): `with`
            names the model whose page has it in full, and `head`, `text` and `link` are the words.
  timeline  the same model through a campaign: `stages` in date order (when, title, what the model `sees`, what it
            `does`). A stage may carry `mix`, the share of the forecast's weight on the polls (`polls`, or a span
            `polls` to `polls_hi`), drawn as a bar; `lock` marks the stages after the forecast is frozen.
  explorer  optional (the electoral college): a what-if explorer over one saved run of the model for a past election
            (ELECTORAL_COLLEGE.md, section 18). `draws` names the committed pair data/processed/<draws>.json and .bin,
            written by `pres_sim.py draws`; this build copies the .bin to site/model/data/ byte for byte and never
            makes draws. The script is src/site/model_explorer.js, inlined. Swapping the election means running that
            command for the new one and changing `draws` and the words beside it.
  tested    how it was tested: a sentence, a few figures and their caveats.
  fit       optional (SI-12): fit charts of the model's past runs against the results. `draw` names the drawing in
            src/site/fit_charts.py, `data` the entry in data/processed/model_fit_charts.json (written by
            src/site/fit_data.py from the models' committed outputs, never at build time), and the words sit here:
            `head`, `text`, `label` (how the numbers were fitted) and `words` for the chart.
  endorse   optional (SI-13, the primaries): what endorsements and money add, after the fit charts. `head`, `text` (a list
            of paragraphs), `label_head` and `label`, and a chart drawn like the fit charts (`draw`, `data`, `words`).
  stands    where the model stands, and `links` (a `path` inside the site, relative to /model/, or a full `url`;
            a model's own page sits one level down, so the build adds "../" to each path).

The numbers in model.json are copied by hand from the notes (BACKTEST.md, ELECTORAL_COLLEGE.md, PRIMARIES.md,
SPECIALS.md, FORECAST.md, the 2026 method tab and the cards' decisions in planning/plan.js); change them there first. The styles are in site/assets/site.css ("the model page").
"""
import hashlib
import json
import sys
from pathlib import Path

import anatomy
import fit_charts
import landing
import shell

SITE = landing.SITE
E = landing.E
M = json.loads(Path(__file__).with_name("model.json").read_text(encoding="utf-8"))
ARROW = '<span class="{}" aria-hidden="true"></span>'
DRAWS = landing.ROOT / "data" / "processed"
FIT = json.loads((DRAWS / "model_fit_charts.json").read_text(encoding="utf-8"))
SHADES = (("d3", "95% or more"), ("d2", "75 to 95%"), ("d1", "60 to 75%"), ("toss", "40 to 60%"), ("r1", "25 to 40%"),
          ("r2", "5 to 25%"), ("r3", "under 5%"))


def flow(m):
    """Inputs on the left, each beside the step that reads it; the steps in order down the middle; the outputs on the right."""
    F, H = m["flow"], M["heads"]
    n = len(F["steps"])
    cells = [f'<div class="colhead">{E(H["in"])}</div><div class="colhead">{E(H["does"])}</div>'
             f'<div class="colhead">{E(H["out"])}</div>']
    for i, s in enumerate(F["steps"], 1):
        chips = "".join(f'<li{" class=past" if r.get("past") else ""}>{E(r["t"])}</li>' for r in s["reads"])
        cells.append(f'<ul class="ins" style="grid-row:{i + 1}">{chips}</ul>' if chips else "")
        fit = f'<p class="fit">{E(s["fit"])}</p>' if s.get("fit") else ""
        arrows = (ARROW.format("arr-r") if chips else "") + ARROW.format("arr-d" if i < n else "arr-o")
        cells.append(f'<div class="step" style="grid-row:{i + 1}"><h4><span class="n">{i}</span>{E(s["title"])}</h4>'
                     f'<p>{E(s["text"])}</p>{fit}{arrows}</div>')
    outs = "".join(f"<li>{E(o)}</li>" for o in F["outputs"])
    cells.append(f'<div class="outs" style="grid-row:2 / span {n}"><div class="colhead sm">{E(H["out"])}</div><ul>{outs}</ul></div>')
    L = M["legend"]
    legend = (f'<p class="flowkey"><span><i></i>{E(L["now"])}</span><span><i class="past"></i>{E(L["past"])}</span></p>')
    after = f'<p class="small muted">{E(F["after"])}</p>' if F.get("after") else ""
    return f'<div class="flow">{"".join(cells)}</div>{legend}{after}'


def mix(x):
    """The weight on the polls against the starting point, as one bar; a span is drawn in a lighter shade."""
    lo, hi = x["polls"], x.get("polls_hi", x["polls"])
    bar = (f'<i class="po" style="width:{lo}%"></i>' if lo else "") + (f'<i class="pm" style="width:{hi - lo}%"></i>' if hi > lo else "")
    return (f'<div class="mix" role="img" aria-label="{E(x["label"])}">{bar}</div>'
            f'<div class="mixlab"><span>Polls</span><span>Starting point</span></div><p class="mixnote">{E(x["label"])}</p>')


def timeline(m):
    T = m["timeline"]
    stages = "".join(
        f'<li class="stage{" lock" if s.get("lock") else ""}"><div class="when">{E(s["when"])}</div><h4>{E(s["title"])}</h4>'
        f'<p><b>Sees</b> {E(s["sees"])}</p><p><b>Does</b> {E(s["does"])}</p>{mix(s["mix"]) if s.get("mix") else ""}</li>'
        for s in T["stages"])
    note = f'<p class="note">{E(T["note"])}</p>' if T.get("note") else ""
    return f'<ol class="tl" style="--n:{len(T["stages"])}">{stages}</ol>{note}'


def tested(m):
    T = m["tested"]
    stats = "".join(f'<div class="stat"><div class="v">{E(s["v"])}</div><div class="l">{E(s["l"])}</div></div>' for s in T["stats"])
    notes = "".join(f"<li>{E(x)}</li>" for x in T.get("notes", []))
    return f'<p>{E(T["text"])}</p><div class="stats">{stats}</div>' + (f'<ul class="list small muted">{notes}</ul>' if notes else "")


def draws_meta(m):
    return json.loads((DRAWS / f'{m["explorer"]["draws"]}.json').read_text(encoding="utf-8"))


def explorer(m):
    """The what-if explorer's frame. Without scripts it shows the model's own figures for the run; the script
    (model_explorer.js) then draws the map and counts over the saved simulations."""
    X = m.get("explorer")
    if not X:
        return ""
    D = draws_meta(m)
    mm, n = D["model"], D["n"]
    when = "A week" if D["days"] == 7 else f'{D["days"]} days'
    static = (f'{when} before the {D["election"]} election the model put the chance of {X["dem"]} reaching 270 at '
              f'{mm["p_dem_270_exact"]:.0%}, with a median of {mm["count_median_exact"]} electoral votes (80% range '
              f'{mm["count_p10_exact"]} to {mm["count_p90_exact"]}). What happened: {X["dem"]} won {D["result"]["dem_count"]}.')
    nums = (f'<div class="exnum"><div class="l">{E(X["dem"])} reaches 270</div><div class="v">{mm["p_dem_270_exact"]:.0%}</div><div class="d"></div></div>'
            f'<div class="exnum"><div class="l">{E(X["rep"])} reaches 270</div><div class="v">{mm["p_rep_270_exact"]:.0%}</div><div class="d"></div></div>')
    legend = "".join(f'<span><i class="{c}"></i>{E(t)}</span>' for c, t in SHADES)
    note = (f'{X["note"]} The explorer counts over the {n:,} saved simulations, so with nothing set its figures differ a '
            f'little from the exact count the model reports ({mm["p_dem_270_exact"]:.1%} for {X["dem"]}). A count of 269 is a tie '
            f'and counts for neither side; its bar is drawn with the counts below 270.')
    return f"""<h3>{E(X["head"])}</h3>
<div class="card explorer ecx" id="ecx">
<div class="exhead"><h4>{E(X["title"])}</h4><span class="tag">{E(X["kicker"])}</span></div>
<p class="small muted">{E(X["text"])}</p>
<div class="exgrid">
<div>
<div class="chart tilemap" id="ecxMap"></div>
<div class="maplegend"><span class="how">Chance {E(X["dem"])} carries it:</span>{legend}</div>
</div>
<div>
<div class="exnums" id="ecxNums">{nums}</div>
<div class="exmatch" id="ecxMatch">The figures the model reported for this run</div>
<div class="chips" id="ecxChips"></div>
<div class="chart echist" id="ecxHist"></div>
<p class="extext" id="ecxText">{E(static)}</p>
</div>
</div>
<p class="exnote">{E(note)}</p>
</div>
"""


def explorer_script(m):
    """The explorer's settings and script, for the end of the model's page. The saved draws stay at /model/data/,
    one level up from the page."""
    if not m.get("explorer"):
        return ""
    D, X = draws_meta(m), m["explorer"]
    # the address carries a hash of the file's bytes: the draws are rewritten under one name when the design changes,
    # and the contest-to-bit map lives in this page, so a cached copy from an older build must not be read
    version = hashlib.sha1((DRAWS / D["file"]).read_bytes()).hexdigest()[:10]
    ex = {"meta": D, "file": f'../data/{D["file"]}?v={version}', "dem": X["dem"], "rep": X["rep"],
          "names": {c: landing.BOARD_NAMES[c] for c in D["contests"]},
          "tiles": {c: list(landing.BOARD_TILES[c]) for c in D["contests"] if c in landing.BOARD_TILES},
          "districts": list(landing.BOARD_DISTRICTS)}
    js = Path(__file__).with_name("model_explorer.js").read_text(encoding="utf-8")
    data = json.dumps(ex, separators=(",", ":")).replace("</", "<\\/")
    return f"<script>window.EX={data};</script>\n<script>{js}</script>\n"


def where(m):
    """The model's page under /model/: its `path`, or its key (President Joint sits at president/joint)."""
    return m.get("path", m["key"])


def up(m):
    """From the model's page back to /model/."""
    return "../" * (where(m).count("/") + 1)


def tab(m):
    """The tab the model's page marks: its own, or its `tab` (both President models mark President)."""
    return m.get("tab", m["key"])


def twins(m):
    """The models that share m's tab, in order; more than one only for the President."""
    return [x for x in M["models"] if tab(x) == tab(m)]


def full_name(m):
    """The name with its kind where two models share a race ("President Stepwise"), the plain name elsewhere."""
    return f'{m["name"]} {M["kinds"][m["kind"]]["name"]}' if len(twins(m)) > 1 else m["name"]


def switch(m):
    """On a race with two models, a line to move between them, the current one marked."""
    T = twins(m)
    if len(T) < 2:
        return ""
    def item(x):
        K = M["kinds"][x["kind"]]
        if x is m:
            return f'<b aria-current="page">{E(K["name"])}</b>'
        return f'<a href="{up(m)}{where(x)}/">{E(K["name"])}</a>'
    return f'<p class="twins"><span>Two models</span>{"".join(item(x) for x in T)}</p>\n'


def links(m):
    """A path is written relative to /model/; the build adds the way back up from the model's page."""
    return " · ".join(f'<a href="{E(up(m) + x["path"] if x.get("path") else x["url"])}">{E(x["text"])}</a>'
                      for x in m.get("links", []))


def parts(m):
    """What is on a model's page, in order: (anchor, heading)."""
    H = M["heads"]
    return ([("flow", how_head(m)), ("timeline", H["timeline"])] + ([("explorer", m["explorer"]["head"])] if m.get("explorer") else [])
            + [("tested", H["tested"])] + ([("fit", m["fit"]["head"])] if m.get("fit") else [])
            + ([("endorse", m["endorse"]["head"])] if m.get("endorse") else []) + [("stands", H["stands"])])


def endorse(m):
    """SI-13: what endorsements and money add, with its chart (drawn by fit_charts from model_fit_charts.json)."""
    X = m.get("endorse")
    if not X:
        return ""
    text = "".join(f"<p>{E(p)}</p>\n" for p in X["text"])
    chart = fit_charts.DRAW[X["draw"]](FIT[X["data"]], X["words"])
    return (f'<h3 id="endorse">{E(X["head"])}</h3>\n{text}'
            f'<p class="fitlabel"><b>{E(X["label_head"])}</b> {E(X["label"])}</p>\n{chart}\n')


def how_head(m):
    """The first section's heading: the flow chart's, or the model's own where it is drawn another way."""
    return m["anatomy"]["head"] if m.get("anatomy") else M["heads"]["flow"]


def compare_brief(m):
    """The comparison with another model in short, linking to its full form on that model's page."""
    B = m.get("compare")
    if not B:
        return ""
    other = next(x for x in M["models"] if x["key"] == B["with"])
    return anatomy.brief(B, other, f'{up(m)}{where(other)}/#compare')


def onpage(m):
    items = "".join(f'<li><a href="#{a}">{E(t)}</a></li>' for a, t in parts(m))
    return f'<nav class="onpage" aria-label="On this page"><span>On this page</span><ul>{items}</ul></nav>'


def section(m):
    H = M["heads"]
    return f"""<section class="mdl" id="{E(m["key"])}">
<h2>{E(m["name"])} {kind_tag(m, up(m))}<span class="tag st-{E(m["status"]["kind"])}">{E(m["status"]["label"])}</span></h2>
{switch(m)}<p class="lede">{E(m["summary"])}</p>
{onpage(m)}
<h3 id="flow">{E(how_head(m))}</h3>
{anatomy.section(m, H["out"]) if m.get("anatomy") else flow(m)}
{compare_brief(m)}<h3 id="timeline">{E(H["timeline"])}</h3>
{timeline(m)}
{explorer(m).replace("<h3>", '<h3 id="explorer">', 1)}<h3 id="tested">{E(H["tested"])}</h3>
{tested(m)}
{fit_charts.section(m, FIT)}{endorse(m)}<h3 id="stands">{E(H["stands"])}</h3>
<p>{E(m["stands"])}</p>
<p class="small">{links(m)}</p>
</section>
"""


def kind_tag(m, prefix):
    """The kind of model (Stepwise or Joint), linking to where the main page explains the two."""
    K = M["kinds"][m["kind"]]
    return f'<a class="tag kind" href="{prefix}#kinds" title="{E(K["title"])}">{E(K["name"])}</a> '


def hub_sections():
    """What the models have in common: each part a heading, paragraphs, and an optional list of terms."""
    out = []
    for h in M["hub"]:
        paras = "".join(f"<p>{E(t)}</p>" for t in h.get("text", []))
        terms = "".join(f"<dt>{E(x['t'])}</dt><dd>{E(x['d'])}</dd>" for x in h.get("list", []))
        out.append(f'<section class="hubsec" id="{E(h["id"])}">\n<h2>{E(h["head"])}</h2>\n{paras}'
                   + (f'<dl class="terms">{terms}</dl>' if terms else "") + "\n</section>\n")
    return "".join(out)


def hub_onpage():
    items = "".join(f'<li><a href="#{E(h["id"])}">{E(h["head"])}</a></li>' for h in M["hub"])
    return f'<nav class="onpage" aria-label="On this page"><span>On this page</span><ul>{items}</ul></nav>'


def bar(prefix, active):
    """The bar under the site's header: "The models", linking to the main page, and a tab for the main page and for
    each model. `prefix` leads from the page to /model/."""
    tabs = [("index", "Overview", prefix or "./")] + [(m["key"], m["name"], f'{prefix}{m["key"]}/') for m in M["models"] if tab(m) == m["key"]]
    nav = "".join(f'<a href="{E(p)}"{" class=on aria-current=page" if k == active else ""}>{E(t)}</a>' for k, t, p in tabs)
    # on a narrow screen the row scrolls sideways: bring the marked tab into view (the row only, never the page), and
    # again once the web font is in, since the tabs widen when it arrives
    centre = ("<script>(function(){var n=document.getElementById('mtabs'),a=n&&n.querySelector('a.on');if(!a)return;"
              "function f(){n.scrollLeft=a.offsetLeft-n.offsetLeft-(n.clientWidth-a.offsetWidth)/2;}"
              "f();if(document.fonts)document.fonts.ready.then(f);})();</script>")
    return (f'<header class="top"><div class="wrap">\n  <div class="topbar"><h1><a href="{prefix or "./"}">{E(M["title"])}</a></h1></div>\n'
            f'  <nav class="tabs" id="mtabs" aria-label="The models">{nav}</nav>\n</div></header>\n{centre}')


def index():
    """One card per model, linking to its page."""
    rows = "".join(f'<a class="sec" href="{E(where(m))}/"><h3>{E(full_name(m))}</h3><p>{E(m["status"]["label"])}</p></a>'
                   for m in M["models"])
    return f'<div class="sections mindex">{rows}</div>'


# Old links to a section of the one model page (SI-5), forwarded to the model's own page. A server never sees what
# follows "#", so a script on the main page does it.
FORWARD = {**{m["key"]: f'{m["key"]}/' for m in M["models"] if "path" not in m},   # the sections the one page had
           **{"ecx": f'{m["key"]}/#ecx' for m in M["models"] if m.get("explorer")},
           "electoral-college": "president/"}   # the presidential model's section, named for the electoral college until SI-11


def forward_script():
    return ("<script>(function(){var t=" + json.dumps(FORWARD, separators=(",", ":")) + ";function f(){var h=location.hash.slice(1);"
            "if(Object.prototype.hasOwnProperty.call(t,h))location.replace(t[h]);}f();addEventListener('hashchange',f);})();</script>\n")


def hub():
    title = f'{M["title"]} · {landing.S["name"]}'
    return landing.head(title, M["description"], "../", forward_script() + landing.og(title, M["description"], "og-home.png", "model/")) + f"""<body class="model">
{shell.header("../", "model")}
{bar("", "index")}
<main class="wrap">
<p class="lede">{E(M["lede"])}</p>
<p class="note">{E(M["note"])}</p>
{index()}
{hub_onpage()}
{hub_sections()}</main>
""" + landing.foot()


def page(m):
    title = f'{full_name(m)} · {M["title"]} · {landing.S["name"]}'
    root = up(m) + "../"
    return landing.head(title, m["summary"], root, landing.og(title, m["summary"], "og-home.png", f'model/{where(m)}/')) + f"""<body class="model mpage">
{shell.header(root, "model")}
{bar(up(m), tab(m))}
<main class="wrap">
{section(m)}</main>
""" + landing.foot(explorer_script(m) + (fit_charts.FIT_SCRIPT if m.get("fit") else ""))


def main(argv=None):
    """Writes the main page, a page for each model and the saved draws; returns the paths written."""
    argv = sys.argv[1:] if argv is None else argv
    root = (Path(argv[1]) if argv[:1] == ["--preview"] else SITE) / "model"
    pages = {root / "index.html": hub(), **{root / where(m) / "index.html": page(m) for m in M["models"]}}
    for path, text in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    out = list(pages)
    for m in M["models"]:                       # the saved draws, copied as committed (never made here)
        if m.get("explorer"):
            f = root / "data" / draws_meta(m)["file"]
            f.parent.mkdir(exist_ok=True)
            f.write_bytes((DRAWS / f.name).read_bytes())
            out.append(f)
    print("built", ", ".join(str(p.relative_to(root.parent)).replace("\\", "/") for p in out))
    return out


if __name__ == "__main__":
    main()
