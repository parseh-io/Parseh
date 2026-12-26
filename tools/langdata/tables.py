#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The tables of docs/language-data/: which language has which kind of data, counted from what is on disk.

    python3 tools/langdata/tables.py            # write them into the pages and the index
    python3 tools/langdata/tables.py --check    # say which are out of date; non-zero if any is
    python3 tools/langdata/tables.py --branches # count the comparisons with one language's code, per module (printed only)

A page holds its table between `<!-- languages:begin -->` and `<!-- languages:end -->`.  Everything outside the two
marks is written by hand.  The kinds are declared in docs/language-data/kinds.json.  Standard library only."""
import ast
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOCS = os.path.join(ROOT, "docs", "language-data")
BEGIN, END = "<!-- languages:begin -->", "<!-- languages:end -->"


def manifest():
    with open(os.path.join(DOCS, "kinds.json"), encoding="utf-8") as f:
        return json.load(f)


def _json(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def registry():
    return {c: r for c, r in _json("lib/languages.json").items() if not c.startswith("_")}


def keys():
    """Every language, each followed by its varieties: fa, ar, ar.egy, ..."""
    out = []
    for code, row in registry().items():
        out.append(code)
        out += ["%s.%s" % (code, v["key"]) for v in row.get("varieties") or ()]
    return out


def tree():
    """Every file of the checkout, tracked or new, not ignored; relative, with slashes."""
    got = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True)
    if got.returncode == 0 and got.stdout:
        return sorted(f for f in set(got.stdout.splitlines()) if os.path.isfile(os.path.join(ROOT, f)))
    out = []
    for top in ("lib", "data", "docs", "markdown"):
        for folder, _dirs, names in os.walk(os.path.join(ROOT, top)):
            out += [os.path.relpath(os.path.join(folder, n), ROOT).replace(os.sep, "/") for n in names
                    if not n.endswith(".pyc")]
    return sorted(out)


def files(kind, names=None):
    """[(path, key or None)] of one kind."""
    out = []
    for f in names if names is not None else tree():
        for p in kind["files"]:
            m = re.fullmatch(p, f)
            if m:
                out.append((f, m.groupdict().get("code")))
                break
    return out


def _pins():
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    import alignerpins
    import analysispins
    import opusmtpins
    import sentmodelpins
    out = {}

    def add(code, what):
        out.setdefault(code, []).append(what)
    for c in analysispins.UDPIPE_MODELS:
        add(c, "UDPipe model")
    for c in alignerpins.ALIGN_PINS:
        add(c, "aligner")
    opus = {}                                           # one model may serve several directions
    for d in sorted(d for pin in opusmtpins.PINS.values() for d in pin["directions"]):
        for c in d.split("-"):
            opus.setdefault(c, []).append("`%s`" % d)
    for c, ds in opus.items():
        add(c, "OPUS-MT " + ", ".join(ds))
    for c in sentmodelpins.LANGUAGES:
        add(c, "sentence model")
    return out


def _outside():
    """What lib/outside/collect.py offers each language: asked of the program, since some collections are in the code
    and not in a file.  English is asked with every other language on the other side."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    from outside import collect
    out = {}
    for c in registry():
        for o in ([x for x in registry() if x != "en"] if c == "en" else ["en"]):
            for e in collect.offered(c, o):
                if e["name"] not in out.setdefault(c, []):
                    out[c].append(e["name"])
    return out


def cover(kind, names=None):
    """{key: [what it has, ...]} for one kind: what the table says, from the files themselves."""
    by, out = kind["by"], {}
    if by == "name":
        for f, code in files(kind, names):
            if code:
                out.setdefault(code, []).append("`%s`" % f)
    elif by == "keys":
        doc = _json(kind["files"][0].replace("\\", ""))
        for k in doc:
            if re.fullmatch(r"[a-z]{2,3}", k):
                out[k] = ["its block" if kind["key"] == "letters" else "its row"]
    elif by == "rows":
        doc = _json(kind["files"][0].replace("\\", ""))
        n = {}
        for r in doc.get("dicts") or doc.get("sentences"):
            n.setdefault(r["lang"], []).append(r.get("name"))
        for k, v in n.items():
            out[k] = v if v[0] else ["%d sentence%s" % (len(v), "" if len(v) == 1 else "s")]
    elif by == "pairs":
        for f, what in (("lib/glosspairs.json", "line"), ("lib/glossquality.json", "measured")):
            seen = {}
            for r in _json(f)["rows"]:
                k = r["pair"].split("-")[0] + ("." + r["variety"] if r.get("variety") else "")
                g = r["pair"].split("-")[1]
                if g not in seen.setdefault(k, []):
                    seen[k].append(g)
            for k, gs in seen.items():
                out.setdefault(k, []).append("%s: into %s" % (what, ", ".join(gs)))
    elif by == "models":
        for m in _json("lib/speechmodels.json")["models"]:
            langs = m.get("languages") or m.get("language") or ()
            for c in [langs] if isinstance(langs, str) else langs:
                out.setdefault(c, []).append("`%s`" % m["id"])
    elif by == "outside":
        out = _outside()
    elif by == "pins":
        out = _pins()
    known = set(keys())
    return {k: v for k, v in out.items() if k in known}


