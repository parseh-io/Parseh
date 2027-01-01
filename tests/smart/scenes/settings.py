# SPDX-License-Identifier: GPL-3.0-or-later
"""The Settings doors as a computer has them (serve.py, lib/settingspage.py and each door's own page), and what they fetch,
answered by the test: ARASAAC's two hosts (lib/getarasaac.py)."""
import email.utils
import json
import os
import re
import struct
import time
import zlib

from scene import LOADED, scene


def let_in():
    """Whoever asks from here on is another device, let in over the Wi-Fi."""
    import network
    network.where = lambda ip, doc=None: network.LAN
    network.may_connect = lambda ip, doc=None: True
    network.let_in = lambda *a, **k: True


# --------------------------------------------------------------------------- ARASAAC's two hosts
def png(pid, size):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 2, 0, 0, 0)) + chunk(b"tEXt", b"Comment\x00%d at %d" % (pid, size))
            + chunk(b"IDAT", zlib.compress(b"\x00" + bytes([pid % 256, size % 256, 9]) * 2)) + chunk(b"IEND", b""))


class Hosts:
    """The word lists (asked through web.py) and the pictures (asked down one kept connection: getarasaac._Session)."""
    def __init__(self, n, locales=("en", "fr", "es"), each=0.0):
        self.each, self.failing, self.asked = each, None, []
        self.dates = {2239 + 7 * i: "2025-01-%02dT10:00:00.000Z" % (1 + i % 28) for i in range(n)}
        self.times, self.locales = {p: 1700000000.0 + p for p in self.dates}, locales

    def words(self, url, _data):
        self.asked.append("list")
        loc = url.rsplit("/", 1)[-1]
        return json.dumps([self.record(loc, p) for p in sorted(self.dates)]).encode()

    def record(self, loc, p):
        return {"_id": p, "keywords": [{"keyword": "%s-word-%d" % (loc, p), "type": 2, "plural": "", "meaning": "", "hasLocution": False}],
                            "categories": ["a category"], "synsets": ["%08d-n" % p], "tags": ["a tag"], "lastUpdated": self.dates[p]}

    def session(self, *_a, **_k):
        self.asked.append("connection")
        return self

    def close(self):
        pass

    def get(self, path, extra=None):
        one = re.fullmatch(r"(?:/v1)?/pictograms/([a-z]+)/(\d+)", path)
        if one:                                                     # a record by itself, for the pictures of a Words pack
            self.asked.append("record")
            return 200, Answer({}), json.dumps(self.record(one[1], int(one[2]))).encode()
        self.asked.append("picture")
        time.sleep(self.each)
        pid, size = (int(x) for x in re.fullmatch(r"/\d+/(\d+)_(\d+)\.png", path).groups())
        if self.failing:
            return 500, Answer({}), b""
        since = (extra or {}).get("If-Modified-Since")
        if since:
            self.asked.append("only if newer")
            if email.utils.parsedate_to_datetime(since).timestamp() >= self.times[pid]:
                return 304, Answer({}), b""
        return 200, Answer({"Last-Modified": email.utils.formatdate(self.times[pid], usegmt=True)}), png(pid, size)

    def count(self):
        """What was asked since the last look: {"list": 1, "picture": 60, ...}"""
        got = {k: self.asked.count(k) for k in ("list", "picture", "only if newer")}
        self.asked.clear()
        return got


class Answer:
    def __init__(self, headers):
        self.getheader = headers.get


def hosts(tree, *a, **k):
    """ARASAAC's hosts put in Parseh's way, the pictograms' folder in the tree."""
    import getarasaac as ga
    import web
    h = Hosts(*a, **k)
    ga.ARASAAC_DIR = str(tree / "arasaac")
    ga.MIN_RECORDS = 5
    ga._Session = h.session
    web.answers((r"^https://api\.arasaac\.org/v1/pictograms/all/", h.words))
    return h


def built(locales=("en",), px=300):
    import getarasaac as ga
    ga.build(list(locales), px, say=lambda _t: None)


def pictograms(name, n, let=False, have=None, each=0.0, then=None):
    @scene("settings/pictograms, " + name)
    def at(s):
        s.door()
        s.hosts = hosts(s.tree, n, each=each)
        if have:
            built(have)
            s.hosts.count()
        if then:
            then(s)
        if let:
            let_in()
        s.opens("/settings/arasaac/")

    @at.later("what was asked")
    def asked(s):
        return s.hosts.count()

    @at.later("the hosts fail")
    def fail(s):
        s.hosts.failing = True

    @at.later("the hosts answer again")
    def mend(s):
        s.hosts.failing = None

    @at.later("three pictograms changed")
    def change(s):
        """One record mended, one picture drawn again, one new, one gone."""
        h, ids = s.hosts, sorted(s.hosts.dates)
        h.dates[ids[1]] = h.dates[ids[2]] = "2026-09-09T09:00:00.000Z"
        h.times[ids[2]] += 86400 * 30
        h.dates[99999], h.times[99999] = "2026-09-01T09:00:00.000Z", 1700000000.0
        del h.dates[ids[3]]

    @at.later("a Words pack")
    def pack(s):
        words_pack(s, s.packed + 1 if hasattr(s, "packed") else 3)
    return at


