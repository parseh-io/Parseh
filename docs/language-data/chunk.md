# Chunking rules and grammar-word classes

When a text is added and "sense groups" is asked for, Parseh cuts each sentence into the short pieces a reader meets one at a time, each with its gloss. This file tells it how the phrases of one language hold together. A learner sees the result as the chunks of a book or of a video: `The old man | wound the clock`, not `The old | man wound the clock`. The same file lists the language's grammar words (articles, prepositions, auxiliaries), which the glossing treats as words that need no meaning of their own.

## 1. What it is, and who reads it

One JSON file for a language, `lib/lang/<code>.chunk.json`. No code has to change for a new one.

| reader | what it takes |
|---|---|
| `lib/chunker.py`, `rules` | the whole file, for the cut. `lib/draft.py` calls it for every new book, chapter and video |
| `lib/glossunits.py`, `grammar_words` | `function_words`: a word in it is a grammar word with that class. The glossing, the glossing model's checks, the word stores and the dictionary panel's units (`lib/lookupunits.py`) all ask this function |
| `lib/glossunits.py`, `_light_verbs` | `light_verbs`: which verb makes a compound verb with the noun before it |
| `youtube/lib/tidy.py`, `_rules` and `_question_words` | `question_words`, `question_any`, `question_mark`, `full_stop`, `closing`, and `verb_final` through the chunker: how an unpunctuated transcript is made into sentences |
| `lib/glossown.py`, `small_words` | `function_words` of the language the *glosses* are written in: words not counted when two glosses are compared |
| `lib/newlang.py` | copies a related language's file when a language is added with `--like` |
| `lib/langprompts.py`, `prompt` and `intake` | shows a file as a model to a chatbot, and checks and saves the answer |
| `lib/langfeatures.py` | whether the file is there, for the Languages page |

**The chunker asks in this order:** the writer's punctuation; this file's lists; the installed dictionary's parts of speech for every other word. Japanese and Chinese are cut between the words their analyzer finds (SudachiPy, pkuseg) and by its parts of speech; without the analyzer, by this file's characters. If the person has turned on the analyzer's help (Settings → Linguistic analysis), a spaced language also takes a few joins from the parse. The rules themselves are explained at the top of `lib/chunker.py`, and in [docs/languages.md](../languages.md), §12.

**A language without the file:**

- *Spaced, no dictionary:* the text is cut at its punctuation and nowhere else, and the page says why (`phrase_short`).
- *Spaced, with a dictionary:* it is cut by parts of speech, but as if the language put the adjective before the noun and the adposition **after** it. These are the defaults in `_gap`, and they are wrong for any language with prepositions. So the first two keys below are worth writing for every language.
- *Unspaced:* the dictionary's word list cuts it with the same defaults, or, with no dictionary, every sentence stays whole.
- No word gets a class from this file. The other lists `grammar_words` reads still count: [grammar.md](grammar.md), [lookup.md](lookup.md), and the "Never gloss" list of the [conventions](conventions.md).
- An unpunctuated transcript gets full stops and no question marks.

**A variety** (Egyptian, `ar.egy`) has a file of its own. `rules` reads it first and the language's after it: `function_words` are joined under the same headings, other lists are put in front of the language's, and any other key of the variety replaces the language's. `grammar_words` and `_light_verbs` get the same joined rules. The join is one function, `variety_first`, which [the extra grammar words](grammar.md) use too.

