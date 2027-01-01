# SPDX-License-Identifier: GPL-3.0-or-later
"""Persian's verbs of several words, composed without a translator: the future (خواهم بود is "I will be", its خواستن no
"want"), the passive (کشته شد is "was killed", its شدن no "became") and the «not» of a participle (ندیده بودم is "had not
seen").  Over a dictionary of a few words made here, with no analyzer."""
import os
from unittest import mock

from fn import test
import glossing
import glossunits
import lookup
import owndict
import re
import scene

back = scene.LOADED["dictionary-fn"].back

PAST = (('م', 'first-person singular'), ('ی', 'second-person singular'), ('', 'third-person singular'),
        ('یم', 'first-person plural'), ('ید', 'second-person plural'), ('ند', 'third-person plural'))
VERBS = (('خواستن', 'to want'), ('بودن', 'to be'), ('شدن', 'to become'), ('رفتن', 'to go'), ('دیدن', 'to see'),
         ('کشتن', 'to kill'), ('نوشتن', 'to write'), ('آمدن', 'to come'), ('توانستن', 'to can'), ('برگشتن', 'to return'),
         ('گشتن', 'to turn'))
OTHER = (('نوشته', 'noun', 'writing'), ('برگشت', 'noun', 'return'), ('خسته', 'adj', 'tired'), ('من', 'pron', 'I'),
         ('خوردن', 'verb', 'to eat'))
MORE = (('خواهم', 'خواستن', 'future first-person singular'), ('خواهد', 'خواستن', 'future third-person singular'),
        ('خواهند', 'خواستن', 'future third-person plural'), ('بیایم', 'آمدن', 'subjunctive first-person singular'),
        ('بیاید', 'آمدن', 'present, second-person, third-person, singular, subjunctive'), ('آ', 'آمدن', 'present stem'),
        ('بیایید', 'آمدن', 'subjunctive second-person plural'), ('آمد', 'آمدن', 'past stem'), ('توانست', 'توانستن', 'past stem'),
        ('می\u200cخواهم', 'خواستن', 'present first-person singular'), ('بروم', 'رفتن', 'subjunctive first-person singular'),
        ('توان', 'توانستن', 'present stem'), ('می\u200cتواند', 'توانستن', 'present'), ('می\u200cتوانند', 'توانستن', 'present'), ('شود', 'شدن', 'subjunctive third-person singular'),
        ('خورده', 'خوردن', 'participle past'))
EN = (('go', 'went', 'gone'), ('see', 'saw', 'seen'), ('write', 'wrote', 'written'), ('come', 'came', 'come'),
      ('become', 'became', 'become'), ('eat', 'ate', 'eaten'), ('kill', 'killed', 'killed'))


def said(t, sentences):
    back(glossing, lookup, owndict, glossunits)
    t.door()
    d = os.path.join(str(t.tmp), 'dict')
    os.makedirs(d, exist_ok=True)
    mock.patch.object(lookup, 'DICT_DIR', d).start()
    mock.patch.object(owndict, 'entries', lambda *a, **k: []).start()
    glossunits._ENTRIES.clear()
    c = lookup.create(os.path.join(d, 'fa.db'))
    at = {}
    form = lambda f, e, note: c.execute("INSERT INTO form (form, entry_id, note) VALUES (?, ?, ?)", (f, e, note))  # noqa: E731
    for w, p, s in [(w, 'verb', s) for w, s in VERBS] + list(OTHER):
        at[w] = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?, ?, ?)", (w, p, s)).lastrowid
        form(w, at[w], '')
    for w, _s in VERBS:
        if w != 'برگشتن':               # (as in the real dictionary: its past stem is there as the noun only)
            for end, who in PAST:
                form(w[:-1] + end, at[w], 'past ' + who)
        form(w[:-1] + 'ه', at[w], 'participle past')
    for f, w, note in MORE:
        form(f, at[w], note)
    c.commit()
    c.close()
    c = lookup.create(os.path.join(d, 'en.db'))
    for w, past, done in EN:
        e = c.execute("INSERT INTO entry (headword, pos, sense) VALUES (?, 'verb', '')", (w,)).lastrowid
        for f, note in ((w, ''), (past, 'past'), (done, 'participle past')):
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?, ?, ?)", (f, e, note))
    c.commit()
    c.close()
    got = []
    for s in sentences:
        c = glossing.read_sentence('fa', 'en', s, [[0, len(s)]], levels=['dictionary'])['chunks'][0]
        got.append((s, c['en'].rstrip('.'), re.sub(r'\\dw\{([^}]*)\}\{[^}]*\}', r'\1', c['voc'] or '')))
    glossunits._ENTRIES.clear()
    return got


