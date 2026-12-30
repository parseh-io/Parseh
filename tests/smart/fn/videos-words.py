# SPDX-License-Identifier: GPL-3.0-or-later
"""A VIDEO DIVIDED INTO WORDS: what the checker says of a chunk and its words (youtube/lib/check_annotations.py), and what an
edit, a cut or a join writes (youtube/lib/annwrite.py)."""
import contextlib
import importlib
import io
import json
import shutil
import sys

import annwrite
import bundle
import check_annotations as CA
import chunkdiv
import languages
import wordline
from fn import ROOT, test

FIX = ROOT / "tests/fixtures/videos"
# the first caption of two chunks or more in each language written without spaces, each chunk with its words
WORDED = {
    "ja": ("japanese/aB3dE5fG7hI", "kana", "よ", {
        "こんにちは、": "こんにちは 、", "みなさん": "みなさん", "今日は": "今日(きょう) は", "天気が": "天気(てんき) が", "いいですね": "いい です ね", "私は": "私(わたし) は",
        "毎朝": "毎朝(まいあさ)", "コーヒーを": "コーヒー を", "飲みます": "飲みます(のみます)", "駅まで": "駅(えき) まで", "歩いて": "歩いて(あるいて)", "十分": "十分(じゅっぷん)",
        "かかります": "かかります", "この本は": "この 本(ほん) は", "いくらですか": "いくら です か", "少し": "少し(すこし)", "高いですね": "高い(たかい) です ね",
        "ありがとうございました": "ありがとう ございました"}),
    "zh": ("chinese/zH8cN2hA6nZ", "tr", " le", {
        "你好，": "你(nǐ) 好(hǎo) ，", "我想要一杯茶": "我(wǒ) 想要(xiǎng yào) 一(yì) 杯(bēi) 茶(chá)", "好的，": "好的(hǎo de) ，", "你要什么茶": "你(nǐ) 要(yào) 什么(shénme) 茶(chá)",
        "绿茶，": "绿茶(lǜ chá) ，", "谢谢": "谢谢(xièxie)", "请等一下，": "请(qǐng) 等(děng) 一下(yíxià) ，", "两分钟就好": "两(liǎng) 分钟(fēnzhōng) 就(jiù) 好(hǎo)",
        "多少钱": "多少(duōshao) 钱(qián)", "十块钱，": "十(shí) 块(kuài) 钱(qián) ，"})}
BLANK = {"kana": "", "tr": "", "voc": "", "en": ""}
STALE = "the words do not reproduce the text"


class Video:
    """a copy of the video, its chunks divided into words unless `bare`"""

    def __init__(self, t, code, bare=False):
        folder, self.reading, self.other, self.table = WORDED[code]
        self.d = t.tmp / code / folder.split("/")[1]
        shutil.rmtree(self.d, ignore_errors=True)
        shutil.copytree(FIX / folder, self.d)
        self.ap, self.pp, self.L = self.d / "annotations.json", self.d / "parts/01.json", languages.get(code)
        for p in (self.ap, self.pp):
            doc = self.load(p)
            for sg in doc["segments"] if p == self.ap else doc:
                if sg.get("chunks") and not bare:
                    sg["chunks"] = [dict([("fa", c["fa"]), ("words", self.table[c["fa"]])], **{k: v for k, v in c.items() if k != "fa"}) for c in sg["chunks"]]
            self.dump(p, doc)
        self.segs = self.load(self.ap)["segments"]
        self.i = next(i for i, sg in enumerate(self.segs) if len(sg.get("chunks") or []) >= 2)
        self.at = "segment %d (start %s) chunk " % (self.i, self.segs[self.i]["start"])

    def load(self, p):
        return json.loads(p.read_text(encoding="utf-8"))

    def dump(self, p, doc):
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def chunks(self, seg=None):
        return self.load(self.ap)["segments"][self.i if seg is None else seg]["chunks"]

    def put(self, k, seg=None, text=None, **fields):
        """fields written into a chunk of the file; None takes one away"""
        doc = self.load(self.ap)
        sg = doc["segments"][self.i if seg is None else seg]
        ch = sg["chunks"][k]
        for f, v in fields.items():
            ch.pop(f, None) if v is None else ch.update({f: v})
        if text:
            sg["text"] = self.L.word_sep.join(c["fa"] for c in sg["chunks"]) + (text if text is not True else "")
        self.dump(self.ap, doc)

    def meta(self, **k):
        p = self.d / "video.json"
        self.dump(p, dict(self.load(p), **k))

    def check(self, **k):
        return CA.check(str(self.d), **k)[:2]

    def edit(self, k, fields):
        return self.tried(lambda: annwrite.edit_chunk(str(self.d), self.i, k, fields))

    def tried(self, fn):
        """-> what the person is told, and whether the file stayed as it was; "" when it was done"""
        was = self.ap.read_bytes()
        try:
            fn()
        except ValueError as e:
            return str(e), self.ap.read_bytes() == was
        return "", None

    def sheet(self, chunk, **k):
        """what the divide sheet sends: its boxes, never the words"""
        return dict({f: chunk.get(f, "") for f in ("fa", "kana", "tr", "voc", "en")}, **k)

    def preview(self, k=0):
        return annwrite.divide_preview(str(self.d), self.i, k)

    def merge(self, k=0, fields=None, seg=None):
        return self.done(annwrite.merge_chunks, seg, k, fields)

    def split(self, k, a, b, seg=None):
        return self.done(annwrite.split_chunk, seg, k, a, b)

    def done(self, fn, seg, *a):
        """-> its notes; refused, nothing is written and the reason is the only one"""
        try:
            return fn(str(self.d), self.i if seg is None else seg, *a).get("notes") or [""]
        except ValueError as e:
            return [str(e)]


