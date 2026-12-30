# Releasing Parseh

*The checklist a release follows, from the first test to the published zip,
and what to do when a published release turns out to be bad. Written to be
followed blindly: somebody who remembers nothing about the last release must
be able to make the next one from this page alone. Decided with the owner on
2026-09-24 and 2026-09-25.*

**Releasing is a developer's act.** Every command below is one line, typed in
a terminal (Linux or macOS) at the top of a copy of Parseh's source code — a
`git clone` of the repository, called *the checkout* here. Nobody who uses
Parseh ever runs any of them. The steps that happen in a browser are said as
the pages say them.

**What a release is.** One commit, tagged with its version exactly as
`VERSION` spells it (no `v` in front), and one zip built from it, `parseh-<version>.zip`: the program without
its tests, its demo GIFs or the repository's own files, with
`.parseh-release.json` inside — the list of every file it ships with a
checksum for each, the version, the commit, the data formats this version
writes, and what `environment.yml` asked for. An install made from the zip
keeps that list, and **Settings → Updating Parseh** reads it to update in
place. GitHub builds the zip when the tag is pushed and leaves it as a
**draft**, which only the repository's owner can see; publishing it is a
separate act, by hand.

**What a rehearsal is.** Before the version's own tag, the whole road is
tried once under a rehearsal's tag, `<version>-rc1` (`a0.3.2-rc1`, say): the
same zip, named `parseh-<version>-rc1.zip`, whose list says `<version>-rc1`,
left by GitHub as a draft marked **pre-release**. It is looked at, then
deleted with its tag. Parseh counts `<version>-rc1` as coming before
`<version>` (and `-rc2` after `-rc1`), so an install made from a rehearsal
updates forward to the release. A rehearsal may be made before the release's
day is written; the version's own tag may not. `VERSION` never says `-rc`:
it is only ever a tag's name.

## Contents

