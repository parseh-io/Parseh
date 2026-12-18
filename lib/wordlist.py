#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Your words: the list of a pair's words with a search bar, forgetting one word, resetting the pair, and bringing
either back (a0.8.4; docs/words.md "Your words, forgetting a word, resetting a pair").

    /words/<pair>/list              the page: a table on a computer, two-line rows on a phone and in the app
    /words/lib/wordlist.js|css      its script and style (the pair's page and a word's page load them too)
    GET  /words/api/list            a page of rows: ?q, stage, level, topic, order, offset, limit
    GET  /words/api/mine            what the pair's page says: the count, the reset that can be brought back
    GET  /words/api/forget-plan     what forgetting a word deletes, and where it can be done (?key, unit)
    GET  /words/api/reset-plan      the reset in numbers, and where it can be done
    POST /words/api/forget          {key, unit?, where: everywhere | here}
    POST /words/api/reset           {where: everywhere | here, confirm: true}
    POST /words/api/bring-back      {id}: a copy made by a reset or a forgetting, on this device
    POST /words/api/study-it        {key}: a word the placement test counted as known becomes one to learn
    POST /words/api/study-again     {unit}: a word studied back to learning, due now, first in the next session (a0.8.5)
    POST /words/api/study-again-undo {id}: its file put back byte for byte

    SETS OF YOUR OWN (a0.8.4, the second brief; docs/words.md "Sets of your own"):
    GET  /words/api/sets            the pair's sets with their counts; ?key: also the sets that word is in
    GET  /words/api/set-plan        what deleting a set does, and where it can be done (?id)
    POST /words/api/set-make        {name}
    POST /words/api/set-rename      {id, name}
    POST /words/api/set-delete      {id, where: everywhere | here}
    POST /words/api/set-put         {id, word, meaning?, sentence?, own?}: the Words door only
    POST /words/api/set-remove      {id, key}

