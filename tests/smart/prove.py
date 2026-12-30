# SPDX-License-Identifier: GPL-3.0-or-later
"""EACH CHECK SHOWN ABLE TO FAIL (a0.8.8).  Internal: under tests/, which no release carries.

    python3 tests/smart/run.py --prove words             every fault of faults/*words*.json put into Parseh, one at a time, for
                                                         the one test it is kept with: each check it names must go red
    python3 tests/smart/run.py --prove words --find 8    then, for each check no fault reddens, one is looked for (8 rounds)

A test that cannot fail says nothing.  faults/<kind>-<file>.json keeps, for every check, a change of Parseh's own code
(a line taken away, a condition turned over, a number or a word changed) under which that check is red while the test
still runs, and Parseh with it: a fault that makes the page or the server fall down is not counted; without the change the same check is green (the ordinary run).  The files on disk are never
touched: the change is put in as the script is sent, or in the test's own process (broken.py).

WHERE THE FAULTS COME FROM.  --find asks which lines run in a test (the browser's and Python's own coverage), makes a
change in each, the lines that speak of what the test speaks of first, and keeps the few that redden the most.  A check
for which none is found is printed: either nothing can break it, and it should go, or its fault is written by hand.
One written by hand has a "why", and stays.  A check named by form ("phone: ...") is one check: a fault in one form proves it in all.
"""
import ast
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FORMS = r"(?:phone-sideways|tablet-sideways|tablet-768|tablet-1133|tablet-mouse|tablet|phone|split|desk|mobile|computer|app)"
AUTOMATIC = {"the page asked no other computer", "the page threw and logged no error", "the test ran to its end", "the server printed no traceback", "nothing of the test outlives it"}


def check_key(test, name):
    return (test["file"], re.sub(r"[,:] %s\b" % FORMS, "", test["name"]), re.sub(r"^(\w+ )?%s(, touch(?:ed)?)?: " % FORMS, r"\1", name))


def store(file):
    return HERE / "faults" / (file.replace("/", "-").rsplit(".", 1)[0] + "." + file.rsplit(".", 1)[1] + ".json")


# ---------------------------------------------------------------- the changes a line can have
STOP = set("""this that with from have what when where which there their then than been were will would await const return function
document querySelector querySelectorAll getBoundingClientRect every some filter length true false null undefined texts text
count shown press fill lacks notes page form each word words line lines same only over into after before under""".split())


def tokens(test):
    src = test.get("src") or ""
    return {w for x in re.findall(r"[^\W\d_][\w-]{3,}", src) for w in [x, *re.split(r"[-_]", x)] if len(w) > 3 if w not in STOP and w.lower() not in STOP}


def changes(file, line):
    """[(kind, the line changed)]"""
    out, s = [], line.strip()
    css = file.endswith(".css")
    if not s or s.startswith(("//", "/*", "*", "#", "import ", "from ")):
        return out
    if css:
        for m in re.finditer(r"([\w-]+)\s*:\s*([^;{}]+)(;|(?=\}))", line):
            out.append(("gone", line[:m.start()] + line[m.end():]))
        for m in re.finditer(r"(?<![\w#.])(\d+(?:\.\d+)?)(px|em|rem|%|vh|vw)", line):
            out.append(("number", line[:m.start(1)] + str(float(m.group(1)) * 3 + 7) + line[m.end(1):]))
            out.append(("number", line[:m.start(1)] + str(round(float(m.group(1)) / 3, 2)) + line[m.end(1):]))
        for m in list(re.finditer(r"\{", line))[:2]:
            for more in ("display:none!important;", "position:fixed;left:-300px;top:900px;", "min-width:2000px;"):
                out.append(("rule", line[:m.end()] + more + line[m.end():]))
        return out
    python = file.endswith(".py")
    m = re.search(r"\bif \(", line)
    if m and not python:
        depth, i = 0, m.end() - 1
        for i in range(m.end() - 1, len(line)):
            depth += {"(": 1, ")": -1}.get(line[i], 0)
            if not depth:
                break
        if not depth:
            out.append(("if", line[:m.end()] + "!(" + line[m.end():i] + ")" + line[i:]))
    if python and re.match(r"\s*(?:el)?if .*:\s*(#.*)?$", line):
        out.append(("if", re.sub(r"^(\s*(?:el)?if )(.*)(:\s*(?:#.*)?)$", r"\1not (\2)\3", line)))
    if not python and s.endswith(";") and re.match(r"[\w$.\[\]'\"()]+\s*(\(|=[^=]|\+=)", s) and not re.match(r"(var|let|const|return|else|if|for|case|function)\b", s):
        out.append(("gone", re.match(r"\s*", line).group(0) + ";"))
    if python and re.match(r"[\w.\[\]\"']+\s*(\(.*\)|=[^=].*|\+=.*)$", s) and "(" not in s[-1:] and s.count("(") == s.count(")"):
        out.append(("gone", re.match(r"\s*", line).group(0) + "pass"))
    if not python and re.match(r"return [^;]+;$", s):
        out.append(("return", line.replace(s, "return undefined;")))
    if python and re.match(r"return .+$", s) and s.count("(") == s.count(")") and s.count("{") == s.count("}") and s.count("[") == s.count("]"):
        out.append(("return", line.replace(s, "return None")))
    for a, b in ((" === ", " !== "), (" !== ", " === "), (" && ", " || "), (" || ", " && "), (" > ", " <= "), (" < ", " >= "),
                 (" + ", " - "), (" - ", " + ")) if not python else ((" == ", " != "), (" and ", " or "), (" not ", " "), (" > ", " <= "), (" < ", " >= "), (" in ", " not in ")):
        if a in line and not s.startswith("for"):
            out.append(("sign", line.replace(a, b, 1)))
    for m in list(re.finditer(r"(?<![\w.#'\"-])(\d+(?:\.\d+)?)(?![\w.'\"-])", line))[:2]:
        out.append(("number", line[:m.start()] + str(round(float(m.group(1)) * 3 + 7)) + line[m.end():]))
    for m in list(re.finditer(r"'([^'\\]*[A-Za-z][^'\\]*)'|\"([^\"\\]*[A-Za-z][^\"\\]*)\"", line))[:3]:
        out.append(("words", line[:m.start() + 1] + "x" + line[m.start() + 1:]))
    return out


