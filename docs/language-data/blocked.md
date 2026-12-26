# Sentences never used

The Words door teaches words with example sentences from public collections, which many people wrote and nobody checked as a whole. A few are
vulgar, false, broken, or not in the language at all. This file names the ones that must never be shown. A learner sees nothing of it: another
sentence stands in the exercise. For instance, the Persian «بخش کوچکی در شهر نپال قرار دارد.» («a small part is in the city of
Nepal») is on it: Nepal is not a city.

## 1. What it is, and who reads it

`lib/wordpack.py` reads it when a pack is built. `blocked_sentences` gives the sentences of the language being learned, each folded by
`blocked_key`: capitals and full-width letters made plain, runs of spaces made one. `choose` takes them out **before** it ranks the candidates, whatever
collection they come from. The build's report counts them as "blocked (lib/words-blocked.json)".

- Only the sentence in the language **learned** is compared. A row for Persian does nothing to a pack for learning English that uses the same
  pair the other way round.
- **A language without rows**, or an installation without the file, loses no sentence by name.
- **A variety** uses its language's rows; it has none of its own.
- **A change takes effect when a pack is built again.** Nothing marks an older pack as behind because this list changed. To make every installation say that
  its packs are old, the builder's rule number has to be raised (`PACK_RULES` in `lib/wordpack.py`).

It is not the learner's own list. A learner who presses *Bad sentence* hides that sentence for themselves; that is kept with their data
(`lib/wordstore.py`), not here.

## 2. The form, field by field

| key | what it is |
|---|---|
| `format` | 1; read by no code |
| `about` | a note, read by no code |
| `sentences` | the rows |

| field of a row | what the code does with it |
|---|---|
| `lang` | the language's code: the row counts only for it |
| `src` | the sentence, copied from the collection. Punctuation counts: a missing full stop makes it another sentence |

```json
{"lang": "ja", "src": "「京」という字は「kin」とも「tin」とも読める。"}
```

A row that is not an object is passed over. A file that cannot be read counts as empty, without a message.

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `words-blocked.json` | 2026-12-10, a0.8.3 (722921cf) | the exercises that readers marked in an evaluation of the packs of a0.8.2 | AI readers; each marked sentence judged once more by one or two others: block it, keep it for higher levels, or leave it | 36 sentences: those judged "block". It was never a search through the collections |

**What was read.** In the exercises a learner would meet, 3 of 1,988 were found to be of this sort. In a sample drawn to look for bad sentences,
103 exercises were marked. The second judgement settled 49 of them as to be blocked: 36 different sentences.

**The reasons**: sexual, violent or vulgar; a false statement; not a sentence; text in another language.

**Per language**: English 6, German 4, Spanish 4, Turkish 4, Arabic 3, French 3, Japanese 3, Catalan 2, Hindi 2, Italian 2, Chinese 2, Persian 1.

**Whether it worked.** The same sample was drawn again from the packs of a0.8.3. The blocked sentences stood under 87 of its exercises before, and under none after.

The reason for each sentence is not in the file. The readers' notes are not in the repository.

## 4. Making one for a new language

There is no list to make in advance. An empty one is right until somebody has read sentences.

1. Build a pack for the language and read its exercises.
2. For a sentence nobody should be shown, add a row: `lang` and the sentence copied exactly.
3. Ask first whether it is only hard, sad or coarse for a beginner. Those are kept away from beginners by other rules ([Words](../words.md), "The block list" and what
   follows it), and do not belong here.
4. Raise the number of rows in `tests/test_words_fixes_build.py` (`BlockList`, `test_the_repos_list`).
5. Build the pack again.

Run `python3 -m unittest tests.test_words_fixes_build`. The build's report must count the sentence as blocked, and the word's exercises must show another one.

All languages work alike: the whole sentence is compared, so spaces, endings and direction do not matter. In Persian and Arabic look at the letters:
`blocked_key` does not make the two forms of *k* and *y* one, so copy the sentence from the collection and do not type it.

## 5. Enlarging one language's file

Read. A fresh draw of a hundred exercises shows more than a search for bad words, because the worst sentences are often made of good words. When you find one, look
in the corpus for its near copies: they have other names or another full stop, and each needs its own row.

Do not add a sentence because a word in it is vulgar and the word is being taught. Do not add a type of sentence: the file knows only exact texts, and a type needs a rule in
the builder.

No blind comparison is asked, since a row only takes a sentence away. Check that the word it stood under still has three sentences: with few, the row can cost the word an exercise.

### What is left, language by language

- **English**: a later check met three more sentences with an insult, all under one word. Mend: read them and add three rows.
- **Every language**: the readers' other decision, "for higher levels only", is not carried out by this list.
- **Every language**: only a sample was read. How many sentences of this sort the collections still hold is not recorded.
- **Arabic's varieties**: no sentence of theirs was read.

## 6. Which languages have it

Every language Parseh ships has at least one row. The numbers say how many bad sentences were met in a sample, not how clean a language's
sentences are: a language with one row was not found better than one with six.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | 1 sentence |
| Arabic | `ar` | 3 sentences |
| Italian | `it` | 2 sentences |
| Japanese | `ja` | 3 sentences |
| French | `fr` | 3 sentences |
| German | `de` | 4 sentences |
| Turkish | `tr` | 4 sentences |
| English | `en` | 6 sentences |
| Hindi | `hi` | 2 sentences |
| Spanish | `es` | 4 sentences |
| Chinese | `zh` | 2 sentences |
| Catalan | `ca` | 2 sentences |

Without one: none.
<!-- languages:end -->
