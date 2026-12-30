# SPDX-License-Identifier: GPL-3.0-or-later
"""GO ON PRESSED THE MOMENT AN INSTALL SAYS IT IS STOPPED (a0.8.8), for the installers with a temporary folder of their
own: lib/getsentmodel.py and lib/getanalysis.py.  Each said "stopped" before it had put that folder away, and the folder
that went was then the next install's: pip ended with "No such file or directory".

    goonatonce.check(test, module, "_run", start, tmp)    `module`'s pip is module._run, `start()` begins an install

The order is made, never waited for: the first install is stopped as its pip begins, and is held as it puts its folder
away.  If it is said to be over by then, the next one is started and is at its pip as the folder goes; if not, the next
one is started once it is.  Either way the next must end done, and the first must not have been said to be over early.
"""
import os
import shutil
import threading
import time
from unittest import mock

WAIT = 60


def check(test, module, pip, start, tmp):
    import tasks
    test.addCleanup(module.stop_all)
    for patch in (mock.patch.object(tasks, "STORE", os.path.join(tmp, "tasks")),
                  mock.patch.object(module, "_JOB", {"state": "idle"})):
        patch.start()
        test.addCleanup(patch.stop)
    run, rmtree, first = getattr(module, pip), shutil.rmtree, []
    going, go, installing, gone = (threading.Event() for _ in range(4))
    test.addCleanup(go.set)

    def its_pip(*a):
        if not first:                       # Stop, pressed while pip runs
            first.append(threading.current_thread())
            module.stop()
        elif threading.current_thread() is not first[0]:
            installing.set()
            gone.wait(WAIT)
        return run(*a)

    def away(path, *a, **kw):
        mine = path == module.tmp_dir() and first and threading.current_thread() is first[0]
        if mine:
            going.set()
            go.wait(WAIT)
        rmtree(path, *a, **kw)
        if mine:
            gone.set()

    def ended():
        end = time.time() + 2 * WAIT
        while time.time() < end and module.running():
            time.sleep(0.02)
        return module.job()

    with mock.patch.object(module, pip, its_pip), mock.patch.object(shutil, "rmtree", away):
        start()
        test.assertTrue(going.wait(WAIT), module.job())
        early = not module.running()        # the folder is still there: is the install said to be over already?
        if early:                           # then a person can go on, and the next one is under way as it goes
            start()
            test.assertTrue(installing.wait(WAIT), module.job())
        go.set()
        if not early:
            test.assertEqual(ended()["state"], "stopped")
            start()
        job = ended()
    test.assertEqual((job["state"], job["error"]), ("done", ""))
    test.assertTrue(gone.is_set() and installing.is_set())
    test.assertFalse(early, "stopped was said with its folder still to go")
