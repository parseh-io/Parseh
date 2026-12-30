# SPDX-License-Identifier: GPL-3.0-or-later
"""The synonyms; a dictionary built from its pages.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import io
import json
import os
import shutil
import tempfile

import whole as W
from fn import test
from whole import check, FIX, LIB, skip


def test_getsyn():
    """What lib/getsyn.py keeps of WordNet, on a synthetic archive written
    here -- no download, and no dependence on the 30 MB the real one is.

    The rule under test is the one the module docstring measures against
    the real data: a synset links two words only where it is the FIRST
    sense BOTH of them list, not where either merely appears in it.
    Skipping that test was what let `heap`'s "a large quantity" synset
    (whose OTHER members are `mountain` and `about_face`, one a real word
    reached through a different sense of its own, one a phrase this file
    never offers at all) leak into `mountain`'s real, separate answer.
    """
    import getsyn
    import tarfile

    def idx_line(lemma, pos, offset):
        return "%s %s 1 0 1 1 %s  \n" % (lemma, pos, offset)

    def data_line(offset, pos, words, gloss="x"):
        body = " ".join("%s 0" % w for w in words)
        return "%s 03 %s %02x %s 000 | %s  \n" % (offset, pos, len(words), body, gloss)

    # begin/start: mutual, each other's only (so also first) sense --
    # kept.  commence: its own primary sense is elsewhere (00000009, a
    # single-word synset with nothing to pair), so this synset is not ITS
    # first sense -- dropped, on commence's side, even though begin and
    # start still see it standing here.
    index_verb = (idx_line("begin", "v", "00000001") + idx_line("start", "v", "00000001")
                 + idx_line("commence", "v", "00000009"))
    data_verb = (data_line("00000001", "v", ["begin", "start", "commence"])
                + data_line("00000009", "v", ["commence"]))
    # heap's real first sense is the "large quantity" synset it shares
    # with mountain and the phrase about_face; mountain's real first
    # sense is a SEPARATE synset it shares with mount.  heap<->lot links
    # (both list 00000004 first); heap<->mountain must not, because
    # 00000004 is not mountain's first sense; about_face (a phrase) is
    # dropped outright, the same as every multiword lemma.
    index_noun = (idx_line("heap", "n", "00000004") + idx_line("lot", "n", "00000004")
                 + idx_line("mountain", "n", "00000005") + idx_line("mount", "n", "00000005")
                 + idx_line("about_face", "n", "00000004"))
    data_noun = (data_line("00000004", "n", ["heap", "mountain", "lot", "about_face"],
                           "a large quantity")
                + data_line("00000005", "n", ["mountain", "mount"], "a land mass"))
    index_adj = idx_line("plain", "a", "00000006")
    data_adj = data_line("00000006", "a", ["x"])          # w_cnt 1: nothing to pair
    index_adv = idx_line("soon", "r", "00000007")
    data_adv = data_line("00000007", "r", ["y"])

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, content in (("dict/data.verb", data_verb), ("dict/index.verb", index_verb),
                              ("dict/data.noun", data_noun), ("dict/index.noun", index_noun),
                              ("dict/data.adj", data_adj), ("dict/index.adj", index_adj),
                              ("dict/data.adv", data_adv), ("dict/index.adv", index_adv)):
            b = content.encode("latin-1")
            info = tarfile.TarInfo(name)
            info.size = len(b)
            tf.addfile(info, io.BytesIO(b))
    table = getsyn.build_from(buf.getvalue(), say=lambda *a: None)
    check(table.get("begin") == ["start"] and table.get("start") == ["begin"],
          "a word that is the ONLY other member of its own first sense links "
          "to it, both ways", json.dumps(table.get("begin")))
    check("commenc" not in table or table["commenc"] == [],
          "and a word standing in that sense, but whose OWN first sense is "
          "elsewhere, is not linked to it", json.dumps(table.get("commenc")))
    check(table.get("heap") == ["lot"] and table.get("lot") == ["heap"],
          "a real mutual pair inside a bigger synset still links",
          json.dumps([table.get("heap"), table.get("lot")]))
    check(table.get("mountain") == ["mount"] and table.get("mount") == ["mountain"],
          "mountain's own first sense is a different, smaller synset, and "
          "that is the one it links through -- not heap's",
          json.dumps([table.get("mountain"), table.get("mount")]))
    check(not any("about" in k for k in table),
          "a multiword lemma (about_face) never becomes a key or a value",
          json.dumps(sorted(table)))

    # --- stem(): the same rules lib/mt.js's `stem` runs, checked here
    # against known answers; tests/mtcheck.py --align checks the two
    # implementations agree with each other on the SAME word list.
    got = [getsyn.stem(w) for w in
          ("begin", "started", "cities", "colour", "colours", "centre",
           "realise", "goalless", "careful", "grey", "women", "went")]
    check(got == ["begin", "start", "citi", "color", "color", "center",
                  "realiz", "goal", "care", "grai", "woman", "go"],
          "stem, on its own known answers", repr(got))
    # A SHORT WORD KEEPS ITS e (the owner's answer W1 of 2026-12-11): care
    # was `car`, and so رعاية shared سيارة's translation in a pack
    want = {"care": "care", "caring": "care", "cares": "care", "cared": "care",
            "careful": "care", "careless": "care", "car": "car", "cars": "car",
            "dare": "dare", "dared": "dare", "daring": "dare", "share": "share",
            "shared": "share", "sharing": "share", "scare": "scare", "scared": "scare",
            "scar": "scar", "scars": "scar", "scarred": "scar", "bare": "bare",
            "bar": "bar", "bars": "bar", "barred": "bar", "fare": "fare", "far": "far",
            "hope": "hope", "hoped": "hope", "hoping": "hope", "hop": "hop",
            "hopping": "hop", "make": "make", "making": "make", "made": "make",
            "write": "write", "writing": "write", "wrote": "write", "stopped": "stop",
            "running": "run", "sizes": "size", "size": "size", "bus": "bus",
            "buses": "bus", "gas": "gas", "gases": "gas", "tour": "tor", "touring": "tor",
            "create": "creat", "creating": "creat", "looking": "look", "played": "plai",
            "fixed": "fix", "boxes": "box"}
    got = {w: getsyn.stem(w) for w in want}
    check(got == want, "stem: care, dare, share, scare, bare, fare keep their e "
          "and stay apart from car, dar, scar, bar, far; cars, caring still fold",
          repr({w: g for w, g in got.items() if g != want[w]}))
    # a table keyed by the old stems (no `stem` in it) is read under today's
    old = {"synonyms": {"car": ["auto"], "mak": ["do"], "begin": ["start"]}}
    now = getsyn.keyed_now(old)
    check(now.get("care") == ["auto"] and now.get("car") == ["auto"]
          and now.get("make") == ["do"] and now.get("begin") == ["start"]
          and getsyn.keyed_now(dict(old, stem=getsyn.STEM_RULES)) is old["synonyms"],
          "a synonym table built before the e rule keeps its matches; one "
          "built after it is read as it is", json.dumps(now))
    # THE TWO STEMMERS AGREE: the same words and the same old table are asked of lib/mt.js in core-whole.mjs
    known = json.load(open(os.path.join(FIX, "stems.json"), encoding="utf-8"))
    py = {w: getsyn.stem(w) for w in known["stems"]}
    check(py == known["stems"] and set(want) <= set(known["stems"]), "lib/getsyn.py's stem, on the %d words lib/mt.js's is asked too" % len(py),
          repr({w: g for w, g in py.items() if g != known["stems"][w]}))
    check(old == known["old"] and now == known["now"], "and read an old synonym table the same way", repr(now))

    # --- install / rebuild / remove, with the network calls replaced --
    # a downloaded archive is the one thing this test does not have to
    # fetch for real, but the file it writes has to be the real shape.
    old_out, old_dir = getsyn.OUT, getsyn.MT_DIR
    with tempfile.TemporaryDirectory() as td:
        getsyn.MT_DIR = td
        getsyn.OUT = os.path.join(td, "synonyms.en.json")
        was_get = getsyn._get
        getsyn._get = lambda url, say=print, **_bar: buf.getvalue()
        try:
            check(not getsyn.installed(), "nothing installed before the first fetch")
            check(getsyn.get() is True and getsyn.installed(),
                  "get() writes the file, once")
            check(getsyn.get() is False,
                  "and does nothing the second time, without --rebuild")
            meta = json.load(io.open(getsyn.OUT, encoding="utf-8"))
            check(set(meta) >= {"source", "licence", "built", "synonyms", "stem"}
                  and meta["synonyms"].get("begin") == ["start"],
                  "the file on disk carries its own source and licence beside "
                  "the table", json.dumps(list(meta))[:200])
            check(getsyn.remove() is True and not getsyn.installed(),
                  "remove() takes it off disk")
            check(getsyn.remove() is False, "and says so the second time")
        finally:
            getsyn._get = was_get
    getsyn.OUT, getsyn.MT_DIR = old_out, old_dir


def test_getdict():
    """What lib/getdict.py keeps of an extract, on records written here.

    Each record is the shape kaikki.org hands over, cut to the fields that
    one rule reads, and goes through the same convert() a real build does
    into a scratch file: so what is checked is the row that reaches the
    dictionary, not a helper's return value.  Every rule is one a verb entry
    or the reader's panel was reading wrong before it existed.
    """
    import getdict
    import sqlite3

    def built(code, records):
        with tempfile.TemporaryDirectory() as td:
            src, db = os.path.join(td, "x.jsonl"), os.path.join(td, "x.db")
            with open(src, "w", encoding="utf-8") as f:
                for rec in records:
                    rec = dict(rec, lang_code=code)
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            getdict.convert(src, code, db, say=lambda *a: None)
            c = sqlite3.connect(db)
            c.row_factory = sqlite3.Row
            out = {}
            for e in c.execute("SELECT * FROM entry ORDER BY id"):
                rows = [tuple(r) for r in c.execute(
                    "SELECT form, note, roman, ipa FROM form WHERE entry_id = ? "
                    "ORDER BY rowid", (e["id"],))]
                out.setdefault(e["headword"], []).append((dict(e), rows))
            c.close()
            return out

    def rows_of(d, head, k=0):
        return (d.get(head) or [({}, [])])[k][1]

    def entry_of(d, head, k=0):
        return (d.get(head) or [({}, [])])[k][0]

    # --- ONE ROW PER SPELLING AND MEANING.  The same string is often two
    # forms, and keeping the first tag set lost the second: Italian èssere
    # is its canonical headword AND its own auxiliary, and with no
    # auxiliary row a verb builder could not say essere takes essere.  A
    # table's repeat of what the head line already said still goes.
    d = built("it", [{"word": "essere", "pos": "verb", "senses": [{"glosses": ["to be"]}],
                      "forms": [{"form": "èssere", "tags": ["canonical"]},
                                {"form": "èssere", "tags": ["auxiliary"]},
                                {"form": "sóno", "tags": ["first-person", "present", "singular"]},
                                {"form": "sóno", "tags": ["plural", "present", "third-person"],
                                 "source": "conjugation"}]}])
    got = [(f, n) for f, n, _r, _i in rows_of(d, "essere")]
    check(("èssere", "canonical") in got and ("èssere", "auxiliary") in got,
          "a spelling that is two forms keeps both rows (èssere canonical AND "
          "auxiliary)", repr(got))
    check(got.count(("sóno", "first-person present singular")) == 1
          and not any(f == "sóno" and "third-person" in n for f, n in got),
          "while a table's repeat of the head line's spelling is left out", repr(got))

    # --- A ROW THE LANGUAGE'S SCRIPT CANNOT CONTAIN.  Persian's tables held
    # `bâš` as بودن's past stem -- a romanisation misfiled as a form, which a
    # verb builder read as the stem.  A row that SAYS it is the romanisation
    # stays, and so does every Japanese rōmaji row and rōmaji page.
    d = built("fa", [{"word": "بودن", "pos": "verb", "senses": [{"glosses": ["to be"]}],
                      "forms": [{"form": "باش", "tags": ["present", "stem"]},
                                {"form": "bâš", "tags": ["past", "stem"]},
                                {"form": "bud", "tags": ["romanization"]}]}])
    got = [f for f, _n, _r, _i in rows_of(d, "بودن")]
    check("bâš" not in got and "باش" in got and "bud" in got,
          "a Latin stem under a Persian verb is dropped, its romanisation "
          "row kept", repr(got))
    d = built("ja", [{"word": "書く", "pos": "verb", "senses": [{"glosses": ["to write"]}],
                      "head_templates": [{"name": "ja-verb", "args": {"type": "1", "tr": "trans"},
                                          "expansion": "書く • (kaku) transitive godan"}],
                      "forms": [{"form": "kaku", "tags": ["romanization"]},
                                {"form": "書き", "tags": ["stem"], "roman": "kaki"},
                                {"form": "kaki", "tags": ["stem"]}]},
                     {"word": "kaku", "pos": "romanization",
                      "senses": [{"tags": ["Rōmaji", "romanization"],
                                  "alt_of": [{"word": "書く"}]}]}])
    got = [(f, n) for f, n, _r, _i in rows_of(d, "書く")]
    check(("kaku", "romanization") in got and any(f == "kaku" and "Rōmaji" in n for f, n in got)
          and not any(f == "kaki" for f, _n in got),
          "a Japanese rōmaji row and a rōmaji page stay, a bare Latin stem "
          "does not", repr(got))

    # --- CHINESE KEEPS ITS PINYIN IN sounds[].zh_pron, which nothing read:
    # 189 032 of 189 192 entries had no translit, and the 160 that did had a
    # grammar label.  The standard reading, not Xi'an's; the verb's type into
    # entry.head, where the \vb recipe reads whether it splits.
    d = built("zh", [{"word": "睡覺", "pos": "verb", "senses": [{"glosses": ["to sleep"]}],
                      "sounds": [{"zh_pron": "fēijiāo", "tags": ["Mandarin", "Pinyin", "Xi'an"]},
                                 {"zh_pron": "shuìjiào (shui4 jiao4)",
                                  "tags": ["Mandarin", "Pinyin", "Standard"]}],
                      "head_templates": [{"name": "zh-verb", "args": {"type": "vo"}}],
                      "forms": [{"form": "verb-complement", "tags": ["romanization"]},
                                {"form": "睡觉", "tags": ["Simplified-Chinese"]}]}])
    e = entry_of(d, "睡覺")
    check(e.get("translit") == "shuìjiào" and json.loads(e.get("head") or "{}") == {"type": "vo"},
          "a Chinese verb's translit is its standard pinyin and its head says "
          "it is separable", json.dumps({k: e.get(k) for k in ("translit", "head")},
                                        ensure_ascii=False))

    # --- A JAPANESE TEMPLATE'S `tr` IS TRANSITIVITY.  する came out
    # romanised `both`; the rōmaji is in the head line, and the class and
    # the transitivity go into entry.head.
    d = built("ja", [{"word": "する", "pos": "verb", "senses": [{"glosses": ["to do"]}],
                      "head_templates": [{"name": "ja-verb", "args": {"type": "suru", "tr": "both"},
                                          "expansion": "する • (suru) transitive or intransitive"}],
                      "forms": [{"form": "し", "tags": ["stem"], "roman": "shi"}]}])
    e = entry_of(d, "する")
    check(e.get("translit") == "suru"
          and json.loads(e.get("head") or "{}") == {"class": "suru", "tr": "tr./intr."},
          "a Japanese verb is romanised from its head line, not `both`, and "
          "its class and transitivity are in entry.head",
          json.dumps({k: e.get(k) for k in ("translit", "head")}, ensure_ascii=False))

    # --- THE PERSIAN STEMS FROM ONE TABLE, THE LITERARY IRANIAN ONE: a page
    # carries five, only the header says which is which, and شدن came out
    # with the colloquial stem.  Its marks off (گُفت is گفت).
    d = built("fa", [{"word": "گفتن", "pos": "verb", "senses": [{"glosses": ["to say"]}],
                      "inflection_templates": [
                          {"name": "fa-conj", "args": {"header": "(colloquial Tehrani Persian)",
                                                       "inf": "گفتن", "pr-stem": "گ",
                                                       "pr-stem-tr": "g"}},
                          {"name": "fa-conj", "args": {"header": "(literary Iranian Persian)",
                                                       "inf": "گُفتن", "pr-stem": "گو",
                                                       "pr-stem-tr": "gu", "ps-stem": "گُفت",
                                                       "ps-stem-tr": "goft", "inf-tr": "goftán"}}]}])
    head = json.loads(entry_of(d, "گفتن").get("head") or "{}")
    check(head == {"prs": "گو", "prs_tr": "gu", "ps": "گفت", "ps_tr": "goft", "inf_tr": "goftán"},
          "a Persian verb's head holds the literary Iranian stems and sounds, "
          "not the Tehrani table's", json.dumps(head, ensure_ascii=False))

    # --- A POINTER GOES TO THE HOMOGRAPH WITH ITS OWN PART OF SPEECH.  The
    # first entry of the spelling took every pointer: helped landed on help
    # the noun.  And the page's own sound comes with it -- the only record of
    # how an English past is said.
    d = built("en", [{"word": "help", "pos": "noun", "senses": [{"glosses": ["assistance"]}]},
                     {"word": "help", "pos": "verb", "senses": [{"glosses": ["to assist"]}]},
                     {"word": "helped", "pos": "verb",
                      "sounds": [{"ipa": "/hɛlpt/", "tags": ["General-American"]}],
                      "senses": [{"tags": ["form-of", "past"],
                                  "form_of": [{"word": "help"}]}]}])
    noun, verb = rows_of(d, "help", 0), rows_of(d, "help", 1)
    check(not any(f == "helped" for f, _n, _r, _i in noun)
          and ("helped", "past", "", "/hɛlpt/") in verb,
          "a verb's form page points at the verb, with its own pronunciation "
          "(helped /hɛlpt/ under help the verb)", repr((noun, verb)))

    # --- A POINTER GOES TO THE HOMOGRAPH WHOSE OWN FORMS HOLD IT.  Persian
    # has two nouns spelt سر, head and secret (sirr); the secret's own table
    # lists اسرار, and the page "plural of سر" went to the first noun, head:
    # «به اسرار» was shown "head".  The plural of head is سرها.
    d = built("fa", [{"word": "سر", "pos": "noun", "senses": [{"glosses": ["head"]}],
                      "forms": [{"form": "سرها", "tags": ["plural"]}]},
                     {"word": "سر", "pos": "noun", "senses": [{"glosses": ["secret"]}],
                      "forms": [{"form": "اسرار", "roman": "asrâr", "tags": ["plural"]}]},
                     {"word": "اسرار", "pos": "noun",
                      "senses": [{"tags": ["form-of", "plural"], "form_of": [{"word": "سر"}]}]}])
    head, secret = rows_of(d, "سر", 0), rows_of(d, "سر", 1)
    check(not any(f == "اسرار" for f, _n, _r, _i in head)
          and any(f == "اسرار" for f, _n, _r, _i in secret),
          "a pointer goes to the homograph whose own forms hold it "
          "(اسرار under سر secret, never سر head)", repr((head, secret)))

    # ... but never to a vulgar entry, nor across the page's own part of
    # speech: کسها stays with کس "person", not کس kus (slang, vulgar), and
    # the page "plural of قزاق" (a name: Kazakh, Cossack) with the name, not
    # the noun "pirate" whose own table lists the same plural.
    d = built("fa", [{"word": "کس", "pos": "noun", "senses": [{"glosses": ["person"]}]},
                     {"word": "کس", "pos": "noun", "senses": [{"glosses": ["pussy"], "tags": ["slang", "vulgar"]}],
                      "forms": [{"form": "کسها", "roman": "kushâ", "tags": ["plural"]}]},
                     {"word": "کسها", "pos": "noun",
                      "senses": [{"tags": ["form-of", "plural"], "form_of": [{"word": "کس"}]}]},
                     {"word": "قزاق", "pos": "noun", "senses": [{"glosses": ["pirate"]}],
                      "forms": [{"form": "قزاقها", "roman": "qazzâqhâ", "tags": ["plural"]}]},
                     {"word": "قزاق", "pos": "name", "senses": [{"glosses": ["Kazakh, Cossack"]}]},
                     {"word": "قزاقها", "pos": "name",
                      "senses": [{"tags": ["form-of", "plural"], "form_of": [{"word": "قزاق"}]}]}])
    person, vulgar = rows_of(d, "کس", 0), rows_of(d, "کس", 1)
    pirate, cossack = rows_of(d, "قزاق", 0), rows_of(d, "قزاق", 1)
    check(any(f == "کسها" for f, _n, _r, _i in person)
          and any(f == "قزاقها" for f, _n, _r, _i in cossack),
          "a pointer never moves to a vulgar homograph, nor out of its own part "
          "of speech (کسها with person, قزاقها with the name)", repr((person, vulgar, pirate, cossack)))

    # --- WHAT A GERMAN SENSE SAYS ABOUT ITS USE: the auxiliary of THAT
    # meaning and the object it governs, kept as tags a verb entry reads --
    # and a register the gloss says of the OBJECT (+obj's `<q:rare>`) or of
    # a rare use (`rarely transitive`) is not the sense's: denken, the
    # commonest verb of German, was ranked last and offered as `not to
    # forget`.  Where the gloss says `(rare)` of the sense itself it stays.
    d = built("de", [
        {"word": "denken", "pos": "verb", "senses": [
            {"glosses": ["to think"],
             "raw_glosses": ["(intransitive or rarely transitive) to think [with an (+ "
                             "accusative) ‘about something’ or (rare) accusative "
                             "‘something, e.g. a thought’]"],
             "tags": ["intransitive", "rare", "transitive"],
             "info_templates": [{"name": "+obj", "args": {"1": "de", "2": "an<+acc>:acc<q:rare>"},
                                 "expansion": "[with an (+ accusative) ‘about something’ or "
                                              "(rare) accusative ‘something, e.g. a thought’]"}]},
            {"glosses": ["to exit a program"], "raw_glosses": ["(rare) to exit a program"],
             "tags": ["rare"]}]},
        {"word": "aufstehen", "pos": "verb", "senses": [
            {"glosses": ["to get up"], "raw_glosses": ["to get up [auxiliary sein]"]},
            {"glosses": ["to be open"], "raw_glosses": ["to be open [auxiliary haben or sein]"]}]},
        {"word": "helfen", "pos": "verb", "senses": [
            {"glosses": ["to help"], "info_templates": [{"name": "+obj", "args": {"2": "dat"}}]}]}])
    tags = lambda h: [set(x.split(",")) for x in (entry_of(d, h).get("sense_tags") or "").split("\n")]
    dk, au, he = tags("denken"), tags("aufstehen"), tags("helfen")
    check("rare" not in dk[0] and any(t.startswith("obj:an") for t in dk[0])
          and "rare" in dk[1],
          "denken's first sense keeps its object and loses the `rare` its "
          "+obj qualifier gave it; a sense the gloss calls rare stays rare",
          repr(dk))
    check(au == [{"aux:sein"}, {"aux:haben/sein"}] and he == [{"obj:dat"}],
          "the auxiliary of each meaning and the case a verb governs are "
          "kept as aux: and obj: tags", repr((au, he)))

    # --- THE CASE A TURKISH VERB TAKES is prose in its qualifier, and read
    # only where the qualifier is nothing but cases: kalmak's `(those with
    # -a, -e, -ıp, -ip)` names converb endings, not a dative.
    d = built("tr", [{"word": "bakmak", "pos": "verb", "senses": [
                          {"glosses": ["to look at"],
                           "raw_glosses": ["(intransitive, with dative) to look at"]}]},
                     {"word": "kalmak", "pos": "verb", "senses": [
                          {"glosses": ["to stay"], "raw_glosses": ["(those with -a, -e, -ıp, -ip) to stay"]},
                          {"glosses": ["to be left from"], "raw_glosses": ["(with -den) to be left from"]}]}])
    got = (entry_of(d, "bakmak").get("sense_tags"), entry_of(d, "kalmak").get("sense_tags"))
    check(got == ("with-dative", "\nwith-ablative"),
          "a Turkish sense's government becomes a with- tag, and prose that "
          "only looks like it does not", repr(got))

    # --- A VERB'S REFLEXIVE MEANINGS COME LAST, and the twelve-sense cap cut
    # them: ir lost irse.  A noun's thirteenth sense still goes.
    d = built("es", [{"word": "ir", "pos": "verb",
                      "senses": [{"glosses": ["to go %d" % i]} for i in range(14)]
                      + [{"glosses": ["to leave, go away"], "tags": ["reflexive"]}]},
                     {"word": "casa", "pos": "noun",
                      "senses": [{"glosses": ["house %d" % i]} for i in range(13)]
                      + [{"glosses": ["a thing"], "tags": ["reflexive"]}]}])
    ir = (entry_of(d, "ir").get("sense") or "").split("\n")
    casa = (entry_of(d, "casa").get("sense") or "").split("\n")
    check(len(ir) == 13 and ir[-1] == "to leave, go away" and len(casa) == 12,
          "a verb's reflexive sense past the cap is kept, a noun's is not",
          "ir %d, casa %d" % (len(ir), len(casa)))

    # --- ARABIC'S BARE SPELLINGS.  Its rows are vowelled and a caption is
    # not, so each row's bare spelling is a row of its own -- except where
    # that is only the headword again (the panel said `من (canonical)`).  And
    # a head that says the verb has NO verbal noun (`vn:-`) says so in
    # entry.head, so the recipe need not flag the masdar as missing.
    d = built("ar", [{"word": "زال", "pos": "verb", "senses": [{"glosses": ["to cease"]}],
                      "head_templates": [{"name": "ar-verb", "args": {"1": "I/vn:-"},
                                          "expansion": "زَالَ • (zāla) I, non-past يَزَالُ"}],
                      "forms": [{"form": "زَالَ", "tags": ["canonical", "form-i"]},
                                {"form": "يَزَالُ", "tags": ["non-past"], "roman": "yazālu"}]}])
    got = [(f, n) for f, n, _r, _i in rows_of(d, "زال")]
    check(("يزال", "non-past") in got and ("زال", "canonical form-i") not in got,
          "an Arabic row is stored bare as well, but not a canonical row "
          "that is only the headword bare", repr(got))
    check(json.loads(entry_of(d, "زال").get("head") or "{}") == {"vn_none": ["زَالَ"]},
          "and a verb whose head says `vn:-` has no masdar on record")

    # --- HINDI'S MODERN SPELLING OF A GLIDE: the tables write दिखायी and
    # current Hindi दिखाई, and a text in it reached the noun (sight) and never
    # the verb.  A verb's table only: अनुयायी is a follower, not a glide.
    d = built("hi", [{"word": "दिखाना", "pos": "verb", "senses": [{"glosses": ["to show"]}],
                      "forms": [{"form": "दिखायी", "tags": ["feminine", "perfective", "singular"],
                                 "source": "conjugation", "roman": "dikhāyī"},
                                {"form": "दिखायें", "tags": ["plural", "subjunctive"],
                                 "source": "conjugation"}]},
                     {"word": "अनुयायी", "pos": "noun", "senses": [{"glosses": ["follower"]}],
                      "forms": [{"form": "अनुयायियों", "tags": ["oblique", "plural"],
                                 "source": "declension"}]}])
    got = [(f, n, r) for f, n, r, _i in rows_of(d, "दिखाना")]
    check(("दिखाई", "feminine perfective singular", "dikhāyī") in got
          and ("दिखाएँ", "plural subjunctive", "") in got
          and len(rows_of(d, "अनुयायी")) == 2,
          "a Hindi verb's -यी/-ये cells gain their -ई/-ए spelling, a noun's "
          "do not", repr(got))

    # --- PERSIAN'S PRONOUN COLUMN.  Seven old tables head their rows with
    # من تو او ..., filed as forms of the verb: every pronoun in a sentence
    # came back as a verb hit.  A cell with none of the page's stems in it
    # goes; the optative beside it, which has one, stays.
    d = built("fa", [{"word": "آراستن", "pos": "verb", "senses": [{"glosses": ["to adorn"]}],
                      "forms": [{"form": "آرا", "tags": ["stem"]},
                                {"form": "آراست", "tags": ["stem"]},
                                {"form": "من", "tags": ["error-unrecognized-form", "singular"],
                                 "source": "conjugation"},
                                {"form": "آرایاد", "tags": ["error-unrecognized-form", "singular"],
                                 "source": "conjugation"}]}])
    got = [f for f, _n, _r, _i in rows_of(d, "آراستن")]
    check("من" not in got and "آرایاد" in got,
          "a Persian table's pronoun column is not a form of the verb; its "
          "optative is", repr(got))

    # --- ENGLISH HAS MANY ACCENTS AND IS WRITTEN IN ONE (`avoid_mode`:
    # "all").  A sound is avoided only when EVERY tag is avoided -- fix's only
    # /fɪks/ is Australia + Canada + UK + US -- a weak form never while
    # another is left, /phonemic/ before [narrow].  Persian keeps "any": a
    # sound tagged Dari is Dari.
    ipa = getdict._ipa
    got = (ipa({"sounds": [{"ipa": "/fɪks/", "tags": ["Australia", "Canada", "UK", "US"]}]}, "en"),
           ipa({"sounds": [{"ipa": "/fɪks/", "tags": ["Australia", "New-Zealand"]}]}, "en"),
           ipa({"sounds": [{"ipa": "/də/", "note": "weak form"}, {"ipa": "/duː/"}]}, "en"),
           ipa({"sounds": [{"ipa": "[pʰæs]", "tags": ["General-American"]},
                           {"ipa": "/pæs/", "tags": ["General-American"]}]}, "en"),
           ipa({"sounds": [{"ipa": "/a/", "tags": ["Dari", "formal"]}, {"ipa": "/b/"}]}, "fa"))
    check(got == ("/fɪks/", "", "/duː/", "/pæs/", "/b/"),
          "English avoids a sound only when all its tags are avoided, skips a "
          "weak form and prefers /phonemic/; Persian avoids on any tag",
          repr(got))


@test("the synonyms")
def _(t):
    W.use(t)
    test_getsyn()


@test("a dictionary built from its pages")
def _(t):
    W.use(t)
    test_getdict()
