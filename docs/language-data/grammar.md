# Extra grammar words

A list, per language, of words that belong to the grammar and not to the vocabulary: articles, pronouns, prepositions,
conjunctions, particles, auxiliaries. The glosser needs to know them so that it does not treat them as words of
meaning. When it looks for the names of a book, for instance, it compares the words of the text with the capitalised words
of the translation, by sound. Arabic هل only marks a question, but it sounds like *Hal*. It is in the list, so it is never
offered to the learner as a character's name.

The file says only **that** a word is grammar. **What** it means in English, and when, is another file,
[`<code>.gloss.json`](gloss.md). Most grammar words belong in both; the table at the top of that page says which to use.

## 1. What it is, and who reads it

`lib/glossunits.py`, `grammar_words`, opens `lib/lang/<code>.grammar.json` and joins it to three other lists. For each
word the first list that names it gives its class:

1. `function_words` of `lib/lang/<code>.chunk.json` ([chunk.md](chunk.md));
2. this file;
3. the `grammar` table of the look-up rules, for Japanese and Chinese ([lookup.md](lookup.md)): its class wins over both;
4. the "Never gloss" list of `docs/lang/<code>.md` ([conventions.md](conventions.md)): it adds words without a class.

`grammar_words(code, files=False)` leaves this file out. That matters, because **the main use of the file is switched
off**: `glossunits.GRAMMAR_FILE_KINDS` is `False`, so a word named here alone does not become a unit of kind "grammar",
and its class does not choose among a dictionary's readings.

Who does read it today:

- `lib/glossunits.py`: the rule that the grammar word inside an entry of several words must stand as the entry writes it
  (`_grammar_as_written`); and `book_names`, which finds the names of a book.
- `lib/glossing.py`: `_content_folds`, `_frequent_names` and `_grammar_folds`: which words carry meaning, and which
  capitalised words cannot be names.
- `lib/glossmodel.py`: `_names_of`, the same for the names given to the model; `_free`, with the list of the *gloss*
  language: words a gloss may add freely.
- `lib/glosslexicon.py`, `_compile`: a grammar word is not kept as a telling neighbour of a meaning.
- `lib/glossuses.py`, `_fit`, and `lib/pivotrank.py`, `_grammar`: a grammar word is not a meaning's telling word.

Two never read it, on purpose. The chunker reads `function_words` only, so this file cannot move a cut. The rule that
refuses a dictionary's entry made only of grammar words uses `files=False`, so *ein paar*, *lo cual* or हर कोई are kept.

**A language without the file** has the other three lists. If it has none of them, only the analyzer's tags tell a
grammar word.

**A variety** has its language's words. `ar.egy` reads a file of its own name first, if there is one (none is there today), and
`ar.grammar.json` after it; the chunk file goes the same way. The join is the chunker's (`lib/chunker.py`, `variety_first`): where
both hold a word, the variety's class is the one kept. The Never gloss list is the language's.