WHAT LIVES WHERE.  The store's files are lib/wordstore.py's (word_list, forget, reset, bring_back); "on this device
only" is the sync's (syncexchange.quiet_ok, change_quietly; docs/sync.md "On this device only, for a word").  This
module turns a request into those calls, says the choice each deletion has, and draws the page; lib/wordspage.py
hands it the requests (DOORS, PAGES)."""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import wordstore                                             # noqa: E402

GETS = ("list", "mine", "forget-plan", "reset-plan", "sets", "set-plan")
POSTS = ("forget", "reset", "bring-back", "study-it", "set-make", "set-rename", "set-delete", "set-put", "set-remove",
         "study-again", "study-again-undo")
DOORS = GETS + POSTS
STATIC = {"/words/lib/wordlist.js": ("wordlist.js", "text/javascript; charset=utf-8"),
          "/words/lib/wordlist.css": ("wordlist.css", "text/css; charset=utf-8")}
WHERE = ("everywhere", "here")


# ---------------------------------------------------------------- the choice every deletion has

def _partners():
    try:
        import syncpeer
        return [p for p in syncpeer.partners() if isinstance(p, dict) and p.get("id") and not p.get("removed_you")]
    except Exception:                                          # noqa: BLE001 -- no transport: no partner
        return []


def _exchange():
    try:
        import syncexchange
        return syncexchange
    except Exception:                                          # noqa: BLE001
        return None


def choice(uids, sync_first=True):
    """What the sheet offers -> {"partners": []} with no partner (one button: the deletion), or {"partners": [names],
    "here": {"ok": True} | {"ok": False, "why"}}: "on every device" always, "on this device only" where the sync can
    keep the partners' versions (syncexchange.quiet_ok).  A change not sent yet is synced first with a partner that
    answers (as the delete box does), and the box says what is true then."""
    parts = _partners()
    if not parts:
        return {"partners": []}
    out = {"partners": [p.get("name") or p["id"][:8] for p in parts]}
    X = _exchange()
    if X is None:
        out["here"] = {"ok": False, "why": "This cannot be done on this device alone."}
        return out
    got = X.quiet_ok(uids)
    if not got.get("ok") and sync_first and got.get("reason") in ("unsent", "pending"):
        X.sync_reachable(uids, why="before the forget box")
        got = X.quiet_ok(uids)
    out["here"] = {"ok": True} if got.get("ok") else {"ok": False, "why": _said(got.get("why"))}
    return out


def _said(w):
    w = str(w or "it cannot be done on this device alone now")
    return w[:1].upper() + w[1:] + ("" if w.endswith(".") else ".")


def _quiet(where, uids):
    """The `quiet` hook of wordstore.forget/reset for `where`, or None (an ordinary deletion).  "here" with no
    partner is the same as everywhere: there is nobody else."""
    if where not in WHERE:
        raise wordstore.WordsError("where must be one of %s" % ", ".join(WHERE))
    if where != "here" or not _partners():
        return None
    X = _exchange()
    if X is None:
        raise wordstore.WordsError("This cannot be done on this device alone.")
    got = X.quiet_ok(uids)
    if not got.get("ok"):
        X.sync_reachable(uids, why="before forgetting on this device only")
        got = X.quiet_ok(uids)
    if not got.get("ok"):
        raise wordstore.WordsError(_said(got.get("why")))
    return X.change_quietly


def _device_name():
    if not _partners():
        return ""
    try:
        import syncid
        return syncid.name() or ""
    except Exception:                                          # noqa: BLE001
        return ""


# ---------------------------------------------------------------- the doors

def api(h, method, what, q, body, pair_of):
    """One request of DOORS.  `pair_of(dict) -> (code, gloss)` is wordspage's (its refusal is the page's)."""
    if what in GETS:
        if method != "GET":
            return h._method_not_allowed()
        code, gloss = pair_of(q)
        if what == "list":
            stage = [s for s in str(q.get("stage") or "").split(",") if s] or None
            level = [x for x in str(q.get("level") or "").split(",") if x] or None
            out = wordstore.word_list(code, gloss, q=q.get("q") or "", stage=stage, level=level,
                                      topic=q.get("topic") or None, order=q.get("order") or "due",
                                      offset=q.get("offset") or 0, limit=q.get("limit") or wordstore.LIST_PAGE)
            if q.get("facets"):
                out["facets"] = facets(code, gloss)
            return h.send_json(dict(out, ok=True))
        if what == "mine":
            got = wordstore.word_list(code, gloss, limit=1, sounds=False)
            return h.send_json({"ok": True, "count": got["counts"]["all"], "counts": got["counts"],
                                "forgotten": len(got["forgotten"]), "resets": wordstore.resets(code, gloss),
                                "undo_days": wordstore.UNDO_DAYS, "sets": wordstore.sets(code, gloss)})
        if what == "sets":
            out = {"ok": True, "sets": wordstore.sets(code, gloss)}
            if q.get("key"):
                out["in"] = wordstore.sets_of(code, gloss, str(q["key"]))
            if q.get("id"):
                out["set"] = wordstore.set_words(code, gloss, str(q["id"]))
            return h.send_json(out)
        if what == "set-plan":
            if _gone_set(code, gloss, q.get("id")):
                return h.send_json(gone_answer(code, gloss, q.get("id"), delete=False))
            plan = wordstore.delete_set_plan(code, gloss, str(q.get("id") or ""))
            out = {k: plan[k] for k in ("id", "name", "words", "typed")}
            out["choice"] = choice(plan["uids"])
            return h.send_json(dict(out, ok=True))
        if what == "forget-plan":
            unit = q.get("unit") or None
            plan = wordstore.forget_plan(code, gloss, q.get("key") or "", unit)
            out = {k: plan[k] for k in ("key", "head", "units", "answers")}
            out["choice"] = choice(plan["uids"]) if plan["units"] else {"partners": []}
            return h.send_json(dict(out, ok=True, undo_days=wordstore.UNDO_DAYS))
        plan = wordstore.reset_plan(code, gloss)
        out = {k: plan[k] for k in ("words", "added", "waiting", "units", "placement", "known")}
        out["choice"] = choice(plan["uids"]) if plan["units"] else {"partners": [p.get("name") or p["id"][:8]
                                                                                for p in _partners()],
                                                                   "here": {"ok": True}}
        if not out["choice"]["partners"]:
            out["choice"] = {"partners": []}
        return h.send_json(dict(out, ok=True, undo_days=wordstore.UNDO_DAYS))
    if method != "POST":
        return h._method_not_allowed()
    code, gloss = pair_of(body)
    if what == "forget":
        plan = wordstore.forget_plan(code, gloss, str(body.get("key") or ""), body.get("unit") or None)
        quiet = _quiet(str(body.get("where") or "everywhere"), plan["uids"])
        got = wordstore.forget(code, gloss, plan["key"], body.get("unit") or None, quiet=quiet)
        return h.send_json(dict(got, ok=True, here_only=quiet is not None))
    if what == "reset":
        if body.get("confirm") is not True:
            raise wordstore.WordsError("a reset is asked twice: confirm it")
        plan = wordstore.reset_plan(code, gloss)
        quiet = _quiet(str(body.get("where") or "everywhere"), plan["uids"])
        got = wordstore.reset(code, gloss, quiet=quiet, by=_device_name())
        return h.send_json(dict(got, ok=True, here_only=quiet is not None))
    if what == "bring-back":
        return h.send_json(dict(wordstore.bring_back(code, gloss, str(body.get("id") or "")), ok=True))
    if what == "study-again":
        # STUDY AGAIN (a0.8.5): back to learning, due now, first in the next session; Undo by the copy's id
        return h.send_json(dict(wordstore.study_again(code, gloss, str(body.get("unit") or body.get("key") or "")),
                                ok=True))
    if what == "study-again-undo":
        return h.send_json(dict(wordstore.study_again_undo(code, gloss, str(body.get("id") or "")), ok=True))
    if what == "set-make":
        return h.send_json(dict(wordstore.make_set(code, gloss, body.get("name")), ok=True))
    if what == "set-rename":
        return h.send_json(dict(wordstore.rename_set(code, gloss, str(body.get("id") or ""), body.get("name")),
                                ok=True))
    if what == "set-delete":
        if _gone_set(code, gloss, body.get("id")):
            return h.send_json(gone_answer(code, gloss, body.get("id"), delete=True))
        plan = wordstore.delete_set_plan(code, gloss, str(body.get("id") or ""))
        quiet = _quiet(str(body.get("where") or "everywhere"), plan["uids"])
        got = wordstore.delete_set(code, gloss, plan["id"], quiet=quiet)
        return h.send_json(dict(got, ok=True, here_only=quiet is not None))
    if what == "set-put":
        own = body.get("own")
        return h.send_json(dict(wordstore.put_in_set(code, gloss, str(body.get("id") or ""),
                                                     str(body.get("word") or ""), str(body.get("meaning") or ""),
                                                     str(body.get("sentence") or ""),
                                                     own=bool(own) if own is not None else None), ok=True))
    if what == "set-remove":
        return h.send_json(dict(wordstore.remove_from_set(code, gloss, str(body.get("id") or ""),
                                                          str(body.get("key") or "")), ok=True))
    # study-it: a word the placement test counted as known, made a word to learn: added by hand, first in the next
    # session, with its first meaning (wordstore.add_confirm, the door's own adding)
    key = str(body.get("key") or "")
    w = wordstore.word_page(code, gloss, key)
    if w.get("state") == "unknown":
        raise wordstore.WordsError("the door does not know that word")
    meaning = ((w.get("senses") or [{}])[0].get("shown") or w.get("gloss") or "")
    got = wordstore.add_confirm(code, gloss, w.get("head") or key, meaning, own=False)
    return h.send_json(dict(got, ok=True))


# A SET ALREADY GONE (a0.8.5): deleted on another device, and a sync took it away while a page still showed it, or
# kept on another device only.  The books', the videos' and the decks' doors answer such a delete through the shelf
# lane's devicespage.delete_gone, and this door does too (the integration, X3), so the three say it in one wording:
# {ok, gone, said, state, everywhere}.  The plan asks devicespage.gone_words without deleting; a set kept on another
# device only is "elsewhere", and the page then offers Delete on every device.  Sync knowing nothing of it (nothing
# paired, or a set never synced) is a set deleted here.
GONE = {"ok": True, "gone": True, "said": "It was already deleted here.", "state": "deleted", "everywhere": False}


def gone_answer(code, gloss, sid, delete):
    owner = "wordset:%s/%s" % (wordstore.pair_name(code, gloss), str(sid or ""))
    try:
        import devicespage
        if delete:
            got = devicespage.delete_gone(owner)
        else:
            paired = any(not p.get("removed_you") for p in devicespage._partners())
            got = devicespage.gone_words(devicespage.exchange() if paired else None, owner)
    except Exception:                                   # noqa: BLE001 -- said plainly, never a failure
        got = {"state": "unknown"}
    if got.get("state") not in ("deleted", "elsewhere"):
        return dict(GONE)
    return {"ok": True, "gone": True, "said": got.get("said") or GONE["said"], "state": got["state"],
            "everywhere": bool(got.get("deleted_everywhere"))}


def _gone_set(code, gloss, sid):
    sid = str(sid or "")
    return bool(sid) and not any(x.get("id") == sid for x in wordstore.sets(code, gloss))


def facets(code, gloss):
    """The levels and the topics the filters offer: the pair's page's own (wordstore.levels, topics), and "Added by
    me" when anything was added."""
    import wordspage
    lv = wordstore.levels(code, gloss)
    tp = wordstore.topics(code, gloss)
    tops = [{"topic": t["topic"], "name": t["name"] if t.get("own_set") else wordspage.topic_name(t["topic"]),
             "own_set": bool(t.get("own_set"))} for t in (tp.get("topics") or [])
            if isinstance(t, dict) and t.get("topic")]
    if not any(t["topic"] == "added" for t in tops):
        tops.append({"topic": "added", "name": "Added by me"})
    return {"levels": [r["level"] for r in (lv.get("levels") or []) if r.get("level")], "topics": tops,
            "sets": wordstore.sets(code, gloss)}


