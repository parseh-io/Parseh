# SPDX-License-Identifier: GPL-3.0-or-later
"""tally.py [codes]: from <work>/diff/<code>.jsonl, per language: forms whose entries the new lookup changes, their
share of running occurrences, forms gained (none before), forms LOST (some before, none now), other changes.
"Lost" must be 0 for a language to become on by default."""
import glob
import json
import os
import sys

import common

codes = sys.argv[1:] or sorted(os.path.basename(p)[:-6] for p in glob.glob(common.work("diff", "*.jsonl")))
print("%-6s %6s | %s" % ("", "forms", "via_forms: changed (occurrences) gained lost other"))
for code in codes:
    rows = [json.loads(l) for l in open(common.work("diff", "%s.jsonl" % code))]
    ch = [r for r in rows if r[2][0] != r[2][1]]
    tot = sum(r[1] for r in rows) or 1
    gained = sum(1 for r in ch if not r[2][0] and r[2][1])
    lost = sum(1 for r in ch if r[2][0] and not r[2][1])
    dropped = sum(1 for r in ch if set(map(tuple, r[2][0])) - set(map(tuple, r[2][1])))
    print("%-6s %6d | %d (%.1f%%) +%d -%d %d (entries dropped in %d)" % (
        code, len(rows), len(ch), 100.0 * sum(r[1] for r in ch) / tot, gained, lost, len(ch) - gained - lost, dropped))
