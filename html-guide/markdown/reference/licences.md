---
title: Licences and credits
linkTitle: Licences
weight: 8
description: What Parseh is under, and whose work it carries and downloads — the fonts, MathJax, the hyphenation patterns, the dictionaries, sentences and translation models — under which licence.
---

Parseh is free software, under the **GNU General Public License, version 3
or (at your option) any later version** — `GPL-3.0-or-later`. The
licence's text is the file `LICENSE`, at the top of the Parseh folder, and
every source file says so in its first lines:

```
SPDX-License-Identifier: GPL-3.0-or-later
```

It comes with no warranty. The source is the Parseh folder itself: the
server runs from it as it is.

The copyright is **Bruno Ursino's**, who made Parseh: *Copyright © 2026
Bruno Ursino*, with links to his GitHub account and his website, in the
`README.md`'s License section and at the head of the Licences page. The
text of `LICENSE` is the Free Software Foundation's, unchanged.

In Parseh, the foot of the hub leads to **Licences** (`/licences/`), in
the browser interface and in the mobile one. That page says all of this,
with a link to each licence's text.

## What Parseh carries

These are in the Parseh folder and are not Parseh's own work. Each keeps
its licence, which travels with it.

| What | Where | Whose | Licence |
|---|---|---|---|
| Vazirmatn 33.003 | `lib/fonts/` | © 2015 The Vazirmatn Project Authors | SIL Open Font License 1.1 |
| Noto Naskh Arabic 2.004 | `lib/fonts/` | © 2019–2020 Google LLC | SIL Open Font License 1.1 |
| Noto Nastaliq Urdu | `lib/fonts/` | © 2014 Google Inc. | SIL Open Font License 1.1 |
| Parseh Nastaliq Words: nine words of Parseh's own pages drawn from Noto Nastaliq Urdu | `lib/fonts/ParsehNastaliqWords.woff2` | © 2014 Google Inc. | SIL Open Font License 1.1 |
| Noto Serif Devanagari 2.001 | `lib/fonts/` | © 2019 Google Inc. | SIL Open Font License 1.1 |
| TeX Gyre Pagella, Heros and Chorus | `lib/fonts/`; copied by the studio, and into this guide's pages (Chorus sets no document, only the name Parseh, in the bar of every page of Parseh, in the hub's title, and in the bar of the guide published on the web) | © B. Jackowski, J. M. Nowacki and the TeX users groups | GUST Font License |
| MathJax 3.2.2 | `lib/mathjax/` | © The MathJax Consortium | Apache License 2.0 |
| The Italian hyphenation patterns, `hyph-it.tex` | `markdown/exlex/assets/hyph/` | © 2008–2011 Claudio Beccari | LaTeX Project Public License 1.3 or later, or MIT |
| Hazm's lists of informal Persian words and verbs, as `hazm` rows of the spoken-Persian tables, `fa.spoken.words.tsv` and `fa.spoken.verbs.tsv` | `lib/lang/` | © 2013 Alireza Nourian | MIT |
| OpenCC's table of traditional and simplified Chinese characters (release ver.1.4.2, `TSCharacters.txt`, each row's first candidate, as JSON): the Words line cuts and reads a traditional sentence through its simplified twin | `lib/lang/zh.simplified.json` | © Carbo Kuo (BYVoid) and the OpenCC contributors | Apache License 2.0 |
| Unicode's Unihan table of traditional and simplified Chinese characters (Unicode 18.0.0, `Unihan_Variants.txt`, the fields kSimplifiedVariant and kTraditionalVariant, as JSON): a Chinese word no dictionary holds as written is looked for in the other script | `lib/lang/zh.unihan.json` | © 1991–2026 Unicode, Inc. | Unicode License v3 |
| The written entries' example sentences: each written entry (meanings in English of Persian, Arabic, Turkish, Hindi and Japanese words, phrases and compound verbs, written for Parseh by an AI model and checked by a second; not a published dictionary, and Parseh's own, under its licence and CC BY-SA 4.0 as well) quotes one sentence and its translation from a collection of human translations | `data/written/` | CoVoST 2, Mizan, Tatoeba, Global Voices, African Storybook, StoryWeaver | each collection's own: CC0 (CoVoST 2), CC BY 4.0 (Mizan, StoryWeaver), CC BY 2.0 FR (Tatoeba), CC BY 3.0 (Global Voices, African Storybook) |
| The Swadesh list of 207 basic concepts with their English words, from Wiktionary's Appendix:English Swadesh list (the Words door checks which of them a pack's first levels have no word for) | `lib/lang/en.concepts.json` | Wiktionary's contributors | CC BY-SA 4.0 |
| Conjugation rows, and sentences with their machine translations, in the tests' data | `tests/fixtures/verbs/`, `tests/fixtures/align/` | Wiktionary's contributors; Tatoeba's contributors | CC BY-SA 4.0 (Wiktionary); CC BY 2.0 FR (Tatoeba) |

