#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR OWN SENTENCES in the Words door (a0.8.5, the seven points: 6; docs/words.md "Your own sentences").

The learner adds a sentence of his own to a pair: he types it and its translation, ties each word he wants it to
count for to its word or words in the translation, and chooses its meaning (one of the pack's, or one of his own).
They are kept APART FROM THE PACK, beside his progress and his sets, so a pack rebuilt, replaced or fetched leaves
them untouched; each link is held by what survives a rebuild (the word's key and the meaning's own words, never a
row number), found again against the pack as it is, and one that no longer finds its word or its meaning is kept and
said "needs a look", never dropped.

    words/<pair>/sentences/<id>.json   {"id", "made", "at", "src", "dst", "words": [link]}   sync unit wordsent:<pair>/<id>
    link = {"at", "len", "form", "pieces"?, "key", "head", "meaning", "trans", "own", "word_own"?, "ties": [[at, len]]}

    `form` the word as written in `src` (at, len); `pieces` the places of a compound whose pieces stand apart;
    `taken` (true) and `credit` (a0.8.11): a sentence taken in from another person's export (lib/wordsexport.py), and
    the collection it comes from word for word; both stay while the sentence is the same.
    `key` the pack's word (or, `word_own`, the word folded: a word the pack does not teach, studied as a word added
    by hand); `meaning` as he chose it, `trans` it folded as the pack folds a translation; `own` a meaning the pack
    does not give (typed by him); `ties` the answering words of `dst`.

