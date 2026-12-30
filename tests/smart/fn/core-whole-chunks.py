# SPDX-License-Identifier: GPL-3.0-or-later
"""A transcript cut into pieces; a transcript added to; how a piece is said, written by itself.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import json
import os
import shutil
import sys
import tempfile

import whole as W
from fn import test
from whole import check, FIX, ROOT, skip


def test_chunker():
    """The two ways a draft may be cut, and the promise both of them keep."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    import chunker
    import languages

    check(chunker.DEFAULT_WAY == "sentence",
          "a draft is still cut one chunk per sentence unless somebody asks "
          "otherwise: that is what every book and video here already holds")
    check(set(chunker.WAYS) == {"sentence", "phrase"}
          and all(w in chunker.WAY_LABEL for w in chunker.WAYS),
          "and both ways are named where a page has to offer them",
          repr(chunker.WAYS))
    check("suggest" not in open(os.path.join(ROOT, "lib", "chunker.py"),
                                encoding="utf-8").read(),
          "and the chunker reaches for no model at all: it is the half that "
          "works with a dictionary and nothing else")
    try:
        chunker.chunk("x", "fa", "diagonally")
        why = "it was accepted"
    except ValueError as e:
        why = str(e)
    check("no such way" in why, "an unknown way is refused, not guessed at", why)

    # --- THE INVARIANT, which is the whole reason this may be trusted with a
    # text: whatever is cut, the pieces put back together are what came in.
    # Asked of real sentences in every language the toolbox teaches.
    SAY = {
        "fa": ["مرد پیر در تاریکی نشسته بود", "کتاب را خواندم",
               "او در تهران زندگی می‌کند", "سلام، ببخشید سیب چند است"],
        "ja": ["おばあさんは川で洗濯をしていました", "私は毎日日本語を勉強しています",
               "本を読んで映画を見ました", "はい"],
        "hi": ["बड़े घर में एक आदमी रहता था"],
        "en": ["the old man sat in the darkness"],
        "it": ["il vecchio sedeva nel buio"],
    }
    bad = []
    for code, lines in SAY.items():
        for line in lines:
            for way in chunker.WAYS:
                got = chunker.chunk(line, code, way)
                if not chunker.reproduces(got, line, code):
                    bad.append("%s/%s: %r -> %r" % (code, way, line, got))
    check(not bad, "however a line is cut, the chunks put back together are "
          "the line: %d lines in %d languages, both ways"
          % (sum(len(v) for v in SAY.values()), len(SAY)), "; ".join(bad[:3]))

    for code, lines in SAY.items():
        for line in lines:
            check(chunker.chunk(line, code, "sentence") == [line],
                  "and `sentence` is the sentence, untouched (%s)" % code)

    # --- WHAT THE PHRASE CUT IS FOR.  These are the cuts a reader wants, and
    # they are the reason any of this exists: a preposition with its noun, a
    # noun with its adjective, a verb with its auxiliary.
    if chunker.lookup.available("fa"):
        got = chunker.chunk("مرد پیر در تاریکی نشسته بود", "fa", "phrase")
        check(got == ["مرد پیر", "در تاریکی", "نشسته بود"],
              "Persian cuts into phrases: the noun with its adjective, the "
              "preposition with its noun, the verb with its auxiliary",
              " | ".join(got))
    else:
        skip("no dict/fa.db: the Persian phrase cut is not exercised")
    # Japanese never asks the dictionary: it is cut between SudachiPy's words
    # where lib/words.py has them, and off its characters where it has not --
    # the second cut here with the analyzer stood down, in any Python.
    import words as _words
    was = _words.parsed
    _words.parsed = lambda text, lang: []
    try:
        for line, want in (
                ("私は毎日日本語を勉強しています", ["私は", "毎日日本語を", "勉強しています"]),
                ("本を読んで映画を見ました", ["本を読んで", "映画を見ました"]),
                ("寒い朝に、窓を開ける。", ["寒い朝に、", "窓を開ける。"])):
            got = chunker.chunk(line, "ja", "phrase")
            check(got == want, "Japanese read off its characters is cut after a "
                  "mark, then after its particles, and the pieces grow into "
                  "phrases", " | ".join(got))
        one = chunker.chunk("私の本はここにあります", "ja", "phrase")
        check(all("の" not in c[-1:] for c in one),
              "and never after の, which binds a modifier to its noun the way "
              "an ezafe does", " | ".join(one))
    finally:
        _words.parsed = was
    if _words.available("ja"):
        for line, want in (
                ("おばあさんは桃を拾って、家に持って帰りました。",
                 ["おばあさんは", "桃を拾って、", "家に", "持って帰りました。"]),
                ("寒い朝に、窓を開ける。", ["寒い朝に、", "窓を開ける。"])):
            got = chunker.chunk(line, "ja", "phrase")
            check(got == want, "and between SudachiPy's words where it is "
                  "installed: a mark, a particle, a verb with its object",
                  " | ".join(got))
    else:
        skip("no SudachiPy in this Python: the Japanese cut between words is "
             "not exercised")

    # --- AND WHERE THERE IS NOTHING TO READ IT SAYS SO by doing nothing
    # clever: a language with no dictionary installed has no parts of speech
    # to cut by, and a cut made at random would be worse than none.
    # Every language of a full set-up has one, so the first is asked with the dictionaries answering no.
    nodict = next(L.code for L in languages.LANGS.values() if L.spaced)
    had = chunker.lookup.available
    chunker.lookup.available = lambda code: False
    try:
        line = "one two three four five six seven"
        check(chunker.chunk(line, nodict, "phrase") == [line],
              "a language with no dictionary is not cut at random: a line "
              "with no punctuation stays whole (%s)" % nodict)
        said = "one two three, four five six"
        got = chunker.chunk(said, nodict, "phrase")
        check(got == ["one two three,", "four five six"],
              "and a line with a comma is cut at it, the one cue every writer "
              "prints (%s)" % nodict, " | ".join(got))
    finally:
        chunker.lookup.available = had

    # --- AND THE CHOICE REACHES THE FILE.  Both doors take `how`, and a
    # request that says nothing gets what this toolbox has always written.
    if chunker.lookup.available("fa"):
        ways = _draft_ways()
        sent_tex, sent_n, sent_v = ways["sentence"]
        phr_tex, phr_n, phr_v = ways["phrase"]
        check(len(sent_tex) == 2 and sent_n == 2 and len(sent_v) == 2,
              "asked for sentences, a book and a video draft one chunk per "
              "sentence", "%d tex, %d counted, %d captions"
              % (len(sent_tex), sent_n, len(sent_v)))
        check(len(phr_tex) == 5 and phr_n == 5 and phr_v ==
              ["مرد پیر", "در تاریکی", "نشسته بود", "او در تهران", "زندگی می‌کند"],
              "and asked for sense groups, both cut the same phrases -- the "
              "book's .tex and the video's annotations agree",
              "%d tex, %d counted, %s" % (len(phr_tex), phr_n, " | ".join(phr_v)))
        import serve as _srv
        check(_srv.chunk_way({}) == "sentence"
              and _srv.chunk_way({"how": "phrase"}) == "phrase"
              and _srv.chunk_way({"how": "sideways"}) == "sentence",
              "a request that says nothing is cut the way it always was, and "
              "one that says something impossible is not obeyed")
    else:
        skip("no dict/fa.db: the drafts are not exercised both ways")