def words_pack(s, n):
    """A practice pack that names the first `n` pictograms."""
    import wordpack
    s.packed = n
    at = wordpack.path_for("it", "en")
    if os.path.exists(at):
        os.unlink(at)
    db = wordpack.create(at)
    db.executemany("INSERT INTO meta VALUES (?, ?)", [("lang", "it"), ("gloss", "en")])
    db.executemany("INSERT INTO pict (key, pid, names, flags) VALUES (?, ?, 1, 0)",
                   [("word%d" % i, pid) for i, pid in enumerate(sorted(s.hosts.dates)[:n])])
    db.commit()
    db.close()


def no_categories(_s):
    """An install fetched before a0.8.0: its records carry none."""
    import getarasaac as ga
    ga._save_facts({k: {f: v for f, v in r.items() if f != "c"} for k, r in ga.facts().items()})


def another_shape(s):
    """A folder made by a Parseh that keeps it otherwise."""
    (s.tree / "arasaac").mkdir(exist_ok=True)
    (s.tree / "arasaac" / "manifest.json").write_text('{"format": 999}', encoding="utf-8")


pictograms("none", 40)
pictograms("a slow host", 60, each=0.5)
pictograms("here", 20, have=("en", "fr"))
pictograms("here, let in", 20, have=("en", "fr"), let=True)
pictograms("English here", 20, have=("en",))
pictograms("English here, each picture slow", 20, have=("en",), each=1.5)
pictograms("before categories", 20, have=("en",), then=no_categories)
pictograms("another Parseh's", 10, then=another_shape)
pictograms("a Words pack", 20, then=lambda s: words_pack(s, 3))


# --------------------------------------------------------------------------- backups
READER = "/books/english/mini-en/reader/"


def damaged(data, member):
    """The backup with one byte of one of its files another."""
    import io
    import zipfile
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as a, zipfile.ZipFile(out, "w") as b:
        for i in a.infolist():
            got = a.read(i)
            b.writestr(i, got[:-1] + bytes([got[-1] ^ 0x55]) if i.filename == member else got)
    return out.getvalue()


@scene("settings/backups")
def backups(s):
    """A backup of the settings and one of everything, taken; then a page read further, a flag removed, a prompt written
    again and another way of looking up chosen."""
    import base64
    import analysisconfig
    import drafts
    import later
    import prefs
    import prompts
    d = s.door()
    now = time.time()
    flag = {"kind": "book", "ref": READER, "title": "Mini", "at": now - 500}
    prefs.set_place(READER, 4, "1.4", at=now - 500)
    later.apply_ops([{"op": "add", "record": dict(flag, id="later:book:%s:1.1-abc123:2:x9" % READER, text="the clock")},
                     {"op": "add", "record": dict(flag, id="later:book:%s:1.2-def456:1:y7" % READER, text="the bell")}])
    prompts.save({"surface": "ask", "name": "brief", "text": "Answer in one line."})
    analysisconfig.save({"lookup": "show"})
    d.serve.studio.store.create("# A page of mine\n\nWritten here.\n")
    kept_entry = s.tree / "root" / "dictionary" / "it" / "aa.json"
    kept_entry.parent.mkdir(parents=True, exist_ok=True)
    kept_entry.write_text(json.dumps({"id": "kaikki:7", "headword": "cane", "lang": "it", "translation": {"en": {"h": {"text": "a dog", "at": 1}}}}), encoding="utf-8")
    drafts.put("markdown:one", {"text": "being typed"})
    small, whole = (d.get("/settings/api/backups/" + w).body for w in ("settings", "everything"))
    os.unlink(s.tree / "config" / "backups.json")
    kept_entry.unlink()
    prefs.set_place(READER, 9, "3.1", at=now)
    later.apply_ops([{"op": "remove", "id": "later:book:%s:1.2-def456:1:y7" % READER, "at": now}])
    prompts.save({"id": next(p["id"] for p in prompts.all_of() if p["name"] == "brief"), "text": "Answer at length."})
    analysisconfig.save({"lookup": "assist"})
    for k, v in (("settings", small), ("settings_bad", damaged(small, "config/prompts.json")), ("everything", whole),
                 ("everything_bad", damaged(whole, "studio.zip"))):
        s.note(k, base64.b64encode(v).decode())
    s.opens("/settings/backups/")


