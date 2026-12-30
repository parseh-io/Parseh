# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY SCRIPT THAT STARTS THE CHECKOUT'S OWN SERVER POINTS EVERY STORE OF config/ AT ITS TEMPORARY TREE.

    python3 -m unittest tests/test_harness_stores.py

config/ beside the checkout is the owner's own (tests/configguard.py says
what is in it).  The same fault has now been found three times: a suite left
his theme dark; two unit modules went on writing digests.json and wheres.json;
and in a0.5.0 the harnesses behind tests/your_prompts.mjs and
tests/speech_door.mjs wrote his theme into prefs.json again, because the
studio's pages had started to save it (lib/prefs.js) and nobody had told the
two harnesses, which pointed the stores they had thought of and not that one.
Each time a store was redirected in the harness that had leaked and in no
other.  What was missing was a thing that asks, of every harness, about every
store.

WHAT IT DOES.  It reads the files and runs nothing.  The stores are FOUND in
lib/, not listed here (a constant of a module whose path is under "config"
and ends ".json", and a constant that is another module's store by another
name, as newlang.PERSONAL is languages.PERSONAL), so that a store added next
year is asked of every harness the day it is added, and the failure says
the line to put in.  Every script of tests/ that starts the server (it
imports `serve`, or imports one that does) must be named in HARNESSES below.
One that starts the server itself must assign or patch each store; one that
hands the serving to another harness must import it, and that one must do the
assigning.

