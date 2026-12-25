# SPDX-License-Identifier: GPL-3.0-or-later
"""The order in which a gloss says a chunk's words (docs/glossing.md "Composing a gloss"): moved out of glossing.py
so that its rules can grow on their own.  glossing.py calls it in two places only:

  order(code, gloss, order, words, parts) -> the chunk's word indices in the order the gloss says them.  `order` the
      chunk's word indices as the source places them, `words` glossing's word records (each with its parse: upos,
      deprel, feats, _ud; its endings, unit, equivalent, marker, aux, evidence), `parts` {index: what the gloss says
      for that word}.  Today: _postpositions, then _english_order.
  around_span(code, gloss, pre, toks, post, units) -> (pre, toks, post): a translation's span (`toks`, its words)
      with the chunk's own small words completion places before it (`pre`) and after it (`post`); `units` the
      chunk's units in the source's order, each {"unit", "phrase", "verb", "word": glossing's word record, "code"};
      `code` is the first unit's "code" (None in a test that gives units without one).
      Today it returns them unchanged.

Never imports glossing (glossing imports it)."""
import re

import languages


VERB_FINAL_LEAD = ("and", "but", "or", "so", "then", "if", "when", "while", "because")


# the adverbs English says before its verb when one leads the chunk (now must, how must, today is): a question word,
# a time, a frequency
BEFORE_VERB = {"en": {"now", "then", "how", "why", "where", "when", "today", "yesterday", "tomorrow", "always",
                      "never", "already", "still", "just", "often", "sometimes", "perhaps", "maybe", "also", "soon",
                      "once", "again and again", "at once", "suddenly", "finally"},
               "it": {"ora", "adesso", "allora", "come", "perché", "dove", "quando", "oggi", "ieri", "domani",
                      "sempre", "mai", "già", "ancora", "spesso", "forse", "anche", "subito"}}


def _english_order(code, gloss, order, words, parts):
    """Inside a chunk of a verb-final language, the verb said after its subject as English says it ("had gone down
    to the stream", not "to the stream had gone down"); never across chunks."""
    import glossphrase
    bc = languages.get_or_default(code).code.split(".")[0]
    if bc not in glossphrase.VERB_FINAL or gloss not in ("en", "it") or len(order) < 2:
        return order
    if not any(words[i].get("deprel") for i in order):
        return order                    # no parse: which word is the subject is not known, the order stays
    said = [i for i in order if parts.get(i)]
    if len(said) < 2:
        return order
    last = said[-1]
    w = words[last]
    if not (w.get("feats") is not None or w.get("aux") or (w["equivalent"] or "").startswith("to ") or
            w["upos"] in ("VERB", "AUX") or w["unit"]["kind"] in ("compound-verb", "split-verb")):
        return order
    run = [last]                        # the verbs said together at the end
    for i in reversed(said[:-1]):
        x = words[i]
        if _converb(x):
            break                       # ağlarken gördük: "while crying" is no part of "we saw"
        if x.get("feats") is not None or x.get("aux") or (x["equivalent"] or "").startswith("to "):
            run.insert(0, i)
        else:
            break
    def person(k):
        return (words[k].get("feats") or glossphrase.features(words[k]["endings"])).get("person")
    inf = [i for i in run[:-1] if parts[i].startswith("to ") and not person(i)]
    if inf and any(person(k) for k in run[run.index(inf[-1]) + 1:]):
        run = [i for i in run if i not in inf] + inf      # çıkarmak istedim: "I wanted to remove"
    rest = [i for i in said if i not in run]
    if any(_verbish(words[i]) and not _converb(words[i]) for i in rest):
        return order                    # two verbs in the chunk (انداخت و گفت: threw and said): as they stand
    head = 0
    while head < len(rest) and (parts[rest[head]].split()[0].casefold() in VERB_FINAL_LEAD or
                                parts[rest[head]].casefold() in BEFORE_VERB.get(gloss, ()) or
                                _is_subject(words[rest[head]]) or
                                SUBJECT_QUANT and head == 0 and _lone_quantifier(words[rest[0]], parts[rest[0]],
                                                                                 words, order) or
                                head and _is_subject(words[rest[head - 1]]) and
                                words[rest[head]].get("deprel") in SUBJECT_KIN and _hangs_on(words[rest[head]],
                                                                                            words[rest[head - 1]])):
        head += 1                       # a subject and what hangs on it (خاله پتونیا: Aunt Petunia wanted)
    if head >= len(rest):
        return order
    tail = rest[head:]                  # after the verb, its object first (filling grass into the feeders)
    tail = sorted(tail, key=lambda i: 0 if words[i].get("deprel") in ("obj", "iobj") and
                  not _converb(words[i]) else 1)
    return rest[:head] + run + tail


def _hangs_on(w, on):
    """Does the parse hang `w` on `on` (Petunia on خاله)? Without a parse's ids, as before: yes."""
    mine, heads = w.get("_ud") or ([], [])
    theirs, _h = on.get("_ud") or ([], [])
    return not (mine and theirs) or bool(set(heads) & set(theirs))


SUBJECT_KIN = ("nmod:poss", "flat", "flat:name", "compound", "amod", "det", "nummod", "appos", "nmod")


CONVERB_KEYS = {"while", "by", "and then", "when", "as soon as", "without", "which is", "who", "if"}


def _converb(w):
    """A verb a subordinator ends (ağlarken "while crying", büyüyüp "and then grows"): no second main verb."""
    return any(e.get("key") in CONVERB_KEYS for e in w["endings"])


def _postpositions(code, gloss, order, words, parts):
    """Inside a chunk of a postpositional language (glossphrase.POSTPOSITIONAL), each grammar word that follows its
    noun (घर पर, house on) said before the words it follows: "on house". It takes back the run of words said before
    it, stopping at a verb, another grammar word or a word that is not a noun's (never across chunks)."""
    import glossphrase
    bc = languages.get_or_default(code).code.split(".")[0]
    if bc not in glossphrase.POSTPOSITIONAL or gloss not in ("en", "it"):
        return order
    out = list(order)
    for i in list(order):
        w = words[i]
        if not parts.get(i) or w.get("marker") in (None, "") or w["upos"] not in ("ADP", "") or \
                w["unit"].get("kind") != "grammar":
            continue
        k = out.index(i)
        start = k
        while start > 0:
            x = words[out[start - 1]]
            if PARTICIPLE_TAKEN and start < k:
                # a participle the parse hangs on a word taken back (कटे हुए वृक्ष), with its empty हुआ between
                #   (never without one: आए दिन "every other day")
                j = start - 1
                while j >= 0 and not parts.get(out[j]) and words[out[j]].get("upos") == "AUX":
                    j -= 1
                taken = set().union(*[_ud_ids(words[t])[0] for t in out[start:k]])
                if j >= 0 and j < start - 1 and parts.get(out[j]) and words[out[j]].get("upos") == "VERB" and \
                        (words[out[j]].get("deprel") or "") == "acl" and _ud_ids(words[out[j]])[1] & taken:
                    start = j
                    continue
            if not parts.get(out[start - 1]) or _verbish(x) or x.get("marker") is not None or \
                    x["upos"] in ("ADP", "VERB", "AUX", "SCONJ", "CCONJ") and not _unknown(x):
                break
            start -= 1
            if TAKE_BACK_NP and re_words(parts[out[start]])[:1] and re_words(parts[out[start]])[0] in POSS_OBJ:
                break                   # "his wife": a noun with its own possessive is the case word's alone
        if start < k:
            out = out[:start] + [i] + out[start:k] + out[k + 1:]
    return out