def check(t, rows):
    got = said(t, [r[0] for r in rows])
    t.eq([(s, en) for s, en, _v in got], [(r[0], r[1]) for r in rows], 'the lines')
    t.eq([(s, [x for x in ('خواستن', 'شدن') if x in v], 'not' in v) for s, _en, v in got],
         [(r[0], list(r[2]), r[3]) for r in rows], 'the word notes: the auxiliaries with a note of their own, and «not»')


@test("glosses: verbs: Persian's future is \"will\", with every verb, its \"not\" and a verb it parts; never \"want\"")
def _(t):
    check(t, (('من خواهم رفت.', 'I will go', (), False), ('من خواهم بود.', 'I will be', (), False),
              ('من نخواهم بود.', 'I will not be', (), False), ('من نخواهم رفت.', 'I will not go', (), True),
              ('من خواهم برگشت.', 'I will return', (), False), ('من بر خواهم گشت.', 'I will return', (), False),
              ('من برنخواهم گشت.', 'I will not return', (), True), ('من خواهم خواست.', 'I will want', ('خواستن',), False),
              ('من می\u200cخواهم بروم.', 'I want to go', ('خواستن',), False)))


@test("glosses: verbs: Persian's passive is one verb (\"was killed\"), never \"is killed became\"")
def _(t):
    check(t, (('کشته شد.', 'was killed', (), False), ('نوشته شدند.', 'were written', (), False),
              ('کشته شده است.', 'has been killed', (), False), ('نوشته نشده بود.', 'had not been written', (), True),
              ('کشته خواهند شد.', 'will be killed', (), False), ('کشته نخواهد شد.', 'will not be killed', (), True),
              ('می\u200cتواند خورده شود.', 'can be eaten', (), False), ('خسته شد.', 'tired became', ('شدن',), False)))


@test("glosses: verbs: a Persian participle keeps its \"not\" before \"to be\" (ندیده بودم: had not seen)")
def _(t):
    check(t, (('ندیده بودم.', 'I had not seen', (), True), ('نرفته است.', 'has not gone', (), True),
              ('نیامده است.', 'has not come', (), True), ('نیامده\u200cاند.', 'have not come', (), True),
              ('نوشته است.', 'has written', (), False), ('دیده بودم.', 'I had seen', (), False)))


@test("glosses: verbs: who a Persian present names, where the dictionary does not say (می\u200cتواند: he)")
def _(t):
    got = said(t, ['می\u200cتواند.', 'می\u200cتوانند.', 'بیاید.', 'بیایید.', 'بیایم.'])
    t.eq([re.findall(r'\((.*)\)$', v)[0] for _s, _en, v in got],
         ['he, she, present', 'they, present', 'he, she, subjunctive', 'you (pl.), subjunctive', 'I, subjunctive'], 'the person')


@test("glosses: verbs: a meaning that starts with \"be\" agrees with who does it (we were chosen), and says its \"not\" once")
def _(t):
    import glossphrase
    we = {"person": "we", "p": 1, "num": "pl"}
    for f, want in ((dict(we, tense="past"), "we were chosen"), (dict(we, tense="past", negative=True), "we were not chosen"),
                    (dict(we, tense="future"), "we will be chosen"), (dict(we, tense="present"), "we are chosen"),
                    ({"person": "he/she", "p": 3, "num": "sg", "tense": "past"}, "he/she was chosen"),
                    (dict(we, tense="past", aspect="perfect"), "we had been chosen"), ({"form": "infinitive"}, "to be chosen")):
        t.eq(glossphrase.verb("en", "be chosen", f, True), want, str(f))
