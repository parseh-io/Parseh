# Recipes for a language's own Wiktionary

A dictionary that explains the words of a language in that same language is worth having beside the translation. Every edition
of Wiktionary is written differently: its headings, its marks, the way it lists an idiom. A recipe tells Parseh's reader how one
edition is written. A learner of Catalan who looks up *mà* reads "Part final del braç, dividida en dits." because of such a
recipe.

You need one only if nobody has done the work already. The site kaikki.org publishes ready extracts of several editions (French,
German, Italian, Spanish, Turkish, Japanese, Chinese), and those need no recipe.

## 1. What it is, and who reads it

One file an edition, `lib/lang/<code>.ownwiki.json`. It is read at two moments.

**When the dictionary is built.** Settings → Reading help fetches the edition's dump. `build` in `lib/owndict.py` hands it to
`read_dump` in `lib/wikiparse.py`, whose `load_recipe` opens the recipe. The result is a file `<code>.own.wiktionary.db` in the folder of dictionaries.

**When a word is looked up** by the new lookup. `lib/resolve.py` takes two keys: `pointers` in the function of that name, and
`bare_title_is_its_word` in `written_so`. The Chinese file has nothing but pointers: no recipe, no dump. A language without a recipe can keep
its pointers in [the lookup rules](lookup.md), as Turkish does.

A recipe alone does nothing. The language's row in `lib/languages.json` must name it, under `own_dicts` (see below).

**A language with no file** has no dictionary built from a dump. It may still have one from kaikki.org or from another source its row
names. No pointer is followed, unless its lookup rules have some. Everything else works. **Varieties** have none of their own: a text in
Egyptian Arabic uses the Arabic dictionary.

