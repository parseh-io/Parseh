# Names of grammar in a gloss language

When Parseh takes a word apart it names each ending: Turkish *evlerimizden* is «ev-ler-imiz-den: plural + our + from».
These files hold those names in the language the learner **reads in**. For a Turkish reader the same plural is «çoğul».

The file is about the gloss language, not the text's: `tr.names.json` serves a Turkish speaker reading any language.

## 1. What it is, and who reads it

`lib/glossendings.py` reads it, in `_load_names`, when Parseh starts: it takes **every** file of `lib/lang/` that ends in
`.names.json`, so no list names the languages. A change is seen at the next start. The names are used wherever the glossing
names an ending (`glossendings.names`).

A gloss language with no file gets every name in English, and the answer says so (`names_in`: `en`). A key the file
does not hold keeps its English name; `glossendings.ENGLISH_KEPT` lists those per language.

English and Italian have no file: their tables are written in the module itself (`NAMES`). English's is the list of all
the keys; a key it does not know is dropped from a file.

## 2. The form, field by field

| key | what it is |
|---|---|
| `names` | the table: the English key of an ending → its name in this language. The keys are those of `glossendings.NAMES["en"]` (127 today) |
| `_comment`, `_source`, `_english_kept` | notes, read by no code: the method, where each name came from, and the keys left in English on purpose |

From `tr.names.json`:

```json
{"names": {"adverb": "zarf", "and": "ve", "future": "gelecek zaman", "with": "ile"},
 "_source": {"adverb": "en.db translation table (round 1)"}}
```

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `fa.names.json` | 2026-12-24, a0.8.7 (8b7d7734) | English Wiktionary's translation tables (71 names), the Persian Wiktionary (28), English Wiktionary's Persian entries (2) | AI readers in three rounds (below); the last judged the second's words by the dictionary's definition: 30 right, 1 wrong, 8 doubtful | 101 of 127 keys; the 26 others are in `_english_kept` |
| `tr.names.json` | 2026-12-24, a0.8.7 (8b7d7734) | the same tables (75), the Turkish Wiktionary (31), English Wiktionary's Turkish entries (7) | the same: 35 right, 0 wrong, 9 doubtful | 113 of 127 keys; the 14 others are in `_english_kept` |

**The rule.** A name is a word some dictionary has for that meaning, never one the model made up. It is the everyday word
where there is one («object», not «accusative»). The steps were:

1. For each key, a script listed the candidates: what the translation tables give for the English term, each looked up in the
   language's own dictionary.
2. A first reader chose among them, or said *doubt* or *none*. Only the plain choices were kept (Persian 71, Turkish 75).
3. A second reader proposed words for the open keys. A word was kept only where a dictionary has that spelling, a suffix only
   where the dictionary has it as a suffix.
4. A third reader judged those words by the dictionary's definition. The wrong and most of the doubtful ones were dropped
   (Persian *comparative*, *superlative*, *negative*; Turkish *imperfect*, *could*, *completed* and others); some Turkish suffixes
   that the strict check settled were kept.
5. A key with nothing fit stayed English. That is where the files stop: at the keys no dictionary answered to a reader's yes.

Persian names are written without vowel marks, and its possessive endings with a joining line (ـش).

Not recorded: a reading of the finished tables by a native speaker; a comparison of glosses with these names against glosses with
English names. The script that listed the candidates is not in the repository.

## 4. Making one for a new language

1. Print the keys and their English names:
   `python3 -c "import sys; sys.path.insert(0, 'lib'); import glossendings as g; print(g.NAMES['en'])"`.
2. For each, find the everyday word of the language in a dictionary: the translation table of the English entry (needs the English
   dictionary fetched in Settings) or the language's own dictionary. Where an ending corresponds to an ending, the ending
   is a good name (Turkish «-den» for *from*).
3. Leave out what you do not find. Write its key in `_english_kept`, and where each name came from in `_source`.
4. Save `lib/lang/<code>.names.json` and start Parseh again.

It works when `python3 -m unittest tests.test_glossunits` passes, and a gloss written into the language shows the endings'
names in it: take a Turkish or Persian book whose gloss language is yours, write a gloss with Parseh's own glossing and look at the
vocabulary line of an inflected word.

## 5. Enlarging one language's file

What is missing is printed by the program: `glossendings.ENGLISH_KEPT["fa"]`. A new ending named in the engine adds a key to
English's table, so every file falls one behind; the same list shows it.

These names change what a line says, not which meaning is chosen, so no blind comparison was made for them. A
native reader's yes on the whole table is the measure that is still missing.

### What is left, language by language

- **Persian**: 26 names in English, among them *comparative*, *superlative*, *negative*, *of*, *the*. For the first two the only words found
  were the bare endings («تر», «ترین»), which the third reader did not pass.
- **Turkish**: 14 names in English, mostly the past tenses built in two steps (*past habitual*, *past progressive*, *pluperfect*).
- **Italian**: its names were written with the module. A reader of Persian glosses in Italian faulted other things and not the
  names; the table itself was not read as a table.
- **Every other gloss language**: no file. None is planned.

## 6. Which languages have it

English and Italian have their names in the module, so the table shows a dash for them though nothing is missing. For the
others a dash means that the endings are named in English.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.names.json` |
| Arabic | `ar` | — |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | `lib/lang/tr.names.json` |
| English | `en` | — |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | — |
| Catalan | `ca` | — |

Without one: `ar`, `it`, `ja`, `fr`, `de`, `en`, `hi`, `es`, `zh`, `ca`.
<!-- languages:end -->
