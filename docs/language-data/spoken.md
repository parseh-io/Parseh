# Spoken Persian

Persian is written in two ways. A book writes می‌روم "I go"; a message or a film's captions write میرم. The dictionary has the
first and not the second. These files say which formal word a spoken spelling stands for, and how a formal word is said in
everyday Tehran speech. With them a learner who taps دیگه in a video gets دیگر "other, any more", with the note that it is the
spoken form; without them the tap finds nothing.

## 1. What it is, and who reads it

There are three tables and a licence. Two tables go from the spoken spelling to the formal word (`fa.spoken.words.tsv` for whole
words, `fa.spoken.verbs.tsv` for the stems of verbs). The third, `fa.spoken.say.json`, goes the other way: from a formal word to
its everyday sound. The rules that use them, such as which endings may be peeled off a word, are in the `spoken` section of
`fa.lookup.json` ([lookup rules](lookup.md)).

**From spelling to word.** `lib/spoken.py` reads them. `rules` looks for a `spoken` section in the language's lookup rules, and
loads the tables that section names under `tables` and `verbs`. `look_up` in `lib/lookup.py` runs this pass for every word of a
language that has the section. `lib/spokenverb.py` takes verbs apart by the verb table, `lib/spokenpeel.py` peels endings,
`lib/spokensound.py` tries changes of sound. A spoken reading is offered only if the dictionary has the formal word.

**From word to sound.** `_say_table` in `lib/wordsound.py` reads the third table, and `fa_spoken` answers with a sound. It also reads the
word table backwards: a formal word gets the `say=` sound of its spoken twin. `lib/wordgen.py` puts that sound in the exercises of
the Words door.

Other readers:

- `_fa_past_stems` in `lib/glossendings.py` takes the spoken past stems from the verb table, so that خوندم is named as a past;
- `lib/lookupassist.py` gives the analyzer the formal spelling of a spoken word;
- `lib/resolve.py` lets the pass read a page of the Persian Wiktionary, as its last step;
- `lib/wordpack.py` asks the pass about words the dictionary's own forms do not know, when a practice pack is built;
- `lib/asrdictionary.py` uses the pass when an automatic transcript is checked;
- `lib/notices.py` shows the credit to Hazm.

A video's page tells the look-up that its text is speech. A book's page does not. Some rows count only in the first case.

A language with no such files loses nothing it had: `rules` answers nothing, a text is read as written, and no spoken sound is offered.
Every language but Persian is in this state. A variety is the other way of handling speech that differs from writing: Arabic's dialects
have dictionaries and lookup rules of their own ([lookup rules](lookup.md)), not these tables.

All the tables are read once, so a change is seen when Parseh is started again. A practice pack already built keeps what it was
built with, and is not reported as out of date; build it again to have the change.

## 2. The form, field by field

### `fa.spoken.words.tsv`

Tab-separated, with a header row. A line that starts with `#` is a comment. One row is one spoken word or phrase.

| column | what it is |
|---|---|
| `spoken` | the word as speech writes it |
| `formal` | the formal word it stands for |
| `kind` | `word`; `phrase` (several words); `formula` (a fixed expression with a meaning of its own); `cv` (the spoken first part of a compound verb: نیگا کن for نگاه کن); `standalone` (a word speech has and writing has not: its gloss is the answer); `policy` (a word the dictionary has, that speech also reads another way) |
| `flags` | see below, parted by commas |
| `gloss` | the meaning in English. Required for `standalone` and `formula` |
| `note` | the reason in words, where "spoken for X" is not enough |
| `src` | `hazm` (from Hazm's list, checked), `note` (from Parseh's own specification), `own` |