def _unknown(w):
    """(UNKNOWN_NOMINAL) A word no entry explains, said by its sound: the parse's VERB for it is a guess."""
    if not UNKNOWN_NOMINAL or (w.get("evidence") or {}).get("chose") != "none" or not w.get("_governed"):
        return False                    # (only one a case word hangs on: an unknown verb, कटवा, stays one)
    f = w.get("feats") or {}
    return not (w.get("equivalent") or "").startswith("to ") and not f.get("tense") and not f.get("person")


def _verbish(w):
    import glossphrase
    if w.get("absorbed") is not None or w.get("marker") is not None or _unknown(w):
        return False
    f = w.get("feats")
    if f is None:
        f = glossphrase.features(w["endings"])
    return bool(w.get("aux") or (w["equivalent"] or "").startswith("to ") or w["upos"] in ("VERB", "AUX") or
                f.get("tense") or f.get("person") and w["unit"]["kind"] != "grammar")


def _is_subject(w):
    import glossphrase
    if (w.get("deprel") or "").split(":")[0] in ("obj", "iobj", "obl", "nmod") or \
            any(e.get("key") in ("object", "his or object") for e in w["endings"]):
        return False                    # Dadaruh'u, onu: what the parse or its ending makes the object
    if w.get("marker") in ("I", "you", "he/she", "we", "they", "he", "she"):
        return True
    return w["evidence"]["chose"] == "name" or bool(w.get("named")) or (w.get("deprel") or "").startswith("nsubj")


# ---------------------------------------------------------------------------------------------- the order lane's rules
# Each behind its own switch, OFF until the A/B on its languages says it is better.  A rule's wording variant (it adds,
# drops or reshapes a word of a closed table: that, of, not, do / does / did) is a switch of its own, measured apart,
# and acts only where the caller names the borrowed words (`borrowed=`): never on a borrowed part, never on a name,
# never on a content word; for a gloss language other than English it says the part as it was.

NEGATION_TEXT = False       # (d, wording) "not" said inside its verb's part: after the part's first auxiliary (was not
#                             able, will not give), "do / does / did not" before a bare verb (did not live)
POSSESSOR_TEXT = False      # (b, wording) a genitive's own "of" said where its part lacks it (derenin "stream": of stream)
PARTICIPLE_TEXT = True      # (c) a participle said as a clause, after its noun with "that" (wording only: there is no
#                             order-only form, "the currycomb had broken" would read as the sentence's own verb)

REWORD = {"en": {"that", "of", "not", "do", "does", "did"}}     # the only words a wording variant may add


def reword(gloss, how, text, past=False, third=False):
    """The one place a part's words are changed: `text` said with the closed table's words by `how` -> the new text.
    "not_inside" (was able -> was not able), "do_not" (live -> did not live), "of" (stream -> of stream), "that"
    (had broken -> that had broken; not seem -> that does not seem).  A gloss language without a table: unchanged."""
    if gloss not in REWORD or not text.strip():
        return text
    lead, body = re.match(r"^(\W*)(.*)$", text, re.S).groups()
    if how == "not_inside":
        new = re.sub(r"^(\w+)", r"\1 not", body, count=1)
    elif how == "do_not":
        new = ("did" if past else "does" if third else "do") + " not " + body
    elif how == "of":
        new = "of " + body
    elif how == "that":
        new = "that " + ("does " + body if re_words(body)[:1] == ["not"] else body)
    else:
        return text
    added = [w for w in re_words(new) if w not in re_words(body)] + \
        [w for w in set(re_words(new)) if re_words(new).count(w) > re_words(body).count(w) and w in re_words(body)]
    if not set(added) <= REWORD[gloss] or [w for w in re_words(body) if w not in re_words(new)]:
        return text                     # (never a word outside the table, never a word of the part lost)
    return lead + new


def _say(parts, i, text):
    """The edit in place: glossing reads its `said` dict (the seam's `parts`) right after order()."""
    parts[i] = text


def _may_reword(i, words, editable):
    w = words[i]
    return editable is not None and i in editable and w["evidence"].get("chose") != "name" and not w.get("named") \
        and w["unit"].get("kind") != "name"

# Each behind its own switch, OFF until the A/B on its languages says it is better (TODOs/IMPLEMENTED-a0.8.7-order.md).

LEFTOVERS_BY_HEAD = True    # (a) a case word that follows its noun said before it, never doubled beside the span's own
#                             preposition (tr 43 "would rub against the animal onto")

# The languages whose case words follow their noun (hayvanın üstüne, घर पर, 家の前に): said before it in English
CASE_AFTER = {"tr", "hi", "ja", "ko"}
# What the English gloss says for a case word: a preposition, alone or as a fixed group
PREP_EN = {"on", "onto", "in", "into", "over", "under", "behind", "before", "after", "near", "beside", "inside",
           "above", "below", "between", "among", "across", "around", "against", "through", "with", "for", "like",
           "until", "till", "since", "toward", "towards", "without", "about", "from", "to", "at", "by", "despite",
           "along", "beyond", "upon", "within", "of", "according to", "because of", "instead of", "in front of",
           "next to", "as far as", "up to", "out of", "on top of", "as", "than", "near to", "close to", "far from",
           "away from", "in front"}


def _prep_part(part):
    """Is what the gloss says for a word an English preposition (or a fixed group of them)?"""
    p = (part or "").strip().casefold().strip(".,;:!?…\"”»")
    return p in PREP_EN


def _ends_in_prep(part):
    ws = re_words(part)
    return bool(ws) and (ws[-1] in PREP_EN or " ".join(ws[-2:]) in PREP_EN or " ".join(ws[-3:]) in PREP_EN)


def re_words(text):
    import re
    return re.findall(r"[\w']+", (text or "").casefold())


def _nominal(w):
    """A word a case word can govern: nothing in it said as a verb (its English is no "to …", it has no tense or
    person: the parse's VERB alone is not trusted, gümüş "silver" is parsed one), not a grammar word that marks
    something."""
    import glossphrase
    if w.get("absorbed") is not None or w.get("marker") not in (None, "") or w.get("aux") or \
            w["upos"] in ("ADP", "SCONJ", "CCONJ", "AUX"):
        return False
    f = w.get("feats")
    if f is None:
        f = glossphrase.features(w["endings"])
    return not ((w["equivalent"] or "").startswith("to ") or f.get("tense") or f.get("person"))


