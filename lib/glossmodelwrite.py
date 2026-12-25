# SPDX-License-Identifier: GPL-3.0-or-later
"""The writing model: any GGUF file, in the llama.cpp runtime Parseh already has, asked four questions.

    pick    which of these options is meant here          -> an index
    order   these options, the likeliest first            -> a permutation
    smooth  this phrase made natural, adding no meaning   -> one of smoothings(phrase)
    write   the gloss of a chunk the translation did not answer -> a short phrase (a0.8.7, L5)

The first three never write: every answer is one of the candidates it was given, each weighed by the probability the
model gives its words after a fixed question (lib/glossmodelwriteworker.py).  A smoothing's candidates are made here
by rule and differ from the phrase only by small words and by the order of its words, so no word of meaning can be
added; the caller's check (docs/glossing.md "The models") still compares the meanings.  `write` is the one question
it writes for, under a llama.cpp grammar (write_grammar: one short line of the learner's letters), in the file's own
chat format with one worked example (write_question); the caller keeps the answer only where every word of meaning
in it is one the sources give (glossmodel.write_check).

Three sizes are offered by name (SIZES), and a file of the person's own is taken (lib/lmgguf.py inspects it).
What a model may do is what it EARNED on this computer (lib/glossmodelearn.py), per language.
"""
import itertools
import re
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

WORKER = os.path.join(HERE, "glossmodelwriteworker.py")
LOAD_SECONDS = 300
CALL_SECONDS = 120
# A MEASURING RUN'S DEADLINE: PARSEH_WRITE_SECONDS lengthens one write question's (a loaded computer -- several runs
# with the model up -- can pass 120 s on one question, and the gloss was lost before any check); the product keeps 120


def write_seconds():
    try:
        v = float(os.environ.get("PARSEH_WRITE_SECONDS") or 0)
    except ValueError:
        v = 0
    return v if v > 0 else CALL_SECONDS
CONTEXT = 1024
SEQUENCES = 65             # the question and 64 candidates side by side in one cache (glossmodelwriteworker)
BATCH_TOKENS = 512

# THE THREE SIZES (chosen 2026-12-22 by trying open models on this processor; TODOs/IMPLEMENTED-a0.8.7-models.md has
# the trial).  Each pinned by repository, revision, file, size and SHA-256; each under a licence that does not
# restrict use.
SIZES = {
    "small": {
        "name": "Qwen3 0.6B", "repo": "Qwen/Qwen3-0.6B-GGUF", "revision": "23749fefcc72300e3a2ad315e1317431b06b590a",
        "file": "Qwen3-0.6B-Q8_0.gguf", "size": 639446688,
        "sha256": "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031",
        "licence": "Apache-2.0", "licence_url": "https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/blob/main/LICENSE",
        "credit": "Qwen3 0.6B by the Qwen team, Alibaba Cloud (\u201cCopyright 2024 Alibaba Cloud\u201d), in the GGUF "
                  "file its authors publish, 8 bits, under the Apache License 2.0, from Hugging Face",
        "recommended": True,
        "meanings": None,
        "note": "In Parseh's own review of real glosses it was as good as medium and large in every "
                "language, at about half and a quarter of their time. Where a part of a sentence has no gloss "
                "from the translation, what it writes is worse than the gloss Parseh makes word by word in most languages "
                "reviewed, so it writes there only where it earned that on this computer.",
    },
    "medium": {
        "name": "Qwen3 1.7B", "repo": "unsloth/Qwen3-1.7B-GGUF", "revision": "d7f544eead698dbd1f15126ef60b45a1e1933222",
        "file": "Qwen3-1.7B-Q6_K.gguf", "size": 1417755200,
        "sha256": "6a9cadec4883df6f3efcf337103479dcc6a3efa9f5f8cc64a904dba57808207a",
        "licence": "Apache-2.0", "licence_url": "https://huggingface.co/Qwen/Qwen3-1.7B/blob/main/LICENSE",
        "credit": "Qwen3 1.7B by the Qwen team, Alibaba Cloud (\u201cCopyright 2024 Alibaba Cloud\u201d), made a GGUF "
                  "file of 6 bits by Unsloth, under the Apache License 2.0, from Hugging Face",
        "meanings": None,               # four as equals: "confirmed" lost here (better 2 / worse 7.5 / same 3.5 of 13)
        "note": "It was not better than small in Parseh's own review of real glosses, only slower: about twice its "
                "time. What it writes for a part of a sentence with no gloss from the translation is better than the "
                "word-by-word gloss in some languages only.",
    },
    "large": {
        "name": "Phi-4-mini", "repo": "unsloth/Phi-4-mini-instruct-GGUF",
        "revision": "78eb92a46fc37e6b524df991ed9aca9bc6aa7b80",
        "file": "Phi-4-mini-instruct-Q4_K_M.gguf", "size": 2491874272,
        "sha256": "88c00229914083cd112853aab84ed51b87bdf6b9ce42f532d8c85c7c63b1730a",
        "licence": "MIT", "licence_url": "https://huggingface.co/microsoft/Phi-4-mini-instruct/blob/main/LICENSE",
        "credit": "Phi-4-mini-instruct by Microsoft (\u201cCopyright (c) Microsoft Corporation\u201d), made a GGUF "
                  "file of 4 bits by Unsloth, under the MIT License, from Hugging Face",
        "meanings": "confirmed",        # WRITE_MEANINGS for this model (better 5 / worse 1 / same 4 of 10 changed)
        "note": "It was not better than small in Parseh's own review of real glosses, only slower: about four times "
                "its time. But what it writes for a part of a sentence with no gloss from the translation is better "
                "than the word-by-word gloss in every language reviewed.",
    },
}

# THE VERDICTS EARNED BY THE MAKERS (a0.8.7): what each size's model earned for writing a chunk's gloss on the makers'
# computer, for a pair THIS computer has not earned (glossmodel.write_entry): (source, learner's language, "write"
# passed, kept of 30, "write_alone" passed, kept of 30, the question asked).  Every pair the makers could ask, but
# English as the text (it waits for a reading of real glosses).  A job earned here always wins over the pin's.
PIN_WRITE_ON = ("the makers' computer, not this computer, on 2026-12-23: for each pair 30 questions with the "
                "translator's translation (\"write\") and 30 without one (\"write_alone\"), chunks of sentences people "
                "translated drawn at random from at most 4,000 rows of the pair's corpus (Tatoeba and the collections "
                "Settings \u2192 Reading help fetches), the translation by the translator Parseh chose there (quickmt "
                "or NLLB), each gloss judged by the check and by the light sentence model "
                "(multilingual MPNet) against the people's translation of the chunk; the faithful question into English")


def _pinned(rows):
    out = {}
    for code, gloss, w_ok, w_kept, a_ok, a_kept, ask in rows:
        out.setdefault(gloss, {"sources": {}})["sources"][code] = {
            "write": {"ok": w_ok, "n": 30, "kept": w_kept}, "write_alone": {"ok": a_ok, "n": 30, "kept": a_kept},
            "ask": ask}
    return out


