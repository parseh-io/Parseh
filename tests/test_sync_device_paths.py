# SPDX-License-Identifier: GPL-3.0-or-later
"""What a device runs on sync's paths (a0.7.1, fix A; docs/app.md "What a device runs").

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_sync_device_paths.py

  * the app mode asks no `hostname -I`, `tailscale ip` or `tailscale status`: the
    certificate's names, the addresses, the "where to find me" pairing gives and
    pairing's own description of the device start no command; with the mode off
    they still do;
  * the device never accepts a job: syncjobs.switches() answers accept False in
    the app mode whatever was stored, and a computer's stored choice is untouched.

serve is imported lazily and dropped from sys.modules after (it is heavy, and
other suites import their own).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "."):
    if str(ROOT / p) not in sys.path:
        sys.path.insert(0, str(ROOT / p))
import appmode                                                 # noqa: E402

APP_ENV = {"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40, "PARSEH_APP_DEVICE": "dev-1"}


class Ran:
    """subprocess.run and Popen, written down instead of run."""
    def __init__(self):
        self.cmds = []

    def run(self, cmd, *a, **kw):
        self.cmds.append(list(cmd) if isinstance(cmd, (list, tuple)) else [cmd])
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    def popen(self, cmd, *a, **kw):
        self.cmds.append(list(cmd) if isinstance(cmd, (list, tuple)) else [cmd])
        raise OSError("not here")


class DevicePaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.had = set(sys.modules)
        import serve                                            # noqa: E402
        cls.serve = serve

    @classmethod
    def tearDownClass(cls):
        for name in set(sys.modules) - cls.had:
            if name in ("serve",) or name.startswith("serve."):
                sys.modules.pop(name, None)
        appmode.reload()

    def mode(self, on):
        env = dict(APP_ENV) if on else {}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        if not on:
            for k in APP_ENV:
                os.environ.pop(k, None)
        appmode.reload()
        self.addCleanup(lambda: (patcher.stop(), appmode.reload()))

    def commands(self, fn):
        ran = Ran()
        with mock.patch.object(subprocess, "run", ran.run), mock.patch.object(subprocess, "Popen", ran.popen):
            out = fn()
        return out, [c[0] for c in ran.cmds]

    def test_the_app_mode_asks_no_hostname_and_no_tailscale(self):
        S = self.serve
        self.mode(True)
        names, cmds = self.commands(S.cert_names)
        self.assertEqual((names, cmds), ((["localhost"], ["127.0.0.1"]), []))
        found, cmds = self.commands(S.addresses)
        self.assertEqual((found, cmds), ([("localhost", "this machine")], []))
        where, cmds = self.commands(S._sync_where)
        self.assertEqual((where["names"], cmds), ([], []))

    def test_with_the_mode_off_a_computer_still_asks_them(self):
        S = self.serve
        self.mode(False)
        _, cmds = self.commands(S.cert_names)
        self.assertEqual(cmds, ["hostname", "tailscale", "tailscale"])
        _, cmds = self.commands(S.addresses)
        self.assertEqual(cmds, ["tailscale"])

    def test_pairing_describes_a_device_that_only_calls_without_asking_where_it_is(self):
        import prefs
        import synclog
        import syncid
        import syncpeer
        tmp = tempfile.mkdtemp(prefix="device-paths-", dir=os.path.expanduser("~/.cache/parseh-tests-tmp"))
        was = (prefs.STORE, synclog.HOME, syncpeer.STORE, syncid.MINTER, syncpeer.WHERE)
        self.addCleanup(lambda: (setattr(prefs, "STORE", was[0]), setattr(synclog, "HOME", was[1]),
                                 setattr(syncpeer, "STORE", was[2]), setattr(syncid, "MINTER", was[3]),
                                 setattr(syncpeer, "WHERE", was[4]), shutil.rmtree(tmp, ignore_errors=True)))
        prefs.STORE = os.path.join(tmp, "config", "prefs.json")
        synclog.HOME = os.path.join(tmp, "config", "sync")
        syncpeer.STORE = os.path.join(tmp, "config", "peers.json")
        syncid.MINTER = syncid._mint_openssl
        syncid.ensure()                                 # the key made before anything is watched
        asked = []
        syncpeer.WHERE = lambda: asked.append(1) or {"port": 1, "names": ["somewhere"]}
        self.mode(True)
        me, cmds = self.commands(syncpeer._me)
        self.assertEqual((me["names"], me["port"], asked, cmds), ([], 0, [], []))
        self.mode(False)
        me = syncpeer._me()
        self.assertEqual((me["names"], asked), (["somewhere"], [1]), "a computer still says where it is")


class NeverAccepts(unittest.TestCase):
    """syncjobs.switches(): the device sends jobs and never accepts one (docs/app-ui.md 4B)."""
    def setUp(self):
        import prefs
        import synclog
        import syncjobs
        self.tmp = tempfile.mkdtemp(prefix="device-accept-", dir=os.path.expanduser("~/.cache/parseh-tests-tmp"))
        self.was = (prefs.STORE, synclog.HOME)
        prefs.STORE = os.path.join(self.tmp, "config", "prefs.json")
        synclog.HOME = os.path.join(self.tmp, "config", "sync")
        self.J = syncjobs

    def tearDown(self):
        import prefs
        import synclog
        prefs.STORE, synclog.HOME = self.was
        for k in APP_ENV:
            os.environ.pop(k, None)
        appmode.reload()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_accept_is_false_in_the_app_mode_whatever_was_stored(self):
        J = self.J
        J.set_switches(send=True, accept=True)
        self.assertEqual(J.switches(), {"send": True, "accept": True}, "a computer keeps its choice")
        with mock.patch.dict(os.environ, APP_ENV):
            appmode.reload()
            self.assertEqual(J.switches(), {"send": True, "accept": False})
            J.set_switches(accept=True)
            self.assertFalse(J.switches()["accept"], "turning it on is not heard")
            self.assertFalse(J.capabilities()["accepts"], "and its partners are told so")
        appmode.reload()
        self.assertTrue(J.switches()["accept"], "the stored choice was not overwritten")


if __name__ == "__main__":
    unittest.main()
