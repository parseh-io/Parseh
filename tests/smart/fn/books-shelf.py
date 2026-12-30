# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BOOKS' SHELF: its backup and what comes back of it (lib/shelf.py), how large a download will be (lib/bundle.py), the Books page and its
stamp (lib/make_index.py), the files a shelf is served from (serve.py)."""
import io
import json
import os
import re
import shutil
import zipfile
from pathlib import Path
from unittest.mock import patch

import inproc
from fn import ROOT, test

FIX = ROOT / "tests/fixtures"
VIDEOS = [("persian", "fA6bK2mQ8sT"), ("english", "eN5wX7zA9bC")]
SOUND = b"ID3" + bytes(range(256)) * 64
noise = lambda n: b"".join(__import__("hashlib").sha256(b"%d" % i).digest() for i in range(n // 32 + 1))[:n]     # no compressor makes it smaller


def book(root, folder, slug):
    d = Path(root) / "books" / folder / slug
    shutil.copytree(FIX / "books" / folder / slug, d, ignore=shutil.ignore_patterns("reader", ".*"))
    return d


def meta(d, **more):
    m = dict(json.loads((d / "book.json").read_text(encoding="utf-8")), **more)
    (d / "book.json").write_text(json.dumps(m), encoding="utf-8")


def narrated(root, folder="english", slug="mini-en"):
    d = book(root, folder, slug)
    meta(d, audio="audio/voice.mp3", transcript="audio/voice.txt")
    (d / "audio").mkdir()
    (d / "audio/voice.mp3").write_bytes(SOUND)
    for name, text in (("audio/voice.txt", "one two three\n"), ("timings.json", '{"1.1": [0.0, 1.5]}'), ("review.json", '{"checked": ["1.1"]}')):
        (d / name).write_text(text, encoding="utf-8")
    return d


def files(d):
    return {p.relative_to(d).as_posix(): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}


def refused(error, fn, *a, **k):
    try:
        fn(*a, **k)
    except error as e:
        return str(e)
    return ""


# ---------------------------------------------------------------- a backup
@test("a backup of the books")
def _(t):
    import bundle
    import shelf
    here, far = t.tmp / "here", t.tmp / "far"
    en, ar = narrated(here), book(here, "arabic", "mini-ar")
    path, name = shelf.pack("book", root=str(here))
    t.ok(name.startswith("books-backup-") and name.endswith(".zip"), "it is named as one", name)
    with zipfile.ZipFile(path) as z:
        doc = json.loads(z.read(shelf.MANIFEST))
        t.eq(sorted(z.namelist()), sorted(["mini-ar-book.zip", "mini-en-book-full.zip", shelf.MANIFEST]), "it has a download of each book")
        one = z.read("mini-en-book-full.zip")
    t.eq((doc["format"], doc["kind"], doc["shape"], sorted(i["name"] for i in doc["items"])), ("parseh-shelf/2", "book", "full", ["mini-ar", "mini-en"]), "and says what it is, in the format every Parseh reads")
    t.eq(os.path.realpath(os.path.dirname(path)), os.path.realpath(here / ".tmp"), "it is made inside Parseh's own folder")
    with zipfile.ZipFile(io.BytesIO(one)) as z:
        t.eq(json.loads(z.read(bundle.MANIFEST))["audio"], "full", "each says that it has its recording")
    alone = t.tmp / "one.zip"
    alone.write_bytes(one)
    r = inproc.run_main(str(ROOT / "lib/bundle.py"), ["inspect", str(alone)])
    t.eq((r.returncode, "mini-en" in r.stdout, r.stderr), (0, True, ""), "looked into as a program, it names its book")
    t.eq(bundle.install(one, root=str(t.tmp / "one"))["ok"], True, "each of them can be brought back alone")
    out = shelf.restore("book", path, root=str(far))
    t.eq((sorted(out["restored"]), out["kept"], out["warnings"]), (["mini-ar", "mini-en"], [], []), "in an empty Parseh all come back")
    was, now = files(en), files(far / "books/english/mini-en")
    t.eq([n for n in was if n != "book.json" and was[n] != now.get(n)], [], "each with every file it had, the recording and its timings too")
    t.eq(json.loads(now["book.json"])["transcript"], "audio/voice.txt", "and what the book says of them")
    t.eq((os.listdir(here / ".tmp"), os.listdir(far / ".tmp")), ([os.path.basename(path)], []), "nothing is left lying about")
    (far / "books/arabic/mini-ar/NOTES.md").write_text("mine", encoding="utf-8")
    out = shelf.restore("book", path, root=str(far))
    t.eq((out["restored"], sorted(out["kept"]), (far / "books/arabic/mini-ar/NOTES.md").read_text()), ([], ["mini-ar", "mini-en"], "mine"), "what is there already is kept")
    out = shelf.restore("book", path, replace=True, root=str(far))
    t.eq((sorted(out["restored"]), out["kept"], sorted(p.name for p in far.glob("books/*/*"))), (["mini-ar", "mini-en"], [], ["mini-ar", "mini-en"]), "unless it is to be replaced")
    path, _n = shelf.pack("book", root=str(here), mode="text")
    with zipfile.ZipFile(path) as z:
        t.eq(json.loads(z.read(shelf.MANIFEST))["shape"], "text", "a backup of the text alone says so")
        t.eq([i.filename for n in z.namelist() if n.endswith(".zip") for i in zipfile.ZipFile(io.BytesIO(z.read(n))).infolist() if "/audio/" in i.filename and i.filename.endswith(".mp3")], [], "and has no recording")


@test("a backup of the videos")
def _(t):
    import shelf
    import ytpages
    here, far = t.tmp / "here", t.tmp / "far"
    for folder, vid in VIDEOS:
        shutil.copytree(FIX / "videos" / folder / vid, here / "youtube/videos" / folder / vid)
    with patch.object(ytpages, "VIDEOS", str(here / "youtube/videos")):
        path, name = shelf.pack("video", root=str(here))
    t.ok(name.startswith("videos-backup-"), "it is named as one", name)
    with patch.object(ytpages, "VIDEOS", str(far / "youtube/videos")):
        first, again = (shelf.restore("video", path, root=str(far)) for _k in "12")
    ids = sorted(v for _f, v in VIDEOS)
    t.eq((sorted(first["restored"]), first["kept"], first["warnings"]), (ids, [], []), "in an empty Parseh all come back")
    t.eq((again["restored"], sorted(again["kept"])), ([], ids), "what is there already is kept")
    for folder, vid in VIDEOS:
        t.eq(json.loads((far / "youtube/videos" / folder / vid / "video.json").read_text(encoding="utf-8")), json.loads((FIX / "videos" / folder / vid / "video.json").read_text(encoding="utf-8")), "as it was: " + vid)


@test("a backup that is refused")
def _(t):
    import shelf
    here, far = t.tmp / "here", str(t.tmp / "far")
    book(here, "english", "mini-en"), book(here, "arabic", "mini-ar")
    path, _n = shelf.pack("book", root=str(here))
    no = lambda kind, data: refused(shelf.ShelfError, shelf.restore, kind, data, root=far)
    t.has(no("book", b"not a zip at all"), "not a zip", "a file that is none")
    other = io.BytesIO()
    with zipfile.ZipFile(other, "w") as z:
        z.writestr("hello.txt", "hi")
    t.has(no("book", other.getvalue()), shelf.MANIFEST, "a zip that is not a backup")
    t.has(no("video", path), re.compile("backup of books.*videos go", re.S), "a backup of the other shelf, by its name")
    (t.tmp / "none/books").mkdir(parents=True)
    empty, _n = shelf.pack("book", root=str(t.tmp / "none"))
    with zipfile.ZipFile(empty) as z:
        t.eq(z.namelist(), [shelf.MANIFEST], "(an empty shelf's backup says so and has nothing else)")
    t.has(no("book", empty), "no books", "one with nothing in it")
    t.eq([bool(refused(shelf.ShelfError, f)) for f in (lambda: shelf.pack("recipe"), lambda: shelf.restore("recipe", b"", root=far), lambda: shelf.items("recipe"))], [True] * 3, "and a shelf there is not")
    broken = io.BytesIO()
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(broken, "w") as w:
        for n in z.namelist():
            w.writestr(n, b"not a bundle" if n.startswith("mini-ar") else z.read(n))
    out = shelf.restore("book", broken.getvalue(), root=far)
    t.eq((out["restored"], len(out["warnings"]), "mini-ar" in out["warnings"][0]), (["mini-en"], 1, True), "one book that is broken is said, and the others come back")
    t.eq([p.relative_to(far).as_posix() for p in Path(far).rglob("*mini-ar*")], [], "and nothing of it is left")


# ---------------------------------------------------------------- how large a download is
PARTS = {"part1.mp3": 30_000, "part2.mp3": 120_000, "part3.mp3": 70_000, "old-take.mp3": 25_000}


def in_parts(root, folder="english", slug="mini-en"):
    d = book(root, folder, slug)
    (d / "audio").mkdir()
    for name, n in PARTS.items():
        (d / "audio" / name).write_bytes(noise(n))
    (d / "audio/transcript-n2.txt").write_text("0:00 The old man\n0:03 wound the clock\n", encoding="utf-8")
    (d / "timings.json").write_text('{"subs": {}}', encoding="utf-8")
    meta(d, audio="audio/part1.mp3", narrations=[{"id": "n%d" % k, "audio": "audio/part%d.mp3" % k, "transcript": "", "from": "", "to": ""} for k in (1, 2, 3)])
    ch = d / "ch1.tex"
    ch.write_text("\n".join("%% @par 1.%d %d.00 %d.50 0.91 auto\n%s" % (i, i, i, x) if i % 4 == 0 else x for i, x in enumerate(ch.read_text(encoding="utf-8").split("\n"))), encoding="utf-8")
    return d


@test("the size of a download, said before it is made")
def _(t):
    import bundle
    d = in_parts(t.tmp / "a")
    said = {m: bundle.payload("book", str(d), m) for m in bundle.MODES}
    t.eq((said["full"]["media"], said["full"]["media_bytes"]), (len(PARTS), sum(PARTS.values())), "all of it counts every recording, an old take too")
    t.eq((said["text"]["media"], said["linked"]["media"]), (0, 0), "the other two carry none")
    t.ok(said["text"]["bytes"] < said["linked"]["bytes"] < said["full"]["bytes"], "each is larger than the one before", said)
    t.ok(refused(bundle.BundleError, bundle.payload, "book", str(d), "most of it"), "and there is no fourth")
    ds = [d, in_parts(t.tmp / "a", "persian", "mini-fa")] + [Path(p) for p in sorted(FIX.glob("books/*/mini-*"))]
    for one in ds:
        off = []
        for mode in bundle.MODES:
            made, told = len(bundle.pack_book(str(one), audio=mode)[0]), bundle.payload_bytes("book", str(one), mode)
            if abs(made - told) >= 0.01 * made + 64:
                off.append("%s: said %d, made %d" % (mode, told, made))
        t.eq(off, [], (one.name + (" with recordings" if one in ds[:2] else "")) + ": the size said is the size made")
    t.eq(len(ds) >= 14, True, "in every language")
    before = bundle.payload_bytes("book", str(d), "text")
    with open(d / "ch1.tex", "a", encoding="utf-8") as f:
        f.write("\n%% %s\n" % noise(3000).hex())
    after = bundle.payload_bytes("book", str(d), "text")
    t.ok(after > before + 2000, "a chapter that grew is counted again", [before, after])
    made = len(bundle.pack_book(str(d), audio="text")[0])
    t.near(after, made, .01 * made + 64, "as large as it is then made")
    v = t.tmp / "clip-abc123"
    v.mkdir()
    (v / "video.json").write_text(json.dumps({"id": "clip-abc123", "language": "en", "gloss": "en"}), encoding="utf-8")
    (v / "annotations.json").write_text('{"segments": []}', encoding="utf-8")
    (v / "media.mp4").write_bytes(noise(50_000))
    full = bundle.payload("video", str(v), "full")
    t.eq((full["media"], full["media_bytes"], bundle.payload("video", str(v), "text")["media"]), (1, 50_000, 0), "a film is counted where it is carried")
    import ytpages
    t.eq(ytpages.bundle_bytes(str(v)), full["bytes"], "and the player says that size")
    made = len(bundle.pack_video(str(v), "full")[0])
    t.near(full["bytes"], made, .03 * made + 4096, "which is about the size it is made")


@test("a reader asks what its recordings and downloads weigh")
def _(t):
    d = in_parts(t.tmp / "root")
    door = t.door()
    ask = lambda: door.get("/books/english/mini-en/reader/__narration/status").json
    j = ask()
    t.eq((sorted(j["bundle"]), j["bundle"]["full"]["media"], j["bundle"]["full"]["media_bytes"], j["audio"]["exists"], j["audio"]["bytes"]), (["full", "linked", "text"], len(PARTS), sum(PARTS.values()), True, PARTS["part1.mp3"]), "the three sizes, and the first recording")
    (d / "audio/part1.mp3").unlink()
    j = ask()
    t.eq((j["audio"]["exists"], j["audio"]["bytes"], j["audio"]["declared"], j["bundle"]["full"]["media"]), (False, 0, "audio/part1.mp3", len(PARTS) - 1), "a first recording that is gone is said, and the others are still counted")


# ---------------------------------------------------------------- the Books page
def index(root):
    import books
    import make_index
    shelf = str(root / "books")
    with patch.dict(os.environ, {"PARSEH_BOOKS_DIR": shelf}), patch.object(books, "BOOKS_DIR", shelf), patch.object(make_index, "BOOKS_DIR", shelf), patch.object(make_index, "all_books", lambda: books.all_books(root=shelf)):
        make_index.main()
    return (root / "books/index.html").read_text(encoding="utf-8")


@test("the Books page: its stamp")
def _(t):
    import make_index
    root, shelf = t.tmp, t.tmp / "books"
    book(root, "english", "mini-en"), book(root, "persian", "mini-fa")
    page, mark = str(shelf / "index.html"), lambda: make_index.shelf_stamp(str(shelf))
    text = index(root)
    for part in ('href="english/mini-en/reader/index.html"', 'href="persian/mini-fa/reader/index.html"', 'href="../lib/parseh.css"'):
        t.has(text, part, "the page has " + part)
    t.eq((make_index.page_stamp(page), [n for n in os.listdir(shelf) if n.startswith(".index-")]), (mark(), []), "and the stamp of what it lists, with nothing half written beside it")
    s = [mark()]
    index(root)
    t.eq(mark(), s[0], "written again, the stamp stays")

    def moved(name):
        s.append(mark())
        t.ok(s[-1] != s[-2], "it moves with " + name)
    shutil.rmtree(shelf / "persian/mini-fa")
    moved("a book gone")
    d = book(root, "arabic", "mini-ar")
    moved("a book come")
    (d / "reader").mkdir()
    (d / "reader/index.html").write_text("<p>built</p>")
    moved("a reader built")
    os.utime(shelf / "english/mini-en/book.json", (2e9, 2e9))
    moved("a book's facts changed")
    (shelf / ".trash/x").mkdir(parents=True)
    (shelf / ".trash/x/book.json").write_text("{}")
    t.eq(mark(), s[-1], "and not with the trash")
    t.ok(make_index.page_stamp(page) != mark(), "a page of before is known by its own")
    text = index(root)
    t.eq(("persian/mini-fa/" in text, "arabic/mini-ar/" in text, make_index.page_stamp(page)), (False, True, mark()), "written again, it lists what there is")
    (shelf / "index.html").write_text("<!doctype html><title>Books</title>")
    t.eq(make_index.page_stamp(page), None, "one with no stamp has none")


@test("the videos' and the decks' stamps")
def _(t):
    import make_index
    for marker in ("video.json", "deck.json"):
        root = t.tmp / marker

        def thing(rel):
            (root / rel).mkdir(parents=True)
            (root / rel / marker).write_text("{}")
        thing("english/aaa"), thing("persian/bbb")
        mark = lambda: make_index.dir_stamp(str(root), marker)
        s = mark()
        (root / "english/half").mkdir()
        t.eq((bool(re.fullmatch("[0-9a-f]{20}", s)), mark()), (True, s), marker + ": a folder that is none does not move it")
        thing("english/ccc")
        t.ok(mark() != s, marker + ": one come moves it")
        s = mark()
        shutil.rmtree(root / "persian/bbb")
        t.ok(mark() != s, marker + ": one gone moves it")
        t.eq(make_index.dir_stamp(str(t.tmp / "none"), marker), make_index.dir_stamp(str(t.tmp / "none2"), marker), marker + ": no shelf at all has one too")


@test("the card of a book: built, or to be built")
def _(t):
    import books
    import bundle
    import make_index
    b = books.Book(str(FIX / "books/english/mini-en"))
    url = 'data-build="%s/__build"' % b.rel_from_books()
    with patch.object(make_index, "stats", lambda _b: {"built": False}):
        card = make_index.card(b)
    t.ok(url in card.split(">", 1)[0] and ">build</button>" in card, "not built, the whole card builds it", card[:300])
    with patch.object(make_index, "stats", lambda _b: {"built": True, "chapters": [1], "subs": 3}):
        card = make_index.card(b)
    t.ok("data-build" not in card.split(">", 1)[0] and 'class="card-build"' in card and ">rebuild</button>" in card, "built, it opens, and a button of its own builds it again", card[:300])
    r = bundle.install(bundle.pack_book(str(FIX / "books/english/mini-en"))[0], root=str(t.tmp))
    text = index(t.tmp)
    t.ok(r["ok"] and "mini-en" in text and 'class="book pending"' in text and "not built yet" in text and ">build</button>" in text, "a book brought back is on the page at once, to be built")


# ---------------------------------------------------------------- where a shelf is served from
@test("a shelf kept elsewhere")
def _(t):
    import books
    import serve
    import ytpages
    far = t.tmp / "far"
    d = book(far, "english", "mini-en")
    d = d.rename(d.with_name("elsewhere"))
    for name, data in (("reader/index.html", b"<!doctype html><title>elsewhere</title>"), ("audio/voice.mp3", SOUND)):
        (d / name).parent.mkdir()
        (d / name).write_bytes(data)
    vid = far / "videos/chinese/zElsewhere01"
    shutil.copytree(FIX / "videos/chinese/zH8cN2hA6nZ", vid)
    door = t.door()
    from scene import LOADED
    LOADED["reader-shelf"].built_here()
    # (the program's own folder, as it is on a person's computer: a harness's tree would be its own shelf)
    with patch.dict(os.environ, {"PARSEH_BOOKS_DIR": str(far / "books")}), patch.object(serve, "ROOT", serve._HOME), patch.object(serve._AtRoot, "directory", serve._HOME), patch.object(books, "BOOKS_DIR", str(far / "books")), patch.object(ytpages, "VIDEOS", str(far / "videos")):
        for name in ("reader/index.html", "audio/voice.mp3"):
            t.eq(door.get("/books/english/elsewhere/" + name).body, (d / name).read_bytes(), "a book's file comes from there: " + name)
        t.eq(door.get("/books/english/elsewhere/reader/").body, (d / "reader/index.html").read_bytes(), "its reader by its folder's address too")
        r = door.get("/books/english/elsewhere/reader/__narration/status")
        t.eq((r.status, r.json["ok"]), (200, True), "and its reader's own doors")
        t.eq(door.get("/youtube/videos/chinese/zElsewhere01/video.json").body, (vid / "video.json").read_bytes(), "and a video's")
        t.eq((serve.book_dir("/books/english/elsewhere"), serve.on_shelf(str(d))), (str(d), "english/elsewhere"), "its doors find it")
        t.eq(serve.book_dir("/books/english/%2e%2e%2f%2e%2e"), None, "and nothing outside")
        r = door.get("/books/")
        r = door.get("/books/") if r.status in (301, 302, 303) else r
        t.eq((r.status, b"elsewhere" in r.body, (far / "books/index.html").is_file()), (200, True, True), "the Books page is written and sent from there")
