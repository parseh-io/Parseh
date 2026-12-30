# SPDX-License-Identifier: GPL-3.0-or-later
"""THE CLOCK A SMART TEST MOVES (a0.8.8).  Internal: under tests/, which no release carries.

    import clock
    clock.install()                  once, before any module of Parseh is imported (tests/smart/run.py does it)
    clock.set("2026-01-15T09:00:00") what time it is: UTC, and every run starts there
    clock.move(4)                    four seconds later, at once
    time.sleep(3)                    three seconds later, at once: nobody waits

time.time, time.monotonic, time.perf_counter, time.localtime, datetime.now and date.today all read it, for code that
imported the module and for code that imported the name.  Two reads in a row differ by a microsecond, as a real clock's
do, so what is ordered by its stamp keeps its order; nothing else moves it.

THREADS.  A thread of Parseh's own that sleeps wakes when the clock is moved past its hour.  The test's thread waiting
for another (join, an Event, a Condition, a queue) moves the clock by itself when every other thread sleeps, to the hour
the first of them wakes at; a wait with a limit runs out when the CLOCK reaches it, never because a computer is slow.  A
wait that nobody is there to end, asked by a page, is a question kept open (scene.py).
"""
import datetime as _dt
import threading as _th
import time as _t

START = "2026-01-15T09:00:00"
REAL = {k: getattr(_t, k) for k in ("time", "monotonic", "perf_counter", "sleep", "time_ns", "monotonic_ns", "perf_counter_ns",
                                    "localtime", "gmtime", "strftime", "ctime")}
REAL_TZSET = getattr(_t, "tzset", lambda: None)
_REAL_DT, _REAL_D = _dt.datetime, _dt.date
_EPOCH = _REAL_DT(1970, 1, 1, tzinfo=_dt.timezone.utc)
_now = [0]                                      # microseconds since 1970
_on = [False]


def set(iso=START):                             # noqa: A001 -- clock.set() is how it reads
    when = _REAL_DT.fromisoformat(iso)
    if when.tzinfo is None:
        when = when.replace(tzinfo=_dt.timezone.utc)
    _now[0] = int((when - _EPOCH) / _dt.timedelta(microseconds=1))


def move(seconds):
    if seconds < 0:
        raise ValueError("a clock goes forward: set() puts it anywhere")
    _now[0] += int(seconds * 1000000)
    if _asleep:
        with _moved:
            _moved.notify_all()


_moved = _th.Condition()
_WAIT, _JOIN = _th.Condition.wait, _th.Thread.join
_asleep = {}                                    # thread -> the hour it wakes at
nobody = [None]                                 # what to raise for a wait nobody can end (scene.py), or None


def _sleep(seconds):
    me = _th.current_thread()
    if me is _th.main_thread():
        return move(max(0, seconds))
    until = _now[0] + int(max(0, seconds) * 1000000)
    with _moved:
        _asleep[me] = until
        try:
            while _now[0] < until:
                _WAIT(_moved)
        finally:
            del _asleep[me]


def _others():
    me = _th.current_thread()
    return [t for t in _th.enumerate() if t is not me and t.is_alive()]


def _until(done, limit):
    """The main thread waits: `done()` really waits a moment and says whether it is over."""
    end = None if limit is None else _now[0] + int(limit * 1000000)
    while not done():
        others = _others()
        if not others or all(t in _asleep for t in others):
            if not others and nobody[0]:
                raise nobody[0]()
            hours = [h for h in ([_asleep.get(t) for t in others] + [end]) if h is not None]
            if not hours:
                raise RuntimeError("a wait that nobody can end")
            move(max(0, min(hours) - _now[0]) / 1000000)
            if end is not None and _now[0] >= end:
                return done()
        elif end is not None and _now[0] >= end:
            return done()
    return True


def _wait(self, timeout=None):
    if _th.current_thread() is not _th.main_thread():
        return _WAIT(self, timeout)
    if timeout is not None and timeout <= 0:
        return _WAIT(self, 0)
    return _until(lambda: _WAIT(self, 0.002), timeout)


def _join(self, timeout=None):
    if _th.current_thread() is not _th.main_thread():
        return _JOIN(self, timeout)
    if timeout is not None and timeout <= 0:
        return _JOIN(self, 0)

    def done():
        _JOIN(self, 0.002)
        return not self.is_alive()
    _until(done, timeout)


def now():
    _now[0] += 1
    return _now[0] / 1000000


def _aware():
    now()
    return _EPOCH + _dt.timedelta(microseconds=_now[0])


class _Is(type(_REAL_DT)):
    """isinstance and issubclass of the stand-in answer as the real class would."""
    def __instancecheck__(cls, x):
        return isinstance(x, cls.__mro__[1])

    def __subclasscheck__(cls, x):
        return issubclass(x, cls.__mro__[1])


class datetime(_REAL_DT, metaclass=_Is):
    @classmethod
    def now(cls, tz=None):
        d = _aware()
        return d.astimezone(tz) if tz else d.astimezone().replace(tzinfo=None)

    @classmethod
    def utcnow(cls):
        return _aware().replace(tzinfo=None)

    @classmethod
    def today(cls):
        return cls.now()


class date(_REAL_D, metaclass=_Is):
    @classmethod
    def today(cls):
        return _aware().astimezone().date()


def install():
    if _on[0]:
        return
    _on[0] = True
    set()
    _t.time = _t.monotonic = _t.perf_counter = now
    _t.time_ns = _t.monotonic_ns = _t.perf_counter_ns = lambda: int(now() * 1000000) * 1000
    _t.sleep = _sleep
    _th.Condition.wait, _th.Thread.join = _wait, _join
    _t.localtime = lambda s=None: REAL["localtime"](now() if s is None else s)
    _t.gmtime = lambda s=None: REAL["gmtime"](now() if s is None else s)
    _t.strftime = lambda f, t=None: REAL["strftime"](f, _t.localtime() if t is None else t)
    _t.ctime = lambda s=None: REAL["ctime"](now() if s is None else s)
    _dt.datetime, _dt.date = datetime, date