WHAT IT DOES NOT DO.  It does not see a store whose path a function works
out from a root it is handed (lib/updater.py): there is no
constant to point elsewhere.  And it cannot tell that a harness runs before
the server does.  What watches those are the guard around the unit suite
(tests/test_config_untouched.py), the one smoke.py has, and the one release
step 1 puts around the loop of browser suites (tests/configguard.py save and
check): a look at what changed, where this is a look at what was written.
"""
import ast
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
LIB = ROOT / "lib"

# What each script of tests/ that starts the server does about config/: it points
# every store itself ("redirects", or "redirects in NAME" where it is a program
# in a string constant, run by the process it starts); it hands the serving to
# the harness named, which does; or it serves a scratch copy of the toolbox (the
# copy's own lib/ is imported, so the copy's own config/ is the one written).
HARNESSES = {
    "appmode_harness.py": "cardkit_harness.py",
    "analysis_harness.py": "redirects",
    "arasaac_harness.py": "redirects",
    # a0.8.5: Settings -> Sentence model (tests/sentmodel_door.mjs); its install goes into its own temp folder
    "sentmodel_harness.py": "redirects",
    # a0.8.7: Settings -> Models (tests/glossmodel_door.mjs); the models go into the <keep> folder it is given, never Parseh's own
    "glossmodel_harness.py": "redirects",
    # a0.8.7: the glossing option, the vocabulary tools and the count of meanings (tests/glossjob_pages.mjs,
    # tests/glosscount_page.mjs); it serves through cardkit_harness.serve_it, and points the lexicon, the counts and
    # the tasks at its tree
    "glossjob_harness.py": "cardkit_harness.py",
    # a0.8.7: the Dictionary door (tests/app_dictionary.mjs, tests/app_owncopy.mjs fixtures); it serves through
    # cardkit_harness.serve_it in its own temporary tree, the door's dict/ and dictionary/ stores in it
    "dictdoor_harness.py": "cardkit_harness.py",
    "backups_harness.py": "redirects",
    "cardkit_harness.py": "redirects",
    # a0.8.0: the Words door's pages (tests/smart/scenes/words.py); it also points the corpus, words, dict and arasaac stores at its tree
    "words_harness.py": "cardkit_harness.py",
    "words_levels_harness.py": "words_harness.py",
    # a0.8.1: the sentence block (lane D), the pair chooser and topics (lane E), levels, a book's sentences and the match (lane F)
    "words_sentence_harness.py": "words_harness.py",
    "words_pair_harness.py": "words_harness.py",
    "words_f_harness.py": "words_harness.py",
    # a0.8.3: which books and videos a pack uses (tests/words_shelf.mjs); it also points the shelf at its tree
    "words_shelf_harness.py": "words_harness.py",
    # a0.8.3: the Words evaluation's fixes on the page (tests/words_fixes_page.mjs)
    "words_fixes_page_harness.py": "words_f_harness.py",
    # a0.8.3: the transliteration line reads more words (tests/words_readings_page.mjs)
    "words_readings_harness.py": "words_harness.py",
    # a0.8.3: the readers' help after the answer (tests/words_after.mjs, tests/app_words_after.mjs)
    "words_after_harness.py": "words_harness.py",
    # a0.8.4: a pair without English and a compound in a sentence on the pages (tests/words_bridge_page.mjs), Your
    # words and sets (tests/words_list.mjs), a picture opened from the door (tests/words_picture_open.mjs)
    "words_bridge_harness.py": "words_harness.py",
    "words_list_harness.py": "words_harness.py",
    "words_picture_harness.py": "words_harness.py",
    # a0.8.5's harnesses (named at the integration): each serves through words_harness.serve_it
    "words_cgloss_harness.py": "words_harness.py",
    "words_funcwords_harness.py": "words_harness.py",
    "words_pictures_harness.py": "words_harness.py",
    "words_translit_harness.py": "words_harness.py",
    "words_another_harness.py": "words_harness.py",
    "words_arabic_line_harness.py": "words_harness.py",
    "words_guess_harness.py": "words_harness.py",
    "words_otherlines_harness.py": "words_harness.py",
    "words_sounds_harness.py": "words_harness.py",
    # a0.8.7: the words the written entries brought, on the pages (its pack built in the tree words_harness points)
    "words_written_harness.py": "words_harness.py",
    # a0.8.0 6.8: the outside collections' fake server and a Spanish-English tree (tests/words_outside.mjs)
    "outside_harness.py": "cardkit_harness.py",
    "decks_harness.py": "redirects",
    "doclinks_harness.py": "redirects",
    "languages_harness.py": "redirects",
    "no_terminal_harness.py": "redirects",
    "openfile_harness.py": "redirects",
    "prompts_harness.py": "redirects",
    "smoke.py": "redirects in SERVE_BOOT",
    "speech_harness.py": "redirects",
    "studio_harness.py": "redirects",
    "mobile_harness.py": "cardkit_harness.py",
    # a0.7.3: the shelves with sixty videos the find bar is driven on (tests/smart/page/hub-shelves.mjs)
    "shelffind_harness.py": "appmode_harness.py",
    # a0.7.0: the Devices page's server and the sync suites' whole installs (each in its own temporary tree)
    "devices_harness.py": "cardkit_harness.py",
    "sync_harness.py": "cardkit_harness.py",
    # a0.8.5: builds its two trees with app_device, and each install it starts is sync_harness.py serving that tree
    "shelf_pair.py": "app_device.py",
    "later_harness.py": "mobile_harness.py",
    "outline_harness.py": "mobile_harness.py",
    "vocab_harness.py": "later_harness.py",
    "making_agent.py": "scratch copy",
    # a0.7.1: the app launcher's device (mobile_harness) and its partner (sync_harness), each in its own tree
    "app_device.py": "mobile_harness.py",
    "startup_bench.py": "app_device.py",
}


def _constants(tree):
    """The module-level `NAME = value` statements of a parsed module ->
    [(NAME, value node)]."""
    return [(node.targets[0].id, node.value) for node in tree.body
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)]


# STORES OUTSIDE config/ THAT A SERVED PAGE WRITES (a0.8.7): the glossing doors' counts and scores (lexicon/, the
# corpus databases of lib/glosscorpus.py) and the texts door's texts (texts/).  A LIST, unlike the stores above: a
# rule that finds "a data folder of the checkout" finds twenty more that a harness reads and never writes (the
# shelves, the dictionaries).  Each is asked of every harness like a store of config/, and the list is held to the
# product by TheStoresAreFound (a rename fails it).  Every other place of the checkout is the sandbox's: under the
# runner tests/sandbox.py points it, and test_sandbox's InAChild says which one a module left.
OUTSIDE_CONFIG = {("glosscorpus", "CORPUS_DIR"), ("glosscorpus", "LEXICON_DIR"), ("glosslexicon", "LEXICON_DIR"),
                  ("texts", "STORE")}


def stores_of(lib=LIB):
    """Every file the product keeps in config/ whose path is a constant of its
    module -> {(module, NAME)}: what a harness can point elsewhere by assigning
    it; and OUTSIDE_CONFIG's, those of them this lib has."""
    trees = {}
    for path in sorted(Path(lib).glob("*.py")):
        try:
            trees[path.stem] = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            pass
    found = {(m, n) for m, n in OUTSIDE_CONFIG if m in trees and n in dict(_constants(trees[m]))}
    for module, tree in trees.items():
        for name, value in _constants(tree):
            strings = [n.value for n in ast.walk(value) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            if "config" in strings and any(s.endswith(".json") for s in strings):
                found.add((module, name))
            # a FOLDER of config/ kept by a module (a0.8.7: lib/tasks.py's config/tasks/, which unit runs wrote into
            # a checkout while nothing asked about it): a STORE constant joining "config" with a folder's name
            elif name.endswith("STORE") and "config" in strings and len(strings) >= 2:
                found.add((module, name))
    # A constant that is another module's store by another name (`PERSONAL =
    # languages.PERSONAL`, `from prefs import STORE`) is one more thing to
    # point: assigning the first leaves the copy where it was
    while True:
        more = set()
        for module, tree in trees.items():
            for name, value in _constants(tree):
                if (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name)
                        and (value.value.id, value.attr) in found):
                    more.add((module, name))
            for node in tree.body:
                if isinstance(node, ast.ImportFrom) and node.module:
                    for alias in node.names:
                        if (node.module, alias.name) in found:
                            more.add((module, alias.asname or alias.name))
        if more <= found:
            return found
        found |= more


