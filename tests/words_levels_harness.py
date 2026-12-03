# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door's harness (tests/words_harness.py) with what tests/words_levels.mjs needs beside it (a0.8.0,
lane I): a German-English pack whose first two bands are big enough for a CEFR list to name them, and a stand-in
of the frequency lists' source -- a local server holding a small German list, which lib/getfreq.py is pointed at
with that file's own size and digest, so the page's Get runs the real download, check and install, offline.

    python3 tests/words_levels_harness.py build <tmp>
    python3 tests/words_levels_harness.py serve <tmp> <port>      (PARSEH_APP=android … for the app mode)
"""
import hashlib
import http.server
import os
import sys
import threading
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import words_harness                                           # noqa: E402

# the German pack: band 1 holds a1w0..a1w29, band 2 b1w0..b1w29, band 3 c1w0..c1w4 (each with a plural form)
BANDS = (("a1w", 30, 0), ("b1w", 30, 500), ("c1w", 5, 1500))
FREQ = "".join("%s %d\n" % (w, 10000 - i) for i, w in enumerate(["der", "die", "und", "tom", "a1w0", "b1w0"]))


def build(tmp):
    words_harness.build(tmp)
    import words_fixture as F
    import wordpack
    words = []
    for stem, n, base in BANDS:
        for i in range(n):
            words.append(F.W("%s%d" % (stem, i), base + i + 1, forms=("%s%d" % (stem, i), "%s%den" % (stem, i)),
                             sents=[F.S("Das ist %s%d hier." % (stem, i), "This is it.", "%s%d" % (stem, i))] * 3))
    bands = [{"level": lv, "words": n, "usable": n, "ready": False} for lv, (_s, n, _b) in enumerate(BANDS, 1)]
    F.make(wordpack.path_for("de", "en"), "de", "en", words, bands).close()
    src = tmp / "freqsrc" / "de"
    src.mkdir(parents=True)
    (src / "de_50k.txt").write_text(FREQ, encoding="utf-8")


def serve_it(tmp, port):
    root = str(tmp / "freqsrc")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: _Quiet(*a, directory=root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    import getfreq
    body = (tmp / "freqsrc" / "de" / "de_50k.txt").read_bytes()
    getfreq.BASE = "http://127.0.0.1:%d/" % srv.server_address[1]
    getfreq.FILES = dict(getfreq.FILES, de=("de/de_50k.txt", len(body), hashlib.sha256(body).hexdigest(), 6, 40))
    words_harness.serve_it(tmp, port)


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "build":
        build(Path(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        serve_it(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        sys.exit(__doc__)
