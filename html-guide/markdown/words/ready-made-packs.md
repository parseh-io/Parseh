---
title: Making the ready-made packs
weight: 13
description: How a practice pack is built once for everybody and published — one command, one pair at a time, on a computer. What it needs, what the screen shows, how to read the report, publishing, undoing, somebody else doing it, and what goes wrong.
---

This page is for whoever **makes** the ready-made practice packs, not for studying.
It is complete, so that it can be opened months later, at night, to start one.

> **Not on Parseh's pages yet.** Parseh itself does not offer these packs: the next
> version will. A pack published before that waits in the list, and the next version reads it as it is.

## The short version

In the folder of the packs (`parseh-packs`), in a terminal:

```bash
python3 pack.py fa en
```

It says what it will download and how much room it takes, builds **Persian explained in English**,
tries it, shows a report and asks *Publish it on GitHub? yes/no*. Start it in the evening and
answer in the morning. If anything stops it, type the same line again: it goes on from there.

## What a ready-made pack is

The Words door studies from a **practice pack**: the words of a language in their levels, the meanings,
the sentences, and which picture goes with which word. On a computer, Parseh builds one from
several large downloads ([The practice pack](practice-pack.md)). Another device, a phone or a tablet, cannot,
and a computer needs hours for some pairs. So a pack is built once, on one computer, and published: everybody else
downloads only the result, some tens of megabytes.

It holds what any computer's pack holds: every sentence collection Parseh offers, both dictionaries, Parseh's
written entries, the topics, ARASAAC's picture choices, and what the [analyzers](../lookup-and-languages/linguistic-analysis.md) and the
[sentence model](sentence-model.md) said of each sentence. It does **not** hold:

- **Anything of yours.** It is built where there are no books, videos, words or settings, and
  the program refuses to start if it finds any.
- **Machine translations.**
- **The recordings and the pictures themselves.** Only which picture goes with which word.

**23 pairs** have one, or may: every language of Parseh explained in English, English explained in every language,
and Egyptian Arabic explained in English. Any other pair is built on its own computer, as always.

## What it needs

- **A computer** with Linux, macOS or Windows. It needs nothing of Parseh: the program fetches Parseh for itself, and your
  own Parseh, if there is one, is neither used nor touched.
