# Grammar tables of the glosses

A grammar word (an article, a pronoun, a preposition, a particle) has no single meaning a dictionary can give: what
English says for it hangs on its place in the sentence. Each file here is one language's closed table of those words:
what each one says in English, and under which condition. A learner reading Chinese taps 把 and reads *puts the object
before the verb, of doing something to it*, where the dictionary's first sense is "to hold".

**What the tables do today, plainly.** They write the *vocabulary entry* of a grammar word. The *meaning line* of a
chunk does not read them: the switch for that, `glossing.GLOSSGRAMMAR`, is off, because its last measure passed in
four languages of ten (part 3). The line still takes grammar words from a list in code, `glossphrase.GRAMMAR`.

**This file or `<code>.grammar.json`?** They answer two questions.

| | `<code>.gloss.json` (this page) | `<code>.grammar.json` ([grammar.md](grammar.md)) |
|---|---|---|
| says | what the word **says in English**, and when | **that** the word is a grammar word, and of which class |
| form | rows with conditions | plain lists of words, a list per class |
| read by | the glosser's vocabulary rule | whatever must tell grammar words from words of meaning |
| put a word here when | its dictionary entry misleads, or its English changes with its place | it must not count as a word to learn |

Most grammar words belong in both. A word that is always the same in English and that the dictionary glosses rightly
needs no row here. A word the learner should never get an entry for goes in neither for that reason: it goes in the
"Never gloss" list of [`docs/lang/<code>.md`](conventions.md), which wins over a row here.

## 1. What it is, and who reads it

- `lib/glossgrammar.py`, `table`: opens `lib/lang/<code>.gloss.json`, indexes the rows by every spelling, keeps them in
  memory. Every other function of the module goes through it: `reading` and `grammar` (what the word says here),
  `vocabulary` (its entry), `compounds`, `claims`, `negates`, `checklist`, and `context`, which gathers the facts about
  a word that the conditions ask for.
- `lib/glossing.py`, `_choose`: with `GRAMMAR_VOC` (on since 2026-12-25, commit 8ea029bb) it asks
  `glossgrammar.vocabulary` for every function word, and `_voc` prints the answer. A function word is one that
  `lib/glossunits.py` calls grammar, or that the analyzer tags ADP, DET, PRON, CCONJ, SCONJ or PART. A name never gets
  the table's entry. With `GLOSSGRAMMAR` (off) `_choose_word` would also ask `glossgrammar.grammar` for the word on
  the line.
- `lib/glossunits.py`, `_grammar_compounds`: takes the rows marked `compound` as entries of several words, while
  `GRAMMAR_COMPOUNDS` is on. It is on since a0.8.11.
- `tools/written/clean.py`, `grammar_words`: a tool of the [written database](../written-database.md). It drops every
  word and form of the table from the words to write entries for.

The rule `vocabulary` applies, in order: a word (or its lemma) on the Never gloss list gets no entry; an ending
written apart (Persian های) gets none; else the entry is the table's; where the table says nothing, the dictionary's.

**Only English.** The rows are in English. A text glossed in another language gets the Never gloss list from this
rule and otherwise the dictionary. English as the *text* has no file: its grammar words are `glossphrase.GRAMMAR["en"]`.

**A language without the file** gets an empty table. The Never gloss list still holds; every other grammar word gets
the entry the dictionary's senses give, which for a particle is often wrong. Nothing fails and nothing is said.

**Varieties.** A variety may have a file of its own (`ar.egy.gloss.json`; none is there today). Its rows are read first and
its language's after them, joined as the chunk files are (`chunker.variety_first`), and the engine asks with the variety's
code wherever it asks for grammar words (a0.8.11). The Never gloss list is the language's.

**When a change takes effect.** After a restart: the table is kept in memory (a test calls `glossgrammar.clear()`).
Nothing built holds the table's words, and no stamp covers the file: a gloss already written in a book stays as it is
until it is asked for again.

## 2. The form, field by field

### The top level

