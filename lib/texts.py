# SPDX-License-Identifier: GPL-3.0-or-later
"""TEXTS AND THE SENTENCE STORE (a0.8.7, part B; the contract is docs/texts.md).

    import texts
    texts.split(text, code) -> [[sentence, ...], ...]          # paragraphs of sentences, as a new book's draft cuts them
    texts.chunks(sentences, code, variety=None) -> [[chunk, ...], ...]
                                                        # each sentence in sense groups, by THE cut a book added and
                                                        # glossed by Parseh gets: lib/draft.py _cut_all (the analyzer's
                                                        # help where Settings chose it, a variety's own lists)
    texts.sentence_hash(code, gloss, s) -> 20 hex        # the store's name for a sentence in a pair

    texts.new_text(text, code, gloss, variety=None, title=None) / read_text(folder, id) / list_texts() / delete_text
    texts.sentence(code, gloss, s) -> record or None     # the sentence store
    texts.keep_sentence(code, gloss, s, record, source)  # a translation and a gloss keep each other; a person's stays
    texts.gloss_sentences(code, gloss, sentences, source, variety=None) -> task id or None (all kept already)
    texts.name_sentences / unname / sources / tidy      # who names a sentence, and the daily tidy-up

THE ONE DOOR FOR "A TEXT -> ITS CHUNKS".  A text on the shelf and a dictionary entry's definitions and examples are cut
here and nowhere else, so they are cut exactly as a book is: the same paragraphs and sentences (draft.paragraphs,
draft.sentences) and the same chunks (draft._cut_all, way "phrase": the add pages' "sense groups").  Nothing here
cuts by its own rules.
"""
import hashlib
import json
import os
import re
import secrets
import time
import traceback

import draft
import languages
import onewriter
import tasks

STORE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "texts")   # a harness points it
TEXT_V = 1
SENTENCE_V = 1
KIND = "textgloss"      # the task that glosses sentences here
UNNAMED_DAYS = 30       # a sentence nothing names is removed after this many days (docs/texts.md)
# one writer at a time of the shelf and its sentences, of this process and of any other Parseh on the folder
_LOCK = onewriter.At(lambda: os.path.join(STORE, ".texts.lock"))

WAY = "phrase"          # sense groups (chunker.WAYS); a book's own default is one chunk a sentence


def split(text, code=None):
    """The text as paragraphs of sentences, the draft's own cut: a blank line ends a paragraph (a text with none is
    taken a line to a paragraph), a run of terminators ends a sentence, and an abbreviation of the text's language
    (`code`) ends none; with no code, one of any language (draft.sentences)."""
    out = []
    for p in draft.paragraphs(text or ""):
        ss = draft.sentences(p, code)
        if ss:
            out.append(ss)
    return out


# A TEXT GLOSSED BEFORE ITS SENTENCES WERE CUT OTHERWISE.  The store names a sentence by its words, so an update that
# moves where one ends (a0.8.11: every language's abbreviations, not only these titles) hid the gloss kept for it, a
# correction made in it too.  Up to a0.8.10 a text was cut by split_before(), frozen here: never add a word to it.
_TITLES_BEFORE = frozenset("Mr Mrs Ms Messrs Dr St Prof Sig Sig.ra Sig.na Dott Dott.ssa Avv Ing Hr Fr Hrn MM Mme Mlle "
                           "Sr Sra Srta Dra Sres Dña".split())
RECUT = "its sentences are cut better now"                  # why Gloss again would do better (better())


