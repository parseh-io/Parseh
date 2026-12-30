# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ADD PAGE'S SPEECH TO TEXT (/youtube/add/), each scene a computer: what is installed there (scenes/speech-door.py's), films of a few seconds, and the
transcription's own worker on the test's clock (scenes/speech-worker.py)."""
import json

from door import ROOT
from scene import LOADED, scene


def of(name):
    return LOADED["speech-" + name]


def library(tree):
    (tree / "root" / "youtube" / "videos").mkdir(parents=True, exist_ok=True)
    (tree / "root" / "youtube" / "lib").symlink_to(ROOT / "youtube" / "lib")


def adding(name, runtime="ready", models=("turbo", "large"), opens="/youtube/add/?src=film&by=empty", chosen=None, **more):
    @scene("speech-adding/" + name)
    def _(s):
        s.door(library)
        door, worker = of("door"), of("worker")
        import filmkind
        import getstt
        import ytpages
        filmkind.probe = lambda path: {"video": True, "audio": True, "acodec": "", "seconds": worker.long(path)}      # what a look at the film says
        door.WORLD.update(stt=s.tree / "stt", card="none", why="")
        getstt.STT_DIR = str(s.tree / "stt")
        import lmlikelihoodconfig
        lmlikelihoodconfig.runtime_status = lambda config: {"available": False, "say": "No model runtime in this test."}
        getstt._run_probe = lambda timeout=30: dict(door.CARDS[door.WORLD["card"]])
        door.lay(runtime, **dict.fromkeys(models, "ready"))
        import speechconfig
        for code, model in (chosen or {}).items():
            speechconfig.select(code, model)
        worker.put()
        worker.at_work(**more)
        ytpages.oembed_why = lambda vid: ({"title": "A video", "channel": "A channel"}, "")
        s.note("films", [worker.film(s.tree / "films" / ("film-%d.mp4" % n), n) for n in (3, 4, 6)])
        s.opens(opens)

    def installed(words, runtime, *models):
        @_.later(words)
        def _go(_s):
            of("door").lay(runtime, **dict.fromkeys(models, "ready"))
    installed("both models are there", "ready", "turbo", "large")
    installed("the turbo model alone", "ready", "turbo")
    installed("the large model alone", "ready", "large")
    installed("nothing is installed", "absent")
    installed("the program alone", "ready")

    def card(words, which):
        @_.later(words)
        def _go(_s):
            import getstt
            of("door").WORLD["card"] = which
            getstt.hardware(refresh=True)
    card("a card that is not ready", "found-not-ready")
    card("a card that is ready", "ready")
    card("no card", "none")

    def works(words, **cfg):
        @_.later(words)
        def _go(_s):
            of("worker").at_work(**cfg)
    works("it hears nothing", segments=[])
    works("it is slow", delay=30, load_delay=1)
    works("it takes its time", delay=2, load_delay=2)
    works("the card fails it", cuda_load_error="boom", delay=2, load_delay=2)

    @_.later("what is left of the sound")
    def _left(s):
        folder = s.tree / "stt" / "tmp"
        return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []

    @_.later("the reviews put off")
    def _put_off(_s):
        import asrpending
        folder = asrpending.folder()
        return [[p.stem, json.loads(p.read_text(encoding="utf-8"))["job"]["review_draft"]] for p in sorted(folder.glob("*.json"))] if folder.is_dir() else []

    @_.later("Parseh was started again")
    def _started(_s):
        import sttjobs
        sttjobs.JOBS.clear()
        sttjobs.TOMBS.clear()

    @_.later("Whisper knows no Hindi")
    def _hindi(_s):
        import getstt
        getstt.WHISPER_LANGUAGES = frozenset(getstt.WHISPER_LANGUAGES) - {"hi"}
    return _


adding("installed", delay=2, load_delay=2)
adding("not installed", runtime="absent", models=())
adding("one doubted word", segments=[[0, 2, " سلام دنیا"], [2.5, 3, " خداحافظ"]], word_evidence={"دنیا": {"score": .2}})
adding("two doubted words", segments=[[0, 4, " loro anno detto strano"]], word_evidence={"anno": {"score": .2}, "strano": {"score": .2}},
       second_pass=[{"segments": [[0, 4, " loro hanno detto strano"]], "delay": 2}, {"segments": [[0, 4, " loro anno detto strana"]], "delay": 2}])
adding("models of a language", models=("turbo", "large", "fa_fast", "fa_accuracy", "hi_accuracy", "it_turbo"), chosen={"fa": "fa-fast", "hi": "hi-accuracy"})
