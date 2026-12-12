#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""OPUS-MT's large translation models, run by the Parseh app itself (a0.8.3, more translators 5.6 (b)).

    python3 lib/getopusmt.py                 what is installed, and what could be
    python3 lib/getopusmt.py it en           Italian to English (in the app mode, or with PARSEH_OPUSMT_FROM)

WHAT THIS IS.  One provider of lib/translators.py: Helsinki-NLP's OPUS-MT "transformer-big" models (the Tatoeba
translation challenge's, 2021-2024; English to Chinese a "transformer-base" one of 2020, the owner's choice of 2026-12-12), exported to ONNX and quantised to 8 bits for ONNX Runtime once, and hosted
by Parseh on Hugging Face as `parseh/<folder>` (lib/opusmtpins.py pins every file by its SHA-256).  A model is a
TRANSLATION model, as the first provider's are: one job, no prompt, the same answer every time.

WHERE IT RUNS: IN THE APP, NOWHERE ELSE.  The device's own server (this module, inside the app's Python) only gets,
lists and removes the files; the app's own code runs them with ONNX Runtime's Android library
(`window.ParsehApp.translator`, docs/app.md "The app's translator").  So the provider is PRESENT only in the app
mode (present()), and its page-side adapter (lib/getopusmt.js) is `needs: "app"`: a page whose app does not offer
the translator passes it by (lib/mt.js).  The page sends sentences (lib/mt.js cuts a text first: `sentences`) and
gets sentences; the tokenising and the search for the output are the app's, from the facts of the model's own
meta.json, which files() turns into the `spec` the app receives.

