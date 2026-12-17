# SPDX-License-Identifier: GPL-3.0-or-later
"""The owner's sentence and its kin, for the compound in a tapped word's cloud (a0.8.5, TODOs/PROMPT-a0.8.5-words-
compound-gloss.md; docs/words.md "A compound in a sentence"): a Persian corpus and dictionary the REAL builder makes a
practice pack of (tests/words_cgloss_harness.py, tests/test_words_cgloss.py).

    «من سه ساعت پیش با شما تماس گرفتم.»  "I called you three hours ago."   پیش's card; تماس گرفتن stands in it

- تماس گرفتن ("to call, to contact") is a word of the pack, with a `compound` row for each piece in that sentence;
- the dictionary holds اندازه گرفتن ("to measure") with a BARE conjugation cell: گرفتم alone is a form row of it
  ("first-person indicative past singular"), as 39 of the 927 two-word verbs of the owner's dict/fa.db have one;
- فکر کردن ("to think") stands as فکر می کنم, its second piece written as two words (می کنم), and as فکر می‌کنم with
  the zero-width non-joiner;
- a sentence holds تماس گرفتن twice, and one holds two compounds;
- in REFUSED the translation does not carry the compound ("got in touch"): the pack has no row for it there.
"""

FA = "fa"
GLOSS = "en"
CARD = "پیش"
OWNER = "من سه ساعت پیش با شما تماس گرفتم."
OWNER_EN = "I called you three hours ago."
SPACED = "فکر می کنم او با شما تماس گرفت."                    # two compounds; می کنم a piece in two words
ZWNJ = "فکر می‌کنم شما سه ساعت پیش آنجا بودید."                # فکر می‌کنم with the non-joiner
TWICE = "او دو ساعت پیش با ما تماس گرفت و با شما هم تماس گرفت."   # the same compound twice
REFUSED = "من دو ساعت پیش با او تماس گرفتم."                       # "got in touch": the compound not carried
OWN = "دیروز با مادرم تماس گرفتم."                                   # a sentence of one's own (not in the pack)

ROWS = [
    (OWNER, OWNER_EN),
    (SPACED, "I think he called you."),
    (ZWNJ, "I think you were there three hours ago."),
    (TWICE, "He called us two hours ago and he called you too."),
    (REFUSED, "Two hours ago I got in touch with him."),
    # تماس گرفتن's own sentences, so that it is a word of the pack
    ("او دیروز با من تماس گرفت.", "He called me yesterday."),
    ("ما امروز با شما تماس گرفتیم.", "We called you today."),
    ("شما دیروز با او تماس گرفتید.", "You called him yesterday."),
    ("من امروز با ما تماس گرفتم.", "I called us today."),
    # فکر کردن's
    ("من فکر می کنم که او آنجا بود.", "I think that he was there."),
    ("او دیروز فکر کرد که ما آنجا بودیم.", "He thought yesterday that we were there."),
    ("ما فکر کردیم که شما آنجا بودید.", "We thought that you were there."),
    # گرفتن alone and تماس alone
    ("من دیروز آن را از او گرفتم.", "I took it from him yesterday."),
    ("او امروز آن را از ما گرفت.", "He took it from us today."),
    ("ما آن را از شما گرفتیم.", "We took it from you."),
    ("این تماس خیلی کوتاه بود.", "This call was very short."),
    ("آن تماس دیروز بود.", "That call was yesterday."),
    # پیش's and the common words'
    ("من دو ساعت پیش آنجا بودم.", "I was there two hours ago."),
    ("او سه روز پیش آنجا بود.", "He was there three days ago."),
    ("ما دیروز آنجا بودیم.", "We were there yesterday."),
    ("شما امروز آنجا بودید.", "You were there today."),
    ("من امروز خیلی خسته بودم.", "I was very tired today."),
    ("او دیروز خیلی خسته بود.", "He was very tired yesterday."),
    ("ما سه ساعت آنجا بودیم.", "We were there three hours."),
    ("شما دو روز آنجا بودید.", "You were there two days."),
]

# (id, headword, pos, senses, [forms]); the bare cell is added by note in `notes`
ENTRIES = [
    (100, "من", "pron", "I", ["مرا"]), (101, "شما", "pron", "you", []), (102, "او", "pron", "he, she", []),
    (103, "ما", "pron", "we", []), (104, "با", "prep", "with", []), (105, "سه", "num", "three", []),
    (106, "دو", "num", "two", []), (107, "ساعت", "noun", "hour\nclock", []), (108, "دیروز", "adv", "yesterday", []),
    (109, "امروز", "adv", "today", []), (110, "که", "conj", "that", []), (111, "را", "postp", "(marks the object)", []),
    (112, "پیش", "adv", "ago\nbefore", []), (113, "آنجا", "adv", "there", []), (114, "بودن", "verb", "to be",
                                                                              ["بود", "بودم", "بودیم", "بودید"]),
    (115, "روز", "noun", "day", []), (116, "خیلی", "adv", "very", []), (117, "خسته", "adj", "tired", []),
    (118, "آن", "pron", "that, it", []), (119, "از", "prep", "from", []), (120, "این", "det", "this", []),
    (121, "کوتاه", "adj", "short", []), (122, "و", "conj", "and", []), (123, "هم", "adv", "also, too", []),
    (124, "مادر", "noun", "mother", ["مادرم"]),
    (130, "گرفتن", "verb", "to take\nto hold\nto catch", ["گرفتم", "گرفت", "گرفتیم", "گرفتید"]),
    (131, "تماس", "noun", "call\ncontact", []),
    (132, "تماس گرفتن", "verb", "to call\nto contact", ["تماس گرفتم", "تماس گرفت", "تماس گرفتیم", "تماس گرفتید"]),
    (133, "اندازه", "noun", "size\nmeasure", []),
    (134, "اندازه گرفتن", "verb", "to measure", ["اندازه گرفتم", "اندازه گرفت"]),
    (135, "کردن", "verb", "to do\nto make", ["می‌کنم", "کرد", "کردم", "کردیم"]),
    (136, "فکر", "noun", "thought", []),
    (137, "فکر کردن", "verb", "to think", ["فکر می‌کنم", "فکر کرد", "فکر کردم", "فکر کردیم"]),
]

# the conjugation table's cell that lost its first word: گرفتم alone, a row of اندازه گرفتن
BARE_CELLS = [("گرفتم", 134, "first-person indicative past singular")]


def dictionary(path):
    """dict/fa.db of the fixture, with the bare cell."""
    import sqlite3
    from test_wordpack import make_dict
    make_dict(path, ENTRIES)
    d = sqlite3.connect(path)
    for form, eid, note in BARE_CELLS:
        d.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (form, eid, note))
    d.commit()
    d.close()
