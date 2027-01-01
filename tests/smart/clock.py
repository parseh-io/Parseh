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

THREADS.  A thread of Parseh's own that sleeps wakes at its hour when the clock is moved past it, and rest() is till every
one of them waits: so a job beside a request is always as far as its hour says, on any computer.  The test's thread waiting
for another (join, an Event, a Condition, a queue) moves the clock by itself when every other thread waits, to the hour
the first of them wakes at; a wait with a limit runs out when the CLOCK reaches it, never because a computer is slow.  A
wait that nobody is there to end, asked by a page, is a question kept open (scene.py).
"""
import concurrent.futures.thread as _pool
import datetime as _dt
import sys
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
    """Later, at once.  Every thread that sleeps until an hour in between wakes AT that hour and is let run till it sleeps
    or ends, before the clock goes on: what a job does second by second it does second by second here."""
    if seconds < 0:
        raise ValueError("a clock goes forward: set() puts it anywhere")
    end = _now[0] + int(seconds * 1000000)
    if _th.current_thread() is mover() and others():
        while True:
            rest()
            hours = [h for h in (r[0] for r in list(_at_rest.values())) if h is not None and h <= end]
            if not hours:
                break
            _now[0] = max(_now[0], min(hours))
            _tell()
    _now[0] = max(_now[0], end)
    _tell()
    if _th.current_thread() is mover() and others():
        rest()


def _tell():
    with _moved:
        _moved.notify_all()


def ended(before, seconds=120):
    """The threads started since `before` (what threading.enumerate() was) end, by this clock: each is let run to its end, and
    who waits for an hour has it, up to so many seconds on. -> those that are left: they wait for what does not come."""
    end = _now[0] + int(seconds * 1000000)
    while True:
        rest()
        left = [t for t in others() if t not in before]
        hours = [h for h in (_at_rest.get(t, (None,))[0] for t in left) if h is not None and h <= end]
        if not left or not hours:
            return left
        move(max(1, min(hours) - _now[0]) / 1000000)


STOP = 30                                       # real seconds after which a thread that never rests is a red
_moved = _th.Condition()
_SUBMIT = _pool.ThreadPoolExecutor.submit
_WAIT, _JOIN, _NOTIFY = _th.Condition.wait, _th.Thread.join, _th.Condition.notify
_told = [0]                                     # how often one woke another: threads are looked at one after the other, and one looked
                                                # at already may be woken by one that waits by the time it is looked at itself
_at_rest = {}                                   # thread -> (the hour it wakes at or None, what says it still waits)
nobody = [None]                                 # what to raise for a wait nobody can end (scene.py), or None
asked = [frozenset()]                           # the threads there were when that question was asked
mover = _th.main_thread                         # the thread whose waiting moves the clock: the test's own


def _waits(t):
    """Whether this thread waits: for an hour, for another, or, a pool's worker, for work."""
    if t.ident is None:
        return False
    r = _at_rest.get(t)
    if r:
        return r[1]() and (r[0] is None or _now[0] < r[0])
    f = sys._current_frames().get(t.ident)
    return bool(f and f.f_code.co_name == "_worker" and f.f_code.co_filename.endswith("concurrent/futures/thread.py") and
                f.f_lineno in _get_lines(f.f_code) and not _given.get(id(f.f_locals.get("work_queue"))) and
                not _closed(f.f_locals.get("executor_reference")))


def _closed(pool):
    """Whether a worker's pool is closed, or gone: the word to end is in its queue, and the worker that has not had its turn
    yet is at the line where it waits, on its way out (a0.8.11: a pool just closed was "a wait that nobody can end")."""
    pool = pool and pool()
    return pool is None or pool._shutdown


_given = {}                                     # a pool's queue -> what it was given to do and no worker has begun: one that has just
                                                # taken it is still at the line where it waited for it


def _submit(self, fn, /, *a, **k):
    q = id(self._work_queue)

    def begun(*a, **k):
        _given[q] -= 1
        return fn(*a, **k)
    _given[q] = _given.get(q, 0) + 1
    _told[0] += 1
    try:
        f = _SUBMIT(self, begun, *a, **k)
    except BaseException:
        _given[q] -= 1
        raise
    f.add_done_callback(lambda f: f.cancelled() and _given.__setitem__(q, _given[q] - 1))
    return f


def _get_lines(code, _known={}):                # noqa: B006 -- kept on purpose
    """The lines of the pool's worker where it waits for work (work_queue.get)."""
    if code not in _known:
        import inspect
        text, first = inspect.getsourcelines(code)
        _known[code] = {first + i for i, x in enumerate(text) if "work_queue.get(" in x}
    return _known[code]


def others():
    me = _th.current_thread()
    return [t for t in _th.enumerate() if t is not me]          # one that is being started counts: it is not at rest


def rest():
    """Till every other thread waits: what runs beside a request has run as far as it goes at this hour."""
    t0 = REAL["perf_counter"]()
    while True:
        told = _told[0]
        busy = [t for t in others() if not _waits(t)]
        if not busy and told == _told[0]:
            return
        _tell()                                 # (an hour may have come by a reading of the clock, which wakes nobody)
        REAL["sleep"](0.0005)
        if REAL["perf_counter"]() - t0 > STOP:
            raise RuntimeError("never at rest: %s" % ([t.name for t in busy] or "they wake each other"))


