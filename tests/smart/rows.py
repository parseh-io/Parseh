# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ROWS OF FILES THAT ARE GONE (a0.8.8): python3 tests/smart/run.py --rows [<a lane's drops.tsv> ...]

A lane that takes an old suite away leaves the lists that name it alone, so that eight lanes do not write one file.  This
takes the rows out in one go: tests/tiers_table.py, tests/lib/tiers.json, tests/baseline/*.json; and it puts each lane's
list of checks dropped into tests/DROPPED-a0.8.8.tsv, none twice.  It says all it took out and put in.  Only a file this
branch had and has no more is taken out: a name it does not know is said, and stays."""
import json
import re
import subprocess
from pathlib import Path


def _names(tests):
    return {p.name for p in tests.iterdir()} | {p.stem for p in tests.glob("*.mjs")}


def _gone(name, here, once):
    return name.split("/")[-1] not in here and name.split("/")[-1].removesuffix(".mjs").removesuffix(".py") in once


def rows(root, drops=(), once=None, say=print):
    """-> {file: [what was taken out]}, and the lines put in under the drops' file."""
    tests, out = Path(root) / "tests", {}
    here = _names(tests)
    if once is None:                            # every name of a test this branch ever had
        log = subprocess.run(["git", "log", "--no-renames", "--diff-filter=D", "--name-only", "--format=", "--", "tests/*.py", "tests/*.mjs"], cwd=root, capture_output=True, text=True, check=True).stdout
        once = {Path(x).stem for x in log.split()}

    def told(path, took):
        if took:
            out[str(path.relative_to(root))] = took
            say("%s: %d taken out: %s" % (path.relative_to(root), len(took), ", ".join(took)))

    p = tests / "tiers_table.py"
    keep, took = [], []
    for line in p.read_text(encoding="utf-8").splitlines(keepends=True):
        m = re.match(r"\s+'([\w.]+\.py)': \(", line)
        (took.append(m.group(1)) if m and _gone(m.group(1), here, once) else keep.append(line))
    if took:
        p.write_text("".join(keep), encoding="utf-8")
    told(p, took)

    p = tests / "lib" / "tiers.json"
    text = p.read_text(encoding="utf-8")
    d, took = json.loads(text), []
    for k, v in d.items():
        if isinstance(v, (list, dict)):
            bad = [x for x in v if _gone(x, here, once)]
            took += ["%s (%s)" % (x, k) for x in bad]
            d[k] = [x for x in v if x not in bad] if isinstance(v, list) else {x: y for x, y in v.items() if x not in bad}
            for x in bad:                       # (as text: the file is written by hand, several names a line)
                one = re.escape(json.dumps(x)) + (r": [^,}\]]+" if isinstance(v, dict) else "")
                text = re.sub(one + r",\s*|,\s*" + one + r"(?=\s*[\]}])|" + one, "", text, count=1)
    if json.loads(text) != d:
        raise SystemExit("%s could not be mended as text: nothing was written in it" % p)
    if took:
        p.write_text(text, encoding="utf-8")
    told(p, took)

    for p in sorted((tests / "baseline").glob("*.json")):
        text = p.read_text(encoding="utf-8")
        d, took = json.loads(text), []
        for k in ("items", "left_out"):
            took += [x["name"] for x in d.get(k, []) if _gone(x["name"], here, once)]
            d[k] = [x for x in d.get(k, []) if not _gone(x["name"], here, once)]
        if took:
            p.write_text(_as(text, d), encoding="utf-8")
        told(p, took)

    p = tests / "DROPPED-a0.8.8.tsv"
    lines = p.read_text(encoding="utf-8").splitlines()
    head, seen, new = lines[0], {tuple(x.split("\t")[:2]) for x in lines[1:]}, []
    for f in drops:
        n = 0
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            cells = line.split("\t")
            if not line.strip() or line == head:
                continue
            if len(cells) != 4 or not all(c.strip() for c in cells):
                raise SystemExit("%s: a line is not four cells, each with words: %r" % (f, line[:200]))
            if tuple(cells[:2]) not in seen:
                seen.add(tuple(cells[:2]))
                new.append(line)
                n += 1
        say("%s: %d put into %s" % (f, n, p.name))
    if new:
        p.write_text("\n".join(lines + new) + "\n", encoding="utf-8")
        out[str(p.relative_to(root))] = new
    if not out:
        say("nothing to take out or put in")
    return out


def _as(text, d):
    """Written as it was: its indentation, its letters."""
    m = re.search(r"\n( +)\"", text)
    return json.dumps(d, indent=len(m.group(1)) if m else None, ensure_ascii=text.isascii()) + ("\n" if text.endswith("\n") else "")