| flag | what the code does with it |
|---|---|
| `certain` | only speech writes this: it is also evidence that the words beside it are speech |
| `show=always`, `show=spoken`, `show=never` | whether the spoken reading stands beside a direct dictionary answer for the same spelling. Without the flag: never |
| `likelier=spoken` | in speech, the spoken reading comes first |
| `needs=spoken` | the row counts only where the text is known to be speech (ب for به) |
| `small` | in a text not known to be speech, the spoken reading is one small closed row |
| `glue` | the word may be found written onto its neighbour (اون, اینا). The file's header does not describe this one |
| `whole` | endings are never peeled down to this word |
| `verb` | the formal word is meant as a verb form |
| `with=` | for `cv`, the light verb |
| `pos=` | the part of speech of a `standalone` word |
| `say=` | how the word is said, where no rule gives it |

A row whose formal word is not in the dictionary has no effect, except `standalone` rows. Two real rows (the columns are parted by tabs in the file):

```
یه	یک	word	certain,say=ye			note
اگه	اگر	word	certain,say=age			hazm
```

### `fa.spoken.verbs.tsv`

One row is one verb.

| column | what it is |
|---|---|
| `infinitive`, `past`, `present` | the formal infinitive and its two stems |
| `spoken_present`, `spoken_past` | the spoken stems that differ, with a bar between them |
| `formal` | what the formal tables do irregularly: `subj=`, `neg=`, `neg_past=`, `imp=`, `negimp=` |
| `flags` | `bare` (a present with no می: داره), `light` (a subjunctive with no ب, in compounds), `pre=` (the preverb the stems stand behind), `spoken_imp=`, `mi_stem=`, `mi_past=` (spoken forms that are words of their own) |
| `src` | `note`, `hazm`, or both |

```
گفتن	گفت	گوی	گ|گو		imp=بگو;negimp=نگو		note+hazm
```

Endings and prefixes are not in the table: they are in `lib/spokenverb.py`. So are the regular changes, which need no row: the endings
-*e*, -*in*, -*an* for -*ad*, -*id*, -*and*, and the *u* of رسوند for رساند.

### `fa.spoken.say.json`

| key | what it is |
|---|---|
| `verbs` | a formal present stem → its written sound and its spoken sound. The code compares the sounds; the stem in letters is for the person who edits |
| `endings` | the person endings that change: *ad* → *e*, *and* → *an*, *id* → *in*. Used only after *mi-* or *nemi-* |
| `vowel_stems` | how a stem ends when no rule may be used. می‌آید is said *miyād*, not by the rule, so it is given no spoken sound |
| `enclitics` | the "your" and "his, her" written onto a word: *at* → *et*, *aš* → *eš* |
| `words` | a formal word → its spoken sound, before anything the word table says. Empty today |

```json
{"verbs": {"گوی": ["guy", "g"], "شو": ["šav", "š"]}, "endings": {"ad": "e", "and": "an", "id": "in"}}
```

Keys that begin with an underscore are notes and are never read.

### `fa.spoken.HAZM-LICENSE.txt`

The licence of Hazm, whose lists part of the two tables come from. It has to travel with them. No code reads its text.

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `fa.spoken.words.tsv` | 2026-10-13, a0.5.1 (70a7087a); enlarged 2026-11-02, a0.6.0 (d71b2f33) | a written specification of colloquial Persian, and Hazm's list of informal words. Today 720 rows: 485 `note`, 235 `hazm` | an AI model. Hazm's pairs were checked one by one. Evidence: the 757 cases of the test, then the real dictionary | when every case of the test passed |
| `fa.spoken.verbs.tsv` | the same two days; the row درآمدن on 2026-12-22, a0.8.7 (6bc50aca) | the same specification and Hazm's list of informal verbs. Today 86 rows: 45 `hazm`, 22 `note`, 19 both | an AI model; the same evidence | the verbs of the two sources |
| `fa.spoken.say.json` | 2026-12-18, a0.8.5 (170e12c9) | the stems of the verb table; endings and enclitics from Thackston, *An Introduction to Persian*, and Windfuhr, *Persian Grammar* | an AI model wrote it; a second one, which had not, read 100 of the spoken sounds | after the second reading: 88 right, 12 wrong |
| `fa.spoken.HAZM-LICENSE.txt` | 2026-10-13, a0.5.1 (70a7087a) | Hazm's repository | a copy, with a few lines in front that say what was taken | complete |

