# The written database: how it was made, and how to enlarge one language

**Two uses, kept apart.** *Shown as a source* (since a0.8.7): the entries are a dictionary source of their own,
`lib/writtensource.py`, credited as an AI model's and never shown as a dictionary's, in the Dictionary door, the
readers' dictionary panel and Vocabulary list, and in the Words door for words and expressions its dictionary does not have (its meanings for
words the dictionary has are built and off; "Where they are shown", below). *Used by the
glossing engine* (since a0.8.11): a pair's entries reach the reading glosses only where its row of
`lib/glosspairs.json` says `"written": true`. It is set per language, only after the measure under "Before the switch"
has passed for that language. No module of the engine imports `writtensource` (`tests/test_written_source.py`).

This page is the developer's runbook. It says what was done once for every language. It gives the
steps to make one language's database larger, in a release that does only that. Parseh calls no model
itself: an agent session writes the entries, following this page. No button does it.

It is one kind of per-language data among many. The others have a page each, in the same spirit:
[Language data](language-data/README.md).

Everything a step needs is in the repository:

| what | where | shipped |
|---|---|---|
| the entries | `data/written/<code>-<gloss>.written.tsv` (the file is the whole declaration: its name says the language and the language its meanings are written in) | yes |
| sources, licences, credit | `data/written/README.md` | yes |
| the record: method, rule, counts, bands, where it stopped, totals | `tools/written/state/<code>-en.record.json` | no |
| the counts: each count's identity and the gaps at every 300th head | `tools/written/state/<code>-en.counts.json` | no |
| the ledger: every head ever considered, with its count, rank, band and fate | `tools/written/state/<code>-en.ledger.tsv` | no |
| the frontier: the newest count's heads the ledger does not hold, in order | `tools/written/state/<code>-en.frontier.tsv` | no |
| right entries that add nothing | `tools/written/state/<code>-en.right-no-new-sense.tsv` | no |
| the tools | `tools/written/*.py` | no |
| the prompts and how agents are started | `tools/written/prompts/` | no |
| the checks | `tests/test_written_database.py` | no |

`tools/` and `tests/` are in git but never in a release. Work files (bands, answers) go to
`~/.cache/parseh-written/<code>/`, or to the folder `PARSEH_WRITTEN_WORK` names. They are not needed
after intake.

## How the written database was made

**What it is.** For each language, entries that a model wrote once, for *heads* (words, compound verbs,
phrases) whose meaning in real sentences no dictionary on the computer gives in English. A second
model judged each entry:

- **Kept.** Only an entry judged *right*, *adding a meaning the dictionary lacks*, and *inventing nothing* is kept.
- **Mended.** A mended entry is kept as mended, with the checker named in its proof.
- **Thrown.** A thrown entry is never stored.
- **Right, but adds nothing.** Such an entry goes to `right-no-new-sense.tsv`, never to the data.

**1. The count (no tokens): `count.py`, then `clean.py`.**
- **What it reads.** Every pair of the language's collections of human translations, the corpus the Words door reads. Collections an evaluation holds out are left out (`SKIP_COLL` in `common.py`).
- **The alignment.** The Words door's own IBM Model 1 aligner (`lib/wordalign.py`), both ways, says which English words each word went to.
- **What a gap is.** What a reader would not find: an occurrence whose aligned English meets no sense of the words the
  app's own look-up answers with for it (`headwords.py`; its forms, spelling rules, endings and prefixes), in every
  language written with spaces. Since a0.8.11: before it the count had its own list of forms, and Hindi's जा and कहा
  were gaps the reader never had. A form of several words (Catalan *altres*, of *altro* and of *altre*) is counted under
  the one its sentences mean most often. An answer the look-up guesses (read as spoken) can meet a gap too, but the word is not
  counted under it.
  Two English words meet when one is a form of the other by the English dictionary's own form table (used and use, lives and
  life; `keys.py`), or when they share a light stem's first five letters. A headword that is also a form of another word
  (Catalan *sap*, a heather, and "knows", of *saber*) is tested against both and counted under the one its sentences
  mean. Both since a0.8.11: before it, a word's `used` did not meet the dictionary's `use`.
- **The dictionaries a count needs.** The pair's (`<code>.db`), the English one (`en.db`) and the language's own
  (`<code>.own.*.db`), all in the folder `PARSEH_WRITTEN_DICT` names. `count.py` refuses to run without one of them, and
  the count's record gives each one's sha256.