SIZES["large"]["earned_write"] = _pinned([
    ("ar", "en", True, 29, True, 20, "write"),
    ("ca", "en", True, 29, True, 27, "write"),
    ("de", "en", True, 30, True, 24, "write"),
    ("es", "en", True, 30, True, 27, "write"),
    ("fa", "en", True, 29, True, 27, "write"),
    ("fr", "en", True, 30, True, 26, "write"),
    ("hi", "en", True, 29, False, 29, "write"),
    ("it", "en", True, 30, True, 26, "write"),
    ("ja", "en", True, 29, True, 21, "write"),
    ("tr", "en", True, 29, True, 24, "write"),
    ("zh", "en", True, 30, True, 18, "write"),
    ("fa", "it", True, 29, True, 27, "write"),
])
SIZES["medium"]["earned_write"] = _pinned([
    ("ar", "en", True, 27, True, 25, "write"),
    ("ca", "en", True, 21, True, 24, "write"),
    ("de", "en", True, 13, True, 27, "write_alone"),
    ("es", "en", True, 23, True, 25, "write"),
    ("fa", "en", True, 27, True, 26, "write"),
    ("fr", "en", True, 18, True, 25, "write_alone"),
    ("hi", "en", True, 28, True, 27, "write"),
    ("it", "en", True, 25, True, 27, "write"),
    ("ja", "en", True, 30, True, 28, "write"),
    ("tr", "en", True, 26, True, 22, "write"),
    ("zh", "en", True, 30, True, 23, "write"),
    ("fa", "it", True, 24, True, 24, "write"),
])
# small: none under today's question (its record was earned before the faithful question into English)
for _size in ("large", "medium"):
    SIZES[_size]["earned_write_on"] = PIN_WRITE_ON


# ------------------------------------------------------------------ the questions

LANGUAGE_NAMES = {"en": "English", "it": "Italian", "fr": "French", "de": "German", "es": "Spanish", "fa": "Persian",
                  "tr": "Turkish", "ar": "Arabic", "hi": "Hindi", "ja": "Japanese", "zh": "Chinese", "ca": "Catalan"}


def name_of(code):
    code = str(code or "").split(".")[0]
    if code in LANGUAGE_NAMES:
        return LANGUAGE_NAMES[code]
    try:
        import languages
        return languages.get_or_default(code).name
    except Exception:
        return code


def pick_question(code, gloss, sentence, span, options):
    """(prefix, base, [option text]) -- the question every pick and order is asked as, and the same question
    without the sentence (`base`), which the trial used to weigh each option's likelihood of its own (PMI); the
    Writer no longer asks it."""
    word = sentence[span[0]:span[1]]
    lang, glang = name_of(code), name_of(gloss)
    prefix = ("%s sentence: %s\nIn this sentence, the %s word \u201c%s\u201d means, in %s: \u201c"
              % (lang, sentence.strip(), lang, word, glang))
    base = "The %s word \u201c%s\u201d means, in %s: \u201c" % (lang, word, glang)
    texts = [str(o.get("equivalent") or "").strip() + "\u201d" for o in options]
    return prefix, base, texts


def smooth_question(gloss):
    return "A natural %s phrase: \u201c" % name_of(gloss)


# the small words a smoothing may add or take away, per learner's language: they carry no meaning of their own.  Never
# a word that is also a pronoun: Italian "la" in "Tom la seguirà" is "her", French "le"/"la", Spanish "la" and
# Catalan "el"/"la" likewise, so adding or dropping one could add or take away a meaning
# Persian را marks the object; Turkish "bir" is the article "a"; Hindi को and ने mark a case,
# Arabic أن is "that" before a verb, like English "to".  Arabic's article is a part of its word, not a word.
SMALL = {"en": ("the", "a", "to"), "it": ("il", "di"), "fr": ("de", "du"), "de": ("der", "die", "zu"),
         "es": ("el", "de"), "ca": ("de",), "fa": ("\u0631\u0627",), "tr": ("bir",),
         "hi": ("\u0915\u094b", "\u0928\u0947"), "ar": ("\u0623\u0646",)}
# the learner's languages smoothing is never asked for, and why
NO_SMOOTHING = {
    "ja": "Japanese writes no spaces: a phrase's words are not known to the job, and a candidate would put spaces "
          "between them.",
    "zh": "Chinese writes no spaces: a phrase's words are not known to the job, and a candidate would put spaces "
          "between them.",
}
MAX_SMOOTHINGS = 400       # candidates weighed for one phrase at most, every round together
SMOOTH_ROUNDS = 3          # moves in a row: 97-100 % of composed phrases are three moves or fewer from the person's
SMOOTH_BEAM = 2            # the best so far whose moves are weighed in the next round
LONGEST_MOVE = 3           # a run of up to this many words is moved at once (a noun with its article and adjective)
SMALL_MARGIN = 4.0         # nats by which a small word added or taken away must beat the best order of the phrase's
                           # own words: a shorter phrase is likelier by its length alone.  Composed phrases never need
                           # one, and from 4 on they come back as often as with none (the margin swept on the small
                           # model); an article really missing is still put back


def reorderings(words):
    """The phrase and its near orders: any order of up to four words, else one neighbour swapped."""
    out = [" ".join(words)]
    if 2 <= len(words) <= 4:
        out += [" ".join(p) for p in itertools.permutations(words)]
    else:
        for i in range(len(words) - 1):
            w = list(words)
            w[i], w[i + 1] = w[i + 1], w[i]
            out.append(" ".join(w))
    return list(dict.fromkeys(out))


def small_changes(words, gloss):
    """The phrase with one small word of the learner's language (SMALL) taken away or added."""
    small = SMALL.get(str(gloss).split(".")[0], ())
    out = [" ".join(words[:i] + words[i + 1:]) for i, w in enumerate(words) if w.lower() in small]
    out += [" ".join(words[:i] + [t] + words[i:]) for i in range(len(words) + 1) for t in small]
    return [t for t in dict.fromkeys(out) if t and t != " ".join(words)]


def smoothings(phrase, gloss):
    """The candidates a phrase may be smoothed into, the phrase itself first: its words in another order (any order
    of up to four words, else one neighbour swapped), one small word added or taken away.  Never a word of meaning
    added: every word of a candidate is the phrase's, or one of SMALL."""
    words = phrase.split()
    small = SMALL.get(str(gloss).split(".")[0], ())
    out = [" ".join(words)]

    def put(ws):
        t = " ".join(ws)
        if t and t not in out:
            out.append(t)
    if 2 <= len(words) <= 4:
        for p in itertools.permutations(words):
            put(p)
    else:
        for i in range(len(words) - 1):
            w = list(words)
            w[i], w[i + 1] = w[i + 1], w[i]
            put(w)
    for i, w in enumerate(words):
        if w.lower() in small:
            put(words[:i] + words[i + 1:])
    for i in range(len(words) + 1):
        for s in small:
            put(words[:i] + [s] + words[i:])
    return out[:MAX_SMOOTHINGS]


def moves(words, longest=LONGEST_MOVE):
    """Every phrase one move away: a run of 1..`longest` words taken out and put in another place (the verb to its
    place, a preposition before its noun, a noun group after its verb).  Same words, so never a meaning added."""
    words = tuple(words)
    n, out = len(words), []
    seen = {words}
    for size in range(1, min(longest, n - 1) + 1):
        for i in range(n - size + 1):
            run, rest = words[i:i + size], words[:i] + words[i + size:]
            for j in range(len(rest) + 1):
                t = rest[:j] + run + rest[j:]
                if t not in seen:
                    seen.add(t)
                    out.append(t)
    return out



