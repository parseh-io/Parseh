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
at all, and on the commit that is tagged (GitHub runs none: they need a
browser and the whole toolchain, which are on your computer); the rehearsal on
GitHub (step 6); the publishing; the guide's run on GitHub Pages, launched by you (8.4);
Parseh-mine's update from GitHub; everything under *Afterwards*. **And not
looked at by anybody before publishing:** a real install of the previous
release updated to this one (step 5).

## Before you start

**The check runs on any computer, from the repository alone.** Whoever has a fork can make it as the owner does; nothing
of it is on one person's disk. What it needs, once:

- **The checkout**, with its tags (`git fetch --tags`: one test builds what an older version built). To release, on
  `main`, up to date with GitHub (`git pull`), with the right to push to it.
- **Parseh's environment**, which `./install.sh` makes from `environment.yml` (Python 3.12, deno and what Parseh reads with), first on
  the terminal's path. TeX Live is the system's own: `./install.sh` says what it lacks, and what cannot be printed without it is said by the check. From the checkout:

  ```bash
  export PATH="$(dirname "$(python3 lib/runtime.py python)"):$PATH"
  ```

- **A browser, and the four real programs that are asked whether they start.** One command fetches them, from the public
  sources Parseh's own Settings pages use, into a folder of yours outside the checkout (about 1.8 GB). It says what each is made of
  in `laid.json`, and asked again it goes on from where it was:

  ```bash
  python3 tests/laystore.py ~/parseh-tests
  export PARSEH_TEST_STORE=~/parseh-tests
  ```

  The browser is Chrome for Testing, the build Google publishes for tests, pinned (`tests/chromium.py`); `CHROME_BIN`
  names another. The four are a translator in the browser, OPUS-MT's published files, the Arabic analyzer and a writing model: without
  them the few tests that ask them are `NOT RUN HERE`. Everything else a test wants of a dictionary, an analyzer or a model is in the
  repository (`tests/small`). **A test downloads nothing.**
