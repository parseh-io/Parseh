# SPDX-License-Identifier: GPL-3.0-or-later
"""A module-level cache that follows the files it is made from.

A dictionary, a frequency list or the synonyms table can be installed, rebuilt or fetched again from Settings while
the server runs: the new file is built aside and put in place with os.replace (lib/getdict.py, lib/owndict.py).  A
table read from the old file must not answer for the rest of the process.  So a cache made from files is a
`Following` dict, and each read first says which files its answer comes from:

    _FORMS = followfile.Following()
    ...
    _FORMS.fresh(lookup.path_for(gloss))
    if key in _FORMS: ...

`fresh` compares each file's stamp (when it changed and how big it is, as lookup._stamp) with the one it saw last,
and empties the whole cache where one differs.  The first sight of a file empties nothing.  It is the one mechanism
for every such cache (lookup keeps its connections and its spelling tables the same way)."""
import os


def stamp(path):
    """When the file changed and how big it is, or None where it is not there."""
    try:
        st = os.stat(path)
        return (st.st_mtime_ns, st.st_size)
    except (OSError, TypeError, ValueError):
        return None


class Following(dict):
    """A dict that empties itself when a file it is made from changes (see the module's note)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._seen = {}

    def fresh(self, *paths):
        now = {p: stamp(p) for p in paths if p}
        if any(p in self._seen and self._seen[p] != s for p, s in now.items()):
            self.clear()
            self._seen = {}
        self._seen.update(now)
        return self
