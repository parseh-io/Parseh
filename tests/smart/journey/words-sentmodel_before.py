# SPDX-License-Identifier: GPL-3.0-or-later
"""WITHOUT THE SENTENCE MODEL A PACK IS WHAT a0.8.4 BUILT (journey/words-sentmodel.mjs starts it).  Internal: under tests/.

    python3 tests/smart/journey/words-sentmodel_before.py <tree>

The same material built twice, each in a Python of its own: by a0.8.4's lib/, taken from the tag, and by this one.  Every
table is the same row for row, and so is meta but for what is recorded since (dump).  The rules of a0.8.5's meanings change the pack on
purpose (tests/test_words_meanings.py): they are switched off here, and their two tables, `meaning` and `dentry`, left out.
Said on the last line, as JSON: [{name, ok, seen}, ...]; in a checkout with no such tag it is said and not tried."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from unittest import mock

HERE, TREE = Path(__file__).resolve().parents[1], Path(sys.argv[1])
ROOT = str(HERE.parents[1])
sys.path.insert(0, str(HERE))
import door                                                    # noqa: E402
door.paths()
import corpus                                                  # noqa: E402
import lookup                                                  # noqa: E402
import test_words_bridge as TB                                 # noqa: E402
from test_outside_pack import GV_CREDIT, GV_FORNO, TATOEBA_FORNO, add_outside    # noqa: E402
from test_wordpack import FILLER_IT, make_corpus               # noqa: E402

BASE_TAG = "a0.8.4"
# tables made since, empty in a pack built with no analyzer and no written file: the line's choices by the sentence, the
# roles, the list of sounds' two, and a0.8.7's written entries
SINCE_A084 = ("choice", "role", "dsound", "listed", "wentry", "wmeaning")
# and those that do hold rows here, each about a word or a form and none of them a word, a meaning or a sentence: a word's
# spellings, the words left out and why (a0.8.11), and what the file of the person's books is read by (lib/wordown.py)
MORE_SINCE = ("variant", "leftout", "also", "phrase")
SCRIPT = r"""
import json, os, sys
root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "lib"))
import wordpack, wordsense
wordpack.ALIGN_MIN_PAIRS, wordpack.ALIGN_MIN_FREE_MB, wordpack.RULE_NO_MEANING_FEW = 8, 0, False
wordsense.FUNCTION_WORDS = 5
for mod, rule in ((wordsense, "RULE_EXPLANATION_HEAD"), (wordsense, "RULE_MEANING_AT_WORD"),
                  (wordsense, "RULE_SHOWN_DICTIONARY"), (wordsense, "RULE_ONE_SENTENCE"),
                  (wordsense, "RULE_UNITS_BY_DISTANCE"), (wordpack, "RULE_PACK_ENTRIES")):
    if hasattr(mod, rule):
        setattr(mod, rule, False)   # a0.8.5's meanings brief changes the pack on purpose (its own tests)
kw = {"sentence_model": False} if "sentence_model" in wordpack.build.__code__.co_varnames else {}
wordpack.build(sys.argv[2], sys.argv[3], say=lambda *a: None, **kw)
"""


def dump(c):
    out = {}
    for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
        if name in ("meaning", "dentry"):
            continue
        rows = c.execute("SELECT * FROM %s" % name).fetchall()
        if name == "meta":
            m = dict(rows)
            for k in ("rules", "model", "built", "shelf", "shelf_off", "shelf_read", "shelf_kept", "line_words", "corpus_cut", "made_of"):
                m.pop(k, None)         # (shelf_read, shelf_kept: what the build read of the shelf, a0.8.5;
                                       # line_words: the line's count of words, a0.8.5's seven points, A7)
            # (shelf, shelf_off and the counts of the shelf: the books are beside the pack since a0.8.11, and here there are none;
            # corpus_cut, made_of: how the sentences were cut and what made the pack, recorded since a0.8.11)
            has = json.loads(m.get("has") or "{}")
            has.pop("chunks", None)
            for k, n in (("used", "chunks"), ("topics_by", "shelf")):
                (has.get(k) or {}).pop(n, None)
            m["has"] = has
            ch = json.loads(m.get("check") or "{}")
            ch.pop("pivots_out", None)
            m["check"] = ch
            rows = sorted(m.items(), key=lambda kv: kv[0])
        out[name] = sorted(rows, key=repr)
    return out


def tree(name, lib_from):
    t = TREE / name
    t.mkdir()
    if lib_from:
        arch = subprocess.run(["git", "-C", ROOT, "archive", lib_from, "lib", "VERSION"], check=True, stdout=subprocess.PIPE).stdout
        subprocess.run(["tar", "-x", "-C", str(t)], input=arch, check=True)
    else:
        shutil.copytree(os.path.join(ROOT, "lib"), t / "lib", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(os.path.join(ROOT, "VERSION"), t)
    for d in ("corpus", "dict", "arasaac", "mt", "books", "videos", "words", "config"):
        (t / d).mkdir(exist_ok=True)
    return str(t)


def persian(t):
    """test_words_bridge.py's Persian-Italian, written into the tree `t`."""
    with mock.patch.object(corpus, "CORPUS_DIR", os.path.join(t, "corpus")), mock.patch.object(lookup, "DICT_DIR", os.path.join(t, "dict")):
        TB.Bridged("material").material(True)


