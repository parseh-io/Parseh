# The glossing engine's tables per pair

When Parseh writes a gloss itself, a phrase's line can be made in two ways, and which one is better depends on the pair of
languages: the text's and the one the learner reads in. These three files say, per pair, which way to use, how good the result was
measured to be, and when a language model may be asked. A learner sees the second file as a sentence on the *Gloss with…* sheet:
«On 150 chunks of sentences of short stories, with dictionaries, the word analyzer, a translator and a sentence model: 66 right, 60 usable, 24 wrong.»

A pair is written `<text>-<gloss>`: `fa-en` is a Persian text glossed in English, `en-fa` the reverse.

## 1. What it is, and who reads it

**The two lines.** The *old line* composes a phrase from the words' meanings and checks it against a translation. The *joint
line* starts from each translator's rendering of the whole sentence, divides it among all the phrases at once, and chooses
between the two translators' shares. With *similar*, the choice is also held against the phrase by the sentence model (LaBSE):
the other share is taken where the model puts it nearer by more than 0.02 (`glossdistribute.SIMILAR_MARGIN`).
[Glossing](../glossing.md), "The line per pair", tells the whole of it.

| file | who reads it | when a change is seen |
|---|---|---|
| `glosspairs.json` | `lib/glossing.py`: `line_for` (which line), `translators_wanted` (how many translators it was measured with), `_similar_wanted`. They share `_pair_rows`, which keeps the file for the life of the program. Also `lib/glossreview.py`, which tells a reviewer whether the pair has the joint line | at the next start |
| `glossquality.json` | `lib/glossquality.py`: `rows`, `of_pair`, `reached`, `way`, `needs`, `said`. Used by `lib/glossjob.py` (the sheet) and `lib/glossladder.py` (the card *Install what this pair needs* on Settings → Reading help) | at once: the file is read again when its date changes |
| `glossmodelchoose.gate.json` | `lib/glossmodelchoose.py`: `gate`, read at each question | at once |

`lib/dictdoor.py` asks `line_for` too, for the Dictionary door's sentences.

**The joint line runs where a translator is installed.** `line_for` counts the translators that run on the computer, have the
pair and are installed. One is enough; with none, the pair is read by the old line, whatever the row says. With fewer than the
row was measured with, the line is less sure, and no page says that the pair's measured quality is reached. *Similar* acts
only under the joint line, and changes nothing where the sentence model is not installed.

**A pair with no row** in `glosspairs.json` keeps the old line. With no row in `glossquality.json` nothing is said of its quality,
and the sheet proposes the outside language model first instead of Parseh's own glossing. With no row in the gate, the model may
be asked wherever the two shares differ.

**Varieties.** `glosspairs.json` has none: the pair is made from the language's code. `glossquality.json` has a field for it: a
variety's own rows are used where there are some, else the language's. No row names a variety today.

**What is already written stays.** Changing a row does not touch the glosses in a book or a video. They change when they are glossed
again.

## 2. The form, field by field

### `glosspairs.json`

| key | what it is |
|---|---|
| `_` | a note, read by no code |
| `format` | 1; read by no code |
| `rows` | the pairs, each an object as below |

| field of a row | what the code does with it |
|---|---|
| `pair` | the key, `<text>-<gloss>` |
| `joint` | true: the joint line, where a translator is there |
| `similar` | true: the sentence model has its say in the choice |
| `translators` | how many translators the joint line was measured with and wants (one is enough to run it); absent means 2 |
| `written` | true: the pair's written entries (`data/written/`) are read by the glossing engine; set only where their measure passed ([the written database](../written-database.md), "Before the switch"); absent: they are shown in the Dictionary door and the panels, and change no gloss |
| `doubt` | for a pair kept on the old line by measure: what that line records of a chunk's doubt, of `glossing.OLD_DOUBT` (`refused`, `unfound`, `left`, `thin`), each true (marked on the page too) or false (it ranks the review only); absent: nothing is recorded |
| `why`, `measured` | for a person; no code reads them, a test does (part 4) |

```json
{"pair": "en-ca", "joint": true, "similar": false,
 "why": "the new line measured better with NLLB alone (no second translator has Catalan)",
 "measured": "eval-c, development 150, one translator: strict wrong 27 -> 11; …", "translators": 1}
```

A row that cannot be used (no `pair`, or `translators` that is no number) costs its own pair alone, which is read by the old line; a file that is no
JSON costs every pair. The server's log says so, and `python3 lib/newlang.py --check` names the fault.

### `glossquality.json`

| key | what it is |
|---|---|
| `v` | the format, 1; a file with another number is not used |
| `about` | a note, read by no code |
| `rows` | the measures, each an object as below |

