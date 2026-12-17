"""Read a JavaScript object or array literal, as minifiers write data modules, without running any script.

Handles objects with quoted or bare keys, arrays, single- or double-quoted strings with escapes, numbers, true,
false, null, the minified !0 and !1, and void 0. Anything else (a function, a variable) raises ValueError, so a
module that is not plain data is refused rather than guessed at.

    value, end = parse(text, start)     # start: index of the opening { or [
"""
import re

_NUM = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_IDENT = re.compile(r"[A-Za-z_$][\w$]*")
_ESC = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _ws(s, i):
    while i < len(s) and s[i] in " \t\r\n":
        i += 1
    return i


def _string(s, i):
    q, i, out = s[i], i + 1, []
    while True:
        c = s[i]
        if c == q:
            return "".join(out), i + 1
        if c == "\\":
            n = s[i + 1]
            if n == "u":
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            if n == "x":
                out.append(chr(int(s[i + 2:i + 4], 16)))
                i += 4
                continue
            if n in "\r\n":   # line continuation
                i += 2
                continue
            out.append(_ESC.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1


def parse(s, i=0):
    i = _ws(s, i)
    c = s[i]
    if c == "{":
        obj, i = {}, _ws(s, i + 1)
        if s[i] == "}":
            return obj, i + 1
        while True:
            i = _ws(s, i)
            if s[i] in "\"'":
                key, i = _string(s, i)
            else:
                m = _NUM.match(s, i) or _IDENT.match(s, i)
                if not m:
                    raise ValueError(f"bad key at {i}: {s[i:i + 30]!r}")
                key, i = m.group(0), m.end()
            i = _ws(s, i)
            if s[i] != ":":
                raise ValueError(f"expected ':' at {i}: {s[i:i + 30]!r}")
            obj[key], i = parse(s, i + 1)
            i = _ws(s, i)
            if s[i] == ",":
                i += 1
                continue
            if s[i] == "}":
                return obj, i + 1
            raise ValueError(f"expected ',' or '}}' at {i}: {s[i:i + 30]!r}")
    if c == "[":
        arr, i = [], _ws(s, i + 1)
        if s[i] == "]":
            return arr, i + 1
        while True:
            v, i = parse(s, i)
            arr.append(v)
            i = _ws(s, i)
            if s[i] == ",":
                i += 1
                continue
            if s[i] == "]":
                return arr, i + 1
            raise ValueError(f"expected ',' or ']' at {i}: {s[i:i + 30]!r}")
    if c in "\"'":
        return _string(s, i)
    if s.startswith("!0", i):
        return True, i + 2
    if s.startswith("!1", i):
        return False, i + 2
    if s.startswith("void 0", i):
        return None, i + 6
    for word, val in (("true", True), ("false", False), ("null", None)):
        if s.startswith(word, i) and not (_IDENT.match(s, i).group(0) != word):
            return val, i + len(word)
    m = _NUM.match(s, i)
    if m:
        txt = m.group(0)
        return (float(txt) if any(ch in txt for ch in ".eE") else int(txt)), m.end()
    raise ValueError(f"not a data literal at {i}: {s[i:i + 30]!r}")


def module_exports(js, marker):
    """The data literal assigned by the first `<x>.exports=` that is immediately followed by `marker`
    (for example '{endorsements:[' or '[{election:"1980R"'), parsed."""
    m = re.search(r"\b\w\.exports=" + re.escape(marker), js)
    if not m:
        return None
    start = m.end() - len(marker)
    return parse(js, start)[0]