- **Endings and names (`headwords.py`).** A Persian word no dictionary has goes to itself without its plural, where the
  sentences write it so too. In the languages `HEADWORDS` of `common.py` names (Persian), a word no dictionary has,
  translated by a name in half its gaps or more, is a name and leaves the list. Another language joins once its own list
  was looked at.
- **Expressions (`expressions.py`).** A headword of several words that a dictionary names and that has no English in the
  bilingual dictionary or the English tables (زیر پا گذاشتن) is a head like any other, in the same list and by the same
  measure. It is found as the reading finds its units (`lib/glossunits.py`): inflected, and for a verb with words
  between its parts where its English is one the expression has side by side. An occurrence is no gap when its English meets a meaning known for
  the expression, or only says what its words say. The gaps an expression explains are taken from its single words, and so
  are those inside an expression the dictionaries do give English for, where the sentence's English is that meaning.
- **What it measures.** Gaps per 1,000 sentence pairs, per head: how often a learner meets that head where the dictionary would leave them without the meaning. It is not a frequency, and not a quality.
- **The order.** Heads by that number, largest first.
- **The keep rule.** At least 3 gaps, a gap share of at least 0.15, and a name in under half the occurrences.
- **`clean.py`'s steps.** Closed-class noise out, then grammar words out. Japanese: lemmas. Chinese: the two scripts counted once, where the pair is sure (`scripts.py`). Each step is written into the count's record with what it removed.
- **A language whose text the line's cutter cuts** (`common.CUTTER`; Japanese since a0.8.11) is counted by
  `cutcount.py`, which `count.py` hands it to. The commands are the same. What differs is at the head of that file:
  the words are the cutter's and counted by dictionary form; the gap is tested against the lemma's senses, the
  dictionary's expressions that hold the word in that sentence, and the entries already written; English is taken to
  its headword first; a word in kana joins a kanji headword only when the same English goes to both. Its expressions
  are `expressions.py`'s, by the cutter's lemmas: the words side by side, only the last one inflected, and one in kana
  counts only as written, and not where it begins with a particle (は and あり are not はあり, "winged ant"). It cleans as it
  counts, so `clean.py` only registers it. Since that list takes the written entries as known, it writes a second file
  beside it, `count-<code>.dictionary.json`, the same count as if no entry had been written: that one is given to
  `coverage.py keep`. The other languages' count is unchanged.
- **Registration.** `clean.py` then registers the count and writes the frontier.

**2. The bands: `bands.py write`.**
- **What a band is.** 300 heads in rank order from the frontier, in two writer files of 150.
- **What each head carries:**
  - its forms met;
  - three sentences with their human translation, one of each of its commonest missing meanings (`examples.py`, since
    a0.8.11; the first ones met before it);
  - what the bilingual dictionary has;
  - what the language's own dictionary defines, found through `lib/resolve.py` at depths that do not guess.
- **A last, short band: `--ruler`.** Only the heads above the ruler.
- **A head asked once more: `--again`.** A kept entry can be right and leave most of its head's gaps (Japanese 度 had
  "strength of lenses" and not "once, twice, again"). The band also takes the heads with an entry that have 50 gaps or
  more on the newest count, of which the entry explains under a tenth; `coverage.py keep` comes first. The old entry is
  shown among what the reader has, so that only an entry that says more is kept. The old one stays. The ledger holds the
  head a second time, and the band's record entry names it in `asked_again`. No head is asked a third time.

