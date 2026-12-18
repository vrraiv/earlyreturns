"""SI-12: the fit charts on the model pages, drawn as inline SVG from data/processed/model_fit_charts.json (written by
src/site/fit_data.py) and the words under each model's `fit` in src/site/model.json.

Nothing is computed from a model here and nothing carries a date of building, so a rebuild writes the same bytes.
Colours are the site's own (site/assets/site.css): candidates of one party take the series colours --tint, --ochre,
--teal and --plum in order of their best chance, "no majority" is --neutral and dashed; the President charts use --dem
for the Democrat's chance, and never share a chart with amber. Each chart has a legend or a single named series,
labels at the line ends, a readout that follows the pointer (FIT_SCRIPT), and a table of its numbers.
"""
import json
from datetime import date

from landing import E

SERIES = ("tint", "ochre", "teal", "plum")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def pct(x):
    return "under 1%" if 0 < x < 0.005 else f"{x:.0%}"


def f1(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


def readout(points):
    """The pointer's readout: positions in the chart's own units and the line shown at each. A point given as
    (x, y, text) is found by both coordinates (a scatter); as (x, text), by x alone (a line over time)."""
    d = {"x": [round(p[0], 1) for p in points], "t": [p[-1] for p in points]}
    if points and len(points[0]) == 3:
        d["y"] = [round(p[1], 1) for p in points]
    return E(json.dumps(d, separators=(",", ":")))


def frame(w, h, body, label, points, cls=""):
    return (f'<svg class="fitsvg{cls}" viewBox="0 0 {w} {h}" role="img" aria-label="{E(label)}" data-read="{readout(points)}">'
            f'{body}<line class="cross" x1="0" x2="0" y1="0" y2="0"/></svg>')


def yaxis(x0, x1, y, ticks, fmt):
    out = []
    for v in ticks:
        yy = y(v)
        out.append(f'<line class="grid" x1="{x0}" x2="{x1}" y1="{yy:.1f}" y2="{yy:.1f}"/>'
                   f'<text class="ax" x="{x0 - 4}" y="{yy + 3.5:.1f}" text-anchor="end">{fmt(v)}</text>')
    return "".join(out)


def spread(ys, gap, lo, hi):
    """End labels pushed apart so none overlaps: sorted, then moved down and back up within the plot."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = [ys[i] for i in order]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + gap)
    if pos and pos[-1] > hi:
        pos[-1] = hi
        for k in range(len(pos) - 2, -1, -1):
            pos[k] = min(pos[k], pos[k + 1] - gap)
    pos = [max(p, lo) for p in pos]
    out = [0.0] * len(ys)
    for k, i in enumerate(order):
        out[i] = pos[k]
    return out


def table(head, rows, caption):
    th = "".join(f"<th>{E(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{E(c)}</td>" for c in r) + "</tr>" for r in rows)
    return (f'<details class="fittable"><summary>{E(caption)}</summary><div class="tablewrap"><table class="small">'
            f"<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div></details>")


# ---------------------------------------------------------------- primaries: every day's chance of a majority

def primary_panel(c, words):
    W, H, L, R, T, B = 360, 232, 34, 270, 12, 206
    days = [date.fromisoformat(d) for d in c["days"]]
    n0, n1 = days[0].toordinal(), days[-1].toordinal()
    x = lambda d: L + (d.toordinal() - n0) / max(n1 - n0, 1) * (R - L)
    y = lambda v: B - v * (B - T)
    body = [yaxis(L, R, y, (0, .25, .5, .75, 1), lambda v: f"{v:.0%}" if v in (0, .5, 1) else "")]
    for yr in range(days[0].year, days[-1].year + 1):           # month ticks
        for mo in range(1, 13):
            d = date(yr, mo, 1)
            if days[0] <= d <= days[-1]:
                xx = x(d)
                body.append(f'<line class="tick" x1="{xx:.1f}" x2="{xx:.1f}" y1="{B}" y2="{B + 4}"/>'
                            f'<text class="ax" x="{xx:.1f}" y="{B + 15}" text-anchor="middle">{MONTHS[mo - 1]}</text>')
    lines = [(s["name"], s["values"], f'var(--{SERIES[i % 4]})', "") for i, s in enumerate(c["series"])]
    lines.append((words["none"], c["no_majority"], "var(--neutral)", ' stroke-dasharray="4 3"'))
    ends = []
    for name, vals, col, dash in lines:
        pts = [(x(d), y(v)) for d, v in zip(days, vals) if v is not None]
        if not pts:
            continue
        path = "M" + "L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
        body.append(f'<path class="line" d="{path}" stroke="{col}"{dash}/>')
        last = next(v for v in reversed(vals) if v is not None)
        ends.append((name, pts[-1][1], last))
    ys = spread([e[1] for e in ends], 12, T + 4, B)
    for (name, _, v), yy in zip(ends, ys):
        body.append(f'<text class="fend" x="{R + 6}" y="{yy + 4:.1f}">{E(name)} {pct(v)}</text>')
    pts = []
    for i, d in enumerate(days):
        vals = [f'{s["name"]} {pct(s["values"][i])}' for s in c["series"] if s["values"][i] is not None]
        pts.append((x(d), f'{d.day} {MONTHS[d.month - 1]} {d.year}: ' + ", ".join(vals) + f'; {words["none"].lower()} {pct(c["no_majority"][i])}'))
    label = f'{words["contests"][c["contest"]]}: {words["alt"]}'
    swatch = "".join(f'<span><i style="background:var(--{SERIES[i % 4]})"></i>{E(s["full"])}</span>' for i, s in enumerate(c["series"]))
    swatch += f'<span><i class="dash"></i>{E(words["none"])}</span>'
    others = f'<p class="tiny">{E(words["others"])} {E(", ".join(c["others"]))}.</p>' if c["others"] else ""
    won = f'<p class="tiny">{E(words["nominee"].format(name=c["nominee"], date=long_date(c["secured"])))}</p>' if c["nominee"] else ""
    return (f'<figure class="fitpanel"><figcaption>{E(words["contests"][c["contest"]])}</figcaption>'
            f'{frame(W, H, "".join(body), label, pts)}<p class="fitread" aria-live="polite"></p>'
            f'<div class="fitkey">{swatch}</div>{won}{others}</figure>')


def long_date(s):
    d = date.fromisoformat(s)
    return f"{d.day} {['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][d.month - 1]} {d.year}"


def primaries(data, words):
    panels = "".join(primary_panel(c, words) for c in data)
    rows = []
    for c in data:
        for i, d in enumerate(c["days"]):
            if i % 7 == 0 or i == len(c["days"]) - 1:
                rows.append([words["contests"][c["contest"]], d,
                             "; ".join(f'{s["name"]} {pct(s["values"][i])}' for s in c["series"] if s["values"][i] is not None),
                             pct(c["no_majority"][i])])
    return (f'<div class="fitgrid">{panels}</div>'
            + table(["Race", "Day", "Chance of a pledged majority", words["none"]], rows, words["table"]))


# ---------------------------------------------------------------- President: the chance at four distances

def president_panel(e, words):
    W, H, L, R, T, B = 250, 178, 30, 206, 10, 140
    x = lambda d: L + (100 - d) / 93 * (R - L)
    y = lambda v: B - v * (B - T)
    body = [yaxis(L, R, y, (0, .25, .5, .75, 1), lambda v: f"{v:.0%}" if v in (0, .5, 1) else ""),
            f'<line class="half" x1="{L}" x2="{R}" y1="{y(.5):.1f}" y2="{y(.5):.1f}"/>']
    for d in (100, 60, 30, 7):
        xx = x(d)
        body.append(f'<line class="tick" x1="{xx:.1f}" x2="{xx:.1f}" y1="{B}" y2="{B + 4}"/>'
                    f'<text class="ax" x="{xx:.1f}" y="{B + 15}" text-anchor="middle">{d}</text>')
    body.append(f'<text class="ax" x="{(L + R) / 2:.1f}" y="{H - 4}" text-anchor="middle">{E(words["xlab"])}</text>')
    P = e["points"]
    pts = [(x(p["days"]), y(p["p_dem"])) for p in P]
    if len(pts) > 1:
        body.append(f'<path class="line" stroke="var(--dem)" d="M' + "L".join(f"{a:.1f},{b:.1f}" for a, b in pts) + '"/>')
    for (a, b) in pts:
        body.append(f'<circle class="dot" cx="{a:.1f}" cy="{b:.1f}" r="4" fill="var(--dem)"/>')
    body.append(f'<text class="fend" x="{R + 8}" y="{pts[-1][1] + 4:.1f}">{pct(P[-1]["p_dem"])}</text>')
    dem = words["dems"][str(e["year"])]
    res = words["won" if e["dem_won"] else "lost"].format(name=dem, count=e["dem_count"])
    read = [(x(p["days"]), f'{p["days"]} days out: {dem} {pct(p["p_dem"])} to reach 270; median {p["median"]} electoral votes '
                           f'(80% range {p["p10"]} to {p["p90"]})') for p in P]
    label = f'{e["year"]}: {words["alt"].format(name=dem)} {res}'
    return (f'<figure class="fitpanel"><figcaption>{e["year"]} <span class="muted">· {E(res)}</span></figcaption>'
            f'{frame(W, H, "".join(body), label, read)}<p class="fitread" aria-live="polite"></p></figure>')


def president(data, words):
    panels = "".join(president_panel(e, words) for e in data)
    rows = [[str(e["year"]), str(p["days"]), pct(p["p_dem"]), str(p["median"]), f'{p["p10"]} to {p["p90"]}',
             str(e["dem_count"])] for e in data for p in e["points"]]
    key = f'<div class="fitkey"><span><i style="background:var(--dem)"></i>{E(words["series"])}</span></div>'
    return (f'<div class="fitgrid four">{panels}</div>{key}'
            + table(["Election", "Days out", "Democrat reaches 270", "Median electoral votes", "80% range", "Democrat won"], rows, words["table"]))


# ---------------------------------------------------------------- the snapshots: forecast chance against the share won

def calibration(data, words):
    W, H, L, R, T, B = 300, 270, 40, 284, 12, 232
    x = lambda v: L + v * (R - L)
    y = lambda v: B - v * (B - T)
    ticks = (0, .25, .5, .75, 1)
    body = [yaxis(L, R, y, ticks, lambda v: f"{v:.0%}")]
    for v in ticks:
        body.append(f'<line class="grid" x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{T}" y2="{B}"/>'
                    f'<text class="ax" x="{x(v):.1f}" y="{B + 15}" text-anchor="middle">{v:.0%}</text>')
    body.append(f'<line class="half" x1="{x(0)}" y1="{y(0)}" x2="{x(1)}" y2="{y(1)}"/>')
    body.append(f'<text class="ax" x="{(L + R) / 2:.1f}" y="{H - 4}" text-anchor="middle">{E(words["xlab"])}</text>')
    body.append(f'<text class="ax" transform="translate(11 {(T + B) / 2:.1f}) rotate(-90)" text-anchor="middle">{E(words["ylab"])}</text>')
    nmax = max(b["n"] for b in data["bins"])
    read = []
    for b in data["bins"]:
        r = 3.5 + 6 * (b["n"] / nmax) ** .5
        body.append(f'<circle class="dot" cx="{x(b["forecast"]):.1f}" cy="{y(b["won"]):.1f}" r="{r:.1f}" fill="var(--tint)"/>')
        read.append((x(b["forecast"]), f'Forecast {b["lo"]:.0%} to {b["hi"]:.0%}: {b["n"]} races, average forecast '
                                       f'{b["forecast"]:.0%}; the Democrat won {b["wins"]} ({b["won"]:.0%})'))
    span = f'{data["cycles"][0]} to {data["cycles"][-1]}'
    label = words["alt"].format(n=data["races"], span=span)
    rows = [[f'{b["lo"]:.0%} to {b["hi"]:.0%}', str(b["n"]), f'{b["forecast"]:.1%}', str(b["wins"]), f'{b["won"]:.1%}'] for b in data["bins"]]
    key = (f'<div class="fitkey"><span><i class="dot" style="background:var(--tint)"></i>{E(words["series"])}</span>'
           f'<span><i class="dash"></i>{E(words["diag"])}</span></div>')
    cap = words["caption"].format(n=format(data["races"], ","), span=span)
    return (f'<div class="fitgrid one"><figure class="fitpanel"><figcaption>{E(cap)}</figcaption>'
            f'{frame(W, H, "".join(body), label, read, " sq")}<p class="fitread" aria-live="polite"></p></figure></div>{key}'
            + table(["Forecast chance", "Races", "Average forecast", "Democrat won", "Share won"], rows, words["table"]))


def scatter(races, words, title, lim):
    W, H, L, R, T, B = 300, 270, 40, 284, 12, 232
    x = lambda v: L + (v + lim) / (2 * lim) * (R - L)
    y = lambda v: B - (v + lim) / (2 * lim) * (B - T)
    ticks = [v for v in range(-lim, lim + 1, lim // 2)]
    fmt = lambda v: f"{v:+d}" if v else "0"
    body = [yaxis(L, R, y, ticks, fmt)]
    for v in ticks:
        body.append(f'<line class="grid" x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{T}" y2="{B}"/>'
                    f'<text class="ax" x="{x(v):.1f}" y="{B + 15}" text-anchor="middle">{fmt(v)}</text>')
    body.append(f'<line class="half" x1="{x(-lim)}" y1="{y(-lim)}" x2="{x(lim)}" y2="{y(lim)}"/>')
    body.append(f'<text class="ax" x="{(L + R) / 2:.1f}" y="{H - 4}" text-anchor="middle">{E(words["xlab"])}</text>')
    body.append(f'<text class="ax" transform="translate(11 {(T + B) / 2:.1f}) rotate(-90)" text-anchor="middle">{E(words["ylab"])}</text>')
    read = []
    for r in sorted(races, key=lambda r: r["forecast"]):
        a, b = max(-lim, min(lim, r["forecast"])), max(-lim, min(lim, r["actual"]))
        fill = 'fill="var(--tint)"' if r["polled"] else 'fill="var(--surface)" stroke="var(--tint)"'
        body.append(f'<circle class="dot" cx="{x(a):.1f}" cy="{y(b):.1f}" r="4" {fill}/>')
        read.append((x(a), y(b), f'{r["race"]}: forecast {r["forecast"]:+.1f}, result {r["actual"]:+.1f}'
                           + (" (polled)" if r["polled"] else "")))
    return (f'<figure class="fitpanel"><figcaption>{E(title)}</figcaption>'
            f'{frame(W, H, "".join(body), title + ": " + words["alt"], read, " sq")}<p class="fitread" aria-live="polite"></p></figure>')


def specials(data, words):
    lim = 80
    out = scatter(data["house"], words, words["house"].format(n=len(data["house"])), lim)
    out += scatter(data["senate"], words, words["senate"].format(n=len(data["senate"])), lim)
    key = (f'<div class="fitkey"><span><i class="dot" style="background:var(--tint)"></i>{E(words["polled"])}</span>'
           f'<span><i class="dot hollow"></i>{E(words["unpolled"])}</span><span><i class="dash"></i>{E(words["diag"])}</span></div>')
    rows = [[k, r["race"], r["date"], f'{r["forecast"]:+.1f}', f'{r["actual"]:+.1f}', "yes" if r["polled"] else "no"]
            for k in ("house", "senate") for r in data[k]]
    rows = [["House" if r[0] == "house" else "Senate"] + r[1:] for r in rows]
    return (f'<div class="fitgrid">{out}</div>{key}<p class="tiny">{E(words["clip"].format(lim=lim))}</p>'
            + table(["Chamber", "Race", "Date", "Forecast margin", "Result", "Polls"], rows, words["table"]))


# ---------------------------------------------------------------- SI-13: endorsements beside the polls, three races

PAIR = ("ochre", "teal")   # two candidates a panel; navy (--tint) reads too grey for a pair of lines (dataviz check)


def endorsement_panel(c, words):
    W, H, L, R, T, B = 380, 246, 30, 252, 32, 216
    days = [date.fromisoformat(d) for d in c["days"]]
    n0, n1 = days[0].toordinal(), days[-1].toordinal()
    x = lambda d: L + (d.toordinal() - n0) / max(n1 - n0, 1) * (R - L)
    y = lambda v: B - v / 100 * (B - T)
    body = [yaxis(L, R, y, (0, 25, 50, 75, 100), lambda v: f"{v}%" if v in (0, 50, 100) else "")]
    for yr in range(days[0].year, days[-1].year + 1):           # month ticks
        for mo in range(1, 13):
            d = date(yr, mo, 1)
            if days[0] <= d <= days[-1]:
                xx = x(d)
                body.append(f'<line class="tick" x1="{xx:.1f}" x2="{xx:.1f}" y1="{B}" y2="{B + 4}"/>'
                            f'<text class="ax" x="{xx:.1f}" y="{B + 15}" text-anchor="middle">{MONTHS[mo - 1]}</text>')
    for k, ev in enumerate(words["events"].get(c["contest"], [])):   # the dates the text names, labels staggered
        xx = x(date.fromisoformat(ev["date"]))
        body.append(f'<line class="mark" x1="{xx:.1f}" x2="{xx:.1f}" y1="{T - (12 if k % 2 else 2)}" y2="{B}"/>'
                    f'<text class="ax" x="{xx:.1f}" y="{T - (16 if k % 2 else 6)}" text-anchor="middle">{E(ev["label"])}</text>')
    ends = []
    for i, s in enumerate(c["series"]):
        col = f"var(--{PAIR[i]})"
        for kind, dash in (("endorsements", ""), ("polls", ' stroke-dasharray="4 3"')):
            pts = [(x(d), y(v)) for d, v in zip(days, s[kind]) if v is not None]
            if not pts:
                continue
            body.append(f'<path class="line" d="M' + "L".join(f"{a_:.1f},{b_:.1f}" for a_, b_ in pts) + f'" stroke="{col}"{dash}/>')
            last = next(v for v in reversed(s[kind]) if v is not None)
            ends.append((f'{s["name"]}, {words[kind]} {last:.0f}%', pts[-1][1]))
    ys = spread([e[1] for e in ends], 12, T + 4, B)
    for (text, _), yy in zip(ends, ys):
        body.append(f'<text class="fend" x="{R + 6}" y="{yy + 4:.1f}">{E(text)}</text>')
    pts = []
    for k, d in enumerate(days):
        parts = [f'{s["name"]}, {words["endorsements"]} {s["endorsements"][k]:.0f}%, {words["polls"]} {s["polls"][k]:.0f}%'
                 for s in c["series"] if s["endorsements"][k] is not None and s["polls"][k] is not None]
        pts.append((x(d), f'{d.day} {MONTHS[d.month - 1]} {d.year}: ' + "; ".join(parts)))
    label = f'{words["contests"][c["contest"]]}: {words["alt"]}'
    return (f'<figure class="fitpanel"><figcaption>{E(words["contests"][c["contest"]])}</figcaption>'
            f'{frame(W, H, "".join(body), label, pts)}<p class="fitread" aria-live="polite"></p></figure>')


def endorsements(data, words):
    panels = "".join(endorsement_panel(c, words) for c in data)
    key = (f'<div class="fitkey"><span><i style="background:var(--text-3)"></i>{E(words["solid"])}</span>'
           f'<span><i class="dash"></i>{E(words["dashed"])}</span></div>')
    rows = []
    for c in data:
        for k, d in enumerate(c["days"]):
            if k % 7 == 0 or k == len(c["days"]) - 1:
                for s in c["series"]:
                    if s["endorsements"][k] is not None:
                        rows.append([words["contests"][c["contest"]], d, s["full"], f'{s["endorsements"][k]:.1f}%',
                                     f'{s["polls"][k]:.1f}%' if s["polls"][k] is not None else ""])
    return (f'<div class="fitgrid">{panels}</div>{key}'
            + table(["Race", "Day", "Candidate", words["table_e"], words["table_p"]], rows, words["table"]))


DRAW = {"primaries": primaries, "president": president, "calibration": calibration, "specials": specials,
        "endorsements": endorsements}

# The pointer's readout: the nearest point's line under the chart, and a thin rule at it. Keys and touch both work.
FIT_SCRIPT = """<script>(function(){document.querySelectorAll('svg.fitsvg').forEach(function(s){var d=JSON.parse(s.getAttribute('data-read')),
o=s.parentNode.querySelector('.fitread'),c=s.querySelector('.cross'),v=s.viewBox.baseVal;if(!d.x.length)return;
function show(i){o.textContent=d.t[i];c.setAttribute('x1',d.x[i]);c.setAttribute('x2',d.x[i]);c.setAttribute('y1',0);c.setAttribute('y2',v.height);c.style.display='block';}
function at(e){var r=s.getBoundingClientRect(),px=(e.clientX-r.left)/r.width*v.width,py=(e.clientY-r.top)/r.height*v.height,b=0,best=1e9;
for(var i=0;i<d.x.length;i++){var q=d.y?Math.hypot(d.x[i]-px,d.y[i]-py):Math.abs(d.x[i]-px);if(q<best){best=q;b=i;}}show(b);}
s.addEventListener('pointermove',at);s.addEventListener('pointerdown',at);
s.addEventListener('pointerleave',function(){o.textContent='';c.style.display='none';});
s.setAttribute('tabindex','0');var k=-1;s.addEventListener('keydown',function(e){if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
k=Math.max(0,Math.min(d.x.length-1,k+(e.key==='ArrowRight'?1:-1)));show(k);e.preventDefault();}});});})();</script>
"""


def section(m, data):
    """The model's fit charts: its words from model.json, its numbers from model_fit_charts.json."""
    F = m.get("fit")
    if not F:
        return ""
    chart = DRAW[F["draw"]](data[F["data"]], F["words"])
    notes = "".join(f"<li>{E(x)}</li>" for x in F.get("notes", []))
    return (f'<h3 id="fit">{E(F["head"])}</h3>\n<p>{E(F["text"])}</p>\n'
            f'<p class="fitlabel"><b>{E(F["label_head"])}</b> {E(F["label"])}</p>\n{chart}\n'
            + (f'<ul class="list small muted">{notes}</ul>\n' if notes else ""))