# ------------------------------------------------------------------ writing a chunk's gloss (a0.8.7, L5)
#
# The one question the model WRITES for: a chunk the translation did not answer, whose gloss would otherwise be
# composed word by word.  It is given the sentence, its translation where a translator ran, the chunk, and each unit's
# meanings with its form's name, and it writes under a grammar (llama.cpp's GBNF, grammars/README.md) that keeps the
# answer one short line of the learner's letters.  The caller keeps it only where every word of meaning in it is one
# the sources give (glossmodel.write_check).

# the letters of a learner's language a written gloss may use; another language: any letter but a space or a quote
WRITE_LETTERS = {"en": "A-Za-z", "it": "A-Za-z\u00c0\u00c8\u00c9\u00cc\u00d2\u00d9\u00e0\u00e8\u00e9\u00ec\u00ed"
                 "\u00f2\u00f3\u00f9\u00fa", "fr": "A-Za-z\u00c0\u00c2\u00c7\u00c8\u00c9\u00ca\u00cb\u00ce\u00cf"
                 "\u00d4\u00d9\u00db\u00e0\u00e2\u00e7\u00e8\u00e9\u00ea\u00eb\u00ee\u00ef\u00f4\u00f9\u00fb\u0153",
                 "de": "A-Za-z\u00c4\u00d6\u00dc\u00e4\u00f6\u00fc\u00df",
                 "es": "A-Za-z\u00c1\u00c9\u00cd\u00d1\u00d3\u00da\u00dc\u00e1\u00e9\u00ed\u00f1\u00f3\u00fa\u00fc",
                 "ca": "A-Za-z\u00c0\u00c7\u00c8\u00c9\u00cd\u00cf\u00d2\u00d3\u00da\u00dc\u00e0\u00e7\u00e8\u00e9"
                       "\u00ed\u00ef\u00f2\u00f3\u00fa\u00fc",
                 # the learner's languages of other scripts (eval-c: into Persian and Hindi the model wrote English
                 # back half the time, the generic grammar letting it): their own letters only
                 "tr": "A-Za-z\u00c7\u00d6\u00dc\u00e7\u00f6\u00fc\u011e\u011f\u0130\u0131\u015e\u015f\u00c2\u00e2"
                       "\u00ce\u00ee\u00db\u00fb",
                 "fa": "\u0621-\u064a\u067e\u0686\u0698\u06a9\u06af\u06c0\u06cc\u064b-\u0652\u0654\u0670",
                 "ar": "\u0621-\u064a\u064b-\u0652\u0654\u0670\u0671",
                 "hi": "\u0900-\u0963\u0971-\u097f",
                 "ja": "\u3041-\u3096\u30a1-\u30fa\u30fc\u3005\u4e00-\u9fff",
                 "zh": "\u4e00-\u9fff\u3400-\u4dbf"}
# what may stand INSIDE a word beside the letters, never first: Persian's half space (خانه‌اش)
WRITE_INNER = {"fa": "\u200c"}
WRITE_MOST_WORDS = 10      # a chunk's gloss is a few words: never more than this
WRITE_CLOSE = "\u201d"


def write_words(units):
    """The most words a written gloss of these units may have: three a unit and two more, at most WRITE_MOST_WORDS."""
    return max(2, min(WRITE_MOST_WORDS, 3 * len(units or ()) + 2))


def write_grammar(gloss, most_words):
    """The GBNF grammar of a written gloss: one to `most_words` words of the learner's letters (an apostrophe, a
    hyphen, a slash inside), a comma after a word at most, ended by the closing quote."""
    g = str(gloss or "").split(".")[0]
    letters = WRITE_LETTERS.get(g)
    if letters:
        word = "[%s] [%s%s'\u2019/\\x2D]{0,23}" % (letters, letters, WRITE_INNER.get(g, ""))
    else:
        word = '[^ \\x0A\\x0D"\u201c\u201d,.] [^ \\x0A\\x0D"\u201c\u201d,.]{0,23}'
    return ('root ::= word ("," ? " " word){0,%d} "%s"\nword ::= %s\n'
            % (max(0, int(most_words) - 1), WRITE_CLOSE, word))


# The faithful form of the question (a0.8.7, as measured on 2026-12-23, large, with the translation, two readers on the
# glosses that changed): a unit's meanings as equals ("one of: other / any more / else", the one this sentence means
# taken, "which need not be the first listed"), every word of the part said and each verb in the tense its form names,
# and a worked example whose word's first meaning is not the one meant and whose verb is in the past perfect.  Right
# went 8 -> 15.5 of 36 changed fa-en glosses, 4 -> 10 of 17 it-en, tr-en level (6 -> 6 of 23); the check kept as
# many.  Measured into English only: a gloss in another language keeps the question it was measured with.  (Naming
# the parts before and after, and saying the gloss holds this part's words alone, was measured too and made the model
# take the neighbours' words: fa-en right 11.5 -> 6.5 of 32, it-en 7 -> 1 of 16.  Dropped.)
WRITE_FAITHFUL = ("en",)


def _faithful(gloss):
    return str(gloss or "").split(".")[0] in WRITE_FAITHFUL


def _unit_line(u, equals=False):
    meanings = [str(m).strip() for m in (u.get("meanings") or ()) if str(m).strip()]
    form = str(u.get("form") or "").strip()
    if u.get("pieces_said") is not None:    # a join no dictionary lists (WRITE_JOINED)
        said = "an expression no dictionary lists, its pieces %s" % " + ".join(u["pieces_said"])
    elif not meanings:
        said = "(no meaning known)"
    elif equals and len(meanings) > 1:
        said = "one of: " + " / ".join(meanings[:4])
    else:
        said = "; ".join(meanings[:4])
    line = "- \u201c%s\u201d: %s" % (str(u.get("text") or u.get("lemma") or "").strip(), said)
    return line + (" \u2014 form: %s" % form if form else "")


def _ask_text(lang, glang, sentence, translation, chunk, units, equals=False):
    lines = ["%s sentence: %s" % (lang, " ".join(str(sentence or "").split()))]
    if translation and str(translation).strip():
        lines.append("%s translation: %s" % (glang, " ".join(str(translation).split())))
    lines.append("The part: %s" % " ".join(str(chunk).split()))
    lines.append("Its words, with their meanings in %s:" % glang)
    lines += [_unit_line(u, equals) for u in units or ()]
    return "\n".join(lines)


# how many of a unit's meanings the write question lists, the chooser's first first (None: as many as it is given, up
# to four).  1: the chooser's own meaning alone, and the faithful question then says nothing of several meanings.
# "confirmed": a unit core confirmed (write_units' "confirmed") with its meaning alone, the others as they are.
# FROM_RECORD (the default): the value the writing model's record states ("meanings", from its size's pin:
# "confirmed" for large, None for medium; glossmodel.write_meanings).  Any other value set here wins, for measuring
FROM_RECORD = "record"
WRITE_MEANINGS = FROM_RECORD


# WRITE_JOINED (off): the chunk's CONSECUTIVE pieces of one join no dictionary lists (core's w["joined"], fa-en 119
# «دست کردم», دست "hand" + کردن "to do") named as one unit in the write question, as the sentence writes it, with its
# pieces' first meanings and the last piece's form, no meaning listed for the whole.  A piece alone in its chunk is
# listed as itself; the check, the grammar and the words allowed are those of the pieces, as before
WRITE_JOINED = False


