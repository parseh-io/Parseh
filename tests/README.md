# Parseh's tests

```bash
python3 tests/smart/run.py words kit
```

plays the tests whose file has one of these words in its name; with no word, every function test and every page test.
`--journeys`, `--modules` and `--old` add the other kinds, and `--all` is the release's check (`docs/releasing.md`,
step 1), which runs alone on the computer. Everything else runs whenever a lane likes: there is no lock, no slot and no
queue (the owner, 2026-12-30).

| What | Where | Runs |
|---|---|---|
| **The smart tests** | `tests/smart/` | a function, a page alone, a journey with the real server: each check at the lowest place that can see its fault. **A new check is written here** ([how](smart/README.md)) |
| **The plain Python modules** | `tests/test_*.py` | with `--modules`. `tests/run.py` still runs them for it |
| **The old browser suites** | `tests/*.mjs` | with `--old`, those `tests/smart/carries.txt` lists: on the tests' clock, or `real` (in real time, by itself), or `never` and why. One that is not listed is in no check |

What a move into the smart tests dropped is in `tests/DROPPED-a0.8.8.tsv`, with the reason. After a test is deleted,
`python3 tests/smart/run.py --rows` takes its name out of the lists that still hold it.

A line of a green run that begins with `!!` and holds *the tests' guard refused …* is expected: a function test may start
no program, and Parseh says there that it went on without one.

## No red is carried, and nothing is silently not run

The rule is the owner's, and `docs/releasing.md`, *No red is carried*, says it whole. For whoever writes or touches a
test:

- **A red is mended when it is found**, in Parseh or in the test, whoever made it. There is no list of known reds.
- **A red is read, not run again.** Its own output says what was asked, what was seen and, in a journey or an old suite,
  what happened in its order. No retry, no repeat, no longer limit, no looser tolerance.
- **A part that does not run says so**: `skip(reason)` for a suite, `skipped(what, reason)` for a part of one,
  `skipTest` or `tests/installed.py`'s markers in Python. It is then a line `NOT RUN HERE` in the summary, which goes to
  the owner with a release. A printed line is not counted by anybody, and `tests/lib/browserlint.py` (`silent-skip`)
  refuses it.
- **A port is bound by the server's own process, or held for it, never opened, closed and hoped for**: another program
  can take it in between. In a browser suite `tests/lib/server.mjs` or `applaunch.mjs` does it (the lint's `port-range`
  refuses the old way, and a port drawn from a range); in Python `tests/heldport.py`: `Held()` for a server,
  `nobody(test)` for a port that refuses (`tests/test_heldport.py` reads every file of `tests/`).
- **No outcome depends on the date.** What the Words door draws by the day is drawn as on one fixed day in every server
  an old suite starts (`tests/lib/drawday.py`). For one with a date in it, try it:
  `python3 tests/onday.py 2026-12-31,2027-02-28 deno run --allow-all tests/<suite>.mjs` moves the clock of the server,
  the browser and the test.
- **A test that needs a real disk** finds a folder of one in `PARSEH_TEST_DISK` (a plain module): the others' files are in
  memory.
- **A check over a list first asserts that the list is not empty.** `rows.every(…)` of no rows is true.
- **A test says what it needs and gets it**: what is installed (`tests/installed.py`), what it makes for itself, or
  `tests/noinstalls.py` for the lack of it, so that it says the same where everything is installed and where nothing is.

## Exit codes

- 0 means green: everything ran, or what did not is said.
- 77, of an old suite or of `tests/run.py`, means skipped, with a `SKIP: <reason>` line. A skip is never green.
- Anything else is red.

## What is installed: in the repository, or laid by one command

**A test checks what Parseh does, never what one computer has** (the owner, 2026-12-31). A pack, a dictionary or a model
is built again and again and says something else each time: a test that depends on one build of it is a fault of the test. So, in
this order:

1. **A test says its own words**: a dictionary of three rows, a pack of two, made in its folder (`own_pack` in
   `tests/test_glossing.py`). Clear to read, and the same for ever.
2. **Where the real entries are the point** (does the rule still hold on what Wiktionary really says of this word?), they
   are kept in the repository: `tests/small`, a few rows of each dictionary and the real programs' answers to these very questions.
   `import smallparts; smallparts.show()` at the top of a module shows them, and nothing the computer has installed is looked at.
3. **Where the question is whether the real program starts and answers**, it has to be here: `PARSEH_TEST_STORE` names a folder that
   has it. There are four such programs. Without them the few tests that ask them are `NOT RUN HERE`.

`python3 tests/laystore.py <folder>` makes that folder on any computer, with the browser of the tests: its head says how. **It is
the only thing here that downloads**; a test does not. The folder is only read, and a file written there during a run is a red.

- **Nothing of anybody's books or videos may be in it.** A pack of words may hold sentences of them, and to look is to read them:
  no copy laid for the tests has one, and no test opens one that is there. It makes its own.
- `python3 tests/laysetup.py full <folder>` lays a copy of a commit with everything Parseh can install, by links, to try
  something by hand; `remove <folder>` takes it away.

- **What a build leaves in the tests' own books** (`reader/`, `main.pdf` in `tests/fixtures/books`) is taken away by both runners
  before they begin (`tests/leftovers.py`): a test copies those books, and must find what the repository has.

### Cutting the small parts again

Only when a test asks a real entry that is not there. Its log then says `smallparts: no answer kept for …`, or the word is not
found. Try first to say the word in the test itself. If it must be the real one, with the change committed:

```bash
python3 tests/laystore.py ~/parseh-everything --everything
python3 tests/laysetup.py full /dev/shm/parseh-cut --from ~/parseh-everything
cd /dev/shm/parseh-cut && python3 tests/smallparts.py cut
```

and `tests/small` of that copy goes in place of the checkout's. The first command fetches every dictionary and model (tens of
gigabytes with what is thrown away again); the last runs the modules that show the small parts against the real ones, keeps every row and every
answer they read, asks each question again of what it kept, and says any that is answered otherwise. A dictionary built today is
not the one of last month: a test that a newer one contradicts asks too much of it, and is written again.

## The toolchain

`docs/releasing.md`, *Before you start*, says what a computer needs and how it gets it. In short:

- Deno, from Parseh's environment. It fetches `npm:playwright-core@1.52.0` once, into its own cache.
- Python: the environment's, first on the path (`PARSEH_PYTHON` where an old suite is run by itself).
- Chromium: the one `CHROME_BIN` names, else the one `tests/laystore.py` laid, else the newest a Playwright left in
  `~/.cache/ms-playwright` (`python3 tests/chromium.py` says which). An old suite run by itself wants `CHROME_BIN` set.
- WebKit: Playwright's own, where it offers one for the system. Without it `ipad_narration` and `words_ipad` are not run, and the summary
  says so.

**Never `playwright install`**, by any version and in any form. Before it fetches anything, an install removes every
browser that its own version has not registered. On 2026-12-24 one deleted the Chromium of the tests and then failed, and
every browser suite on that computer stopped. `python3 tests/chromium.py <folder>` puts back the very build, checked against its sum.