@test("what the checker says of the words")
def _(t):
    for code in WORDED:
        v = Video(t, code)
        words = v.chunks()[0].get("words")
        t.eq(v.check(), ([], []), code + ": a video divided into words is right")
        got = {}
        for name, bad in (("another text", words + " 了"), ("empty", ""), ("blank", "  "), ("a list", ["a", "b"]), ("closed", "x)"), ("open", "x(")):
            v.put(0, words=bad)
            got[name] = v.check()[0]
        said = {"another text": STALE, "empty": "words is empty", "blank": "words is empty", "a list": "words must be text", "closed": "closes a parenthesis it never opened", "open": "opens a reading"}
        t.eq([k for k in said if len(got[k]) != 1 or not got[k][0].startswith(v.at + "0: ") or said[k] not in got[k][0]], [], code + ": words that do not give the text, empty, no text, a parenthesis alone: one error, naming the chunk and the reason")
        v.put(0, words=words, plain=True)
        one = v.check()[0]
        v.put(0, words=None)
        t.eq((one, v.check()[0]), ([v.at + "0: a chunk marked plain carries no words"], []), code + ": a chunk marked as not of the language has no words")


@test("a chunk nobody has glossed yet")
def _(t):
    for code in WORDED:
        v = Video(t, code)
        v.put(0, **BLANK)
        t.eq((v.check(), CA.gloss_state(str(v.d))[0]), (([], []), 1), code + ": is right as it is, and counted as not glossed")
        t.eq(v.edit(0, {"words": v.chunks()[0].get("words") + " 了"})[1], True, code + ": its words are held to its text all the same")
        t.eq((v.edit(0, {"en": "a meaning, and nothing else"}), v.chunks()[0]["en"]), (("", None), "a meaning, and nothing else"), code + ": a gloss is written a box at a time")
        want = [v.at + "0: missing %r" % f for f in CA.required(v.chunks()[0], v.L) if f != "en"]
        half = []
        t.eq((bool(want), v.check()[0], v.check(half=half.append)[0], half), (True, want, [], want), code + ": half written: the checker names what is missing, and a bundle takes it with a note")
        v.meta(draft=True)
        t.eq(v.check()[0], want, code + ": a video marked as a draft long ago is excused nothing")


@test("the words' reading and the chunk's")
def _(t):
    for code in WORDED:
        v = Video(t, code)
        ch = v.chunks()[1]
        v.put(1, **{v.reading: ch[v.reading] + v.other})
        errors, warnings = v.check()
        t.eq((errors, [w.startswith(v.at + "1: the words read") for w in warnings]), ([], [True]), code + ": different: a warning, no error")
        v.meta(reorders=True)
        quiet = v.check()
        v.put(1, words=ch["words"] + " 了")
        t.eq((quiet, len(v.check()[0])), (([], []), 1), code + ": a language read in another order is not warned; its words still give the text")


