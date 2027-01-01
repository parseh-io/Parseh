# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TEXTS SHELF, its pages and its doors (a0.8.7, part B; the contract is docs/texts.md).

    /texts/                       the shelf: the paste box, the language guessed and changeable, every text kept
    /texts/<folder>/<id>/         one text, its sentences glossed: rows or side by side
    /texts/api/list               GET   every text, with how many of its sentences are glossed
    /texts/api/guess              POST  {text} -> {code}
    /texts/api/new                POST  {text, code, variety?, gloss, title?} -> {text}
    /texts/api/text               GET   ?folder&id -> {text, sentences: [{h, s, record}], better}
    /texts/api/change             POST  {folder, id, text?, title?, code?, variety?, gloss?} -> {text}
    /texts/api/delete             POST  {folder, id}
    /texts/api/gloss              POST  {folder, id, again?} -> {task} here, or the gloss job (409 / 202 lent)
    /texts/api/words              GET   ?code&variety&chunk -> {words}: a chunk's words as the look-up divides it;
                                        with &sentence -> {read}: how each is read in that sentence
    /texts/api/task               GET   ?id -> the task glossing here

One page for every way it is opened: a computer's browser, another device's browser, the app.  A device never
glosses itself: the page sends the gloss job to a computer of yours (lib/jobs.js), and the glosses come back by sync.
Open to every device let in, as the Words door is.
"""
import json
import os
import unicodedata
import re

import languages
import tasks
import texts

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "/texts"
STATIC = {"/texts/texts.js": ("texts.js", "application/javascript; charset=utf-8"),
          "/texts/texts.css": ("texts.css", "text/css; charset=utf-8")}
PAGE = re.compile(r"^/texts/(?:([a-z]+(?:-[a-z]+)?)/([0-9a-f]{12})/)?$")


def handles(path):
    return path in ("/texts", "/texts/") or path in STATIC or bool(PAGE.match(path)) or path.startswith("/texts/api/")


def _app():
    try:
        import appmode
        return appmode.on()
    except Exception:           # noqa: BLE001
        return False


def _langs():
    """Every language of the registry and its varieties, for the language menu; every gloss language."""
    out = []
    for L in languages.LANGS.values():
        out.append({"code": L.code, "variety": None, "name": L.name, "dir": L.dir})
        for v in L.varieties or ():
            out.append({"code": L.code, "variety": v["key"], "name": v.get("name") or v["key"], "dir": L.dir})
    glosses = [{"code": c, "name": g.name} for c, g in languages.GLOSSES.items()]
    return out, glosses


def _here(code, gloss, variety):
    """(levels, stamp, can) of this install for the pair (texts.here); a device glosses nothing itself."""
    if _app():
        return [], "", False
    return texts.here(code, gloss, variety)


def text_view(folder, tid):
    t = texts.read_text(folder, tid)
    if t is None:
        return None
    c = texts.code_of(t["code"], t.get("variety"))
    levels, stamp, can = _here(t["code"], t["gloss"], t.get("variety"))
    paras, n, glossed, again = [], 0, 0, 0
    shown, which = texts.shown(t["text"], c, t["gloss"])
    today = {x for para in texts.split(t["text"], c) for x in para}
    for para in shown:
        row = []
        for s in para:
            rec = texts.sentence(c, t["gloss"], s)
            b = bool(texts.better(t["code"], t["gloss"], rec, t.get("variety"), now=(levels, stamp, can))) \
                or (can and which == "before" and s not in today)       # Gloss again cuts it as today
            if rec and isinstance(rec.get("made"), dict):     # the levels in the words glossjob says them in
                rec = dict(rec, made=dict(rec["made"], said=_level_words(rec["made"].get("levels"))))
            row.append({"h": texts.sentence_hash(c, t["gloss"], s), "s": s, "record": rec, "better": b})
            n += 1
            glossed += 1 if (rec or {}).get("chunks") else 0
            again += 1 if b else 0
        paras.append(row)
    # which chunks Parseh was not sure of, decided here by the reader's rule: the page marked every doubt record
    import glossdoubt
    had = [x for row in paras for x in row if (x["record"] or {}).get("chunks")]
    for x, marked in zip(had, glossdoubt.unsure([x["record"]["chunks"] for x in had])):
        x["record"] = dict(x["record"], chunks=marked)
    import jobplace
    on = jobplace.on_said([((x["record"] or {}).get("made") or {}).get("on") for x in had
                           if isinstance((x["record"] or {}).get("made"), dict)])
    return {"text": dict(t, folder=folder), "made_on": on, "paras": paras, "count": n, "glossed": glossed, "again": again,
            "lang": languages.get_or_default(t["code"]).as_json(),       # lib/vocline.js draws a chunk's words by it
            "here": can, "levels": levels}


def chunk_words(code, chunk, variety=None):
    """The words of a chunk as written, in order: the reader's own panel's (lookup.look_up, which reads a word written
    apart as one and divides a language without spaces); no dictionary of the language here: its words by its spaces,
    or the chunk."""
    chunk = chunk[:400]
    try:
        import lookup
        got = [w.get("word") for w in (lookup.look_up(code, chunk, variety=variety) or {}).get("words") or ()]
    except Exception:                   # noqa: BLE001 -- a dictionary that cannot be read: the words by the spaces
        got = []
    got = [w for w in got if w] or languages.get_or_default(code).split_words(chunk)
    # the row's name is the word, without the sentence's marks around it (never a vowel sign, a letter's own)
    marks = "".join({x for x in chunk if unicodedata.category(x)[0] in "PSZ"})
    return [w for w in (w.strip(marks) for w in got) if w]


def words_read(q):
    """[{"sound", "likely"?, "alts"?} or None] for each of chunk_words' words of `chunk`, as its `sentence` reads them."""
    code, variety, chunk = q.get("code") or "", q.get("variety") or None, (q.get("chunk") or "")[:400]
    try:
        import readhere
        V = languages.LANGS[code].with_variety(variety) if variety and code in languages.LANGS else None
        return readhere.rows(V.key if V else code, chunk, q["sentence"][:1000], chunk_words(code, chunk, variety))
    except Exception:                   # noqa: BLE001 -- a reading is a help, never a fault
        return []


