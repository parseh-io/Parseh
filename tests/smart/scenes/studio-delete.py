# SPDX-License-Identifier: GPL-3.0-or-later
"""DOCUMENTS TO DELETE, ON THE LIBRARY PAGE AND ON A DOCUMENT'S OWN (page/studio-delete.mjs), and a computer that will not."""
import os

from scene import scene


def documents(name, at):
    @scene("studio/delete: " + name)
    def of(s):
        os.environ["PATH"] = ""
        d = s.door()
        s.note("ids", {n: d.post("/studio/api/docs", {"markdown": "---\ntitle: Del %s\ntarget: en\n---\n\nAbout %s.\n" % (n, n)}).json["meta"]["id"] for n in "ABC"})
        s.opens(at % s.notes["ids"])

    def refusing(after):
        def put(s):
            store = s.doors.serve.studio.store
            real = store.delete

            def delete(doc_id):
                store.delete = real
                if after:
                    real(doc_id)
                raise store.StoreError("it broke after the delete" if after else "disk is full")
            store.delete = delete
        return put
    of.later("the next delete is refused")(refusing(False))
    of.later("the next delete is done, and answered as if it were not")(refusing(True))


documents("the library", "/studio/")
documents("a document's page", "/studio/doc/%(A)s")