def _joined(units, sentence):
    out, i = [], 0
    units = list(units or ())
    while i < len(units):
        u, j = units[i], i + 1
        while u.get("joined") and j < len(units) and units[j].get("joined") == u["joined"]:
            j += 1
        if j - i < 2:
            out.append({k: v for k, v in u.items() if k not in ("joined", "span")})
        else:
            group = units[i:j]
            try:
                text = str(sentence)[group[0]["span"][0]:group[-1]["span"][1]]
            except (KeyError, IndexError, TypeError):
                text = ""
            out.append({"text": " ".join(text.split()) or " ".join(str(x.get("text") or "") for x in group),
                        "lemma": u["joined"], "kind": "joined", "meanings": [], "form": group[-1].get("form") or "",
                        "pieces_said": [str((x.get("meanings") or ["?"])[0]) for x in group]})
        i = j
    return out


def _plain(units):
    return [{k: v for k, v in u.items() if k not in ("joined", "span")} for u in units or ()]


def _cut(units, n):
    if not n:
        return units
    if n == "confirmed":                # core's confirmed meaning alone, the others as they are
        return [dict(u, meanings=list(u.get("meanings") or ())[:1]) if u.get("confirmed") else u for u in units]
    return [dict(u, meanings=list(u.get("meanings") or ())[:n]) for u in units]


def _instruction(lang, glang, translated, faithful=False, one=False):
    return ("You gloss one part of a %s sentence for a learner who reads %s. Write that part alone in %s: a short "
            "phrase in natural %s word order, each word in the form it is given, and nothing that belongs to the "
            "rest of the sentence.%s%s Answer with the phrase only."
            % (lang, glang, glang, glang, " Where the translation says this part, use its words." if translated
               else "",
               ("" if one else " Where a word has several meanings, take the one this sentence means, which need not "
                "be the first listed.") +
               " Say every word of the part, leaving none out (a negation, a modal, a small word), and each "
               "verb in the tense, person and voice its form names." if faithful else ""))


# one worked question and its answer per learner's language: the model is shown what a gloss of a part is
WRITE_EXAMPLE = {
    "en": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "Ali went to his house last night.", "evine gitti",
           [{"text": "evine", "meanings": ["house", "home"], "form": "his, to"},
            {"text": "gitti", "meanings": ["to go"], "form": "he/she, past"}], "went to his house"),
    "it": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "Ieri sera Ali \u00e8 andato a casa sua.", "evine gitti",
           [{"text": "evine", "meanings": ["casa"], "form": "suo, a"},
            {"text": "gitti", "meanings": ["andare"], "form": "lui/lei, passato"}], "\u00e8 andato a casa sua"),
    # the other learner's languages (eval-c, English as the text: without an example the model wrote English back)
    "de": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "Ali ging gestern Abend zu seinem Haus.", "evine gitti",
           [{"text": "evine", "meanings": ["Haus", "Zuhause"], "form": "sein, zu"},
            {"text": "gitti", "meanings": ["gehen"], "form": "er/sie, Vergangenheit"}], "ging zu seinem Haus"),
    "fr": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "Hier soir, Ali est all\u00e9 chez lui.", "evine gitti",
           [{"text": "evine", "meanings": ["maison", "chez soi"], "form": "son, \u00e0"},
            {"text": "gitti", "meanings": ["aller"], "form": "il/elle, pass\u00e9"}], "est all\u00e9 chez lui"),
    "es": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "Anoche Ali fue a su casa.", "evine gitti",
           [{"text": "evine", "meanings": ["casa", "hogar"], "form": "su, a"},
            {"text": "gitti", "meanings": ["ir"], "form": "\u00e9l/ella, pasado"}], "fue a su casa"),
    # Catalan: a present tense, as the check counts its words (its grammar words hold no auxiliary yet: «va anar a
    # casa seva» is one word of meaning more than two units allow; tests/test_glossmodel CheckReadsWords, waiting)
    "ca": ("Turkish", "Ali her ak\u015fam evine gider.", "L'Ali va a casa cada vespre.", "evine gider",
           [{"text": "evine", "meanings": ["casa", "llar"], "form": "seu, a"},
            {"text": "gider", "meanings": ["anar"], "form": "ell/ella, present"}], "va a casa"),
    "fa": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "\u0639\u0644\u06cc \u062f\u06cc\u0634\u0628 \u0628\u0647 \u062e\u0627\u0646\u0647\u200c\u0627\u0634 \u0631\u0641\u062a.", "evine gitti",
           [{"text": "evine", "meanings": ["\u062e\u0627\u0646\u0647"], "form": "\u0627\u0634\u060c \u0628\u0647"},
            {"text": "gitti", "meanings": ["\u0631\u0641\u062a\u0646"], "form": "\u0627\u0648\u060c \u06af\u0630\u0634\u062a\u0647"}],
           "\u0628\u0647 \u062e\u0627\u0646\u0647\u200c\u0627\u0634 \u0631\u0641\u062a"),
    "ar": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "\u0630\u0647\u0628 \u0639\u0644\u064a \u0625\u0644\u0649 \u0628\u064a\u062a\u0647 \u0645\u0633\u0627\u0621 \u0623\u0645\u0633.", "evine gitti",
           [{"text": "evine", "meanings": ["\u0628\u064a\u062a", "\u0645\u0646\u0632\u0644"], "form": "\u0647\u060c \u0625\u0644\u0649"},
            {"text": "gitti", "meanings": ["\u0630\u0647\u0628"], "form": "\u0647\u0648/\u0647\u064a\u060c \u0645\u0627\u0636"}],
           "\u0630\u0647\u0628 \u0625\u0644\u0649 \u0628\u064a\u062a\u0647"),
    "hi": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "\u0905\u0932\u0940 \u0915\u0932 \u0936\u093e\u092e \u0905\u092a\u0928\u0947 \u0918\u0930 \u0917\u092f\u093e\u0964", "evine gitti",
           [{"text": "evine", "meanings": ["\u0918\u0930"], "form": "\u0905\u092a\u0928\u093e, \u0915\u094b"},
            {"text": "gitti", "meanings": ["\u091c\u093e\u0928\u093e"], "form": "\u0935\u0939, \u092d\u0942\u0924\u0915\u093e\u0932"}],
           "\u0905\u092a\u0928\u0947 \u0918\u0930 \u0917\u092f\u093e"),
    "ja": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "\u30a2\u30ea\u306f\u6628\u6669\u3001\u81ea\u5206\u306e\u5bb6\u306b\u884c\u3063\u305f\u3002", "evine gitti",
           [{"text": "evine", "meanings": ["\u5bb6"], "form": "\u5f7c\u306e\u3001\u3078"},
            {"text": "gitti", "meanings": ["\u884c\u304f"], "form": "\u5f7c/\u5f7c\u5973\u3001\u904e\u53bb"}],
           "\u81ea\u5206\u306e\u5bb6\u306b\u884c\u3063\u305f"),
    "zh": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "\u963f\u91cc\u6628\u5929\u665a\u4e0a\u53bb\u4e86\u4ed6\u5bb6\u3002", "evine gitti",
           [{"text": "evine", "meanings": ["\u5bb6", "\u623f\u5b50"], "form": "\u4ed6\u7684\uff0c\u5230"},
            {"text": "gitti", "meanings": ["\u53bb"], "form": "\u4ed6/\u5979\uff0c\u8fc7\u53bb"}],
           "\u53bb\u4e86\u4ed6\u5bb6"),
    # into Turkish the example's source is English (a Turkish sentence glossed into Turkish says nothing)
    "tr": ("English", "Ali went to his house last night.", "Ali d\u00fcn ak\u015fam evine gitti.", "went to his house",
           [{"text": "went", "meanings": ["gitmek"], "form": "ge\u00e7mi\u015f zaman"},
            {"text": "to", "meanings": ["-e"], "form": ""},
            {"text": "his", "meanings": ["onun"], "form": ""},
            {"text": "house", "meanings": ["ev", "konut"], "form": ""}], "evine gitti"),
}


