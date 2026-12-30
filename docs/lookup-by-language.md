# The dictionary lookup, language by language

**The choice.** Two lookups read a language's own dictionaries (`lib/owndict.py`):

- **The established one** is owndict's own reader. It finds the word as written, its fold, its redirect, and its form rows.
- **The new one** is `lib/resolve.py`. It also finds spelling variants, the bilingual dictionary's form rows, the analyzer's lemma, and the affix rules' peel, which is its one guess.

In a0.8.7, French, Catalan, Italian and German are on the new one by default; Turkish is on it only where its analyzer is installed (its row says "with analyzer"); Spanish, Persian, Arabic, Hindi, Chinese and Japanese are on the established one. A person chooses one of THREE per language (the owner, 2026-12-26):

- on a computer, in Settings → Reading help, on the language's card: "Dictionary lookup for ‹language›";
- on another device, in Settings → Languages.

The choice is an ordinary setting (`dict_lookup:<code>` in `lib/prefs.py`): `"established"`, `"new"` or `"both"`. A value kept as `true` / `false` is read as new / established; no value is the language's row, "with analyzer" included (`resolve.default_lookup`). It follows the person and syncs. `owndict.entries` reads it through `resolve.new_lookup`, so the definitions in the language's own dictionaries and the Dictionary door both follow it. Nothing is lost either way: a person can always go back.

**What "both" takes where ONE reading is needed.** The glossing engine writing a gloss, the Words pack builder, a link's target: the language's default. `resolve.new_lookup(code)` under "both" answers as with no choice made, so their output is byte for byte what the default gives (`tests/test_lookup_both.py`).

**Both lookups at hand, wherever a lookup answers** (`lib/lookupboth.py`, `lib/lookupboth.js`). Where an answer is SHOWN, `lookupboth.answer` is the one place that asks one lookup, the other or both: the answer as chosen, its `lookups` (the choice, the default, the lookup used and the other, their names, `has`), and `also`, the other lookup's answer or `"same": true`, where the choice is "both" or the page asked `{"lookup": "other"}`. The same means the same entries found, in the same order; how a lookup reached one is not a difference. The other lookup is asked by an override held by the request's own thread (`resolve._ASKED`), never by `resolve.reader`, so a gloss written meanwhile on another thread reads the choice as ever. `serve.py` `_lookup_answer` (a book's `__lookup`, the player's `/youtube/api/lookup`, the Words door's `/words/api/dict`) and the Dictionary door's `search` go through it. One drawing, `ParsehLookupBoth.add`, loaded by `lib/parseh.js` at view time, draws under each answer either the other's entries where they differ ("both") or the control "What the other lookup finds". A language with no `lib/lang/<code>.lookup.json` (English) has no new lookup: `has` is false and nothing is drawn. A book built before it has no call in its page script: `lib/lookupboth.js` attaches itself to that reader's panel (the cloud and the phone's sheet) from the answer the page keeps (`DICT.cache`), with no rebuild (`tests/smart/page/dictionary-both.mjs`, a reader built by a0.8.6's tex2html). Only its gloss-help "sources" block, whose answer it keeps nowhere, needs a rebuild.

**A word's meaning in a panel follows the choice** (the owner's ruling of 12-26). The meaning a book's or a video's panel, the app's sheet, the Words door's tap and the Vocabulary list show comes from the translation dictionary (`lookup.look_up`), which never asked owndict. Inside a page's answer (`lookupboth.panel()`, which `serve.py` `_lookup_answer` and `lib/wordspage.py` hold around it) `lookup._resolve` asks `resolve.panel_new`: where it says new, `_by_resolver` brings the word to its entries by `resolve.find` with this dictionary alone, in its order; otherwise the established reading runs untouched, byte for byte. Outside a page (the glossing engine, the Words builder) nothing changes, whatever is chosen. A row may hold its panels back with `"new_lookup_panel": false`: with no choice made, or "both", a panel then answers by the established one first while the Dictionary keeps the new one as default. In a0.8.7 the five complete rows (fr, ca, it, de, tr) hold their panels back: their single-word answers differed in 4–6 of 600–900 words of development text, too few to judge for the default. An answer that never read the choice (nothing went through owndict or the new lookup) carries `"reads": false`, and no control is drawn under it: it could only ever say "the same". The phone runs the same Python server, so it answers the same way (with no analyzer there).

**The default.** A language's default is its row in `lib/languages.json`: `"new_lookup": true` makes the new lookup that language's default. A language becomes on by default only by the rule under "The bar". Each later release takes up one language at a time, as the written database does (`docs/written-database.md`).

Everything a step needs is in the repository:

| what | where | shipped |
|---|---|---|
| the lookup | `lib/resolve.py`, `lib/owndict.py`, `lib/letters.py` with `lib/letters.json` | yes |
| the default per language | `lib/languages.json`, `"new_lookup"` | yes |
| the person's choice | `lib/prefs.py` (`dict_lookup:<code>`), Reading help (`lib/lookuppage.py`), the device's Settings (`lib/appsettings.js`) | yes |
| both lookups at hand | `lib/lookupboth.py`, `lib/lookupboth.js`, `lib/lookup.py` `_by_resolver` | yes |
| the record per language | `tools/lookup/state/<code>.record.json` | no |
| the tools | `tools/lookup/*.py` | no |
| the checks | `tests/test_resolve.py`, `tests/test_lookup_by_language.py`, `tests/smart/page/dictionary-both.mjs`, `tests/test_lookup_both.py`, `tests/lookup_both_pages.mjs` | no |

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

The steps that follow the peel, each only where nothing above answered in that dictionary, read what another source states: the compound the bilingual dictionary names (Italian mettila: a form of mettere, `bilingual_compound`), and the spoken pass of `lib/spoken.py` (Persian مگه: مگر, اینکه: این که, `spoken_step`, its guesses refused by data). A form is read in the language's own letters before any step (`lib/letters.json` "same": Persian ي is ی).

**The Dictionary door runs no look-up of its own** under the new lookup. Its temporary ways (variants, another dictionary's form rows, the analyzer's lemma, the bilingual look-up, the endings) are these steps, under their guards. `lib/dictdoor.py` runs them only for a language still on the established lookup.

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
   - **Lost** must be 0, counted by `python3 tools/lookup/lost.py <code>` at the Dictionary door (a word typed alone). A form is lost where the established lookup answers it and the new one answers nothing, OR leaves out a headword the established one gives (French suis: suivre). Every remaining loss is listed in the tool's file; one may stay only if it is named fair by its class (a reflexive's bare verb and the like: the class, never the word). The tool also counts, apart, a part of speech of a kept headword left out and a form row's grammar note left out ("a form of göz (ablative)"); both are 0 in a0.8.7.
   - Until 2026-12-25 the records' "lost" was the diff's: forms left with no answer only. It missed every headword taken from a form that still had one (fr 89, es 157, it 72, ca 42, de 45, tr 3 forms of 2,000). The reach keeps that count as `left_without_answer`.
   - Say which dictionaries were installed (shipped or rebuilt) and whether the analyzer was. The engine must be right on the shipped builds.
