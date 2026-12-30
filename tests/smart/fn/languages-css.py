# SPDX-License-Identifier: GPL-3.0-or-later
"""WHERE lib/langs.css IS WRITTEN (a0.8.7, the tests reworked, stage 3).

languages.write_css() wrote os.path.join(HERE, "langs.css"), a path made inside the function, so a harness or the
tests' sandbox could not point it: every run that wrote a shelf page (make_index), reloaded the registry, or started
the server left lib/langs.css in the checkout -- the runner's guard caught it in phase 2a.  It is one module-level
place now, languages.CSS_FILE, beside the code by default (a real install unchanged).
"""
import os
import tempfile

import door
from fn import test
import languages
import sandbox
import scene

back, Look = scene.LOADED["dictionary-fn"].back, scene.LOADED["dictionary-fn"].Look
HERE = str(door.ROOT / 'tests')


@test("languages: css: it is beside the code by default")
def _(t):
    look = Look()
    look.eq(languages.CSS_FILE, str(sandbox.place('lib/langs.css')))
    look.said(t, "it is beside the code by default")


@test("languages: css: a harness points it and the write follows")
def _(t):
    look = Look()
    with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as td:
        where = os.path.join(td, 'elsewhere', 'langs.css')
        was = languages.CSS_FILE
        languages.CSS_FILE = where
        try:
            look.eq(languages.write_css(), where)
        finally:
            languages.CSS_FILE = was
        with open(where, encoding='utf-8') as f:
            look.eq(f.read(), languages.css())
    look.said(t, "a harness points it and the write follows")
