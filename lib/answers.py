# SPDX-License-Identifier: GPL-3.0-or-later
"""A CHATBOT'S ANSWER SHARED TO PARSEH (a0.7.3, P3; docs/chatbot-round-trip.md section 3).

In the app, the person shares the chatbot's answer -- its file, or its message as text -- to Parseh.  The Android
shell posts the bytes to `POST /__answers/incoming?name=…`; this keeps them, finds the page that waits for an answer
(a draft whose value says "waiting", lib/drafts.waiting) and says which page to open.  The page then takes what was
given to it (`GET /__answers/?for=<its draft key>`), adds it to its answer box and claims it, so an answer is added
once, and arrives even when the shell's "open" was lost.

OR A TEXT TO READ (a0.8.11): what another app shares as text need not be an answer.  Every page that waits asks for
JSON, so what holds none (looks_like_answer) is given to no page by itself: the page that opens offers the waiting
pages and "Read it in Texts" (/texts/?shared=<token>), which puts it in the Texts shelf's paste box.

WHERE: beside the drafts (`config/answers/`, one JSON file per answer), worked out from drafts.STORE at every call,
so whatever points the drafts at a test's tree points these there too.  NEVER SYNCED (they are this device's
half-done work, as the drafts are); kept KEEP_DAYS, at most MAX_KEPT of them.

    answers.receive(raw, name)     -> {"token", "name", "chars", "for", "waiting": [...]}; ValueError in words
    answers.get(token)             -> the record with its text, or None
    answers.listing(for_key)       -> [{token, name, chars, at, for, claimed}]: given to that page, or to nobody
    answers.give(token, key)       -> the record, now given to that page
    answers.claim(token)           -> True when it was there
    answers.drop(token)            -> True when it was there
    answers.open_url(record)       -> the path the shell opens
    answers.choose_page(token, pick=None) -> (status, html)   the page that asks which waiting page it is for

Standard library only: a phone runs this.
"""
import html
import json
import os
import re
import secrets
import threading
import time
import urllib.parse

import drafts

MAX_BYTES = 16 * 1024 * 1024
KEEP_DAYS = 7
MAX_KEPT = 60
TYPES = ("text/plain", "application/json", "text/markdown", "text/x-markdown", "application/octet-stream",
         "text/json", "")
_TOKEN = re.compile(r"[a-f0-9]{24}")
_LOCK = threading.Lock()
NO_NAME = "shared answer"          # what was shared as text, with no file's name


def store_dir():
    return os.path.join(os.path.dirname(drafts.STORE), "answers")


def _path(token):
    if not _TOKEN.fullmatch(token or ""):
        raise ValueError("that is not an answer's token")
    return os.path.join(store_dir(), token + ".json")


def _load(token):
    try:
        with open(_path(token), encoding="utf-8") as fh:
            r = json.load(fh)
        return r if isinstance(r, dict) else None
    except (OSError, ValueError):
        return None


def _save(rec):
    os.makedirs(store_dir(), exist_ok=True)
    p = _path(rec["token"])
    with open(p + ".part", "w", encoding="utf-8") as fh:
        json.dump(rec, fh, ensure_ascii=False)
    os.replace(p + ".part", p)


def _all():
    try:
        names = os.listdir(store_dir())
    except OSError:
        return []
    out = []
    for n in names:
        if n.endswith(".json") and _TOKEN.fullmatch(n[:-5]):
            r = _load(n[:-5])
            if r:
                out.append(r)
    return sorted(out, key=lambda r: (r.get("at") or 0, r.get("ns") or 0), reverse=True)


def _sweep():
    now = time.time()
    for k, r in enumerate(_all()):
        if k >= MAX_KEPT or now - float(r.get("at") or 0) > KEEP_DAYS * 86400:
            try:
                os.unlink(_path(r["token"]))
            except OSError:
                pass


def type_ok(ctype):
    return (ctype or "").split(";")[0].strip().lower() in TYPES


def clean_name(name):
    name = os.path.basename(str(name or "").replace("\\", "/")).strip()
    name = re.sub(r"[\x00-\x1f\x7f]", "", name)[:120]
    return name or NO_NAME