def _level_words(levels):
    try:
        import glossjob
        order = [n for n in glossjob.LEVELS_ORDER if n in (levels or ())]
        return [glossjob._LEVEL_WORDS.get(n, n) for n in order]
    except Exception:                   # noqa: BLE001
        return list(levels or ())


def _summary(t):
    c = texts.code_of(t["code"], t.get("variety"))
    ss = texts.text_sentences(t)
    done = sum(1 for _h, s in ss if (texts.sentence(c, t["gloss"], s) or {}).get("chunks"))
    L = languages.get_or_default(t["code"])
    return {"folder": t["folder"], "id": t["id"], "title": t["title"], "code": t["code"], "variety": t.get("variety"),
            "gloss": t["gloss"], "lang": L.variety_name_of(t.get("variety") or "") or L.name, "dir": L.dir,
            "changed": t.get("changed"), "count": len(ss), "glossed": done}


def _body(h):
    try:
        d = h._json_body()
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def _q(h):
    import urllib.parse
    return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query).items()}


def route(h, method, path, lend=None):
    """`lend(kind, args, why, title, unit, body)`: serve.py's _lend, the a0.7.0 jobs' one way to send."""
    if path == "/texts":
        return h._redirect("/texts/")
    if path in STATIC:
        name, ctype = STATIC[path]
        with open(os.path.join(HERE, name), "rb") as fh:
            return h.send_bytes(fh.read(), ctype)
    m = PAGE.match(path)
    if m:
        if method != "GET":
            return h._method_not_allowed()
        return h.send_html(page(m.group(1), m.group(2)))
    what = path[len("/texts/api/"):]
    try:
        if method == "GET" and what == "list":
            return h.send_json({"ok": True, "texts": [_summary(t) for t in texts.list_texts()]})
        if method == "GET" and what == "text":
            q = _q(h)
            got = text_view(q.get("folder") or "", q.get("id") or "")
            if got is None:
                return h.send_json({"ok": False, "error": "no such text"}, 404)
            return h.send_json(dict(got, ok=True))
        if method == "GET" and what == "words":
            q = _q(h)
            if q.get("sentence"):               # how each of those words is read there (lib/readhere.py), asked after them
                return h.send_json({"ok": True, "read": words_read(q)})
            return h.send_json({"ok": True, "words": chunk_words(q.get("code") or "", q.get("chunk") or "",
                                                                 q.get("variety") or None)})
        if method == "GET" and what == "task":
            t = tasks.get(_q(h).get("id") or "")
            if not t or t.get("kind") != texts.KIND:
                return h.send_json({"ok": False, "error": "no such task"}, 404)
            return h.send_json({"ok": True, "task": {k: t.get(k) for k in ("id", "state", "line", "done", "total",
                                                                            "error")}})
        if method != "POST":
            return h._method_not_allowed()
        body = _body(h)
        if what == "guess":
            return h.send_json({"ok": True, "code": texts.guess(body.get("text") or "")})
        if what == "new":
            text = (body.get("text") or "").strip()
            if not text:
                return h.send_json({"ok": False, "error": "There is no text to keep"}, 400)
            code = body.get("code") or texts.guess(text) or "en"
            gloss = body.get("gloss") or languages.gloss(None).code
            if gloss == languages.get_or_default(code).code:
                return h.send_json({"ok": False, "error": "A text is glossed in another language than its own"}, 400)
            t = texts.new_text(text, code, gloss, body.get("variety") or None, body.get("title"))
            return h.send_json({"ok": True, "text": dict(t, folder=texts.folder_of(t["code"], t.get("variety")))})
        if what == "change":
            t = texts.change_text(body.get("folder") or "", body.get("id") or "", text=body.get("text"),
                                  title=body.get("title"), code=body.get("code"), variety=body.get("variety"),
                                  gloss=body.get("gloss"))
            return h.send_json({"ok": True, "text": dict(t, folder=texts.folder_of(t["code"], t.get("variety")))})
        if what == "delete":
            return h.send_json({"ok": texts.delete_text(body.get("folder") or "", body.get("id") or "")})
        if what == "gloss":
            return _gloss(h, body, lend)
        if what.startswith("review/"):       # the review by an AI assistant (lib/glossreview.py), as a book's
            folder, tid = body.get("folder") or "", body.get("id") or ""
            if texts.read_text(folder, tid) is None:
                return h.send_json({"ok": False, "error": "no such text"}, 404)
            return h._review("text", "%s/%s" % (folder, tid), what[len("review/"):], body)
    except KeyError as e:
        return h.send_json({"ok": False, "error": str(e).strip("'")}, 404)
    except ValueError as e:
        return h.send_json({"ok": False, "error": str(e)}, 400)
    return h._not_found("no such door")