| field of a row | what the code does with it |
|---|---|
| `pair` | as above |
| `variety` | null, or a variety's key |
| `parts` | what was installed when it was measured, among `dictionary`, `analyzer`, `corpus`, `translator`, `sentence`, `writing`. The row counts only on a computer that has them all. A row with an unknown name is dropped |
| `set` | what the phrases were, in words; shown to the person |
| `chunks`, `right`, `usable`, `wrong` | the counts; shown. A row whose three sum to more than `chunks` is dropped |
| `default` | true: with these parts, Parseh's own glossing is proposed first. A choice the person made stands |
| `line` | `joint`: the row counts only where the pair is read by the joint line; absent: either |
| `measured` | how, when and on which commit; read by no code |

```json
{"pair": "tr-en", "variety": null, "parts": ["dictionary", "analyzer", "translator", "sentence"],
 "set": "sentences of short stories", "chunks": 150, "right": 66, "usable": 60, "wrong": 24,
 "default": true, "line": "joint", "measured": "strict, two blind readers, 2026-12-25, …"}
```

### `glossmodelchoose.gate.json`

| key | what it is |
|---|---|
| `about` | a note, read by no code |
| `gap_under` | pair → a number: the model is asked only where the two shares' strengths are closer than this |

```json
{"about": "THE CHOOSER'S GATE …", "gap_under": {}}
```

It matters only where the chooser is on. It is off as shipped (`glossing.CHOOSER`; `PARSEH_CHOOSER=1` turns it on for a trial) and
needs a language model that Parseh does not fetch.

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `glosspairs.json` | 2026-12-25, a0.8.7 (c2ca71f8); it-en added in 4b531808, `translators` in eaf9b603, es-en in 35d833f0, *similar* for English texts in 689aeeb9 | the old and the new line written for the same phrases | AI readers, two for each phrase, who did not know which line was which; the rows decided by the AI session that coordinated the release | 22 of the 22 pairs with English. Eighteen joint, seven of them with *similar*. Four stay on the old line |
| `glossquality.json` | 2026-12-25, a0.8.7: the file (5db3219b), 17 rows (9952cfd0), es-en (35d833f0) | the finished glosses of the pairs on the joint line | the same readers; the owner decided that Parseh's own glossing is the default where the joint line is on | 18 rows: a pair left on the old line gets none, by rule |
| `glossmodelchoose.gate.json` | 2026-12-25, a0.8.7 (371db048) | nothing yet | — | empty, until somebody reads how the model's gain changes with the gap |

**Why there is a new line.** On 2026-12-24 the 499 wrong phrases of twelve pairs were taken apart. The translation already held the right
words in 374. In 32 more a usable gloss was there by saying less. In 86 neither the translation nor Parseh knew, and in 7 Parseh's own data
knew better. So the mend was to use the translation better, not to grow the dictionaries. The report is not in the repository.

**The measure.** Phrases come from published books and stories in the text's language (for English texts, three English novels). Two readers
each say *right*, *usable* or *wrong*. "Strict" means that a phrase is wrong if **either** reader says so. "Better / same / worse"
counts only the phrases whose line changed.

**The joint line.** What the rows record:

| pair | right / usable / wrong, old → joint | set |
|---|---|---|
| es-en | 84/32/34 → 91/44/15 | 150 phrases; 25 wrong ones mended, 6 broken |
| it-en | 85/42/23 → 101/31/18 | 150 phrases of a novel not used in development |
| en-ca | wrong 27 → 11 | 150 development phrases, one translator (NLLB) |
| ca-en | wrong 37 → 37 | one translator; kept on the old line |
| en-ja, en-zh, en-it | "no gain measured", without figures | kept on the old line |

For the other joint pairs the file says "the new line measured better" without the old line's figures.

***Similar*.** Measured on fresh sentences, only the changed lines read:

| pair | better / same / worse | strict wrong | decided |
|---|---|---|---|
| fa-en | 35/26/5 | not in the file | on |
| tr-en | 36/36/17 | not in the file | on |
| hi-en | 21/16/8 | not in the file | on |
| de-en | 27/28/9 | 15 → 6 | on |
| ar-en | 38/38/16 | not in the file | on |
| ja-en | 17/23/6 | 12 → 7 | on |
| fr-en | not in the file | 4 → 5 | off |
| en-tr | 25/31/12 | 16 → 8 | on |
| en-es | 15/19/15 | 5 → 10 | off |
| en-ar | 26/27/24 | 10 → 11 | off |
| en-fa | 26/35/18 | 22 → 19, but only 1.4 better to 1 worse | off |

The English-text sets were 391 phrases a pair. The bar was: at least twice as many better as worse, and wrong not rising.

**The quality rows** (right / usable / wrong):

| pair | chunks | r / u / w | pair | chunks | r / u / w |
|---|---|---|---|---|---|
| fa-en | 450 | 210/166/74 | en-fa | 150 | 72/51/27 |
| tr-en | 150 | 66/60/24 | en-tr | 150 | 93/34/23 |
| hi-en | 150 | 65/59/26 | en-hi | 150 | 83/39/28 |
| de-en | 300 | 173/95/32 | en-de | 150 | 101/38/11 |
| ar-en | 150 | 58/60/32 | en-ar | 150 | 97/37/16 |
| ja-en | 150 | 60/57/33 | en-ca | 150 | 92/47/11 |
| zh-en | 150 | 54/58/38 | en-es | 150 | 114/28/8 |
| fr-en | 150 | 111/31/8 | en-fr | 150 | 101/32/17 |
| it-en | 150 | 101/31/18 | es-en | 150 | 91/44/15 |

