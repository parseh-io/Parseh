# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK MADE BY AN AGENT, IN PLACE (lib/making.py): the folder, the instructions in it, the record the agent keeps, the asks, the text
given in parts, the draft, Finish, and what of it travels in the book's bundle."""
import calendar
import io
import json
import os
import re
import shutil
import sys
import threading
import types
import zipfile
from pathlib import Path
from unittest.mock import patch

from fn import ROOT, test

PDF = b"%PDF-1.4\n% enough to look like one\n1 0 obj<<>>endobj\n%%EOF\n"
TEXT = b"Il gatto dorme.\n\nIl cane corre.\n"
FIELDS = {"lang": "it", "gloss": "en", "title": "Il gatto", "title_latin": "Il gatto", "author": "Anonimo", "author_latin": "Anonimo", "year": "1900",
          "blurb": "A cat.", "pages": "1-3"}
SKILLS = (".claude/skills/parseh-book/", ".agents/skills/parseh-book/")


def made(t, fields=None, original=None, options=None, into=None):
    """The book's folder, a new shelf each time unless `into` says one."""
    import making
    into = into or t.tmp / ("shelf-%d" % len(list(t.tmp.iterdir())))
    into.mkdir(exist_ok=True)
    return Path(making.make(dict(FIELDS, **(fields or {})), original or {"name": "Il Gatto.txt", "data": TEXT}, options, into=str(into))["path"])


def no(fn, *a, **k):
    """The words it is refused with; '' when it is not."""
    try:
        fn(*a, **k)
    except ValueError as e:
        return str(e)
    return ""


def read(d, name):
    return (d / name).read_text(encoding="utf-8")


def put(d, name, text):
    (d / name).parent.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf-8")


record = lambda d: json.loads(read(d, "making.json"))
writes = lambda d, **fields: put(d, "making.json", dict(record(d), **fields))          # as an agent does: the whole file, its own fields changed


def over(making, s):
    with patch.object(making, "_library_again", lambda: None):          # the Books page written again: page/books-making.mjs
        making._end_making(s)


def files(d):
    return sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file())


def shelf(t, *books):
    into = t.tmp / "shelf"
    for path, lang, more in books:
        put(into / path, "book.json", {"slug": path.split("/")[1], "language": lang, "title": path, "title_latin": path})
        put(into / path, "main.tex", "\\end{document}\n")
        for name, text in more.items():
            put(into / path, name, text)
    return into


def chapters(d, *inputs):
    put(d, "main.tex", read(d, "main.tex").replace("\\end{document}", "\n".join(inputs) + "\n\\end{document}"))


# ---------------------------------------------------------------- the folder
@test("the folder")
def _(t):
    import books
    import making
    d = made(t)
    t.eq([f for f in files(d) if not f.startswith((".claude/", ".agents/"))],
         ["AGENTS.md", "ASKS.md", "CLAUDE.md", "NOTES.md", "book.json", "main.tex", "making.json", "original/Il-Gatto.txt", "original/parts.json"], "it has what an agent starts from")
    t.eq([(d / n).is_dir() for n in ("source/paras", "annot")], [True, True], "and the two folders it fills")
    t.eq((d / "original/Il-Gatto.txt").read_bytes(), TEXT, "the original as it was given")
    t.eq((d.parent.name, d.name), ("italian", "il-gatto"), "on its language's shelf, named from its title")
    meta = json.loads(read(d, "book.json"))
    t.eq((meta["language"], meta["gloss"], meta["source_pdf"], "source_pages" in meta), ("it", "en", "original/Il-Gatto.txt", False), "its facts, with no page range for a text")
    t.eq(read(d, "ASKS.md"), "", "nothing is asked yet")
    doc = record(d)
    t.eq((doc["state"], doc["stage"], doc["parseh"]), ("making", "folder", making.version.VERSION), "the record says a folder was made, and by which Parseh")
    t.eq([making._epoch(doc[k]) is None for k in ("started", "updated")], [False, False], "and when")
    b = books.all_books(str(d.parents[1]))
    t.eq([(x.language, x.title_latin) for x in b], [("it", "Il gatto")], "the book is on the shelf at once")
    t.eq(os.listdir(d.parent), ["il-gatto"], "with nothing left beside it")
    tex = read(made(t, {"title_latin_upper": "IL GATTO"}), "main.tex")
    t.lacks(tex, "{{", "nothing of the skeleton is left to fill in")
    for line in (r"\newcommand{\BookLang}{it}", r"\newcommand{\BookGloss}{en}", r"\newcommand{\BookTitleLatin}{IL GATTO}", r"\newcommand{\FrankLib}{../../../lib}"):
        t.has(tex, line, "the skeleton has " + line)
    t.eq([x for x in tex.split("\n") if x.startswith("\\input{ch")], [], "and no chapter")


@test("the folder from a PDF")
def _(t):
    d = made(t, original={"name": "book.pdf", "data": PDF})
    meta = json.loads(read(d, "book.json"))
    t.eq((meta["source_pdf"], meta["source_pages"]), ("original/book.pdf", [1, 3]), "keeps the pages the person said")
    t.has(read(d, "NOTES.md"), "pages 1-3", "in the journal too")
    (t.tmp / "sent").write_bytes(PDF)
    d = made(t, original={"name": "big.pdf", "path": str(t.tmp / "sent")})
    t.eq(((d / "original/big.pdf").read_bytes(), (t.tmp / "sent").exists()), (PDF, True), "a big one is copied from where it was received")


@test("a folder that is refused")
def _(t):
    import making
    into = t.tmp / "shelf"
    into.mkdir()
    pdf = {"name": "b.pdf", "data": PDF}
    for fields, original, said in (({"lang": "klingon"}, None, "klingon"), ({"gloss": "klingon"}, None, "klingon"), ({"title": ""}, None, "needs a title"),
                                   ({"title": "50% off"}, None, "the title cannot hold the character %"),
                                   ({"author_latin": "A\\B"}, None, "the transliterated author cannot hold a backslash"),
                                   ({"title": "کتاب", "title_latin": "", "slug": ""}, None, "no directory name"),
                                   ({}, {"name": "b.docx", "data": b"PK\x03\x04 x"}, "PDF with a text layer"), ({}, {"name": "b.pdf", "data": b"no"}, "does not look like a PDF"),
                                   ({}, {"name": "b.epub", "data": b"no"}, "does not look like an epub"), ({}, {"name": "b.txt", "data": b"x\x00\x01"}, "does not look like a text file"),
                                   ({}, {"name": "b.txt", "data": b""}, "is empty"), ({"pages": "9-2"}, pdf, "first not after the last"), ({"pages": "nine"}, pdf, "13-21")):
        t.has(no(made, t, fields, original, into=into), said, "refused in words: " + said)
    t.has(no(made, t, options={"reference": "italian/nothing"}, into=into), "there is no book called", "refused in words: a book to learn from that is not there")
    t.eq(os.listdir(into), [], "and nothing of any of them is left")
    d = made(t, into=into)
    put(d, "NOTES.md", "mine")
    t.has(no(made, t, into=into), "a book is already at books/italian/il-gatto/", "a name that is taken is refused")
    t.eq((read(d, "NOTES.md"), os.listdir(d.parent)), ("mine", ["il-gatto"]), "and the book there is as it was")
    for given, want in (("../../etc/passwd.txt", "passwd.txt"), ("C:\\Users\\me\\Il Gatto.PDF", "Il-Gatto.pdf"), ("کتاب.txt", "original.txt"), (".hidden.txt", "hidden.txt")):
        t.eq(making._original_name(given), want, "the original's name cannot climb or hide: " + given)


