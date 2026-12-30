# SPDX-License-Identifier: GPL-3.0-or-later
"""THE SERVER'S LOG, kept for one run more, and the fault report made from it (lib/faultlog.py, the launcher's copy of the
server's output, the About page that shows both on the computer only)."""
import io
import os
from unittest import mock

import faultlog
from fn import ROOT, test

TB = """Traceback (most recent call last):
  File "/home/ana/Parseh/serve.py", line 10, in do_GET
    self._route("GET", path)
  File "/home/ana/Parseh/lib/books.py", line 3, in load
    return json.loads(text)
           ^^^^^^^^^^^^^^^^
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)"""
TOKEN = "Zq3_kd8Jw0aP-4vLr9XbN2yHc6TmEs1UoGfI5nVqR7w"           # what secrets.token_urlsafe(32) makes


@test("the log of the run before is kept")
def _(t):
    log, old = t.tmp / "serve.log", t.tmp / "serve.log.1"
    log.write_bytes(b"run one\n")
    t.eq((faultlog.rotate(str(log)), log.read_bytes(), old.read_bytes()), (True, b"", b"run one\n"), "a start moves it aside and begins an empty one")
    log.write_bytes(b"run two\n")
    t.eq((faultlog._cli(["faultlog.py", "rotate", str(log)]), old.read_bytes()), (0, b"run two\n"), "asked as serve.sh asks it, the same")
    t.eq(sorted(p.name for p in t.tmp.glob("serve.log*")), ["serve.log", "serve.log.1"], "one run back, no more")
    faultlog.rotate(str(log))
    t.eq(old.read_bytes(), b"run two\n", "a run that wrote nothing does not cost the one before")
    log.unlink()
    faultlog.rotate(str(log))
    t.eq((log.read_bytes(), old.read_bytes()), (b"", b"run two\n"), "nor does a missing log, and one is made")


@test("a long log keeps its end")
def _(t):
    log = t.tmp / "serve.log"
    log.write_bytes(b"".join(b"line %06d of a long run\n" % i for i in range(5000)))
    faultlog.rotate(str(log), keep=4096)
    kept = (t.tmp / "serve.log.1").read_bytes()
    said, body = kept.split(b"\n", 1)
    t.ok(len(kept) < 4096 + 200, "no more than what is kept", len(kept))
    t.has(said.decode(), "the start of this log was cut", "it says that its start was cut")
    t.eq((body[:5], body[-25:]), (b"line ", b"line 004999 of a long run\n"[-25:]), "from a whole line to the last one")
    t.eq([p.name for p in t.tmp.glob("*.part")], [], "and nothing half-written is left")


@test("serve.sh keeps the log")
def _(t):
    sh = (ROOT / "serve.sh").read_text(encoding="utf-8")
    t.has(sh, 'lib/faultlog.py" rotate "$LOG"', "it moves the log aside before a start")
    t.lacks(sh, '\n: > "$LOG"\n', "it does not empty it by hand")
    t.has(sh, 'PARSEH_LOG="$LOG"; export PARSEH_LOG', "it tells the server which file is this run's")


@test("the server's output is copied to the window and to the file")
def _(t):
    said, console, log = b"one\ntwo\n" + TB.encode() + b"\n", io.BytesIO(), t.tmp / "a.log"
    faultlog.pump(io.BytesIO(said), console, str(log))
    t.eq((console.getvalue(), log.read_bytes()), (said, said), "every line to both")

    class Broken:
        def write(self, _b):
            raise OSError("the window was closed")
        flush = write
    faultlog.pump(io.BytesIO(b"still written\n"), Broken(), str(t.tmp / "b.log"))
    t.eq((t.tmp / "b.log").read_bytes(), b"still written\n", "a window that cannot be written does not stop the file")
    console = io.BytesIO()
    faultlog.pump(io.BytesIO(b"still shown\n"), console, str(t.tmp / "nowhere/c.log"))
    t.eq(console.getvalue(), b"still shown\n", "nor a file that cannot be made the window")


@test("the last error in a log")
def _(t):
    last = faultlog.last_traceback
    other = 'Traceback (most recent call last):\n  File "a.py", line 1, in f\n    open(p)\nFileNotFoundError: [Errno 2] x'
    t.eq([last(x) for x in ("served /\nserved /books/\n", "", None)], [""] * 3, "none where there is none")
    t.eq(last("up\nGET /\n" + TB + "\nGET /books/\nstill serving\n"), TB, "it is taken out of what is around it")
    t.eq(last(other + "\nlater\n" + TB + "\n"), TB, "the last of two")
    for how in ("During handling of the above exception, another exception occurred:", "The above exception was the direct cause of the following exception:"):
        t.eq(last("noise\n%s\n\n%s\n\n%s\nmore noise\n" % (other, how, TB)), "%s\n\n%s\n\n%s" % (other, how, TB), "with the one it came from: " + how[:12])
    rule = "-" * 40
    t.eq(last("%s\nException occurred during processing of request from ('127.0.0.1', 5)\n%s\n%s\n" % (rule, TB, rule)), TB, "without the server's own frame")
    caret = ('Traceback (most recent call last):\n  File "serve.py", line 1, in <module>\n    import x\n  File "/x/lib/x.py", line 2\n    def (\n        ^\nSyntaxError: invalid syntax')
    t.eq(last("start\n" + caret + "\n"), caret, "a syntax error with its mark")


