# SPDX-License-Identifier: GPL-3.0-or-later
"""A DOUBTED WORD COMPARED WITH OTHERS BY A MODEL'S OWN LIKELIHOODS (lib/lmlikelihood.py), and the page where that model is chosen (/settings/lm-likelihood/).  The words are scored by
Parseh's own lib/lmlikelihoodcore.py over a model of nine signs which finds every sign as likely as another; what is stood in for is the program that runs a real one, and what is installed."""
from scene import LOADED, SCENES, scene

GPU = {"backend": "cuda", "index": 0, "description": "A card of the test", "free_bytes": 2 << 30, "total_bytes": 4 << 30}


class Tiny:
    """A sign or two a piece; every piece as likely as any other."""
    context_tokens, pieces = 100, ["", "B", " ", "x", "y", "!", "a", "b", "'", "é"]

    def tokenize(self, text):
        out = [0]
        while text:
            n = max((k for k, p in enumerate(self.pieces) if p and text.startswith(p)), key=lambda k: len(self.pieces[k]))
            out.append(n)
            text = text[len(self.pieces[n]):]
        return out

    decode = lambda self, tokens: "".join(self.pieces[n] for n in tokens).encode()
    begin = push = lambda self, _tokens: None
    logits = lambda self: [0.] * len(self.pieces)


def reviewed(language="it"):
    """«B x!» as Whisper heard it, its second word unsure, with another it heard and one found besides."""
    import asrcorrection
    import lmlikelihood
    import lmlikelihoodconfig
    import lmlikelihoodcore as core
    text = "0:00\nB x!\n"
    evidence = asrcorrection.evidence([{"start": 0, "end": 2, "text": "B x!", "words": [{"text": "B", "score": .9}, {"text": "x!", "score": .2, "asr_alternatives": [{"text": "y", "score": None}]}]}], text, language)
    asked = lmlikelihood.requests(evidence, text, lmlikelihoodconfig.DEFAULTS)[0]
    data = core.evaluate(Tiny(), asked["left"], asked["right"], core.candidates(asked["word"], ["ab"]))
    return {"text": text, "review": {"choice": "likelihood", "evidence": evidence, "result": {"task": "likelihood", "suggestions": [lmlikelihood.proposal(asked, data, {"model_id": "tiny-installed"})]}, "diagnostics": []}}


@scene("speech-likelihood/review")
def _(s):
    SCENES["speech-adding/installed"].fn(s)
    s.note("it", reviewed())
    s.note("fa", reviewed("fa"))


def settings(name, elsewhere=False):
    @scene("speech-likelihood/" + name)
    def _(s):
        s.door()
        import lmlikelihoodconfig as L
        gguf = s.tree / "models" / "installed.gguf"
        gguf.parent.mkdir()
        gguf.write_bytes(b"a model")
        identity = {"path": str(gguf), "size": 1000, "mtime_ns": 1, "device": 1, "inode": 1, "header_sha256": "0" * 64}
        model = {"path": str(gguf), "source": "unsloth", "name": "installed", "model_id": "installed Qwen / Q4_1", "architecture": "qwen3", "identity": identity}
        L.discover = lambda *_a: ([dict(model)], [])
        L.revalidate = L.inspect = lambda _m: None
        L.runtime_status = lambda _config: {"available": True, "gpu_devices": [dict(GPU)]}
        L.save({"backend": "cuda", "gpu_layers": 2})
        if elsewhere:
            LOADED["settings"].let_in()
        s.opens("/settings/lm-likelihood/")


settings("settings")
settings("settings, another device", True)
