# The dictionary lookup, language by language

**The choice.** Two lookups read a language's own dictionaries (`lib/owndict.py`):

- **The established one** is owndict's own reader. It finds the word as written, its fold, its redirect, and its form rows.
- **The new one** is `lib/resolve.py`. It also finds spelling variants, the bilingual dictionary's form rows, the analyzer's lemma, and the affix rules' peel, which is its one guess.

In a0.8.7, French, German and Italian are on the new one by default; every other language is on the established one. A person may choose either one per language:

- on a computer, in Settings → Reading help, on the language's card: "Dictionary lookup for ‹language›";
- on another device, in Settings → Languages.

The choice is an ordinary setting (`dict_lookup:<code>` in `lib/prefs.py`). It follows the person and syncs. `owndict.entries` reads it, so the definitions in the language's own dictionaries and the Dictionary door both follow it. Nothing is lost either way: a person can always go back.

**The default.** A language's default is its row in `lib/languages.json`: `"new_lookup": true` makes the new lookup that language's default. A language becomes on by default only by the rule under "The bar". Each later release takes up one language at a time, as the written database does (`docs/written-database.md`).

Everything a step needs is in the repository:

| what | where | shipped |
|---|---|---|
| the lookup | `lib/resolve.py`, `lib/owndict.py`, `lib/letters.py` with `lib/letters.json` | yes |
| the default per language | `lib/languages.json`, `"new_lookup"` | yes |
| the person's choice | `lib/prefs.py` (`dict_lookup:<code>`), Reading help (`lib/lookuppage.py`), the device's Settings (`lib/appsettings.js`) | yes |
| the record per language | `tools/lookup/state/<code>.record.json` | no |
| the tools | `tools/lookup/*.py` | no |
| the checks | `tests/test_resolve.py`, `tests/test_lookup_by_language.py`, `tests/lookup_choice.mjs` | no |

`tools/` and `tests/` are in git but never in a release. Work files go to `~/.cache/parseh-lookup/`, or to the folder `PARSEH_LOOKUP_WORK` names (`tools/lookup/common.py` lists the other folders).

## How the new lookup finds a word

`resolve.find(code, form)` tries these steps, shallowest first, in every dictionary of the language:

- **0, as written.** The form, through the language's fold, and a page's redirect. A form written without capitals prefers its lowercase twin (`c'est` → `est`, never `EST`).
- **1, variant.** `letters.variants`: the other spellings `lib/letters.json` gives, each with its why.
- **2, form row.** The source's own form table, then the bilingual dictionary's form row, whose headword keeps its part of speech.
- **3, analyzer.** The installed analyzer's lemma:
  - only where it reads the form as one token;
  - the entry written exactly as the lemma first;
  - a content word before its clitics;
  - the analyzer's part of speech first among homographs.
- **4, peel.** The affix rules of `lib/lang/<code>.lookup.json`. This is the one guess. It is tried only where no dictionary of the language holds the form at depths 0–2, except for rules the data marks "safe".

**In its sentence.** Where the caller has the word's sentence (the glossing's Token for the word, `resolve.in_sentence`), step 3 takes the sentence's reading of the word in place of the analyzer's reading of the bare word, through the same rules. A word its sentence reads as a name of its own answers only as written (depth 0), never through a form row, a lemma or a peel. Without a sentence (the Dictionary door), the bare word is read.

Each answer says how it was found (`how`). Every language uses the one mechanism: its differences are data (`lib/letters.json`, `lib/lang/<code>.lookup.json`, `lib/lang/<code>.ownwiki.json`), never a list of the words that failed.

## How one language is taken up alone

One release, one language. The steps:

1. **Its record.** Read `tools/lookup/state/<code>.record.json`: its open causes, each with one example.
2. **Mend one cause at a time.**
   - Write a failing test first (`tests/test_resolve.py`), then the change.
   - The change is general: a rule of the mechanism, or a row of the language's data.
   - Commit each mend on its own, with its count.