**When a change is seen.** A change to the two keys of the lookup: at the next start; the words already compiled for the glosses are then compiled again ([what that costs](README.md#words-compiled-for-the-glosses)). A change to anything else: only when the dictionary is
built again. The program does not notice it. To mark every dictionary already built as older, raise the number of
`wikimedia-dump` in `FORMAT_RULES`, in `lib/owndict.py`.

## 2. The form, field by field

Most values are regular expressions. Those for headings are matched after icons, links and markup have been taken out. A key that begins with
`_` is a note no code reads, and the notes in the Persian file are the best introduction there is.

**The page and its part in the language**

| key | what it is |
|---|---|
| `edition` | the edition's name, whose language code the entries' templates are read by; the dump's name is in the language's row |
| `script` | a letter of the language's script |
| `redirect` | the line of a page that only sends to another. Must be there |
| `lang` | the headings that open the language's part. Must be there |
| `lang_line` | the same as a line of its own, not a heading (hi) |
| `exclude_categories`, `keep_categories` | pages left out by their category, and the category that keeps them all the same (fa) |
| `orphan` | a page whose definitions stand outside the language's part is read whole if it names one of these printed dictionaries: `dictionaries`, `level` (fa) |

**Headings**

| key | what it is |
|---|---|
| `pos` | a list of [pattern, part of speech, kind, label]; the last two may be missing. `""` is a heading for senses with no part of speech, `"skip"` passes over the section |
| `sections` | a list of [pattern, what stands there]: `translations` (never read), `sound`, `syn`, `ant`, `derived`, `see`, `plural`, `idioms`, `proverbs`, `etym`, `dictline`, `skip` |
| `section_templates` | the same for an edition that opens a section with a template line, `{{-sin-}}` (ca) |
| `pos_icon` | an icon that marks a part of speech the recipe does not know (fa) |
| `heading_without_marks` | vowel marks are taken off before a heading is matched (ar) |
| `etym_definitions` | a numbered line under the etymology is a definition (fa) |

**The headword**

| key | what it is |
|---|---|
| `headword_line` | the line that names the headword and its part of speech (ar) |
| `title_is_headword` | the page's title is the headword, whatever that line says (ar) |
| `headword_in_script` | a headword not in the language's script is no entry (ar ca hi) |
| `bold_headword_related` | a bold line names the entry only if it is a spelling of the title (fa) |
| `abbreviation`, `abbreviations` | a line that is only a part of speech, abbreviated, and what each means (fa) |
| `sound_marks` | the vowel marks, or the signs that count as such |
| `vowelled_title_is_sound` | a title with its vowels is also the pronunciation (ar) |
| `sound_templates` | templates that hold a pronunciation (ar) |
| `hint` | a line that gives only the vowels of the syllables (fa) |

**The senses**

| key | what it is |
|---|---|
| `label` | what a sense's label looks like at its head |
| `labels` | the labels that count without a colon after them |
| `field` | the line above a definition that names its field (fa) |
| `figurative`, `figurative_label` | the words that open a figurative sense, and the label it then gets (fa) |
| `templates` | what a template inside a line says; see "A template inside a line" below (all four) |
| `label_templates` | templates whose name is the sense's label: `{{قدیم}}` (fa hi) |
| `template_patterns` | a list of [pattern, rule] for families of names, such as Arabic's `مع-ض-م-ذ-غ` (ar) |
| `templates_out` | names that are no word of a definition: references, boxes, colour swatches (all four) |
| `connectives` | `and`: the words that join two of a kind; `words`: those that need what follows them. A sentence that loses a word beside one of them is left out (all four) |
| `gloss_strip`, `gloss_drop` | what is taken out of every definition; what is then no definition at all (hi; the second also fa) |
| `not_a_sense` | a numbered line that is an essay on the word's origin (fa) |
| `synonym_lines` | a bare line of links is a definition by synonyms, where the entry has no other (fa) |
| `synonym_list_max_words` | in the examples, short words between commas are such a definition (fa) |
| `comma_split_max_words` | an idiom and its meaning may be parted by a comma alone, if the idiom has at most this many words (fa) |
| `list_seps` | what stands between the words of a list |
| `gov` | what a verb governs, as the definition says it (ar) |
| `prose_definitions`, `prose_not_a_sense` | the first sentence of a page in prose is its definition, and what is not one. **Off** (ar) |

**A template inside a line** (a0.8.8). `{{l|fa|درود}}` is the word درود, so a template is never dropped silently. The reader
asks, in this order, the recipe's own keys above and then a table of the names every edition borrowed from the English
Wiktionary (`COMMON` in `lib/wikiparse.py`: `l`, `m`, `w`, `lb`, `sense`, `q`, `gloss`, `ux`, `syn` and their like). Write in
the recipe only what is the edition's own, and read each template's own page in the dump first: its name does not say what it
shows.

A rule is a string, the words shown in the template's place, or an object:

| key | what it says |
|---|---|
| `text` | the words shown. `{1}` is the first argument, `{ref}` a named one, `{2|1}` the first of the two that is written, `{*}` all of them, `{PAGENAME}` the page. A part in `[ ]` is shown only if every argument it names is written |
| `bare`, `by_args` | other words when it has no argument, or a given number of them |
| `link` | it is a link to a word: `{{e|ca|word|shown}}` |
| `label`, `labels_from` | the sense gets this label, or its arguments from that one on |
| `aside` | a label at the head of a definition, a remark in brackets elsewhere, nothing in a list of words |
| `form`, `arg` | the page's word is a form of the word in argument `arg` (1 if not said); the tags of the form |
| `pos`, `see`, `list` | a part of speech; a related word; the synonyms or antonyms of the sense above |
| `example`, `ref`, `trans` | an example of the sense; an example's source and translation |
| `map` | an argument written as a code, and what each code means |
| `lang`, `language` | its first argument may be a language's code; it is itself a language's name |

A template nobody knows leaves a mark. At the head or the end of a sentence, or alone in a list, it goes without a trace. Inside
a sentence a word is missing, and that sentence is left out with those after it; the reader never puts a word in. The names are counted in
`unknown_templates` (part 5).

**Idioms, examples, compound verbs**

| key | what it is |
|---|---|
| `idiom_split` | what stands between an idiom and its meaning |
| `idiom_max_words` | the longest idiom, in words (8) |
| `idiom_needs_head` | an idiom must hold the page's word (yes, unless `false`) (ca) |
| `idiom_bullets`, `idiom_lower_first` | idioms are in a list of bullets; their first letter is made small (ca) |
| `headword_sign` | the sign that stands for the word, `~` (fa) |
| `quotation` | what a verse, an example and its source look like: `verse`, `example_prefix`, `ref` (fa) |
| `light_verbs` | an entry of several words that ends in one of these is a compound verb |
| `joined_light_verb_min` | the letters needed before such a verb when it is written on (fa) |

**Whole pages of another kind**

| key | what it is |
|---|---|
| `dictionary_lines` | a printed dictionary pasted one line a word: `pos`, `sense_number`, `markers`, `see`, `drop`, `stop`, `notes`, `headword_mark` (hi) |
| `page_forms`, `lemma_keys` | an inflected form named by its root and pattern, and the page that conjugates that pair (ar) |
| `lemma_keys_pos` | the part of speech of that page (ar) |
| `lemma_without_senses` | such a page is kept even with no definition, so its forms reach it (ar) |
| `see_also` | a page that only lists the words it can be (ar) |
| `unsorted_english_labels` | the labels of the English line among the translations. Read only with a switch in the code that is off (fa) |

**For the lookup**

| key | what it is |
|---|---|
| `pointers` | a sense that only points at another entry (fa zh): `pattern` with a group `to`, `why`, and `whole` if every sense of the entry must be such a pointer |
| `bare_title_is_its_word` | titles are written without vowel marks; a title with them is another word (fa) |

From `zh.ownwiki.json`, the entry that says "a variant character of 聲":

```json
{"pattern": "^「(?P<to>[^」]+)」的異體字", "why": "a variant of", "whole": true}
```

**The row that goes with it**, in `own_dicts` of Catalan (`sha256` shortened):

```json
{"key": "wiktionary", "name": "Catalan Wiktionary", "what": "Catalan words explained in Catalan",
 "format": "wikimedia-dump", "dump": "cawiktionary", "revision": "20261201", "sha256": "84624e59…",
 "size": 52435952, "kept": 51572736, "recipe": "ca.ownwiki.json",
 "example": ["mà", "Part final del braç, dividida en dits."],
 "credit": {"by": "Wiktionary contributors (ca.wiktionary.org), read by Parseh's own parser",
            "home": "https://ca.wiktionary.org/", "licence": "CC BY-SA 4.0"}}
```

`size` is the download, `kept` the finished file, both in bytes. If Wikimedia no longer serves that date, the newest finished dump is taken.

## 3. How each file was made, and where it stopped

All five were written by AI agents for the owner, during a0.8.7, from the dumps of 2026-12-01 read whole.

| file | first | source | what the edition holds | evidence | stopped at |
|---|---|---|---|---|---|
| `fa.ownwiki.json` | 2026-12-22 (2f094ceb) | Persian Wiktionary | 157,355 pages, 83,739 entries | several blind readings, below | 2026-12-26 (e6c490b3) |
| `ar.ownwiki.json` | 2026-12-22 (67bcd474) | Arabic Wiktionary | 459,845 pages, 375,506 of them one inflected form; 18,386 entries | below | 2026-12-25 (d0b93a23) |
| `hi.ownwiki.json` | 2026-12-22 (c30bef42) | Hindi Wiktionary | 197,595 pages; most are one printed dictionary of the 1920s | below | 2026-12-25 (d0b93a23) |
| `ca.ownwiki.json` | 2026-12-22 (bf5ed492) | Catalan Wiktionary | 624,455 pages, mostly inflected forms; 45,075 entries | below | 2026-12-26 (22df9f22) |
| `zh.ownwiki.json` | 2026-12-25 (dd6c7960) | the Ministry of Education's dictionary of Mandarin | two patterns; one is met in 1,479 senses | counted, not read | the same day |

The entries of Arabic are those of the first build; later figures are not recorded. For Hindi the first build had 188,348.

**60 common words of each language**, one reader a word: Persian 50 right, 5 partly, 5 wrong; Hindi 43, 5 and 12 (5012a041, 2026-12-22). Hindi's
wrong ones are mostly inflected forms the dictionary does not list, and old senses. Catalan's figure is not recorded.

**The audit of 2026-12-25** (d0b93a23) looked at every page that has a part in the language and gave no sense: Persian 20,954, Catalan 5,222,
Arabic 3,456, Hindi 1,491. Headings the recipes did not know were added. The new senses, read blind: 149 right, 9 partly, 9 wrong of 167.

**Persian, decided one by one.**

- *Pages of an invented old language* are left out by category: 1,645. Letting some back in was tried three ways and read; it stayed as it was
  (62316cda).
- *Definitions outside the Persian part* (`orphan`): 731 pages let in. After a filter 6 of 55 were wrong (47ba8264).
- *English words in the translations*, as a hint only: right in 50 of 60, under the 85 % asked for, so off (8b7e7ec4).
- *A stray bold line*: 21 entries got their own name back (e6c490b3). A looser rule renamed 185 and was not kept.

**Arabic.** A definition written as prose would add 1,800 senses. Of 60 read, 9 were wrong, so the switch is off. About 9,500 words, mostly verbs,
have no sense in this edition; most get theirs from Wikidata, a second source in the row.

## 4. Making one for a new language

1. Look on kaikki.org for a ready extract of the edition. If there is one, add a row with the format `kaikki-native` and stop here: you need no recipe.
2. Read forty pages of the edition as they are written (the *edit* view): common words, a verb, an inflected form, an idiom. Write down every
   heading and what stands under it.
3. Download the edition's dump, the file ending in `-pages-articles.xml.bz2`, from Wikimedia. Note its date, size and SHA-256.
4. Write the recipe with `script`, `redirect`, `lang`, `pos`, `sections`, `label` and `list_seps` only. Catalan's is the shortest to begin from; an
   edition with much pasted text is nearer to Persian's.
5. Try it on single pages. Nothing is written to disk:
   `python3 lib/wikiparse.py DUMP RECIPE PAGE...`. The recipe is a name in `lib/lang` or an absolute path.
6. Add the row to `own_dicts`, and the category and file words of the edition to the code (see the part after next).
7. Build it aside: `python3 lib/owndict.py <code>.wiktionary --from DUMP --out trial.db`. Then read the counts it keeps (part 5).
8. Write a test with short real pages, one of each kind, in `tests/test_owndict_editions.py`. Run
   `python3 -m unittest tests.test_owndict_editions tests.test_owndict tests.test_wikiparse_headings`.
9. Start Parseh, fetch the dictionary from Settings → Reading help, and look a few words up on the Dictionary door.

**What other kinds of language need.** *Vowel marks* (ar, fa): decide first whether titles carry them; that settles `title_is_headword`, `sound_marks` and
`bare_title_is_its_word`. *Many inflected forms with pages of their own* (ca, ar): those pages must become forms, not entries: `templates` with `form`, or
`page_forms`. *A printed dictionary pasted in* (hi): `dictionary_lines`. *No spaces*: no recipe exists for such a language; `idiom_max_words` counts words by spaces, so
expect to change code.

## 5. Enlarging one language's file

**What is missing.** A built dictionary keeps its own account under `yield` in its table `meta`: how many pages were understood and how many not, the 25
commonest headings the recipe does not know, the 25 commonest templates it does not know, and 40 pages chosen at random that gave nothing. Begin with the headings. Then open those 40 pages
and sort them: a translation only, prose, a heading misspelt, a definition in an odd place.

**The bar.**

- Count the pages a new rule touches, before and after, over the whole dump.
- Have 60 of the new senses read blind. More than one in twenty wrong, and the rule stays off, as Arabic's prose did.
- A looser rule that also renames or removes good entries is not taken.
- On 2,000 running forms nothing may be lost (`tools/lookup/lost.py`, against the rebuilt file).
- Raise the number in `FORMAT_RULES`, or nobody's dictionary is said to be older.

### What is left, language by language

- **Persian**: about 19,600 pages hold only an origin, a pronunciation or a translation (چقدر): no definition is there to read. 809 pages of prose are refused.
- **Arabic**: 1,855 pages of prose, behind the switch. No idiom was found in the edition.
- **Hindi**: the dictionary is a hundred years old. A modern word is often missing or has an old sense; a better recipe cannot mend that. The first build left
  1,164 lines undivided.
- **Catalan**: no pronunciation stands where the reader can take it. Of the 5,222 pages without a sense, the kinds are not recorded here.
- **Chinese**: 參見「X」條 ("see the entry X"), 1,561 senses, is not followed, because the entry says more than that.
- **Italian**: no recipe. kaikki.org drops the definitions of some common pages (*casa*). The dump and a recipe with template lines would have them.
- **Turkish**, **French**, **German**, **Spanish**, **Japanese**: no recipe needed so far.
- **English**: none needed. Its translation dictionary already explains English in English.

## Not yet a file alone

The recipe needs its row. For an edition written in ways the reader knows, that is all, and no code changes. But:

- **The row must be in `lib/languages.json`.** `_registry` in `lib/owndict.py` reads that file directly. A language someone added from Settings
  is kept in another file, and an `own_dicts` there is not seen.
- **`_CAT` in `lib/wikiparse.py`** lists the word for "category" in English, Persian, Hindi, Arabic and Catalan. For another edition add its word, or
  `exclude_categories` and `keep_categories` find nothing.
- **`_FILE` in `lib/wikiparse.py`** lists the word for "file" in English, Persian and Arabic. Without the edition's own, the text of a picture
  link may stay in a definition.
- **`TAGS` and the `_RANK_…` lists in `lib/owndict.py`** know what a label means: that عامیانه is "colloquial", that *antic* is old. A label they do not know
  is shown as it is and taken for a field of knowledge when senses are put in order.
- **A new habit needs new code.** Catalan, the fourth edition, added about forty lines to `lib/wikiparse.py`: sections opened by a template, and idioms in
  bullets. The recipe can only switch on what the reader can do.

## 6. Which languages have it

Four recipes, and one file that holds only pointers (Chinese). The other languages have their own dictionary from kaikki.org, and English needs none.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.ownwiki.json` |
| Arabic | `ar` | `lib/lang/ar.ownwiki.json` |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | — |
| English | `en` | — |
| Hindi | `hi` | `lib/lang/hi.ownwiki.json` |
| Spanish | `es` | — |
| Chinese | `zh` | `lib/lang/zh.ownwiki.json` |
| Catalan | `ca` | `lib/lang/ca.ownwiki.json` |

Without one: `it`, `ja`, `fr`, `de`, `tr`, `en`, `es`.
<!-- languages:end -->
