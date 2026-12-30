# SPDX-License-Identifier: GPL-3.0-or-later
"""THE STUDIO'S LIBRARY PAGE WITH A FEW DOCUMENTS (page/studio-home.mjs, page/studio-delete.mjs): a language written from the right,
two written from the left, and Japanese."""
import json
import os
from types import SimpleNamespace

from scene import scene

DOCS = [("سلام و احوال‌پرسی", "fa", ["greetings", "beginner"], "سلام! حال شما چطور است؟"),
        ("فعل‌های حرکتی", "fa", ["verbs"], "رفتن، آمدن، رسیدن."),
        ("Greetings", "en", ["greetings"], "Hello, how are you?"),
        ("Il passato prossimo", "it", ["verbs", "grammar"], "Ho mangiato una mela."),
        ("あいさつ", "ja", ["greetings", "beginner"], "こんにちは。お元気ですか。")]



def five(name, helper):
    """The library, and what stands for the program that makes the drawings: it is given the job as Parseh writes it."""
    @scene("studio/home: " + name)
    def at(s):
        import latexbatch
        os.environ["PATH"] = ""
        d = s.door()

        def launch(spec):
            with open(spec, encoding="utf-8") as f:
                job = json.load(f)
            return helper(latexbatch, job, latexbatch.Writer(job["status"]))
        latexbatch._launch = launch
        s.note("ids", {title: d.post("/studio/api/docs", {"markdown": "---\ntitle: %s\ntarget: %s\n---\n\n%s\n" % (title, lang, body), "tags": tags}).json["meta"]["id"]
                       for title, lang, tags, body in DOCS})
        s.opens("/studio/")
    return at


def at_once(latexbatch, job, writer):
    latexbatch.work(job, writer)
    return SimpleNamespace(poll=lambda: 0)


BUSY = {}


def slowly(latexbatch, job, writer):
    writer.set(force=True, phase="making", docs_found=5, docs_total=5, docs_done=5, wanted=4, total=4, done=1, made=1)
    BUSY.update(job=job, writer=writer, over=None)
    return SimpleNamespace(poll=lambda: BUSY["over"])


five("five documents", at_once)


@five("five documents, and drawings that take their time", slowly).later("the program that makes the drawings comes to its end")
def end(s):
    BUSY["writer"].set(force=True, phase="over", done=2, made=2, stopped=os.path.exists(BUSY["job"]["stop"]))
    BUSY["over"] = 0