- **Never `playwright install`**, in any form: before it fetches, it deletes the browsers of every other version (2026-12-24).
- **What some systems do not have**, each said by the check where it is missing: Playwright's WebKit (Safari's engine),
  which it does not offer for Ubuntu 26.04, so that an iPad's narration, and its Words page held sideways, are then held by nothing;
  and a Firefox, for three tests (`PARSEH_TEST_SYSTEM_FIREFOX=1` lets them start the computer's own, unseen, on a new empty profile).
- **A temporary folder**, short, in memory where there is one (Linux: `/dev/shm`), and gone after the check:

  ```bash
  mkdir -p /dev/shm/parseh-check && export TMPDIR=/dev/shm/parseh-check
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
- **An hour** for the check (step 1), with nothing else running; a red mended means running it again.

What this page says of Parseh-mine, of ports 7654 and 7655 and of publishing is about the owner's releases of Parseh. A
fork has none of it.

## Running tests while building

While a version is being built, whoever changes something runs what looks at it, by name, in minutes:

```bash
python3 tests/smart/run.py words kit
```

| | What runs |
|---|---|
| `run.py` | every function test and every page test |
| `run.py words kit` | those whose file has one of these words in its name; `--only "part of a name"` takes one test |
| `--journeys` | the journeys too: a real server and a real browser |
| `--modules` | the plain Python modules too, `tests/test_*.py` |
| `--old` | the old suites too, those of `tests/smart/carries.txt` |

A word chooses among all of these alike. How a test is written, and what each kind is for, is in
[`tests/smart/README.md`](../tests/smart/README.md).

**There is no lock, no slot and no queue** (the owner, 2026-12-30): any number of lanes run what they like when they
like, each in a worktree of its own. Only the release's check (step 1) runs alone on the computer.

## No red is carried

**A release has zero reds, and there is no list of exceptions** (the owner, 2026-12-29): "if they were faults they
were supposed to be fixed at the time in which they first appeared". A red is a fault of Parseh or of its test; either
is mended before the tag, by whoever finds it. It is never named, given an owner and left for the next version, and
"it was red at the last release too" is not an answer: that is how two faults of Parseh lived for many versions.

- *A past tense found by the wrong verb* (پوسیدم) was red from a0.5.1, wherever a Persian dictionary
  was: written down as "old" at each release and carried.
- *A button shorter than a finger* came with a0.8.7, and its check was red, inside a suite that was red already for
  something else. That one had been written down as "old, no mend", so nobody read the suite again, and the last round
  left it out. **A red that is carried hides the next one.**
- The commit tagged a0.8.7 had a test that stopped with a Python error part of the way through: two fixtures had come
  after its last whole run, and nobody ran it again.

So three things hold:

1. **Nothing red** in the whole check.
2. **Nothing silently not run.** What this computer could not be asked is a line `NOT RUN HERE`, with why, in the
   check's summary. A check that could be made never joins them. **A check over a list, a menu or a page's rows first
   asserts that there is one**: a check that finds nothing to look at has not passed.
3. **The commit that was checked is the commit released.** After it only the release's own words and the compiled
   guide may change. Anything else, and the check is made again.

**A red is read, never tried again.** No retry, no repeat "to see", no longer limit, no list of flaky tests. The
functions, the pages and the old suites that ride stand on a clock of their own: a computer with much to do makes them
slower, not red. A red says what is needed to understand it: what was asked and what was seen and, in a journey or an
old suite, what happened in its order, with the seconds; one that stands still ends itself and says who waited for
whom. The cause is found there, in Parseh or in the test, and mended there. A mend is not *it is green now*: what was
wrong is said.

## The checklist

Replace `<version>` everywhere with the version being released, as `VERSION`
spells it (`cat VERSION`), and `<previous>` with the last published release.
`<version>-rc1` is the first rehearsal; a second one, after a fault, is
`<version>-rc2`, and so on — a rehearsal's name is never used twice.

### 1. The suites

**The check is one command**, on the final commit, once, **with nothing else running on the computer**. The whole of it
took 41 minutes alone (2,440.8 s on 2026-12-30, on 24 cores), and 61 with other lanes at work beside it.

1. A clean checkout of the commit you mean to release (`git status --short` prints nothing), and the environment of
   [Before you start](#before-you-start), with the Firefox: nothing is ever installed into it (the owner, 2026-12-30).

   ```bash
   export PARSEH_TEST_SYSTEM_FIREFOX=1 NO_COLOR=1
   ```

2. The check:

   ```bash
   mkdir -p ../parseh-run && git rev-parse HEAD > ../parseh-run/commit && python3 tests/smart/run.py --all --record ../parseh-run/check.json > ../parseh-run/check.txt 2>&1; echo "exit $?"; tail -n 1 ../parseh-run/check.txt
   ```

3. **What it says**, in `../parseh-run/check.txt` (`tail -f` follows it). Each part ends with its
   line: functions and pages, plain modules, old suites, journeys. Then *THE WHOLE RUN*: every red with what was seen, a
   line `NOT RUN HERE: which: why` for each thing this computer could not be asked, and last

   > green: 59195 checks (11521 of functions, 29624 of pages, …), 0 red, 6 not run here; …

   **The gate is that line: `green`, `0 red`,** and *exit 0*. A store that was written to meanwhile, a
   checkout that changed, a part that broke are reds too. The number after it is that of the `NOT RUN HERE` lines.

4. **A red stops the release.** It is read and mended as [No red is carried](#no-red-is-carried) says, committed, and
   the check begins again at 1, however narrow the mend; so also for a fault found in a rehearsal (its own, a new
   rehearsal's name, and on to 6).

5. **The `NOT RUN HERE` lines go to the owner with the release**, as printed. None stops it; a new one is explained.

**What it is made of.** The function, page and journey tests of `tests/smart/`; the plain Python modules, which
`tests/run.py` still runs for it; and
the old browser suites that `tests/smart/carries.txt` lists, a line for each: its name alone (it *rides* the tests'
clock), `real` (it runs in real time, by itself), or `never` and why (it is a `NOT RUN HERE`). A suite that is not
listed there is not in the check.

**A line that begins with `!!`** and holds *the tests' guard refused …* is no fault: a function test may start no
program, and Parseh says there that it went on without one.

**When a test is deleted**, `python3 tests/smart/run.py --rows` takes its name out of the lists that still hold it.

**On a branch.** A version built on a branch of its own is checked there before it comes to `main`. If `main` then
holds exactly that commit, that check *is* this step.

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

1. On the release commit, what changed since the commit step 1 checked: only `VERSION`, `CHANGELOG.md`, What's new
   and `html-guide/site/` may be named, or the check is made again.

   ```bash
   git diff --stat "$(cat ../parseh-run/commit)" HEAD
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
6. **The check's record.** Keep `../parseh-run/` (step 1) with the
   hand-over: it names what this computer did not run.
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
9. **The ready-made packs.** If `PACK_RULES` or `PACK_FORMAT` rose in
   `lib/wordpack.py`, the packs already published were built under older
   rules: the release's notes say so in one line, and
   `python3 pack.py list` in the packs' repository (`parseh-packs`) names
   them. Nothing is rebuilt by itself: each is one line of `pack.py`, when
   the owner wants it
   ([Making the ready-made packs](../html-guide/markdown/words/ready-made-packs.md)).
10. **An announcement**, if this version is one to announce, is a piece of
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

- **The update** was rehearsed on a second install, Parseh-test, made fresh
  from the rehearsal's local build. That rehearsal is no longer done
  (step 5).
- **Parseh-mine** is moved into a fresh install made from the PUBLISHED
  release's zip, downloaded from its page on GitHub's releases, by hand, as
  the guide's *Updating Parseh → Moving into a fresh install, once*
  describes, in place of step 11's update — then checked as step 11.5 says.
  From the next release on it updates from GitHub like everybody's.
