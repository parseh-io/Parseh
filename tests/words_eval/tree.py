# SPDX-License-Identifier: GPL-3.0-or-later
"""A throwaway tree for measuring the practice packs, sharing one data tree's downloads.

    python3 tests/words_eval/tree.py <data-tree> <new-tree> [--lib <checkout>/lib] [--own corpus/x.db ...]

<data-tree> holds what Settings fetches (corpus/, dict/, mt/, arasaac/, VERSION), fetched once
(tests/words_eval/prelude.py).  <new-tree> gets a copy of <checkout>'s lib/ (the code measured: lib/ finds
its tree by its own real path, so it is copied, never linked) and a link to every downloaded file, so
builds in several trees at once never write over each other: a pack is written as a new file
corpus/<pair>.words.db in <new-tree>.  A path given with --own is copied instead of linked, for a lane that
rebuilds it (a dictionary, a corpus).  Run it again to refresh lib/ after a change.
"""
import argparse
import os
import shutil

ap = argparse.ArgumentParser()
ap.add_argument("data")
ap.add_argument("tree")
ap.add_argument("--lib", default=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "lib"))
ap.add_argument("--own", nargs="*", default=())
a = ap.parse_args()
data, tree = os.path.abspath(a.data), os.path.abspath(a.tree)
own = {os.path.normpath(p) for p in a.own}
os.makedirs(tree, exist_ok=True)
if os.path.isdir(os.path.join(tree, "lib")):
    shutil.rmtree(os.path.join(tree, "lib"))
shutil.copytree(a.lib, os.path.join(tree, "lib"), ignore=shutil.ignore_patterns("__pycache__"))
for top in ("corpus", "dict", "mt", "arasaac"):
    src = os.path.join(data, top)
    if not os.path.isdir(src):
        continue
    for dirpath, _dirs, files in os.walk(src):
        rel = os.path.relpath(dirpath, data)
        os.makedirs(os.path.join(tree, rel), exist_ok=True)
        for f in files:
            if f.endswith(".words.db") or f.endswith(".part"):
                continue
            r = os.path.normpath(os.path.join(rel, f))
            dst = os.path.join(tree, r)
            if os.path.lexists(dst):
                continue
            if r in own:
                shutil.copy2(os.path.join(data, r), dst)
            else:
                os.symlink(os.path.join(data, r), dst)
for f in ("VERSION",):
    if os.path.isfile(os.path.join(data, f)) and not os.path.exists(os.path.join(tree, f)):
        shutil.copy(os.path.join(data, f), os.path.join(tree, f))
print(tree)
