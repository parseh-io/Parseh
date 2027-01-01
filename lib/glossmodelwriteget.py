# SPDX-License-Identifier: GPL-3.0-or-later
"""The writing model on this computer: a named size fetched, or a file of the person's own taken; then EARNED.

    glossmodel/writing/<file>.gguf   a size fetched from Settings (a file of the person's own stays where it is)
    glossmodel/writing.json          which model, and what it earned per language (lib/glossmodel.py reads it)

The earning is a task of lib/tasks.py, run after every install and on "Ask again": for each language that has a
dictionary and a corpus here, the questions of lib/glossmodelearn.py, each job passed or not by its rule, and the
seconds one question took.  A language with nothing to ask earns nothing: the model is never asked there.
"""
import json
import os
import shutil
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import glossmodel           # noqa: E402
import glossmodelwrite      # noqa: E402

FOLDER = os.path.join(glossmodel.FOLDER, "writing")
URL = "https://huggingface.co/%(repo)s/resolve/%(revision)s/%(file)s"
QUESTIONS = {"pick": 40, "smooth": 30, "write": 30, "divide": 20}
# divide's questions held back, asked only of a pair whose 20 answers fall within one question of the threshold
# (glossmodelearn.on_the_line): it flipped between two installs at 20
DIVIDE_MORE = 20
DISK_MARGIN = 300 * 1000 * 1000
KIND = "glossmodel-writing"
# how many questions a page of a book asks at most: one per word with two or more meanings in the dictionary.  On
# pages of 250 words of the owner's shelf there were 178 (a Persian novel) and 164 (an English one); the page time
# the door shows is this many times one question measured on this computer
ASKED_PER_PAGE = 170
# a sentence of 15 words asks at most this many questions (the page's 170 for 250 words): the seconds a sentence the
# door says, from the seconds a question measured on this computer
WORDS_PER_SENTENCE = 15
ASKED_PER_SENTENCE = ASKED_PER_PAGE * WORDS_PER_SENTENCE / 250.0


class ModelError(ValueError):
    """Said to a person as it is."""


class Yielded(Exception):
    """A pair's own earning gave way to a book being glossed: nothing was written, it is asked again later."""


# A PAIR'S OWN EARNING (a0.8.7): a pair whose corpus or sentence model arrived after the model was earned (so the
# install's earning could not ask it) earns its write verdicts in the background, one pair at a time, never while a
# book is being glossed (_glossing), stoppable as any task; until then the size's pin's verdicts serve it
# (glossmodel.write_entry).  PARSEH_EARN_PAIRS=0 turns it off (a measuring tree that must not be disturbed).
AUTO_EARN = os.environ.get("PARSEH_EARN_PAIRS", "1") != "0"
CHECK_EVERY = 60            # seconds between two looks for a pair to earn
QUIET = 60                  # seconds without a question of glossing before a pair's earning starts or goes on
WAIT = 15                   # seconds between two looks while a book is being glossed
_AUTO = {"thread": None, "checked": -1e9, "stopped": False}
_AUTO_LOCK = threading.Lock()
_DONE = set()               # (model path, source, learner's language) not asked again by this program run


_JOB = {"state": "idle"}
_LOCK = threading.Lock()
_cancel = threading.Event()


def job():
    with _LOCK:
        return dict(_JOB)


def running():
    return job().get("state") == "running"


def _note(**kw):
    with _LOCK:
        _JOB.update(kw)


def sizes():
    return glossmodelwrite.SIZES


def _path_of(size):
    return os.path.join(FOLDER, glossmodelwrite.SIZES[size]["file"])