WHICH DIRECTIONS.  Only to and from English, and not Japanese (the owner's brief: nothing was converted for it).  English to Hindi is
one of the set (the owner, 2026-12-11: "Yes, upload it too").  The models' own names and pairs are Helsinki-NLP's, kept in lib/opusmtpins.py.

ONE MODEL MAY SERVE SEVERAL DIRECTIONS.  `opus-mt-roa-en` reads French, Italian and Catalan into English; `-itc`
writes Italian and Catalan from English.  Such a model is fetched ONCE into mt/opusmt/<folder>/, kept once and
counted once (kept()).  Which directions a person got is written in mt/opusmt/directions.json: getting a second
direction of a model already here fetches nothing, and REMOVING ONE DIRECTION REMOVES ONLY THAT DIRECTION -- the
files stay while another direction got on this device still uses them, and go with the last one.  So removing
Italian to English never takes French to English away (the choice, written down: docs/languages.md).

WHERE THE FILES COME FROM.  Hugging Face, `parseh/<folder>` at the pinned revision (the owner's upload of
2026-12-11, every pin proven from the public address that day; en->zh's new revision of 2026-12-12 likewise).  A model with no revision would not be offered:
can() is False, and why_none() says that it is not published yet -- it is not listed as broken.  As a DEVELOPMENT
OVERRIDE only, the environment variable PARSEH_OPUSMT_FROM names a local folder holding `<folder>/` subfolders laid
out as the repositories are (../Parseh-translator-models/dist/): the files are then got from there, through the
same get (lib/download.py, file:// addresses) and the same hash checks; the tests use it so as never to fetch.
"""
import argparse
import io
import json
import os
import pathlib
import shutil
import sys
import threading
import time
import urllib.error

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages        # noqa: E402
import download         # noqa: E402  resumable, stoppable, hash-checked
import opusmtpins       # noqa: E402  the files, pinned

ID = "opusmt"
FROM_ENV = "PARSEH_OPUSMT_FROM"
REPO = "parseh/%s"
URL = "https://huggingface.co/parseh/%s/resolve/%s/%s"
DIRECTIONS = "directions.json"      # in the provider's folder: {"<a>-<b>": {"model": folder, "got": "YYYY-MM-DD"}}
SOURCE = "Helsinki-NLP's OPUS-MT models (Tatoeba-MT), converted for Parseh"
LICENCES = {"cc-by-4.0": "CC-BY-4.0", "apache-2.0": "Apache-2.0"}

# WHAT THE APP DECODES WITH (docs/app.md, the `spec`): Parseh's choices, the same for every model.  GREEDY (one beam):
# the decoding lane 3 checked on every model (script, same twice, no pad, one line per sentence), one decoder run per
# token on a phone, and the same answer every time.  The output's length is capped at MAX_RATIO tokens per token of
# input plus MAX_EXTRA (and never past the model's max_length): the published remedy for a sentence continued past
# its end.  NO_REPEAT_NGRAM 0 = no bar on repeated n-grams (the app implements the bar; Parseh does not ask for it
# today, since nothing measured that it is needed and a bar on repeats changes sentences that repeat a phrase).
BEAMS = 1
MAX_RATIO = 2.0
MAX_EXTRA = 10
NO_REPEAT_NGRAM = 0

# WHAT IT NEEDS WHILE IT WORKS: lane 3 measured the peak memory of one model loaded and translating at 630-746 MB
# on a computer (ONNX Runtime 1.32, ../Parseh-translator-models/PUBLISH.md), 363 MB for the smaller en->zh of 2020;
# the largest, rounded up.  A phone's is
# the app's to measure.
MEMORY = 750_000_000

_LOCKS = {}
_GUARD = threading.Lock()


def _lock(folder):
    """One get or removal of a model folder at a time, in this process: two directions of one model share it."""
    with _GUARD:
        return _LOCKS.setdefault(folder, threading.RLock())


def mt_dir():
    import translators
    return os.path.join(translators.MT_DIR, ID)


def folder_of(a, b):
    """The model folder that serves a -> b, or None (no model of ours has it)."""
    d = "%s-%s" % (a, b)
    for folder, pin in opusmtpins.PINS.items():
        if d in pin["directions"]:
            return folder
    return None


def path_of(folder):
    return os.path.join(mt_dir(), folder)


def _local(folder):
    """The local folder the files are got from (PARSEH_OPUSMT_FROM/<folder>), or None."""
    base = (os.environ.get(FROM_ENV) or "").strip()
    if not base:
        return None
    d = os.path.join(os.path.abspath(base), folder)
    return d if all(os.path.isfile(os.path.join(d, f)) for f in opusmtpins.FILES) else None


def published(folder):
    """Can this model be got at all: its repository's revision is pinned, or the local folder holds it."""
    pin = opusmtpins.PINS.get(folder)
    return bool(pin) and (bool(pin["revision"]) or _local(folder) is not None)


def _url(folder, name):
    local = _local(folder)
    if local is not None:
        return pathlib.Path(os.path.join(local, name)).as_uri()
    return URL % (folder, opusmtpins.PINS[folder]["revision"], name)


def whole(folder):
    """Every pinned file of this model here, at its pinned size (the hashes were checked when it was got)."""
    d = path_of(folder)
    try:
        return all(os.path.getsize(os.path.join(d, f)) == opusmtpins.PINS[folder]["files"][f][1]
                   for f in opusmtpins.FILES)
    except OSError:
        return False


# ---------------------------------------------------------------- which directions were got

def _got():
    try:
        with io.open(os.path.join(mt_dir(), DIRECTIONS), encoding="utf-8") as f:
            data = json.load(f)
        return {k: v for k, v in data.items() if isinstance(v, dict) and v.get("model") in opusmtpins.PINS}
    except (OSError, ValueError, AttributeError):
        return {}


def _write_got(data):
    os.makedirs(mt_dir(), exist_ok=True)
    tmp = os.path.join(mt_dir(), DIRECTIONS + ".part")
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, os.path.join(mt_dir(), DIRECTIONS))


def _folder_bytes(d):
    total = 0
    try:
        for n in os.listdir(d):
            p = os.path.join(d, n)
            if os.path.isfile(p):
                total += os.path.getsize(p)
    except OSError:
        pass
    return total


def _rmtree(d):
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- the provider (lib/translators.py)

PROVIDER = {
    "id": ID,
    "name": "OPUS-MT’s large translation models",
    "source": SOURCE,
    "licence": "CC-BY-4.0 or Apache-2.0, by model",
    "engine": ID,
    "engine_name": "", "engine_licence": "",
    "runs": "page",
    "needs": "app",
    "sentences": True,
    "script": "lib/getopusmt.js",
    "memory": MEMORY,
    # the line claims nothing (the owner, 2026-12-11: no measuring of quality; and, phase 2: "remove the "and
    # Parseh has not measured how often is wrong" as well as "Parseh has not measured this translator"")
    "reliability": "A machine made it, and no person checked it.",
    # ONE sentence, as quickmt and NLLB say it: no card or credit wording of its own (lib/translators.py reliability
    # gives this line on the pair's card and the ⓘ sheet too)
}


def _barred(ids, unk):
    """The ids a reading never holds: the model's own, then its unknown token, once each."""
    out = []
    for x in list(ids) + [unk]:
        if int(x) not in out:
            out.append(int(x))
    return out


def present():
    """There only in the app mode: the app runs the models, a computer has nothing to run them with."""
    try:
        import appmode
        return appmode.on()
    except Exception:
        return False


def can(a, b):
    if a == b or a not in languages.LANGS or b not in languages.LANGS:
        return False
    folder = folder_of(a, b)
    return folder is not None and published(folder)


def why_none(a, b):
    A, B = languages.get_or_default(a).name, languages.get_or_default(b).name
    if a == b:
        return "A translation is between two languages."
    if "ja" in (a, b):
        return "Parseh does not offer OPUS-MT’s large models for Japanese."
    if "en" not in (a, b):
        return ("OPUS-MT’s large models in Parseh translate to and from English, and %s → %s is not "
                "among them." % (A, B))
    if folder_of(a, b) is not None:
        return "OPUS-MT’s large model for %s → %s is not published for Parseh yet." % (A, B)
    return "OPUS-MT’s large models in Parseh have no model for %s → %s." % (A, B)


def installed():
    out = []
    for d, rec in sorted(_got().items()):
        a, _, b = d.partition("-")
        if folder_of(a, b) == rec["model"] and whole(rec["model"]):
            out.append((a, b))
    return out


def available(a, b):
    rec = _got().get("%s-%s" % (a, b))
    return bool(rec) and folder_of(a, b) == rec["model"] and whole(rec["model"])


def about(a, b):
    if not available(a, b):
        return {}
    folder = folder_of(a, b)
    rev = opusmtpins.PINS[folder]["revision"]
    return {"version": rev[:7] if rev else "local", "built": _got()["%s-%s" % (a, b)].get("got", ""),
            "repo": REPO % folder, "licence": LICENCES.get(opusmtpins.PINS[folder]["licence"], "")}


def size(a, b):
    """Bytes the model that serves a -> b keeps (the same model's for each direction it serves)."""
    return _folder_bytes(path_of(folder_of(a, b))) if available(a, b) else 0


def kept():
    """Bytes this provider keeps, each model counted once however many directions it serves here."""
    return sum(_folder_bytes(path_of(f)) for f in sorted({folder_of(a, b) for a, b in installed()}))


def _pinned_bytes(folder):
    return sum(sz for _sha, sz in opusmtpins.PINS[folder]["files"].values())


def plan(a, b, *, probe=True):
    """What getting a -> b costs: the pinned sizes, known without asking anybody (`measured`); nothing to fetch
    where its model is already here for another direction."""
    folder = folder_of(a, b)
    if folder is None:
        return download.plan(None)
    total = _pinned_bytes(folder)
    if whole(folder):
        return download.plan(0, measured=True, kept=_folder_bytes(path_of(folder)), have=0, peak=0)
    part = path_of(folder) + ".part"
    have = 0
    for f in opusmtpins.FILES:
        p = os.path.join(part, f)
        if os.path.isfile(p):
            have += os.path.getsize(p)
        else:
            have += download.leftover(p)
    return download.plan(total, measured=True, kept=total, have=have, peak=max(total - have, 0))


def build(a, b, say=print, progress=None, cancel=None):
    """Get a -> b: its model's files, each checked against its pinned SHA-256, into mt/opusmt/<folder>.part/ and
    moved into place by one rename when the last is in (what came is kept for the next try: discard() throws it
    away).  A model already here for another direction is not fetched again: the direction is only written down."""
    A, B = languages.get_or_default(a), languages.get_or_default(b)
    folder = folder_of(A.code, B.code)
    if folder is None or A.code == B.code:
        raise SystemExit("getopusmt: " + why_none(A.code, B.code))
    if not published(folder):
        raise SystemExit("getopusmt: " + why_none(A.code, B.code))
    with _lock(folder):
        d = path_of(folder)
        if whole(folder):
            say("  %s to %s: OPUS-MT's model %s is already here" % (A.name, B.name, folder))
        else:
            say("  %s to %s, OPUS-MT's model %s (%s)" % (A.name, B.name, folder,
                                                        "a local folder" if _local(folder) else REPO % folder))
            part = d + ".part"
            os.makedirs(part, exist_ok=True)
            pins = opusmtpins.PINS[folder]["files"]
            keep = set()
            for f in opusmtpins.FILES:
                keep.update((f, f + ".part", f + ".part.json"))
            for n in os.listdir(part):
                if n not in keep:
                    p = os.path.join(part, n)
                    if os.path.isfile(p):
                        os.unlink(p)
            whole_size = _pinned_bytes(folder)
            before = 0
            for f in opusmtpins.FILES:
                sha, sz = pins[f]
                dest = os.path.join(part, f)
                if os.path.isfile(dest) and os.path.getsize(dest) == sz and download.digest(dest) == sha:
                    say("    already here: %s" % f)
                else:
                    say("    %s" % f)
                    try:
                        download.fetch(_url(folder, f), dest, say=say, cancel=cancel, sha256=sha, size=sz,
                                       progress=download.shifted(progress, before, whole_size), timeout=180,
                                       headers={"User-Agent": _agent()})
                    except download.Mismatch as e:
                        raise SystemExit("getopusmt: %s" % e)
                    except urllib.error.HTTPError as e:
                        raise SystemExit("getopusmt: could not download %s (%s)" % (f, e))
                    except OSError as e:
                        raise SystemExit("getopusmt: could not download (%s).  What came is kept: the next try "
                                         "carries on from there." % e)
                before += sz
            _rmtree(d)
            os.replace(part, d)
        data = _got()
        data["%s-%s" % (A.code, B.code)] = {"model": folder, "got": time.strftime("%Y-%m-%d")}
        _write_got(data)
    n = _folder_bytes(d)
    say("  %s-%s: %.1f MB" % (A.code, B.code, n / 1e6))
    return n


def _agent():
    try:
        import project
        import version
        return project.agent(version.VERSION)
    except Exception:
        return "Parseh"


def discard(a, b):
    """Throw away an interrupted get of the model that serves a -> b (its .part folder) -> bytes freed."""
    folder = folder_of(a, b)
    if folder is None:
        return 0
    with _lock(folder):
        part = path_of(folder) + ".part"
        freed = _folder_bytes(part)
        _rmtree(part)
    return freed


def remove(a, b):
    """Throw away a -> b.  Its model's files go only when no other direction got here still uses them: removing
    Italian to English leaves French to English translating.  -> bytes freed (0 when the files stay)."""
    folder = folder_of(a, b)
    if folder is None:
        return 0
    with _lock(folder):
        data = _got()
        data.pop("%s-%s" % (a, b), None)
        _write_got(data)
        if any(rec["model"] == folder for rec in data.values()):
            return 0
        d = path_of(folder)
        freed = _folder_bytes(d)
        _rmtree(d)
    return freed


def shares(a, b):
    """The other directions got here that the model serving a -> b serves too (the page may say the files stay
    for them): [(x, y)]."""
    folder = folder_of(a, b)
    return [(x, y) for x, y in installed() if (x, y) != (a, b) and folder_of(x, y) == folder]


def engine():
    """No files of its own: the runtime is the app's (ONNX Runtime's Android library, inside the app)."""
    return None


def spec(folder, direction):
    """What the app's translator is given for one model and direction (docs/app.md "The app's translator", the
    `spec`): read from the model's own meta.json, plus Parseh's choices of decoding above."""
    with io.open(os.path.join(path_of(folder), "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    tok, gen, mod = meta["tokenizer"], meta["generation"], meta["model"]
    d = meta["directions"][direction]
    return {
        "kind": "marian",
        "format": int(meta.get("format") or 1),
        "direction": direction,
        "encoder": mod["files"]["encoder"],
        "decoder": mod["files"]["decoder"],
        "decoder_form": "merged",
        "source_spm": tok["source_spm"],
        "target_spm": tok["target_spm"],
        "vocab": tok["vocab"],
        "vocab_size": int(tok["vocab_size"]),
        "pad_id": int(gen["pad_token_id"]),
        "eos_id": int(gen["eos_token_id"]),
        "unk_id": int(tok["unk_token_id"]),
        "decoder_start_id": int(gen["decoder_start_token_id"]),
        # never chosen: the pad (chosen, it loops) and the UNKNOWN (a0.8.3 phase 4: the 2022 en→zh wrote it on plain sentences,
        # every en→X model of 2022 for €, emoji and other characters it has no piece for, and the page showed " ⁇ ")
        "bar_ids": _barred(gen.get("bar_from_output") or [gen["pad_token_id"]], tok["unk_token_id"]),
        "target_token": d.get("target_token") or "",
        "target_token_id": d.get("target_token_id") if d.get("target_token") else None,
        "layers": int(mod["decoder_layers"]),
        "heads": int(mod["attention_heads"]),
        "head_dim": int(mod["head_dim"]),
        "d_model": int(mod["d_model"]),
        "max_len": int(gen["max_length"]),
        "max_ratio": MAX_RATIO,
        "max_extra": MAX_EXTRA,
        "beams": BEAMS,
        "no_repeat_ngram": NO_REPEAT_NGRAM,
    }


def files(a, b):
    """What the page-side adapter hands the app: the model's folder relative to Parseh's home on the device, and
    its spec."""
    folder = folder_of(a, b)
    return {"model": "mt/%s/%s" % (ID, folder), "spec": spec(folder, "%s-%s" % (a, b))}


def licences():
    """The licences page's entry for each model this provider can get: [(title, what, whose, licence key)]."""
    out = []
    for folder, pin in sorted(opusmtpins.PINS.items()):
        dirs = ", ".join("%s → %s" % tuple(languages.get_or_default(c).name for c in d.split("-"))
                         for d in pin["directions"])
        out.append(("OPUS-MT · %s" % folder,
                    "%s, in <code>mt/%s/%s/</code>, run by the Parseh app." % (
                        dirs, ID, folder),
                    "Helsinki-NLP (OPUS-MT, Tatoeba-MT); converted to ONNX, 8-bit, by Parseh as %s" % (REPO % folder),
                    LICENCES[pin["licence"]]))
    return out


def status(say=print):
    say("OPUS-MT's large models, in %s/ (run by the Parseh app)" % os.path.relpath(mt_dir(), ROOT))
    say("")
    for folder, pin in sorted(opusmtpins.PINS.items()):
        dirs = " ".join(pin["directions"])
        state = ("here" if whole(folder) else "can be got" if published(folder) else "not published yet")
        say("  %-36s %-18s %7.1f MB  %s" % (folder, dirs, _pinned_bytes(folder) / 1e6, state))


def main():
    p = argparse.ArgumentParser(prog="getopusmt", description=__doc__.splitlines()[0])
    p.add_argument("src", nargs="?")
    p.add_argument("dst", nargs="?", default="en")
    a = p.parse_args()
    if not a.src:
        status()
        return 0
    build(a.src, a.dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
