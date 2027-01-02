# SPDX-License-Identifier: GPL-3.0-or-later
"""A device's shelf on which three books have no reader yet (lib/readerpass.py): one is made, one cannot be, one still waits."""
import shutil

from scene import LOADED, scene

GOOD, BAD, WAITS = ("english/mini-en", "persian/mini-fa", "japanese/mini-ja")


@scene("books/their readers being made", shelf="device")
def making(s):
    LOADED["app"].phone(s)
    s.kept = s.tree / "kept"
    for rel in (GOOD, BAD, WAITS):
        shutil.move(str(s.tree / "root/books" / rel / "reader"), str(s.kept / rel))
    s.opens("/m/books/")


@making.later("one is made, and one cannot be")
def over(s):
    import readerpass
    shutil.move(str(s.kept / GOOD), str(s.tree / "root/books" / GOOD / "reader"))
    readerpass.paid(str(s.tree / "root/books" / BAD), "ValueError: line 3 is not closed")
