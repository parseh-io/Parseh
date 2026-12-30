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
| **The plain Python modules** | `tests/test_*.py` | with `--modules`. `tests/run.py` still runs them for it, and those that wanted an installed part are played once more where the parts are |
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

## What is installed: kept, never downloaded

A test downloads nothing. `PARSEH_TEST_STORE` names a folder laid out as a Parseh tree (`dict/`, `analysis/`, `corpus/`,
`mt/`, …) with what Parseh can install; it is only read, and a file written there meanwhile is a red. Without it the
checks that want a part are `NOT RUN HERE`.

- **Nothing of the owner's books or videos may be in it, ever.** A pack of words may hold sentences of them, and to look is
  to read them: so no copy laid for the tests has one, and a test that needs one asks by name (`needs_pack` in
  `tests/installed.py`). It gets only a pack that `tests/packs.json` names with its sum; no other is opened.
- `python3 tests/laysetup.py full <folder>` lays a copy of a commit with all of it, by links, to try something by hand;
  `remove <folder>` takes it away.
- The folder is permanent. No run, cleanup or end-of-work step deletes it.

## The toolchain

These are the paths on the computer the suites were written on.

- Deno 2.9, with `npm:playwright-core@1.52.0` in Deno's own cache.
- Python: `PARSEH_PYTHON`, the conda environment the suites name.
- Chromium: `CHROME_BIN=~/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome`, Chrome for Testing
  151.0.7922.34. Beside it is `chromium_headless_shell-1234/chrome-headless-shell-linux64/`.
- WebKit: none. Playwright 1.52 refuses it on Ubuntu 26.04 ("Playwright does not support webkit on
  ubuntu26.04-x64"), so `ipad_narration` and `words_ipad` are not run here, and the summary says so.

### The browsers are restored by hand, never by `playwright install`

Never run `playwright install` in `~/.cache/ms-playwright`, by any version and in any form. Before it fetches
anything, an install removes every browser that its own version has not registered under `.links/`, including the
ones the suites use. On 2026-12-24, `playwright-core@1.52.0 install webkit` deleted `chromium-1234` and
`chromium_headless_shell-1234`. It then failed, because WebKit is not offered for this system. Every browser suite
on the computer stopped until the build was put back.

To put a browser back, fetch the same build into a temporary folder and put it at the same path:

1. Download from Playwright's CDN, with a plain client:
   `https://cdn.playwright.dev/builds/cft/151.0.7922.34/linux64/chrome-linux64.zip` and
   `.../chrome-headless-shell-linux64.zip`.
2. Check that each archive opens whole (`unzip -l`).
3. Unzip into `chromium-1234/` and `chromium_headless_shell-1234/`.
4. Add the empty marker files `INSTALLATION_COMPLETE` and `DEPENDENCIES_VALIDATED` to each folder.
5. Check with `chrome --version`.

Leave nothing under `.links/`.