**The word table.** Its first version had 417 rows. 282 of them came from the 350 pairs of Hazm's `iwords.dat`; 56 pairs that change nothing were
left out, and 13 were dropped by hand as wrong or unsafe. The other rows are closed sets: pronouns, question words, numbers, fixed
expressions. The specification leaned on three published descriptions: Hazm's lists, the "Diglossia Rules" of the University of Texas's Persian
Online, and the paper by Tajalli, Shamsfard and Kalantari on an informal-formal Persian corpus, of which only the description was used and none of the data.
Regional dialects, Dari, Tajik, Persian in Latin letters and typing slips were left out on purpose.

**What the real dictionary showed.** The table was first written against a small dictionary made for the test. Asked of the real one (about
17,000 headwords) on 2026-11-02, only 399 of the 757 cases passed. The mends of that day brought all 757 back. So a new rule must be tried on a real
dictionary, not only on the test's.

**Is the right word first?** `tests/analysis_bench.py` has sentences judged by one person and never used for the rules. With the dictionary alone the
right word was first for 79 % and present for 84 %; with this pass, 90 % and 97 %; with the analyzers as well, 92 % and 97 %. The sample is small:
a word or two is noise.

**The spoken sounds.** In the first reading 64 of 100 were right. 32 of the 36 wrong ones were one fault: به was given the sound of بهشون. A
contraction that carries an ending its formal word has not is now left out, and the second reading gave the 88.

How often a rule finds a spoken reading where there is none: not recorded.

## 4. Making one for a new language

First ask whether the language needs it. It does when speech is *written* differently from the standard and the dictionary has only
the standard. If the spoken language has a Wiktionary dictionary of its own, make it a [variety](../languages.md) instead.

1. Write down the differences with their conditions, before any table: sounds, endings, verbs, words. Mark what only speech writes
   and what is also an ordinary word.
2. Put a `spoken` section in the language's lookup rules, modelled on that of `lib/lang/fa.lookup.json`. `tables` and `verbs` name your tables; the reasons
   shown to the learner go in `text`. With the section there, the look-up runs the pass.
3. Make `<code>.spoken.words.tsv` with the words that change most often, `certain` where only speech writes them. Copy the header lines of the Persian file.
4. Make `<code>.spoken.verbs.tsv` if the language's verbs change. An uninflected language can leave out this table and `verbs`.
5. Read "Not yet a file alone" below: verbs, endings and sounds need code.
6. If you copy from a list, put its licence beside the table and add the credit in `lib/notices.py`.

A language written without spaces needs more: `lib/lookup.py` runs the pass only where words are parted by spaces. The direction of
the script makes no difference.

It works when a test of your own, made like `tests/test_fa_colloquial.py` with the cases in a folder like `tests/fixtures/fa_colloquial/README.md`
describes, passes, and when tapping a spoken word in a video shows the formal entry with its reason.

## 5. Enlarging one language's file

**Find what is missing.** Take captions of ordinary speech and list the words for which the look-up finds nothing, or finds a wrong
word first. A word that changes by a rule should not become a row. A row is for a word no rule reaches.

**Take care with a spelling that is also a word.** Use `certain` only when formal writing never has it. Otherwise add a `policy` row, and choose with `show` when the
spoken reading appears.