- **Python 3.9 or newer.** Linux and macOS: `python3 --version` says it. Windows: from
  [python.org](https://www.python.org/downloads/), and there every line on this page that begins with `python3` begins with `py` instead; the rest of it stays as it is.
- **Room on the disk:** about 11 GB for the first pair, while it works. Some 6 GB of it stay in `work/` for the next pairs, which then need
  much less: Turkish after Japanese asked for 2.5 GB. Each pack takes 0.2 GB more, in `built/`.
- **Memory:** 4 GB free, for the sentence model. The most it was seen to use is 3.2 GB.
- **Time.** Hours. Two pairs were built to measure it, on a fast desktop computer that was busy with other work too: Japanese took 2 hours,
  Turkish 4 and a half, and the first downloads some 15 minutes more. [The times of each step](#time) are below. A slower computer takes longer; how
  much was not measured. Persian was not built whole yet: its sentences are a larger download (314 MB, and Turkish's are 80), so give it a whole night.
- **The internet**, for the first part, and again to publish. The first pair downloads about 7 GB: half of it is the English dictionary,
  a third the sentence model. The next pairs use both again.
- **For Turkish**, a C compiler, because its analyzer is compiled on the spot: `sudo apt install build-essential` on Debian and
  Ubuntu, `xcode-select --install` on a Mac, on Windows
  Microsoft's free [C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/), with *Desktop development with C++* ticked. Only Linux
  was tried: if it does not work elsewhere, `--without analyzer` builds the pack without it.
- **To publish, and only for that:** GitHub's own program, `gh`, from [cli.github.com](https://cli.github.com), signed in
  once with `gh auth login` to an account that may write in the packs' repository. The program never asks for a
  password and never sees one.

A computer that **goes to sleep** by itself stops working in the middle: for the night, turn the automatic suspend off in the system's power
settings, and plug a laptop in.

**Getting the folder**, once: `git clone https://github.com/parseh-io/parseh-packs`, or, without git, on that page **Code → Download ZIP**. In the
terminal, go into it before any other line: `cd parseh-packs` (`cd parseh-packs-main` for the ZIP's).
Later, `git pull` in it brings the newest `pack.py`; whoever took the ZIP takes it again and puts the new `pack.py` in the place of the old one. Keep
the folder anywhere but inside Parseh.

## The commands

A pair is two codes: the language that is learnt, then the language that explains it. The codes are
`fa` Persian, `ar` Arabic, `it` Italian, `ja` Japanese, `fr` French, `de` German, `tr` Turkish, `hi` Hindi, `es` Spanish, `zh` Chinese,
`ca` Catalan, `en` English, and `ar.egy` Egyptian Arabic.

| You type | What happens |
|---|---|
| `python3 pack.py tr en --check` | says what is missing, how much is downloaded, the room, and whether you may publish. Builds nothing |
| `python3 pack.py tr en` | builds the pair, tries it, shows the report, asks whether to publish it |
| `python3 pack.py publish <folder>` | publishes a pack that is already built, here or by somebody else. With the name of a build published before, goes back to it ([below](#undoing)) |
| `python3 pack.py publish <folder> --sounds` | publishes the kept-back sounds of a pack that is published already: Persian only, and only if it is ever needed ([below](#sounds)) |
| `python3 pack.py withdraw tr-en` | takes a pair out of the list: for a bad pack with no earlier build ([below](#undoing)) |
| `python3 pack.py list` | the 23 pairs: what is published, from when, by which Parseh, and which are of older rules |
| `python3 pack.py --clean` | deletes the downloads and the programs. The packs built stay |
| `python3 pack.py` | explains itself |

Three words can be added to the line that builds:

- `--fresh` downloads everything again. Without it, a download younger than a month is used again.
- `--parseh a0.8.11` builds with that release of Parseh and not with the newest. (A folder with Parseh's source, or `folder@commit`, is for
  trying a Parseh that is not released yet.)
- `--without model` leaves the sentence model out, for a computer that cannot run it. `--without analyzer` does the same with the
  analyzer. The report says so, and the program asks twice before publishing such a pack.

### Looking first

```bash
python3 pack.py tr en --check
```

```text
Turkish to English, with Parseh a0.8.11

  the dictionary of Turkish                to fetch, 463 MB
  the dictionary of English                to fetch, 3.43 GB
  the sentences                            to fetch, 80 MB
  ARASAAC's words for its pictograms       to fetch, 13 MB
  WordNet's classes and synonyms           to fetch, 16 MB
  the analyzer starlang                    to fetch, 75 MB
  the analyzer udpipe                      to fetch, 11 MB
  the sentence model (LaBSE)               to fetch, 2.18 GB
  how common each word is                  to fetch, 712 KB, only if the sentences are few
  Parseh's own programs                    to fetch, 900 MB

  To download: 7.17 GB. Room needed: about 10.84 GB; this disk has 323.76 GB free.
  Time: hours, for some pairs. It can be stopped (Ctrl-C) and goes on with the same line.
  Publishing: possible from here.

Nothing was started: this was a check. To build it: python3 pack.py tr en
```

The lines at the top are what the pack is made from. A download that is used again says *here, from* and its day. The last lines matter most:
the room, the time (once the pair was built here, it says how long it took the last time), and whether publishing will be possible from this computer.
If something is missing, a compiler or memory or room, it is said here, each with what to do.

## Building one

```bash
python3 pack.py tr en
```

It says the same as `--check`, and starts. Every step prints a line when it begins and another when it ends. This is
Japanese, built after Turkish: most of its downloads were there already.

```text
Building
  Parseh's own programs
    ended 19:18, after 0 s, 53 MB of memory
  the dictionary of Japanese                           here, from 2027-01-01
  the dictionary of English                            here, from 2027-01-01
  the sentences, 116 MB
    ended 19:21, after 3 min, 1.24 GB of memory
  ARASAAC's words for its pictograms                   here, from 2027-01-01
  WordNet's classes and synonyms                       here, from 2027-01-01
  the sentence model (LaBSE)                           here, from 2027-01-01
  the pack itself
    ended 21:20, after 1 h 58 min, 3.07 GB of memory
  the list of sounds, for its own file
    ended 21:20, after 0 s, 29 MB of memory
  the files to publish, and the guard
    ended 21:21, after 53 s, 813 MB of memory
  the pack tried, as somebody who just got it would
    ended 21:21, after 11 s, 211 MB of memory
```

While a step works, the line under it moves, with the time passed and what it is doing, so you see that it is alive.

What the steps are:

1. **Parseh's own programs.** The newest Parseh is fetched from its releases and checked, then the programs it works with, all in this folder.
2. **The downloads**, one by one. One that fails is tried again after one minute and after five; then the program stops and
   names it.
3. **The pack itself**: the long step. Every word is given its level, meanings and sentences; the analyzer reads each
   sentence; the model compares each with its translation.
4. **The list of sounds**, for Persian only: how a word is said where no dictionary says it. For another language this step ends at once.
5. **The files to publish, and the guard.** The pack is divided by licence into its files. Then the *guard* reads them, and stops
   everything if they hold a source nobody has read the licence of, a source that changed its licence, a folder of this computer, or a
   sentence of somebody's book.
6. **The pack tried.** The files are put together in an empty place, as on a device that has just downloaded them, and hundreds of
   exercises are made from them, of every kind (1,182 for Japanese). One fault, and the pack is not offered for publishing.

### How long each step takes {#time}

Measured on 1 January 2027, on a desktop computer with a processor of 24 threads (an Intel Core i9-12900K) and 64 GB of memory. **It was busy with other
work all the time**: for Turkish between 13 and 50 programs at once wanted its 24 threads, for Japanese between 7 and 31. The
same computer left alone was not measured.

| Step | Turkish to English | Japanese to English |
|---|---|---|
| Parseh's own programs | 53 s | there already |
| the dictionary of the language | 1 min | 22 s |
| the dictionary of English | 4 min | 2 min |
| the sentences | 3 min | 3 min |
| ARASAAC's words, WordNet | 29 s | there already |
| the analyzers | 4 min | it has none to fetch |
| the sentence model | 2 min | there already |
| **the pack itself** | **4 h 30 min** | **1 h 58 min** |
| the files to publish, and the guard | 21 s | 53 s |
| the pack tried | 10 s | 11 s |

Inside the long step, the sentence model took 1 h 53 min of Turkish and 33 min of Japanese, for nearly as many sentences (156,000 and 151,000; it reads
more than the pack keeps):
most of the difference is how busy the computer was. Choosing each word's sentences took 2 h 14 min and 1 h 23 min. So for a night's work close what else is
running. The Turkish one was built with the Parseh of that morning (commit `d033e0349e`), the Japanese one with that of the evening (`c917110767`), both
before a0.8.11 was released.

### Stopping, and going on

Press **Ctrl-C** at any moment, close the terminal, or lose the power. Then type the same line:

```text
  This goes on from where it stopped (begun 2027-01-01 21:27).

Turkish to English, with Parseh a0.8.11

  the dictionary of Turkish                here, from 2027-01-01
  the dictionary of English                to fetch, the 1.84 GB left of 3.43 GB
  the sentences                            to fetch, 80 MB
  …

Building
  Parseh's own programs                                done already, 2027-01-01 21:27
  the dictionary of Turkish                            here, from 2027-01-01
  the dictionary of English, 3.43 GB
```

The steps that had ended are not done again, and a download cut in the middle goes on from where it was. Only the long step begins again from its
start, but what the sentence model had said until then is kept, and is not asked again. Choosing the sentences is done anew.
A run that was begun with one Parseh ends with it, even if a newer one came out.

## Reading the report

This is the Japanese one, with three of its ten exercises:

```text
Japanese to English, ja-en-2027-01-01
=====================================

  level   words   ready   sentences   pictures
  -----   -----   -----   ---------   --------
      1     491   yes         4,514        233
      2     993   yes         9,180        484
      3   1,494   yes        13,958        643
      4   2,986   yes        22,458      1,063
      5   5,971   yes        27,613      1,645
      6  13,627   yes        25,509      2,579
    all  25,562              103,232      6,647

  ja-en.pict.db              1 MB, 574 KB to download
  ja-en.words.db           121 MB, 40 MB to download

  Nothing is published for this pair yet.

  Tried: 1,182 exercises were made from the published files, none with a fault.
    263 gloss card, 244 meaning choice, 192 bank cloze, 159 typed cloze, 144 full sentence, 68 picture card, 52 picture choice, 34 recall card, 26 build the sentence

  Ten of them, to look at:

   1. bank cloze, for the word ひろがる
      Complete the sentence. The fire had spread to the next building before the firemen came. / 火は消防士が到着する前に、隣の建物へ____しまった。 / (pictogram 7292)
      to choose from: 広がって | ほしがって | せまって | 参って
      answer: 広がって
   2. build the sentence, for the word 戸
      Build the sentence. I made him open the door.
      to choose from: 私 | は | 彼 | に | 戸 | を | 開けさせた。
      answer: 私は彼に戸を開けさせた。
  …
   8. recall card, for the word 最初
      Say it in Japanese: write the sentence, or think it, then show the answer. / Tom didn't speak French when I first met him.
      answer: 最初に会ったとき、トムはフランス語が話せなかった。
  …

  Time and memory of each step:
    Parseh's own programs                         0 s  53 MB
    sentences:ja-en                             3 min  1.24 GB
    the pack itself                        1 h 58 min  3.07 GB
    the list of sounds                            0 s  29 MB
    the files to publish, and the guard          53 s  813 MB
    the pack tried                               11 s  211 MB
```

- **The levels.** *ready: yes* is a level with enough words that can be practised. A thin pair may have only one or two ready; that is
  what there is, and it may be published all the same.
- **Beside the one published.** How many words, sentences and pictures more or fewer than the one people have now. A few fewer is
  ordinary: the sources change. A tenth fewer is not.
- **The ten exercises.** Read them. They are the best check there is: does the sentence say what its translation says, is the answer right, are
  the other choices wrong? One or two odd sentences in ten are ordinary; three are a reason to answer no.
  Then send `report.txt` to whoever develops Parseh: the same Parseh would build the same pack again, and a newer one may not.
- **The words' sounds**, for Persian only: how many words have no sound, and why, first as the pack is published and then with KaamelDict's
  sounds joined. No word is left out in silence: a word with no sound is still taught.
- **LOOK AT THIS** is there, as the very last line, only when something is unusual, and then the program asks a second time: no level ready, more than a
  tenth of the words lost, a build without the model or the analyzer, a Parseh that is not a release.
- *It says the same, word for word*: nothing changed since the published one, and nothing is offered.

The report is also in the folder of the pack, as `report.txt`.

## Publishing

At the end it asks *Publish it on GitHub? yes/no*. Nobody has to be there when it asks: it waits. **No** loses nothing, nor does a power cut while it
waits: the pack is whole in `built/`, in a folder named by the pair and the day its building ended (`-2` follows for a second one of the same day), and this
line publishes it whenever you like. Use this one and not the line that builds: once the report is shown the build is finished, and that line
begins a new one if a newer Parseh came out meanwhile:

```bash
python3 pack.py publish built/tr-en-2027-01-01
```

If this computer cannot publish, because `gh` is not signed in for instance, it says why in the place of asking. Put that right, and the same line publishes the
pack.

With **yes**, the files are sent as a draft nobody sees, downloaded again and compared, and only then published. At the very end the
pair's line in the list changes, and no other line does. So the list never names a file that is not there. Cut in the middle, the list is as it was, and
`publish` with the same folder finishes the work.

**Every build keeps its folder in `built/` until you delete it yourself.** Keep that of the Persian pack that is published: its sounds are only
there. Of any other pair, everything that was published is on GitHub too.

### Persian's sounds, by themselves {#sounds}

KaamelDict says how a Persian word is said where no dictionary does. Parseh does not pass its sounds on, because one of the dictionaries
it was gathered from reserves all its rights. **A device gets these sounds by itself**: it fetches the list from its authors, and Parseh joins
them to the pack, from the next version on. **The file the command makes is kept in case that ever fails.**

It was proved on a small Persian pack: in the app on an Android emulator, the list was fetched and the joined pack was, row for row, the
computer's. Not proved yet: a real ARM device (a phone or a tablet in the hand), mobile data, and a pack of full size.

Should the fetching fail somewhere, the sounds of a pack **that is published already** are published by themselves, and nothing is built again:

```bash
python3 pack.py publish built/fa-en-2027-01-01 --sounds
```

It reads and tries the pack again, says why the sounds were kept back, and asks. The pack that is published does not change; the list
then names the sounds beside it.

### Undoing a bad one {#undoing}

A published build is never changed or deleted, so the one before is still there. To go back to it:

1. Find its name on the [releases page](https://github.com/parseh-io/parseh-packs/releases): the pair and the day, `tr-en-2026-12-01`.
2. Put it back in the list:

   ```bash
   python3 pack.py publish tr-en-2026-12-01
   ```

It says which build the list names now, and asks. The bad one stays on the releases page, and nobody is offered it any more. Whoever
already got it keeps it until a newer one is published: so build a good one soon.

If there is **no build before**, take the pair out of the list. It is then simply not offered, and the other pairs are not touched:

```bash
python3 pack.py withdraw tr-en
```

## Somebody else doing it

- **Somebody who only builds** follows this page on their computer. At the end the program tells them it cannot be published from there, and where the
  folder is. They send you that folder, whole. You put it in your `built/`, or anywhere, and run
  `python3 pack.py publish <the folder>`. It fetches Parseh if it is not there (some 30 MB, and none of the large downloads), and takes a minute or two: the guard
  reads it again, the pack is tried again on
  your computer, a file that was changed on the way is refused, and you see the report before you answer.
- **Somebody who also publishes** needs the right to write in the packs' repository: there, **Settings → Collaborators and teams** → **Add people**, with the role
  **Write**. The repository's [README](https://github.com/parseh-io/parseh-packs#readme) has this step by step, and what that right also allows.

## When to rebuild one

Nothing has to be rebuilt by a date. It is worth it when

- `python3 pack.py list` says **BUILT UNDER OLDER RULES**: a newer Parseh would build it better. The notes of a release say when it is so;
- many months passed: the sentence collections and the dictionaries grow every week;
- a fault in its meanings or sentences was mended in Parseh or at the source.

Learners lose nothing when a pack is replaced: what they know is kept by word and by sentence.

## The files and their licences {#licences}

| File | What it holds | Licence |
|---|---|---|
| `tr-en.words.db` | the words, meanings, sentences and topics | CC BY-SA 4.0, with each source's own name and licence inside |
| `tr-en.pict.db` | which ARASAAC pictogram goes with which word | CC BY-NC-SA 4.0: not for commercial use |
| `fa-en.sounds.db` | Persian only: sounds from KaamelDict | GPL. **Built, and not published** |
| `credits.txt` | every source, its licence and its authors; the text of the release's page | |
| `report.txt`, `record.json` | the report; and the record: what was downloaded and when, each step's time and memory | |
| `pack.json` | the pair's line for the list, with the size of each file and its fingerprint (sha256), by which a changed file is known | |

The pictures have a file of their own because their licence forbids commercial use, and the words' licence does not. A large file is sent compressed
(`.gz`).

**Persian's sounds** are kept back, for the reason said [above](#sounds). Without them the pack is whole: a word no dictionary says shows
no sound, until the device has fetched KaamelDict ([Reading help](../lookup-and-languages/reading-help.md#sounds-of-words-the-dictionary-lacks)).

## Where everything is

| Where | What |
|---|---|
| `built/` | the packs this computer built, a folder each, kept until you delete it by hand |
| `work/` | Parseh, its programs and the downloads. Safe to delete when no build is half done: `python3 pack.py --clean` |
| `work/logs/` | what each step said, in full; the first place to look when something went wrong |
| [the releases](https://github.com/parseh-io/parseh-packs/releases) | the published packs |
| [`packs.json`](https://github.com/parseh-io/parseh-packs/blob/main/packs.json) | the list Parseh reads |

Nothing is written anywhere else on the computer.

## What goes wrong, and what to do

| The screen says | What to do |
|---|---|
| *… could not be had* | The place it comes from did not answer, three times. Type the same line later. What is published stays |
| *The disk has too little room* | Make room, or `python3 pack.py --clean`, which deletes every download, and what a build that is half done had made |
| *This computer has … of memory free* | Close what is open, the browser first. Or `--without model` |
| *no C compiler is here* | Turkish only: install it, as said [above](#what-it-needs), or `--without analyzer` |
| *PyTorch is no longer made for Macs with an Intel processor* | `--without model`, or another computer |
| *ended by the system: was there enough memory?* | The same: close what is open, and type the line again |
| *These files may not be published* | The guard's reasons follow, one a line. A source that changed its licence has to be read by somebody, and Parseh changed: nothing you can do with this program |
| *trying it found faults* | A fault of Parseh. Nothing is published; send the folder's `report.txt` and `work/logs/` to whoever develops it |
| *`gh` is not signed in* | `gh auth login`, then `python3 pack.py publish <folder>`. Nothing has to be built again |
| *this account may not write to …* | Ask the owner for the right, or send them the folder |
| *The list of packs … changed meanwhile* | Nothing: somebody else published at the same moment, and the program reads the list again by itself |
| *This folder holds … somebody's Parseh* | `pack.py` was put inside a Parseh. Move it to a folder of its own |
| *Publish this pack first*, after `--sounds` | The sounds go with a pack that is published: `python3 pack.py publish <folder>`, then the same line again |
| *Another pack.py is at work in this folder* | One pair at a time. Wait for it, or stop it where it runs |
