# SPDX-License-Identifier: GPL-3.0-or-later
"""The sentences and the translation model.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import io
import json
import os
import re
import shutil
import sys
import tempfile

import whole as W
from fn import test
from whole import check, LIB, ROOT, YT_LIB


def test_corpus():
    """The two things a dictionary cannot do: choose a sense, and read a line.

    A dictionary lists every sense a word can carry.  Two things were added
    beside it, and neither guesses: a corpus of sentences PEOPLE translated,
    matched on the rare words of the chunk, and a translation model that runs
    in the reader's own page.  Both are optional, both are downloaded, and a
    language with neither reads exactly as it did.
    """
    sys.path.insert(0, LIB)
    import corpus
    import getcorpus                                          # noqa: F401
    import getmt
    import languages
    import lookup

    # --- SENSE RANKING.  The source records which senses are obsolete or
    # figurative and the toolbox used to throw that away, so `کشیدن` came back
    # "to suffer" and the reading the page wanted was never printed.
    got = lookup.rank_senses(["to suffer", "to pull, to draw", "to smoke"],
                             ["obsolete", "", "figuratively"])
    check([g[0] for g in got] == ["to pull, to draw", "to smoke", "to suffer"],
          "a plain sense comes before a figurative one and both before an "
          "obsolete one", repr([g[0] for g in got]))
    check([g[2] for g in got] == [0, 1, 2],
          "and each says which tier it is in, so the panel can show why")
    same = lookup.rank_senses(["one", "two", "three"], ["", "", ""])
    check([g[0] for g in same] == ["one", "two", "three"],
          "an untagged entry keeps the order the source gave it -- the sort "
          "is stable and does nothing where there is nothing to say")
    old = lookup.rank_senses(["a", "b"], [])
    check([g[0] for g in old] == ["a", "b"],
          "and a dictionary built before the tags existed passes empty tags "
          "and is unharmed")

    # LITERARY IS NOT DEMOTED, deliberately: this toolbox is pointed at
    # literature, and یار is tagged `literary` for exactly the sense a page of
    # Hafez wants.
    lit = lookup.rank_senses(["a player in a team", "friend, lover"],
                             ["", "literary"])
    check(lit[0][0] == "a player in a team" and lit[1][2] == 0,
          "`literary` and `poetic` are left alone: in the books this toolbox "
          "reads they are the sense that is meant")
    for tag in ("Iran", "Dari", "transitive", "colloquial"):
        check(lookup._sense_rank(tag) == 0,
              "and %r is not a demotion either -- it says where or how a word "
              "is used, not that it is the wrong reading" % tag)

    # --- EVERY LANGUAGE KNOWS WHAT AN OUTSIDE SOURCE CALLS IT.  Parseh keys
    # by ISO 639-1 and Tatoeba keys its exports by 639-3, and the third letter
    # is not derivable: Persian is `pes` (Western Persian), where the
    # macrolanguage `fas` has no export at all.  A language fact, so it is in
    # the registry; without it that language can have no corpus.
    missing = [c for c, L in languages.LANGS.items() if not L.iso3]
    check(not missing, "every language in the registry carries its iso3",
          repr(missing))
    check(languages.get("fa").iso3 == "pes",
          "and Persian is `pes` and not `fas`: only the first has an export",
          languages.get("fa").iso3)
    import newlang
    check("iso3" in io.open(os.path.join(LIB, "newlang.py"),
                            encoding="utf-8").read(),
          "and the tool that adds a language asks for one, so a new row is "
          "not silently born without it")

    # ONLY TO AND FROM ENGLISH.  Mozilla trains its pairs against English
    # rather than against each other, so offering a Persian-to-Italian model
    # would be offering a download that is not there.
    check(getmt.trainable("fa", "en") and getmt.trainable("en", "it"),
          "a pair with English on one side can have a model")
    check(not getmt.trainable("fa", "it"),
          "and a pair without it cannot -- Mozilla trains against English, "
          "not between other languages")
    # AND NOT ALWAYS UNDER THE CODE THE REGISTRY USES.  Mozilla names Chinese
    # by its script, so the pair to fetch for Parseh's `zh` -- which teaches
    # the simplified characters -- is zh-Hans.  A fact about the service's
    # spelling and not about the language, which is why getmt keeps the map
    # and the registry does not.
    check(getmt.service_code("zh") == "zh-Hans"
          and getmt.service_code("es") == "es"
          and getmt.service_code("fa") == "fa",
          "and a language the service spells otherwise is asked for under the "
          "service's own name, every other one under its own",
          getmt.service_code("zh"))

    # --- A CORPUS, built the way the tests build a dictionary: small, here,
    # and never downloaded.
    tmp = tempfile.mkdtemp(prefix="corpus-")
    was_dir, was_dict = corpus.CORPUS_DIR, lookup.DICT_DIR
    try:
        corpus.CORPUS_DIR = tmp
        corpus._CONNS.map, corpus._STAMPS = {}, {}
        c = corpus.create(corpus.path_for("it", "en"))
        # BIG ENOUGH FOR RARITY TO MEAN SOMETHING.  `il` is in most of these
        # and `gatto` in two, which is the whole distinction the weighting
        # rests on; five sentences cannot show it, because in five sentences
        # nothing is rare.
        rows = [("Il gatto dorme sul divano.", "The cat sleeps on the sofa."),
                ("Ho comprato un gatto.", "I bought a cat."),
                ("Il cane dorme.", "The dog sleeps.")]
        filler = [("Il libro e sul tavolo.", "The book is on the table."),
                  ("Il tavolo e grande.", "The table is big."),
                  ("Il libro e nuovo.", "The book is new."),
                  ("Il treno e in ritardo.", "The train is late."),
                  ("Il caffe e caldo.", "The coffee is hot."),
                  ("Il tempo e bello.", "The weather is fine."),
                  ("Il bambino dorme.", "The child sleeps."),
                  ("Il mare e calmo.", "The sea is calm."),
                  ("Il pane e fresco.", "The bread is fresh."),
                  ("Il lavoro e finito.", "The work is finished."),
                  ("Il film e lungo.", "The film is long."),
                  ("Il negozio e chiuso.", "The shop is closed."),
                  ("Il giardino e verde.", "The garden is green."),
                  ("Il telefono e rotto.", "The telephone is broken."),
                  ("Il vino e rosso.", "The wine is red."),
                  ("Il cielo e grigio.", "The sky is grey."),
                  ("Il letto e comodo.", "The bed is comfortable."),
                  ("Il viaggio e lungo.", "The journey is long."),
                  ("Il quadro e bello.", "The picture is beautiful."),
                  ("Il fiume e profondo.", "The river is deep."),
                  ("Il museo e aperto.", "The museum is open.")]
        rows = rows + filler
        df = {}
        for i, (a, b) in enumerate(rows, 1):
            c.execute("INSERT INTO pair (id, src, dst) VALUES (?,?,?)", (i, a, b))
            for w in corpus.words_of("it", a):
                c.execute("INSERT INTO tok (word, pair_id) VALUES (?,?)", (w, i))
                df[w] = df.get(w, 0) + 1
        c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
        for k, v in (("source", "a fixture"), ("licence", "none"),
                     ("pairs", str(len(rows)))):
            c.execute("INSERT INTO meta (key, value) VALUES (?,?)", (k, v))
        c.commit()
        c.close()
        corpus._CONNS.map, corpus._STAMPS = {}, {}

        check(corpus.available("it", "en"), "a corpus that is there is available")
        check(not corpus.available("fr", "en"),
              "and one that is not is not -- a pair with no corpus is silence, "
              "not an error")
        r = corpus.look_up("it", "en", "il gatto")
        check(r["available"] and len(r["pairs"]) >= 1,
              "a chunk sharing a rare word finds the sentence holding it",
              json.dumps(r["pairs"], ensure_ascii=False)[:120])
        check(all("gatto" in p["matched"] for p in r["pairs"]),
              "and says which word it matched on, so the reader can see why")
        check(all("The cat" in p["dst"] or "a cat" in p["dst"] for p in r["pairs"]),
              "and carries the translation a person wrote")
        first = corpus.look_up("it", "en", "il gatto", limit=1)
        second = corpus.look_up("it", "en", "il gatto", limit=5, offset=1)
        check(len(first["pairs"]) == 1 and first["more"]
              and len(second["pairs"]) == 1 and not second["more"]
              and first["pairs"][0]["src"] != second["pairs"][0]["src"],
              "corpus results page without repeats and say when more remain")

        # THE RARE WORD IS THE WHOLE POINT.  Matching on `il` would offer every
        # sentence in the corpus and mean nothing, so a match made only of
        # common words scores below the floor and is not shown.
        common = corpus.look_up("it", "en", "il")
        check(not common["pairs"],
              "a chunk of nothing but common words matches nothing: the score "
              "is weighted by how FEW sentences hold a word",
              json.dumps(common["pairs"], ensure_ascii=False)[:120])
        # AND MANY COMMON WORDS MUST NOT ADD UP TO ONE RARE ONE.  Gating on
        # the sum let `این و آن` -- three of the commonest words in Persian --
        # score 8.47 between them and offer a sentence about nothing to do
        # with the chunk.  The gate is on the rarest word in common.
        pile = corpus.look_up("it", "en", "il e")
        check(not pile["pairs"],
              "and a handful of common words does not add up to a rare one: "
              "the gate is on the rarest word, not on the total",
              json.dumps(pile["pairs"], ensure_ascii=False)[:120])
        two = corpus.look_up("it", "en", "il gatto dorme")
        one = corpus.look_up("it", "en", "il gatto")
        check(two["pairs"] and one["pairs"]
              and two["pairs"][0]["score"] > one["pairs"][0]["score"],
              "and two rare words score above one")
        check(corpus.df("it", "en", "gatto") == 2
              and corpus.df("it", "en", "nonesuch") == 0,
              "the count of sentences holding a word is readable on its own -- "
              "it is what the dictionary borrows to rank two lemmas")

        # --- THE TWO HALVES MUST FOLD A WORD THE SAME WAY, or a corpus
        # indexed on one string and a dictionary looking for another share
        # nothing at all.
        for code, text in (("it", "Il Gatto"), ("fa", "کتاب‌ها")):
            L = languages.get_or_default(code)
            words = corpus.words_of(code, text)
            if not words:
                continue
            check(all(w == lookup._fold(lookup._bare(w, L), L) for w in words),
                  "%s: the corpus folds a word exactly as the dictionary does"
                  % code, repr(words))
    finally:
        corpus.CORPUS_DIR, lookup.DICT_DIR = was_dir, was_dict
        corpus._CONNS.map, corpus._STAMPS = {}, {}
        shutil.rmtree(tmp, ignore_errors=True)

    reader = io.open(os.path.join(LIB, "tex2html.py"), encoding="utf-8").read()
    player = io.open(os.path.join(YT_LIB, "player.js"), encoding="utf-8").read()

    # --- THE THREE ARE INDEPENDENT, and the readers must not gate one on
    # another.  The dictionary and the corpus are separate downloads and the
    # model is a third; gating the panel on the dictionary alone left a reader
    # who had downloaded a corpus with no way to reach it.
    srv = io.open(os.path.join(ROOT, "serve.py"), encoding="utf-8").read()
    for key in ('"corpus_available"', '"help"'):
        check(key in srv,
              "the lookup route reports %s beside the dictionary's own "
              "availability" % key)
    check('if has_corpus:' in srv and 'if have' in srv,
          "and asks each of them separately, so a corpus answers where there "
          "is no dictionary")
    # an unglossed phrase of the target's text is live whatever is installed
    # (the owner's decision of 2026-09-23): the player no longer waits on a
    # dictionary, a corpus or a model to draw it as a phrase, so the page is
    # not told whether any of them exists before the transcript is drawn
    check("CFG.help" not in player and "YTFRANK.help" not in player,
          "the player draws an unglossed phrase live whatever is installed -- "
          "no flag from the server decides it")
    for name, src in (("the book reader", reader), ("the player", player)):
        check("DICT.ready || MT.ready" in src,
              "%s opens the panel for a model as well as a dictionary" % name)
        check("DICT.words" in src and "DICT.pairs" in src,
              "%s knows which of the two the server actually has, so it draws "
              "no empty heading" % name)
        check("corpus_limit: 5" in src and "corpus_offset:" in src
              and "pairs_more" in src and "Load more" in src,
              "%s starts with three corpus examples and can append five more "
              "until none remain" % name)

    # --- THE MODEL IS A DOWNLOAD AND NOT A DEPENDENCY.  Nothing is asserted
    # about a model being installed: the point is that the toolbox works
    # without one and says so.
    check(getmt.MT_DIR.endswith("mt"), "the models live in mt/")
    check(not getmt.available("fa", "it"),
          "a pair Mozilla never trained has no model here either, and the "
          "toolbox does not pretend it does -- the button is simply not "
          "offered")
    check(getmt.ENGINE_VERSION and "." in getmt.ENGINE_VERSION,
          "the engine version is PINNED: a dependency fetched over the network "
          "that moves on its own is one that changes under a reader",
          getmt.ENGINE_VERSION)
    check(getmt._stable("1.0") and not getmt._stable("1.0a1"),
          "and an alpha is never picked over the release it is the alpha of")

    # the glue both readers share, rather than two copies of the dirty part
    mt = io.open(os.path.join(LIB, "mt.js"), encoding="utf-8").read()
    # the first translator's engine adapter (lib/getmt.js, loaded by the seam, a0.8.0)
    adapter = io.open(os.path.join(LIB, "getmt.js"), encoding="utf-8").read()
    check("initialize" in adapter,
          "the engine is asked to start before it is asked to translate: "
          "without that every later call finds an undefined module")
    check("/mt/" in mt and "translator-worker.js" in adapter and "files.engine" in adapter,
          "and the worker is made from the directory its wasm sits in, which "
          "is how its own importScripts finds it")
    for name, src in (("the book reader", reader), ("the player", player)):
        check("ParsehMT" in src, "%s reaches the shared engine glue" % name)
        check("mtInto" in src and "not a gloss" in src,
              "%s draws what it answers as a machine's reading and not as a "
              "gloss" % name)
        # A CHUNK IS A FRAGMENT BY CONSTRUCTION, so the sentence is what is
        # translated: `مثل ایران با هم` alone came back "The parable of Iran
        # with Hem" where the sentence holding it came back as sense.
        check("preSentences" in src,
              "%s translates the sentences ahead, not the chunk in front of "
              "it" % name)
        check("ParsehMT.align" in src,
              "%s marks which words of that sentence are this chunk's" % name)
        # BY MEANING, NEVER BY PLACE.  The mark used to prefer the part of
        # the translation sitting where the chunk sits in its sentence, and to
        # fall back on that place -- and word order is what a translation
        # changes (a Persian verb comes last, an English one second).  Each
        # reader now hands the aligner the lookup it has just drawn, and
        # neither works out where the chunk sits any more.
        check(src.count("ParsehMT.align(") >= 2
              and all("words" in call.split(")")[0]
                      for call in src.split("ParsehMT.align(")[1:]),
              "%s hands the aligner what the dictionary says of the chunk, in "
              "its panel and in its sources column" % name,
              repr([c.split(")")[0][:70] for c in src.split("ParsehMT.align(")[1:]]))
        check("chunkMid" not in src and "ctx.mid" not in src
              and "by where it sits" not in src,
              "%s no longer places the mark by where the chunk sits" % name)
        check("ParsehMT.marked(" in src and "ParsehMT.why(" in src,
              "%s draws the mark in every place the chunk landed, and says "
              "which of its words the dictionary found there" % name)
        check("mtgo" not in src,
              "%s asks for no button: the reading is there when the panel is"
              % name)
        # the order the reader meets them in: what the words mean, then what
        # the line means, then what somebody else wrote
        mt_at, pair_at = src.find("mtInto(box"), src.find("pairsHTML(j)")
        if pair_at < 0:
            pair_at = src.find("pairsInto(box")
        check(0 < mt_at < pair_at,
              "%s draws the dictionary, then the model, then the sentences "
              "somebody translated" % name, "%d vs %d" % (mt_at, pair_at))
    # --- THE SOURCES SIDEBAR, where the gloss is actually written. Reading
    # the evidence in the reader's panel and retyping it into the editor was
    # the whole of the work, and retyping is where a romanisation loses a
    # macron.  Closed by default, because somebody who knows the language
    # wants the box and not the crowd around it.
    for name, src, opener in (("the book reader", reader, "chsrc"),
                              ("the player", player, "esrc")):
        check(opener in src,
              "%s's gloss editor has a door to the sources" % name)
        check("srcFill" in src or "sideFill" in src,
              "%s fills it from the dictionary, model, corpus and chatbot handoff"
              % name)
        check("localStorage" in src and ("SRC_KEY" in src or "SIDE_KEY" in src),
              "%s remembers whether it was left open" % name)
        check("hidden" in src and ("sideOn" in src or "srcOpen" in src),
              "%s keeps it closed until it is asked for" % name)
        check("Ask LLM" in src and "Use translation" in src
              and "ParsehLLM.collectPairs" in src and "corpus_limit: 50" in src,
              "%s can copy an external-chatbot prompt with every Tatoeba page, "
              "then accept the pasted translation" % name)
        check("LLM.sent" in src and ("ctx.sentence || text" in src
                                      or "at.sg && at.sg.text" in src),
              "%s caches a pasted translation under the complete sentence"
              % name)
    # it writes into the FORM and never into the book: everything it offers
    # lands in an unsaved field for somebody to correct
    for name, src, fields in (("the book reader", reader, ["CH.tr", "CH.voc", "CH.en"]),
                              ("the player", player, ["'tr'", "'voc'", "'en'"])):
        for f in fields:
            check(f in src,
                  "%s can put a source into %s" % (name, f.strip("'")))
    check("__edit/chunk" in reader and "/youtube/api/edit" in player,
          "and the only way any of it reaches a book or a video is the "
          "ordinary edit route, with the ordinary checkers on it")
    llm = io.open(os.path.join(LIB, "llm.js"), encoding="utf-8").read()
    check("Return ONLY the translation" in llm and "SENTENCES BEFORE:" in llm
          and "SENTENCES AFTER:" in llm and "DICTIONARY RESULTS" in llm
          and "RELEVANT TATOEBA" in llm,
          "the shared chatbot prompt asks only for a translation and carries "
          "context, visible dictionary rows and Tatoeba examples")
    check("opts.bergamot" not in llm and "opts.machine" not in llm,
          "the chatbot prompt has no input through which Bergamot output can enter")

    # --- THE SOURCES OPEN TO THE LEFT AND THE WINDOW GROWS.  They used to
    # be a block ABOVE the fields in the same sheet, so every entry pushed
    # the box it was meant to fill below the fold.  Now they are a column
    # beside the fields, first in the row, and opening them widens the
    # sheet instead of covering it; on a narrow screen they stack under the
    # fields.  (tests/mtcheck.py --panels measures the rectangles; this is
    # that the shape is there to measure.)
    style = io.open(os.path.join(YT_LIB, "style.css"), encoding="utf-8").read()
    import tex2html
    sheet = reader[reader.find('<form id="chbox"'):]
    check('<div class="chcols">' in sheet
          and 0 < sheet.find('<aside id="chside"') < sheet.find('<div class="chmain">'),
          "the book's chunk sheet is two columns, the sources before the fields")
    check("#chbox .chcols{" in tex2html.CSS and "#chbox.side " in tex2html.CSS
          and "CH.box.classList.toggle('side'" in tex2html.JS,
          "and opening the sources gives the sheet its wider `side` shape")
    check(re.search(r"@media\s*\(max-width:\s*\d+px\)\s*\{[^@]*#chbox \.chcols\{flex-direction:column",
                    tex2html.CSS),
          "which stacks, fields first, on a narrow screen")
    check('<div class="ebody">' in player
          and 0 < player.find('<div class="eside"') < player.find('<div class="emain">'),
          "the player's edit window is two columns, the sources before the fields")
    check("classList.toggle('sideon'" in player and "#cloud.editing.sideon{" in style
          and "#cloud .ebody{flex-direction:column}" in style,
          "and grows to hold them (`sideon`), stacking on a narrow screen")

    # --- CLEARLY VISIBLE LINES BETWEEN THE THREE.  The dictionary, the
    # machine's reading and the sentences somebody translated were told
    # apart by a 1px dotted rule of 1.08:1 contrast -- the same stroke that
    # sat over each block's own source line.  Each block is its own box now,
    # the dictionary included (.ddict), with a solid rule between two.
    for name, src, css in (("the book reader", reader, tex2html.CSS),
                           ("the player", player, style)):
        check("ddict" in src and ".dict>.ddict" in css,
              "%s wraps the dictionary's entries in a block of their own" % name)
        check(re.search(r"\.dict>\*\+\.dmt,#cloud \.dict>\*\+\.dpairs\{[^}]*"
                        r"border-top:2px solid", css),
              "%s rules the machine's reading and the sentences off with a "
              "solid line" % name)
        check("dvb" in src, "%s shows a verb's principal parts under it in the "
                            "panel (.dvb)" % name)

    # --- A VERB GOES IN AS A VERB.  The book's button puts the whole \vb the
    # server built; a video's vocabulary is plain text, and its button puts
    # the entry hung on the chunk's word.  Anything else is a \dw of the
    # LEMMA with the lemma's own sound -- head_sound, never the reached
    # form's translit -- in the spelling the text uses (spelled).
    check("put(CH.voc, vb.tex" in reader,
          "the book's sidebar puts a verb hit's \\vb into the vocabulary")
    # (vbEntry is the entry hung on the chunk's word -- vb.here -- or, where the video's vocabulary line is a
    # book's macros, the same entry as the book's \vb: a0.4.2)
    check("srcPut('voc', vbEntry(vb), VOC_JOIN)" in player and "function vbEntry(vb)" in player and "vb.here" in player,
          "the player's puts the verb's entry, hung on the chunk's word")
    # ...AND A VERB THAT IS MORE THAN ONE WORD HAS A BUTTON OF ITS OWN.  فکر
    # کردن is one verb: the light verb's \vb and the \bw for the word it
    # carries are ONE entry, run together with nothing between them, and the
    # video's line says the compound whole.  That is not the plain button's
    # line with something added, so it is not the plain button (lib/verbs
    # Parts.compound).
    check("(vb.compound && vb.compound.bw) ? vb.compound : null" in reader
          and "put(CH.voc, tex, '; ')" in reader
          and "(mine || vb.tex) + cp.bw" in reader,
          "a compound has its own button in the book, and it puts the \\vb and "
          "the \\bw as one entry")
    check("(vb.compound && vb.compound.plain) ? vb.compound : null" in player
          and "srcPut('voc', cpEntry(cp), VOC_JOIN)" in player and "cp.plain" in player,
          "and one in the player, which puts the compound's own plain line")
    for name, src in (("the book", reader), ("the player", player)):
        check("is ONE verb written in two words" in src
              or "is one verb written in two words" in src,
              "%s's compound button says what the pair is, in words" % name)
    m = re.search(r"function sideHit\(.*?\n\}\n", tex2html.JS, re.S)
    body = m.group(0) if m else ""
    check("h.head_sound" in body and "h.spelled || h.headword" in body
          and "'\\\\dw{' + head + '}{' + said + '}" in body,
          "the book's \\dw is the headword as the text spells it with the "
          "lemma's own sound", body[:120])
    m = re.search(r"function headSound\(h\) \{.*?\n  \}", player, re.S)
    check(m and "h.head_sound" in m.group(0) and "h.spelled" in player,
          "and the player's too")

    # A LOOKUP THAT COMES BACK LATE IS FOR A CHUNK NOBODY IS EDITING NOW:
    # without a generation number it appended its entries to the next
    # chunk's sources.
    check("const gen = ++sideGen, live = () => gen === sideGen;" in tex2html.JS
          and "if (!live()) return;" in tex2html.JS,
          "the book's sidebar drops an answer meant for a sheet since refilled")
    check("var gen = ++srcGen;" in player and "if (gen !== srcGen) return;" in player,
          "and so does the player's")

    # --- A NOTE'S PREVIEW, ON HOVER, BEFORE THE CLICK.  One card, made by
    # the script (a reader built before it has none in its page), and
    # filled with textContent ONLY: a note is a file that travels in a
    # bundle from somebody else's toolbox, and a pointer passing over its
    # mark must never do more than show letters.
    for name, src, var, fill in (
            ("the book reader", tex2html.JS, "PEEK", ("function peekFill", "function peekPlace")),
            ("the player", player, "peekEl", ("function peekLine", "function noteMark"))):
        check(re.search(r"\b%s = document\.createElement\('div'\)" % var, src)
              and "%s.id = 'ntpeek'" % var in src,
              "%s makes its note preview in the script" % name)
        i = src.find(fill[0])
        body = src[i:src.find(fill[1], i)] if i >= 0 else ""
        check(body and "innerHTML" not in body and "textContent = text" in body
              and "%s.textContent = ''" % var in body and "n.excerpt" in body
              and re.search(r"\b%s\.innerHTML\b" % var, src) is None,
              "%s fills it with the note's excerpt as text, never as HTML" % name,
              body[:200])
        check("HOVER_OK" in src and ("peekWire(b, n, why)" in src or "if (HOVER_OK)" in src),
              "%s shows it only where there is a hover" % name)

    mtjs = io.open(os.path.join(LIB, "mt.js"), encoding="utf-8").read()
    check("Array.isArray" in mtjs,
          "the engine is handed many texts at once -- ten sentences cost "
          "about what one costs, which is what makes the panel open filled")
    check("function align(target, probe, words_" in mtjs and "meaningsOf" in mtjs,
          "and the guess at which words are the chunk's is one implementation, "
          "shared by both readers rather than written twice, made from what "
          "the dictionary says the chunk's words mean")
    check("midRatio" not in mtjs and "centre - mid" not in mtjs,
          "and nothing in it reads where the chunk sits in its sentence")
    check("mt.js" in reader and "mt.js" in
          io.open(os.path.join(YT_LIB, "player.html"), encoding="utf-8").read(),
          "and both load it")
    check('mimetypes.add_type("application/wasm", ".wasm")' in
          io.open(os.path.join(ROOT, "serve.py"), encoding="utf-8").read(),
          "the server names the wasm type, which "
          "WebAssembly.instantiateStreaming refuses to work without")


@test("the sentences and the translation model")
def _(t):
    W.use(t)
    test_corpus()
