# SPDX-License-Identifier: GPL-3.0-or-later
"""A MODULE LOADED THE FIRST TIME IT IS USED (a0.7.5 P2, docs/responsive.md).

On a slow device `import serve` took more than a second, most of it in modules a first page never needs: the
studio, its decks and exports, LaTeX, the analyzers.  Two ways to put one off, both keeping every `module.attr` of
the code that uses it working unchanged:

    mod = lazymod.module("decks")
        the real module object, put in sys.modules at once and run the first time any attribute of it is read
        (importlib's LazyLoader) -- `mod is sys.modules["decks"]` holds, and `import decks` elsewhere gets the same
        object.  Where this Python's LazyLoader is not safe between threads (before 3.12), it is imported at once.

    thing = lazymod.Later(load, name)
        a stand-in for something that is not a module by name -- the studio, loaded from its file -- whose
        `load()` runs once, under a lock, the first time an attribute is read or set; every attribute after that
        is the loaded object's.

`pending(x)` says whether either has not been loaded yet (the start's measurements, tests/responsive_bench.py);
`loaded_names()` lists the modules really run (a lazy one waiting in sys.modules is not), for the budget
tests/smart/journey/app-start.mjs holds `import serve` to.
"""

import importlib.util
import sys
import threading
import types

_LAZY_TYPE = getattr(importlib.util, "_LazyModule", None)


def _safe():
    """LazyLoader takes a lock around the load from Python 3.12 (one thread loads, the others wait)."""
    return _LAZY_TYPE is not None and sys.version_info >= (3, 12)


def module(name):
    """`name`, run on its first use -> the module (see the module's docstring)."""
    have = sys.modules.get(name)
    if have is not None:
        return have
    if not _safe():
        return importlib.import_module(name)
    try:
        spec = importlib.util.find_spec(name)
        if spec is None or spec.loader is None or not hasattr(spec.loader, "exec_module"):
            return importlib.import_module(name)
        loader = importlib.util.LazyLoader(spec.loader)
        spec.loader = loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        loader.exec_module(mod)
    except (ImportError, TypeError, ValueError, AttributeError):
        # a loader LazyLoader cannot wrap (an app's own importer may be one): imported at once, as before
        if type(sys.modules.get(name)) is _LAZY_TYPE:
            del sys.modules[name]
        return importlib.import_module(name)
    if "lock" not in (spec.loader_state or {}):
        # a LazyLoader without its lock: run it now rather than risk two threads loading it at once
        getattr(mod, "__name__")
    return mod


class Later(object):
    """A stand-in loaded by `load()` on first use (see the module's docstring)."""

    def __init__(self, load, name):
        object.__setattr__(self, "_later", {"load": load, "name": name, "obj": None, "lock": threading.RLock()})

    def _get(self):
        st = object.__getattribute__(self, "_later")
        obj = st["obj"]
        if obj is not None:
            return obj
        with st["lock"]:
            if st["obj"] is None:
                st["obj"] = st["load"]()
            return st["obj"]

    def _lazy_pending(self):
        return object.__getattribute__(self, "_later")["obj"] is None

    def __getattr__(self, attr):
        return getattr(self._get(), attr)

    def __setattr__(self, attr, value):
        setattr(self._get(), attr, value)

    def __delattr__(self, attr):
        delattr(self._get(), attr)

    def __repr__(self):
        st = object.__getattribute__(self, "_later")
        return "<%s, %s>" % (st["name"], "not loaded yet" if st["obj"] is None else "loaded")


def pending(x):
    """True while `x` (a module from module(), or a Later) has not been loaded."""
    # type(), never isinstance(): isinstance reads __class__, and reading anything of a lazy module loads it
    t = type(x)
    if issubclass(t, Later):
        return x._lazy_pending()
    return _LAZY_TYPE is not None and t is _LAZY_TYPE


def loaded_names():
    """The names of the modules in sys.modules that have really run."""
    return sorted(n for n, m in list(sys.modules.items())
                  if issubclass(type(m), types.ModuleType) and not pending(m))
