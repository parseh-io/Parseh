#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door's harness (a0.8.7, lib/dictdoor.py, docs/dictionary.md).

    python3 tests/dictdoor_harness.py fixture <dict dir>         small own-language dictionaries, fa and it
    python3 tests/dictdoor_harness.py serve <tmp> <port> [<dict dir>]
                                        the real serve.main in a temporary tree (tests/cardkit_harness.py serve_it),
                                        its dict/ the given folder's files linked in (read only); the door's kept
                                        store is the tree's (root/dictionary), never the checkout's

The fixture is written by owndict's own Writer, so it is a file of the real form: Persian دست with two senses, an
example, a synonym, an idiom (دست از پا درازتر) under it, رفتن with its past form رفتم, a redirect; Italian casa
with its plural case, and a form whose lemma has no entry (andavo -> andare), as the built Italian file has
246,451 of (12-25).
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))


def _meta(key, name, rules=None):
    """The meta a real build writes (lib/owndict.py build): the source as lib/languages.json declares it."""
    import owndict
    code, x = owndict.declared(key)
    cr = x.get("credit") or {}
    return {"name": name, "source": cr.get("by", ""), "licence": cr.get("licence", ""), "url": x.get("url") or "",
            "revision": x.get("revision") or "", "sha256": "0" * 64, "built": "2026-12-25",
            "rules": str(owndict.OWN_RULES if rules is None else rules), "language": code, "format": x.get("format")}


def fixture(d):
    import owndict
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    fa = d / "fa.own.wiktionary.db"
    if fa.exists():
        fa.unlink()
    w = owndict.Writer(str(fa), "fa")
    w.add({"word": "دست", "pos": "noun", "sound": "دَست", "page": "دست",
           "senses": [{"gloss": "بخش انتهایی هر یک از دو عضو بالاتنه انسان.", "labels": ["جانوری"],
                       "examples": [{"text": "دستش را بلند کرد.", "ref": "سعدی"}], "syn": ["کف"]},
                      {"gloss": "یک دور از بازی.", "labels": ["عامیانه"]}],
           "related": [("idiom", "دست از پا درازتر")]})
    w.add({"word": "دست از پا درازتر", "kind": "idiom", "page": "دست از پا درازتر",
           "senses": [{"gloss": "ناکام و ناامید بازگشتن."}]})
    w.add({"word": "رفتن", "pos": "verb", "page": "رفتن", "senses": [{"gloss": "از جایی به جای دیگر شدن."}]})
    w.add({"word": "کتاب", "pos": "noun", "page": "کتاب", "senses": [{"gloss": "نوشته‌ای که صفحه‌های آن به هم دوخته شده است."}]})
    w.form("رفتم", "رفتن", ["past", "first-person"])
    w.redirect("فکر کردن", "رفتن")
    w.close(_meta("fa.wiktionary", "Persian Wiktionary"))
    it = d / "it.own.wiktionary.db"
    if it.exists():
        it.unlink()
    w = owndict.Writer(str(it), "it")
    w.add({"word": "casa", "pos": "noun", "page": "casa",
           "senses": [{"gloss": "Edificio destinato ad abitazione.", "examples": [{"text": "Torno a casa."}]}]})
    w.form("case", "casa", ["plural"])
    w.form("andavo", "andare", ["imperfect"])
    w.close(_meta("it.wiktionary", "Italian Wiktionary"))
    print(d)


def serve(tmp, port, dicts=None):
    tmp = Path(tmp)
    for d in ("dict", "config", "root/books", "root/youtube/videos", "library", "exercises", "anki", "tray"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    if not (tmp / "root" / "lib").exists():     # a page served from the tree climbs to the checkout's lib/
        os.symlink(str(REPO / "lib"), str(tmp / "root" / "lib"))
    if dicts:
        for name in os.listdir(dicts):
            if name.endswith(".db") and not (tmp / "dict" / name).exists():
                os.symlink(os.path.realpath(os.path.join(dicts, name)), str(tmp / "dict" / name))
    import cardkit_harness
    cardkit_harness.serve_it(tmp, int(port), True, "tray")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "fixture":
        fixture(sys.argv[2])
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        serve(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    else:
        sys.exit(__doc__)
