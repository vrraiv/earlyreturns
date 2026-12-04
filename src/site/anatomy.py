"""The Joint model's page, in place of a flow chart: the model drawn as one thing, how it is fitted, and how it differs
from the Stepwise model. Used by src/site/model.py for a model that has `anatomy` in src/site/model.json.

A Stepwise model is a pipeline, and its flow chart draws one. The Joint model has no order of steps, so the same chart
would mislead. Three figures replace it:

  the model    what the model estimates, as a stack of parts that add up to what a poll shows, inside one box. The data
               sits on either side of the part it bears on: this election's on the left, earlier elections' (dashed) on
               the right. Built in HTML, as the flow chart is, so the words wrap and the columns fold on a narrow screen.
  the fit      the tools in order (NumPyro, JAX, NUTS, the checks) with a labelled arrow between each pair, a sketch of
               what the sampler does, and a list of terms.
  the two      two small panels (what one simulated election varies in each kind of model) and a table. The
              Stepwise page carries a short form (brief): its own sentence, the same two panels and a link here.

Every word and every figure quoted is in model.json. The two drawings are sketches of the mechanism and are labelled
as such; their shapes are fixed numbers below, with no random draw, so a rebuild writes the same bytes.
"""
from math import cos, exp, pi, radians, sin

from landing import E

ARROW = '<span class="{}" aria-hidden="true"></span>'


# ---------------------------------------------------------------- the model: one box, the data on either side

def chips(items, cls, row, label):
    """The data that bears on a part. `label` names the column; it is shown only on a narrow screen, where the
    columns fold and the data sits inside its part."""
    if not items:
        return ""
    lis = "".join(f'<li><b>{E(x["t"])}</b>' + (f'<span>{E(x["d"])}</span>' if x.get("d") else "") + "</li>" for x in items)
    return f'<ul class="jin {cls}" style="grid-row:{row}" data-label="{E(label)}">{lis}</ul>'


def structure(A):
    S = A["model"]
    rows = S["layers"] + [dict(S["sum"], kind="sum")]
    n = len(rows)
    cells = [f'<div class="colhead c1">{E(S["cols"]["now"])}</div><div class="colhead c2">{E(S["cols"]["mid"])}</div>'
             f'<div class="colhead c3">{E(S["cols"]["past"])}</div><div class="jbox" style="grid-row:2 / span {n}"></div>']
    for i, L in enumerate(rows, 2):
        kind = L.get("kind", "part")
        sign = (f'<span class="jsign{" txt" if len(L["sign"]) > 1 else ""}" aria-hidden="true">{E(L["sign"])}</span>'
                if L.get("sign") else "")
        fit = f'<p class="fit">{E(L["fit"])}</p>' if L.get("fit") else ""
        arrows = (ARROW.format("arr-r") if L.get("now") else "") + (ARROW.format("arr-l") if L.get("past") else "")
        # one wrapper per part: on a wide screen it is laid flat (display: contents), so the part and its data take
        # their own columns of the grid; on a narrow one it is the part's box, with its data inside
        data = chips(L.get("now"), "now", i, S["cols"]["now"]) + chips(L.get("past"), "past", i, S["cols"]["past"])
        cells.append(f'<div class="jlayer {kind}"><div class="jcard" style="grid-row:{i}">{sign}<h5>{E(L["title"])}</h5>'
                     f'<p>{E(L["text"])}</p>{fit}{arrows}</div>{data}</div>')
    given = "".join(f"<li>{E(x)}</li>" for x in S["given"]["items"])
    key = "".join(f'<span><i class="{c}"></i>{E(t)}</span>' for c, t in (("", S["key"]["now"]), ("past", S["key"]["past"])))
    return (f'<p class="flowkey">{key}</p><div class="jm">{"".join(cells)}</div>'
            f'<div class="jgiven"><span>{E(S["given"]["label"])}</span><ul>{given}</ul></div>'
            f'<p class="small muted">{E(S["caption"])}</p>')


# ---------------------------------------------------------------- the fit: the tools in order, and the sampler

def stages(G):
    out = []
    for s in G["stages"]:
        to = f'<span class="jto" aria-hidden="true"><i>{E(s["to"])}</i></span>' if s.get("to") else ""
        out.append(f'<li><span class="tag">{E(s["tag"])}</span><h5>{E(s["title"])}</h5><p>{E(s["text"])}</p>{to}</li>')
    return f'<ol class="jfit">{"".join(out)}</ol>'