@test("the tools a batch goes through")
def _(t):
    for code in WORDED:
        v = Video(t, code)
        good = v.pp.read_text(encoding="utf-8")

        def tool(name, *a):
            out, was, code_ = io.StringIO(), sys.argv, 0
            sys.argv = [name, str(v.d), *a]
            try:
                with contextlib.redirect_stdout(out):
                    importlib.import_module(name).main()
            except SystemExit as e:
                code_ = e.code if isinstance(e.code, int) else int(bool(e.code))
            finally:
                sys.argv = was
            return code_, out.getvalue()

        def part(**fields):
            batch = json.loads(good)
            batch[0]["chunks"][1].update({k: f(batch[0]["chunks"][1]) for k, f in fields.items()})
            v.dump(v.pp, batch)
            return tool("check_part", str(v.pp))
        at = "01.json [0] (start %s) chunk 1: " % json.loads(good)[0]["start"]
        code_, out = tool("check_part", str(v.pp))
        t.eq((code_, "0 error(s), 0 warning(s)" in out), (0, True), code + ": a batch with its words is right")
        code_, out = part(words=lambda c: c["words"] + " 了")
        t.eq((code_, "ERROR: " + at + STALE in out), (1, True), code + ": a batch whose words do not give the text is refused")
        t.has(part(plain=lambda c: True)[1], "ERROR: " + at + "a chunk marked plain carries no words", code + ": and one with words on a plain chunk")
        code_, out = part(**{v.reading: lambda c: c[v.reading] + v.other})
        v.meta(reorders=True)
        t.eq((code_, "warning: " + at + "the words read" in out, "0 error(s), 0 warning(s)" in tool("check_part", str(v.pp))[1]), (0, True, True), code + ": a reading that differs is a warning, unless the language is read in another order")
        v.pp.write_text(good, encoding="utf-8")
        v.ap.unlink()
        code_, out = tool("merge_parts")
        got = [(c["fa"], c.get("words")) for sg in (v.load(v.ap)["segments"] if v.ap.exists() else []) for c in sg.get("chunks") or []]
        t.eq((code_, bool(got), [x for x in got if x[1] != v.table[x[0]]]), (0, True, []), code + ": put together, the batches keep every chunk's words")
        t.has(tool("check_annotations")[1], "0 error(s), 0 warning(s)", code + ": and the video they make is right")


@test("the words edited")
def _(t):
    for code in WORDED:
        v = Video(t, code)
        line = v.chunks()[1]["words"]
        v.edit(1, {"words": ""})
        gone = "words" not in v.chunks()[1]
        v.edit(1, {"words": " %s " % line})
        t.eq((gone, list(v.chunks()[1])[:3], v.chunks()[1]["words"]), (True, ["fa", "words", v.reading], line), code + ": emptied, there are none; written, they stand after the text")
        ch = v.chunks()[0]
        said, still = v.edit(0, {"words": ch["words"] + " 了"})
        t.eq((v.at + "0: " + STALE in said, still), (True, True), code + ": words that do not give the text are refused, and nothing is written")
        said, still = v.edit(0, {"fa": ch["fa"] + "了"})
        t.eq((v.at + "0: " + STALE in said, still), (True, True), code + ": so is a text its words do not give")
        spaced = ch["fa"][:1] + " " + ch["fa"][1:]
        v.edit(0, {"fa": spaced})
        t.eq((v.chunks()[0]["fa"], v.chunks()[0].get("words"), v.check()[0]), (spaced, ch["words"], []), code + ": a space put into the text leaves the words right")