def italian(t):
    """Italian-English with Global Voices and Mizan beside Tatoeba (test_outside_pack.py's), in `t`."""
    with mock.patch.object(corpus, "CORPUS_DIR", os.path.join(t, "corpus")):
        make_corpus(corpus.path_for("it", "en"), "it", list(TATOEBA_FORNO) + FILLER_IT, solos=[])
        add_outside("it", "en", [(s, d, "globalvoices", 2, "globalvoices:a:%d" % i, GV_CREDIT, 0)
                                 for i, (s, d) in enumerate(GV_FORNO)] +
                    [(s + " Davvero.", d + " Really.", "mizan", 3, "mizan:%d" % i, None, 0)
                     for i, (s, d) in enumerate(GV_FORNO + TATOEBA_FORNO[:2])],
                    [("globalvoices", 2, "Global Voices", "CC BY 3.0", "pairs", {"name": "Global Voices",
                                                                                 "licence": "CC BY 3.0"})])


def builds():
    """Both pairs by both versions, the four at once -> {(pair, version): its tables}."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PARSEH_SENTMODEL_FAKE", None)
    going = {}
    for pair, material in (("fa-it", persian), ("it-en", italian)):
        for version, lib_from in (("then", BASE_TAG), ("now", None)):
            t = tree(pair + "-" + version, lib_from)
            material(t)
            going[pair, version] = t, subprocess.Popen([sys.executable, "-I", "-c", SCRIPT, t, *pair.split("-")], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = {}
    for (pair, version), (t, p) in going.items():
        said = p.communicate()[1]
        if p.returncode:
            raise SystemExit("the build of %s by the version of %s stopped:\n%s" % (pair, version, said.decode()[-2000:]))
        c = sqlite3.connect(os.path.join(t, "corpus", pair + ".words.db"))
        out[pair, version] = dump(c)
        c.close()
    return out


def main():
    if subprocess.run(["git", "-C", ROOT, "rev-parse", "-q", "--verify", BASE_TAG + "^{commit}"], capture_output=True).returncode:
        print("not tried: this checkout has no tag %s" % BASE_TAG)
        return []
    said, out = [], builds()
    for pair in ("fa-it", "it-en"):
        a, b = out[pair, "then"], out[pair, "now"]
        said.append(("%s: the tables are a0.8.4's, and those made since are empty" % pair,
                     sorted(a) == sorted(set(b) - set(SINCE_A084) - set(MORE_SINCE)) and not any(b.get(n) for n in SINCE_A084), [sorted(a), {k: len(v) for k, v in b.items()}]))
        # Persian's line reads more of the words since a0.8.5 (PACK_RULES 6), so its gaps, `reading`, have fewer rows
        less = ("reading",) if pair == "fa-it" else ()
        differ = [n for n in a if n not in less and a[n] != b.get(n)] + [n for n in less if len(b[n]) > len(a[n])]
        said.append(("%s: every table is what a0.8.4 built" % pair, not differ, {n: [x for x in a[n] if x not in b.get(n, [])][:3] for n in differ}))
        said.append(("%s: the pack has its sentences" % pair, len(a["sent"]) > 20, len(a["sent"])))
    return [{"name": n, "ok": bool(ok), "seen": None if ok else repr(seen)[:900]} for n, ok, seen in said]


print("\n" + json.dumps(main(), ensure_ascii=False))
