# Lookup rules

A word on a page is often not the word a dictionary lists. These rules say how to get from the one to the other: which
endings and beginnings come off, what goes back on, and what to tell the reader about it. A learner who clicks the
French *l'arbre* sees *arbre*, "tree", with the note that *l'* was taken off, and not "nothing found".

The two lookups that use the rules, and how a language gets one or the other, are described in
[the dictionary lookup, language by language](../lookup-by-language.md). This page is about the file.

## 1. What it is, and who reads it

One file a language, `lib/lang/<code>.lookup.json`. Every key is optional, and so is the file.

| who reads it | what it takes |
|---|---|
| `lib/lookup.py`, `rules` | the whole file, once. Nearly every other reader asks this function. It looks a word up in the translation dictionary |
| `lib/resolve.py`, `rules`, `pointers`, `derived` | `resolve`, `pointers`, `derived`, and the affixes' `safe` and `label`: the new lookup |
| `lib/dictdoor.py`, `_has_rules`, `_inflects`, `_ending_routes` | the endings, for a word typed at the Dictionary door |
| `lib/lookupboth.py`, `has_new` | only whether the file is there: with it, a page offers "What the other lookup finds" |
| `lib/langstamp.py`, `digest` | a digest of the data, notes left out: a word already compiled for the glosses is compiled again when it changes |
| `lib/glossunits.py`, `_unlisted`, `_passive`, `_split_verb_spec`, `grammar_words` | `unlisted`, `passive_parse`, `passive_written`, `split_verb`, `grammar` |
| `lib/glossendings.py`, `of_word`; `lib/glossing.py` | the names in `grammar` |
| `lib/chunker.py`, `_marked_verb` | an affix marked `verb` |
| `lib/wordsound.py`, `affix_sound` | `affix_sounds` |
| `lib/wordgen.py`, `_line_rules`; `lib/wordarabic.py`; `lib/wordezafe.py` | `line` |
| `lib/spoken.py`, `rules` | `spoken` |
| `lib/wordpack.py` | the affixes, `join_next` and `spoken`, when a practice pack is built |

**A language with no file** still finds a word as written, without its marks, in another case, and through the forms the
dictionary itself lists. For most European languages that is nearly all of the inflection. It has no new lookup:
`has_new` is false, and no page offers the other lookup. English is so.

**A variety** has its own file (`ar.egy.lookup.json`). Its affixes are tried first, then the language's. Any other key
it lacks is the language's. `lib/resolve.py` reads the language's own file only, never a variety's.

**When a change is seen.** The file is read once: restart Parseh. A practice pack already built keeps what it was built with
until it is built again; nothing compares the file with the pack. If old packs should be offered for rebuilding, raise
`PACK_RULES` in `lib/wordpack.py`.

**A file with a fault** costs that fault alone. One that is not valid JSON leaves the language without these rules; a row of `affixes`,
`pointers` or `derived` that cannot be used is left out and the others are kept. The server's log says so, and
`python3 lib/newlang.py --check` names the fault (`lib/langfile.py`).

## 2. The form, field by field

A key that begins with `_` is a note for people. No code reads it.

### The affixes

`affixes` is a list, tried in the file's order: put the longest first. One row is one ending or one beginning. From `fr.lookup.json`:

```json
{"prefix": "jusqu'", "note": "jusqu' (jusque) taken off", "class": "elision", "safe": true,
 "label": "{stem}, after jusqu'"}
```

| field of a row | what it does |
|---|---|
| `suffix` or `prefix` | what comes off. A word gives up one prefix at most |
| `note` | what the reader is told |
| `add`, `front` | put back at the end, or in front (a past stem's infinitive ending) |
| `after` | what the rest must end in, or the row does not apply |
| `begins` | what the word must begin with |
| `min_stem_length` | the fewest letters that may be left |
| `pos` | the parts of speech the entry found may have |
| `prefer` | notes of the dictionary's form rows. The entry reached through one comes first |
| `slot` | the ending's place, counted from the end of the word. After one, only a higher slot may come off (Turkish, French) |
| `surface_only` | only as the first thing taken off |
| `terminal` | nothing more comes off after it |
| `class` | a name for the kind of ending; `peel_as_written` and `analyzer_itself_after` below name classes |
| `safe` | true: the new lookup may use the row even where another dictionary of the language holds the word as it stands |
| `label` | what the page shows for the entry. `{stem}` and `{affix}` are filled in |
| `verb` | the beginning is a verb's. Only the chunker reads it (Arabic's varieties) |

