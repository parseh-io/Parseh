# SPDX-License-Identifier: GPL-3.0-or-later
"""The studio on its own, and a browser that goes away in the middle of a connection it keeps: a real server on a real
socket, with a library and working copies of its own.  A file from the computer open in the studio, all the rest:
tests/test_openfile.py, tests/smart/fn/studio-openfile.py and page/studio-openfile.mjs.

    python3 -m unittest discover -s tests -p test_openfile_server.py
"""
import http.client
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import openfile    # noqa: E402
import server      # noqa: E402
import store       # noqa: E402


class OverHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        root = cls.root = Path(cls.td.name).resolve()
        cls.saved = [(store, "LIB", store.LIB), (openfile, "OPEN_DIR", openfile.OPEN_DIR),
                     (store, "CLIPS_DIR", store.CLIPS_DIR)]
        store.LIB = root / "library"
        store.LIB.mkdir()
        openfile.OPEN_DIR = root / "open"
        store.CLIPS_DIR = root / "clips"
        cls.quiet = mock.patch.object(server.Handler, "log_message", lambda *a: None)
        cls.quiet.start()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.srv.daemon_threads = True
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.quiet.stop()
        for obj, name, value in cls.saved:
            setattr(obj, name, value)
        cls.td.cleanup()

    def setUp(self):
        # the person's own folder, new for each test
        self.mine = Path(tempfile.mkdtemp(dir=str(self.root)))
        openfile._SESSIONS.clear()
        self.addCleanup(openfile._SESSIONS.clear)
        was = store.use_library(None)
        self.addCleanup(store.use_library, was)
        self.addCleanup(self.close_all)

    def close_all(self):
        for s in openfile.live():
            s.close(discard=True)

    # ---- helpers
    def ask(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        self.addCleanup(c.close)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()

    def test_a_browser_that_resets_a_kept_connection_is_not_a_fault(self):
        # the studio run on its own printed a traceback each time a page was closed (the reset comes out of the next
        # read on a connection kept open): the hub's server says nothing of its clients going away, and so does this
        import socket
        import struct
        import time
        seen = mock.Mock()
        with mock.patch.object(self.srv, "handle_error", seen):
            for _ in range(3):
                c = socket.create_connection(("127.0.0.1", self.port), timeout=10)
                c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))   # close with a reset
                c.close()
            time.sleep(0.5)
            self.assertEqual(self.ask("GET", "/api/status")[0], 200, "and the server goes on")
        seen.assert_not_called()

if __name__ == "__main__":
    unittest.main()