def _gloss(h, body, lend):
    folder, tid = body.get("folder") or "", body.get("id") or ""
    t = texts.read_text(folder, tid)
    if t is None:
        return h.send_json({"ok": False, "error": "no such text"}, 404)
    c = texts.code_of(t["code"], t.get("variety"))
    again = bool(body.get("again"))
    ss = [s for _h, s in texts.text_sentences(t, again)]
    if again:                           # Gloss again: only those this install could now do better, glossed afresh
        now = _here(t["code"], t["gloss"], t.get("variety"))
        recut = texts.shown(t["text"], c, t["gloss"])[1] == "before"        # its sentences of today have no gloss yet
        recs = [(s, texts.sentence(c, t["gloss"], s) or {}) for s in ss]
        ss = [s for s, rec in recs if (recut and not rec.get("chunks"))
              or texts.better(t["code"], t["gloss"], rec, t.get("variety"), now=now)]
    source = "text:%s/%s" % (folder, tid)
    why = ""
    args = {"surface": "text", "code": t["code"], "gloss": t["gloss"], "variety": t.get("variety")}
    if again:
        args["again"] = True
    if not _app():
        import jobplace                 # where it runs is the person's (a0.8.8)
        what, why = jobplace.decide("gloss", args, body) if ss and lend else ("here", "")
        if what == "refused":
            return h.send_json({"ok": False, "error": why}, 409)
        try:
            if what != "here":
                raise ValueError(why)
            tk = texts.gloss_sentences(t["code"], t["gloss"], ss, source, t.get("variety"), again=again)
            return h.send_json({"ok": True, "task": tk, "done": tk is None})
        except ValueError as e:
            why = str(e)
    else:
        why = "this device glosses nothing itself: a computer does"
    if lend is None:
        return h.send_json({"ok": False, "error": why}, 409)
    title = "Gloss the text «%s»" % t["title"]
    return lend("gloss", args, why, title, "text:%s/%s" % (folder, tid), body)


def page(folder=None, tid=None):
    import mobile
    langs, glosses = _langs()
    cfg = {"folder": folder, "id": tid, "langs": langs, "glosses": glosses, "app": _app(),
           "gloss": languages.gloss(None).code}
    where = "Texts"
    return """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
%(up)s<title>%(title)s &mdash; Parseh</title>
%(head)s
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/langs.css">
<link rel="stylesheet" href="/lib/mobile.css">
<link rel="stylesheet" href="/texts/texts.css">
<script src="/lib/parseh.js"></script>
<script src="/lib/jobs.js"></script>
<script src="/lib/later.js"></script>
<script src="/lib/vocline.js"></script>
<script src="/lib/glossreview.js"></script>
<script src="/lib/glosspage.js"></script>
</head><body class="tx-page">
%(bar)s
<main class="tx-main" id="tx">
  <noscript><p>The Texts shelf needs JavaScript.</p></noscript>
</main>
<script>window.TEXTS = %(cfg)s;</script>
<script src="/texts/texts.js"></script>
</body></html>
""" % {"title": "Text" if tid else "Texts",
       # the app's Back from a text is the shelf (lib/appbridge.js); from the shelf, the hub, as from any door
       "up": '<meta name="parseh-up" content="/texts/">\n' if tid else "", "head": mobile.app_head(), "bar": mobile.bar(where),
       "cfg": json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")}

