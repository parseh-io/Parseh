#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""After the answer, the study page helps as the readers do (a0.8.3; docs/words.md "After the answer").

Once an exercise of the Words door is answered, the study page (lib/words.js, its after-the-answer part in
lib/wordsafter.js) offers what a book's reader and a video's player offer for a word and a sentence:

  * a word the practice pack has no entry for is looked up through THE READERS' OWN DOOR (serve.py
    `_lookup_answer`, the code behind a book's `__lookup` and the player's /youtube/api/lookup): the dictionary's
    entries as a reader shows them (headword, its sound, part of speech, the source's register note, a verb's
    parts, how the word was reached, an analyzer's reading where one is chosen), with the sentences somebody
    translated that hold it -- each entry's meanings put in the gloss language where the dictionary's translation
    tables have them, as the door's tap does (wordspage._dictionary_meanings);
  * any sentence, a person's translation included, is read by a translation model at that moment: on this
    computer or device by the page's own seam (lib/mt.js), or, on a device, by a LINKED COMPUTER'S translator
    through a job (lib/syncjobs.py kind `translate`).  Nothing of the reading is stored, synced or put into the
    list of bad sentences: the job's record loses the sentence and its reading as soon as the page has read it
    (syncjobs.forget_result), and is pruned as any job is.

THE GATE IS THE PAGE'S: nothing of this is drawn before the answer.  The dictionary's door still refuses, as the
tap's does, a word that is the one the exercise asks while it is open (`closed`).

The doors, under /words/api/ (lib/wordspage.py hands them here):

    POST dict        {code, gloss, text, sentence?, closed?, corpus_offset?}
                     -> the readers' lookup answer + `state` ("ok" | "closed") and, per hit, `meanings` and `in`
    GET  live-where  ?code&gloss -> {"send", "computers": [{"id", "name", "can", "why"}], "deadline"}
    POST live-ask    {code, gloss, text, to} -> {"job", "name", "deadline"} | 409 in words
    GET  live-job    ?id -> {"state", "say", "reason", "name", "result"?}   (result: {"text", "by"})
    POST live-cancel {id} -> {"ok"}
"""
import concurrent.futures
import contextlib
import time

import languages

DOORS = ("dict", "live-where", "live-ask", "live-job", "live-cancel")

# THE PAGE'S DEADLINE for a linked computer's answer, in seconds (the brief's 7.5): what the jobs' path takes on
# this computer is a second or two (the round trip measured in the hand-over); a model loaded for the first time
# takes a few seconds more (quickmt about 2 s, NLLB 1.3B about 10 s).  Past it the page cancels the job and says why.
DEADLINE = 30
ASK_WAIT = 4.0          # seconds each linked computer has to say what it can, when what it last said is old
FRESH = 15.0            # what a computer said of itself is used as it is for this long


class DoorError(Exception):
    def __init__(self, msg, status=400):
        Exception.__init__(self, msg)
        self.status = status


def _pair(q):
    import wordspage
    code, gloss = wordspage.pair_of(q)
    return languages.get(code), languages.get(gloss)


# ---------------------------------------------------------------- the dictionary, through the readers' door

def dictionary(h, q):
    """The readers' lookup of one word of the exercise's sentence, for a word the pack has no entry for."""
    import wordspage
    L, G = _pair(q)
    text = str(q.get("text") or "").strip()[:80]
    if not text:
        raise DoorError("Which word?")
    closed = str(q.get("closed") or "")
    if closed:
        # the word the exercise asks, while it is open: never looked up here (the tap's own rule)
        got = wordspage.look_word(L.key, G.code, text, closed)
        if got.get("state") == "closed":
            return {"ok": True, "state": "closed", "word": text, "words": [], "pairs": []}
    body = {"text": text}
    sentence = q.get("sentence")
    if isinstance(sentence, str) and sentence.strip():
        body["sentence"] = sentence[:1000]
    for k in ("corpus_only", "corpus_offset", "corpus_limit", "lookup"):    # lookup: the other's too (lib/lookupboth.py)
        if k in q:
            body[k] = q[k]
    variety = L.key.split(".", 1)[1] if "." in L.key else None
    out = h._lookup_answer(L.code, body, G.code, variety)
    out["state"] = "ok"
    out["word"] = text
    # EACH ENTRY'S MEANINGS IN THE GLOSS LANGUAGE where the dictionary's translation tables have them (the door's
    # tap does the same): Wiktionary explains every language in English, and a learner of Italian glossed in
    # Persian reads Persian
    for w in (out.get("words") or []) + ((out.get("also") or {}).get("words") or []):
        for hit in w.get("hits") or []:
            try:
                meanings, said_in = wordspage._dictionary_meanings(L.code, G.code, hit)
            except Exception:                                  # noqa: BLE001 -- the senses as they are
                meanings, said_in = list(hit.get("senses") or []), "en"
            hit["meanings"] = meanings[:wordspage.LOOK_MEANINGS]
            hit["in"] = said_in
            hit.pop("entry", None)
    return out


# ---------------------------------------------------------------- a linked computer's translator

def _computers():
    """The computers this install is linked with that could take a job: never one that removed it, never a device
    that only calls (it takes no job)."""
    import syncjobs
    return syncjobs._partners()


def _said(pid):
    """What a linked computer says it can do: what it said lately, else asked now (ASK_WAIT), else None."""
    import syncjobs
    got = syncjobs._CAPS.get(pid)
    if got is not None and time.time() - got["at"] < FRESH:
        return got["caps"]
    try:
        import syncpeer
        ans, _ = syncpeer.call(pid, "jobs.caps", {}, timeout=ASK_WAIT)
        if isinstance(ans, dict) and ans.get("ok"):
            syncjobs._CAPS[pid] = {"caps": ans.get("caps") or {}, "at": time.time(), "name": ans.get("name") or ""}
            return syncjobs._CAPS[pid]["caps"]
    except Exception:                                          # noqa: BLE001 -- silence: not known
        pass
    return got["caps"] if got else None


def _why_not(name, caps, a, b):
    if caps is None:
        return "%s does not answer just now" % name
    if not caps.get("accepts"):
        return "%s does not accept jobs: turn on “Accept jobs from paired devices” in its Settings → Devices, under Jobs" % name
    if "%s-%s" % (a, b) not in (caps.get("translate") or []):
        return ("%s has no translator for %s into %s that runs on it: get one in its Settings → Reading help"
                % (name, languages.get_or_default(a).name, languages.get_or_default(b).name))
    return ""


def where(q):
    """Which linked computers could read this pair's sentences now -> {"send", "computers", "deadline"}: each with
    `can` (True, False, or None where it said nothing) and, where it cannot, why in words."""
    import syncjobs
    L, G = _pair(q)
    parts = _computers()
    if not parts:
        return {"ok": True, "send": syncjobs.switches()["send"], "computers": [], "deadline": DEADLINE}

    def one(p):
        caps = _said(p["id"])
        name = p.get("name") or (syncjobs._CAPS.get(p["id"]) or {}).get("name") or p["id"][:8]
        why = _why_not(name, caps, L.code, G.code)
        return {"id": p["id"], "name": name, "can": None if caps is None else not why, "why": why}
    if len(parts) == 1:
        rows = [one(parts[0])]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(parts))) as ex:
            rows = list(ex.map(one, parts))
    return {"ok": True, "send": syncjobs.switches()["send"], "computers": rows, "deadline": DEADLINE}


def ask(q):
    """A sentence sent to a linked computer to be read by its translator: a job of kind `translate`, offered to that
    computer first.  Refused in words where "send" is off, or where the computer said it cannot."""
    import syncjobs
    L, G = _pair(q)
    text = str(q.get("text") or "").strip()
    if not text:
        raise DoorError("Which sentence?")
    if len(text) > syncjobs.TRANSLATE_MAX:
        raise DoorError("That is longer than one sentence.")
    if not syncjobs.switches()["send"]:
        raise DoorError("Sending jobs to paired computers is off on this computer: Settings → Devices turns it on, under Jobs.", 409)
    pid = str(q.get("to") or "")
    p = [x for x in _computers() if x["id"] == pid]
    if not p:
        raise DoorError("That computer is not linked with this one.", 409)
    name = p[0].get("name") or pid[:8]
    caps = syncjobs._CAPS.get(pid)
    why = _why_not(name, caps["caps"], L.code, G.code) if caps else ""
    if why:
        raise DoorError(why[:1].upper() + why[1:] + ".", 409)
    job = syncjobs.ask("translate", {"from": L.code, "to": G.code, "text": text}, "Translate a sentence", prefer=pid)
    return {"ok": True, "job": job["id"], "name": name, "deadline": DEADLINE}


def follow(q):
    """The job as the page follows it; once it has ended, its sentence and reading go from the record."""
    import syncjobs
    jid = str(q.get("id") or "")
    v = syncjobs.view(jid)
    if v is None or v.get("kind") != "translate":
        raise DoorError("No such job.", 404)
    out = {"ok": True, "state": v["state"], "say": v.get("say") or "", "reason": v.get("reason") or "",
           "name": v.get("taken_by_name") or v.get("prefer_name") or ""}
    if v["state"] == "done":
        out["result"] = v.get("result") or {}
    if v["state"] not in syncjobs.OPEN:
        syncjobs.forget_result(jid)
    return out


def cancel(q):
    import syncjobs
    jid = str(q.get("id") or "")
    v = syncjobs.view(jid)
    if v is None or v.get("kind") != "translate":
        return {"ok": True}
    syncjobs.cancel(jid)
    with contextlib.suppress(Exception):
        syncjobs.forget_result(jid)
    return {"ok": True}


# ---------------------------------------------------------------- the doors

def api(h, method, what, q, body):
    """One door under /words/api/: `q` the query (GET), `body` the JSON (POST)."""
    want = "GET" if what in ("live-where", "live-job") else "POST"
    if method != want:
        return h._method_not_allowed()
    try:
        if what == "dict":
            return h.send_json(dict(dictionary(h, body), ok=True))
        if what == "live-where":
            return h.send_json(where(q))
        if what == "live-ask":
            return h.send_json(ask(body))
        if what == "live-job":
            return h.send_json(follow(q))
        return h.send_json(cancel(body))
    except DoorError as e:
        return h.send_json({"ok": False, "error": str(e)}, e.status)
