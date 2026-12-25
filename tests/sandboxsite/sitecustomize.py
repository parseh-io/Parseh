# SPDX-License-Identifier: GPL-3.0-or-later
"""Every Python a test starts is in the test's sandbox (tests/sandbox.py): this file is first on PYTHONPATH while
PARSEH_SANDBOX is set.  It installs the hook, then runs the sitecustomize it hides, if there is one."""
import importlib.machinery
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
if os.environ.get("PARSEH_SANDBOX"):
    try:
        if "sandbox" not in sys.modules:
            _spec = importlib.util.spec_from_file_location("sandbox", os.path.join(os.path.dirname(_here),
                                                                                 "sandbox.py"))
            _m = importlib.util.module_from_spec(_spec)
            sys.modules["sandbox"] = _m
            _spec.loader.exec_module(_m)
        sys.modules["sandbox"].install(os.environ["PARSEH_SANDBOX"])
    except Exception as e:                                # a broken hook must say so, never pass in silence
        sys.stderr.write("tests/sandboxsite: the sandbox was not installed: %r\n" % (e,))
        raise

# the tests' sys.path, in one place (tests/paths.py): every Python the runner starts, a test's own programs too
try:
    _pspec = importlib.util.spec_from_file_location("paths", os.path.join(os.path.dirname(_here), "paths.py"))
    _pm = importlib.util.module_from_spec(_pspec)
    _pspec.loader.exec_module(_pm)
    _pm.put()
    sys.modules.setdefault("paths", _pm)
except Exception as e:                                    # never in silence
    sys.stderr.write("tests/sandboxsite: the tests' paths were not set: %r\n" % (e,))
    raise

_rest = [p for p in sys.path if os.path.abspath(p or ".") != _here]
_spec = importlib.machinery.PathFinder.find_spec("sitecustomize", _rest)
if _spec is not None and _spec.origin and os.path.abspath(_spec.origin) != os.path.abspath(__file__):
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules["sitecustomize"] = _mod
    _spec.loader.exec_module(_mod)
