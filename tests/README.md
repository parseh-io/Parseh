# Parseh's tests

The browser suites are `tests/*.mjs`. They run under Deno with `npm:playwright-core@1.52.0` and a Chromium named by
`CHROME_BIN`. The runner is `tests/run_browser.py`, and its docstring has the details: where a suite runs, the
slots, the verdicts and the record. The Python side has its own runner, `tests/run.py`.

## The smart tests

A new check is written in `tests/smart/` ([how](smart/README.md)): at the function where the function can show the fault,
on the page alone where only a page can, in a journey with the real server where only that can. `python3
tests/smart/run.py` runs them all; `tests/smart_tests.mjs` is the same run as a suite of the browser runner. The suites
below are the older form and are moving there; what a move dropped is in `tests/DROPPED-a0.8.8.tsv`, with the reason.

## The tiers

The lists are in `tests/lib/tiers.json`.

| tier | what runs | when |
|---|---|---|
| `lint` | `tests/lib/browserlint.py` over every suite | at every change, in seconds |
| `gate` | the suites `tiers.json` names `gate`: a person's main path on each page and form | when `tests/reach.py` meets a file it does not know (nine minutes of suites, run several at once) |
| `full` | every suite except the timing and installed ones | before a release (`docs/releasing.md`, step 1) |
| `timing` | the suites that assert on seconds | alone on a quiet computer, one after another, with their numbers recorded |
| `installed` | the suites that need a named real part (a model, the network) | where the parts are |

```bash
python3 tests/run_browser.py --tier gate
```

**Where the files are.** Both runners keep what the tests write in memory (`tests/memfiles.py`; `--files disk` for the
old place), because Parseh asks the disk to have every record of a sync and a test's disk is thrown away. The timing
tier stays on the disk. A test that needs a real disk finds a folder of one in `PARSEH_TEST_DISK`. The run's first line
and its record (`memory`) say where the files are: read it before a red is called slow. A browser suite's `TMPDIR` must
be short, for the browser's socket: where yours is long the suites' files are in a second folder of the run's, in memory
when the run is and in `~/.cache/pb` when it is on the disk, and the same line says which.

**The tools around the runners**, each with its use in `docs/releasing.md`, step 1:

| | |
|---|---|
| `tests/reach.py <base>` | the modules and suites that read what changed since `<base>`, and the commands that run exactly them. **Run what it names before every report**; over an hour of browser suites it says so, and a lane then runs its own and the gate, never a whole-tier list beside another lane's. `tests/reach.json.gz` is its map, made by a whole run with `--reach` |
| `tests/laysetup.py bare\|full <folder>` | lays a set-up in one command, the files git ignores included; `check` says what a copy lacks |
| `--against release` | on either runner: which reds are new, which as before (`tests/baseline/`, the last release's records). A red as before is a red |
| `tests/testrecord.py release <records>` | may this commit be released? It reads the whole check's eight records together and names every reason why not |
| `tests/notrun.json` | what this computer cannot run, with why. A check that ran nowhere and is not in it stops a release |
| `tests/noinstalls.py` | a test whose words say "no translator", "no dictionary" or "nothing installed" makes it so itself, or it is red in the full set-up |

## No red is carried, and nothing is silently not run

The rule is the owner's (2026-12-29) and `docs/releasing.md`, *No red is carried*, says it whole. For whoever writes or
touches a test:

- **A red is mended when it is found**, in Parseh or in the test, whoever made it. There is no list of known reds.
- **A suite red once is mended, not run again.** `tests/repeat.py <suite> -n 20` before the mend is committed.
- **A suite rewritten** (its waits, its server, its toolbox) is a new suite with old checks. It is accepted with: every
  check of the old form in the new one, by name (a list of what differs; one dropped goes to the owner first); the lint
  clean; 20 green runs, no red among them, three at least in each set-up and at least eight of them in copies at once; and
  it can still fail: what it was written to catch is broken in a copy, and it says so.
- **A part that does not run says so**: `skip(reason)` for a suite, `skipped(what, reason)` for a part of one,
  `skipTest` or `tests/installed.py`'s markers in Python. A printed line is not counted by anybody, and
  `tests/lib/browserlint.py` (`silent-skip`) refuses it.
- **A part that needs a switch no run gives** (a real fetch, WebKit) is declared in `tests/notrun.json`, with the switch and
  why. Only what this computer cannot run, or downloads the real thing, is entered.
- **A port is bound by the server's own process, or held for it, never opened, closed and hoped for**: another program
  can take it in between, with suites side by side. In a browser suite `tests/lib/server.mjs` or `applaunch.mjs` does it
  (the lint's `port-range` refuses the old way, and a port drawn from a range); in Python `tests/heldport.py`:
  `Held()` for a server, `nobody(test)` for a port that refuses (`tests/test_heldport.py` reads every file of `tests/`).
- **No outcome depends on the date.** What the Words door draws by the day (the next word, its exercise) is drawn as on
  one fixed day in every server a suite starts (`tests/lib/drawday.py`, put in place by `bindfree.py`; a server started
  past both is a fault). For what is counted by the day, and for any new suite with a date in it, try it:
  `python3 tests/onday.py 2026-12-31,2027-02-28 deno run --allow-all tests/<suite>.mjs` moves the clock of the server,
  the browser and the test. No rule of the lint can see this; the drive can.
- **A check over a list first asserts that the list is not empty.** `rows.every(…)` of no rows is true.
- **A test says what it needs and gets it**: what the set-up has installed (`tests/installed.py`), what it makes for
  itself, or `tests/noinstalls.py` for the lack of it. Not an environment variable that no run sets.

**Parallel lanes share three run locks** in one folder (the coordinator's ruling of 2026-12-26; on the owner's
computer `~/.cache/parseh-tests-tmp/s3/`). Each lets one run at a time, in the form
`flock -o -w 21600 <folder>/<lock> nice -n 19 <command>`, taken per run, never around a batch (`-o`: the
lock's descriptor is closed in the command, so a server the command leaves behind can never hold the lock):

| lock | for |
|---|---|
| `py-run.lock` | a Python unit module in the bare set-up that loads no translator and no model (the runners' and the toolbox's own unit tests) |
| `product-run.lock` | the product lanes' browser suites and drives |
| `family-run.lock` | the tests lanes' runs, and anyone's heavy run |

A timing-tier run takes every `*.lock` in that folder, in name order (family, product, py, and any other lock
of the release's work such as `sweep-run.lock`), so it runs alone. `tests/run_browser.py --tier
timing` takes them itself when `PARSEH_RUN_LOCKS` names the folder; such a run is never wrapped in `flock` too (it
would wait on itself).

## Exit codes

- 0 means green: everything ran.
- 77 means skipped, with a `SKIP: <reason>` line. A skip is never green.
- Anything else is red.

A suite that is absent a part it needs (Playwright's WebKit, a built list, a model) exits 77 and names the part.

## Real parts: kept copies, never a download

A release's tests download nothing. The `installed` tier runs in a laid full copy, on the parts that copy has
installed; the opt-in checks, and a run of that tier elsewhere (`PARSEH_TEST_PARTS`), use the copies kept in `~/.cache/parseh-test-parts`. That covers models, dictionaries, packs, the
`*_REAL` and `SOUND_LIST_DB` files and the like.

- A copy is refreshed only when the part's pinned version changes, and then only that part.
- The folder is permanent. No run, cleanup or end-of-work step deletes it.
- A suite whose part is not there skips with 77 and says which part. It never fetches the part itself.

## The toolchain

These are the paths on the computer the suites were written on.

- Deno 2.9, with `npm:playwright-core@1.52.0` in Deno's own cache.
- Python: `PARSEH_PYTHON`, the conda environment the suites name.
- Chromium: `CHROME_BIN=~/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome`, Chrome for Testing
  151.0.7922.34. Beside it is `chromium_headless_shell-1234/chrome-headless-shell-linux64/`.
- WebKit: none. Playwright 1.52 refuses it on Ubuntu 26.04 ("Playwright does not support webkit on
  ubuntu26.04-x64"), so `ipad_narration` and `words_ipad` are skipped whole here and name the part.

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