def split_before(text):
    """The text as paragraphs of sentences, as a0.8.7 to a0.8.10 cut them: read, never used for a new gloss."""
    out = []
    for p in draft.paragraphs(text or ""):
        ss, start = [], 0
        for m in draft._SENT.finditer(p):
            rest = p[m.end():].lstrip()
            if rest[:1].islower():
                continue
            if m.group() == ".":
                tok = draft._LAST_TOKEN.search(p[start:m.start()])
                if tok and (len(tok.group()) == 1 and tok.group().isalnum() or rest[:1].isupper()
                            and tok.group().lstrip("(\"'«“‘¿¡") in _TITLES_BEFORE):
                    continue
            ss.append(p[start:m.end()].strip())
            start = m.end()
        ss = [x for x in ss + [p[start:].strip()] if x]
        out.append(ss or [p])
    return out


def shown(text, code, gloss):
    """The sentences a text is shown by -> (paragraphs of sentences, which): `which` is "" for today's split; "before"
    for a0.8.10's, where every sentence of it is glossed and not every one of today's (the two are never mixed in one
    text); "held" for a0.8.10's where a sentence only it has was corrected, by a person or in a review: Gloss again
    leaves that one, so the text stays as it is cut.  Nothing is written.  `code` as code_of gives it."""
    now, before = split(text, code), split_before(text)
    if now == before:
        return now, ""
    flat = lambda paras: [x for para in paras for x in para]        # noqa: E731
    recs = {x: sentence(code, gloss, x) or {} for x in flat(now) + flat(before)}
    whole = lambda paras: all(recs[x].get("chunks") for x in flat(paras))       # noqa: E731
    fixed = lambda a, b: any(_corrected(recs[x]) for x in set(flat(a)) - set(flat(b)))      # noqa: E731
    if not whole(before):
        return now, ""
    held = fixed(before, now)
    if whole(now) and not (held and not fixed(now, before)):
        return now, ""
    return before, "held" if held else "before"


def to_gloss(text, code, gloss, again=False):
    """The sentences a press of Gloss acts on, as paragraphs: those shown, and for Gloss again today's split, unless a
    correction holds the text to the one it has."""
    paras, which = shown(text, code, gloss)
    return split(text, code) if again and which == "before" else paras


def chunks(sentences, code, variety=None):
    """Each sentence cut into its chunks, as a book added and glossed by Parseh is cut (draft._cut_all)."""
    return draft._cut_all(list(sentences), code, WAY, variety)


# THE LANGUAGE GUESSED when a text is pasted (docs/texts.md): by its script first, and for a script several languages
# share, by their commonest little words and letters.  Always shown and changeable: a guess, never a verdict.
_LATIN_WORDS = {
    "en": "the and of to a in is it you that was for on are with as i his they be at have this from or by not but "
          "what all were we when your can said there an which do their if will up other about out many then them "
          "these so some her would make like him into time has look two more go see no way could my than been "
          "who its now people day did get come made may part",
    "it": "il di che è e la per un in non una sono mi ho lo ma ti le si ha con cosa se io come da ci questo qui hai "
          "sei del bene era mio solo gli tutto della mia anche al alla nel",
    "fr": "le de un à être et en avoir que pour dans ce il qui ne sur se pas plus pouvoir par je avec tout faire son "
          "mettre autre on mais nous comme ou si leur y dire elle avant deux bien où même prendre aussi celui donner "
          "du au les des est une",
    "de": "der die und in den von zu das mit sich des auf für ist im dem nicht ein eine als auch es an werden aus er "
          "hat dass sie nach wird bei einer um am sind noch wie einem über einen so zum war haben nur oder aber vor "
          "zur bis mehr durch man ich",
    "es": "de la que el en y a los se del las un por con no una su para es al lo como más o pero sus le ha me si sin "
          "sobre este ya entre cuando todo esta ser son dos también fue había era muy años hasta desde está mi",
    "ca": "de la que el i a les en un per amb no una els es del al com més però va ha seu també ser hi ja fins quan "
          "són tot molt sobre entre",
    "tr": "bir ve bu da de için ile çok ne o ben sen ama gibi daha var mı mi en kadar sonra şey her olarak değil "
          "bana beni onu ona benim senin biz siz onlar ki ya",
}
_LATIN_SETS = {k: set(v.split()) for k, v in _LATIN_WORDS.items()}
_LATIN_LETTERS = {"tr": "ğışçöü", "de": "äöüß", "es": "ñ¿¡", "ca": "ŀ·ç", "fr": "çœàâêëîïôûù", "it": "àèéìòù"}