def told(line, words, inside):
    """The changes of a word the test speaks of, where it stands in a string: a wrong word on the page, a wrong name asked
    for.  (A variable misspelt is no fault worth trying: it stops everything.)"""
    out, spans = [], [(0, len(line))] if inside else [m.span() for m in re.finditer(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|`[^`]*`", line)]
    for a, z in spans:
        for m in re.finditer(r"[^\W\d_][\w-]{3,}", line[a:z]):
            w = m.group(0)
            if w in words:
                out.append((len(w), a + m.start(), w))
    return [("word", line[:i] + w[:-1] + ("q" if w[-1] != "q" else "z") + line[i + len(w):]) for _, i, w in sorted(out, reverse=True)[:4]]


class Code:
    """A file of Parseh's: its text, its lines, and a change of one line as a fault whose text is there once."""
    kept = {}

    def __new__(cls, file):
        if file not in cls.kept:
            me = cls.kept[file] = super().__new__(cls)
            me.file, me.text = file, (ROOT / file).read_text(encoding="utf-8")
            me.lines = me.text.split("\n")
            me.starts, at = [], 0
            for x in me.lines:
                me.starts.append(at)
                at += len(x) + 1
            me.spans, me.once = {}, set()              # once: the lines of values a module of Python sets as it is read
            if file.endswith(".py"):
                tree = ast.parse(me.text)
                for n in tree.body:
                    if isinstance(n, (ast.Assign, ast.AnnAssign)):
                        me.once |= set(range(n.lineno - 1, n.end_lineno))
                for n in ast.walk(tree):
                    if isinstance(n, ast.stmt) and not hasattr(n, "body"):
                        me.spans[n.lineno] = max(me.spans.get(n.lineno, 0), n.end_lineno)
                import io
                import tokenize
                me.inside = set()                    # the lines that begin inside a string: words of a page, not code
                for t in tokenize.generate_tokens(io.StringIO(me.text).readline):
                    if t.type in (tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", -1)) and t.end[0] > t.start[0]:
                        me.inside |= set(range(t.start[0] + 1, t.end[0] + 1))
        return cls.kept[file]

    def ran(self, cover):
        """The numbers of the lines that ran (from 0)."""
        out = set()
        if self.file.endswith(".py"):
            for n in cover:
                out |= set(range(n - 1, self.spans.get(n, n)))
            return out
        import bisect
        for a, z in cover:
            i = bisect.bisect_right(self.starts, a) - 1
            while i < len(self.lines) and self.starts[i] < z:
                s = self.lines[i].strip()
                if s and a <= self.starts[i] + (len(self.lines[i]) - len(self.lines[i].lstrip())) and z >= self.starts[i] + min(len(self.lines[i]), 8):
                    out.add(i)
                i += 1
        return out

    def fault(self, i, to):
        for more in range(12):
            a, z = max(0, i - more), i + 1
            text = "\n".join(self.lines[a:z])
            if self.text.count(text) == 1:
                return {"file": self.file, "from": text, "to": "\n".join(self.lines[a:i] + [to])}
        return None


def spelt(test):
    """The test's text, and beside each line the constants of its file that the line uses, written out."""
    text = (HERE / test["file"]).read_text(encoding="utf-8")
    named = {m.group(1): m.group(0) for m in re.finditer(r"(?m)^(?:const |def )?(\w+)\b(?: = |\().*$", text)}
    more = lambda x: " ".join(named[w] for w in dict.fromkeys(re.findall(r"\b[A-Za-z_]\w*\b", x)) if w in named)
    return [x + " " + more(x) for x in (test.get("src") or "").split("\n")]


def beside(test, names):
    """The words of the test beside the checks still without a fault: their own statements, and the two lines before."""
    lines, out = spelt(test), set()
    for n in names:
        part = max(re.split(r"\d+|: |, ", n), key=len)[-60:]
        for i, x in enumerate(lines):
            if part and part in x:
                out |= tokens({"src": "\n".join(lines[max(0, i - 2):i + 1])}) | tokens({"src": n})
    return out


def candidates(test, cover, common, names):
    """The changes to try in what `test` runs for the checks called `names`, the likeliest first."""
    near = beside(test, names)
    if test["file"].startswith("fn/") and not cover:         # a page's script read with no page: nobody says what ran in it
        cover = {f: [[0, len(Code(f).text)]] for f in re.findall(r"script\('([^']+)'\)", (HERE / test["file"]).read_text(encoding="utf-8"))}
    words, out = tokens(test) | near, []
    for file, ran in cover.items():
        if file.endswith((".js", ".css", ".py")) and (ROOT / file).is_file():
            c = Code(file)
            for i in c.ran(ran) | c.once:
                line = c.lines[i]
                if len(line) > 1500:
                    continue
                here = {w for x in re.findall(r"[^\W\d_][\w-]{3,}", line) for w in [x, *re.split(r"[-_]", x)] if len(w) > 3}
                said = len(here & words) + 4 * len(here & near)
                rare = 1 / common.get((file, i), 50)
                inside = file.endswith(".py") and i + 1 in c.inside
                for n, (kind, to) in enumerate(told(line, words, inside or file.endswith('.css')) + ([] if inside else changes(file, line))):
                    out.append(((said * 0.35 + rare * 0.7) * (1 if kind == "word" else 0.8) - n * 0.08, file, i, to))
    out.sort(key=lambda x: (-x[0], x[1], x[2], x[3]))
    return [(f, i, to) for _, f, i, to in out]


# ---------------------------------------------------------------- playing them
def reds(test, said):
    """What a play with a fault proves: the checks that said no themselves, before whatever stopped the test.  A fault that
    makes the page throw, or the server, proves nothing: everything goes red when the program falls down, and what is to be
    shown is that a check sees Parseh doing the wrong thing."""
    fell = {"the page threw and logged no error", "the server printed no traceback", "the scene was set"}
    if any(c["name"] in fell and not c["ok"] for c in said["checks"]):
        return set()
    names = [c["name"] for c in said["checks"]]
    end = next((i for i, c in enumerate(said["checks"]) if c["name"] == "the test ran to its end"), len(names))
    return {check_key(test, c["name"]) for c in said["checks"][:end] if not c["ok"] and c["name"] not in AUTOMATIC}


def main(run, words, only, many, rounds):
    tests = run.tests_of(words, only)
    folder = run.memory()
    red = 0
    try:
        plain = run.play([{"test": t, "cover": bool(rounds)} for t in tests], folder, many)
        checks = {}
        for t, said in zip(tests, plain):
            for c in said["checks"]:
                if not c["ok"]:
                    print("not green to begin with: %s · %s" % (t["name"], c["name"]))
                    red += 1
                if c["name"] not in AUTOMATIC:
                    checks.setdefault(check_key(t, c["name"]), c["name"])
        if red:
            return 1
        by = {(t["file"], t["name"]): t for t in tests}
        kept, proven = [], set()
        for file in sorted({t["file"] for t in tests}):
            if store(file).is_file():
                kept += [f for f in json.loads(store(file).read_text(encoding="utf-8")) if (file, f["test"]) in by]
        jobs = [{"test": by[(f["in"], f["test"])], "faults": [{k: f[k] for k in ("file", "from", "to")}]} for f in kept]
        good = []
        for f, j, said in zip(kept, jobs, run.play(jobs, folder, many) if jobs else []):
            got = reds(j["test"], said)
            missing = [n for n in f["reddens"] if check_key(j["test"], n) not in got]
            if missing and not rounds:
                red += 1
                print("PROVES NOTHING NOW  %s · %s\n   the fault in %s: %s\n   leaves green: %s\n   %s" % (f["in"], f["test"], f["file"], f["to"].strip()[-160:], missing,
                                                                                                              next((c["seen"] for c in said["checks"] if not c["ok"]), "every check green")))
            if not missing or rounds:
                proven |= got
                good.append((f, got))
        print("%d checks, %d faults kept: %d proven, %d not" % (len(checks), len(kept), len(proven & set(checks)), len(set(checks) - proven)), flush=True)
        if rounds:
            good = find(run, tests, plain, checks, set(proven), folder, many, rounds, good)
            proven = keep(good, checks, tests)
        for k in sorted(set(checks) - proven):
            print("NO FAULT  %s · %s · %s" % k)
        return 1 if red or set(checks) - proven else 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        run.MADE.clear()


def find(run, tests, plain, checks, proven, folder, many, rounds, good):
    common, queue = {}, {}
    for said in plain:
        for file, ran in (said.get("cover") or {}).items():
            if (ROOT / file).is_file() and file.endswith((".js", ".css", ".py")):
                for i in Code(file).ran(ran):
                    common[(file, i)] = common.get((file, i), 0) + 1
    for n in range(rounds):
        # one test (one form) for each check still without a fault, the one with the most of them first
        todo, chosen = set(checks) - proven, []
        for t, said in sorted(zip(tests, plain), key=lambda x: -len({check_key(x[0], c["name"]) for c in x[1]["checks"]} & todo)):
            mine = {check_key(t, c["name"]) for c in said["checks"]} & todo
            if mine and not any(mine <= m for _, m in chosen):
                chosen.append((t, mine))
        jobs, what = [], []
        for t, mine in chosen:
            tried, n_here = queue.setdefault((t["file"], t["name"]), set()), 0
            for c in candidates(t, next(s for x, s in zip(tests, plain) if x is t).get("cover") or {}, common, [checks[m] for m in mine]):
                f = None if c in tried else Code(c[0]).fault(c[1], c[2])
                tried.add(c)
                if f and f["from"] != f["to"]:
                    jobs.append({"test": t, "faults": [f]})
                    what.append((t, f))
                    n_here += 1
                    if n_here == 30:
                        break
        if not jobs:
            break
        for (t, f), said in zip(what, run.play(jobs, folder, many, say=lambda _x: None)):
            got = reds(t, said) & set(checks)
            if got - proven:
                good.append((dict(f, **{"in": t["file"], "test": t["name"]}), got))
                proven |= got
        print("round %d: %d faults tried in %d tests; %d of %d checks proven" % (n + 1, len(jobs), len(chosen), len(proven & set(checks)), len(checks)), flush=True)
        keep(good, checks, tests)
    return good


def keep(good, checks, tests):
    """The fewest faults that redden all these redden, written to faults/."""
    left, chosen, proven = set().union(*[g for _, g in good]) & set(checks) if good else set(), [], set()
    pool = list(good)
    for f, got in pool:                               # one written by hand stays, whatever else reddens the same
        if f.get("why") and got & set(checks):
            chosen.append((f, got & set(checks)))
            proven |= got & set(checks)
            left -= got
    while left:
        f, got = max(pool, key=lambda x: (len(x[1] & left), -len(x[1])))
        if not got & left:
            break
        chosen.append((f, got & left))
        proven |= got
        left -= got
    (HERE / "faults").mkdir(exist_ok=True)
    for file in sorted({t["file"] for t in tests}):
        mine = [{"in": file, "test": f["test"], "file": f["file"], "from": f["from"], "to": f["to"], **({"why": f["why"]} if f.get("why") else {}), "reddens": sorted(checks[k] for k in got)}
                for f, got in chosen if f["in"] == file]
        now = {t["name"] for t in tests}
        if store(file).is_file():                     # those of the tests not asked for this time stay as they are
            mine += [f for f in json.loads(store(file).read_text(encoding="utf-8")) if f["test"] not in now]
        if mine:
            store(file).write_text(json.dumps(sorted(mine, key=lambda f: (f["test"], f["file"], f["from"])), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return proven
