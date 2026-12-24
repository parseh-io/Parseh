#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The program that runs a translation model in CTranslate2: ONE MODEL, for as long as it lives.

    <python> -B -u lib/ct2worker.py          started by lib/ct2translate.py, never by hand

Run by the server with Parseh's own Python and PYTHONPATH pointing at the speech program's folder
(stt/runtime/..., lib/getstt.py), where CTranslate2, SentencePiece and the tokenizers live.  THE SERVER NEVER
IMPORTS THEM, for the reasons lib/sttworker.py gives: the program brings its own numpy, and a native library
that falls over must take down this child and not the server.  It is also what gives the memory back: the
server lets a model go by ending this program.

WHAT IT SPEAKS, one JSON object a line each way, ASCII only (json.dumps escapes the rest):

    the first line in      {"folder", "style": "pieces" | "tokenizer", "threads", "compute", "beam",
                            "ratio", "extra", "cap", "no_repeat", "max_input", "copy_guard"}
    and its answer         {"ok": true, "loaded": true}  or  {"ok": false, "error": "..."}
    then, for each ask     {"sentences": [...], "source_prefix": [...], "target_prefix": [...]}
    its answer             {"ok": true, "texts": [...]}  or  {"ok": false, "error": "..."}
    or, for several answers {"sentences": [...], "hypotheses": n, "prefix_text": [one text per sentence] or null,
                            "source_prefix": [...], "target_prefix": [...]}
    its answer             {"ok": true, "answers": [[[text, score], ...] per sentence]}
    or, to score           {"score": [{"source": "...", "target": "..."}, ...], "source_prefix": [...],
                            "target_prefix": [...], "eos": true | false}
    its answer             {"ok": true, "scores": [[log-probability, pieces], ...]}

TO SCORE (a0.8.7, lib/glossscore.py) is to ask how likely the model finds a GIVEN target for a source: the same
model, loaded once, answers both kinds of ask, one ask at a time.  CTranslate2's Translator.score_batch (its
documentation: "Scores a batch of parallel tokens"; `offset`: "Ignore the first n tokens in target in score
calculation") is given the source as a translation's is (prefix, pieces, "</s>") and the target's pieces WITHOUT
"</s>", which it adds itself and scores last (seen on 4.8.2: the tokens it gives back end in "</s>"); the
target's prefix (NLLB's language code) goes first and is left out of the score by `offset`.  Each answer is the
sum of the log-probabilities of the target's pieces and how many pieces were counted; with "eos": false the
closing "</s>" is not among them (a phrase that is a piece of a sentence is not its end).  An empty source is
the prefix and "</s>" alone: what the model says of the target with nothing to translate.

SEVERAL ANSWERS AND A FORCED BEGINNING (a0.8.7, lib/glossown.py): the beam's first `hypotheses` answers (1 to
HYPOTHESES_MAX, the beam made at least that wide), each with CTranslate2's score (return_scores: the answer's
log-probability as its length penalty normalises it), in the beam's order, an answer that copies the sentence left
out where the copy guard is on; and `prefix_text`, a text in the TARGET language each answer is forced to begin with
(its pieces by the target's own encoder, after the target's code), taken off every answer: what comes back is what the
model says next.  The sentence's source is as a translation's.

THE TWO STYLES of model it knows, each as its makers' own code reads it:

  * "pieces": a SentencePiece model for each side (src.spm.model, tgt.spm.model) or one for both
    (joint.spm.model); the sentence's pieces and "</s>" go in, the target's pieces come out and are joined
    by the target's SentencePiece -- quickmt's own library (quickmt/translator.py) does exactly this;
  * "tokenizer": one tokenizer.json for every language; the source language's code, the pieces and "</s>" go
    in, the target language's code is the start of the answer and is taken off it -- CTranslate2's guide
    for multilingual models.

