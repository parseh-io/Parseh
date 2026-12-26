# SPDX-License-Identifier: GPL-3.0-or-later
"""A UNIT MODULE'S OWN TEMPORARY FOLDER, FOR ITS WHOLE LIFE, REMOVED WHEN IT ENDS.

    import modtemp
    tasks.STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")

A store a test's tearDown restores must never be restored to the checkout's (config/tasks/, config/glosspace.json), so
a module keeps one of its own for the whole module.  The folder is made under TMPDIR (the runner's sandbox, or the
system's /tmp in a plain run) and removed when the module's process ends.  tests/run.py fails a module that leaves
anything in its TMPDIR: a folder made at import and never removed stays in /tmp, a small memory disk, for good (329
of them in one day, a0.8.7).  A folder a single test makes is removed by that test (self.addCleanup(shutil.rmtree, d,
True)).
"""
import atexit
import os
import shutil
import tempfile


def folder(prefix):
    """A temporary folder for the process's whole life -> its path: under TMPDIR, removed when the process ends."""
    d = tempfile.mkdtemp(prefix=prefix, dir=os.environ.get("TMPDIR") or None)
    atexit.register(shutil.rmtree, d, True)
    return d