def _case_words_first(code, gloss, order, words, parts):
    """(a) In a language whose case words follow their noun, a word the gloss says as an English preposition (üstüne
    "onto") that stands right after a nominal word is said before that word and the nominal words said before it
    (hayvanın üstüne: "onto the animal"); never a verb's (geldikten sonra), never across a verb or another case word."""
    out = list(order)
    for i in list(order):
        w = words[i]
        if not _prep_part(parts.get(i)) or _verbish(w) or (w["unit"].get("kind") == "grammar" and
                                                           w.get("marker") not in (None, "")):
            continue                    # (a grammar word with its marker: _postpositions' own)
        if w.get("upos") == "ADV" and (parts.get(i) or "").strip().casefold() in ("before", "after", "ago", "later",
                                                                                   "earlier", "afterwards"):
            continue                    # bir hafta önce "a week ago": a time adverb, not a case word (gibi, as ADV, is)
        k = out.index(i)
        start = k
        while start > 0:
            j = out[start - 1]
            if not parts.get(j) or not _nominal(words[j]) or _prep_part(parts.get(j)):
                break
            start -= 1
        if start < k and not parts[out[start]].casefold().startswith("of "):
            out = out[:start] + [i] + out[start:k] + out[k + 1:]
        #                                 (yalağın içinde "of trough in": its "of" is the case word's; never "in of")
    return out


def _no_doubled_prep(moved, seq, parts):
    """(a) A case word moved before its noun is not said where the part just before it already ends on a preposition
    (the translation's "would rub against" + "onto the animal": "would rub against the animal")."""
    said = [i for i in seq if parts.get(i)]
    drop = {i for n, i in enumerate(said) if i in moved and n and len(re_words(parts[said[n - 1]])) > 1 and
            _ends_in_prep(parts[said[n - 1]])}  # (a lone "on" before "like": two case words, both said)
    return [i for i in seq if i not in drop]


# (a) for the Romance languages, under the same switch: an object clitic stands before its verb (mi guardava, l'aveva
# creata); English says the object after the verb ("looked me", "had created it")
CLITIC_AFTER = False        # (a) for a Romance language: an object clitic said after its verb (it 13 "while looked me");
#                             its own switch: the one Italian line it reaches was read worse (one reader) or the same
CLITIC_FIRST = {"it", "es", "fr", "ca"}
OBJECT_EN = {"me", "him", "her", "it", "us", "them", "you", "myself", "himself", "herself", "itself", "ourselves",
             "yourself", "yourselves", "themselves", "to me", "to him", "to her", "to us", "to them", "to you"}


def _clitics_after(seq, words, parts):
    """(a) An object clitic (the parse's obj or iobj, a PRON the gloss says as an English object pronoun) said before
    the verb the parse hangs it on is said right after that verb, never across another verb's word."""
    out = list(seq)
    for i in list(seq):
        w = words[i]
        if w["upos"] != "PRON" or (w.get("deprel") or "").split(":")[0] not in ("obj", "iobj") or \
                (parts.get(i) or "").strip().casefold() not in OBJECT_EN:
            continue
        heads = _heads(w)
        k = out.index(i)
        v = next((j for j in out[k + 1:] if words[j]["upos"] == "VERB" and _own_id(words[j]) & heads and
                  parts.get(j)), None)
        if v is None:
            continue
        between = out[k + 1:out.index(v)]
        if any(words[j]["upos"] == "VERB" for j in between):
            continue
        out.remove(i)
        out.insert(out.index(v) + 1, i)
    return out


POSSESSOR_AFTER = True      # (b) a possessor said with "of" stands after what it possesses (tr 94 "of currycomb the
#                             steady" -> "the steady … of currycomb"); Persian's ezafe is never touched

GEN_FIRST = {"tr", "hi", "ja", "ko"}    # the possessor before the possessed (kaşağının tıkırtısı, राम का घर, 父の家)


def _own_id(w):
    ud = w.get("_ud") or ([], [])
    return set(x for x in ud[0] if x)


def _heads(w):
    ud = w.get("_ud") or ([], [])
    return set(x for x in (ud[1] if len(ud) > 1 else []) if x)


POSSESSIVE_EN = {"my", "your", "his", "her", "its", "our", "their", "his/her"}


def _head_next(i, out, words, parts):
    """The genitive's head said after it with nothing but nominal words between, itself a noun's part (not "of …",
    not a preposition's)."""
    k = out.index(i)
    for j in out[k + 1:]:
        q = parts.get(j)
        if q and (not _nominal(words[j]) or re_words(q)[:1] and re_words(q)[0] in PREP_EN):
            return False
        if _own_id(words[j]) & _heads(words[i]):
            return True
    return False


def _possessor_after(seq, words, parts, editable=None):
    """(b) Each group said "of …" (the genitive's own "of currycomb", or a separate "of" with the words it takes, as
    _postpositions gives राम का: "of Ram") moved after the word it possesses: its head by the parse where the head is
    in the chunk and said as no verb, else the run of nominal words that follows it."""
    out = list(seq)
    for i in list(seq):
        p = (parts.get(i) or "").strip().casefold()
        if p and not (p.startswith("of ") or p == "of") and _may_reword(i, words, editable) and \
                any(e.get("key") == "of" for e in words[i]["endings"]) and _nominal(words[i]) and \
                not re_words(p)[0] in POSSESSIVE_EN and "'s" not in p and _head_next(i, out, words, parts):
            _say(parts, i, reword("en", "of", parts[i]))   # derenin "stream": its genitive said
            p = parts[i].casefold()
        if not (p.startswith("of ") or p == "of"):
            continue
        k = out.index(i)
        grp = [i]
        if p == "of":                   # a separate "of": it takes the nominal words said after it, up to a noun
            n = k + 1                   # (सामाजिक रूढ़ियों का "of social conventions")
            while n < len(out) and (not parts.get(out[n]) or _nominal(words[out[n]]) and
                                    not _prep_part(parts.get(out[n]))):
                grp.append(out[n])
                n += 1
                if parts.get(out[n - 1]) and words[out[n - 1]]["upos"] in ("NOUN", "PROPN", "PRON"):
                    break
            if len(grp) == 1:
                continue
        end = k + len(grp)
        hs = set().union(*(_heads(words[g]) for g in grp))
        head = next((j for j in out[end:] if _own_id(words[j]) & hs), None)
        if head is not None:
            if not _nominal(words[head]) or _prep_part(parts.get(head)):
                continue                # kimin yaptığı "of who" + a verb: a clause; yalağın içinde "of trough" + "in":
                #                         the case word's own (never "in of trough"); left as they stand
            last = out.index(head)
        else:
            last = end - 1
            while last + 1 < len(out) and (not parts.get(out[last + 1]) or _nominal(words[out[last + 1]]) and
                                           not _prep_part(parts.get(out[last + 1])) and
                                           not (parts.get(out[last + 1]) or "").casefold().startswith("of")):
                last += 1
        if last < end:
            continue
        out = out[:k] + out[end:last + 1] + grp + out[last + 1:]
    return out


NEGATION_PLACED = True      # (d) a negation word said where English says it: after the verb's first auxiliary (hi 21
#                             "last not is" -> "is not last"), never twice (घर नहीं भेजा "did not send home not")