# ---------------------------------------------------------------- what the agent may look at
@test("the books shown to the agent")
def _(t):
    import making
    it = {"making.json": '{"state": "making"}'}
    into = shelf(t, ("italian/done-it", "it", {}), ("italian/half-it", "it", it), ("italian/closed-it", "it", {"making.json": '{"state": "finished"}'}), ("persian/farsi", "fa", {}),
                 (".trash/old-it", "it", {}), ("italian/a/b", "it", {}))
    text = read(made(t, {"slug": "one"}, into=into), "AGENTS.md")
    t.eq([n for n in ("done-it", "farsi", "learn the method from") if n in text], [], "none, unless the person says so")
    text = read(made(t, {"slug": "two"}, options={"reference": "persian/farsi"}, into=into), "AGENTS.md")
    t.has(text, str(into / "persian/farsi"), "the one to learn from is named where it lies")
    t.has(text, "read it, change nothing", "to be read only")
    t.eq([p for p in (into / "italian/two").rglob("*farsi*")], [], "and nothing of it is copied")
    text = read(made(t, {"slug": "three"}, options={"examples": True}, into=into), "AGENTS.md")
    t.eq([n for n in ("done-it", "closed-it", "half-it", "farsi", "old-it") if n in text], ["done-it", "closed-it"], "as examples: this language's finished books, and no other")
    t.has(text, "as examples only", "which they are told are examples only")
    (t.tmp / "outside").mkdir()
    put(t.tmp / "outside", "book.json", {"slug": "outside", "language": "it", "title": "x"})
    for bad in ("../outside", "italian/../../outside", str(t.tmp / "outside"), ".trash/old-it", "italian/a/b"):
        t.has(no(making._shelf_book, bad, str(into)), re.compile("is not a book on the shelf|no book called"), "a book outside the shelf, in its trash or deeper is refused: " + bad.replace(str(t.tmp), ""))


# ---------------------------------------------------------------- the instructions
def told(code, **more):
    import making
    return making.instructions_for(dict(FIELDS, lang=code, gloss="fr" if code != "fr" else "en", original="libro.txt", **more), None)


@test("the instructions of every language")
def _(t):
    import books
    import languages
    import making
    import runtime
    rule = "A chunk's `en` renders that chunk's own words and only those."
    python = runtime.find_env()[1] or sys.executable
    for code in languages.CODES:
        L, G = languages.get(code), languages.gloss_or_default("fr" if code != "fr" else "en")
        d = made(t, {"lang": code, "gloss": G.code, "title": "کتاب", "title_latin": "Ketab"})
        text = read(d, "AGENTS.md")
        t.eq([n for n in (L.name, G.name, python, making.LIB, str(d), "Write only inside this folder", "Never run the full build", "ASKS.md", "NOTES.md", "making.json", "docs/lang/%s.md" % code,
                          "original/Il-Gatto.txt", "frankdraft.pdf", "**The batch recipe**", "**The errors no tool finds**", "**How to check**", "Step 0", "The transliteration is written in") if n not in text], [],
             code + ": they say what the agent needs")
        t.eq([n for n in ("{{", "](", "conda activate", "conda env create", "others/", "PROMPT.md", "cp -r") if n in text and (n != "](" or re.search(r"\]\([a-z-]+\.md\)", text))], [],
             code + ": nothing is left to fill in, to look up or for the person to type")
        t.eq(("**The short vowels are written**" in text, "short vowels are" in text), (bool(L.strip_range),) * 2, code + ": the short vowels, where the language has them, and no word of them elsewhere")
        t.eq(("fill_words.py --lang %s --json" % code in text, "`## Words`" in text, "fill_words" in text), (bool(L.words),) * 3, code + ": the words of a chunk, where the language divides them, and no word of them elsewhere")
        t.eq([b.language for b in books.all_books(str(d.parents[1]))], [code], code + ": it is on the shelf as a book in it")
        t.eq(text.count(rule), 1, code + ": the rule on the meaning, once")
        t.eq((d.parent.name, made(t, {"lang": code}).name), (L.folder, "il-gatto"), code + ": the folder is on its shelf")


@test("the instructions: what the page shows is what the folder gets")
def _(t):
    import making
    into = t.tmp / "shelf"
    into.mkdir()
    asked = making.instructions_for(dict(FIELDS, original="Il Gatto.txt"), None, into=str(into))
    d = made(t, {"title_latin_upper": ""}, into=into)
    t.eq(read(d, "AGENTS.md"), asked, "the same text")
    t.eq((read(d, "CLAUDE.md").strip().count("\n"), "AGENTS.md" in read(d, "CLAUDE.md")), (0, True), "CLAUDE.md is one line that sends there")
    half = making.instructions_for({"lang": "fa", "gloss": "en"})
    t.ok("Persian" in half and "{{" not in half, "and it can be shown while the form is half filled")
    text = making.method_template()
    for lesson in ("A PDF with no text layer is a scan", "Never merge or split a source paragraph silently", "Where are you?", "Introduced so far", "chosen, not confirmed", "is not zero things to check",
                   "A word dropped at a chunk seam", "Two fields agreeing on the wrong reading", "The book disagreeing with itself", "one sceptic a batch", "cost three times as much for the same findings", "read the whole book against itself once"):
        t.ok(lesson in asked and lesson in text, "the lesson is in: " + lesson)


@test("the instructions: a book's own short vowels and scheme")
def _(t):
    import making
    d = made(t, {"lang": "fa", "translit": "ipa"}, options={"marks": "nomarks"})
    text = read(d, "AGENTS.md")
    t.has(text, "**The short vowels are left alone**", "left alone when the person says so")
    t.lacks(text, "**The short vowels are written**", "and not both")
    t.has(text, "is written in IPA", "in the scheme that was chosen")
    t.has(text.split("\n")[0], "· IPA · no marks", "the first line says so")
    seen = making.describe(str(d))["instructions"]
    t.eq((seen["marks"], seen["translit"]), ("nomarks", "ipa"), "the panel knows how they were written")
    seen = making.describe(str(made(t)))["instructions"]
    t.eq((seen["marks"], seen["translit"]), ("", ""), "and says nothing for a language with neither choice made")


