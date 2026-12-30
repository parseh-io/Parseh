# SPDX-License-Identifier: GPL-3.0-or-later
"""Books and videos whose vocabulary lines are known word by word (tests/vocab_harness.py, on the shelf of scenes/reader-shelf.py):
a mini book of every language, the three-chapter Persian and English books, and videos glossed in macros, in plain text and
not at all."""
import json

from scene import scene


def at(name, path, app=False):
    """The scene vocab/<name>; `app`: vocab/app/<name>, a device's own tree in the app mode."""
    @scene("vocab/app/" + name if app else "vocab/" + name, shelf="readers")
    def go(s):
        s.door(app=app)
        m = s.made()
        s.note("made", m)
        s.opens(path(m))
    return go


at("book", lambda m: m["multi_fa"], app=True)
at("video", lambda m: "/youtube/v/%s/" % m["fa_macro"], app=True)
at("book", lambda m: m["multi_fa"])
for _name, _key in (("video", "fa_macro"), ("video ar", "ar_macro"), ("video fa plain", "fa_plain"), ("video it plain", "it_plain"), ("video bare", "fa_bare"), ("sound", "fa_sound")):
    at(_name, lambda m, k=_key: "/youtube/v/%s/" % m[k])


def mini(code):
    @scene("vocab/mini " + code, shelf="readers")
    def go(s):
        import languages
        s.door()
        s.note("lang", languages.get(code).as_json())
        s.opens(s.note("path", s.made()["readers"][code]))


for _code in ("ar", "ca", "de", "en", "es", "fa", "fr", "hi", "it", "ja", "tr", "zh"):
    mini(_code)


# ---------------------------------------------------------------- a chunk nobody glossed, and a small dictionary with entries of several words
DICTS = {"en": [(1, "old", "adj", "having lived long", []), (2, "man", "noun", "a grown male", []), (3, "old man", "phrase", "a father", [])],
         "fa": [(1, "کتاب", "noun", "book", []), (2, "را", "particle", "the object's mark", []), (3, "کتاب را دیدن", "phrase", "to see the book", ["کتاب را دیدم"])]}


def compound(name, code, path):
    @scene("vocab/app/compound " + name, shelf="readers")
    def go(s):
        import lookup
        s.door(app=True)
        c = lookup.create(lookup.path_for(code))
        for n, head, pos, sense, forms in DICTS[code]:
            c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (n, head, pos, sense))
            c.executemany("INSERT INTO form (form, entry_id) VALUES (?,?)", [(f, n) for f in [head] + forms])
        c.executemany("INSERT INTO meta VALUES (?,?)", (("licence", "CC0"), ("built", "2026-01-01"), ("source", "a test dictionary")))
        c.commit()
        c.close()
        s.opens(path(s.made()))


compound("book", "en", lambda m: "/books/english/cloud-en/reader/")
compound("video", "fa", lambda m: "/youtube/v/%s/" % m["fa_bare"])


def read(voc, code):
    """What the reader's own code makes of one line, in the shape of tests/fixtures/vocline.json."""
    import chunkdiv
    import languages
    import tex2html as X
    import texparse as T
    L = languages.get(code)
    was = T._LANG, X.LANG
    T.set_lang(L)
    X.set_lang(L)
    macro = chunkdiv.is_macro_line(voc)
    try:
        return {"runs": [list(r) for r in T.parse_voc(voc, L)], "html": X.render_voc(voc), "text": T.voc_text(voc, L), "macro": macro}
    except (AssertionError, IndexError):        # a group missing, or none left to read
        return {"error": "groups", "macro": macro}
    except ValueError:                          # a { never closed
        return {"error": "unclosed", "macro": macro}
    finally:
        T._LANG, X.LANG = was


def entries(voc, code):
    import languages
    import texparse as T
    try:
        return {"entries": T.voc_entries(voc, languages.get(code))}
    except (AssertionError, IndexError):
        return {"error": "groups"}
    except ValueError:
        return {"error": "unclosed"}


def real_lines():
    """Every vocabulary line of the fixture books and videos: what a real edition and a real video write."""
    import books
    import languages
    import texwrite
    from fn import ROOT
    out = []
    for d in sorted((ROOT / "tests/fixtures/books").glob("*/*/book.json")):
        code = books.Book(str(d.parent)).lang.code
        out += [{"lang": code, "voc": c["voc"], "text": "", "tr": ""} for p in sorted(d.parent.glob("ch*.tex")) for c in texwrite.read_chunks(str(p)) if c["voc"].strip()]
    for v in sorted((ROOT / "tests/fixtures/videos").glob("*/*/video.json")):
        code = languages.get_or_default(json.loads(v.read_text(encoding="utf-8")).get("language")).code
        ann = json.loads((v.parent / "annotations.json").read_text(encoding="utf-8"))
        out += [{"lang": code, "voc": c["voc"], "text": c.get("fa") or "", "tr": c.get("tr") or ""}
                for sg in ann["segments"] for c in (sg.get("chunks") or []) if isinstance(c.get("voc"), str) and c["voc"].strip()]
    return out


def odd_lines():
    """Lines nobody thought of: macros, braces, escapes, every kind of space, a character past the basic plane.  The seed is
    fixed: every run has the same ones."""
    import random
    import languages
    import texparse as T
    pieces = ["\\dw", "\\vb", "\\bw", "\\pw", "\\textit", "\\emph", "\\nobreak", "\\foo", "\\,", "\\ ", "\\\\",
              "\\%", "\\&", "\\{", "\\}", "{", "}", "{", "}", "{", "}", "a", "b", " ", "  ", "\n", "\t", ";", "; ",
              " · ", "(", ")", "/", "‘", "’", ".", ",", ":", "~", "--", "---", "کتاب", "書く", "é", "\u00a0",
              "\u3000", "\x1c", "\x85", "\ufeff", "\u200c", "\U00020bb7", "x", "y y", "1", "%", "&", "<", ">", "'", '"']
    rnd = random.Random(20260929)
    voc = ["".join(rnd.choice(pieces) for _ in range(rnd.randint(1, 26))) for _ in range(1500)]
    for _ in range(1000):                       # macros with about the groups they take
        parts = []
        for _k in range(rnd.randint(1, 5)):
            m = rnd.choice(["dw", "vb", "bw", "pw", "textit", "emph"])
            n = max(0, T.VOC_MACROS[m] + rnd.choice([0, 0, 0, -1, 1]))
            groups = "".join("{%s}" % "".join(rnd.choice(pieces[7:]) for _ in range(rnd.randint(0, 4))) for _ in range(n))
            parts.append("\\" + m + groups + rnd.choice(["", " ", " text", "; ", " · ", "/"]))
        voc.append("".join(parts))
    return [{"lang": rnd.choice(languages.CODES), "voc": v, "text": "", "tr": ""} for v in voc]


@scene("vocab/two readers", shelf="readers")
def two(s):
    """A page with lib/vocline.js, and what Python makes of the same lines."""
    import chunkdiv
    import languages
    import texparse as T
    s.door()
    s.note("langs", {c: languages.get(c).as_json() for c in languages.CODES})
    for name, lines in (("real", real_lines()), ("odd", odd_lines())):
        for x in lines:
            x["read"], x["entries"] = read(x["voc"], x["lang"]), entries(x["voc"], x["lang"])
            x["plain"] = None if name == "odd" or chunkdiv.is_macro_line(x["voc"]) else T.voc_plain_entries(x["voc"], x["lang"], x["text"], x["tr"])
        s.note(name, lines)
    s.opens(s.made()["multi_en"])
