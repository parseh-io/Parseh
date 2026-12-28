"""A test's own "nothing is installed": the dictionaries or the translators pinned off for one test.

A run may show the copy's installs (tests/sandbox.py, `--setup full`), so a test whose words say "no translator on this
computer" or "the recogniser hears the clip once" must make that so itself; it was true by luck in a copy that has none
(T2 of TODOs/PROMPT-a0.8.8-tests-cost.md: seven of the full set-up's old reds). Each is a folder of the test's own,
empty, put back at the test's end.

    noinstalls.translators(self)     no translator, the Mozilla ones and the synthetic ones included
    noinstalls.dictionaries(self)    no dictionary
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
