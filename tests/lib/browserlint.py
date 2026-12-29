# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BROWSER SUITES' LINT (a0.8.7 tests rework, B3).  Its tests: tests/test_browser_lint.py.

    python3 tests/lib/browserlint.py [--strict] [file.mjs ...]     (default: every tests/*.mjs)

Prints every finding as `path:line: rule: the line`, then a count per rule.  Exit 0; with --strict, exit 1 when there
is any finding (what the tree will run once the suites are migrated, B5).

The rules (TODOs/tests-audit/AUDIT-browser.md, section 3):
  async-wait       page.waitForFunction given an async function: its Promise is truthy, so it passes at once (W1)
  skip-exit-0      Deno.exit(0) beside a SKIP: a suite that tested nothing written down green (W2); exit 77 or skip()
  silent-skip      a suite that prints that something was skipped or not driven and goes on to end green (a0.8.8: four
                   parts said so in every run and no record had it): check.mjs's skipped(what, reason) counts it; or,
                   for a part that needs what no run has, tests/notrun.json and `// listed: tests/notrun.json` beside it
  check-true       assert(true, …) / check(true, …) not right after a wait that throws (W7): nothing can make it red
  no-checks        a tests/*.mjs that runs nothing when run and has no "Not a suite" line: the loop calls it green
                   (W3); a shared module belongs in tests/lib/
  discarded-until  `await until(…)` thrown away where that until returns on timeout instead of throwing (W4)
  long-sleep       a fixed sleep or waitForTimeout of 500 ms or more with no reason written beside it (W8)
  port-range       a port taken at random from a range (W11), or opened, closed and hoped for (a0.8.8): the server's
                   own process binds one the system chooses (tests/lib/server.mjs, applaunch.mjs, bindfree.py)
  no-toolbox       a suite that does not import the one toolbox, tests/lib/check.mjs (B5)
  own-helper       a suite that writes its own until / eq / assert / check / has / freePort: the toolbox's are the
                   ones that cannot fail silently (B5)
  own-server       a suite that starts a child process itself (`.spawn()`) instead of through tests/lib/server.mjs or
                   tests/lib/applaunch.mjs; a child that is not a server says so beside it: `// own child: <why>`
  helper-unread    a helper program run and its result never read (a0.8.7, the old lane's app_restart: a python -c
                   that had failed since another lane's commit, and the suite went on with no file): a statement
                   `await new Deno.Command(…).output()` thrown away, or a `.spawn()`ed child whose `.status` /
                   `.output()` is never asked; check.mjs's helper() reads both and fails at once
  LEFT             tests/lib/lint-left.json {suite: reason}: the suites left on their old parts in a0.8.7 (they do
                   not move mechanically; the owner's decision 1, not rebuilt in this release): not linted, said
                   by name in the count line; a name there that is no suite is a finding of `tiers`
  tiers            tests/lib/tiers.json names a suite that is not one, or puts one suite in two tiers (timing,
                   installed; the gate is chosen among the full tier's suites)
"""
import re
import sys
from dataclasses import dataclass
from pathlib import Path

RULES = ("async-wait", "skip-exit-0", "silent-skip", "check-true", "no-checks", "discarded-until", "long-sleep", "port-range",
         "no-toolbox", "own-helper", "own-server", "helper-unread", "tiers")
SILENT = re.compile(r"""console\.log\(.*(?:\bskipped['"`):]|\bskipped:|\bSKIP\b|\bnot run here\b|\bnot driven\b|"""
                    r"""\bnot checked\b|\bnothing to drive\b)""")
OWN_HELPER = re.compile(r"^\s*(?:(?:async\s+)?function\s+(until|eq|assert|check|has|lacks|near|freePort)\s*\(|"
                        r"(?:const|let|var)\s+(until|eq|assert|check|has|lacks|near|freePort)\s*=)")
TOOLBOX = re.compile(r"""(?:from|import\()\s*['"]\./lib/check\.mjs['"]""")


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    line: int
    text: str

    def __str__(self):
        return f"{self.path}:{self.line}: {self.rule}: {self.text}"


def strip_comments(text):
    """The code with its comments blanked, line numbers kept (strings are honoured well enough for this use)."""
    out, i, n = [], 0, len(text)
    quote = None
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if c == quote or (c == "\n" and quote != "`"):
                quote = None
            i += 1
            continue
        if c in "'\"`":
            quote = c; out.append(c); i += 1; continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j; continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j])); i = j; continue
        out.append(c); i += 1
    return "".join(out)


TOP_LEVEL = re.compile(r"^(?:await\b|throw\b|try\s*\{|for\s*\(|if\s*\(|while\s*\(|\(async\b|Deno\.exit\(|"
                       r"(?:const|let|var)\s[^=]*=\s*await\b|[A-Za-z_$][\w$.]*\s*\()")
CHECK_NAMES = r"(?:assert|check)"
THROWING_WAIT = re.compile(r"\bawait\b.*\b(?:waitFor(?:Selector|URL|Function|Event|LoadState|Navigation|Response|Request)?|"
                           r"until|onPage|changed|still|expect)\s*\(")
ASYNC_WAIT = re.compile(r"waitForFunction\(\s*async\b")
STATEMENT_START = re.compile(r"^\s*(?:await|const|let|var|if|for|while|return|try|\}|[A-Za-z_$][\w$.]*\s*\()")


def until_defs(text):
    """Every `until` the file defines: (first line, its block's last line, indent, throws?).  A definition at column 0
    holds the whole file; an indented one holds only its block (to the first later line indented less)."""
    lines = text.split("\n")
    defs = []
    pat = re.compile(r"^(\s*)(?:(?:async\s+)?function\s+until\s*\(|(?:const|let)\s+until\s*=\s*(?:async\s*)?\()")
    for i, ln in enumerate(lines):
        m = pat.match(ln)
        if not m:
            continue
        indent = len(m.group(1))
        body_end = next((j for j in range(i + 1, len(lines)) if lines[j].strip() and
                         len(lines[j]) - len(lines[j].lstrip()) <= indent and lines[j].strip().startswith("}")), len(lines) - 1)
        throws = bool(re.search(r"\bthrow\b", "\n".join(lines[i:body_end + 1])))
        if indent == 0:
            scope_end = len(lines) - 1
        else:
            scope_end = next((j - 1 for j in range(body_end + 1, len(lines)) if lines[j].strip() and
                              len(lines[j]) - len(lines[j].lstrip()) < indent), len(lines) - 1)
        defs.append((i, scope_end, indent, throws))
    return defs


def until_throws(text):
    """Does this file's own top-level `until` throw on timeout?  None when it defines none at the top."""
    tops = [d[3] for d in until_defs(text) if d[2] == 0]
    return all(tops) if tops else None


def until_at(defs, line, fallback):
    """Whether the until called at `line` (0-based) throws: the innermost definition whose scope holds it."""
    holding = [d for d in defs if d[0] < line <= d[1] or (d[2] == 0 and d[0] != line)]
    if not holding:
        return fallback
    return max(holding, key=lambda d: (d[2], d[0]))[3]


def imported_until(text, here, resolve):
    m = re.search(r"import\s*\{[^}]*\buntil\b[^}]*\}\s*from\s*['\"](\.[^'\"]+)['\"]", text)
    if not m:
        return None
    src = m.group(1)
    if src.endswith("lib/check.mjs") or src.endswith("/check.mjs") and "lib" in src:
        return True
    other = resolve(here, src) if resolve else None
    return until_throws(other) if other is not None else None


def lint_text(name, text, resolve=None):
    raw = text.split("\n")
    code = strip_comments(text).split("\n")
    out = []
    add = lambda rule, i: out.append(Finding(rule, name, i + 1, raw[i].strip()[:160]))
    is_comment_line = lambda s: s.strip().startswith(("//", "/*", "*"))

    top = Path(name).parent.name == "tests" and name.endswith(".mjs")
    suite = top and "Not a suite" not in "\n".join(raw[:14])
    defs = until_defs(text)
    imp = imported_until(text, name, resolve)            # None: no imported until, or one we cannot read
    until_ok = lambda i: until_at(defs, i, imp)

    for i, line in enumerate(code):
        if ASYNC_WAIT.search(line):
            add("async-wait", i)
        if re.search(r"Deno\.exit\(\s*0\s*\)", line) and any(re.search(r"skip", raw[j], re.I) for j in range(max(0, i - 3), i + 1)):
            add("skip-exit-0", i)
        if suite and SILENT.search(line) and "// listed: tests/notrun.json" not in raw[i] and not any(
                "Deno.exit" in code[j] for j in range(i, min(len(code), i + 3))):
            add("silent-skip", i)
        if re.search(r"(?<![\w$.])" + CHECK_NAMES + r"\(\s*true\s*,", line):
            # the statement before it, gathered back to its start
            j = i - 1
            while j >= 0 and not code[j].strip():
                j -= 1
            stmt, k = "", j
            while k >= 0 and k > j - 6:
                stmt = code[k] + "\n" + stmt
                if STATEMENT_START.match(code[k]):
                    break
                k -= 1
            fair = (j >= 0 and THROWING_WAIT.search(stmt) and not ASYNC_WAIT.search(stmt)
                    and not (re.search(r"\buntil\s*\(", stmt) and until_ok(j) is False))
            if not fair:
                add("check-true", i)
        if re.match(r"\s*await until\(", line) and until_ok(i) is False:
            add("discarded-until", i)
        for m in re.finditer(r"(?:(?<![\w$.])sleep|waitForTimeout)\(\s*(\d+)\s*\)", line):
            if int(m.group(1)) >= 500:
                said = "//" in raw[i][raw[i].find(m.group(0)):] or "/*" in raw[i] or (i > 0 and is_comment_line(raw[i - 1]))
                if not said:
                    add("long-sleep", i)
        if re.search(r"\b\d{4}\s*\+\s*Math\.floor\(\s*Math\.random\(", line):
            add("port-range", i)
        # a port opened, closed and hoped for (a0.8.8): what is to listen on it binds it itself
        m = re.search(r"(?:const|let|var)\s+(\w+)\s*=\s*Deno\.listen\(.*\bport:\s*0\b", line)
        if m and re.search(r"\b%s\.close\(\)" % re.escape(m.group(1)), "\n".join(code[i:i + 5])):
            add("port-range", i)
        if suite:
            if OWN_HELPER.match(line):
                add("own-helper", i)
            if re.search(r"\.spawn\(\s*\)|\bfreePort\(", line) and not (
                    "own child:" in raw[i] or any("own child:" in raw[j] for j in range(max(0, i - 6), i))):
                add("own-server", i)

        # a helper's result thrown away: the whole statement is the await (nothing takes its value)
        if re.match(r"\s*await\s+new\s+Deno\.Command\(", line):
            add("helper-unread", i)
        m = re.match(r"\s*(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*new\s+Deno\.Command\(", line)
        if m and any(".spawn(" in code[j] for j in range(i, min(len(code), i + 4))):
            if not re.search(r"\b%s\s*\.\s*(?:status|output)\b" % re.escape(m.group(1)), "\n".join(code)):
                add("helper-unread", i)

    runs = any(TOP_LEVEL.match(l) for l in code)
    if suite and not runs:
        out.append(Finding("no-checks", name, 1, "runs nothing when run: a shared module (tests/lib/) or a 'Not a suite' line"))
    if suite and runs and not TOOLBOX.search(text):
        out.append(Finding("no-toolbox", name, 1, "does not import tests/lib/check.mjs"))
    return out


def lint_files(files, root):
    root = Path(root)

    def resolve(here, src):
        p = (root / here).parent / src
        try:
            return p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

    found = []
    texts = {}
    left = load_left(root)
    tools = load_tools(root)
    # a suite still on the old parts (lint-left.json), or a tool that is no suite (tiers.json "tools"), is not linted
    files = [f for f in files if not (Path(f).parent.name == "tests" and (Path(f).stem in left or Path(f).stem in tools))]
    for f in files:
        f = Path(f)
        texts[f.resolve()] = f.read_text(encoding="utf-8", errors="replace")
    imported = set()                                     # suite files that other suite files import: modules
    for f, t in texts.items():
        for m in re.finditer(r"""(?:from|import)\s*['"](\./[^'"]+\.mjs)['"]""", t):
            imported.add((f.parent / m.group(1)).resolve())
    for f in files:
        f = Path(f)
        rel = f.resolve().relative_to(root.resolve()).as_posix() if f.is_absolute() else f.as_posix()
        got = lint_text(rel, texts[f.resolve()], resolve)
        if (f.resolve() in imported and f.parent.name == "tests" and not any(g.rule == "no-checks" for g in got)
                and "Not a suite" not in "\n".join(texts[f.resolve()].split("\n")[:14])):
            got.append(Finding("no-checks", rel, 1, "imported by other suites: a shared module, its place is tests/lib/"))
        found += got
    found += lint_tiers(root, {Path(f).stem for f in files if Path(f).parent.name == "tests"})
    return found


def load_left(root):
    p = Path(root) / "tests" / "lib" / "lint-left.json"
    if not p.exists():
        return {}
    import json
    return {k: v for k, v in json.loads(p.read_text(encoding="utf-8")).items() if not k.startswith("_")}


def load_tools(root):
    """tests/lib/tiers.json's "tools": programs of tests/ that are no suites (the guide's pictures), with their reason."""
    p = Path(root) / "tests" / "lib" / "tiers.json"
    if not p.exists():
        return {}
    import json
    return json.loads(p.read_text(encoding="utf-8")).get("tools", {})


def lint_tiers(root, linted):
    """tests/lib/tiers.json against the suites: every name it gives is a suite of tests/, and no suite is in two of
    the tiers that leave the full one (timing, installed); the gate is chosen among the full tier's suites."""
    p = Path(root) / "tests" / "lib" / "tiers.json"
    if not p.exists():
        return []
    import json
    t = json.loads(p.read_text(encoding="utf-8"))
    rel = "tests/lib/tiers.json"
    have = {f.stem for f in (Path(root) / "tests").glob("*.mjs")}
    out = []
    for n in load_left(root):
        if n not in have:
            out.append(Finding("tiers", "tests/lib/lint-left.json", 1, f"{n} is not a suite of tests/"))
    for tier in ("gate", "timing", "installed", "slow"):
        for n in t.get(tier, []):
            if n not in have:
                out.append(Finding("tiers", rel, 1, f"{tier}: {n} is not a suite of tests/"))
    tools = t.get("tools", {})
    for n, why in tools.items():
        if n not in have:
            out.append(Finding("tiers", rel, 1, f"tools: {n} is not a program of tests/"))
        if not (isinstance(why, str) and why.strip()):
            out.append(Finding("tiers", rel, 1, f"tools: {n} says no reason"))
        for tier in ("gate", "timing", "installed", "slow"):
            if n in t.get(tier, []):
                out.append(Finding("tiers", rel, 1, f"{tier}: {n} is a tool, not a suite"))
        if n in load_left(root):
            out.append(Finding("tiers", "tests/lib/lint-left.json", 1, f"{n} is a tool: it is not left, it is no suite"))
    timing, installed = set(t.get("timing", [])), set(t.get("installed", []))
    for n in sorted(timing & installed):
        out.append(Finding("tiers", rel, 1, f"{n} is in two tiers: timing and installed"))
    for n in sorted(set(t.get("gate", [])) & (timing | installed)):
        out.append(Finding("tiers", rel, 1, f"gate: {n} is a {'timing' if n in timing else 'installed'} suite, not one of the full tier's"))
    return out


def main(argv):
    strict = "--strict" in argv
    paths = [a for a in argv if not a.startswith("--")]
    root = Path(__file__).resolve().parents[2]
    files = [Path(p).resolve() for p in paths] or sorted((root / "tests").glob("*.mjs"))
    found = lint_files(files, root)
    for f in found:
        print(f)
    counts = {r: sum(1 for f in found if f.rule == r) for r in RULES}
    left = load_left(root)
    print(f"\n{len(files)} files, {len(found)} findings: " + ", ".join(f"{r} {n}" for r, n in counts.items()) +
          (f"; left on the old parts (tests/lib/lint-left.json): {len(left)}" if left else ""))
    return 1 if strict and found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
