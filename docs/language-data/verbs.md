# Verb recipes and their hand tables

A verb is learnt by its forms. When a learner taps *venne* in an Italian text, Parseh offers *venire, vengo, venuto* "to come (aux. essere; p.r. venni)", ready to
be put in the vocabulary line. Which forms are given is the language's own choice: three for each. A **recipe** is the small program
that finds them in the dictionary; a **hand table** holds the few facts the dictionary does not say or says wrongly.

## 1. What it is, and who reads it

`lib/verbs/__init__.py` is the part all languages share. For a dictionary answer that is a verb it does this:

1. `recipe_for` looks for a module named after the language in `lib/verbs/` and takes its function `recipe`. There is no list of languages: the file's name is
   enough.
2. `build` gives the recipe the entry and gets the three forms, their sounds and the remarks back.
3. `compose` writes them as the book's macro `\vb`, as the video's, and as plain text, with the labels of the language's [row](registry.md).

`attach` does this for a whole look-up; `serve.py` calls it for both readers. `verb_parts` in `lib/wordpack.py` calls it for the practice
packs of the Words door.

A hand table is read by `_data`, and only when a recipe asks for it (`ctx.data()`). What a key means is decided by the recipe of that language, and by nothing
else.

A language with no recipe gets no `\vb`: a verb is offered as a plain word (`\dw`) with its meaning. A recipe with no hand table works; it is
told the table is empty. Every recipe needs the language's dictionary to be installed.

A variety has neither. A text in Egyptian Arabic uses the recipe and the table of `ar`, so its verbs are shown in their standard forms.
A table named after a variety would not be read (the Languages page of Settings says otherwise: a fault).

A changed recipe is seen when Parseh is started again. A changed hand table is seen at the next tap. A practice pack keeps the
verbs it was built with until it is built again.

## 2. The form, field by field

### The recipe

A Python file with one function. It receives `ctx`, and returns a `Parts`, or `None` when this entry should not have a `\vb`.

What `ctx` gives:

| name | what it is |
|---|---|
| `word`, `text`, `sentence`, `gloss` | the word tapped, its chunk, its sentence, the language of the meanings |
| `head`, `head_sound`, `senses`, `sense_tags`, `meaning` | the entry: its headword, sound, senses, their tags, and the meaning cut to a vocabulary line |
| `rows`, `own_rows`, `rows_of(id)`, `other(id)` | the dictionary's rows of forms for this entry or another |
| `pick(…)`, `picks(…)` | the first row, or all rows, with the tags you ask for (`require`, `forbid`, `exact`) |
| `data()` | the hand table |

What `Parts` holds:

| field | what it is |
|---|---|
| `parts` | the three pairs of a form and its sound, in the order of the row's `vb_forms` |
| `meaning` | a meaning to use instead of the dictionary's |
| `extras`, `extras_video` | short remarks after the meaning (`aux. essere`) |
| `missing` | the names of what was not found |
| `notes` | remarks for the person editing, not for the reader |
| `reading` | which entry was read, when it is not the one tapped |
| `compound` | for a compound verb, its other part |

The rule is that **nothing guesses**. A form the dictionary lacks is left empty and named in `missing`. No recipe builds a form from another by a
spelling rule.

### The hand tables

Keys that begin with an underscore say why; no code reads them. All keys below are read by the recipe of their own language only.

| table | key | what it is |
|---|---|---|
| `ar` | `roman` | the dictionary's letters for a sound → the letters the Arabic conventions use |
| | `drop_initial` | the sign that is not written at the start of a word |
| | `prepositions` | the words that may be shown as the preposition a verb governs |
| `de` | `prepositions` | the prepositions by the case they take: `acc`, `dat`, `gen`, `both` |
| `en` | `modals` | verbs that have no principal parts and get no `\vb` |
| | `present` | irregular present forms with their past (*be*, *have*, *do*, *say*) |
| | `pp` | the past participle to show where the dictionary has two (*gotten*) |
| | `particles` | the small word of a phrasal verb → its sound |
| `es` | `meanings` | the meanings of *ser* and *estar* |
| | `impersonal_meanings` | the meaning of *haber* when it says "there is" |
| | `never_gloss` | words that are never offered as a verb (*para*, *sobre*, *entre*). The list of the Spanish conventions |
| `fa` | `no_vb` | verbs that get no `\vb`. The value is the reason |
| | `no_mi` | verbs whose present takes no می. The value is the reason |
| | `meaning` | the meaning of بودن |
| | `preverbs` | the small words that stand before a verb (بر, در, باز) |
| `fr` | `aux` | the auxiliary to show, for verbs where the dictionary also lists an obsolete one |
| `hi` | `ne` | whether the subject takes ने: `takes`, `either`, `never` |
| | `light` | verbs that make a compound with a noun |
| | `vectors` | verbs that follow another verb's stem and add only a shade |
| | `auxiliary` | forms that only carry the tense |
| | `particles` | small words that may stand between the two halves |
| `tr` | `no_vb` | verbs that get no `\vb`. The value is the reason |
| `zh` | `vo` | separable verbs, with ⫽ where they part |
| | `vc` | verbs with a complement, with ⫽ where 不 goes |

