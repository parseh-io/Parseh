# Language data: what each language is made of, and how to add or enlarge it

Parseh knows no language in its code where it can help it. What a language needs (how its phrases are cut, what its
endings mean, which marks a pronunciation is written in) stands in files, and every file of one **kind** has the same
form in every language. This folder has one page per kind. Open it when you want to add a language, or to make one
language better.

Every page has the same six parts:

1. what the kind is, which code reads it, and what a language without it gets;
2. the form of the file, field by field, with a small real example;
3. how each existing file was made, from what, on what evidence, and where it stopped. What the repository and the
   lanes' reports could not show is said as **not recorded**;
4. how to make one for a new language, step by step, and the checks that say it works;
5. how to enlarge one language's file, what must be measured first, and what is left, language by language;
6. which languages have it (a table a program writes and a test checks).

A page of a kind that still needs a line of code for a new language has one part more, **Not yet a file alone**, with the
lines.

## The kinds, and who has what

● has it, · has not. A language's varieties (Arabic's Egyptian, Levantine, Gulf and Moroccan) are in the pages' own tables.
The second column says whether putting the file down is all a new language needs.

<!-- languages:begin -->
| kind | a file alone is enough | fa | ar | it | ja | fr | de | tr | en | hi | es | zh | ca |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [Chunking rules and grammar-word classes](chunk.md) | yes | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [Lookup rules](lookup.md) | yes | ● | ● | ● | ● | ● | ● | ● | · | ● | ● | ● | ● |
| [Grammar tables of the glosses](gloss.md) | yes | ● | ● | ● | ● | ● | ● | ● | · | ● | ● | ● | ● |
| [Extra grammar words](grammar.md) | yes | · | ● | · | ● | ● | ● | · | · | ● | ● | ● | ● |
| [Closed classes for composing the glosses of English texts](forms.md) | no | ● | · | · | · | · | ● | · | ● | · | · | · | · |
| [Names of grammar in a gloss language](names.md) | yes | ● | · | · | · | · | · | ● | · | · | · | · | · |
| [Pronunciation rules](ipa.md) | yes | ● | ● | · | · | ● | · | · | ● | ● | · | · | ● |
| [Verb recipes and their hand tables](verbs.md) | no | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [Recipes for a language's own Wiktionary](ownwiki.md) | no | ● | ● | · | · | · | · | · | · | ● | · | ● | ● |
| [Word lines of the unspaced languages](words.md) | no | · | · | · | ● | · | · | · | · | · | · | ● | · |
| [Romanisation of a reading in kana](romaji.md) | yes | · | · | · | ● | · | · | · | · | · | · | · | · |
| [Traditional and simplified characters](chinese-scripts.md) | no | · | · | · | · | · | · | · | · | · | · | ● | · |
| [The first meanings of a practice pack](concepts.md) | no | · | · | · | · | · | · | · | ● | · | · | · | · |
| [Spoken Persian](spoken.md) | no | ● | · | · | · | · | · | · | · | · | · | · | · |
| [Printed books](tex.md) | yes | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [Conventions and starter documents](conventions.md) | yes | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [The written database](written.md) | yes | ● | ● | · | ● | · | · | ● | · | ● | · | · | ● |
| [Letters and spelling variants](letters.md) | yes | ● | ● | ● | · | ● | ● | ● | · | ● | ● | ● | ● |
| [The language's row](registry.md) | yes | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [The glossing engine's tables per pair](pairs.md) | yes | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [Online dictionaries](onlinedicts.md) | no | ● | ● | · | · | ● | · | ● | · | · | · | · | ● |
| [Speech models](speechmodels.md) | no | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | · |
| [Sentences never used](blocked.md) | yes | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [Collections of translated sentences](collections.md) | no | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
| [Pinned models of the analyzers, the aligner and the translators](pins.md) | no | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● |
<!-- languages:end -->

## Adding a language, in order

Each step says what the learner gains. A language works from step 1 on: every later file is optional, and a missing
one takes nothing away from the rest.

1. **The row, the printed page and the conventions.** `python3 lib/newlang.py <code> …` writes [the language's
   row](registry.md), [the printed book's file](tex.md) and [the conventions](conventions.md); the prose of the last two is
   then written by hand or with a chatbot. Books, videos and documents can now be made in the language.
   `python3 lib/newlang.py --features` says at any time what the language has and what it lacks.
2. **The phrase cut**: [chunking rules](chunk.md). Start from a related language (`--like`).
3. **The look-up**: [lookup rules](lookup.md) and [letters](letters.md), so that a word as it is written in a text finds its
   entry; [verb recipes](verbs.md), so that a verb is offered with its forms; [pronunciation rules](ipa.md) or, for a reading in kana,
   [its romanisation](romaji.md). A language written without spaces also needs [word lines](words.md).
4. **The glosses**: [grammar tables](gloss.md) first (they carry most of a text's words), then [extra grammar
   words](grammar.md), [closed classes](forms.md) where the measure asks for them, and [the pair's row](pairs.md) once the glossing has been
   measured. [Names of grammar](names.md) serve the language as the one a learner reads *in*.
5. **More sources**: [its own Wiktionary](ownwiki.md), [online dictionaries](onlinedicts.md), [collections of
   translated sentences](collections.md), [pinned models](pins.md), [speech models](speechmodels.md), [the written database](written.md).

6. **What is still in the code**: go through [this checklist](in-code.md) for the glossing and the Words door.

Then run the checks below, and look at one book, one video, the Dictionary door and the Words door in the language.

## The rule for changing what a language says

A file that changes a gloss or an answer is **measured before it ships**. The bar of a0.8.7:

- the new rule stands behind a switch, and the same text is answered with it off and on;
- the text is one the rule was **not** built on. A sample you have looked into for faults is no longer a test: take a fresh one;
- readers who do not know which answer is which judge every changed line. The rule ships when it is **better at least twice as often
  as it is worse**, and the number of *wrong* lines does not rise;
- what was measured, on what, and where the work stopped is written where the next person will look: in the file's own note
  (the keys that begin with `_`) and in part 3 of the kind's page.

One release can so take up one language alone: its files, its row in the pages, its measure. Nobody else's change.

## Words compiled for the glosses

The glossing compiles each word once from the dictionaries, by the rules in these files, and keeps it in `lexicon/`. When one of the
files marked `compiled` in `kinds.json` changes, the words of that language are compiled again (`lib/langstamp.py`); a test holds
the mark and the program together, so a new kind must say which it is.

- **What counts is the data.** A key that begins with `_`, a comment line, the order of the keys: changing them changes nothing. In
  the conventions only the *Never gloss* list counts; in `letters.json` and `languages.json` only the language's own part.
- **When.** At the next start of Parseh: the program keeps the files in memory while it runs.
- **What it costs.** Each word is compiled again the next time a text asks for it, never all at once. For Persian into English, 250 different
  words, about a page's, took 7 seconds (2026-12-26, one computer, all the dictionaries installed); the second time, nothing.
- **What else happens.** A text glossed before keeps its glosses, and its page offers *Gloss again*. Nothing a person wrote, chose or
  corrected is touched, and what a language model wrote is kept.

## The checks

- `python3 tests/smart/run.py languages-docs`: every file of language data has a kind and a page, every key of a file is
  explained, and every table is what is on disk. A new file without a page fails here.
- `python3 tests/smart/run.py --journeys glosses-programs`: a made-up language is read from each file with no code changed.
- `python3 tools/langdata/tables.py` writes the tables again after a file was added.
- `python3 lib/newlang.py --check`: every language's row and needed files are in order, and no data file has a fault (one that is no JSON, a row that cannot be used).
- the kind's own tests, named on its page.

## Adding a new kind

Give it an entry in `docs/language-data/kinds.json` (its files, its readers, whether a file alone is enough, what a
language without it gets, and in `compiled` those of its files a word of the glosses is compiled from, or `[]`), write its page with the six parts, add a probe for it in
`tests/smart/journey/glosses_programs/language_made_up.py` (the answer with no file, the answer with a made-up one), and run
`tools/langdata/tables.py`. Read the file by the language's code (`"%s.<kind>.json" % code`), answer
"nothing" where it is not there, and keep no list of languages in the code.

## Not covered here

- What a person's computer fetches (dictionaries, models, sentences) is not in the repository. Its addresses and pins are:
  [the row](registry.md), [pins](pins.md), [collections](collections.md).
- Small tables that still stand in the Python code, keyed by language: [Language data still in the code](in-code.md) lists them
  all.
- The guide's pages for each language (`html-guide/markdown/dialect/languages/`) and the test fixtures
  (`tests/fixtures/`) are described in [Adding a language](../languages.md).

## What is still written in the code for one language

The rule is that a language's differences are data. It is not kept everywhere. On 2026-12-26 the Python code compared a language with
one named language, or with a few (`code == "fa"`), in about 600 places, most of them in the glossing engine and the Words door. Some are the grammar of
one language and would gain nothing as a file; the others are what a new language does not get by files alone. Nobody has sorted them.

| module | places |
|---|---|
| `lib/glossforms.py` | 122 |
| `lib/glossunits.py` | 84 |
| `lib/glossing.py` | 65 |
| `lib/wordpack.py` | 36 |
| `lib/glosssound.py` | 35 |
| `lib/wordgen.py` | 33 |
| `lib/glossphrase.py` | 28 |
| `lib/glosslexicon.py` | 23 |
| `lib/glossorder.py` | 12 |
| `lib/glossendings.py` | 11 |
| `lib/wordnames.py` | 10 |
| `lib/wordsound.py` | 9 |
| `lib/glosscorpus.py` | 7 |
| `lib/getdict.py` | 5 |
| `lib/glossagree.py` | 5 |
| `lib/glossgrammar.py` | 5 |
| `lib/wavealign_lab.py` | 5 |
| `lib/wordbridge.py` | 5 |
| `lib/wordspage.py` | 5 |
| 56 other modules, under 5 each | 96 |

`python3 tools/langdata/tables.py --branches` counts them again. No test holds this table: it is the state of that day.
