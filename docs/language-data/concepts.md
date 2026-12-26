# The first meanings of a practice pack

The Words door teaches a language in levels, by how common a word is. A corpus can miss a word every beginner needs: *to swim*,
*wide*. This list of 207 everyday meanings is held against levels 1 and 2 when a pack is built, and what is missing is added or moved up.

There is one list, in English, for **all** languages. English is the language of the meanings, not of the learner.

## 1. What it is, and who reads it

`lib/wordpack.py` reads it while it builds a pack: `core_moves` moves a meaning's word up to level 2 when it sits deeper,
and `core_check` looks for each meaning in levels 1 and 2 and adds the word from the dictionary where no sentence has it.
The outcome is kept in the pack and shown on the pair's page under "Where the levels come from". A pack already
built is unchanged until it is rebuilt. Without the file, both steps are left out and the pack is built all the same.

How the words are found, and what each outcome means, is in [the Words door's page](../words.md) under "Basic concepts".

A meaning is found through the word's English translations. A pack glossed in another language is checked through the
dictionaries' translation tables; a word no sentence has is then not added, because its English meaning would be shown to a
learner who does not read English.

## 2. The form, field by field

| key | what it is |
|---|---|
| `format` | 1; read by no code |
| `name`, `source`, `licence` | copied into the pack and shown with the outcome |
| `url`, `taken` | where the list was read and when; read by no code |
| `concepts` | the list. A row: `n` its number in the source, `concept` the meaning as the source names it (one that begins with "to " is looked for as a verb), `words` the English words that name it, the first the best |

From `en.concepts.json`:

```json
{"n": 2, "concept": "you (2sg)", "words": ["you", "thou"]}
```

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `en.concepts.json` | 2026-12-03, a0.8.0 (cdcd9d21) | the Swadesh list on Wiktionary (*Appendix:English Swadesh list*, the page of 24 September 2025), CC BY-SA 4.0 | the list as published; `words` names each meaning in the dictionary's words (who wrote them is not recorded) | at the list's own end: 207 meanings, none added, none left out |

**Why this list.** It is a list of meanings, small, and under the dictionary's own licence. A frequency list (the New General Service
List, 2,809 words) was looked at and not taken: how common a word is, the levels already know.

## 4. Making one for a new language

Nothing is to be made: a new language is held against this list from its first pack. What it needs is a dictionary whose entries
carry English meanings, or an English dictionary whose translation tables name the language.

To see it work, build a pack for the language in the Words door and open "Where the levels come from" on the pair's page: it says how
many of the 207 meanings have a word in levels 1 to 2 and names those that do not. The builder's test is
`python3 -m unittest tests.test_wordpack` (`CoreConcepts`).

## 5. Enlarging one language's file

The list grows for every language at once, so a meaning added here changes every pack built afterwards. Add one only where it is
taught to every beginner and every language has a word for it; put it at the end with a number after 207 and say its source in the file.
Build a pack for two unlike languages before and after, and read the list of words added to level 1: a wrong word there is
taught to every learner. No measure of this kind is recorded for the list as it is.

### What is left, language by language

- Nothing is recorded as open for the list. A meaning a language's pack does not cover is named on that pair's page.

## Not yet a file alone

The name of the file is written in `lib/wordpack.py`, in `core_check` and in `core_moves` (`en.concepts.json`), and the meanings are
matched through English. A second list, say one for a language with different first needs, would need those two lines to ask for the
language's own file first. Nobody has asked for one.

## 6. Which languages have it

The one file is named after English, the language its meanings are written in, and serves all twelve languages. The dashes below are
not gaps.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | — |
| Arabic | `ar` | — |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | — |
| English | `en` | `lib/lang/en.concepts.json` |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | — |
| Catalan | `ca` | — |

Without one: `fa`, `ar`, `it`, `ja`, `fr`, `de`, `tr`, `hi`, `es`, `zh`, `ca`.
<!-- languages:end -->