def static(h, path):
    name, ctype = STATIC[path]
    with open(os.path.join(HERE, name), "rb") as fh:
        data = fh.read()
    return h.send_bytes(data, ctype)


# ---------------------------------------------------------------- the page

def page(code, gloss, W):
    """/words/<pair>/list: the shell of the door's pages with the list's own bar and region; wordlist.js draws the
    rows (a table on a computer, two-line rows on a phone and in the app).  `W` is lib/wordspage.py."""
    import languages
    L, G = languages.get(code), languages.get(gloss)
    body = """<p class="wd-back-line"><a class="wd-back" href="%(pair)s">&larr; %(name)s</a></p>
<h1 class="idx">%(name)s &middot; Your words</h1>
<div id="wl-root" data-wl-page="list" data-code="%(key)s" data-gloss="%(gloss)s" data-lang="%(lcode)s"
 data-dir="%(dir)s" data-gloss-lang="%(gcode)s" data-gloss-dir="%(gdir)s" data-lang-name="%(name)s"
 data-gloss-name="%(gname)s" data-pair-url="%(pair)s" data-undo-days="%(days)d">
<div class="wl-bar" role="search">
  <label class="wl-search"><span class="wl-sr">Search your words</span>
    <input type="search" id="wl-q" data-wl-q dir="auto" autocomplete="off" autocapitalize="off" spellcheck="false"
     placeholder="Search your words" aria-keyshortcuts="/"></label>
  <span class="wl-filters" data-wl-filters></span>
  <button type="button" class="wd-btn wl-filter-btn" data-wl-filter-open aria-haspopup="dialog">Filters</button>
</div>
<p class="wl-said" data-wl-said role="status" aria-live="polite">Loading&hellip;</p>
<p class="wl-forgotten-line" data-wl-forgotten-line hidden></p>
<div data-wl-list></div>
<p class="wl-more-line"><button type="button" class="wd-btn" data-wl-more hidden>Show more</button></p>
<section class="wl-forgotten" data-wl-forgotten hidden aria-labelledby="wl-fh">
  <h2 class="wd-h2" id="wl-fh">Forgotten recently</h2><ul class="wd-list" data-wl-forgotten-list></ul></section>
</div>
<noscript><p class="sub">This page is drawn by a script, and this browser is not running it.</p></noscript>""" % {
        "pair": W.esc(W.pair_url(code, gloss)), "name": W.esc(L.name), "key": W.esc(L.key), "gloss": W.esc(G.code),
        "lcode": W.esc(L.code), "dir": W.esc(L.dir), "gcode": W.esc(G.code), "gdir": W.esc(G.dir),
        "gname": W.esc(G.name), "days": wordstore.UNDO_DAYS}
    return W._shell("Your words · %s" % L.name, "words", body, script=False, attrs=' data-page="words-list"',
                    extra=TAGS)


TAGS = ('<link rel="stylesheet" href="/words/lib/wordlist.css">\n'
        '<script src="/words/lib/wordlist.js" defer></script>')
