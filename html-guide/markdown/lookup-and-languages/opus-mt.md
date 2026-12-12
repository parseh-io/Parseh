---
title: OPUS-MT's large models in the app
linkTitle: OPUS-MT in the app
weight: 5
description: A translator for the Parseh app on Android — Helsinki-NLP's OPUS-MT models, run by the app itself on the device, got and removed from the device's Reading help, to and from English.
---

On a device, the Parseh app can read a sentence by machine with a translator
of its own: **OPUS-MT's large translation models**, made by Helsinki-NLP
(the OPUS-MT project and the Tatoeba translation challenge). It is one of the
translators of [the reading-help page](reading-help.md#the-translators): you
get it, choose it and remove it there, and it makes the machine's reading in
the reader, the player and the Words door like any other translator.

## What it is

- **A translation model.** One job, no prompt, no key, no conversation, and
  the same answer every time for the same sentence.
- **It runs in the Parseh app, on the device.** The app runs the model itself
  with ONNX Runtime. The sentence never leaves the device, and no computer is
  asked.
- **Only in the app.** A computer does not list it, and neither does an app
  too old to run it: the device's Reading help shows its rows only where the
  app says it can run it.
- **One sentence at a time.** Parseh cuts a chunk into sentences first, as
  the books are cut, and joins what comes back.
- **Its line claims nothing.** Under every reading it makes, the line says
  that a machine made it and that no person checked it.

## Its languages

To and from English only. Japanese is not offered, and a pair without
English, such as Persian glossed in Italian, has none of its models: the row
says so in one sentence and has no button.

| Directions, and the model | Size, licence |
|---|---|
| Persian → English: `parseh/opus-mt-ira-deu_eng_fra_por_spa` | 372 MB, Apache‑2.0 |
| English → Persian: `parseh/opus-mt-deu_eng_fra_por_spa-iir` | 376 MB, Apache‑2.0 |
| Arabic → English: `parseh/opus-mt-ar-en` | 373 MB, CC‑BY‑4.0 |
| English → Arabic: `parseh/opus-mt-en-ar` | 373 MB, CC‑BY‑4.0 |
| French → English, Italian → English, Catalan → English: `parseh/opus-mt-roa-en` | 355 MB, Apache‑2.0 |
| English → Italian, English → Catalan: `parseh/opus-mt-deu_eng_fra_por_spa-itc` | 323 MB, Apache‑2.0 |
| English → French: `parseh/opus-mt-en-fr` | 347 MB, CC‑BY‑4.0 |
| German → English: `parseh/opus-mt-gmw-en` | 352 MB, Apache‑2.0 |
| English → German: `parseh/opus-mt-en-de` | 384 MB, CC‑BY‑4.0 |
| Spanish → English: `parseh/opus-mt-cat_oci_spa-en` | 352 MB, CC‑BY‑4.0 |
| English → Spanish: `parseh/opus-mt-en-es` | 353 MB, CC‑BY‑4.0 |
| Turkish → English: `parseh/opus-mt-tr-en` | 360 MB, CC‑BY‑4.0 |
| English → Turkish: `parseh/opus-mt-en-tr` | 360 MB, CC‑BY‑4.0 |
| Hindi → English: `parseh/opus-mt-inc-en` | 376 MB, Apache‑2.0 |
| English → Hindi: `parseh/opus-mt-deu_eng_fra_por_spa-inc` | 375 MB, Apache‑2.0 |
| Chinese → English: `parseh/opus-mt-zhx-en` | 364 MB, Apache‑2.0 |
| English → Chinese: `parseh/opus-mt-en-zh` | 150 MB, CC‑BY‑4.0 |

## Getting and removing it

- **Where.** On the device, Settings → Reading help, the language's card, the
  pair picked under **Glossed in**: OPUS-MT's row has **Get**.
- **What it costs.** The size above, said before anything is fetched, and
  about 750 MB of memory while it works. That figure was measured on a
  computer; a phone's own may differ.
- **The download.** It comes from Hugging Face, from Parseh's own copy of
  the model (`parseh/<model>`, at the version Parseh names). It is checked file by file against the hashes Parseh
  ships, can be stopped and carried on, and goes on if you leave Parseh, as
  every download of the page does. A file that is not the expected one is
  refused and nothing is installed.
- **One model, several directions.** French, Italian and Catalan into English
  are one model, and so are English into Italian and Catalan. Getting a second
  direction of a model already on the device downloads nothing, and the
  device counts the model once in what it holds.
- **Remove.** Removing one direction of such a model keeps its files while
  another direction you got still uses them, and the page says so first. The
  files go with the last direction.

## Where the files are

In `mt/opusmt/<model>/` in Parseh's folder on the device: the encoder and the
decoder (`encoder_model.int8.onnx`, `decoder_model_merged.int8.onnx`), the
two SentencePiece models and the vocabulary, the model's facts
(`meta.json`), its `LICENSE` and its `NOTICE`. The directions you got are
listed in `mt/opusmt/directions.json`.

## Whose work it is

The models are Helsinki-NLP's OPUS-MT models: the ones released in 2024
(their names have `tc-bible`) under the **Apache-2.0** licence, the others
under **CC-BY-4.0**. English → Chinese is a smaller model of 2020, also
under CC-BY-4.0. Parseh converted each to ONNX with its weights quantised
to 8 bits, changing nothing else, and publishes it on Hugging Face as
`parseh/<model>` with its licence, a `NOTICE` of the changes, and the
citations Helsinki-NLP asks for. The Parseh app's own **Licences** page lists
every model it can get; a computer's [Licences](../reference/licences.md) page
does not, since a computer does not run them.
