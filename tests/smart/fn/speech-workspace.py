# SPDX-License-Identifier: GPL-3.0-or-later
"""A TRANSCRIPT CORRECTED BY SOMEBODY'S OWN CHATBOT, WITH FILES: the skills Parseh gives for it (lib/asrskill/), the little program a skill carries, which writes and checks the answer
(scripts/review.py), the files Parseh makes of a transcript and the answer as Parseh reads it (lib/asrworkspace.py)."""
import contextlib
import copy
import csv
import importlib.util
import io
import os
import re
import runpy
import shutil
import sys
import zipfile
from pathlib import Path

from fn import ROOT, test

HERE = ROOT / "lib" / "asrskill"
HELPER = HERE / "parseh-asr-workspace/scripts/review.py"
HEAD = "word_ids,original,replacement,reason"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


build, review = module("asrskill_build", HERE / "build.py"), module("workspace_helper", HELPER)


def refused(kind, do):
    """What it is refused with ("" where it is not)."""
    try:
        do()
    except kind as e:
        return str(e)
    return ""


def heard(text, language, low=(), **more):
    """What Whisper heard of one line: its words, those of `low` unsure."""
    import asrcorrection
    words = [dict({"text": w, "start": i, "end": i + .5, "score": .2 if w in low else .95}, **more) for i, w in enumerate(text.split())]
    return asrcorrection.evidence([{"text": text, "start": 0, "end": len(words), "words": words}], text, language)


# ---- the skills
@test("the skills' ZIPs are what their folders build, and say how they are used now")
def _(t):
    import asrworkspace
    for skill in build.SKILLS:
        made = build.build(skill)
        t.ok((HERE / (skill + ".zip")).read_bytes() == made, skill + ": its ZIP is what its folder builds (else: python3 lib/asrskill/build.py)")
        t.eq(zipfile.ZipFile(io.BytesIO(made)).namelist()[0], skill + "/SKILL.md", "its words come first")
        front = re.match(r"---\nname: (.+)\ndescription: (.+)\nlicense: GPL-3.0-or-later\n---\n", (HERE / skill / "SKILL.md").read_text(encoding="utf-8"))
        t.eq(front and front[1], skill, "and begin with its name")
    t.eq(build.main(["--check"]), 0, "asked whether they are, it says so")
    for f in [HERE / s / "SKILL.md" for s in build.SKILLS] + [HERE / "README.txt"]:
        text = f.read_text(encoding="utf-8")
        t.eq([w for w in ("finish_review", "skim phase", "resolve phase", "Resolve must", "Unsloth", "read_skill") if w in text], [], f.parent.name + "/" + f.name + ": nothing of the agent that is gone")
        t.has(text.lower(), "paste", "the answer is pasted")
        if f.parent.name in ("parseh-asr-correction", "parseh-asr-audit"):
            t.has(text, "sentence0: ", "the answer Parseh reads is named")
    text = (HERE / "parseh-asr-workspace/SKILL.md").read_text(encoding="utf-8")
    t.all([",".join(asrworkspace.FIELDS), "review.check(require_complete=True)"], lambda w: w in text, "and the one with files names its columns and its check")


@test("the answers the skills show are read as they say")
def _(t):
    import asrexternal
    request = heard("Loro anno detto ciao.", "it", ["anno", "ciao."])
    texts = lambda got: [s["candidates"][0]["text"] for s in got["suggestions"]]
    got = asrexternal.parse(request, "suspect", asrexternal.batches(request, "suspect")[0], "sentence0: Loro hanno detto ciao.")
    t.eq(texts(got), ["hanno"], "a sentence written again")
    got = asrexternal.parse(request, "workspace", asrexternal.batches(request, "workspace")[0],
                            HEAD + ',confidence\ns0w1,anno,hanno,The sentence needs this verb.,sure\ns0w3,ciao.,ciao.,"The greeting fits, Whisper\'s word is right.",sure\n')
    t.eq([texts(got), [k["word_ids"] for k in got["kept"]], got["ignored_edits"]], [["hanno"], [["s0w3"]], []], "rows of a table, a comma in one of them: one changed, one kept")