def status():
    now = job()                 # before the files: one that ends meanwhile is not said done beside "not here" (getsentmodel)
    rec = glossmodel.writing_record() or {}
    have = {k: os.path.isfile(_path_of(k)) and os.path.getsize(_path_of(k)) == v["size"]
            for k, v in glossmodelwrite.SIZES.items()}
    import download
    # what a stopped Install left: the next Install goes on from it (download.fetch resumes the .part)
    part = {k: download.leftover(_path_of(k)) for k in glossmodelwrite.SIZES if not have[k]}
    import llamaruntime
    program = llamaruntime.status()     # what the model runs in: here or not, what installing it takes
    poke()                              # a corpus fetched since: its pair may earn now
    return {"record": rec, "sizes": glossmodelwrite.SIZES, "have": have, "program": program,
            # per pair and job, which verdict is in force: earned on this computer ("here") or the pin's, earned on
            # the makers' computer ("pin", what it was earned on: write_from_pin_on)
            "write_from": glossmodel.write_from(rec), "write_from_pin_on": glossmodelwrite.PIN_WRITE_ON,
            "measured": _measured(),
            "part": {k: n for k, n in part.items() if n},
            "job": now, "asked_per_page": ASKED_PER_PAGE,
            "in_use": glossmodel._W.get("writer") is not None}


_STEPS = {"at": 1, "of": 1}


def _next():
    _STEPS["at"] += 1


def has_program():
    return bool(glossmodelwrite.runtime_python())


def _program(say):
    """The program the model runs in, installed first where it is not here: one press installs both."""
    import llamaruntime
    if has_program():
        return
    try:
        llamaruntime.build(say=lambda line, done=None, total=None: say(line, done or 0, total or 0), cancel=_cancel)
    except llamaruntime.ModelError as e:
        _note(failed_at="program")
        raise ModelError(str(e))


def _stopped_says():
    """What Stop left, for the pages: it differs with the step it came in."""
    if not has_program():
        import llamaruntime
        if llamaruntime.road() == "ready":
            return "Stopped. What arrived of the program is kept, and the next press goes on from there."
        return "Stopped. The program is not installed: the next press starts it again from its beginning."
    import download
    if any(download.leftover(_path_of(z)) for z in glossmodelwrite.SIZES):
        return "Stopped. What arrived of the model is kept, and the next press goes on from there."
    return "Stopped while the model was being tried."


def _start(label, work, steps=1):
    """One job in the background.  `steps`: how many the work itself has (_next() at the start of each after its
    first); the program is one more, before them, where it is not here."""
    import llamaruntime
    if not has_program():
        why = llamaruntime.cannot()
        if why:
            raise ModelError(why)
        if llamaruntime.busy():
            raise ModelError("The program the writing model runs in is being installed already. Wait until that is done.")
    with _LOCK:
        if _JOB.get("state") == "running":
            return {"ok": False, "error": "The writing model is busy already.", "code": "busy"}, 409
        _JOB.clear()
        _JOB.update(state="running", now="", error="", done=0, total=0, started=time.time())
    _cancel.clear()
    program = not has_program()
    _STEPS.update(at=1, of=steps + program)
    import tasks

    def task(t):
        last = [0.0]

        def say(line, done=None, total=None):
            if _STEPS["of"] > 1:
                line = "Step %d of %d. %s" % (_STEPS["at"], _STEPS["of"], line)
            _note(now=line, **({} if done is None else {"done": done, "total": total}))
            now = time.monotonic()
            if done is None or now - last[0] >= 1.0 or (total and done >= total):
                last[0] = now
                t(line, done=done, total=total)
        t.record["_on_cancel"] = stop
        import download
        try:
            if program:
                _program(say)
                _next()
            work(say)
            _note(state="done", now="")
        except download.Cancelled:
            _note(state="stopped", now="", said=_stopped_says())
            raise tasks.Cancelled("Stopped")
        except Exception as e:
            _note(state="failed", now="", error=str(getattr(e, "say", None) or download.said(e))[:400])
            raise RuntimeError(str(e)[:400])
        return {"line": "Done"}
    tid = tasks.start("glossmodel", label, task, act=None, label=label, fresh_only=True,
                      shown_as="%s@%.3f" % (KIND, _JOB["started"]))
    _note(task=tid)
    return {"ok": True, "job": job()}, 202