@test("cut and joined")
def _(t):
    for code in WORDED:
        v = Video(t, code)
        before, was, pv = v.ap.read_bytes(), v.chunks(), v.preview()
        joined = wordline.join_lines(was[0]["words"], was[1]["words"])
        bad = [c["at"] for c in pv["cuts"] for half, text in (("first", c["a"]), ("second", c["b"])) if wordline.check(text, c[half].get("words", ""), v.L)[0]]
        t.eq((bool(pv["cuts"]), bad, pv["merge"]["fields"].get("words")), (True, [], joined), code + ": wherever it can be cut each half is shown with its own words, and joined with both")
        v.merge(0, v.sheet(pv["merge"]["fields"]))
        one = v.chunks()[0].get("words")
        v.split(0, v.sheet(was[0]), v.sheet(was[1]))
        t.eq((one, v.ap.read_bytes() == before), (joined, True), code + ": joined and cut again, the file is as it was, though the sheet shows no words")
        v.merge(0)
        t.eq((v.chunks()[0].get("words"), v.check()[0]), (joined, []), code + ": joined without a sheet too")
        v = Video(t, code)
        v.edit(1, {"words": ""})
        notes = v.merge(0, v.sheet(v.preview()["merge"]["fields"]))
        t.eq(("words" in v.chunks()[0], any("only one of the two" in n for n in notes), v.check()[0]), (False, True, []), code + ": where only one of the two had words the joined one has none, and it is said")
        v = Video(t, code)
        v.merge(0, v.sheet(pv["merge"]["fields"], words=""))
        none = "words" not in v.chunks()[0]
        before = v.ap.read_bytes()
        said, still = v.split(0, v.sheet(was[0]), v.sheet(was[1], words=was[1]["words"] + " 了"))[0], v.ap.read_bytes() == before
        v.split(0, v.sheet(was[0], words=was[0]["words"]), v.sheet(was[1], words=was[1]["words"]))
        t.eq((none, v.at + "1: " + STALE in said, still, [c.get("words") for c in v.chunks()[:2]]), (True, True, True, [was[0]["words"], was[1]["words"]]), code + ": words that are sent are the ones written, or refused")


@test("a chunk not glossed, or written wrongly, cut")
def _(t):
    for code in WORDED:
        v = Video(t, code)
        v.put(1, note=None, **BLANK)
        was, c = v.chunks()[1]["words"], v.preview(1)["cuts"][-1]
        v.split(1, v.sheet(c["first"], fa=c["a"]), v.sheet(c["second"], fa=c["b"]))
        two = (v.chunks() + [{}, {}])[1:3]
        t.eq(([x.get("words") for x in two], list(two[1])[:2], two[1].get("en"), v.check()[0]), (list(wordline.divide(was, c["a"])[:2]), ["fa", "words"], "", []), code + ": a chunk nobody has glossed is cut with its words")
        v = Video(t, code)
        was = v.chunks()
        v.put(0, words="")
        v.merge(0, v.sheet(v.preview()["merge"]["fields"]))
        v.split(0, v.sheet(was[0]), v.sheet(was[1]))
        t.eq(("words" in v.chunks()[0], v.check()[0]), (False, []), code + ": an empty line of words is not kept")
        v.put(0, words=["a", "b"])
        t.has(v.tried(v.preview)[0], "words is list", code + ": words that are no text: said")
        v = Video(t, code)
        v.put(0, words=was[0]["words"] + ")")
        cut = chunkdiv.cuts(was[0]["fa"], v.L)[0]
        both = [v.tried(v.preview), v.tried(lambda: annwrite.split_chunk(str(v.d), v.i, 0, {"fa": cut["a"]}, {"fa": cut["b"]}))]
        v.edit(0, {"words": was[0]["words"]})
        t.eq(([(s.startswith("segment %d chunk 0: its words cannot be divided" % v.i), "never opened" in s, still) for s, still in both], bool(v.preview()["cuts"])), ([(True, True, True)] * 2, True),
             code + ": words that cannot be read are not cut, and it is said why; mended, they are")