@backups.later("what is kept")
def kept(_s):
    import analysisconfig
    import later
    import prefs
    import prompts
    return {"prompt": [p["text"] for p in prompts.all_of() if p["name"] == "brief"], "place": prefs.places()[READER]["i"],
            "flags": len(later.all_of()), "lookup": analysisconfig.load()["lookup"]}


@scene("settings/backups, let in")
def backups_let_in(s):
    s.door()
    let_in()
    s.opens("/settings/backups/")


# --------------------------------------------------------------------------- the sentence model
class Made:
    """The made-up program and model (tests/sentmodelfake.py), answered by web.py in place of its server."""
    url = "https://models.example"

    def __init__(self, seconds):
        self.files, self.asked, self.status, self.seconds = {}, [], 0, seconds

    def answer(self, url, _data):
        import io
        import urllib.error
        path = url[len(self.url):]
        self.asked.append(path)
        if self.status and path.endswith("/model.safetensors"):
            raise urllib.error.HTTPError(url, self.status, "Service Unavailable", {}, io.BytesIO(b""))
        return self.files[path]


def sentence_model(name, let=False):
    @scene("settings/models" + name)
    def at(s):
        import getsentmodel as g
        import glossmodel
        import glossmodelsent
        import glossmodelwriteget
        import llamaruntime
        import sentmodelfake
        import sentmodelpins as pins
        import web
        s.door()
        glossmodel.FOLDER = glossmodelsent.FOLDER = str(s.tree / "glossmodel")
        glossmodel.WRITING = str(s.tree / "glossmodel" / "writing.json")
        glossmodelwriteget.FOLDER = str(s.tree / "glossmodel" / "writing")
        llamaruntime.HOME, llamaruntime.FOLDER = str(s.tree / "llm-scoring"), str(s.tree / "llm-scoring" / "runtime")
        # the writing model's program ready-made for this computer, whatever it is; for the device let in, to be built
        llamaruntime.no_ready = lambda: "Parseh knows no ready-made program for this kind of computer." if let else ""
        llamaruntime.compiler_missing = lambda: False
        s.made_up = m = Made(0.12)
        sentmodelfake.use(m, str(s.tree / "sentmodel"), dict(sentmodelfake.MODEL, **{"model.safetensors": bytes(range(256)) * (24 << 10)}))

        class Slow(web.Answer):
            """The model's big file comes a piece at a time, so that its bar is seen and Stop pressed in it."""
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                self.headers["ETag"], self.headers["Accept-Ranges"] = '"made-up"', "bytes"

            def read(self, n=-1):
                if self.url.endswith("/m/model.safetensors"):
                    s.ranges = getattr(s, "ranges", []) + [self.headers.get("Content-Range")]
                    time.sleep(m.seconds)
                return super().read(n)
        web.Answer = Slow
        web.answers((r"^https://models\.example/", m.answer))

        def installed(files, say, done, total):         # pip and PyTorch themselves: tests/test_sentmodel.py
            say("Installing PyTorch and transformers (a minute or two)", done, total)
            os.makedirs(os.path.dirname(g.python()), exist_ok=True)
            open(g.python(), "w").close()
            g._write_json(os.path.join(g.runtime_dir(), g.RUNTIME_MARK), {"generation": pins.GENERATION})
        g._install_runtime = installed
        if let:
            let_in()
        s.opens("/settings/sentence-model/")

    @at.later("what was asked")
    def asked(s):
        got, s.made_up.asked = s.made_up.asked, []
        first, s.ranges = (getattr(s, "ranges", None) or [None])[0], []
        return {"files": got, "from": first}

    @at.later("the server is busy")
    def busy(s):
        s.made_up.status = 503

    @at.later("the server answers again")
    def well(s):
        s.made_up.status = 0

    @at.later("a writing model put there by hand")
    def by_hand(_s):
        import glossmodelwrite
        import glossmodelwriteget as w
        z = glossmodelwrite.SIZES["small"]
        os.makedirs(w.FOLDER, exist_ok=True)
        with open(os.path.join(w.FOLDER, z["file"]), "wb") as f:
            f.truncate(z["size"])                       # its size, and no room taken


sentence_model("")
sentence_model(", let in", let=True)


