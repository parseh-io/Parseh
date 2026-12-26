# Letters and spelling variants

The same word is often written in more than one way: with an Arabic *ي* where Persian writes *ی*, without its accent, in simplified or
traditional characters. This table says which letters are the same, and which other spellings are worth a try. A learner who
types the Hindi हिन्दी finds the entry हिंदी, and is told that it is the same nasal written otherwise.

## 1. What it is, and who reads it

One file for all languages, `lib/letters.json`, with a block for each language. Only `lib/letters.py` opens it, in `_block`. Others
ask one of its three functions:

| function | what it gives | who asks |
|---|---|---|
| `fold` | the word in the language's own letters. It never guesses | `lib/resolve.py`, before any other step |
| `variants` | other spellings to try, each with the reason a page shows | `lib/resolve.py`, `lib/dictdoor.py`, and `lib/glossunits.py` for the other Chinese script |
| `accented_forms` | an inflected form typed without its accents | `lib/resolve.py`, last of all |

`lib/resolve.py` is the new lookup. A language still on the established one meets the table only at the Dictionary door
([which language has which](../lookup-by-language.md)).

**A language with no block** keeps its words as they are, and no other spelling is tried. **A variety** (`ar.egy`) uses its language's
block unless it has one of its own; then only its own is read, and nothing is added from the language's.

