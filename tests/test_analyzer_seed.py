# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ANALYZERS' PROGRAM ANSWERS THE SAME ACROSS STARTS (a0.8.7, core): lib/getanalysis.py starts lib/analyzerworker.py
with a fixed hash seed.  Farahidi (Arabic) took the first of its tied lemmas in an order that follows Python's string
hash, so the same word was read خَيْمَة (tent) in one start and خَيَّمَ (to camp) in the next, and the glossing of the
sentence with it.  `-I` had kept the person's environment out and ignored PYTHONHASHSEED with it; the program now
starts with -s -P (no user site, no current directory on the path) and an environment of its own: the caller's
without any PYTHON* variable, PYTHONHASHSEED=0 added.  Every analyzer in that program answers the same in every start.

SET-UP: the bare twin (WhatTheProgramIsStartedWith) needs nothing installed; AcrossStarts needs the Arabic analyzer
installed (needs_analyzer "ar") and starts the program four times."""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib"), HERE]

import getanalysis  # noqa: E402
from installed import needs_analyzer  # noqa: E402

WORDS = ("خيمته", "بلدتك")       # the lookup lane's two examples: each read two ways across starts before


class WhatTheProgramIsStartedWith(unittest.TestCase):
    """Nothing installed: what Popen is handed, the caller's environment full of PYTHON* variables."""

    def started(self, caller_env):
        got = {}

        def popen(args, **kw):
            got["args"], got["env"] = list(args), kw.get("env")
            return mock.Mock(poll=lambda: None)
        with mock.patch.dict(os.environ, caller_env), mock.patch.object(subprocess, "Popen", popen):
            w = getanalysis._Worker()
            w._start()
        return got

    def test_a_fixed_seed_and_nothing_of_the_persons_python_environment(self):
        got = self.started({"PYTHONHASHSEED": "7", "PYTHONPATH": "/somewhere", "PYTHONSTARTUP": "/x.py",
                            "PYTHONUSERBASE": "/u", "PARSEH_KEEP": "1"})
        self.assertIsNotNone(got["env"], "the program is given an environment of its own")
        py = {k: v for k, v in got["env"].items() if k.startswith("PYTHON")}
        self.assertEqual(py, {"PYTHONHASHSEED": "0"})
        self.assertEqual(got["env"].get("PARSEH_KEEP"), "1", "the rest of the environment is kept")

    def test_the_flags_keep_what_isolated_mode_kept_but_the_seed(self):
        args = self.started({})["args"]
        self.assertNotIn("-I", args, "-I ignores PYTHONHASHSEED")
        self.assertNotIn("-E", args, "-E ignores PYTHONHASHSEED")
        flags = args[1:args.index(getanalysis.WORKER)]
        self.assertTrue({"-s", "-P"} <= set(flags), flags)

    def test_a_program_started_so_has_the_seed_no_user_site_and_no_unsafe_path(self):
        # the same command and environment, with a few lines of its own in place of the worker: sys.flags and sys.path
        cmd, env = getanalysis.worker_command(), getanalysis.worker_env()
        probe = "import json, sys; print(json.dumps([sys.flags.hash_randomization, sys.flags.no_user_site, " \
                "sys.flags.safe_path, sys.flags.ignore_environment, sys.path[0]]))"
        flags = cmd[1:cmd.index(getanalysis.WORKER)]
        with mock.patch.dict(os.environ, {"PYTHONHASHSEED": "7", "PYTHONPATH": HERE}):
            out = subprocess.run([sys.executable] + flags + ["-c", probe], env=getanalysis.worker_env(),
                                 capture_output=True, text=True, cwd=HERE, check=True).stdout
        rand, nosite, safe, ignore, first = json.loads(out)
        print("\n  sys.flags of a program started so: hash_randomization=%s no_user_site=%s safe_path=%s "
              "ignore_environment=%s; sys.path[0]=%r" % (rand, nosite, safe, ignore, first))
        self.assertEqual([rand, nosite, safe], [0, 1, True])
        self.assertNotEqual(first, "", "the current directory is not on the path")
        self.assertNotIn(HERE, out.split("]")[0].split(",")[-1], "the caller's PYTHONPATH did not reach it")
        self.assertIn("PYTHONHASHSEED", env)


class AcrossStarts(unittest.TestCase):
    """The Arabic analyzer installed: the program started four times, two words asked each time."""

    def setUp(self):
        needs_analyzer(self, "ar")
        import analyzer
        self.analyzer = analyzer

    def choices(self):
        self.analyzer._CACHE.clear()            # the server keeps answers: each start must be asked itself
        out = []
        for t in WORDS:
            r = self.analyzer.analyze("ar", t)
            w = r.tokens[0].words[0]
            out.append((t, w.lemma, w.upos))
        getanalysis.WORKER_PROGRAM.stop()       # the next ask starts a new program
        return out

    def test_the_same_choice_in_every_start_whatever_the_callers_seed(self):
        seen = [self.choices() for _ in range(3)]
        with mock.patch.dict(os.environ, {"PYTHONHASHSEED": "12345"}):
            seen.append(self.choices())
        print("\n  " + " / ".join("%s %s %s" % c for c in seen[0]))
        self.assertEqual([s for s in seen if s != seen[0]], [], seen)


if __name__ == "__main__":
    unittest.main()