NEG_BEFORE_VERB = {"hi"}    # a separate negation before the verb (न, नहीं, मत)
NEG_EN = {"not", "no"}
NEVER_EN = {"never", "not", "n't", "nothing", "nobody", "none", "no"}
AUX_EN = {"is", "am", "are", "was", "were", "be", "been", "will", "would", "can", "could", "shall", "should", "may",
          "might", "must", "has", "have", "had", "do", "does", "did"}


def _neg_word(w, part):
    return (part or "").strip().casefold().rstrip(".,;:!?…\"”»'’") in NEG_EN and not _verbish(w) and \
        (w.get("marker") in ("not", "no") or w["upos"] in ("PART", "ADV", ""))


def _negation_placed(code, gloss, order, words, parts, editable=None):
    """(d) The chunk's separate negation (Hindi न / नहीं) taken out before the verbs are ordered, so the verb run stays
    one (टिकते ही न थे: "last" + "is"), and set back where English says it: after the run's auxiliary where one is
    said alone (is not last), else before the verb it stood before.  A negation the verb's own part already says, or
    a "never" beside it, is not said again.  Without a verb after it (क्यों नहीं "why not") it stays."""
    said = [i for i in order if parts.get(i)]
    negs = [i for i in said if _neg_word(words[i], parts[i])]
    if not negs:
        return None
    rest = [i for i in order if i not in negs]
    out = _english_order(code, gloss, rest, words, parts)
    for n in negs:
        k = order.index(n)
        verb = next((i for i in order[k + 1:] if parts.get(i) and _verbish(words[i])), None)
        others = [parts[i] for i in said if i != n]
        if any(set(re_words(p)) & NEVER_EN for p in others):
            continue                    # said already: "did not send", "never"
        if verb is None:
            return None                 # no verb after it: as the chunk stands (why not)
        # the verb run in the output that holds that verb
        at = out.index(verb)
        lo = at
        while lo > 0 and (not parts.get(out[lo - 1]) or _verbish(words[out[lo - 1]])):
            lo -= 1
        while lo < at and not parts.get(out[lo]):
            lo += 1                     # (a word that says nothing, ही, at the run's edge is not the run's)
        hi_ = at
        while hi_ + 1 < len(out) and (not parts.get(out[hi_ + 1]) or _verbish(words[out[hi_ + 1]])):
            hi_ += 1
        run = out[lo:hi_ + 1]
        aux = next((i for i in run if parts.get(i) and len(re_words(parts[i])) == 1 and
                    re_words(parts[i])[0] in AUX_EN), None)
        lead = [i for i in ([verb] + run) if parts.get(i) and len(re_words(parts[i])) > 1 and
                re_words(parts[i])[0] in AUX_EN]
        mark = re.search(r"[.,;:!?…\"”»'’]+$", parts[n].strip())
        if mark and not _may_reword(n, words, editable):
            return None                 # "not”": the closing mark would travel with it; as it stood
        if aux is None and lead and _may_reword(lead[0], words, editable):
            new = reword("en", "not_inside", parts[lead[0]])          # was able: was not able
            if new != parts[lead[0]]:
                _say(parts, lead[0], new)
                _carry_mark(out, n, mark, words, parts, editable)
                continue                # (the run as it stands, the negation said inside its part)
        eq = (words[verb]["equivalent"] or "").casefold()
        bare = eq.startswith("to ") and parts[verb].strip().casefold().rstrip(".,;:!?…\"”»'’") == eq[3:].strip()
        if aux is None and not lead and bare and _may_reword(verb, words, editable):
            #                             (only the bare verb its own entry gives: never "did not met")
            f = words[verb].get("feats")
            if f is None:
                import glossphrase
                f = glossphrase.features(words[verb]["endings"])
            new = reword("en", "do_not", parts[verb], past=bool(f.get("tense") and "past" in str(f.get("tense"))) or
                         any(e.get("key") in ("habitual", "past") for e in words[verb]["endings"]),
                         third=str(f.get("person") or "").startswith("he"))
            if new != parts[verb]:
                _say(parts, verb, new)  # live: did not live (hi 44)
                _carry_mark(out, n, mark, words, parts, editable)
                continue
        if aux is None and lead:
            return None                 # "will give" may not be reworded here: never "not will give", as it stood
        if aux is not None:
            run = [aux, n] + [i for i in run if i != aux]       # last is -> is not last
        else:
            run.insert(run.index(verb), n)                        # not live: before the verb it stood before
        out = out[:lo] + run + out[hi_ + 1:]
    return out


def _carry_mark(out, n, mark, words, parts, editable):
    """A negation said inside another part: its closing mark (”) goes to the chunk's last said part."""
    if not mark:
        return
    last = [i for i in out if parts.get(i) and i != n]
    if last and _may_reword(last[-1], words, editable):
        _say(parts, last[-1], parts[last[-1]].rstrip() + mark.group(0))


MODALS_EN = {"can", "could", "should", "must", "may", "might"}


def _modal_first(seq, words, parts):
    """(d) Inside a Hindi verb run, a modal said alone (सकना "can") said before the verb it follows (दे सकते: can
    give)."""
    out = list(seq)
    said = [i for i in out if parts.get(i)]
    for a, b in zip(said, said[1:]):
        if words[b]["upos"] == "AUX" and re_words(parts[b]) and set(re_words(parts[b])) <= MODALS_EN and \
                _verbish(words[a]) and words[a]["upos"] == "VERB":
            k = out.index(b)
            out.pop(k)
            out.insert(out.index(a), b)
    return out


def _no_doubled_neg(seq, words, parts):
    """(d) A separate "not" is left out where another part already says the negation (did not send, never)."""
    said = [i for i in seq if parts.get(i)]
    drop = set()
    for n in said:
        if _neg_word(words[n], parts[n]) and any(set(re_words(parts[i])) & NEVER_EN for i in said if i != n and
                                                 i not in drop):
            drop.add(n)
    return [i for i in seq if i not in drop]


# (c) PARTICIPLE_TEXT (above): a participle said as a clause ("had broken", "not seem") before its noun, after the noun
# with "that" (tr 41 "the currycomb that had broken"); a one-word one (crying) stays

PARTICIPLE_FIRST = {"tr", "hi", "ja", "ko"}
PARTICIPLE_KEYS = {"who", "which is", "which", "reported"}     # görünmeyen, sevdiğimiz, kırılmış kaşağı


def _participle_after(seq, words, parts, editable):
    """(c) Each participle the parse hangs on a noun after it in the chunk (acl), said in more than one word, moved
    after that noun and the words between them, its part opened by "that" (a "not …" by "that does not …").  Only a
    part that is not the translation's own is reworded; without leave to reword (the seam gives no borrowed words)
    nothing moves: "the currycomb had broken" would read as the sentence's own verb."""
    out = list(seq)
    for i in list(seq):
        w = words[i]
        p = parts.get(i) or ""
        if not p or (w.get("deprel") or "").split(":")[0] != "acl" or not _may_reword(i, words, editable) or \
                not (any(e.get("key") in PARTICIPLE_KEYS for e in w["endings"]) or
                     (w.get("feats") or {}).get("VerbForm") == "Part") or \
                len(re_words(p)) < 2 or re_words(p)[0] in ("that", "which", "who", "while", "by"):
            continue
        hs = _heads(w)
        k = out.index(i)
        head = next((j for j in out[k + 1:] if _own_id(words[j]) & hs), None)
        if head is None or not _nominal(words[head]) or _prep_part(parts.get(head)):
            continue
        last = out.index(head)
        if any(parts.get(j) and not _nominal(words[j]) for j in out[k + 1:last]):
            continue                    # a verb between: not this noun's
        new = reword("en", "that", p)
        if new == p:
            continue
        _say(parts, i, new)
        out = out[:k] + out[k + 1:last + 1] + [i] + out[last + 1:]
    return out


