#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The light sentence model's program: an ONNX encoder in ONNX Runtime, with no PyTorch, answering the same two
questions as LaBSE's program (lib/sentmodelworker.py) and one more.

    python -u lib/glossmodelsentworker.py <the model's folder> <threads>      (PYTHONPATH: the speech program)

It runs in the program Parseh already has for speech, the aligners and the translators (lib/getstt.py:
stt/runtime/..., where onnxruntime, tokenizers and NumPy live).  One JSON object a line each way:

    {"op": "load"}                                    -> {"ok": true, "layers": n, "link_layer": k}
    {"op": "score", "pairs": [[a, b], ...]}           -> {"ok": true, "scores": [0.81, ...]}
    {"op": "links", "layer": k|null, "items": [...]}  -> {"ok": true, "links": [[[i, j, sim], ...], ...]}
    {"op": "near", "text": t, "others": [t, ...]}     -> {"ok": true, "scores": [0.62, ...]}

`score` and `links` mean what they mean for LaBSE (docs/words.md "The sentence model"): the cosine of two sentence
vectors; the pairs of word groups that choose each other, from the hidden layer the model's folder names.  `near` is
the cosine of a sentence with texts in its OWN language (a sense's definition and examples), each read as the model
was trained to read a passage.  THE SAME INPUT GIVES THE SAME OUTPUT: the threads are fixed by the caller, one
thread between operators, and a sentence is never padded (sentences run in batches of the same length in tokens).

The model's folder holds `model.onnx`, `tokenizer.json` and `parseh-model.json`, whose "pool" says how a sentence
vector is made ("mean" of the last layer's tokens, or "cls"), whose "prefix"/"passage" say what the model was
trained to see before a query and a passage, and whose "link_output" names the extra output the link layer is.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from sentmodelworker import groups_of_pieces, mutual   # noqa: E402  plain arithmetic, no PyTorch

DIGITS = 4
BATCH = 32
MAX_TOKENS = 256


class Model:
    def __init__(self, folder, threads):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        with open(os.path.join(folder, "parseh-model.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        self.np = np
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        so.log_severity_level = 3
        self.sess = ort.InferenceSession(os.path.join(folder, self.meta.get("onnx", "model.onnx")), so,
                                         providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(os.path.join(folder, "tokenizer.json"))
        self.tok.no_padding()
        self.tok.enable_truncation(MAX_TOKENS)
        self.inputs = {i.name for i in self.sess.get_inputs()}
        self.outputs = [o.name for o in self.sess.get_outputs()]
        self.last = self.outputs[0]
        self.link_output = self.meta.get("link_output") or self.last
        if self.link_output not in self.outputs:
            raise ValueError("the model has no output %r: install it again" % self.link_output)
        self.layers = int(self.meta.get("layers") or 0)
        self.link_layer = int(self.meta.get("link_layer") or self.layers)

    def _pieces(self, texts, prefix):
        out = {}
        n = len(prefix)
        for t in texts:
            if t in out:
                continue
            e = self.tok.encode(prefix + t)
            off = []
            for k, (a, b) in enumerate(e.offsets):
                if e.special_tokens_mask[k] or b <= n:
                    off.append((0, 0))
                    continue
                a, b = max(0, a - n), b - n
                # a SentencePiece piece that begins a word holds the space before it: the word starts after it
                while a < b and t[a].isspace():
                    a += 1
                off.append((a, b))
            out[t] = (e.ids, off)
        return out

    def _run(self, pieces, name):
        np = self.np
        by_len = {}
        for t, (ids, _o) in pieces.items():
            by_len.setdefault(len(ids), []).append(t)
        out = {}
        for n in sorted(by_len):
            texts = sorted(by_len[n])
            for k in range(0, len(texts), BATCH):
                part = texts[k:k + BATCH]
                ids = np.array([pieces[t][0] for t in part], dtype=np.int64)
                feed = {"input_ids": ids, "attention_mask": np.ones_like(ids)}
                if "token_type_ids" in self.inputs:
                    feed["token_type_ids"] = np.zeros_like(ids)
                got = self.sess.run([name], feed)[0]
                for r, t in enumerate(part):
                    out[t] = got[r]
        return out

    def vectors(self, texts, prefix):
        np = self.np
        hidden = self._run(self._pieces(texts, prefix), self.last)
        out = {}
        for t, h in hidden.items():
            v = h[0] if self.meta.get("pool") == "cls" else h.mean(0)
            v = v.astype(np.float64)
            out[t] = v / (float(np.linalg.norm(v)) or 1.0)
        return out

    def score(self, pairs):
        p = self.meta.get("prefix", "")
        vec = self.vectors([x for pr in pairs for x in pr], p)
        return [round(float(vec[a] @ vec[b]), DIGITS) for a, b in pairs]

    def near(self, text, others):
        q = self.vectors([text], self.meta.get("prefix", ""))[text]
        v = self.vectors(list(others), self.meta.get("passage", self.meta.get("prefix", "")))
        return [round(float(q @ v[o]), DIGITS) for o in others]

    def links(self, items, layer=None):
        np = self.np
        if layer not in (None, self.link_layer):
            # the program holds one hidden layer besides the last: the one its folder names
            name = self.last if layer == self.layers else None
            if name is None:
                raise ValueError("no layer %r: this model links at layer %d" % (layer, self.link_layer))
        else:
            name = self.link_output
        p = self.meta.get("prefix", "")
        pieces = self._pieces([x for it in items for x in (it["a"], it["b"])], p)
        hidden = self._run(pieces, name)
        out = []
        for it in items:
            side = []
            for text, spans in ((it["a"], it["a_spans"]), (it["b"], it["b_spans"])):
                owner = groups_of_pieces(pieces[text][1], spans)
                h = hidden[text]
                vecs = []
                for g in range(len(spans)):
                    rows = [k for k, o in enumerate(owner) if o == g]
                    if rows:
                        v = h[rows].mean(0).astype(np.float64)
                        vecs.append(v / (float(np.linalg.norm(v)) or 1.0))
                    else:
                        vecs.append(None)
                side.append(vecs)
            sim = [[None if u is None or v is None else float(u @ v) for v in side[1]] for u in side[0]]
            out.append(mutual(sim))
        return out


def serve(folder, threads, stdin, stdout):
    model = None
    for line in stdin:
        out = {"ok": False, "error": "no such request"}
        try:
            ask = json.loads(line)
            op = ask.get("op")
            if op in ("load", "score", "links", "near") and model is None:
                model = Model(folder, threads)
            if op == "load":
                out = {"ok": True, "layers": model.layers, "link_layer": model.link_layer}
            elif op == "score":
                out = {"ok": True, "scores": model.score([(str(a), str(b)) for a, b in ask["pairs"]])}
            elif op == "links":
                out = {"ok": True, "links": model.links(ask["items"], ask.get("layer"))}
            elif op == "near":
                out = {"ok": True, "scores": model.near(str(ask["text"]), [str(o) for o in ask["others"]])}
        except Exception as e:
            out = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
        stdout.write(json.dumps(out, ensure_ascii=True) + "\n")
        stdout.flush()


if __name__ == "__main__":
    serve(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1, sys.stdin, sys.stdout)