def redirected(source):
    """The (module, NAME) pairs a script assigns, or patches for as long as it
    runs -> set.  Comments and strings do not count, only statements:
    `prefs.STORE = ...`, `patch.object(prefs, "STORE", ...)`, `setattr(prefs,
    "STORE", ...)`, wherever they stand in the file."""
    got = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                    got.add((target.value.id, target.attr))
        elif isinstance(node, ast.Call) and len(node.args) >= 2:
            call = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            first, second = node.args[0], node.args[1]
            if (call in ("object", "setattr") and isinstance(first, ast.Name)
                    and isinstance(second, ast.Constant) and isinstance(second.value, str)):
                got.add((first.id, second.value))
    return got


def program_in(source, constant):
    """The text of a program a script keeps in a string constant of its own (a
    subprocess is started with it) -> str, "" where there is none."""
    for name, value in _constants(ast.parse(source)):
        if name == constant and isinstance(value, ast.Constant) and isinstance(value.value, str):
            return value.value
    return ""


def redirecting_source(name, how, tests=TESTS):
    """The text in which a harness's redirecting statements are to be looked for."""
    text = (Path(tests) / name).read_text(encoding="utf-8")
    return program_in(text, how[len("redirects in "):]) if how.startswith("redirects in ") else text


def imports(source, what):
    """Does the script import the module `what`?"""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import) and any(a.name == what for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module == what:
            return True
    return False


def serving_scripts(tests=TESTS):
    """The scripts of tests/ (not the unit modules, which the guard around the
    unit suite watches) that start the server: the ones that import `serve`,
    and the ones that import one of those -> [file name]."""
    sources = {p.stem: p.read_text(encoding="utf-8") for p in Path(tests).glob("*.py") if not p.name.startswith("test_")}
    serving = {stem for stem, text in sources.items() if imports(text, "serve")}
    while True:
        more = {stem for stem, text in sources.items() if stem not in serving and any(imports(text, other) for other in serving)}
        if not more:
            return sorted(stem + ".py" for stem in serving)
        serving |= more


# A STORE POINTED BY THE VARIABLE ITS MODULE READS AT IMPORT (lib/glosslexicon.py, lib/glosscorpus.py:
# `LEXICON_DIR = os.environ.get("PARSEH_LEXICON_DIR") or ...`): a program that sets the variable before it imports
# them has pointed both.  tests/lib/server.mjs sets it for every harness FILE it starts; a program a suite spawns
# itself inherits nothing of it.
BY_VARIABLE = {"PARSEH_LEXICON_DIR": {("glosslexicon", "LEXICON_DIR"), ("glosscorpus", "LEXICON_DIR")}}


def by_variable(source):
    """The stores a program points by setting their variable: `os.environ["X"] = ...`, `os.environ.setdefault("X",
    ...)`, `os.environ.update(X=...)` -> {(module, NAME)}."""
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Attribute) and t.value.attr == "environ"
                        and isinstance(t.slice, ast.Constant)):
                    names.add(t.slice.value)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "environ"):
            if node.func.attr == "setdefault" and node.args and isinstance(node.args[0], ast.Constant):
                names.add(node.args[0].value)
            elif node.func.attr == "update":
                names |= {k.arg for k in node.keywords if k.arg}
    return set().union(*(BY_VARIABLE.get(n, set()) for n in names))