The texts sit beside the files:

- `lib/fonts/OFL.txt` is the Open Font License, with the copyright notice
  of each font under it. `lib/fonts/GUST-FONT-LICENSE.txt` is the TeX Gyre
  fonts' licence. `lib/fonts/README.md` says which file is which font.
  The compiled guide carries copies of all three beside its fonts, in
  `html-guide/site/_parseh/fonts/`.
- Each font file also carries its notice and the name of its licence in
  its own metadata. So a font packed into an Anki deck goes with its
  licence.
- `lib/mathjax/LICENSE` is MathJax's licence.
- `lib/lang/fa.spoken.HAZM-LICENSE.txt` is Hazm's licence (MIT), with its copyright line, beside the tables it seeded.
- `lib/lang/zh.simplified.OPENCC-LICENSE.txt` is OpenCC's licence (Apache 2.0), beside the table taken from it.
- `lib/lang/zh.unihan.UNICODE-LICENSE.txt` is the Unicode License v3, beside the table taken from the Unihan database.
- `hyph-it.tex` says in its own header which licences it is under, and
  carries the MIT text.
- `tests/fixtures/README.md` says where every text the tests read comes
  from.

The Japanese and Chinese pages are set in the device's own faces, so none
travels with Parseh.

## What it downloads when you ask

