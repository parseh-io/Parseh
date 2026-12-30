# SPDX-License-Identifier: GPL-3.0-or-later
"""How long sync rests after a change made here (lib/synclog.py, lib/syncexchange.py): the two seconds a person really gets.  The computers of
tests/smart/two/ rest less (two/install.py): here Parseh's own are held, so that nobody shortens them with the tests'."""
from fn import test


@test("the rests after a change made here")
def _(t):
    import syncexchange
    import synclog
    t.eq(synclog.start.__defaults__, (None, 2.0), "a change is written into the log 2 s after the last touch")
    t.eq(syncexchange.CHANGE_DEBOUNCE, 5.0, "and the partners are synced with 5 s after it")