**When a change is seen**: at the next start. No dictionary or practice pack is built from this file. The words already compiled for the glosses are compiled again as they are next asked for ([what that costs](README.md#words-compiled-for-the-glosses)).

Three things about letters are kept elsewhere: the vowel marks that come off (`strip` in [the language's row](registry.md)), the marks a
text may carry (`text_marks` in [the lookup rules](lookup.md)), and the characters of the two Chinese scripts
([their own page](chinese-scripts.md)).

## 2. The form, field by field

Besides the languages' blocks the file has three keys: `_comment`, a note no code reads; `v`, the form's number, 1, which no code reads
either; and `classes`, named groups of letters that a row may ask for (the five groups of Hindi stops).

A block has any of these:

| key | what it is |
|---|---|
| `same` | one letter → the letter it stands for. Applied also to words that are shown, so put here only letters that are **never** right in the language |
| `drop` | characters taken out (the stroke that stretches an Arabic word) |
| `variants` | other spellings to try, in this order. Never shown as the word |
| `provider` | the name, or the names in order, of a part of the program that finds spellings by itself |
| `umlaut_after` | the letters after which the language writes *ü* (Spanish `g`, Catalan `gq`): elsewhere no *ü* is offered |
| `accent_forms` | `true`: inflected forms are looked for without their accents, headwords are not (French) |
| `plain` | a letter → the plain one people type for it (Turkish ı → i, ş → s). Used for inflected forms only |

A row of `variants`: `from`, `to`, `why` (shown), and if needed `both` (also from `to` to `from`), `before` (a name from `classes`: the next letter must be
in it), `at` (`"end"`: only at the end of the word). A row changes one place in the word at a time. All together, a word gets 40 spellings
at most; the rest are cut without a word.

The names `provider` may hold:

- `accents`: the language's headwords that differ only by accents. Only for a word of four letters or more, in small letters, that no installed
  dictionary holds as written. An accent that was written is meant, so none is taken off.
- `bilingual_forms`: the pairs of traditional and simplified spellings the Chinese dictionary lists.
- `unihan`: the same character by character, from Unicode's table.

From `letters.json`, one row of German and two whole blocks:

```json
{"de": {"variants": [{"from": "ß", "to": "ss", "both": true, "why": "ß written ss"}]},
 "es": {"provider": "accents", "umlaut_after": "g"},
 "fr": {"accent_forms": true}}
```

## 3. How each file was made, and where it stopped

| file | first | made from | evidence | stopped at |
|---|---|---|---|---|
| `letters.json` | 2026-12-25 (ffa27c49), during a0.8.7 | the spellings that made a lookup miss, on 2,000 running forms of each language | below | 2026-12-26 (8eeb6234): ten languages |

It was written by AI agents working for the owner. Each part is a commit.

| part | when | evidence |
|---|---|---|
| the rows of Persian, Arabic, Hindi, Turkish and German; the pairs of the Chinese dictionary | ffa27c49, 2026-12-25 | the tests; a count of the forms gained is not recorded |
| `accents` for Spanish, Italian, Catalan | 37f67b43, 2026-12-25 | forms it reached in real sentences, read blind: Spanish 2 of 59 wrong, Italian 0 of 2, Catalan 0 of 14 |
| the same for French, left out | 37f67b43 | 2 of 22 wrong: foreign words in French text |
| `unihan` for Chinese | 9be90302, 2026-12-25 | 2,000 Chinese forms: 67.5 → 69.0 % of the distinct forms and 84.7 → 86.1 % of the running text found in the dictionary of the language itself, without the analyzer |
| `accent_forms`, `plain` | 8eeb6234, 2026-12-26 | on the 2,000 forms Catalan gains three; French, Turkish, Spanish and Italian do not move; nothing is lost |

French headwords stay out, so *numero* finds nothing, while *problemes* finds *problème*. In Hindi the letters ड़ and ढ़ were kept out of the rows on
purpose. Why the forty spellings are forty is recorded only as a guard that none of the 2,000 forms comes near.

## 4. Making one for a new language

1. Ask how people really write the language: on a phone, on an old keyboard, in another country's spelling. Write down each pair of
   spellings.
2. Sort the pairs. A letter that is never right in the language goes in `same`. Everything else goes in `variants`: when two words
   may differ only by that letter, it is never `same`.
3. Add a block under the language's code in `lib/letters.json`. For the smallest block that works, one letter is enough:
   `"xx": {"same": {"ż": "z"}}`.
4. Give each row a `why` that makes sense to a learner: the page shows it.
5. For a language in Latin letters with accents, try `"provider": "accents"`. It knows the vowels a, e, i, o, u and y with the grave, acute,
   circumflex and two dots. Other letters (ã, ő, ł) need a row each.
6. Run `python3 -m unittest tests.test_letters tests.test_letters_accents tests.test_resolve`, and add your pairs to `tests/test_letters.py`.
   `tests/test_letters_accents.py` names the languages that have the accents: add yours.
7. Restart, open the Dictionary and type both spellings of a word.

**What other kinds of language need.** *Two scripts for one language* (Serbian, Chinese): if each letter has one partner, rows are enough; if one has
several, a new `provider` in the code. *Vowel marks*: not here, in `strip`. *Capitals*: not here; the lookup folds them itself. *Tones written as accents*: they
make other words, so think of `variants`, never of `same`.

## 5. Enlarging one language's file

**What is missing.** Draw the language's 2,000 forms with `tools/lookup/draw.py`, take those that find nothing, and look for the ones a reader would
know at once in another spelling. One spelling that fails is not a reason for a row; a habit is.

**The bar.** A row is a guess about what the writer meant, so:

- count how many of the 2,000 forms gain an answer, and that none loses one (`tools/lookup/lost.py`);
- have about 60 of the new answers read blind; at most one in twenty may be wrong, on text you did not write the row from;
- a `same` row changes what is shown. Compare a few glossed sentences before and after: only that letter may have changed.

### What is left, language by language

- **Persian**: compounds typed without the joiner (هیچگونه for هیچ‌گونه). A row cannot say it; the dictionary would have to be indexed both ways.
- **Arabic**: a row can land on another word: without vowels a word already meets several entries. Not measured.
- **Italian**, **Catalan**: nothing noted.
- **French**: headwords typed without accents (*numero*, *noel*), if foreign words can be told apart first.
- **German**: nothing noted.
- **Turkish**: headwords typed with plain letters. Only inflected forms are looked for so today.
- **Hindi**: with the dot taken off, a word may meet another word's entry.
- **Spanish**: two of 59 landings were wrong; which kind is not recorded.
- **Chinese**: a character with several partners is a guess (既 gave 旡). A change was prepared and never measured.
- **Japanese**: no block, and whether one was considered is not recorded. Old and new forms of a character (國, 国) would be a place to begin.
- **English**: no block; British and American spellings are entries of their own in its dictionary.

## 6. Which languages have it

A language marked — has no block: its words are looked up in the letters they were typed in.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | its block |
| Arabic | `ar` | its block |
| Italian | `it` | its block |
| Japanese | `ja` | — |
| French | `fr` | its block |
| German | `de` | its block |
| Turkish | `tr` | its block |
| English | `en` | — |
| Hindi | `hi` | its block |
| Spanish | `es` | its block |
| Chinese | `zh` | its block |
| Catalan | `ca` | its block |

Without one: `ja`, `en`.
<!-- languages:end -->