The dictionaries, the sentences people have translated, the translation
models and their engine, the English synonyms and the character
components are not in the Parseh folder. Each is downloaded from its
source when you ask for it on [the reading-help
page](../lookup-and-languages/reading-help.md), and keeps its own licence.
Parseh writes that licence into the file it builds, and shows it wherever
it shows what the file says.
[Whose work it is](../lookup-and-languages/reading-help.md#whose-work-it-is)
lists every source and its licence.

**Speech to text**, which has a page of its own,
[Settings → Speech to text](../lookup-and-languages/speech-to-text.md#whose-work-it-is),
is fetched the same way: its program (faster-whisper, CTranslate2 and
onnxruntime under the MIT licence, PyAV under BSD-3-Clause with the
FFmpeg libraries and codecs it carries under their own) from PyPI, and its
two models (OpenAI's Whisper, under the MIT licence) from Hugging Face.
The optional exact-word-time networks are likewise fetched only when asked,
from Parseh's hash-pinned per-language Hugging Face repositories; their own
Apache-2.0 notices travel with them (Hindi is MIT and Turkish CC-BY-4.0).

**OPUS-MT's large translation models**, which the Parseh app runs on a
device ([OPUS-MT in the app](../lookup-and-languages/opus-mt.md)), are
fetched the same way, from Parseh's hash-pinned Hugging Face repositories,
only on a device and only when asked. They are Helsinki-NLP's OPUS-MT
models, converted to ONNX and quantised to 8 bits by Parseh, each with its
source's licence, its `LICENSE` and a `NOTICE` of the changes:

| Model | Directions | Licence |
|---|---|---|
| `parseh/opus-mt-ira-deu_eng_fra_por_spa` | Persian → English | Apache-2.0 |
| `parseh/opus-mt-deu_eng_fra_por_spa-iir` | English → Persian | Apache-2.0 |
| `parseh/opus-mt-ar-en` | Arabic → English | CC-BY-4.0 |
| `parseh/opus-mt-en-ar` | English → Arabic | CC-BY-4.0 |
| `parseh/opus-mt-roa-en` | French, Italian, Catalan → English | Apache-2.0 |
| `parseh/opus-mt-deu_eng_fra_por_spa-itc` | English → Italian, Catalan | Apache-2.0 |
| `parseh/opus-mt-en-fr` | English → French | CC-BY-4.0 |
| `parseh/opus-mt-gmw-en` | German → English | Apache-2.0 |
| `parseh/opus-mt-en-de` | English → German | CC-BY-4.0 |
| `parseh/opus-mt-cat_oci_spa-en` | Spanish → English | CC-BY-4.0 |
| `parseh/opus-mt-en-es` | English → Spanish | CC-BY-4.0 |
| `parseh/opus-mt-tr-en` | Turkish → English | CC-BY-4.0 |
| `parseh/opus-mt-en-tr` | English → Turkish | CC-BY-4.0 |
| `parseh/opus-mt-inc-en` | Hindi → English | Apache-2.0 |
| `parseh/opus-mt-deu_eng_fra_por_spa-inc` | English → Hindi | Apache-2.0 |
| `parseh/opus-mt-zhx-en` | Chinese → English | Apache-2.0 |
| `parseh/opus-mt-en-zh` | English → Chinese | CC-BY-4.0 |

**The ARASAAC pictograms**, which also have a page of their own,
[Settings → Pictograms (ARASAAC)](../studio/pictograms.md#whose-pictures-these-are),
are fetched from ARASAAC's own hosts, and are under a licence that asks
something of what you make with them: **CC BY-NC-SA 4.0**. They were drawn by
Sergio Palao for ARASAAC and are the property of the Government of Aragón.
Name them wherever you use them (the credit is written, word for word, in
`arasaac/LICENSE-ARASAAC.txt`), never use them for commercial purposes, and
share what you make with them on the same licence.

**Two translators that run on the computer**, each got from the
reading-help page, run in the program speech to text runs in
(CTranslate2, under the **MIT** licence, from PyPI) and keep their own
licence:

- **quickmt.** One model for each direction, from the quickmt project's
  repositories on Hugging Face, under **CC BY 4.0**
  ([quickmt](../lookup-and-languages/translator-quickmt.md)).
- **NLLB-200 distilled 1.3B.** One model for every pair, Meta's, converted
  by OpenNMT, from Hugging Face, under **CC BY-NC 4.0**: for
  non-commercial use only ([NLLB-200](../lookup-and-languages/translator-nllb.md)).

**Words**, the door that teaches vocabulary, ships nothing and fetches
nothing of its own. It makes a small practice pack for each pair of
languages (`corpus/it-en.words.db`) from what is already installed, and
every exercise it draws says where its sentence came from, under that
source's licence: Tatoeba's sentences with their numbers and authors
(**CC BY 2.0 FR**), Wiktionary's examples and topic labels, naming the
entry (**CC BY-SA 4.0**), WordNet's classes of words (the WordNet
licence, which travels in the file), ARASAAC's pictograms in ARASAAC's
own words (**CC BY-NC-SA 4.0**: never for commercial use, and shared on
the same licence), and your own chunks, naming the book or video they
are from. An exercise you keep into a deck keeps its source, so the
deck's export carries that licence with it
([Where an exercise came from](../words/origin.md)).

With a pair's sentences from Tatoeba, each computer also fetches the
pair's sentences from seven other collections, for the Words door only;
each can be left out on the pair's page, and each exercise made from one
names it, as it asks:

- **CoVoST 2.** The translation from CoVoST 2 (Wang, Wu, Pino, 2020) and the sentence from Mozilla Common Voice, both **CC0**; its recordings are never downloaded.
- **African Storybook.** Global Storybooks' stories marked CC BY, with each story's title, author and translator (**CC BY 3.0**).
- **StoryWeaver.** Pratham Books' Hindi stories and their English, with title, author, illustrator, translator, publisher and year (**CC BY 4.0**).
- **Global Voices.** News stories and their volunteers' translations, from [OPUS](https://opus.nlpl.eu/), with both stories, their author, translators and links (**CC BY 3.0**). OPUS asks that its paper be cited: J. Tiedemann, 2012, *Parallel Data, Tools and Interfaces in OPUS*, LREC 2012.
- **Mizan.** English novels and their published Persian translations, for Persian with English, from [OPUS](https://opus.nlpl.eu/) (**CC BY 4.0**). As OPUS asks: Kashefi, O. (2018). *MIZAN: a large persian-english parallel corpus.* Computing Research Repository, arXiv:1801.02107; and thanks to OPUS for providing this service.
- **Mozilla Common Voice.** The sentences its contributors wrote, with no translation (**CC0**).
- **Universal Dependencies.** Two Persian treebanks, PerDT and Seraji (**CC BY-SA 4.0**), and the Catalan AnCora (**CC BY 4.0**), each naming the paper it asks to be cited.

**The linguistic analyzers**, fetched only if you ask on
[Settings → Linguistic analysis](../lookup-and-languages/linguistic-analysis.md), each keep their own licence: UDPipe
(MPL-2.0), Farahidi (GPL-3.0-or-later) and Starlang's Turkish morphology (GPL-3.0). UDPipe's **models** are
**CC BY-NC-SA 4.0**: free for non-commercial use, and shared on the same licence.

**KaamelDict**, a list of how Persian words are said, fetched only if you ask on
[Settings → Reading help](../lookup-and-languages/reading-help.md#sounds-of-words-the-dictionary-lacks), keeps its own
licence and is no part of Parseh: Mahta Fetrat Qharabagh, Zahra Dehghanian and Hamid R. Rabiee (Sharif University of
Technology), *Kaamel-Dict: A Comprehensive Persian G2P Dictionary*, arXiv:2409.08554, from
[Hugging Face](https://huggingface.co/datasets/MahtaFetrat/KaamelDict), pinned to one revision and its checksum;
**GPL** (its card names no version, and says, as read on 2027-01-01: *"To the best of our knowledge, the GNU General
Public License (GPL) is an appropriate license for distributing the combined dataset, considering the licensing
requirements of its constituent resources"*). It gathers Tihu, ipa-dict, Wiktionary, Zaya, the Jame` glossary and three
G2P projects; its sources have licences of their own, one of them reserving all rights. It holds sounds only, no meanings; a Words pack built
with it carries the sounds it gave to the words of its sentences, each said to be KaamelDict's.

**The sentence model**, fetched only if you ask on [Settings → Models](../words/sentence-model.md), keeps
its own licences and is no part of Parseh: **LaBSE** (Fangxiaoyu Feng, Yinfei Yang, Daniel Cer, Naveen Arivazhagan and
Wei Wang, *Language-agnostic BERT Sentence Embedding*, Google, 2020), as
[sentence-transformers](https://huggingface.co/sentence-transformers/LaBSE) converted it for PyTorch (**Apache 2.0**);
[PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE) (**BSD-3-Clause**), and Hugging Face's
[transformers](https://github.com/huggingface/transformers/blob/main/LICENSE) (**Apache 2.0**), with the libraries
they need, each under its own licence. A Words pack built with it carries the scores and the word links it gave,
no part of the model.

**The program the writing model runs in**, fetched only if you ask on
[Settings → Reading help](../lookup-and-languages/reading-help.md#a-writing-model-from-its-card) or
[Settings → Models](../lookup-and-languages/models.md), is no part of Parseh: **llama.cpp** (the ggml authors) with its
Python library, [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) (Andrei Betlen), both under the **MIT**
licence, with the libraries they need, each under its own.

The installer fetches micromamba, Python and the packages
`environment.yml` lists. Each of them is under the licence it comes with;
the Parquet library, **pyarrow**, which reads CoVoST 2's sentences for the
Words door, is under the Apache License 2.0.

## What you read with it

The books, videos, documents and decks are yours, or their authors'.
Parseh ships none of them, and its licence says nothing about them.

## A new font

A face added for a new language travels with its licence ([Adding a
language](../lookup-and-languages/adding-a-language.md#giving-it-a-font)).
Record it in three places:

- a row in `lib/fonts/README.md`;
- its copyright line in `lib/fonts/OFL.txt`, or a licence file of its own
  beside the font, if it is not under the OFL;
- an entry in `FONTS`, in `lib/notices.py`, which draws the Licences page.

`tests/test_licences.py` fails until all three name the new font.