@test("the method is written once")
def _(t):
    import languages
    import making
    import promptkit
    folder = ROOT / "docs/book-method"
    t.eq((Path(promptkit.TEMPLATES["book-new"]).read_text(encoding="utf-8")), making.method_template(), "docs/new-book-prompt.md is what its parts make (python3 lib/making.py template)")
    names = [making.METHOD_ENTRY] + list(making.METHOD_ORDER)
    t.eq((sorted(p.stem for p in folder.iterdir()), [n for n, _x in making.method_parts()]), (sorted(names), names), "every part of docs/book-method/ is used")
    parts, titles, linked = dict(making.method_parts()), {}, []
    for name, text in parts.items():
        titles[name] = re.match("# (.+)" if name == making.METHOD_ENTRY else "## (.+)", text).group(1)
    for name, text in parts.items():
        for m in making.METHOD_LINK.finditer(text):
            linked.append((name, m.group(2), m.group(1) == titles.get(m.group(2))))
    t.eq(sorted({(a, c) for a, _b, c in linked}), [(making.METHOD_ENTRY, True)], "only the first part sends to the others, by their titles")
    t.eq({b for _a, b, _c in linked}, set(making.METHOD_ORDER), "and to every one")
    for code in languages.CODES:
        facts = making.facts_for(making._identity(dict(FIELDS, lang=code, original="l.txt"), need=False), "l.txt", None, {}, str(t.tmp / "b/libro"), str(t.tmp))
        joined = " ".join("\n\n".join(making.METHOD_LINK.sub(lambda m: "**%s**" % m.group(1), x) for _n, x in making.resolved_parts(facts, {})).split())
        t.eq(joined == " ".join(making.instructions_text(facts, {}).split("\n\n", 1)[1].split()), True, code + ": the skill's parts say what the instructions say")


def own_prompts(t):
    import prompts
    prompts.STORE = str(t.tmp / "config/prompts.json")
    return lambda kind, text, name, **more: prompts.save(dict({"surface": "book-new", "name": name, "kind": kind, "text": text}, **more))["id"]


@test("the instructions: a prompt of the person's own")
def _(t):
    import prompts
    save = own_prompts(t)
    after, instead = save("added", "Never gloss the names of people.", "mine after"), save("replace", "Make {{TITLE_LATIN}} in {{LANG_NAME}}. Nothing else.", "mine instead")
    d = made(t, options={"prompt": after})
    text = read(d, "AGENTS.md")
    t.ok(text.split("\n")[0].endswith("· custom: mine after") and "Write only inside this folder" in text and text.rstrip().endswith("Never gloss the names of people."), "added, it comes after Parseh's", text[:200])
    text = read(made(t, options={"prompt": instead}), "AGENTS.md")
    t.eq((text.split("\n")[0].endswith("· custom: mine instead"), text.split("\n", 1)[1].strip()), (True, "Make Il gatto in Italian. Nothing else."), "in place of Parseh's, it is alone")
    into = t.tmp / "empty"
    into.mkdir()
    for bad in ("p-nothing", save("added", "x", "for ask", surface="ask")):
        t.ok(no(made, t, options={"prompt": bad}, into=into) and not os.listdir(into), "one that is gone, or for another place, makes no folder")
    import making
    save("added", "Second words.", "mine after", id=after)
    making.rewrite_instructions(str(d))
    t.ok(read(d, "AGENTS.md").rstrip().endswith("Second words."), "written again, they take the prompt as it is now")
    prompts.delete(after)
    said = making.rewrite_instructions(str(d))
    t.has(" ".join(said["notes"]), "cannot be used now", "a prompt gone since is said")
    text = read(d, "AGENTS.md")
    t.ok("custom:" not in text.split("\n")[0] and "Write only inside this folder" in text, "and Parseh's are written alone")


@test("the instructions written again")
def _(t):
    import making
    into = shelf(t, ("persian/farsi", "fa", {}), ("persian/other", "fa", {}))
    d = made(t, {"lang": "fa", "translit": "ipa"}, options={"reference": "persian/farsi", "examples": True, "marks": "nomarks"}, into=into)
    first = read(d, "AGENTS.md")
    for name, text in (("NOTES.md", "journal"), ("ASKS.md", "## an ask\n"), ("annot/ch1_p00.json", "{}"), ("scratch/sweep.py", "print(1)"), ("AGENTS.md", "old"), ("CLAUDE.md", "old")):
        put(d, name, text)
    writes(d, stage="batch", batches={"done": 2, "of": 5})
    before = {n: (d / n).read_bytes() for n in files(d)}
    said = making.rewrite_instructions(str(d))
    t.eq(read(d, "AGENTS.md"), first, "they are what the folder was made with: the book to learn from, the examples, the vowels, the scheme")
    t.eq(read(d, "CLAUDE.md"), making.CLAUDE_LINE, "and the line that sends there")
    t.eq([n for n in files(d) if before.get(n) != (d / n).read_bytes() and not n.startswith(SKILLS)], ["AGENTS.md", "CLAUDE.md"], "nothing else is touched")
    t.has(said["said"], "tell it to read AGENTS.md again", "the person is told to tell the agent")
    shutil.rmtree(into / "persian/farsi")
    said = making.rewrite_instructions(str(d))
    t.has(" ".join(said["notes"]), "not on the shelf any more", "a book to learn from that is gone is said")
    t.lacks(read(d, "AGENTS.md"), "learn the method from", "and left out")
    doc = record(d)
    doc.pop("instructions")
    put(d, "making.json", doc)
    making.rewrite_instructions(str(d))
    t.has(read(d, "AGENTS.md").split("\n")[0], "→", "a folder of before the choices were kept gets the usual ones")
    t.eq(record(d), doc, "and its record is left as it is")
    writes(d, state="finished")
    t.has(no(making.rewrite_instructions, str(d)), "is finished", "refused for a finished book")
    (d / "making.json").unlink()
    t.has(no(making.rewrite_instructions, str(d)), "not made by an agent", "and for one no agent makes")


@test("the skill in the folder")
def _(t):
    import making
    d = made(t)
    for home in SKILLS:
        names = [n[len(home):] for n in files(d) if n.startswith(home)]
        t.ok(read(d, home + "SKILL.md").startswith("---\nname: parseh-book\n") and len([n for n in names if n.startswith("references/")]) >= 8, home + " holds the skill and its references", names)
        t.eq([n for n in names if n.startswith("references/lang/")], ["references/lang/it.md"], home + ": of the languages, the book's own")
    put(d, ".claude/skills/mine/SKILL.md", "mine")
    put(d, SKILLS[0] + "stale.md", "old")
    making.rewrite_instructions(str(d))
    t.eq((read(d, ".claude/skills/mine/SKILL.md"), (d / SKILLS[0] / "stale.md").exists()), ("mine", False), "written again, it is replaced whole and a skill of the person's own stays")
    facts = making.form_facts(FIELDS, {})
    text = making.instructions_text(facts, {})
    got = making.skill_request_for(facts, {}, len(text))
    t.ok(got["available"] and got["text"].startswith("Parseh request · parseh-book · ") and "it → en" in got["text"].split("\n")[0], "the page can ask an agent for it by a request", got["text"][:90])
    t.eq(got["prompt_chars"], len(text), "which says how long a text it stands for")

    def with_files(files):
        return patch.dict(sys.modules, {"skills": types.SimpleNamespace(build_for_book=lambda *a, **k: types.SimpleNamespace(files=files))})
    into = t.tmp / "empty"
    into.mkdir()
    for bad in ("../x.md", "/etc/x.md", "a/../../x.md", "a\\b.md"):
        with with_files({"SKILL.md": "x", bad: "y"}):
            t.ok("outside the skill's folder" in no(made, t, into=into) and not os.listdir(into), "a file that would land outside its folder makes no folder: " + bad)

    def fails(*_a, **_k):
        raise KeyError("references")
    with patch.dict(sys.modules, {"skills": types.SimpleNamespace(build_for_book=fails)}):
        t.ok("the project skill could not be made" in no(made, t, into=into) and not os.listdir(into), "a skill that cannot be made is said, and makes no folder")
    with patch.dict(sys.modules, {"skills": None}):
        d = made(t, into=into)
        t.eq(([n for n in files(d) if n.startswith((".claude", ".agents"))], (d / "AGENTS.md").is_file(), making.skill_request_for(facts, {}, 9)), ([], True, None), "with no skills at all the folder has the instructions, and none is asked for")