THE DOORS, under /words/api/ (serve.py hands /words/<pair>/sentences..., /words/lib/wordsentences.* and these here):

    GET  own-list         ?code&gloss&q          the list: "needs a look" first, then the newest
    GET  own-get          ?code&gloss&id         one sentence with its links found again
    GET  own-count        ?code&gloss            {"count", "look", "first"}: the pair's page's card
    POST own-words        {code, gloss, src, dst} the words of both sides, the pack's marked, a proposal for each
    POST own-align        {code, gloss, src, dst} the sentence model's links, where it is installed (else none)
    POST own-save         {code, gloss, id?, src, dst, words}
    GET  own-delete-plan  ?code&gloss&id | all=1  how many, and where it can be done (the sync's choice)
    POST own-delete       {code, gloss, id, where}
    POST own-delete-all   {code, gloss, where, confirm: true}

    /words/<pair>/sentences            the list (Your sentences)
    /words/<pair>/sentences/new        adding one (?from=study: back to the study page after Save)
    /words/<pair>/sentences/<id>       editing one

IN THE EXERCISES (the hooks, lib/wordgen.py and lib/wordstore.py): `candidates(code, gloss, unit)` gives a unit's
sentences of his as the generator's sentence rows, source SOURCE (0), drawn before every other kind."""
import json
import os
import re
import secrets
import sys
import unicodedata

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                              # noqa: E402
import wordgen                                                # noqa: E402
import wordstore                                              # noqa: E402

SENT_DIR = "sentences"
SOURCE = 0                     # the generator's first class: his own sentences, before his books (3) and the rest
REF = "mine:"                  # a sentence row's ref: mine:<id>:<n of the link>
MAX_TEXT = 400                 # letters a side
MAX_LINKS = 40
_ID = re.compile(r"[0-9a-f]{8}")
WordsError = wordstore.WordsError


# ---------------------------------------------------------------- the files

def _dir(d):
    return os.path.join(d, SENT_DIR)


def _path(d, sid):
    return os.path.join(_dir(d), sid + ".json")


def id_ok(sid):
    return isinstance(sid, str) and bool(_ID.fullmatch(sid))


def uid_of(code, gloss, sid):
    return "wordsent:%s/%s" % (wordstore.pair_name(code, gloss), sid)


def _ids(d):
    try:
        names = os.listdir(_dir(d))
    except OSError:
        return []
    return sorted(n[:-5] for n in names if n.endswith(".json") and id_ok(n[:-5]))


def _doc(d, sid):
    doc = wordstore._read_json(_path(d, sid)) if id_ok(sid) else None
    if not isinstance(doc, dict) or not isinstance(doc.get("src"), str) or not isinstance(doc.get("words"), list):
        return None
    return dict(doc, id=sid)


# ---------------------------------------------------------------- a link found again against the pack

def _units(c, key):
    """The word's units with their meanings, in the pack's order: [{"unit", "lead", "meanings": [{"trans",
    "shown"}]}].  A meaning reviewed with others of its unit is listed under the unit's leading one (a0.8.5's
    `meaning` table); a meaning split off is a unit "key|lead"; the rest are the word's own unit, "key"."""
    rows = [t for t in wordgen._trans(c, key) if wordgen.trans_ok(t)]
    um = wordgen.unit_map(c, key)
    split = {t["trans"] for t in rows if t.get("split")}
    out, by = [], {}
    for t in rows:
        lead = um.get(t["trans"]) or t["trans"]
        unit = "%s|%s" % (key, lead) if lead in split else key
        if unit not in by:
            by[unit] = {"unit": unit, "lead": lead if unit != key else "", "meanings": []}
            out.append(by[unit])
        by[unit]["meanings"].append({"trans": t["trans"], "shown": t["shown"]})
    if not out:
        w = wordgen._word(c, key)
        if w and w.get("gloss") and wordgen.gloss_ok(w):
            out.append({"unit": key, "lead": "", "meanings": [{"trans": wordgen.fold_text(w["gloss"], "en"),
                                                               "shown": w["gloss"], "gloss": True}]})
    return out


def _same_meaning(m, meaning, gloss):
    f = wordgen.fold_text(meaning, gloss)
    return bool(f) and (m["trans"] == f or wordgen.fold_text(m["shown"], gloss) == f
                        or m["shown"].casefold() == meaning.casefold())


def _found(c, gloss, link):
    """A link as the pack now has it -> {"state": "ok"|"look"|"unchecked", "why", "unit", "meaning_of_pack"}."""
    if link.get("word_own"):
        return {"state": "ok", "why": "", "unit": link["key"]}
    if c is None:
        return {"state": "unchecked", "why": "There is no practice pack here to check it against.",
                "unit": link["key"]}
    key = link.get("key") or ""
    if not wordgen._word(c, key):
        return {"state": "look", "unit": key,
                "why": "The practice pack no longer has the word “%s”." % (link.get("head") or link.get("form"))}
    units = _units(c, key)
    for u in units:
        for m in u["meanings"]:
            if _same_meaning(m, link.get("meaning") or "", gloss):
                return {"state": "ok", "why": "", "unit": u["unit"]}
    if link.get("own"):
        # a meaning of his own, typed: kept with the sentence; the word is asked as a whole
        return {"state": "ok", "why": "", "unit": key}
    return {"state": "look", "unit": key,
            "why": "The practice pack no longer gives “%s” the meaning “%s”." % (
                link.get("head") or link.get("form"), link.get("meaning"))}


def _view(c, gloss, doc):
    words = []
    for link in doc["words"]:
        f = _found(c, gloss, link)
        words.append(dict(link, state=f["state"], why=f["why"], unit=f["unit"]))
    return {"id": doc["id"], "src": doc["src"], "dst": doc.get("dst") or "", "made": doc.get("made") or "",
            "at": doc.get("at") or doc.get("made") or "", "words": words,
            "look": any(w["state"] == "look" for w in words), **_whose(doc)}


def _whose(doc):
    """{"taken", "credit_said"} of a sentence that came in an export, for the list; {} of one's own."""
    if not doc.get("taken") and not doc.get("credit"):
        return {}
    import wordsexport
    return {"taken": bool(doc.get("taken")), "credit_said": wordsexport.credit_said(doc.get("credit"))}


# ---------------------------------------------------------------- reading what the page sends

def _text(s, what):
    s = unicodedata.normalize("NFC", " ".join(str(s or "").split()))
    if not s:
        raise WordsError("the %s is missing" % what)
    if len(s) > MAX_TEXT:
        raise WordsError("the %s is longer than %d letters" % (what, MAX_TEXT))
    return s


def _span(v, text, what):
    try:
        at, n = int(v[0]), int(v[1])
    except (TypeError, ValueError, IndexError, KeyError):
        raise WordsError("a place in the %s is not one" % what)
    if at < 0 or n <= 0 or at + n > len(text) or not text[at:at + n].strip():
        raise WordsError("a word tied is not in the %s" % what)
    return [at, n]


def _clean(code, gloss, c, doc):
    src = _text(doc.get("src"), "sentence")
    dst = _text(doc.get("dst"), "translation")
    raw = doc.get("words")
    if not isinstance(raw, list) or not raw:
        raise WordsError("no word is ticked: tick at least one word the sentence counts for")
    if len(raw) > MAX_LINKS:
        raise WordsError("a sentence counts for %d words at most" % MAX_LINKS)
    out, seen = [], set()
    for w in raw:
        if not isinstance(w, dict):
            raise WordsError("a word of the sentence is not one")
        at, n = _span((w.get("at"), w.get("len")), src, "sentence")
        if (at, n) in seen:
            raise WordsError("a word is ticked twice")
        seen.add((at, n))
        form = src[at:at + n]
        meaning = " ".join(str(w.get("meaning") or "").split())
        if not meaning:
            raise WordsError("“%s” has no meaning: choose one, or type another" % form)
        if len(meaning) > 300:
            raise WordsError("the meaning of “%s” is too long" % form)
        pieces = [_span(p, src, "sentence") for p in (w.get("pieces") or [])][:6]
        ties = []
        for t in w.get("ties") or []:
            sp = _span(t, dst, "translation")
            if sp not in ties:
                ties.append(sp)
        ties.sort()
        key = str(w.get("key") or "").strip()
        if not key and c is not None:
            key = wordstore._pack_key(c, form, code)
        word = wordgen._word(c, key) if (c is not None and key) else None
        link = {"at": at, "len": n, "form": form}
        if pieces and len(pieces) > 1:
            link["pieces"] = pieces
        if word is None:
            key = key or wordgen.fold(form, code)
            if not key:
                raise WordsError("“%s” is no word" % form)
            link.update(key=key, head=str(w.get("head") or form), meaning=meaning,
                        trans=wordgen.fold_text(meaning, gloss), own=True, word_own=True, ties=ties)
        else:
            own = not any(_same_meaning(m, meaning, gloss) for u in _units(c, key) for m in u["meanings"])
            link.update(key=key, head=word["head"], meaning=meaning, trans=wordgen.fold_text(meaning, gloss),
                        own=own, ties=ties)
        out.append(link)
    out.sort(key=lambda x: (x["at"], x["len"]))
    return src, dst, out


# ---------------------------------------------------------------- the store

def save(code, gloss, doc, sid=None, now=None):
    """A sentence of his saved (new, or `sid` edited) -> {"state": "ok", "id", "added": [the words of his own added
    to Your words]}.  Nothing is written before every link is read; a word the pack does not teach is added by hand
    as Add a word adds one (first in the next session, "Added by me"), unless he studies it already."""
    now = wordstore._clock(now)
    d = wordstore.pair_dir(code, gloss)
    c = wordstore._open_pack(code, gloss)
    try:
        src, dst, links = _clean(code, gloss, c, doc if isinstance(doc, dict) else {})
    finally:
        if c is not None:
            c.close()
    added, kept = [], {}
    with wordstore._lock(d):
        if sid:
            old = _doc(d, sid)
            if old is None:
                raise WordsError("there is no such sentence (it may have been deleted on another device)")
            made = old.get("made") or wordstore._stamp(now)
            if old.get("src") == src:                # edited, it is still the sentence that came, and its collection's
                kept = {k: old[k] for k in ("taken", "credit") if old.get(k)}
                if kept.get("credit") and old.get("dst") != dst:
                    kept["credit"] = dict(kept["credit"], of="sentence")
        else:
            sid = secrets.token_hex(4)
            while os.path.exists(_path(d, sid)):
                sid = secrets.token_hex(4)
            made = wordstore._stamp(now)
        wordstore._write_json(_path(d, sid), {"id": sid, "made": made, "at": wordstore._stamp(now), "src": src,
                                              "dst": dst, "words": links, **kept})
    for link in links:
        if link.get("word_own"):
            got = wordstore.add_confirm(code, gloss, link["form"], link["meaning"], sentence=src, now=now, own=True)
            if got.get("state") == "added":
                added.append(link["form"])
    return {"state": "ok", "id": sid, "added": added}


def sentences(code, gloss, q="", now=None):
    """{"sentences": [view], "count": all of them, "look": how many need a look, "shown"}: "needs a look" first, then
    the newest.  `q` matches either side, a word or a meaning (folded as Your words' search is)."""
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        docs = [x for x in (_doc(d, sid) for sid in _ids(d)) if x is not None]
    c = wordstore._open_pack(code, gloss)
    try:
        rows = [_view(c, gloss, x) for x in docs]
    finally:
        if c is not None:
            c.close()
    look = sum(1 for r in rows if r["look"])
    total = len(rows)
    q = (q or "").strip()
    if q:
        fq = wordstore.search_fold(q, code)
        fg = wordstore.search_fold(q, gloss)

        def hit(r):
            if fq in wordstore.search_fold(r["src"], code) or fg in wordstore.search_fold(r["dst"], gloss):
                return True
            return any(fg in wordstore.search_fold(w.get("meaning") or "", gloss)
                       or fq in wordstore.search_fold(w.get("head") or "", code) for w in r["words"])
        rows = [r for r in rows if hit(r)]
    rows.sort(key=lambda r: r["at"], reverse=True)
    rows.sort(key=lambda r: not r["look"])
    return {"sentences": rows, "count": total, "look": look, "shown": len(rows)}


def get(code, gloss, sid):
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        doc = _doc(d, sid)
    if doc is None:
        raise WordsError("there is no such sentence (it may have been deleted on another device)")
    c = wordstore._open_pack(code, gloss)
    try:
        return _view(c, gloss, doc)
    finally:
        if c is not None:
            c.close()


def count(code, gloss):
    got = sentences(code, gloss)
    return {"count": got["count"], "look": got["look"],
            "first": bool(wordstore.settings(code, gloss).get("own_sentences_first", True))}


def delete_plan(code, gloss, sid):
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        doc = _doc(d, sid)
    if doc is None:
        raise WordsError("there is no such sentence (it may have been deleted on another device)")
    return {"id": sid, "src": doc["src"], "count": 1, "uids": [uid_of(code, gloss, sid)]}


def delete(code, gloss, sid, quiet=None):
    """Delete one sentence: the sentence only, never a word's progress.  `quiet`: lib/wordlist.py's hook for "on this
    device only", as a set's deletion has it."""
    plan = delete_plan(code, gloss, sid)
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        def do():
            wordstore._unlink(_path(d, sid))
        if quiet is not None:
            quiet(plan["uids"], do)
        else:
            do()
    return {"state": "ok", "id": sid}


def delete_all_plan(code, gloss):
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        ids = [s for s in _ids(d) if _doc(d, s) is not None]
    return {"count": len(ids), "uids": [uid_of(code, gloss, s) for s in ids], "ids": ids}


def delete_all(code, gloss, quiet=None):
    plan = delete_all_plan(code, gloss)
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        def do():
            for s in plan["ids"]:
                wordstore._unlink(_path(d, s))
        if quiet is not None:
            quiet(plan["uids"], do)
        else:
            do()
    return {"state": "ok", "deleted": plan["count"]}


# ---------------------------------------------------------------- in the exercises

def candidates(code, gloss, unit, c=None):
    """The unit's sentences of his, as the generator's sentence rows (wordgen._SENT_COLS), source SOURCE, with
    `mine`: {"id", "meaning", "own", "ties"}.  A link that needs a look is never asked; a link counts for exactly
    the unit its meaning is in now."""
    d = wordstore.pair_dir(code, gloss)
    if not os.path.isdir(_dir(d)):
        return []                          # (every card asks: a pair with no sentence of his costs one stat)
    with wordstore._lock(d):
        docs = [x for x in (_doc(d, sid) for sid in _ids(d)) if x is not None]
    if not docs:
        return []
    mine = c is None
    if mine:
        c = wordstore._open_pack(code, gloss)
    try:
        out = []
        for doc in docs:
            for n, link in enumerate(doc["words"]):
                if not isinstance(link, dict) or wordstore._base(unit) != link.get("key"):
                    continue
                f = _found(c, gloss, link)
                if f["state"] == "look" or f["unit"] != unit:
                    continue
                w = wordgen._word(c, link["key"]) if c is not None else None
                dst = doc.get("dst") or ""
                hit = " ".join(dst[a:a + b] for a, b in link.get("ties") or [])
                out.append({"id": 0, "trans": link.get("trans") or "", "source": SOURCE, "src": doc["src"],
                            "dst": dst, "form": link["form"], "at": link["at"], "len": link["len"], "hit": hit,
                            "level": (w or {}).get("level") or 0, "words": len(doc["src"].split()), "whole": 1,
                            "ref": "%s%s:%d" % (REF, doc["id"], n),
                            "origin": json.dumps(dict(doc.get("credit") or {}, source="mine", id=doc["id"],
                                                      taken=bool(doc.get("taken")))), "others": "[]", "help": "",
                            "mine": {"id": doc["id"], "meaning": link.get("meaning") or "",
                                     "own": bool(link.get("own")), "ties": link.get("ties") or [],
                                     "pieces": link.get("pieces") or []}})
        return out
    finally:
        if mine and c is not None:
            c.close()


def filed_here(code, gloss, sentence, at):
    """A tapped word of a sentence of his (the study page's cloud): the link whose word covers `at` in a sentence of
    his written `sentence` -> wordspage._filed_here's shape {"key", "trans", "at", "len", "form"} plus "shown", the
    meaning he chose or typed; None where none of his sentences is this one or no word of it is linked there."""
    d = wordstore.pair_dir(code, gloss)
    if not os.path.isdir(os.path.join(d, SENT_DIR)):
        return None
    with wordstore._lock(d):
        docs = [x for x in (_doc(d, sid) for sid in _ids(d)) if x is not None and x.get("src") == sentence]
    for doc in docs:
        for link in doc.get("words") or []:
            if not isinstance(link, dict):
                continue
            spans = [(link["at"], link["len"])] + [tuple(p) for p in link.get("pieces") or []]
            if any(a <= at < a + max(1, n) for a, n in spans):
                return {"key": link.get("key") or "", "trans": link.get("trans") or "", "at": link["at"],
                        "len": link["len"], "form": link.get("form") or "", "shown": link.get("meaning") or ""}
    return None


def filed_by_ref(code, gloss, ref, text):
    """filed_here by a sentence's ref (`mine:<id>:<n>`, the card's or an earlier sentence's) and the tapped word as
    written: the link whose word or one of whose pieces is `text`, the card's own link first; None where none is."""
    m = re.fullmatch(r"%s([0-9a-f]{8}):(\d+)" % re.escape(REF), ref or "")
    if not m:
        return None
    d = wordstore.pair_dir(code, gloss)
    with wordstore._lock(d):
        doc = _doc(d, m.group(1))
    if doc is None:
        return None
    words = [x for x in doc.get("words") or [] if isinstance(x, dict)]
    n = int(m.group(2))
    order = ([words[n]] if n < len(words) else []) + words
    t = (text or "").strip().casefold()
    for link in order:
        spans = [(link["at"], link["len"])] + [tuple(p) for p in link.get("pieces") or []]
        if any(doc["src"][a:a + b].casefold() == t for a, b in spans) or (link.get("form") or "").casefold() == t:
            return {"key": link.get("key") or "", "trans": link.get("trans") or "", "at": link["at"],
                    "len": link["len"], "form": link.get("form") or "", "shown": link.get("meaning") or ""}
    return None


# ---------------------------------------------------------------- the words of a sentence, for the page

def _cut(code, text, c=None):
    """The written words of `text`: [(form, at, len)], cut by the language's own rules (the dictionary's: a spaced
    language's written words, the punctuation off; Japanese and Chinese as their corpus was cut)."""
    import lookup
    L = languages.get_or_default(code)
    if L.spaced:
        return [(w, a, n) for w, a, n in lookup._spans(text, L)]
    out, at = [], 0
    for piece in wordgen.build_pieces(c, code, text):
        bare = lookup._bare(piece, L) or ""
        if not bare:
            at_p = text.find(piece, at)
            at = at_p + len(piece) if at_p >= 0 else at
            continue
        i = text.find(bare, at)
        if i < 0:
            continue
        out.append((bare, i, len(bare)))
        at = i + len(bare)
    return out


def _pack_has(c, form, code):
    if c is None:
        return ""
    k = wordstore._pack_key(c, form, code)
    return k if k and wordgen._word(c, k) else ""


def _joined(code, c, src, toks):
    """A prefix the language writes apart joined to its word (`join_next`: «می کنم» is one word), where the pack or
    the dictionary knows the two as one."""
    import lookup
    L = languages.get_or_default(code)
    try:
        rule = lookup._join_rule(L)
    except Exception:                                          # noqa: BLE001 -- no rules here: nothing joined
        rule = None
    if not rule:
        return toks
    try:
        dic = lookup.available(code)
    except Exception:                                          # noqa: BLE001
        dic = False
    out, i = [], 0
    while i < len(toks):
        w, a, n = toks[i]
        if i + 1 < len(toks) and lookup._fold(w, L) in rule[0]:
            w2, a2, n2 = toks[i + 1]
            both = (w + "\u200c" + w2, w + w2)
            known = any(_pack_has(c, x, code) for x in both)
            if not known and dic:
                try:
                    res = lookup.look_up(code, both[0]) or {}
                    ws = res.get("words") or ()
                    known = len(ws) == 1 and bool(ws[0].get("hits"))
                except Exception:                              # noqa: BLE001
                    known = False
            if known:
                out.append((src[a:a2 + n2], a, a2 + n2 - a))
                i += 2
                continue
        out.append((w, a, n))
        i += 1
    return out


def _compounds(code, c, src, toks):
    """A compound of the pack standing here (two to four written words, its pieces together or apart), as one item:
    [(form, at, len, key, pieces)].  By the dictionary (lookup.around, which knows a compound's inflected forms),
    else by the pack's own heads written whole."""
    if c is None:
        return []
    import lookup
    L = languages.get_or_default(code)
    if not L.spaced:
        return []
    out, taken = [], set()
    try:
        dic = lookup.available(code)
    except Exception:                                          # noqa: BLE001
        dic = False
    for w, a, n in toks:
        found = []
        if dic:
            try:
                found = lookup.around(code, src, a, n)
            except Exception:                                  # noqa: BLE001
                found = []
        for f in found:
            k = wordstore._pack_key(c, f.get("head") or "", code)
            pieces = [list(p) for p in f.get("pieces") or []]
            if len(pieces) < 2 or not wordgen._word(c, k):
                continue
            sig = tuple(map(tuple, pieces))
            if sig in taken:
                continue
            taken.add(sig)
            out.append((" ".join(src[p[0]:p[0] + p[1]] for p in pieces), pieces[0][0], pieces[0][1], k, pieces))
            break
    if not out:
        # no dictionary here (a device): the pack's own words of two or three written words, side by side
        for size in (3, 2):
            for i in range(len(toks) - size + 1):
                run = toks[i:i + size]
                if any(tuple([x[1], x[2]]) in {tuple(p) for o in out for p in o[4]} for x in run):
                    continue
                k = _pack_has(c, " ".join(x[0] for x in run), code)
                if k and " " in (wordgen._word(c, k) or {}).get("head", ""):
                    pieces = [[x[1], x[2]] for x in run]
                    out.append((" ".join(x[0] for x in run), run[0][1], run[0][2], k, pieces))
    return out


def _fold_words(text, code):
    return [x for x in wordgen.fold_text(text, code).split() if x] if languages.get_or_default(code).spaced \
        else [wordgen.fold_text(text, code)]


def _near(a, b):
    """A translation's word and a meaning's word are the same word: equal, or one the other with an ending of up to
    three letters (dog, dogs; run, runs, running)."""
    if a == b:
        return True
    if min(len(a), len(b)) < 3:
        return False
    s, l_ = sorted((a, b), key=len)
    return l_.startswith(s) and len(l_) - len(s) <= 3


_SMALL = {"to", "the", "a", "an", "of", "be", "one", "someone", "something", "oneself", "(", ")"}


def _propose(units, trans_toks, gloss):
    """The meaning whose words the translation holds, and those words as its ties -> {"unit", "meaning", "ties"} or
    None.  The pack's order first: its main meaning wins a tie."""
    G = languages.get_or_default(gloss)
    folded = [(wordgen.fold_text(f, gloss), a, n) for f, a, n in trans_toks]
    for u in units:
        for m in u["meanings"]:
            words = [x for x in _fold_words(m["shown"], gloss) if x not in _SMALL] or _fold_words(m["shown"], gloss)
            if not words:
                continue
            hits = []
            for want in words:
                for f, a, n in folded:
                    if f and (_near(f, want) if G.spaced else (want in f or f in want)):
                        hits.append([a, n])
                        break
            if hits and len(hits) * 2 >= len(words):
                return {"unit": u["unit"], "meaning": m["shown"], "ties": sorted(hits)}
    return None


def analyse(code, gloss, src, dst):
    """What the adding page draws: {"words": [{"form", "at", "len", "pieces"?, "pack": bool, "key", "head", "pos",
    "units", "proposed"?}], "translation": [{"form", "at", "len"}], "line": the transliteration or reading line,
    "dictionary": [keys with the dictionary's entries in the pack]}.  Nothing is stored."""
    src = _text(src, "sentence")
    dst = " ".join(str(dst or "").split())
    c = wordstore._open_pack(code, gloss)
    try:
        # cut as the pack's build cut its sentences (the integration, a0.8.5): the text mended one character for one
        # (ZWNJ in «نمی شه», «خو نه» joined), so a place found in it is a place in his sentence as he wrote it
        try:
            cut = wordgen.mend_text(code, src)
        except Exception:                                      # noqa: BLE001 -- a mend is a help, never a fault
            cut = src
        if len(cut) != len(src):
            cut = src
        toks = _cut(code, cut, c)
        toks = _joined(code, c, cut, toks)
        comps = _compounds(code, c, cut, toks)
        inside = {tuple(p) for x in comps for p in x[4]}
        items = [(w, a, n, None, None) for w, a, n in toks if (a, n) not in inside] + comps
        items.sort(key=lambda x: x[1])
        trans_toks = _cut(gloss, dst, None) if dst else []
        out = []
        for form, a, n, key, pieces in items:
            k = key or _pack_has(c, form, code)
            w = {"form": src[a:a + n] or form, "at": a, "len": n, "pack": bool(k), "key": k or wordgen.fold(form, code)}
            if pieces:
                w["pieces"] = pieces
            if k:
                word = wordgen._word(c, k)
                w.update(head=word["head"], pos=word.get("pos") or "", units=_units(c, k))
                try:
                    w["entries"] = bool(wordgen.entries(c, k)["entries"])
                except Exception:                              # noqa: BLE001
                    w["entries"] = False
                p = _propose(w["units"], trans_toks, gloss)
                if p:
                    w["proposed"] = p
            else:
                w.update(head=w["form"], pos="", units=[])
            out.append(w)
    finally:
        if c is not None:
            c.close()
    line = ""
    try:
        # as the card reads it (wordgen's exercise): a name only the translation shows is read from its letters
        more = {"other": __import__("wordnames").other_side(dst)} if languages.get_or_default(code).code in (
            "ar", "fa") and dst else {}
        r = wordgen.sentence_reading(code, src, **more) or {}
        line = r.get("translit") or r.get("reading") or ""
    except Exception:                                          # noqa: BLE001 -- a line is a help, never a fault
        line = ""
    return {"words": out, "translation": [{"form": f, "at": a, "len": n} for f, a, n in trans_toks], "line": line,
            "src": src, "dst": dst}


def align(code, gloss, src, dst):
    """The sentence model's word links, where it is installed and knows both languages: {"available", "links": [[i,
    j]]} over analyse()'s words and translation (i a word of the sentence, j of the translation), or available
    False with why."""
    try:
        import sentmodel
        st = sentmodel.status()
        if not st.get("installed"):
            return {"available": False, "why": "The sentence model is not installed."}
        if not (sentmodel.knows(code) and sentmodel.knows(gloss)):
            return {"available": False, "why": "The sentence model does not know this pair."}
    except Exception as e:                                     # noqa: BLE001
        return {"available": False, "why": str(e)}
    got = analyse(code, gloss, src, dst)
    if not got["translation"]:
        return {"available": True, "links": []}
    a_spans = [[[p[0], p[0] + p[1]] for p in w.get("pieces") or [[w["at"], w["len"]]]] for w in got["words"]]
    b_spans = [[[t["at"], t["at"] + t["len"]]] for t in got["translation"]]
    try:
        import wordmodel
        layer = wordmodel.MODEL_LAYER
    except Exception:                                          # noqa: BLE001
        layer = 8
    try:
        with sentmodel.open() as m:
            res = m.links([{"a": got["src"], "b": got["dst"], "a_spans": a_spans, "b_spans": b_spans}], layer)
    except Exception as e:                                     # noqa: BLE001 -- the model is a help, never a fault
        return {"available": False, "why": str(e) or "The sentence model did not answer."}
    links = [[int(i), int(j)] for i, j, _s in (res[0] if res else [])]
    return {"available": True, "links": links}


# ---------------------------------------------------------------- the doors and the pages

GETS = ("own-list", "own-get", "own-count", "own-delete-plan")
POSTS = ("own-words", "own-align", "own-save", "own-delete", "own-delete-all")
STATIC = {"/words/lib/wordsentences.js": ("wordsentences.js", "text/javascript; charset=utf-8"),
          "/words/lib/wordsentences.css": ("wordsentences.css", "text/css; charset=utf-8")}
PAGE = re.compile(r"^/words/([a-z]{2,3}(?:\.[a-z0-9]{2,8})?-[a-z]{2,3})/sentences(?:/(new|[0-9a-f]{8}))?/?$")


def handles(path):
    """Whether this module answers `path` (serve.py asks before handing /words to lib/wordspage.py)."""
    if path in STATIC or PAGE.match(path):
        return True
    return path.startswith("/words/api/") and path[len("/words/api/"):] in GETS + POSTS


def route(h, method, path):
    import wordspage
    try:
        return _route(h, method, path, wordspage)
    except wordspage.PageError as e:
        if path.startswith("/words/api/"):
            return h.send_json({"ok": False, "error": str(e)}, e.status)
        return h._not_found(str(e)) if e.status == 404 else h.send_json({"ok": False, "error": str(e)}, e.status)
    except WordsError as e:
        return h.send_json({"ok": False, "error": str(e)}, 400)


def _route(h, method, path, W):
    if path in STATIC:
        if method != "GET":
            return h._method_not_allowed()
        name, ctype = STATIC[path]
        with open(os.path.join(HERE, name), "rb") as fh:
            return h.send_bytes(fh.read(), ctype)
    m = PAGE.match(path)
    if m:
        if method != "GET":
            return h._method_not_allowed()
        code, gloss = W.parse_pair(m.group(1))
        which = m.group(2) or ""
        return h.send_html(page(code, gloss, W, which, W._q(h)))
    what = path[len("/words/api/"):]
    import wordlist
    if what in GETS:
        if method != "GET":
            return h._method_not_allowed()
        q = W._q(h)
        code, gloss = W.pair_of(q)
        if what == "own-list":
            return h.send_json(dict(sentences(code, gloss, q.get("q") or ""), ok=True))
        if what == "own-get":
            return h.send_json(dict(get(code, gloss, str(q.get("id") or "")), ok=True))
        if what == "own-count":
            return h.send_json(dict(count(code, gloss), ok=True))
        if q.get("all"):
            plan = delete_all_plan(code, gloss)
        else:
            plan = delete_plan(code, gloss, str(q.get("id") or ""))
        out = {"count": plan["count"], "choice": wordlist.choice(plan["uids"]) if plan["uids"] else {"partners": []}}
        return h.send_json(dict(out, ok=True))
    if method != "POST":
        return h._method_not_allowed()
    try:
        body = h._json_body()
    except ValueError as e:
        raise W.PageError("the request is not JSON: %s" % e)
    body = body if isinstance(body, dict) else {}
    code, gloss = W.pair_of(body)
    if what == "own-words":
        return h.send_json(dict(analyse(code, gloss, body.get("src"), body.get("dst")), ok=True))
    if what == "own-align":
        return h.send_json(dict(align(code, gloss, body.get("src"), body.get("dst")), ok=True))
    if what == "own-save":
        return h.send_json(dict(save(code, gloss, body, sid=str(body.get("id") or "") or None), ok=True))
    if what == "own-delete":
        sid = str(body.get("id") or "")
        if not id_ok(sid) or not os.path.isfile(_path(wordstore.pair_dir(code, gloss), sid)):
            # deleted already (here, or by a sync while the page showed it): said as news, not as an error
            return h.send_json({"ok": True, "gone": True, "said": "It was already deleted."})
        plan = delete_plan(code, gloss, sid)
        quiet = wordlist._quiet(str(body.get("where") or "everywhere"), plan["uids"])
        return h.send_json(dict(delete(code, gloss, sid, quiet=quiet), ok=True, here_only=quiet is not None))
    if body.get("confirm") is not True:
        raise WordsError("deleting all your sentences is asked twice: confirm it")
    plan = delete_all_plan(code, gloss)
    quiet = wordlist._quiet(str(body.get("where") or "everywhere"), plan["uids"]) if plan["uids"] else None
    return h.send_json(dict(delete_all(code, gloss, quiet=quiet), ok=True, here_only=quiet is not None))


def page(code, gloss, W, which="", q=None):
    """/words/<pair>/sentences (the list), .../new and .../<id> (adding, editing): the door's shell with the page's
    own root; lib/wordsentences.js draws it.  `W` is lib/wordspage.py."""
    q = q or {}
    L, G = languages.get(code), languages.get(gloss)
    mode = "list" if not which else "edit"
    title = "Your sentences" if mode == "list" else ("Add a sentence" if which == "new" else "Edit your sentence")
    back = q.get("from") == "study"
    back_url = W.pair_url(code, gloss, "study") if back else (
        W.pair_url(code, gloss) if mode == "list" else W.pair_url(code, gloss, "sentences"))
    back_said = "the study page" if back else (L.name if mode == "list" else "Your sentences")
    body = """<p class="wd-back-line"><a class="wd-back" href="%(back)s" data-ws-back>&larr; %(backsaid)s</a></p>
<h1 class="idx">%(name)s &middot; %(title)s</h1>
<div id="ws-root" data-ws-page="%(mode)s" data-ws-id="%(id)s" data-code="%(key)s" data-gloss="%(gloss)s"
 data-lang="%(lcode)s" data-dir="%(dir)s" data-gloss-lang="%(gcode)s" data-gloss-dir="%(gdir)s"
 data-lang-name="%(name)s" data-gloss-name="%(gname)s" data-pair-url="%(pair)s" data-list-url="%(list)s"
 data-back-url="%(back)s" data-spaced="%(spaced)s" data-gloss-spaced="%(gspaced)s">
<p class="ws-said" data-ws-said role="status" aria-live="polite">Loading&hellip;</p>
</div>
<noscript><p class="sub">This page is drawn by a script, and this browser is not running it.</p></noscript>""" % {
        "back": W.esc(back_url), "backsaid": W.esc(back_said), "name": W.esc(L.name), "title": W.esc(title),
        "mode": mode, "id": W.esc(which if which != "new" else ""), "key": W.esc(L.key), "gloss": W.esc(G.code),
        "lcode": W.esc(L.code), "dir": W.esc(L.dir), "gcode": W.esc(G.code), "gdir": W.esc(G.dir),
        "gname": W.esc(G.name), "pair": W.esc(W.pair_url(code, gloss)),
        "list": W.esc(W.pair_url(code, gloss, "sentences")), "spaced": "1" if L.spaced else "0",
        "gspaced": "1" if G.spaced else "0"}
    return W._shell("%s · %s" % (title, L.name), "words", body, script=False,
                    attrs=' data-page="words-sentences"', extra=TAGS)


TAGS = ('<link rel="stylesheet" href="/words/lib/wordlist.css">\n'
        '<link rel="stylesheet" href="/words/lib/wordsentences.css">\n'
        '<script src="/lib/mt.js" defer></script>\n'
        '<script src="/words/lib/wordsentences.js" defer></script>')