# The sampler sketch. A ridge of settings that fit well (three nested ellipses, turned), a chain's warm-up coming in
# from outside, and its kept draws. Each move is an arc round the ridge, as a path that follows the gradient is.
SK_W, SK_H = 440, 300
SK_C, SK_R, SK_TURN = (265, 142), (150, 66), -18           # the ridge: centre, radii, degrees turned
SK_WARM = [(50, 256), (70, 228), (92, 206), (114, 190)]    # warm-up draws, coming in
SK_KEPT = [(.86, 185), (.5, 300), (.72, 80), (.36, 205)]   # kept draws: (share of the outer ellipse, angle)
SK_LAST = (.36, 205, .82, 400, 338)                        # the move drawn in full: from, to, and the angle of the draw kept


def sk(s, a):
    """A point at share s of the outer ellipse and angle a (degrees), in the drawing's own units."""
    u, v = s * SK_R[0] * cos(radians(a)), s * SK_R[1] * sin(radians(a))
    c, t = cos(radians(SK_TURN)), sin(radians(SK_TURN))
    return SK_C[0] + u * c - v * t, SK_C[1] + u * t + v * c


def arc(s0, a0, s1, a1, step=4):
    """The path of one move: round the ridge from one point to the next, forward, the share changing evenly."""
    while a1 <= a0:
        a1 += 360
    k = max(int((a1 - a0) / step), 1)
    return [sk(s0 + (s1 - s0) * i / k, a0 + (a1 - a0) * i / k) for i in range(k + 1)]


def path(points):
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in points)


def sketch(G):
    K, W = G["sketch"], G["sketch"]["labels"]
    cx, cy = SK_C
    b = [f'<line class="axis" x1="24" y1="{SK_H - 22}" x2="{SK_W - 8}" y2="{SK_H - 22}"/><line class="axis" x1="24" y1="{SK_H - 22}" x2="24" y2="10"/>',
         f'<text class="ax" x="{SK_W - 8}" y="{SK_H - 8}" text-anchor="end">{E(W["x"])}</text>',
         f'<text class="ax" x="14" y="12" text-anchor="end" transform="rotate(-90 14 12)">{E(W["y"])}</text>']
    for k, f in enumerate((1, .66, .33)):
        b.append(f'<ellipse class="ridge r{k}" cx="{cx}" cy="{cy}" rx="{SK_R[0] * f:.1f}" ry="{SK_R[1] * f:.1f}" transform="rotate({SK_TURN} {cx} {cy})"/>')
    first = sk(*SK_KEPT[0])
    b.append(f'<path class="warm" d="{path(SK_WARM + [first])}"/>')
    b += [f'<circle class="wdot" cx="{x}" cy="{y}" r="3.5"/>' for x, y in SK_WARM]
    for p, q in zip(SK_KEPT, SK_KEPT[1:]):                  # the earlier moves, drawn light
        b.append(f'<path class="move" d="{path(arc(*p, *q))}"/>')
    s0, a0, s1, a1, akeep = SK_LAST                          # one move in full: its small steps, where it stops, the draw kept
    full = arc(s0, a0, s1, a1, step=7)
    b.append(f'<path class="move on" d="{path(arc(s0, a0, s1, a1))}"/>')
    b += [f'<circle class="stepdot" cx="{x:.1f}" cy="{y:.1f}" r="1.9"/>' for x, y in full[1:-1]]
    ex, ey = full[-1]
    b.append(f'<line class="stop" x1="{ex - 6:.1f}" y1="{ey - 5:.1f}" x2="{ex + 6:.1f}" y2="{ey + 5:.1f}"/>')
    b += [f'<circle class="kdot" cx="{x:.1f}" cy="{y:.1f}" r="4"/>' for x, y in (sk(*p) for p in SK_KEPT)]
    kx, ky = sk(s0 + (s1 - s0) * (akeep - a0) / (a1 - a0), akeep)
    b.append(f'<circle class="kdot new" cx="{kx:.1f}" cy="{ky:.1f}" r="4.5"/>')
    d0 = sk(*SK_KEPT[0])
    edge = sk(1, 95)
    mx, my = full[6]
    place = {"fits": (236, 266, "middle"), "warm": (86, 242, "start"), "kept": (d0[0] - 14, d0[1] - 20, "end"),
             "move": (112, 26, "start"), "stop": (ex + 4, ey + 58, "middle"), "keep": (kx + 9, ky - 10, "start")}
    for key, (x, y, anchor) in place.items():
        spans = "".join(f'<tspan x="{x:.1f}" dy="{0 if i == 0 else 12}">{E(t)}</tspan>' for i, t in enumerate(W[key].split("|")))
        b.append(f'<text class="lab l-{key}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{spans}</text>')
    for x1, y1, x2, y2 in ((236, 255, edge[0], edge[1] + 3), (190, 42, mx - 2, my - 5), (ex + 4, ey + 47, ex + 4, ey + 9), (d0[0] - 12, d0[1] - 16, d0[0] - 4, d0[1] - 5)):   # leaders
        b.append(f'<line class="lead" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>')
    return (f'<figure class="jfig"><figcaption>{E(K["head"])} <span class="tag">{E(K["tag"])}</span></figcaption>'
            f'<svg class="jsvg" viewBox="0 0 {SK_W} {SK_H}" role="img" aria-label="{E(K["alt"])}">{"".join(b)}</svg>'
            f'<p class="tiny">{E(K["caption"])}</p></figure>')