| key | what the code does with it |
|---|---|
| `rows` | the table: a list of rows (below). A row without a `word` is skipped |
| `sure` | `true`: a default is not trusted on the meaning line. The last reading of a row, when it has no `when`, is not said there if the row has several readings, or if its class is personal, reflexive, contraction, preposition or postposition. The vocabulary entry still uses it |
| `off` | `true`: every reading of the file is ignored. Only Japanese. The Never gloss list still works, and `compounds` does not look at `off` |
| `governed` | `{verb lemma: [prepositions]}`: with that verb the preposition is part of the verb (Spanish *confiar en*, trust), so the table says nothing about it. Read only where `sure` is true |
| `reflexive_verbs` | verb lemmas whose reflexive pronoun English leaves unsaid (German *sich erinnern*, remember). Used by the condition `reflexive` |
| `persons` | nouns that are people (*Arzt*, *amigo*). Used by the condition `ante_person`, to choose "who" over "that" |
| `proclitics` | small words written onto the next one (Arabic و, ف). A word with no row is looked up again without them |
| `holds` | a compound postposition's first word and the forms that hold it in themselves (Hindi `"के"`: मेरे, उनके …), so that उनके बारे में is found as के बारे में |
| `future` | the lemma of the verb that makes the future (Persian `"خواستن"`, to want): beside another verb its future form says only "will" (خواهم رفت, I will go), and its "not" and its person are the other verb's. A language whose future is an ending, or a verb of another meaning, has no such row |
| `passive` | the lemma of the verb of becoming that makes the passive of the participle before it (Persian `"شدن"`): کشته شد is "was killed" |

The keys that begin with an underscore are notes for people and are never read.

### A row

| field | meaning |
|---|---|
| `word` | the word. It is compared folded: lower case, ’ as ', Arabic vowel marks dropped |
| `forms` | other spellings or forms that this row answers for (*dem, den, des*) |
| `class` | one of `glossgrammar.CLASSES`: article, contraction, personal, reflexive, possessive, demonstrative, relative, interrogative, indefinite, preposition, postposition, case, coordinating, subordinating, particle, negation, auxiliary, copula, question, numeral, measure, adverb, phrase |
| `upos` | the parts of speech the row answers for. Missing: any. German *sein* the verb is not *sein* "his" |
| `say` | the readings, in order (below). An empty list: the row only claims words; the word is said by other code |
| `claims` | the English words a translation may use for it (in: in, into, inside, at). `glossgrammar.claims` returns them; nothing in the glosser asks for them today |
| `entry` | what the vocabulary says for a reading that is unsaid. A string, or `{form: text, "": the rest}` when one row holds many words (Chinese measure words) |
| `inflects` | `{"base", "by", "label"}`: for a form other than the base, names the base and the case, number or gender from the parse. The loader returns it; the vocabulary line does not print it today |
| `by_lemma` | `true`: the row may be reached by the lemma though its class inflects (Hindi रहा (progressive)) |
| `compound` | the row is a preposition of several words: `{"pos": "prep" or "postp", "ezafe": the last word takes the ezafe, "governs": a case}`. `lib/glossunits.py` uses the words and `pos` only; no file gives `governs` |
| `note` | a note for people. Never read |

**Which rows a word reaches.** Its own spelling first, then without a proclitic, then its lemma. The lemma reaches only
classes that do not inflect (`glossgrammar.UNINFLECTED`). So a pronoun's form needs a row, or a place in `forms`:
otherwise *vous* would say "him" through its lemma.

### A reading, an item of `say`

The readings are tried from the first; the first whose `when` holds answers. Put the narrow ones first and the one
without `when` last.

| field | meaning |
|---|---|
| `en` | the English words, the plainest first. The first is said |
| `when` | the conditions; all must hold. Without it the reading always holds |
| `unsaid` | `true`: English says nothing here. A `note` is then required by the test |
| `note` | why. Returned by the loader, printed nowhere |
| `entry` | the vocabulary text for this reading, before the row's |
| `label` | said in place of a word: Persian را gives "(obj.)". A label in brackets is not used as an entry |
| `none` | `true`: here the word is not this row's (German *zu meinen*, the verb). The next row is tried |
| `other` | beside `none`: it is another word altogether, and the dictionary answers. Without it the meaning line would fall back on `glossphrase.GRAMMAR` |
| `claims` | this reading's own claims, in place of its `en` |
| `voc` | `{"base", "label"}` written by hand, in place of what `inflects` would work out |
| `negates` | whether the clause is negative. A row of class negation negates unless this is `false` (French *ne … que*). Only `glossgrammar.negates` reads it, and nothing in the glosser calls that today |
| `frame` | the name of the construction (`ne … que`), for people and for `negates` |

### `when`: the conditions