5. **The read: four answers a word.** A word is looked up in two places, and the read measures both.
   - **The reader's path.** The reader and the player gloss the whole sentence: the analyzer reads it, and the glossing chooses each word's lemma there. The definitions in the language's own dictionaries are then that lemma's entries, as written. One place still asks for the word itself, `glossunits._own_whole`, for a word the bilingual dictionary lacks. It passes the word's Token from the sentence's analysis (`owndict.entries(..., token=)`, `resolve.in_sentence`), so the new lookup reads the word as its sentence does. `glossagree._own_entries` has no sentence (it looks up an equivalent in the learner's language), so it stays bare.
   - **The Dictionary door's path.** The word is typed alone, with no sentence: the bare word. The door is reached only by typing and by a word of an entry's own example, which passes the bare word too. With no sentence, the analyzer's reading of the bare word is a guess: where it chooses among a form's entries it puts its reading first and removes nothing (`resolve.alone`, M6). Inside a sentence (`resolve.in_sentence`) it chooses.
   - `python3 tools/lookup/fourway.py <code> <seed> --skip <earlier read> ... --db <pair database> [--side src|dst]` draws sentences of prose at random from the Words door's pair database (translated books and news, never speech, never the owner's books or videos) and one word at random in each. It glosses each sentence with the engine. Each word gets four answers: on the reader's path and on the door's, under the established lookup and under the new. It also counts how often `_own_whole` was asked on all those sentences.
   - The reader's answer is the page's own: `glossing.read_sentence`, the sense a tap on the word shows (its lemma, part of speech, meaning and definition). Glossing into English, that sense is the bilingual dictionary's for almost every word (seed 1232: an own-language sense for 1 word of 420), so the lookup choice changes nothing there.
   - **The page is what is measured** (from round three of 2026-12-26): every read judges what the Dictionary door's page shows, `dictdoor.search`, its first five entries in the order shown, with the way each names. `owndict.entries` alone is not enough: under the established lookup the page adds its own ways. The fresh unanswered sample is read on the page too: 60 forms a language that the lookup alone leaves unanswered, drawn from the language's frequency list past the 2,000 forms, the page's answer before and after a change to the door (`python3 tools/lookup/page.py <code> <seed> <out> [--words <the before's forms>]`).
   - The door's answer is judged twice. **Typed alone** decides: the first five entries in the order shown, judged without the sentence; **right** where the first entry is a common reading of the written word, **present, not first** counted apart. **Against the sentence** stands beside it: the first entry judged against the sentence the word came from.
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
   - `tests/test_lookup_by_language.py` refuses a row switched on without a passing four-way read and a count of `tools/lookup/lost.py` with nothing lost but what is named fair, a language with a dictionary and no such count, and a row on whose latest read fails.
   - A language that fails stays off. In a0.8.7 it stops there: no further round.
7. **The record.** Whatever the outcome, update the record: the measure, the mends, the causes still open, and what to do next.

## What a record holds

- `default`: "on" or "off", as the language's row says.
- `measures`: only the measures made, each with its set, date and commit.
  - **Reach:** forms changed, share of occurrences, gained, left without an answer, other.
  - **Lost** (`tools/lookup/lost.py`): forms, answered, lost, how many of those are named fair (`fair`, by class) and not (`unfair`), readings and notes left out.
  - **Read:** seed, items, wrong, right, unsure, whether it passes, when it was made, and how the verdicts were checked.
  - **Four-way read:** seed, items, and per path (`reader`, `door`): established and new strict wrong, the answers that differ, better / same / worse, whether the path passes; from seed 1232, `door` is the word typed alone (with "present, not first" per lookup) and `door_sentence` the judgment against the sentence; then whether the read passes, its word, how many of the 60 the page answers, and how often `_own_whole` was asked and answered.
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

On the reader's path the two lookups gave the same answer for all 420 words.

Then one more round on the seven (2026-12-25): M1 (the door's order: a closed-class reading first, a letter's entry after every word's, as written before a spelling), M3 (Turkish: a capital without its apostrophe is not peeled), M4 (a content word before its clitics), all at `56dc42a0`; M6 at `88c8200f` (a word typed alone loses no reading), and the form row's grammar note kept at `885b6efa`. The read of seed 1232 closes the lookup for a0.8.7. Strict wrong established / new, and better / same / worse where the two differ:

| language | reader's path | door, typed alone (decides) | door, against the sentence | row | word |
|---|---|---|---|---|---|
| French | 1 / 1, 0 differ | 1 / 1 (4 / 0 / 0) | 7 / 4 (4 / 0 / 0) | on | complete |
| German | 3 / 3, 0 | 0 / 0 (4 / 2 / 0) | 7 / 3 (4 / 0 / 2) | on | the default, with open causes |
| Italian | 6 / 6, 0 | 0 / 0 (4 / 3 / 0) | 11 / 7 (6 / 0 / 1) | on | the default, with open causes |
| Turkish | 2 / 2, 0 | 0 / 0 (22 / 1 / 1) | 3 / 3 (22 / 1 / 1) | on | complete |
| Persian | 5 / 5, 0 | 3 / 4 (19 / 1 / 0) | 11 / 10 (16 / 1 / 0) | off: the owner's to decide | — |
| Spanish | 2 / 2, 0 | 0 / 0 (0 / 2 / 1) | 8 / 9 (0 / 1 / 1) | off | — |
| Catalan | 0 / 0, 0 | 0 / 0 (2 / 1 / 2) | 6 / 7 (2 / 1 / 2) | off | — |

Lost (`tools/lookup/lost.py`, the 2,000 forms at `885b6efa`): 0 in all eleven languages with a dictionary. The seeds used so far: 1225 to 1232. The read's files: `tools/lookup/state/read-1232.md`.

The owner's order of 2026-12-25 evening ("only stop when you are convinced there is no other improvement to be made"), round by round: causes sorted (`tools/lookup/state/causes-r1.md`), mechanisms built for every language with the differences as data (M7 to M20: the records' `mends`), then a fresh read. Round two's read, seed 1233, at `6a0a8ca4` (Persian's two changed items judged again after `fb608a10`), method unchanged, plus a fresh sample of 30 unanswered forms of the 2,000:

| language | reader's path | door, typed alone (decides) | door, against the sentence | row | word |
|---|---|---|---|---|---|
| French | 1 / 1, 0 differ | 0 / 0 (4 / 0 / 0) | 11 / 9 (4 / 0 / 0) | on | complete |
| German | 2 / 2, 0 | 0 / 0 (2 / 0 / 0) | 7 / 5 (2 / 0 / 0) | on | complete |
| Italian | 3 / 3, 0 | 0 / 0 (7 / 2 / 0) | 10 / 6 (8 / 1 / 0) | on | the default, with open causes |
| Spanish | 3 / 3, 0 | 1 / 1 (4 / 4 / 2) | 10 / 7 (5 / 2 / 2) | **on** (by this read) | the default, with open causes |
| Catalan | 1 / 1, 0 | 0 / 0 (7 / 0 / 0) | 8 / 3 (7 / 0 / 0) | **on** (by this read) | complete |
| Turkish | 2 / 2, 0 | 1 / 2 (32 / 3 / 2) | 5 / 8 (24 / 1 / 2) | on: this read fails it by one (alınmıştır), REPORTED, not switched | — |
| Persian | 5 / 5, 0 | 0 / 1 (18 / 0 / 1) | 10 / 13 (13 / 1 / 3) | off: fails by one name (لستر) | — |

Lost: 0 in all eleven after every mechanism. The read's files and every item's class: `tools/lookup/state/read-1233.md`. Seeds used: 1225 to 1233.