The whole of `tr.verbs.json` but its note:

```json
{"no_vb": {"imek": "the copula: only idi, imiş, ise, iken -- no aorist and no present in -iyor to print"}}
```

### Three facts that are in the language's row

`vb_forms` (the names of the three forms), `vb_labels` (the two short labels) and `vb_video_bare` (a video's `\vb` leaves out the vowel marks) are in
`lib/languages.json`. The labels stand also in the language's [file for printed books](tex.md), and must be the same.

## 3. How each file was made, and where it stopped

No recipe was measured by a reader. The measure of each is how many verb entries of the dictionary get their forms, asked with every verb as its own headword. It
says that the forms are *found*, not that they are the best to show. The dictionaries were those built on 2026-09-10; Catalan's, on 2026-11-03. The tests' notes speak of "recipe agents", so the recipes
seem to have been written by AI models. Who chose the three forms of each language is not recorded.

| file | made | what it gives | evidence, and where it stopped |
|---|---|---|---|
| `fa.py` | by 2026-09-21; the sound of a list 2026-12-21, a0.8.5 (3c32afa7) | infinitive, present stem, past stem | 1,366 of 1,415 verbs |
| `ar.py` | by 2026-09-21 | perfect with its form number, imperfect, verbal noun | 7,152 of 7,233 |
| `it.py` | by 2026-09-21 | infinitive, first person present, past participle; the auxiliary; an irregular passato remoto | 47,030 of 47,138 |
| `ja.py` | by 2026-09-21 | dictionary form, stem, -*te* form | 12,073 of 12,750 |
| `fr.py` | by 2026-09-21 | infinitive, first person present, past participle; the auxiliary | 7,320 of 7,712 one-word verbs |
| `de.py` | by 2026-09-21 | infinitive, preterite, past participle; what the verb governs | 10,170 of 10,237 |
| `tr.py` | by 2026-09-21 | infinitive, present in -*iyor*, aorist | every verb in -*mek* but *imek*. The governed case is known for 78 |
| `en.py` | by 2026-09-21 | plain form, past, past participle; the particle of a phrasal verb | 35,568 of 36,613 one-word verbs |
| `hi.py` | by 2026-09-21 | infinitive, stem, perfective; ने | 1,495 of 1,633 |
| `es.py` | by 2026-09-21 | infinitive, first person present, third person preterite | 10,708 of 11,856 |
| `zh.py` | by 2026-09-21 | the verb; its split with 了; its "can't" form with 不 | 2,244 of 34,141: by design only the two kinds of verb that part |
| `ca.py` | 2026-11-03, a0.6.1 (1129e666) | infinitive, first person present, past participle; an irregular future | coverage not recorded. The dictionary seldom says whether a stressed *e* or *o* is open, so that sound is often left empty |
| `ar.verbs.json` | by 2026-09-21 | | letters and prepositions counted over all verb rows (على 367 times, ب 313, down to single figures); the rest of the prepositions are those of the conventions |
| `de.verbs.json` | by 2026-09-21 | | grammar: the case belongs to the preposition. Any count: not recorded |
| `en.verbs.json` | by 2026-09-21 | | conventions, and the particles of the phrasal verbs: 27 of the 37 sounds are the dictionary's, for 8 it had none that could be used |
| `es.verbs.json` | by 2026-09-21 | | the conventions' own words, checked on the dictionary on 2026-09-10 |
| `fa.verbs.json` | by 2026-09-21 | | conventions and one closed class. Any count: not recorded |
| `fr.verbs.json` | by 2026-09-21 | | the 21 verbs the dictionary gives two auxiliaries; five spellings are corrected, for the others both are right |
| `hi.verbs.json` | by 2026-09-21 | | see below |
| `tr.verbs.json` | by 2026-09-21 | | the one verb whose three forms do not exist |
| `zh.verbs.json` | by 2026-09-21 | | 31 separable verbs and 34 with a complement, common ones that the dictionary does not mark or marks wrongly. How they were chosen: not recorded |

"By 2026-09-21" is the repository's first commit (b1f8ceb4). The exact days and versions before it are not recorded. The commit 959e25fe of the next day only cleaned
the recipes. No hand table has been changed since the first commit.

**Hindi's ने.** Whether the subject takes ने is a fact of the verb that no dictionary row states. 152 verbs were judged by hand and
compared with what the dictionary's senses suggest: 110 agreed, 9 disagreed, 33 had no answer. Then all 1,084 one-word verbs were read: 18 more
were wrong and 55 silent. The verbs where the dictionary misleads are the list: 77 take it, 6 either way, 42 never.

**Italian, Japanese and Catalan have no hand table.** Their recipes find everything they need in the dictionary.

Each recipe's own opening text has the finer counts and the reasons, and `docs/languages.md` §12 has them for all but Catalan.

## 4. Making one for a new language

1. Decide the three forms: those from which a learner can make the others. Write them in the row (`vb_forms`, `vb_labels`), in the printed book's file, and in the Vocabulary section of the
   [conventions](conventions.md). A language whose verbs do not change can still have a use for the three places, as Chinese does; or needs no recipe at all.
2. Build the language's dictionary, and look at what it writes for a few common verbs: a regular one, "to be", "to go", a compound.
   The tags of its rows are what `pick` asks for.
3. Copy the recipe of a near language to `lib/verbs/<code>.py`: `it` for forms with a table of their own, `ja` for a script with a reading,
   `ar` for a language with vowel marks, `fa` for many compound verbs, `zh` for no inflection. Change what it picks.
4. Try it: `python3 lib/verbs/__init__.py <code> "<a sentence>"` prints what a tap would give, and what is missing.
5. Run it over every verb of the dictionary and count. Look at the ones with something missing.
6. Only then write `lib/lang/<code>.verbs.json`, for what no row says or a row says wrongly, with a note for each key. Most languages need three
   keys or fewer. Anything a row can say must stay out of it.
7. Put eight real entries in `tests/fixtures/verbs/<code>.json`, with what you expect. `tests/fixtures/verbs/README.md` gives the form.

It works when `python3 tests/smart/run.py core-whole-verbs` passes; this needs no dictionary. Then tap a verb in a book and in a video, and put it
in the vocabulary line.

## 5. Enlarging one language's file

**Find what is wrong.** Look in three places: the verbs whose answer names something `missing`; the common verbs of a text, tapped one by
one; and verbs the dictionary gives two forms for.

**Choose the right place.** If the dictionary has the fact in a row the recipe does not ask for, change the recipe. If the dictionary is silent or wrong, add the
verb to the hand table. If the convention itself is wrong, change the convention first.

**Check it.** Add the verb to the fixture, run `python3 tests/smart/run.py core-whole-verbs` and `python3 -m unittest tests.test_video_macros`, and count again over the whole
dictionary: the number found must not fall. For a change that touches many verbs, have a reader compare the old and the new entries on
verbs you did not look at, as [the index](README.md) says.

### What is left, language by language

- **All**: the meaning offered is the dictionary's first sense, not the one the text has.
- **Arabic**: a dialect's verbs are shown in their standard forms. It needs a decision on which forms a dialect shows, then a recipe or a table per variety.
- **Italian**: the dictionary build stores an `aux` that no code reads; the recipe finds the auxiliary in the rows.
- **Turkish**: the governed case is known for 78 verbs of about 2,560.
- **English**: where the dictionary has only a British transcription, the General American sound the edition writes is left out.
- **Catalan**: the open or closed vowel, when a dictionary says it more often.
- **Hindi**: ने for a verb that is in no list and whose senses say nothing is reported as missing.
- **Chinese**: a separable verb that is neither marked in the dictionary nor in `vo` or `vc` gets no `\vb`.
- **Persian, Japanese, French, German, Spanish**: no list of open verbs is recorded. The counts of part 3 say how many get no answer.

## Not yet a file alone

A hand table by itself does nothing: `recipe_for` in `lib/verbs/__init__.py` must find a Python module, and only that module knows the table's
keys. Nothing in the shared part has to be changed for a new language; the smallest change is one new file, `lib/verbs/<code>.py`, with a function
`recipe(ctx)`.

For a variety, `_data` is asked with the language's code alone. The smallest change is to try the variety's key first there, and to put the variety in the key under which `build` remembers its
answers.

## 6. Which languages have it

Every language has a recipe. A row with only the Python file is complete: that language's dictionary says all its recipe needs. A
new language starts with neither, and its verbs are offered as plain words until the recipe is written.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.verbs.json`; `lib/verbs/fa.py` |
| Arabic | `ar` | `lib/lang/ar.verbs.json`; `lib/verbs/ar.py` |
| Italian | `it` | `lib/verbs/it.py` |
| Japanese | `ja` | `lib/verbs/ja.py` |
| French | `fr` | `lib/lang/fr.verbs.json`; `lib/verbs/fr.py` |
| German | `de` | `lib/lang/de.verbs.json`; `lib/verbs/de.py` |
| Turkish | `tr` | `lib/lang/tr.verbs.json`; `lib/verbs/tr.py` |
| English | `en` | `lib/lang/en.verbs.json`; `lib/verbs/en.py` |
| Hindi | `hi` | `lib/lang/hi.verbs.json`; `lib/verbs/hi.py` |
| Spanish | `es` | `lib/lang/es.verbs.json`; `lib/verbs/es.py` |
| Chinese | `zh` | `lib/lang/zh.verbs.json`; `lib/verbs/zh.py` |
| Catalan | `ca` | `lib/verbs/ca.py` |

Without one: none.
<!-- languages:end -->
