# The strict wrongs of seed 1231, by cause (2026-12-25, at ff062822)

The set: the four-way read of seed 1231 (tools/lookup/fourway.py): 60 words of prose per language, two blind
readers, strict = either reader says wrong. 93 strict wrongs: 32 on the reader's path, 61 on the door's path under
the new lookup. Every one is development now. The lists per item: `~/.cache/parseh-a087-dict/fa/work/read/`
(`wrongs.1231.txt`, `<code>.1231.fulllist.json`).

## First: what the reader's path of seed 1231 measured

The reader's path in seed 1231 was a STAND-IN: the first own-language entry of the unit's lemma, as written, of
the sentence's part of speech. It was not what the page shows. Two findings, measured on the same 420 words:

1. **The stand-in's part-of-speech match was broken.** It mapped the engine's tags to the bilingual dictionary's
   words (`adp` → `prep`, `cconj` → `conj`). The own dictionaries say `adp` and `cconj`. So it never matched a
   preposition or a conjunction and showed the first entry: Spanish *a* → the letter a, while *a* (adp) is the
   third entry.
2. **The page's own answer** (`glossing.read_sentence`, the word's chosen `sense`, the vote over the lexicon's
   bilingual, English-table and own senses; gloss English):

| language | page's sense from the bilingual dictionary | from the English tables | from the OWN dictionary | none (grammar, a name) | page answers that differ between the lookups |
|---|---|---|---|---|---|
| French | 51 | 4 | 0 | 5 | 0 of 60 |
| German | 55 | 0 | 0 | 5 | 0 |
| Italian | 29 | 2 | 0 | 29 | 0 |
| Persian | 42 | 0 | 1 | 17 | 0 |
| Spanish | 52 | 1 | 0 | 7 | 0 |
| Turkish | 41 | 2 | 0 | 17 | 0 |
| Catalan | 52 | 0 | 0 | 8 | 0 |

So, glossing into English, the own dictionary gave the page its sense ONCE in 420 words, and the choice of lookup
changed NO answer the page gave. The own lookup does not decide what a reader sees in the reader. What the
reader sees there is decided by the glossing (its lemma, part of speech and vote over the bilingual senses). The
32 reader-path wrongs are the stand-in's or the glossing's, never the lookup's. (Italian's 29 "none": the
glossing's, not looked into.)

## The cause table (93 strict wrongs)

R = reader's path (stand-in), D = door's path (the word typed alone, the new lookup's first entry).

| cause | whose | fr | de | it | fa | es | tr | ca | all | one example |
|---|---|---|---|---|---|---|---|---|---|---|
| **R: the right entry in the list, not taken by the stand-in** (part-of-speech map broken) | the read's stand-in | | | 2 | 3 | 3 | | 4 | 12 | es *a* → a (letter); a (adp) is 3rd |
| R: the engine's lemma or part of speech in the sentence | the glossing (reader's path) | 3 | 1 | 2 | 2 | | | 1 | 9 | fr *revenue* lemma revenue (VERB), not revenir; it *giusto* NOUN for "just" |
| R: a name given a common word's entry | a name (engine's reading) | 1 | 1 | | 1 | | 1 | 1 | 5 | tr *Anna* → an |
| R: the right entry present, a homograph first | order | 1 | | | 1 | | | | 2 | fa *خفه‌ی* → خِفَّة before خفه |
| R: the dictionary's data | dictionary | 1 | | | 1 | | | | 2 | fa *اسمت* → اسم with the senses of "father"; fr *au*: no contraction entry |
| R: a reader's debatable verdict | reader | 1 | | | 1 | | | | 2 | fr *des* → du (wrong / usable) |
| **D: a function word or auxiliary (closed class): its entry in the list, a homograph first** (letter, noun, intj, marks variant) | order | 2 | | 5 | 3 | 3 | 1 | 7 | 21 | es *y* → y (letter) before y (cconj); it *sono* → sono (noun) before essere; fa *از* → آز (madda fold) before از |
| D: an inflected content word: the as-written homograph before the lemma's form row | order | 3 | 2 | 1 | 1 | 1 | | 1 | 9 | fr *passée* → passée (noun) before passer; de *glaube* → Glaube before glauben |
| D: a homograph of the same word, another part of speech or sense first | order | 1 | | 2 | 1 | | | 1 | 5 | it *sapere* → sapere (noun) before sapere (verb) |
| D: a name answered by a common word | a name | 1 | | | 1 | 1 | 2 | 1 | 6 | tr *Kabila* → kabil (peel); es *Mirlan* → mirlar (analyzer) |
| D: a lower-case word answered by a name's entry before its lemma | a name / order | 2 | | | | | | | 2 | fr *tous* → Tous (propn) before tout |
| D: Persian clitics and colloquial endings | a step of the lookup (analyzer, peel) | | | | 4 | | | | 4 | *همه‌اش* → او (the analyzer's lemma is the clitic's pronoun); *خوبیه* → خوبی (peel) |
| D: Persian colloquial را written رو | dictionary / colloquial | | | | 1 | | | | 1 | *رو* → رو (face) |
| D: the lemma never reached (no form row) | dictionary | | | 1 | 1 | 2 | | 1 | 5 | es *espera* (no form row of esperar); fa *گفت* (no گفتن) |
| D: a function word whose entry is missing or whose form rows are wrong | dictionary | 2 | | | | | | 2 | 4 | ca *s’* → en (form rows); fr *l’* → l’ (pron) |
| D: the dictionary's data, wrong senses | dictionary | | | | 1 | | | | 1 | fa *اسمت* → اسم |
| D: a reader's debatable verdict | reader | 1 | 1 | | 1 | | | | 3 | de *dem* (wrong / right) |
| **total** | | 19 | 5 | 13 | 23 | 10 | 4 | 19 | 93 | |

