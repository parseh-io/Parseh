# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PICTURES AND THE RECORDING THE STARTERS SHOW (markdown/exlex/starters/assets): what is shipped, which a document gets a copy
of and when, and where the preview shows each from (store.adopt_starter_media, server.api_preview, htmlgen's asset base).
In the editor: page/studio-starters.mjs.  Drawn by TeX, and measured by ffprobe: tests/test_starter_media.py."""
import io
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile

from fn import ROOT, test
from scene import LOADED

S = LOADED["studio-starters"]
ASSETS = ROOT / "markdown" / "exlex" / "starters" / "assets"
APPLE, HOUSE, CHIME = "images/starter-apple.svg", "images/starter-house.svg", "audio/starter-chime.mp3"
ALL = [CHIME, APPLE, HOUSE]
MINE = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#123456"/></svg>'
API = "/studio/api/docs"


def shipped(path):
    return (ASSETS / path).read_bytes()


class Studio:
    """The studio's own doors over a library of this test's."""
    def __init__(self, t, base="/studio"):
        os.environ["PATH"] = ""
        self.d, self.base, self.n = t.door(), base, 0
        import store
        self.store = store

    def new(self, body="", target="en"):
        self.n += 1
        r = self.d.post(self.base + "/api/docs", {"markdown": S.head("Starter pictures %d" % self.n, target) + body})
        if r.status != 201:
            raise AssertionError(r.text)
        return r.json["meta"]["id"]

    def save(self, doc, body, target="en"):
        title = self.d.get("%s/api/docs/%s" % (self.base, doc)).json["meta"]["title"]
        r = self.d.put("%s/api/docs/%s" % (self.base, doc), {"markdown": S.head(title, target) + body})
        if r.status != 200:
            raise AssertionError(r.text)

    def drop(self, doc, path):
        kind, name = path.split("/")
        r = self.d.delete("%s/%s/%s/%s" % (API, doc, kind, name))
        if r.status != 200:
            raise AssertionError(r.text)

    def put(self, doc, name, data):
        r = self.d.raw("POST", "%s/%s/images?name=%s" % (API, doc, name), data, {"host": "127.0.0.1:8000", "content-type": "image/svg+xml", "content-length": len(data)})
        return r.json["name"]

    def folder(self, doc):
        return next(self.d.tree.glob("library/*/%s" % doc))

    def files(self, doc):
        """Every picture and recording the document holds."""
        f = self.folder(doc)
        return sorted("%s/%s" % (k, p.name) for k in ("images", "audio") if (f / k).is_dir() for p in (f / k).iterdir())

    def shown(self, body, doc="", base=None):
        """Where the preview takes each picture and recording from."""
        r = self.d.post((base or self.base) + "/api/preview", {"markdown": S.head("Shown") + body, "doc_id": doc}).json
        return [src for _tag, src in re.findall(r'<(img|audio)\b[^>]*\bsrc="([^"]*)"', r["doc"]["html"])], r["doc"]["html"]


@test("the files that come with the starters")
def _(t):
    t.door()
    import audiofile
    import languages
    import server
    import store
    there = sorted("%s/%s" % (k, f.name) for k in ("images", "audio") for f in (ASSETS / k).iterdir())
    t.eq([p for p in ALL if p not in there], [], "the apple, the house and the chime are there")
    t.eq([p for p in there if not p.split("/")[1].startswith("starter-") or store.starter_media(*p.split("/")) != ASSETS / p], [], "each file there has a name a document's own may have, and is found by it")
    named = {L: ["%s/%s" % (k, n) for k in ("images", "audio") for n in store._named(server.new_template(L), k)] for L in languages.LANGS}
    t.eq({L: [p for p in ps if p not in there] for L, ps in named.items() if not ps or set(ps) - set(there)}, {}, "each language's starter shows some, and none that is not there")
    t.eq([store.starter_media(*x) for x in (("images", "cat.png"), ("audio", "starter-apple.svg"), ("images", "starter-chime.mp3"), ("images", "starter-apple.svg.pdf"),
                                            ("images", "../images/starter-apple.svg"), ("fonts", "starter-apple.svg"), ("images", ""))], [None] * 7, "and nothing else is one of them")
    for p in (APPLE, HOUSE):
        data = shipped(p)
        root = ET.fromstring(data)
        tags = {e.tag.split("}")[1] for e in root.iter()}
        t.eq([root.tag, root.get("version"), root.get("viewBox"), store._img_kind(data), len(data) < 4096], ["{http://www.w3.org/2000/svg}svg", "1.1", "0 0 200 200", ".svg", True], p + ": a small drawing of the web's own kind")
        t.eq([sorted(tags & {"script", "text", "image", "foreignObject", "use", "style"}),
              [(a, v) for e in root.iter() for a, v in e.attrib.items() if "href" in a or a.startswith("on") or "url(" in v]], [[], []], p + ": it runs nothing and fetches nothing")
    t.eq([len(shipped(CHIME)) < 40 * 1024, audiofile.kind(shipped(CHIME), "starter-chime.mp3")], [True, ".mp3"], "the chime is a small mp3")


@test("asked for by a page")
def _(t):
    d = t.door()
    r = d.get("/studio/starter-media/" + APPLE)
    t.eq([r.status, r.headers["content-type"], r.body == shipped(APPLE)], [200, "image/svg+xml", True], "a picture is given as it is")
    t.has(r.headers["content-security-policy"], "default-src 'none'", "and may do nothing if it is opened by itself")
    r = d.get("/studio/starter-media/" + CHIME, headers={"Range": "bytes=0-99"})
    t.eq([r.status, r.headers["content-type"], r.body == shipped(CHIME)[:100]], [206, "audio/mpeg", True], "a recording is given by the stretch, as a player asks")
    t.eq({p: d.get("/studio/starter-media/" + p).status for p in ("images/cat.png", "audio/starter-house.svg", "images/../audio/starter-chime.mp3", "fonts/x.ttf", "images/", "images/a/b.svg")
          if d.get("/studio/starter-media/" + p).status != 404}, {}, "nothing else is given from there")


@test("a document gets its own copy of what it names")
def _(t):
    s = Studio(t)
    doc = s.new(S.MEDIA)
    t.eq([s.files(doc), [p for p in ALL if (s.folder(doc) / p).read_bytes() != shipped(p)]], [ALL, []], "made: it holds the two pictures and the recording, byte for byte")
    listed = [[(i["name"], i["referenced"]) for i in s.d.get("%s/%s/%s" % (API, doc, k)).json[k]] for k in ("images", "audio")]
    t.eq(listed, [[("starter-apple.svg", True), ("starter-house.svg", True)], [("starter-chime.mp3", True)]], "which are listed as its own, in use")
    with zipfile.ZipFile(io.BytesIO(s.store.doc_zip(doc, "starter"))) as z:
        t.eq(sorted(z.namelist()), ALL + ["starter.md"], "and go with it when it is downloaded")
    t.eq(s.d.post("%s/%s/adopt" % (API, doc)).json, {"adopted": [], "missing": ["images/cat.png"]}, "of what it names only its own picture is missing")
    doc = s.new("\nNo pictures at all.\n")
    t.eq([s.files(doc), (s.folder(doc) / "images").exists()], [[], False], "one that names none gets none, and no empty folder")
    s.save(doc, "\n![a chime](audio/starter-chime.mp3)\n")
    first = s.files(doc)
    s.save(doc, S.MEDIA)
    t.eq([first, s.files(doc)], [[CHIME], ALL], "saved later, it gets what it has come to name, and no more")
    import languages
    t.eq({L.code: got for L in languages.LANGS.values() for d in [s.new("\n![a house](images/starter-house.svg)\n", L.code)]
          for got in [(s.files(d), s.folder(d).parent.name)] if got != ([HOUSE], L.folder)}, {}, "in every language alike")


@test("a file of the document's own is never replaced")
def _(t):
    s = Studio(t)
    doc = s.new("\nNothing yet.\n")
    t.eq(s.put(doc, "starter-apple.svg", MINE), "starter-apple.svg", "a picture of one's own under a starter's name keeps it")
    (s.folder(doc) / "audio").mkdir()
    (s.folder(doc) / CHIME).write_bytes(b"my own recording")
    s.save(doc, S.MEDIA)
    t.eq([s.files(doc), (s.folder(doc) / APPLE).read_bytes() == MINE, (s.folder(doc) / CHIME).read_bytes() == b"my own recording"], [ALL, True, True], "what it had stays, and only the house comes in")
    s.drop(doc, APPLE)
    s.save(doc, S.MEDIA)
    t.eq(s.files(doc), [CHIME, HOUSE], "one's own, deleted, is not made up for by the starter's")


@test("a copy deleted stays deleted")
def _(t):
    s = Studio(t)
    doc = s.new(S.MEDIA)
    s.drop(doc, HOUSE)
    s.drop(doc, CHIME)
    s.save(doc, S.MEDIA)
    t.eq(s.files(doc), [APPLE], "a save does not bring it back")
    s.save(doc, "\nNo pictures now.\n")
    s.save(doc, S.MEDIA, "fa")
    t.eq([s.folder(doc).parent.name, s.files(doc)], ["persian", [APPLE]], "nor does naming it afresh, in another language")
    t.eq(s.shown("\n![](images/starter-house.svg)\n", doc)[0], ["/studio/media/%s/%s" % (doc, HOUSE)], "and the preview shows it missing, as the page does")
    copy = s.d.post("%s/%s/duplicate" % (API, doc)).json["meta"]["id"]
    s.save(copy, S.MEDIA)
    t.eq(s.files(copy), [APPLE], "deleted in a document, it is deleted in its copy")
    backup = s.d.get("/studio/api/export").body
    shutil.rmtree(s.folder(doc))
    r = s.d.raw("POST", "/studio/api/library/zip", backup, {"host": "127.0.0.1:8000", "content-type": "application/zip", "content-length": len(backup)})
    t.eq(r.json["restored"], [doc], "a backup puts the document back")
    s.save(doc, S.MEDIA, "fa")
    t.eq(s.files(doc), [APPLE], "deleted before the backup, it is deleted after it")
    s.put(doc, "starter-house.svg", MINE)
    s.save(doc, S.MEDIA, "fa")
    t.eq((s.folder(doc) / HOUSE).read_bytes() == MINE, True, "a picture of one's own put there stays")


@test("documents out of a zip")
def _(t):
    s = Studio(t)
    buf = io.BytesIO()

    def named(title, target="en"):
        """With every field a document of a zip must have."""
        return S.head(title, target).replace("\nlang:", "\nsubtitle: a picture\nnote: a test\nlang:")
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("bare.md", named("Bare") + S.MEDIA)
        z.writestr("own/own.md", named("Its own apple", "ja") + "\n![](images/starter-apple.svg)\n")
        z.writestr("own/images/starter-apple.svg", MINE)
    r = s.d.raw("POST", "/studio/api/docs/zip", buf.getvalue(), {"host": "127.0.0.1:8000", "content-type": "application/zip", "content-length": len(buf.getvalue())}).json
    t.eq(r["warnings"], ["bare.md: images/cat.png is not in the zip"], "only a picture of one's own that is not in the zip is said to be missing")
    bare, own = sorted((m["id"] for m in r["docs"]), key=lambda i: s.folder(i).parent.name)
    t.eq([s.files(bare), (s.folder(bare) / APPLE).read_bytes() == shipped(APPLE)], [ALL, True], "the starters' files come from the starters")
    t.eq([s.files(own), (s.folder(own) / APPLE).read_bytes() == MINE], [[APPLE], True], "the zip's own file of that name is the one kept")


@test("a record written badly, and a disk that is full")
def _(t):
    s = Studio(t)
    doc = s.new("\nNothing yet.\n")
    f = s.folder(doc) / "meta.json"
    f.write_text(json.dumps(dict(json.loads(f.read_text(encoding="utf-8")), starter_media=APPLE)), encoding="utf-8")
    s.save(doc, "\n![an apple](images/starter-apple.svg)\n")
    t.eq(s.files(doc), [APPLE], "a list of what was held that is no list counts for nothing: the picture comes in")
    was = s.store._copy_in

    def full(*_a, **_k):
        raise OSError("disk full")
    s.store._copy_in = full
    try:
        s.save(doc, S.MEDIA)
        r = s.d.post(API, {"markdown": S.head("Another") + S.MEDIA})
    finally:
        s.store._copy_in = was
    t.has(s.d.get("%s/%s" % (API, doc)).json["markdown"], "What is it?", "a picture that cannot be copied does not cost the text: it is saved")
    t.eq([r.status, s.files(r.json["meta"]["id"])], [201, []], "and a new document is made without it")
    t.has(r.printed, "disk full", "the reason is said where Parseh runs")


@test("where the preview takes each from")
def _(t):
    s = Studio(t)
    one = "\n![an apple](images/starter-apple.svg)\n\n![a cat](images/cat.png)\n"
    doc = s.new("\nNothing yet.\n")
    t.eq(s.shown(one, doc)[0], ["/studio/starter-media/" + APPLE, "/studio/media/%s/images/cat.png" % doc], "a saved document that has no copy yet: from the starters, its own from itself")
    s.save(doc, one)
    t.eq(s.shown(one, doc)[0], ["/studio/media/%s/%s" % (doc, p) for p in (APPLE, "images/cat.png")], "saved: from itself")
    t.eq(s.shown(one, "no-such-doc")[0], ["/studio/starter-media/" + APPLE], "a document that is not there is one not saved yet")
    srcs, html = s.shown(":::exercise flashcard\ncard-type: jolly\nfront-primary: |\n  ![an apple](images/starter-apple.svg)\n\n  ![a cat](images/cat.png)\n"
                         "front-secondary: x\nback-primary: y\nback-secondary: z\n:::\n")
    t.eq([srcs, "images/cat.png" in html], [["/studio/starter-media/" + APPLE], True], "so it is inside a card's text")
    book = t.tmp / "root" / "books" / "english" / "mini"
    book.mkdir(parents=True)
    (book / "book.json").write_text(json.dumps({"title": "Mini", "lang": "en"}), encoding="utf-8")
    notes = "/books/english/mini/notes"
    s.base = notes
    doc = s.new("\n![a chime](audio/starter-chime.mp3)\n")
    t.eq([p.parent.name for p in book.rglob("starter-chime.mp3")], ["audio"], "a note beside a book gets its copy there")
    t.eq(s.shown("\n![a chime](audio/starter-chime.mp3)\n\n![](images/starter-apple.svg)\n", doc)[0], ["%s/media/%s/%s" % (notes, doc, CHIME), "%s/starter-media/%s" % (notes, APPLE)], "and its preview asks the notes' own address")
    t.eq(s.d.get("%s/starter-media/%s" % (notes, APPLE)).body == shipped(APPLE), True, "which has them")


@test("a file that has no address")
def _(t):
    t.door()
    import htmlgen
    asked = []

    def url(path):
        asked.append(path)
        return "/x/" + path if "apple" in path else None
    text = S.head("T") + S.MEDIA
    html = htmlgen.render_document(text, asset_base=url)["html"]
    t.eq([re.findall(r'<(?:img|audio)\b[^>]*\bsrc="([^"]*)"', html), sorted(set(asked))], [["/x/" + APPLE] * 2, sorted(ALL + ["images/cat.png"])], "each file is asked for by itself")
    t.eq([p for p in ('<div class="img-placeholder">🔊 <code>audio/starter-chime.mp3</code></div>', '<div class="img-placeholder">🖼 <code>images/cat.png</code></div>',
                      '<span class="ex-card-image-placeholder">images/starter-house.svg</span>', "ex-card-audio-placeholder", "ex-audio-placeholder") if p not in html], [], "and one without an address has its place kept, wherever it stands")
    t.eq(htmlgen.render_document(text, asset_base=lambda p: None)["html"] == htmlgen.render_document(text)["html"], True, "with no address at all, a document is drawn as one that has no files")