@test("Japanese: where the cut falls")
def _(t):
    v = Video(t, "ja")
    v.put(0, seg=2, words="今日 は")
    said = v.check()
    v.meta(reorders=True)
    t.eq((said[0], "segment 2 (start 9) chunk 0: 今日 has no reading" in said[1], v.check()), ([], True, ([], [])), "a word in kanji without its reading is warned")
    v = Video(t, "ja")
    v.split(0, {"fa": "今日", "kana": "きょう", "tr": "kyō", "voc": "今日 きょう kyō today", "en": "today"}, {"fa": "は", "kana": "は", "tr": "wa", "voc": "は wa topic marker", "en": "(the topic)"}, seg=2)
    t.eq(([c.get("words") for c in v.chunks(2)], v.check()), (["今日(きょう)", "は", "天気(てんき) が", "いい です ね"], ([], [])), "between two words, each half has its own")
    v = Video(t, "ja")
    v.split(0, {"fa": "今", "kana": "きょう", "tr": "kyō", "en": "to-"}, {"fa": "日は", "kana": "は", "tr": "wa", "en": "day"}, seg=2)
    t.eq(([c.get("words") for c in v.chunks(2)[:2]], v.check()), (["今(きょう)", "日 は"], ([], ["segment 2 (start 9) chunk 1: 日 has no reading"])), "inside a word, the reading stays with the first half")
    v = Video(t, "ja")
    v.merge(0, {"fa": "今日は天気が", "kana": "きょうはてんきが", "tr": "kyō wa tenki ga", "en": "today the weather"}, seg=2)
    t.eq((v.chunks(2)[0].get("words"), v.check()), ("今日(きょう) は 天気(てんき) が", ([], [])), "joined, the words of both in a row")


@test("Chinese: where the cut falls")
def _(t):
    v = Video(t, "zh")
    v.split(1, {"fa": "我想", "tr": "wǒ xiǎng", "en": "I would"}, {"fa": "要一杯茶", "tr": "yào yì bēi chá", "en": "like a cup of tea"}, seg=1)
    errors, warnings = v.check()
    t.eq(([c.get("words") for c in v.chunks(1)[1:3]], errors, any(w.startswith("segment 1 (start 6) chunk 1: the words read") for w in warnings), "segment 1 (start 6) chunk 2: 要 has no reading" in warnings),
         (["我(wǒ) 想(xiǎng yào)", "要 一(yì) 杯(bēi) 茶(chá)"], [], True, True), "inside a word of two syllables, both stay with the first half, and it is warned")
    v = Video(t, "zh")
    v.merge(0, {"fa": "你好，我想要一杯茶", "tr": "nǐ hǎo wǒ xiǎng yào yì bēi chá", "en": "hello, I would like a cup of tea"}, seg=1)
    t.eq((v.chunks(1)[0].get("words"), v.check()), ("你(nǐ) 好(hǎo) ， 我(wǒ) 想要(xiǎng yào) 一(yì) 杯(bēi) 茶(chá)", ([], [])), "joined, the words of both in a row")


@test("a caption that departs from the transcript")
def _(t):
    v = Video(t, "ja", bare=True)
    fa, caps = v.chunks()[0]["fa"], "1 caption not checked against transcript.txt: a chunk of each is marked as departing from it"
    v.put(0, fa=fa + "ね", text=True)
    errors, warnings = v.check()
    t.eq((["segment %d: text differs from transcript.txt" % v.i in e and fa + "ね" in e for e in errors], warnings), ([True], []), "is an error, with what it says now")
    v.put(0, free=True)
    marked = v.check()
    v.put(1, fa=v.chunks()[1]["fa"] + "よ", text=True)
    t.eq((marked, v.check()), (([], [caps]), ([], [caps])), "marked, it may, its other chunks too; and it is counted")
    v.put(1, text="!")
    t.eq([("chunks do not reproduce the text" in e) for e in v.check()[0]], [True], "its chunks still have to give its text")
    v = Video(t, "ja", bare=True)
    got = []
    for bad in (False, "yes", 1):
        v.put(0, free=bad)
        got.append(v.check()[0])
    t.eq(got, [[v.at + "0: 'free' is true or is not written at all"]] * 3, "the mark is there or is not")