def as_text(raw):
    """The bytes of a shared answer as text -> str; ValueError, in words, when it is not text."""
    if not raw:
        raise ValueError("nothing was shared: the answer is empty")
    if len(raw) > MAX_BYTES:
        raise ValueError("the answer is %.1f MB; at most %d MB is taken" % (len(raw) / 1048576.0, MAX_BYTES >> 20))
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("what was shared is not text: share the chatbot's answer file (.json, .txt or .md) "
                         "or its message")
    if "\x00" in text:
        raise ValueError("what was shared is not text: share the chatbot's answer file (.json, .txt or .md) "
                         "or its message")
    if not text.strip():
        raise ValueError("nothing was shared: the answer is empty")
    return text.replace("\r\n", "\n").replace("\r", "\n")


_JSON = re.compile(r"[\[{]\s*[\"\[{}\]]")


def looks_like_answer(text, name=""):
    """Is this a chatbot's answer to a prompt of Parseh's?  Every page that waits for one asked for JSON."""
    return (name or "").lower().endswith(".json") or bool(_JSON.search(text))


def receive(raw, name=None):
    """Keep what was shared; an answer is given to the page waiting for one, when exactly one waits."""
    text = as_text(raw)
    waits = drafts.waiting()
    rec = {"token": secrets.token_hex(12), "name": clean_name(name), "chars": len(text), "at": round(time.time(), 3), "ns": time.time_ns(),
           "for": waits[0]["key"] if len(waits) == 1 and looks_like_answer(text, name) else "", "claimed": False, "text": text}
    with _LOCK:
        _save(rec)
        _sweep()
    out = {k: v for k, v in rec.items() if k != "text"}
    out["waiting"] = waits
    return out


def get(token):
    with _LOCK:
        return _load(token)


def _public(r):
    return {k: r.get(k) for k in ("token", "name", "chars", "at", "for", "claimed")}


def listing(for_key=None):
    """The answers given to that page and not yet claimed, then those given to nobody (oldest first, the order they
    arrived): what a page waiting for an answer takes or offers."""
    with _LOCK:
        recs = _all()
    mine = [r for r in recs if not r.get("claimed") and for_key and r.get("for") == for_key]
    free = [r for r in recs if not r.get("claimed") and not r.get("for")]
    key = lambda r: (r.get("at") or 0, r.get("ns") or 0)
    return [_public(r) for r in sorted(mine, key=key)] + [_public(r) for r in sorted(free, key=key)]


def give(token, key):
    key = drafts.check_key(key)
    with _LOCK:
        r = _load(token)
        if not r:
            return None
        r["for"] = key
        _save(r)
    return r


def claim(token):
    with _LOCK:
        r = _load(token)
        if not r:
            return False
        r["claimed"] = True
        _save(r)
    return True


def drop(token):
    with _LOCK:
        try:
            os.unlink(_path(token))
            return True
        except OSError:
            return False


def _with_answer(href, token):
    parts = urllib.parse.urlsplit(href)
    q = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    q = [(k, v) for k, v in q if k != "answer"] + [("answer", token)]
    return urllib.parse.urlunsplit(("", "", parts.path, urllib.parse.urlencode(q), ""))


def open_url(rec):
    """Where the shell goes with an answer: the page it was given to, or the page that asks which."""
    if rec.get("for"):
        for w in drafts.waiting():
            if w["key"] == rec["for"]:
                return _with_answer(w["href"], rec["token"])
    return "/__answers/choose?token=" + rec["token"]


_PAGE = """<!doctype html>
<html lang="en" data-mode="mobile"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>%(title)s</title>
<link rel="stylesheet" href="/lib/parseh.css">
<link rel="stylesheet" href="/lib/mobile.css">
<script src="/lib/parseh.js"></script>
<style>
.ans-page{max-width:36rem;margin:0 auto;padding:16px}
.ans-page h1{font-size:1.3rem;margin:8px 0 12px}
.ans-ways{list-style:none;margin:16px 0;padding:0;display:grid;gap:10px}
.ans-ways a{display:block;min-height:48px;padding:12px 14px;border:1px solid var(--rule);border-radius:12px;
  background:var(--card);color:var(--ink);text-decoration:none}
.ans-ways a b{display:block}
.ans-ways a span{display:block;font-size:.85rem;color:var(--dim);margin-top:2px}
.ans-fact{color:var(--dim)}
.ans-said{margin:8px 0;padding:8px 12px;border-inline-start:3px solid var(--rule);white-space:pre-line;overflow-wrap:anywhere}
</style>
</head><body class="m-page">
<main class="ans-page" id="answers-choose">
<h1>%(title)s</h1>
%(body)s
</main>
</body></html>
"""