# ---- the program in the skill: what it lets into the answer
CAPTIONS = {"s0": "🙂 A note\u00a0book arrived.", "s1": "بعد."}


def words(captions=CAPTIONS):
    return {"%sw%d" % (s, i): {"word_id": "%sw%d" % (s, i), "segment_id": s, "original": m.group(), "char_start": str(m.start()), "char_end": str(m.end()), "source_index": str(i)}
            for s, text in captions.items() for i, m in enumerate(re.finditer(r"\S+", text))}


def row(**changes):
    return dict({"word_ids": "s0w2 s0w3", "original": "note\u00a0book", "replacement": "notebook", "reason": "One word split in two."}, **changes)


def valid(rows, of=None, captions=CAPTIONS, allowed=None, targets=("s0w2",), **more):
    of = of or words(captions)
    return review.validate_rows(rows, of, captions, set(allowed or of), targets and set(targets), {"s0w2"} if captions is CAPTIONS else (), **more)


@test("the program: words side by side are joined, as they are written and in every script")
def _(t):
    of, was = words(), words()
    checked, seen = valid([row()], of, complete=True)
    t.eq([checked[0]["original"], seen, of], ["note\u00a0book", {"s0w2", "s0w3"}, was], "two words into one, with the space that is between them; what was heard is untouched")
    for text in ("کوچیکه", "می\u200cروم", "学校", "नमस्ते", "l'été", "Straße", "çalışıyor", "año"):
        one = lambda original: valid([row(word_ids="s0w0", original=original, replacement=text)], captions={"s0": text}, targets=("s0w0",))
        t.eq(one(text)[1], {"s0w0"}, text)
    t.has(refused(ValueError, lambda: valid([row(word_ids="s0w0", original="میروم", replacement="می\u200cروم")], captions={"s0": "می\u200cروم"}, targets=("s0w0",))),
          "Original text must match", "a joiner left out is another word")
    for word in of.values():
        word.pop("source_index")
    t.eq([valid([row(reason=r)], of, complete=True)[0][0]["reason"] for r in ("", " ")], ["", " "], "files of before, without the words' places and with no reason given, are read")


@test("the program: what it refuses, and in which words")
def _(t):
    IDS, NEXT, OWN = "up to eight editable source IDs", "consecutive source IDs", "Original text must match"
    for rows, why in (([row(), row()], "cannot repeat or overlap"), ([row(word_ids="s0w2 s0w4")], NEXT), ([row(word_ids="s0w3 s0w2")], NEXT), ([row(word_ids="s0w2 s0w2")], IDS),
                      ([row(word_ids="s0w2 s1w0")], "cannot cross caption"), ([row(word_ids="unknown")], IDS), ([row(word_ids="s0w3", original="book", replacement="volume")], IDS),
                      ([row(original="note book")], OWN)):
        t.has(refused(ValueError, lambda: valid(rows)), why, "words: " + " / ".join(r["word_ids"] for r in rows))
    LONG, CONTROL, FITS = "no longer than 500", "control characters or invalid Unicode", "must be nonempty and fit"
    for change, why in (({"replacement": ""}, FITS), ({"replacement": "x" * 201}, FITS), ({"replacement": "notebook!"}, "Keep the original punctuation"), ({"replacement": "note\nbook"}, CONTROL),
                        ({"replacement": "\ud800"}, CONTROL), ({"replacement": "note\x7fbook"}, CONTROL), ({"reason": "x" * 501}, LONG), ({"reason": "line\nline"}, CONTROL),
                        ({"reason": "\udfff"}, CONTROL), ({"reason": "reason\x85"}, CONTROL), ({"confidence": "maybe"}, "Confidence must be sure or unsure")):
        t.has(refused(ValueError, lambda: valid([row(**change)])), why, "%s %.12r" % next(iter(change.items())))
    t.has(refused(ValueError, lambda: valid([row()], allowed={"s0w2"})), IDS, "a word that was not to be changed")
    of = words()
    of["s0w3"]["source_index"] = "9"
    t.has(refused(ValueError, lambda: valid([row()], of)), "adjacency do not match", "a word that is not in its place")
    nine = {"s0": " ".join("word%d" % i for i in range(9))}
    t.has(refused(ValueError, lambda: valid([row(word_ids=" ".join(words(nine)), original=nine["s0"], replacement="word")], captions=nine, targets=None)), IDS, "nine words at once")
    t.eq(valid([])[1], set(), "an answer begun is let be")
    t.has(refused(ValueError, lambda: valid([], complete=True)), "Required entries are missing", "but not as a whole one")


