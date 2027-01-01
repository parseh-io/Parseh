---
title: quickmt, a translator on the computer
linkTitle: quickmt
weight: 5
description: Translation models of one direction each, about 400 MB, run on the computer Parseh runs on; ten languages to and from English, no Catalan; CC BY 4.0.
---

**quickmt** is a translator that runs on the computer Parseh runs on, not
in the page. It makes the same *machine's reading* the [translation
model](translation-model.md) makes — the line under a chunk nobody glossed,
the Words door's **Show a machine's reading** — wherever it is the
translator in use for the pair, and the line names it.

## What it is

- **Who makes it.** The quickmt project, which publishes one translation
  model for each direction on Hugging Face (`quickmt/quickmt-fa-en`,
  `quickmt/quickmt-en-fa`, …).
- **Where it runs.** On this computer, in a program of its own that Parseh
  starts the first time a sentence is asked for and stops ten minutes after
  the last one. The program is the one [speech to text](speech-to-text.md)
  runs in (CTranslate2): if you have speech to text, it is already here; if
  you do not, the first quickmt model you get brings it with it, and no
  speech model.
- **Its languages.** Persian, Arabic, Japanese, Chinese, Hindi, Turkish,
  German, Spanish, French and Italian, each into English and from English.
  **It has no Catalan**, and no pair without English: the reading-help page
  says so for those pairs, and offers nothing.
- **Its size.** About 400 MB a direction (from 363 MB for German or Arabic
  to 413 MB for English into Chinese), and about 130 MB more, once, for the
  program when it is not here yet. The page says the size before anything
  is fetched.
- **Its memory.** About 650 MB while it works. Before a model is loaded
  Parseh looks at what the computer has free, and where it will not fit it
  says so in a sentence and loads nothing; the reading then comes from
  another translator of the pair, if one is installed.
- **One sentence at a time.** A line of several sentences is cut into
  sentences, each is translated, and the answers are joined again.
- **The same answer every time** for the same sentence.

## With the other translator, for glossing

When Parseh itself glosses, it reads each sentence with this translator and
with [NLLB-200](translator-nllb.md), and each checks the other. They are not a choice between two: for
glossing, install both
([The translators](reading-help.md#the-translators)).

## Getting it

On [the reading-help page](reading-help.md), the pair's card has a row for
each translator this computer can have for it: quickmt's says its size, the
memory it needs and its licence, with **Get** and **Remove**. Every file is
fetched from the model's repository at a fixed version and checked against
its size and fingerprint (SHA-256) written into this version of Parseh; a
file that does not match is refused and nothing is installed. A get that
was stopped carries on from where it stopped. Its files are kept in
`mt/quickmt/`.

There is no quickmt in the Android app: it runs a program of its own, and
the app runs none.

## How far to trust it

A machine made the line, and no person checked it. Take what it says as what the sentence is *about*.

## Whose work it is

The models are the quickmt project's, under **CC BY 4.0**; CTranslate2, the
program that runs them, is under the **MIT** licence. See
[Licences and credits](../reference/licences.md).
