# The language's row

Everything Parseh must know before it can open a text in a language: its name, its direction, its letters, its fonts, the labels of a verb, which
dictionaries and which analyzer it has. One row per language, in one table.

The design is told in [Languages in Parseh](../languages.md), section 1 and section 3. This page is the list of fields and the record.

## 1. What it is, and who reads it

`lib/languages.py` reads it, in `_load`, and every other part asks that module. There are two halves: `lib/languages.json` holds
Parseh's own languages, and `config/languages.json` those a person added on their computer, which no update touches. A row in either makes the
language appear on every page. Pages get it at the next start; a language added from Settings → Languages is there at once.
The printed book reads both files by itself, so a changed row also rebuilds a book.

A code with no row is not a language: a tool refuses it. A field that is missing has a default, given below.

## 2. The form, field by field

What the language is called and how it is written:

| key | what it is, and its default |
|---|---|
| `name`, `native` | its name in English and in itself |
| `iso3` | its three-letter code, by which Tatoeba files its sentences; none, no sentences can be asked for |
| `folder`, `tag` | the folder of its books and videos; the tag of its Anki cards (default: the folder) |
| `dir`, `script`, `chars` | direction; the script's name; its letters as ranges, `null` for Latin |
| `word_sep`, `digits` | what parts two words (empty: written without spaces); its ten figures |
| `strip` | the marks a plain line leaves out (Arabic's and Persian's vowels) |
| `vertical` | may be set in columns |
| `noun_capitals` | every noun has a capital (German), so a capital is no sign of a name |
| `characters_are_words` | the bilingual dictionary files a word of one character under "character" (Chinese 你, 走), so that page is the word's own; without it, a character's page only describes the character |
| `meant_alone` | where this is the learner's language: its small words that are a meaning by themselves (*also*, *why*), so that a translation which says one says it; left out, a small word alone is no sign |
| `verb_phrase` | how a verb phrase in its dictionary form looks (`verb`: the verb first or last; `ends`: how the form ends; `mark`: the word before it, English *to*; `same_as_finite`: German's infinitive is also a finite form; `carrier`: the words the translators are asked it in; `lead`: words an answer may open with): it is glossed as one, or marked as doubtful |
| `duration_units`, `chapter_words` | its words for hours and minutes, and for *chapter* |

Its sound and its lines:

| key | what it is, and its default |
|---|---|
| `require_tr`, `translit_label` | must a chunk have a transliteration (default yes); what the line is called |
| `reading`, `reading_label`, `reading_chars` | does it carry a reading in kana; its name; its letters |
| `words` | does a line carry its words, each with its sound ([word lines](words.md)) |
| `vocal_label`, `bare_label`, `passes` | the names of the lines a reader goes through, and their list |
| `ipa` | `usual`: its usual transliteration is IPA; `none`: IPA is not offered; left out: a person may ask for it |

Its verbs and its compounds:

| key | what it is, and its default |
|---|---|
| `vb_forms`, `vb_labels`, `vb_video_bare` | what the three forms of a verb entry are; the two labels printed; a video writes them without marks |
| `compounds` | `parts`: a compound is glossed whole with its parts; left out: it is a verb with a light verb |

Its sources and its tools:

| key | what it is, and its default |
|---|---|
| `own_dicts` | the dictionaries of the language in itself: address, size, format, credit, an example. A row makes it appear on Settings → Reading help, but only in Parseh's own file: one in `config/languages.json` is not seen (`_registry` in `lib/owndict.py`); a new *format* needs code ([own Wiktionary](ownwiki.md)) |
| `sound_lists` | lists that say only how words sound, pinned to one version |
| `analysis` | which program reads its words (`morphology`) and its sentences (`syntax`), `null` for none |
| `new_lookup`, `new_lookup_panel` | is the new look-up its default (`true`, `false`, `with analyzer`); `false` keeps the panels on the established one ([how it is decided](../lookup-by-language.md)) |
| `examples` | the words Settings and the gloss buttons show |
| `varieties`, `standard_name` | the ways it is spoken, each with a key and its dictionary's names; what the standard one is called |
| `like` | the related language it was started from |

How it looks and what it makes:

| key | what it is, and its default |
|---|---|
| `fonts`, `tex` | the faces on a page; the names LaTeX knows it by |
| `anki` | the field name and the numbers of its card types. A number once used is never given to another language |

Keys that begin with `_` are notes; `_shipped` alone is read: it says which rows are Parseh's.

From the row of French:

```json
{"name": "French", "native": "français", "folder": "french", "dir": "ltr", "vb_forms": ["infinitive", "1st sg. present",
 "past participle"], "new_lookup": true, "analysis": {"morphology": "udpipe", "syntax": "udpipe"}}
```

## 3. How each file was made, and where it stopped

One file, `languages.json`, made by hand since the first multi-language version. Its history before 2026-09-21 is in one squashed commit, so
when each of the first eleven rows was written is not recorded.

| what | made | how it was decided |
|---|---|---|
| eleven rows (all but Catalan) | before 2026-09-21 | by hand; the reasons for each field are in [Languages in Parseh](../languages.md) |
| `ca` | 2026-11-03, a0.6.1 | by `lib/newlang.py`, started from Spanish (`like`) |
| `varieties` | a0.6.1 | Arabic's four, each made of the dialect dictionaries English Wiktionary has (Levantine from two, Gulf from Gulf and Hijazi) |
| `sound_lists` | a0.8.5 | Persian's KaamelDict, pinned to a revision |
| `own_dicts` | a0.8.7 | eleven languages; the sources and licences are in the rows |
| `new_lookup` | a0.8.7 | by each language's own blind reading: [the record](../lookup-by-language.md) |

English has no row in `own_dicts` on purpose: Parseh's dictionary of English already explains English in English, so nothing more is to
be fetched (`_BILINGUAL_OWN` in `lib/owndict.py`).

## 4. Making one for a new language

1. `python3 lib/newlang.py <code> --name … --native … --script …` writes the row into this computer's file, with the two prose files. Add
   `--shipped` in a checkout to add it to Parseh for everybody, and `--like <code>` to start from a relative.
2. Or use **Settings → Languages** on the computer: the same, from a form.
3. By hand after it: `vb_forms` and `vb_labels` if the grammar is not the default's, `iso3`, `examples`, `analysis` once a model is
   [pinned](pins.md), `own_dicts` once a source is chosen.

It works when `python3 lib/newlang.py --check` ends without a fault, `python3 tests/smart/run.py languages-store` and
`python3 -m unittest tests.test_languages_easier` pass, and the language is offered on the page for a new book. `python3 lib/newlang.py --features` lists what it still lacks.

A script written right to left, without spaces, or with marks to strip is chosen by `--script`; look at the row of Arabic, Japanese or Hindi to
see what it sets.

## 5. Enlarging one language's file

Most fields are facts and need no measure, only the two tests above and a look at a book. Three change what a learner is told:

- `new_lookup` is turned by the measure and the bar in [the lookup's page](../lookup-by-language.md), with `tools/lookup/`;
- `analysis` changes how every sentence is read: `tests/analysis_bench.py` counts how often the look-up puts the right word first with each combination (Persian and Turkish sentences
  judged by hand; another language needs its own first);
- `own_dicts`: a new source needs its licence read and its credit written first.

### What is left, language by language

- **Spanish, Persian, Arabic, Hindi, Chinese, Japanese**: the new look-up is off; what each needs is listed in [lookup rules](lookup.md).
- **Turkish**: the new look-up is on only where its analyzer is installed.
- **Catalan, French, Italian, German, Turkish**: `new_lookup_panel` is `false`: too few of the panels' answers changed (4 to 6 of 600 to
  900 words) to judge it as a default there.
- **Chinese**: IPA is not offered (`ipa` is `none`).

## 6. Which languages have it

Every language has a row: having one is what makes it a language here. The twelve below are Parseh's; those a person added are in their
own computer's file and are not counted.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | its row |
| Arabic | `ar` | its row |
| Italian | `it` | its row |
| Japanese | `ja` | its row |
| French | `fr` | its row |
| German | `de` | its row |
| Turkish | `tr` | its row |
| English | `en` | its row |
| Hindi | `hi` | its row |
| Spanish | `es` | its row |
| Chinese | `zh` | its row |
| Catalan | `ca` | its row |

Without one: none.
<!-- languages:end -->