def terms(items):
    return '<dl class="jterms">' + "".join(f"<dt>{E(x['t'])}</dt><dd>{E(x['d'])}</dd>" for x in items) + "</dl>"


# ---------------------------------------------------------------- beside the Stepwise model

BELL_W, BELL_H, BELL_BASE = 300, 132, 104
ONE = [(150, 36)]                                           # Stepwise: one centre, one spread (centre, spread)
MANY = [(118, 27), (136, 40), (150, 30), (161, 47), (178, 34), (146, 23), (168, 26)]   # Joint: a few draws, each its own


def bell(mu, sd, area=5200):
    """A normal curve of fixed area, so a narrow one stands taller, as a path from left to right along the base."""
    xs = [mu + sd * (i - 30) / 10 for i in range(61)]
    return path([(x, BELL_BASE - area / (sd * (2 * pi) ** .5) * exp(-((x - mu) / sd) ** 2 / 2)) for x in xs])


def panel(title, curves, cls, words):
    b = [f'<line class="axis" x1="10" y1="{BELL_BASE}" x2="{BELL_W - 10}" y2="{BELL_BASE}"/>',
         f'<text class="ax" x="{BELL_W / 2}" y="{BELL_BASE + 20}" text-anchor="middle">{E(words["x"])}</text>']
    for mu, sd in curves:
        b.append(f'<path class="bell {cls}" d="{bell(mu, sd)}"/><line class="mid {cls}" x1="{mu}" y1="{BELL_BASE}" x2="{mu}" y2="{BELL_BASE + 5}"/>')
    return (f'<figure class="jfig"><figcaption>{E(title["head"])}</figcaption>'
            f'<svg class="jsvg" viewBox="0 0 {BELL_W} {BELL_H}" role="img" aria-label="{E(title["alt"])}">{"".join(b)}</svg>'
            f'<p class="tiny">{E(title["note"])}</p></figure>')


def compare(A):
    C = A["compare"]
    head = "".join(f"<th>{E(h)}</th>" for h in C["cols"])
    body = "".join(f'<tr><th scope="row">{E(r["what"])}</th><td>{E(r["stepwise"])}</td><td>{E(r["joint"])}</td></tr>' for r in C["rows"])
    return (f'<p>{E(C["text"])}</p><div class="jpair">{panel(C["stepwise"], ONE, "s", C)}{panel(C["joint"], MANY, "j", C)}</div>'
            f'<p class="tiny">{E(C["caption"])}</p>'
            f'<div class="tablewrap"><table class="jtable"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def section(m, out_head):
    """The whole of it, for under the page's heading."""
    A = m["anatomy"]
    G = A["engine"]
    outs = "".join(f"<li>{E(o)}</li>" for o in A["outputs"])
    return (f'<p>{E(A["intro"])}</p>\n<h4 class="sub">{E(A["model"]["head"])}</h4>\n{structure(A)}\n'
            f'<h4 class="sub">{E(G["head"])}</h4>\n<p>{E(G["text"])}</p>{stages(G)}'
            f'<div class="jsplit">{sketch(G)}{terms(G["terms"])}</div>\n'
            f'<div class="jouts"><span>{E(out_head)}</span><ul>{outs}</ul></div>\n'
            f'<h4 class="sub" id="compare">{E(A["compare"]["head"])}</h4>\n{compare(A)}')


def brief(B, joint, href):
    """The comparison in short, for the Stepwise page: its own words (`B`), the Joint page's two panels, and a link
    to the full comparison there."""
    C = joint["anatomy"]["compare"]
    return (f'<h4 class="sub" id="compare">{E(B["head"])}</h4>\n<p>{E(B["text"])}</p>'
            f'<div class="jpair">{panel(C["stepwise"], ONE, "s", C)}{panel(C["joint"], MANY, "j", C)}</div>'
            f'<p class="tiny">{E(C["caption"])}</p><p class="small"><a href="{E(href)}">{E(B["link"])}</a></p>\n')
