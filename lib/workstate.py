# SPDX-License-Identifier: GPL-3.0-or-later
"""Live device work. Readers never take an exchange, job or filesystem lock."""
import contextlib
import threading
import time
import uuid

import synclog

_active = {}
_results = {}
_remote = {}
_epoch = uuid.uuid4().hex
_revision = 0


def _changed():
    global _revision
    _revision += 1
    _condition.notify_all()


_condition = threading.Condition()


class Work:
    def __init__(self, what, partner, **fields):
        self.home = synclog.home()
        self.key = object()
        self.fields = dict(what=what, partner=partner, kind="", title="", done=0, total=0,
                           bytes_done=0, bytes_total=0)
        self.fields.update(fields)
        self.update()

    def update(self, **fields):
        with _condition:
            if self.key in _active and all(self.fields.get(k) == v for k, v in fields.items()):
                return
            self.fields.update(fields)
            _active[self.key] = (self.home, self.fields)
            _changed()

    def close(self):
        with _condition:
            if _active.pop(self.key, None):
                _changed()


@contextlib.contextmanager
def working(what, partner, **fields):
    work = Work(what, partner, **fields)
    try:
        yield work
    finally:
        work.close()


def remote_chunk(partner, phase, item, have, size):
    """The other end of a transfer. A vanished caller cannot leave a busy indication behind."""
    if not isinstance(item, dict):
        return
    home = synclog.home()
    key = (home, partner, phase)
    with _condition:
        fields = {k: item.get(k) for k in ("kind", "title", "done", "total")}
        fields.update(what="sync", phase=phase, direction=phase, partner=partner, bytes_done=have, bytes_total=size)
        _remote[key] = (time.monotonic() + 32, fields)
        _changed()


def remote_end(partner, phase):
    with _condition:
        if _remote.pop((synclog.home(), partner, phase), None):
            _changed()



def direction(fields):
    """"receiving" or "sending": which way a sync record moves things, as seen from here."""
    d = fields.get("direction")
    if d in ("receiving", "sending"):
        return d
    return "sending" if fields.get("phase") == "sending" else "receiving"


def result(partner, line):
    with _condition:
        _results[(synclog.home(), partner)] = line
        _changed()


def snapshot(after=None):
    """An immediate snapshot, or a bounded wait for a change to a known cursor."""
    home = synclog.home()
    with _condition:
        def cursor():
            return '%s-%s' % (_epoch, _revision)
        if after == cursor():
            _condition.wait_for(lambda: after != cursor(), timeout=20)
        items = [dict(fields) for tree, fields in _active.values() if tree == home]
        now = time.monotonic()
        for key, (until, fields) in list(_remote.items()):
            if now > until:
                del _remote[key]
                _changed()
            elif key[0] == home:
                items.append(dict(fields))
        return dict(busy=bool(items), work=items, cursor=cursor(),
                    last={peer: line for (tree, peer), line in _results.items() if tree == home})