def test_append():
    """More text onto the end of a book that is already here."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    import draft
    import languages

    src = next((os.path.dirname(f) for f in
                sorted(glob.glob(os.path.join(FIX, "books", "persian", "*",
                                              "book.json")))), None)
    if not src:
        return skip("no Persian fixture book: appending is not exercised")
    MORE = ("مرد پیر در تاریکی نشسته بود.\n\nاو در تهران زندگی می‌کند.")

    # --- A NEW CHAPTER: its own file, its own line in main.tex
    with tempfile.TemporaryDirectory() as td:
        b = os.path.join(td, os.path.basename(src))
        shutil.copytree(src, b)
        was = sorted(draft.chapters_of(b))
        main_was = open(os.path.join(b, "main.tex"), encoding="utf-8").read()
        r = draft.add_to_book(b, MORE, how="sentence", chapter="new")
        check(r["chapter"] == was[-1] + 1 and r["where"] == "new",
              "text added as a new chapter takes the next number",
              json.dumps({k: r[k] for k in ("chapter", "where")}))
        now = sorted(draft.chapters_of(b))
        check(now == was + [was[-1] + 1],
              "and the book has one more chapter than it had", repr(now))
        made = os.path.join(b, "ch%d.tex" % r["chapter"])
        check(os.path.isfile(made), "whose .tex is on disk")
        tex = open(made, encoding="utf-8").read()
        check(tex.count("\\parstart{") == 2 and tex.count("\\chapend") == 1,
              "with a paragraph each and one end to the chapter",
              "%d parstart, %d chapend"
              % (tex.count("\\parstart{"), tex.count("\\chapend")))
        main_now = open(os.path.join(b, "main.tex"), encoding="utf-8").read()
        check("\\input{ch%d.tex}" % r["chapter"] in main_now,
              "and a line in main.tex, which is the only place the reading "
              "order is written down")
        check(main_now.startswith(main_was[:200]),
              "the rest of main.tex untouched")
        check(os.path.isfile(os.path.join(b, "source", "paras",
                                          "ch%d_p00.txt" % r["chapter"])),
              "the source paragraphs the fidelity checks read are written too")
        check(r["paragraphs"] == 2 and r["sentences"] == 2 and r["chunks"] == 2,
              "and the counts are of what was added, not of the book",
              json.dumps({k: r[k] for k in ("paragraphs", "sentences", "chunks")}))

    # --- MORE OF THE LAST CHAPTER: numbered on, nothing before it touched
    with tempfile.TemporaryDirectory() as td:
        b = os.path.join(td, os.path.basename(src))
        shutil.copytree(src, b)
        before = draft.chapters_of(b)
        last = before[-1]
        path = os.path.join(b, "ch%d.tex" % last)
        was = open(path, encoding="utf-8").read()
        n_was = was.count("\\parstart{")
        r = draft.add_to_book(b, MORE, how="sentence", chapter="last")
        check(r["chapter"] == last and r["where"] == "last",
              "text added to the end of the last chapter stays in it",
              json.dumps({k: r[k] for k in ("chapter", "where")}))
        check(draft.chapters_of(b) == before, "and makes no new chapter",
              "%r -> %r" % (before, draft.chapters_of(b)))
        now = open(path, encoding="utf-8").read()
        check(now.count("\\parstart{") == n_was + 2,
              "the paragraphs are numbered on from the ones already there",
              "%d -> %d" % (n_was, now.count("\\parstart{")))
        check(now.count("\\chapend") == 1,
              "and the chapter still ends exactly once: \\chapend moved to the "
              "new last paragraph", "%d" % now.count("\\chapend"))
        check(now.startswith(was.split("\\chapend")[0][:200]),
              "with everything that was written before it left alone")
        check(os.path.isfile(os.path.join(b, "source", "paras",
                                          "ch%d_p%02d.txt" % (last, n_was))),
              "and the new source paragraphs numbered on as well")

    # --- WHAT IT REFUSES, each with a sentence
    with tempfile.TemporaryDirectory() as td:
        b = os.path.join(td, os.path.basename(src))
        shutil.copytree(src, b)
        for text, where, want in ((" ", "new", "empty"),
                                  (MORE, "sideways", "no such place")):
            try:
                draft.add_to_book(b, text, chapter=where)
                why = "it was accepted"
            except ValueError as e:
                why = str(e)
            check(want.lower() in why.lower(),
                  "%r is refused with a sentence" % (want,), why[:90])
        # ...and a TeX special is no longer one of them (TO-DO §6.6): the
        # source keeps "$", the chapter holds its escape
        r = draft.add_to_book(b, "It costs $5, or 50% of R&D.", chapter="new")
        tex = open(os.path.join(b, "ch%d.tex" % r["chapter"]), encoding="utf-8").read()
        src_ = open(os.path.join(b, "source", "paras", "ch%d_p00.txt" % r["chapter"]),
                    encoding="utf-8").read()
        check("\\$5, or 50\\% of R\\&D" in tex and "$5, or 50% of R&D" in src_,
              "a text with $ % & in it is added: escaped in the chapter, as typed in its source")
        try:
            draft.add_to_book(td, MORE)
            why = "it was accepted"
        except ValueError as e:
            why = str(e)
        check("no book here" in why, "and a directory with no book.json in it "
              "is not a book to add to", why[:90])

    # --- AND IT TAKES THE SAME CHOICE OF CUT the from-scratch draft takes
    import chunker
    if chunker.lookup.available("fa"):
        with tempfile.TemporaryDirectory() as td:
            b = os.path.join(td, os.path.basename(src))
            shutil.copytree(src, b)
            r = draft.add_to_book(b, MORE, how="phrase", chapter="new")
            check(r["chunks"] == 5 and r["how"] == "phrase",
                  "appended text is cut the way the caller asked, not always "
                  "one chunk per sentence", json.dumps({"chunks": r["chunks"]}))
    else:
        skip("no dict/fa.db: appending is not exercised with sense groups")


def _draft_ways():
    """A book and a video drafted both ways: the choice has to reach the file
    that is written, not merely the function that writes it."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    sys.path.insert(0, os.path.join(ROOT, "youtube", "lib"))
    import draft as _d
    import ytpages as _y
    TXT = "مرد پیر در تاریکی نشسته بود. او در تهران زندگی می‌کند."
    SRT = ("1\n00:00:06,000 --> 00:00:09,000\nمرد پیر در تاریکی نشسته بود\n\n"
           "2\n00:00:12,000 --> 00:00:15,000\nاو در تهران زندگی می‌کند\n")
    out = {}
    for way in ("sentence", "phrase"):
        b = _d.book_from_text(TXT, "fa", "t", slug="chunkprobe", how=way)
        lines = [ln for ln in b["files"]["ch1.tex"].split("\n")
                 if ln.startswith("\\ch{")]
        v = _d.video_from_transcript(_y.as_transcript(SRT), "fa",
                                     video_id="chunkprobe-a1b2c3", how=way)
        ann = json.loads(v["files"]["annotations.json"])
        vch = [c["fa"] for sg in ann["segments"] for c in (sg.get("chunks") or [])]
        out[way] = (lines, b["chunks"], vch)
    return out


