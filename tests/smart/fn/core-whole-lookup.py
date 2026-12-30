# SPDX-License-Identifier: GPL-3.0-or-later
"""A word looked up; the best of what a dictionary has; a reading written by itself.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import io
import json
import os
import re
import shutil
import sys
import tempfile

import whole as W
from fn import test
from whole import _DictDir, _removable, _tiny_dict, check, FIX, LIB, ROOT, run, skip, YT_LIB


def bundle_film_at(d):
    import bundle
    return bundle.film_at(d)


def _fixture_dict(path, code, rows):
    """A dictionary of a dozen words, built here rather than downloaded.

    The real ones are 3-300 MB of somebody else's work; what the tests need
    to know is whether the cascade finds a word, not whether Wiktionary has
    it.  `rows` is [(headword, translit, pos, senses, [(form, note), ...])].
    """
    import lookup as lk
    c = lk.create(path)
    for head, tr, pos, senses, forms in rows:
        cur = c.execute("INSERT INTO entry (headword, translit, pos, sense) "
                        "VALUES (?,?,?,?)", (head, tr, pos, "\n".join(senses)))
        eid = cur.lastrowid
        for form, note in [(head, "")] + list(forms):
            for v in {form, form.casefold()}:
                c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)",
                          (v, eid, note))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                  [("lang", code), ("source", "a fixture"), ("licence", "none"),
                   ("built", "2026-09-07"), ("entries", str(len(rows)))])
    c.commit()
    c.close()


def serve_hub():
    """The initial hub HTML with its doors. test_server fetches and checks
    their delayed counts over HTTP."""
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import serve
    return serve.hub_page()


def test_lookup():
    """The dictionary behind a chunk nobody has glossed.

    Everything here is about one distinction: a dictionary is not a gloss.
    It lists what a word can mean and cannot say which is meant, so what it
    answers is marked, carries the route by which the word was found, names
    its source, and is never written anywhere.  The checks below are for the
    parts of that which a machine can hold to.
    """
    import languages
    import lookup as lk
    import translit

    # --- Devanagari to the Roman a dictionary may be keyed by.  This is the
    # walk behind `fold: "deva-iast"`, which lib/lookup.py's rules() reads out
    # of lib/lang/<code>.lookup.json: a language whose pages are Devanagari
    # and whose dictionary is romanised says so there, and the word is
    # transliterated before it is looked for.  No language in the registry
    # declares it just now, and the capability is the toolbox's rather than
    # any one language's -- so the walk is checked here on its own, and the
    # mechanism it feeds is checked below on rules set by hand.
    for deva, want in (("एवं मे सुतं", "evaṃ me sutaṃ"),
                       ("अनाथपिण्डिकस्स", "anāthapiṇḍikassa"),
                       ("कीळति", "kīḷati"),          # ḷa, which no Hindi text uses
                       ("सम्मन्तीध", "sammantīdha"),
                       ("बुद्धं सरणं गच्छामि", "buddhaṃ saraṇaṃ gacchāmi"),
                       ("सोऽहं", "so'haṃ"),           # the avagraha
                       ("१२३", "123")):
        got = translit.deva_to_iast(deva)
        check(got == want, "%s -> %s" % (deva, want), got)
    check(translit.deva_to_iast("hello ब") == "hello ba",
          "and anything not Devanagari comes through untouched")

    # --- A DICTIONARY IN THE SCRIPT ITS PAGES ARE PRINTED IN, which is the
    # ordinary case and Hindi's.
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "hi.db")
        _fixture_dict(db, "hi", [
            ("किताब", "kitāb", "noun", ["book"], [("किताबें", "plural")]),
            ("घर", "ghar", "noun", ["house, home"], []),
            ("सुनना", "sunnā", "verb", ["hears", "listens"],
             [("सुना", "perfective"), ("सुनता", "imperfective")]),
        ])
        was = lk.DICT_DIR
        lk.DICT_DIR = td
        lk._CONNS.map = {}
        try:
            check(lk.available("hi"), "a dictionary that is there is found")
            check(not lk.available("fa"), "and one that is not, is not")

            # A DICTIONARY BUILT WHILE THE SERVER IS RUNNING IS FOUND BY THE
            # THREAD THAT ALREADY LOOKED.  The connection cache was keyed by
            # language alone, so whatever a thread found the first time it
            # asked -- including "there is nothing here" -- it went on
            # answering forever.  On a threading server that meant: press
            # `get it` on the setup page, and every thread that had answered
            # a request before the build kept saying there was no dictionary.
            # It showed as the page offering `get it` for a dictionary
            # plainly in dict/, and as the reader drawing the panel's header
            # with nothing under it -- because `available` asked the
            # filesystem and `look_up` asked the cache, and the two
            # disagreed.
            check(lk.about("fa") is None and lk.look_up("fa", "کتاب") is None,
                  "before it exists, nothing is found -- and that is cached")
            shutil.copy(db, os.path.join(td, "fa.db"))
            check(lk.available("fa") and lk.about("fa"),
                  "the moment the file appears the SAME thread sees it",
                  repr(lk.about("fa")))
            check((lk.look_up("fa", "किताब") or {}).get("words") is not None,
                  "and looks up in it, rather than drawing an empty panel")
            os.unlink(os.path.join(td, "fa.db"))
            check(not lk.available("fa") and lk.about("fa") is None,
                  "and when it is thrown away, the same thread stops "
                  "claiming to have it")
            check(lk.look_up("fa", "کتاب") is None,
                  "a language with no dictionary answers None, not an empty "
                  "list: 'nothing to find with' is not 'nothing found'")
            m = lk.about("hi") or {}
            check(m.get("licence") == "none" and m.get("source") == "a fixture",
                  "the source and its licence travel in the file", repr(m))

            r = lk.look_up("hi", "किताबें")
            w = r["words"][0]
            check(w["hits"] and w["hits"][0]["headword"] == "किताब",
                  "an inflected form reaches its dictionary form",
                  json.dumps(w, ensure_ascii=False)[:200])
            check(w["hits"][0]["note"] == "plural",
                  "with what the ending was doing", w["hits"][0]["note"])

            # THE DANDA.  It is punctuation and it lives INSIDE the Devanagari
            # block, so "is it in the script" cannot answer this -- which is
            # why _keeps() asks Unicode's own categories instead.  Before it
            # did, every sentence-final word in every Devanagari text missed.
            r = lk.look_up("hi", "सुना।")
            check(r["words"][0]["hits"], "a word with the danda stuck to it is "
                  "still found", json.dumps(r["words"][0], ensure_ascii=False)[:160])

            r = lk.look_up("hi", "सुनना")
            check(r["words"][0]["hits"][0]["senses"] == ["hears", "listens"],
                  "the senses come back, capped")

            r = lk.look_up("hi", "ऽऽऽ")
            check(r["words"] == [] or not r["words"][0]["hits"],
                  "a word that is not there is not found, and says what it tried",
                  json.dumps(r["words"], ensure_ascii=False)[:160])

            # nothing here writes.  The file is opened mode=ro, so a write
            # would raise rather than corrupt -- but the check that matters is
            # that the bytes are the same afterwards.
            before = open(db, "rb").read()
            for t in ("किताबें", "सुना।", "घर", "नहीं"):
                lk.look_up("hi", t)
            check(open(db, "rb").read() == before,
                  "and a lookup leaves the dictionary byte for byte as it was")
        finally:
            lk.DICT_DIR = was
            lk._CONNS.map = {}

    # --- AND A DICTIONARY KEYED IN ANOTHER SCRIPT THAN ITS PAGES.  That is
    # what `fold: "deva-iast"` is for, and the affix rules are what make it
    # more than a second spelling to try: AN AFFIX RULE IS WRITTEN IN THE
    # DICTIONARY'S SCRIPT, NOT THE PAGE'S, so a rule applied to the surface
    # form matches nothing -- `बुद्धं` tries itself and `buddhaṃ` and stops one
    # step short of `buddha`, which is right there.  The transliterated
    # spelling has to be an INPUT to the rules and not merely another thing
    # to try.  No language in the registry declares the fold at present, so
    # the rules are set here by hand: a capability with no user is still a
    # capability, and the day a language declares it, it must already work.
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "hi.db")
        _fixture_dict(db, "hi", [
            # romanised headwords, Devanagari pages -- and `saraṇa` is listed
            # with no forms at all, so only an affix rule can reach it, which
            # is the case the checks below are about
            ("saraṇa", "", "noun", ["refuge, shelter"], []),
            ("dhamma", "", "noun", ["the teaching", "a thing"],
             [("dhammo", "nominative singular")]),
        ])
        was, rules_was = lk.DICT_DIR, dict(lk._RULES)
        lk.DICT_DIR = td
        lk._RULES["hi"] = {"fold": "deva-iast",
                           "affixes": [{"suffix": "ṃ", "add": "",
                                        "note": "-ṃ taken off"}]}
        lk._CONNS.map = {}
        try:
            r = lk.look_up("hi", "धम्मो")
            w = r["words"][0]
            check(w["hits"] and w["hits"][0]["headword"] == "dhamma",
                  "a Devanagari word reaches a romanised lemma",
                  json.dumps(w, ensure_ascii=False)[:200])
            check("transliterated" in w["via"],
                  "and the answer says by which route", w["via"])
            check(w["hits"][0]["note"] == "nominative singular",
                  "with what the ending was doing", w["hits"][0]["note"])

            r = lk.look_up("hi", "सरणं")
            w = r["words"][0]
            check(w["hits"] and w["hits"][0]["headword"] == "saraṇa",
                  "an ending is taken off the transliterated form, not the "
                  "Devanagari one", json.dumps(w, ensure_ascii=False)[:200])
            check("-ṃ taken off" in w["via"] and "transliterated" in w["via"],
                  "and the reader is told both halves of how it got there",
                  w["via"])
        finally:
            lk.DICT_DIR = was
            lk._RULES.clear(); lk._RULES.update(rules_was)
            lk._CONNS.map = {}

    # --- A LANGUAGE WITH NO WORD SEPARATOR.  `split_words` hands back the
    # whole chunk as one word, which is right everywhere else in the toolbox
    # and useless to a dictionary: 本を読んだ is not a headword.  The pieces
    # are found by longest match against the dictionary's own form table --
    # so the word list IS the dictionary, and there is nothing extra to
    # install.
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "ja.db")
        _fixture_dict(db, "ja", [
            ("昨日", "kinō", "noun", ["yesterday"], [("きのう", "another spelling")]),
            ("本", "hon", "noun", ["a book"], [("ほん", "another spelling")]),
            ("を", "o", "particle", ["the direct object"], []),
            ("読む", "yomu", "verb", ["to read"], [("読んだ", "past")]),
            ("住む", "sumu", "verb", ["to live, to dwell"], []),
        ])
        was = lk.DICT_DIR
        lk.DICT_DIR = td
        lk._CONNS.map = {}
        try:
            r = lk.look_up("ja", "昨日本を読んだ")
            got = [w["word"] for w in r["words"]]
            check(got == ["昨日", "本", "を", "読んだ"],
                  "a chunk with no spaces in it is cut into its words", repr(got))
            check(all(w["hits"] for w in r["words"]),
                  "and every one of them is found")
            check(r["words"][3]["hits"][0]["headword"] == "読む",
                  "an inflected form reaches its dictionary form",
                  json.dumps(r["words"][3], ensure_ascii=False)[:160])

            # AND THE CUT ITSELF ASKS THE LANGUAGE'S RULES.  住んで is in no
            # dictionary and is unmistakably a word; without the rules the
            # cut left 住 alone and matched んで, absurdly, against whatever
            # two-kana entry happened to exist.
            r = lk.look_up("ja", "住んでいました。")
            got = [w["word"] for w in r["words"]]
            check("住んで" in got,
                  "a te-form is one piece, because the rules say it is a word",
                  repr(got))
            w = next(w for w in r["words"] if w["word"] == "住んで")
            check(w["hits"] and w["hits"][0]["headword"] == "住む",
                  "and it reaches the verb", json.dumps(w, ensure_ascii=False)[:160])
            check("。" not in "".join(got),
                  "punctuation is passed over, not reported as a word nobody "
                  "could find", repr(got))
        finally:
            lk.DICT_DIR = was
            lk._CONNS.map = {}

    # --- MORE THAN ONE AFFIX COMES OFF.  Persian stacks them: نمی‌بینمش is
    # ne- + mi- + بین + -am + -aš, and taking exactly one affix off could
    # never reach the verb -- the prefix came off, or the enclitic did, never
    # both, and the reader was told nothing was found.
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "xx.db")
        _fixture_dict(db, "fa", [
            ("دیدن", "dīdan", "verb", ["to see"], [("بینم", "aorist first-person")]),
            ("کتاب", "kitāb", "noun", ["book"], []),
            ("می‌بینم", "mi-binam", "verb", ["I see"], []),
        ])
        os.rename(db, os.path.join(td, "fa.db"))
        was, rules_was = lk.DICT_DIR, dict(lk._RULES)
        lk.DICT_DIR = td
        lk._CONNS.map = {}
        try:
            r = lk.look_up("fa", "نمی‌بینمش")
            w = r["words"][0]
            check(w["hits"] and w["hits"][0]["headword"] == "دیدن",
                  "a prefix AND an enclitic both come off, and the verb is "
                  "found", json.dumps(w, ensure_ascii=False)[:200])
            check("," in w["via"],
                  "and the reader is told what came off, in the order it did",
                  w["via"])
            check(w["kind"] == "affix" if "kind" in w else True,
                  "a multi-step peel is still a route the language accounts for")

            # SHALLOWEST FIRST is what keeps this safe: a word that IS in the
            # dictionary is found as itself, never explained away as somebody
            # else's stem.  کتاب must not come back as کتا + ب.
            r = lk.look_up("fa", "کتاب")
            check(r["words"][0]["via"] == "as written",
                  "a word the dictionary has is found as itself",
                  r["words"][0]["via"])

            check(len(lk._routes("نمی‌بینمش", languages.get("fa"))) <= lk.MAX_ROUTES,
                  "and the search is bounded, however the rules are written")
        finally:
            lk.DICT_DIR = was
            lk._RULES.clear(); lk._RULES.update(rules_was)
            lk._CONNS.map = {}

    # a zero-width joiner left at an edge is not part of the word: Persian
    # writes نمی + ZWNJ + بینم, so the prefix coming off leaves the joiner
    # leading the stem, and nothing is keyed under that
    check(lk._trim("\u200cبینم") == "بینم" and lk._trim("بینم\u200d") == "بینم",
          "a joiner left by a peel is trimmed off the edge")

    # --- THE VERB PREFIX WRITTEN APART (`join_next`, lib/lang/fa.lookup.json).
    # A plain space where the joiner belongs is how a typewriter, an old
    # printing and much of the Web write می‌کنم -- 13 of the fixture book's
    # chunks and 210 words of 1,500 Tatoeba sentences.  Split there, می was
    # "wine" and the verb was looked for without its prefix, so `می کنم`
    # offered کندن (to dig) beside کردن.  The two are one word now, shown as
    # the text writes them; but only where together they are a verb -- می is
    # a prefix rule of its own, and `می ناب` (pure wine) came back as ناب --
    # and only with nothing but the space between them.
    with tempfile.TemporaryDirectory() as td, _DictDir(td):
        _tiny_dict(os.path.join(td, "fa.db"), "fa", [
            ("می", "noun"),
            ("کردن", "verb", "", "", [("میکنم", "first-person indicative present singular"),
                                      ("کنم", "aorist first-person indicative singular")]),
            ("کندن", "verb", "", "", [("کنم", "aorist first-person indicative singular")]),
            ("ناب", "adj"),
            ("فکر", "noun")])
        r = lk.look_up("fa", "فکر می کنم")
        got = [w["word"] for w in r["words"]]
        check(got == ["فکر", "می کنم"],
              "a mi- written apart is looked up as one word with the verb after "
              "it, and shown as the text writes the two", repr(got))
        w = r["words"][-1]
        check([h["headword"] for h in w["hits"]] == ["کردن"]
              and w["via"].startswith("as one word"),
              "and it is the verb می‌کنم is -- not wine, and not کندن (to dig), "
              "which کنم alone also is -- found `as one word`",
              json.dumps([w["via"], [h["headword"] for h in w["hits"]]], ensure_ascii=False))
        w = lk.look_up("fa", "نمی کنم")["words"][0]
        check(w["word"] == "نمی کنم" and "کردن" in [h["headword"] for h in w["hits"]]
              and "nemi-" in w["via"],
              "the negative nemi- written apart is joined too, and the reader is "
              "told it came off", json.dumps([w["word"], w["via"]], ensure_ascii=False))
        got = [w["word"] for w in lk.look_up("fa", "می، کنم")["words"]]
        check(got == ["می،", "کنم"],
              "a comma between them keeps them two words", repr(got))
        got = [(w["word"], [h["headword"] for h in w["hits"]])
               for w in lk.look_up("fa", "می ناب")["words"]]
        check(got == [("می", ["می"]), ("ناب", ["ناب"])],
              "two words that together find no verb were never one: می ناب is "
              "wine and pure, not ناب behind a verb prefix", repr(got))
        w = lk.look_up("fa", "نمی سوزانند")["words"][-1]
        check(w["word"] == "سوزانند" and not w["hits"]
              and "نمی‌سوزانند" in w["tried"],
              "a join that finds nothing leaves both words as they were, and the "
              "word after it says the joined spelling was tried too",
              json.dumps(w["tried"], ensure_ascii=False))
    check(lk._join_rule(languages.get_or_default("it")) is None,
          "and a language that declares no join_next joins nothing")
    # THE RECIPE HAS TO FIND THE JOINED WORD TOO.  lib/verbs/fa.py places the
    # hit's word among the chunk's tokens to see the compound before it, and
    # compared one token at a time it never found `می کند`: 60 of 469
    # compounds lost their reading, `گریه می کند` offered کردن with its own
    # meaning instead of the compound's empty one and the \bw left to add.
    if lk.available("fa"):
        import verbs
        r = verbs.attach(lk.look_up("fa", "گریه می کند"), "fa", "گریه می کند", "en")
        vb = next((h.get("vb") for w in r["words"] if w["word"] == "می کند"
                   for h in w["hits"] if h.get("vb")), None) or {}
        check(vb.get("lemma") == "کردن" and vb.get("tex", "").endswith("{}")
              and any("گریه" in m for m in vb.get("missing") or []),
              "and the Persian recipe finds the joined word in its chunk: گریه "
              "می کند is the compound's light verb with an empty meaning and the "
              "\\bw for گریه left to add",
              json.dumps({k: vb.get(k) for k in ("lemma", "tex", "missing")},
                         ensure_ascii=False))
        # ...AND THE WHOLE COMPOUND IS WRITTEN OUT, ready for the button that
        # puts it in as the ONE entry it is: not the light verb and a
        # sentence about the word it carries, and not two entries either
        cp = vb.get("compound") or {}
        check(cp.get("whole") == "گریه کردن"
              and cp.get("tex") == vb.get("tex", "") + "\\bw{گریه}{gerye}{to cry}"
              and cp.get("bw") == "\\bw{گریه}{gerye}{to cry}"
              and cp.get("plain", "").startswith("گریه کردن gerye kardan to cry (")
              and "\\" not in cp.get("plain", "") and cp.get("complete") is True,
              "and the compound is written out whole -- the \\vb with the \\bw run "
              "onto it for the book, the compound said and glossed as a whole for "
              "a video", json.dumps(cp, ensure_ascii=False))
    else:
        skip("the Persian recipe on a joined word (no dict/fa.db installed)")

    # --- A BETTER READING, HANDED IN.  lib/lookup never imports the model:
    # the dictionary is the half that works without one.  The caller that
    # has both passes the pieces down, and a piece the dictionary cannot
    # place is looked for under the spellings that came with it.
    with tempfile.TemporaryDirectory() as td:
        db = os.path.join(td, "ja.db")
        _fixture_dict(db, "ja", [
            ("お爺さん", "ojiisan", "noun", ["grandfather"], []),
            ("と", "to", "particle", ["and"], []),
            ("遺産", "isan", "noun", ["an inheritance"], [("いさん", "another spelling")]),
            ("おじ", "oji", "noun", ["an uncle"], []),
            ("住む", "sumu", "verb", ["to live, to dwell"], []),
            ("居る", "iru", "verb", ["to be"], [("いました", "polite past")]),
            # a te-form the dictionary lists OUTRIGHT, which is the ordinary
            # case and the one that used to defeat the guard below
            ("見る", "miru", "verb", ["to see"], [("見て", "te-form")]),
            ("下さる", "kudasaru", "verb", ["to give"], [("ください", "please")]),
            # two plain words with no rule between them: the cut is correct
            # and nothing conjugates
            ("子供", "kodomo", "noun", ["a child"], []),
            ("の", "no", "particle", ["of"], []),
        ])
        was = lk.DICT_DIR
        lk.DICT_DIR = td
        lk._CONNS.map = {}
        try:
            got = [w["word"] for w in lk.look_up("ja", "おじいさんと")["words"]]
            check(got == ["おじ", "いさん", "と"],
                  "on its own, longest match reads おじいさん as おじ + いさん "
                  "-- two strings that are in the dictionary and neither of "
                  "which is the word", repr(got))
            r = lk.look_up("ja", "おじいさんと", pieces=[
                {"word": "おじいさん", "lemmas": ["おじいさん", "お爺さん"]},
                {"word": "と", "lemmas": ["と"]}])
            w = r["words"][0]
            check(w["word"] == "おじいさん" and w["hits"]
                  and w["hits"][0]["headword"] == "お爺さん",
                  "handed a better reading it finds the grandfather, under "
                  "the spelling that came with it",
                  json.dumps(w, ensure_ascii=False)[:180])
            check("under お爺さん" in w["via"], "and says under what", w["via"])

            # AND THE FALLBACK MUST ACCOUNT FOR ITSELF.  A model piece the
            # dictionary cannot place is cut again offline -- but only when
            # the language can EXPLAIN the cut, which is the difference
            # between 住んで (a te-form the rules take apart) and おじ+いさん
            # (two coincidences).
            # no lemmas: this is what the model actually returns for a verb
            # complex it has read as one word, and the case the fallback is
            # for.  (With a lemma it would resolve on that and never get here,
            # which is better still.)
            r = lk.look_up("ja", "住んでいました", pieces=[
                {"word": "住んでいました", "lemmas": []}])
            got = [w["word"] for w in r["words"]]
            check(got == ["住んで", "いました"] and all(w["hits"] for w in r["words"]),
                  "a piece nobody can place is cut again where the rules "
                  "account for the pieces", repr(got))
            r = lk.look_up("ja", "おじいさん", pieces=[
                {"word": "おじいさん", "lemmas": []}])
            got = [w["word"] for w in r["words"]]
            check(got == ["おじいさん"] and not r["words"][0]["hits"],
                  "and left alone, unfound, where they do not: an honest "
                  "blank beats a confident wrong answer", repr(got))

            # COULD a rule explain the piece, not DID one do the finding.
            # `_resolve` stops at the first route that resolves, and for an
            # inflected form that is usually the SURFACE one, because
            # dictionaries list inflections too.  見て is in the form table,
            # so the te-form rule that also explains it was never reached,
            # 見て + ください looked like two coincidences, and the reading
            # was thrown away.  Against the real dictionary that cost
            # してください, 待っている and 書いてある, all three of which the
            # offline cut had right.
            r = lk.look_up("ja", "見てください", pieces=[
                {"word": "見てください", "lemmas": []}])
            got = [w["word"] for w in r["words"]]
            check(got == ["見て", "ください"] and all(w["hits"] for w in r["words"]),
                  "a piece the dictionary lists outright is still ACCOUNTED "
                  "for when a rule could reach it too", repr(got))

            # AND A CUT WHERE NOTHING CONJUGATES AT ALL is still a good cut.
            # 子供 + の is two words and no rule; asking whether ANY piece
            # came through an affix rule threw it away, along with 日本の and
            # every other noun + particle in the language.
            r = lk.look_up("ja", "子供の", pieces=[{"word": "子供の", "lemmas": []}])
            got = [w["word"] for w in r["words"]]
            check(got == ["子供", "の"] and all(w["hits"] for w in r["words"]),
                  "a noun and a particle are two words, and no rule has to "
                  "vouch for either", repr(got))
            # while いさん, which the dictionary holds ONLY as `another
            # spelling` of 遺産, is not a word here and never was
            check(not lk._stands(lk._conn("ja"), "いさん",
                                 languages.get_or_default("ja")),
                  "a string held only as another spelling of something else "
                  "does not stand as a word")
            check(lk._stands(lk._conn("ja"), "子供",
                             languages.get_or_default("ja")),
                  "and one the dictionary has under its own spelling does")
        finally:
            lk.DICT_DIR = was
            lk._CONNS.map = {}

    # --- what getdict keeps, and what it now throws away
    import getdict
    ja = languages.get("ja")
    forms = {f: t for f, t, _r in getdict._forms({
        "word": "お爺さん",
        "forms": [{"form": "お爺さん", "tags": ["canonical"]},
                  {"form": "ojiisan", "tags": ["romanization"]},
                  {"form": "住む intransitive godan", "tags": ["canonical"]},
                  {"form": "ja-verb", "tags": ["inflection-template"]}],
        "head_templates": [{"name": "ja-noun", "args": {"1": "お%じい%さん"}}],
    }, ja)}
    check("おじいさん" in forms,
          "a reading in the head template becomes a form, with Wiktionary's "
          "own %% markers taken out of it", repr(sorted(forms)))
    check("住む intransitive godan" not in forms,
          "and a headword LINE is not a form of a language written without "
          "spaces", repr(sorted(forms)))
    check("ja-verb" not in forms, "nor is the name of an inflection table")
    it = languages.get("it")
    forms = {f: t for f, t, _r in getdict._forms({
        "word": "andare", "forms": [{"form": "vado", "tags": ["first-person"]}],
        "head_templates": [{"name": "it-verb", "args": {"1": "and", "2": "are"}}],
    }, it)}
    check(forms == {"vado": "first-person"},
          "a Latin-script language has no script to test against, so nothing "
          "is guessed at from its templates", repr(forms))

    # --- PERSIAN'S OWN INVENTORY covers the two things Wiktionary leaves
    # out.  One is a form carrying an object enclitic: می‌سازمت is the poem's
    # word (دوباره می‌سازمت وطن) and was the report that started this.  The
    # other is the past tense of the 456 verbs of 1402 that arrive with no
    # conjugation table at all -- 1,116 forms absent -- which is reached by
    # putting the infinitive's ن back rather than taking letters off.
    if lk.available("fa"):
        for word, want, why in (
                ("می‌سازمت", "ساختن", "the enclitic -at, on a verb Wiktionary lists"),
                ("نمی‌بینمش", "دیدن", "an enclitic AND a prefix, neither listed"),
                ("پولشان", "پول", "the -ešān enclitic on a noun"),
                ("چشمشان", "چشم", "and again"),
                ("خانه‌ات", "خانه", "the -at enclitic after a vowel"),
                ("پوسیدم", "پوسیدن", "a past tense Wiktionary does not list"),
                ("آسودیم", "آسودن", "and its plural"),
                ("نزدیم", "زدن", "the NEGATIVE past: rebuilt, not shaved, so "
                                 "it is not read as نزد the preposition")):
            r = lk.look_up("fa", word)
            w = (r or {"words": [{}]})["words"][0]
            got = w["hits"][0]["headword"] if w.get("hits") else None
            check(got == want, "%s finds %s -- %s" % (word, want, why),
                  "%s (%s)" % (got, w.get("via")))
        # A SECOND PREFIX IS ALWAYS THE SEARCH EATING THE WORD.  Each of
        # these is a headword whose opening letters look like ب + ن; without
        # the one-prefix guard they came back as village, door and saddle.
        for word in ("بنده", "بندر", "بنزین", "بنیاد"):
            r = lk.look_up("fa", word)
            w = r["words"][0]
            got = w["hits"][0]["headword"] if w.get("hits") else None
            check(got == word, "%s is itself, not two prefixes off something "
                               "else" % word, "%s (%s)" % (got, w.get("via")))
        check(lk.MAX_PEEL == 2,
              "two strips, not three: depth 3 gained no correct answer over "
              "all 16,879 headwords and invented thirty (زرتشت -> زر)")

        # and nothing that was already right may have been taken away
        for word, want in (("کتاب", "کتاب"), ("دیدن", "دیدن"), ("می‌سازم", "ساختن"),
                           ("دارم", "داشتن"), ("مردم", "مردم")):
            r = lk.look_up("fa", word)
            w = r["words"][0]
            got = w["hits"][0]["headword"] if w.get("hits") else None
            check(got == want, "%s is still %s, found as written" % (word, want),
                  "%s (%s)" % (got, w.get("via")))

        # THE FIXTURE BOOK'S mi- AND nemi- WRITTEN APART, and Tatoeba's: each
        # is its verb as one word, and what the split offered beside it --
        # نم (moisture) for نمی, the four pages of می, کرد (a Kurd) for کرد --
        # is gone.  نمی دانم also walks past the phrase page نمی‌دانم to the
        # verb a vocabulary line needs.
        for text, word, want in (("کَسی نِمی بینَد", "نِمی بینَد", "دیدن"),
                                 ("دیگَر پیرَت می دانَد", "می دانَد", "دانستن"),
                                 ("بَرایِ خود حاضِر می کَرد", "می کَرد", "کردن"),
                                 ("من آنرا کافی نمی دانم.", "نمی دانم.", "دانستن")):
            ws = lk.look_up("fa", text)["words"]
            w = next((x for x in ws if x["word"] == word), None)
            got = [h["headword"] for h in w["hits"]] if w else []
            check(got[:1] == [want] and all(h["pos"] == "verb" for h in w["hits"]),
                  "`%s` is %s, read as one word and only as the verb" % (word, want),
                  json.dumps([[x["word"] for x in ws], got], ensure_ascii=False))
    else:
        skip("no dict/fa.db: Persian's own affixes are not exercised")

    # --- EVERY MODULE STILL IMPORTS.  A module was once renamed and another
    # went on importing the old name, so a whole entry point died with
    # ModuleNotFoundError and nothing noticed, because no test ever loaded
    # it.  A module that cannot be imported is a module that cannot be
    # tested, so this comes first.
    # A file another module RUNS in its own namespace (exec(compile(<that file>)), as glossing.py runs
    # lib/glossspan.py, "THE SEAM") is not a module: its names are its host's, so it is checked by importing the
    # host; found by reading the few lines before each exec(compile( (as tests/test_sandbox.py does).
    lib_names = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, "lib"))
                       if f.endswith(".py") and not f.startswith("_"))
    run_by = {}
    for host in lib_names:
        with open(os.path.join(ROOT, "lib", host + ".py"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        for i, ln in enumerate(lines):
            if "exec(compile(" in ln:
                for back in lines[max(0, i - 5):i + 1]:
                    for name in re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)\.py"', back):
                        run_by.setdefault(name, host)
    for name in lib_names:
        host = run_by.get(name)
        code, out = run([sys.executable, "-c", "import " + (host or name)],
                        cwd=os.path.join(ROOT, "lib"), timeout=60)
        check(code == 0, ("lib/%s.py imports" % name) if not host else
              ("lib/%s.py is run by lib/%s.py, which imports" % (name, host)), out.strip().split("\n")[-1])

    # --- THE PLAYER PAGE OF A VIDEO ON YOUTUBE, AS THE SERVER WRITES IT.
    # This block used to hold the server's `help` flag to the truth (is a
    # dictionary, a corpus or a model installed for the language?), because
    # the player drew an unglossed chunk as bare text -- no hover, no cloud,
    # no ✎, no dictionary -- unless that flag or the video's draft flag said
    # something could help with it.  Neither decides anything now.  An
    # unglossed chunk is legal in every video, and the player makes every
    # unglossed chunk of target text a phrase whatever is or is not
    # installed, as a book's reader always has; it reads no `help` and no
    # draft flag at all.  Nor does the server write `help` into the page any
    # more: it went from ytpages' player config together with the lookup,
    # corpus and getmt imports that answered it, and tests/gloss_llm_video.mjs
    # holds it absent from the page the browser is served.  Whether the
    # phrase is drawn is the player's own render, which only a browser can
    # drive.  What is left to ask here is where the film is.
    sys.path.insert(0, os.path.join(ROOT, "youtube", "lib"))
    import ytpages                                             # noqa: E402
    # a video with NO film of its own: what this asks about is the YouTube
    # shape, and a local video sitting in the tree is not that
    src = None
    fx = sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))
    park = None
    if fx:
        one = os.path.dirname(fx[0])
        park = os.path.join(W.VIDEOS,
                            os.path.basename(os.path.dirname(one)),
                            os.path.basename(one))
        if not os.path.exists(park):
            os.makedirs(os.path.dirname(park), exist_ok=True)
            shutil.copytree(one, park)
        else:
            park = None
    try:
        for v in ytpages.list_videos():
            _m, where = ytpages.find_video(v.get("id") or "")
            if where and bundle_film_at(where):
                continue                       # that one IS a film; not this test
            src = ytpages.player_page(v.get("id") or "")
            if src:
                break
    finally:
        if park and _removable(park):
            shutil.rmtree(park, ignore_errors=True)
    if src and "window.YTFRANK=" in src:
        cfg = json.loads(src.split("window.YTFRANK=", 1)[1]
                         .split("</script>", 1)[0].strip().rstrip(";"))
        # WHERE THE FILM IS, for a video that is one.  A video on YouTube
        # says "" and the page then reaches YouTube the way it always did;
        # nothing in video.json declares either, the file being there is the
        # whole of the fact.
        check(cfg.get("media") == "",
              "a video on YouTube names no film of its own", repr(cfg.get("media")))
    else:
        skip("no video installed: the player page of a video on YouTube is not exercised")

    # --- EACH READER'S OWN SWITCH NAME.  The two readers are separate
    # scripts that do the same job with different variables: the book reader
    # keeps the dictionary switch on DICT.on, the player keeps it in `opts`.
    # Writing one file's name into the other reads as `undefined`, which is
    # falsy, which silently turns the feature OFF rather than raising
    # anything -- exactly how the player's prefetch was left never asking.
    js = open(os.path.join(ROOT, "youtube", "lib", "player.js"),
              encoding="utf-8").read()
    check("DICT.on" not in js,
          "the player does not use the book reader's DICT.on: its own "
          "switch is opts.dict")
    tex = open(os.path.join(ROOT, "lib", "tex2html.py"), encoding="utf-8").read()
    check("DICT.on" in tex,
          "while the book reader's switch is exactly that name")

    # --- ENGLISH, EXPLAINED IN ENGLISH.  Every dictionary is the English
    # Wiktionary's, so English's own senses are definitions written in the
    # language being learned, and both readers keep them behind a switch of
    # their own: offered only where the server says the dictionary defines
    # its words, off until turned on, the whole entry asked for only then,
    # and translated only on a second switch.
    player_html = open(os.path.join(ROOT, "youtube", "lib", "player.html"),
                       encoding="utf-8").read()
    for name, src, page in (("the book reader", tex, tex), ("the player", js, player_html)):
        check('id="defmode"' in page and 'id="defmt"' in page,
              "%s has a definitions switch, and one to translate them" % name)
        check("DICT.defines = !!j.definitions" in src,
              "%s offers them only where the dictionary defines its words" % name)
        check("if (defsOn()) body.senses = 'all'" in src,
              "%s asks for the whole entry only with the definitions on" % name)
        check("defsTranslated()" in src and "ParsehMT.translate(" in src.split("function defsInto", 1)[-1],
              "%s translates the definitions with the model in the page" % name)
        check("Parseh.senseLabels(" in src,
              "%s labels a definition as the other reader does (lib/parseh.js)" % name)
    check("store('yt_defs', false)" in js and "MINE('defs')) === '1'" in tex,
          "and both start with the definitions off")
    # ... and the editor's sources read them in the gloss language too, from
    # a switch of the editor's own -- the book's sheet lies over the header
    for name, src in (("the book reader", tex), ("the player", js)):
        check("'sdefmt'" in src and "'sdef'" in src and "defsRead(dict, '.sdef'" in src,
              "%s's sources read English's senses in the gloss language, from a "
              "switch over the dictionary's rows" % name)

    # --- WRITING IS ALWAYS ON IN THE BOOK READER, as it is in the player: no
    # header switch and no mode, the cloud's pencil always, and a pencil over
    # a chunk that opens no cloud -- the click on a chunk left to play.
    check("setGlossing" not in tex and 'id="edittext"' not in tex
          and "contains('glossing')" not in tex,
          "the book reader has no edit mode to turn on")
    check('id="chpen"' in tex and "function penAt" in tex
          and "p.className = 'mkedit'" in tex,
          "a pencil in every cloud, and one over a chunk that opens none")

    # --- A BOOK BROUGHT BACK GOES ON THE W.SHELF, AND ITS OWN CARD BUILDS IT.
    # The panel carried a build button of its own once; it was taken away on
    # purpose, so that a book installed is grey like any book nobody has built
    # and there is one way to build it rather than two.  So what is asserted
    # here is the absence -- and above all that no command to copy into a
    # terminal came back in its place, which is no door at all on a machine
    # without one.  The panel's own words, after a real upload, are driven in
    # tests/smart/page/books-hand.mjs; what can be read off the markup is read off it here.
    import make_index
    panel = make_index.bundle_panel("book", "/books/__upload")
    check("takecopy" not in panel and "Parseh.copy" not in panel
          and "build.sh" not in panel,
          "the bring-back panel hands over no command to copy")
    check('id="takebuild"' not in panel and "buildBook" not in panel
          and 'id="takereload"' in panel,
          "it builds nothing itself, and offers the list the card is on")
    _mi = io.open(make_index.__file__, encoding="utf-8").read()
    check('class="card-build"' in _mi and "data-build=" in _mi,
          "and the book's own card is the one thing that builds it")

    # --- THE LOCAL FILM ANSWERS EVERY QUESTION THE PLAYER ASKS.  A film on
    # this machine stands behind the same object YouTube's iframe does, and
    # the list of what that object is asked was made by reading the
    # transcript's callers -- which missed the Anki panel's frame capture,
    # so `isMuted` was called on an object that had no such method and the
    # button threw on every local film.  The list is now taken from the file
    # itself: whatever the player is asked, the film must answer.
    asked = set(re.findall(r"\bplayer\.([A-Za-z_$][\w$]*)\s*\(", js))
    shim = js.split("player = {", 1)[1].split("\n    };", 1)[0] if "player = {" in js else ""
    answers = set(re.findall(r"^\s{6}([A-Za-z_$][\w$]*)\s*:\s*function", shim, re.M))
    missing = sorted(asked - answers)
    check(not missing and answers,
          "the local film answers all %d methods the player is asked for"
          % len(asked), "missing: %s" % ", ".join(missing) if missing
          else "found none -- the shim could not be read")

    # --- the two doors, and only the two doors.  The studio and the card
    # store were left out of this deliberately: neither reads a dictionary,
    # and an import here would be the first step towards their doing so.
    for mod in ("markdown/app/server.py", "markdown/app/store.py",
                "markdown/app/htmlgen.py", "youtube/lib/anki_store.py",
                "youtube/lib/anki_export.py"):
        src = open(os.path.join(ROOT, mod), encoding="utf-8").read()
        check(not re.search(r"^\s*import lookup\b", src, re.M),
              "%s does not reach for the dictionary" % mod)

    # --- IT CAN BE FOUND.  A feature reachable only from a command line
    # nobody was told about is a feature nobody has, which is what this was:
    # the page existed and nothing linked to it.  These checks lived in the
    # model's section, and would have been deleted with it.
    import lookuppage
    rows = lookuppage.dictionaries()
    check(len(rows) == len(languages.LANGS),
          "the page lists every language the toolbox teaches, whether or "
          "not it has a dictionary", "%d of %d" % (len(rows), len(languages.LANGS)))
    check(all({"code", "name", "have", "entries", "licence", "size"} <= set(r)
              for r in rows),
          "each with what it has, where it came from and how big it is")
    page = lookuppage.page()
    for want, why in (("data-get=", "a button to fetch one"),
                      ("data-remove=", "a button to throw one away"),
                      ("data-stop=", "a button to stop one on its way"),
                      ("data-all=", "and one to get everything a language can have")):
        check(want in page, "the page carries %s" % why)
    # (MediaWiki's own words are none of them: a language's own Wiktionary, once built, shows here the pages of it
    # that were not understood, as they are written there)
    unfilled = [x for x in re.findall(r"__[A-Z]+__", page) if x not in ("__NOTOC__", "__TOC__", "__FORCETOC__")]
    check(not unfilled, "and every placeholder in it was filled", repr(unfilled[:3]))
    check("/lookup/api/" in page,
          "and its buttons post where the server listens")
    hub = serve_hub()
    door = re.search(r'<a class="door wide" href="/settings/reading-help/">.*?</a>', hub, re.S)
    check(door and '<template data-hub-count="dicttags"></template>' in door.group(0),
          "the hub has a door to it -- the whole difference between a "
          "feature and a feature somebody can use")
    reader = io.open(os.path.join(LIB, "tex2html.py"), encoding="utf-8").read()
    player = io.open(os.path.join(YT_LIB, "player.html"), encoding="utf-8").read()
    check('id="lookupset"' in reader and 'id="lookupset"' in player,
          "and so do both readers, beside the switch and not behind it: "
          "somebody without a dictionary is who needs to find it")

    # --- PREPARING WHAT IS COMING, in both readers.  The look-ahead used to
    # be read off the model's own state object, so deleting that object
    # would have stopped the dictionary preparing anything, silently.
    both = [reader, io.open(os.path.join(YT_LIB, "player.js"), encoding="utf-8").read()]
    for name, src in zip(("the book reader", "the player"), both):
        check("function prePump" in src and "function preTargets" in src,
              "%s prepares what is coming" % name)
        check("PRE.busy" in src and "PRE.queue.shift" in src,
              "%s prepares ONE chunk at a time" % name)
        check("PRE.touched" in src and "1500" in src,
              "%s waits for a moment's quiet first" % name)
        check(re.search(r"\bAHEAD\s*=\s*10\b", src),
              "%s looks ten sentences ahead, from a constant of its own"
              % name)


def _heads(r, word=None):
    """The headwords a lookup answered, for one word of the chunk (the first
    that has any hits, when none is named)."""
    for w in (r or {}).get("words") or []:
        if (word is None and w["hits"]) or w["word"] == word:
            return [h["headword"] for h in w["hits"]]
    return []


def test_hits():
    """What a hit carries, and the order the hits come in.

    A verb that is not among a word's four hits cannot be offered as a \\vb
    at all, and every rule below was a verb lost off the end of four, or a
    lemma handed the wrong sound: the sidebar writes what the hit says, and
    it wrote `\\dw{ساختن}{mi-sāzam}` -- the lemma with the inflected form's
    sound.  Each rule is tried on a dictionary of a few words built here,
    written the way the one case needs, so that the rule and nothing else
    decides; a few are then asked of the real dictionaries, where installed.
    """
    import unicodedata
    import lookup as lk
    import languages

    def ask(code, entries, text):
        with tempfile.TemporaryDirectory() as td, _DictDir(td):
            ids = _tiny_dict(os.path.join(td, code + ".db"), code, entries)
            return lk.look_up(code, text), ids

    # --- WHAT A HIT CARRIES.  Its entry (the only thing that tells two رفتن
    # apart, and what the verb builder reads the table of), the sound of the
    # word IN THE CHUNK (translit) and the sound of the LEMMA (head_sound),
    # which are two different things exactly when it matters.
    r, ids = ask("fa", [("ساختن", "verb", "sâxtan", "[sɒːx.t̪æn]",
                         [("می‌سازم", "first-person present singular", "mí-sâzam")])],
                 "می‌سازم")
    h = ((r["words"][0]["hits"] if r["words"] else []) or [{}])[0]
    check(h.get("entry") == ids[0], "a hit names the entry it is", repr(h.get("entry")))
    check(h.get("translit") == "mi-sāzam" and h.get("head_sound") == "sāxtan",
          "and says the word as the chunk has it (mi-sāzam) apart from the "
          "lemma's own sound (sāxtan) -- never the reached form's",
          json.dumps({k: h.get(k) for k in ("translit", "head_sound", "said")},
                     ensure_ascii=False))

    # --- A NAME REACHED THROUGH ITS LOWER CASE IS NOT THE WORD.  getdict
    # writes a capitalised headword's folded spelling beside it with the same
    # empty note, so `given` was the name Given as surely as it was give's
    # participle -- and with four places, English lost give.
    r, _ = ask("en", [("Given", "name", "", "", [("given", "")]),
                      ("give", "verb", "", "", [("given", "participle past")])],
               "he has given it")
    got = _heads(r, "given")
    check(got == ["give", "Given"],
          "a word that is a name only once its capital is gone comes after "
          "the verb it is a form of (given: give, then Given)", repr(got))

    # --- A HEADWORD OF SEVERAL WORDS reached through a bare cell of its
    # table goes after every single word: بلد بودن lists هستند with no note,
    # and هستند came back as six compounds and never as بودن.  The compound
    # is written first here, so only the rule can put it second.
    r, _ = ask("fa", [("بلد بودن", "verb", "", "", [("هستند", "")]),
                      ("بودن", "verb", "", "", [("هستند", "present plural third-person")])],
               "هستند")
    got = _heads(r)
    check(got == ["بودن", "بلد بودن"],
          "a spaced compound reached through a spaceless cell ranks below the "
          "single word (هستند: بودن, then بلد بودن)", repr(got))

    # --- AN AUXILIARY IS NOT A FORM OF THE VERB IT HELPS.  `haben` is the
    # auxiliary row of 9 243 German verbs, and `Wir haben Zeit` listed raven
    # and listen.  An entry reached only that way, or only through a
    # multiword row, is no answer; haben itself keeps its own.
    r, _ = ask("de", [("raven", "verb", "", "", [("haben", "auxiliary")]),
                      ("listen", "verb", "", "", [("haben", "multiword-construction perfect")]),
                      ("haben", "verb", "", "", [("haben", "auxiliary")])],
               "Wir haben Zeit")
    got = _heads(r, "haben")
    check(got == ["haben"],
          "an entry reached only as an auxiliary or a multiword row is not a "
          "hit (haben: not raven, not listen)", repr(got))

    # --- A BARE STEM GOES LAST, where the word is also somebody's headword
    # (fa.lookup.json `bare_stem`): در is the preposition, and دریدن's stem.
    r, _ = ask("fa", [("دریدن", "verb", "", "", [("در", "present stem")]),
                      ("در", "prep")], "در")
    got = _heads(r)
    check(got == ["در", "دریدن"],
          "a present stem that is also a word of its own ranks last (در: the "
          "preposition, then دریدن)", repr(got))

    # --- AFTER -masu, THE VERB.  The rule that takes ました off says which
    # rows answer it (`prefer`: the stem), so 来ました is 来る before 来.
    r, _ = ask("ja", [("来", "noun"),
                      ("来る", "verb", "kuru", "", [("来", "stem", "ki")])], "来ました")
    got = _heads(r)
    check(got[:1] == ["来る"],
          "after ます comes off, the entry reached through its stem comes "
          "first (来ました: 来る)", repr(got))

    # --- A SIMPLIFIED WORD IS THE WORD.  Wiktionary files Chinese under the
    # Traditional spelling and the Simplified one as a row noted
    # `Simplified-Chinese`; 幫倒忙, which carries 帮忙 with no note, came
    # first.  And the hit says how the TEXT spells it, so a Simplified book
    # is never handed a Traditional \dw.
    r, _ = ask("zh", [("幫倒忙", "verb", "bāng dàománg", "", [("帮忙", "")]),
                      ("幫忙", "verb", "bāngmáng", "", [("帮忙", "Simplified-Chinese")])],
               "帮忙")
    hits = r["words"][0]["hits"] if r["words"] else []
    check([x["headword"] for x in hits] == ["幫忙", "幫倒忙"],
          "a Simplified surface counts as the entry's own (帮忙: 幫忙 first)",
          repr([x["headword"] for x in hits]))
    check(hits and hits[0].get("spelled") == "帮忙" and not hits[-1].get("spelled"),
          "and the hit carries `spelled`, the text's own spelling",
          repr([x.get("spelled") for x in hits]))

    # --- COMPOSED FIRST.  ड़ has a code point of its own (U+095C) that NFC
    # takes apart, and no row of a dictionary holds it: typed with it, वह रो
    # पड़ी found no पड़ना.
    nfc = lambda s: unicodedata.normalize("NFC", s)
    r, _ = ask("hi", [(nfc("पड़ना"), "verb", "paṛnā", "",
                       [(nfc("पड़ी"), "feminine perfective singular", "paṛī")])],
               "वह रो प\u095cी।")
    check("पड़ना" in [nfc(x) for x in _heads(r)],
          "a word typed with a precomposed nukta letter is found (the chunk "
          "is NFC-normalised)", repr(_heads(r)))

    # --- TURKISH HAS TWO I'S.  casefold() made İstiyorum `i̇stiyorum`, with a
    # combining dot no row carries, and Islanmak `islanmak`, which is not
    # Turkish: every verb opening a sentence with either letter was lost.
    tr = languages.get_or_default("tr")
    check(lk._fold("İstiyorum", tr) == "istiyorum" and lk._fold("Islanmak", tr) == "ıslanmak",
          "Turkish folds İ to i and I to ı", "%s %s" % (lk._fold("İstiyorum", tr),
                                                        lk._fold("Islanmak", tr)))
    r, _ = ask("tr", [("istemek", "verb", "", "", [("istiyorum", "first-person present singular")]),
                      ("ıslanmak", "verb")], "İstiyorum. Islanmak")
    got = [h for w in r["words"] for h in (w["hits"] or [])[:1]]
    check([h["headword"] for h in got] == ["istemek", "ıslanmak"],
          "and so a sentence opening with either reaches its verb",
          repr([h["headword"] for h in got]))

    # --- A CAPITAL THAT OPENS A SENTENCE IS NOT A NAME'S.  `Seppe la
    # verità` answered with the name Seppe alone and never with sapere, whose
    # past it is.  The lower case is asked, and the name kept after it.
    r, _ = ask("it", [("Seppe", "name"),
                      ("sapere", "verb", "", "", [("seppe", "historic past singular third-person")])],
               "Seppe la verità")
    got = _heads(r, "Seppe")
    check(got == ["sapere", "Seppe"],
          "a capitalised first word that finds only names is looked up in "
          "lower case too, and the verb comes first (Seppe: sapere, Seppe)",
          repr(got))

    # --- AND THE REAL DICTIONARIES, where they are installed: the same
    # rules, on the rows that taught them.
    real = [("fa", "می‌سازم", lambda hs: hs and hs[0]["headword"] == "ساختن"
             and hs[0]["head_sound"] == "sāxtan" and hs[0]["translit"] != "sāxtan",
             "می‌سازم is ساختن, said sāxtan and not as the form"),
            ("fa", "هستند", lambda hs: hs and hs[0]["headword"] == "بودن",
             "هستند is بودن before any compound of it"),
            ("zh", "帮忙", lambda hs: hs and hs[0]["headword"] == "幫忙"
             and hs[0]["spelled"] == "帮忙", "帮忙 is 幫忙, spelled 帮忙"),
            ("ja", "来ました", lambda hs: hs and hs[0]["headword"] == "来る",
             "来ました is 来る"),
            ("de", "haben", lambda hs: hs and not {"raven", "listen"}
             & {h["headword"] for h in hs}, "haben lists neither raven nor listen"),
            ("hi", "वह रो प\u095cी।", lambda hs: hs and nfc(hs[0]["headword"]) == nfc("पड़ना"),
             "पड़ी typed with U+095C is पड़ना"),
            ("it", "Seppe la verità", lambda hs: hs and hs[0]["headword"] == "sapere",
             "Seppe at a sentence's head is sapere")]
    for code, text, ok_, why in real:
        if not lk.available(code):
            skip("no dict/%s.db: %s is not asked of the real dictionary" % (code, why))
            continue
        r = lk.look_up(code, text)
        w = next((w for w in r["words"] if w["hits"] and (
            code != "hi" or w["word"].startswith("प"))), None)
        hs = w["hits"] if w else []
        check(ok_(hs), "the real dictionary: %s" % why,
              json.dumps([(h["headword"], h.get("spelled"), h["translit"],
                           h["head_sound"]) for h in hs], ensure_ascii=False)[:300])


def test_translit():
    """The dictionary's sound, written the way the edition writes one."""
    import translit

    # --- FRENCH IS A RESPELLING, NOT A TABLE: the final mute e, elision and
    # liaison, no doubled letters, and nothing at all for a sound the scheme
    # has no letter for (docs/lang/fr.md).
    for ipa, want, why in (("/pʁɑ̃.dʁə/", "prãdr", "a final mute e is not said"),
                           ("/mə/", "me", "unless it is the only vowel"),
                           ("/s‿ɑ̃/", "sã", "a one-consonant pronoun elides"),
                           ("/nu.z‿ɑ̃/", "nou-zã", "a liaison carries its consonant on"),
                           ("/muʁ.ʁe/", "mouré", "no letter is doubled"),
                           ("/su.v(ə).niʁ/", "souvenir", "an optional sound is kept"),
                           ("/xota/", "", "a sound with no letter gives nothing")):
        got = translit.respell_fr(ipa)
        check(got == want, "French %s is %r: %s" % (ipa, want, why), repr(got))
    check(translit.from_ipa("fr", "/o.ʒuʁ.d‿ɥi/") == "oʒourdüi",
          "and a tie inside one word is the elision it is spelt with, not a "
          "liaison (aujourd'hui)", translit.from_ipa("fr", "/o.ʒuʁ.d‿ɥi/"))

    # --- NO ARABIC WORD STARTS WITH A HAMZA in this edition: Wiktionary
    # writes one on every word that begins with a vowel (ʔarā), the edition
    # only inside a word (saʾala), and its letters are ʾ ʿ ḫ ġ.
    got = [translit.tidy_roman("ar", s) for s in ("ʔarā", "saʔala", "kataba ʔilā", "ḵaraja")]
    check(got == ["arā", "saʾala", "kataba ilā", "ḫaraja"],
          "an Arabic romanisation loses a word-initial hamza and takes the "
          "edition's letters (drop_initial)", repr(got))

    # --- WHICH OF A PERSIAN FORM'S ROWS SAYS IT: the Iranian one where
    # there is one (some verbs list the Dari table first: نمی‌دانستم came out
    # dānistam), the part after a cell's last slash (būd /bud), an empty
    # first row left empty, and the IPA only where no row romanises it.
    got = (translit.form_sound("fa", ["nē-dānistam", "némi-dânestam"]),
           translit.form_sound("fa", ["būd /bud"]),
           translit.form_sound("fa", ["", "bídihēd"]),
           translit.form_sound("fa", ["", ""], ["[bɒːd]"]))
    check(got == ("nemi-dānestam", "bud", "", "bād"),
          "a Persian form is said by its Iranian row, after its last slash, "
          "not by a Dari row behind an empty one, and by its IPA only when "
          "nothing romanises it", repr(got))


@test("a word looked up")
def _(t):
    W.use(t)
    test_lookup()


@test("the best of what a dictionary has")
def _(t):
    W.use(t)
    test_hits()


@test("a reading written by itself")
def _(t):
    W.use(t)
    test_translit()
