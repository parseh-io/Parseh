# SPDX-License-Identifier: GPL-3.0-or-later
"""What the function tests of the Dictionary, the glosses and the languages share (scene.LOADED["dictionary-fn"])."""
import contextlib
import copy
import re

WAS = {}


def back(*modules):
    """Each module as it was read: the tests of a file share a process, and a stand-in of one is not the next one's."""
    for m in modules:
        if m not in WAS:
            WAS[m] = {k: copy.copy(v) if isinstance(v, (dict, list, set)) else v for k, v in vars(m).items() if not k.startswith("__")}
        for k in [k for k in vars(m) if k not in WAS[m] and not k.startswith("__")]:
            delattr(m, k)
        for k, v in WAS[m].items():
            now = vars(m).get(k)
            if isinstance(v, (dict, list, set)) and type(now) is type(v) and now is not v:
                if now != v:
                    now.clear()
                    now.extend(v) if isinstance(v, list) else now.update(v)
            else:
                setattr(m, k, v)


class Raised:
    raised = None

    def __str__(self):
        return str(self.raised)

    def __getattr__(self, name):
        return getattr(self.raised, name)


def patched(thing, name, value=None, **how):
    """unittest.mock's patch for the rest of the test: the runner puts every module back after it."""
    from unittest import mock
    setattr(thing, name, mock.Mock(**how) if how else value)


def patched_dict(d, new, clear=False):
    if clear:
        d.clear()
    d.update(new)


class Look:
    """Several things read of one answer, said as one check: a red shows each that is not as it should be."""
    def __init__(self):
        self.got, self.want = [], []

    def eq(self, got, want):
        try:                                # as it is now: what is kept by its name may change before it is said
            got, want = copy.deepcopy((got, want))
        except TypeError:
            pass
        self.got.append(got)
        self.want.append(want)

    def ne(self, got, other):
        if got == other:
            self.wrong.append('%r, twice' % (got,))

    def ok(self, v):
        self.eq(bool(v), True)

    def no(self, v):
        self.eq(bool(v), False)

    def has(self, part, whole):
        self.eq(part if part in whole else {"not in": whole}, part)

    def lacks(self, part, whole):
        self.eq({"has": part, "in": whole} if part in whole else "", "")

    @contextlib.contextmanager
    def raises(self, kind, words=None):
        """As refused(), for several lines at once: what was raised is read of what this gives."""
        held = Raised()
        try:
            yield held
        except kind as e:
            held.raised = e
        self.eq("raised" if held.raised is not None else "nothing was refused", "raised")
        if words is not None:
            self.eq(str(held) if not re.search(words, str(held)) else words, words)

    def refused(self, kind, fn, *a, **k):
        try:
            self.eq({"was let": fn(*a, **k)}, "refused")
        except kind as e:
            self.eq("refused", "refused")
            return e

    def said(self, t, name):
        bad = [i for i, (g, w) in enumerate(zip(self.got, self.want)) if g != w]
        t.eq([self.got[i] for i in bad], [self.want[i] for i in bad], name)
        if not self.got:
            t.ok(False, name)
