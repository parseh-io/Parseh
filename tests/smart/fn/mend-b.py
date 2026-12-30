# SPDX-License-Identifier: GPL-3.0-or-later
"""An install says how it ended only when that is so: its files are there, and the next Install can go on."""
import os
import threading

import download
import getanalysis
import glossmodelsent
import glossmodelwrite
import glossmodelwriteget
import llamaruntime
import lmlikelihoodconfig
import prefs
import storeguard
import syncid
from fn import test


def ends_meanwhile(t, name, module, look, there, says):
    """The install ends in the middle of the page's question: `look` is what the answer reads of the disk first."""
    module._JOB = {"state": "running"}
    real = look[0].__dict__[look[1]]

    def looked(*a, **k):
        out = real(*a, **k)
        if module.job()["state"] == "running":
            there()
            module._note(state="done")
        return out
    setattr(look[0], look[1], looked)
    try:
        first, then = module.status(), module.status()
    finally:
        setattr(look[0], look[1], real)
    t.eq((says(first), first["job"]["state"]), (False, "running"), name + ": an install that ends while the page asks is still said to run")
    t.eq((says(then), then["job"]["state"]), (True, "done"), name + ": and the page's next question finds it installed")


@test("the word analyzers: an install that ends while the page asks")
def _(t):
    getanalysis.FOLDER = str(t.tmp)
    have = []
    getanalysis.package_here = lambda which: bool(have)
    ends_meanwhile(t, "the word analyzers", getanalysis, (getanalysis, "package_here"), lambda: have.append(1),
                   lambda s: s["programs"]["udpipe"]["have"])


@test("the light sentence model: an install that ends while the page asks")
def _(t):
    glossmodelsent.FOLDER = str(t.tmp)
    have = []
    glossmodelsent.installed = lambda: bool(have)
    glossmodelsent.pin = lambda: {}
    ends_meanwhile(t, "the light sentence model", glossmodelsent, (glossmodelsent, "installed"), lambda: have.append(1),
                   lambda s: s["installed"])


@test("the writing model: an install that ends while the page asks")
def _(t):
    size = next(iter(glossmodelwrite.SIZES))
    glossmodelwriteget._path_of = lambda k: str(t.tmp / (k + ".gguf"))
    glossmodelwriteget.poke = lambda: None

    def arrives():
        with open(t.tmp / (size + ".gguf"), "wb") as f:
            f.truncate(glossmodelwrite.SIZES[size]["size"])
    ends_meanwhile(t, "the writing model", glossmodelwriteget, (llamaruntime, "status"), arrives, lambda s: s["have"][size])


@test("the scoring program: Install pressed again while the last one is tidied away")
def _(t):
    llamaruntime.HOME = str(t.tmp / "llm-scoring")
    lmlikelihoodconfig.load = lambda: {"backend": "cpu"}
    lmlikelihoodconfig.build_flags = lambda _c: None
    llamaruntime._let_go = lambda: None
    ends = [lambda: (_ for _ in ()).throw(llamaruntime.ModelError("No compiler was found.")),
            lambda: (_ for _ in ()).throw(download.Cancelled()), lambda: None]
    said = []

    def build(_say, _cancel, _flags):
        os.makedirs(os.path.join(llamaruntime.HOME, "tmp"), exist_ok=True)
        ends[min(len(said), 2)]()
    llamaruntime._build = build
    rmtree = llamaruntime.shutil.rmtree

    def removing(path, **k):                            # what the page is told while the folder is being removed
        if os.path.dirname(path) == llamaruntime.HOME:
            said.append(llamaruntime.INSTALL["state"])
        return rmtree(path, **k)
    llamaruntime.shutil.rmtree = removing
    after = []
    try:
        for _n in range(3):
            before = set(threading.enumerate())
            lmlikelihoodconfig.install()
            for x in set(threading.enumerate()) - before:
                x.join()
            after.append((llamaruntime.INSTALL["state"], os.path.exists(os.path.join(llamaruntime.HOME, "tmp")), llamaruntime._BUSY.locked()))
    finally:
        llamaruntime.shutil.rmtree = rmtree
    t.eq(said, ["installing"] * 3, "the scoring program is said to be installing until its temporary folder is gone")
    t.eq(after, [("failed", False, False), ("stopped", False, False), ("complete", False, False)],
         "then failed, stopped or complete, with the folder gone and the next Install free to start")


class Lock:
    """A lock of which another thread that would wait says so instead."""
    def __init__(self):
        self.holds = []

    def __enter__(self):
        if self.holds and self.holds[0] != threading.get_ident():
            raise TimeoutError("it would wait for the lock")
        self.holds.append(threading.get_ident())

    def __exit__(self, *_a):
        self.holds.pop()


def at_each_flush(write, ask, there):
    """-> (what write() gives, what another page's ask() was told at each flush the disk is asked for, once `there` is)"""
    told, fsync = [], os.fsync

    def page():
        try:
            told.append(ask())
        except TimeoutError as e:
            told.append(str(e))

    def flush(fd):
        if os.path.exists(there):
            x = threading.Thread(target=page)
            x.start()
            x.join()
        return fsync(fd)
    os.fsync = flush
    try:
        return write(), told
    finally:
        os.fsync = fsync


@test("a settings save: what is asked meanwhile")
def _(t):
    prefs.STORE, prefs.LOCK = str(t.tmp / "prefs.json"), Lock()
    prefs.set_settings({"dict_lookup:fa": {"v": "both", "at": 10}, "parseh_theme": {"v": "dark", "at": 10}})

    def asks():                                         # the dictionary's lookup, and what a page asks for at load
        kept = prefs.all_of(seed_app_theme=True)
        return prefs.lookup_choice("fa"), kept["settings"]["parseh_theme"]["v"], sorted(kept["places"])
    _doc, told = at_each_flush(lambda: prefs.set_place("/books/x/", 4), asks, prefs.STORE)
    t.eq(told, [("both", "dark", []), ("both", "dark", ["/books/x/"])],
         "a settings save: at each of its flushes the settings are told at once, before and after whole")
    os.unlink(prefs.STORE)
    prefs.all_of(seed_app_theme=True)
    t.eq(prefs.settings().get("parseh_theme"), {"v": "sepia", "at": 0, "by": "Initial app palette"},
         "and a first page is given the first palette, which is kept")


@test("a first start: the computer's name while its key is still written")
def _(t):
    syncid.paths = lambda: {k: str(t.tmp / (k + ".json")) for k in ("home", "identity", "key", "cert")}
    syncid._minters = lambda: [lambda key, cert, _cn: [storeguard.write_text(x, "made for the test") for x in (key, cert)]]
    syncid.fingerprint = lambda _cert: "a fingerprint"
    syncid.default_name = lambda: "the kitchen computer"
    syncid._LOCK = Lock()
    made, told = at_each_flush(syncid.ensure, syncid.name, t.tmp / "identity.json")
    t.eq(told, ["the kitchen computer"] * 7, "a first start: at every flush after the identity is there, its name is told at once")
    t.eq(syncid.identity(), made, "a first start: the identity kept has the key made last")