def guess(text):
    """The language a pasted text is most likely in -> its code, or None where nothing in it says."""
    t = text or ""
    n = lambda pat: len(re.findall(pat, t))             # noqa: E731
    arabic, deva = n(r"[\u0600-\u06ff\u0750-\u077f]"), n(r"[\u0900-\u097f]")
    kana, han = n(r"[\u3040-\u30ff]"), n(r"[\u3400-\u4dbf\u4e00-\u9fff]")
    latin = n(r"[A-Za-z\u00c0-\u024f]")
    best = max(arabic, deva, kana + han, latin)
    if best == 0:
        return None
    if best == arabic:
        return "fa" if n(r"[پچژگ]") or (n(r"[یک]") > n(r"[يك]")) else "ar"
    if best == deva:
        return "hi"
    if best == kana + han:
        return "ja" if kana else "zh"
    words = re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", t.lower())
    score = {k: sum(1 for w in words if w in v) for k, v in _LATIN_SETS.items()}
    for k, letters in _LATIN_LETTERS.items():
        score[k] += 0.5 * sum(t.lower().count(c) for c in letters)
    got = max(score, key=lambda k: score[k])
    return got if score[got] > 0 else "en"


def sentence_hash(code, gloss, s):
    """sha256 of "code:gloss:" and the sentence with its spaces made single and its ends trimmed, 20 hex."""
    norm = re.sub(r"\s+", " ", s or "").strip()
    return hashlib.sha256(("%s:%s:%s" % (code, gloss, norm)).encode("utf-8")).hexdigest()[:20]


# ------------------------------------------------------------------ where
def code_of(code, variety=None):
    """The code a sentence is keyed by: the variety's (ar.egy) where the text is in one, else the language's."""
    L = languages.get_or_default(code)
    if variety and L.variety_of(variety):
        return "%s.%s" % (L.code, variety.strip().lower())
    return L.code


def folder_of(code, variety=None):
    """A text's folder: the language's (persian), and <folder>-<variety> (arabic-egy) for a variety."""
    L = languages.get_or_default(code)
    if variety and L.variety_of(variety):
        return "%s-%s" % (L.folder, variety.strip().lower())
    return L.folder


def _pair_dir(code, gloss):
    return os.path.join(STORE, "sentences", "%s-%s" % (code, gloss))


def _touch(p):
    """Sync is told of the write at once (lib/synctouch.py): its change log records it a moment later and the
    partners are nudged, as for every other store (the scan before each sync would find it too, but later)."""
    try:
        import synctouch
        synctouch.touch(p)
    except Exception:                   # noqa: BLE001 -- the scan finds it
        pass


def _write(p, doc):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(tmp, p)
    if not p.endswith("sources.json"):
        _touch(p)


