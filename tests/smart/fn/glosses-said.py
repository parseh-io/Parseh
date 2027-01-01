# SPDX-License-Identifier: GPL-3.0-or-later
"""What a translation of the sentence says decides: an ordinary word of the dictionary that is a name there (تام is
Tom, not "complete"), and the meaning a verb's vocabulary note shows.  Over small dictionaries made here."""
import os
from unittest import mock

from fn import test
import glossing
import glossunits
import lookup
import owndict
import scene

back = scene.LOADED["dictionary-fn"].back


def dicts(t, rows, en):
    back(glossing, lookup, owndict, glossunits)
    t.door()
    d = os.path.join(str(t.tmp), 'dict')
    os.makedirs(d, exist_ok=True)
    mock.patch.object(lookup, 'DICT_DIR', d).start()
    mock.patch.object(owndict, 'entries', lambda *a, **k: []).start()
    glossunits._ENTRIES.clear()
    for code, entries in (('fa', rows), ('en', en)):
        c = lookup.create(os.path.join(d, code + '.db'))
        for w, pos, sense in entries:
            e = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?, ?, ?)", (w, pos, sense)).lastrowid
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?, ?, '')", (w, e))
        c.commit()
        c.close()


def word(sentence, w, translation):
    r = glossing.read_sentence('fa', 'en', sentence, [[0, len(sentence)]], levels=['dictionary'],
                               context={"translation": translation})
    return next(x for x in r["words"] if w in (x["unit"].get("words") or []))


@test("glosses: names: a word of the dictionary is a name where the translation has a name spelled as it, never a verb")
def _(t):
    dicts(t, (('تام', 'adj', 'complete'), ('کن', 'verb', 'to dig'), ('مری', 'noun', 'oesophagus'),
              ('مهر', 'noun', 'seal'), ('آمد', 'verb', 'to come')),
          (('Tom', 'name', 'a name'), ('tom', 'noun', 'a cat'), ('tom', 'verb', 'to act'), ('Ken', 'name', 'a name'), ('Mary', 'name', 'a name'),
           ('Mohr', 'noun', 'a thing'), ('More', 'name', 'a name'), ('more', 'adv', 'to a greater degree')))
    for s, w, tr, name in (('تام آمد', 'تام', 'Tom came.', True),
                           ('مری آمد', 'مری', 'Yesterday Mary came.', True),
                           ('تام آمد', 'تام', 'The complete Tom came.', False),      # its own meaning is said
                           ('تام آمد', 'تام', 'Harry came.', False),                    # another name
                           ('مهر آمد', 'مهر', 'Mohr came.', False),                       # no name in the dictionary
                           ('مری آمد', 'مری', 'More came.', False),                       # a word at the sentence's start
                           ('کن آمد', 'کن', 'Yesterday Ken came.', False)):               # a verb
        got = word(s, w, tr)
        t.eq(got["evidence"]["chose"] == "name", name, "%s, %s: %s" % (s, tr, got["equivalent"]))


@test("glosses: a verb's vocabulary note gives the meaning the line says, never another of the word's (to happen)")
def _(t):
    w = {"unit": {"kind": "compound-verb"}, "upos": "VERB", "equivalent": "happen", "verb_said": True}
    listed = ["happen", "to be situated", "to be located"]
    m = lambda w: glossing._voc_meaning("en", w, "happened", [], listed, en_lemma=lambda x: x)      # noqa: E731
    t.eq(m(w), "to happen", "a verb's own meaning the translation says")
    t.eq(m(dict(w, equivalent="would rather")), "to be situated", "never \"to would rather\"")
    t.eq(m({"unit": {"kind": "compound-verb"}, "upos": "VERB", "equivalent": "wrong"}), "to be situated",
         "a word of the phrase that is no verb: the dictionary's infinitive, as before")
    dicts(t, (('افتاد', 'verb', 'to fall'), ('سیب', 'noun', 'apple')), ())
    for kind, tr, want in (("compound-verb", 'The apple did fall.', True), ("word", 'The apple did fall.', False),
                           ("compound-verb", 'The apple is red.', False)):
        with mock.patch.object(glossunits, 'units', lambda *a, _f=glossunits.units, **k: [
                dict(x, kind=kind) if 'افتاد' in x["words"] else x for x in _f(*a, **k)]):
            t.eq(bool(word('سیب افتاد', 'افتاد', tr).get("verb_said")), want, "%s, %s" % (kind, tr))


@test("glosses: a line that says an expression word for word (the wolf and the sheep) is refused for its meaning")
def _(t):
    dicts(t, (('گرگ و میش', 'noun', 'twilight'), ('گرگ', 'noun', 'wolf'), ('میش', 'noun', 'ewe; sheep'),
              ('شب', 'noun', 'night')), ())
    w = {"unit": {"kind": "phrase", "source": "dictionary", "lemma": "گرگ و میش", "words": ["گرگ", "و", "میش"]},
         "equivalent": "twilight"}
    for en, least, want in (("and the wolf and the sheep", 2, True), ("in the wolf", 2, False),
                            ("in the wolf", 1, True), ("and in the twilight", 1, False), ("at that hour", 1, False)):
        t.eq(glossing._in_pieces('fa', 'en', [w], [0], en, least=least), want, "%s (%d)" % (en, least))
    for change in ({"kind": "compound-verb"}, {"certainty": "guessed"}, {"source": "parse"}):
        t.eq(glossing._in_pieces('fa', 'en', [dict(w, unit=dict(w["unit"], **change))], [0],
                                 "and the wolf and the sheep"), False, str(change))
    joint = {"proposals": [{"text": "and the wolf and the sheep", "provider": "one"}], "per": {
        "one": {"chunks": [{"text": "and the wolf and the sheep"}]}}}
    line = lambda j: glossing._joint_chunk('fa', 'en', 'گرگ و میش', 0, 0, 9, [dict(w, upos="NOUN", evidence={})], [0],     # noqa: E731
                                           j, "x", "span", "twilight", "composed")[0]
    with mock.patch.object(glossing, 'JUDGE', False), mock.patch.object(glossing, 'JOINT_RAW_SHARE', True):
        t.eq(line(joint), "twilight", "one translator: the chunk's own words")
        joint["per"]["two"] = {"chunks": [{"text": "and at twilight"}]}
        t.eq(line(joint), "and at twilight", "the other translator says it")


@test("glosses: a composed English line says \"a\" or \"an\" by the word after it (a dog, an hour, a university)")
def _(t):
    for said, want in (("an dog", "a dog"), ("a importance", "an importance"), ("a hour", "an hour"), ("an university", "a university"),
                       ("An one", "A one"), ("a uninteresting", "an uninteresting"), ("a uncle", "an uncle"), ("an useful", "a useful"),
                       ("a house", "a house"), ("have a a lot", "have a lot"), ("the bar an", "the bar an"), ("a […] day", "a […] day")):
        t.eq(glossing._articles("en", said), want, said)
    t.eq(glossing._articles("it", "a importare"), "a importare", "another language is left as it is")