def get(size):
    """Fetch a named size -- and first the program it runs in, where that is not here -- then earn it."""
    if size not in glossmodelwrite.SIZES:
        raise ModelError("There is no size %r: small, medium or large." % (size,))
    pin = glossmodelwrite.SIZES[size]

    def work(say):
        import download
        import project
        import version
        dest = _path_of(size)
        os.makedirs(FOLDER, exist_ok=True)
        if not (os.path.isfile(dest) and os.path.getsize(dest) == pin["size"]):
            free = shutil.disk_usage(FOLDER).free
            if free < pin["size"] - download.leftover(dest) + DISK_MARGIN:
                raise ModelError("The disk has %s free, and the %s writing model needs %s."
                                 % (download.size_text(free), size, download.size_text(pin["size"] + DISK_MARGIN)))
            say("Fetching the %s writing model" % size, download.leftover(dest), pin["size"])
            download.fetch(URL % pin, dest, cancel=_cancel, sha256=pin["sha256"], size=pin["size"],
                           limit=pin["size"] + 1, progress=lambda d, _w, _p: say(
                               "Fetching the %s writing model: %s of %s" % (size, download.size_text(d),
                                                                            download.size_text(pin["size"])),
                               d, pin["size"]),
                           headers={"User-Agent": project.agent(version.VERSION)})
            _next()
        _use(dest, pin["name"], size, say)
    whole = os.path.isfile(_path_of(size)) and os.path.getsize(_path_of(size)) == pin["size"]
    return _start("Installing the %s writing model" % size, work, steps=1 if whole else 2)


def get_program():
    """The program alone, for a model that is here and was asked already: what it earned stands."""
    return _start("Installing the program the writing model runs in", lambda say: None, steps=0)


def step():
    """The writing model as ONE step of Settings -> Reading help (lib/glossladder.py): the two things it is made of,
    each here or not, what one press would fetch, and the install under way.  Files alone are read."""
    import download
    import llamaruntime
    program = llamaruntime.status()
    rec = glossmodel.writing_record() or {}
    small = glossmodelwrite.SIZES["small"]
    path = rec.get("path")
    if path and os.path.isfile(path):
        f = {"here": True, "name": rec.get("name"), "size": os.path.getsize(path), "left": 0}
        body = {"model": "writing", "program": True}
    else:
        dest = _path_of("small")
        whole = os.path.isfile(dest) and os.path.getsize(dest) == small["size"]
        f = {"here": whole, "name": small["name"], "size": small["size"],
             "left": 0 if whole else small["size"] - download.leftover(dest)}
        body = {"model": "writing", "size": "small"}
    j = job()
    return {"program": program, "file": f, "ready": bool(rec.get("path")) and f["here"] and program["here"], "body": body,
            "download": f["left"] + (0 if program["here"] else program["plan"]["download"]),
            "job": {k: j.get(k) for k in ("state", "now", "done", "total", "error", "failed_at", "said")}}


def use_own(path):
    """A GGUF file of the person's own, where it is: inspected, then earned."""
    import lmgguf
    path = os.path.expanduser(str(path or "").strip())
    if not path:
        raise ModelError("Write the place of a .gguf file on this computer.")
    try:
        ident = lmgguf.identity(path)
        lmgguf.inspect(ident["path"])
    except lmgguf.ScoringError as e:
        raise ModelError(e.say)
    real = ident["path"]
    return _start("Trying your own writing model", lambda say: _use(real, os.path.basename(real), "own", say))


def again():
    rec = glossmodel.writing_record() or {}
    if not rec.get("path") or not os.path.isfile(rec["path"]):
        raise ModelError("No writing model is installed.")
    return _start("Asking the writing model again", lambda say: _use(rec["path"], rec.get("name"), rec.get("size"), say))


def _measured_file():
    return os.path.join(FOLDER, "measured.json")


