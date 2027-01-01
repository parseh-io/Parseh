# The written database

Meanings that no dictionary on the computer gives: Persian and Arabic phrases, Turkish idioms, compound verbs. An AI model wrote them, a
second model checked them, and Parseh shows them as a source of their own, credited so.

**This kind has its runbook already: [The written database](../written-database.md).** It is the model the other pages here follow. This page
says only what the others say, and where to find it there.

## 1. What it is, and who reads it

Two readers, kept apart. `lib/writtensource.py` serves every place that *shows* an entry (the Dictionary door, the reader's panel, the
Vocabulary list). `lib/written.py` serves the glossing engine, and is switched off (`WRITTEN_ENTRIES`). The file's name is its whole
declaration: `fa-en.written.tsv` is Persian explained in English. No list of languages names it.

A language with no file has no such source: no heading, no row, no request. A changed file is read afresh the next time it is asked; a Words
pack built from the older one is offered for rebuilding.

## 2. The form, field by field

A table with a header line, columns parted by tabs:

| column | what it is |
|---|---|
| `head`, `kind`, `parts`, `pos`, `form_of` | the word or phrase, what it is (word, phrase, compound…), its pieces, its part of speech, the entry it is a form of |
| `meanings`, `when`, `own_sense` | the meanings, when they hold, the sense of the language's own dictionary they stand for |
| `example` | a sentence with its translation and its place in a named collection |
| `proof`, `tag`, `teach` | the checker's verdict; labels; whether it is worth teaching |
| `rank`, `batch` | its place in the count it was drawn from, and the band it was written in |

`source.json` says what the source is called, its credit and licence, the collections an example may quote (`examples_from`) and the words
of a head that stand for any word (`placeholders`).

The first cells of a row, as an example of the form: `auf jeden Fall`, `phrase`, `auf jeden Fall`, `ADV` (a made-up row of
`tests/test_written_modular.py`, for a language with no file).

## 3. How each file was made, and where it stopped

The method, the rule for stopping and the numbers are in [the runbook](../written-database.md), "How the written database was made". The
record of each language is `tools/written/state/<code>-en.record.json`, with a ledger of every word ever considered.

| file | entries | where it stopped |
|---|---|---|
| `fa-en.written.tsv` | 7,126 | at the owner's level (0.0095 gaps per 1,000 sentence pairs), 35 bands; 167 entries that repeated another of their word taken out again |
| `ar-en.written.tsv` | 2,247 | at the ruler, 13 bands |
| `tr-en.written.tsv` | 999 | at the ruler after 5 bands; a sixth was written as a measure |
| `hi-en.written.tsv` | 493 | at the end of its list; a newer count holds 90 words not yet met |
| `ja-en.written.tsv` | 653 | at the ruler, 6 bands |
| `zh-en.written.tsv` | 729 | at the ruler, 8 bands (the last two of 35 and 7 words); 35 entries taken out again, 34 when the look-up was mended and one that repeated another |
| `ca-en.written.tsv` | 1,042 | written to the ruler; 11 entries that repeated another taken out again |
| `source.json`, `README.md` | — | by hand, a0.8.7: the source's name, credit and licences |

## 4. Making one for a new language

Follow the runbook from "1. The count": `tools/written/count.py`, `clean.py`, `bands.py`, the writers and checkers, `intake.py`. The
language needs a dictionary with English meanings and a collection of translated sentences.

It works when `python3 tests/test_written_database.py` and `python3 -m unittest tests.test_written_modular` pass, and the Dictionary door shows
*Written entries (AI model)* under a word of the file.

## 5. Enlarging one language's file

The runbook's "Enlarging one language" is the eight steps, and "Before the switch" is the measure the glossing's use of them must pass, language
by language.

### What is left, language by language

- **All**: an entry acts in the glossing only where no source gave any English, so it cannot correct the misfit it was written for. This is
  the first thing to change before any switch is measured again.
- **Persian, Arabic**: complete to the rule. Measured with the switch on, and off: the bar was not met for Persian (*wrong* rose in 3
  of 60 sentences), and Arabic's changed too little to matter.
- **Turkish, Hindi**: complete to the rule; not measured with the switch on.
- **Japanese**: written to the ruler in a0.8.11, on a word list cut and counted again.
- **Chinese**: complete to the rule (a0.8.11); not measured with the switch on. Its phrases are in the Dictionary and the reading help,
  not in a Words pack: a sentence written without spaces is cut by the dictionary's words, and a phrase it lacks is never one.
- **Catalan**: written to the ruler in a0.8.11.
- **German, French, Spanish, Italian**: not planned, because the dictionaries' English fits.

## 6. Which languages have it

Four languages with no file have none by decision or because their turn has not come; part 5 says which. English is the language the
meanings are written in.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `data/written/fa-en.written.tsv` |
| Arabic | `ar` | `data/written/ar-en.written.tsv` |
| Italian | `it` | — |
| Japanese | `ja` | `data/written/ja-en.written.tsv` |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | `data/written/tr-en.written.tsv` |
| English | `en` | — |
| Hindi | `hi` | `data/written/hi-en.written.tsv` |
| Spanish | `es` | — |
| Chinese | `zh` | `data/written/zh-en.written.tsv` |
| Catalan | `ca` | `data/written/ca-en.written.tsv` |

Without one: `it`, `fr`, `de`, `en`, `es`.
<!-- languages:end -->
