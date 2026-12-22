# SPDX-License-Identifier: GPL-3.0-or-later
"""The Arabic vocaliser, run in the analyzers' program (lib/analyzerworker.py): rawi-ensemble, TigreGotico's
diacritiser (Apache-2.0), its files where lib/getanalysis.py put them (lib/analysispins.py VOCALISER).

The decode is the one its publisher's text2tashkeel 0.1.0 gives the stitched ensemble (_StitchedEnsembleBackend),
written again here: the text in NFD without symbols (So), its combining marks (Mn, the hamza seat's included) taken
off, a class per character from the graph's `gated_cls`, the class's marks after each letter (never after a space or
a sign), NFC again.  One sentence a call: its publisher says padded batches are unsafe.

onnxruntime and numpy are imported on the first request, so that the program starts without them.

Where the speech program is installed (lib/getstt.py: onnxruntime and NumPy for speech, the aligners, the translators
and the light sentence model), this module runs as a program of its own in it, and nothing is fetched twice:

    python -u lib/vocaliser_rawi.py <folder of the models>        (PYTHONPATH: the speech program)
    {"op": "vowel", "text": "..."}  ->  {"ok": true, "text": "..."}
"""
import json
import os
import sys
import unicodedata

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import analyzer            # noqa: E402

ONNX = "rawi_ensemble.int8.onnx"
VOCAB = "vocab.json"
FOLDER = "rawi-ensemble"
MAX_TEXT = 4000


class Backend:
    def __init__(self, models):
        self.dir = os.path.join(models, FOLDER)
        self.sess = None

    def loaded(self):
        return ("ar",) if self.sess is not None else ()

    def setup(self, vocab, sess):
        self.c2i = dict(vocab["char_to_idx"])
        self.i2d = {int(i): s for s, i in dict(vocab["diac_to_idx"]).items()}
        self.unk = self.c2i.get("<UNK>", 1)
        self.sess = sess

    def _load(self):
        if self.sess is not None:
            return
        try:
            import onnxruntime as ort
            with open(os.path.join(self.dir, VOCAB), encoding="utf-8") as f:
                vocab = json.load(f)
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 2
            opts.inter_op_num_threads = 1
            sess = ort.InferenceSession(os.path.join(self.dir, ONNX), sess_options=opts,
                                        providers=["CPUExecutionProvider"])
        except ImportError as e:
            raise analyzer.BackendError("the vocaliser's program is not installed: %s" % e)
        except (OSError, ValueError, KeyError) as e:
            raise analyzer.BackendError("the vocaliser's files could not be read: %s" % e)
        except Exception as e:                  # onnxruntime's own failures carry no common class
            raise analyzer.BackendError("the vocaliser could not start: %s: %s" % (type(e).__name__, e))
        self.setup(vocab, sess)

    def vowel(self, text):
        """The text with the vowels the model reads in it, NFC."""
        text = (text or "")[:MAX_TEXT]
        bare = "".join(c for c in unicodedata.normalize("NFD", text)
                       if unicodedata.category(c) not in ("So", "Mn"))
        if not bare:
            return text
        self._load()
        import numpy as np
        ids = np.array([[self.c2i.get(c, self.unk) for c in bare]], dtype=np.int64)
        cls = self.sess.run(["gated_cls"], {"input": ids})[0][0]
        out = "".join(ch + (self.i2d.get(int(c), "") if unicodedata.category(ch).startswith("L") else "")
                      for ch, c in zip(bare, cls))
        return unicodedata.normalize("NFC", out)


def serve(models, stdin, stdout):
    """The vocaliser alone, one answer for each request (in the speech program)."""
    backend = Backend(models)
    for line in stdin:
        try:
            ask = json.loads(line)
            if ask.get("op") != "vowel":
                raise analyzer.BackendError("no such request")
            out = {"ok": True, "text": backend.vowel(str(ask.get("text") or "")),
                   "loaded": {"rawi": list(backend.loaded())}}
        except analyzer.BackendError as e:
            out = {"ok": False, "error": str(e)}
        except Exception as e:          # what the server has to be told, in place of a silent pipe
            out = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
        stdout.write(json.dumps(out, ensure_ascii=True) + "\n")
        stdout.flush()


if __name__ == "__main__":
    serve(sys.argv[1] if len(sys.argv) > 1 else ".", sys.stdin, sys.stdout)