# ---------------------------------------------------------------- the record
@test("the record: where the making stands, in words")
def _(t):
    import making
    for doc, want in (({}, "not started yet"), ({"stage": "source"}, "source recovered"), ({"stage": "chapters"}, "chapter table"), ({"stage": "batch", "batches": {"done": 1, "of": 6}}, "batch 2 of 6"),
                      ({"stage": "batch", "batches": {"done": 0, "of": 0}}, "batch 1"), ({"stage": "batch", "batches": {"done": 6, "of": 6}}, "all batches in"), ({"stage": "done"}, "all batches in"),
                      ({"stage": "waiting"}, "waiting for the next part"), ({"state": "finished", "stage": "batch"}, "finished"), ({"stage": "the agent's own"}, "the agent's own")):
        t.eq(making.stage_words(doc), want, "%s: %s" % (json.dumps(doc), want))


@test("the record: whatever the agent wrote")
def _(t):
    import making
    d = made(t)
    s = str(d)
    for doc in ({"stage": None, "batches": "many", "chapters": "one", "checks": [1, 2], "on": 7}, {"batches": {"done": "x", "of": -3}, "chapters": [None, "a", {"chapter": "x"}, 3]},
                {"updated": "yesterday", "started": [1], "parseh": {"a": 1}}, {"sources": "every part", "parts": 3}):
        put(d, "making.json", doc)
        got = making.describe(s)
        t.ok(got["ok"] and got["making"] and json.dumps(got), "read all the same: " + json.dumps(doc))
    for raw in ('{"state": "maki', "", "[1, 2]", "null", "not json"):
        put(d, "making.json", raw)
        got = making.describe(s)
        t.eq((making.state(s), got["making"], bool(got["broken"])), ("making", True, True), "half written, the book is still the agent's: %r" % raw)
    put(d, "making.json", {"stage": "done"})
    t.eq(making.state(s), "making", "an agent's word that it is done does not finish the book")
    put(d, "making.json", {"state": "finished", "finished": "2026-09-29T14:20:01Z"})
    t.eq((making.state(s), making.describe(s)["making"]), ("finished", False), "Parseh's does")
    (d / "making.json").unlink()
    t.eq((making.state(s), making.is_making(s), making.describe(s)["making"]), ("none", False, False), "with no record it is an ordinary book")


@test("the record: the chapters still to come, and a reader left behind")
def _(t):
    import making
    d = made(t)
    s = str(d)
    writes(d, stage="batch", chapters=[{"chapter": n, "paragraphs": 4} for n in range(1, 7)])
    for name in ("ch1", "ch1b", "ch2", "ch3", "ch5", "preamble"):
        put(d, name + ".tex", "% x\n")
    chapters(d, "\\input{ch1.tex}", "\\input{ch1b}", "\\input{ch2.tex}", "% \\input{ch3.tex}", "\\input{ch4.tex}", "   %\\input{ch5.tex}", "\\input{preamble}")
    got = making.describe(s)
    t.eq((got["present"], got["to_come"]), ([1, 2], [3, 4, 5, 6]), "a chapter is in when the book reads it and its file is there")
    t.eq(making.chapter_inputs(s), ["ch1", "ch1b", "ch2"], "by its files, in their order")
    age = lambda name, n: os.utime(d / name, (1e9 - n, 1e9 - n))
    for p in d.glob("*.tex"):
        age(p.name, 100)
    t.eq(making.describe(s)["stale"], True, "with no reader, what is written is not on the page")
    put(d, "reader/index.html", "<html></html>")
    for reader, batch, want in ((50, 100, False), (50, 10, True), (5, 10, False)):
        age("reader/index.html", reader)
        age("ch1.tex", batch)
        t.eq(making.describe(s)["stale"], want, "a reader of %d s ago and a batch of %d s ago: %s" % (reader, batch, "behind" if want else "current"))


@test("the record: its time, its Parseh, the end of the notes")
def _(t):
    import making
    d = made(t)
    s, at = str(d), float(calendar.timegm((2026, 9, 29, 14, 20, 1)))
    t.eq(making.describe(s)["updated_by_parseh"], False, "made by this Parseh, nothing is said")
    writes(d, parseh="a0.1.0", updated="2026-09-29T14:20:01Z")
    got = making.describe(s)
    t.eq((got["updated_by_parseh"], got["parseh"], got["parseh_now"]), (True, "a0.1.0", making.version.VERSION), "Parseh updated during the making is known, with both versions")
    t.eq(got["updated"], at, "the time is the agent's")
    doc = record(d)
    doc.pop("updated")
    put(d, "making.json", doc)
    os.utime(d / "making.json", (at + 60, at + 60))
    t.eq(making.describe(s)["updated"], at + 60, "or the file's own, where the agent wrote none")
    for text, want in (("2026-09-29T16:20:01+02:00", at), ("2026-09-29 12:20", at - 7201), (int(at), at), ("yesterday", None), (True, None)):
        t.eq(making._epoch(text), want, "a time as an agent may write it: %r" % text)
    put(d, "NOTES.md", "".join("line %04d of the journal\n" % n for n in range(400)))
    tail = making.describe(s)["notes"]
    t.ok(len(tail) <= making.NOTES_TAIL and tail.startswith("line ") and tail.endswith("line 0399 of the journal"), "the end of the notes, from the start of a line", tail[:40])


# ---------------------------------------------------------------- the asks
@test("an ask")
def _(t):
    import making
    d = made(t)
    s = str(d)
    t.has(no(making.ask, s, "  \n "), "nothing in the box", "an empty one is refused")
    t.eq(read(d, "ASKS.md"), "", "and not written")
    t.eq(making.ask(s, "Keep the vocabulary lines short.")["count"], 1, "one is counted")
    t.eq(bool(re.fullmatch(r"## \d{4}-\d\d-\d\d \d\d:\d\d — what to change from now on\n\nKeep the vocabulary lines short\.\n", read(d, "ASKS.md"))), True, "it is one dated entry")
    making.ask(s, "This is too free.\nMake it literal.", {"address": "chapter 1, chunk 4", "text": "il gatto\ndorme"})
    t.has(read(d, "ASKS.md"), "\n\n", "entries are kept apart")
    t.has(read(d, "ASKS.md"), "— about a chunk\n\nchapter 1, chunk 4:\n> il gatto dorme\n\nThis is too free.\nMake it literal.\n", "about a chunk, it carries its address and its words")
    making.ask(s, "ok\x00\x07\x1b[31m red\r\nnext")
    t.has(read(d, "ASKS.md"), "ok[31m red\nnext", "characters nobody can see are left out")
    t.eq((making.describe(s)["asks"]["count"], "red" in making.describe(s)["asks"]["last"]), (3, True), "the panel counts them and knows the last")
    over(making, s)
    t.has(no(making.ask, s, "late"), "this book is finished", "refused for a finished book")
    (d / "making.json").unlink()
    t.has(no(making.ask, s, "x"), "not made by an agent", "and where there is no agent")


