# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LICENCE AND CREDIT ENTRIES SPEAK AS EVERY PAGE A DEVICE SHOWS (a0.8.7, the browser tests lane's app_frame,
2026-12-26: the Chinese dictionary's entry on the app's Licences page said "nothing of it is carried out of the
computer"): Parseh's own sentences in them never say "the computer", "on a computer" or "phone" -- "this device" /
"another device", or words true on both.  A dictionary's own licence text is quoted whole and is not Parseh's: the
words are looked for in Parseh's sentences, which these files hold beside the quoted terms; the test reads them all,
and a quoted term that ever says so is named here as an exception, with its source."""
import html
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
# as tests/app_frame.mjs, and "this computer" (false on a device), which "this computer or device" is not
BAD = re.compile(r"\b(the computer|on a computer|needs the computer|this computer(?! or device)|phones?)\b", re.I)
# the one true line the owner kept (2026-12-24), as app_frame.mjs's KEPT: that model is fetched on a computer only
KEPT = "In sentmodel/models/, when you ask for it under Sentence model, in Settings, on a computer: "


def _strings(o, path=()):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _strings(v, path + (str(k),))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _strings(v, path + (str(i),))
    elif isinstance(o, str):
        yield "/".join(path), o


def _load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


class LicenceWords(unittest.TestCase):
    def found(self, items):
        return ["%s: ...%s..." % (p, s[max(0, m.start() - 50):m.end() + 30]) for p, s in items
                for m in [BAD.search(s)] if m]

    def test_the_own_dictionaries_credits(self):
        langs = _load("lib/languages.json")
        items = [("%s/%s" % (code, p), s) for code, L in langs.items() if isinstance(L, dict)
                 for p, s in _strings(L.get("own_dicts") or [], ("own_dicts",))]
        self.assertTrue(items)
        self.assertEqual(self.found(items), [])

    def test_the_online_dictionaries(self):
        self.assertEqual(self.found(list(_strings(_load("lib/onlinedicts.json")))), [])

    def test_the_written_entries(self):
        self.assertEqual(self.found(list(_strings(_load("data/written/source.json")))), [])

    def test_the_licences_page_as_drawn(self):
        # every work the page can name is on it, installed or not (lib/notices.py): the page itself is read
        import notices
        page = re.sub(r"<(script|style)\b.*?</\1>", "", notices.page(), flags=re.S)
        lines = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", b))).strip()
                 for b in re.split(r"</?(?:p|h\d|li|div|dt|dd)\b[^>]*>", page)]
        self.assertEqual(sum(x.startswith(KEPT) for x in lines), 1)
        self.assertEqual(self.found([("page", x.replace(KEPT, "", 1)) for x in lines]), [])


if __name__ == "__main__":
    unittest.main()
