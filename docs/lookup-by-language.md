# The dictionary lookup, language by language

**The choice.** Two lookups read a language's own dictionaries (`lib/owndict.py`):

- **The established one** is owndict's own reader. It finds the word as written, its fold, its redirect, and its form rows.
- **The new one** is `lib/resolve.py`. It also finds spelling variants, the bilingual dictionary's form rows, the analyzer's lemma, and the affix rules' peel, which is its one guess.

Every language is on the established one by default in a0.8.7. A person may choose the new one per language:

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
5. **The read.**
   - `python3 tools/lookup/sample.py <code> <seed>` draws 60 of the forms whose entries change, each with one entry the new lookup adds.
   - Use a seed never used before. The record lists the seeds used: 1225 (read 1) and 1226 (read 2) so far.
   - One blind reader (Opus 5.5, low effort) is given the items, and only these instructions: is this entry the dictionary entry of the word this form is? The content word, not its clitic. Never a homograph's entry, nor a name for a common word.
   - Check every "wrong" yourself, and count reader errors both ways.
6. **The bar.** Under 1 in 20 wrong (at most 2 of 60), with nothing lost:
   - set `"new_lookup": true` in the language's row of `lib/languages.json`;
   - write the read into the record, with its seed, date, commit and counts.
   - `tests/test_lookup_by_language.py` refuses a row switched on without both.
7. **The record.** Whatever the outcome, update the record: the measure, the mends, the causes still open, and what to do next.

## What a record holds

- `default`: "on" or "off", as the language's row says.
- `measures`: only the measures made, each with its set, date and commit.
  - **Reach:** forms changed, share of occurrences, gained, lost, other.
  - **Read:** seed, items, wrong, right, unsure, whether it passes, when it was made, and how the verdicts were checked.
- `mends`: each commit since, and what it changed on the 2,000 forms.
- `open`: the causes still open, one example each.
- `next`: what the next release for this language does.

The numbers in a0.8.7's records: the reach at `935c4be4`, and the second read (seed 1226), made **before the mends of 2026-12-25**. The mends since were counted on the 2,000 forms. They were not read again: no read was made after them.