def points_all(source):
    """Does the script call tests/lib/stores.py's point(), which points every store of stores_of()?"""
    if not imports(source, "stores"):
        return False
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "point"
               and isinstance(n.func.value, ast.Name) and n.func.value.id == "stores" for n in ast.walk(ast.parse(source)))


def missing_from(source, stores):
    """What a script has not pointed elsewhere -> ["module.NAME", ...]."""
    if points_all(source):
        return []
    got = redirected(source) | by_variable(source)
    return sorted("%s.%s" % pair for pair in stores if pair not in got)


# PROGRAMS INSIDE THE SUITES (a0.8.7): a browser suite (tests/*.mjs) may keep the Python that starts serve.py in a
# template literal and spawn it itself (`const SERVE = String.raw\`...\``): a harness as much as a file of HARNESSES,
# that no list names.  The release run of a0.8.7 found three of them writing the checkout (tests/gloss_llm_book.mjs
# and tests/analysis_drive.mjs config/glosspace.json, tests/fa_colloquial_panel.mjs lexicon/fa-en.db).  They are
# FOUND, by what they do: a program that imports serve or assigns serve.ROOT.
_TEMPLATE = re.compile(r"(?:(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*)?(?:String\.raw)?`((?:[^`\\]|\\.)*)`", re.S)
_SERVES = re.compile(r"^\s*(?:import\s+(?:[\w.]+\s*,\s*)*serve\b|from\s+serve\s+import|serve\.ROOT\s*=)", re.M)


def _parse_program(text):
    """A template literal's text as Python, its `${...}` stand-ins replaced by a name -> ast or None."""
    try:
        return ast.parse(re.sub(r"\$\{[^}]*\}", "_js_", text))
    except (SyntaxError, ValueError):
        return None


def serving_programs(tests=TESTS):
    """Every Python program a browser suite keeps in a template literal and that starts the server -> [(where,
    text or None)], where = "file.mjs NAME" (or "file.mjs line N"); text None: it looks like one (it says `import
    serve` or `serve.ROOT =` at the start of a line) and does not parse as Python."""
    found = []
    for path in sorted(list(Path(tests).glob("*.mjs")) + list(Path(tests).glob("lib/*.mjs"))):
        js = path.read_text(encoding="utf-8")
        for m in _TEMPLATE.finditer(js):
            body = m.group(2)
            if not _SERVES.search(body):
                continue
            where = "%s %s" % (path.relative_to(tests), m.group(1) or "line %d" % (js.count("\n", 0, m.start()) + 1))
            tree = _parse_program(body)
            if tree is None:
                found.append((where, None))
                continue
            serves = imports(ast.unparse(tree), "serve") or ("serve", "ROOT") in redirected(ast.unparse(tree))
            if serves:
                found.append((where, ast.unparse(tree)))
    return found


class TheStoresAreFound(unittest.TestCase):
    def test_the_ones_the_product_keeps_are_among_them(self):
        # a search that found nothing would pass every harness for good: so it is held to what is known to be there
        found = stores_of()
        for pair in [("prefs", "STORE"), ("network", "STORE"), ("prompts", "STORE"), ("offline", "DIGESTS"),
                     ("offline", "WHERES"), ("latexthemes", "STORE"), ("speechconfig", "CONFIG"),
                     ("languages", "PERSONAL"), ("newlang", "PERSONAL"), ("drafts", "STORE")]:
            self.assertIn(pair, found, "%s.%s is a store the product keeps under config/ and the search did not find it" % pair)


    def test_the_ones_kept_outside_config_are_constants_of_the_product(self):
        found = stores_of()
        for pair in sorted(OUTSIDE_CONFIG):
            self.assertIn(pair, found, "%s.%s is no longer a module-level constant of lib/: say in OUTSIDE_CONFIG what "
                                       "it is now" % pair)


