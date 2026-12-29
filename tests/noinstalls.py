# SPDX-License-Identifier: GPL-3.0-or-later
"""A test's own "nothing is installed": the dictionaries or the translators pinned off for one test.

A run may show the copy's installs (tests/sandbox.py, `--setup full`), so a test whose words say "no translator on this
computer" or "the recogniser hears the clip once" must make that so itself; it was true by luck in a copy that has none
(T2 of TODOs/PROMPT-a0.8.8-tests-cost.md: seven of the full set-up's old reds). Each is a folder of the test's own,
empty, put back at the test's end.

    noinstalls.translators(self)     no translator, the Mozilla ones and the synthetic ones included
    noinstalls.dictionaries(self)    no dictionary
    noinstalls.words()               a context: this Python cuts no Japanese and no Chinese into words
    noinstalls.models(tmp)           in a harness, for its whole process: no word analyzer, no model, no speech program,
                                     none of the translators (the harness's own dictionary and corpus are its own to set)
"""

import os
import shutil
import sys
import tempfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))


def _empty(test, what, *modules):
    folder = tempfile.mkdtemp(prefix="parseh-no-%s-" % what)
    test.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    for module, name in modules:
        held = mock.patch.object(module, name, folder)
        held.start()
        test.addCleanup(held.stop)
    return folder


def translators(test):
    import getmt
    import getsyn
    import translators as seam
    return _empty(test, "mt", (seam, "MT_DIR"), (getmt, "MT_DIR"), (getsyn, "MT_DIR"))


def dictionaries(test):
    import lookup
    return _empty(test, "dict", (lookup, "DICT_DIR"))


def words():
    """This Python without SudachiPy, spacy-pkuseg and pypinyin, whatever it has: lib/segmenter.py answers no."""
    import segmenter
    return mock.patch.object(segmenter, "available", lambda _code: False)


def models(tmp):
    import getanalysis
    import getmt
    import getsentmodel
    import getstt
    import getsyn
    import glossmodel
    import glossmodelsent
    import translators as seam
    none = os.path.join(str(tmp), "none")
    for module, name, what in ((getanalysis, "FOLDER", "analysis"), (getsentmodel, "FOLDER", "sentmodel"),
                               (glossmodel, "FOLDER", "glossmodel"), (glossmodelsent, "FOLDER", "glossmodel"),
                               (getstt, "STT_DIR", "stt"), (seam, "MT_DIR", "mt"), (getmt, "MT_DIR", "mt"),
                               (getsyn, "MT_DIR", "mt")):
        setattr(module, name, os.path.join(none, what))
        os.makedirs(os.path.join(none, what), exist_ok=True)
    glossmodel.WRITING = os.path.join(glossmodel.FOLDER, "writing.json")