A value may be a list: any of its items will do. An unknown key never holds, so a spelling mistake silences the
reading; the test catches it. "Head" is the word this one hangs on in the parse.

*These need only the words, and work in every language with a tokenizer:*

| key | holds when |
|---|---|
| `prev`, `next` | the word just before, just after, is one of these |
| `prev_any` | one of these is among the five words before, in the sentence |
| `clause_any` | one of these stands before it in its clause, however far |
| `later`, `not_later` | one of these is, none is, among the next eight words of the sentence |
| `phrase_next`, `phrase_prev` | the words after begin with this phrase; the words before end with it |
| `next_ends`, `next_pre` | the next word ends, begins, with one of these |
| `next_cap` | the next word begins with a capital |
| `cap` | this word has a capital and does not open the sentence (German *Sie*) |
| `first` | it is the sentence's first word |
| `clause_first` | the same, or it stands right after a clause's punctuation |
| `after_punct` | a clause's punctuation stands right before it |
| `question` | the sentence ends in a question mark |

*These read the tagger's own tag. They are the ones for Japanese and Chinese, where there is no parse:*

| key | holds when |
|---|---|
| `tag`, `prev_tag`, `next_tag` | the tag of this word, the previous, the next, begins with one of these (助詞,格助詞; v) |
| `native` | this word's tag is exactly one of these (German APPR) |

*These need an analyzer with parts of speech and features:*

