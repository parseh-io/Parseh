# SPDX-License-Identifier: GPL-3.0-or-later
"""The real server over plain http, with the reading help's folders, the models' and the network settings in a temporary
tree: lent to tests/test_speech_packages.py and tests/test_speech_preferences.py.  It has no test of its own any more: who
may change what is tests/smart/fn/settings-who.py, the downloads are fn/settings-downloads.py.  Internal: under tests/."""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
import network                                                 # noqa: E402


class Served(unittest.TestCase):
    """The real server, with the reading help's folders and the network
    settings in a temporary tree."""

    @classmethod
    def setUpClass(cls):
        import serve
        import lookup
        import corpus
        import getmt
        import getstt
        import decomposition
        import prompts
        import getarasaac
        import translators
        import getsyn
        import getanalysis
        import getsentmodel
        import glossmodel
        import glossmodelsent
        cls.serve = serve
        cls._td = tempfile.TemporaryDirectory()
        tmp = Path(cls._td.name)
        cls.tmp = tmp
        cls.patches = [
            patch.object(serve.Handler, "log_request", lambda *a, **k: None),
            patch.object(network, "STORE", str(tmp / "config" / "network.json")),
            patch.object(prompts, "STORE", str(tmp / "config" / "prompts.json")),
            patch.object(getarasaac, "ARASAAC_DIR", str(tmp / "arasaac")),
            patch.object(lookup, "DICT_DIR", str(tmp / "dict")),
            patch.object(corpus, "CORPUS_DIR", str(tmp / "corpus")),
            patch.object(getmt, "MT_DIR", str(tmp / "mt")),
            patch.object(getmt, "ENGINE_DIR", str(tmp / "mt" / "engine")),
            patch.object(decomposition, "DATA_DIR", tmp / "components"),
            patch.object(getstt, "STT_DIR", str(tmp / "stt")),
            # EVERY INSTALL FOLDER IN THE TREE, not only the stand-ins' (a0.8.7): the reading help gets a model
            # through the translators' registry, which orders its providers by mt/translators.json; in a full tree
            # that file was the installed one ("got": {"nllb": 1}), the real NLLB came before the stand-in getmt,
            # and its build installed the speech program with pip from the network
            patch.object(translators, "MT_DIR", str(tmp / "mt")),
            patch.object(getsyn, "MT_DIR", str(tmp / "mt")),
            patch.object(getsyn, "OUT", str(tmp / "mt" / "synonyms.en.json")),
            patch.object(getanalysis, "FOLDER", str(tmp / "analysis")),
            patch.object(getsentmodel, "FOLDER", str(tmp / "sentmodel")),
            patch.object(glossmodel, "FOLDER", str(tmp / "glossmodel")),
            patch.object(glossmodelsent, "FOLDER", str(tmp / "glossmodel")),
            # a0.7.5: every reading-help download is a task on disk (lib/tasks.py): in the tree, never config/
            patch.object(__import__("tasks"), "STORE", str(tmp / "config" / "tasks")),
        ]
        for p in cls.patches:
            p.start()
        # and every store a served request can write, as every harness does (tests/lib/stores.py)
        sys.path.insert(0, str(ROOT / "tests" / "lib"))
        import stores
        cls.stores = stores
        stores.point(tmp / "stores")
        network._CACHE.update({"key": None, "doc": None})
        cls.srv = serve.Server(("127.0.0.1", 0), serve.Handler, None)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.stores.put_back()
        for p in reversed(cls.patches):
            p.stop()
        network._CACHE.update({"key": None, "doc": None})
        cls._td.cleanup()

    def setUp(self):
        # A TEST THAT REACHED OUTSIDE IS RED BY NAME: under the runner the sandbox refuses every connection off this
        # computer and every pip, and writes each down (tests/sandbox.py); a stand-in that the tree gets past is
        # then this test's failure, said in the sandbox's words, not a download
        box = os.environ.get("PARSEH_SANDBOX")
        if box:
            import sandbox
            before = len(sandbox.reached(box))
            self.addCleanup(lambda: self.assertEqual(sandbox.reached(box)[before:], [],
                                                     "this test reached outside the computer or an installer"))
        s = self.serve
        for table in (s.DICT_JOBS, s.CORPUS_JOBS, s.MT_JOBS, s.DECOMPOSITION_JOBS, s.SYN_JOB,
                      s.STT_JOBS, s.PLANS, s.QUEUES, s.CANCELS):
            table.clear()
        del s.QUEUE[:]

    def ask(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=60)
        data = None if body is None else json.dumps(body).encode("utf-8")
        c.request(method, path, body=data,
                  headers={"Content-Type": "application/json"} if data is not None else {})
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            got = json.loads(raw.decode("utf-8"))
        except ValueError:
            got = raw.decode("utf-8", "replace")
        return r.status, r.getheader("Location") or "", got

    def as_phone(self):
        """This test's requests come from a phone let in over the Wi-Fi: the
        address is judged the Wi-Fi's, the door is open, and the device's
        cookie is one the computer gave it."""
        return [patch.object(network, "where", lambda ip, doc=None: network.LAN),
                patch.object(network, "may_connect", lambda ip, doc=None: True),
                patch.object(network, "let_in", lambda *a, **k: True)]