GERMAN_CLAUSE = True        # (e) German's verb-final clause (dass, weil, ob, wenn, a relative) and its verb bracket
#                             (hat … gesehen) said in English order, by the parse: "who he immediately began to take
#                             off", "the teacher had to come closer"

VERB_LAST = {"de"}
REL_LEMMAS = {"der", "die", "das", "welcher", "welche", "welches", "was", "wer", "wo", "wie", "warum", "wohin",
              "woher", "womit", "worauf", "wofür", "wobei", "worüber"}
ADV_BEFORE = ("ADV",)


def _de_verb(w):
    return w["upos"] in ("VERB", "AUX") and w.get("absorbed") is None


def _german_clause(seq, words, parts):
    """(e) Inside one chunk, never across chunks.  A chunk that opens a subordinate clause (a subordinator the parse
    marks, or a relative pronoun first) with its verbs at the end: those verbs said finite-first (aufgesetzt hatte:
    "had" + "drawn up") right after its subject and the adverbs that follow it (or after the opening word where the
    subject is the relative itself).  A main clause with a finite auxiliary before the verb it belongs to at the
    chunk's end (musste der Lehrer näher kommen): that verb said right after the auxiliary, the auxiliary left out
    where the verb's part already says it (had to + had to come), the subject that follows the auxiliary said before
    it (not in a question)."""
    said = [i for i in seq if parts.get(i)]
    if len(said) < 3:
        return seq
    out = list(seq)
    tail = []
    for i in reversed(said):
        if _de_verb(words[i]):
            tail.insert(0, i)
        else:
            break
    lead = said[0]
    lw = words[lead]
    sub = (lw["upos"] == "SCONJ" or
           lw["upos"] == "PRON" and (lw.get("lemma") or "").casefold() in REL_LEMMAS and
           any((words[i].get("deprel") or "").startswith("acl") for i in tail))
    question = (parts[said[-1]] or "").rstrip().endswith("?")
    if sub and tail and len(tail) < len(said) - 1:
        run = list(reversed(tail))      # German says the finite verb last: English first
        rest = [i for i in out if i not in tail]
        rs = [i for i in rest if parts.get(i)]
        subj = next((k for k, i in enumerate(rs) if k and (words[i].get("deprel") or "").startswith("nsubj")), None)
        at = subj if subj is not None else 0
        while at + 1 < len(rs) and words[rs[at + 1]]["upos"] in ADV_BEFORE:
            at += 1
        pos = rest.index(rs[at]) + 1
        return rest[:pos] + run + rest[pos:]
    if not sub and not question and len(tail) == 1 and words[tail[0]]["upos"] == "VERB":
        v = tail[0]
        def bracket_aux(i):
            w = words[i]
            if w["upos"] != "AUX" or not (w.get("deprel") or "").startswith("aux") or \
                    not set(re_words(parts[i])) <= AUX_EN | {"to", "going", "able", "been", "being", "not"}:
                return False            # "they are", "he/she can": the part says a person, not an auxiliary alone
            return not (_own_id(words[v]) and _heads(w)) or bool(_own_id(words[v]) & _heads(w))
        aux = next((i for i in said[:-1] if bracket_aux(i)), None)
        if aux is None or said.index(aux) + 1 == said.index(v):
            return seq
        out = [i for i in out if i != v]
        k = out.index(aux)
        aw, vw = set(re_words(parts[aux])), set(re_words(parts[v]))
        out.insert(k + 1, v)
        if aw and aw <= vw:
            out.remove(aux)             # "had to" + "had to come": the verb's part says it
            k -= 1
        nxt = [i for i in out[k + 2:] if parts.get(i) and words[i]["upos"] not in ("DET", "ADJ", "NUM")]
        before = said[:said.index(aux)]
        if nxt and (words[nxt[0]].get("deprel") or "").startswith("nsubj") and \
                not any((words[i].get("deprel") or "").startswith("nsubj") for i in before):
            # the subject after the auxiliary (jetzt hat K gesehen; musste der Lehrer): before the verb, with its
            # article and adjectives said before it
            s0 = out.index(nxt[0])
            lo = s0
            while lo > k + 2 and words[out[lo - 1]]["upos"] in ("DET", "ADJ", "NUM") and parts.get(out[lo - 1]):
                lo -= 1
            grp = out[lo:s0 + 1]
            out = [i for i in out if i not in grp]
            vat = out.index(aux) if aux in out else out.index(v)
            out = out[:vat] + grp + out[vat:]
        return out
    return seq


def _no_twice(seq, words, parts):
    """(e) Two verb parts side by side that say the same (ich unhöflich bin: "is" + "is") said once."""
    said = [i for i in seq if parts.get(i)]
    drop = {b for a, b in zip(said, said[1:]) if _de_verb(words[a]) and _de_verb(words[b]) and
            parts[a].strip().casefold() == parts[b].strip().casefold()}
    return [i for i in seq if i not in drop]