def together(n, fn):
    ts = [threading.Thread(target=fn, args=(k,)) for k in range(n)]
    [x.start() for x in ts]
    [x.join() for x in ts]


@test("two devices at once")
def _(t):
    import making
    d = made(t)
    together(12, lambda k: making.ask(str(d), "line %02d" % k + "x" * 500))
    t.eq(sorted(re.findall(r"now on\n\nline (\d\d)x{500}\n", read(d, "ASKS.md"))), ["%02d" % k for k in range(12)], "every ask is whole")
    put(d, "ASKS.md", "")
    put(d, "original/part-004-lost.txt", "x")
    together(6, lambda k: making.add_part(str(d), {"text": "again"}))
    t.eq([p["n"] for p in record(d)["parts"]], [1, 5, 6, 7, 8, 9, 10], "every part has a number of its own, past a file the list had lost")


# ---------------------------------------------------------------- the text in parts
@test("a part of the text")
def _(t):
    import making
    d = made(t)
    s = str(d)
    t.eq([(p["n"], p["file"], p["chapter"], p["bytes"]) for p in record(d)["parts"]], [(1, "original/Il-Gatto.txt", "new", len(TEXT))], "the original is the first")
    t.eq((record(d)["more_coming"], record(made(t, options={"more_coming": False}))["more_coming"]), (True, False), "more may come, unless the person said it is all")
    got = making.add_part(s, {"name": "Chapter Two!.txt", "data": TEXT}, {"label": "the second book", "chapter": "last"})
    t.eq((got["n"], got["file"], got["chapter"], got["label"]), (2, "original/part-002-Chapter-Two.txt", "last", "the second book"), "a file is numbered and named")
    t.eq((d / got["file"]).read_bytes(), TEXT, "and kept as it is")
    (t.tmp / "sent").write_bytes(PDF)
    got = making.add_part(s, {"name": "big.pdf", "path": str(t.tmp / "sent")}, {"pages": "2-5"})
    t.eq((got["n"], got["pages"], got["chapter"], (t.tmp / "sent").exists()), (3, [2, 5], "auto", True), "a PDF with its pages, where the agent decides unless told")
    got = making.add_part(s, {"text": "  Il gatto torna.\r\n\r\nE dorme.\x00 "}, {"label": "last page"})
    t.eq((got["file"], read(d, got["file"])), ("original/part-004-last-page.txt", "Il gatto torna.\n\nE dorme."), "pasted words are named from their label")
    t.eq(making.add_part(s, {"text": "x"})["file"], "original/part-005-pasted.txt", "or are pasted")
    t.eq(sorted(os.listdir(d / "original")), ["Il-Gatto.txt", "part-002-Chapter-Two.txt", "part-003-big.pdf", "part-004-last-page.txt", "part-005-pasted.txt", "parts.json"], "nothing else is left there")
    t.has(read(d, "ASKS.md"), re.compile(r"a part was added[\s\S]*original/part-002-Chapter-Two\.txt"), "the agent is told in the file it reads")
    t.eq(making.describe(s)["asks"]["count"], 0, "which is no ask of the person's")


@test("a part that is refused")
def _(t):
    import making
    d = made(t)
    s = str(d)
    state = lambda: (sorted(os.listdir(d / "original")), record(d)["parts"], read(d, "ASKS.md"))
    before = state()
    for source, options, said in (({"name": "a.txt", "data": b""}, None, "the original is empty"), ({"name": "a.pdf", "data": TEXT}, None, "does not look like a PDF"), ({"name": "a.epub", "data": b"no"}, None, "does not look like an epub"),
                                  ({"name": "a.docx", "data": TEXT}, None, "has to be a PDF with a text layer"), ({"name": "a.txt", "data": b"x\x00y"}, None, "does not look like a text file"),
                                  ({"name": "a.pdf", "data": PDF}, {"pages": "9-2"}, "the first not after the last"), ({"text": "   "}, None, "the text is empty"), ({"text": "x"}, {"chapter": "middle"}, "no such place for a part"),
                                  ({"text": "x"}, {"join": "line"}, "joined to the paragraph before"), ({"text": "x"}, {"chapter": "new", "join": "paragraph"}, "cannot start a new chapter")):
        t.has(no(making.add_part, s, source, options), said, "refused in words: " + said)
    with patch.object(making.os, "replace", side_effect=OSError(28, "No space left on device")):
        t.has(no(making.add_part, s, {"name": "a.txt", "data": TEXT}), "nothing was changed", "a disk that is full is said")
    t.eq(state(), before, "and the folder is as it was")
    over(making, s)
    t.has(no(making.add_part, s, {"text": "x"}), "reopen the making", "a finished book takes none")
    t.has(no(making.set_more_coming, s, False), "reopen the making first", "nor word that more is coming")
    (d / "making.json").unlink()
    t.has(no(making.add_part, s, {"text": "x"}), "not made by an agent", "nor does one no agent makes")


@test("the list of the parts is Parseh's")
def _(t):
    import making
    d = made(t)
    s, old = str(d), record(d)
    making.add_part(s, {"text": "due"}, {"label": "two"})
    making.set_more_coming(s, False)
    put(d, "making.json", dict(old, stage="batch"))                   # the agent, from what it had read before
    t.eq([p["n"] for p in making.describe(s)["parts"]], [1, 2], "an agent that writes over it loses no part")
    t.eq((record(d)["more_coming"], record(d)["stage"], len(record(d)["parts"])), (False, "batch", 2), "Parseh's fields are put back in the file, and the agent's stay")
    put(d, "making.json", '{"stage": "ba')
    making.describe(s)
    t.eq(read(d, "making.json"), '{"stage": "ba', "a file the agent is half way through is left alone")
    put(d, "making.json", dict(old, sources={"done": [1, 2], "of": 3, "decided": {"2": "a new chapter"}}, chapters=[{"chapter": 1, "part": 1}, {"chapter": 2, "part": 2}, {"chapter": 3, "part": 3}]))
    making.add_part(s, {"text": "tre"}, {"chapter": "last", "join": "paragraph"})
    for n in "12":
        put(d, "ch%s.tex" % n, "% x\n")
    chapters(d, "\\input{ch1.tex}", "\\input{ch2.tex}")
    parts = making.describe(s)["parts"]
    t.eq([(p["state"], p.get("decided") or "", p["join"]) for p in parts], [("worked", "", ""), ("worked", "a new chapter", ""), ("added", "", "paragraph")], "where each stands: in the book, or not taken yet")
    writes(d, sources={"done": [1, 2, 3]}, chapters=[])
    t.eq([p["state"] for p in making.describe(s)["parts"]], ["recovered"] * 3, "or taken and not in the book yet")
    writes(d, sources="every part", chapters=None)
    t.eq([p["state"] for p in making.describe(s)["parts"]], ["added"] * 3, "an agent's wrong word is no word")
    asks = read(d, "ASKS.md")
    making.set_more_coming(s, False)
    t.eq(read(d, "ASKS.md"), asks, "what is said twice is told once")
    making.set_more_coming(s, True)
    t.has(read(d, "ASKS.md"), re.compile(r"this is all the text[\s\S]*more text is coming"), "and taking it back is told")


