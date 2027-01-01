# SPDX-License-Identifier: GPL-3.0-or-later
"""The move card of a video's page where a line has an expression in it that a dictionary of this test's own knows, or a name of the
video's own list (page/videos-wholes.mjs): written to the right, to the left, and without spaces."""
import json
import os
import shutil

from scene import scene

LINES = {
    "es": ("spanish", [("de vez en cuando", "adv"), ("salimos", "verb"), ("hoy", "adv")],
           [["hoy salimos de vez", "en cuando con"], ["Ana Belén hoy."]], ["Ana Belén"]),
    "fa": ("persian", [("گفت و گو", "noun"), ("کردیم", "verb"), ("دیروز", "adv")],
           [["دیروز گفت و", "گو کردیم"], ["با سارا احمدی."]], ["سارا احمدی"]),
    "zh": ("chinese", [("图书馆", "noun"), ("昨天", "noun"), ("去", "verb"), ("我", "pron")],
           [["我昨天", "去图书馆"], ["看书。"]], []),
}


def video(code):
    @scene("wholes/" + code, shelf="readers")
    def go(s):
        import glossjob
        import lookup
        s.door()
        folder, entries, lines, names = LINES[code]
        c = lookup.create(lookup.path_for(code))
        for n, (head, pos) in enumerate(entries, 1):
            c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (n, head, pos, "x"))
            c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, n))
        c.executemany("INSERT INTO meta VALUES (?,?)", (("licence", "CC0"), ("built", "2026-01-01"), ("source", "a test dictionary")))
        c.commit()
        c.close()
        videos = s.tree / "root/youtube/videos"
        vid = "wholes-%s-a1b2c3" % code
        d = videos / folder / vid
        d.mkdir(parents=True)
        film = videos / "english" / s.made()["video"] / "media.mp4"
        shutil.copy(os.path.realpath(film), d / "media.mp4")
        sep = "" if code == "zh" else " "
        segs = [{"start": 1 + 3 * n, "text": sep.join(ph), "chunks": [{"fa": x, "tr": "", "voc": "", "en": "x"} for x in ph]} for n, ph in enumerate(lines)]
        write = lambda name, doc: (d / name).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        write("video.json", {"id": vid, "url": "", "title": "Wholes", "title_native": "Wholes", "channel": "", "language": code, "gloss": "en", "duration": "0:08"})
        write("annotations.json", {"video": vid, "language": code, "segments": segs})
        (d / "transcript.txt").write_text("".join("0:%02d\n%s\n" % (x["start"], x["text"]) for x in segs), encoding="utf-8")
        write("glossing.json", {"v": glossjob.RECORD_V, "names": {"added": names}})
        s.opens("/youtube/v/%s/" % vid)
    return go


for _code in LINES:
    video(_code)