def order(code, gloss, order, words, parts, borrowed=None):
    """The seam's first call: the chunk's words in the order the gloss says them (see the module's docstring).
    `borrowed` (the words whose part is the translation's own words), where the caller gives it, lets a rule change
    the wording of a part that is not borrowed (was able -> was not able); without it no part's text is changed."""
    bc = languages.get_or_default(code).code.split(".")[0]
    import glossphrase
    if gloss in GLOSS_VERB_FINAL and bc not in glossphrase.VERB_FINAL and (GLOSS_VERB_LAST or GLOSS_EZAFE):
        ed = None if borrowed is None else {i for i in order if i not in borrowed}
        out = list(order)
        if GLOSS_EZAFE and gloss in GLOSS_EZAFE_LANGS:
            out = _gloss_ezafe(out, words, parts, ed)
        if GLOSS_VERB_LAST:
            out = _gloss_verb_last(out, words, parts, ed)
        return out
    editable = None if borrowed is None or gloss not in REWORD else {i for i in order if i not in borrowed}
    if UNKNOWN_NOMINAL:                 # the words a case word hangs on, marked in a copy (never the caller's records)
        gov = set().union(*[_ud_ids(words[i])[1] for i in order if words[i].get("upos") == "ADP"] or [set()])
        mark = lambda i, w: dict(w, _governed=True) if i in order and _ud_ids(w)[0] & gov else w
        words = [mark(i, w) for i, w in enumerate(words)] if isinstance(words, list) else \
            {i: mark(i, w) for i, w in words.items()}   # (glossing gives a list; the tests a dict)
    first = _postpositions(code, gloss, order, words, parts)
    #   (a parse-bound take-back, पत्नी पर taking back only what the parse hangs on पत्नी, was tried on the hi-en 150
    #    and taken out: the parse leaves adjectives unhung, "Today | from | three days", "a harsh | in | voice")
    moved = set()
    if LEFTOVERS_BY_HEAD and bc in CASE_AFTER and gloss == "en":
        again = _case_words_first(code, gloss, first, words, parts)
        moved = {i for i in again if again.index(i) < first.index(i)}
        first = again
    neg = _negation_placed(code, gloss, first, words, parts, editable if NEGATION_TEXT else None) if NEGATION_PLACED and bc in NEG_BEFORE_VERB and \
        gloss == "en" else None
    out = neg if neg is not None else _english_order(code, gloss, first, words, parts)
    if GERMAN_CLAUSE and bc in VERB_LAST and gloss == "en":
        out = _no_twice(_german_clause(out, words, parts), words, parts)
    if NEGATION_PLACED and neg is None and bc in NEG_BEFORE_VERB and gloss == "en":
        out = _no_doubled_neg(out, words, parts)
    if NEGATION_PLACED and bc in NEG_BEFORE_VERB and gloss == "en":
        out = _modal_first(out, words, parts)
    if moved:
        out = _no_doubled_prep(moved, out, parts)
    if CLITIC_AFTER and bc in CLITIC_FIRST and gloss == "en":
        out = _clitics_after(out, words, parts)
    if POSSESSOR_AFTER and bc in GEN_FIRST and gloss == "en":
        out = _possessor_after(out, words, parts, editable if POSSESSOR_TEXT else None)
    if PARTICIPLE_TEXT and bc in PARTICIPLE_FIRST and gloss == "en" and editable:
        out = _participle_after(out, words, parts, editable)
    import glossphrase
    if gloss == "en" and bc in glossphrase.VERB_FINAL:
        if BE_IMPERATIVE:
            out = _be_imperative(out, words, parts, editable)
        if MANNER_AFTER:
            out = _manner_after(out, words, parts)
        if GEN_PRON_CASE and editable:
            out = _gen_pron_case(out, words, parts, editable)
        if VERBAL_NOUN_CASE and editable:
            out = _verbal_noun_case(out, words, parts, editable)
        if COMPOUND_POSTPOSITION:
            out = _compound_postposition(out, words, parts)
        if NEG_INFINITIVE:
            out = _neg_infinitive(out, words, parts)
        if WH_FIRST:
            out = _wh_first(out, words, parts)
    return out


POSTPOSITION_FIRST = True   # around_span: a case word completion adds after a span is said before the piece it governs
#                             (hi 16 «द्वार पर» "the door on" -> "on the door"); text languages CASE_AFTER, less
POSTPOSITION_UNREAD = {"ja"}  # the ones not read yet (Japanese joins on its own read)


_LEAD_WORDS = {"the", "a", "an", "this", "that", "these", "those", "my", "your", "his", "her", "its", "our", "their",
               "his/her", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "some", "many",
               "every", "each", "all", "no", "very"}


_TIME_WORDS = {"later", "today", "now", "then", "soon", "before", "after", "afterwards", "ago", "earlier", "here",
               "there", "tonight", "tomorrow", "yesterday", "once", "again"}


def _fold_tok(t):
    return re.sub(r"[^\w'/]", "", t.casefold())


def around_span(code, gloss, pre, toks, post, units):
    """The seam's second call: the small words completion adds around a span.  With POSTPOSITION_FIRST, in a text
    language whose case words follow their noun (CASE_AFTER), a trailing word that is an English preposition and comes
    from a grammar unit is said before the words of the unit it follows (the span's own words for it, and the articles,
    possessives and numbers before them; the span's start where they are not found), never after a verb's; a capital
    that opened the span moves to it, and a closing mark stays last."""
    if not (POSTPOSITION_FIRST and gloss == "en" and code and toks and post):
        return pre, toks, post
    bc = languages.get_or_default(code).code.split(".")[0]
    if bc not in CASE_AFTER or bc in POSTPOSITION_UNREAD:
        return pre, toks, post
    toks, post = list(toks), list(post)
    for word in list(post):
        bare = word.strip(".,;:!?…\"”»")
        if not _prep_part(bare):
            continue
        p = next((k for k, u in enumerate(units) if (u.get("unit") or {}).get("kind") == "grammar" and
                  (u.get("phrase") or "").strip().casefold() == bare.casefold()), None)
        if p is None:
            continue
        h = next((k for k in range(p - 1, -1, -1) if (units[k].get("unit") or {}).get("kind") != "grammar"), None)
        head = units[h] if h is not None else None
        if head is None or head.get("verb"):
            continue                    # never after a verb's case word (आने से "by coming": the verb's own)
        hw = [w for w in re.findall(r"[\w'/]+", (head.get("phrase") or "").casefold()) if w not in _LEAD_WORDS]
        if not hw or hw[0] in _TIME_WORDS:
            continue                    # बाद में "Later": a time word takes no case word of its own
        at = next((k for k, t in enumerate(toks) if _fold_tok(t) == hw[0]), None)
        if at is None:
            continue                    # its noun's word not in the span (लाख चेष्टा की "I tried a million"): left
        # the words of the units just before it in the chunk (its adjectives, a noun joined by and) go with it
        near = set()
        for k in range(h - 1, -1, -1):
            u = units[k]
            if u.get("verb"):
                break
            near |= set(re.findall(r"[\w'/]+", (u.get("phrase") or "").casefold()))
        while at > 0 and (_fold_tok(toks[at - 1]) in _LEAD_WORDS or _fold_tok(toks[at - 1]) in near):
            at -= 1
        while at > 0 and _fold_tok(toks[at]) in ("and", "or"):    # "drivers and washers": the first noun too,
            at -= 1                     # however its unit says it
            while at > 0 and _fold_tok(toks[at - 1]) in _LEAD_WORDS:
                at -= 1
        mark = word[len(word.rstrip(".,;:!?…\"”»")):]
        post.remove(word)
        if mark:                        # the span's closing mark, given to the trailing word by completion
            if post:
                post[-1] += mark
            else:
                toks[-1] += mark
        if at == 0 and toks[0][:1].isupper() and toks[0] != "I" and (head.get("unit") or {}).get("kind") != "name":
            toks[0] = toks[0][:1].lower() + toks[0][1:]
            bare = bare[:1].upper() + bare[1:]
        toks.insert(at, bare)
    return pre, toks, post