@test("the program: the table it reads")
def _(t):
    for text, why in (("", "Use the header"), ("original,word_ids,replacement,reason\n", "Use the header"), ("word_ids,original,replacement,confidence\n", "Use the header"),
                      (HEAD + '\n"unterminated', "malformed"), (HEAD + "\n" + "x" * 65536, "64 KiB"), ("\ud800", "invalid Unicode")):
        t.has(refused(ValueError, lambda: review.parse_csv(text)), why, "%.40r" % text)
    for line in ("s0w2,note,noted", "s0w2,note,noted,reason,extra"):
        t.has(refused(ValueError, lambda: valid(review.parse_csv(HEAD + "\n" + line + "\n"))), "Every row must contain", line)
    t.has(refused(ValueError, lambda: review._csv([row(replacement="\ud800")])), "invalid Unicode", "and none is written that could not be read")
    line = '\n"s0w2 s0w3","note\u00a0book",notebook,split'
    t.eq(valid(review.parse_csv(HEAD + ",confidence" + line + ",Sure\n"))[0][0]["confidence"], "sure", "how sure it is, whichever the letters")
    t.lacks(valid(review.parse_csv(HEAD + line + "\n"))[0][0], "confidence", "a table without that is read")
    t.eq(valid([row(confidence="")])[0][0]["confidence"], "", "or with nothing there")