3. **Its 2,000 forms.**
   - `python3 tools/lookup/draw.py <code>` draws the forms (seed 2412, by frequency, from the Words door's pair database).
   - Keep the same draw from release to release: a new draw is a new set, and the record says so.
4. **The live diff.**
   - `python3 tools/lookup/diff.py <code>` asks both lookups for every form.
   - `python3 tools/lookup/tally.py <code>` counts what changes.
   - **Lost** must be 0: no form that the established lookup answers may go unanswered.
   - Say which dictionaries were installed (shipped or rebuilt) and whether the analyzer was. The engine must be right on the shipped builds.
5. **The read: four answers a word.** A word is looked up in two places, and the read measures both.
   - **The reader's path.** The reader and the player gloss the whole sentence: the analyzer reads it, and the glossing chooses each word's lemma there. The definitions in the language's own dictionaries are then that lemma's entries, as written. One place still asks for the word itself, `glossunits._own_whole`, for a word the bilingual dictionary lacks. It passes the word's Token from the sentence's analysis (`owndict.entries(..., token=)`, `resolve.in_sentence`), so the new lookup reads the word as its sentence does. `glossagree._own_entries` has no sentence (it looks up an equivalent in the learner's language), so it stays bare.
   - **The Dictionary door's path.** The word is typed alone, with no sentence: the bare word.
   - `python3 tools/lookup/fourway.py <code> <seed> --skip <earlier read> ... --db <pair database> [--side src|dst]` draws sentences of prose at random from the Words door's pair database (translated books and news, never speech, never the owner's books or videos) and one word at random in each. It glosses each sentence with the engine. Each word gets four answers: on the reader's path and on the door's, under the established lookup and under the new. It also counts how often `_own_whole` was asked on all those sentences.
   - The reader's answer is a stand-in: the entry the word's unit names where it is the language's own, else, among the lemma's own entries as written, the first with the part of speech the sentence gives the word. The page itself weighs more than that.
   - Two blind readers judge the NEW answer in each path, absolutely: **right**, **usable**, **wrong**, **none-rightly** (nothing, and rightly so: a name, a foreign word) or **none-but-an-entry-exists**. Where the two lookups answer differently, the pair is shown shuffled: which serves a learner better, or the same. Better or worse counts only where both readers agree.
   - The older `tools/lookup/sentences.py` reads only the entries the new lookup ADDS, on the door's path; `tools/lookup/sample.py` draws from the 2,000 forms, without sentences.
   - `python3 tools/lookup/sentences.py <code> <seed> --skip <earlier read> ...` draws sentences of prose at random from the Words door's pair database: translated books and news, never speech, never the owner's books or videos. In each sentence it takes the words whose entries the new lookup changes. It draws one of them, and one entry the new lookup adds for it, with its first senses: 60 items, one per form.
   - `--skip` takes every earlier read's items. A read's items are development once diagnosed, so a form already read is never drawn again.
   - The older `tools/lookup/sample.py <code> <seed>` draws from the 2,000 forms, without sentences.
   - Use a seed never used before. The record lists the seeds used.
   - **Two** blind readers (Opus 5.5, low effort), each given only the items file. Neither sees how an entry was found. Each judges every item: **right** (the word's lemma, with the meaning used here), **usable** (its lemma, the meaning missing or blurred, or a close relative) or **wrong** (another word: a homograph, a name, a clitic).
   - **Strict:** an item is wrong if either reader says so. **Points:** right 1, usable ½, wrong 0, per reader.
6. **The bar (the rule of 2026-12-25).** With nothing lost on the 2,000 forms, a row turns on where, in EACH path:
   - the new lookup's strict wrong does not rise against the established one's, and
   - among the answers that differ, better is at least twice worse. A path where nothing differs passes.
   Then:
   - set `"new_lookup": true` in the language's row of `lib/languages.json`;
   - write the read into the record, with its seed, date, commit and counts per path.
   - The absolute count decides only the word the page uses: under 3 strict wrong of 60 in both paths is **complete**; otherwise **the default, with open causes**, the causes in the record.
   - `tests/test_lookup_by_language.py` refuses a row switched on without a passing four-way read and a reach with nothing lost, and a row on whose latest read fails.
   - A language that fails stays off. In a0.8.7 it stops there: no further round.
7. **The record.** Whatever the outcome, update the record: the measure, the mends, the causes still open, and what to do next.

## What a record holds

- `default`: "on" or "off", as the language's row says.
- `measures`: only the measures made, each with its set, date and commit.
  - **Reach:** forms changed, share of occurrences, gained, lost, other.
  - **Read:** seed, items, wrong, right, unsure, whether it passes, when it was made, and how the verdicts were checked.
  - **Four-way read:** seed, items, and per path (`reader`, `door`): established and new strict wrong, the answers that differ, better / same / worse, whether the path passes; then whether the read passes, its word, how many of the 60 reach an own-language entry in the reader and how many are names there, and how often `_own_whole` was asked and answered.
- `mends`: each commit since, and what it changed on the 2,000 forms.
- `open`: the causes still open, one example each.
- `next`: what the next release for this language does.

The numbers in a0.8.7's records: the reach at `935c4be4`, and the second read (seed 1226), made **before the mends of 2026-12-25**. The mends since were counted on the 2,000 forms. They were not read again: no read was made after them.

Persian was the first language taken up this way (2026-12-25). Two reads in sentences: seed 1227, 8 strict wrong of 60, after the first mend; seed 1228, 13, after the second. French, Spanish, German, Italian, Turkish and Catalan followed the same day: seeds 1229 and 1230.

The four-way read of all seven (seed 1231, at `6200ae82`) decides a0.8.7:

| language | reader: est / new wrong, differ | door: est / new wrong, differ (better / same / worse) | row | word |
|---|---|---|---|---|
| French | 7 / 7, 0 | 12 / 12, 0 | on | the default, with open causes |
| German | 2 / 2, 0 | 4 / 3, 1 (1 / 0 / 0) | on | the default, with open causes |
| Italian | 4 / 4, 0 | 12 / 9, 4 (3 / 1 / 0) | on | the default, with open causes |
| Persian | 9 / 9, 0 | 9 / 14, 20 (15 / 0 / 5) | off | — |
| Spanish | 3 / 3, 0 | 6 / 7, 1 (0 / 0 / 1) | off | — |
| Turkish | 1 / 1, 0 | 1 / 3, 19 (16 / 0 / 3) | off | — |
| Catalan | 6 / 6, 0 | 12 / 13, 3 (2 / 0 / 1) | off | — |

On the reader's path the two lookups gave the same answer for all 420 words. The seeds used so far: 1225 to 1231.
