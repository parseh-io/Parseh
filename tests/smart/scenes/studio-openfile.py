# SPDX-License-Identifier: GPL-3.0-or-later
"""A FILE FROM THE COMPUTER, OPEN IN THE STUDIO (page/studio-openfile.mjs, fn/studio-openfile.py): a person's own folder with the
files such a person has, beside the studio's empty library.  Every file is of the test's own tree."""
import hashlib
import json
import os
import zipfile

from scene import scene

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
                    "0000000d49444154789c6360f8cfc0f01f0005000201a5f645400000000049454e44ae426082")


def text(title, body):
    return "---\ntitle: %s\nlang: en\ntarget: fa\n---\n\n%s\n" % (title, body)


LESSON = text("A lesson", "Hello there.\n\n## Part one\n\nThe cat sat on the mat.")
BOM = b"\xef\xbb\xbf"
WINDOWS = text("From Windows", "Two lines.\nOn purpose.").replace("\n", "\r\n")
COURSE = [("course.md", text("A course", "In a zip.\n\n![A cat](images/cat.png)")), ("course.tags.json", json.dumps({"tags": ["a1", "verbs"]})),
          ("images/cat.png", PNG), ("README.txt", "Kept as it is.\n")]
TWO = [("first.md", text("First one", "First.")), ("second.md", text("Second one", "Second.")), ("data.csv", "1,2\n")]


def make_zip(path, entries):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in entries:
            zi = zipfile.ZipInfo(name, (2024, 3, 9, 12, 0, 0))
            zi.compress_type, zi.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            zf.writestr(zi, data)


def put(folder, files):
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, list):
            make_zip(p, data)
        else:
            p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return folder


EVERYTHING = {"lesson.md": LESSON, "pictures.md": text("With a picture", "Look:\n\n![A cat](images/cat.png)\n\nThe end."), "images/cat.png": PNG,
              "windows.md": BOM + WINDOWS.encode("utf-8"), "درس.md": text("درس", "سلام دنیا"), "readme.pdf": b"%PDF-1.4\n",
              "notes/deep.md": text("Deep", "Down here."), "course.zip": COURSE, "two.zip": TWO}


def here(s):
    """The studio, with the copies of the files it opens in the tree."""
    import openfile
    os.environ["PATH"] = ""
    d = s.door()
    openfile.OPEN_DIR = s.tree / "open"
    return d


def held(folder):
    """What every file under a folder holds: its text, or each entry of a zip with its bytes' mark, its date, its mode and its making."""
    out = {}
    for p in sorted(folder.rglob("*")):
        name = p.relative_to(folder).as_posix()
        if p.is_dir():
            continue
        if p.suffix == ".zip":
            with zipfile.ZipFile(p) as z:
                out[name] = [[i.filename, hashlib.sha256(z.read(i)).hexdigest(), z.read(i).decode("utf-8", "replace"), list(i.date_time), i.external_attr, i.compress_type]
                             for i in z.infolist()]
        else:
            out[name] = p.read_bytes().decode("utf-8", "replace")
    return out


def folder(name, far=False):
    @scene("studio/openfile: " + name)
    def at(s):
        d = here(s)
        s.note("mine", str(put(s.tree / "mine", EVERYTHING)))
        if far:
            import network
            server = d.serve.studio
            s.note("host", server.socket.gethostname())
            # what the studio is told of whoever asks; Parseh's own gate, which lets a device in, is not this test's
            server.network = type("Far", (), {**{k: getattr(network, k) for k in ("SELF", "LAN")}, "where": staticmethod(lambda ip: network.LAN)})
        s.opens("/studio/")

    @at.later("what is on the disk")
    def disk(s):
        copies = s.tree / "open"
        return {"files": held(s.tree / "mine"), "when": {p.name: p.stat().st_mtime_ns for p in (s.tree / "mine").glob("*.md")},
                "copies": len([p for p in copies.iterdir() if p.is_dir()]) if copies.is_dir() else 0,
                "library": [x["id"] for x in s.doors.get("/studio/api/docs").json["docs"]]}

    @at.later("another program writes pictures.md")
    def written(s):
        (s.tree / "mine" / "pictures.md").write_text("Written by another program.\n", encoding="utf-8")

    @at.later("another program writes pictures.md again")
    def rewritten(s):
        (s.tree / "mine" / "pictures.md").write_text(text("Rewritten", "New from outside."), encoding="utf-8")

    @at.later("lesson.md is taken away")
    def taken(s):
        (s.tree / "mine" / "lesson.md").unlink()

    @at.later("Parseh stops, and starts again")
    def again(s):
        import openfile
        openfile._SESSIONS.clear()
        openfile.sweep()


folder("the library")
folder("the library, from another device", far=True)