# ---- the program where a chatbot runs it, in the folder it was given
@contextlib.contextmanager
def folder(t):
    root = t.tmp / "workspace"
    (root / "input").mkdir(parents=True)
    (root / "out").mkdir()
    of = words()
    for name, rows, fields in (("words", of.values(), list(of["s0w0"])), ("captions", [{"segment_id": s, "text": x} for s, x in CAPTIONS.items()], ["segment_id", "text"]),
                               ("suspects", [{"word_id": "s0w2", "slot": "1", "whisper_hints": "score 0.2; alternatives unavailable", "context": CAPTIONS["s0"]}], ["word_id", "slot", "whisper_hints", "context"]),
                               ("skim", [], review.FIELDS)):
        with (root / "input" / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    for name, text in (("allowed", " ".join(sorted(of))), ("targets", "s0w2"), ("required", "s0w2"), ("active", "s0: 🙂 A [1] book arrived.")):
        (root / "input" / (name + ".txt")).write_text(text, encoding="utf-8")
    (root / "out/result.csv").write_text(HEAD + "\n", encoding="utf-8")
    shutil.copyfile(HELPER, root / "review.py")
    was, said = Path.cwd(), io.StringIO()
    os.chdir(root)
    try:
        with contextlib.redirect_stdout(said):
            yield root, said
    finally:
        os.chdir(was)


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@test("the program: an answer begun, saved whole, and one refused that leaves the last as it was")
def _(t):
    with folder(t) as (root, said):
        was = files(root)
        part, whole = review.check(), review.check(require_complete=True)
        t.eq([part[k] for k in ("structurally_valid", "valid", "complete", "missing_required_ids")] + [whole["valid"]], [True, True, False, ["s0w2"], False], "begun: right as far as it goes, and what is missing")
        t.ok(files(root) == was, "looking writes nothing")
        r = review.save([("s0w2 s0w3", "notebook", "Split.", "unsure")], require_complete=True)
        t.eq([r["valid"], r["complete"], r["unsure_rows"], r["unrated_rows"]], [True, True, 1, 0], "saved whole, one row unsure")
        t.has(r["preview"][0]["text"], "🙂 A notebook arrived.", "with the line as it will be")
        t.has(said.getvalue(), "1 marked unsure", "which it says")
        t.ok((root / "out/result.csv").read_text(encoding="utf-8").startswith(HEAD + ",confidence\n"), "and writes")
        r = review.save([("s0w2 s0w3", "notebook", "Split.")], require_complete=True)
        t.eq([r["valid"], r["unsure_rows"], r["unrated_rows"]], [True, 0, 1], "without how sure it is, it is an answer all the same")
        t.has(said.getvalue(), "give every row sure or unsure", "and is asked for it")
        last = files(root)
        for rows, what in (([("s0w2", "noted", "Fits."), ("s0w3", "volume", "Not asked.")], "a second row nobody asked for"), ([("s0w2 s0w3", "notebook", "Split."), ("s0w2", "noted", "Twice.")], "a word twice"),
                           ([("s0w2", "noted", "line\nline")], "two lines in one"), ([("s0w2", "x" * 100000, "Long.")], "too long"), ([("s0w2 s0w3", "notebook", "Split.", "sure", "extra")], "a column too many")):
            t.ok(refused(ValueError, lambda: review.save(rows)), what + " is refused")
            t.ok(files(root) == last, "and nothing is written")


@test("the program, run by its name")
def _(t):
    with folder(t) as (root, said):
        def run(*args):
            said.truncate(0), said.seek(0)
            sys.argv = ["review.py", *args]
            try:
                runpy.run_path("review.py", run_name="__main__")
            except SystemExit as e:
                return e.code
            return 0
        was = files(root)
        t.eq(run("--show"), 0, "what there is to look at")
        t.all(["🙂 A [1] book arrived.", "s0w2 | note | phase target", "score 0.2; alternatives unavailable"], lambda w: w in said.getvalue(), "the text with its blank, the word, what Whisper made of it")
        t.eq([run("--check"), run("--check", "--complete")], [0, 1], "an answer begun is right, not whole")
        t.has(said.getvalue(), "Missing required IDs: s0w2", "what is missing is said")
        t.ok(files(root) == was, "none of it writes")
        review.save([("s0w2 s0w3", "notebook", "Split word.")])
        t.eq(run("--check", "--complete"), 0, "then it is whole")
        t.has(said.getvalue(), "does not judge linguistic accuracy", "which is all it says")


# ---- Parseh's side: the files it gives, and the answer it takes
@test("the files: a blank where Whisper was unsure, with all it knows of it")
def _(t):
    import asrworkspace
    request = heard("Thay anno detto ciao.", "it", ["anno"])
    was = copy.deepcopy(request)
    text, rows, _, _, slots = asrworkspace._files(request)
    t.has(text, "Thay [1] detto ciao.", "the blank in its place")
    t.lacks(text, "0:00", "and no times")
    t.eq([rows[0]["whisper_score"], slots, request], [.2, {"s0w1": "1"}, was], "its score, its number; what was heard is untouched")
    t.has(rows[0]["whisper_hints"], "alternatives unavailable", "that no other word was heard is said")
    request["segments"][0]["words"][0].update(dictionary_miss=True, asr_confidence=None)
    first = asrworkspace._files(request)[1][0]
    t.eq([first["whisper_score"], first["dictionary_miss"]], ["unavailable", True], "a word with no score, and in no dictionary, says both")
    for language, line, low in (("ja", "彼は 学校に 行く。", "学校に"), ("zh", "他 学校 去。", "学校"), ("ar", "ذهب الولد إلى المدرسة.", "الولد"), ("hi", "वह स्कूल जाता है।", "स्कूल"), ("fa", "او می\u200cرود خانه.", "می\u200cرود")):
        text, rows, _, _, _ = asrworkspace._files(heard(line, language, [low]))
        t.eq([line.replace(low, "[1]") in text, rows[0]["guess"]], [True, low], language)


@test("the answer: what is taken, and what is refused before any of it is applied")
def _(t):
    import asrcorrection
    import asrworkspace
    from reviewerror import LLMError
    root = t.tmp / "answer"
    (root / "out").mkdir(parents=True)

    def answer(request, rows, allowed, *a, **k):
        (root / "out/result.csv").write_text(asrworkspace._csv(rows, asrworkspace.FIELDS), encoding="utf-8")
        return asrworkspace._proposals(root, request, set(allowed), *a, **k)
    no = lambda *a, **k: t.ok(refused(LLMError, lambda: answer(*a[1:], **k)), a[0] + " is refused")

    it = heard("Thay anno detto ciao.", "it", ["anno"])
    one = {"word_ids": "s0w1", "original": "anno", "replacement": "hanno", "reason": "Fits the sentence."}
    edits, _ = answer(it, [one], ["s0w1"])
    t.eq([edits[0]["candidates"][0]["text"], edits[0]["error_likelihood"]], ["hanno", None], "a word, with no likelihood made up for it")
    for what, rows in (("a row twice", [one, one]), ("a word that is not there", [dict(one, word_ids="s99w0")]), ("another word than was heard", [dict(one, original="other")]), ("a sign added", [dict(one, replacement="hanno!")])):
        no(what, it, rows, ["s0w1"])

    en = heard("A note book arrived.", "en", ["note"])
    split = {"word_ids": "s0w1 s0w2", "original": "note book", "replacement": "notebook", "reason": "Split."}
    t.eq(answer(en, [split], ["s0w0", "s0w1", "s0w2", "s0w3"], {"s0w1"})[0][0]["original"], "note book", "two words into one")
    no("a word past those one may change", en, [split], ["s0w1"], {"s0w1"})
    no("one where nothing was asked", en, [split], ["s0w1", "s0w2", "s0w3"], {"s0w3"})

    fa = heard('ما "کو چیکه" گفتیم.', "fa", ['"کو', 'چیکه"'])
    every, good = list(asrcorrection.index(fa)), {"word_ids": "s0w1 s0w2", "original": '"کو چیکه"', "replacement": '"کوچیکه"', "reason": "Split."}
    edits, seen = answer(fa, [good], every, {"s0w1"})
    t.eq([seen, edits[0]["original"]], [{"s0w1", "s0w2"}, good["original"]], "Persian, with its marks")
    t.eq(answer(fa, [dict(good, reason="")], every, {"s0w1"})[0][0]["reason"], "", "no reason given")
    for what, rows in (("a word in two rows", [good, dict(good, word_ids="s0w2", original='چیکه"', replacement='چیکه"')]), ("a mark left out", [dict(good, replacement="کوچیکه")]),
                       ("two lines", [dict(good, replacement='"کو\nچیکه"')]), ("a control sign", [dict(good, reason="\x01")]), ("a reason of 501 letters", [dict(good, reason="x" * 501)]),
                       ("a joiner nobody wrote", [dict(good, original='"کو\u200cچیکه"')]), ("a second row nobody asked for", [good, dict(good, word_ids="s0w0", original="ما", replacement="آن")])):
        no(what, fa, rows, every, {"s0w1"})
    t.eq(len(answer(fa, [good], every, {"s0w1"}, required={"s0w1"}, complete=True)[0]), 1, "a whole answer")
    no("one with a word missing", fa, [good], every, {"s0w1"}, required={"s0w1", "s0w3"}, complete=True)