@test("what is nobody else's business is taken out")
def _(t):
    red = lambda text, **k: faultlog.redact(text, **{**dict(home="/home/ana", user="ana", secrets=(), host="anas-laptop"), **k})
    t.eq(red("cookie for %s, shown as %s" % (TOKEN, TOKEN[:8]), secrets=[TOKEN]), "cookie for [hidden], shown as [hidden]", "a device's token, and the start of it that Settings shows")
    t.eq(red("x " + TOKEN + " y"), "x [hidden] y", "a long random run, known or not")
    t.eq(red("a device is let in with the code:  K7MPQ2   (Settings > Network)"), "a device is let in with the code:  [hidden]   (Settings > Network)", "the pairing code as Parseh prints it")
    t.eq([red("code=K7MPQ2"), red("K7MPQ2 x", secrets=["K7MPQ2"])], ["code=[hidden]", "[hidden] x"], "and in other words")
    for line, left in (("Cookie: parseh_device=abc123", "Cookie: [hidden]"), ("token=abc&x=1", "token=[hidden]&x=1"), ("password: hunter2", "password: [hidden]"),
                       ("Authorization: Bearer sk-abc", "Authorization: Bearer [hidden]"), ('"api_key": "sk-123"', '"api_key": "[hidden]"')):
        t.eq(red(line), left, "a value named " + line.split()[0].split("=")[0].strip(':"'))
    t.eq(red('File "/home/ana/Parseh/serve.py"'), 'File "~/Parseh/serve.py"', "the home folder")
    t.eq(faultlog.redact(r'File "C:\Users\Ana\Parseh\serve.py"', home=r"C:\Users\Ana", user="Ana"), r'File "~\Parseh\serve.py"', "and on Windows")
    t.eq(red("in /run/media/ana/Data/Parseh"), "in /run/media/<user>/Data/Parseh", "the account's name in another folder")
    t.eq(red("https://anas-laptop.tail1234.ts.net:7654/ https://192.168.1.20:7654/ https://100.101.102.103:7654/"), "https://[address]:7654/ https://[address]:7654/ https://[address]:7654/", "the addresses of this network")
    t.eq(red("https://127.0.0.1:7654/ served on anas-laptop"), "https://127.0.0.1:7654/ served on [computer]", "the computer's name, and not the address every computer has")
    plain = "Parseh: a0.6.3\nPython: 3.12.13\nKeyError: 'code'\nlanguage code fa\n" + TB
    t.eq(red(plain, home="/nowhere", user="nobody", host="nohost"), plain, "what a report needs stays")


def logs(t, now, before):
    log = t.tmp / "serve.log"
    log.write_text(now, encoding="utf-8")
    (t.tmp / "serve.log.1").write_text(before, encoding="utf-8")
    return mock.patch.dict(os.environ, {"PARSEH_LOG": str(log)})


@test("the report")
def _(t):
    red = lambda x: faultlog.redact(x, home="/home/ana", user="ana")
    with logs(t, "up again, fine\n", "up\nlet in with the code:  K7MPQ2\n" + TB + "\n"):
        text = faultlog.report(str(t.tmp), "a0.6.3", parts=[("TeX", "lualatex")], redact_with=red)
    for what, words in (("the version", "Parseh: a0.6.3\n"), ("the Python", "\nPython: "), ("the optional parts", "\n  TeX: lualatex\n"),
                        ("the last error, of the run before", "The last error in the logs (the previous run's log):\n\nTraceback"), ("with the home folder hidden", 'File "~/Parseh/serve.py"')):
        t.has(text, words, "it has " + what)
    t.lacks(text, "K7MPQ2", "and nothing of the rest of the log")
    with logs(t, 'Traceback (most recent call last):\n  File "x", line 1\nOSError: now\n', TB + "\n"):
        text = faultlog.report(str(t.tmp), "v", parts=[], redact_with=red)
    t.has(text, "(this run's log):", "this run's error comes first")
    t.lacks(text, "JSONDecodeError", "and alone")
    with logs(t, "fine\n", "fine\n"):
        t.has(faultlog.report(str(t.tmp), "v", parts=[], redact_with=red), "No error (Python traceback)", "none is said to be none")


@test("the optional parts are asked one by one")
def _(t):
    import audiofile
    with mock.patch.object(audiofile, "have_ffmpeg", side_effect=OSError("no")):
        parts = dict(faultlog.optional_parts(str(t.tmp)))
    t.eq(parts.pop("ffmpeg"), "could not tell (OSError)", "one that cannot be asked says so")
    t.eq([k for k, v in parts.items() if "could not tell" in v], [], "and the others are asked all the same")
    t.eq(sorted(parts), sorted(["Environment", "Speech to text", "Word analyzers", "TeX", "Dictionaries", "Translation models", "Corpora", "Synonyms (English)", "Pictograms"]), "every one is named")


@test("the About page shows the logs on the computer only")
def _(t):
    import aboutpage
    import network
    import project
    with logs(t, "SECRET-LOOKING LINE of this run\n", "line of the run before\n" + TB + "\n"), mock.patch.object(faultlog, "optional_parts", lambda _root: []):
        pages = {w: aboutpage.page(w) for w in (network.SELF, network.LAN, network.VPN, network.AWAY)}
    here = pages.pop(network.SELF)
    for what, words in (("the button that copies a report", "data-copy-report>Copy a report"), ("this run's log", "SECRET-LOOKING LINE of this run"), ("the run before's", "line of the run before"),
                        ("the error", "JSONDecodeError"), ("where to send it", project.ISSUES_URL)):
        t.has(here, words, "on the computer: " + what)
    for where, there in pages.items():
        t.eq([w for w in ("data-copy-report>", "SECRET-LOOKING", "line of the run before", "JSONDecodeError") if w in there], [], "another device (%s) sees none of it" % where)
        t.eq([w in there for w in ("data-fault-elsewhere", project.ISSUES_URL)], [True, True], "and is told where it is (%s)" % where)
