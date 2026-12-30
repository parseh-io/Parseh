# SPDX-License-Identifier: GPL-3.0-or-later
"""The dictionaries written in the language they explain (lib/owndict.py), on the Reading help: every one lib/languages.json
declares is here, small, written by owndict's own Writer.  t.notes.rows: what the registry says of each."""
from scene import scene


def every(s):
    import dictdoor_harness
    import owndict
    rows = []
    for code in owndict.languages_with():
        for x in owndict.fetched(code):
            key = "%s.%s" % (code, x["key"])
            w = owndict.Writer(owndict.path_for(key), code)
            word, sense = x["example"][0], x["example"][1]
            w.add({"word": word, "pos": "noun", "page": word, "senses": [{"gloss": sense}]})
            w.close(dictdoor_harness._meta(key, x["name"], owndict.rules_for(x.get("format"))))
            rows.append({"code": code, "name": x["name"], "licence": x["credit"]["licence"], "by": x["credit"]["by"], "word": word})
    s.note("rows", rows)


@scene("dictionary-own/reading help")
def reading(s):
    s.door()
    every(s)
    s.opens("/settings/reading-help/")


@reading.later("which files are there")
def files(s):
    return sorted(p.name for p in (s.tree / "dict").glob("*.own.*"))