# ------------------------------------------------------------------ the verb-final rules (Hindi diagnosis, hi 24-137)
# General for every VERB_FINAL text language; each behind its own switch, off until read.
SUBJECT_QUANT = True        # (i) a lone quantifier first in the chunk (कितने ही "many") is the subject, before the verb
MANNER_AFTER = True         # (ii) a manner participle said before the main verb after it (दौड़ा हुआ आया "came running")
GEN_PRON_CASE = True        # (iii, wording) a case word after a genitive pronoun: "by their grace", "above you"
VERBAL_NOUN_CASE = False    # (iv, wording) a case word after a verbal noun: "from drinking it"
COMPOUND_POSTPOSITION = False  # (diag-b 105) से … दूर: the compound postposition's second word before its first
UNKNOWN_NOMINAL = True      # (diag-b 123) a word no entry explains (the parse's VERB a guess) is no verb for order
NEG_INFINITIVE = True       # (diag-b 37) a negation after an infinitive (its verb in the next chunk) before it
WH_FIRST = True             # (diag-b 5) a question word said before the subject it follows (वही क्यों "why ... he")
PARTICIPLE_TAKEN = False    # (hi 146) a case word's take-back takes a participle the parse hangs on its noun with it
TAKE_BACK_NP = True         # (diag-b 120) a case word's take-back stops at a noun said with its own determiner
BE_IMPERATIVE = True        # (v) a negated "be" with its predicate before it: "not be angry" ("do not" with the wording)

QUANT_EN = {"many", "some", "all", "several", "few", "most", "both", "each", "everyone", "everybody", "someone",
            "somebody", "nobody", "none", "others"}
MANNER_VERBS = {"came", "come", "comes", "coming", "went", "go", "goes", "going", "arrived", "returned", "ran", "run",
                "left", "fled", "rushed", "walked", "started", "start", "began", "begin", "kept", "keep", "set off"}
POSS_OBJ = {"my": "me", "your": "you", "his": "him", "her": "her", "its": "it", "our": "us", "their": "them",
            "his/her": "him/her"}


def _ud_ids(w):
    mine, heads = w.get("_ud") or ([], [])
    return set(x for x in mine if x), set(x for x in heads if x)


def _lone_quantifier(w, part, words, order):
    """(i) A quantifier (कितने ही "many") first in the chunk that the parse hangs on no noun of the chunk: the noun it
    would count is left out, it is the subject itself."""
    ws = re_words(part)
    if not ws or ws[0] not in QUANT_EN or w.get("upos") not in ("DET", "NUM", "PRON", "ADJ") or \
            (w.get("deprel") or "").split(":")[0] in ("obj", "iobj", "obl", "advmod", "xcomp"):
        return False                    # (बहुत "much", the object: never the subject)
    _m, heads = _ud_ids(w)
    nouns = set().union(*[_ud_ids(words[k])[0] for k in order if words[k].get("upos") in ("NOUN", "PROPN")] or [set()])
    return not (heads & nouns)


def _manner_after(seq, words, parts):
    """(ii) A participle said as one -ing word right before the verb it goes with, and not before a noun, after that
    verb: "running came" -> "came running"."""
    said = [i for i in seq if parts.get(i)]
    for a, b in zip(said, said[1:]):
        ws = re_words(parts[a])
        if len(ws) == 1 and ws[0].endswith("ing") and words[a].get("upos") == "VERB" and \
                _verbish(words[b]) and words[b].get("upos") in ("VERB", "AUX") and \
                (re_words(parts[b])[-1:] and re_words(parts[b])[-1] in MANNER_VERBS):
            #                             (a verb of going or starting: came running, started crying; never
            #                              "do Arriving", a converb before its verb)
            out = [i for i in seq if i != a]
            out.insert(out.index(b) + 1, a)
            return out
    return seq


def _object_form(part):
    p = (part or "").strip()
    return POSS_OBJ.get(p.casefold())


def _gen_pron_case(seq, words, parts, editable):
    """(iii, wording) A genitive pronoun said right before the case word that governs it: "their" + "by the grace" ->
    "by their grace"; "your" + "above" -> "above you"."""
    out = list(seq)
    said = [i for i in out if parts.get(i)]
    for p, a in zip(said, said[1:]):
        if words[p].get("upos") != "PRON" or _object_form(parts[p]) is None or words[a].get("upos") != "ADP":
            continue
        if not (_may_reword(p, words, editable) and _may_reword(a, words, editable)):
            continue
        if not (_ud_ids(words[a])[1] & _ud_ids(words[p])[0]):
            continue                    # the case word hangs on another noun (उनके हाथ में "in their hand")
        k = said.index(a)
        if k + 1 < len(said) and words[said[k + 1]].get("upos") in ("NOUN", "PROPN"):
            continue                    # a noun after it is the pronoun's (उसकी याद के बाद "after his memory")
        ws = parts[a].split()
        if len(ws) >= 3 and ws[0].casefold() in PREP_EN and ws[1].casefold() == "the":
            _say(parts, a, " ".join([ws[0], parts[p].strip()] + ws[2:]))
            _say(parts, p, "")
        elif _prep_part(parts[a]):
            _say(parts, p, _object_form(parts[p]))
            out.remove(a)
            out.insert(out.index(p), a)
    return out


def _gerund(verb):
    v = verb.casefold()
    if v.endswith("ie"):
        return verb[:-2] + "ying"
    if v.endswith("e") and not v.endswith(("ee", "ye", "oe")) and v != "be":
        return verb[:-1] + "ing"
    if len(v) <= 4 and re.fullmatch(r"[^aeiou]*[aeiou][^aeiouwxy]", v):
        return verb + verb[-1] + "ing"
    return verb + "ing"


def _verbal_noun_case(seq, words, parts, editable):
    """(iv, wording) A case word after a verbal noun ("to drink" + "from"), with the genitive pronoun before it
    ("its"): "from drinking it"."""
    out = list(seq)
    said = [i for i in out if parts.get(i)]
    for v, a in zip(said, said[1:]):
        pv = parts[v].strip()
        if not (pv.casefold().startswith("to ") and len(pv.split()) == 2 and words[v].get("upos") == "VERB" and
                words[a].get("upos") == "ADP" and _prep_part(parts[a])):
            continue
        if not _may_reword(v, words, editable):
            continue
        k = said.index(v)
        p = said[k - 1] if k and words[said[k - 1]].get("upos") == "PRON" and _object_form(parts[said[k - 1]]) else None
        if p is not None and not _may_reword(p, words, editable):
            continue
        _say(parts, v, _gerund(pv.split()[1]))
        grp = [a, v] + ([p] if p is not None else [])
        if p is not None:
            _say(parts, p, _object_form(parts[p]))
        first = min(out.index(x) for x in grp)
        rest = [x for x in out if x not in grp]
        out = rest[:first] + grp + rest[first:]
        return out
    return out


def _be_imperative(seq, words, parts, editable):
    """(v) A chunk said as its predicate, a negation and a bare "be" (नाराज़ न होओ, the parse making the predicate a
    subject): the negation and "be" first, the predicate after: "not be angry"; with the wording, "do not be"."""
    said = [i for i in seq if parts.get(i)]
    bes = [i for i in said if (parts[i].strip().casefold().strip(".,;:!?…\"”»'’") == "be" and _verbish(words[i]))]
    negs = [i for i in said if _neg_word(words[i], parts[i])]
    if len(bes) != 1 or len(negs) != 1:
        return seq
    be, n = bes[0], negs[0]
    others = [i for i in said if i not in (be, n)]
    if not others or any(_verbish(words[i]) or words[i].get("marker") in ("I", "you", "he/she", "we", "they")
                         for i in others) or said.index(be) < said.index(others[-1]):
        return seq
    if _may_reword(n, words, editable) and re_words(parts[n]) == ["not"]:
        _say(parts, n, "do " + parts[n].strip())
    rest = [i for i in seq if i not in (be, n)]
    at = rest.index(others[0])
    return rest[:at] + [n, be] + rest[at:]


