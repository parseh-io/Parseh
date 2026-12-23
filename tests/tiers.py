# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TIERS OF THE SUITES (a0.8.7, the tests reworked, section 4 and P3).

    lint       the static scan of the suites themselves                       every run, seconds
    gate       hermetic: nothing installed, no process, no clock assertion     before any merge, about 15 minutes
    full       the gate and real servers, processes, the sync pairs            before a release, about an hour
    installed  needs a named real part, from the copies kept for the tests     before a release, where the parts are
    timing     asserts on seconds                                              before a release, alone

Where a test says its tier, in order of precedence:
  * the test method:   @tiers.tier("timing")
  * its class:         @tiers.tier("installed", "dict:fa", "analysis:fa")
  * its module:        PARSEH_TIER = "installed" and PARSEH_PARTS = ("dict:fa",), module constants read from the
                       file's text, never by importing it;
  * the table beside the runner, tests/tiers_table.py (stage 1's first tagging, from the audit's inventory: data,
    not edits to the modules);
  * else "full".
A run of a tier runs what `runs(tier)` names: "full" holds the gate; "release" is the four.
"""
import ast
from pathlib import Path

TIERS = ("lint", "gate", "full", "installed", "timing")
DEFAULT = "full"
_RUNS = {"lint": {"lint"}, "gate": {"gate"}, "full": {"gate", "full"}, "installed": {"installed"},
         "timing": {"timing"}, "release": {"gate", "full", "installed", "timing"}}
ATTR = "__parseh_tier__"


def runs(tier):
    """The tiers a run of `tier` takes in -> set."""
    if tier not in _RUNS:
        raise ValueError("no tier %r: one of %s, or release" % (tier, ", ".join(TIERS)))
    return set(_RUNS[tier])


def _check(name):
    if name not in TIERS:
        raise ValueError("no tier %r: one of %s" % (name, ", ".join(TIERS)))


def tier(name, *parts):
    """Mark a test class or method with its tier (and, for "installed", the parts it needs)."""
    _check(name)
    for p in parts:
        if not isinstance(p, str) or ":" not in p:
            raise ValueError("a part is named kind:what, as dict:fa (tests/parts.py): %r" % (p,))

    def mark(obj):
        setattr(obj, ATTR, (name, tuple(parts)))
        return obj
    return mark


def of_test(test, default=(DEFAULT, ())):
    """A unittest.TestCase instance's tier -> (tier, parts): its method's mark, its class's, or `default`."""
    method = getattr(test, getattr(test, "_testMethodName", ""), None)
    for holder in (getattr(method, "__func__", method), type(test)):
        got = getattr(holder, ATTR, None) if holder is not None else None
        if got:
            return got
    return default


def _constants(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in ("PARSEH_TIER", "PARSEH_PARTS"):
            out[node.targets[0].id] = ast.literal_eval(node.value)
    return out


def of_module(path, table=None):
    """A module's own tier -> (tier, parts, where it came from: "marker", "table" or "default")."""
    if table is None:
        import tiers_table
        table = tiers_table.TABLE
    c = _constants(path)
    if "PARSEH_TIER" in c:
        _check(c["PARSEH_TIER"])
        return c["PARSEH_TIER"], tuple(c.get("PARSEH_PARTS") or ()), "marker"
    got = table.get(Path(path).name)
    if got:
        _check(got[0])
        return got[0], (), "table"
    return DEFAULT, (), "default"