class TheHarnesses(unittest.TestCase):
    def test_every_script_that_starts_the_server_is_named_and_every_name_is_one(self):
        found = serving_scripts()
        self.assertEqual(sorted(HARNESSES), found,
                         "a script of tests/ that starts the server has to be named in HARNESSES (and what it does about config/ "
                         "said), and a name there has to be one that does")

    def test_a_harness_that_serves_points_every_store_at_its_temporary_tree(self):
        stores = stores_of()
        said = []
        for name, how in sorted(HARNESSES.items()):
            if not how.startswith("redirects"):
                continue
            lacks = missing_from(redirecting_source(name, how), stores)
            if lacks:
                said.append("tests/%s does not point %s at its temporary tree (a page it serves that saves one writes the "
                            "owner's own config/): `import <module>` and `<module>.<NAME> = str(tmp / \"config\" / \"<file>\")`, "
                            "as tests/decks_harness.py does" % (name, ", ".join(lacks)))
        self.assertEqual(said, [], "\n".join(said))

    def test_a_harness_that_hands_the_serving_on_hands_it_to_one_that_redirects(self):
        for name, how in sorted(HARNESSES.items()):
            seen = [name]
            while not (how.startswith("redirects") or how == "scratch copy"):
                self.assertTrue(imports((TESTS / seen[-1]).read_text(encoding="utf-8"), how[:-3]),
                                "tests/%s hands the serving to %s and does not import it" % (seen[-1], how))
                self.assertIn(how, HARNESSES, "%s is named as the harness that serves for tests/%s and is not in HARNESSES" % (how, seen[-1]))
                self.assertNotIn(how, seen, "tests/%s hands the serving round in a circle: %s" % (name, " -> ".join(seen + [how])))
                seen.append(how)
                how = HARNESSES[how]


class TheProgramsInTheSuites(unittest.TestCase):
    def test_the_search_finds_the_programs_that_serve(self):
        # a search that found nothing would pass every suite for good: held to three known to start serve.py
        where = [w for w, _ in serving_programs()]
        for known in ("gloss_llm_book.mjs SERVE", "analysis_drive.mjs SERVE", "fa_colloquial_panel.mjs SERVE"):
            self.assertIn(known, where, "%s starts serve.py and the search did not find it" % known)

    def test_a_program_in_a_suite_that_serves_points_every_store_at_its_temporary_tree(self):
        stores = stores_of()
        said = []
        for where, text in serving_programs():
            if text is None:
                said.append("tests/%s looks like a program that starts serve.py and is not Python this check can read"
                            % where)
                continue
            lacks = missing_from(text, stores)
            if lacks:
                said.append("tests/%s starts serve.py and does not point %s at its temporary tree" % (where, ", ".join(lacks)))
        self.assertEqual(said, [], "\n".join(said))