def _read(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


# ------------------------------------------------------------------ a text
_ID = re.compile(r"[0-9a-f]{12}")


def _title(text, code):
    t = re.sub(r"\s+", " ", text or "").strip()
    first = (split(text, code) or [[t]])[0]
    t = " ".join(first[:2]) if first else t
    return t if len(t) <= 60 else t[:59].rstrip() + "…"


def _paras(text, code, gloss, variety):
    c = code_of(code, variety)
    return [[sentence_hash(c, gloss, x) for x in para] for para in split(text, c)]


TEXT_MAX = 20000                        # characters: a text is something short; a longer one is a book (Add a book)


def _short(text):
    if len(text or "") > TEXT_MAX:
        raise ValueError("A text is something short: at most %s characters. Make a longer one a book (Add a book)."
                         % format(TEXT_MAX, ","))
    return text


def new_text(text, code, gloss, variety=None, title=None):
    """A text kept on the shelf -> its record."""
    _short(text)
    now = time.time()
    rec = {"v": TEXT_V, "id": secrets.token_hex(6), "code": languages.get_or_default(code).code,
           "variety": (variety or None) and (variety.strip().lower() if languages.get_or_default(code).variety_of(
               variety) else None),
           "gloss": gloss, "title": (title or "").strip() or _title(text, code), "made": now, "changed": now,
           "text": text, "paras": _paras(text, code, gloss, variety)}
    with _LOCK:
        _write(os.path.join(STORE, folder_of(code, rec["variety"]), rec["id"] + ".json"), rec)
    return rec


def read_text(folder, tid):
    if not _ID.fullmatch(tid or "") or "/" in folder or folder.startswith("."):
        return None
    return _read(os.path.join(STORE, folder, tid + ".json"))


def change_text(folder, tid, text=None, title=None, code=None, variety=None, gloss=None):
    """A text's words, title or language changed -> its record (moved to its language's folder)."""
    with _LOCK:
        rec = read_text(folder, tid)
        if rec is None:
            raise KeyError("no such text")
        if code is not None:
            rec["code"] = languages.get_or_default(code).code
            rec["variety"] = variety if variety and languages.get_or_default(code).variety_of(variety) else None
        if gloss is not None:
            rec["gloss"] = gloss
        if text is not None:
            rec["text"] = _short(text)
        if title is not None:
            rec["title"] = title.strip() or _title(rec["text"], rec["code"])
        rec["paras"] = _paras(rec["text"], rec["code"], rec["gloss"], rec.get("variety"))
        rec["changed"] = time.time()
        new = folder_of(rec["code"], rec.get("variety"))
        _write(os.path.join(STORE, new, tid + ".json"), rec)
        if new != folder:
            os.remove(os.path.join(STORE, folder, tid + ".json"))
            _touch(os.path.join(STORE, folder, tid + ".json"))
        return rec


def delete_text(folder, tid):
    with _LOCK:
        if read_text(folder, tid) is None:
            return False
        os.remove(os.path.join(STORE, folder, tid + ".json"))
        _touch(os.path.join(STORE, folder, tid + ".json"))
        return True


def list_texts():
    """Every text on the shelf, the newest change first."""
    out = []
    if not os.path.isdir(STORE):
        return out
    for folder in sorted(os.listdir(STORE)):
        d = os.path.join(STORE, folder)
        if folder == "sentences" or not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if f.endswith(".json") and _ID.fullmatch(f[:-5]):
                r = _read(os.path.join(d, f))
                if r:
                    out.append(dict(r, folder=folder))
    out.sort(key=lambda r: -(r.get("changed") or 0))
    return out


def text_sentences(rec, again=False):
    """[(hash, sentence)] of a text, in order, as it is shown (shown()); `again`, as Gloss again glosses it."""
    c = code_of(rec["code"], rec.get("variety"))
    return [(sentence_hash(c, rec["gloss"], x), x) for para in to_gloss(rec.get("text") or "", c, rec["gloss"], again)
            for x in para]


def _named_by(rec):
    """The hashes a text names: those in its file, and its sentences by today's split and by a0.8.10's.  Its file keeps
    the split of the day it was kept: a gloss made since by another would be removed as nobody's."""
    c = code_of(rec["code"], rec.get("variety"))
    return {h for para in rec.get("paras") or () for h in para} | {
        sentence_hash(c, rec["gloss"], x) for paras in (split(rec.get("text") or "", c), split_before(rec.get("text")))
        for para in paras for x in para}


# ------------------------------------------------------------------ the sentence store
def sentence(code, gloss, s):
    """The kept record of a sentence in a pair (code as code_of gives it), or None."""
    return _read(os.path.join(_pair_dir(code, gloss), sentence_hash(code, gloss, s) + ".json"))


def keep_sentence(code, gloss, s, record, source):
    """Write a sentence's record: a translation added keeps the chunks, chunks added keep the translation, and a
    person's chunks are never written over by Parseh's.  `source` names it (sources())."""
    h = sentence_hash(code, gloss, s)
    p = os.path.join(_pair_dir(code, gloss), h + ".json")
    with _LOCK:
        old = _read(p) or {"v": SENTENCE_V, "s": re.sub(r"\s+", " ", s).strip(), "chunks": []}
        new = dict(old)
        if record.get("chunks") and not (old.get("by") == "person" and record.get("by") != "person"):
            for k in ("chunks", "by", "made"):
                if k in record:
                    new[k] = record[k]
                else:
                    new.pop(k, None)
            new.pop("reviewed", None)
        if record.get("translation"):
            new["translation"] = record["translation"]
        new["at"] = time.time()
        _write(p, new)
        if source:
            _name([h], code, gloss, source)
    return new


def keep_missing(code, gloss, records, source):
    """Records another of the person's devices holds, each kept AS IT IS there and only where this copy has no chunks
    for the sentence: the same file on both, so sync finds nothing to settle."""
    kept = []
    with _LOCK:
        for r in records if isinstance(records, list) else ():
            if not (isinstance(r, dict) and isinstance(r.get("s"), str) and r["s"].strip() and r.get("chunks")
                    and isinstance(r["chunks"], list) and all(isinstance(c, dict) for c in r["chunks"])):
                continue
            if not (sentence(code, gloss, r["s"]) or {}).get("chunks"):
                h = sentence_hash(code, gloss, r["s"])
                _write(os.path.join(_pair_dir(code, gloss), h + ".json"), r)
                kept.append(h)
        if kept and source:
            _name(kept, code, gloss, source)


def _index_path(code, gloss):
    return os.path.join(_pair_dir(code, gloss), "sources.json")


def _index(code, gloss):
    d = _read(_index_path(code, gloss)) or {}
    return {"sources": dict(d.get("sources") or {}), "unnamed": dict(d.get("unnamed") or {})}


def _name(hashes, code, gloss, source):
    with _LOCK:
        ix = _index(code, gloss)
        have = set(ix["sources"].get(source) or ())
        ix["sources"][source] = sorted(have | set(hashes))
        for h in hashes:
            ix["unnamed"].pop(h, None)
        _write(_index_path(code, gloss), ix)


def name_sentences(code, gloss, hashes, source):
    """`source` (dictionary:<entry id>) names these sentences: the tidy-up keeps them while it does."""
    _name(list(hashes), code, gloss, source)


def unname(code, gloss, source):
    """`source` names nothing any more (an entry removed)."""
    with _LOCK:
        ix = _index(code, gloss)
        if ix["sources"].pop(source, None) is not None:
            _write(_index_path(code, gloss), ix)


def _text_refs():
    """{"<code>-<gloss>": {hash, ...}} named by the texts on this copy."""
    out = {}
    for r in list_texts():
        pair = "%s-%s" % (code_of(r["code"], r.get("variety")), r["gloss"])
        out.setdefault(pair, set()).update(_named_by(r))
    return out


def sources(code, gloss, h):
    """Who names a sentence on this copy: its texts (text:<folder>/<id>), counted from the texts themselves, and the
    entries the index lists (dictionary:<entry id>)."""
    out = set(src for src, hs in _index(code, gloss)["sources"].items() if h in hs and not src.startswith("text:"))
    for r in list_texts():
        if "%s-%s" % (code_of(r["code"], r.get("variety")), r["gloss"]) == "%s-%s" % (code, gloss) and \
                h in _named_by(r):
            out.add("text:%s/%s" % (r["folder"], r["id"]))
    return sorted(out)


def _text_alive(src):
    folder, _s, tid = src[len("text:"):].partition("/")
    return read_text(folder, tid) is not None


# THE TIDY-UP'S REMOVAL, here only.  None: the file is removed.  The server sets it to a function (uid, path) that
# removes the file while sync holds the unit and drops its row from the change log without a tombstone
# (synclog.drop_here), so sync never sends the removal.
REMOVE = None


def remove_here(uid, path):
    """What the server sets REMOVE to: the file goes while sync holds the unit, and the change log forgets the unit
    with no tombstone, so sync never sends the removal (a partner that still holds it may send it back)."""
    import synclock
    import synclog
    with synclock.sync_write(uid):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        synclog.drop_here(uid)


def tidy(now=None):
    """THE DAILY TIDY-UP, the same rule on every install: a sentence no text and no entry on this copy names is noted
    with the time; one still unnamed UNNAMED_DAYS later is removed, here only (never sent by sync) -> the removed,
    as "<code>-<gloss>/<hash>"."""
    now = time.time() if now is None else now
    gone = []
    root = os.path.join(STORE, "sentences")
    if not os.path.isdir(root):
        return gone
    refs = _text_refs()
    with _LOCK:
        for pair in sorted(os.listdir(root)):
            d = os.path.join(root, pair)
            if not os.path.isdir(d) or "-" not in pair:
                continue
            code, gloss = pair.rsplit("-", 1)
            ix = _index(code, gloss)
            named = set(refs.get(pair) or ())
            for src, hs in ix["sources"].items():
                if not src.startswith("text:"):
                    named.update(hs)
            for f in sorted(os.listdir(d)):
                if not f.endswith(".json") or f == "sources.json":
                    continue
                h = f[:-5]
                if h in named:
                    ix["unnamed"].pop(h, None)
                    continue
                since = ix["unnamed"].setdefault(h, now)
                if now - since >= UNNAMED_DAYS * 86400:
                    if REMOVE is None:
                        os.remove(os.path.join(d, f))
                    else:
                        REMOVE("textsent:%s/%s" % (pair, h), os.path.join(d, f))
                    ix["unnamed"].pop(h, None)
                    gone.append("%s/%s" % (pair, h))
            for src in [k for k in ix["sources"] if k.startswith("text:") and not _text_alive(k)]:
                ix["sources"].pop(src)
            _write(_index_path(code, gloss), ix)
    return gone


# ------------------------------------------------------------------ glossing here
def _stamp(code, gloss, variety):
    """Core's lexicon stamp: the dictionaries, the rules and the packs a word is compiled from."""
    try:
        import glosslexicon
        return glosslexicon.sources_stamp(languages.get_or_default(code).code, gloss)
    except Exception:                   # noqa: BLE001
        return ""


_HERE = {}                              # (code, gloss, variety) -> (when, levels, stamp, can): asked once a minute


def here(code, gloss, variety=None):
    """What this install glosses the pair with now -> (levels, stamp, can): the levels Parseh would use, core's
    lexicon stamp, and whether it can gloss the pair here at all (never on another device: it sends a job)."""
    key = (code, gloss, variety)
    got = _HERE.get(key)
    if got and time.time() - got[0] < 60:
        return got[1], got[2], got[3]
    levels, stamp, can = [], "", False
    try:
        import glossing
        import glossjob
        L = languages.get_or_default(code).code
        if glossjob.installed(L, gloss, variety).get("can"):
            _g, use = glossing._levels(L, gloss, variety, None)
            levels, stamp, can = sorted(use), _stamp(L, gloss, variety), True
    except Exception:                   # noqa: BLE001
        traceback.print_exc()
    _HERE[key] = (time.time(), levels, stamp, can)
    return levels, stamp, can


def better(code, gloss, record, variety=None, now=None):
    """Why this install could now gloss a stored sentence better than it was glossed (docs/texts.md "Gloss again")
    -> the reasons in words, or [] for none: a person's gloss, a sentence not glossed yet, or a pair this install
    cannot gloss has none.  `now` is here()'s answer, where the caller asked it once for many records.  A device in the
    app mode glosses nothing itself, and its dictionaries are not the computer's that glossed: it said "the
    dictionaries changed" of a gloss a computer had made a second before (driven 2026-12-26)."""
    import appmode
    if appmode.on():
        return []
    rec = record or {}
    if not rec.get("chunks") or _corrected(rec):
        return []
    levels, stamp, can = now if now is not None else here(code, gloss, variety)
    if not can:
        return []
    made = rec.get("made")
    if not isinstance(made, dict):
        return ["glossed by an older Parseh"]
    try:
        import glossjob
        words = glossjob._LEVEL_WORDS
    except Exception:                   # noqa: BLE001
        words = {}
    # GLOSSED ON ANOTHER OF THE PERSON'S COMPUTERS (a0.8.8): its dictionaries are not this one's, so their stamps are
    # never compared (it said "the dictionaries changed" of a gloss just made there); a part it had not is one this
    # computer has, not one installed since
    import jobplace
    on = made.get("on")
    other = isinstance(on, dict) and on.get("id") != jobplace.mine()
    out = [("%s, which the computer that glossed it had not" if other else "%s, installed since it was glossed")
           % words.get(n, n) for n in levels if n not in (made.get("levels") or ())]
    if other:
        return out
    if stamp and made.get("sources") not in (None, stamp):
        out.append("the dictionaries changed")
    return out


def _translation(code, gloss, s):
    """The whole sentence's translation, where a translator is installed: {text, by}, or None."""
    try:
        import glossing
        import glosstranslate
        L = languages.get_or_default(code).code
        by = glosstranslate.translator(L, gloss)
        if not by:
            return None
        got = glosstranslate.translate(L, gloss, [glossing._bare(L, s)[0]])[0]
        return {"text": got, "by": by} if got else None
    except Exception:                   # noqa: BLE001
        traceback.print_exc()
        return None


def _unit(h, s, cut, L):
    sep, at, chunks = L.word_sep, 0, []
    for j, c in enumerate(cut):
        if chunks:
            at += len(sep)
        chunks.append({"j": j, "fa": c, "words": "", "span": [at, at + len(c)], "todo": True, "vals": {}})
        at += len(c)
    return {"key": h, "address": {"h": h}, "sentence": sep.join(cut), "chunks": chunks}


def _record_of(glossed, use, line, sources_):
    import glossing
    chunks = []
    for c in glossed["chunks"]:
        d = {k: c[k] for k in ("fa", "kana", "tr", "voc", "en") if c.get(k) not in (None, "") or k == "en"}
        ev = c.get("evidence")
        if isinstance(ev, dict):
            doubt = ((glossing.evidence_stored(ev) or {}).get("en") or {}).get("doubt")
            if doubt is not None:
                d["doubt"] = doubt
            # the smaller signs a book's record keeps in its evidence, for the review's higher levels (glossreview.signs)
            en = ev.get("en") if isinstance(ev.get("en"), dict) else {}
            signs = dict({"weak": True} if ev.get("weak") else {},
                         **({"from": en["from"]} if en.get("from") in ("composed", "part") else {}))
            d["signs"] = signs              # {} says there is none: a chunk without the key was glossed before a0.8.8
        chunks.append(d)
    return {"chunks": chunks, "by": "parseh", "made": _made(use, line, sources_)}


def _made(use, line, sources_):
    """How a sentence was glossed, and on which of the person's computers (lib/jobplace.py stamp)."""
    import jobplace
    out, on = {"levels": sorted(use), "line": line, "sources": sources_}, jobplace.stamp()
    return dict(out, on=on) if on else out


def _work(t):
    import glossing
    import glossjob
    a = t.args
    code, gloss, variety, source = a["code"], a["gloss"], a.get("variety"), a.get("source")
    c = code_of(code, variety)
    L = languages.get_or_default(c)
    todo = [x for x in a["sentences"] if _wanted(sentence(c, gloss, x), a.get("again"))]
    if source:
        name_sentences(c, gloss, [sentence_hash(c, gloss, x) for x in a["sentences"]], source)
    total = len(todo)
    t("Glossing", done=0, total=total)
    _got, use = glossing._levels(L.code, gloss, variety, None)
    line = glossjob._signature(L.code, gloss, variety)
    stamp = _stamp(L.code, gloss, variety)
    cuts = chunks(todo, code, variety) if todo else []
    for n, (x, cut) in enumerate(zip(todo, cuts)):
        if t.cancelled():
            raise tasks.Stopped("Stopped: the sentences glossed are kept")
        h = sentence_hash(c, gloss, x)
        u = _unit(h, x, cut or [x], L)
        # (a text of a dictionary's entry is an item: glossing.py never says that somebody did its verb phrase)
        item = {"item": True} if str(source or "").startswith("dictionary:") else {}
        got = glossing.gloss_units(L.code, gloss, [u], variety, item)   # one sentence a call: a shared record never
        rec = _record_of(got[0], use, line, stamp)                      # depends on the others asked with it
        tr = _translation(L.code, gloss, x)
        if tr:
            rec["translation"] = tr
        keep_sentence(c, gloss, x, rec, source)
        t("Glossing", done=n + 1, total=total)
    return {"line": "Glossed %d sentence%s" % (total, "" if total == 1 else "s"), "glossed": total}


tasks.resumer(KIND, _work, final=True)


def _wanted(rec, again):
    """A sentence the task glosses: one with no chunks yet, and with `again` one Parseh glossed (never a person's)."""
    if not (rec or {}).get("chunks"):
        return True
    return bool(again) and not _corrected(rec)


def _corrected(rec):
    """A sentence Gloss again leaves whole: a person's, or one with a reviewed chunk."""
    return (rec or {}).get("by") == "person" or _reviewed_any(rec)


def _reviewed_any(rec):
    """A sentence with a chunk an AI assistant reviewed (lib/glossreview.py): Gloss again leaves it whole, as a
    person's."""
    return any(isinstance(c, dict) and isinstance(c.get("reviewed"), dict) for c in (rec or {}).get("chunks") or ())


def gloss_sentences(code, gloss, sentences, source, variety=None, again=False, lent=None):
    """Gloss here, with Parseh's engine, the sentences not in the store yet -> the task's id, or None where every one
    is kept already (they are named by `source` either way).  again=True glosses anew those Parseh glossed (Gloss
    again; a person's are never touched), the old record standing until the new one is written.  Raises ValueError
    where this computer cannot gloss the pair (the page then sends a `gloss` job).  `lent`: the id of the paired
    computer's job this is done for (lib/syncjobs.py _end_lent)."""
    import glossjob
    c = code_of(code, variety)
    ss = [re.sub(r"\s+", " ", x).strip() for x in sentences if x and x.strip()]
    if not any(_wanted(sentence(c, gloss, x), again) for x in ss):
        if source:
            name_sentences(c, gloss, [sentence_hash(c, gloss, x) for x in ss], source)
        return None
    got = glossjob.installed(languages.get_or_default(code).code, gloss, variety)
    if not got.get("can"):
        raise ValueError(got.get("say") or "Parseh cannot gloss this pair on this computer")
    import jobplace
    L = languages.get_or_default(code)
    return tasks.start(KIND, "Starting", _work, resume={"kind": KIND, "code": L.code, "gloss": gloss,
                                                        "variety": variety, "sentences": ss, "source": source,
                                                        "again": bool(again)},
                       label="Glossing %d sentence%s with Parseh%s" % (len(ss), "" if len(ss) == 1 else "s",
                                                                      jobplace.here_said()),
                       act="build", code=L.code, gloss=gloss, **({"lent": lent} if lent else {}))
