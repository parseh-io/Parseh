# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A PROGRAM WOULD SAY, SAID BY A FUNCTION OF THE TEST'S (a0.8.8).  Internal: under tests/, which no release carries.

    with said(texpackages, return_value=mock.Mock(returncode=0, stdout="...")):      the module's subprocess.run
    with started(Popen):                                                             any subprocess.Popen

No program runs: a function test has the fork's guard over it as ever (fn.py).  A program that Parseh goes on talking to is models.py's."""
import subprocess
from unittest import mock


def said(module, **how):
    return mock.patch.object(module.subprocess, "run", **how)


def started(popen):
    return mock.patch.object(subprocess, "Popen", popen)