@test("a book made before there were parts")
def _(t):
    import making
    d = made(t)
    doc = record(d)
    doc.pop("parts"), doc.pop("more_coming")
    put(d, "making.json", doc)
    (d / "original/parts.json").unlink()
    t.eq(making.describe(str(d))["parts"], [], "has none to list")
    t.eq([x.split(":")[0] for x in making.finish_blockers(str(d))], ["the agent has not said it is done"], "and finish waits for none")
    making.add_part(str(d), {"text": "x"})
    t.eq([(p["n"], p["file"]) for p in record(d)["parts"]], [(1, "original/Il-Gatto.txt"), (2, "original/part-002-pasted.txt")], "until one is added: then its original is the first")


@test("a sent file as text")
def _(t):
    import making
    t.eq(making.recovered_text({"name": "a.txt", "data": b"Il gatto\ndorme.\n\nIl cane corre.\n"}, "it"), "Il gatto dorme.\n\nIl cane corre.", "its paragraphs, a blank line between")
    (t.tmp / "x.zip").write_bytes(b"Uno.\nDue.\n")
    t.eq(making.recovered_text({"name": "b.txt", "path": str(t.tmp / "x.zip")}, "it"), "Uno.\n\nDue.", "read as what it is named, wherever it was received")
    t.has(no(making.recovered_text, {"name": "a.txt", "data": b""}, "it"), "the original is empty", "an empty one is refused")
    t.has(no(making.recovered_text, {"name": "a.pdf", "data": b"%PDF-1.4\nno\n"}, "it"), "PDF could not be read", "and one that cannot be read")
    import sourcetext
    asked = []
    with patch.object(sourcetext, "recover", lambda path, lang, pages=None, kind=None: asked.append((lang, pages and list(pages), kind)) or ["Uno.", "Due."]):
        for name, data in (("a.pdf", PDF), ("a.txt", TEXT)):
            t.eq(making.recovered_text({"name": name, "data": data}, "it", "2-3"), "Uno.\n\nDue.", "read: " + name)
    t.eq(asked, [("it", [2, 3], "pdf"), ("it", None, "txt")], "of a PDF, the pages that were asked for alone")


# ---------------------------------------------------------------- the draft
@test("the draft of these chapters")
def _(t):
    import bookbuild
    import making
    d = made(t)
    s = str(d)
    with patch.object(bookbuild, "_sh", lambda: True), patch.object(bookbuild, "ROOT", str(d.parents[2])):
        t.has(no(bookbuild.start, s, "draft", chapters=[]), "no chapter in the book yet", "with no chapter there is none to make")
        t.has(making.draft_state(s)["why"], "no chapter", "and the panel says so")
        for n in ("ch1", "ch1b"):
            put(d, n + ".tex", "% x\n")
        chapters(d, "\\input{ch1.tex}", "\\input{ch1b.tex}")
        got = making.draft_state(s)
        t.eq((got["can"], got["chapters"], got["pdf"]), (True, ["ch1", "ch1b"], ""), "it is of the chapters there are")
        t.eq(bookbuild.command(s, "draft", got["chapters"])[2:], [bookbuild.book_arg(s), "--draft", "ch1", "ch1b"], "and only of those")
        put(d, "frankdraft.pdf", "%PDF")
        os.utime(d / "frankdraft.pdf", (1000, 1000))
        t.eq(making.draft_state(s)["pdf_old"], True, "older than the last batch, it is said to be")
        os.utime(d / "frankdraft.pdf")
        t.eq(making.draft_state(s)["pdf_old"], False, "made after it, it is not")
    with patch.object(bookbuild, "_sh", lambda: False):
        ok, why = bookbuild.available("draft")
        t.eq((ok, making.draft_state(s)["can"], bookbuild.available("html")), (False, False, (True, "")), "with no shell there is none, and the reader is still built")
        t.has(why, "The reader is available", "which is said")
        t.has(no(bookbuild.start, s, "draft", chapters=["ch1"]), "not available on this computer", "and it is refused")


# ---------------------------------------------------------------- finish
OK = "\nitalian/il-gatto [Italian]: 2 paragraphs built, 2 reproduce their source exactly, 0 mismatched, 0 without a source\n"


def finish(t, d, check, build, tex=True):
    """The job when it is over, and what was run: the check and the build say what they are told to."""
    import making
    ran = []

    def runner(cmd, say):
        ran.append([str(c) for c in cmd])
        code, text = check if cmd[1].endswith("verify_book.py") else build
        [say(x) for x in text.splitlines()]
        return code
    real = shutil.which
    with patch.object(shutil, "which", lambda n, *a, **k: (("/usr/bin/lualatex" if tex else None) if n == "lualatex" else real(n, *a, **k))), patch.object(making, "_library_again", lambda: ran.append(["library"])):
        making.finish_start(str(d), runner=runner, wait=0.01)
        t.clock.move(5)
        t.clock.rest()
    return making.finish_status(str(d)), ran


@test("finish: both clean")
def _(t):
    import making
    d = made(t)
    job, ran = finish(t, d, (0, OK), (0, "pdf"))
    t.eq([s["state"] for s in job["steps"]], ["done", "done"], "both are ticked")
    t.eq((job["state"], job["ok"], [s["said"] for s in job["steps"]]), ("done", True, ["every paragraph reproduces its source (2 paragraphs)", "the PDF and the reader were built"]), "the check, then the build, each says what it found")
    t.eq((ran[0][2:], ran[-1]), (["--book", str(d)], ["library"]), "the check comes first, and the library page last")
    t.eq((making.state(str(d)), bool(record(d)["finished"])), ("finished", True), "the making is over")
    t.has(read(d, "ASKS.md"), "— finished\n\nThe person finished this book from Parseh. Stop:", "and an agent still at work is told")
    t.has(no(making.finish_start, str(d)), "finished already", "it is not finished twice")
    (d / "making.json").unlink()
    t.has(no(making.finish_start, str(d)), "not being made", "nor is a book no agent makes")
    d = made(t)
    job, ran = finish(t, d, (0, OK), (0, "reader"), tex=False)
    t.eq((job["state"], "the PDF was left, because TeX is not installed" in job["steps"][1]["said"], any("html" in " ".join(c) for c in ran[1:])), ("done", True, True), "with no TeX the reader alone is built, and the PDF said to be left")


@test("finish: what stops it")
def _(t):
    import making
    for name, check, build, step, said, lines in (
            ("a paragraph that is not its source", (1, "  MISMATCH chapter 2 paragraph 3 at char 41 of 120\n     built : x\n     source: y\n  NO SOURCE for chapter 2 paragraph 4 (ch2_p03.txt)\n\n"
              "italian/il-gatto [Italian]: 5 paragraphs built, 3 reproduce their source exactly, 1 mismatched, 1 without a source\n"), (0, ""), 0, "2 paragraphs do not reproduce their source",
             ["chapter 2 paragraph 3 does not reproduce its source (it differs at character 41)", "chapter 2 paragraph 4 has no source file in source/paras/"]),
            ("a book with no chapter", (0, OK.replace("2 ", "0 ")), (0, ""), 0, "no chapter in the book yet", None),
            ("a check that could not run", (2, "Traceback: nothing"), (0, ""), 0, "could not run", None),
            ("a build that fails", (0, OK), (1, "== il-gatto\n   PDF FAILED -- first error from main.log:\n! Undefined control sequence.\nat least one PDF did not build"), 1,
             "the build failed: PDF FAILED: ! Undefined control sequence.", None)):
        d = made(t)
        job, _ran = finish(t, d, check, build)
        t.eq((job["state"], job["ok"], job["steps"][step]["state"]), ("failed", False, "failed"), name + " stops it")
        t.has(job["steps"][step]["said"], said, name + ": it says so")
        if lines:
            t.eq(job["steps"][step]["lines"], lines, name + ": which, and where")
        if not step:
            t.eq(job["steps"][1]["state"], "skipped", name + ": nothing is built after it")
        t.eq((making.state(str(d)), "still being made" in job["said"]), ("making", True), name + ": the making goes on")


