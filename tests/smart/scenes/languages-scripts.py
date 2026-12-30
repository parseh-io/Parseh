# SPDX-License-Identifier: GPL-3.0-or-later
"""JAPANESE AND CHINESE AS THEY ARE READ (lib/parseh.js readings, lib/decomposition.js): the fixture books of the two and of
English, and the Japanese video, one phrase of the book (桃を拾って、) and one of the video (この本は) with nobody's vocabulary; a
small Japanese dictionary and ten sentences somebody translated for 桃 and for 本; and the pack of components of each language,
KanjiVG's and Make Me a Hanzi's as lib/getdecomposition.py writes one, of five characters ("languages-scripts/no pack": none)."""
import json
import shutil
import sqlite3

from scene import scene, shelf

DICT = [("本", "noun", "book", "hon"), ("桃", "noun", "peach", "momo"), ("想", "noun", "thought", "sō"), ("相", "noun", "appearance", "sō"),
        ("木", "noun", "tree; wood", "ki"), ("目", "noun", "eye", "me"), ("心", "noun", "heart", "kokoro")]
FILM = "aB3dE5fG7hI"
TWICE = {"character": "想", "operator": "⿱", "children": [{"character": "相"}, {"character": "心"}]}
NODES = [TWICE, {"character": "相", "operator": "⿰", "children": [{"character": "木"}, {"character": "目"}]}] + [{"character": c, "status": "atomic"} for c in "木目心"]


def pack(tree, source, code):
    import decomposition as D
    (tree / "components").mkdir(exist_ok=True)

    def of(node):
        return dict(node, source=source, **({"children": [of(c) for c in node["children"]]} if "children" in node else {}))
    c = sqlite3.connect(str(tree / "components" / (source + ".db")))
    c.executescript("CREATE TABLE node(lang TEXT, character TEXT, tree TEXT, PRIMARY KEY(lang, character)); CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);")
    c.executemany("INSERT INTO node VALUES (?,?,?)", [(code, n["character"], json.dumps(of(n), ensure_ascii=False)) for n in NODES])
    c.execute("INSERT INTO meta VALUES ('manifest', ?)", (json.dumps(dict(D.PACKS[source], source=source, schema=1, entries=len(NODES), built="2026-01-02")),))
    c.commit()
    c.close()


@shelf("languages-scripts")
def tree(tree):
    import corpus
    import glossjob_harness as H
    import lookup
    import mobile_harness
    import texwrite
    for lang, slug in (("japanese", "mini-ja"), ("chinese", "mini-zh"), ("english", "mini-en")):
        b = tree / "root/books" / lang / slug
        shutil.copytree(str(H.REPO / "tests/fixtures/books" / lang / slug), str(b), ignore=shutil.ignore_patterns("reader", ".reader-key"))
        if slug == "mini-ja":
            ch = str(b / "ch1.tex")
            for k, r in enumerate(texwrite.read_chunks(ch)):
                if r.get("fa") == "桃を拾って、":
                    texwrite.edit_chunk(ch, k, {"voc": ""})
        mobile_harness.built_reader(b)
    v = tree / "root/youtube/videos/japanese" / FILM
    shutil.copytree(str(H.REPO / "tests/fixtures/videos/japanese" / FILM), str(v))
    ann = json.loads((v / "annotations.json").read_text(encoding="utf-8"))
    ann["segments"][5]["chunks"][0]["voc"] = ""
    (v / "annotations.json").write_text(json.dumps(ann, ensure_ascii=False), encoding="utf-8")
    (tree / "root/youtube/lib").symlink_to(H.REPO / "youtube/lib")
    (tree / "dict").mkdir(exist_ok=True)
    c = lookup.create(str(tree / "dict/ja.db"))
    for i, (head, pos, sense, sound) in enumerate(DICT, 1):
        c.execute("INSERT INTO entry (id, headword, pos, sense, translit) VALUES (?,?,?,?,?)", (i, head, pos, sense, sound))
        c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, i))
    c.executemany("INSERT INTO meta VALUES (?,?)", [("licence", "CC0"), ("source", "a small dictionary"), ("built", "2026-01-02")])
    c.commit()
    c.close()
    c = corpus.create(str(tree / "corpus/ja-en.db"))
    n = 0
    for word, en in (("桃", "peach"), ("本", "book")):
        for i in range(1, 11):
            n += 1
            c.execute("INSERT INTO pair (id, src, dst) VALUES (?,?,?)", (n, "%sの例 %d" % (word, i), "The %s example %d." % (en, i)))
            c.execute("INSERT INTO tok (word, pair_id) VALUES (?,?)", (word, n))
        c.execute("INSERT INTO df VALUES (?, 10)", (word,))
    c.executemany("INSERT INTO meta VALUES (?,?)", [("pairs", "5000"), ("source", "Tatoeba"), ("licence", "CC BY 2.0"), ("built", "2026-01-02")])
    c.commit()
    c.close()


def ready(s, packs=True, app=False):
    import decomposition
    import segmenter
    s.door(app=app)
    decomposition.DATA_DIR = s.tree / "components"
    segmenter.available = lambda _code: False                   # no program that cuts Japanese into words: the dictionary's own words
    if packs:
        pack(s.tree, "kanjivg", "ja")
        pack(s.tree, "makemeahanzi", "zh")
    for code, lang in (("ja", "japanese"), ("zh", "chinese"), ("en", "english")):
        s.note(code, "/books/%s/mini-%s/reader/" % (lang, code))
    s.note("film", "/youtube/v/%s/" % FILM)
    import languages
    s.note("langs", {c: languages.LANGS[c].as_json() for c in ("ja", "zh")})


@scene("languages-scripts", shelf="languages-scripts")
def here(s):
    ready(s)


@scene("languages-scripts/no pack", shelf="languages-scripts")
def none(s):
    """No pack; the one that Install would fetch is written by the installer from a made-up source."""
    ready(s, packs=False)


@here.later("the pack cannot be read")
def unreadable(s):
    import decomposition
    decomposition.HELD = decomposition.character_tree

    def no(*_a, **_k):
        raise OSError("the pack could not be read")
    decomposition.character_tree = no


@here.later("the pack can be read again")
def readable(s):
    import decomposition
    decomposition.character_tree = decomposition.HELD


@scene("languages-scripts/a pack to install", shelf="languages-scripts")
def install(s):
    """Make Me a Hanzi's file, of three characters, at its own address."""
    import hashlib
    import getdecomposition as G
    ready(s, packs=False)
    data = "".join(json.dumps({"character": c, "decomposition": d}, ensure_ascii=False) + "\n" for c, d in (("想", "⿱相心"), ("相", "⿰木目"), ("木", "？"))).encode()
    repo, revision, name, _digest = G.SOURCES["makemeahanzi"]
    G.SOURCES["makemeahanzi"] = (repo, revision, name, hashlib.sha256(data).hexdigest())
    G.MEASURED["makemeahanzi"] = (len(data), 8, 20000, 3)
    s.web((r"/dictionary\.txt$", data), (r"/(COPYING|LGPL)$", b"licence\n"))