# --------------------------------------------------------------------------- your prompts, and the skills
PROMPTS = {
    "rtl": {"surface": "studio-doc", "name": "قواعد من", "kind": "added", "languages": ["fa"],
            "text": "لا تكتب أسماء الناس بالحروف اللاتينية.\nاكتب كل شيء بالعربية."},
    "ask": {"surface": "ask", "name": "plain translation", "kind": "replace", "text": "Translate {{LANGUAGE}} into {{GLOSS_LANGUAGE}}, word for word."},
    "british": {"surface": "video-region", "name": "British spellings", "kind": "added", "text": "Prefer British spellings in {{GLOSS_LANGUAGE}}."},
    "own": {"surface": "video-region", "name": "Persian own rules", "kind": "replace", "languages": ["fa"],
            "text": "Gloss the stretch below, chunk by chunk.\nKeep the order of the text."},
    "book": {"surface": "book-region", "name": "for books", "kind": "added", "text": "Say it short."},
    "tags": {"surface": "ask", "name": "a & <b>bold</b> <img src=x onerror=alert(1)>", "kind": "added",
             "text": 'Say "hi" & </script><script>alert(1)</script> <img src=x onerror=alert(2)> {{LANGUAGE}}'},
    "studio": {"surface": "studio-doc", "name": "british", "kind": "added", "text": "Prefer British spellings."},
    "whole": {"surface": "studio-doc", "name": "my own way", "kind": "replace", "text": "Write the document my way: {{?vocab}}entries{{/vocab}}."},
}


def prompts_of(name, which, opens="/settings/prompts/"):
    @scene("settings/prompts, " + name)
    def at(s):
        import prompts
        s.door()
        s.note("ids", {w: prompts.save(PROMPTS[w])["id"] for w in which})
        s.opens(opens)

    @at.later("Parseh's own prompt has changed")
    def changed(s):
        import promptkit
        for surface, a, b in (("video-region", "# Gloss part", "# Gloss part (edited)"),
                              ("studio-doc", "You are writing a document for", "You are writing a document, for")):
            old = open(promptkit.TEMPLATES[surface], encoding="utf-8").read()
            assert a in old, "the prompt of %s no longer begins so" % surface
            new = s.tree / (surface + ".txt")
            new.write_text(old.replace(a, b, 1), encoding="utf-8")
            promptkit.TEMPLATES[surface] = str(new)

    @at.later("another device deleted them all")
    def gone(_s):
        import prompts
        for p in prompts.all_of():
            prompts.delete(p["id"])
    return at


prompts_of("none", ())
prompts_of("some", ("rtl", "ask", "british", "own", "book", "tags"))
prompts_of("two", ("british", "own"))
prompts_of("the studio's", ("studio", "whole"), "/studio/prompt")


@scene("settings/skills")
def skills(s):
    s.door()
    s.opens("/settings/skills/")


# ------------------------------------------------------------------------------- what follows a person (lib/prefs.py)
def prefs_of(name, brings):
    @scene("settings/prefs" + name, shelf="device")
    def _(s):
        s.door()
        import prefs
        os.makedirs(os.path.dirname(prefs.STORE), exist_ok=True)
        with open(prefs.STORE, "w", encoding="utf-8") as f:
            json.dump({"settings": {k: {"v": v, "at": 1768467599.0, "by": "a computer"} for k, v in brings.items()}, "places": {}}, f)
        s.note("reader", s.made()["readers"]["fa"])


prefs_of("", {"bk_lvl:fa:vocal": "Mine", "bk_lvl:fa:chunks": "x" * 13, "bk_lvl:../x": "bad", "evil": "bad", "bk_no1": "1", "bk_cont": "0", "bk_rate": "1.5"})
prefs_of(", none", {})


# ------------------------------------------------------------------------------- the ⚙ of the studio's and the decks' pages
LESSON = """---
title: The gear lesson
target: fa
---

## کتاب | ketāb | = *book*

The word [کتاب]{tl} means *book*, as in [این کتاب است]{tl}.

:::exercise flashcard
card-type: vocab
target: [سلام]{tl}
transliteration: salām
meaning: hello
:::

:::exercise order-sentences
prompt: Put them in order
- [1] first
- [2] second
- [3] third
:::
"""


@scene("settings/studio")
def studio(s):
    """A Persian document with a card and a sequence, another nobody has set the type of, and a deck of each exercise."""
    s.door()
    LOADED["app"].bare()
    doc = lambda md: "/studio/doc/" + s.doors.post("/studio/api/docs", {"markdown": md}).json["meta"]["id"]
    at = {"doc": doc(LESSON), "other": doc("---\ntitle: Nobody has set its type\ntarget: fa\n---\n\nSome text, with [کتاب]{tl} in it.\n")}
    at["edit"] = at["doc"] + "/edit"
    for name, ex in (("cards", LESSON[LESSON.index(":::exercise flash"):LESSON.index(":::exercise order")]), ("order", LESSON[LESSON.index(":::exercise order"):])):
        deck = s.doors.post("/exercises/api/decks", {"name": "Deck of " + name, "lang": "fa"}).json["deck"]["path"]
        s.doors.post("/exercises/api/decks/%s/items" % deck, {"markdown": ex.strip()})
        at[name] = "/exercises/deck/" + deck
    at.update(deck=at["cards"] + "/", study=at["cards"] + "/study", cram=at["cards"] + "/cram#all")
    s.note("at", at)