`max_peel` is how many may come off one after another: 2 when it is missing, never more than 3.

`nominal_endings` (Persian) writes many rows at once: `plural`, `reduced_plural`, `degree`, `possessive`, `copula`, in that order on
the word. The code makes every combination a row.

### What the dictionary's own rows mean

| key | what the code does with it |
|---|---|
| `fold` | `"deva-iast"` turns a word in Devanagari into Latin letters before it is looked for. It is the only value the code knows, and every file has it empty |
| `own` | notes that make a form row the word itself (Chinese: 帮忙 is 幫忙) |
| `spelled` | notes that say the text spells the entry another way; the answer keeps the text's spelling |
| `twin_first` | (zh) the simplified characters that are also an old or rare character of their own, and whose common word is under the traditional one: 后 shows 後 "after" before its own "queen". Both are always shown; a character not listed keeps its own page first (家, 千). Worked out from the dictionary by `tools/langdata/twins.py`, which also checks it (`--check`) |
| `twin_first_words` | (zh) the same of whole words: 面包 shows 麵包 "bread" before its own "face". By the same tool |
| `regional` | labels that mark a sense as another region's, and those that take the mark away: `tags`, `suffixes`, `unless`, `unless_suffixes` |
| `bare_stem` | notes of a stem that is no word alone. An entry reached only so goes last (Persian در is "in", not a stem of "to tear") |
| `also_peel` | entries that are only a spelling of two words (`pos`, `note_has`): the affixes are tried as well (*n'avait*) |
| `join_next` | words written apart from the verb they belong to (`words`), and what the two must be together (`pos`): Persian می and نمی |
| `fewest_words` | a collection's sentences are cut by the cutter and by the dictionary's longest match, and where the two differ the cut of fewer words is taken, the cutter's where they are equal (Chinese) |
| `infix_joins` | what may stand between a verb and its complement in one word (Chinese 不, 得) |
| `text_marks` | marks a text may carry and the dictionary need not: `drop`, `map`, and `restore` (try the word with the mark put back). Tried only after the spelling as written finds nothing |

### What the new lookup may do

`resolve` is a table of switches. Each is off when missing.

| switch | in | what it allows |
|---|---|---|
| `analyzer_chooses` | ca de es fr it tr | the analyzer's reading picks among entries spelled alike |
| `analyzer_name_is_itself` | ca de es fr | a word read as a name stays the word as written |
| `analyzer_itself_after` | ca fr it | after an ending of these classes the analyzer reads what is left |
| `analyzer_longest_stem` | tr | the lemma that covers most of the form first |
| `analyzer_lemma`, `analyzer_chooses_form_rows` | fa | how the analyzer writes a verb, and how the dictionaries do |
| `lemma_reduce` | ca es it | an analyzer's lemma that no dictionary has, without its derived ending |
| `verb_voice` | tr | the same for a verb in the passive or causative |
| `enclitics` | ca es | pronouns written onto a verb |
| `abbrev_plural` | ca de es fr | the plural of an abbreviation |
| `edge_keep` | ca fr it | the marks kept when a word is cleaned at its edges |
| `letter_name` | ca es fr it | the sense that only names a letter goes last |
| `lone_pronoun_keeps_adjective` | ca es fr | a word typed alone, read as a pronoun, keeps its adjective's place |
| `compound_tail_is_no_form`, `case_by_corpus` | de | a compound is not a form of its last part; a word typed small is matched to the capital its own sentences use |
| `bilingual_compound` | it | the compound the translation dictionary names (*mettila*: *mettere*) |
| `peel_per_dictionary` | fa tr | a dictionary that lacks the word may take endings off though another has it |
| `peel_as_written`, `peel_capital_needs_apostrophe` | tr | names give up only an ending written after an apostrophe |
| `bilingual_word_stops`, `form_before_spelling`, `form_note_refused` | fa | a word the translation dictionary holds is not taken apart; a form comes before another spelling; form rows never used |
| `derived_endings`, `spoken_step` | fa | the base of a derived word; the spoken reading as the last step, with the reasons it is refused for |

The code also knows `split`, a form read as two words. No file has it: of 103 forms it answered, 6 were right.

| key | what it does |
|---|---|
| `derived` | (tr) an entry's name is read as a form of another: `ends`, `add`, `label`. An entry in *-ma* is a verbal noun of the verb in *-mak* |
| `pointers` | (tr) a sense that only points at another entry: `pattern` with a group `to`, `why`, `whole`. The same shape as in [an own Wiktionary's recipe](ownwiki.md) |

### What the glosses take

| key | what it does |
|---|---|
| `grammar` | (ja zh) one row a grammar word: `class`, its name in each gloss language (`en`, `it`), and where it holds: `after`, `after_verb`, `before_noun`, `before_verb`, `only_before_verb` |
| `unlisted` | what may be tried for a word in no dictionary: `endings` (`suffix`, `base`, `pos`, `note`), `separable` prefixes, `compound` parts |
| `split_verb` | (de) how the dictionary writes a verb whose particle stands apart: `{"headword": "{particle}{verb}", "reach": null}` |
| `passive_parse` | (ar hi it) `false`: the parser's word that a verb is passive is not believed |
| `passive_written` | (ar) patterns of a passive whose vowels are written |

### What the sounds take

`affix_sounds` (ar fa hi) says what an ending sounds like, so that a word the dictionary holds only without it can still be
romanised. A row: `suffix` or `prefix`, `add`, `drop` (the sound that goes), `sound`, `after_vowel`, `before_vowel`, and its
conditions `pos`, `not_pos`, `after`, `not_after`, `not_end`, `min_stem_length`, `gap_only` (only a word no dictionary holds), `article`,
`syncope`.

`line` (ar fa hi) holds short closed lists for the transliteration line. Persian: `ezafe_before`, `no_ezafe_before`, `time_guard`,
`time_words`, `light_guard`, `demonstratives`, `pronouns`, `names`, `sounds`. Arabic: `particles`, `common`, `names`, `names_feminine`,
`no_construct_before`. Hindi: `spoken` (वह said *vo*).

`spoken` (fa) is the whole of [spoken Persian](spoken.md), which has its own page.

## 3. How each file was made, and where it stopped

The history before 2026-09-21 was folded into one commit (b1f8ceb4). For six files the notes inside are all that is left of
it. Nearly everything after was written by AI agents working for the owner, who decided the rules of acceptance.
"Blind" means that readers judged the answers without knowing which version gave them.

| file | first | what is in it, and from where | evidence | stopped at |
|---|---|---|---|---|
| `ar.lookup.json` | before 2026-09-21 | clitics and pronouns, vowelled and bare; sounds and lists 2026-12-11 to 12-21; passive 12-24 | 5 of 9 test verbs and 38 words of 30 example sentences found nothing before | new lookup off, never read blind |
| `ar.egy.lookup.json` | 2026-11-03 (1129e666) | Egyptian clitics, the article | right entry first: 24 of 28 words held out | the words no dictionary has |
| `ar.gulf.lookup.json` | 2026-11-03 (1129e666) | the same for the Gulf | 24 of 28 | the same |
| `ar.lev.lookup.json` | 2026-11-03 (1129e666) | the same for the Levant | 25 of 28 | the same |
| `ar.mor.lookup.json` | 2026-11-03 (1129e666) | the same for Moroccan | 20 of 24 | verbs without their last hamza, imperatives with a pronoun |
| `ca.lookup.json` | 2026-11-03 (1129e666) | elisions and pronouns, from the clusters in [the conventions](../lang/ca.md) | below | new lookup on |
| `de.lookup.json` | 2026-12-24 (fad0421e) | separable prefixes and compounds; `resolve` 12-25 to 12-26 | below | on; no affixes at all |
| `es.lookup.json` | 2026-12-24 (fad0421e) | adjective endings; `resolve` 12-25 to 12-26 | below | off; no affixes |
| `fa.lookup.json` | before 2026-09-21 | endings and prefixes, spoken pass 2026-10-13, sounds from 12-11, classes 12-25 | below | off |
| `fr.lookup.json` | before 2026-09-21 | elisions; pronouns after a hyphen and classes 2026-12-25 (c1024420) | below | on |
| `hi.lookup.json` | 2026-12-18 (1eb0e63f) | sounds of endings; 68 affixes 2026-12-25 (0105fe85), one more after | of 60 blind, 3 wrong, 2 of them the affixes' | off, never read four ways |
| `it.lookup.json` | before 2026-09-21 | elisions, pronouns, participles; classes 2026-12-25 (f631c9ff), *dille* and its kind 12-26 | below | on |
| `ja.lookup.json` | before 2026-09-21 | auxiliaries after a stem; grammar words 2026-12-23 | not recorded | off |
| `tr.lookup.json` | 2026-12-24 (05b4d46d) | 2,225 affixes written out from the grammar by a program 12-25 (86400ec0), 2,385 now | below | on where the analyzer is installed |
| `zh.lookup.json` | before 2026-09-21 | what the rows mean, other regions' senses; grammar words 12-23, `infix_joins` 12-25 (e693c667), `twin_first` 2027-01-01 | `twin_first_words` (12) read by the lane alone, not blind; `twin_first`: 319 characters read blind by two readers; first answer wrong 82 → 7 of 219 that have a page of their own, 97 → 3 of 100 that have none | new lookup off |

**Arabic's varieties.** The figures are `tests/dialect_bench.py` on sentences written after the rules and never used to write
one. Read as standard Arabic, the same words gave 53, 64, 57 and 33 % (Egyptian, Gulf, Levantine, Moroccan). One person
judged a small sample: a word or two means nothing. The details are at the end of [Arabic's conventions](../lang/ar.md).

**The endings of 2026-12-25.** Each was measured on 2,000 running forms of the language, drawn by frequency, and then 60 of the
changed answers were read blind.

| language | forms before → after | the blind read |
|---|---|---|
| French | in no dictionary: 1.1 → 0.2 % | 0 wrong, 27 partly right |
| Italian | not found: 6.3 → 5.9 % | 0 wrong, 3 partly right |
| Persian | not found: 3.6 → 3.0 % | 12 newly found forms, 0 wrong |
| Turkish | in no dictionary: 13.3 → 11.0 % | 2 wrong |
| Catalan | 3 forms newly found | not recorded |

The program that wrote Turkish's affixes is not in the repository.

**The new lookup, by default or not** (2026-12-26). Words of prose, each answered by both lookups, read blind by two readers;
the figures are for a word typed alone at the Dictionary door.

| language | better / worse | wrong, established → new | default |
|---|---|---|---|
| French | 6 / 0 | 15 → 11 | on |
| Catalan | 3 / 0 | 4 → 3 | on |
| Italian | 12 / 6 | 26 → 20 | on |
| German | 6 / 2 | 21 → 16 | on |
| Turkish | 17 / 1 | not recorded | with its analyzer |
| Spanish | 4 / 3 | 8 → 8 | off: better is not twice worse |
| Persian | 12 / 0 | 10 → 13 | off: four forms that had no answer got a wrong one |

**Tried and taken out.** French *-là* and *-ci* (b1362018, out again in 879224ca): of 34 forms 30 were right, but *livre-ci* gave the
name *Livre* before the noun. A Hindi plural in *-ें* was first marked safe, then not (17 right of 18).
The parser's passive is refused in Arabic (4 right of 12), Hindi (1 of 12) and Italian (0 of 5), on text not used before.

**Notes that are out of date.** The `_comment` of the German and Spanish files says only the glosses read them, that of Hindi
that nothing changes what the lookup finds, that of Turkish that it has no affixes. Each was true when written.

## 4. Making one for a new language

You need the language's dictionary installed (Settings → Reading help) and someone who reads the language.

1. List what the dictionary does **not** give. Take a few pages of ordinary text, look every word up, and write down those
   that find nothing. If its form table already covers the inflection, you need no affix for it.
2. Write `lib/lang/<code>.lookup.json`. Begin with what the spelling writes onto a word: elisions, articles, pronouns. Then the
   endings that are missing. A `_comment` says why each group is there. Settings → Languages gives a
   prompt that asks a chatbot for a first draft; its rows still need the checks below.
3. Mark nothing `safe` at first.
4. Check that the file is valid: `python3 -m json.tool lib/lang/<code>.lookup.json`.
5. Restart, open the Dictionary, choose the language and type ten of your words. The note must say what was taken off.
   Then type ten words that only *look* as if they carried an ending: they must stay whole.
6. Run `python3 -m unittest tests.test_resolve tests.test_lookup_whole tests.test_languages_easier`, and
   `python3 tests/smart/run.py core-whole`. Add your words to `tests/test_resolve.py`.
7. Leave the new lookup off in [the language's row](registry.md) until it has been measured
   ([how](../lookup-by-language.md)).

**What other kinds of language need.** *Without spaces* (ja, zh): few affixes or none, but `grammar`, `own` and `spelled`. *Right to left
with vowel marks* (ar, fa): each clitic twice, vowelled and bare, and `text_marks`. *Endings in a chain* (tr): a `slot` on every row, or a
case comes off inside a case; write the rows by program from the paradigm. *Particles apart from the verb* (de): `split_verb`. *A variety*:
only what differs, in its own file, with `max_peel` 3 if it writes more onto a word.

An empty `affixes` list says something too: the language does not inflect, and the Dictionary then does not speak of inflected
forms. If you have only not written any yet, leave the key out.

## 5. Enlarging one language's file

**What is missing.** `tools/lookup/draw.py` draws 2,000 running forms by frequency, `tools/lookup/diff.py` compares the two lookups on
them, `tools/lookup/lost.py` lists the answers a change takes away. They need the language's sentence pairs, which the
Words door fetches. For an Arabic variety use `python3 tests/dialect_bench.py`. `tests/analysis_bench.py`
measures the panel for Persian and Turkish.

**The bar.** One rule at a time, each with its own test and its own count.

- The answers that change are read blind, on text the rule was not written from.
- Better is at least twice worse, and the wrong answers do not rise.
- No answer is lost on the 2,000 forms.
- A row of the file is also used by the glossing engine. A change good for the Dictionary can still spoil a gloss, as French *-ci* did:
  gloss a few sentences before and after.
- A rule that fails stays out, or behind a switch in `resolve`, and the reason is written down.

### What is left, language by language

- **Arabic**: the new lookup loses 223 answers in one dictionary or the other, and has never been read. المكتب meets another word of the
  same letters.
- **Arabic's varieties**: the misses are mostly words no installed dictionary has. Moroccan: see the table.
- **Catalan**: a determiner that its dictionaries list as an adjective, when it stands in a sentence. The same holds for French and Italian.
- **German**: *letzten* gives the old verb *letzen* before *letzte*.
- **Spanish**: *eso* gives *ese* first. An entry written exactly as the word should come first when the part of speech fits. This is the row
  nearest to being on.
- **Persian**: 13 answers lost in one dictionary; the colloquial infinitive with ه (گرفتنه); compounds typed without the joiner
  (هیچگونه); four wrong answers where there was none (خندید, خواهند, بعدی, دوتاشون).
- **French**: *-là* and *-ci*, once a word in small letters no longer takes an entry with a capital.
- **Hindi**: 3 answers lost; जाएंगे gives जा, ख़रीदा its spelling without the dot. Never read four ways.
- **Italian**: names that are also forms (*Andrei*). It needs a source that says which forms are names.
- **Japanese**: 365 answers lost; 会え gives あう. A word in characters is not found by its reading.
- **Turkish**: without the analyzer, *senin* and *benim* lose their own entries (14 such answers).
- **Chinese**: 132 answers lost; a guessed variant character gives another word (既).
- **English**: no file, and none planned: not recorded why.

The full list, with what was tried and refused, is `tools/lookup/state/final-2026-12-26.md`; each language's causes are in its
record in `tools/lookup/state`.

## 6. Which languages have it

One row a file. English has none: its dictionary lists its few forms, and what a file would add has not been measured. A
language added from Settings has none until someone writes it.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.lookup.json` |
| Arabic | `ar` | `lib/lang/ar.lookup.json` |
| Arabic, Egyptian Arabic | `ar.egy` | `lib/lang/ar.egy.lookup.json` |
| Arabic, Levantine Arabic | `ar.lev` | `lib/lang/ar.lev.lookup.json` |
| Arabic, Gulf Arabic | `ar.gulf` | `lib/lang/ar.gulf.lookup.json` |
| Arabic, Moroccan Arabic | `ar.mor` | `lib/lang/ar.mor.lookup.json` |
| Italian | `it` | `lib/lang/it.lookup.json` |
| Japanese | `ja` | `lib/lang/ja.lookup.json` |
| French | `fr` | `lib/lang/fr.lookup.json` |
| German | `de` | `lib/lang/de.lookup.json` |
| Turkish | `tr` | `lib/lang/tr.lookup.json` |
| English | `en` | — |
| Hindi | `hi` | `lib/lang/hi.lookup.json` |
| Spanish | `es` | `lib/lang/es.lookup.json` |
| Chinese | `zh` | `lib/lang/zh.lookup.json` |
| Catalan | `ca` | `lib/lang/ca.lookup.json` |

Without one: `en`.
<!-- languages:end -->