They were measured before two later mends of the engine. One, of 2026-12-26 (a sentence that is one dictionary unit keeps the dictionary's
meaning), changed 2 of 80 Turkish sentences and none of the other pairs'. They were not measured again.

**The chooser**, on 736 development phrases of eleven pairs (Persian was not among them): strict wrong 129 → 84, about 25 seconds an
answer.

Not recorded: who the readers were beyond "AI readers"; a reading by a native speaker. The scripts that drew the sentences and shuffled
the lines are not in the repository.

## 4. Making one for a new language

Say the language is `xx` and the pair `xx-en`. No code changes.

1. See which translators have the pair: [the pins' page](pins.md). Two that run on the computer, and the row needs no
   `translators`. One, and the row must say `"translators": 1`, and must have been **measured** with one. None, and the pair stays on the
   old line. A pair without English has only NLLB.
2. Leave the pair without a row at first. Install the parts and gloss 60 to 150 phrases of a published text.
3. Gloss the same phrases with `PARSEH_JOINT=1`. Have two readers judge both, not knowing which is which.
4. Where the joint line is at least twice as often better as worse, and wrong does not rise, add the row with `why` and `measured` filled in.
   With two translators the test wants the words "needs both translators for this pair" in `why`.
5. Do the same with `PARSEH_SIMILAR_CHOICE=1` before setting `similar`.
6. Only then add a row to `glossquality.json`, with the parts that were installed and the counts of the finished line. Add the pair to the
   list `PAIRS` in `tests/test_glossquality.py`.
7. Leave the gate alone.

Run `python3 -m unittest tests.test_glossing tests.test_glossquality tests.test_glossladder` and `python3 tests/smart/run.py glosses-job`. Start Parseh again.
Open a book or video of the pair and its *Gloss with…* sheet: the sentence with your counts is there when the parts are installed.
Without one of them, Settings → Reading help names it on the card *Install what this pair needs*.

The type of language changes nothing in the form. It changes how a set is drawn: for a language without spaces the phrases come from
Parseh's own cutting, so read a few first and check that they are phrases.

## 5. Enlarging one language's file

Here to enlarge is to measure: a pair that has no row, a switch that is off because nobody tried, a row older than the engine. Use text on
which nothing was built, and say in `measured` what it was, so that nobody measures the same thing twice. A development set is for
finding faults, not for the row, though some rows of today are on development sets and say so.

`PARSEH_JOINT`, `PARSEH_SIMILAR_CHOICE`, `PARSEH_SIMILAR_MARGIN` and `PARSEH_CHOOSE_GATE` change one thing for one run.
`tests/test_glossmodel.py` holds the chooser and its gate.

### What is left, language by language

- **Catalan into English** is on the old line: with one translator there is nothing to choose between, and the two lines tied at 37 wrong.
  Mend: a second Catalan translator that runs on the computer. quickmt has none; the page's own translator and OPUS-MT have Catalan but run in the page
  or in the app, where the engine does not ask them. None was ordered.
- **English into Japanese, Chinese and Italian** are on the old line: no gain was measured. No cause is recorded.
- ***Similar* was never measured** for es-en, it-en, en-ca, en-hi, en-de and en-fr. For zh-en it is off and the file gives no figure.
- **English into Persian**: *similar* mends more than it breaks, but under the bar. A larger set would settle it.
- **Every language**: no row for a pair without English; no row for a variety; the gate is empty.
- **The notes of seven English-text rows** still say "similar off until eval-c's row". For en-es, en-ar, en-tr and en-fa it has been
  measured since, as `measured` says.

## 6. Which languages have it

Every language Parseh ships has a row with English in both directions in `glosspairs.json`. In `glossquality.json` four pairs have none
(ca-en, en-ja, en-zh, en-it), by the rule that a pair left on the old line gets no row. The table counts pairs, not quality.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | line: into en; measured: into en |
| Arabic | `ar` | line: into en; measured: into en |
| Italian | `it` | line: into en; measured: into en |
| Japanese | `ja` | line: into en; measured: into en |
| French | `fr` | line: into en; measured: into en |
| German | `de` | line: into en; measured: into en |
| Turkish | `tr` | line: into en; measured: into en |
| English | `en` | line: into es, ca, ar, tr, hi, fa, de, fr, ja, zh, it; measured: into es, ca, ar, tr, hi, fa, de, fr |
| Hindi | `hi` | line: into en; measured: into en |
| Spanish | `es` | line: into en; measured: into en |
| Chinese | `zh` | line: into en; measured: into en |
| Catalan | `ca` | line: into en |

Without one: none.
<!-- languages:end -->