@test("the mark, written from the page")
def _(t):
    v = Video(t, "ja", bare=True)
    fa = v.chunks()[0]["fa"]
    said, still = v.edit(0, {"fa": fa + "ね"})
    t.eq(("chunks do not reproduce the text" in said, still), (True, True), "a text that departs is refused without it")
    v.edit(0, {"free": True, "fa": fa + "ね"})
    got = v.chunks()[0]
    t.eq((got["fa"], got.get("free"), v.load(v.ap)["segments"][v.i]["text"], v.check()[0]), (fa + "ね", True, v.L.word_sep.join(c["fa"] for c in v.chunks()), []), "with it, it is written, and the caption follows its chunks")
    said, still = v.edit(0, {"free": False})
    t.eq(("text differs from transcript.txt" in said, still), (True, True), "taken off while the text departs: refused, and it is said why")
    pv = v.preview()
    cut = pv["cuts"][len(pv["cuts"]) // 2]
    text = lambda c, **k: dict({f: x for f, x in c.items() if f in annwrite.EDITABLE and isinstance(x, str)}, **k)
    v.split(0, text(cut["first"]), text(cut["second"], tr="x", en="x", kana=cut["b"]))
    two = [c.get("free") for c in v.chunks()[:2]]
    v.merge(0)
    t.eq((two, v.chunks()[0].get("free"), v.check()[0]), ([True, True], True, []), "cut and joined, it stays on both halves")
    v = Video(t, "ja", bare=True)
    v.edit(0, {"free": True, "fa": fa + "ね"})
    v.edit(0, {"free": False, "fa": fa})
    t.eq(("free" in v.chunks()[0], v.check()), (False, ([], [])), "the text put back, it comes off")
    v.edit(1, {"free": True})
    t.eq([k for k in v.chunks()[1] if k in ("en", "free")], ["en", "free"], "it is written after the chunk's gloss")
    t.eq([("free is true or false, not" in v.edit(0, {"free": bad})[0]) for bad in ("yes", 1, ["x"])], [True] * 3, "anything else for the mark is refused")


def said_of(ch, L):
    errors, warnings = [], []
    CA.check_chunk(ch, "x", errors.append, warnings.append, L)
    return errors, warnings


@test("a gloss that is not text")
def _(t):
    videos = {json.loads(p.read_text(encoding="utf-8"))["language"]: p for p in FIX.glob("*/*/video.json")}
    for code in languages.CODES:
        p = videos[code]
        meta, ann = json.loads(p.read_text(encoding="utf-8")), json.loads((p.parent / "annotations.json").read_text(encoding="utf-8"))
        L = languages.get(meta["language"])
        i, k, ch = next((i, k, c) for i, sg in enumerate(ann["segments"]) if not sg.get("plain") for k, c in enumerate(sg.get("chunks") or []) if CA.required(c, L) and CA.complete(c, L))
        bad = [("voc", ["a word", "a meaning"]), ("note", {"said": "a note"}), ("en", 5)] + [("tr", 5)] * bool(L.require_tr) + [("kana", 5)] * bool(L.reading)
        clean = said_of(ch, L)[1]
        t.eq([f for f, x in bad if said_of(dict(ch, **{f: x}), L) != (["x: %s must be text, not %s" % (f, type(x).__name__)], clean)], [], "%s: said once, by its name and what it is" % L.code)
        d = t.tmp / p.parent.name
        shutil.copytree(p.parent, d)
        whole = bool(bundle._check_video(str(d), d.name, L.code, meta.get("gloss") or "en"))
        ch["voc"] = ["a word"]
        (d / "annotations.json").write_text(json.dumps(ann, ensure_ascii=False), encoding="utf-8")
        try:
            said = str(bundle._check_video(str(d), d.name, L.code, meta.get("gloss") or "en"))
        except bundle.BundleError as e:
            said = str(e)
        t.eq((whole, "segment %d (start %s) chunk %d: voc must be text, not list" % (i, ann["segments"][i]["start"], k) in said), (True, True), "%s: a bundle with one is refused, naming the chunk" % L.code)
    t.eq([("no word layer" in e) for e in said_of({"fa": "سلام", "words": "سلام", "tr": "salām", "en": "hello"}, languages.get("fa"))[0]], [True], "a language written with spaces has no words to divide: said")


@test("a note's recording travels")
def _(t):
    import audiofile
    t.eq([e for e in audiofile.EXTS if "." + e not in bundle.NOTES_EXTS] + [e for e in (".svg", ".html") if e in bundle.NOTES_EXTS], [], "a bundle takes a note's recording in every format of sound, and no drawing that could hold a program")