def _compound_postposition(seq, words, parts):
    """(diag-b 105) A compound postposition (से … दूर "away from"): its second word, a case the parse hangs on the
    same noun as the first, said after the noun, goes before the first with the words that modify it (जरा "a little")."""
    out = list(seq)
    said = [i for i in out if parts.get(i)]
    for d in said:
        w = words[d]
        if (w.get("deprel") or "") != "case" or w.get("upos") not in ("ADV", "ADP", "NOUN") or \
                w["unit"].get("kind") == "grammar" or re_words(parts[d]) in (["like"], ["as"]):
            continue                    # (जैसे "like" after a case word is a comparison, no second half)
        head = _ud_ids(w)[1]
        c = next((i for i in said[:said.index(d)] if words[i]["unit"].get("kind") == "grammar" and
                  words[i].get("marker") and _prep_part(parts[i]) and _ud_ids(words[i])[1] & head), None)
        if c is None or not head:
            continue
        k = said.index(d)
        grp = [d]
        while k > 0 and words[said[k - 1]].get("upos") in ("PART", "ADV") and _ud_ids(words[said[k - 1]])[1] & head \
                and said[k - 1] != c:
            grp.insert(0, said[k - 1]); k -= 1
        rest = [i for i in out if i not in grp]
        at = rest.index(c)
        return rest[:at] + grp + rest[at:]
    return out


def _neg_infinitive(seq, words, parts):
    """(diag-b 37) A negation said last, after an infinitive and no verb of its own after it (वह मिलना भी न, the
    finite verb in the next chunk), said before the infinitive."""
    said = [i for i in seq if parts.get(i)]
    if len(said) < 2 or not _neg_word(words[said[-1]], parts[said[-1]]):
        return seq
    n = said[-1]
    inf = next((i for i in reversed(said[:-1]) if parts[i].strip().casefold().startswith("to ") and
                words[i].get("upos") == "VERB"), None)
    if inf is None or any(_verbish(words[i]) and i != inf and not parts[i].startswith("to ") for i in said):
        return seq
    out = [i for i in seq if i != n]
    out.insert(out.index(inf), n)
    return out


WH_EN = {"why", "how", "where", "when"}


def _wh_first(seq, words, parts):
    """(diag-b 5) A question word said right after the subject (वही क्यों "that why") said before it."""
    said = [i for i in seq if parts.get(i)]
    for a, b in zip(said, said[1:]):
        if re_words(parts[b]) and len(re_words(parts[b])) == 1 and re_words(parts[b])[0] in WH_EN and \
                (_is_subject(words[a]) or (words[a].get("deprel") or "").startswith("nsubj")):
            out = [i for i in seq if i != b]
            out.insert(out.index(a), b)
            return out
    return seq


# ------------------------------------------------------------- the gloss language's order (English or any SVO text)
GLOSS_VERB_LAST = False     # a composed line in a verb-final gloss language (fa, tr, hi, ja): the verb run last
GLOSS_EZAFE = False         # Persian: a noun's adjective and possessor after it (بزرگ مهمانی -> مهمانی بزرگ)
GLOSS_VERB_FINAL = {"fa", "tr", "hi", "ja"}
GLOSS_EZAFE_LANGS = {"fa"}
_MARK = re.compile(r"[.,;:!?…\"”»'’)]+$")


def _move_mark(old_last, new_last, parts, editable, words):
    """A closing mark on the part that was last goes to the part now last; without the borrowed call (no part's text
    may change) only when there is none to move."""
    if old_last == new_last:
        return True
    m = _MARK.search(parts[old_last].strip())
    if not m:
        return True
    if editable is None or old_last not in editable or new_last not in editable:
        return False
    _say(parts, old_last, parts[old_last].strip()[:m.start()])
    _say(parts, new_last, parts[new_last].strip() + m.group(0))
    return True


def _main_verb_run(said, words, parts):
    """The line's one main verb and what hangs on it as its run (auxiliary, copula, its negation, a particle);
    None where the line has none or more than one (two clauses keep their order)."""
    verbs = [i for i in said if words[i].get("upos") == "VERB" and
             (words[i].get("deprel") or "").split(":")[0] not in ("amod", "acl", "xcomp")]
    if len(verbs) != 1:
        return None
    v = verbs[0]
    vid = _ud_ids(words[v])[0]
    run = [i for i in said if i == v or (_ud_ids(words[i])[1] & vid and (words[i].get("deprel") or "").split(":")[0]
                                         in ("aux", "cop", "compound") or
                                         _ud_ids(words[i])[1] & vid and _neg_word(words[i], parts[i]))]
    if any(words[i].get("upos") == "SCONJ" or (words[i].get("deprel") or "") == "mark" for i in said):
        return None                     # a subordinate clause inside the chunk: as it stands
    return run


def _gloss_verb_last(seq, words, parts, editable):
    said = [i for i in seq if parts.get(i)]
    run = _main_verb_run(said, words, parts)
    if not run or said[-len(run):] == run:
        return seq
    rest = [i for i in said if i not in run]
    if not _move_mark(said[-1], run[-1], parts, editable, words):
        return seq
    out = [i for i in seq if i not in run]
    k = out.index(rest[-1]) + 1
    return out[:k] + run + out[k:]


def _gloss_ezafe(seq, words, parts, editable):
    """Persian: a noun's adjectives and possessor, said before it in English order, after it (صورت من, مهمانی بزرگ)."""
    out = list(seq)
    for n in [i for i in seq if parts.get(i) and words[i].get("upos") in ("NOUN", "PROPN")]:
        said = [i for i in out if parts.get(i)]
        nid = _ud_ids(words[n])[0]
        k = said.index(n)
        grp = []
        while k > 0:
            x = said[k - 1]
            d = (words[x].get("deprel") or "")
            if _ud_ids(words[x])[1] & nid and (d == "amod" or d.startswith("nmod:poss")):
                grp.insert(0, x); k -= 1
            else:
                break
        if not grp:
            continue
        adj = [i for i in grp if (words[i].get("deprel") or "") == "amod"]
        pos = [i for i in grp if i not in adj]
        new = adj + pos                 # مهمانی بزرگ من: the adjectives, then the possessor
        last_after = new[-1]
        if said[-1] == n and not _move_mark(n, last_after, parts, editable, words):
            continue
        rest = [i for i in out if i not in grp]
        at = rest.index(n) + 1
        out = rest[:at] + new + rest[at:]
    return out


def verb_slot(code, gloss, seq, words, parts):
    """The seam for the gloss language's verb forms: the indices of the line's main verb run where the line ends with
    it (its last slot), whatever form it has today; [] where it does not (a lane for the forms fills this slot)."""
    said = [i for i in seq if parts.get(i)]
    run = _main_verb_run(said, words, parts)
    return run if run and said[-len(run):] == run else []
