# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CHOOSER (a0.8.7): a model on this computer asked which of the two translators' shares of a chunk says it better.

Under JOINT (lib/glossing.py) lane A's division gives each chunk its share of each translation and proposes the
stronger (lib/glossdistribute.py).  Where glossing.CHOOSER is on (or PARSEH_CHOOSER=1) and the measured model is on
this computer, a chunk whose two shares differ is put to the model as a question of A or B, in both orders:

    where the two orders give the same share, that share is the chunk's;
    where they do not, the strength's (lane A's proposal) stays.

The question is the one measured (2026-12-24, ~/.cache/parseh-a087-models/choose8b/, the no-thinking arm): the span
lane's chooser question, its system line and its dictionary lines, unchanged; Qwen3's chat with an empty think
block; one letter under the grammar A|B, greedy.  On the 736 development chunks of eleven pairs (no Persian among
them) the strict wrong fell from 129 to 84 (ceiling 45); the two orders agreed in 368 of 507 asked.

ONLY THE MEASURED MODEL ACTS (MEASURED): Qwen3-8B, 4 bits, about 5 GB on disk and 8.5 GB in memory.  The model is
named by PARSEH_CHOOSE_MODEL (a size's name, or the place of a .gguf file); unnamed, it is the measured one where the
models' folder holds it (glossmodel/writing/<file>).  A model that is not the measured one -- the three writing
sizes, a file of the person's own -- does NOTHING: the strength's pick stays, as with the switch off, and no doubt
key is written.  Parseh never fetches it (the owner's word: no new model is fetched without it).

THE ANSWERS ARE KEPT, one file a pair: lexicon/<key>-<gloss>.choose.db, beside the lexicon (a cache, never synced).
A row's key is the model's identity (file name and size), the question's version and the question's whole text, which
holds the sentence, the chunk, the two shares in that order and the dictionary lines: a second run asks nothing.

    gate(code, gloss)   the pair's gap from glossmodelchoose.gate.json: asked only where the strengths are closer
    choose(code, gloss, sentence, chunk, shares, strength_pick, units)
        -> None (no measured model: nothing is said) or
           {"asked", "agreed", "pick", "strength_pick"}       (glossing's doubt record, share.chooser)
"""
import hashlib
import json
import os
import re
import sqlite3
import sys
import threading
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

QUESTION_V = "1"            # the question as measured (choose8b.py nothink); a change empties no file: the key holds it
CONTEXT = 6144
BATCH = 256
CALL_SECONDS = 300          # one letter after a prompt of ~1,100 tokens: 12-45 s measured at load 30-50

# THE MEASURED MODEL.  Pinned as the writing sizes are (lib/glossmodelwrite.py SIZES); it is never fetched by Parseh.
MEASURED = {
    "qwen3-8b": {
        "name": "Qwen3 8B", "repo": "Qwen/Qwen3-8B-GGUF", "revision": "7c41481f",
        "file": "Qwen3-8B-Q4_K_M.gguf", "size": 5027783488,
        "licence": "Apache-2.0", "licence_url": "https://huggingface.co/Qwen/Qwen3-8B/blob/main/LICENSE",
    },
}
DEFAULT = "qwen3-8b"

SYSTEM = ("You check a language learner's gloss: the words that say what one chunk of a sentence means, in this sentence, "
          "close to its words. You answer with one letter.")
GRAMMAR = 'root ::= "A" | "B"'

# THE GATE: data, never a constant here.  glossmodelchoose.gate.json "gap_under" {pair: X}: that pair asks only where
# the two shares' strengths are less than X apart; a pair not listed asks wherever its shares differ (the default).
# PARSEH_CHOOSE_GATE names another file (a measuring run's).
GATE = os.path.join(HERE, "glossmodelchoose.gate.json")


def gate(code, gloss):
    """The pair's gap X, or None (asked wherever the shares differ)."""
    path = os.environ.get("PARSEH_CHOOSE_GATE") or GATE
    try:
        with open(path, encoding="utf-8") as f:
            v = (json.load(f).get("gap_under") or {}).get("%s-%s" % (code, gloss))
    except (OSError, ValueError, AttributeError):
        return None
    return float(v) if isinstance(v, (int, float)) else None


_LOCK = threading.RLock()
_CONNS = {}
_ASKER = {"path": None, "writer": None}
TALLY = {"asked": 0, "kept": 0, "agreed": 0, "changed": 0, "seconds": 0.0}


# ------------------------------------------------------------------ which model

def _named():
    return (os.environ.get("PARSEH_CHOOSE_MODEL") or "").strip()


def model():
    """-> (path, pin) of the measured model on this computer, or (None, why)."""
    name = _named()
    if name and name not in MEASURED:
        if not os.path.isfile(name):
            return None, "not the measured model: %s" % name          # a writing size's name, or nothing there
        pin = next((p for p in MEASURED.values() if os.path.basename(name) == p["file"]), None)
        if pin is None:
            return None, "not the measured model: %s" % os.path.basename(name)
        path = name
    else:
        pin = MEASURED[name or DEFAULT]
        try:
            import glossmodel
            path = os.path.join(glossmodel.FOLDER, "writing", pin["file"])
        except Exception:               # noqa: BLE001
            return None, "no models' folder"
    try:
        size = os.path.getsize(path)
    except OSError:
        return None, "not on this computer"
    if size != pin["size"]:
        return None, "not the measured file (its size differs)"
    return path, pin


# ------------------------------------------------------------------ the question (choose8b.py, unchanged)

def _fold(s):
    return "".join(ch for ch in unicodedata.normalize("NFC", s.casefold())
                   if not unicodedata.category(ch).startswith("M") and ch not in "\u0640\u200b\u200d")


def is_definition(s):
    """A sense that explains rather than translates: a sentence, or more than six words."""
    w = s.split()
    return len(w) > 6 or (s[:1].isupper() and s.rstrip().endswith(".") and len(w) > 3)


def _ro(path):
    try:
        return sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False) \
            if os.path.isfile(path) else None
    except sqlite3.Error:
        return None


class Dicts:
    """The text's dictionaries as the measure read them: the bilingual dict/<key>.db, the own-language
    dict/<key>.own.*.db (not Wikidata's), the corpus lexicon/<key>-<gloss>.corpus.db."""

    def __init__(self, code, gloss):
        import languages
        import lookup
        key = languages.get_or_default(code).key
        d = lookup.DICT_DIR
        self.bil = _ro(os.path.join(d, "%s.db" % key))
        try:
            names = sorted(os.listdir(d))
        except OSError:
            names = []
        self.own = [_ro(os.path.join(d, f)) for f in names
                    if f.startswith(key + ".own.") and f.endswith(".db") and "wikidata" not in f]
        try:
            import glosscorpus
            self.cor = _ro(glosscorpus.path_for(code, gloss))
        except Exception:               # noqa: BLE001
            self.cor = None

    def bil_entries(self, w):
        c = self.bil
        if c is None:
            return []
        ids = [r[0] for r in c.execute("SELECT id FROM entry WHERE headword=? LIMIT 6", (w,))]
        if not ids and w != w.lower():
            ids = [r[0] for r in c.execute("SELECT id FROM entry WHERE headword=? LIMIT 6", (w.lower(),))]
        ids += [r[0] for r in c.execute("SELECT DISTINCT entry_id FROM form WHERE form=? LIMIT 6", (w,))
                if r[0] not in ids]
        if w != w.lower():
            ids += [r[0] for r in c.execute("SELECT DISTINCT entry_id FROM form WHERE form=? LIMIT 6", (w.lower(),))
                    if r[0] not in ids]
        return [c.execute("SELECT headword,pos,sense FROM entry WHERE id=?", (i,)).fetchone() for i in ids[:6]]

    def own_entries(self, w):
        out = []
        for c in self.own:
            if c is None:
                continue
            f = _fold(w)
            lem = [r[0] for r in c.execute("SELECT lemma FROM form WHERE folded=? LIMIT 3", (f,))]
            for key in [f] + [_fold(x) for x in lem]:
                for eid, word, pos in c.execute("SELECT id,word,pos FROM entry WHERE folded=? LIMIT 2", (key,)):
                    gl = [g for (g,) in c.execute("SELECT gloss FROM sense WHERE entry_id=? ORDER BY n LIMIT 3",
                                                  (eid,))]
                    if gl and (word, pos) not in [(a, b) for a, b, _ in out]:
                        out.append((word, pos, gl))
        return out[:3]

    def corpus(self, w):
        if self.cor is None:
            return None
        r = self.cor.execute("SELECT id,n FROM word WHERE folded=?", (_fold(w),)).fetchone()
        if not r:
            return None
        eq = [t for (t,) in self.cor.execute("SELECT text FROM equivalent WHERE word_id=? ORDER BY rank LIMIT 6",
                                             (r[0],))]
        return (r[1], eq) if eq else None

    def lines(self, w):
        out, how = [], ""
        bil = self.bil_entries(w)
        if not bil:                     # no entry, no form row: the longest start of the word that is a headword
            for k in range(len(w) - 1, max(2, int(len(w) * 0.5)) - 1, -1):
                bil = self.bil_entries(w[:k])
                if bil:
                    how = " (no entry for this form; guessed from the word's first %d letters: %s)" % (k, w[:k])
                    break
        for hw, pos, s in bil:
            for line in [x for x in s.split("\n") if x.strip()][:6]:
                mark = "  [definition only]" if is_definition(line) else ""
                out.append("    %s (%s): %s%s" % (hw, pos, line.strip()[:160], mark))
        for word, pos, gl in self.own_entries(w):
            out.append("    [own-language dictionary, definition only] %s (%s): %s"
                       % (word, pos, " | ".join(g[:120] for g in gl)))
        c = self.corpus(w)
        if c:
            out.append("    [seen in %d human translations] %s" % (c[0], ", ".join(c[1])))
        return how, out


WORD = re.compile(r"[^\s\u060c\u061f!.,;:\"'()\u00ab\u00bb\u2014\u2013\-?\u0964\u201c\u201d\u2018\u2019\[\]…]+")
_DICTS = {}


def dict_block(code, gloss, chunk):
    with _LOCK:
        d = _DICTS.get((code, gloss))
        if d is None:
            d = _DICTS[(code, gloss)] = Dicts(code, gloss)
    rows = []
    for w in WORD.findall(chunk):
        try:
            how, ls = d.lines(w)
        except sqlite3.Error:
            how, ls = "", []
        rows.append("  %s%s" % (w, how))
        rows += ls if ls else ["    NOT IN ANY DICTIONARY"]
    return "\n".join(rows)


def own_lines(units):
    """English as the text: each unit's meanings in the learner's language (glossing's senses_any), as measured."""
    out = []
    for u in units:
        out.append("  %s" % " ".join(u.get("words") or [u.get("lemma") or ""]))
        ls = []
        for s in (u.get("senses_any") or [])[:12]:
            t = (s.get("text") or "").strip()
            if not t:
                continue
            if s.get("source") == "own":
                ls.append("    [own-language dictionary, definition only] %s" % t[:120])
            elif s.get("source") == "corpus":
                ls.append("    [seen in human translations] %s" % t[:120])
            else:
                ls.append("    %s (%s): %s%s" % (u.get("lemma"), (u.get("upos") or "").lower(), t[:160],
                                                 "  [definition only]" if is_definition(t) else ""))
        out += ls or ["    NOT IN ANY DICTIONARY"]
    return "\n".join(out)


def _name(code):
    import glossmodelwrite
    return glossmodelwrite.name_of(code)


def question(code, gloss, sentence, chunk, a, b, dictionary):
    return "\n".join([
        "Language of the text: %s. The gloss is in %s." % (_name(code), _name(gloss)), "Sentence: %s" % sentence,
        "Chunk: %s" % chunk, "", "Two translators' glosses for this chunk (each one's share of its translation of the "
        "sentence):", "A: \u201c%s\u201d" % a, "B: \u201c%s\u201d" % b, "",
        "The dictionary, word by word, every sense it holds (\"definition only\" marks a sense that explains the word "
        "rather than translating it: weaker evidence; a lookup by form can also show an unrelated look-alike word, and "
        "a guessed entry may be the wrong word):",
        dictionary, "", "Which gloss says better what this chunk means in this sentence, for a learner: A or B? Answer "
        "with the letter alone."])


def question_last(code, gloss, sentence, chunk, a, b, dictionary):
    """The same question with what does not change first and the two shares last (PARSEH_CHOOSE_PROMPT=2): the
    second order of a chunk then reads only its own last lines, the model's state for the rest kept by the worker.
    NOT the measured question: it replaces it only once scored on the same rows (coordinator 2026-12-25)."""
    return "\n".join([
        "Language of the text: %s. The gloss is in %s." % (_name(code), _name(gloss)), "Sentence: %s" % sentence,
        "Chunk: %s" % chunk, "",
        "The dictionary, word by word, every sense it holds (\"definition only\" marks a sense that explains the word "
        "rather than translating it: weaker evidence; a lookup by form can also show an unrelated look-alike word, and "
        "a guessed entry may be the wrong word):",
        dictionary, "", "Two translators' glosses for this chunk (each one's share of its translation of the "
        "sentence):", "A: \u201c%s\u201d" % a, "B: \u201c%s\u201d" % b, "",
        "Which gloss says better what this chunk means in this sentence, for a learner: A or B? Answer "
        "with the letter alone."])


def _question():
    return question_last if os.environ.get("PARSEH_CHOOSE_PROMPT") == "2" else question


def orders():
    """2 (the measured default): both orders, the model's share only where they agree.  PARSEH_CHOOSE_ORDERS=1: one
    order, the strength's share listed first, its answer taken (40 of the 45 kept at half the calls on the
    development rows, with 25 new wrongs against 13)."""
    return 1 if os.environ.get("PARSEH_CHOOSE_ORDERS") == "1" else 2


def prompt(user):
    """Qwen3's chat, the think block empty (as the door runs Qwen3 for glosses)."""
    return ("<|im_start|>system\n%s<|im_end|>\n<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n"
            "<think>\n\n</think>\n\n" % (SYSTEM, user))


# ------------------------------------------------------------------ the kept answers

def path_for(code, gloss):
    import glosslexicon
    return glosslexicon.path_for(code, gloss)[:-3] + ".choose.db"


def _conn(code, gloss):
    path = path_for(code, gloss)
    with _LOCK:
        c = _CONNS.get(path)
        if c is not None and os.path.isfile(path):
            return c
        os.makedirs(os.path.dirname(path), exist_ok=True)
        c = sqlite3.connect(path, check_same_thread=False)
        c.execute("PRAGMA synchronous = OFF")
        c.execute("CREATE TABLE IF NOT EXISTS asked (key TEXT PRIMARY KEY, answer TEXT NOT NULL, used INTEGER NOT NULL)")
        c.commit()
        _CONNS[path] = c
        return c


def _key(pin, text):
    whole = {"model": [pin["file"], pin["size"]], "v": QUESTION_V, "q": text}
    return hashlib.sha256(json.dumps(whole, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _kept(code, gloss, key):
    try:
        with _LOCK:
            r = _conn(code, gloss).execute("SELECT answer FROM asked WHERE key = ?", (key,)).fetchone()
    except (sqlite3.Error, OSError):
        return None
    return r[0] if r else None


def _keep(code, gloss, key, answer):
    try:
        with _LOCK:
            c = _conn(code, gloss)
            c.execute("INSERT OR REPLACE INTO asked VALUES (?, ?, ?)", (key, answer, time.time_ns()))
            c.commit()
    except (sqlite3.Error, OSError):
        pass


def rows(code, gloss):
    if not os.path.isfile(path_for(code, gloss)):
        return []
    with _LOCK:
        return [{"key": k, "answer": a} for k, a in
                _conn(code, gloss).execute("SELECT key, answer FROM asked ORDER BY used").fetchall()]


def close_all():
    with _LOCK:
        for c in _CONNS.values():
            try:
                c.close()
            except sqlite3.Error:
                pass
        _CONNS.clear()
        for d in _DICTS.values():
            for c in [d.bil, d.cor] + list(d.own):
                if c is not None:
                    try:
                        c.close()
                    except sqlite3.Error:
                        pass
        _DICTS.clear()


# ------------------------------------------------------------------ the asking

def _ask_letter(path, text):
    """One letter from the model at `path` (glossmodelwrite's worker, a context of CONTEXT) -> "A", "B" or None."""
    import glossmodelwrite
    with _LOCK:
        w = _ASKER["writer"]
        if w is None or _ASKER["path"] != path:
            close_writer()
            w = glossmodelwrite.Writer(path, context=CONTEXT, sequences=1, batch=BATCH)
            _ASKER.update(path=path, writer=w)
    got = w._ask({"op": "write", "prompt": text, "grammar": GRAMMAR, "most": 2, "stop": "", "special": True},
                 CALL_SECONDS)
    ans = str(got.get("text") or "").strip()[:1]
    return ans if ans in ("A", "B") else None


def close_writer():
    with _LOCK:
        w = _ASKER.get("writer")
        _ASKER.update(path=None, writer=None)
    if w is not None:
        try:
            w.close()
        except Exception:               # noqa: BLE001
            pass


def _plain(s):
    return " ".join(re.sub(r"[\s.,;:!?\"'\u201c\u201d\u00ab\u00bb]+", " ", str(s or "")).casefold().split())


def choose(code, gloss, sentence, chunk, shares, strength_pick, units):
    """shares: {provider: {"text", "unexpressed"}} (two); strength_pick: lane A's proposal's provider; units: the
    chunk's units ({"words", "lemma", "upos", "senses_any"}).  -> None where no measured model is here, else
    {"asked", "agreed", "pick", "strength_pick"}."""
    path, pin = model()
    if path is None:
        return None
    said = {p: s for p, s in (shares or {}).items() if not s.get("unexpressed") and str(s.get("text") or "").strip()}
    out = {"asked": False, "agreed": None, "pick": None, "strength_pick": strength_pick}
    if len(said) != 2 or strength_pick not in said or len({_plain(s["text"]) for s in said.values()}) < 2:
        return out
    x = gate(code, gloss)
    if x is not None:
        try:
            if abs(float(said[strength_pick].get("strength")) - float(
                    next(v for p, v in said.items() if p != strength_pick).get("strength"))) >= x:
                return out              # the strengths far enough apart: the strength's share, not asked
        except (TypeError, ValueError):
            pass
    first, second = sorted(said)
    dictionary = own_lines(units) if str(code).split(".")[0] == "en" else dict_block(code, gloss, chunk)
    picks = []
    t0 = time.monotonic()
    other = second if strength_pick == first else first
    pairs = ((first, second), (second, first)) if orders() == 2 else ((strength_pick, other),)
    ask = _question()
    for a, b in pairs:
        text = prompt(ask(code, gloss, sentence, chunk, said[a]["text"], said[b]["text"], dictionary))
        key = _key(pin, text)
        ans = _kept(code, gloss, key)
        if ans is None:
            try:
                ans = _ask_letter(path, text)
            except Exception:           # noqa: BLE001  the model could not answer: the strength stays
                close_writer()
                ans = None
            if ans is None:
                return out
            _keep(code, gloss, key, ans)
            TALLY["asked"] += 1
        else:
            TALLY["kept"] += 1
        picks.append(a if ans == "A" else b)
    TALLY["seconds"] += time.monotonic() - t0
    out["asked"] = True
    if len(picks) == 1:                 # one order: its answer is the pick; agreement is not known (null)
        out["pick"] = picks[0]
        TALLY["changed"] += picks[0] != strength_pick
        return out
    out["agreed"] = picks[0] == picks[1]
    if out["agreed"]:
        out["pick"] = picks[0]
        TALLY["agreed"] += 1
        TALLY["changed"] += picks[0] != strength_pick
    return out