**A past the dictionary does not list comes before speech's reading.** Half of Persian's verbs have no table in Wiktionary, so `پوسیدم` is found by a rule that
rebuilds the infinitive (`add` in the affix rules). Where that makes the very headword of a verb, the word stands as firmly as a listed form (`Rules._rebuilt`):
`پوسیدن` first, `پوسیده` with the copula second. Two lists say where that is not so. An infinitive that is only how speech says another verb's (اومدن, فرسادن)
belongs in the verb table, by its `spoken_past`. `unsaid_verbs` in the `spoken` section names rare verbs one of whose pasts is, letter for letter, an everyday word of
speech (خستم, I am tired; نگند, they don't say; سهست, it is three): there speech's reading stays first, on every page. Add to it by the count its note gives, not for one sentence.

**Run the tests.**

```
python3 -m unittest tests.test_fa_colloquial
python3 tests/test_fa_colloquial.py --report
python3 -m unittest tests.test_words_transliteration tests.test_words_line_spoken_a087
python3 tests/smart/run.py dictionary-spoken
```

The first one also checks the shape of the tables: no row twice, no row that changes nothing, a known `src`. It asks Wiktionary's own entries too, those kept in
`tests/small`: a word it never asked before is not there (`tests/README.md`, *What is installed*, says how they are cut again). `python3 tests/analysis_bench.py <analysis folder> <dictionary folder> fa-spoken` gives the measure of part 3, and
`fa-holdout` the one on the sentences kept apart. Do not write rules for a sentence you find in the second.

**For a new rule**, as [the index](README.md) says: put it behind a switch, and have the answers with and without it compared, on text it was not written from, by readers who
do not know which is which. Keep it if it is better at least twice as often as worse and wrong answers do not rise. A single row needs only the tests. For a
sound, `RULE_TRANSLIT_SPOKEN` and `RULE_TRANSLIT_SPOKEN_FORMS` in `lib/wordgen.py` are the switches that exist.

### What is left, language by language

- **Persian**
  - The colloquial infinitive with ه (گرفتنه, اومدنه) has no rule.
  - A spoken را written onto a word (-و) can split a word that is whole: پیشرو, شودو. The mend that was proposed: never split a word that has an
    entry as it is written, or that the sentence's analysis reads as a name.
  - دوتاشون is read as دو تا and loses its ending.
  - A letter typed for its neighbour on the keyboard is not found through an ending (کفتم for گفتم).
  - Where an ending has two readings the order can be wrong (گوشیمو, شمارتو).
  - 12 of the 100 spoken sounds read last were wrong. The change of -*ān* to -*un* is taken only from listed words, never by rule, because
    many words keep their *ān*.
- **The other languages**: nothing is recorded as wanted.

## Not yet a file alone

The look-up reads the tables of any language. The following does not.

- `lib/wordsound.py`: `_fa_say` asks for `fa` and for `fa.spoken.words.tsv` by name; `fa_spoken` has می and نمی and the endings ت and ش in
  its code; `fa_spoken_after` has است and را. Smallest change: give `_fa_say` and `fa_spoken` the language's code, and put the prefixes
  (`_FA_PREFIX`) and the two words in the say table.
- `lib/wordgen.py`: `spoken_form_sound` stops unless the language is `fa`; `_SPOKEN_PIECES`, `_SPOKEN_CLITIC_ENDS` and `_SPOKEN_VERB_ENDS` are
  Persian tables. Smallest change: move the three to the say table and stop when the table is empty instead.
- `lib/spokenverb.py`: `PRESENT_ENDINGS`, `PAST_ENDINGS`, `IMPERATIVE_ENDINGS`, and the prefixes می, ب, ن in the code. Smallest change: move them to the
  `spoken` section.
- `lib/spoken.py`: number words and several masks are written in the Persian script. A new language leaves the sections that use them (`digits`,
  `tanwin`) out of its own `spoken` section until they are moved.
- `lib/glossendings.py`: `_fa_past_stems` opens the Persian verb table by name. Smallest change: the code as an argument.
- `lib/glosssound.py`: `_SPOKEN_OBJECT`, the spoken را in a sound line, is Persian. Smallest change: the say table again.

## 6. Which languages have it

Only Persian. For most languages the dash is right, not a gap: their speech is written as the dictionary writes it. Arabic's spoken
varieties have dictionaries and rules of their own instead.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.spoken.HAZM-LICENSE.txt`; `lib/lang/fa.spoken.say.json`; `lib/lang/fa.spoken.verbs.tsv`; `lib/lang/fa.spoken.words.tsv` |
| Arabic | `ar` | — |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | — |
| English | `en` | — |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | — |
| Catalan | `ca` | — |

Without one: `ar`, `it`, `ja`, `fr`, `de`, `tr`, `en`, `hi`, `es`, `zh`, `ca`.
<!-- languages:end -->