def table(kind, names=None):
    has, reg = cover(kind, names), registry()
    lines = ["| language | key | has |", "|---|---|---|"]
    varied = any("." in k for k in has)
    for k in keys():
        base, dot, v = k.partition(".")
        if dot and not varied:
            continue
        name = reg[base]["name"]
        if dot:
            name += ", " + next(x["name"] for x in reg[base]["varieties"] if x["key"] == v)
        lines.append("| %s | `%s` | %s |" % (name, k, "; ".join(has[k]) if k in has else "—"))
    lack = [k for k in reg if k not in has]
    lines += ["", "Without one: %s." % (", ".join("`%s`" % k for k in lack) if lack else "none")]
    return "\n".join(lines)


def index(man, names=None):
    reg = registry()
    lines = ["| kind | a file alone is enough | %s |" % " | ".join(reg), "|---|---|%s" % ("---|" * len(reg))]
    for k in man["kinds"]:
        has = cover(k, names)
        lines.append("| [%s](%s) | %s | %s |" % (k["title"], k["page"], "yes" if k["alone"] else "no",
                                                 " | ".join("●" if c in has else "·" for c in reg)))
    return "\n".join(lines)


def _items(n):
    """The strings a literal holds: a dict's keys, a set's or a tuple's members, "fa ar".split()."""
    def val(x):
        return x.value if isinstance(x, ast.Constant) else None
    if isinstance(n, ast.Dict):
        return [val(k) for k in n.keys]
    if isinstance(n, (ast.Set, ast.Tuple, ast.List)):
        return [val(e) for e in n.elts]
    if isinstance(n, ast.Call) and getattr(n.func, "id", "") in ("frozenset", "set", "tuple", "dict") and n.args:
        return _items(n.args[0])
    if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "split" and isinstance(val(n.func.value), str):
        return val(n.func.value).split()
    return []


def in_code(names=None):
    """[(module, constant, [language, ...])]: the module-level tables and lists of the Python code that are keyed by
    language: at least three in four of what they hold are codes of the registry."""
    codes, out = list(registry()), []
    for f in names if names is not None else tree():
        if not re.fullmatch(r"(?:lib|youtube/lib|markdown/exlex)/(?:[\w-]+/)*\w+\.py", f):
            continue
        with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
            body = ast.parse(fh.read()).body
        for n in body:
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
                held = _items(n.value)
                has = [c for c in codes if c in held]
                # fa, tr and en are also the names of a chunk's fields (lib/texesc.py TEXT_FIELDS): not languages there
                if has and not n.targets[0].id.endswith("FIELDS") and sum(x in codes for x in held) * 4 >= len(held) * 3:
                    out.append((f, n.targets[0].id, has))
    return out


def code_table(names=None):
    codes, rows = list(registry()), in_code(names)
    lines = ["%d tables in %d modules." % (len(rows), len({r[0] for r in rows})), "",
             "| module | table | %s |" % " | ".join(codes), "|---|---|%s" % ("---|" * len(codes))]
    for f, name, has in rows:
        lines.append("| `%s` | `%s` | %s |" % (f, name, " | ".join("●" if c in has else "·" for c in codes)))
    return "\n".join(lines)


ASKS = {"code", "gloss", "g", "G", "lang", "bc", "key", "c", "base", "base_code", "k", "src_lang", "use_gloss", "_code", ""}


def branches(names=None):
    """{module: how many comparisons of a language with one named language, or a few, it makes} (code == "fa",
    gloss in ("en", "it")): counted from the code's shape, so near the truth and not exact."""
    codes, out = set(registry()), {}
    for f in names if names is not None else tree():
        if not re.fullmatch(r"(?:lib|youtube/lib)/(?:[\w-]+/)*\w+\.py", f):
            continue
        with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
            nodes = ast.walk(ast.parse(fh.read()))
        for n in nodes:
            if not (isinstance(n, ast.Compare) and len(n.ops) == 1):
                continue
            for a, b in ((n.left, n.comparators[0]), (n.comparators[0], n.left)):
                held = [b.value] if isinstance(b, ast.Constant) else \
                    _items(b) if isinstance(b, (ast.Tuple, ast.Set, ast.List)) else []
                if held and all(isinstance(x, str) and x.split(".")[0] in codes for x in held) \
                        and getattr(a, "id", getattr(a, "attr", "")) in ASKS:
                    out[f] = out.get(f, 0) + 1
    return out


def put(text, tab):
    a, b = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:a] + "\n" + tab + "\n" + text[b:]


def pages():
    """[(path, what it holds, what it should hold)] of every page that exists."""
    man, names, out = manifest(), tree(), []
    todo = [("README.md", index(man, names)), ("in-code.md", code_table(names))]
    todo += [(k["page"], table(k, names)) for k in man["kinds"]]
    for page, tab in todo:
        p = os.path.join(DOCS, page)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                text = f.read()
            out.append((p, text, put(text, tab)))
    return out


def main():
    if "--branches" in sys.argv:
        got = branches()
        for f, n in sorted(got.items(), key=lambda x: (-x[1], x[0])):
            print("%4d  %s" % (n, f))
        print("%4d  in %d modules" % (sum(got.values()), len(got)))
        return 0
    stale = [(p, new) for p, old, new in pages() if old != new]
    for p, new in stale:
        print(("out of date: " if "--check" in sys.argv else "written: ") + os.path.relpath(p, ROOT))
        if "--check" not in sys.argv:
            with open(p, "w", encoding="utf-8") as f:
                f.write(new)
    return 1 if stale and "--check" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