**When a change takes effect.** After a restart: the joined list is kept in memory. The words already compiled for the glosses are compiled again as they are next asked for ([what that costs](README.md#words-compiled-for-the-glosses)).

## 2. The form, field by field

| key | what the code does with it |
|---|---|
| `grammar_words` | `{class: [words]}`. The one key that is read. A class whose value is not a list is skipped |

The keys that begin with an underscore are notes for people and are never read; so are classes that begin with one.

The words are compared folded as the look-up folds them (capitals and marks do not count), so one spelling is enough. A
word in two classes keeps the first. The classes, and what each is good for where the file is read for kinds:

| class | words | what the class changes |
|---|---|---|
| `ADP` | prepositions, postpositions, case particles | picks the dictionary's preposition reading |
| `DET` | articles, demonstratives, possessives | picks the determiner, article or pronoun reading |
| `PRON` | pronouns | picks the pronoun reading |
| `CONJ` | conjunctions | picks the conjunction reading |
| `PART` | particles | picks the particle reading |
| `NEG` | the negation | none of its own: the word is grammar |
| `AUX` | auxiliaries and their forms | picks the verb reading; the word may be the last of an entry of several words |

A real piece, from `zh.grammar.json`:

```json
{"grammar_words": {"PART": ["呢", "所", "的", "了", "地", "得", "着", "过", "吧", "吗"]}}
```

## 3. How each file was made, and where it stopped

All eight were made together for a0.8.7, on 2026-12-24 (commit 3bfe5dea), by an AI model working as the lane of the
glosser's units. No person has read them.

| file | words | the counts were struck / moved by the reader | stopped |
|---|---|---|---|
| `ar.grammar.json` | 91 | 1 / 12 | unchanged since; its switch is off |
| `ca.grammar.json` | 138 | 1 / 2 | the same |
| `de.grammar.json` | 200 | 6 / 2 | the same |
| `es.grammar.json` | 199 | 14 / 0 | the same |
| `fr.grammar.json` | 146 | 1 / 0 | the same |
| `hi.grammar.json` | 196 (two written twice) | 3 / 3 | the same |
| `ja.grammar.json` | 113 | 7 / 0 | the same |
| `zh.grammar.json` | 146 | 9 / 0 | the same |

**The source.** The tags of an analyzer over ordinary sentences: up to 3,000 example sentences of the language's
dictionary (Wiktionary's) and some prose texts; Catalan had 2,249 examples and no prose. The analyzers were UDPipe,
SudachiPy for Japanese and jieba for Chinese.

**The rule.** A word was kept in a class when it was met at least 4 times and at least 70% of its uses had that class's
tag, at most 60 words a class, the most frequent first. Classes that stand at 60, or close, may therefore be cut short.

**The reader.** An AI model that knows the language read each list, struck what is not grammar (Spanish *quality*, an
English noun) and moved what was in the wrong class (German *nicht*, particle to negation).

**Why it is a file of its own.** The lists were first written as `function_words` of the chunk files. There they changed
the cut of 35 to 63% of the sentences in the six spaced languages, and a reader preferred the old cuts 10 to 6, with
4 alike. So they were moved here, where the chunker does not look.

**Why the switch is off.** With it on, the units change in many sentences of 400 per language: fr 244, es 265, ca 302,
de 265, hi 327, ar 133, ja 156, zh 182. How many are better is not recorded. It was to be decided by reading the 150
chunks of German and French with it on and off ([docs/glossing.md](../glossing.md)); that this was done is not recorded.
One loss was seen: Arabic وَمَا أَدْرَاكَ, an expression no longer taken whole.

## 4. Making one for a new language

1. **Ask first whether you need it.** A new language's grammar words belong in `function_words` of its chunk file
   ([chunk.md](chunk.md)): that serves the cut *and* everything on this page. Write this file only for words that should
   count as grammar but that make the cut worse.
2. **Collect.** Tag a few thousand ordinary sentences with the language's analyzer; keep the words nearly always tagged
   as one class. The counting tool of a0.8.7 is not in the repository; the rule above is all it did. With no analyzer,
   take the closed classes from a grammar.
3. **Write** `{"_comment": "who, when, from what", "grammar_words": {"ADP": […], "PRON": […]}}`. Put in the inflected forms:
   nothing here inflects. Leave out numerals, interjections and ordinary adverbs.
4. **Have it read** by somebody who knows the language: strike and move.
5. **Test.** `python3 -m unittest tests.test_glossunits`. The class `FunctionWords` names its languages by hand: add
   yours. It also checks that the chunker does not see the file.
6. **Look at it.** Restart Parseh, open a book in the language that has a translation, gloss a chapter, and see that no
   grammar word is glossed as a name.

*Another type of language.* **No spaces:** list the pieces the segmenter cuts; first see whether the look-up's `grammar`
table already holds them. **Endings in place of small words** (Turkish): the list is short; endings are not words and do
not go in. **Clitics written on the next word** (Arabic و, ب): list the word without them, and the few common joined forms.
**Right to left:** nothing differs.

## 5. Enlarging one language's file

**What is missing** shows as a grammar word among a book's names, or as an entry of several words taken where one of its
grammar words is in another form. Compare the file with the language's rows in [`gloss.json`](gloss.md) too.

**What to measure.** Gloss text the list was not built on, with the old file and the new. Give only the chunks that differ
to two readers who do not know which is which. Better must be at least twice worse, and wrong must not rise. The same
bar holds for turning `GRAMMAR_FILE_KINDS` on; the switch is one for all languages, so it needs either all eight to pass
or a switch per language. Watch the entries of several words: they are what a longer list can lose.

**Tests:** `tests/test_glossunits.py` (`FunctionWords`, `GrammarFilesSwitch`) and `tests/test_glossing.py`.

### What is left, language by language

- **All eight:** the reading that decides the switch; then, as a later question, whether some of these words should steer
  the cut and move to the chunk file.
- **Arabic:** the varieties have the standard language's words since a0.8.7, and no list of their own. The joined forms are few (فلما, وهي, فهل): others may be missing. وَمَا أَدْرَاكَ, above.
- **Catalan:** counted on dictionary examples alone, with no prose.
- **German, Spanish:** German's PRON and Spanish's AUX stand at the cap of 60, so rarer forms were probably cut.
- **French:** the pieces after a hyphen (-ce, -toi, -moi) are listed; whether every one is met is not recorded.
- **Hindi:** two words are written twice; harmless.
- **Japanese, Chinese:** nothing recorded beyond the switch.

## 6. Which languages have it

Eight languages have the file. Persian, Turkish, Italian and English have none, and that is not a gap: their chunk files
already hold full `function_words` lists, which the eight others lack. The varieties of Arabic have no file
of their own and use `ar.grammar.json`.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | — |
| Arabic | `ar` | `lib/lang/ar.grammar.json` |
| Italian | `it` | — |
| Japanese | `ja` | `lib/lang/ja.grammar.json` |
| French | `fr` | `lib/lang/fr.grammar.json` |
| German | `de` | `lib/lang/de.grammar.json` |
| Turkish | `tr` | — |
| English | `en` | — |
| Hindi | `hi` | `lib/lang/hi.grammar.json` |
| Spanish | `es` | `lib/lang/es.grammar.json` |
| Chinese | `zh` | `lib/lang/zh.grammar.json` |
| Catalan | `ca` | `lib/lang/ca.grammar.json` |

Without one: `fa`, `it`, `tr`, `en`.
<!-- languages:end -->
