# SPDX-License-Identifier: GPL-3.0-or-later
"""What the function tests of the Words door share (scene.LOADED["words-rules"])."""
import contextlib
import copy
import re

class Look:
    """Several things read of one answer, said as one check: a red shows each that is not as it should be."""
    def __init__(self):
        self.bad, self.n, self.under = [], 0, []

    def _add(self, ok, seen, msg=""):
        self.n += 1
        if not ok:
            at = " ".join([*self.under, str(msg)]).strip()
            self.bad.append(("%d. %s: %s" % (self.n, at, seen)) if at else "%d. %s" % (self.n, seen))

    def eq(self, got, want, msg=""):
        self._add(got == want, "got %r, want %r" % (got, want), msg)

    def ok(self, v, msg=""):
        self._add(bool(v), "got %r" % (v,), msg)

    def has(self, part, whole, msg=""):
        self._add(part in whole, "%r is not in %r" % (part, whole), msg)

    def lacks(self, part, whole, msg=""):
        self._add(part not in whole, "%r is in %r" % (part, whole), msg)

    def fail(self, msg=""):
        raise AssertionError(msg)

    @contextlib.contextmanager
    def raises(self, kind, saying="", msg=""):
        """What must be refused.  -> as unittest's: .exception, once it is over."""
        e = Refusal()
        try:
            yield e
        except kind as x:
            e.exception = x
            self._add(re.search(saying, str(x)), "it said %r" % str(x), msg)
        else:
            self._add(False, "nothing was refused", msg)

    raises_saying = raises

    @contextlib.contextmanager
    def sub(self, *what, **more):
        self.under.append(" ".join([str(x) for x in what] + ["%s=%s" % kv for kv in more.items()]))
        try:
            yield
        finally:
            self.under.pop()

    def said(self, t, name):
        t.ok(self.n and not self.bad, name, "\n".join(self.bad) or "nothing was read")


class Refusal:
    exception = None


class Case:
    """What the tests of one kind stand on: setUp() before each, tearDown() and what after() was given once it is over."""
    def __init__(self, t):
        self.t, self.look, self.tmp, self.last = t, Look(), str(t.tmp), []

    def setUp(self):
        pass

    def tearDown(self):
        pass

    def after(self, fn, *a, **k):
        self.last.append(lambda: fn(*a, **k))

    def put(self, *patches):
        """Stand-ins (mock.patch), taken away when the test is over."""
        for p in patches:
            p.start()
            self.after(p.stop)


def on(kind):
    """@test("...") @on(Kind) def _(t, me): what the test reads with me.look is said as one check."""
    def put(fn):
        def run(t):
            me = kind(t)
            try:
                me.setUp()
                fn(t, me)
                if me.look.n:
                    me.look.said(t, "each thing it reads is as it should be")
            finally:
                try:
                    me.tearDown()
                finally:
                    for f in reversed(me.last):
                        f()
        return run
    return put
