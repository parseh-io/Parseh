# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY GUIDE ADDRESS THE CODE WRITES LEADS TO A PAGE (a0.8.7: the owner pressed the Dictionary door's "how to add
it" and met "NOTHING HERE": its href said /guide/videos/..., the guide's pages being under /guide/site/).

Each "/guide/...html" written in lib/*.js, lib/*.py, youtube/lib/*.js and serve.py must be
/guide/site/<section>/<page>.html with its source html-guide/markdown/<section>/<page>.md, and where it carries a
#anchor, a heading of that page must give that id (an explicit {#id}, or the heading's own words as the guide's
compiler makes them).  Addresses a program builds from pieces ("/guide/" + ...) are not whole and are not read."""
import os
import re
import unittest
from glob import glob

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = os.path.join(REPO, "html-guide", "markdown")
ADDRESS = re.compile(r"""["'](/guide/[^"'\s<>]*?\.html(?:#[^"'\s<>]*)?)["']""")


def files():
    for pat in ("lib/*.js", "lib/*.py", "youtube/lib/*.js", "serve.py"):
        yield from sorted(glob(os.path.join(REPO, pat)))


def slug(text):
    """A heading's id as the guide's compiler (Hugo) makes it: lower case, the marks and punctuation out, spaces to -."""
    text = re.sub(r"[*_`]", "", text).strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    return re.sub(r"\s", "-", text)


def ids(md_path):
    out = set()
    with open(md_path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^#{1,6}\s+(.*?)\s*$", line)
            if not m:
                continue
            head = m.group(1)
            explicit = re.search(r"\{#([^}\s]+)\}\s*$", head)
            if explicit:
                out.add(explicit.group(1))
                head = head[:explicit.start()].strip()
            out.add(slug(head))
    return out


class GuideAddresses(unittest.TestCase):
    def test_every_guide_address_leads_to_a_page_and_its_heading(self):
        found, bad = 0, []
        for path in files():
            rel = os.path.relpath(path, REPO)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            for m in ADDRESS.finditer(text):
                found += 1
                addr = m.group(1)
                line = text.count("\n", 0, m.start()) + 1
                page, _, anchor = addr.partition("#")
                if not page.startswith("/guide/site/"):
                    bad.append("%s:%d %s: not under /guide/site/" % (rel, line, addr))
                    continue
                md = os.path.join(MD, page[len("/guide/site/"):-len(".html")] + ".md")
                if not os.path.isfile(md):
                    bad.append("%s:%d %s: no page html-guide/markdown/%s" % (rel, line, addr, os.path.relpath(md, MD)))
                elif anchor and anchor not in ids(md):
                    bad.append("%s:%d %s: no heading gives #%s" % (rel, line, addr, anchor))
        self.assertGreater(found, 10, "the addresses are read at all")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
