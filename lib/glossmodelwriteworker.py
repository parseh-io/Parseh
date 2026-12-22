#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The writing model's program: one GGUF file loaded once in the llama.cpp runtime Parseh already has
(llm-scoring/runtime, lib/lmlikelihoodconfig.py), answering ONE kind of question: how likely each of these
continuations is after this text.

    llm-scoring/runtime/bin/python -I -u lib/glossmodelwriteworker.py

lib/glossmodelwrite.py starts it.  One JSON object a line each way:

    {"op": "load", "config": {...}}                     -> {"ok": true, "layers": n, "context": n}
    {"op": "score", "prefix": text, "options": [text]}  -> {"ok": true, "scores": [[sum, tokens], ...]}
    {"op": "unload"}                                    -> the program ends

`sum` is the natural log of the probability of the option's tokens after the prefix's, `tokens` how many there were.
Nothing is generated: the model never writes a word, it only weighs words it is given (docs/glossing.md "The
models": every answer is one of the candidates).  The same request gives the same numbers on the same computer: the
threads are fixed by the caller, and each option is weighed from the same state of the prefix.

The model is loaded by lib/lmlikelihoodworker.py's Backend (the low-level binding only, no chat, no sampling), so a
file the transcript review accepts is a file this accepts.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MAX_LINE = 4 << 20


def common(a, b):
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n


class Weigher:
    """The Backend, and the prefix kept between the options of one question."""

    def __init__(self, config):
        from lmlikelihoodworker import Backend
        self.b = Backend(config)
        self.C = self.b.C
        self.np = self.b.np
        self.layers = self.C.llama_model_n_layer(self.b.model)
        self.sequences = int(config.get("sequences", 1))
        self.batch_tokens = int(config.get("batch_tokens", 128))

    def _eval_all(self, tokens, every=True):
        """Evaluate tokens after the current position -> the logits after each of them (after the last only, where
        `every` is false: a question's prefix)."""
        b, C = self.b, self.C
        if b.position + len(tokens) > b.context_tokens:
            raise ValueError("the question is longer than the model's context")
        out = []
        for at in range(0, len(tokens), 128):
            part = tokens[at:at + 128]
            batch = C.llama_batch_init(len(part), 0, 1)
            try:
                batch.n_tokens = len(part)
                for i, t in enumerate(part):
                    batch.token[i] = t
                    batch.pos[i] = b.position + i
                    batch.n_seq_id[i] = 1
                    batch.seq_id[i][0] = 0
                    batch.logits[i] = every or (at + i == len(tokens) - 1)
                if C.llama_decode(b.ctx, batch) != 0:
                    raise ValueError("llama.cpp could not evaluate the question")
                b.position += len(part)
                C.llama_synchronize(b.ctx)
                for i in range(len(part)):
                    if not (every or at + i == len(tokens) - 1):
                        continue
                    p = C.llama_get_logits_ith(b.ctx, i)
                    out.append(self.np.ctypeslib.as_array(p, shape=(b.vocab_size,)).astype(self.np.float64, copy=True))
            finally:
                C.llama_batch_free(batch)
        return out

    def _logp(self, logits, token):
        peak = float(logits.max())
        return float(logits[token]) - peak - math.log(float(self.np.exp(logits - peak).sum()))

    def _reset(self):
        b, C = self.b, self.C
        C.llama_synchronize(b.ctx)
        C.llama_memory_clear(C.llama_get_memory(b.ctx), True)
        b.position = 0

    def _rewind(self, n):
        """Back to the first n tokens; False where the model's memory cannot be cut (a recurrent one)."""
        b, C = self.b, self.C
        C.llama_synchronize(b.ctx)
        ok = C.llama_memory_seq_rm(C.llama_get_memory(b.ctx), 0, n, -1)
        if ok:
            b.position = n
        return bool(ok)

    def _side_by_side(self, shared, first, rests):
        """Every option's tokens after the shared prefix, weighed side by side: a group of options are sequences
        that each copy the prefix's cache (llama_memory_seq_cp), and a token the options of the group share at the
        same place (they begin alike) is evaluated ONCE, for all of them (a prefix tree; one token, several
        sequences).  -> [[sum, tokens]], or None where the model cannot (a recurrent or hybrid one)."""
        b, C, np = self.b, self.C, self.np
        seqs = self.sequences - 1
        if seqs < 1 or C.llama_model_is_recurrent(b.model) or C.llama_model_is_hybrid(b.model):
            return None
        mem = C.llama_get_memory(b.ctx)
        room = min(self.batch_tokens, b.context_tokens - shared - 1)
        out = [None] * len(rests)
        k = 0
        while k < len(rests):
            # a group: as many options as there are sequences, and nodes of the tree that fit in one batch
            group, nodes = [], {}
            while k < len(rests) and len(group) < seqs:
                toks = tuple(rests[k][:-1])
                new = sum(1 for d in range(len(toks)) if toks[:d + 1] not in nodes)
                if group and len(nodes) + new > room:
                    break
                if not group and new > room:
                    raise ValueError("an option is longer than the model's context")
                s = len(group) + 1
                for d in range(len(toks)):
                    nodes.setdefault(toks[:d + 1], []).append(s)
                group.append(k)
                k += 1
            order = list(nodes)                 # insertion order: a node's parent always comes before it
            batch = C.llama_batch_init(max(1, len(order)), 0, max(1, len(group)))
            try:
                for s in range(1, len(group) + 1):
                    C.llama_memory_seq_cp(mem, 0, s, -1, -1)
                row = {}
                for n, key in enumerate(order):
                    batch.token[n] = key[-1]
                    batch.pos[n] = shared + len(key) - 1
                    batch.n_seq_id[n] = len(nodes[key])
                    for m, s in enumerate(nodes[key]):
                        batch.seq_id[n][m] = s
                    batch.logits[n] = True
                    row[key] = n
                if order:
                    batch.n_tokens = len(order)
                    if C.llama_decode(b.ctx, batch) != 0:
                        raise ValueError("llama.cpp could not evaluate the options")
                    C.llama_synchronize(b.ctx)
                norm = {}                       # each node's log-probabilities, once

                def logp_after(key, token):
                    if key not in norm:
                        lg = np.ctypeslib.as_array(C.llama_get_logits_ith(b.ctx, row[key]),
                                                   shape=(b.vocab_size,)).astype(np.float64)
                        peak = float(lg.max())
                        norm[key] = (lg, peak + math.log(float(np.exp(lg - peak).sum())))
                    lg, z = norm[key]
                    return float(lg[token]) - z
                for i in group:
                    rest = rests[i]
                    total = self._logp(first, rest[0])
                    for d in range(1, len(rest)):
                        total += logp_after(tuple(rest[:d]), rest[d])
                    out[i] = [round(total, 4), len(rest)]
            finally:
                C.llama_batch_free(batch)
                for s in range(1, len(group) + 1):
                    C.llama_memory_seq_rm(mem, s, -1, -1)
        return out

    def score(self, prefix, options):
        b = self.b
        head = b.tokenize(prefix)
        streams = [b.tokenize(prefix + o) for o in options]
        shared = min([common(head, s) for s in streams] + [len(head)])
        # the prefix's last token must be evaluated by itself, so that its logits weigh each option's first token
        shared = max(1, shared) if head else 0
        if not head or not shared:
            raise ValueError("the question has no text before its options")
        self._reset()
        first = self._eval_all(head[:shared], False)[-1]
        if len(streams) > 1 and all(len(x) > shared for x in streams):
            got = self._side_by_side(shared, first, [x[shared:] for x in streams])
            if got is not None:
                return got
        out = []
        can_rewind = True
        for s in streams:
            rest = s[shared:]
            if not rest:
                out.append([0.0, 0])
                continue
            if b.position != shared:
                if not (can_rewind and self._rewind(shared)):
                    can_rewind = False
                    self._reset()
                    first = self._eval_all(head[:shared], False)[-1]
            total = self._logp(first, rest[0])
            if len(rest) > 1:
                after = self._eval_all(rest[:-1])
                total += sum(self._logp(lg, t) for lg, t in zip(after, rest[1:]))
            out.append([round(total, 4), len(rest)])
        return out

    def close(self):
        self.b.close()


def serve(stdin, stdout):
    w = None
    for line in stdin:
        out = {"ok": False, "error": "no such request"}
        try:
            if len(line) > MAX_LINE:
                raise ValueError("the request is too long")
            ask = json.loads(line)
            op = ask.get("op")
            if op == "load":
                if w is None:
                    w = Weigher(ask["config"])
                out = {"ok": True, "layers": w.layers, "context": w.b.context_tokens}
            elif op == "score" and w is not None:
                out = {"ok": True, "scores": w.score(str(ask["prefix"]), [str(o) for o in ask["options"]])}
            elif op == "unload":
                break
        except Exception as e:          # the server is told, in place of a silent pipe
            say = getattr(e, "say", None) or "%s: %s" % (type(e).__name__, e)
            out = {"ok": False, "error": say[:500]}
        stdout.write(json.dumps(out, ensure_ascii=True) + "\n")
        stdout.flush()
    if w is not None:
        w.close()


def main():
    # the protocol keeps its own copy of stdout: llama.cpp's own printing goes nowhere
    protocol = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", buffering=1)
    sink = os.open(os.devnull, os.O_WRONLY)
    os.dup2(sink, 1)
    os.dup2(sink, 2)
    os.close(sink)
    serve(sys.stdin, protocol)


if __name__ == "__main__":
    main()
