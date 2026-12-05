# SPDX-License-Identifier: GPL-3.0-or-later
"""A stand-in for lane C's lib/syncrules.py (a0.7.0), with its interface exactly,
for Settings -> Devices' tests (tests/test_devices_page.py, tests/devices_page.mjs)
until the real module is merged.  Put in sys.modules["syncrules"] by the tests.

    seed(folder, doc=uid, book=uid)   what sync settled, kept versions, diffs and builds the tests look at
    OTHERS                            {uid: [another version a partner has]}, for "other-version" and "other-diff"
    CALLS                             every call that changes something, for the tests to read

Sync asks no questions since a0.8.0: the page lists what it settled by itself.
Each call does what lane C promises the page and nothing more.
"""
import os
import time

DIR = None
SETTLED, KEPT, DIFFS, OOD, CALLS = [], [], {}, [], []
OTHERS = {}
SUMMARY = {}


def _diff(unit, title, text):
    n = "d%03d-%s.diff" % (len(DIFFS) + 1, unit.replace(":", "-").replace("/", "-"))
    path = os.path.join(DIR, n)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    DIFFS[n] = {"id": n, "unit": unit, "title": title, "at": time.time(), "size": len(text.encode())}
    return n


def seed(folder, doc, book, partner="p-laptop", partner_name="laptop"):
    global DIR
    DIR = folder
    os.makedirs(DIR, exist_ok=True)
    del SETTLED[:], KEPT[:], OOD[:], CALLS[:]
    DIFFS.clear()
    OTHERS.clear()
    now = time.time()
    KEPT.append({"id": "k1", "unit": "doc:persian/grammar", "title": "Grammar", "why": "incoming",
                 "partner": partner, "at": now - 3600, "until": now + 82800})
    KEPT.append({"id": "k2", "unit": doc, "title": "The bell", "why": "newer",
                 "partner": partner, "at": now - 300, "until": now + 86100})
    _diff("doc:persian/earlier", "Earlier", "--- a\n+++ b\n-old\n+new\n")
    d = _diff(doc, "The bell", "--- this computer\n+++ laptop\n-The bell rang twice.\n+The bell rang once.\n")
    SETTLED.extend([
        {"id": "s1", "what": "newer", "unit": doc, "title": "The bell", "partner": partner,
         "partner_name": partner_name, "at": now - 300, "here_won": False, "kept": "k2", "diff": d},
        {"id": "s2", "what": "back", "unit": book, "title": "Demo book", "partner": partner,
         "partner_name": partner_name, "at": now - 100, "deleted_here": True, "units": 3},
        {"id": "s3", "what": "newer", "unit": "doc:persian/old-notes", "title": "Old notes", "partner": partner,
         "partner_name": partner_name, "at": now - 50, "here_won": True},
    ])
    OTHERS[doc] = [{"partner": partner, "name": partner_name, "state": "newer", "at": now - 30}]
    OOD.append({"unit": doc, "title": "The bell", "what": "its PDF was built"})
    SUMMARY.update({"replace": 4, "add": 2, "delete": 1, "lost": [{"unit": doc, "title": "The bell"}],
                    "jobs": [{"id": "j1", "title": "Transcribe the interview"}]})


def settled():
    return [dict(e) for e in SETTLED]


def settled_drop(sid):
    CALLS.append(("settled-drop", sid, None))
    n = len(SETTLED)
    SETTLED[:] = [e for e in SETTLED if e["id"] != sid]
    return {"ok": len(SETTLED) < n}


def other_versions(uid, timeout=2.5):
    return [dict(o) for o in OTHERS.get(uid, [])]


def take_version(uid, partner):
    CALLS.append(("take-version", uid, partner))
    if not any(o["partner"] == partner for o in OTHERS.get(uid, [])):
        return {"ok": False, "error": "%s cannot be reached now" % partner}
    OTHERS.pop(uid, None)
    KEPT.insert(0, {"id": "k%d" % (len(KEPT) + 1), "unit": uid, "title": uid, "why": "newer",
                    "partner": partner, "at": time.time(), "until": time.time() + 86400})
    return {"ok": True, "taken": uid, "kept": KEPT[0]["id"]}


def other_diff(uid, partner):
    CALLS.append(("other-diff", uid, partner))
    if not any(o["partner"] == partner for o in OTHERS.get(uid, [])):
        return {"ok": False, "error": "%s cannot be reached now" % partner}
    return {"ok": True, "text": "# The bell (%s)\n# - here (testbox) · + on laptop\n--- testbox/document.md\n"
                                "+++ laptop/document.md\n-The bell rang twice.\n+The bell rang once.\n" % uid}


def identical_summary(partner_id):
    return dict(SUMMARY)


def make_identical(partner_id):
    CALLS.append(("identical", partner_id, None))
    return {"ok": True, "diff_id": _diff("identical", "Lost making this identical", "-lost line\n")}


def kept():
    return [dict(k) for k in KEPT]


def put_back(kept_id):
    CALLS.append(("put-back", kept_id, None))
    KEPT[:] = [k for k in KEPT if k["id"] != kept_id]
    return {"ok": True}


def diffs():
    return sorted((dict(d) for d in DIFFS.values()), key=lambda d: -d["at"])


def diff_path(diff_id):
    return os.path.join(DIR, diff_id) if diff_id in DIFFS else None


def delete_diff(diff_id):
    if diff_id in DIFFS:
        os.unlink(os.path.join(DIR, diff_id))
        del DIFFS[diff_id]


def out_of_date():
    return [dict(o) for o in OOD]


def is_out_of_date(uid):
    return any(o["unit"] == uid for o in OOD)
