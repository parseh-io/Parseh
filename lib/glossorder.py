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
            if not parts.get(out[start - 1]) or _verbish(x) or x.get("marker") is not None or \
                    x["upos"] in ("ADP", "VERB", "AUX", "SCONJ", "CCONJ"):
                break
            start -= 1
        if start < k:
            out = out[:start] + [i] + out[start:k] + out[k + 1:]
    return out


def _verbish(w):
    import glossphrase
    if w.get("absorbed") is not None or w.get("marker") is not None:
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


def order(code, gloss, order, words, parts):
    """The seam's first call: the chunk's words in the order the gloss says them (see the module's docstring)."""
    return _english_order(code, gloss, _postpositions(code, gloss, order, words, parts), words, parts)


def around_span(code, gloss, pre, toks, post, units):
    """The seam's second call: the small words completion adds around a span, placed (today: as they come)."""
    return pre, toks, post