**When a change takes effect.** Each reader keeps the file in memory, so restart Parseh. Text already cut is never cut again: a change shows only in new text. No Words pack is made stale by it. The words already compiled for the glosses are compiled again as they are next asked for ([what that costs](README.md#words-compiled-for-the-glosses)).

## 2. The form, field by field

Every key is optional. Words are compared folded, as in a dictionary search: case, vowel marks and joiners do not matter.

### Any spaced language

| key | what the code does with it |
|---|---|
| `np_head` | `"initial"`: the noun comes first and the adjective follows it (la casa grande). `"final"`: the adjective comes first. An adjective is joined to its noun on that side |
| `adposition` | `"before"`: prepositions, joined to the word after. `"after"`: postpositions, joined to the word before. Without the key: after where `np_head` is final, before where it is initial |
| `verb_final` | `true` where the verb ends the clause: a noun leans towards the verb after it, and a noun after a verb starts a new chunk. The transcript tidier ends a sentence at such a verb |
| `bind_forward` | regular expressions tried on the word as written. A match is never the end of a chunk: the Persian ezafe `ِ$`, Spanish `me te se`. Tried after the rules for the grammar classes, so it cannot change what a listed preposition or conjunction does |
| `min`, `max` | the fewest and the most words of a chunk. They are a preference: a smaller piece joins a neighbour, a longer one is split at its weakest place, never at a join. 2 and 5 where not said (1 and 4 for an unspaced language) |
| `function_words` | the grammar words, by class (below). When a language has this list, the dictionary is no longer believed about these classes |
| `ties` | adpositions that hold a noun to the noun before them instead of opening a phrase: a pound **of** apples |
| `particles` | adpositions that can also be a verb's particle: gave **up** |
| `elisions` | what is written into the front of the next word: `l'`, `dell'`. The token is then an article to the word before it and a noun to the word after |
| `enclitics` | an object: what is written into the end of a word, with its class: `{"n't": "NEG", "'ll": "AUX"}` |
| `closing` | the particles that end their phrase, so that a cut follows: Persian را. The tidier uses it too: a verb followed by one does not end the sentence |
| `light_verbs` | regular expressions, matched on the folded word: the verbs that make a verb of the noun before them (فکر کردن, teşekkür etmek). The pair is not cut, and the glossing may take it as a compound verb |
| `units_hold` | `false`: a compound verb, an idiom or a name that the glossing finds in the sentence does not forbid a cut inside itself. Anything else, or no key: it does, with the analyzer and without it. No shipped file sets it |
| `unit_reach` | how many words such a unit may span and still forbid the cut. 5 where not said (`UNIT_REACH`). No shipped file sets it |
| `units_apart` | expressions of the dictionary whose words, in a sentence, are mostly two things: French `pas que` (je ne veux **pas \| que** tu viennes). Read only where no analyzer helps, which would tell |
| `abbreviations` | an object of three lists, each word without its full stop: `titles` (Mr, Prof), whose stop ends no sentence before a name; `never_last` (e.g, z.B), which always have something after them; `before_number` (No, pp), before a number. One rule reads them (`chunker.never_ends`), for a book's sentences, a video's lines and a phrase. Where nobody says the language, every file's words count |

The classes of `function_words`:

| heading | words |
|---|---|
| `DET` | articles, demonstratives, possessives |
| `NUM` | numerals |
| `ADP` | prepositions, postpositions |
| `CONJ` | conjunctions, and the words that open a clause; a cut goes before them |
| `PRON` | pronouns |
| `AUX` | auxiliaries, in each of their forms |
| `NEG` | negations |
| `PART` | leans on the word before it (را, Turkish `mi`) |
| `PREF` | bound to the verb after it (می, `to`) |
| `ADV` | adverbs |
| `INTJ` | a word that is a whole utterance (`yes`); it may be a chunk alone |

A word may stand under several headings. `_in_context` then chooses by its neighbours (`that man`, `that he`, `that is`), and the order of the headings decides when they say nothing.

### The transcript tidier alone

| key | what the code does with it |
|---|---|
| `question_words` | a sentence that opens or ends with one gets a question mark |
| `question_any` | the ones that can only ask (هل, آیا): a question mark wherever they stand |
| `question_mark`, `full_stop` | the marks to print. Where not said they go by the script: `。？`, `।?`, `.؟`, else `.?` |

### A language written without spaces

| key | what the code does with it |
|---|---|
| `marks` | punctuation that ends a clause: always a cut after it |
| `closes` | particles or marks after which a cut may come when a content word follows |
| `opens_content` | one regular expression: what a content word begins with |
| `firm` | those of `closes` after which pieces are not joined again (the topic, the subject), save for the last piece |
| `max_chars` | past this many characters a `closes` cuts even without a content word after it. 12 where not said; Chinese sets 999, which means never |
| `grow_to` | neighbouring pieces are joined while together they have at most this many characters |
| `hold` | rows of particle + predicate that are never cut apart (below); with the analyzer only |
| `hold_pos` | the analyzer's name for a particle, needed by `hold` |
| `negation` | the dictionary forms of the negative, used by `hold` and `neg_adverbs` |
| `binds_back` | pairs of the analyzer's first two part-of-speech fields: such a word stays with the one before it |
| `neg_adverbs` | adverbs whose meaning needs a negation later in the clause: then never a chunk alone |
| `whole_entries` | a cut never falls inside a dictionary word of up to this many characters |

A row of `hold` has `particle` (as written) and one of `then` (the dictionary forms the next word may start with) or `negated: true` (the next word carries a negation). It may add one condition on the word before: `after_sub` (the analyzer's third field), `after_prefix`, `after_said` (as written), `after_lemma`.

`marks` or `closes` send an unspaced language down its own road. `np_head`, `adposition`, `bind_forward`, `min` and `max` are then read by nothing: in `ja.chunk.json` and `zh.chunk.json` they are only a description.

Keys that begin with `_` are notes and are never read, inside `function_words` too.

A whole small file, `hi.chunk.json`:

```json
{
  "_comment": "How this language's phrases hold together, for lib/chunker.py. Optional, like every file of this name.",
  "np_head": "final",
  "adposition": "after",
  "_why": "Hindi puts the adjective before its noun (बड़ा घर) and its POSTpositions after it (घर में) -- so a postposition closes the phrase it follows rather than opening one.",
  "bind_forward": [],
  "min": 2,
  "max": 5
}
```

A row of `ja.chunk.json`'s `hold`: `{"particle": "に", "then": ["なる"], "after_prefix": ["お", "ご"]}` keeps おわかりに with ならない.

## 3. How each file was made, and where it stopped

"First commit" is b1f8ceb4 (2026-09-21), into which all earlier history was folded: for what is older only the file's own notes speak. Who wrote those files, and in which version, is not recorded.

| file | made | from what | evidence | where it stopped |
|---|---|---|---|---|
| `en.chunk.json` | before the first commit | the closed classes written as lists; no source named | the cut of the fixtures (below) | no rule recorded |
| `it.chunk.json` | before the first commit | the same; the note says which dictionary readings were wrong (`la`, `era`) | the same | no rule recorded |
| `fa.chunk.json` | before the first commit | the same, with [the Persian conventions](../lang/fa.md) for the ezafe and the light verbs | the same | no rule recorded |
| `tr.chunk.json` | before the first commit | the same, with [the Turkish conventions](../lang/tr.md) | the same | no rule recorded |
| `ja.chunk.json` | before the first commit; `hold`, `hold_pos`, `binds_back`, `negation`, `neg_adverbs` in a0.8.7 (0127d4a5, 4d78201d, 7690ef5b, 2026-12-25) | the particles, by the notes; the a0.8.7 keys from chunks that read wrong in development texts, and then in a fresh one | below | after the second fresh read, with nothing worse |
| `zh.chunk.json` | before the first commit; `whole_entries` in a0.8.7 (d598692c, 2026-12-25) | punctuation and three sentence particles; 了 着 过 were tried and refused, with the sentences, in the file's note | below | a word the dictionary lacks (走不动) and a split idiom (中了…的意) are not reached |
| `ar.chunk.json` | before the first commit; `units_hold` in a0.8.7 (351583d2, 2026-12-24), taken out in a0.8.11 | the order of words, and question words | below, for `units_hold` | no function words: a gap |
| `es.chunk.json` | before the first commit | the order of words, and the pronouns before a verb | one sentence cut with and without the line, in the note | no function words: a gap |
| `fr.chunk.json` | before the first commit | the order of words | not recorded | no function words: a gap |
| `de.chunk.json` | before the first commit | the order of words | not recorded | no function words: a gap |
| `hi.chunk.json` | before the first commit | the order of words | not recorded | no function words: a gap |
| `ca.chunk.json` | a0.6.1 (1129e666, 2026-11-03) | Spanish's, copied with `newlang.py --like es`, then "read for Catalan"; the weak pronouns are its own | not recorded | no function words: a gap |
| `ar.egy.chunk.json` | a0.6.3 (78f54fcf, 2026-11-22; question words eb6ba60c, the same day) | the reference grammars named in its `_sources` | the bench below | "only the closed classes the grammars agree on" |
| `ar.lev.chunk.json` | the same | the same | the same | the same |
| `ar.gulf.chunk.json` | the same | the same | the same | the same |
| `ar.mor.chunk.json` | the same | the same | the same | the same; لي is left out because it is also "to me" |

**English, Italian, Persian, Turkish, Chinese: the fixtures.** The cuts of this repository's own hand-made chunks were compared with the chunker's. Agreement of the boundaries (F1), before and after the lists: English 0.67 → 0.92, Italian 0.69 → 0.90, Persian 0.62 → 0.75, Turkish 0.81 → 0.83. Chinese: 0.84 by punctuation alone, 0.98 with pkuseg's tags. The figures are in [docs/languages.md](../languages.md), §12; the script that made them and the number of sentences are not recorded. These texts were known while the lists were written, so the figures say little about a new text.

**Why the six thin files stayed thin.** In a0.8.7 lists of grammar words were made for French, Spanish, Catalan, German, Hindi, Arabic, Japanese and Chinese from an analyzer's tags. Used as `function_words`, they changed the cut of 35 to 63 % of the sentences of the six spaced languages, and a reader of 20 changed cuts preferred the old one 10 times, the new one 6 times, neither 4 times. So the lists went into a file the chunker does not read, [grammar.md](grammar.md), and the chunk files went back to what they were (3bfe5dea, 2026-12-24).

**The dialects.** The sentences of `tests/fixtures/arabic-dialects/phrases/` were cut by hand *before* the lists were written, by an AI agent, not by a native speaker. Cuts that fell where the hand put them (a0.6.3): Moroccan 1 of 8 with its list, then 4 of 8 once the dialect's dictionary was read too; Egyptian 8 of 11; Levantine 5 of 9; Gulf 5 of 9 with the list, 3 of 9 with the dictionary (2abeb9ab, 2026-11-23).

**`units_hold`** (a0.8.7). On unseen sentences in several languages, holding compound verbs and idioms together was preferred by blind readers 29 times, the old cut 6 times, neither 5 times (Turkish not counted: its texts turned out to be another group's test set). Arabic was the exception: in the last fresh draw the old cut won 4 of its 6 rows. Hence `false`. The cause of one of the four: رحمة الله عليه, held as an idiom, drew the word before it away from its own phrase.

**Expressions and names, without an analyzer too** (a0.8.11). `chunker.wholes` says what of a sentence is one: what the glossing is sure of by the dictionary alone, what the book's or the video's own list of names has, a title and its name. 500 sentences of Tatoeba a language, each with its dictionary and no analyzer: cuts inside an expression the dictionary or a parse finds, before → after: ar 9 → 0, ca 10 → 0, de 9 → 1, en 78 → 58, es 52 → 13, fa 8 → 0, fr 69 → 21, hi 102 → 0, it 9 → 4, tr 18 → 0 by the dictionary; 240 → 92 in all by a parse (what English has left are verbs with a preposition and its noun, `look at | the girls`, which are two things). A sentence is cut anew only where its cut had parted something: on rows read blind for their glosses, the new cut was better 109 times and worse 14 there, and 22 to 20 where nothing had been parted. With that rule, 100 rows of a fresh draw (ten a language: en it fr es ca de hi fa tr ar), read blind: 96 better, 2 the same, 2 worse, and 19 wrong places against 113. Their glosses, read blind too (into English; the English rows into Italian): with two translators 49 better and 4 worse of 56, 12 wrong phrases against 34; with one 70 better and 9 worse of 83, 20 wrong against 53. The lines of a transcript follow the same rule (`youtube/lib/tidy.py`): of 87 lines that changed, with Japanese and Chinese among them, two readers found 71 and 69 better, 3 and 6 worse. Arabic's `units_hold: false` went with it: what had read wrong was a unit drawing the word before it away from its phrase, and a unit's edge no longer draws.

**`abbreviations`** (a0.8.11). Common knowledge of each written language, not copied from a list. Each was looked for in Tatoeba's sentences, and one that ends a sentence there was left out. Japanese, Chinese and Persian have none: they write no such full stop.

**Japanese `hold`** (a0.8.7). Read on 60 sentences of a novel that no rule had been made on (Sōseki, 坊っちゃん). The first read failed: the result was worse in 3 of 5 changed places. The mends were `neg_adverbs` and one in the look-up. On the second read 3 sentences were cut differently, and two blind readers gave 5 answers "better", 1 "same", 0 "worse". That is a small number.

**Chinese `whole_entries`** (a0.8.7). Made for 4 wrong meanings in 150 development sentences, where the cut had parted 决不是, 飞奔著 and 说不出话来. With the rest of that day's Chinese mends it changed the cut of 12 of the 150. It was not read by itself on new text.

## 4. Making one for a new language

1. **Copy a relative's file.** `python3 lib/newlang.py ko --name Korean … --like ja` does it as it adds the language; or copy the file by hand to `lib/lang/<code>.chunk.json`. For prepositions and a noun-first order take `es.chunk.json`; for postpositions and a verb at the end, `tr.chunk.json`; for no spaces, `ja.chunk.json` (particles) or `zh.chunk.json` (none). Without `--like` no file is written.
2. **Write `np_head` and `adposition` first.** They are always known, and they are what most phrases need. Add `verb_final` if the verb ends the clause.
3. **Empty the lists that are the relative's** (`bind_forward`, `light_verbs`, `function_words`), and write the language's own words that are never finished on their own.
4. **Write `function_words`** from a reference grammar's closed classes: a few hundred words, every form of the auxiliaries. Put a word under every heading it can have, the likeliest heading first. Name the grammar in `_sources`. Do this only if you can judge the result: see "Why the six thin files stayed thin".
5. **For a language whose automatic transcripts have no punctuation**, add `question_words` and `question_any`.
6. Give each decision a `_why`. Settings → Languages also offers a text to paste to a chatbot, which writes the file; read what comes back.
7. **Look at some sentences**: `python3 lib/chunker.py <code> "a sentence"` prints the chunks, one a line. Try a sentence with a preposition, one with an adjective, a relative clause, a compound verb, a comma.

What another type of language needs:

- *No spaces:* the keys of the third table. `marks` and `closes` alone give a first cut; a good one needs an analyzer, which is code ([words.md](words.md)) and a function beside `_ja_seam` and `_zh_seam`, since the parts of speech are the analyzer's own.
- *Much inflection:* `light_verbs` as regular expressions on the stem; auxiliaries in every form.
- *Right to left:* nothing special. Write the words as the texts do; vowel marks are ignored in the comparison, but not by `bind_forward`, which sees the word as written.
- *A variety:* only what differs from the language's file.

Checks:

- `python3 -m unittest tests.test_phrase_cut`, `python3 tests/smart/run.py --journeys glosses-programs`, and `python3 tests/smart/run.py core-whole`, whose section "chunker" asserts that the chunks put together are the sentence again. Add a few sentences of the language to the two.
- For a dialect of Arabic also `tests.test_arabic_variety_words`.
- Settings → Languages, the language's row: "Chunking rules" says it is there.
- Add a book with a short pasted text and "sense groups". A preposition stands with its noun, a conjunction opens its chunk, and nothing is one word a chunk.

## 5. Enlarging one language's file

**Finding what is missing.** Cut a page of ordinary prose and read it. Mark each cut that leaves a chunk without an honest gloss of its own. Then ask why: a word given the wrong class goes into `function_words`; a pair that is always one goes into `ties`, `light_verbs` or `hold`. Settings → Linguistic analysis shows one sentence cut without and with the analyzer; `tests/analysis_review.py` prints the same for a list of sentences.

**Before it ships.** This file changes what a learner reads and what is glossed, so a change needs a comparison:

1. Take sentences that the change was not made on, from a source nobody else keeps for a test.
2. Cut them before and after, and keep only those that differ.
3. Have two people or models who do not know which is which say, for each, which is better.
4. The bar of a0.8.7: better at least twice as often as worse. If the glosses are read too, the number of wrong ones must not rise.

No tool for this is in the repository; the one the release used compares two copies of the software and stayed outside. A dialect of Arabic has `python3 tests/dialect_bench.py --chunks`, which counts the cuts against a hand's. Then run the tests of part 4. After a change of `function_words` run `tests.test_glossunits` and `tests.test_glossing` too, because the glossing reads the same list.

### What is left, language by language

- **French, German, Spanish, Hindi, Arabic, Catalan:** no `function_words`, so no `elisions`, `ties` or `light_verbs` either. Without a dictionary they are cut at punctuation only. Mend: lists chosen by hand for the cut, and compared as above; the automatic lists were tried and were not better.
- **French, German, Spanish, Hindi, Arabic, Catalan, Japanese:** the agreement with hand-made chunks was never measured.
- **Hindi:** the file does not say `verb_final`, so the transcript tidier cannot end a sentence at its verb. **Chinese** gives the tidier no cue either.
- **Gulf Arabic:** with the dialect's dictionary, a cut comes before وياي ("with me"), and وايد ("much") is joined to the clause before it: 3 of 9 cuts right, where the list alone gave 5. Mend: a rule in `lib/chunker.py` for a preposition that carries a pronoun and for adverbs of degree, measured on new sentences.
- **All four dialects:** the hand's cuts should be checked by a native speaker.
- **Turkish:** a long title before a long name stays one long chunk. Mend: a rule that cuts at the edge of the held unit, never inside it.
- **Every spaced language:** without the analyzer, an expression whose parts stand apart (Turkish `yardım hiç etmedi`) and a compound verb in a form the dictionary does not list are still cut. The cuts that are left are in the count above.
- **German, Turkish:** a number's full stop (14. Juli, II. Dünya Savaşı) still ends a sentence.
- **Japanese:** an adverb that needs its negation is kept with the next word only; where the negation is several chunks away the first chunk still reads as if it were positive.

## 6. Which languages have it

All twelve languages have a file, and so do the four dialects of Arabic. Six of them (Arabic, Catalan, French, German, Hindi, Spanish) say only how words are ordered: that is a gap, not a choice.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.chunk.json` |
| Arabic | `ar` | `lib/lang/ar.chunk.json` |
| Arabic, Egyptian Arabic | `ar.egy` | `lib/lang/ar.egy.chunk.json` |
| Arabic, Levantine Arabic | `ar.lev` | `lib/lang/ar.lev.chunk.json` |
| Arabic, Gulf Arabic | `ar.gulf` | `lib/lang/ar.gulf.chunk.json` |
| Arabic, Moroccan Arabic | `ar.mor` | `lib/lang/ar.mor.chunk.json` |
| Italian | `it` | `lib/lang/it.chunk.json` |
| Japanese | `ja` | `lib/lang/ja.chunk.json` |
| French | `fr` | `lib/lang/fr.chunk.json` |
| German | `de` | `lib/lang/de.chunk.json` |
| Turkish | `tr` | `lib/lang/tr.chunk.json` |
| English | `en` | `lib/lang/en.chunk.json` |
| Hindi | `hi` | `lib/lang/hi.chunk.json` |
| Spanish | `es` | `lib/lang/es.chunk.json` |
| Chinese | `zh` | `lib/lang/zh.chunk.json` |
| Catalan | `ca` | `lib/lang/ca.chunk.json` |

Without one: none.
<!-- languages:end -->