| key | holds when |
|---|---|
| `upos`, `prev_upos`, `next_upos` | the part of speech of this word, the previous, the next |
| `feats`, `prev_feats`, `next_feats` | `{feature: value}`, all must match (`{"Number": "Plur"}`) |
| `lemma` | the analyzer's lemma of this word |
| `proclitic` | one of these clitics leads the word's own token (Arabic) |
| `cmp_before`, `cmp_after` | a comparative stands earlier, later, in the phrase. `{"words": […], "degree": true, "suffix": […], "not_after": […]}`: one of the words; or, with `degree`, a word parsed `Degree=Cmp` or an adjective or adverb with one of the endings; never right after a `not_after` word (the superlative's article) |

*These need the full parse:*

| key | holds when |
|---|---|
| `rel`, `head_rel` | the relation of this word, of its head. `obl` also holds for `obl:arg` |
| `head_lemma`, `head_upos`, `head_feats`, `head2_lemma` | the head; `head2` is the head's head |
| `gov` | the case of the noun a preposition stands with (German *in* + Acc) |
| `under_prep` | the head has a preposition |
| `verb_lemma`, `verb_feats`, `verb_lemma_ends` | the verb of the clause: its lemma, its features, the lemma's ending (*arrepentirse*) |
| `fin`, `fin_ends` | the finite verb as written: one of these, or ending so |
| `imperative`, `passive` | that verb is an imperative; has a passive auxiliary |
| `reflexive` | that verb is in the file's `reflexive_verbs` |
| `subj`, `subj_lemma`, `subj_word`, `subj_upos` | the subject: its features, lemma, written form, part of speech |
| `ante_upos`, `ante_person` | what a relative pronoun refers to: its part of speech; that it is a person (a name, a personal pronoun, a noun in `persons`) |
| `neg_prefix` | `{"pre": […], "not": […]}`: a verb of the clause is written with one of these beginnings, which is not part of its stem (Persian ن, نمی); `not` lists stems that begin so by themselves |

*Two combine others:* `not` holds when the conditions inside it do not; `none_of` takes a list and holds when none of
its items does. No file uses `fin`, `not_later` or `ante_upos` today.

Where no analyzer answers for the sentence no `when` holds at all, not even one that needs only the words, and only
the readings without one are left. *Come posso aiutarti?* then gives "as".

A real row, Italian *come* (`it.gloss.json`):

```json
{"word": "come", "class": "subordinating", "say": [
  {"when": {"question": true, "clause_first": true}, "en": ["how"]},
  {"when": {"next_upos": "DET", "not": {"question": true}}, "en": ["like"]},
  {"en": ["as"]}]}
```

## 3. How each file was made, and where it stopped

All eleven were made for a0.8.7, on 2026-12-24 and 25, by an AI model working as the grammar lane, which wrote the rows
from its knowledge of each grammar against the list of classes in `glossgrammar.CLASSES`. **Every "reader" below is
also an AI model** that knows the language and judges without knowing which version it sees. No person has read a table.

| file | rows | how it began | read against | last commit |
|---|---|---|---|---|
| `de.gloss.json` | 271 | written new, a223616d | a whole reading by a reader; the census of German; two held-out samples | 85c5c705 |
| `fr.gloss.json` | 229 | 5 rows of `glossphrase.GRAMMAR`, then 16507a55 | a whole reading; the census of French; one held-out sample | aed95652 |
| `es.gloss.json` | 190 | drafted at f0bb0b97 | a whole reading; one held-out sample; no census | 9bd744cd |
| `ca.gloss.json` | 177 | drafted at f9fb3ce4 | a whole reading; one held-out sample; no census | 85c5c705 |
| `ar.gloss.json` | 252 | drafted at e7b0bb23 | a whole reading; the census of Arabic; one held-out sample | f895d7b5 |
| `ja.gloss.json` | 134 | drafted at 3cadba23 | a whole reading; one held-out sample. Switched off the same day (d909e41a) | d909e41a |
| `zh.gloss.json` | 176 | drafted at 8b0aae65 | a whole reading; one held-out sample | 7abdd9e8 |
| `fa.gloss.json` | 136 | 59 rows of `glossphrase.GRAMMAR` | the census of Persian; a reader last | f895d7b5 |
| `tr.gloss.json` | 136 | 40 rows of `glossphrase.GRAMMAR` | the census of Turkish; a reader last | af690614 |
| `hi.gloss.json` | 195 | 81 rows of `glossphrase.GRAMMAR` | the census of Hindi; a reader | 86f17dfe |
| `it.gloss.json` | 198 | 115 rows of `glossphrase.GRAMMAR` | the census of Italian; a reader | aed95652 |

A *census* is every grammar word of the chunks a diagnosis lane had read for a pair, each judged in its chunk. The
tables were written with it in view, so it measures nothing new. Two are kept as tests
(`tests/fixtures/glossgrammar/census-de-en.json`, `census-fr-en.json`). The scripts that built the files are not in the
repository: the files are the source now, and are edited by hand.

**Held-out words, before the mends each sample led to**, right of 150: de 124, then 132 on a second sample; fr 131; es
128; zh 122; ca 123; ar 107 (300 random sentences of the ar-en dictionary); ja 103. For fa, tr, hi and it none was
drawn at that stage.

**Fresh samples of 150 words a language** followed, each drawn apart from the earlier ones. The first (2026-12-24)
raised the right answers from 769 to 1,180 of 1,650 but made 160 right ones wrong, nearly all through a row's
unconditioned last reading. That is why `sure` exists, and why Japanese (31 made wrong, 29 mended) is off. The fifth,
two readers. "Before" is what `glossphrase.GRAMMAR` said, which for de, es, ca, ar and zh is nothing: a word is then right
only where English says nothing:

| | de | fr | es | ca | ar | zh | fa | tr | hi | it |
|---|---|---|---|---|---|---|---|---|---|---|
| right before | 28/25 | 35/34 | 45/38 | 64/67 | 42/43 | 84/84 | 85/85 | 98/102 | 104/104 | 84/89 |
| right after | 73/70 | 89/87 | 77/72 | 78/82 | 80/81 | 127/125 | 101/99 | 126/127 | 119/122 | 102/108 |
| right made wrong | 3/2 | 1/1 | 2/3 | 2/2 | 3/1 | 3/4 | 0/0 | 5/6 | 2/2 | 1/0 |

**The meaning line** (`GLOSSGRAMMAR`), through the whole glosser on 1,124 fresh chunks, 158 lines changed. Wrong lines
off → on, half points: fa 5 → 3.5, hi 19 → 8, de 16.5 → 11, fr 14 → 7.5 passed. ar 10.5 → 7.5, tr 7.5 → 6, es 10.5 → 6.5,
ca 5.5 → 5 did not (better not twice worse); nor it 2 → 4 and zh 7 → 10. It was left off, and the lane stopped
mending the line.

**The vocabulary entry** (`GRAMMAR_VOC`), on 1,086 fresh chunks, 124 entries changed. Wrong entries off → on, strict: fa
26 → 2, zh 31 → 5, hi 11 → 2, it 34 → 4, tr 13 → 0, es 3 → 0 passed; ca 5 → 3 did not, for the name *Tom* read as a
grammar word, and names were then excluded; ar, de, fr changed nothing in that draw, though de and fr had passed on
the one before. It was switched on for all.

**Later rows**, each measured the same way: words both readers had found wrong (af690614, and fc42d5a7 for Hindi after a
first failure): de 6 → 0, tr 6 → 0, fa 9 → 2, hi 19 → 3. Chinese 与 (7abdd9e8): 9 → 3, with three made wrong.
Compound prepositions, off → on: fa (12 rows) 41 → 14, ar (2) 9 → 1, hi (2) 1 → 1, ca (9) 9 → 6, de (3) 5 → 1, it (3)
3 → 3, fr (3) 0 → 0; none turned wrong. Their switch was left off; why it was not turned on with them is not recorded.

**Where they stopped.** A word gets a row only when a sample shows its entry wrong, not to fill the list. The grammars
the compound rows name were not opened: each says "from the lane's knowledge, not checked against the pages". One
Hindi reading (काफ़ी "enough" after के लिए) is measured by nobody, for want of a sentence holding it.

## 4. Making one for a new language

1. **First the switch-free parts.** Write the "Never gloss" list in `docs/lang/<code>.md` ([conventions.md](conventions.md)),
   and give the glosser the language's grammar words ([chunk.md](chunk.md), `function_words`). Without them only the
   analyzer's tags tell a function word, and a language with neither never asks the table.
2. **Take the nearest file as a model**: `es.gloss.json` for a language with articles and clitic pronouns; `de` for case;
   `ar` for proclitics; `hi` for postpositions; `tr` where endings do the work of small words; `zh` where there is no parse.
3. **Start with** `{"_comment": "who, when, from what", "sure": true, "rows": []}`. `sure` costs nothing and keeps a
   careless default off the line should that switch be turned on.
4. **Go through `glossgrammar.CLASSES` one class at a time**, so that nothing is left to memory. Write the plain row
   first (`{"word": …, "class": …, "say": [{"en": […]}]}`). Add a `when` only for a use you can write a sentence for.
   Give every inflected pronoun its own row. For a word English leaves out, write `unsaid`, a `note` and an `entry`: the
   entry is what the learner sees.
5. **Leave out** the endings (they are named by the glosser's endings code, not here) and the auxiliaries and the plain
   "not" of a verb: `lib/glossphrase.py` says those (`AUX`, `MODALS`, `NEG_BEFORE`). A row with empty `say` may list them.
6. **Have the whole file read** by somebody who knows the language, before any measure.
7. **Check it.** From the repository:

   ```
   python3 -m unittest tests.test_glossgrammar
   PYTHONPATH=lib python3 -c "import glossgrammar as g; print(g.checklist('xx')); print(g.vocabulary('xx', 'en', 'WORD', 'LEMMA', ctx={}))"
   ```

   `Files` in that module reads every `*.gloss.json` and checks classes, conditions and unsaid notes. `checklist`
   shows an empty class as 0. Add the language to `Vocabulary.ROWS` (a listed word and an unlisted one) and a class of
   its own with a sentence per condition, like `Arabic`.
8. **Look at it.** Restart Parseh, open a book in the language with English glosses, tap a chunk that holds the word and
   look at what Parseh chose under the dictionary's entries: the line for the word is the table's. A word on the Never
   gloss list has none.

*Another type of language.* **No spaces:** use `tag`, `prev_tag`, `next_tag` and the word conditions. **No inflection:** rows
are few and conditions many. **Endings for small words:** few rows, and `_listed_shape` in `lib/glossgrammar.py` needs
the code added to its list if a listed word plus a suffix must keep its entry (Turkish, Hindi, Chinese and Japanese are
there). **Right to left:** nothing differs; Arabic vowel marks are dropped before comparing.

*Small parts that are still code:* the clitics `context` steps over are `AR_PROCLITICS`; the indefinite pronouns that are
people (*alguien*, *jemand*) are `_PERSON_INDEF`; Chinese traditional spellings are found through
[the script table](chinese-scripts.md). A new language can do without them.

## 5. Enlarging one language's file

**Finding what is missing.** Gloss fresh sentences, not the ones the rows were written on. List the grammar words whose
entry comes from the dictionary, and read those entries. A wrong one is a candidate; a right one needs no row.
`glossgrammar.reading(code, word, lemma, upos, ctx)` shows which row and frame answered.

**Choosing the mend.** A wrong reading usually wants a condition on the class, not on the word: the same fault stands in
every language that has the class. Write a failing test first, on a sentence you made up.

**Measuring.** Draw sentences the rows have not seen and that no other test holds. Gloss them with the file as it was and
as it is. Give only the entries that differ to two readers who do not know which is which. It ships when, for both,
better is at least twice worse, and the wrong entries do not rise. After a mend, draw again: the old draw is spent. The
scripts for this were the lane's own and are not in the repository; `glossing.read_sentence(code, "en", sentence)` with
`PARSEH_GLOSSGRAMMAR=1` or without is all they drove.

**Tests:** `tests/test_glossgrammar.py`, and `tests/test_glossing.py` for the seam. While `fa`, `tr`, `hi`, `it` and `fr` keep
rows in `glossphrase.GRAMMAR`, `ByteEqual` demands that without a parse those words say the same in both places.

### What is left, language by language

- **All:** the meaning line. `GLOSSGRAMMAR` is off for every language. What it needs: a switch per language (it is one for
  all), and a new measure on the glossing line in use now. fa, hi, de and fr had passed.
- **All:** compound prepositions: one meaning a head, so a second use is missed (به صورت دیگری is "in another way", not
  "in the form of"). Measured wrong and left out: fa در برابر, در مقابل, در پی; ar إلى جانب.
- **Arabic:** أن said "to" or nothing where "that" was right; prepositions a verb governs beyond the 27 verbs listed; حتى
  "even"; بالمناسبة "by the way" is in no dictionary and has no row.
- **Catalan:** *que* "who" where "that" was right; "than" after a superlative whose article stands further back. The
  same two in **Spanish**, and "who" in **Italian** *che*.
- **Chinese:** the words of place and time after a noun (里, 上, 下, 中, 外, 内, 前, 后, 时, 间), 去 and 却 have rows since a0.8.11, from the
  lane's own knowledge, with no grammar read against; they also say which of a character's meanings comes first
  (`docs/glossing.md`, `_character_words`). 像 "like", 到 "arrive" and 次 "time" have none, and the page's first meaning wins (image, second).
- **Chinese:** 把 right after a pronoun (我把书…) gives the entry of the measure word, because the row takes any word the
  tagger marks `r`, and personal pronouns are marked so too (seen on 2026-12-26; mend: the demonstratives by `prev`).
  Other measure words with the same condition should be looked at with it. 与 between nouns the tagger does not know (traditional script), and with a pronoun before it: the entry
  should then give both, "and; with". 我 read as "me" after certain verbs.
- **French:** *lui* for a woman; *qui* who or that.
- **German:** *die* "which"; *von* "by"; *sich* "each other"; *sie* for a thing.
- **Hindi:** काफ़ी after के लिए waits for a reader. 80 of the 196 words in `hi.grammar.json` have no row; most are
  auxiliaries, which other code says.
- **Japanese:** the whole file is off. Mend: conditions for the particles English leaves unsaid (は, が, を, に), then a
  fresh sample. Known gaps: で of material, を of a path, と with 合う, ～ほど.
- **Persian:** eight unlisted grammar words without a row, counted on 2026-12-24, before the last rows.
- **Turkish:** ile "and", için "to", en and az were wrong on the last sample of the line. Onlarla at a sentence's start
  reads "with ten"; that is the choice of the word, not a row.

## 6. Which languages have it

Every language Parseh teaches has a table except English, whose grammar words as a text are in code, one list per
learner's language (`glossphrase.GRAMMAR["en"]`): a choice of who owned what in a0.8.7. Japanese has one that is
switched off.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.gloss.json` |
| Arabic | `ar` | `lib/lang/ar.gloss.json` |
| Italian | `it` | `lib/lang/it.gloss.json` |
| Japanese | `ja` | `lib/lang/ja.gloss.json` |
| French | `fr` | `lib/lang/fr.gloss.json` |
| German | `de` | `lib/lang/de.gloss.json` |
| Turkish | `tr` | `lib/lang/tr.gloss.json` |
| English | `en` | — |
| Hindi | `hi` | `lib/lang/hi.gloss.json` |
| Spanish | `es` | `lib/lang/es.gloss.json` |
| Chinese | `zh` | `lib/lang/zh.gloss.json` |
| Catalan | `ca` | `lib/lang/ca.gloss.json` |

Without one: `en`.
<!-- languages:end -->