# the worked example of the faithful question: a word whose FIRST meaning is not the one meant ("hundred" for
# "face"), and a verb in the past perfect the gloss keeps ("had washed")
WRITE_EXAMPLE_FAITHFUL = {
    "en": ("Turkish", "Ali sabah y\u00fcz\u00fcn\u00fc y\u0131kam\u0131\u015ft\u0131 ve \u00e7\u0131kt\u0131.",
           "In the morning Ali had washed his face and went out.", "y\u00fcz\u00fcn\u00fc y\u0131kam\u0131\u015ft\u0131",
           [{"text": "y\u00fcz\u00fcn\u00fc", "meanings": ["hundred", "face", "to swim"], "form": "his, (obj.)"},
            {"text": "y\u0131kam\u0131\u015ft\u0131", "meanings": ["to wash"], "form": "he/she, past perfect"}],
           "had washed his face"),
}


def write_question(code, gloss, sentence, translation, chunk, units, chat=None, meanings=None, note=None):
    """The prompt a chunk's gloss is written after, in the model's chat format (`chat`: "chatml", "chatml-think",
    "phi", or None for plain text), with one worked example; it ends with the opening quote the answer follows."""
    lang, glang = name_of(code), name_of(gloss)
    translated = bool(translation and str(translation).strip())
    faithful = _faithful(gloss)
    n = meanings if WRITE_MEANINGS == FROM_RECORD else WRITE_MEANINGS    # the record's value; a set one wins
    asked = _cut(_joined(units, sentence) if WRITE_JOINED else _plain(units), n)
    one = n == 1 or (n == "confirmed" and not any(len(u.get("meanings") or ()) > 1 for u in asked))
    system = _instruction(lang, glang, translated, faithful, one=one)
    turns = []
    g = str(gloss or "").split(".")[0]
    ex = (WRITE_EXAMPLE_FAITHFUL if faithful else WRITE_EXAMPLE).get(g)
    if ex:
        ex_units = ex[4]
        if n == "confirmed":            # the example's several meanings only where the question has some
            ex_units = ex_units if not one else _cut([dict(u, meanings=sorted(u["meanings"], key=lambda m: m != "face"),
                                                           confirmed=True) for u in ex_units], 1)
        elif n and faithful and g in WRITE_EXAMPLE_FAITHFUL:
            # the example's word listed as the chooser would lead it: the meaning meant first ("face")
            ex_units = _cut([dict(u, meanings=sorted(u["meanings"], key=lambda m: m != "face")) for u in ex_units], n)
        else:
            ex_units = _cut(ex_units, n)
        q = _ask_text(ex[0], glang, ex[1], ex[2] if translated else None, ex[3], ex_units, faithful)
        turns.append((q, "\u201c%s\u201d" % ex[5]))
    question = _ask_text(lang, glang, sentence, translation, chunk, asked, faithful)
    if note:                            # the repair's one line (glossmodel WRITE_SAYS "repair")
        question += "\n" + str(note)
    if chat in ("chatml", "chatml-think"):
        out = "<|im_start|>system\n%s<|im_end|>\n" % system
        for q, a in turns:
            out += "<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n%s<|im_end|>\n" % (q, a)
        out += "<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n" % question
        if chat == "chatml-think":
            out += "<think>\n\n</think>\n\n"            # Qwen3's own way of asking for no thinking
        return out + "\u201c"
    if chat == "phi":
        out = "<|system|>%s<|end|>" % system
        for q, a in turns:
            out += "<|user|>%s<|end|><|assistant|>%s<|end|>" % (q, a)
        return out + "<|user|>%s<|end|><|assistant|>\u201c" % question
    out = system + "\n\n"
    for q, a in turns:
        out += "%s\nAnswer: %s\n\n" % (q, a)
    return out + "%s\nAnswer: \u201c" % question


def write_request(code, gloss, sentence, translation, chunk, units, chat=None, meanings=None, note=None):
    """What the program is sent to write a chunk's gloss: the question, its grammar, the most tokens, the stop.  The
    whole of it is in the key a written gloss is kept by (glossmodel._kept_key), so whatever changes the question
    changes the key."""
    n = write_words(units)
    return {"op": "write", "prompt": write_question(code, gloss, sentence, translation, chunk, units, chat, meanings,
                                                    note),
            "grammar": write_grammar(gloss, n), "most": 6 * n + 8, "stop": WRITE_CLOSE, "special": chat is not None}


def chat_format(template):
    """The chat format a GGUF file's own template (tokenizer.chat_template) names, or None (plain text)."""
    t = template or ""
    if "<|im_start|>" in t:
        return "chatml-think" if "<think>" in t else "chatml"
    if "<|assistant|>" in t and "<|end|>" in t:
        return "phi"
    return None


# ------------------------------------------------------------------ dividing a translation (a0.8.7, 6.M.2, L5's first form)
#
# The writing model as a COPIER: given the sentence, its translation and the chunks numbered, it gives each chunk the
# words of the translation that say it, one line a chunk, under a grammar built for that sentence that allows nothing
# but the translation's own words.  It cannot invent a word; it can only give one to the wrong chunk.  One question a
# sentence.

_TWORD = re.compile(r"[^\W_][\w'\u2019-]*", re.U)
# the question's own words in a learner's language that is not English (DIVIDE_LANGUAGE "learner")
_IT_NAMES = {"fa": "persiana", "tr": "turca", "it": "italiana", "en": "inglese", "ar": "araba", "hi": "hindi",
             "ja": "giapponese", "zh": "cinese", "de": "tedesca", "fr": "francese", "es": "spagnola", "ca": "catalana"}
DIVIDE_EXAMPLE = {
    "en": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "Last night Ali went to his house.",
           ["Ali", "d\u00fcn ak\u015fam", "evine gitti."], [["Ali"], ["yesterday", "evening"], ["house", "to go"]],
           ["Ali", "Last night", "went to his house"]),
    "it": ("Turkish", "Ali d\u00fcn ak\u015fam evine gitti.", "Ieri sera Ali \u00e8 andato a casa sua.",
           ["Ali", "d\u00fcn ak\u015fam", "evine gitti."], [["Ali"], ["ieri", "sera"], ["casa", "andare"]],
           ["Ali", "Ieri sera", "\u00e8 andato a casa sua"]),
}


def translation_words(text):
    """[start, end] of each word of a translation: letters and digits, an apostrophe or a hyphen inside."""
    return [[m.start(), m.end()] for m in _TWORD.finditer(text or "")]


def _gbnf_literal(t):
    return '"%s"' % t.replace("\\", "\\\\").replace('"', '\\"')