def _ago(at):
    s = max(0, int(time.time() - (at or 0)))
    return "just now" if s < 60 else ("%d min ago" % (s // 60) if s < 3600 else "%d h ago" % (s // 3600))


def _in_texts(r):
    """"Read it in Texts": a way for the list, or the line that says why not."""
    import texts
    n = r.get("chars") or 0
    if n > texts.TEXT_MAX:
        return "", ("<p>It is too long to read in Texts: a text there has at most %s characters.</p>"
                    % format(texts.TEXT_MAX, ","))
    return ('<li><a href="/texts/?shared=%s" data-ans-texts><b>Read it in Texts</b><span>Parseh glosses it, and it '
            "stays on your Texts shelf</span></a></li>" % r["token"]), ""


def choose_page(token, pick=None):
    """(status, html, redirect): with `pick` the answer is given to that page and the page opens (a redirect);
    without, the page lists the pages waiting for an answer, or says none waits, and offers to read it in Texts."""
    r = get(token) if _TOKEN.fullmatch(token or "") else None
    if not r:
        return 404, _PAGE % {"title": "That answer is not here", "body":
                             "<p>It may have been used already, or kept longer than %d days.</p>"
                             '<p><a class="dk-btn" href="/">Back to Parseh</a></p>' % KEEP_DAYS}, None
    waits = drafts.waiting()
    if pick:
        for w in waits:
            if w["key"] == pick:
                give(token, pick)
                return 303, "", _with_answer(w["href"], token)
    fact = '<p class="ans-fact">%s · %s characters · %s</p>' % (
        html.escape(r.get("name") or ""), format(r.get("chars") or 0, ","), _ago(r.get("at")))
    answer = looks_like_answer(r.get("text") or "", r.get("name"))
    read, long_ = _in_texts(r)
    if not answer and r.get("name") == NO_NAME:
        fact = fact.replace(NO_NAME, "a shared text", 1)
    if not answer:                      # its first words, so that the person sees which text it is
        said = (r.get("text") or "").strip()
        fact += '<p class="ans-said" dir="auto">%s</p>' % html.escape(said[:160] + ("…" if len(said) > 160 else ""))
    if not waits:
        video = ('<li><a href="/m/videos/add/"><b>Add a video</b><span>Start an add, and use '
                 'the answer there</span></a></li>')
        body = (fact + long_ + '<ul class="ans-ways">' + (video + read if answer else read + video) +
                '<li><a href="/"><b>Back to Parseh</b></a></li></ul>'
                "<p>%s is kept for %d days: on the page "
                "that asked for it, the answer step offers it (<b>Use it</b>), or choose it there with "
                "<b>Choose the answer file</b>.</p>" % ("The answer" if answer else "A chatbot’s answer", KEEP_DAYS))
        return 200, _PAGE % {"title": "No page is waiting for this answer" if answer else
                             "What should Parseh do with this text?", "body": body}, None
    items = "".join('<li><a href="/__answers/choose?%s"><b>%s</b><span>%s · %s</span></a></li>' % (
        html.escape(urllib.parse.urlencode({"token": token, "pick": w["key"]})),
        html.escape(w.get("title") or w["href"]), html.escape(w.get("what") or w["href"]), _ago(w.get("at")))
        for w in waits)
    if not answer:
        return 200, _PAGE % {"title": "What should Parseh do with this text?", "body": fact + long_ +
                             '<ul class="ans-ways">' + read + "</ul>" +
                             "<p>Or, where it is a chatbot’s answer, give it to the page that waits for one:</p>"
                             '<ul class="ans-ways" id="answers-waiting">' + items + "</ul>"}, None
    return 200, _PAGE % {"title": "Which page is this answer for?",
                         "body": fact + '<ul class="ans-ways" id="answers-waiting">' + items + "</ul>" + long_ +
                         ('<ul class="ans-ways">' + read + "</ul>" if read else "")}, None