- [What the machines check, and what they do not](#what-the-machines-check-and-what-they-do-not)
- [Before you start](#before-you-start)
- [No red is carried](#no-red-is-carried)
- [The checklist](#the-checklist)
  1. [The suites](#1-the-suites)
  2. [The version](#2-the-version)
  3. [The guide, compiled](#3-the-guide-compiled)
  4. [The rehearsal's commit, and its build](#4-the-rehearsals-commit-and-its-build)
  5. [No longer done: the rehearsal on Parseh-test](#5-no-longer-done-the-rehearsal-on-parseh-test)
  6. [The rehearsal, on GitHub](#6-the-rehearsal-on-github)
  7. [The day, and the release commit](#7-the-day-and-the-release-commit)
  8. [Tag and push: GitHub's draft](#8-tag-and-push-githubs-draft)
  9. [The draft is what you built](#9-the-draft-is-what-you-built)
  10. [Publish](#10-publish)
  11. [Parseh-mine, from GitHub](#11-parseh-mine-from-github)
  12. [Afterwards](#12-afterwards)
- [Where Parseh lives](#where-parseh-lives)
- [When a draft is wrong](#when-a-draft-is-wrong)
- [When a published release is bad](#when-a-published-release-is-bad)
- [The first managed release](#the-first-managed-release)

## What the machines check, and what they do not

A step a machine enforces is a step nobody can forget. These are enforced:

| Who | Refuses |
|---|---|
| `lib/release.py check`, run by GitHub before it builds anything | a tag, `VERSION`, `CHANGELOG.md`'s newest heading and What's new's newest heading (`html-guide/markdown/reference/whats-new.md`) that do not all name the same version; a tag that is neither a version nor a rehearsal of one (`-rc1`, `-rc2` …: not `-rc0`, `-rc01`, `-RC1` or `-beta`); an empty newest section. For a **version's own tag**, also: a changelog heading that still says `unreleased`, a What's new heading that still says `not yet released`, and the two giving different days. A **rehearsal's tag** passes with both still undated. GitHub then makes no draft, and the run is red. |
| `lib/release.py guide`, run by GitHub before it builds anything | a compiled guide (`html-guide/site/`, which ships as committed) that is not what the guide's sources compile to — a page, a picture, the guide's engine or the studio's renderer changed after the last compile — or whose last compile had errors, or that is missing. GitHub then makes no draft. |
| `lib/release.py build`, locally and on GitHub | a release missing a folder Parseh writes into or a file it cannot do without; a `.bat` without CRLF line endings; a launcher that lost its executable bit; anything personal or any content (`.tls/`, a file in `config/`, `books/`, `dict/` and the rest other than a `.gitkeep` or a `README.md`); `tests/` or a GIF in `docs/`; a symbolic link. `--tag` refuses a tag that is not `VERSION`'s own or a rehearsal of it. It writes no zip then. |
| the release workflow (`.github/workflows/release.yml`) | building over a release that is already published: a published release is never replaced. An earlier **draft** of the same tag is replaced. It marks a rehearsal's draft **pre-release** and a version's draft not. **When a release is published**, a version's own tag published as a pre-release has the mark taken off and is made the latest (a guard for step 10's one box ticked by hand); marking a release pre-release later, to withdraw it, is left alone. It runs **no test suite**. |
| `tests/smart/fn/install-guide-site.py` | a guide page *What changed, version by version* whose `## ` headings are not the changelog's versions, in its order, with its days. |
| `tests/smart/fn/install-version.py` | a `VERSION` that is not one line holding a version (never a rehearsal's name); a version written by hand anywhere in the code; a `README.md` that names a version (it links to the newest release instead, so it never goes stale); a kind of file Parseh keeps without a data-format number in `lib/version.py`. |
| `tests/smart/fn/install-release.py` | an `export-ignore` list in `.gitattributes`, a `/dist/` rule in `.gitignore`, or a release workflow that drifted from what this page relies on (its steps and their order — check, guide, build, notes, pre-release or not, the draft — and no test suite in it) — and the builder's own refusals, each driven in a scratch repository. |

**Not enforced — this page is the only guard:** that the suites were run
at all (GitHub runs none: they need a browser and the whole toolchain, which
are on your computer; once run, `tests/testrecord.py release` says whether the
commit may be released); the rehearsal on
GitHub (step 6); the publishing; the guide's run on GitHub Pages, launched by you (8.4);
Parseh-mine's update from GitHub; everything under *Afterwards*. **And not
looked at by anybody before publishing:** a real install of the previous
release updated to this one (step 5).

## Before you start

- **The checkout**, on `main`, up to date with GitHub (`git pull`), with
  the right to push to it.
- **Parseh's environment** on the terminal's path, so that `python3` is the
  environment's and `deno` is there. From the checkout:

  ```bash
  export PATH="$(dirname "$(python3 lib/runtime.py python)"):$PATH" PARSEH_PYTHON="$(python3 lib/runtime.py python)"
  ```

- **A Chromium** for the browser suites, named by `CHROME_BIN`. The one
  Playwright downloaded does:

  ```bash
  export CHROME_BIN="$(ls -d ~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome | tail -1)"
  ```

  (Any Chrome or Chromium the system has does as well:
  `export CHROME_BIN=/usr/bin/chromium`, say.)
- **A WebKit** (Safari's engine) for `tests/ipad_narration.mjs` (a0.8.1) and `tests/words_ipad.mjs` (a0.8.3): Playwright's own, version 1.52's
  build, in a folder named by `PLAYWRIGHT_BROWSERS_PATH`. On a Linux newer than Playwright knows, it is launched as
  Ubuntu 24.04's (`PLAYWRIGHT_HOST_PLATFORM_OVERRIDE=ubuntu24.04-x64`,
  `PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS=1`), with the libraries it lacks copied into its own `sys/lib`.
  Where it cannot be had (Ubuntu 26.04) the two suites skip, and `tests/notrun.json` lists them with the WebKit halves of
  three others: an iPad's narration and its Words page held sideways are then held by nothing, and the record says so.
- **Free memory, and a temporary folder on the main disk.** Both runners put the tests' files in memory (`/dev/shm`),
  in a folder of the run's own that is removed at its end, and refuse to start (exit 2, the numbers said) when the
  computer has less free than the run needs: about 1.5 GB for Python at eight jobs, 6 GB for the browser at eight
  slots. On a computer with no `/dev/shm` they use the disk and say so in a line; `--files disk` asks for it. The
  browser suites' own files follow the run's, however long `TMPDIR` is: on the disk they are in `~/.cache/pb`, for
  `TMPDIR` is too long there for a browser's socket, and the first line says so. Logs and records stay on the disk.
  `TMPDIR` is still set, for what is run outside the runners and for the timing tier, whose numbers are a disk's: a
  folder of the main disk, never `/tmp` where that is a small memory disk.

  ```bash
  mkdir -p ~/.cache/parseh-tests-tmp && export TMPDIR=~/.cache/parseh-tests-tmp
  ```

- **The owner's own install, Parseh-mine**, besides the checkout: the Parseh
  actually used, with the real books, decks and dictionaries, answering on
  **7654**, made from a release's zip and never a git checkout. It is **never
  updated by hand, never from a file you built and never from a draft**: once
  the release is PUBLISHED, it updates from GitHub itself, through **Settings →
  Updating Parseh → Check now → Download**, exactly as every other person's does
  (the owner, 2026-09-25). What goes wrong there would have gone wrong for
  everybody, so it is checked the day of publishing, before anybody else
  has had time to update.
- **Ports 7654 and 7655 are the owner's**: no test and no lane serves
  anything on either.
- **No phone, no tablet.** Nothing here needs one. The promise a phone
  depends on (the app takes the new version, says so in a line, and keeps
  everything it kept) is held by `tests/mobile_pages.mjs`, whose `update`
  part runs in step 1.
- **An hour and a quarter, and then some.** The full tier in both set-ups takes that on a computer doing nothing else
  (step 1 has the table); a red mended means running again, and the installed and timing tiers come after it.

## Running suites while building

While a version is being built, by the owner or by agents working side by side, suites run through one script on this
computer, `~/.cache/parseh-tests-tmp/suite-run.sh <command>`. It gives **four parallel slots** (the owner, 2026-12-05;
two since a0.7.5): up to four suites at once, **each in its own worktree**. A worktree never runs two at once:
`tests/decks.mjs` checks that the real `exercises/` and `markdown/library/` are untouched, and a unit run beside it
rewrites `books/index.html`.

```bash
~/.cache/parseh-tests-tmp/suite-run.sh python3 tests/smart/run.py
~/.cache/parseh-tests-tmp/suite-run.sh --alone python3 tests/repeat.py app_words_pack -n 10 --stress 2
```

**The two runners take the locks themselves.** `tests/run.py` and `tests/run_browser.py` are never wrapped in
`suite-run.sh`: the browser runner takes the slots itself, and under the script it waits forever for the slot the
script already holds. The script is for one suite by hand (`suite-run.sh deno run -A tests/<suite>.mjs`).

`--alone` takes the whole computer, and these always run that way:

- the suites that measure time (latency, bench, responsive, sheet_tap, the tab's sound, smooth scroll, and any
  measurement of how fast a page or a tap answers);
- `tests/repeat.py`;
- the rerun of a suite that was red in a parallel run: it is neither blamed nor called flaky before that rerun;
- step 1 below, and any run on the integrated branch or in the main checkout.

A suite that is red only when four run at once still has a cause: find it as *Flaky tests* says.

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
`PARSEH_SUITE_SLOTS=2` brings the script back to two slots if the computer is busy with something else.

## No red is carried

**A release has zero reds, and there is no list of exceptions** (the owner, 2026-12-29): "if they were faults they
were supposed to be fixed at the time in which they first appeared". A red is a fault of Parseh or of its test; either
is mended before the tag, by whoever finds it. It is never named, given an owner and left for the next version, and
"it was red at the last release too" is not an answer: that is how two faults of Parseh lived for many versions.

- *A past tense found by the wrong verb* (پوسیدم) was red in `smoke.py` from a0.5.1, wherever a Persian dictionary
  was: written down as "old" at each release and carried.
- *A button shorter than a finger* came with a0.8.7, and its check was red, inside a suite that was red already for
  something else. That one had been written down as "old, no mend", so nobody read the suite again, and the last round
  left it out. **A red that is carried hides the next one.**
- The commit tagged a0.8.7 had a `smoke.py` that stopped with a Python error part of the way through: two fixtures
  had come after its last whole run, and nobody ran it again.

So four things hold, and a machine refuses a release that breaks one (`python3 tests/testrecord.py release`, step 1):

1. **Nothing red**, in any record of the whole check.
2. **Nothing silently not run.** A check that did not run says so (`skip`, `skipped`, `skipTest`: never a printed line,
   which `tests/lib/browserlint.py` refuses), and it ran in another record of the same check or it is in
   `tests/notrun.json`: the short list of what this computer cannot run, with why, which each release's records name
   as not run (the owner, 2026-12-29: named there, and nothing more asked of them). A check that could be made never joins it. **A check over a list, a menu or a page's rows first asserts that
   there is one**: a check that finds nothing to look at has not passed.
3. **The commit that was checked is the commit released.** After the whole check only the release's own words, the
   guide, the records and the map may change. Anything else, and the check is made again.
4. **The records stay in the repository**, so the next version starts from a check that was green.

**The baseline is the last release's records**: `tests/baseline/`, one of the full tier for each side and set-up
(`py-bare.json`, `py-full.json`, `browser-bare.json`, `browser-full.json`), what was green, what skipped and why, and
how long each took. Step 1 puts them there, and refuses a record with a red. Any run is held against them, or against
any other record:

```bash
python3 tests/run.py --setup bare --tier full --jobs 8 --against release
```

It ends with the reds that are **new** and those that are **as before**, those that were red there and are not here,
and what ran there and is skipped here. It is a help to find the cause, never a pass: the exit code does not change.

A red that a lane did not make is still mended in that version. To know who made it, run it on the previous release's
tag, in a copy laid with `python3 tests/laysetup.py bare <folder> --commit <tag>`. Never in a bare `git worktree`: it
lacks the files git ignores, and is red for that alone.

**How a red was wrong before**, for whoever looks for a cause. `tests/test_sync_one_record.py`'s *"went idle once, at
the end"* (2 != 1) was set aside from a0.8.3 to a0.8.7 and was Parseh's fault: a sync asked for a change that another
sync had already brought over ran with nothing in it (14 of 20 runs with the trees on a fast disk, none of 20 on a slow
one: give a red the disk it was seen on, `TMPDIR`, before calling it gone); and, more rarely, a side that had asked the
partner for a pull back and took one more step meanwhile forgot that it had asked. `tests/test_sync_exchange.py` holds
it with no clock and no load, by running the two sides' steps in 150 orders. (The branch `sessid` mended it by waiting
for the partner's *session*, so the two sides could wait for each other: do not merge it.) `decomposition`,
`exercises` and `studio_narrow` were red from a0.3.0 to a0.4.3: two wrong tests, and one real fault of the layout.

**No suite is accepted as flaky.** Until a0.5.2 this page kept a list of suites that "failed now and then and
passed when run again". a0.5.3 went through it with the tool below: every check on it that could be made to fail had a
cause, found by driving the suite, and was mended, which is why the list is gone. A suite that fails and passes again
alone has a cause nobody has found yet; a red in step 1 is breakage to be explained, not a roll of the dice.

**Finding the cause.** `tests/repeat.py` runs one suite again and again and says how often it was red, and why:

```bash
python3 tests/repeat.py studio_audio -n 20
```

Most of the flaky checks failed rarely on a quiet computer and often on a loaded one, which is the computer they
failed on. What found nearly all of them was **copies of the suite running at once** (four copies put a computer of 24
cores at a load of a dozen or so, twice or three times what it was when they were first seen), each with its own
temporary folders and ports:

```bash
for i in 1 2 3 4; do python3 tests/repeat.py studio_audio -n 3 & done; wait
```

`--stress K` pins the suite to K cores that K busy loops also use. It slows everything evenly, so it found few of
them: what fails is a check that falls between two things happening at their own pace, and that wants jitter, which
a crowd has. A suite's own selectors make a loop short (`--env NAME=VALUE`): `SECTIONS=g` for `arasaac_door`,
`REACH_PARTS=slow` for `reach`, `MOBILE_PARTS=background MOBILE_BG_ONLY=i2` for `mobile_pages`. A check that fails
without saying what it saw (which toast, which pictures, what the folder says) is mended to say it before it is chased.

**What the flaky checks of a0.5.2 and a0.5.3 were**, so that the next one is looked for among them:

| Suite | What it did | What it waits for now |
|---|---|---|
| `mobile_pages`, background (steps g, h, i2, j) | pressed Save on the sheet of a book already kept before the sheet had finished looking at the phone, which re-ticks the boxes by what it finds: the Save said *nothing was changed* and no download began (*the rec download could not be caught halfway: []*, i2's missing refusal) | the sheet's own line *Looking at what is on this phone…* to be gone |
| `mobile_pages`, the reader | waited 700 ms for a hold to open its row | the row |
| `studio_audio`, the pasted clip | clicked a player in a preview that was about to be drawn again (a paste and the clip tray's adoption draw it twice, each replacing the players of the one before) | no `/api/preview` open and none begun for 800 ms; then a click where the player has stood still for six frames, and its own `play` |
| `activity` | looked at the hub's pill in a tab behind another, which is drawn when the browser gets to it; looked for a three-second *Done* after the browser had handed the file over | the tab in front; the page's own diary of its pill |
| `studio_narrow`, a contents jump | took two looks at the scroll 150 ms apart for a page standing still | twelve drawn frames with nothing moving |
| `arasaac_door` | counted a button or a box at the instant the server's state changed, before the page's own look; slowed the host by the clock and hoped the page's once-a-second look fell inside | the page's controls; the pictures held at the host until the count had been seen |
| `reach`, the slow part | counted the asks from the browser's events, in which a cut ask's end can reach the test after the next ask's start | the page's own count |
| `cardkit` | waited five to ten seconds for sound to play through; wanted one pause at the end of a clip where two came, 5 ms apart; read a clip's own level from one stretch of it, and read the fade of a clip of a tab that the computer was too busy to record a few milliseconds of (a hole of 6 ms in the middle made 8 ms look like 4; one of 12 ms in the last 25 made it 25) | thirty seconds; no pause before the end; the median of the clip's middle; a clip with a hole is said to have one and its fade is not read |
| `decks`, the editor's *Load from a deck…* | waited for the words of a toast a second time, and the first insertion's toast still held them (a toast fades but is never emptied), so the checks that followed looked at a page the copy had not reached | the second block in the text |
| `review_later_core`, the list's headings | made five flags in a loop and asserted an order by their time stamps, a flag's `at` having the clock's millisecond for its grain (43 of 200 loops of five had two neighbours stamped alike, and such flags keep the order they were made in; and a flag made again is never older than what removed it, so a moment in the past is put back to the instant of the clean-up) | each flag's moment named, from now on, 50 ms apart |
| `app_holds` (a0.7.1), Remove from this device and Fetch from the card | gave a remove 15 s (a document) or 20 + 1.5 s (a book) and looked at the folder, though the remove syncs with the partner first and took 10-20 s; looked at the page while the reload after the answer was under way (*Execution context was destroyed*); looked for the dashed card 2.5 s after the fetched book.json, before the page had seen the fetch done and reloaded | the answer of `/m/holds/api/remove`, then the page's reload or its shelf; the reload after Fetch and the new page's own ask for what is elsewhere. The 10-20 s were Parseh's: a pull committed exchange.sqlite once per unit, ~0.3 s a commit on a spinning disk; one transaction now, 1-2 s |

Not reproduced in dozens of runs each, under every load tried, so hardened and made to describe themselves when they
fail: `studio_starter_media` (the editor draws the new picture) and the *Failed to fetch* of a write in `reach`'s slow
part (three hundred writes against a computer that is held still for eight seconds at a time, none refused).

Two of the causes were faults of Parseh, not of the tests, and are mended in it: the Pictograms page could stay on
*Part of it is here* after a job had ended (`getarasaac.status()` read the job last), and the studio alone printed a
browser's closed connection as a traceback (a0.5.2).

**Writing a check that does not flake.** Wait for the state the check is about, not for a time, and never read it at
the instant something else became true (the server's state changes before the page has been told). A flash on the
screen is read from a diary the page keeps, not caught. A thing drawn more than once is waited for until it is still.
A gesture is looked for in its effect (the player's own `play`), not trusted to have landed. What the browser reports of
the network is not what the page did: the page counts its own asks. A toast keeps its words after it has faded (its
element is hidden, never emptied), so waiting for the words of the second of two equal toasts is satisfied by the first:
wait for what the action did (the text, the file, the list). Things made in a loop are made in the same millisecond or
two, and a time stamp has the millisecond for its grain: a check that orders by it names the moments itself. And a
failure says what it saw.

The suites are written for a computer doing little else: at a load of a hundred on 24 cores, what needs real time
(sound recorded from a tab, a smooth scroll) fails honestly. And **a Chromium that dies** (*Target page, context or
browser has been closed*; `coredumpctl list` shows it) is not a test: on this computer it happened sixteen times between
2026-09-10 and 2026-09-28, the weeks in which suites ran in several checkouts at once, and not since.

**Taking it again.** When the last release's records are missing, or you do not trust them, measure them again before
changing anything: on the last release's own commit, so that nothing of the new work is in it. Lay the two set-ups of
that commit (`python3 tests/laysetup.py bare <folder> --commit <last release's tag>`, and `full`), run step 1's full
tier in them, keep the records with `python3 tests/testrecord.py keep`, and remove the copies.

## The checklist

Replace `<version>` everywhere with the version being released, as `VERSION`
spells it (`cat VERSION`), and `<previous>` with the last published release.
`<version>-rc1` is the first rehearsal; a second one, after a fault, is
`<version>-rc2`, and so on — a rehearsal's name is never used twice.

### 1. The suites

Two runners, `tests/run.py` for Python and `tests/run_browser.py` for the browser, each writing a record. What is run
depends on what is being checked: **a merge is not a release**.

| | What is run | About |
|---|---|---|
| a lane, before every report | what `tests/reach.py` names for its own commits, files in memory, or, where that is over an hour of suites, its own suites and the gate: all green, and what is red is mended before the report | up to half an hour at two slots |
| a merge of lanes | the lint, the runners' own tests, what `tests/reach.py` names for the merge, against the baseline | about 20 minutes |
| a release | everything below, in both set-ups, once, at the end, on the final commit | about 1 hour 15 minutes, and the installed and timing tiers |

**What each takes** on the owner's computer (24 cores, 62 GB, a 7200-rpm disk; measured 2026-12-29, each run alone on the computer, files in memory, `--reach` on):

| | bare | full |
|---|---|---|
| Python, eight jobs (398 modules and `smoke.py`) | 6 minutes | 8 minutes |
| the browser, eight slots (240 and 241 suites) | 27 minutes | 30 minutes |
| installed: Python (2 modules), then the browser (1 suite) | – | 17 seconds, then 7 |
| timing: Python (3 modules), then the browser (9 suites) | – | 6 minutes, then 28 |

About 1 hour 45 minutes for the eight, one after the other.

The browser's full set-up was run three times that day: 30 minutes both times at eight slots, 38 at six. Six was no
steadier: it too had a red of its own. The day before, on the disk and four at once, the same four runs took 36, 86, 46
and 94 minutes, with other work on the computer. The longest suite, `app_kit`, takes 15 minutes by itself: no number of slots brings the browser under that.

**The tiers.** Every Python module is in exactly one, by `tests/tiers_table.py` or its own marker; every browser
suite by `tests/lib/tiers.json`. `python3 tests/run.py --list` says each Python module's tier and where it came from.

| Tier | What | When |
|---|---|---|
| lint | the static scan of the suites themselves, seconds | every run |
| gate | hermetic tests, nothing installed, no clock assertion; one browser suite per page and form | when `tests/reach.py` meets a file it does not know |
| full | the gate, and real servers, processes, the sync pairs, every browser suite | before a release |
| installed | a test that needs a named real part | before a release |
| timing | checks that assert on seconds; its files stay on the disk | before a release, **alone on the computer** |

**The two set-ups: two laid copies, used by both runners.** Each is a throwaway copy of one commit, never a worktree
you work in, because the runners show the copy's installed folders to every test:

- **bare**, a first install: the 20 dictionaries in `dict/` and nothing optional;
- **full**, the owner's computer: EVERYTHING Parseh can install. In `dict/`, every language's bilingual dictionary,
  the Arabic varieties', Persian's sound list and every own dictionary; `analysis/`, `stt/`, `sentmodel/`,
  `glossmodel/`, `corpus/`, `mt/` (Italian into English among them: `mt_seam` reads it); and a writer that may write, in the product's own words: the writing model's record
  earns `write` for some language (`glossmodel.earned_jobs`, with the model file it names) and the llama.cpp runtime is
  there to run it (`llm-scoring/runtime`). The list is the product's own registry's (`tests/setups.py`
  `full_dictionaries()`), so a dictionary added to Parseh joins it.

**One command lays a set-up**, in seconds: a worktree of the commit, the installed parts linked from the folders named
by `PARSEH_TEST_STORE` (each laid out as a Parseh tree, separated by `:`; or `--from`, once each), and the files git
ignores that a browser suite needs (`tests/lib/copy-ignored.txt`: built, never copied from a working checkout).

```bash
python3 tests/laysetup.py bare ../parseh-run-bare --commit <commit>
```

```bash
python3 tests/laysetup.py full ../parseh-run-full --commit <commit>
```

`python3 tests/laysetup.py check <copy> --setup full` says what a copy lacks. Nothing has to remember to ask: with
`--setup bare` or `--setup full` each runner looks at the copy first and **refuses one that is not the set-up declared**,
naming what it lacks, and the browser runner refuses a copy without the git-ignored files whatever the set-up (exit 2,
nothing run; a run of 2026-12-28 lost an hour and a half to one missing stylesheet). A test that needs a part skips
where it is missing (`tests/installed.py`) and says which; a test that needs a part to be **absent** pins it off for
itself (`tests/noinstalls.py`), so it holds in both.

Before each command, on the same line, the environment (`<env>` is the conda environment of
[Before you start](#before-you-start)):

```bash
export PATH=<env>/bin:$PATH TMPDIR=$HOME/.cache/parseh-tests-tmp CHROME_BIN=$(ls -d ~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome | tail -n 1) PARSEH_PYTHON=<env>/bin/python3 NO_COLOR=1
```

The browsers are Chromium `chromium-1234` (Chrome for Testing 151.0.7922.34) with `npm:playwright-core@1.52.0` and
deno 2.x. **Never run `playwright install` in any form**: it deleted the Chromium the suites use (2026-12-24); the
browsers are restored by hand as `tests/README.md` says. Never `/usr/bin/google-chrome`. WebKit is not available on
Ubuntu 26.04, so `ipad_narration` and `words_ipad` skip and say so.

#### What a change reaches

```bash
python3 tests/reach.py <base>
```

names the Python modules and browser suites that read what changed from `<base>` to `HEAD`, and prints the two commands
that run exactly them. The map it reads, `tests/reach.json.gz`, is what a whole run **saw**: each function of Parseh
each test ran, in Python and in the pages' scripts, and each page, style and data file its server opened. So a changed
function names who ran it, a changed table who ran a function that uses it, a changed style or page every suite whose
server served it; `--why`, put last, says which for each. Run it on committed work: what is not committed is not in the
answer.

**When it names too much, a lane does not run it.** A change to what every page loads names nearly every suite. The
answer ends with the browser suites' own time, added up; the whole tier is 182 minutes. **Over 60 minutes (half an
hour at two slots) a lane runs the Python modules named, its own new and changed suites, and the gate**, which is nine
minutes; the whole check on the merged branch runs the rest. `reach.py` says which of the two it is and prints those
commands. Sixty is where the answers part: of the 40 commits of a0.8.8 that changed Parseh, 17 name less than an hour,
three between 70 and 88 minutes, and 20 between 117 and 182.

**Lanes never queue whole-tier lists beside each other.** On the morning of 2026-12-29 four lanes did (one list was 221
of the 240 suites): they held the four slots for over an hour, another lane's one-minute suites gave up waiting after an
hour, and every list was going to be run again on the merged branch.

- **NOT KNOWN** before a file: nobody was seen reading it, or it is new. The answer then includes the gate of both
  sides, and says so.
- *changed, and no test ran it* before a function: nothing checks that change. It is not a red; it is worth a test.
- It cannot see what a browser or LaTeX opened for itself, a program started without the environment, or which function
  ran of a script written inside a page (`lib/tex2html.py`'s): there, whoever opened the page is named.

#### A merge of lanes

On the merged commit, against `<base>`, the commit the lanes were cut from:

1. the lint and the runners' own tests (a minute):

   ```bash
   python3 tests/run_browser.py --tier lint && python3 tests/run.py --jobs 4 test_runner test_testrecord test_tiers test_setups test_paths test_browser_lint test_run_browser test_memfiles test_laysetup test_reach && deno test --allow-all tests/lib/check_test.mjs tests/lib/server_test.mjs
   ```

2. `python3 tests/reach.py <base>`, and the two commands it prints, in a laid bare copy of the merged commit, each with
   `--setup bare --against release`. In the full copy too when the merge touches what an installed part does (the
   glossing, the lookup, the Words door, the models' doors).

Each lane does the same for its own commits before it reports, and gives the raw counts: how many ran, green, skipped
and why, red. A red is mended, not reported. A merge adds no whole run.

#### A release

1. **The lint and the runners' own tests**, as for a merge.

2. **The two copies**, laid as above from the commit you mean to release, and the folder the records go in:

   ```bash
   mkdir -p ../parseh-run
   ```

3. **The full tier, in each set-up** (the gate is in it). `--reach` writes down what each test reached, for the map.
   The browser side runs after the Python side, red or green:

   ```bash
   cd ../parseh-run-bare && python3 tests/run.py --setup bare --tier full --jobs 8 --timeout 1800 --script tests/smoke.py --reach --against release --record ../parseh-run/py-bare.json; python3 tests/run_browser.py --setup bare --tier full --slots 8 --reach --against release --out ../parseh-run/browser-bare
   ```

   ```bash
   cd ../parseh-run-full && python3 tests/run.py --setup full --tier full --jobs 8 --timeout 1800 --script tests/smoke.py --reach --against release --record ../parseh-run/py-full.json; python3 tests/run_browser.py --setup full --tier full --slots 8 --reach --against release --out ../parseh-run/browser-full
   ```

4. **The installed tier**, in the full copy, and **the timing tier, alone on the computer**, nothing else running
   (each side takes the lock whole):

   ```bash
   cd ../parseh-run-full && python3 tests/run.py --setup full --tier installed --record ../parseh-run/py-installed.json; python3 tests/run_browser.py --setup full --tier installed --out ../parseh-run/browser-installed; python3 tests/run.py --tier timing --record ../parseh-run/py-timing.json; python3 tests/run_browser.py --tier timing --out ../parseh-run/browser-timing
   ```

5. **May it be released?** The eight records are read together:

   ```bash
   python3 tests/testrecord.py release ../parseh-run/*.json ../parseh-run/browser-*/record-browser.json
   ```

   It refuses, naming each reason: a red; a record missing, of another commit, or of a commit not wholly committed; a
   suite, module, method or part that ran in none of the eight and is not in `tests/notrun.json`; an entry of that list
   that did run; a file changed since the commit that was checked, other than the release's words, the guide, the
   records and the map. Otherwise it prints *MAY BE RELEASED* and what is named as not run. **Each reason is mended, and
   the check begins again at 3.** Ask it once more just before the tag (step 8).

6. **The baseline and the map of the next version**, committed with the release: the four records, slimmed (no log, no
   path of this computer), and what the four runs saw:

   ```bash
   python3 tests/testrecord.py keep ../parseh-run/py-bare.json ../parseh-run/py-full.json ../parseh-run/browser-bare/record-browser.json ../parseh-run/browser-full/record-browser.json && python3 tests/reach.py --keep ../parseh-run/py-bare-reach.json.gz ../parseh-run/py-full-reach.json.gz ../parseh-run/browser-bare/record-browser-reach.json.gz ../parseh-run/browser-full/record-browser-reach.json.gz
   ```

7. **Remove the two copies**, and keep `../parseh-run/` for the hand-over:

   ```bash
   python3 tests/laysetup.py remove ../parseh-run-bare && python3 tests/laysetup.py remove ../parseh-run-full
   ```

**What a run says.** Each runner says where its files are and the most they took, ends with four lines — *green*,
*skipped in part*, *skipped whole*, *red*, each followed by the names — and writes its record (`parseh-test-record/1`:
the commit, the Python, the tier, the set-up, the seconds of each module or suite, every skip with its reason, the
checkout before and after), checked by `tests/testrecord.py`. The browser runner also writes `<out>/record-browser.json`,
`<out>/logs/<suite>.log` and `<out>/summary.txt`, and runs each suite in a pristine copy of `HEAD`: commit first, as it
says, since what is not committed is not run. Exit codes, both sides: **0** green, **1** red (or the checkout changed),
**77** skipped in part or whole — a skip is never green —, **2** refused, nothing run. A module that changes the
checkout makes its run red and is named.

**Reading the reds.** **Stop, mend it, and begin again at 3.** A suite red once in a whole run is mended, never run
again into green: that it is green alone says only that its cause is something else on the computer (*Finding the
cause*, above). A module stopped at the runner's ceiling (`timeout`) says how far it got
in its log.

**How many times.** Once, green, when nothing was red. **Three whole checks in a row, all green, when one of them had
a red that no change explains** (a suite green alone, or green in the run before). A check runs nearly every suite
twice, once in each set-up; so three checks are six runs, and a fault that shows in two runs of five or more often
passes six in fewer than one case of twenty. One that shows in one of three passes a single check in four cases of
nine. Rarer faults are not found by whole runs at all: `tests/repeat.py` finds them, on the one suite, and **a mended
suite is run twenty times with it, green, before the mend is committed** (it lets a fault of one run in seven through
once in twenty). On 2026-12-29 each of four whole browser runs had such a red, and one of two Python ones: five suites in all.

**Once, not twice.** A version built on a branch of its own is run there, all of it as this step says, before the
branch comes to `main`. If `main` then holds exactly the commit that was run, that run *is* this step: keep its records
and go on to 2. If a commit came after it that touches anything of Parseh or of its tests, the check is made again,
however narrow the fix, also for one found in a rehearsal (its own, a new rehearsal's name, and on to 6). What
`tests/reach.py` names is for the way there, not for the tag.

### 2. The version

`VERSION` names the version being made from the day its work begins
(step 12 opens the next one), so it should already be right. Three files,
and only these, say the version, and until step 7 two of them still say it
is not released:

1. **`VERSION`** — one line, the version: check it with `cat VERSION`.
2. **`CHANGELOG.md`** — its newest heading, `## [<version>] - unreleased`.
   Read the section under it once more: it becomes the release's notes,
   word for word, and it is written for the people who use Parseh — what
   they will see, not how it was built. KEEP IT SHORT (the owner,
   2026-09-25): one line per group of work, the length of a commit's
   title, about ten lines for a version (more only for a big one), no
   details — those belong in What's new. A thing changed again before the
   release is said ONCE, as it now is, never as the first try and then its
   correction.
3. **`html-guide/markdown/reference/whats-new.md`** — its newest heading,
   `## <version> — not yet released`. Its sections say the same news as the
   changelog, for a reader, with links into the guide.

Then hold the three together — the tests must end `OK`, and `check` must
say `Agreed: <version>-rc1 rehearses <version> …`:

```bash
python3 tests/smart/run.py install-version install-guide-site; python3 lib/release.py check <version>-rc1
```

`check` here reads the working tree; GitHub runs the same check on the
tagged commit and makes nothing while they disagree.

### 3. The guide, compiled

The compiled guide, `html-guide/site/`, ships in the zip, so it is committed
with the Markdown it comes from (GitHub Pages compiles the same sources
again, when you launch it: step 8.4):

```bash
python3 html-guide/build.py
```

It must end `0 warnings, 0 errors`. When it names files *kept from the site
that was there*, look at each: one this computer cannot make (a font, a PDF)
is rightly kept, but a picture no page shows any more is a leftover — delete
it from `html-guide/site/`. Then ask the question GitHub will ask; it must
say `In step`:

```bash
python3 lib/release.py guide
```

Compile again after **any** later change to a guide page, a picture in it,
the guide's engine (`html-guide/engine/`) or the studio's renderer: each of
them puts the compiled guide out of step, and GitHub refuses the tag.

### 4. The rehearsal's commit, and its build

A release is built from a commit, never from the working tree.

1. Commit everything the release is — the changes, `VERSION`,
   `CHANGELOG.md`, `whats-new.md`, `html-guide/site/` — and nothing else.
   `git status --short` must then print nothing that belongs in the
   release. **Do not push.**
2. Build the rehearsal, exactly as GitHub will:

   ```bash
   python3 lib/release.py build --tag <version>-rc1
   ```

   It writes `dist/parseh-<version>-rc1.zip`, its `.sha256` and its list of
   files, `dist/parseh-<version>-rc1.manifest.json`, and says how many
   files, how big, from which commit, and *A rehearsal of <version>*. Under
   **NOT IN THIS BUILD** it names every file changed or new and not
   committed: each one must be something you meant to leave out. When it
   refuses, it says why; mend that, commit, and build again.
3. What GitHub will see is the commit, not your working tree (a stray file
   under `html-guide/markdown/` that is neither committed nor ignored
   counts on your computer and not there), so ask again of the commit —
   both must agree:

   ```bash
   python3 lib/release.py check <version>-rc1 --ref HEAD; python3 lib/release.py guide --ref HEAD
   ```

A fault found in step 6 costs nothing: mend it, commit, and rehearse
again from step 3 under the next name, `<version>-rc2`.

### 5. No longer done: the rehearsal on Parseh-test

Until a0.8.6 the update was rehearsed here by hand, on a second install
called Parseh-test. The owner ended that on 2026-12-27, and nothing done by
hand replaces it: go on to step 6. The rehearsal's build (step 4) and the
rehearsal on GitHub (step 6) stay. The step keeps its number, so that the
steps after it keep theirs.

What nobody looks at before publishing, since then: a real install of
`<previous>` taken to this version and back through its pages, and what it
holds used afterwards. `tests/smart/fn/install-update.py` holds the updater's rules on
small made-up releases; the first real install to take the version is
Parseh-mine, once it is published (step 11).

### 6. The rehearsal, on GitHub

The whole road GitHub takes — check, guide, build, notes, the draft — tried
once before it counts. Pushing a tag shows nobody anything but the tag and
its commit.

1. Tag the rehearsal's commit and push **the tag alone** — not `main`,
   which must not carry the rehearsal's undated pages (the guide on GitHub
   Pages is published from `main`, step 8.4):

   ```bash
   git tag -a <version>-rc1 -m "Parseh <version>, rehearsal 1"
   ```

   ```bash
   git push origin <version>-rc1
   ```

2. On GitHub, **Actions → release**: the run for `<version>-rc1` must end
   green (a few minutes). A red run says in its failing step why, and made
   no draft: see [When a draft is wrong](#when-a-draft-is-wrong).
3. On GitHub, **Releases**: at the top, **Parseh <version>-rc1**, marked
   **Draft** and **Pre-release** — visible to you, signed in, and to nobody
   else. Its assets are `parseh-<version>-rc1.zip` and its `.sha256` (and
   GitHub's own *Source code* archives, which are not the release). Its
   notes are the changelog's `<version>` section.
4. Download both assets in the browser, then — this must print `OK`, then
   say **They agree**:

   ```bash
   cd ~/Downloads && sha256sum -c parseh-<version>-rc1.zip.sha256; cd -
   ```

   ```bash
   python3 lib/release.py compare dist/parseh-<version>-rc1.zip ~/Downloads/parseh-<version>-rc1.zip
   ```

5. **Delete the rehearsal**, draft and tag. On the draft's page,
   **Delete** (the bin), and confirm. Then the tag, on GitHub and here:

   ```bash
   git push --delete origin <version>-rc1; git tag -d <version>-rc1
   ```

   Delete the two downloads as well.

### 7. The day, and the release commit

1. **Date both headings, the same day** — the day you will publish:
   - `CHANGELOG.md`: `## [<version>] - unreleased` becomes
     `## [<version>] - 2026-09-25` (year, month, day);
   - `whats-new.md`: `## <version> — not yet released` becomes
     `## <version> — 25 September 2026` (the way the guide writes a day, no
     leading zero).
2. **Compile the guide again** — dating What's new put it out of step:

   ```bash
   python3 html-guide/build.py
   ```

3. Hold them together, commit, and ask of the commit what GitHub will ask —
   the tests end `OK`, `check` says `Agreed: … released on the same day`,
   and `guide` says `In step`:

   ```bash
   python3 tests/smart/run.py install-version install-guide-site
   ```

   ```bash
   git commit -am "<version>: the day it is released" && python3 lib/release.py check <version> --ref HEAD && python3 lib/release.py guide --ref HEAD
   ```

   `check` names each heading it refuses, with its file and line, and says
   how the other day is spelt; mend it, compile, and commit again.
4. **Build the release** as GitHub will, for step 9's comparison:

   ```bash
   python3 lib/release.py build
   ```

   Then compare it with the rehearsal, which proves that nothing but the
   day changed since it was rehearsed:

   ```bash
   python3 lib/release.py compare dist/parseh-<version>-rc1.zip dist/parseh-<version>.zip
   ```

   It says **They DISAGREE** — on the version, the commit, and these five
   files only: `CHANGELOG.md`, `html-guide/markdown/reference/whats-new.md`,
   and the three the compile rewrote for it, `html-guide/site/build.json`,
   `html-guide/site/reference/whats-new.html` and
   `html-guide/site/search-index.js`. Any other file named is a change that
   was never rehearsed: rehearse again (step 3, `-rc2`).

If the release slips to another day, change both dates, compile, and commit
before you tag.

### 8. Tag and push: GitHub's draft

1. On the release commit, step 1's question once more: it must still answer *MAY BE RELEASED*, or something other
   than the release's words has changed since the check.

   ```bash
   python3 tests/testrecord.py release ../parseh-run/*.json ../parseh-run/browser-*/record-browser.json
   ```

   Tag the release commit and push it, with `main`:

   ```bash
   git tag -a <version> -m "Parseh <version>"
   ```

   ```bash
   git push origin main <version>
   ```

   Pushing `main` publishes nothing on GitHub Pages: it only makes the
   guide's workflow compile the guide, as a check (see 8.4).
2. On GitHub, **Actions → release**: the run for `<version>` must end
   green (a few minutes). A red run says in its failing step why —
   usually `check`, naming what disagrees — and made no draft: see
   [When a draft is wrong](#when-a-draft-is-wrong).
3. On GitHub, **Releases**: at the top, **Parseh <version>**, marked
   **Draft** and **not** pre-release — visible to you, signed in, and to
   nobody else. Its assets are `parseh-<version>.zip` and
   `parseh-<version>.zip.sha256` (and GitHub's own *Source code* archives,
   which are not the release and never get a checksum). Its notes are the
   changelog's section.
4. **The guide on `parseh.io/guide`: your own step, by hand, in the browser.**
   The guide is published when you launch its workflow, and only then — and
   the workflow is in **another repository**, `parseh-io/guide` (see [Where
   Parseh lives](#where-parseh-lives)): on GitHub, `parseh-io/guide` →
   **Actions → publish the guide → Run workflow**, `ref` **`main`**,
   `repository` left as it is (`parseh-io/Parseh`), **Run workflow**. It
   checks out this repository's `main`, compiles the guide there and its
   **deploy** job puts it on the site, in a minute or two; step 12.3 looks
   at the result. Do it on the day you publish the draft (step 10), with
   the release commit on `main`, and before step 12.7 puts the next
   version's *not yet released* heading there. Nothing else publishes it
   (a push to `Parseh` runs `guide-pages.yml`, which only compiles the guide
   as a check), and whoever follows the rest of this page for you does not
   launch it: they stop here and tell you.

### 9. The draft is what you built

1. On the draft's page, download **`parseh-<version>.zip`** and
   **`parseh-<version>.zip.sha256`** in the browser (you are signed in, so
   the draft's assets download like any file).
2. The zip is whole — this must print `OK`:

   ```bash
   cd ~/Downloads && sha256sum -c parseh-<version>.zip.sha256; cd -
   ```

3. It is what you built:

   ```bash
   python3 lib/release.py compare dist/parseh-<version>.zip ~/Downloads/parseh-<version>.zip
   ```

   It must say **They agree** — the same version, the same commit, every
   file with the same checksum and mode. It says as well whether the two
   zips are the same file byte for byte; when they are not, the files in
   them still are, which is what counts (two computers' compressors may
   pack the same bytes differently). **They DISAGREE** means the draft is
   not what you built: [When a draft is wrong](#when-a-draft-is-wrong).

### 10. Publish

The moment the world sees it.

1. On GitHub, **Releases**, the draft, **Edit** (the pencil).
2. Leave the notes as they are — they are the changelog's; a change to them
   is a change to `CHANGELOG.md` and a new draft.
3. **Set as a pre-release: LEAVE IT UNTICKED.** An alpha (`a…`) is
   published as a **full release**, never a pre-release: the `a` in front of
   the numbers is not a reason to tick it. A pre-release is invisible to
   GitHub's *latest release*, which is what every Parseh's **Check now**
   asks — ticked, the release would be there and nobody would be offered
   it (a0.3.2 was published so by mistake, 2026-09-25). Only a rehearsal's
   draft (`-rc1`) is a pre-release, and it is deleted, never published.
   **Set as the latest release**: ticked.
4. **Publish release**.
5. **Check it is the latest**, in a minute or two, from the terminal. The
   command asks every address Parseh names — the feed first — and prints
   what each answers:

   ```bash
   python3 lib/release.py links --expect <version>
   ```

   The first lines are the feed and the releases page: the feed's
   `tag_name` must be `<version>`. (If the box was ticked after all,
   GitHub's *release* workflow runs its guard on publishing, takes the mark
   off and makes the release the latest — **Actions → release**, the run
   named after the release, says so in a warning — and the feed then names
   `<version>` too.) The lines about the guide are step 12.4's: they are red
   until step 8.4's run has finished.

From now on this release is somebody's download: it is never replaced, and
its tag never moves. GitHub's workflow refuses to build over it.

### 11. Parseh-mine, from GitHub

Your own step, by hand, in the browser, **once the release is published**:
Parseh-mine updates the way everybody's does — from GitHub, through the
updater's public road, never from a zip you downloaded or built — and it is
the first to take it.

1. On Parseh-mine (`http://localhost:7654/`), **Settings → Updating Parseh
   → Check now**: it names `<version>` as the newest release. (A Parseh
   built before the move to `parseh-io` — a0.4.3 and before — asks the old
   address of the repository, which GitHub redirects to the new one for as
   long as nobody takes the old name again: this step is that redirect's
   proof, and its result goes in [Where Parseh lives](#where-parseh-lives).
   If it says it cannot reach GitHub, take the release's zip by hand
   (**A zip of your own**): that is the whole of the owner's rule for his own
   copy.)
2. **Download**: the zip GitHub built comes down and is checked against the
   `.sha256` published beside it.
3. Before pressing anything, read **Ready to install**:
   - it says **↑ newer**, `<previous>` → `<version>`;
   - *Changed by hand since they were installed* lists nothing — the guide's
     compiled pages are listed apart, and are expected;
   - the environment line says what it will add, if `environment.yml`
     changed, and nothing otherwise;
   - no *What may not survive going back* (that is only for going back).
4. **Update to <version>**, **Yes**, and wait for the page to come back.
5. Then use it for a few minutes as on any day: a book and its narration, a
   video, a deck, a word looked up, the page you last worked on. The hub's
   foot says `<version>`.

If anything is wrong, it is wrong for everybody: go to
[When a published release is bad](#when-a-published-release-is-bad) at once
(withdraw it first), and take Parseh-mine back through the updater
(**A zip of your own**, `parseh-<previous>.zip` from its page on GitHub's
releases, **Go back to <previous>**).

### 12. Afterwards

1. **The public road, once more.** On Parseh-mine, **Check now** now says
   *the version this Parseh already is*.
2. **The releases page, signed out** (a private window): the release is
   there, with the zip and its `.sha256`, and no rehearsal.
3. **The guide is current** — the run you launched in step 8.4. GitHub,
   `parseh-io/guide` → **Actions**: the *publish the guide* run is green,
   its **deploy** job too. Then
   `https://parseh.io/guide/site/reference/whats-new.html`
   shows `<version>` with its day, under the bar with Parseh's logo. If it
   shows the version before, the run was not launched: launch it now, from
   `main`.
4. **Every address answers.** From the checkout, once the run is done:

   ```bash
   python3 lib/release.py links --expect <version>
   ```

   It must print nothing red and exit with 0: the feed names `<version>`;
   `https://parseh.io/` answers; `https://parseh.io/guide` ends at
   `https://parseh.io/guide/` with the only hop GitHub's own; the deep link
   above answers at its own address with the bar in it; the phone app's
   icons answer `200 image/png` **with no redirect at all**; every link of
   `README.md`, `docs/` and the guide's sources ends in 200. Add `--old` to
   see what the old addresses answer. The first lines also report, without
   failing, what `https://parseh-io.github.io/guide/` (a redirect to the
   domain) and `https://parseh.io/Parseh/` (404: Pages is off in `Parseh`)
   say.
5. **README.md** needs nothing: it names no version and links to the newest
   release (a test holds it so).
6. **The baseline.** Keep step 1's records (`../parseh-run/`) with the
   hand-over: the four of the full tier are already in
   `tests/baseline/`, the next release's baseline, and they name what this
   computer did not run.
7. **Open the next version.** Decide its number (the next `a0.x.y`; it can
   be renamed while it is unreleased), then, in one commit:
   - `VERSION` — the next version;
   - `CHANGELOG.md` — a new heading at the very top,
     `## [<next>] - unreleased`;
   - `whats-new.md` — a new heading above the others,
     `## <next> — not yet released`;
   - the guide compiled again (`python3 html-guide/build.py`): the new
     heading changed What's new.

   `python3 tests/smart/run.py install-version install-guide-site`
   must be `OK`. Commit, push.
8. **Clear up**: `dist/` (ignored by git, and made again at will) and the
   downloads.
9. **An announcement**, if this version is one to announce, is a piece of
   work of its own, not a step of this list.

## Where Parseh lives

*Since a0.4.4 (decided with the owner on 2026-09-30 and 2026-10-05).*

**The project is the repository `parseh-io/Parseh`**, in the GitHub
organisation `parseh-io`. It was moved there by a *transfer* of the
repository the owner's own account held, not by making a new one, so that its
releases, its tags and the road every earlier install updates by came along.
The author's profile (the GitHub link beside his name: the Licences page,
Settings → About and the README) is a **person's** address and stays where
he is; it is not the project's, and `lib/author.py` and `lib/project.py` say
so. The GitHub link at the foot of the hub, of the Settings hub and of every
page of the guide, on the other hand, is the **project's**: the page that
draws the foot hands `project.GITHUB_URL` to `lib/author.py`.

**One module says where Parseh lives: `lib/project.py`.** The update road
(the feed Settings → Updating Parseh asks, the releases page its refusals
name), the GitHub link at the foot of the hub, the Settings hub and the guide,
the two links at the foot of every page exported from the studio, the
phone app's icons and the line each download introduces itself with are all
built from it, and nothing else in the tree spells the organisation or the
domain. **A move is one edit there**, then:

```bash
python3 lib/release.py links --old
```

which asks every address Parseh names and prints what answers (step 12.4).
`tests/smart/fn/install-project.py` pins the literal addresses and keeps the old place
out of the tree.

**Three repositories and one domain.** The domain `parseh.io` is the
owner's, served by GitHub Pages: its records at Cloudflare are *DNS only*
(grey cloud, never proxied: GitHub cannot renew its certificate through
Cloudflare's), and the mail records are not touched.

| Repository | Served at | What it holds |
|---|---|---|
| `parseh-io/parseh-io.github.io` | `https://parseh.io/` | Parseh's site (its own repository, its own design). Its custom domain, `parseh.io`, is what puts every other Pages site of the organisation under the domain. |
| `parseh-io/guide` | `https://parseh.io/guide/` | No pages of its own: a README and ONE workflow, *publish the guide*, run by hand (step 8.4). It checks out `parseh-io/Parseh` at a ref, compiles the guide with `html-guide/build.py --pages` and publishes it. The guide's path under the domain is **this repository's name**. |
| `parseh-io/Parseh` | nothing | Pages is switched OFF here (an old copy of the guide would stay at `parseh.io/Parseh/`). `guide-pages.yml` only compiles the guide on every push to `main`, as a check that it still builds on a clean machine. |

**The guide's address is `https://parseh.io/guide`**, and a page exported
from Parseh carries it for ever in its foot: so the domain must **never
lapse** (auto-renew on, the registrar lock on, two-factor authentication on
the Cloudflare account, the renewal price known) — a lapsed domain would put
a stranger's page behind the guide link of every export. The old address of
the guide, `https://addicted2bayesianepistemology.github.io/Parseh/`, is
**dead** and stays so: GitHub does not redirect Pages after a transfer. A page
exported by Parseh before a0.4.4 carries it; nothing can mend that.

**What an old install does.** A Parseh built before a0.4.4 asks the feed at
the old repository's name. After a transfer GitHub answers it with a `301`
to the repository's number, which `urllib` follows, and the release's zip
and `.sha256` still download from the old address: so an old install's
**Check now** finds the new release, for as long as nobody takes the old
name again. (Measured on other repositories on 2026-09-26; for this one it
is step 11's first look, and `links --old` shows the `301`.) What it did:
**2026-10-06, the day of the transfer** — a0.4.1's own `lib/updater.py`,
making its own request, asked
`api.github.com/repos/Addicted2BayesianEpistemology/Parseh/releases/latest`
and was answered `200` at `api.github.com/repositories/1379498689/releases/latest`;
the answer already names the zip and its `.sha256` under `parseh-io/Parseh`,
and both downloaded. The same road through Settings, to a release published
from the new home, **the same day**: the owner's own install (Parseh-mine,
built before the move) found a0.4.4 with **Check now**, downloaded it,
checked it and updated — the redirect carried it, and the zip by hand was
not needed. The owner's rule (2026-09-30) is that nobody but him had
installed Parseh, so no bridge release stands in the old repository: his own
copy takes the release by the public road if the redirect holds, and by the
zip if it does not.

**Never** (each of these deletes something for good or breaks it silently):

- create a repository named `Parseh` under `Addicted2BayesianEpistemology` —
  or **fork** `parseh-io/Parseh` into that account under its default name,
  which is the same thing: it deletes GitHub's redirect from the old address
  for good. Rename the fork in the dialog, or do not fork;
- rename or delete the personal account;
- rename the repository `guide`: its name IS the guide's address;
- proxy the domain's records at Cloudflare (orange cloud), or give
  `parseh-io/guide` a custom domain of its own;
- publish the guide from anywhere but the hand-run workflow of
  `parseh-io/guide`, or let a push do it.

## When a draft is wrong

Nothing of a draft is public but its tag (and the commits it points at), so
a draft is cheap to replace.

**A rehearsal's draft** (`<version>-rc1`) is never mended in place: delete
it and its tag (step 6.5), mend on `main`, commit, and rehearse again under
the next name, `<version>-rc2`, from step 3.

**The version's own draft**: mend, commit, and move the tag onto the new
commit. The workflow runs again and its draft replaces the old one.

1. Mend it on `main`, commit, build (step 7.4) and, if the mend is more
   than a word of the notes, rehearse it (step 6, the next `-rcN`).
2. Move the tag, and push it over the old one:

   ```bash
   git tag -f -a <version> -m "Parseh <version>"
   ```

   ```bash
   git push origin main && git push --force origin <version>
   ```

3. Go on from step 8.2.

**When the run is red at *The tag, VERSION, the changelog and What's new
agree*** (`check`): the step's log names each thing that disagrees — a tag
that is not `VERSION`'s, a heading still `unreleased` or *not yet
released*, two headings on different days (with the line, and the day
spelt as the other file spells it). Mend them as step 7.1 says, compile
the guide, commit, and move the tag as above.

**When the run is red at *The compiled guide is in step with its
sources*** (`guide`): the log says *Not in step*, and why — the compiled
guide is not what the commit's pages compile to (a page, a picture, the
guide's engine or the studio's renderer changed after the last compile),
its last compile had errors, or there is none. Compile it
(`python3 html-guide/build.py`, `0 errors`), commit `html-guide/site/`,
check that `python3 lib/release.py guide --ref HEAD` now says `In step`,
and move the tag as above.

**To start again from nothing**, delete the draft (its page, **Delete**) and
the tag, then begin again at step 8:

```bash
git push --delete origin <version>; git tag -d <version>
```

**To run the workflow again without a new commit**: GitHub, **Actions →
release → Run workflow**, and type the tag. Should a run for a tag that has
only a draft stop at *Never over a published release*, delete the draft by
hand and run it again.

## When a published release is bad

A published release has been downloaded by somebody: it is **never
replaced, never deleted, and its tag never moves** — two different
Parsehs under one number would be worse than the fault. There are three
answers, and a bad fault takes all three, in this order:

1. **Withdraw it, so that nobody new gets it.** On GitHub, the release,
   **Edit**, tick **Set as a pre-release**, **Update release**. The page
   stays, for those who have it, but GitHub's *latest release* is
   `<previous>` again, so **Check now** stops offering the bad one to
   everybody. At the top of its notes (editing the notes of a published
   release is allowed; its files are not), say what is wrong and what to
   do: *Do not install this version: … If you have, go back: Settings →
   Updating Parseh, choose the zip of <previous>.*
2. **Tell people to go back.** Going back is the updater's own road:
   **Settings → Updating Parseh → A zip of your own**, `<previous>`'s zip
   from its release page, **Go back to <previous>**. Somebody who has the
   bad version and presses **Check now** is shown `<previous>` as *OLDER
   than this Parseh*, with the same button. If the bad version raised a
   data format, going back asks them to tick *I understand* and keeps a copy
   of their small files first; say so in the notes.

   Two rules decide what counts as lowered (a0.8.7, `lib/version.py`):
   - A row added for a store that was already there names the number every
     earlier version wrote (`UNNUMBERED_BEFORE`: `parseh-words` 1, the
     unnumbered `words/` of a0.8.0 to a0.8.6). A version without the row holds
     that number, so `words/` is neither lowered going back nor copied going up.
   - A store the older version does not know at all is lowered only where it
     holds something on this install (`STORE_AT`). An empty Texts shelf asks
     nothing; a filled one is named in the warning.
3. **Supersede it.** Mend the fault and release the next version by this
   whole checklist, from step 1, as quickly as care allows. Once it is
   published, **Check now** offers it to everybody, the ones on the bad
   version included.

A fault that loses data or stops Parseh starting calls for all three at
once. A fault that only looks wrong calls for the third alone.

## The first managed release

a0.3.2 is the first version released this way: every Parseh before it has
no `.parseh-release.json`, and **Settings → Updating Parseh** refuses such an
install, saying to install afresh from a release. So, that once:

- **The baseline** was taken on the a0.3.2 tree itself;
  there is no earlier tag to take it on.
- **The update** was rehearsed on a second install, Parseh-test, made fresh
  from the rehearsal's local build. That rehearsal is no longer done
  (step 5).
- **Parseh-mine** is moved into a fresh install made from the PUBLISHED
  release's zip, downloaded from its page on GitHub's releases, by hand, as
  the guide's *Updating Parseh → Moving into a fresh install, once*
  describes, in place of step 11's update — then checked as step 11.5 says.
  From the next release on it updates from GitHub like everybody's.