class TheCheckItself(unittest.TestCase):
    """DRIVEN ON TEXTS AND ON A FOLDER OF ITS OWN: the check that finds nothing
    wrong in the real files would pass if it could not find anything at all."""

    def lib(self, files):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        for name, text in files.items():
            (Path(td.name) / name).write_text(text, encoding="utf-8")
        return td.name

    def test_a_store_is_a_module_constant_whose_path_is_in_config(self):
        lib = self.lib({
            "alpha.py": 'import os\nSTORE = os.path.join(ROOT, "config", "alpha.json")\n',
            "beta.py": 'from pathlib import Path\nCONFIG = Path(__file__).parent.parent / "config" / "beta.json"\n',
            "gamma.py": 'import os\ndef path(root):\n    return os.path.join(root, "config", "gamma.json")\n',     # worked out by a function
            "delta.py": 'FOLDER = "config"\nNAMES = ("a.json",)\n',                                                  # no path
            "epsilon.py": 'LOG = "/x/config/epsilon.log"\n',                                                      # not a store
            "zeta.py": 'import os\nSTORE = os.path.join(HOME, "config", "zeta")\n',                              # a folder store
            "eta.py": 'import os\nPLACE = os.path.join(HOME, "config", "eta")\n',                                # a folder, no store
        })
        self.assertEqual(stores_of(lib), {("alpha", "STORE"), ("beta", "CONFIG"), ("zeta", "STORE")})

    def test_a_store_that_follows_another_by_default_is_none_and_a_path_put_back_is_found(self):
        # glossjob.PACE_STORE since 46a2fe13: None, "beside prefs.STORE"; nothing to point. Someone who gives it its
        # checkout path again makes it a store of config/, asked of every harness at once
        self.assertEqual(stores_of(self.lib({"pace.py": 'PACE_STORE = None\n'})), set())
        self.assertEqual(stores_of(self.lib({"pace.py": 'import os\nPACE_STORE = os.path.join(ROOT, "config", "glosspace.json")\n'})),
                         {("pace", "PACE_STORE")})

    def test_a_copy_of_a_store_under_another_name_is_one_more_to_point(self):
        lib = self.lib({
            "alpha.py": 'import os\nSTORE = os.path.join(ROOT, "config", "alpha.json")\n',
            "copied.py": 'import alpha\nSAME = alpha.STORE\n',
            "imported.py": 'from alpha import STORE\nfrom alpha import STORE as OTHER\n',
            "chained.py": 'import copied\nAGAIN = copied.SAME\n',
        })
        self.assertEqual(stores_of(lib), {("alpha", "STORE"), ("copied", "SAME"), ("imported", "STORE"), ("imported", "OTHER"), ("chained", "AGAIN")})

    def test_a_script_points_a_store_by_assigning_or_patching_it_and_not_by_saying_so(self):
        source = '''
"""prefs.STORE = "in a docstring" """
import prefs, network
from unittest import mock
# network.STORE = "in a comment"
label = "offline.DIGESTS = in a string"
def serve_it(tmp):
    prefs.STORE = str(tmp / "config" / "prefs.json")
    with mock.patch.object(network, "STORE", "x"):
        pass
    setattr(offline, "WHERES", "y")
'''
        self.assertEqual(redirected(source), {("prefs", "STORE"), ("network", "STORE"), ("offline", "WHERES")})

    def test_a_harness_with_a_store_missing_is_told_which(self):
        # the prompts harness as it was before a0.5.0's step 1 found it: the network and the prompts, and nothing else
        old = ('import network, prompts\n'
               'tmp = make()\n'
               'network.STORE = str(tmp / "config" / "network.json")\n'
               'prompts.STORE = str(tmp / "config" / "prompts.json")\n')
        stores = {("prefs", "STORE"), ("network", "STORE"), ("prompts", "STORE"), ("offline", "DIGESTS")}
        self.assertEqual(missing_from(old, stores), ["offline.DIGESTS", "prefs.STORE"])
        self.assertEqual(missing_from(old + 'prefs.STORE = 1\noffline.DIGESTS = 2\n', stores), [])

    def test_a_program_in_a_string_constant_is_read_as_a_program(self):
        # smoke.py starts serve.py through a boot program it keeps in SERVE_BOOT: the statements there are the redirects,
        # and only in the constant that is named (what the rest of the file says in strings is prose)
        tests = self.lib({"boot.py": 'SERVE_BOOT = """\nimport prefs\nprefs.STORE = "x"\n"""\nPROSE = "network.STORE = y"\n'})
        self.assertEqual(redirected(redirecting_source("boot.py", "redirects in SERVE_BOOT", tests)), {("prefs", "STORE")})
        self.assertEqual(program_in((Path(tests) / "boot.py").read_text(encoding="utf-8"), "NOT_THERE"), "",
                         "a constant that is not there says nothing")

    def test_a_program_in_a_suite_is_found_by_what_it_does(self):
        tests = self.lib({
            "a.mjs": "const SERVE = String.raw`\nimport sys\nimport prefs, serve\nprefs.STORE = 'x'\nserve.main()\n`;\n"
                     "const ROOTED = `\nimport serve as s\nserve.ROOT = '${tmp}'\n`;\n"
                     "const BUILD = String.raw`\nimport books\nbooks.make()\n`;\n"          # serves nothing
                     "const PROSE = 'import serve';\n"                                      # not a template
                     "const BROKEN = String.raw`\nimport serve\nif x\n`;\n",             # says it and is no Python
        })
        got = dict(serving_programs(tests))
        self.assertEqual(sorted(got), ["a.mjs BROKEN", "a.mjs ROOTED", "a.mjs SERVE"])
        self.assertIsNone(got["a.mjs BROKEN"])
        self.assertEqual(missing_from(got["a.mjs SERVE"], {("prefs", "STORE"), ("network", "STORE")}), ["network.STORE"])

    def test_a_call_to_the_shared_helper_points_every_store(self):
        stores = {("prefs", "STORE"), ("glossjob", "PACE_STORE")}
        self.assertEqual(missing_from("import stores\nstores.point(tmp)\n", stores), [])
        self.assertEqual(missing_from("import stores\n", stores), ["glossjob.PACE_STORE", "prefs.STORE"], "imported, not called")
        self.assertEqual(missing_from("point(tmp)\n", stores), ["glossjob.PACE_STORE", "prefs.STORE"], "another point()")

    def test_the_shared_helper_points_every_store_at_the_tree_and_none_at_the_checkout(self):
        # driven: tests/lib/stores.py in a child of its own, then every store read back from its module, glossjob
        # (which serve.py imports only on a request) among them
        import json
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as td:
            code = ("import sys, json, importlib; sys.path.insert(0, %r); import stores; done = stores.point(%r)\n"
                    "got = {k: str(getattr(importlib.import_module(k.split('.')[0]), k.split('.')[1])) for k in done}\n"
                    "import glossjob; pace = glossjob._pace_file()\n"
                    "import os; print(json.dumps([got, os.environ['PARSEH_LEXICON_DIR'], pace]))" % (str(TESTS / "lib"), td))
            # the child as a fresh program runs it, outside the runner's sandbox: there tests/sandboxsite has already
            # moved every store out of the checkout, and the helper rightly leaves a store that is already outside
            env = {k: v for k, v in __import__("os").environ.items()
                   if k not in ("PARSEH_LEXICON_DIR", "PARSEH_SANDBOX", "PARSEH_SANDBOX_TRACKED", "PYTHONPATH")}
            r = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True, env=env, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            got, lexicon, pace = json.loads(r.stdout.strip().splitlines()[-1])
            wanted = {"%s.%s" % p for p in stores_of()}
            self.assertEqual(set(got), wanted, "every store found is pointed")
            for k, v in got.items():
                self.assertTrue(v.startswith(td + "/"), "%s = %s, not in the tree" % (k, v))
            # a file DERIVED from another store is where its root store is: since pages' 46a2fe13 the pace file lies
            # beside prefs.STORE while glossjob.PACE_STORE is None (no store of its own then, and none to point); where
            # it is assigned, it is a store like the others (found, pointed). Either way it is in the tree.
            self.assertEqual(pace, td + "/config/glosspace.json")
            self.assertEqual(got["prefs.STORE"], td + "/config/prefs.json")
            self.assertEqual(lexicon, td + "/lexicon")

    def test_a_store_whose_folder_is_a_link_out_of_the_checkout_is_pointed_all_the_same(self):
        # a laid copy's corpus/ is a link to the kept install (tests/setups.py): resolved, it looked "outside the
        # checkout" and was left, so a page would have written the install (red so in the full set-up, 12-26)
        sys_path = str(TESTS / "lib")
        import sys
        sys.path.insert(0, sys_path)
        self.addCleanup(sys.path.remove, sys_path)
        import stores
        with tempfile.TemporaryDirectory() as td:
            root, away = Path(td) / "root", Path(td) / "away"
            away.mkdir()
            root.mkdir()
            (root / "corpus").symlink_to(away)
            self.assertEqual(stores._under(root / "corpus" / "x.db", root), "corpus/x.db")
            self.assertTrue(stores._under(away / "x.db", root).startswith(".."), "the install itself is outside")

    def test_the_lexicon_is_pointed_by_its_variable_too(self):
        stores = {("glosslexicon", "LEXICON_DIR"), ("glosscorpus", "LEXICON_DIR"), ("prefs", "STORE")}
        for line in ("os.environ['PARSEH_LEXICON_DIR'] = 'x'", "os.environ.setdefault('PARSEH_LEXICON_DIR', 'x')",
                     "os.environ.update(PARSEH_LEXICON_DIR='x')"):
            self.assertEqual(missing_from("import os\n%s\n" % line, stores), ["prefs.STORE"], line)
        self.assertEqual(missing_from("import os\nos.environ['OTHER'] = 'x'\n", stores),
                         ["glosscorpus.LEXICON_DIR", "glosslexicon.LEXICON_DIR", "prefs.STORE"])

    def test_the_scripts_that_start_the_server_are_found_and_the_unit_modules_are_left_to_their_own_guard(self):
        tests = self.lib({
            "a_harness.py": "import serve\n",
            "b_harness.py": "def go():\n    import serve\n",
            "c_helper.py": "import json\n",
            "test_d.py": "import serve\n",
            "e_harness.py": "from serve import Handler\n",
            "f_harness.py": "def go():\n    import e_harness\n",        # serves through another
            "g_harness.py": "import f_harness\n",                       # and through that one
        })
        self.assertEqual(serving_scripts(tests), ["a_harness.py", "b_harness.py", "e_harness.py", "f_harness.py", "g_harness.py"])


if __name__ == "__main__":
    unittest.main()
