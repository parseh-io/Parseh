---
title: NLLB-200, one translator for every pair
linkTitle: NLLB-200
weight: 5
description: One translation model of 1.4 GB for every pair of Parseh's languages, English or not, run on the computer Parseh runs on; CC BY-NC 4.0, for non-commercial use only.
---

**NLLB-200 distilled 1.3B** is a translator that runs on the computer
Parseh runs on, not in the page. It makes the same *machine's reading* the
[translation model](translation-model.md) makes — the line under a chunk
nobody glossed, the Words door's **Show a machine's reading** — wherever it
is the translator in use for the pair, and the line names it.

**It is for non-commercial use only.** Its licence is **CC BY-NC 4.0**, and
its makers call it a research model.

## What it is

- **Who makes it.** Meta made NLLB-200 ("No Language Left Behind") in July
  2022; this is its distilled 1.3-billion-parameter size, as OpenNMT
  converted it for CTranslate2 (`OpenNMT/nllb-200-distilled-1.3B-ct2-int8`
  on Hugging Face).
- **One model for every pair.** It translates between any two of Parseh's
  languages — Persian, Arabic, Japanese, Chinese, Hindi, Turkish, German,
  Spanish, French, Italian, Catalan and English — with English or without
  it: a Persian book glossed in Italian has a machine's reading with it. It
  is got once, every pair lists it as the same download, and removing it
  from one pair removes it from all of them; the page says so before it
  does it.
- **Where it runs.** On this computer, in a program of its own that Parseh
  starts the first time a sentence is asked for and stops ten minutes after
  the last one. The program is the one [speech to text](speech-to-text.md)
  runs in (CTranslate2): if you have speech to text, it is already here; if
  you do not, the model brings it with it, and no speech model.
- **Its size.** 1.4 GB, and about 130 MB more, once, for the program when
  it is not here yet. The page says the size before anything is fetched.
- **Its memory.** About 2.6 GB while it loads, 1.6 GB once loaded. Before
  it is loaded Parseh looks at what the computer has free, and where it
  will not fit it says so in a sentence and loads nothing; the reading then
  comes from another translator of the pair, if one is installed. Where
  none is, the reader, the video player and the Words door show that
  sentence where the reading would be, with how much is free now, the
  translators of the pair that need less (quickmt needs about 650 MB) and a
  link to the pair's translators on the reading-help page, where each row
  says the memory it needs beside what is free.
- **One sentence at a time.** A line of several sentences is cut into
  sentences, each is translated, and the answers are joined again.
- **The same answer every time** for the same sentence.

## With the other translator, for glossing

When Parseh itself glosses, it reads each sentence with this translator and
with [quickmt](translator-quickmt.md), and each checks the other. They are not a choice between two: for
glossing, install both
([The translators](reading-help.md#the-translators)).

## Getting it

On [the reading-help page](reading-help.md), the pair's card has a row for
each translator this computer can have for it: NLLB-200's says its size,
the memory it needs and its licence, with **Get** and **Remove**. Each of
its four files is fetched from the repository at a fixed version and
checked against its size and fingerprint (SHA-256) written into this
version of Parseh; a file that does not match is refused and nothing is
installed. A get that was stopped carries on from where it stopped. Its
files are kept in `mt/nllb/`.

There is no NLLB-200 in the Android app: it runs a program of its own, and
the app runs none.

## How far to trust it

A machine made the line, and no person checked it. Take what it says as what the sentence is *about*.

## Whose work it is

The model is Meta's, converted by OpenNMT, under **CC BY-NC 4.0**: you may
use what it makes for non-commercial purposes only, and name where it came
from. CTranslate2, the program that runs it, is under the **MIT** licence.
See [Licences and credits](../reference/licences.md).
