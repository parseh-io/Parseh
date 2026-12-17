#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The one program that imports PyTorch: LaBSE, loaded once, answering the Words builder's two questions.

    sentmodel/runtime/bin/python -I -u lib/sentmodelworker.py <the model's folder> <threads>

lib/getsentmodel.py starts it in the environment it made, when a build opens the model (lib/sentmodel.open), and
ends it with the build.  One JSON object a line on each pipe, one answer for each request:

    {"op": "load"}                                              -> {"ok": true, "layers": 12}
    {"op": "score", "pairs": [[a, b], ...]}                     -> {"ok": true, "scores": [0.8123, ...]}
    {"op": "links", "layer": 8, "items": [{"a", "b", "a_spans", "b_spans"}, ...]}
                                                                -> {"ok": true, "links": [[[i, j, sim], ...], ...]}

What each answer means is docs/words.md's ("The sentence model").  A program of its own because PyTorch is not
Parseh's and its memory (some two GB) goes back to the machine when the program ends.

THE SAME INPUT GIVES THE SAME OUTPUT on the same machine: the thread count is fixed by the caller, PyTorch is asked
for its deterministic algorithms, and a sentence is never padded -- sentences are run in batches of the same length
in tokens only, so what else a request holds does not change a sentence's vector -- and every number is rounded to
DIGITS as it is stored.

The arithmetic that needs no PyTorch (which pieces a token holds, the pairs that choose each other) is in plain
functions at the top, so that Parseh's own tests read it without the environment.  Nothing here reads or writes
anything but the model's files.
"""
import json
import os
import sys

DIGITS = 4
BATCH = 32                  # sentences of the same length run together
MAX_TOKENS = 256            # the model's own limit as sentence-transformers sets it (sentence_bert_config.json)


# ---------------------------------------------------------------- plain arithmetic

def groups_of_pieces(offsets, spans):
    """[group index or None] for each piece: the group whose character spans hold the piece whole.  `offsets` are the
    tokenizer's (start, end) per piece, (0, 0) for [CLS] and [SEP]; `spans` the builder's, one list per group."""
    out = []
    for s, e in offsets:
        g = None
        if e > s:
            for gi, group in enumerate(spans):
                if any(a <= s and e <= b for a, b in group):
                    g = gi
                    break
        out.append(g)
    return out


def mutual(sim):
    """SimAlign's "argmax": the (i, j) whose row maximum and column maximum meet, sorted by i.  `sim[i][j]` is None
    where either group has no piece.  A tie goes to the lower index, so the answer is the same every time."""
    rows = len(sim)
    cols = len(sim[0]) if rows else 0
    best_j = []
    for i in range(rows):
        b = None
        for j in range(cols):
            if sim[i][j] is not None and (b is None or sim[i][j] > sim[i][b]):
                b = j
        best_j.append(b)
    best_i = []
    for j in range(cols):
        b = None
        for i in range(rows):
            if sim[i][j] is not None and (b is None or sim[i][j] > sim[b][j]):
                b = i
        best_i.append(b)
    return [[i, j, round(sim[i][j], DIGITS)] for i, j in enumerate(best_j) if j is not None and best_i[j] == i]


# ---------------------------------------------------------------- the model

class Model:
    def __init__(self, folder, threads):
        import torch
        import transformers
        from safetensors.torch import load_file
        torch.set_num_threads(threads)
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass
        torch.use_deterministic_algorithms(True)
        transformers.logging.set_verbosity_error()
        self.torch = torch
        self.tok = transformers.AutoTokenizer.from_pretrained(folder, local_files_only=True)
        self.net = transformers.AutoModel.from_pretrained(folder, local_files_only=True)
        self.net.eval()
        dense = load_file(os.path.join(folder, "2_Dense", "model.safetensors"))
        self.dense_w, self.dense_b = dense["linear.weight"], dense["linear.bias"]
        self.layers = self.net.config.num_hidden_layers

    def _pieces(self, texts):
        """{text: (ids, offsets)}, without padding and cut at MAX_TOKENS."""
        out = {}
        for t in texts:
            if t in out:
                continue
            enc = self.tok(t, truncation=True, max_length=MAX_TOKENS, return_offsets_mapping=True)
            out[t] = (enc["input_ids"], [tuple(o) for o in enc["offset_mapping"]])
        return out

    def _run(self, pieces, want):
        """{text: want(hidden_states, row)} for every text, batched by length so that nothing is padded."""
        torch = self.torch
        by_len = {}
        for t, (ids, _off) in pieces.items():
            by_len.setdefault(len(ids), []).append(t)
        out = {}
        with torch.inference_mode():
            for n in sorted(by_len):
                texts = sorted(by_len[n])
                for k in range(0, len(texts), BATCH):
                    part = texts[k:k + BATCH]
                    ids = torch.tensor([pieces[t][0] for t in part], dtype=torch.long)
                    got = self.net(input_ids=ids, attention_mask=torch.ones_like(ids),
                                   token_type_ids=torch.zeros_like(ids), output_hidden_states=want is not None)
                    for r, t in enumerate(part):
                        out[t] = want(got, r) if want else got.last_hidden_state[r, 0]
        return out

    def sentence_vectors(self, texts):
        torch = self.torch
        cls = self._run(self._pieces(texts), lambda got, r: got.last_hidden_state[r, 0])
        out = {}
        for t, v in cls.items():
            v = torch.tanh(torch.nn.functional.linear(v, self.dense_w, self.dense_b))
            out[t] = torch.nn.functional.normalize(v, dim=0)
        return out

    def score(self, pairs):
        vec = self.sentence_vectors([x for p in pairs for x in p])
        return [round(float(self.torch.dot(vec[a], vec[b])), DIGITS) for a, b in pairs]

    def links(self, items, layer):
        if not isinstance(layer, int) or not 0 <= layer <= self.layers:
            raise ValueError("no layer %r: the model has 0 to %d" % (layer, self.layers))
        pieces = self._pieces([x for it in items for x in (it["a"], it["b"])])
        hidden = self._run(pieces, lambda got, r: got.hidden_states[layer][r])
        out = []
        for it in items:
            side = []
            for text, spans in ((it["a"], it["a_spans"]), (it["b"], it["b_spans"])):
                owner = groups_of_pieces(pieces[text][1], spans)
                h = hidden[text]
                vecs = []
                for g in range(len(spans)):
                    rows = [k for k, o in enumerate(owner) if o == g]
                    vecs.append(self.torch.nn.functional.normalize(h[rows].mean(0), dim=0) if rows else None)
                side.append(vecs)
            sim = [[None if u is None or v is None else float(self.torch.dot(u, v)) for v in side[1]]
                   for u in side[0]]
            out.append(mutual(sim))
        return out


def serve(folder, threads, stdin, stdout):
    model = None
    for line in stdin:
        out = {"ok": False, "error": "no such request"}
        try:
            ask = json.loads(line)
            op = ask.get("op")
            if op in ("load", "score", "links") and model is None:
                model = Model(folder, threads)
            if op == "load":
                out = {"ok": True, "layers": model.layers}
            elif op == "score":
                out = {"ok": True, "scores": model.score([(str(a), str(b)) for a, b in ask["pairs"]])}
            elif op == "links":
                out = {"ok": True, "links": model.links(ask["items"], ask["layer"])}
        except Exception as e:      # what the server has to be told, in place of a silent pipe
            out = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
        stdout.write(json.dumps(out, ensure_ascii=True) + "\n")
        stdout.flush()


if __name__ == "__main__":
    serve(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1, sys.stdin, sys.stdout)
