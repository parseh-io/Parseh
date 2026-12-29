# Parseh's tests

The browser suites are `tests/*.mjs`. They run under Deno with `npm:playwright-core@1.52.0` and a Chromium named by
`CHROME_BIN`. The runner is `tests/run_browser.py`, and its docstring has the details: where a suite runs, the
slots, the verdicts and the record. The Python side has its own runner, `tests/run.py`.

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
tier stays on the disk. A test that needs a real disk finds a folder of one in `PARSEH_TEST_DISK`.

**The tools around the runners**, each with its use in `docs/releasing.md`, step 1:

| | |
|---|---|
| `tests/reach.py <base>` | the modules and suites that read what changed since `<base>`, and the commands that run exactly them. **Run what it names before every report.** `tests/reach.json.gz` is its map, made by a whole run with `--reach` |
| `tests/laysetup.py bare\|full <folder>` | lays a set-up in one command, the files git ignores included; `check` says what a copy lacks |
| `--against release` | on either runner: which reds are new, which as before (`tests/baseline/`, the last release's records) |
| `tests/noinstalls.py` | a test whose words say "no translator", "no dictionary" or "nothing installed" makes it so itself, or it is red in the full set-up |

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

A release's tests download nothing. The real parts the `installed` tier and the opt-in checks use come from the
copies kept in `~/.cache/parseh-test-parts`. That covers models, dictionaries, packs, the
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
