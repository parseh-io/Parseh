# SPDX-License-Identifier: GPL-3.0-or-later
"""Which pages are sent with their list out of sight (lib/appholds.py waiting): a device's, with a computer paired, where a list is put in order."""
from unittest import mock

from fn import test


@test("a list waits only where a computer is paired")
def _(t):
    import appholds
    lists = ["/m/books/", "/m/videos/", "/m/videos/a-channel/", "/studio/", "/exercises/", "/words/"]
    others = ["/", "/m/videos/add/", "/m/books/add/", "/studio/doc/x", "/exercises/deck/persian/x/", "/words/it-en/", "/books/persian/x/reader/"]
    with mock.patch.object(appholds, "_partners", lambda: []):
        t.eq([p for p in lists + others if appholds.waiting(p)], [], "no computer paired: no page is sent otherwise than before")
    with mock.patch.object(appholds, "_partners", lambda: [{"id": "a", "name": 'Ann\'s "desk" </style>'}]):
        t.eq([p for p in lists + others if appholds.waiting(p)], lists, "one paired: the six lists, and no other page")
        said = appholds.waiting("/studio/")
        t.eq([said.count("</style>"), '"desk"' in said], [1, False], "a computer's name, whatever is in it, stays inside the words")
