# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixtures of a compound standing in another word's sentence, one language at a time (a0.8.4, D;
tests/test_words_compound_sentence.py).  Each language has a few common words, a compound of two pieces (a light verb
and a noun, or a separable verb), the pieces alone, and the sentence the compound stands in for another word's card:

    COMMON   [(headword, pos, gloss, [forms])]: words in every sentence, the commonest (level 1)
    VERB     the verb piece: (headword, pos, gloss, [forms])
    NOUN     the other piece, rarer: (headword, pos, gloss, [forms])
    COMPOUND the compound: (headword, gloss, [its forms as the dictionary writes them, each its pieces with a space])
    CARD     the common word whose sentence holds the compound
    TARGET   (the sentence, its translation): CARD's, with the compound in it and nothing else harder than CARD
    WITH     more sentences of the compound (its own card's): [(src, dst)]
    ALONE    sentences of the verb piece alone: [(src, dst)]
    FILLER   sentences of common words only: [(src, dst)]
    GLOSS    the pair's gloss language

A pack of one of them is built by `build(tree, name)` from tests/test_wordpack.py's Tree, its first band cut so that the
noun piece is the one word harder than CARD in TARGET (`edge`).
"""
import itertools

FIXTURES = {
    "fa": {
        "GLOSS": "en",
        "COMMON": [("من", "pron", "I", []), ("او", "pron", "he, she", []), ("ما", "pron", "we", []),
                   ("دیروز", "adv", "yesterday", []), ("امروز", "adv", "today", []), ("آن", "pron", "that, it", []),
                   ("را", "postp", "(marks the direct object)", []), ("برای", "prep", "for", []),
                   ("خیلی", "adv", "very", []), ("زود", "adv", "early", []), ("هم", "adv", "also", [])],
        "VERB": ("دادن", "verb", "to give", ["دادم", "داد", "دادیم", "دادند"]),
        "NOUN": ("سفارش", "noun", "order, request", []),
        "COMPOUND": ("سفارش دادن", "to order (food, goods)", ["سفارش دادم", "سفارش داد", "سفارش دادیم",
                                                               "سفارش دادند"]),
        "CARD": "دیروز",
        "TARGET": ("من دیروز آن را برای او سفارش دادم.", "Yesterday I ordered it for him."),
        "WITH": [("ما امروز خیلی زود آن را سفارش دادیم.", "Today we ordered it very early."),
                 ("او دیروز هم برای من آن را سفارش داد.", "Yesterday he also ordered it for me."),
                 ("من امروز هم آن را برای ما سفارش دادم.", "Today I also ordered it for us.")],
        "ALONE": [("من دیروز آن را به او دادم.", "Yesterday I gave it to him."),
                  ("او امروز آن را به من داد.", "Today he gave it to me."),
                  ("ما دیروز آن را خیلی زود دادیم.", "Yesterday we gave it very early.")],
    },
    "tr": {
        "GLOSS": "en",
        "COMMON": [("ben", "pron", "I", []), ("o", "pron", "he, she, it", ["ona", "onu"]), ("biz", "pron", "we", []),
                   ("dün", "adv", "yesterday", []), ("bugün", "adv", "today", []), ("çok", "adv", "very, much", []),
                   ("erken", "adv", "early", []), ("de", "conj", "also, too", []), ("için", "postp", "for", [])],
        "VERB": ("etmek", "verb", "to do, to make", ["ettim", "etti", "ettik", "ettiler"]),
        "NOUN": ("yardım", "noun", "help", []),
        "COMPOUND": ("yardım etmek", "to help", ["yardım ettim", "yardım etti", "yardım ettik", "yardım ettiler"]),
        "CARD": "dün",
        "TARGET": ("Ben dün ona çok erken yardım ettim.", "Yesterday I helped him very early."),
        "WITH": [("Biz bugün de ona yardım ettik.", "Today we also helped him."),
                 ("O dün de bizim için yardım etti.", "Yesterday he also helped for us."),
                 ("Ben bugün çok erken ona yardım ettim.", "Today I helped him very early.")],
        "ALONE": [("Ben dün ona çok dua ettim.", "Yesterday I prayed for him a lot."),
                  ("O bugün de çok dua etti.", "Today he also prayed a lot."),
                  ("Biz dün çok erken dua ettik.", "Yesterday we prayed very early.")],
        "EXTRA": [("dua", "noun", "prayer", [])],
    },
    "de": {
        "GLOSS": "en",
        "COMMON": [("ich", "pron", "I", []), ("er", "pron", "he", []), ("wir", "pron", "we", []),
                   ("heute", "adv", "today", []), ("morgen", "adv", "tomorrow", []), ("sehr", "adv", "very", []),
                   ("früh", "adv", "early", []), ("auch", "adv", "also", []), ("dich", "pron", "you", []),
                   ("mich", "pron", "me", []), ("uns", "pron", "us", [])],
        # the separable verb's rarer piece is the verb (rufe), its common one the particle (an, also "of": denken an)
        "VERB": ("an", "prep", "at, on, of", []),
        "NOUN": ("rufen", "verb", "to call, to shout", ["rufe", "ruft", "rufen"]),
        "COMPOUND": ("anrufen", "to call (on the telephone)", ["rufe an", "ruft an", "rufen an"]),
        "CARD": "morgen",
        "TARGET": ("Ich rufe dich morgen sehr früh an.", "I will call you very early tomorrow."),
        "WITH": [("Er ruft mich heute auch an.", "He also calls me today."),
                 ("Wir rufen dich heute sehr früh an.", "We call you very early today."),
                 ("Ich rufe uns morgen auch an.", "I call us tomorrow too.")],
        "ALONE": [("Ich denke heute auch an dich.", "Today I also think of you."),
                  ("Er denkt morgen auch an mich.", "Tomorrow he also thinks of me."),
                  ("Wir denken heute sehr früh an uns.", "Today we think of us very early.")],
        "EXTRA": [("denken", "verb", "to think", ["denke", "denkt", "denken"])],
        "SEPARABLE": True,
    },
    "en": {
        "GLOSS": "it",
        "COMMON": [("I", "pron", "io", []), ("he", "pron", "lui", []), ("we", "pron", "noi", []),
                   ("never", "adv", "mai", []), ("today", "adv", "oggi", []), ("really", "adv", "davvero", []),
                   ("will", "verb", "volere", []), ("it", "pron", "esso", []), ("my", "det", "mio", []),
                   ("job", "noun", "lavoro", [])],
        "VERB": ("give", "verb", "dare", ["gives", "gave", "given"]),
        "NOUN": ("up", "adv", "su", []),
        "COMPOUND": ("give up", "rinunciare\nsmettere", ["gives up", "gave up", "given up"]),
        "CARD": "today",
        "TARGET": ("I will really give up my job today.", "Oggi rinuncerò davvero al mio lavoro."),
        "WITH": [("He will never give up my job today.", "Lui non rinuncerà mai al mio lavoro oggi."),
                 ("We really gave up my job today.", "Oggi abbiamo davvero rinunciato al mio lavoro."),
                 ("I will never give up my job.", "Non rinuncerò mai al mio lavoro.")],
        "ALONE": [("I will really give it to my job today.", "Oggi lo darò davvero al mio lavoro."),
                  ("He gave it to my job today.", "Oggi lo ha dato al mio lavoro."),
                  ("We will never give it to my job.", "Non lo daremo mai al mio lavoro.")],
        "SENSES": "it",
    },
    "hi": {
        "GLOSS": "en",
        "COMMON": [("मैं", "pron", "I", ["मैंने"]), ("वह", "pron", "he, she", ["उसकी", "उसने"]),
                   ("हम", "pron", "we", ["हमने"]), ("कल", "adv", "yesterday", []), ("आज", "adv", "today", []),
                   ("बहुत", "adv", "very", []), ("जल्दी", "adv", "early", []), ("भी", "particle", "also", []),
                   ("ने", "postp", "(marks the agent)", [])],
        "VERB": ("करना", "verb", "to do", ["की", "किया", "किए"]),
        "NOUN": ("मदद", "noun", "help", []),
        "COMPOUND": ("मदद करना", "to help", ["मदद की", "मदद किया", "मदद किए"]),
        "CARD": "कल",
        "TARGET": ("मैंने कल बहुत जल्दी उसकी मदद की।", "Yesterday I helped him very early."),
        "WITH": [("हमने आज भी उसकी मदद की।", "Today we also helped him."),
                 ("उसने कल भी बहुत मदद की।", "Yesterday he also helped a lot."),
                 ("मैंने आज बहुत जल्दी मदद की।", "Today I helped very early.")],
        "ALONE": [("मैंने कल बहुत जल्दी काम किया।", "Yesterday I did the work very early."),
                  ("उसने आज भी काम किया।", "Today he also did the work."),
                  ("हमने कल बहुत काम किया।", "Yesterday we did a lot of work.")],
        "EXTRA": [("काम", "noun", "work", [])],
    },
    "it": {
        "GLOSS": "en",
        "COMMON": [("io", "pron", "I", []), ("lui", "pron", "he", []), ("noi", "pron", "we", []),
                   ("oggi", "adv", "today", []), ("ieri", "adv", "yesterday", []), ("molto", "adv", "very", []),
                   ("presto", "adv", "early", []), ("anche", "adv", "also", []), ("con", "prep", "with", []),
                   ("ci", "pron", "us", [])],
        "VERB": ("fare", "verb", "to do, to make", ["faccio", "fa", "facciamo", "fatto", "ho", "ha", "abbiamo"]),
        "NOUN": ("colazione", "noun", "breakfast", []),
        "COMPOUND": ("fare colazione", "to have breakfast", ["faccio colazione", "fa colazione",
                                                             "facciamo colazione"]),
        "CARD": "oggi",
        "TARGET": ("Io oggi faccio colazione molto presto con lui.", "Today I have breakfast very early with him."),
        "WITH": [("Noi ieri facciamo colazione anche con lui.", "Yesterday we have breakfast with him too."),
                 ("Lui oggi fa colazione molto presto con noi.", "Today he has breakfast very early with us."),
                 ("Io ieri faccio colazione anche con noi.", "Yesterday I have breakfast with us too.")],
        "ALONE": [("Io oggi faccio molto anche con lui.", "Today I do a lot with him too."),
                  ("Lui ieri fa molto con noi.", "Yesterday he does a lot with us."),
                  ("Noi oggi facciamo molto presto anche con lui.", "Today we do a lot early with him too.")],
    },
}


def fillers(fx, n=14):
    """Sentences of the common words only, each with an English (or Italian) translation made of their glosses."""
    words = [(h, g.split(",")[0].split("(")[0].strip() or h) for h, _p, g, _f in fx["COMMON"]]
    out = []
    for combo in itertools.islice(itertools.combinations(words, 6), n):
        out.append((" ".join(h for h, _g in combo) + ".", " ".join(g for _h, g in combo) + "."))
    return out


def rows(fx):
    return [fx["TARGET"]] + fx["WITH"] + fx["ALONE"] + fillers(fx)


def entries(fx):
    out, eid = [], 100
    for h, pos, g, forms in fx["COMMON"] + fx.get("EXTRA", []):
        out.append((eid, h, pos, g, forms))
        eid += 1
    h, pos, g, forms = fx["VERB"]
    out.append((eid, h, pos, g, forms))
    h, pos, g, forms = fx["NOUN"]
    out.append((eid + 1, h, pos, g, forms))
    h, g, forms = fx["COMPOUND"]
    out.append((eid + 2, h, "verb", g, forms))
    return out