Per path: reader 32 (fr 7, de 2, it 4, fa 9, es 3, tr 1, ca 6); door 61 (fr 12, de 3, it 9, fa 14, es 7, tr 3, ca 13).

**Where the door's wrong RISES** (only the new lookup answers wrongly; the established gives nothing):
- Persian 9 → 14: *همه‌اش*, *سوزانش* → او (the analyzer's lemma is the clitic's pronoun); *خوبیه* → خوبی (a peel of the colloquial ـه); *خفه‌ی* → خِفَّة (a peel landing on a marks variant before the exact خفه); *اسمت* → اسم (the right lemma, the dictionary's wrong senses).
- Turkish 1 → 3: *Kabila* → kabil, *Anna* → an: a capitalised name peeled into a common word.
- Spanish 6 → 7: *Mirlan* → mirlar (the analyzer on a name).
- Catalan 12 → 13: *s’* → en (wrong form rows).

## The mechanisms I would build, largest first (counts on these 93)

1. **The door's order: an entry written exactly as the word, of a closed class's part of speech, before its
   homographs.** Where the typed word is in the language's list of function words and auxiliaries (a closed
   class, data per language), the entries of that class first. Letters and symbols (pos sym, letter, character)
   go after every word's entry. Reaches 21 at the door (fr 2, it 5, fa 3, es 3, tr 1, ca 7). For Persian, the
   same rule as written, unmarked, before an entry reached through a marks or madda fold (از before آز) also
   reaches *خفه‌ی*. The door's ORDER only: nothing is lost, the same entries are shown.
2. **The door's order: a form row before the as-written homograph for an inflected word.** Reaches 9 (passée,
   glaube, sono). The door has no sentence, so this is a guess about which reading a person means. It is
   better shown as the page saying "also a form of passer" beside the noun. **That is the page's wording and
   layout: not built, for the owner** (your point 3).
3. **No guessed step from a capitalised word to a common word**, where the language marks a name's ending
   with an apostrophe (Turkish, data): a capitalised word with no apostrophe is never peeled. Reaches 2 (the
   whole of Turkish's rise). In Spanish the analyzer's lemma of a capitalised word read as a name (Mirlan)
   is mended in the sentence (6200ae82), not at the door: 1 open.
4. **Persian: an analyzer lemma that is only the clitic's pronoun** (the word longer than the clitic, the
   lemma = the pronoun its ending writes) gives nothing. Closed class: the pronoun clitics. Reaches 2.
5. **The peel's guess against the stem left**: the colloquial ـه (خوبیه) is not mended (1). It needs the
   colloquial normaliser, not the lookup.
6. The dictionary's data (missing form rows 5, wrong form rows or entries 4, wrong senses 1, colloquial رو 1):
   not the lookup's. Each needs the dictionary rebuilt; nothing in this round.
7. The reader's path: the 12 stand-in items are mended by measuring the page (below). The glossing's lemma and
   part of speech (9) and the names in the sentence (5) are the glossing's vote. A change there reaches the
   measured glossing (the 180) and the page's English gloss, not the own lookup: **not built here; for the
   coordinator to rule**.

## What this changes for seed 1232

The reader's path is measured by the page's own answer (`glossing.read_sentence`). Seed 1231 already shows that
it does not move with the lookup (0 of 420 differ), so it passes rule (c) trivially. Its absolute count is the
glossing's, not the lookup's. The door's path decides every row, as it did.

## a0.8.9, first item: the glossing's own (the coordinator's ruling of 12-25, not in a0.8.7)

They reach the measured glossing (the 180 and eighteen measured rows), so they are not mended in a0.8.7. They
belong to the glossing's lemma, part of speech and vote (lib/glossing.py, lib/glossunits.py), not the lookup.

The engine's lemma or part of speech in the sentence (9):
- fr *revenue* (Je suis revenue à moi): lemma revenue, VERB; the verb is revenir.
- fr *passée* (est passée de 97 morts): lemma passé, VERB; the verb is passer.
- fr *tous* (tous les cinq ans): lemma tous, ADJ; the lemma is tout.
- de *verwandt* (miteinander verwandt sein): lemma verwenden; the word is the adjective verwandt.
- it *giusto* (con giusto il 51,3%): NOUN; an adverb, "just".
- it *fatti* (verifica dei fatti): lemma fare; the noun fatto.
- fa *خوبیه* (آدم خوبیه): lemma خوبی; the colloquial خوب + ی + ه (است).
- fa *باز* (باز نمی‌شناخت): ADJ; the adverb "again".
- ca *bon* (bon aspecte): lemma bon; the adjective bo.

A name given a common word's entry by the engine (5):
- fr *CC* (une licence CC) → cc.
- de *Twitter* (auf Twitter) → twittern.
- fa *بارو* (رود بارو) → بارو, the rampart.
- tr *Anna* (Anna Williams) → an.
- ca *Roja* (la mar Roja) → roja.

## M5, not built (the coordinator's ruling of 12-25)

The door is reached by typing, and from a text only by a word of an entry's EXAMPLE sentence or a related word in the
door itself (lib/dictdoor.js .dd-w and rel(): /dictionary/<code>/?q=<the bare form>, nothing else passed). The reader,
the player, the Vocabulary list, the Words door and the extension never open the door's entries for a word of a text.
For the release that links a text's word to the door: the page sends the sentence's hash, the server takes that
sentence's analysis and asks resolve.in_sentence (6200ae82) to order the entries; about 60 lines.
