# SPDX-License-Identifier: GPL-3.0-or-later
"""Local dictionary evidence for a pending ASR review, using the readers' resolver.

Dictionary absence/failure and punctuation never mean an unknown word. A miss
is a review cue, not an assertion that a name or rare word is incorrect.

A NAME IS NO MISTAKE FOR NOT BEING IN A DICTIONARY (a0.8.11): a word it lacks that the glosser's own reading takes for
a name -- lib/glossunits.py, with the names the transcript repeats (glossing._repeated_names), or a capital inside a
sentence -- is counted as "name" and not as a miss, so the check does not list it.  A name that may itself be misheard
is still offered: by Whisper's own low score, as any word is, and where the same transcript writes one much like it
more often (Canelli nine times, Kanelli once): that one stays a miss and says which (`near_name`).
"""
from collections import Counter, OrderedDict
import threading
import traceback
import unicodedata


def lexical(text):
    return any(unicodedata.category(c)[0] in "LN" for c in text)


def form(text):
    return "".join(c for c in unicodedata.normalize("NFC", text).casefold()
                   if unicodedata.category(c)[0] in "LNM")


def name_form(text):
    """A name as it is compared with another: its letters before an apostrophe's ending (Tom'un, Ziri's: Tom, Ziri)."""
    for mark in "'’":
        head = text.strip("'’\"“”").split(mark)[0]
        if len(form(head)) > 1:
            text = head
    return form(text)


def near(a, b):
    """Are these two spellings of one name: a letter apart, two in a long name?  One that only goes on where the
    other stops is the same name with an ending (Mary, Marye)."""
    if a == b or min(len(a), len(b)) < 4 or abs(len(a) - len(b)) > 2 or a.startswith(b) or b.startswith(a):
        return False
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1] <= (2 if min(len(a), len(b)) >= 8 else 1)


def spoken_of(s):
    """What the review's card needs of a hit the spoken pass made (lib/spoken.py), cut to size: the word it was read as and why,
    its pieces and its other readings, its sound."""
    def text(v, n=200):
        return str(v or "")[:n]
    out = {"kind": text(s.get("kind"), 20), "as": text(s.get("as")), "why": text(s.get("why"), 300),
           "sound": text(s.get("sound"), 80), "sound_kind": text(s.get("sound_kind"), 20)}
    if s.get("same"):
        out["same"] = True
    if s.get("parts"):
        out["parts"] = [text(p, 80) for p in s["parts"][:6]]
    if s.get("pieces"):
        out["pieces"] = [{"text": text(p.get("text"), 40), "role": text(p.get("role"), 40), "note": text(p.get("note"), 300)}
                         for p in s["pieces"][:4] if isinstance(p, dict)]
    if s.get("readings"):
        out["readings"] = [{"as": text(r.get("as")), "why": text(r.get("why"), 300)} for r in s["readings"][:4] if isinstance(r, dict)]
    return out