ONE SENTENCE AT A TIME, beam search, a fixed number of threads, a cap on the answer's length in proportion to
the sentence's, no run of `no_repeat` pieces twice, and (`copy_guard`) the first answer of the beam that is not
the sentence copied with its translation beside it: the same answer every time for the same sentence.
Every number comes from the server (lib/ct2translate.py, where they are written with their defaults) and is
checked again here against what is allowed.
"""
import json
import os
import sys

STYLES = ("pieces", "tokenizer")
HYPOTHESES_MAX = 16
PREFIX_MAX = 4000             # characters of a forced beginning
COMPUTE = ("int8", "int8_float32", "float32")


def say(out, obj):
    out.write(json.dumps(obj, ensure_ascii=True) + "\n")
    out.flush()


def _int(spec, key, lo, hi):
    v = spec.get(key)
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        raise ValueError("%s is not a number from %d to %d" % (key, lo, hi))
    return v


def load(spec):
    """(translate one sentence: (pieces in) -> pieces out, encode, decode) for the model `spec` names."""
    folder = spec.get("folder")
    if not isinstance(folder, str) or not os.path.isfile(os.path.join(folder, "model.bin")):
        raise ValueError("there is no model in that folder")
    style = spec.get("style")
    if style not in STYLES:
        raise ValueError("no such style of model")
    compute = spec.get("compute")
    if compute not in COMPUTE:
        raise ValueError("no such precision")
    threads = _int(spec, "threads", 1, 64)
    beam = _int(spec, "beam", 1, 16)
    extra = _int(spec, "extra", 0, 256)
    cap = _int(spec, "cap", 8, 2048)
    no_repeat = _int(spec, "no_repeat", 0, 16)
    max_input = _int(spec, "max_input", 8, 2048)
    copy_guard = spec.get("copy_guard", True)
    if not isinstance(copy_guard, bool):
        raise ValueError("copy_guard is true or false")
    ratio = spec.get("ratio")
    if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) or not 0.5 <= ratio <= 8:
        raise ValueError("ratio is not a number from 0.5 to 8")

    import ctranslate2
    translator = ctranslate2.Translator(folder, device="cpu", compute_type=compute,
                                        inter_threads=1, intra_threads=threads)
    if style == "pieces":
        import sentencepiece
        joint = os.path.join(folder, "joint.spm.model")
        if os.path.isfile(joint):
            src = tgt = sentencepiece.SentencePieceProcessor(model_file=joint)
        else:
            src = sentencepiece.SentencePieceProcessor(model_file=os.path.join(folder, "src.spm.model"))
            tgt = sentencepiece.SentencePieceProcessor(model_file=os.path.join(folder, "tgt.spm.model"))

        def encode(text):
            return list(src.encode(text, out_type=str))

        def decode(pieces):
            return tgt.decode(list(pieces))

        def tencode(text):
            return list(tgt.encode(text, out_type=str))

        def target_spans(text):
            """The target's pieces and where each stands in `text`: [[start, end]] (characters)."""
            got = tgt.encode(text, out_type="proto")
            raw = text.encode("utf-8")
            def at(b):
                return len(raw[:b].decode("utf-8", "ignore"))
            return [p.piece for p in got.pieces], [[at(p.begin), at(p.end)] for p in got.pieces]
    else:
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(os.path.join(folder, "tokenizer.json"))

        def encode(text):
            return list(tok.encode(text, add_special_tokens=False).tokens)

        def decode(pieces):
            ids = [tok.token_to_id(p) for p in pieces]
            return tok.decode([i for i in ids if i is not None], skip_special_tokens=True)

        tencode = encode

        def target_spans(text):
            got = tok.encode(text, add_special_tokens=False)
            return list(got.tokens), [list(o) for o in got.offsets]

    def one(sentence, source_prefix, target_prefix):
        pieces = encode(sentence)[:max_input]
        if not pieces:
            return ""
        source = list(source_prefix) + pieces + ["</s>"]
        longest = min(cap, int(len(pieces) * ratio) + extra) + len(target_prefix)
        result = translator.translate_batch(
            [source], target_prefix=[list(target_prefix)] if target_prefix else None,
            beam_size=beam, num_hypotheses=beam if copy_guard else 1, max_decoding_length=longest,
            no_repeat_ngram_size=no_repeat, disable_unk=True, max_batch_size=1)
        answers = []
        for hyp in result[0].hypotheses:
            out = list(hyp)
            if target_prefix and out[:len(target_prefix)] == list(target_prefix):
                out = out[len(target_prefix):]
            answers.append(decode(out).strip())
        if not copy_guard:
            return answers[0]
        # AN ANSWER THAT IS THE SENTENCE ITSELF WITH MORE BESIDE IT (the sentence copied, then translated: a
        # fault of these models on short input, seen in English to Japanese) gives way to the next of the beam,
        # in the beam's order; if every one does, the copy is taken out of the first
        said = " ".join(sentence.split()).casefold()
        for a in answers:
            if not copies(said, a):
                return a
        first = answers[0]
        at = " ".join(first.split()).casefold().find(said)
        flat = " ".join(first.split())
        return (flat[:at] + flat[at + len(said):]).strip() if at >= 0 else first

    def many(sentence, source_prefix, target_prefix, n, prefix_text=None):
        """[[text, score]] up to n: the beam's answers, each what follows the forced beginning `prefix_text`."""
        pieces = encode(sentence)[:max_input]
        if not pieces:
            return []
        forced = list(target_prefix) + (tencode(prefix_text)[:cap] if (prefix_text or "").strip() else [])
        source = list(source_prefix) + pieces + ["</s>"]
        longest = min(cap, int(len(pieces) * ratio) + extra) + len(forced)
        width = max(beam, n)
        result = translator.translate_batch(
            [source], target_prefix=[forced] if forced else None, beam_size=width, num_hypotheses=width,
            max_decoding_length=longest, no_repeat_ngram_size=no_repeat, disable_unk=True, max_batch_size=1,
            return_scores=True)
        said = " ".join(sentence.split()).casefold()
        out = []
        for hyp, sc in zip(result[0].hypotheses, result[0].scores):
            h = list(hyp)
            if forced and h[:len(forced)] == forced:
                h = h[len(forced):]
            elif target_prefix and h[:len(target_prefix)] == list(target_prefix):
                h = h[len(target_prefix):]
            text = decode(h).strip()
            if copy_guard and copies(said, text):
                continue
            out.append([text, float(sc)])
        return out[:n]

    def scores(items, source_prefix, target_prefix, eos, per_piece=False):
        """[[sum of log p, pieces counted]] per item; per_piece: [sum, n, [log p per piece], [[start, end] of each
        piece in the target]] (the closing "</s>" has no place: its log p is last where eos counts)."""
        srcs, tgts, places = [], [], []
        for it in items:
            srcs.append(list(source_prefix) + encode(it["source"])[:max_input] + ["</s>"])
            if per_piece:
                ps, at = target_spans(it["target"])
                tgts.append(list(target_prefix) + ps[:cap])
                places.append(at[:cap])
            else:
                tgts.append(list(target_prefix) + encode(it["target"])[:cap])
        if not srcs:
            return []
        got = translator.score_batch(srcs, tgts, offset=len(target_prefix), max_batch_size=32)
        out = []
        for k, r in enumerate(got):
            lp = [float(x) for x in r.log_probs]
            if not eos and lp:
                lp = lp[:-1]                       # the closing "</s>", scored last
            out.append([sum(lp), len(lp), lp, places[k]] if per_piece else [sum(lp), len(lp)])
        return out

    one.scores = scores
    one.many = many
    return one