def test_pronunciation():
    """The transliteration is derived from what the dictionary heard."""
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    import getdict
    import languages
    import lookup as lk
    import translit

    # --- WHICH REGISTER.  Wiktionary gives Persian five, and its own
    # romanisation field is the CLASSICAL one: that is where kitāb, xwāndan
    # and dōst came from, faithfully copied into every gloss by a model that
    # was handed them.  docs/lang/fa.md writes what Tehran says.
    want, avoid = translit.prefers("fa")
    check("Iran" in want and "Classical-Persian" in avoid,
          "Persian asks for the Iran reading and not the classical one",
          "%s / %s" % (want, avoid))
    o = {"sounds": [{"ipa": "/ki.ˈtaːb/", "tags": ["Classical-Persian"]},
                    {"ipa": "[kʰʲe.t̪ʰɒ́ːb̥]", "tags": ["Iran", "formal"]}]}
    check(getdict._ipa(o, "fa") == "[kʰʲe.t̪ʰɒ́ːb̥]",
          "and the build takes the one it asked for, out of the several a "
          "word has", getdict._ipa(o, "fa"))
    o2 = {"sounds": [{"ipa": "/ki.ˈtaːb/", "tags": ["Classical-Persian"]}]}
    check(getdict._ipa(o2, "fa") == "",
          "and takes none at all rather than the one it is avoiding")

    # --- THE WALK ITSELF.  A transliteration is a mechanical fact about a
    # pronunciation; these are the words the report was about, and the ones
    # that show each rule of the map.
    SAID = [("[kʰʲe.t̪ʰɒ́ːb̥]", "ketāb", "short i is e, and the aspiration is not a sound"),
            ("[xɒːn̪.d̪æn]", "xāndan", "the و of خوا is silent -- not xwāndan"),
            ("[xɒːb̥]", "xāb", "nor xwāb"),
            ("[xoʃ]", "xoš", "خو before a consonant is xo"),
            ("[d̪iː.ɹúːz]", "diruz", "long vowels are plain i and u"),
            ("[d̪uːst̪ʰ]", "dust", "not dōst"),
            ("[ʃiːɹ]", "šir", "not šēr"),
            ("[ɡ̥of.t̪ʰǽn]", "goftan", "short u is o"),
            ("[now.ɹuːz]", "nowruz", "و is w in the diphthong ow"),
            ("[vær.ˈzeʃ]", "varzeš", "and v as a consonant"),
            ("[ʔɒːb̥]", "āb", "a word-initial glottal stop is not written"),
            ("[bæʔd̪̥]", "ba'd", "while one in the middle is")]
    bad = [(i, translit.from_ipa("fa", i), w) for i, w, _why in SAID
           if translit.from_ipa("fa", i) != w]
    check(not bad, "a Persian pronunciation is written the way this edition "
          "writes one: %d words, each a rule of the map" % len(SAID),
          "; ".join("%s -> %s want %s" % b for b in bad[:3]))
    check(translit.from_ipa("ja", "[jama]") == "",
          "and a language that has not said how it writes a pronunciation "
          "gets nothing from this, rather than a guess")

    # --- NOTHING OF THE IPA SURVIVES INTO THE ROMANISATION.  Wiktionary's
    # Iranian transcription is narrow, and every allophone it writes that the
    # house scheme has no letter for used to be passed through untouched: the
    # reader was shown `zaɲg` for زنگ, `teɦrān` for تهران, `šaɦr` for شهر and
    # `čerāɢ` for چراغ -- 2297 of 13718 entries, better than one in six, each
    # one an IPA symbol sitting in a field labelled a transliteration.
    LEAKED = [("[zæɲɡʲ̥]", "zang", "the nasal before a velar is n"),
              ("[t̪ʰeɦ.ɹɒ́ːn]", "tehrān", "the voiced h of ه is h"),
              ("[t̪ʰem.sɒːʱ]", "temsāh", "and so is its final release"),
              ("[ʃæɦɹ]", "šahr", "in the middle of a word too"),
              ("[t͡ʃʰe.ɹɒːɢ̥]", "čerāq", "ق and غ have merged, and both are q"),
              ("[ɹæŋɡʲ̥]", "rang", "the velar nasal is n as well"),
              ("[mo.séɹ(ː)]", "moser", "and length is not written at all")]
    bad = [(i, translit.from_ipa("fa", i), w) for i, w, _why in LEAKED
           if translit.from_ipa("fa", i) != w]
    check(not bad, "an allophone the scheme has no letter for is mapped to "
          "the letter it belongs to, not passed through as IPA",
          "; ".join("%s -> %s want %s" % b for b in bad[:3]))

    # --- A READING IS NOT A ROMANISATION.  The same fault as Persian's, in
    # the other field: a model shown only `nihongo` and asked for the KANA of
    # a chunk answered `nihongo o benkyō suru tei`, because that is what it
    # had been handed.  Wiktionary keeps the kana in the head template.
    ja = languages.get("ja")
    check(ja.reading and ja.is_reading("にほんご") and ja.is_reading("ニホンゴ"),
          "the registry knows what a Japanese reading is written in")
    check(not ja.is_reading("日本語") and not ja.is_reading("nihongo")
          and not ja.is_reading("さんたく shite imasu"),
          "and that the text, the romanisation and a half-and-half answer "
          "are not readings")
    check(not languages.get("fa").is_reading("ketāb"),
          "a language with no reading says no to everything, rather than "
          "guessing at a check it cannot make")
    o = {"head_templates": [{"name": "ja-noun", "args": {"1": "にほんご"}}]}
    check(getdict._reading(o, ja) == "にほんご",
          "the build takes the reading out of the head template")
    check(getdict._reading({"head_templates": [{"args": {"1": "2"}}]}, ja) == "",
          "and takes nothing where the argument is not a reading")
    check(getdict._reading(o, languages.get("fa")) == "",
          "and nothing at all for a language that has no reading")
    if lk.available("ja") and lk._has_col(lk._conn("ja"), "reading"):
        h = lk._hits_for(lk._conn("ja"), "日本語")
        check(h and h[0].get("reading") == "にほんご",
              "and the dictionary answers with it, so the model is shown "
              "にほんご beside nihongo rather than nihongo alone",
              repr(h[0].get("reading") if h else None))
    else:
        skip("dict/ja.db was built before readings: not exercised")

    # --- AND THE DICTIONARY ANSWERS IN IT.  Only where the dictionary has
    # been built with pronunciations in it; one built before that still
    # answers everything else and says the romanisation it always said.
    if lk.available("fa"):
        c = lk._conn("fa")
        if lk._has_ipa(c):
            got = {}
            for w in ("کتاب", "خواندن", "دیروز", "دوست", "گفتن"):
                hits = lk._hits_for(c, w)
                got[w] = hits[0]["translit"] if hits else ""
            check(got.get("کتاب") == "ketāb" and got.get("خواندن") == "xāndan",
                  "the panel a reader sees says ketāb and xāndan, not kitāb "
                  "and xwāndan", json.dumps(got, ensure_ascii=False))
            check(all("w" not in v.replace("ow", "") for v in got.values()),
                  "and no silent letter is spoken anywhere in it",
                  json.dumps(got, ensure_ascii=False))
        else:
            skip("dict/fa.db was built before pronunciations: not exercised")
    else:
        skip("no dict/fa.db: the derived romanisation is not exercised")


@test("a transcript cut into pieces")
def _(t):
    W.use(t)
    test_chunker()


@test("a transcript added to")
def _(t):
    W.use(t)
    test_append()


@test("how a piece is said, written by itself")
def _(t):
    W.use(t)
    test_pronunciation()
