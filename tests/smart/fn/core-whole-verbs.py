# SPDX-License-Identifier: GPL-3.0-or-later
"""The forms of a verb; the forms of a verb, language by language; the line of a verb, read in the three places.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import contextlib
import io
import json
import os
import re
import tempfile

import whole as W
from fn import test
from whole import _DictDir, _tiny_dict, check, FIX, fixture_books, LIB, skip, texwrite_copy


def test_verbs_core():
    """The \\vb a dictionary hit carries, as lib/verbs/__init__.py writes it.

    A verb used to be offered to the chunk editor as a \\dw, the one thing a
    vocabulary line is told never to do with a verb.  Now the language's
    recipe says which forms and which facts, and the core writes the four
    shapes from that one description: `tex` for a book, `plain` and `here`
    for a video, `line` for the reading panel.  What is held here is the
    core's half -- the cleaning, the meaning, the shapes agreeing with each
    other and with the reader -- tried with throwaway recipes, so that no
    language's data decides any of it.
    """
    import contextlib
    import languages
    import texparse
    import texwrite
    import verbs as V
    P = V.Parts

    # --- WHAT LATEX WOULD READ AS AN INSTRUCTION IS TAKEN OUT, NOT ESCAPED:
    # texwrite refuses $ % & # _ ^ ~ \ { } escaped as well as raw, and
    # refuses the whole save.  Two of them are words, and are written as
    # the words -- Chinese 研發 is "to do R&D", and taken out it read "RD".
    got = V.sanitise("50% sure, R&D; $x_y^z~{a}\\b  c -- d --- e")
    check(got == "50 per cent sure, R and D; xyzab c – d — e",
          "a slot loses every TeX special, writes % and & as words and "
          "TeX's dashes as the dashes they print", repr(got))

    # --- THE MEANING IS ONE LINE OF A VOCABULARY ENTRY, and a sense is
    # written for a dictionary page.
    for sense, want, why in (
            ("to become; a light verb used in a large number of compound verbs.",
             "to become", "the first equivalent, up to the semicolon"),
            ("to dry (of paint, varnish or anything else that was wet)", "to dry",
             "a qualifier long enough to be a definition goes"),
            ("to dry (of paint)", "to dry (of paint)", "a short one is a fact, and stays"),
            ("to be (See the Usage Notes)", "to be", "a pointer at the source's page goes"),
            ("to take a shower or bath.", "to take a shower or bath",
             "a dictionary sentence's full stop goes"),
            ("to put, place, set, etc.", "to put, place, set, etc.",
             "an abbreviation's does not"),
            # A SENSE WRITTEN AS A SENTENCE starts small, as every other
            # verb's `to go` does: the second Arabic قال is "To nap." in its
            # source, and 173 Turkish first senses open the same way.
            ("To nap.", "to nap", "a sentence's capital To is written small"),
            ("Of rain: to pour down.", "of rain: to pour down",
             "and so is the Of of such a label"),
            ("To Germanize, to make German", "To Germanize, to make German",
             "but not before a capital, which may be a name's"),
            ("Of UN troops: to withdraw", "Of UN troops: to withdraw",
             "or an acronym's")):
        got = V.trim_meaning(sense)
        check(got == want, "the meaning: %s (%r)" % (why, want), repr(got))
    long_ = "to walk slowly and without any particular purpose or direction around the town"
    got = V.trim_meaning(long_)
    check(len(got) <= V.MEANING_CAP and long_.startswith(got) and long_[len(got)] == " ",
          "a long sense is cut at a word, within %d characters" % V.MEANING_CAP, repr(got))
    got = V.trim_meaning("to look at, to watch, to observe carefully and with great "
                         "attention, to regard")
    check(got == "to look at, to watch",
          "and at the last equivalent that fits, where there is one", repr(got))
    got = V.trim_meaning("to arrive at the station early", cap=17)
    check(got == "to arrive",
          "a cut between words never leaves a word the phrase cannot end on "
          "(Chinese 上島: '... appear in the')", repr(got))
    got = V.trim_meaning("to look at, and then at something else entirely", cap=20)
    check(got == "to look at",
          "while a cut at a comma keeps its equivalent whole, preposition and "
          "all -- `to look at` is a verb and `to look` another", repr(got))

    # --- THE FOUR SHAPES, FROM ONE DESCRIPTION.  A word of the language
    # inside an extra is a tl() token, which only the core turns into \pw:
    # a recipe writing the macro itself would see it taken apart by the
    # cleaning above.
    vb = V.compose("it", P(parts=[("andare", ""), ("vado", ""), ("andato", "")],
                           extras=["aux. " + V.tl("essere")]),
                   word="vado", of_form="vàdo", gloss="en", meaning="to go")
    want = {"tex": "\\vb{andare}{}{vado}{}{andato}{}{to go (aux. \\pw{essere})}",
            "plain": "andare · pres. vado · p.p. andato · to go (aux. essere)",
            "here": "vado vàdo (andare · pres. vado · p.p. andato · to go (aux. essere))",
            "line": "pres. vado · p.p. andato · aux. essere",
            "lemma": "andare", "labels": ["pres.", "p.p."], "extras": ["aux. essere"],
            "meaning": "to go", "parts": [["andare", ""], ["vado", ""], ["andato", ""]],
            "notes": [], "reading": "", "complete": True, "missing": []}
    off = {k: vb.get(k) for k in want if vb.get(k) != want[k]}
    check(not off, "one verb, four shapes: the book's \\vb, the video's line, the "
                   "line hung on the chunk's word, the panel's line",
          json.dumps(off, ensure_ascii=False))
    check(V.compose("it", P(parts=[("", "x"), ("vado", ""), ("andato", "")])) is None,
          "and no first form is no \\vb")
    vb = V.compose("it", P(parts=[("venire", ""), ("vengo", ""), ("venuto", "")],
                           extras=["aux. " + V.tl("essere"), "p.r. " + V.tl("venni", "vénni")]),
                   meaning="to come")
    check("(aux. \\pw{essere}; p.r. \\pw{venni} \\textit{vénni})" in vb["tex"]
          and vb["plain"].endswith("to come (aux. essere; p.r. venni vénni)")
          and vb["extras"] == ["aux. essere", "p.r. venni vénni"],
          "a word of the language in an extra is \\pw in the book, with its sound "
          "in \\textit, and plain text in the video; the extras share one "
          "parenthesis, joined by '; '", json.dumps(vb, ensure_ascii=False)[:300])

    # A MEANING THAT ALREADY ENDS IN A SHORT PARENTHETICAL (trim_meaning's
    # _unqualified keeps one that is short: "to wait (for)") must not open a
    # SECOND parenthesis right after the extras' own -- German's warten used
    # to read "to wait (for) (auf + acc.)"; the two now share one, "to wait
    # (for; auf + acc.)".  An interior parenthetical earlier in the meaning
    # is untouched: only the trailing one is a candidate.
    vb = V.compose("de", P(parts=[("warten", ""), ("wartete", ""), ("gewartet", "")],
                           extras=["auf + acc."]),
                   meaning="to wait (for)")
    check(vb["tex"].endswith("{to wait (for; auf + acc.)}")
          and vb["plain"].endswith("to wait (for; auf + acc.)"),
          "the meaning's own trailing parenthetical joins the extras' one "
          "rather than opening a second", json.dumps(vb, ensure_ascii=False)[:300])
    vb = V.compose("de", P(parts=[("sehen", ""), ("sah", ""), ("gesehen", "")],
                           extras=["aux. " + V.tl("haben")]),
                   meaning="to see (something) (a reference)")
    check(vb["tex"].endswith("{to see (something) (a reference; aux. \\pw{haben})}"),
          "only the LAST parenthetical merges; an earlier one in the meaning "
          "stays where it was", json.dumps(vb, ensure_ascii=False)[:300])

    # A PAIR WITHOUT ITS FORM IS NOT PRINTED -- the preamble's \ifblank --
    # and a sound with no form says nothing: a Chinese verb gives its split
    # and no can't form.
    vb = V.compose("zh", P(parts=[("睡觉", "shuìjiào"), ("睡了觉", "shuìle jiào"), ("", "x")]),
                   meaning="to sleep")
    check(vb["tex"] == "\\vb{睡觉}{shuìjiào}{睡了觉}{shuìle jiào}{}{}{to sleep}"
          and vb["plain"] == "睡觉 shuìjiào · split 睡了觉 shuìle jiào · to sleep"
          and vb["line"] == "split 睡了觉 shuìle jiào",
          "a blank pair is left out of every shape", json.dumps(vb, ensure_ascii=False)[:300])

    # NOT ENGLISH, NO MEANING: Wiktionary's senses are English, and a book
    # glossed in Italian gets the parenthesis alone rather than an English
    # line in an Italian gloss.  A recipe that could not fill something says
    # what, and the entry says it is not finished.
    vb = V.compose("it", P(parts=[("andare", ""), ("vado", ""), ("", "")],
                           extras=["aux. " + V.tl("essere")], missing=["past participle"]),
                   gloss="it", meaning="to go")
    check(vb["tex"] == "\\vb{andare}{}{vado}{}{}{}{(aux. \\pw{essere})}" and vb["meaning"] == ""
          and vb["complete"] is False and vb["missing"] == ["past participle"],
          "glossed in another language the meaning is left out; what is missing "
          "is named and the entry is not complete", json.dumps(vb, ensure_ascii=False)[:300])

    # --- THE VIDEO'S LINE IS THE BOOK'S \vb READ BACK.  A video's
    # vocabulary is plain text, and the one way a \vb has ever become one is
    # texparse.voc_text: a line built any other way reads one verb two ways
    # in two readers.  The slash is the case that taught it: `aux.
    # \pw{avere}/\pw{essere}` prints avere/essere, and read "avere /
    # essere" everywhere but the PDF.
    same = []
    for code, parts in (
            ("it", P(parts=[("andare", ""), ("vado", ""), ("andato", "")],
                     extras=["aux. " + V.tl("essere")])),
            ("it", P(parts=[("cominciare", ""), ("comincio", ""), ("cominciato", "")],
                     extras=["aux. " + V.tl("avere") + "/" + V.tl("essere")])),
            ("zh", P(parts=[("看见", "kànjiàn"), ("", ""), ("看不见", "kànbujiàn")])),
            ("hi", P(parts=[("करना", "karnā"), ("कर", "kar"), ("किया", "kiyā")],
                     extras=["+" + V.tl("ने")])),
            ("de", P(parts=[("fahren", ""), ("fuhr", ""), ("gefahren", "")],
                     extras=["er " + V.tl("fährt"), "aux. sein"])),
            ("it", P(parts=[("volare", ""), ("volo", ""), ("volato", "")],
                     meaning="to fly -- high, 100% & more (really)"))):
        vb = V.compose(code, parts, meaning="to go")
        back = texparse.voc_text(vb["tex"], code)
        if back != vb["plain"]:
            same.append("%s: %r vs %r" % (code, back, vb["plain"]))
    check(not same, "a video's line is exactly what texparse reads out of the "
                    "book's \\vb (a slash, a blank pair, +ने, a dash, a per cent)",
          "; ".join(same))

    # ...EXCEPT WHERE THE VIDEO IS SAID TO DIFFER, and in those three ways
    # only: an extra that is the video's alone (Persian's colloquial present:
    # videos are spoken Tehrani, books are not), the kana a Japanese
    # headword is read with (the book's chunk has its kana line), and
    # Arabic's words written bare as its captions are (vb_video_bare).
    fa = V.compose("fa", P(parts=[("گفتن", "goftan"), ("گو", "gu"), ("گفت", "goft")],
                           extras_video=["coll. " + V.tl("می‌گم", "mi-gam")]),
                   word="گفت", of_form="goft", meaning="to say")
    ja = V.compose("ja", P(parts=[("書く", "kaku"), ("書き", "kaki"), ("書いて", "kaite")],
                           extras=["godan", "tr."], reading="かく"),
                   word="書いて", meaning="to write")
    ar = V.compose("ar", P(parts=[("كَتَبَ", "kataba (I)"), ("يَكْتُبُ", "yaktubu"),
                                  ("كِتَابَة", "kitāba")],
                           notes=["masdar also: " + V.tl("كِتَاب", "kitāb")]),
                   word="يَكْتُبُ", meaning="to write")
    AR = languages.get_or_default("ar")
    check(fa["plain"] == texparse.voc_text(fa["tex"], "fa") + " (coll. می‌گم mi-gam)"
          and "می‌گم" not in fa["tex"],
          "a video-only extra is in the video's line and not in the book's \\vb",
          fa["plain"])
    check(ja["plain"].replace(" かく", "", 1) == texparse.voc_text(ja["tex"], "ja")
          and ja["plain"].startswith("書く かく kaku") and "かく" not in ja["tex"]
          and ja["reading"] == "かく",
          "a headword's kana is printed after it in the video's line and "
          "never in the \\vb", ja["plain"])
    check(ar["plain"] == V.strip_marks(texparse.voc_text(ar["tex"], "ar"), AR)
          and "كَتَبَ" in ar["tex"] and ar["plain"].startswith("كتب kataba (I)"),
          "an Arabic video line is the \\vb read back without its harakat, the "
          "book's \\vb keeping them", ar["plain"])

    # --- `here`: THE LEMMA'S ENTRY HUNG ON THE WORD THE CHUNK HAS, with
    # that word's own sound.  The word is the lemma (case aside): the entry
    # alone.  No sound from the lookup: the pair that IS the word says it --
    # English has no romanised rows, and `went (go ...)` wanted `went wɛnt`.
    check(ar["here"] == "يكتب yaktubu (%s)" % ar["plain"],
          "a word with no sound of its own takes the sound of the pair it is "
          "spelt as", ar["here"])
    # THE PAIR'S SOUND BEFORE LOOKUP'S, where the word is the pair's form
    # once the marks are off: the Persian fixture book's اُفتاد (its ُ is
    # the o of oftād) was said with lookup's aftād -- Wiktionary's Dari, on
    # its form rows -- beside the line's own `past افتاد oftād`.  A word that
    # is no pair's form keeps lookup's; a mark written otherwise makes
    # another word (Arabic يَصِلْ is the jussive yaṣil, not يَصِلُ yaṣilu).
    fall = P(parts=[("افتادن", "oftādan"), ("افت", "oft"), ("افتاد", "oftād")])
    got = V.compose("fa", fall, word="اُفتاد.", of_form="aftād", meaning="to fall")["here"]
    check(got == "اُفتاد oftād (افتادن oftādan · pres. افت oft · past افتاد oftād · to fall)",
          "a word that is a pair's form, vowelled or not, is said with that "
          "pair's sound and not lookup's", got)
    got = V.compose("fa", P(parts=[("خریدن", "xaridan"), ("خر", "xar"), ("خرید", "xarid")]),
                    word="خریدم", of_form="xaridam", meaning="to buy")["here"]
    check(got.startswith("خریدم xaridam ("), "a word that is no pair's form keeps "
                                              "lookup's sound", got)
    got = V.compose("ar", P(parts=[("وَصَلَ", "waṣala (I)"), ("يَصِلُ", "yaṣilu"),
                                   ("صِلَة", "ṣila")]),
                    word="يَصِلْ", of_form="yaṣil", meaning="to arrive")["here"]
    check(got.startswith("يصل yaṣil ("), "and a word whose marks say otherwise is "
                                          "not that pair's form", got)
    got = V.compose("en", P(parts=[("go", "ɡoʊ"), ("went", "wɛnt"), ("gone", "ɡɔn")]),
                    word="Went", meaning="to go")["here"]
    check(got.startswith("Went wɛnt (go"), "a capital does not make it another "
                                            "word either", got)
    vb = V.compose("it", P(parts=[("andare", ""), ("vado", ""), ("andato", "")]),
                   word="Andare", meaning="to go")
    check(vb["here"] == vb["plain"], "the lemma itself, capital or not, is the entry "
                                     "alone", vb["here"])

    # --- A HINT IS NOT A GAP.  Arabic lists two to seven masdars for 1 122
    # of its 7 233 verbs; the slot takes the first and the rest are `notes`,
    # in no shape at all and never in `missing`.
    check(ar["notes"] == ["masdar also: كِتَاب kitāb"] and ar["complete"]
          and "كِتَاب kitāb" not in ar["tex"] + ar["plain"] + ar["line"],
          "notes are shown beside the entry and printed in none of its shapes",
          repr(ar["notes"]))

    # --- THE TWO DOORS, on a dictionary of two words and a recipe written
    # here.  attach() is what serve.py calls on every lookup.
    with tempfile.TemporaryDirectory() as td, _DictDir(td):
        andare, casa = _tiny_dict(os.path.join(td, "it.db"), "it", [
            ("andare", "verb", "", "", [("vado", "first-person present singular", "vàdo")]),
            ("casa", "noun")])

        def recipe(ctx):
            if ctx.entry["pos"] != "verb":
                return None
            f = ctx.pick(require="first-person present")
            return P(parts=[(ctx.entry["headword"], ""), (f.form if f else "", ""),
                            ("andato", "")], extras=["aux. " + V.tl("essere")])

        def answer(kind, via):
            return {"words": [{"word": "vado", "kind": kind, "via": via,
                               "hits": [{"entry": andare, "headword": "andare", "pos": "verb",
                                         "of_form": "vàdo", "senses": ["to go"]},
                                        {"entry": casa, "headword": "casa", "pos": "noun",
                                         "senses": ["house"]}]}]}
        was = dict(V.RECIPES_OVERRIDE)
        told = set(V._TOLD)
        kept = []

        def use(fn):
            # A SWAP CLEARS THE CACHE.  A built entry is filed under the
            # recipe function's id(), and a throwaway lambda freed here can
            # hand its id to the next one -- which is then answered with the
            # first one's cached None.  The server's recipes live as long as
            # it does; a test's do not, so every swap forgets (and keeps the
            # function alive besides).
            kept.append(fn)
            V.RECIPES_OVERRIDE["it"] = fn
            V.clear_cache()
        try:
            use(recipe)
            r = V.attach(answer("surface", "as written"), "it", "vado a casa", "en")
            hs = r["words"][0]["hits"]
            check("vb" in hs[0] and "vb" not in hs[1]
                  and hs[0]["vb"]["tex"] == "\\vb{andare}{}{vado}{}{andato}{}{to go (aux. \\pw{essere})}",
                  "attach gives the verb hit its \\vb and the noun none",
                  json.dumps(hs, ensure_ascii=False)[:300])
            here = (hs[0].get("vb") or {}).get("here") or ""
            check(here.startswith("vado vàdo (andare"),
                  "a word found as written is said with its own row's sound", here)
            # REACHED THROUGH ANOTHER FORM, the hit's sound is that form's:
            # いらっしゃいます read `irasshai`, Persian خوانان `xwān`.
            for kind, via in (("affix", "the ending -o taken off"),
                              ("surface", "under andare")):
                r = V.attach(answer(kind, via), "it", "vado a casa", "en")
                here = (r["words"][0]["hits"][0].get("vb") or {}).get("here") or ""
                check(here.startswith("vado (andare"),
                      "a word reached %s does not take that form's sound"
                      % ("through an affix" if kind == "affix" else "under another "
                         "spelling"), here)

            # A RECIPE'S BUG MAY COST ITS \vb AND NEVER THE LOOKUP, and is
            # told once: the look-ahead asks ten chunks at a time, and the
            # four hundredth traceback buries the first.
            def boom(ctx):
                raise ValueError("a recipe's own bug")
            use(boom)
            V._TOLD.discard(("it", "recipe"))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                r1 = V.attach(answer("surface", "as written"), "it", "vado a casa", "en")
                V.clear_cache()
                r2 = V.attach(answer("surface", "as written"), "it", "vado a casa", "en")
            hs = [h for r in (r1, r2) for h in r["words"][0]["hits"]]
            check(len(hs) == 4 and not any("vb" in h for h in hs),
                  "a recipe that raises costs its hits their \\vb and nothing else")
            check(err.getvalue().count("verbs: it:") == 1 and "a recipe's own bug" in err.getvalue(),
                  "and is told on stderr once, with its traceback", err.getvalue()[-300:])
            use(lambda ctx: {"tex": "\\vb{x}"})
            with contextlib.redirect_stderr(io.StringIO()):
                check(V.build("it", answer("", "")["words"][0]["hits"][0], "vado") is None,
                      "a recipe that answers anything but a Parts is not believed")
            use(None)
            check(V.build("it", answer("", "")["words"][0]["hits"][0], "vado") is None,
                  "and a language with no recipe offers no \\vb: its verbs stay \\dw")

            # THE LAST WORD IS THE SAVE'S OWN.  A recipe that puts every
            # special in every slot still gets a \vb, and it is one texwrite
            # takes -- asked of the check itself and then of a real save.
            use(lambda ctx: P(
                parts=[("an$da&re", "a_n{d}a^re"), ("va%do", "v~o"), ("an#da\\to", "")],
                meaning="to go $%&#_^~\\{} far -- fast",
                extras=["aux. " + V.tl("es{se}re", "ès\\sere")], missing=["the {sound}"]))
            vb = V.build("it", answer("", "")["words"][0]["hits"][0], "vado")
            refused = ""
            try:
                texwrite._check_voc((vb or {}).get("tex") or "\\vb{}", "the smoke test")
            except texwrite.Refused as e:
                refused = str(e)
            check(vb is not None and not refused,
                  "a \\vb built from slots full of TeX specials is one texwrite "
                  "accepts", refused or json.dumps(vb, ensure_ascii=False)[:200])
            fb = next((b for b in fixture_books() if b.lang.code == "it"), None) \
                or next(iter(fixture_books()), None)
            if vb and fb:
                with tempfile.TemporaryDirectory() as bd:
                    path = texwrite.book_chapters(texwrite_copy(fb, bd))[0]["path"]
                    mine = texwrite.read_chunks(path)
                    i = max(k for k, c in enumerate(mine) if c["glossed"])
                    try:
                        texwrite.edit_chunk(path, i, {"voc": vb["tex"]})
                        back = texwrite.read_chunks(path)[i]["voc"]
                        refused = "" if back == vb["tex"] else "read back as %r" % back
                    except texwrite.Refused as e:
                        refused = str(e)
                check(not refused, "and a real save of it into a chapter goes "
                                   "through (%s)" % fb.slug, refused)
        finally:
            V.RECIPES_OVERRIDE.clear()
            V.RECIPES_OVERRIDE.update(was)
            V._TOLD.clear()
            V._TOLD.update(told)

    # --- EVERY LANGUAGE HAS ONE.  A language without lib/verbs/<code>.py
    # would simply have no \vb, which is not an error -- but a registry
    # language whose recipe will not IMPORT is one, and says so only on the
    # server's stderr.
    for code in languages.CODES:
        if not os.path.isfile(os.path.join(LIB, "verbs", "%s.py" % code)):
            skip("no lib/verbs/%s.py: %s verbs are offered as \\dw"
                 % (code, languages.get(code).name))
            continue
        check(callable(V.recipe_for(code)), "lib/verbs/%s.py imports and has a recipe" % code)


def _verb_case_dict(td, code, k, case):
    """One case of tests/fixtures/verbs/<code>.json as a dictionary of its
    own: lookup's SCHEMA, the entry, then its rows in the order given --
    rowids ascending, because a recipe takes the entry's own rows to be one
    unbroken run, as getdict writes them -- a fourth element into form.ipa.
    -> (the directory to point lookup at, the entry's id)"""
    import lookup as lk
    d = os.path.join(td, "%s-%d" % (code, k))
    os.makedirs(d)
    c = lk.create(os.path.join(d, "%s.db" % code))
    e = case["entry"]
    cols = ("headword", "translit", "ipa", "reading", "pos", "sense", "sense_tags", "head")
    eid = c.execute("INSERT INTO entry (%s) VALUES (%s)" % (", ".join(cols), ",".join("?" * len(cols))),
                    [e.get(x) or "" for x in cols]).lastrowid
    for row in case["forms"]:
        form, note, roman, ipa = (list(row) + ["", "", ""])[:4]
        c.execute("INSERT INTO form (form, entry_id, note, roman, ipa) VALUES (?,?,?,?,?)",
                  (form, eid, note or "", roman or "", ipa or ""))
    c.commit()
    c.close()
    return d, eid


def test_verbs_recipes():
    """Every language's recipe, on its own cases, with no dictionary installed.

    The forms a \\vb prints are the language's business: Persian's two stems,
    Arabic's masdar and form number, the Japanese class, a Chinese verb's
    split, German's auxiliary and the Italian one only when it is not avere.
    tests/fixtures/verbs/<code>.json holds eight real entries per language,
    cut from the Wiktionary extracts to the rows the recipe reads (README
    there), each built into a dictionary of one entry and run the way a
    reader runs it -- the lookup and then attach, or build where the chunk's
    word does not reach the entry through the rows kept -- and the \\vb that
    comes out is compared with the one written down.
    """
    import languages
    import lookup as lk
    import tex2html
    import texparse
    import texwrite
    import verbs as V
    was_over = dict(V.RECIPES_OVERRIDE)
    was_t2h, was_tp = tex2html.LANG, texparse._LANG
    try:
        for code in languages.CODES:
            L = languages.get(code)
            path = os.path.join(FIX, "verbs", "%s.json" % code)
            if not os.path.isfile(path):
                skip("no tests/fixtures/verbs/%s.json: %s's recipe is not tried "
                     "offline" % (code, L.name))
                continue
            real = V.recipe_for(code)
            if not check(real is not None, "%s has a recipe to try (lib/verbs/%s.py)"
                                           % (L.name, code)):
                continue
            # what the recipe handed the core, per (entry, word), so the
            # book-only reading below is composed from the same description
            said = {}

            def spy(ctx, _real=real, _said=said):
                p = _real(ctx)
                _said[(ctx.entry["id"], ctx.word)] = (p, ctx.meaning)
                return p
            V.RECIPES_OVERRIDE[code] = spy
            tex2html.set_lang(L)
            texparse.set_lang(L)
            refused, disagree, apart = [], [], []
            with tempfile.TemporaryDirectory() as td:
                for k, case in enumerate(json.load(open(path, encoding="utf-8"))["cases"]):
                    d, eid = _verb_case_dict(td, code, k, case)
                    word, text = case.get("word") or "", case.get("text") or ""
                    gloss, run_ = case.get("gloss") or "en", case.get("run") or "build"
                    why = case.get("why") or case.get("what") or "case %d" % k
                    exp = case.get("expect")
                    if isinstance(exp, dict) and "tex" in exp and exp["tex"] is None:
                        exp = None                  # fa writes {"tex": null} for none
                    with _DictDir(d):
                        said.clear()
                        reached, vb, used = True, None, word
                        if run_ == "lookup":
                            r = lk.look_up(code, text)
                            V.attach(r, code, text, gloss)
                            hits = [(w["word"], h) for w in r["words"]
                                    if w["word"] == word or lk._bare(w["word"], L) == lk._bare(word, L)
                                    for h in w["hits"] if h.get("entry") == eid]
                            reached = bool(hits)
                            if hits:
                                used, vb = hits[0][0], hits[0][1].get("vb")
                        else:
                            e = case["entry"]
                            vb = V.build(code, {"entry": eid, "headword": e["headword"],
                                                "pos": e.get("pos") or ""}, word, text, gloss)
                    if exp is None:
                        check(reached and vb is None, "%s: %s -- no \\vb" % (code, why),
                              "not reached" if not reached else (vb or {}).get("tex", ""))
                        continue
                    diffs = {key: [exp[key], (vb or {}).get(key)] for key in exp
                             if (vb or {}).get(key) != exp[key]}
                    check(reached and not diffs, "%s: %s (%s)" % (code, why, run_),
                          ("%r does not reach its entry" % word) if not reached
                          else json.dumps(diffs, ensure_ascii=False)[:500])
                    if not vb:
                        continue
                    try:
                        texwrite._check_voc(vb["tex"], "%s case %d" % (code, k))
                    except texwrite.Refused as e:
                        refused.append(str(e))
                    # A COMPOUND GOES IN AS ONE ENTRY: the \bw run onto the
                    # \vb with nothing between them, which is what makes the
                    # pair one verb in the line and not a verb and a noun
                    # beside it -- and the book's saver has to take it.
                    cp = vb.get("compound")
                    if cp:
                        try:
                            texwrite._check_voc(cp["tex"], "%s case %d, the compound"
                                                           % (code, k))
                        except texwrite.Refused as e:
                            refused.append(str(e))
                        if cp["tex"] != vb["tex"] + cp["bw"] or "; " in cp["tex"]:
                            apart.append("case %d: %r" % (k, cp["tex"]))
                    # the \vb read back: by texparse, and by the book reader
                    back = texparse.voc_text(vb["tex"], L)
                    shown = _as_shown(tex2html.render_voc(vb["tex"]))
                    parts, meaning = said.get((eid, lk._bare(used, L)), (None, ""))
                    book = V.compose(code, parts._replace(extras_video=(), reading=""),
                                     gloss=gloss, meaning=meaning)["plain"] if parts else None
                    if L.vb_video_bare:
                        back, shown = V.strip_marks(back, L), V.strip_marks(shown, L)
                    if book != back or shown != back:
                        disagree.append("case %d: video %r, texparse %r, reader %r"
                                        % (k, book, back, shown))
            check(not refused, "%s: texwrite accepts every \\vb its cases build" % code,
                  "; ".join(refused))
            check(not apart, "%s: a compound is ONE entry -- the \\bw runs onto the "
                             "\\vb with nothing between them" % code, "; ".join(apart))
            check(not disagree,
                  "%s: every \\vb reads back, in texparse and in the book reader, as "
                  "the video's line says it -- %s" % (code, {
                      "fa": "the colloquial present aside, which is the video's alone",
                      "ja": "the kana aside, which is the video's alone",
                      "ar": "whose Arabic the video writes bare"}.get(code, "exactly")),
                  "; ".join(disagree)[:600])
    finally:
        V.RECIPES_OVERRIDE.clear()
        V.RECIPES_OVERRIDE.update(was_over)
        tex2html.LANG, texparse._LANG = was_t2h, was_tp


def _as_shown(html_):
    """A fragment of the reader's HTML as the text a browser shows: tags off,
    entities undone, and white space run together, since the vocabulary
    line is set with `white-space: normal` -- a source that writes a space
    before \\bw, which brings its own, has two in the markup and one on the
    page."""
    import html as H
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", html_))).strip()


def test_vb_macro():
    """\\vb in the PDF, in texparse and in the reader: one macro, three readings.

    It keeps its seven arguments in every language (an optional argument, or
    a macro per language, would have had eight places learn a new shape);
    what changed is that its second and third pairs print only when their
    FORM is not blank, so a Chinese verb can give its split and no can't
    form and an Arabic verb with no masdar can leave the pair out.  The PDF
    decides with \\ifblank, and the two readers of the field must decide the
    same way, or one verb reads three ways.
    """
    import tex2html
    import texparse
    pre = open(os.path.join(LIB, "frank-preamble.tex"), encoding="utf-8").read()
    m = re.search(r"\\newcommand\{\\vb\}\[7\]\{(.*?)\n\S", pre, re.S)
    body = m.group(1) if m else ""
    check("\\ifblank{#3}{}{" in body and "\\ifblank{#5}{}{" in body,
          "the preamble's \\vb prints its second and third pairs only when their "
          "form is not blank", body[:300] or "no \\vb[7] found")
    check("\\newcommand{\\FrankSound}[1]{\\ifblank{#1}{}{" in pre
          and all("\\FrankSound{#%d}" % n in body for n in (2, 4, 6)),
          "and every sound goes through \\FrankSound, which prints the space before "
          "a sound only when there is one (a blank sound had left two)")
    check(re.search(r"\\newcommand\{\\dw\}\[2\]\{[^\n]*\\FrankSound\{#2\}", pre)
          and re.search(r"\\newcommand\{\\bw\}\[3\]\{[^\n]*\\FrankSound\{#2\}", pre),
          "so do \\dw's and \\bw's")
    check(re.search(r"\\usepackage(\[[^\]]*\])?\{[^}]*etoolbox", pre),
          "and \\ifblank has etoolbox loaded to answer it")

    # THE SAME TEST IN THE PARSER: a pair loses its label with its form, a
    # form of spaces is blank as \ifblank says, and a blank SOUND is not a
    # blank pair -- a Turkish \vb has none in any slot and prints every one.
    for code, tex, want, why in (
            ("zh", "\\vb{睡觉}{shuìjiào}{睡了觉}{shuìle jiào}{}{}{to sleep}",
             "睡觉 shuìjiào · split 睡了觉 shuìle jiào · to sleep",
             "a blank third pair is not read"),
            ("zh", "\\vb{看见}{kànjiàn}{ }{}{看不见}{kànbujiàn}{to see}",
             "看见 kànjiàn · can't 看不见 kànbujiàn · to see",
             "a form of spaces is blank"),
            ("tr", "\\vb{gelmek}{}{geliyor}{}{gelir}{}{to come}",
             "gelmek · pres. geliyor · aor. gelir · to come",
             "a blank sound leaves its pair in"),
            ("it", "\\vb{cominciare}{}{comincio}{}{cominciato}{}{to begin (aux. "
                   "\\pw{avere}/\\pw{essere})}",
             "cominciare · pres. comincio · p.p. cominciato · to begin (aux. avere/essere)",
             "a slash between two words joins them, as the PDF prints it")):
        got = texparse.voc_text(tex, code)
        check(got == want, "texparse: %s (%s)" % (why, code), repr(got))
    runs = texparse.parse_voc("\\vb{睡觉}{shuìjiào}{睡了觉}{shuìle jiào}{}{}{to sleep}", "zh")
    check(not any("can't" in t for k, t in runs if k == "txt"),
          "and the blank pair's label is not in the runs the reader draws", repr(runs))

    # --- THE READER'S OWN RENDERING joins its runs by the same rule, so the
    # page, the PDF and a video's line say one thing: tex2html.render_voc
    # had its own copy of the join and still spaced the slash.
    was_t2h, was_tp = tex2html.LANG, texparse._LANG
    off = []
    try:
        for code, tex in (
                ("it", "\\vb{cominciare}{}{comincio}{}{cominciato}{}{to begin (aux. "
                       "\\pw{avere}/\\pw{essere})}"),
                ("zh", "\\vb{睡觉}{shuìjiào}{睡了觉}{shuìle jiào}{}{}{to sleep}"),
                ("fa", "\\vb{گفتن}{goftan}{گو}{gu}{گفت}{goft}{to say}; \\textit{mi-} present"),
                ("hi", "\\vb{करना}{karnā}{कर}{kar}{किया}{kiyā}{(+\\pw{ने})}\\bw{काम}{kām}{m. work}"),
                ("ar", "\\vb{وَصَلَ}{waṣala (I)}{يَصِلُ}{yaṣilu}{وُصُول}{wuṣūl}{to arrive "
                       "(+ \\pw{إِلَى})}"),
                ("de", "\\dw{Werk}{} work \\bw{Werk}{}{work}; \\vb{fahren}{}{fuhr}{}{gefahren}"
                       "{}{to drive (er \\pw{fährt}; aux. sein)}"),
                ("ja", "\\vb{書く}{kaku}{書き}{kaki}{書いて}{kaite}{to write (godan; tr.)}")):
            tex2html.set_lang(code)
            texparse.set_lang(code)
            shown = _as_shown(tex2html.render_voc(tex))
            back = texparse.voc_text(tex, code)
            if shown != back:
                off.append("%s: reader %r, texparse %r" % (code, shown, back))
    finally:
        tex2html.LANG, texparse._LANG = was_t2h, was_tp
    check(not off, "the book reader shows a vocabulary line exactly as texparse "
                   "reads it (7 languages, a slash, a blank pair, \\bw, \\textit)",
          "; ".join(off))


@test("the forms of a verb")
def _(t):
    W.use(t)
    test_verbs_core()


@test("the forms of a verb, language by language")
def _(t):
    W.use(t)
    test_verbs_recipes()


@test("the line of a verb, read in the three places")
def _(t):
    W.use(t)
    test_vb_macro()
