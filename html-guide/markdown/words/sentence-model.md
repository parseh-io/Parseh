---
title: The sentence model
weight: 11
description: LaBSE, optional, on your computer — when it is installed, a practice pack leaves out sentences joined through a third language that do not mean the same, draws faithful translations first, and finds which word translates which. Installed and removed from Settings → Sentence model.
---

A practice pack is made from sentence pairs: a sentence of the language you learn and its
translation. **The sentence model** reads both sides and says how close they are in meaning,
in any of 109 languages. When it is on your computer, the pack is built with it: a pair joined
through a third language whose two ends do not mean the same is left out, a more faithful
translation is drawn before a looser one, and the words of each sentence are matched with the
words that translate them.

It is **optional**. Nothing of it comes with Parseh, and without it a pack is built exactly as
before. The model is [LaBSE](https://huggingface.co/sentence-transformers/LaBSE), made by Google
and shared under the Apache 2.0 licence; it runs on [PyTorch](https://pytorch.org), which is not
part of Parseh either.

## Installing it

Everything is on **Settings → Sentence model**, on the computer Parseh runs on.

- **Install.** The button says how much it fetches. It fetches PyTorch (the version for the
  processor, with no graphics-card software) and the Hugging Face `transformers` library into an
  environment of their own, then the model, and checks every file against the size and the hash
  Parseh knows. A bar shows how far it is, in bytes.
- **Stop.** The download stops where it is. What arrived is kept, and the button then says
  **Go on**, which fetches only the rest. The same happens when Parseh is closed in the middle,
  or the connection drops.
- **When it fails**, the page says why in a sentence and what to do: the server answered with
  an error, the connection stopped, a file arrived different from the one Parseh knows (it is
  thrown away and fetched again), or the disk is too full.
- **Remove…** asks first, then takes the whole `sentmodel/` folder away. Packs already built
  keep what the model gave them, and it can be installed again at any time.

![Settings → Sentence model, installed](shots/sentence-model-installed.png){width=80 align=center}

## What it takes

- **Download.** About 2.2 GB on Linux: PyTorch and transformers 282 MB, the model 1.9 GB. On a Mac
  or on Windows PyTorch is smaller, about 180 MB; the page gives the exact figure.
- **On disk.** About 3.2 GB, measured on Linux.
- **Memory.** About 1.2 GB more while a pack is being built with it; nothing at any other time.
- **Languages.** Every language Parseh has, and every language of the meanings; an Arabic variety is
  read as Arabic. A language you added that LaBSE does not know is built without it.

It needs Parseh's own Python 3.12, which its installer gives it. A Mac with an Intel processor
cannot have it: PyTorch is no longer made for it, and the page says so. Linux needs glibc 2.28 or
newer, and a Mac macOS 14 or newer.

## Where it runs

Only on a computer, and only while a pack is being built: Parseh starts the model's program for
the build and ends it with the build. A phone or a tablet never runs it, and the app has no such
setting: a pack built on a computer carries what the model gave, and reaches your other devices
as every pack does ([Words on another device](other-devices.md)). On the computer's Settings seen
from a phone, the door is not shown.

Everything lives in the `sentmodel/` folder, kept by every update and left out of backups,
books and exports. Once it is installed, it asks nobody anything.