@test("finish: pressed twice")
def _(t):
    import making
    d, ran = made(t), []

    def runner(cmd, say):
        ran.append(cmd)
        import time
        time.sleep(3)
        [say(x) for x in OK.splitlines()]
        return 0
    with patch.object(making, "_library_again", lambda: None):
        first = making.finish_start(str(d), runner=runner, wait=0.01)[1]
        second = making.finish_start(str(d), runner=runner, wait=0.01)[1]
        t.clock.move(20)
        t.clock.rest()
    t.eq((first, second, len([c for c in ran if str(c[1]).endswith("verify_book.py")]), making.state(str(d))), (True, False, 1, "finished"), "from two devices, it is one finish")


@test("finish: what it waits for")
def _(t):
    import making
    d = made(t)
    s = str(d)
    writes(d, stage="batch", batches={"done": 3, "of": 12})
    making.add_part(s, {"text": "x"}, {"label": "the last chapters"})
    b = making.finish_blockers(s)
    t.eq(b[:2], ["part 1 has not been taken by the agent yet", "part 2 (the last chapters) has not been taken by the agent yet"], "every part is taken")
    t.has(b[2], 'its record says "batch 4 of 12"', "the agent has said it is done")
    t.eq((making.finish_gate(s)[0], making.finish_gate(s, confirmed=True)[0]), (False, True), "a first press is stopped by it, a second goes through")
    writes(d, sources={"done": [1, 2]})
    t.eq(len(making.finish_blockers(s)), 1, "the parts taken, only the agent is waited for")
    for stage in ("waiting", "done"):
        writes(d, stage=stage)
        t.eq((making.finish_blockers(s), making.describe(s)["blockers"], making.finish_gate(s)[0]), ([], [], True), "an agent whose word is %s is waited for no more, whether or not more text may come" % stage)
    put(d, "making.json", '{"stage": "ba')
    t.eq([("cannot be read just now" in x) for x in making.finish_blockers(s)], [True], "a record that is half written is said, and not guessed at")
    put(d, "making.json", {"state": "finished"})
    t.eq(making.finish_blockers(s), [], "a finished book waits for nothing")
    (d / "making.json").unlink()
    t.eq(making.finish_blockers(s), [], "nor does one no agent makes")


@test("a finished book made again")
def _(t):
    import making
    d = made(t)
    s = str(d)
    t.has(no(making.reopen, s), "not finished", "one that is being made is not reopened")
    writes(d, stage="done", checks={"verify_book": "clean"}, sources={"done": [1], "of": 1})
    put(d, "annot/ch1_p00.json", "{}")
    finish(t, d, (0, OK), (0, ""))
    with patch.object(making, "_library_again", lambda: None):
        making.reopen(s)
    doc = record(d)
    t.eq((making.is_making(s), "finished" in doc, doc["stage"], doc["checks"], doc["sources"], len(doc["parts"]), read(d, "annot/ch1_p00.json")),
         (True, False, "done", {"verify_book": "clean"}, {"done": [1], "of": 1}, 1, "{}"), "it is the agent's again, with all it had recorded")
    t.eq(making.finish_status(s)["state"], "idle", "and the finish that ended it is forgotten, or its page would take it for ended")
    t.has(read(d, "ASKS.md"), re.compile(r"— finished[\s\S]*— reopened[\s\S]*is taken back"), "the agent is told, after the word to stop")
    t.eq(making.add_part(s, {"text": "x"})["n"], 2, "it takes more text")
    (d / "making.json").unlink()
    t.has(no(making.reopen, s), "not made by an agent", "a book no agent made is not reopened")


# ---------------------------------------------------------------- the tools the agent calls, on a book that grows
@test("a book grows batch by batch in every language")
def _(t):
    import inproc
    import languages
    import making
    import scene
    S = scene.LOADED["books-making"]
    tool = lambda name, d: inproc.run_main(str(ROOT / "lib" / name), ["--book", str(d)])
    for code in languages.CODES:
        L = languages.get(code)
        model = str(ROOT / "tests/fixtures/books" / L.folder / ("mini-" + code))
        said = "\n\n".join(x for x, _s in S.agent().model_paragraphs(model, 2)) + "\n"
        d = made(t, {"lang": code, "slug": "x-" + code}, {"name": "o.txt", "data": said.encode()})
        r, v = tool("tex2html.py", d), tool("verify_book.py", d)
        t.eq((r.returncode, "subparagraphs: 0" in r.stdout, v.returncode, "0 paragraphs built" in v.stdout), (0, True, 0, True), code + ": with no chapter it has a reader, and passes the check")
        seen = []
        for _k in range(5):
            S.agent().step(str(d), model)
            seen.append(making.describe(str(d))["words"])
            if _k in (2, 4):
                r = tool("tex2html.py", d)
                t.eq((r.returncode, "subparagraphs: 0" in r.stdout), (0, False), code + ": the reader has what is written after step %d" % (_k + 1))
        t.eq(seen, ["source recovered", "chapter table", "batch 2 of 2", "all batches in", "waiting for the next part"], code + ": the agent's steps are understood")
        t.has(tool("verify_book.py", d).stdout, "2 reproduce their source exactly", code + ": the whole book is its source")


@test("a book being made: its card, and what lies beside it")
def _(t):
    import books
    import inproc
    import make_index
    d = made(t)
    with patch.object(books, "BOOKS_DIR", str(d.parents[1])):
        card = lambda: make_index.card(books.Book(str(d)))
        t.ok('data-making="italian/il-gatto"' in card() and "being made &middot; not started yet" in card(), "the card says it is being made, with no reader yet")
        writes(d, stage="batch", batches={"done": 1, "of": 6})
        t.has(card(), "being made &middot; batch 2 of 6", "and where it stands")
        put(d, "making.json", '{"state": "maki')
        t.has(card(), 'data-making="italian/il-gatto"', "also while the record is half written")
        put(d, "making.json", {"state": "finished"})
        t.lacks(card(), "data-making", "finished, it says nothing of it")
    for name in ("frankdraft.tex", "frankdraft.pdf", "frankdraft.log", "annot/ch1_p00.json"):
        put(d, name, "x")
    t.eq([inproc.run_main(str(ROOT / "lib" / n), ["--book", str(d)]).returncode for n in ("tex2html.py", "verify_book.py")], [0, 0], "what an agent leaves beside the book breaks neither its reader nor its check")
    with patch.object(books, "BOOKS_DIR", str(d.parents[1])):
        r = inproc.run_main(str(ROOT / "lib/books.py"), [])
    t.eq((r.returncode, r.stderr), (0, ""), "nor the list of the shelf")


# ---------------------------------------------------------------- the bundle
OWN = (".claude/settings.json", SKILLS[0] + "SKILL.md", SKILLS[1] + "SKILL.md", "frankdraft.tex", "frankdraft.pdf", "frankdraft.log", "main.pdf", "main.aux", "AGENTS.md", "CLAUDE.md", "ASKS.md", "making.json", "original/parts.json")