def divide_grammar(translation, n, contiguous=False):
    """The GBNF grammar of a division: n lines "k:" each followed by words of the translation only, at most as many
    as it has; with `contiguous`, each line one unbroken run of the translation's words (rule r<i>: the run that
    starts at word i), as a piece of a translation is."""
    words = [translation[a:b] for a, b in translation_words(translation)]
    uniq = list(dict.fromkeys(words))
    root = "root ::= " + " ".join('"%d:" line "\\n"' % (k + 1) for k in range(n))
    if not uniq:
        return root + "\nline ::= \"\"\n"
    if contiguous:
        out = [root, "line ::= \"\" | " + " | ".join('" " r%d' % i for i in range(len(words)))]
        for i in range(len(words)):
            rest = ""
            for w in reversed(words[i + 1:]):
                rest = ' (" " %s%s)?' % (_gbnf_literal(w), rest)
            out.append("r%d ::= %s%s" % (i, _gbnf_literal(words[i]), rest))
        return "\n".join(out) + "\n"
    return (root + "\nline ::= (\" \" word){0,%d}\nword ::= %s\n"
            % (len(words), " | ".join(_gbnf_literal(w) for w in uniq)))


def _divide_text(lang, glang, sentence, translation, chunks, meanings, italian):
    if italian:
        lines = ["Frase %s: %s" % (_IT_NAMES.get(lang, lang), sentence), "Traduzione %s: %s" % (_IT_NAMES.get(glang, glang),
                                                                                                translation), "Parti:"]
    else:
        lines = ["%s sentence: %s" % (name_of(lang), sentence), "%s translation: %s" % (name_of(glang), translation),
                 "Parts:"]
    for k, c in enumerate(chunks):
        line = "%d. %s" % (k + 1, " ".join(str(c).split()))
        m = [str(x) for x in ((meanings or [None] * len(chunks))[k] or ()) if str(x).strip()]
        if m:
            line += " (%s)" % "; ".join(m[:6])
        lines.append(line)
    return "\n".join(lines)


def divide_question(code, gloss, sentence, translation, chunks, meanings=None, language="en", chat=None):
    """The prompt a division is written after, with one worked example; in English, or with `language` "learner" in
    the learner's language where Parseh has the question in it (Italian).  `meanings`: per chunk, its units'
    dictionary meanings, or None."""
    g = str(gloss or "").split(".")[0]
    italian = language == "learner" and g == "it"
    if italian:
        system = ("Allinei una traduzione con le parti di una frase. Per ogni parte numerata, copia sulla sua riga le "
                  "parole della traduzione che dicono quella parte, nell'ordine della traduzione. Una parola della "
                  "traduzione appartiene a una parte sola. Lascia vuota la riga di una parte che la traduzione non "
                  "dice. Copia soltanto: non aggiungere mai una parola.")
    else:
        system = ("You align a translation with the parts of a sentence. For each numbered part, copy onto its line "
                  "the words of the translation that say that part, in the translation's order. A word of the "
                  "translation belongs to one part only. Leave the line of a part empty where the translation does "
                  "not say it. Copy only: never add a word.")
    turns = []
    ex = DIVIDE_EXAMPLE.get(g)
    if ex:
        q = _divide_text("tr" if italian else ex[0], g if italian else name_of(g), ex[1], ex[2], ex[3],
                         ex[4] if meanings else None, italian) if italian else \
            _divide_text_named(ex[0], name_of(g), ex[1], ex[2], ex[3], ex[4] if meanings else None)
        turns.append((q, "".join("%d:%s\n" % (k + 1, " " + t if t else "") for k, t in enumerate(ex[5]))))
    question = _divide_text(code, gloss, " ".join(str(sentence).split()), " ".join(str(translation).split()), chunks,
                            meanings, italian)
    if chat in ("chatml", "chatml-think"):
        out = "<|im_start|>system\n%s<|im_end|>\n" % system
        for q, a in turns:
            out += "<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n%s<|im_end|>\n" % (q, a)
        out += "<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n" % question
        return out + ("<think>\n\n</think>\n\n" if chat == "chatml-think" else "")
    if chat == "phi":
        out = "<|system|>%s<|end|>" % system
        for q, a in turns:
            out += "<|user|>%s<|end|><|assistant|>%s<|end|>" % (q, a)
        return out + "<|user|>%s<|end|><|assistant|>" % question
    out = system + "\n\n"
    for q, a in turns:
        out += "%s\nAnswer:\n%s\n" % (q, a)
    return out + "%s\nAnswer:\n" % question


def _divide_text_named(lname, gname, sentence, translation, chunks, meanings):
    lines = ["%s sentence: %s" % (lname, sentence), "%s translation: %s" % (gname, translation), "Parts:"]
    for k, c in enumerate(chunks):
        line = "%d. %s" % (k + 1, c)
        if meanings and meanings[k]:
            line += " (%s)" % "; ".join(meanings[k])
        lines.append(line)
    return "\n".join(lines)


def _close(word, meanings):
    w = word.lower()
    for m in meanings or ():
        for x in re.findall(r"[^\W_]+", str(m).lower()):
            if x == w or (len(x) >= 4 and len(w) >= 4 and (x.startswith(w[:4]) or w.startswith(x[:4]))):
                return True
    return False


def _run(s):
    return bool(s) and max(s) - min(s) + 1 == len(s)


def read_division(translation, n, raw, meanings=None):
    """The model's lines read back to the translation's words -> {"pieces": [[word index]] one a chunk, "left":
    [word index]}, or None where a line is missing.  Each line is read where it stands in the translation (as one
    run where it is one, at the occurrence no other line takes).  Collisions are resolved, not voided: a line that
    holds another whole keeps what is left of it where that is still one run, else nothing; two lines the same go to
    the chunk whose `meanings` (one list a chunk) say their words, else to neither; any other word given to two
    chunks goes to neither.  A word given to none is left over."""
    spans = translation_words(translation)
    words = [translation[a:b] for a, b in spans]
    lines = {}
    for line in str(raw or "").splitlines():
        m = re.match(r"^\s*(\d+)\s*:(.*)$", line)
        if m:
            lines.setdefault(int(m.group(1)), m.group(2).split())
    if any(k + 1 not in lines for k in range(n)):
        return None
    # where each line stands: every occurrence of it as one run, else word by word
    where = []
    for j in range(n):
        ws = lines[j + 1]
        runs = [set(range(k, k + len(ws))) for k in range(len(words) - len(ws) + 1) if ws and words[k:k + len(ws)] == ws]
        if not runs and ws:
            mine, cursor = set(), -1
            for w in ws:
                at = [i for i, x in enumerate(words) if x == w and i not in mine]
                if at:
                    pick = next((i for i in at if i > cursor), at[0])
                    mine.add(pick); cursor = pick
            runs = [mine] if mine else []
        where.append(runs)
    claim = [r[0] if r else set() for r in where]
    # where a line stands in more than one place: in the lines' order, the place the lines with one place and the
    # lines before it leave free, the first such
    taken = set().union(*[claim[j] for j in range(n) if len(where[j]) == 1]) if n else set()
    for j in range(n):
        if len(where[j]) > 1:
            claim[j] = min(where[j], key=lambda r: (len(r & taken), min(r)))
            taken |= claim[j]
    keep = [set(c) for c in claim]
    for j in range(n):
        for k in range(n):
            if j == k or not claim[j] or not claim[k]:
                continue
            if claim[j] == claim[k]:
                if j < k:
                    mj = meanings and all(_close(words[i], meanings[j]) for i in claim[j])
                    mk = meanings and all(_close(words[i], meanings[k]) for i in claim[k])
                    if mj and not mk:
                        keep[k] = set()
                    elif mk and not mj:
                        keep[j] = set()
                    else:
                        keep[j] = set(); keep[k] = set()
            elif claim[k] < claim[j]:       # j holds k whole: k keeps, j what is left if one run
                rest = keep[j] - claim[k]
                keep[j] = rest if _run(rest) else set()
    owner = {}
    for j in range(n):
        for i in keep[j]:
            owner.setdefault(i, []).append(j)
    pieces = [sorted(i for i in keep[j] if len(owner[i]) == 1) for j in range(n)]
    given = {i for p in pieces for i in p}
    return {"pieces": pieces, "left": [i for i in range(len(words)) if i not in given]}