def copies(said, answer):
    """Is `answer` the sentence `said` (spaces collapsed, case folded) with more beside it?  An answer that IS the
    sentence (a name, a word both languages write alike) is not a copy."""
    flat = " ".join(answer.split()).casefold()
    return len(said) >= 4 and said in flat and len(flat) > len(said)


def _codes(v):
    if v is None:
        return []
    if not isinstance(v, list) or len(v) > 4 or not all(isinstance(x, str) and 0 < len(x) <= 32 for x in v):
        raise ValueError("a prefix is a short list of codes")
    return v


def serve(stdin, stdout):
    try:
        one = load(json.loads(stdin.readline() or "{}"))
    except Exception as e:                       # noqa: BLE001 -- told to the server, in place of a silent pipe
        say(stdout, {"ok": False, "error": "%s: %s" % (type(e).__name__, e)})
        return 1
    say(stdout, {"ok": True, "loaded": True})
    for line in stdin:
        out = {"ok": False, "error": "no such request"}
        try:
            ask = json.loads(line)
            if "score" in ask:
                items = ask.get("score")
                if not isinstance(items, list) or len(items) > 512 or not all(
                        isinstance(it, dict) and isinstance(it.get("source"), str) and
                        isinstance(it.get("target"), str) for it in items):
                    raise ValueError("score must be a list of {source, target} strings")
                eos = ask.get("eos", True)
                if not isinstance(eos, bool):
                    raise ValueError("eos is true or false")
                per_piece = ask.get("per_piece", False)
                if not isinstance(per_piece, bool):
                    raise ValueError("per_piece is true or false")
                sp, tp = _codes(ask.get("source_prefix")), _codes(ask.get("target_prefix"))
                out = {"ok": True, "scores": one.scores(items, sp, tp, eos, per_piece)}
                say(stdout, out)
                continue
            sentences = ask.get("sentences")
            if not isinstance(sentences, list) or not all(isinstance(s, str) for s in sentences):
                raise ValueError("sentences must be a list of strings")
            sp, tp = _codes(ask.get("source_prefix")), _codes(ask.get("target_prefix"))
            if "hypotheses" in ask:
                n = ask.get("hypotheses")
                if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= HYPOTHESES_MAX:
                    raise ValueError("hypotheses is a number from 1 to %d" % HYPOTHESES_MAX)
                pre = ask.get("prefix_text")
                if pre is None:
                    pre = [""] * len(sentences)
                if not isinstance(pre, list) or len(pre) != len(sentences) or not all(
                        isinstance(x, str) and len(x) <= PREFIX_MAX for x in pre):
                    raise ValueError("prefix_text is one short text per sentence")
                out = {"ok": True, "answers": [one.many(s, sp, tp, n, p) for s, p in zip(sentences, pre)]}
                say(stdout, out)
                continue
            out = {"ok": True, "texts": [one(s, sp, tp) for s in sentences]}
        except Exception as e:                   # noqa: BLE001
            out = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
        say(stdout, out)
    return 0


if __name__ == "__main__":
    sys.exit(serve(sys.stdin, sys.stdout))
