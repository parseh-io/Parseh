# SPDX-License-Identifier: GPL-3.0-or-later
"""tests/laysetup.py: a set-up laid by one command from kept stores, everything it lacks said before anything is made,
the stores never written, and only its own copies removed.  On a scratch repository and made-up stores."""
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import laysetup
import parts
import setups

GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")


class Laying(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="laysetup-", dir=os.environ.get("TMPDIR")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = self.tmp / "repo"
        for rel, text in {
                "tests/lib/copy-ignored.txt": "# what git ignores\nmarkdown/app/static/fonts/\nlib/langs.css\n",
                "lib/languages.py": "def write_css():\n    open('lib/langs.css', 'w').write('/* css */')\n",
                "markdown/app/server.py": ("import os\ndef ensure_web_fonts():\n"
                                           "    os.makedirs('markdown/app/static/fonts', exist_ok=True)\n"
                                           "    open('markdown/app/static/fonts/a.woff2', 'w').write('face')\n"),
                "markdown/exlex/envsetup.py": "def copy_bundled_fonts(verbose=True):\n    pass\n",
                "dict/.gitkeep": "", "mt/.gitkeep": "",
                ".gitignore": "dict/*.db\n/analysis\n/corpus\n/mt/*\n!/mt/.gitkeep\n/mt\n/stt\n/sentmodel\n/glossmodel\n/llm-scoring\n"
                              "lib/langs.css\nmarkdown/app/static/fonts/\n"}.items():
            p = self.repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        for args in (["init", "-q"], ["add", "-Af"], ["commit", "-qm", "one"]):
            subprocess.run(["git", "-C", str(self.repo)] + args, check=True, capture_output=True, env=GIT_ENV)
        self.store, self.other = self.tmp / "store", self.tmp / "other"
        (self.store / "dict").mkdir(parents=True)
        for d in set(setups.BARE_DICTIONARIES) | set(setups.full_dictionaries()):
            (self.store / "dict" / (d + ".db")).write_text(d)
        for d in setups.FULL_FOLDERS:
            (self.store / d).mkdir()
            (self.store / d / "model").write_text(d)
        (self.other / "llm-scoring" / "runtime").mkdir(parents=True)
        (self.other / "llm-scoring" / "runtime" / "python3").write_text("rt")
        w = mock.patch.object(setups, "writer", lambda checkout: {"model": "m", "jobs": {"fa": ["write"]}, "runtime": True})
        w.start()
        self.addCleanup(w.stop)

    def lay(self, setup, name="copy", stores=None):
        return laysetup.lay(setup, self.tmp / name, stores or [self.store, self.other], root=self.repo, say=lambda s: None)

    def worktrees(self):
        return subprocess.run(["git", "-C", str(self.repo), "worktree", "list"], capture_output=True, text=True).stdout.count("\n")

    def test_the_full_copy_is_full_every_install_a_link_and_the_ignored_files_made(self):
        at = self.lay("full")
        self.assertEqual(laysetup.check(at, "full"), [])
        for rel in ["dict/fa.db", "llm-scoring/runtime", "corpus/model"] + [d for d in setups.FULL_FOLDERS if d != "corpus"]:
            self.assertTrue((at / rel).is_symlink(), rel)
        self.assertEqual((at / "lib" / "langs.css").read_text(), "/* css */")
        self.assertTrue(laysetup.check(at, "bare"))

    def pack(self, name, **record):
        c = sqlite3.connect(self.store / "corpus" / name)
        c.execute("CREATE TABLE meta(key TEXT, value TEXT)")
        c.executemany("INSERT INTO meta VALUES(?, ?)", record.items())
        c.commit()
        c.close()

    def test_a_pack_of_words_is_in_no_set_up_and_only_the_named_one_is_opened(self):
        """A pack may hold sentences of somebody's own books: to look into it would be to read them."""
        for n in ("en-it.words.db", "tr-en.words.db"):
            self.pack(n, built="2026-01-01")
        corpus, opened, names = self.store / "corpus", [], self.store / "packs.json"
        names.write_text(json.dumps({"packs": {"en-it.words.db": parts._sha_file(corpus / "en-it.words.db"), "tr-en.words.db": "0" * 64}}))
        os.mkfifo(corpus / "fa-en.words.db")                    # (a pipe: whoever opened it would wait for ever)
        said, real = [], parts._sha_file
        at = laysetup.lay("full", self.tmp / "copy", [self.store, self.other], root=self.repo, say=said.append)
        self.assertEqual([p.name for p in (at / "corpus").iterdir()], ["model"])
        self.assertEqual(said[1:], ["left out, packs of words (a test asks for one by its name): en-it.words.db, fa-en.words.db, tr-en.words.db"])
        self.assertEqual(laysetup.check(at, "full"), [])
        (at / "corpus" / "fa-en.words.db").symlink_to(corpus / "fa-en.words.db")               # (laid by hand)
        self.assertEqual([x.split(":")[1].strip() for x in laysetup.check(at, "full")], ["corpus/fa-en.words.db"])

        class Asking(unittest.TestCase):
            def runTest(it):
                self.seen.append([wordpack.path_for("en", "it"), wordpack.path_for("it", "en")])

            def ask(it, code, gloss, **more):
                self.seen = []
                r = unittest.TestResult()
                it.setUp = lambda: installed.needs_pack(it, code, gloss, **more)
                it.run(r)
                self.assertEqual(r.errors + r.failures, [])
                return self.seen[0] if self.seen else r.skipped[0][1]
        import installed
        import wordpack
        was = wordpack.path_for("en", "it"), wordpack.path_for("it", "en")
        with mock.patch.object(parts, "PACKS", names), mock.patch.object(parts, "_sha_file", lambda p: opened.append(os.path.basename(str(p))) or real(p)), \
                mock.patch.dict(os.environ, {"PARSEH_TEST_STORE": str(self.store)}):
            self.assertEqual(Asking().ask("en", "it"), [str(corpus / "en-it.words.db"), was[1]], "the one asked for, and no other")
            self.assertEqual(wordpack.path_for("en", "it"), was[0], "for that test alone")
            self.assertEqual(Asking().ask("en", "it", but="its words are another pack's"), "its words are another pack's")
            for pair in (("fa", "en"), ("tr", "en")):
                self.assertIn("needs the pack of words %s-%s" % pair, Asking().ask(*pair))
            self.assertEqual(parts.files_of("corpus:fa-en", self.store), [])
        self.assertEqual(sorted(set(opened)), ["en-it.words.db", "tr-en.words.db"], "one that is not named is not opened")

    def test_the_list_of_packs_names_packs_and_sums(self):
        for name, sha in json.loads(parts.PACKS.read_text(encoding="utf-8"))["packs"].items():
            self.assertRegex(name + " " + sha, r"^[a-z]{2,3}-[a-z]{2,3}\.words\.db [0-9a-f]{64}$")

    def test_the_bare_copy_has_the_twenty_dictionaries_and_nothing_else(self):
        at = self.lay("bare")
        self.assertEqual(laysetup.check(at, "bare"), [])
        self.assertEqual(sorted(p.name[:-3] for p in (at / "dict").glob("*.db")), sorted(setups.BARE_DICTIONARIES))
        self.assertEqual(len(setups.BARE_DICTIONARIES), 20)
        self.assertFalse((at / "analysis").exists())

    def test_what_no_store_has_is_said_all_at_once_and_nothing_is_made(self):
        (self.store / "dict" / "fa.db").unlink()
        shutil.rmtree(self.store / "stt")
        with self.assertRaises(laysetup.Lacks) as e:
            self.lay("full", stores=[self.store])
        for what in ("dict/fa.db", "stt", "llm-scoring/runtime"):
            self.assertIn(what + ": in no store", str(e.exception))
        self.assertFalse((self.tmp / "copy").exists())
        self.assertEqual(self.worktrees(), 1)

    def test_the_owners_own_parseh_and_a_folder_in_use_are_refused(self):
        (self.tmp / "Parseh-mine").mkdir()
        with self.assertRaisesRegex(laysetup.Lacks, "owner's own"):
            self.lay("bare", stores=[self.tmp / "Parseh-mine"])
        (self.tmp / "copy").mkdir()
        with self.assertRaisesRegex(laysetup.Lacks, "there already"):
            self.lay("bare")

    def test_a_copy_without_an_ignored_file_is_said_and_mended_by_one_command(self):
        at = self.lay("bare")
        (at / "lib" / "langs.css").unlink()
        shutil.rmtree(at / "markdown" / "app" / "static" / "fonts")
        self.assertEqual(laysetup.ignored_missing(at), ["markdown/app/static/fonts/", "lib/langs.css"])
        said = "\n".join(laysetup.check(at, "bare"))
        self.assertIn("NOT LAID: lib/langs.css is not here", said)
        self.assertIn("tests/laysetup.py ignored", said)
        self.assertEqual(laysetup.lay_ignored(at), 2)
        self.assertEqual(laysetup.check(at, "bare"), [])

    def test_a_copy_that_cannot_be_finished_is_taken_away_again(self):
        (self.repo / "lib" / "languages.py").write_text("def write_css():\n    raise SystemExit('no css today')\n")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qam", "two"], check=True, env=GIT_ENV)
        with self.assertRaisesRegex(laysetup.Lacks, "no css today"):
            self.lay("bare")
        self.assertFalse((self.tmp / "copy").exists())
        self.assertEqual(self.worktrees(), 1)

    def test_a_laid_copy_is_a_store_too_its_links_followed_its_own_small_files_copied(self):
        first = self.tmp / "kept"
        first.mkdir()
        at = self.lay("full", "one")
        (at / "glossmodel").unlink()
        (at / "glossmodel").mkdir()
        (at / "glossmodel" / "sentence").symlink_to(first)
        (at / "glossmodel" / "writing.json").write_text("{}")
        two = self.lay("full", "two", [at])
        self.assertEqual(os.readlink(two / "stt"), str(self.store / "stt"))
        self.assertFalse((two / "glossmodel").is_symlink())
        self.assertEqual((two / "glossmodel" / "writing.json").read_text(), "{}")
        self.assertEqual(os.readlink(two / "glossmodel" / "sentence"), str(first))

    def test_only_its_own_copies_are_removed_and_the_stores_stay(self):
        at = self.lay("full")
        laysetup.remove(at, root=self.repo)
        self.assertFalse(at.exists())
        self.assertEqual((self.store / "stt" / "model").read_text(), "stt")
        self.assertEqual((self.store / "dict" / "fa.db").read_text(), "fa")
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "--detach", str(self.tmp / "mine")],
                       check=True, capture_output=True)
        for other in (self.tmp / "mine", self.repo, self.store):
            with self.assertRaises(laysetup.Lacks):
                laysetup.remove(other, root=self.repo)
            self.assertTrue(other.is_dir())


if __name__ == "__main__":
    unittest.main()