def _keep_measured(size, seconds):
    """What a named size took on this computer, kept when another is installed: each card says it."""
    if size not in glossmodelwrite.SIZES or not seconds:
        return
    try:
        with open(_measured_file(), encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        got = {}
    got[size] = dict(seconds, at=int(time.time()))
    os.makedirs(FOLDER, exist_ok=True)
    tmp = _measured_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(got, f)
    os.replace(tmp, _measured_file())


def _measured():
    """{size: {"sentence": seconds at most for a sentence of WORDS_PER_SENTENCE words, "phrase": seconds a phrase
    made natural}} for the sizes asked on this computer."""
    try:
        with open(_measured_file(), encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for k, v in got.items():
        if k in glossmodelwrite.SIZES and isinstance(v, dict):
            out[k] = {"sentence": round(float(v.get("pick") or 0) * ASKED_PER_SENTENCE, 1) if v.get("pick") else None,
                      "phrase": round(float(v["smooth"]), 1) if v.get("smooth") else None,
                      "chunk": round(float(v["write"]), 1) if v.get("write") else None}
    return out


def _use(path, name, size, say):
    glossmodel.close_writer()
    _DONE.clear()                       # an install or "Ask again" earns every pair; a Stop of a pair's is forgotten
    _AUTO["stopped"] = False
    rec = {"name": name, "size": size, "path": path, "earned": {}, "earned_smooth": {}, "seconds": {},
           "meanings": (glossmodelwrite.SIZES.get(size) or {}).get("meanings"),   # the write question's, per model
           "asked": time.strftime("%Y-%m-%d %H:%M")}
    glossmodel.write_record(dict(rec, earning=True))
    earn(path, rec, say)
    _keep_measured(size, rec.get("seconds"))
    rec.pop("earning", None)
    glossmodel.write_record(rec)


def _pairs_here():
    """(language, learner's language) pairs whose corpus is here, and every language with a dictionary."""
    import corpus
    import lookup
    out = []
    try:
        names = sorted(os.listdir(corpus.CORPUS_DIR))
    except OSError:
        names = []
    for n in names:
        if n.endswith(".db") and n.count("-") == 1 and "." not in n[:-3]:
            a, b = n[:-3].split("-")
            for code, gloss in ((a, b), (b, a)):
                if os.path.isfile(lookup.path_for(code)) and (code, gloss) not in out:
                    out.append((code, gloss))
    return out


def earn(path, rec, say, writer=None, only=None, yield_=None):
    """Ask the questions, fill rec["earned"] {code: {job: {"ok", "why"}}}, rec["earned_smooth"] {gloss: {...}} and
    rec["seconds"] {job: one question's seconds}.  `only`: [(source, learner's language)], the write questions of
    those pairs alone (a pair's own earning), rec["seconds"] left as it is; `yield_`: asked before each question, True
    raises Yielded."""
    import download
    import glossmodelearn
    say("Asking the writing model: choosing its questions from your dictionaries and corpora")
    pairs = _pairs_here() if only is None else [p for p in _pairs_here() if p in set(only)]
    plan = []
    more = {}
    if only is not None:
        _plan_write(pairs, plan, more, divide=False)
        if not plan:                    # nothing to ask: the model is not even loaded
            say("Done", 0, 0)
            return rec
        return _ask_plan(path, rec, say, writer, plan, more, yield_, seconds=False)
    # pick and order: per language, against ONE learner's language (English first), the first that has questions --
    # the lexicon's (glosslexicon.earning_items) where it has some, else the corpus's, which exist against English only
    # (glossmodelearn.pick_items); what is earned is kept per language (docs/glossing.md "The models (H)")
    for code in sorted({c for c, _g in pairs}):
        for gloss in sorted({g for c, g in pairs if c == code and g != code}, key=lambda g: (g != "en", g)):
            qs = glossmodelearn.items(code, gloss, "pick", QUESTIONS["pick"])
            if qs:
                plan.extend((code, gloss, q) for q in qs)
                break
    # smoothing: per SOURCE and learner's language (a Persian phrase put in English is not a Turkish one), phrases
    # COMPOSED in the source's order (glossmodelearn.composed_items), which must come back as the person wrote them,
    # and composed phrases with ONE WRONG WORD (wrong_word_items), which must be left as they are: the review of
    # real glosses found that smoothing a wrong phrase into another wrong one harms.  Without a sentence model to
    # link the words, the mild damage (two words swapped, a small word dropped or added), per learner's language.
    smooth_glosses = sorted({g for _c, g in pairs if g in glossmodelwrite.SMALL})
    for gloss in smooth_glosses:
        codes = sorted({c for c, g in pairs if g == gloss and c != gloss})
        some = False
        for code in codes:
            try:
                with glossmodel.sentence(code) as s:
                    qs = glossmodelearn.composed_items(code, gloss, QUESTIONS["smooth"], s)
                    if qs:
                        qs += glossmodelearn.wrong_word_items(code, gloss, QUESTIONS["smooth"], s)
            except Exception:
                qs = []
            plan.extend((code, gloss, dict(q, source=code)) for q in qs)
            some = some or bool(qs)
        if not some and codes:
            plan.extend((codes[0], gloss, q) for q in glossmodelearn.items(codes[0], gloss, "smooth", QUESTIONS["smooth"]))
    _plan_write(pairs, plan, more)
    return _ask_plan(path, rec, say, writer, plan, more, yield_)


def _plan_write(pairs, plan, more, divide=True):
    import glossmodelearn
    # writing a chunk's gloss (L5): per source and learner's language, with the translator's translation where a
    # translator is on this computer ("write") and with none ("write_alone"), judged by the sentence model against
    # the person's own translation of the chunk (glossmodelearn.write_items)
    for code, gloss in sorted(p for p in pairs if p[0] != p[1]):
        try:
            import glosstranslate
            mt = glosstranslate.translator(code, gloss)
        except Exception:
            mt = None
        try:
            with glossmodel.sentence(code) as s:
                if s is None:
                    continue
                alone = glossmodelearn.write_items(code, gloss, QUESTIONS["write"], s)
                plan.extend((code, gloss, dict(q, job="write_alone", source=code)) for q in alone)
                if mt:
                    tr = glossmodelearn.write_items(
                        code, gloss, QUESTIONS["write"], s,
                        translator=lambda x, c=code, g=gloss: glosstranslate.translate(c, g, [x])[0])
                    plan.extend((code, gloss, dict(q, job="write", source=code)) for q in tr)
                # dividing a translation among the chunks (6.M.2): a person's sentence cut into chunks, judged on the
                # words whose chunk two witnesses agree on (glossmodelearn.divide_items)
                if not divide:
                    continue
                dv = glossmodelearn.divide_items(code, gloss, QUESTIONS["divide"] + DIVIDE_MORE, s)
                plan.extend((code, gloss, dict(q, job="divide", source=code)) for q in dv[:QUESTIONS["divide"]])
                more[(gloss, code)] = [(code, gloss, dict(q, job="divide", source=code))
                                       for q in dv[QUESTIONS["divide"]:]]
        except Exception:
            continue


def _ask_plan(path, rec, say, writer, plan, more, yield_=None, seconds=True):
    import download
    import glossmodelearn
    own = writer is None
    w = writer or glossmodelwrite.Writer(path)
    try:
        rows, times = {}, {"pick": [], "smooth": [], "write": [], "divide": []}
        queue = list(plan)
        k = 0
        while True:
            if not queue and more:
                # every first answer is in: the divide pairs on the line get their held-back questions (once)
                for key in sorted(more):
                    if glossmodelearn.on_the_line("divide", rows.get(("divide", key), [])):
                        queue.extend(more[key])
                more.clear()
            if not queue:
                break
            code, gloss, q = queue.pop(0)
            if _cancel.is_set():
                raise download.Cancelled()
            if yield_ is not None and yield_():
                raise Yielded()
            k += 1
            total = k + len(queue)
            say("Asking the writing model what Parseh knows: %d of %d" % (k, total), k - 1, total)
            t = time.monotonic()
            if q["job"] == "divide":
                g0 = str(gloss).split(".")[0]
                raw = w.divide(code, gloss, q["sentence"], q["translation"], q["chunks"],
                               q["meanings"] if g0 in glossmodel.DIVIDE_MEANINGS else None, glossmodel.DIVIDE_LANGUAGE,
                               glossmodel.DIVIDE_CONTIGUOUS)
                times["divide"].append(time.monotonic() - t)
                d = glossmodelwrite.read_division(q["translation"], len(q["chunks"]), raw, q["meanings"])
                r, wr, n = glossmodelearn.divide_score(q, d)
                rows.setdefault(("divide", (gloss, code)), []).append({"right": r, "wrong": wr, "anchors": n})
                continue
            if q["job"] in ("write", "write_alone"):
                got = w.write(code, gloss, q["sentence"], q["translation"], q["chunk"], q["units"])
                times["write"].append(time.monotonic() - t)
                got, kept, _why = glossmodel.write_judged(code, gloss, got, q["translation"], q["units"],
                                                          q.get("links"))
                kept = bool(got) and kept
                win = 0
                if kept and got.casefold() != q["composed"].casefold():
                    with glossmodel.sentence(code) as s:
                        c, wv = s.near(q["reference"], [q["composed"], got])
                    win = 1 if wv > c + glossmodelearn.WRITE_NEAR else -1 if wv < c - glossmodelearn.WRITE_NEAR else 0
                rows.setdefault((q["job"], (gloss, code)), []).append({"kept": kept, "win": win, "got": got})
                continue
            if q["job"] == "pick":
                ranks = w.order(code, gloss, q["sentence"], q["span"], q["options"])
                rows.setdefault(("pick", code), []).append({"answer": q["answer"], "got": ranks[0], "ranks": ranks,
                                                            "gloss": gloss})
                times["pick"].append(time.monotonic() - t)
            else:
                got = w.smooth(code, gloss, q["phrase"])
                key = (gloss, q.get("source"))
                if q.get("keep"):
                    kept = got is None or " ".join(got.split()) == " ".join(q["phrase"].split())
                    rows.setdefault(("keep", key), []).append({"answer": 0, "got": 0 if kept else 1})
                else:
                    want = q.get("answer_text") or q["options"][q["answer"]]["equivalent"]
                    rows.setdefault(("smooth", key), []).append({"answer": 0, "got": 0 if got == want else 1})
                times["smooth"].append(time.monotonic() - t)
    finally:
        if own:
            w.close()
    for (job, key), rs in rows.items():
        if job == "pick":
            for j in ("pick", "order"):
                ok, why = glossmodelearn.passed(j, rs)
                rec["earned"].setdefault(key, {})[j] = {"ok": ok, "why": why, "n": len(rs), "against": rs[0]["gloss"]}
        elif job == "smooth":
            gloss, source = key
            ok, why = glossmodelearn.passed("smooth", rs)
            keep = rows.get(("keep", key))
            if keep is not None:
                ok_k, why_k = glossmodelearn.passed("keep", keep)
                ok, why = ok and ok_k, why + "; " + why_k
            one = {"ok": ok, "why": why, "n": len(rs) + len(keep or [])}
            got = rec["earned_smooth"].setdefault(gloss, {"ok": False, "why": "", "n": 0})
            if source is None:
                got.update(one)
            else:
                got.setdefault("sources", {})[source] = one
                got["ok"] = any(v["ok"] for v in got["sources"].values())
                got["n"] = sum(v["n"] for v in got["sources"].values())
                got["why"] = "; ".join("from %s: %s" % (c, v["why"]) for c, v in sorted(got["sources"].items()))
        elif job == "divide":
            gloss, source = key
            ok, why = glossmodelearn.passed("divide", rs)
            got = rec.setdefault("earned_divide", {}).setdefault(gloss, {"sources": {}})
            got["sources"][source] = {"ok": ok, "why": why, "n": len(rs)}
        elif job in ("write", "write_alone"):
            pass                        # below, the two questions of a pair together (_write_record)
    for gloss, v in _write_record(rows).items():
        got = rec.setdefault("earned_write", {}).setdefault(gloss, {"sources": {}})
        got.setdefault("sources", {}).update(v["sources"])
    # the median of each job's questions (one stalled question set the mean off by twice: large 8.1 s against 3.8),
    # and the computer's load as they were asked: at the same load the earning's questions take as long as real
    # chunks (large 3.8 s against 4.3 s, small 10.6 against 8.6 at load 40-100), the load is what moves them
    if not seconds:                     # a pair's own earning: the install's seconds stay the record's
        say("Done", len(plan), len(plan))
        return rec
    rec["seconds"] = {j: round(sorted(v)[len(v) // 2] if len(v) % 2 else (sorted(v)[len(v) // 2 - 1] +
                                                                          sorted(v)[len(v) // 2]) / 2, 2)
                      for j, v in times.items() if v}
    try:
        rec["seconds_load"] = round(os.getloadavg()[0], 1)
    except (OSError, AttributeError):        # no load average (Windows)
        rec["seconds_load"] = None
    say("Done", len(plan), len(plan))
    return rec


def _write_record(rows):
    """earned_write from the write questions' answers ({(job, (gloss, source)): [{"kept", "win"}]}): per pair, each
    question's verdict and how many it kept, and "ask": the question a gloss of this pair is asked
    (glossmodel.write_question) -- without the translation where that kept clearly more."""
    import glossmodelearn
    out = {}
    for (job, key), rs in rows.items():
        if job not in ("write", "write_alone"):
            continue
        gloss, source = key
        ok, why = glossmodelearn.passed("write", rs)
        one = out.setdefault(gloss, {"sources": {}})["sources"].setdefault(source, {})
        one[job] = {"ok": ok, "why": why, "n": len(rs), "kept": sum(1 for r in rs if r.get("kept"))}
    for v in out.values():
        for one in v["sources"].values():
            one["ask"] = glossmodel.write_question_of(one)
    return out


# ------------------------------------------------------------------ a pair's own earning, in the background

def _glossing():
    """A book or a video is being glossed: a live gloss task (lib/glossjob.py), or a question of glossing asked of
    the writing model within QUIET seconds."""
    try:
        import tasks
        if any(t.get("kind") == "gloss" for t in tasks.live()):
            return True
    except Exception:                   # noqa: BLE001
        pass
    return time.monotonic() - glossmodel._W.get("glossed", -1e9) < QUIET


def pairs_to_earn(rec=None):
    """[(source, learner's language)] whose corpus, dictionary and sentence model are here and that no job of was
    earned on this computer, English as the text left out (it waits for a reading of real glosses)."""
    rec = rec if rec is not None else (glossmodel.writing_record() or {})
    path = rec.get("path")
    if not path or not os.path.isfile(path) or rec.get("earning") or not glossmodelwrite.runtime_python():
        return []
    out = []
    for code, gloss in _pairs_here():
        if code == gloss or glossmodel._base(code) == "en" or (path, code, gloss) in _DONE:
            continue
        if "here" in glossmodel.write_entry(code, gloss, rec)[1].values():
            continue
        if glossmodel._sentence_info(code) is None or not _meanings_here(code, gloss):
            continue
        out.append((code, gloss))
    return out


def _meanings_here(code, gloss):
    """The write questions need each word's meanings in the learner's language: the dictionary's (English) or a
    Words pack's of the pair (glossmodelearn._equivalents)."""
    if glossmodel._base(gloss) == "en":
        return True
    try:
        import glosslexicon
        return bool(glosslexicon._pack_path(code, gloss))
    except Exception:                   # noqa: BLE001
        return False


def earn_pair(code, gloss, say, writer=None):
    """One pair's write questions; its verdicts added to the record as it is NOW (the rest untouched), or nothing
    written: stopped (download.Cancelled), given way to a glossing (Yielded), or the record changed meanwhile (another
    model, another install).  -> True where the record got the pair."""
    rec0 = glossmodel.writing_record() or {}
    path = rec0.get("path")
    scratch = {"earned": {}, "earned_smooth": {}, "seconds": {}}
    earn(path, scratch, say, writer=writer, only=[(code, gloss)], yield_=_glossing)
    _DONE.add((path, code, gloss))      # asked (or nothing to ask): not again in this program run
    entry = (((scratch.get("earned_write") or {}).get(gloss) or {}).get("sources") or {}).get(code)
    if not entry:
        return False
    glossmodel._READ.clear()
    now = glossmodel.writing_record() or {}
    if now.get("path") != path or now.get("asked") != rec0.get("asked") or now.get("earning"):
        return False
    now = json.loads(json.dumps(now))
    entry = dict(entry, earned_at=time.strftime("%Y-%m-%d %H:%M"))
    now.setdefault("earned_write", {}).setdefault(gloss, {"sources": {}}).setdefault("sources", {})[code] = entry
    glossmodel.write_record(now)
    return True


def _run_pair(code, gloss):
    """One pair's earning as a task the person sees and can stop; waits for its end.  -> False where the person
    stopped it."""
    import languages
    try:
        name = "%s into %s" % (languages.get_or_default(code).name, languages.get_or_default(gloss).name)
    except Exception:                   # noqa: BLE001
        name = "%s into %s" % (code, gloss)

    def work(say):
        try:
            earn_pair(code, gloss, say)
        except Yielded:
            say("A book is being glossed: this goes on after it")
    got, status = _start("Asking the writing model about %s" % name, work)
    if status != 202:
        return True
    while running():
        time.sleep(1)
    return job().get("state") != "stopped"


def _auto_run():
    """The background: pair after pair, each after the glossing is quiet; a person's Stop ends it until the next
    install or "Ask again"."""
    while True:
        pairs = pairs_to_earn()
        if not pairs or _AUTO.get("stopped"):
            return
        while _glossing() or running():
            time.sleep(WAIT)
        code, gloss = pairs[0]
        if not _run_pair(code, gloss):
            _AUTO["stopped"] = True
            return


def poke(force=False):
    """Look, in the background and at most once a CHECK_EVERY (unless `force`), whether a pair can earn its own
    verdicts now: a corpus or a sentence model may have arrived, or a page asks for a pair not earned here."""
    if not AUTO_EARN or _AUTO.get("stopped"):
        return False
    now = time.monotonic()
    with _AUTO_LOCK:
        if not force and now - _AUTO["checked"] < CHECK_EVERY:
            return False
        _AUTO["checked"] = now
        t = _AUTO.get("thread")
        if t is not None and t.is_alive():
            return False
        t = threading.Thread(target=_auto_run, daemon=True, name="glossmodel-earn-pairs")
        _AUTO["thread"] = t
    t.start()
    return True


def stop():
    if not running():
        return False
    _cancel.set()
    return True


def remove_program():
    """The program the model runs in; the model's file and what it earned stay, for when it is installed again."""
    import llamaruntime
    if running():
        raise ModelError("The writing model is busy: stop it first.")
    try:
        return llamaruntime.remove()
    except llamaruntime.ModelError as e:
        raise ModelError(str(e))


def remove():
    """The fetched sizes and the record; a file of the person's own is never touched."""
    if running():
        raise ModelError("The writing model is busy: stop it first.")
    glossmodel.close_writer()
    shutil.rmtree(FOLDER, ignore_errors=True)
    try:
        os.remove(glossmodel.WRITING)
    except FileNotFoundError:
        pass
    return True