**3. Writers and checkers.** `tools/written/prompts/dispatch.md` says how each agent is started.
- **Writers.** One writer per file: `claude-sonnet-5-6`, effort low, following `writer.md`. A writer may skip a head and must say why (a name, a sense the dictionary already has, not a word).
- **Checkers.** One checker per file: `claude-opus-5-6` (`claude-opus-5-5` for the bands written in a0.8.7; each later band's record entry names its `models`), effort low, strict and blind, following `checker.md`. A checker sees numbered items (k = 1…N) and gives a verdict for each number.
- **Two checkers compared.** 40 Japanese items `claude-opus-5-5` had judged (24 kept, 16 thrown) were judged again, blind, by `claude-opus-5-6`: 34 on the same side, 6 of the 24 now thrown as adding nothing, 1 of the 16 now kept. A kept share judged by 5.6 reads a little lower than one judged by 5.5.
- **Tools.** Both have Read and Write only. Each agent's tool record is read when it ends.
- **Pace.** At most four writers and two checkers at once.

**4. Intake: `intake.py <code> <band> --tokens writers=N,checkers=M`.**
- **What it does.** It reads the answers and validates them. It appends to the data file, the ledger and the record in one step.
- **By hand.** None of these three files is ever edited by hand.
- **Run twice.** A second run changes nothing.
- **A kept row with a fault found later: `mend.py`.** `ask` gives the row, with its sentences, to a checker again, told
  the fault as a rule to look for; `take` applies its mend to that row alone. The row keeps its id, and its proof
  and the record say so. First used on Japanese 昔: its "used to" was how English says the whole sentence, and a
  gloss showed it as the word's own meaning. A row of the last release judged "thrown" as "too free" cannot leave,
  since a learner's card may point at it: `take` with `"<head>=<meaning>"` takes out that one meaning where the same
  verdict calls the rest right, puts nothing in its place, and keeps the verdict as it was (Turkish eskiden).
- **A lost verdict.** An entry without one is carried into the next band's check (`bands.py carry`), never dropped.

**5. The rule for stopping.**
- **The ruler.** Stop at the first band whose last head has fewer than **0.05** gaps per 1,000 pairs, on the newest count.
- **The floor.** If a band keeps under **0.3** of its heads, stop the language early and ask.
- **The record.** Each record names where its language stopped. A stop elsewhere than the ruler is said in `stopped.note`. `stopped.frontier_heads_above_the_ruler` counts the heads the ruler still asks for.

**What is measured, and on what.** Each measure is over the language's own bands. Those bands are a
development set, not a held-out one:

- the kept share (kept or mended entries over the band's heads);
- tokens per kept entry;
- the causes of throwing.

No translator's quality is measured here.

**Where each language stands** (2026-12-25; `stops.py <code>` prints it from the record):

| language | bands | heads considered | entries | kept share | tokens | state |
|---|---|---|---|---|---|---|
| Persian | 35 | 10,250 | 7,126 | 0.695 | 27.0 M | finished at the owner's level (2027-01-01): rank 9,361 of the recount; 167 more were kept and taken out again, each repeating another entry of its word |
| Arabic | 13 | 3,900 | 2,247 | 0.576 | 11.9 M | finished at the ruler of its first count; the newest (2027-01-01) holds 612 heads above it not yet met |
| Turkish | 6 | 1,800 | 999 | 0.555 | 5.7 M | ruler at 5 bands on 200,000 pairs, a sixth written as a measure; the newest count (2027-01-01, all 721,212 pairs) holds 281 heads above the ruler not yet met |
| Hindi | 5 | 927 | 493 | 0.532 | 3.2 M | written to the list's end; the newest count (2027-01-01) holds 125 heads not yet met |
| Japanese | 6 | 1,533 (31 of them twice) | 653 | 0.426 | 4.7 M | finished at the ruler (2027-01-01); bands 4 and 5, on the recount, 0.465 |
| Chinese | 8 | 1,842 | 729 | 0.396 | 5.2 M | finished at the ruler (a0.8.11); bands 7 and 8 are 35 and 7 heads; 35 more were kept and taken out again, 34 when the look-up was mended and one that repeated another |
| Catalan | 6 | 1,503 (16 of them twice) | 1,042 | 0.693 | 4.8 M | finished at the ruler (2027-01-01); band 1 on an earlier count, 0.607, bands 2 to 5 on the recount, 0.724; 11 more repeated another entry and were taken out again |

Japanese is finished, Chinese and Catalan are written to the ruler, and Persian is enlarged, in a0.8.11 (the owner,
2027-01-01). Each record says what to do first under `status`.

## Enlarging one language

A release that enlarges one language (say Persian) touches only that language's files.

1. **Read the record.** Open `tools/written/state/fa-en.record.json`.
   - It says how Persian was counted, the rule, where it stopped, and its kept share and tokens per kept entry.
   - Read `differs_from_the_method` and `status` too.
   - If the method has changed since, the new bands follow the method as it is now, and the new band's entry in the record says so.

2. **Reuse the frontier, or recount.**
   - **When to reuse.** `fa-en.frontier.tsv` holds the newest count's heads that no band has met, in its order. Reuse it if the engine and the collections are still those the newest count names in `fa-en.counts.json`: its `engine_commit`, its `collections` and `dictionaries` (with their sha256).
   - **How to recount.** Run `count.py fa`, then `clean.py fa`. The dictionary folder must hold `en.db` beside the language's own files: the lexicon takes senses from it, and a count without it fills with false gaps and says nothing. The recount gets its own identity (date and time, engine commit, collections, pairs, the list's sha256, every step's count). It is added *beside* the old counts, never in their place; the same identity twice is refused.
   - **What a recount keeps.** A ledger row keeps the count it was ranked in and that rank, for ever. A head already in the ledger is never asked again, unless the record says the rule that threw it has changed. An entry already kept does not leave the data because of a recount. It leaves in two cases only, both by `takeout.py`: the program's own look-up was mended, and the dictionary now shows what the entry says (two counts of the same sentences, before and with the mend); or it is not released yet and repeats another entry (step 6). Its ledger row then says `taken out:` and why, and the head is not asked again. The data file and the ledger stay byte-equal through a recount (`tests/test_written_database.py`, `Recount`).
   - **The new frontier.** It is the new count's heads that are not in the ledger, in the new count's order and with its ranks. A head that is no longer a gap is simply not in it.
   - **The new stop.** The ruler is read on the new count.

3. **Choose the new stop.** `python3 tools/written/stops.py fa` prints, for each ruler:
   - the rank it reaches, and the heads and bands it adds;
   - the expected entries and tokens, from Persian's own kept share and tokens per kept entry.

   A language with no band written uses the pooled measures of the others, and says so. Today (2027-01-01) it says nothing is left
   for Persian at any ruler it prints, from 0.05 down to 0.01: every head above them has been met. Below them the newest
   count still lists 4,357 heads, of 3 or 4 gaps each in 523,094 pairs; what they would add is `coverage.py fa`'s to say:

   | bands more | heads | through rank | expected entries | expected tokens | covered, of the list's gaps |
   |---|---|---|---|---|---|
   | 0 | – | 9,361 | – | – | 67.3 % |
   | 5 | 1,500 | 10,865 | 1,043 | 4.0 M | 68.1 % |
   | 10 | 3,000 | 12,368 | 2,086 | 7.9 M | 68.8 % |
   | 15 (to the list's end) | 4,357 | 13,726 | 3,029 | 11.5 M | 69.3 % |
   Write the chosen ruler into the record's `rule` before the first band.

4. **Cut the bands.** Run `python3 tools/written/bands.py write fa <band>` for each new band, numbered on from the last band in the record. It takes the frontier's next 300 heads and resolves each one's own definition.
   - **Before its writers start, read its first 40 heads yourself** in `<work>/fa-bNN.items.json`, each against what the dictionary says of it (`dictionary`, `own_dictionary`). More than a few that the dictionary already explains are no gaps: stop, and find what the count misses (a word cut, a spelling the look-up does not follow, an English form it does not meet) before spending tokens on the band. The Chinese bands were not read so, and a hole in the look-up (后 never led to 後 "after") was found only after them.

5. **Write and check.** For each band:
   - start the writers, then the checkers (`bands.py check fa <band>` builds their files), as `prompts/dispatch.md` says;
   - add up each agent's tokens as it finishes;
   - read each agent's tool record: Read and Write only.

6. **Take in each band.** Run `python3 tools/written/intake.py fa <band> --tokens writers=N,checkers=M` as soon as its checkers have answered.
   - It prints the band's kept share.
   - Under the floor: stop and ask.
   - After the last band, take out what only repeats: writers file a head under its dictionary form, so two heads can give one word the same entry, and the page shows both. `python3 tools/written/takeout.py fa --repeats <the last release's fa-en.written.tsv>` lists the unreleased entries whose every meaning another row of the same word and part of speech has; `--write` takes them out. A released row always stays, and the head still counts as covered, by the row that stays. On 2027-01-01 that was 167 in Persian, 11 in Catalan, 1 in Chinese and none in Japanese.

7. **Run the checks.** Run `python3 tests/test_written_database.py`. It checks that:
   - every data row is a kept or mended head of the ledger, and every such head has its row;
   - no head is considered twice;
   - the record's sums are the ledger's;
   - every ledger row names a recorded count;
   - the frontier and the ledger do not overlap;
   - the stop the record names is its ruler's on the newest count, or the record says why not;
   - a recount leaves the ledger and the data byte-equal.

8. **Release it.** Version, changelog and What's new go as [docs/releasing.md](releasing.md) says. That
   page's checklist is followed as for any release; only its suites step is narrowed, as below.
   - **What the release writes:** `data/written/fa-en.written.tsv`; the `tools/written/state/fa-en.*` files; one CHANGELOG line ("Persian written database: N more entries"); the What's new line; and `data/written/README.md` only if a collection was added.
   - **Nothing in `lib/` changes.** The entries are read by their file name. A file for a language that had none, or for a new gloss language (`fa-it.written.tsv`), is taken the same way: no list of languages names it.
   - **The suites to run:** `tests/test_written_database.py`, and the unit modules that import a reader of `lib/written.py`. These are the modules under `tests/` that import `written`, `glosslexicon`, `glossing`, `glossunits`, `glossagree`, `making`, `texparse` or `getdict`, the eight files of `lib/` that import `written`. Find them with `grep -lE "import (written|glosslexicon|glossing|glossunits|glossagree|making|texparse|getdict)\b" tests/test_*.py`. On 2026-12-25 that was 53 modules. Run under an audit hook on `open`, none of them opened a file under `data/written/`, because the switch was off then.
   - **A Words pack built before the release** keeps what it was built with.

9. **What each place does by itself, once the file has grown.** Nothing to press, except for a Words pack:
   - **The Dictionary door, the readers' panel and the Vocabulary list** read the file afresh the first time they are asked after it changed (`lib/writtensource.py` compiles it again when its size or time differs). The new entries are there at once.
   - **An entry already shown keeps its id** (`fa.written-en:<number>`). The number comes from what the row is (its head, kind, part of speech, band and rank), never from its place in the file. So a link to an entry, a kept gloss at the door or a pack's `wentry` still finds it after rows are added, sorted again or a meaning mended (`tests/test_written_modular.py`).
   - **A Words pack** records the file it read (`has.written`: the digest of its bytes and its rows). A pack built from an older file is *behind*. The Words door says why ("the written entries were enlarged or changed after the pack was built") and offers **Rebuild**, as for a newer dictionary or sentence collection. Until the person presses it, the pack keeps what it was built with.

### Examples left out, and what a later band must give

An example is shown only when it quotes a collection named in `data/written/source.json` `examples_from`. In the shipped files, these rows have an example that is left out (counted 2026-12-26, rows whose example has a text and whose collection is not named):

| language | rows | left out | pilot:prose | pilot:tatoeba | `<code>:pair` | `<code>:xpair` |
|---|---|---|---|---|---|---|
| fa (2027-01-01) | 7,126 | 52 | 9 | 3 | 6 | 34 |
| ar | 2,247 | 9 | 2 | 1 | 6 | 0 |
| hi | 493 | 19 | 9 | 2 | 7 | 1 |
| tr | 999 | 55 | 28 | 1 | 26 | 0 |
| ja | 355 | 0 | 0 | 0 | 0 | 0 |
| zh (2027-01-01) | 729 | 0 | 0 | 0 | 0 | 0 |

A later band's example must name, in its `id`, a collection of `examples_from` and its own number there (`tatoeba:12345`, `covost:xpair:49063`). An example from the work files (`pilot:`, `<code>:pair`) is never quoted. Its row is shown without it.

## Before the switch

The coordinator decides the switch per language, on this measure. Persian is measured first, then Arabic.

- **The set.** A development draw of the language's own sentences, from no band. Never a held-out set.
- **The two arms.** The draw is glossed with the pair's switch off, then on (a tool sets `written.WRITTEN_ENTRIES` to False and True), on the engine as it will ship, with the joint glossing on.
- **The readers.** Two blind low-effort readers judge each changed meaning line and vocabulary entry.
- **The bar.** The arm with the entries must be preferred two to one, and *wrong*, counted over the whole set, may not
  rise (the owner's bar for every change of a0.8.11); each place where it rose is named. Measured with one translator
  installed, as most computers have, and with two.

What a0.8.7 measured, with the switch as it was then; it shipped off for every language:

- **Persian, its own 60 development sentences.** 14 changed. The readers preferred the entries 11 to 3 and 9 to 3, with 2 alike. Their *wrong* fell from 9 to 4 for each reader, but rose in 3 sentences (rows 22, 24 and 49), so the bar is not met.
- **Arabic, its own 60 development sentences.** 2 changed (في الغالب "mostly", إنتاج ضخم "mass production"). Both readers preferred the entries in both, and *wrong* fell from 2 to 0 for each. On the Arabic prose row, 0 meaning lines and 1 vocabulary entry changed in 1,181 chunks.
- **The finding.** An entry acts today only where no source gave any English (trust 8). So it cannot correct the misfit it was written for, where a source gave a wrong English.

What a0.8.11 measured. An entry may now correct a meaning the dictionary gives (`docs/glossing.md`, "Written entries").
Fresh public sentences, read by no lane before; only what changed was read, blind, by Claude Opus 5.6 at low effort;
*wrong* counts the word notes that would mislead. Most changes are in the word notes, because a chunk's line comes from
the translation.

| pair | installed | sentences | chunks changed | better / worse / same | wrong before → after | rose in | switch |
|---|---|---|---|---|---|---|---|
| fa-en | one translator, reader 1 | 395 | 47 | 37 / 3 / 7 | 24 → 6 | 1 | on |
| fa-en | one translator, reader 2 | 395 | 46 | 32 / 2 / 12 | 18 → 7 | 2 | on |
| ar-en | one translator, reader 1 | 160 | 16 | 11 / 0 / 5 | 8 → 3 | 0 | on |
| ar-en | one translator, reader 2 | 160 | 16 | 11 / 0 / 5 | 7 → 2 | 0 | on |
| fa-en | two translators | 150 | 17 | 12 / 2 / 3 | 11 → 7 | 1 | on |
| ar-en | two translators | 60 | 5 | 4 / 0 / 1 | 2 → 0 | 0 | on |
| tr-en | one translator, reader 1 | 120 | 20 | 16 / 0 / 4 | 14 → 7 | 0 | on |
| tr-en | one translator, reader 2 | 120 | 20 | 16 / 0 / 4 | 13 → 6 | 0 | on |
| tr-en | two translators | 30 | 4 | 3 / 0 / 1 | 2 → 0 | 0 | on |
| hi-en | one translator, reader 1 | 120 | 10 | 6 / 0 / 4 | 4 → 2 | 0 | on |
| hi-en | one translator, reader 2 | 120 | 10 | 6 / 0 / 4 | 4 → 2 | 0 | on |
| ja-en | one translator, reader 1 | 120 | 14 | 11 / 2 / 1 | 8 → 8 | 2 | on |
| ja-en | one translator, reader 2 | 120 | 14 | 10 / 2 / 2 | 8 → 8 | 2 | on |
| ca-en | one translator | 150 | 16 | 12 / 4 / 0 | 8 → 0 | 0 | on |
| fa-en | one translator, 7,293 entries | 400 | 56 | 40 / 7 / 9 | 23 → 10 | 3 | on |
| fa-en | two translators, 7,293 entries | 160 | 28 | 20 / 3 / 5 | 10 → 5 | 2 | on |
| zh-en | one translator | 460 | 49 | 33 / 8 / 8 | 21 → 9 | 1 | on |
| zh-en | two translators | 380 | 41 | 29 / 4 / 8 | 17 → 8 | 1 | on |

Where it rose: مدام "unending" became "keep" (the entry says only the light-verb use; a matter for the entry),
به خوبی "goodness" became "well" where it was "as good as", پیشخدمت "waiter" became "waitress", as the translation said;
昔 "once" became "used to", twice (the entry again; mended since, and read again: 11 better, 2 worse, wrong 4 → 4). With
Persian's 7,293 entries: سکان "rudder" became "wheel", as both translations said (both readings), رضایت "consent" became
"satisfaction", حضرت "honorific" became "Highness", and اینکه had an ezafe named that is not there. Chinese: 幾乎 "almost"
became "barely" beside 無法 "unable to". Its sentences are two draws put together: the first
(160, one translator) changed only 14 passages, 7 better and 4 worse, too few to judge, so 300 more were drawn (26 / 4). The Turkish, Hindi, Japanese, Catalan and Chinese sentences were drawn among those that
hold a word with a written entry, or almost nothing would have changed; the others were drawn by chance. Hindi,
Japanese and Catalan were not read with two translators.
90 of the Persian sentences read with two translators are a development set.

## Where they are shown

**Exactly two readers of the files.** `lib/writtensource.py` is the reader for everything that *shows* an entry: the Dictionary door, the panel, the Vocabulary list and the Words packs all ask `lib/owndict.py` for the source, and owndict asks writtensource. None of them opens a file. `lib/written.py` is the glossing engine's own reader, kept apart. It reads a pair's entries only where the pair's row of `lib/glosspairs.json` says so. They are two because the uses are different: showing an entry, credited, is safe for every language at once. Changing the glosses is measured per language first ("Before the switch"). One switch must never turn on the other.

One record says what the source is: `data/written/source.json` (its name, *Written entries (AI model)*; its
credit, word for word; its licence, GPL-3.0-or-later as part of Parseh and CC BY-SA 4.0 as well, so that a
ready-made practice pack may carry the entries; the collections whose sentences the
examples quote; `placeholders`, the words of a head that stand for any word, per language). `lib/writtensource.py` reads it and each file, and compiles the file in memory into
the schema of the own dictionaries (`lib/owndict.py`): one entry per row, one sense holding its meanings, its
`when` as the sense's note, its example only when it quotes a named collection. Each file is one source,
`<code>.written-<gloss>`. A row the compiler cannot take is never dropped silently: `writtensource.dropped()` names it
with its line and reason (none in the shipped files). Every place below asks for it with `written=True` (every file
of the language) or `written="<gloss>"` (the one pair's file), and draws it apart under its own name and credit.

- **The Dictionary door.** A source of its own per file, after the bilingual dictionary and before the dictionaries
  online; its entries say `explained_in` the file's gloss language (`lib/dictdoor.py` passes `written=True`).
- **The readers' panel and Vocabulary.** `serve.py _lookup_answer` adds `written_rows` beside the dictionary's
  `words`, which it never changes (the app reads `words`), from the file of the reader's gloss language only:
  `lib/lookupwritten.py` gives each word of the chunk its
  entries -- the word as written, the headword the dictionary found it under, and a phrase or compound verb only
  when all its words are in the sentence. `lib/written.js` draws them, one renderer for the book, the video and
  the app: a block under the dictionary's in the panel, a dimmed line marked **AI** under a meaning in the
  Vocabulary list (`{"written": [...]}`), never in its Copy, TSV or cards. A language with written entries and no
  dictionary has the panel all the same. In a language written without spaces (Japanese, Chinese: `spaced` false in
  `lib/languages.json`), the written heads are also found in the text itself, longest first, so a phrase the
  dictionary cuts in two is still found. With no dictionary installed, an inflected form finds nothing: it is the
  dictionary that reads it as its headword.
- **The Words door: meanings** (`lib/wordpack.py` RULE_WRITTEN_SENSES, pack rules 7; **off**: its measure did not
  pass, so a pack built today has none of this). From the file of the pack's own pair (`fa-en` for a Persian pack glossed in English; a pair with no
  file has none of this), a word's written entries are candidate meanings beside its dictionary lines, earned by the same rule
  (`wordsense.find`: found at the word's place in its sentences, one sentence weak). A meaning one of them names is
  stored as the sentences' (`trans.dict_sense` -1, so an older Parseh says "not in the dictionary", which is true), as
  kind `written` in `meaning`, the entry whole in `wentry` and the link in `wmeaning`; the word's gloss stays the
  dictionary's. The measure (fa-en, two blind draws of 30 changed heads, one reader each): before right 49, usable
  11, wrong 0; after right 50, usable 9, wrong 1; per head better 10, same 41, worse 9. The bar (no more wrong, better
  at least twice worse) was not met.
- **The Words door: new units** (RULE_WRITTEN_UNITS, **on** since a0.8.7). A written head the dictionary has neither
  as a headword nor as a form becomes an entry of its own (an id below `WRITTEN_ENTRY`, never a dictionary's), so
  the pack's own doors take it in or leave it out by their own rules: a single word as a headword the sentences write
  (`load_words`), a compound verb, phrase or idiom as the dictionary's expressions are found (`expression_list`,
  `multis`), every level, cap and sentence rule theirs. The kinds that may enter are data, `WRITTEN_UNIT_KINDS`
  (word, compound-verb, phrase, idiom; a proverb never): a kind a later measure fails is taken out there, and a file
  that grows needs no code. Its meanings are the written entry's, earned by the sentences, kind `written`, and its gloss
  the entry's first meaning (a card always has one to show); `meta.has.written.units` counts them by kind. Measured on fa-en (the measure's two-level build, 813 s; 6,819 s
  with the analyzer's sentence steps): 1,135 units more (321 compound verbs, 19 idioms, 294 phrases, 501 words), the
  deck 10,793 -> 11,929 words, 2 words fewer; no cap pushed one out, but sentences move between words (sentence rows 87,383 -> 96,510; 20 words fall
  under three, 8 to none: a word whose sentences are all a new compound's, آرامی in به آرامی). One blind reader, one
  sheet of 120 cards (seed 20261229): new words right 24, usable 5, wrong 1 against existing words of the last level
  25/3/2; new expressions 17/13/0 against the pack's existing compounds 21/8/1. Both kinds pass (wrong not higher). The
  cards whose sentences name no meaning, shown by the entry's gloss alone (96; 30 drawn, seed 20261231): 25/5/0 against
  9/17/4 for existing words shown by their dictionary's gloss alone.
- **The same in a language written without spaces** (RULE_WRITTEN_PHRASES, **on** since a0.8.11; `written_phrases`).
  The collection is indexed by the language's own cut, which never makes one word of 没有人 "nobody" or 嘘をつく "to tell a
  lie", so those heads never entered. The build finds them itself: where the sentence's own cut has the head as two or
  more whole pieces side by side, never inside a piece (没有人 is not in 没有|人民币), the longest where one holds another,
  in either script where the entry names both. The collection and its cut are not touched. The phrase has its own reading
  of the sentence, its pieces read as the one word (`joined` asked for the word), for its length, its level and its
  alignment; every other word's reading stays, so 没有 and 人 keep their sentences and cards. Measured on the public
  collections, no analyzer: of the heads the dictionary lacks, in the deck before -> after zh-en 1 -> 128 of 162, ja-en
  2 -> 180 of 211 (the others: 26 and 27 in no sentence, 8 and 4 left out by the pack's own rules); no word with a
  written head lost; 4 s of processor more. One blind reader a language, 90 new cards and 40 existing ones of the same
  levels in one sheet: new right/usable/wrong zh 70/18/2, ja 70/18/2; existing zh 27/10/3, ja 31/6/3.
- **Older decks.** `PACK_RULES` 7 is the written rules; a deck of older rules is called behind for it only where
  building it again would change it (`RULES_GATED`: a rule that reads the files is on and its pair has a file), so a
  French or Italian deck says nothing new.
- **Where they are shown.** The Words pages draw written entries under their own heading and credit, after the
  dictionary's; a meaning one names says so ("a written entry (AI model) names it"), and a word they brought says
  "Not in the dictionary: this word comes from the written entries (an AI model's, checked by another)"
  (`lib/wordspage.py` dictionary_view `word_written`; `tests/words_written.mjs`).
- **The pack knows its file.** A pack built while either rule reads the files records its pair's file
  (`meta.has.written`: rows and digest, `writtensource.stamp`). A file enlarged, changed, come with Parseh or taken
  away since makes the pack behind, in the words the pair's page uses for a pack that can be built again
  (`lib/wordjobs.py` `_written_behind`). A pack built with both rules off records nothing and is never behind for it.
- **Every language, no code.** The builder names no language: a file `data/written/<code>-<gloss>.written.tsv` is all a
  pair needs (`tests/test_written_languages.py`: the real files of ar, tr, hi, ja, zh; a made-up one for de; a
  language with no file builds the same pack, meta and all, with the rules on and off).
- **Older readers** (they lose the credit and break nothing). An older Parseh (a0.8.6) and the Android app (pinned to a0.8.6's code) read such a pack as
  format 3 and never refuse one of newer rules. They ignore `wentry`, `wmeaning` and `meaning.kind`. A new unit
  appears there as an ordinary word, and its meaning as the sentences' ("not in the dictionary"), with no credit.
- **Traceable.** Every entry carries its `rank`, in the count named in the ledger, and its `batch`, the band.
  Through the ledger it also carries its gap count.