# ------------------------------------------------------------------ the translation rewritten literally (6.M.1b)
#
# The writing model rewrites the translation so that it follows the source chunk by chunk, one line a chunk in the
# SOURCE's order, from words it is given only: the translations' own words (the pool), the dictionary's equivalents
# for that chunk's units (each line its own), and the learner's language's small words.

def _small(gloss):
    try:
        import glossing
        got = glossing.STOP.get(str(gloss or "").split(".")[0])
    except Exception:
        got = None
    return sorted(got) if got else list(SMALL.get(str(gloss or "").split(".")[0], ()))


def literal_grammar(gloss, translations, allowed, small=None, chunks=None):
    """The GBNF grammar of a literal rewriting: n lines "k:", line k of words from the pool (every word of the
    translations, also lower-cased, and the small words) or from allowed[k] (that chunk's equivalents, word by word);
    with `chunks`, line k at most twice its chunk's words and two (a model that loops stops there)."""
    pool = []
    for t in translations or ():
        for a, b in translation_words(t):
            pool += [t[a:b], t[a:b].lower()]
    pool += list(small if small is not None else _small(gloss))
    pool = list(dict.fromkeys(w for w in pool if w))
    n = len(allowed)
    most = max(4, max([len(translation_words(t)) for t in translations or ()] or [4]))
    out = ["root ::= " + " ".join('"%d:" l%d "\\n"' % (k + 1, k + 1) for k in range(n)),
           "pool ::= " + (" | ".join(_gbnf_literal(w) for w in pool) or '"_"')]
    for k in range(n):
        top = min(most, 2 * len(str(chunks[k]).split()) + 2) if chunks else most
        mine = list(dict.fromkeys(w for e in allowed[k] or () for a, b in translation_words(e) for w in [e[a:b]]))
        if mine:
            out.append("c%d ::= %s" % (k + 1, " | ".join(_gbnf_literal(w) for w in mine)))
            out.append('l%d ::= (" " (pool | c%d)){1,%d}' % (k + 1, k + 1, top))
        else:
            out.append('l%d ::= (" " pool){1,%d}' % (k + 1, top))
    return "\n".join(out) + "\n"


def literal_question(code, gloss, sentence, translations, chunks, allowed, chat=None):
    """The prompt of a literal rewriting: the sentence, its translations numbered, the parts with their equivalents."""
    g = str(gloss or "").split(".")[0]
    system = ("You rewrite a translation so that a learner can read it under the sentence, part by part. For each "
              "numbered part, write on its line what that part says, using the words of the translations and the "
              "part's own dictionary words, in the order of the parts, not the order of the translation. Keep the "
              "meaning of the translation. Write every line.")
    lines = ["%s sentence: %s" % (name_of(code), " ".join(str(sentence).split()))]
    for k, t in enumerate(translations):
        lines.append("%s translation %d: %s" % (name_of(g), k + 1, " ".join(str(t).split())))
    lines.append("Parts:")
    for k, c in enumerate(chunks):
        line = "%d. %s" % (k + 1, " ".join(str(c).split()))
        if allowed[k]:
            line += " (%s)" % "; ".join(allowed[k][:6])
        lines.append(line)
    q = "\n".join(lines)
    if chat in ("chatml", "chatml-think"):
        out = "<|im_start|>system\n%s<|im_end|>\n<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n" % (system, q)
        return out + ("<think>\n\n</think>\n\n" if chat == "chatml-think" else "")
    if chat == "phi":
        return "<|system|>%s<|end|><|user|>%s<|end|><|assistant|>" % (system, q)
    return "%s\n\n%s\nAnswer:\n" % (system, q)


def read_literal(n, raw):
    """The model's lines -> one text a chunk, or None where a line is missing or empty."""
    lines = {}
    for line in str(raw or "").splitlines():
        m = re.match(r"^\s*(\d+)\s*:(.*)$", line)
        if m:
            lines.setdefault(int(m.group(1)), " ".join(m.group(2).split()))
    got = [lines.get(k + 1) for k in range(n)]
    return None if any(not x for x in got) else got


# ------------------------------------------------------------------ the program

class Unavailable(Exception):
    """No writing model can answer now; the message is a sentence a person can act on."""


def runtime_python():
    """The llama.cpp runtime's interpreter (the transcript review's, lib/lmlikelihoodconfig.py), or None."""
    try:
        import lmlikelihoodconfig
        p = lmlikelihoodconfig.load()["python"]
    except Exception:
        return None
    return p if p and os.path.isfile(p) else None


def threads():
    return max(1, min(8, os.cpu_count() or 1))