def _sleep(seconds):
    me = _th.current_thread()
    if me is mover():
        return move(max(0, seconds))
    until = _now[0] + int(max(0, seconds) * 1000000)
    _at_rest[me] = (until, lambda: True)
    try:
        with _moved:
            while _now[0] < until:
                _WAIT(_moved, 0.5)
    finally:
        _at_rest.pop(me, None)


def _on_its_way(rest_of, one):
    """Whether what a page's question waits for is work of its own that has its hour: a pool's worker, or the thread `one` it
    joins, begun since it was asked, which wakes by itself (a paired computer that says nothing is given its seconds so).  That
    is an answer that takes a while, not a wait for news."""
    return any(_at_rest.get(t, (None,))[0] is not None for t in rest_of
               if t not in asked[0] and (t is one or getattr(t, "_target", None) is _pool._worker))


def _until(done, limit, held=None, one=None):
    """The main thread waits: `done()` really waits a moment and says whether it is over.  `held`, the Condition whose lock
    it holds, is let go while the clock moves, as a real wait lets it go: who is to end the wait may need it."""
    end = None if limit is None else _now[0] + int(limit * 1000000)
    t0 = REAL["perf_counter"]()
    while not done():
        rest_of = others()
        told = _told[0]
        if all(_waits(t) for t in rest_of) and told == _told[0]:
            if done():
                return True
            if nobody[0] and not _on_its_way(rest_of, one):      # a page's question: its answer is not in this moment (scene.py)
                raise nobody[0]()
            hours = [h for h in ([_at_rest.get(t, (None,))[0] for t in rest_of] + [end]) if h is not None]
            if not hours:
                raise RuntimeError("a wait that nobody can end")
            lock = held._release_save() if held is not None else None
            try:
                move(max(0, min(hours) - _now[0]) / 1000000)
            finally:
                if held is not None:
                    held._acquire_restore(lock)
            if end is not None and _now[0] >= end:
                return done()
        elif end is not None and _now[0] >= end:
            return done()
        elif REAL["perf_counter"]() - t0 > STOP:        # held by a plain lock, say: it neither works nor waits for an hour
            raise RuntimeError("never at rest: %s" % [t.name for t in rest_of if not _waits(t)])
        else:
            continue
        t0 = REAL["perf_counter"]()
    return True


def _wait(self, timeout=None):
    me = _th.current_thread()
    if self is _moved or timeout is not None and timeout <= 0:
        return _WAIT(self, timeout)
    if me is mover():
        told = [False]
        self.__dict__.setdefault("_smart", []).append(told)
        try:
            return _until(lambda: told[0] or _WAIT(self, 0.002), timeout, self)
        finally:
            self._smart[:] = [x for x in self._smart if x is not told]
    # a thread of Parseh's own: it waits for a word or for an hour of THIS clock
    told = [False]
    until = None if timeout is None else _now[0] + int(timeout * 1000000)
    n = self.__dict__.setdefault("_smart", [])
    n.append(told)
    _at_rest[me] = (until, lambda: not told[0])
    try:
        while not told[0]:
            if until is not None and _now[0] >= until:
                return False
            if _WAIT(self, 0.002):
                return True
        return True
    finally:
        _at_rest.pop(me, None)
        n[:] = [x for x in n if x is not told]


def _notify(self, n=1):
    _told[0] += 1
    for told in [x for x in self.__dict__.get("_smart", []) if not x[0]][:n]:
        told[0] = True                          # it is about to run: nobody takes it for waiting
    return _NOTIFY(self, n)


def _notify_all(self):
    _notify(self, max(1, len(self._waiters), len(self.__dict__.get("_smart", []))))


def _join(self, timeout=None):
    me = _th.current_thread()
    if timeout is not None and timeout <= 0:
        return _JOIN(self, 0)
    if me is not mover():
        until = None if timeout is None else _now[0] + int(timeout * 1000000)
        _at_rest[me] = (until, self.is_alive)
        try:
            while self.is_alive() and not (until is not None and _now[0] >= until):
                _JOIN(self, 0.002)
            return None
        finally:
            _at_rest.pop(me, None)

    def done():
        _JOIN(self, 0.002)
        return not self.is_alive()
    _until(done, timeout, one=self)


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
    _th.Condition.wait, _th.Condition.notify, _th.Condition.notify_all, _th.Thread.join = _wait, _notify, _notify_all, _join
    _pool.ThreadPoolExecutor.submit = _submit
    _t.localtime = lambda s=None: REAL["localtime"](now() if s is None else s)
    _t.gmtime = lambda s=None: REAL["gmtime"](now() if s is None else s)
    _t.strftime = lambda f, t=None: REAL["strftime"](f, _t.localtime() if t is None else t)
    _t.ctime = lambda s=None: REAL["ctime"](now() if s is None else s)
    _dt.datetime, _dt.date = datetime, date