class Resolver:
    def __init__(self, language):
        self.language = language
        self.cache = OrderedDict()
        self.lock = threading.RLock()

    def lookup(self, text):
        import lookup
        text = text[:400]
        with self.lock:
            if text in self.cache:
                self.cache.move_to_end(text)
                return self.cache[text]
        try:
            # a transcript is speech: the dictionary reads a word that way where it can (lib/spoken.py), and says so on the hit
            raw = lookup.look_up(self.language, text, register="spoken")
            if raw is None:
                result = {"state": "unavailable", "words": []}
            else:
                rows = []
                for row in raw["words"][:24]:
                    hits = [dict({"headword": str(h.get("headword", ""))[:200],
                                  "pos": str(h.get("pos", ""))[:80],
                                  "note": str(h.get("note", ""))[:200],
                                  "senses": [str(s)[:300] for s in h.get("senses", [])[:3] if str(s).strip()]},
                                 **({"spoken": spoken_of(h["spoken"])} if h.get("spoken") else {}))
                            for h in row.get("hits", [])[:4]]
                    rows.append({"word": row["word"][:400], "hits": hits,
                                 "tried": [str(t)[:200] for t in row.get("tried", [])[:6]]})
                meaningful = [row for row in rows if lexical(row["word"])]
                state = ("not-word" if not lexical(text) else
                         "found" if meaningful and all(any(h["senses"] for h in r["hits"]) for r in meaningful)
                         else "missing")
                source = raw.get("source") or {}
                result = {"state": state, "words": rows,
                          "senses_language": source.get("senses_lang") or lookup.SENSES_LANG,
                          "source": str(source.get("source") or source.get("name") or "Installed dictionary")[:200]}
        except Exception:  # dictionary trouble must never discard ASR or model output
            result = {"state": "failed", "words": []}
        with self.lock:
            self.cache[text] = result
            if len(self.cache) > 2048:
                self.cache.popitem(last=False)
        return result

    def word(self, text, previous="", following=""):
        result = self.lookup(text)
        if result["state"] != "missing":
            return result
        # Reuse natural lookup's join_next rules (e.g. a separated Persian
        # negative prefix). Only a meaning for the complete joined form can
        # rescue a miss; a neighbour's own meaning cannot.
        for joined in (previous + " " + text if previous else "",
                       text + " " + following if following else ""):
            if not joined or len(joined) > 400:
                continue
            contextual = self.lookup(joined)
            rows = [r for r in contextual["words"] if form(r["word"]) == form(joined)
                    and any(h["senses"] for h in r["hits"])]
            if rows:
                return dict(contextual, state="found", words=rows, contextual=True)
        return result

    def enrich(self, evidence, cancelled=lambda: False):
        counts = {"found": 0, "missing": 0, "unavailable": 0, "failed": 0, "not-word": 0, "name": 0}
        for segment in evidence["segments"]:
            words = segment["words"]
            for i, word in enumerate(words):
                if cancelled():
                    return False
                result = self.word(word["text"], words[i-1]["text"] if i else "",
                                   words[i+1]["text"] if i+1 < len(words) else "")
                word["dictionary_state"] = result["state"]
                word["dictionary_miss"] = result["state"] == "missing"
                counts[result["state"]] += 1
        if counts["missing"]:
            if cancelled():
                return False
            named = self.names(evidence, cancelled)
            if named is None:
                return False
            counts["name"], counts["missing"] = named, counts["missing"] - named
        evidence["dictionary"] = dict(counts, language=self.language)
        return True

    def names(self, evidence, cancelled=lambda: False):
        """The misses that are names, taken off the misses -> how many (None: cancelled).  Anything that goes wrong
        leaves every miss a miss."""
        try:
            return self._names(evidence, cancelled)
        except Exception:               # noqa: BLE001  the check is the worse for it, never lost
            traceback.print_exc()
            return 0

    def _names(self, evidence, cancelled):
        import glossing
        import glossunits
        import languages
        L = languages.get_or_default(self.language)
        cased = L.script in glossing.CASED_SCRIPTS and not L.noun_capitals
        rows = []                       # (the words of a segment that has a miss, where each stands, its text)
        for segment in evidence["segments"]:
            if not any(w["dictionary_miss"] for w in segment["words"]):
                continue
            text, local, places = segment["text"], 0, []
            for w in segment["words"]:
                at = text.find(w["text"], local) if w["text"] else -1
                places.append((at, at + len(w["text"])))
                local = places[-1][1] if at >= 0 else local
            rows.append((segment["words"], places, text))
        if cancelled():
            return None
        said = glossing._repeated_names(L.code, L.key.partition(".")[2] or None,
                                        [{"key": i, "sentence": r[2]} for i, r in enumerate(rows)])
        capitals, found = set(), []
        for words, places, text in rows:
            if cancelled():
                return None
            units = glossunits.units(self.language, text, register="spoken", names=said or None)
            for w, (a, b) in zip(words, places):
                if not w["dictionary_miss"] or a < 0:
                    continue
                u = next((u for u in units if any(p[0] < b and a < p[1] for p in u["pieces"])), None)
                named = bool(u and u["kind"] == "name" and
                             (u.get("sure") or u.get("certainty") != "guessed" or cased))
                first = next((k for k in range(a, b) if text[k].isalnum()), a)
                if cased and text[first].isupper() and glossunits._inside(text, first):
                    capitals.add(name_form(w["text"]))
                found.append((w, named))
        names = [w for w, named in found if named or name_form(w["text"]) in capitals]
        times = Counter(name_form(w["text"]) for w in names)
        n = 0
        for w in names:
            own = name_form(w["text"])
            other = next((o for o, k in times.most_common() if k > times[own] and near(own, o)), None)
            if other:
                w["near_name"] = next(x["text"] for x in names if name_form(x["text"]) == other).strip(".,;:!?…\"«»“”()")
                continue
            w["dictionary_state"], w["dictionary_miss"] = "name", False
            n += 1
        return n