class Writer:
    """One GGUF file loaded in its program.  pick/order/smooth weigh; nothing is generated."""

    def __init__(self, path, python=None, threads_=None, context=CONTEXT, sequences=SEQUENCES, batch=BATCH_TOKENS):
        import lmgguf
        python = python or runtime_python()
        if not python:
            raise Unavailable("The llama.cpp runtime is not installed: Settings \u2192 LM likelihood \u2192 Install.")
        try:
            ident = lmgguf.identity(path)
            info = lmgguf.inspect(path)
        except lmgguf.ScoringError as e:
            raise Unavailable(e.say)
        self.chat = chat_format(info.get("chat_template"))
        self.meanings = None            # WRITE_MEANINGS's value for its record (glossmodel.write sets it)
        self.path = ident["path"]
        self.config = {"model": {"path": self.path, "identity": ident}, "gpu_layers": 0, "backend": "cpu",
                       "gpu_device": 0, "threads": threads_ or threads(), "context_tokens": context,
                       "sequences": sequences, "batch_tokens": batch}
        self.python = python
        self.lock = threading.Lock()
        self.proc = None
        self._load()

    def _start(self):
        env = dict(os.environ, PYTHONNOUSERSITE="1", OMP_NUM_THREADS=str(self.config["threads"]))
        self.proc = subprocess.Popen([self.python, "-I", "-u", WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, env=env, start_new_session=os.name != "nt")

    def _ask(self, body, seconds):
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            answer, done = {}, threading.Event()
            proc = self.proc

            def read():
                try:
                    line = proc.stdout.readline()
                    answer.update(json.loads(line) if line else {"ok": False, "error": "the program stopped"})
                except (OSError, ValueError) as e:
                    answer.update(ok=False, error=str(e))
                done.set()
            try:
                proc.stdin.write((json.dumps(body, ensure_ascii=True) + "\n").encode())
                proc.stdin.flush()
            except OSError as e:
                self._stop()
                raise Unavailable("The writing model's program stopped: %s" % e)
            threading.Thread(target=read, daemon=True).start()
            if not done.wait(seconds):
                self._stop()
                raise Unavailable("The writing model gave no answer in %d seconds." % seconds)
        if not answer.get("ok"):
            raise Unavailable("The writing model could not answer: %s" % answer.get("error"))
        return answer

    def _load(self):
        got = self._ask({"op": "load", "config": self.config}, LOAD_SECONDS)
        self.layers = got.get("layers")

    def weigh(self, prefix, options):
        """[(log probability, tokens)] of each option after prefix."""
        if not options:
            return []
        got = self._ask({"op": "score", "prefix": prefix, "options": list(options)}, CALL_SECONDS + 2 * len(options))
        return [(float(s), int(n)) for s, n in got["scores"]]

    # the three questions -------------------------------------------------

    def _pick_scores(self, code, gloss, sentence, span, options):
        # each meaning's whole log-probability after the sentence.  Taking away its likelihood without the sentence
        # (`base`, PMI) was tried and lost on every model and pair (TODOs/IMPLEMENTED-a0.8.7-models.md): 0.50-0.60
        # right against 0.65-0.77, at twice the cost
        prefix, _base, texts = pick_question(code, gloss, sentence, span, options)
        return [a for a, _n in self.weigh(prefix, texts)]

    def pick(self, code, gloss, sentence, span, options):
        if len(options) < 2:
            return None
        s = self._pick_scores(code, gloss, sentence, span, options)
        return max(range(len(s)), key=lambda i: (s[i], -i))

    def order(self, code, gloss, sentence, span, options):
        if len(options) < 2:
            return None
        s = self._pick_scores(code, gloss, sentence, span, options)
        return sorted(range(len(s)), key=lambda i: (-s[i], i))

    def smooth(self, code, gloss, phrase, meanings=None):
        return self.smooth_detail(code, gloss, phrase)["got"]

    def smooth_detail(self, code, gloss, phrase):
        """The phrase made natural, by search, in two steps.  First its own words: the near orders (`reorderings`),
        then for up to SMOOTH_ROUNDS rounds every move (`moves`) of the SMOOTH_BEAM likeliest so far, while the
        likeliest changes.  Then one small word taken away or added (`small_changes`) to the best order, kept only
        where it is likelier by SMALL_MARGIN.  At most MAX_SMOOTHINGS candidates in the search; every one has the phrase's
        words and at most one small word more or less, so the caller's check holds by construction.
        -> {"got", "order", "score", "small": [(candidate, score)], "weighed": n}"""
        question = smooth_question(gloss)
        score, tokens = {}, {}
        words = phrase.split()
        if len(words) < 2 and not SMALL.get(str(gloss).split(".")[0]):
            return {"got": None, "order": phrase, "score": None, "small": [], "weighed": 0}

        def weigh(cands, cap=MAX_SMOOTHINGS):
            cands = [c for c in dict.fromkeys(cands) if c not in score][:max(0, cap - len(score))]
            if cands:
                # the whole log-probability: per token chose the people's sentence back less often (the trial)
                for c, (s, n) in zip(cands, self.weigh(question, [c + "\u201d" for c in cands])):
                    score[c], tokens[c] = s, n
            return cands
        first = " ".join(words)
        weigh(reorderings(words))
        likeliest = lambda pool: max(pool, key=lambda c: (score[c], c == first))
        best = likeliest(score)
        for _round in range(SMOOTH_ROUNDS):
            if len(score) >= MAX_SMOOTHINGS:
                break
            beam = sorted(score, key=lambda c: -score[c])[:SMOOTH_BEAM]
            weigh([" ".join(t) for b in beam for t in moves(b.split())])
            now = likeliest(score)
            if now == best:
                break
            best = now
        order = best
        small = [c for c in small_changes(order.split(), gloss) if c not in score]
        weigh(small, cap=len(score) + len(small))     # past the search's own cap: a few dozen at most
        small = [(c, score[c]) for c in small if c in score]
        got = order
        for c, s in small:
            if s > score[got] + (SMALL_MARGIN if got == order else 0) and s > score[order] + SMALL_MARGIN:
                got = c
        return {"got": got, "order": order, "score": score[order], "small": small, "weighed": len(score),
                "tokens": tokens[got], "got_score": score[got], "first_score": score[first],
                "first_tokens": tokens[first]}

    def write(self, code, gloss, sentence, translation, chunk, units):
        """A chunk's gloss written by the model, unchecked (glossmodel.write checks it) -> text or None."""
        return self.write_detail(code, gloss, sentence, translation, chunk, units)["text"]

    def write_detail(self, code, gloss, sentence, translation, chunk, units):
        """-> {"text": the written gloss or None, "tokens": n, "seconds": s}"""
        t0 = time.monotonic()
        got = self._ask(write_request(code, gloss, sentence, translation, chunk, units, self.chat,
                                      getattr(self, "meanings", None), getattr(self, "note", None)), write_seconds())
        text = " ".join(str(got.get("text") or "").split()).strip(" ,")
        return {"text": text or None, "tokens": int(got.get("tokens") or 0), "seconds": time.monotonic() - t0}

    def divide(self, code, gloss, sentence, translation, chunks, meanings=None, language="en", contiguous=False):
        """The model's division of the translation among the chunks, as it wrote it (read_division reads it)."""
        return self.divide_detail(code, gloss, sentence, translation, chunks, meanings, language, contiguous)["text"]

    def divide_detail(self, code, gloss, sentence, translation, chunks, meanings=None, language="en",
                      contiguous=False):
        n_words = len(translation_words(translation))
        t0 = time.monotonic()
        got = self._ask({"op": "write", "prompt": divide_question(code, gloss, sentence, translation, chunks, meanings,
                                                                  language, self.chat),
                         "grammar": divide_grammar(translation, len(chunks), contiguous), "most": 3 * n_words + 6 * len(chunks) + 10,
                         "stop": "", "special": self.chat is not None}, CALL_SECONDS)
        return {"text": str(got.get("text") or ""), "tokens": int(got.get("tokens") or 0),
                "seconds": time.monotonic() - t0}

    def literal(self, code, gloss, sentence, translations, chunks, allowed):
        """The model's literal rewriting, as it wrote it (read_literal reads it)."""
        return self.literal_detail(code, gloss, sentence, translations, chunks, allowed)["text"]

    def literal_detail(self, code, gloss, sentence, translations, chunks, allowed):
        most = max([len(translation_words(t)) for t in translations] or [8])
        t0 = time.monotonic()
        got = self._ask({"op": "write", "prompt": literal_question(code, gloss, sentence, translations, chunks, allowed,
                                                                   self.chat),
                         "grammar": literal_grammar(gloss, translations, allowed, chunks=chunks), "most": 3 * most + 8 * len(chunks) + 10,
                         "stop": "", "special": self.chat is not None}, CALL_SECONDS)
        return {"text": str(got.get("text") or ""), "tokens": int(got.get("tokens") or 0),
                "seconds": time.monotonic() - t0}

    def _stop(self):
        p, self.proc = self.proc, None
        if p is not None:
            try:
                p.stdin.write(b'{"op": "unload"}\n')
                p.stdin.flush()
                p.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    p.kill()
                    p.wait(5)
                except (OSError, subprocess.TimeoutExpired):
                    pass

    def close(self):
        with self.lock:
            self._stop()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