def packed(t, **k):
    d = made(t, **k)
    put(d, "annot/ch1_p00.json", '{"ann": 1}')
    for name in OWN[:8]:
        put(d, name, "x")
    return d


def inside(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {n.split("/", 1)[1]: z.read(n) for n in z.namelist() if "/" in n and not n.endswith("/")}, json.loads(z.read("parseh-bundle.json"))


@test("the bundle: what a made book takes with it")
def _(t):
    import bundle
    import making
    d = packed(t)
    making.add_part(str(d), {"name": "x.pdf", "data": PDF}, {"pages": "0-1"})
    making.add_part(str(d), {"text": "Pasted."})
    for mode in bundle.MODES:
        got, man = inside(bundle.pack_book(str(d), audio=mode)[0])
        t.eq([n for n in ("book.json", "main.tex", "NOTES.md", "original/Il-Gatto.txt", "original/part-002-x.pdf", "original/part-003-pasted.txt", "annot/ch1_p00.json") if n not in got], [], mode + ": the original, every part of it and how it was made go with it")
        t.eq([n for n in got if n in OWN or n.endswith(".part")], [], mode + ": what is only the agent's stays")
        t.eq(man["format"], "parseh-bundle/3", mode + ": in the format of now")
    root = t.tmp / "other"
    done = bundle.install(bundle.pack_book(str(d))[0], root=str(root))
    got = root / done["dir"]
    t.eq(((got / "original/Il-Gatto.txt").read_bytes(), (got / "annot/ch1_p00.json").is_file(), making.state(str(got))), (TEXT, True, "none"), "it arrives as an ordinary book, with both")
    data = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(bundle.pack_book(str(d))[0])) as z, zipfile.ZipFile(data, "w") as w:
        for n in z.namelist():
            if "/annot/" not in n and "/original/" not in n:
                w.writestr(n, z.read(n))
    done = bundle.install(data.getvalue(), replace=True, root=str(root))
    t.eq(((got / "annot/ch1_p00.json").is_file(), (got / "original/Il-Gatto.txt").is_file(), "annot" in done["kept"]), (True, True, True), "one of before, put over it, takes neither away, and says so")
    put(got, "annot/ch1_p00.json", "{}")
    bundle.install(bundle.pack_book(str(d))[0], replace=True, root=str(root))
    t.has(read(got, "annot/ch1_p00.json"), "ann", "one that has its own replaces them")


@test("the backup of the shelf: a made book")
def _(t):
    import shelf as whole
    (t.tmp / "books").mkdir()
    d = made(t, into=t.tmp / "books")
    put(d, "annot/ch1_p00.json", "{}")
    path, _name = whole.pack("book", root=str(t.tmp))
    with zipfile.ZipFile(path) as z:
        got, _man = inside(z.read(next(n for n in z.namelist() if n.endswith(".zip"))))
    os.unlink(path)
    t.eq([n in got for n in ("original/Il-Gatto.txt", "annot/ch1_p00.json", "making.json")], [True, True, False], "takes its original and how it was made, and not the record of the making")


@test("the bundle: its sizes, and what may not come in")
def _(t):
    import bundle
    import making
    t.eq((bundle.ORIGINAL_EXTS, bundle.SHAPE["book"]["dirs"]["original"], bundle.SHAPE["book"]["dirs"]["annot"]), (making.ORIGINAL_EXTS, making.ORIGINAL_EXTS, (".json",)), "every kind of original a book can be made from can travel")
    d = packed(t, original={"name": "big.pdf", "data": PDF + bytes(range(256)) * 80})
    data = bundle.pack_book(str(d))[0]
    said = bundle.payload("book", str(d), "linked")
    t.eq((said["media"], said["media_bytes"]), (0, 0), "an original is no recording")
    t.near(said["bytes"], len(data), 0.01 * len(data) + 64, "the size said is the size made")
    with patch.object(bundle, "MAX_UNPACKED", 5000):
        t.eq(bundle.install(data, root=str(t.tmp / "a"))["ok"], True, "an original counts against no limit of text")
        bad = io.BytesIO()
        with zipfile.ZipFile(bad, "w") as z:
            for n, x in (("parseh-bundle.json", json.dumps({"format": bundle.FORMAT, "kind": "book", "language": "it", "gloss": "en", "slug": "x"})), ("x/book.json", json.dumps({"slug": "x", "language": "it", "main": "main.tex"})),
                         ("x/main.tex", "\\end{document}\n"), ("x/source/paras/ch1_p00.txt", "a" * 6000)):
                z.writestr(n, x)
        try:
            said = str(bundle.install(bad.getvalue(), root=str(t.tmp / "b")))
        except bundle.BundleError as e:
            said = str(e)
        t.has(said, "of text", "text does")
    extra = ["original/page.html", "annot/page.html", "original/evil.svg", "annot/x.js", "AGENTS.md", SKILLS[0] + "SKILL.md", SKILLS[1] + "SKILL.md"]
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as z, zipfile.ZipFile(out, "w") as w:
        for n in z.namelist():
            w.writestr(n, z.read(n))
        for n in extra + ["original/.hidden.txt/x"]:
            w.writestr("%s/%s" % (d.name, n), "<script>alert(1)</script>")
    what = bundle.inspect(out.getvalue(), root=str(t.tmp / "c"))
    t.eq([n for n in extra if n not in what["dropped"]], [], "a page, a script or an agent's file in a bundle is said to be left out")
    done = bundle.install(out.getvalue(), root=str(t.tmp / "c"))
    t.eq([n for n in extra + ["original/.hidden.txt/x"] if (t.tmp / "c" / done["dir"] / n).exists()], [], "and is")
    shutil.copytree(ROOT / "tests/fixtures/books/english/mini-en", t.tmp / "books/english/mini-en", ignore=shutil.ignore_patterns("reader"))
    got, _man = inside(bundle.pack_book(str(t.tmp / "books/english/mini-en"))[0])
    t.ok("ch1.tex" in got and not [n for n in got if n.startswith(("annot/", "original/"))], "a book no agent made packs as it did", sorted(got))


# ---------------------------------------------------------------- the computer's own window
@test("the folder opened on the computer")
def _(t):
    import making
    try:
        said = making.open_folder(str(t.tmp))
    except AssertionError as e:                                       # the guard, which says what would have been started
        said = str(e)
    t.has(said, re.compile("refused a program.*not started.*xdg-open.*" + re.escape(str(t.tmp))), "the system's file manager is asked for it")
    with patch.object(making, "open_program", side_effect=FileNotFoundError(2, "no")):
        t.has(making.open_folder(str(t.tmp)), "open the folder from the path above", "with none, the path is what there is")
    t.eq(making.open_folder(str(t.tmp / "nowhere")), "the folder is not there any more", "a folder that is gone is said")
    for os_name, platform, want in (("nt", "win32", "explorer"), ("posix", "darwin", "open"), ("posix", "linux", "xdg-open")):
        with patch.object(making.os, "name", os_name), patch.object(making.sys, "platform", platform):
            got = making.open_program("/b")[0]
        t.eq(got.rsplit("/", 1)[-1], want, "on %s it is %s" % (platform, want))
