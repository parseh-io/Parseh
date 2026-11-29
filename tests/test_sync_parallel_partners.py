# SPDX-License-Identifier: GPL-3.0-or-later
"""A protocol-1 pull survives another partner's completed push on the same receiver."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from test_sync_end_to_end import make_doc, sources, unit_of, until
from test_sync_pairing import Install


class ParallelPartners(unittest.TestCase):
    def pair(self, caller, listener):
        status, offer = listener.dev("pair-start")
        self.assertEqual(status, 200, offer)
        status, result = caller.dev("pair-enter", {"code": offer["said"], "fingerprint": offer["fingerprint"],
                                                 "address": "127.0.0.1:%d" % listener.port})
        self.assertEqual(status, 200, result)
        return result["partner"]

    def test_older_computers_staged_document_survives_a_calls_only_devices_push(self):
        tmp = tempfile.TemporaryDirectory(prefix="sync-parallel-partners-")
        self.addCleanup(tmp.cleanup)
        receiver = Install(tmp.name, "C", env={"SYNC_STAGE_GATE": "1"})
        self.addCleanup(receiver.stop)
        old = Install(tmp.name, "O", env={"SYNC_PROTOCOL": "1"})
        self.addCleanup(old.stop)
        device = Install(tmp.name, "D", env={"SYNC_DEVICE": '{"calls_only":true}', "SYNC_STAGE_GATE": "1"})
        self.addCleanup(device.stop)
        here = Path(receiver.tree)
        release = here / "release-stage"
        self.addCleanup(release.touch)
        receiver.wait()
        old.wait()
        device_id = device.wait()["this"]["install"]
        computer = self.pair(device, receiver)
        until("D completed its automatic sync after pairing",
              (Path(device.tree) / ("completed-" + computer["id"])).is_file)

        old_doc = Path(make_doc(old, "# Old friend's document\n\nFrom the older peer.\n"))
        old_uid = unit_of(old, old_doc)
        (here / "hold-sha").write_text(hashlib.sha256(old_doc.read_bytes()).hexdigest())
        old_partner = self.pair(receiver, old)
        self.assertEqual(old_partner["protocol"], 1)
        held = here / "staged.json"
        until("the older computer's document staged by automatic sync", held.is_file)
        staged = [Path(p) for p in json.loads(held.read_text())]
        self.assertTrue(staged and all(p.is_file() for p in staged))

        # This local write starts D's automatic pull and upload. C never calls D.
        device_doc = Path(make_doc(device, "# Device document\n\nFrom the device.\n"))
        device_uid = unit_of(device, device_doc)
        finished = here / ("received-" + hashlib.sha256(device_uid.encode()).hexdigest())
        until("C finished applying the device's push", lambda: finished.is_file() and finished.read_text() == device_id)
        self.assertEqual([p.name for p in staged if not p.is_file()], [],
                         "finishing a device push removed files still needed for the older peer's pull")
        release.touch()

        wanted = {here / old_doc.relative_to(old.tree): old_doc.read_bytes(),
                  here / device_doc.relative_to(device.tree): device_doc.read_bytes()}
        until("both complete documents installed", lambda: all(p.is_file() and p.read_bytes() == data
                                                               for p, data in wanted.items()))
        self.assertEqual(set(map(Path, sources(receiver))), set(wanted))
        def recorded_adoptions():
            with closing(sqlite3.connect((here / "config/sync/log.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
                counts = dict(db.execute("SELECT unit, count(*) FROM changes WHERE unit IN (?,?) AND op='adopt' "
                                         "GROUP BY unit", (old_uid, device_uid)))
            return counts if len(counts) == 2 else None

        adoptions = until("both document adoptions recorded", recorded_adoptions)
        self.assertEqual(adoptions, {old_uid: 1, device_uid: 1})
