---
title: Models
weight: 14
description: Settings → Models — the light sentence model and a writing model in three sizes, each optional, for Parseh's own glossing; LaBSE for the Words packs; what each is asked, its size, and how long a page takes on this computer.
---

**Settings → Models** (`/settings/sentence-model/`) installs the optional
models that make Parseh's own glossing
([Glossing a stretch with Parseh itself](doc:Glossing a stretch with Parseh itself))
and the vocabulary tools' **what Parseh chose** better. Each is optional and
each is on its own. Nothing needs them: without any, the glossing works from
the dictionaries, and some of what it does is exact already. They run on the
computer Parseh runs on, only while they are used, and ask nobody anything
once they are here. Installing and removing them is done on that computer;
another device let in sees the page.

![Settings → Models: the page's sentence, and the card of the light sentence model, installed — its download, its size on disk, its memory, how long a page of a book takes on this computer, what it adds, its credit and Remove…](shots/settings-models.png)

Every card says what the model adds, what it fetches and takes on the disk,
the memory it uses while it works, and **how long a page of a book takes on
this computer**, measured here, not promised. **Get it** fetches it with a
bar; **Stop** keeps what arrived and **Go on** fetches the rest;
**Remove…** takes it away. Every file is checked against the size and the
hash Parseh knows.

## The light sentence model

**multilingual MPNet** (paraphrase-multilingual-mpnet-base-v2), about
290 MB. It reads a sentence in any of Parseh's twelve languages and says how
near it is to a translation, or to a meaning's definition and examples. With
it, Parseh's glossing weighs which meaning a sentence is nearest to, finds
which word of a translation answers which, and ranks the chunk's phrase.
It runs on the computer's processor, in the speech program's ONNX Runtime,
with no PyTorch and no graphics card; a page of a book takes it a few
seconds.

## A writing model, in three sizes

A small language model, **asked only three things**: which of these meanings
is meant here, these meanings in order, and this phrase made natural without
a word of meaning added. It never writes a gloss of its own: each answer is
one of the candidates Parseh gave it.

- **Each job is earned.** When it is installed, Parseh asks it questions
  whose answers it knows, in each of your languages, and lets it do only
  what it got right there. The card says, language by language, what it is
  asked and what it is not; the glossing sheet says it too (*a writing model
  (Qwen3 0.6B, small), asked for smoothing the phrase*, or *not asked for
  Persian: it earned none of its questions here*).
- **Small, recommended.** *Qwen3 0.6B*, about 640 MB. In Parseh's own
  review of real glosses it was as good as medium and large in every
  language, at about half and a quarter of their time.
- **Medium**, *Qwen3 1.7B*, about 1.4 GB, and **large**, *Phi-4-mini*,
  about 2.5 GB: not better than small in that review, only slower.
- **A file of your own** (a GGUF model on this computer's disk) can be
  used instead: it is asked the same questions and earns its jobs the same
  way. Choosing it is done on the computer only.

It is slow: a sentence takes seconds more with it. Once a size has been
asked its questions here, its card says how long a sentence takes on this
computer, and the glossing sheet's estimate counts it.

### What gets installed

Two things, and one press installs both:

1. **The program a model runs in**, called llama.cpp. A model is only a
   file; this program reads it. It lives in a folder of its own inside
   Parseh's (`llm-scoring/`), about 250 MB, and is installed once for every
   size.
2. **The model**, one file, in the size you choose.

Press **Install** on a size, here or on the writing model's step in
[Settings → Reading help](reading-help.md#a-writing-model-from-its-card),
which takes the small one. A line says which step it is at and how far, and
**Stop** ends it; what arrived is kept. When the program and the
model are in place, Parseh tries the model with its questions, for some
minutes, and there is nothing more to press.

On most computers the program comes ready-made, about 41 MB on Linux, from the
[llama-cpp-python](https://github.com/abetlen/llama-cpp-python) project's
releases on GitHub, and the libraries it needs from PyPI. Each file is checked
against the one Parseh knows, and refused if it differs. Ready-made files
exist for Windows and Linux on ordinary processors, Linux on ARM, and Macs
with an Apple chip. Parseh's makers have run the Linux one, on an ordinary
processor; not yet the others.

Elsewhere the program is built on your computer from its source: a Mac with an
Intel processor, Windows on ARM, an older processor without AVX2, a Python other
than the one Parseh installs. The card says so before you press, and why. The
build took under 3 minutes on a fast desktop (Intel Core i9-12900K), and a
slower computer takes longer. It needs a C++ compiler: where the computer
clearly has none, the card says so and names the free one to install. A build is
started at the computer Parseh runs on, not from another device.

On Windows the program also needs a free part from Microsoft, the Visual C++
Redistributable. Where it is missing, the card says so, with the link.

If it fails, the card says what to do, and **What the install said** holds
its whole record. **Remove the program…** gives its space back; the model
stays, unused until the program is installed again.

## LaBSE

LaBSE, as before, builds the Words practice packs better: it leaves out
sentence pairs joined through a third language that do not mean the same,
draws the most faithful translations first, and finds which word translates
which ([The sentence model](../words/sentence-model.md)). Where LaBSE is
installed and the light model is not, Parseh's glossing reads sentences with
LaBSE.

## Where they live

In `glossmodel/` (the light model and the writing models), `llm-scoring/`
(the program a writing model runs in) and `sentmodel/` (LaBSE and its
PyTorch), kept by every update and left out of backups, books
and exports. Every licence is on the [licences page](../reference/licences.md).
