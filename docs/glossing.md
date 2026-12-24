# Glossing made by Parseh itself: the contract

a0.8.7. Parseh writes glosses for books and videos on the computer, with no LLM anywhere: each language's own
dictionary as the inventory of senses and idioms, a compiled lexicon of equivalents, a chooser that lets several
witnesses vote, every model optional. This file fixes the NAMES and SHAPES where the parts meet. Each part's inside
is its own lane's, documented in the section given to it at the end.

Two products, one tool:

- **The vocabulary tools informed.** The dictionary panel, the sources sidebar and the Vocabulary list show what the
  tool chose for this word in this sentence, as those tools show things, with what chose it in a line.
- **"Parseh itself" as a way to have glosses written**, beside the external LLM: same fields (`kana`, `tr`, `voc`,
  `en`), same landing rules, not marked differently on the page.

The rule (it replaces the one in `lib/lookup.py`, `lib/mt.js` and `docs/languages.md`, workstream K): a bare look-up
or a bare machine translation is never written as a gloss; what this tool chose, from sources that agree, is.

Shared conventions:

- **Offsets.** Every span is `[start, end]` in characters (Python `str` indices) of the sentence text as the seam
  receives it, NFC. Parts never exchange tokens: they exchange spans, and each part tokenises as it likes.
- **Codes.** `code` is a language code (`fa`), `gloss` the learner's language (`en`, `it`), `variety` a variety's
  key (`egy`) or `None`. A file stem is the language's `key` (`ar.egy`), as `lib/lookup.py` names its files.
- **Nothing raises for "not installed".** A part that lacks its data answers empty (`[]`, `None`), and the caller
  goes on with the levels it has. An exception is a bug or a broken file, and the caller treats it as "not
  installed" with the reason kept.
- **No part needs a model.** A part that uses one asks `glosslevels` first and has a path without it.

## The levels: what is installed

`lib/glosslevels.py` (built, `tests/test_glosslevels.py`). It loads nothing and costs about 3 ms, so it can be asked
per sentence.

```python
got = glosslevels.installed(code, gloss, variety=None)   # -> Installed
got.has("translator")      # one of LEVELS
got.names()                # the levels here, in the table's order
got.earned("pick")         # may the writing model be asked this job here
got.as_json()              # {"language", "gloss", "variety", "dictionary": {"bilingual", "own"}, "analyzer",
                           #  "corpus": {"corpus", "pack"}, "translator", "sentence", "writing", "installed", "notes"}
```

| Level | True when | Asked of |
|---|---|---|
| `dictionary` | the bilingual dictionary or the language's own one can be read (a variety: its own file, else the standard language's) | `lookup.available`, `owndict.available` |
| `analyzer` | an analyzer reads the language; never for a variety (`notes` says why) | `analyzer.available` |
| `corpus` | the pair's corpus or its Words pack is there | `corpus.available`, `wordpack.available` |
| `translator` | a translator language → learner's language is installed | `translators.available` |
| `sentence` | a sentence model knows the language: `{"name", "kind": "light" \| "labse", ...}` | `glossmodel.installed`, else LaBSE's `sentmodel.status` |
| `writing` | a writing model is configured: `{"name", "size", "jobs": [...]}`, `jobs` those it earned for this language | `glossmodel.installed` |

The levels are separate downloads: they add up but do not depend on one another. Which of a level's witnesses run is
the chooser's business; what Settings says each level adds is the `models` lane's page.

## The seam: gloss these chunks

`lib/glossing.py` (signatures now, built in E and G by `core`). The pages and the glossing option call it and
nothing below it.

```python
glossing.gloss_units(code, gloss, units, variety=None, context=None, say=None, cancel=None)   # the glossing option
glossing.choose_at(code, gloss, sentence, span, variety=None, context=None)                  # a vocabulary tool
```

`units` is what `glossland.region` gives (below): sentences with their chunks, each chunk's span and `todo`.
`context` is `{"surface": "book" | "video", "dir": <the folder>, "field": [label, ...], "translation": {sentence
key: text}}`, every key optional; the earlier glosses of the same book or video are read from its record by the
seam itself.

`gloss_units` → one entry per unit, in order:

```python
{"key", "address",
 "chunks": [{"j", "fa", "kana", "tr", "voc", "en", "evidence": ChunkEvidence}],   # every chunk of the sentence
 "words": [WordChoice, ...]}                                                       # every word and unit chosen
```

A chunk not to do comes back with its `fa` only. A chunk to do comes back complete (`en` always, `tr` where the
language requires it, `kana` where it has a reading): the owner's rule is that the glossing option writes every
chunk, and where only one source speaks (the commonest meaning, or the translation's word alone) it still writes
`en` and leaves `voc` empty.

`choose_at` → one `WordChoice` for the word or unit at `span` in `sentence`, the same chooser on one sentence.

```python
WordChoice = {
  "span": [s, e],                    # the word as the page has it
  "unit": Unit | None,               # the unit it belongs to (units lane)
  "lemma": "...",
  "sense": {"id", "definition", "labels", "source"} | None,   # the lexicon's sense chosen, in the language
  "equivalent": "...",               # in the learner's language; "" where nothing settled one
  "explanation": "...",              # the translator's rendering of the definition, for the panel only
  "alts": [{"equivalent", "sense", "votes"}],
  "endings": [Ending],               # units lane
  "sound": "...",                    # sound lane, the word's part of the line
  "voc": "\\dw{...}{...} ...",       # the ready vocabulary line, as the sources sidebar inserts it today
  "how": "...",                      # one line in words: what chose it ("the translation uses it; 3 sentences of the corpus")
  "evidence": Evidence}
```

## Landing

`lib/glossland.py` (built, `tests/test_glossland.py`: every fixture book and video, byte for byte).

```python
units  = glossland.region(surface, where, first, last, mode="fill")      # surface "book" | "video"; mode fill | perfield | regloss
report = glossland.land(surface, where, first, last, glossed, mode="fill", confirm=False, marks=None)
```

A unit: `{"key", "address": {"at": "ch1:1.2"} | {"i": 7, "start": 12.5}, "sentence", "chunks": [{"j", "fa",
"words", "span", "todo", "vals"}]}`. `sentence` is the chunks' `fa` joined by the language's word separator, so a
chunk's `span` is exact. `todo` is `lib/glossregion.py`'s own: `True`, a list of blank fields (per field), or `None`.

`land` turns the seam's answer into the very document an LLM's answer is and calls `glossregion.book_apply` or
`video_apply` with the same mode: written, kept, dropped, half glossed, confirmed for a re-gloss are decided there and
only there. A chunk of Parseh's answer carries `fa` and the four fields, nothing else. `glossregion.py` is not
changed; `glossland` reads its `_book_units`, `_video_units` and `_todo`.

## The record of evidence (E)

Each written gloss keeps, out of sight, which sources agreed on it, so a later level can do again only what was weak.

```python
Evidence = {
  "v": 1,
  "level": ["dictionary", "corpus", ...],          # Installed.names() when it was chosen
  "chose": "sense:<id>" | "unit:<id>" | "grammar" | "template" | "translation" | "first",
  "witnesses": [{"w": <witness>, "for": <alt index>, "weight": <float>, "ref": "<where, in words or an id>"}],
  "agree": <int>,                                  # independent witnesses on the choice
  "weak": <bool>,                                  # one source only, or the commonest meaning by default
  "model": {"job", "name", "check"} | absent}      # a writing model's answer, and the check that kept it
ChunkEvidence = {"v": 1, "level": [...], "words": [<index into words>],
                 "en": {"from": "alone" | "span" | "composed", "agree", "model"?},
                 "tr": {"how": <the sound line's how>}, "weak": <bool>}
```

Witness names, fixed: `unit`, `grammar`, `pos`, `government`, `neighbours`, `translation`, `links`, `nearness`,
`field`, `earlier`, `frequency`, `first`, `model`.

Kept per book and per video in `glossing.json` beside `reading.json` (books) or `annotations.json` (videos):
`{"v": 1, "chapters" | "captions": {<address>: {"by": "parseh" | "llm" | "hand", "rules": <int>, "level": [...]}},
"chunks": {"<address>#<j>": {"fa": "...", "evidence": ChunkEvidence, "words": [WordChoice without voc]}}}`. A chunk
whose `fa` no longer matches is stale and ignored. Whether sync carries the file with the book is lane I's, with
`lib/syncunits.py`.

## The compiled lexicon (C)

`lib/glosslexicon.py` (schema and signatures now, built by `core` after `dict`). One SQLite file per language and
learner's language, `lexicon/<key>-<gloss>.db`, made on the computer, never synced, a word compiled the first time a
book, a video or a pack needs it. `LEXICON_FORMAT` is raised when a reader before would read it wrong; `rules` in
`meta` when compiling changes, so a word compiled before is compiled again when next asked.

```sql
meta   (key PRIMARY KEY, value)            -- format, rules, sources: {"<source id>": "<stamp>"}
head   (id, text, folded, kind, pos, parts, compiled)
       -- a word or a unit; kind word | idiom | compound-verb | split-verb | phrase | proverb;
       -- parts: the unit's folded lemmas joined by one space; compiled: the sources stamp it was made with
sense  (id, head_id, n, origin, entry, line, pos, definition, labels, gov, seen, share)
       -- origin own | bilingual | pack; entry/line: where in that dictionary; labels comma-joined;
       -- gov: what it governs (obj:, with-, aux:, the Arabic preposition); seen: corpus sentences put with it
example(sense_id, text, trans)            -- in the language; trans '' where none
synonym(sense_id, word)
equivalent(id, sense_id, text, rank, trust, agree)
       -- trust: the best source behind it, 1 human translations ... 6 a writing model (the brief's C order)
proof  (equivalent_id, kind, ref, count, score)
       -- kind human | en-tables | bilingual | definition | roundtrip | model; one row per source that gave it
explanation(sense_id, text, provider)     -- trust 7: the translator's rendering of the definition, never the gloss
neighbour(sense_id, folded, count)        -- which meaning beside which neighbour, from the aligned corpora
```

```python
glosslexicon.path_for(code, gloss)                     # lexicon/<key>-<gloss>.db
glosslexicon.compile_words(code, gloss, lemmas, variety=None, say=None, cancel=None)   # -> how many compiled
glosslexicon.senses(code, gloss, text, variety=None)   # -> [Sense] of a word or unit, compiling it if needed
glosslexicon.earning_items(code, gloss, n)             # -> questions with known answers, for the models' earning
```

A `Sense` is a `sense` row with its `examples`, `synonyms`, and `equivalents` (each with its `proof` rows).

## What `dict` gives (B)

The language's own dictionary, read through one module (proposed name `lib/owndict.py`; the tables and the file
names are `dict`'s, `dict/<key>.own.db` proposed). What the lexicon and the units need to read:

```python
owndict.available(code)            # can it be read (code may be a variety's key)
owndict.sources(code)              # [{"id", "name", "licence", "url", "pages", "entries", "yield"}]: more than one per language allowed (KeNet)
owndict.entries(code, word)        # -> [Entry] whose headword, redirect or written form folds to `word`
owndict.entry(code, id)            # -> Entry
owndict.multiword(code)            # -> iterator of (id, headword, kind): every entry of more than one word
```

```python
Entry = {"id", "source", "headword", "pron",      # pron: the pronunciation as the edition writes it (/دَست/), '' if none
         "pos", "kind",                           # word | idiom | compound-verb | proverb | phrase
         "under": <id> | None,                    # the entry an idiom or compound is listed under
         "senses": [Sense]}
Sense = {"n", "definition", "labels": [...],      # labels in the edition's words ("عامیانه") and, mapped, in the
                                                  # bilingual dictionary's tags ("colloquial", "figurative")
         "gov": "...",                            # what it governs, where the edition says ("يتعدى بالباء")
         "examples": ["..."], "synonyms": ["..."]}
```

The translations lists of an edition are not read (B2). The yield per edition goes on the Settings page.

## What `units` gives (D)

`lib/glossunits*.py`, `lib/glossendings*.py`.

```python
glossunits.units(code, sentence, analysis=None, variety=None)    # -> [Unit], every word of the sentence covered once
glossendings.endings(code, gloss, unit, analysis=None)           # -> [Ending]
```

```python
Unit   = {"span": [s, e],                        # from its first piece to its last
          "pieces": [[s, e], ...],                # a split verb or an ending written apart has several
          "kind": "word" | "idiom" | "compound-verb" | "split-verb" | "ezafe" | "clitic" | "suffix-chain"
                  | "phrase" | "proverb" | "grammar",
          "lemma": "...",                         # the headword it is looked up by
          "entry": {"dict": "own" | "bilingual" | "pack", "id", "headword"} | None,
          "checked": "parse" | "dictionary"}      # parse: the analyzer agreed (relation compound:lvc, ...)
Ending = {"span": [s, e], "piece": "...", "name": "...",     # name in the learner's language, by template
          "feature": "Number=Plur" | ...}
```

`analysis` is `lib/analyzer.py`'s `Result` for the sentence, or `None` (no analyzer). `grammar` is a word of the
closed lists (never glossed, function words). The cut (`lib/chunker.py`) asks `units` so it never cuts inside one
(G).

## What `sound` gives (F)

`lib/glosssound*.py`: one function for a line's sounds, the same for the Words line, the panel and the option.

```python
glosssound.line(code, sentence, units=None, analysis=None, variety=None)
# -> {"tr": "...", "kana": "...", "pieces": [{"span", "sound", "how", "alts"}]}
```

`tr` is what the chunk's `tr` would hold for the whole sentence, `kana` where the language has a reading ('' else);
the seam cuts both by span. `how` is `wordsound.choose`'s.

## The models (H)

`lib/glossmodel*.py`, the `models` lane's. Every call answers `None` when no model is there or the job was not
earned; the caller always has a path without.

```python
glossmodel.installed(code)        # -> {"sentence": {"name", "kind", ...} | None, "writing": {"name", "size", "jobs"} | None}
glossmodel.sentence(code)         # -> an open sentence model (a context manager) or None:
    .score(pairs)                 #    [(a, b)] -> [float], as sentmodel.Scorer.score
    .links(items, layer=None)     #    as sentmodel.Scorer.links: word links of a sentence pair
    .near(text, others)           #    -> [float]: nearness of a sentence to texts in the SAME language
                                  #       (a sense's definition and examples)
```

The only three questions a writing model is ever asked:

```python
glossmodel.pick(code, gloss, sentence, span, options)       # -> an index into options, or None
glossmodel.order(code, gloss, sentence, span, options)      # -> a permutation of the indices, or None
glossmodel.smooth(code, gloss, phrase, meanings)            # -> the phrase made natural, or None
```

`options` are the chooser's candidates in words (`{"equivalent", "definition"}`), never an open question. An
answer is KEPT ONLY WHEN A MECHANICAL CHECK AGREES, and the check is the caller's (core): a pick must be one of the
options and agree with at least one other witness; an order is kept as a tie-break only; a smoothed phrase must keep
every meaning of `meanings` and add no word of meaning (the content words of the result are those of the input or
their listed forms). The earning on install asks `glosslexicon.earning_items` and records per language the jobs
passed; `jobs` in `installed` is that record.

## Each lane's own section

Each lane documents its inside here, under its heading, once it has merged this contract.

### B. The languages' own dictionaries (`dict`)

`lib/owndict.py` is the reader the seam above names, with the shapes it gives; `lib/wikiparse.py` is Parseh's own
parser of an edition's dump; `lib/lang/<code>.ownwiki.json` is an edition's recipe.

**What it is on disk.** One file per source, `dict/<code>.own.<source>.db` (`dict/fa.own.wiktionary.db`), not the
`dict/<key>.own.db` proposed above: a language may have more than one source (Turkish's KeNet beside its
Wiktionary), and each is fetched, updated and removed on its own row of Settings → Reading help. A source's id is
`<code>.<source>` (`fa.wiktionary`); an entry's id is `<code>.<source>:<row>` (`fa.wiktionary:1234`), valid while
that file is installed (a rebuilt file numbers its rows anew; nothing outside the glossing's own run keeps one).

A source is declared in `lib/languages.json` (`own_dicts`, a list per language) in one of three forms:

- **kaikki-native.** A ready extract of a non-English Wiktionary by kaikki.org (Turkish, Italian, French, German,
  Spanish, Japanese, Chinese). Rebuilt there weekly, so not pinned; the digest of what came is written in the file.
- **wikimedia-dump.** An edition kaikki does not extract (Persian, Arabic, Hindi, Catalan). The edition's dated
  dump, pinned by size and SHA-256, read by `lib/wikiparse.py` with the edition's recipe; where Wikimedia no longer
  serves that date, the newest finished dump, checked by the SHA-1 Wikimedia publishes.
- **wordnet-lmf.** A wordnet in the Global WordNet Association's LMF (KeNet, Turkish's second source), pinned to a
  commit by size and SHA-256: each lemma an entry, each of its senses its synset's definition and examples, the
  synset's other members its synonyms, an antonym synset's members its antonyms; a lemma in parentheses ("(özel
  isim)") is a class, not a word, and is left out.

**English** declares none: its dictionary (`dict/en.db`, the English Wiktionary's English entries) already is English
explained in English, so it is read in place as English's source `en.bilingual` (`format: "bilingual"`): no row and
no download of its own (`owndict.fetched(code)` leaves it out; `installed` says yes), its senses' tags as labels, its
examples by sense; it has no synonyms by sense and no idioms listed under a word, and `units` finds nothing in it
(`multiword` lists its entries of several words). The Arabic varieties declare none and fall back to standard
Arabic.

**The tables.**

```
meta     key, value: name, source, licence, url, revision, sha256, built, rules (OWN_RULES), language, format,
         yield (JSON), and the counts: entries, senses, examples, idioms, proverbs, compounds, phrases, sounds ...
entry    id, word, folded, pos (UD's word: noun verb adj ...), kind (word | phrase | idiom | proverb |
         compound-verb), sound (the written pronunciation), hint (a partial vowel hint, Moin's "مُ تَ بِ"),
         labels (JSON: a field, a register), page
sense    id, entry_id, n (the page's order), gloss, labels (JSON, the edition's words), gov (rules 2: the
         preposition a verb governs, as the page writes it: "يتعدى بعلى")
example  sense_id, n, text, ref (who wrote it), trans (a translation, where the edition gives one)
related  entry_id, sense_id (NULL: the entry's), rel (syn | ant | idiom | proverb | compound-verb | derived | see),
         word, folded
part     folded, entry_id, n          every word of an entry that is not a single word
form     form, folded, lemma, tags    an inflected form the edition lists ("a form of X" is never a sense); one
                                       row per form and lemma, its readings' tags united
redirect page, folded, target         a page that only sends to another (فکر کردن -> فکرکردن)
```

**Folding** (`owndict.fold(word, code)`): NFC; joiners and spaces left out; the Arabic-script letters written two
ways made one (ي ی, ك ک, ة ه, أ إ آ ٱ ا, ۀ ه); in an Arabic-script language every vowel sign dropped; Turkish and
Azerbaijani İ → i, I → ı; case folded. So فکر کردن, فکرکردن and فکر‌کردن meet the same entry.

**How the reader fills the contract's shapes.**

- `available(code)`: one of the language's sources installed. A variety's key is asked as itself (it declares no
  source today, so `False`); `lib/glosslevels.py` then asks the base language.
- `sources(code)`: every declared source, installed or not, as `{"id", "name", "licence", "url", "pages",
  "entries", "yield"}` (pages, entries, yield from the installed file; 0, 0, `{}` where it is not here), beside
  what `languages.json` declares (`key`, `format`, `revision`, `credit` ...).
- `entries(code, word)`: the entries whose headword folds to `word`; where none, those of the page `word`
  redirects to (`via: "redirect"`); then the lemmas `word` is a listed form of (`via: "form"`, `of`, `tags`).
- `entry(code, id)`, `multiword(code)` (every entry of two words or more, `(id, headword, kind)`), and
  `units(code, word)`: the multi-word entries that hold one word, with where it stands (`n`).

Entry: `headword` is `entry.word`; `pron` is `entry.sound` ('' where the page writes none); `under` is the entry
whose page lists this idiom, proverb or compound verb (from `related`), `None` for a word or where no page lists
it. Sense: `definition` is `sense.gloss`; `labels` are the edition's words followed by the bilingual dictionary's
tags they mean (`owndict.TAGS`: عامیانه and گفتگو → colloquial, کنایه and مجاز → figurative, قدیم → archaic;
kaikki's figuratively and metaphoric → figurative, informal → colloquial; Arabic's متعد, لازم, قديم, كناية,
عامية, مهجور; Hindi's पुं॰, स्त्री॰, स॰, अ॰, पु); `gov` is what Arabic's senses write apart ("يتعدى بالباء", "لا
يتعدى"), '' elsewhere; `examples` are the example texts, at most three,
`synonyms` the sense's own. Extras the shapes do not name: on an Entry `hint`, `labels` (the entry's own: an
Academy field), `page`, `related` `[(rel, word)]`, `source_name`, `via`; on a Sense `antonyms` and `cited`
(`[{"text", "ref", "trans"}]`).

**What is never read.** An edition's translations lists (ترجمه, برگردان, `{{عنوان|بر}}`); a page outside the
language's part; Bahari's Gilaki-Persian pages (by category, unless the page is also filed as Persian); a sense
that only names another headword's form.

**A Persian page, as `lib/wikiparse.py` reads it.** The language part by heading (فارسی, `{{عنوان|فا}}`); each
part-of-speech heading starts an entry, a second bold headword on the page its own entry (دست‌افشاندن under
دست); numbered lines are senses, a leading "(X):" or a known word a label; `#:` lines the sense's examples (three
kept, 240 characters each); the idiom and proverb sections split at the edition's markers ("X: meaning", "X =
meaning") into entries of their own with their own senses, listed under the page's word; a two-word entry ending in
one of the recipe's light verbs is a compound verb, and so is a line of a part-of-speech section that writes the
page's word with a light verb and its meaning ("#قال گذاشتن: …", "#[[قال کردن]] …"): its own entry under the page's
word, not a sense; a listed `*[[باران آمدن]]` is named under باران as a compound verb. Moin's pages, whose senses sit under the etymology heading with
his abbreviations (اِ, ص, مص, حر اض), are read by the recipe's abbreviation table. The pronunciation is kept only
where its letters, vowel signs taken away, are the headword's; otherwise it is a `hint`. An examples-section line with no idiom marker is read only where its own form says what it is: `~` stands for the
headword (مثل ~ که … کنایه از: …), a verse of two halves of like length or a line beginning مثال: is a quotation (the
poet in brackets its `ref`), kept only on a page of one entry of one sense, and short words between commas (میل،
رغبت.) are a sense defined by synonyms. A line the parser still cannot place is counted (`example_lines_not_split`)
and sampled in the yield, never kept.

**An Arabic page.** Entries sit under the vowelled spelling and most pages are vowelled inflected forms. The fold
drops the vowel signs, so a bare word of running text (ذهب) meets every vowelled entry it can be (ذَهَب, ذَهَبَ, ذَهَّبَ),
each with its vowelled headword as `pron`. A form page names its lemma by root and pattern (`{{صيغة فعل|جذر=…|وزن=…}}`),
resolved after the whole dump is read through the lemma page's `{{تصريف|جذر=…|وزن=…}}`: يكتبون → كَتَبَ. A lemma whose
senses Wikidata's lexemes hold (`{{معجمية|L…}}`, not fetched) is kept as an entry without senses, so its forms still
reach it. The article ال is not peeled here (the look-up's job).

**Arabic's second source: Wikidata's lexemes** (`ar.wikidata`, CC0; the owner, 2026-12-22). There is no extract
per language: the dated dump of every language's lexemes (`wikidatawiki/entities/<date>/wikidata-<date>-lexemes.json.bz2`,
500 MB) is fetched and read for the lexemes of Arabic (Q13955) -- 210 s and 56 MB of memory on this computer; the
query service would have needed ~40 paged queries for 1.8 million form rows from a live, undated store. Pinned by date
and sha256 like a Wiktionary dump; Wikimedia keeps entity dumps a few weeks, so where the date is gone the newest is
taken, checked against its `wikidata-<date>-sha1sums.txt`. A sense counts only where it is glossed in Arabic; one
glossed only in English (or Bengali, French ...) is counted apart and not kept. A lexeme with no Arabic sense is no
entry and its forms are not kept. The vowelled lemma is `pron`; usage examples (P5831) go to the sense they
demonstrate (P6072); synonyms and antonyms (P5973, P5974) are the lemma of the sense they name. Dump of 2026-12-16:
85,932 Arabic lexemes, 10,157 with a sense in Arabic (9,588 of them verbs), 21,382 senses in Arabic, 2,134 senses
glossed only in another language, 285,410 forms of those entries (of 1,821,281 forms in all); it gives senses to
9,312 of the 9,541 Wiktionary lemmas that had none (by their vowelled headword). Read with the Wiktionary by a reader of 60 common Arabic words (55 the same as the
round before): the right entry came from the Wiktionary for 24, from both for 6, from Wikidata alone for 2 (الليلة,
حول), from neither for 28; entry right/partly/wrong 17/15/28 (15/18/27 before). Wikidata's Arabic senses are 94 %
verbs, while the common words a reader misses are particles and words with a pronoun attached (له, معي, غير, أيضاً),
which neither source holds as an entry: that, not Wikidata, is where Arabic's own dictionary is short.
**Arabic's own dictionary is asked AFTER the look-up's peel** (و ف ب ل ك س ال and the pronoun suffixes), and a
particle comes from the bilingual dictionary. Asked whole, a word with a pronoun or a particle attached reaches a rare
verb of the same letters, often one with no sense (أنها -> أَنَهَ, معك -> مَعَكَ, له -> لَهَّ, أمي -> أَمَّى); asked
by its peeled form it reaches the usual word first (أن, مع, ل, أب, أم, كتاب, بيت, ذهب, منزل). Still short after the
peel: ب alone reaches nothing, a present like يذهب lists the causative أَذْهَبَ before ذَهَبَ, and غير and أيضًا are
not particles in either own source (غَيَّرَ and آضَ are what they reach).

**Read again on the files as built (turn 5)**, the same 60 words a language, one reader each: Persian entry 51/5/4 ->
50/5/5, senses ok/order/junk/thin 35/4/17/4 -> 42/3/7/8 (the etymology essays one editor wrote over many pages,
as a sense or as an example under one, are out: `not_a_sense` now also matches their phrases -- "در زبان معیار باستان
... قابل تجزیه", "از دو بخش آر - مان", "زبان‌شناسان", "نگارنده یِ این پیام" -- anywhere, and a dialect's sense
"در گویش گنابادی یعنی ..." stays; 288 senses and 167 entries made only of them); Italian 38/21/1 -> 39/20/1, senses
42/12/3/3 -> 40/14/2/4 ("definizione mancante; se vuoi, aggiungila tu", 9,391 placeholders, and Chinese's
"此詞的含意不確定。", 148, are no senses); Chinese 56/4/0 -> 55/4/1, senses 55/5/0/0 -> 55/4/0/1; Hindi 42/7/11 ->
43/5/12, senses 42/3/3/12 -> 41/3/3/13 (the printed dictionary's marks out of a gloss -- "^६", "†", a leading
"वि"/"पुं" -- by the recipe's `gloss_strip`, 1,514 glosses; a gender alone, "पुं ।", no sense by `gloss_drop`, 70).
What remains is mostly not the parser's: a form the look-up has to reduce first (Hindi करता, होता; Persian برم,
اینه), a homograph order the page gives (Italian's noun before the verb, Persian سر), a field label on the usual
sense (Italian uomo, volta).

**Persian's bilingual romanization needs a rebuild**: getdict's rules for Persian alone are raised to 2
(`DICT_RULES_FOR`, `rules_for(code)`), so a `dict/fa.db` built before says so in Settings -> Reading help with
Rebuild, and no other language's dictionary does. The own dictionaries are new in this version and keep
OWN_RULES 2: nobody has one built by older rules.

**Chinese (turn 6).** `pron` is Mandarin's Pinyin only: a reading tagged Mandarin and Pinyin with no place of its
own (Chengdu's Sichuanese is another variety), never another variety's IPA (這隻 was given Hakka's /li̯a³¹ t͡sak̚²/);
none, and the entry has none. One reading a row: the page's "fǎyǔ，fàyǔ" is two, its tone notes ("zhèi (zhe⁴,
zhei⁴)") out; `pron` is the first, the page's, and the Entry's `prons` lists every reading in that order, read from the
file's `pron` table (an entry of one reading has no row there; a file built before the table gives `[pron]`). Rebuilt:
entries with a reading 65,597 -> 56,241 (6,946 were another variety's IPA, the rest Hakka's, Cantonese's ... only),
joined readings 2,219 -> 0, tone notes 5,858 -> 0, 5,394 entries with several readings (11,449 rows).
The bilingual dictionary (lib/getdict.py) wrote a traditional page's ALTERNATIVE forms' simplified spellings as
the page's (媸 lists 這, so 这 -> 媸; 吗 -> 咩, 没 -> 歿): such a row stays only for a spelling nothing else leads to
and that is no headword (a copy of a built dict/zh.db: 8,477 rows of 474,974 out, 14,117 kept as the only way in);
Chinese's getdict rules are raised to 2, so a dict/zh.db built before is offered Rebuild. Where a simplified
spelling is the own simplified form of several pages (发: 發, 髮), the look-up orders them by entry id; the build has
no frequency to put the commonest first.

**A Hindi page.** Most of the edition is the Hindi Shabdsagar (1920s) pasted a line per word under शब्दसागर: a line
reader (`dictionary_lines` in the recipe) joins the lines the paste broke, reads the part of speech, numbered senses,
quotations (old poetry), मुहा॰ idioms with their meanings, the verbs a word is used with as compound verbs, and दे॰ X as
a redirect. It gives no pronunciation; its senses are mostly lists of synonyms.

**A Japanese record** (kaikki) is defined on its kana page and lists its kanji spellings: the entry is put under the
first kanji spelling with the kana as `pron` (水, みず), the kana and the other spellings are form rows, and a kanji
page that only points at its kana page is left out. A kanji's own page lists every reading; its `pron` is the one its
first sense names, （て）. Chinese: Mandarin's Pinyin as `pron`; a simplified spelling that only sends to the
traditional page is a redirect (学习 → 學習).

**The order of an entry's senses** is its page's, in every source, and `n` keeps it. Nothing in any source ranks
senses by use: Persian's are Moin's order, a homograph to an etymology section in the page's order (سِرّ before سَر);
Arabic's and Catalan's are the page's; Hindi's the Shabdsagar's; the kaikki editions' the edition's (Turkish's mostly
the TDK's); KeNet's one synset an entry, in the order of the synsets' ids. What the sources do give is a sense's
labels -- a field, a dialect, rarity, age -- on 3 % of Persian's senses, 8 % of Arabic's, a quarter of Catalan's and
of Turkish's, a third to a half of the other kaikki editions', none of Hindi's or KeNet's. `entries(code, word,
usual_first=True)` (and `entry(..., usual_first=True)`, `usual_first(entry)`) reads them: the plain senses first,
then those only a field speaks for, then a dialect's, the rare, the old (archaic, obsolete, dated, literary, قدیم),
each group in the page's order, none dropped; `sense_rank(labels)` says where a sense goes (0 to 4, by its furthest
label). A label no list names counts as a field: the long tail of every edition is topics in its own language
(köyler, 職業, Plantas). Of the entries, usual_first moves only the one spelt as the word is written ahead of
the others of its source (weg before Weg); homographs keep the page's order -- ranking them by their number of senses
put avere the verb first but 大家 "a noble family" before "everyone", and was dropped.

**What the readers of 60 common words found** (turn 3; the table and each language's faults are in the lane's
hand-over). The build's faults, mended: a Persian line that names itself an etymology (ریشه‌شناسی) or repeats its
headword, a grammar note left in an open parenthesis, a second numbered line glued to the first (`.#واژه`) and a
headword in the page's sign inside a sense (`؛~ خور کردن`) are not senses; an Italian "terza persona ... di piacere"
the edition gave no form_of is a form row; a sound's markup and placeholders (`^((h muet))`, `[…]`, a lone slash) are
cleaned; a Turkish compound verb is two words (birlikte hareket etmek is an idiom); an entry that holds the word twice
is attached once. The faults that are the sources' and stay: Arabic's particles with a pronoun ending meet rare
verbs (the peel is the look-up's), Hindi's verb forms have no form table, the kaikki editions put a noun before the
verb a form belongs to (puedes: poder the noun), and Japanese and Chinese pages attach no idioms.


**The yield** is in `meta.yield` and on the Settings row (entries, senses, idioms and proverbs, size). The numbers of
each build, per language, are in the lane's hand-over; Persian (dump of 2026-12-01): 157,355 pages, 76,208
understood, 83,759 entries, 103,716 senses, 312 idioms and 13 proverbs with their own definitions, 2,724 compound
verbs, 11,505 written pronunciations.

**Rules.** `OWN_RULES` is written to `meta.rules`; a file of lower rules says so on its row, with Get it again.

### C. The compiled lexicon (`core`)

### D. Units and endings (`units`)

`lib/glossunits.py`, `lib/glossendings.py`, `tests/test_glossunits.py`. Built for Persian, Turkish and Italian; every
other language runs the same code with a default recipe (the dictionary's entries of several words, adjacent, and
the parse) and names no ending yet.

**One path, a recipe per language.** `glossunits.RECIPES` says per language how far apart a verb entry's pieces may
stand with and without a parse, its placeholders (کسی, qualcuno, birini), its endings and prefixes written apart,
whether it has the ezafe, verb groups, stressed forms (Italian «vàdo»), inflected pieces (Turkish «aklına gelmek»)
and whether the parse's `fixed` counts.

**Where a unit comes from.** All candidates are pooled, then the best claim their words: the longest first, then
the parse's light verb, then a form as written, then pieces the parse links, then the smallest gap. Nothing runs
across a stop or a comma.

1. A run of words that is a written form of an entry of several words (تماس گرفتم): `checked` dictionary, sure.
2. An entry's pieces found over the sentence's lemmas (the look-up's headwords and the analyzer's), in order, within
   the recipe's gap (فکر … نمی‌کنم, «ho molto bisogno»). With no parse it is kept with `sure` false; with one, a
   gapped match the parse does not link is dropped.
3. The parse's own `compound:lvc` and `compound:prt` (and `fixed` where the recipe says): only a verb on the
   language's `light_verbs` list (`lib/lang/<key>.chunk.json`), a NOUN, ADJ or ADV the dictionary has as itself,
   carrying no case. Its lemma is named as a dictionary would (غلتی زد → غلت زدن), with the entry where there is one.
4. A word said twice (pırıl pırıl), an ending or a verb prefix written apart (کتاب ها, نمی سوزانند): rules.

**An entry however its words are spelled.** Each space or zero-width joiner between an entry's words may stand as a
cut or be closed, so a headword matches a text that writes it another way (چشم به راه: چشم به‌راه; hiç bir şey:
hiçbir şey; سر به‌زیر: سر به زیر); a verb entry's verb is never closed onto the word before it. Persian also takes
a compound verb whose noun holds a complement by its ezafe, the object marker after it (بنای التماس و تضرع را
گذاشت: بنا گذاشتن): the noun's ezafe written (a kasra, ۀ, ی after ا or و) or the parse's, one to four words of no
verb between, را, the verb at once; not where an ezafe before holds the noun (حسابِ کارِ خود را کرده is حساب کردن)
or a person follows it (دستِ رون را کشید: Ron's hand). A noun the parse takes for a preposition of the word after
it carries that ezafe unwritten (پی خیالات خود را گرفته: پی گرفتن); a true preposition, no noun in the dictionary,
carries none. A grammar word and که written apart are the word the look-up
reads written together (این که: اینکه, همین که, وقتی که), never a pronoun's (چیزی که).

**Guards, each from what a reader found wrong** (turn 3):
- A closed-list word (`lib/lang/<key>.chunk.json`) takes its class's reading first (ona: o, not on), and matches
  an entry only as itself, never through a headword it shares a spelling with (dei is no di, no dio).
- No unit from an article and a possessive (i suoi). No unit from an own entry made only of grammar words and the
  recipe's `auxiliaries` (non essere, است که), or with a grammar word at its end or a conjunction, a particle or
  the object marker (the recipe's `object_markers`: را, رو) at its start (آدم رو, آید و, رو داشتن). The bilingual
  dictionary's own set phrases of grammar words stand (به سوی, با هم, bir daha).
- Persian (`lvc_strict`): a verb entry whose pieces stand apart is dropped where the parse makes the noun the
  verb's subject, object or complement (غول … کرد is no گوش کردن); the parse's light verb takes no grammar word and
  no noun with an ending on it (خانه‌ام کردم); the object marker opens no unit; ها after a verb is the spoken
  emphasis, not a plural written apart.
- Of two entries equal in every respect, the bilingual one is kept (it has a meaning in the learner's language),
  the same on every run.

The entries of several words are read once per language from the bilingual dictionary and from
`owndict.multiword(code)` (an own entry the bilingual one already has, by the same pieces, is not added twice; no
module or no file is no fault). A Words pack's `compound` table marks a unit `attested`; it adds none.

**What `units()` answers beyond the contract**, kept beside its keys: `words` (the pieces as written), `sort`
(read()'s finer kind: compound noun, name, doubled word, pronominal verb, ending written apart), `sure`, `source`
(dictionary | parse | parse+dictionary | rule), `relation`, `attested`, and on a unit of kind name `name_by`, why it
is one, its strongest witness: `entry` (the dictionary's name entry), `title` (a title before or after it), `propn`
(the analyzer), `beside` (beside another name), `names` (the caller's `names`, the translation's capitals), `guess`
(none). A word the parse keeps whole that the look-up reads only as spoken Persian is that word, never a name, where
the language's own dictionary has it whole as a noun (تابلو, signboard; تام, there an adjective, stays Tom). PERSIAN
WORD FORMS no source knows: a noun or an adjective of the dictionary and a past or participle form of شدن / کردن /
بودن written without a space (کندشده, سفیدکرده) are the two words, as with a half-space; a productive prefix (پر
full of, بی without, کم little, هم same) before a noun of the dictionary (with its endings, a degree -تر / -ترین on
the whole, or two nouns joined by و) is that noun, its endings naming the prefix and `composed`, the unit's `sort`
"composed": never an entry of its own. A verb written with a joiner that the dictionary lists under one verb, and
without it under more (می‌کنم: کردن; میکنم: also کندن), carries the others' readings after its own. One verb's past
before another's present subjunctive of the same spelling (برد: بردن, not رفتن). (ن)می + the past stem, formal or spoken (the
colloquial table's اومد, تونست, دونست, خوند; -ān → -un; -st without its t; the ا after می unwritten: میومد), is the past
continuous where no present shares the shape (می‌شد, می‌اومدم), whatever the dictionary's merged note says; a past continuous in a
sentence holding اگر, اگه, کاش or کاشکی carries «here: would …» (key "unreal") in both clauses, except after اگر چه
(although) or beside a present subjunctive (a real condition: اگر فرار بکنم). A past participle and a perfect's ending written apart (انداخته اند) are one verb group, the participle's verb, "they, perfect", the ending naming nothing; written with a joiner (رفته‌م, spoken اومده‌ن, گفته‌ن) the ending after the joiner names the person (no lone ‌ی: شکسته‌ی is the ezafe). Participle or adjective is told by the dictionary: a word whose own entry is an adjective (خسته, ممنوع) stays the adjective with «is»; a verb's participle is the perfect. The noun or adjective cut from its light verb (کندشده: کند) keeps the cut's headword under a parse that reads the piece as a verb. ELISION: a language whose recipe lists `elisions` (it, fr, ca) cuts an elided article, clitic or conjunction off the word it is written onto (m'ero: mi + ero, ch'io, s'alzò, j'étais, l'home), its lemma its full form's own (m' is mi, never io); a whole the dictionary lists as a verb's form stays one (c'è, c'era: esserci), unless the dictionary calls it a contraction (n'ai «contraction of ne + ai», s'est: n' + ai, s' + est); a curly apostrophe is the straight one the closed lists and the dictionary write. An elided word the table knows is never a name, whatever the parse says, and its look-up is its full word's, a name spelled the same set aside (C’: ce, never the head CE «EC»). **The analyzer is given the straight apostrophe** (lib/analyzer.py, every language, every caller): ’ and ʼ are ' in what a backend reads, and its answer says the text as written (each surface, piece and a lemma that is only the piece). The models were trained on ': with ’ French J’ s’ qu’ l’ were PROPN 158 times in 162 elided forms (0 with '), Catalan was cut otherwise in 76 sentences of 77, English ’d and ’s lost their AUX, Turkish Ankara’ya lost the PROPN its name sign gives (4 of 23 against 23 of 23). A sentence of any length is read whole. A PREPOSITION OR و WRITTEN ONTO ITS WORD (به‌حلق, بپایش, هزارو یک) that no source knows whole, or that the spoken pass reads only as words written together, is the two words, the rest a noun, adjective, pronoun or number of the dictionary (its endings allowed); never a word a dictionary has with its ezafe off (درباره‌ی, بنای), a participle after بر / در (برافروخته), ب before a verb's subjunctive (بگریزم), or, with no joiner, a two-letter rest after در / بر / از (دریل‌ها, درچه); a ب cut off is به. Turkish: the dictionary's longer word wins over the first hit (oyun-dan) except where the first is a finite verb closing its clause (derdi: demek) or the longer is a verb's optative or imperative against a noun's case (taşına: taş); a negative aorist the dictionary has as an adjective, before a noun, is the adjective (utanmaz yalancı). English: a past form after its subject, inside its clause, is the verb, never the adjective spelled as it (the man opened the door: open; the opened door, a bit tired stay); an entry's ellipsis or abbreviation of its own words is no unit (the house is no «the house down»); the simple past is named «past», never «p.r.». A contraction standing as a unit of its own is its two words, each its own unit (he'd: he + had before a past participle, else would; couldn't: could + not; it's: it + is, or has before a participle); a possessive 's stays, and a contraction inside a longer entry is that entry's (I don't know). A capital opening the sentence where the dictionary's name came first and the small word is no noun is the small word (Said: say, Black clouds), unless the parse calls it PROPN or a verb follows it; after the, a or an the capital's own common entry (the German language), or the small word where the capital has no name entry spelled so (the Internet); a name entry spelled so stays the name (the Japan sea, and so the War). A curly apostrophe (’) reads as the straight one in every language (don’t, the man’s, c’era). Italian lo, la, li, le, gli, l': the object pronoun before a verb (also where the parse tags it DET: come gli stava), the article before a noun, an adjective or a number; each pronoun its own table (ti is tu's, never si's); gli as the article is il. A Persian word with its vowels written (a vocalised book: بَر, زَنِ, بالایِ) is looked up without them, the marked spelling only where the bare one finds nothing: the dictionary keeps marks on a verb's inflected forms alone; a dialect's spelling of another word stands behind a reading of the word itself (کلی). German: de.db's inflection rows never overrule what the word is: a row its dump marks error-unrecognized-form or obsolete stands behind a clean one (unsere: unser, daß: dass), a personal pronoun's form is its pronoun from the paradigm (euch: ihr, ihnen: sie), with the parse a pronoun's or determiner's lemma is the parse's, a capital at a sentence's start whose rows are all another word's old spellings is the small word (Man: man, Mag: mögen); a word no bilingual dictionary has that the language's own has as a form is its lemma's page (entrungen: entringen); the auxiliary of a participle is looked for across the clause (ist dem Herrn Landvermesser angeboten). The contract's kinds are mapped: a compound
verb whose pieces stand apart is `split-verb`; a set phrase, a compound noun, a name and a fixed expression are
`phrase`; a doubled word is `idiom`; an ending or prefix written apart, and an Italian verb with its pronouns written
as one (cantarla), are `clitic`; a Turkish word with endings is `suffix-chain`; a word of the closed lists or the
never-gloss list is `grammar`. A Unit's `entry` is `{"dict": "bilingual" | "own", ...}`; "pack" is never given (a
pack adds no unit). `checked` is `parse` for a single word the analyzer read.

**The ezafe group and the verb group are not Units.** Their words are each a unit (a group may hold one: خانه‌ی
بزرگ پدرش, or a compound verb inside a verb group), so making them Units would break "every word covered once".
They come from a second function on the same read:

```python
glossunits.groups(code, sentence, analysis=None, variety=None)
# -> [{"span", "pieces", "kind": "ezafe" | "verb-group", "units": [indexes into units()], "sure", "source"}]
```

The ezafe places come from `wordezafe.ezafe_ends` over the parse and from what is written (a kasra, ۀ, ه‌ی); a written
one is `sure`, the parse's alone is not. Guards: never across a grammar word, a verb, a greeting or the indefinite.

A sentence's words are looked up one by one (`lookup.look_up`); a caller that reads a sentence whole through the
look-up passes `whole=True` (`lib/lookup.py`): every word in order, a word written twice twice, no guard on the
number of words. Without it a chunk is read as the panel shows it, each word once and at most `CHUNK_WORDS`.

**Endings.** `glossendings.endings(code, gloss, unit, analysis=None, sentence=None, variety=None)`. The unit's
sentence is found among the last 64 read (so units() then endings() costs one read), or given; failing both, each
piece is read alone. Each Ending carries, beside the contract's keys, `key` (a stable name whatever the learner's
language: plural, my, from, past, cannot, ezafe, form, parts ...) and `label` (as a gloss writes it, -hā, where that
differs from the spelling). Names are by template (`glossendings.NAMES`: English and Italian; another learner's
language gets English and the word answer says `names_in`).

- Persian: the formal form less the headword, peeled slot by slot (plural, degree, indefinite, possessive,
  copula), the spoken pass's pieces, the ezafe on the group's words, the negative prefix, a verb's person from the
  dictionary's form note and its tense by its shape (می + the present stem: present; می + the past stem: past
  continuous; the past stem + ه + ام: perfect; the past stem + a person: past; ب: subjunctive), the note only where
  the shape cannot tell (می‌خواند), because a note merges every reading of one spelling.
- Turkish: Starlang's parses, the one agreeing with UDPipe's reading chosen; each tag's written shapes cut the word
  (ev-ler-imiz-den). The inability is one piece (bin-eme-z-di, "cannot"). With no analyzer, the dictionary's lemma
  and the shapes alone, only where the shortest cuts agree.
- Italian: UDPipe's multiword tokens (`parts`: cantare + la), a verb's form when it is none of the citation forms,
  the plural; with no analyzer, the dictionary's form note.

A piece the word does not spell (a verb's person and tense, an unwritten ezafe) spans the whole word with `piece`
"". `feature` is the Universal Dependencies feature where one fits, else "".

**The book's own names list (`book_names`).** In a script without capitals the parse's proper noun alone never
makes a name of a word the dictionary has as written, its own headword or another's spelling (भौजी, भौजाई's
spelling, is «sister-in-law»; लहू «blood»). A character whose name is a dictionary word (सोना Sona, «gold»; سامي
Sami, «lofty»; تام Tom, تا + م) is a name through the book's list. `book_names(code, sentences)` writes it in one
pass over the whole book before it is glossed, ONE MECHANISM FOR EVERY LANGUAGE with the differences as data
(`BOOK_NAME_SIGNS`): a word is a name for the book where, in two sentences or more, it does what only a person does
and the translation writes it in one sentence or more with a capital inside the sentence, in a spelling that sounds
as it (Sona; Vishwamohan, Vishwasmohan or Vishwamon; «Visva - mohan» joined). What a person does: the parse's
subject of one of the language's `verbs` (saying, asking, thinking, teasing, laughing, crying, running, shouting,
smiling, answering, whispering, given for hi ur fa ar en de fr es ca it tr ja zh); and the language's own places
where the parse is not to be relied on: a `marker` after the subject (Hindi and Urdu ने), a word that `opens` the
clause with a written form of the `stems` after it (Hindi सोना … दौड़ी; Persian هری گفت), the verb before its
subject (`verb_first`, Arabic قالت لولو). Sounding as it: by its consonants in order, a Latin-script word by its
letters, Devanagari by its romanisation, Japanese and Chinese by the analyzer's reading where it gives one, an Arabic
script as the names' rule hears it. A vocative or a kinship term in address is no evidence. In every language, and alone where the language has
no signs yet (`BOOK_NAME_HEARD_ALONE`), a word the translation capitalises inside a sentence in three sentences or
more is a name too, never one the dictionary gives a common meaning first (francese, heard as French): Tatoeba's
ماري, توم, مری act once each and are heard 6 to 10 times; r21's three Hindi books have no word heard three times.
Beside a listed name, where there are no capitals, only another listed name or the parse's proper noun joins it
(هری پاتر; ماری گقت, سامي المزيد stay apart). `evidence=True` gives every word with a sign and its counts. A list from fewer than about fifty sentences is thin:
a book repeats its names, a set of unrelated sentences (Tatoeba) does not, and two acts are rarely reached there.
(Core's gloss_units runs `book_names` only when the caller hands in no names; a list handed in is used as it is.) Neither half is enough alone: on prasad's 703 sentences with no translation
the acts give Laila, Prajnasarathi and Rameshwar but also मन «mind», युवक «youth», पत्नी «wife». A name of the list
written in two words is the same name (विश्व मोहन). **For core (the seam):** call `book_names` once per book or
video, with each sentence's translation (the one the gloss uses), before glossing; keep the list with the book or
video and pass it to every `units(..., names=)` of it, adding the translation's own Latin names as before. Run it
again when sentences are added. A word taken as a name so is a name in every sentence of that book.

**A capital with a common meaning is a word (S-day-names).** A capitalised word whose dictionary entry, spelled so,
gives first a day, a month, a language, a people or a festival (January, June, English, French, Christmas; Natale,
Navidad, Noël, Fransızca, Noel) is a word with its meaning, not a name; so is a capitalised adjective the dictionary
has spelled so (English, Canadian). Every dictionary's senses are written in English, so one list of the senses'
words serves every language. Its first entry a person or a place (Green, a surname; Mary; Paris) or a pointer (Miami,
«alternative form of Mayaimi») stays a name, and the book's list wins (June the girl).

**The surface rule (an entry of several words).** A grammar word among an entry's pieces (an article, a preposition,
a possessive, a conjunction, a pronoun: the language's closed lists, or a piece the dictionary has first as a
pronoun or a determiner) stands in the sentence as the entry writes it; only a content word matches by its lemma.
«de su» is no «de suyo», «de todos» no «de todo», «Uno de» no «una de», «is thinking» no «I think». An entry of a
part of speech that does not inflect (adverb, preposition, conjunction, interjection, prepositional phrase, pronoun,
determiner, particle; an adjective opened by a preposition) stands whole as written: «de nouvelles» is no «de
nouveau», «en gran» no «en grande», «amb tots» no «amb tot», «dis que» no «dire que», «a juegos» no «a juego». A
reflexive agrees (sich: mich), a placeholder is a slot, an elision is its full word (d' de), and a contraction its
words (the recipe's `contractions`, or the parse's two words: à cause du bruit is «à cause de», fino alle «fino a»)
in a prepositional or adverbial entry only («histoire du» is no «histoire de», a conjunction). A verb written with
its reflexive (darse, lavarsi) is the pronominal verb's, never the plain verb's entry («dar cuenta de»). `check` is
"written" where no parse links the unit but every piece stands side by side as the entry writes it («por supuesto»,
«fin de semana»), "none" where a lemma or a contraction was needed («fines de semana», «à cause du»).

**How sure a unit is (`certainty`, `senses_one`).** Every unit of `units()` carries one graded field,
`certainty`: "exact" where the entry's headword is the text's word or words as written (case and vowel marks aside;
for several words, `check` "written"), "parse" where the parse confirms it (its lemma is the unit's, its stems are
the verb's, گذاشت#گذار for گذاشتن; or it links the unit's words), "form" where the dictionary's form table, a peeled
ending or clitic, or a rule of the language found it (فروشنده's ‑ها, darse cuenta with no parse), "guessed" for a
spoken reading, a composition, a name by guess, or no entry. A name is "exact" by its entry, the book's list or a
title, "parse" by the parse's proper noun. Beside it `senses_one`: true where the unit's entry gives one sense, or
senses whose first glosses are the same («to give», «to give (to someone)»). Together they are the span lane's
"sure unit".

**An elided piece belongs to the word it is written onto (the cut).** The analyzer reads the straight apostrophe, so
one written token may hold several of the parse's words: s’était, qu’elle, n’eussent-ils, I'd. The chunker never cuts
inside a token, and it reads the token as its host's, the word that is not the elided piece: its class, and what an
elided pronoun says of it. In every language, from the parse alone:
- an elided pronoun (s’, t’, m’) is its verb's, as a clitic is (s’était servie, t’en ailles);
- a subject pronoun and its verb, or its predicate's copula, are one where only clitics, auxiliaries and the negation
  stand between them (que tu t’en ailles, que ce n’était que l’ombre, n’eussent-ils jamais pris fin);
- a relative pronoun stays with the pronoun before it (ce qu’en Edmée, ciò che, lo que).

A name or a noun subject is not joined to its verb, and no clause opener is held open against a join. Readers
preferred «Y Eva | le trajo» and «yo he de vivir» in Spanish. Read on unseen sentences, the cuts this changes were
better 46 times, worse 6 times and the same 6 times (fr 18/0, es 5/0, de 4/0, ca 8/2, it 9/3, tr 2/1).

**A unit is never cut.** With an analysis beside it, the chunker asks `units()` for the sentence. Every seam between
the first and last piece of a multi-word unit that units are sure of is held: a compound verb (fare a meno, تصمیم
گرفتن, karar vermek), a dictionary phrase (de que, at once), an idiom, a split verb. This is one mechanism for every
language. What differs is data: the units each language's dictionaries and recipe find, and `unit_reach` in
`lib/lang/<code>.chunk.json` (UNIT_REACH, 5 tokens, where it says nothing). A unit longer than the reach, or one
with a mark of the writer's inside it, holds nothing (Er fing … an over a whole clause; that one is the gloss's to
say on one chunk). `chunker.UNITS_HOLD` switches it off. It costs one `units()` call a sentence at the assisted cut.

**Names.** A name is a Unit of kind `name` (one word, or consecutive names as one: هری پاتر, Maria Rossi), its
lemma the word as written without a case after the apostrophe (Dadaruh'a: Dadaruh), with no endings named on it
(İstanbul'da keeps its own). `units(..., names=)` takes the names the caller knows (a name the book repeats).
The witnesses: a word whole in no dictionary that peels only to a grammar word and an ending (هری is no هر + ی);
the analyzer's proper noun; a title before or after it (the recipe's `titles`, `titles_after`: پروفسور, signor,
Bey); in a cased script a capital inside the sentence the dictionary has as a name (Roma); a name entry first,
where there are no capitals only if the dictionary has nothing else for the word (آمد is آمدن's). `sure` when a
title, the parse, a known name or a name entry says so; a guess otherwise. Never a name: a word with a joiner or a
written ezafe (همه‌ی), a grammar word and its clitic (خودش); where there are no capitals no word the dictionary
has joins a name, and a guessed name takes only an unmarked neighbour.

**Which hit is the lemma.** The look-up puts the entry the word is first, right for the panel and wrong for a
gloss. With the analyzer, its lemma, else its part of speech, chooses among the hits (a parse lemma alone stands
only where the dictionary has it with the parse's part of speech: برخاسته is no برن). Without it: a verb's form
before a noun, adjective or interjection spelled as the word (نشست: نشستن; finito: finire), not after an article
(این نشست, la porta); in Italian a noun's plural before a headword spelled so (mani: mano); an auxiliary takes its
verb (the recipe's `aux_forms`: ha, era); a Persian participle or past stem the dictionary does not list takes its
verb (برخاسته, برخاست: برخاستن); on a written page a spoken reading comes after a written one, and a word written
whole that the look-up finds only in pieces is one word (اینکه; تخم‌مرغ: تخم مرغ); on a spoken page منو is من + را.

**Turkish endings, by the shapes.** After voice, ability and negation a verb may become a noun (yaz-mak "to …",
oku-ma-yı "…ing" + object), and a noun's endings follow, never a tense. -ları is plural + an -ı named "his, or
object" (the shapes cannot tell; the analyzer names a "their"); of two cuts the third person comes before the
second (taş-ı-na). The parse is chosen by its features before UDPipe's lemma, which for an unknown word is a
guess. -ar … -maz of one verb is one Unit of sort `as soon as` (kind idiom) with that one name.

**Persian, as written.** A written kasra is the ezafe and nothing else (never the spoken copula); a group ending
on a written kasra takes the next word whatever it is; a vowelled word with no kasra takes none from the parse;
a lone ی after ا or و is the ezafe's glide (جای, the indefinite being جایی). A written page names no spoken ending.
The progressive (داشتن before a می- verb, up to two words apart) is one verb group with one name on the verb,
progressive or past progressive, داشتن naming nothing. A form note is read word by word (imperfect holds no
perfect).

**A clitic inside an entry.** A pronoun clitic on a non-final piece does not hide the entry (خوابم برد: خواب بردن;
the recipe's `clitics`), nor a Turkish possessive of another person (ödümüz koptu: ödü kopmak). The entry's verb is
chosen by its stem (برد: بردن, not رفتن); a non-final piece is named as the entry's noun (my), the last as its verb.

**Chunk bounds.** `units(..., bounds=)` and `groups(..., bounds=)` take the chunks' [start, end] where the seam
has already cut the sentence: no unit and no group crosses one, and a unit that would is read in its words (gioco
| da tavolo). No unit ever crosses a stop or a comma, the parse's own included, and no group a sentence's end.
Better still, the chunker asks for the units first and cuts between them.

**The Turkish third person and the object.** After a bare noun the third person is the compound's mark, named
`compound` (dere kenar-ı, the creek edge); after a genitive it is `its` (hayvan-ın üst-ü); alone "his, her, its".
A word the dictionary has as itself as an adverb, conjunction, postposition, particle or determiner takes no ending
(yazın "in summer", gene "again"). With the analyzer, -ı after a consonant is the object only where UDPipe says Acc
and obj, the third person only where it says an owner's Nom and no obj, and both ways otherwise (Kitabı okudum).

**Persian perfects and the imperative.** A past participle and the بودن after it are one verb group with one name
on the participle, in the person بودن's ending says: رفته بود the pluperfect, رفته است the perfect, رفته باشد the
past subjunctive; بودن names nothing. A participle before شدن is `passive`, شدن naming its own tense (نوشته شده
بود). ب and a present stem with no person's ending is the imperative (بگیر), not the subjunctive the note merges in.

**Italian clitics and contractions.** A verb and its clitics written as one, which the dictionary keeps as «compound
of the infinitive fare with lo» (of a gerund, of an imperative), is the verb, its clitics its `parts` as written
(farlo: fare + lo; vederla: vedere + la). A page that only sends the reader on («see c', è») gives way to the verb
beside it (c'è: esserci). An articled preposition matches its preposition as an entry's last piece only (fino alle:
fino a; prima del: prima di, by the parse), never inside one (dei nuovi is no di nuovo). A parse lemma the
dictionary lacks (Arrivo: «arrivere») names no tense.

**What the parse does not join.** With the analyzer, a dictionary match whose pieces the parse links by no joining
arc (compound, compound:lvc, compound:prt, fixed, flat) is refused when it has a gap or a piece in another shape than
the entry writes (gözleri bana döndü is no gözü dönmek; با وجود, صورت مسافران). The entry's own shape includes a
pronoun's clitic (خوابم, اسمشو), a written ezafe, a spoken spelling (بمبارون), a Turkish possessive of another person
(ödümüz, hoşumuza), the entry's verb in any form, an elided article (l'open), and in Italian an adverb in the gap
(ha ancora intenzione; the recipe's `adverb_gaps`). An entry written with its slot (منتظر ... بودن) keeps its gap.
On the yardstick the shelf's units found are unchanged (Persian 56, Turkish 16); the extras the reader judged lose
8 wrong and no right in Persian, 3 wrong and 1 right in Turkish, and the Italian units 7 wrong and 1 right. What it
does not reach: the parse itself joins بیچاره کردن, رو گرفتن, دست گرفتن as `compound:lvc`.

**Hindi** (recipe `hi`). A participle and the auxiliaries after it are one verb group, its tense named once on
the verb and nothing on the auxiliaries: करता है present, करता था past habitual, किया है perfect, किया था
pluperfect, बसे हुए हैं perfect, जा रहा है progressive, जा रहा था past progressive, कर चुका है completed, जा सकता
है can (सकता था could), पहुँचा होता would have, ले कर having …. A verb alone is named by the dictionary's form note
(किया past, करता habitual, करके having …, करेगा future, पढ़ो imperative unless कि or अगर stands before it,
चाहिए should). A bare stem and a vector verb after it (देना, लेना, जाना, डालना, बैठना, उठना, पड़ना, आना, रखना) are
one compound verb, the stem's verb (जला दी: जलाना). A noun and the copula is no compound verb (धर्म है is no धर्म
होना). The possessives the dictionary lists under no pronoun (मेरी, तुम्हारे, उसके, अपनी) are their pronoun with
the person named (my, your, his, own); a pronoun's agent (तुमने), dative (मुझे: to) and instrumental (उससे: from)
are named; a noun's plural, and the oblique singular a masculine -ा noun or adjective is spelled in before a
postposition (बच्चे को, अगले हफ़्ते). A compound postposition (के लिए, के बारे में) names nothing. The anusvara is
read as the candrabindu the dictionary writes (जाएंगे: जाएँगे). A word the dictionary has as a closed word is no
name, whatever the parse says (मेरी केन: my + Ken).

**Arabic** (recipe `ar`; the varieties use the same code). The look-up's own peeling names the pieces: و and, ف
so, ب with, ل for, ك like, س will, ال the (also where the look-up found the definite form whole), لل for + the
(li- before the article, its alif dropped, looked up again as ال…), and in the varieties ع on, ف in, ب- the present,
ح- will, ما…ش not; the pronoun after a noun or a preposition is its possessor (يدها her), after a verb its object
(سرقها her). A verb's tense comes from the form note, and its person is every person that tense's readings give,
because an unvowelled verb is often several (كتبت: I, you, she, past). The mood comes from the word before: after لم
the jussive is the past (لم يكتب: past (لم)), after أن, لن, كي the subjunctive, otherwise the present. A noun's
plural and dual come from the note. Only a verb spelled as the word goes before a noun spelled so (يد is no ودى's
jussive; the same for Hindi: जन्म is no जन्मना's stem). A verb's prefix on a noun is the preposition (بشكل: with).
**The word under its clitics** is the analyzer's where the bare letters would make a content word of it (`_ar_host`):
of the analyzer's readings (the token's own and the syntax backend's, a reading that cuts the word first) the host,
the first word that is no proclitic, is taken where the dictionary has its letters and the word is clitics, the
article, the host and a pronoun ending (وهل: هل, never «to be weak»; وقد; فسُرّ: سر, no فسر «to explain»; بمثل;
وفيها), or the host is the whole word (ألمَ الذبح: ألم «pain»; اذهب: ذهب, its alef no hamza), or an auxiliary
(تكون: كان). Of the entries of those letters, the one the analyzer's vowelled lemma sounds as in the dictionary's
transliteration (قَدْ qad, the particle; نَعَمْ naʕam «yes», the sixth entry; مَنْ man «who», no min «from»), else
the part of speech the host's tag puts first. The dictionary's whole function word stands (لماذا, كذلك, ولكن, ولا,
مما, كأنها: كأن), a preposition with its pronoun is the preposition (بهم: ب), a function word after و or ف is that
word (فلما: لمّا), the question's أ before a negation is the negation (ألم أقل «didn't I say») unless the analyzer
reads a noun; a ي written with its shadda or tanwin is the adjective's (جُنْديٌ «soldier»), and an article takes no
pronoun ending. With no analyzer, a proclitic before a particle of a closed list is that particle (فلا: لا). A
word written without its hamza is looked up with it, and one with it without (الا: إلا; الامي: الأمي), the seats in
the order the text's own vowel on the alef gives (a fatha is no إ: الاَباء is الآباء, أب; a kasra, إ first; else أ,
إ, آ); a word the look-up finds as written keeps its spelling, no seat folded in (خُطَا: خطوة, no خطأ). **A form the
dictionary lists whole** stands against any cut of it into a clitic and a rest, whatever the analyzer says: its own
entry (فكرة «idea», no ف + كرة; شرطي «policeman»; اليوم «today»; أشق «toughest»; إليه «to him») or its form table's row
as written of another headword (نسلك: سلك «we take», no نسل + ك; لصين: لص's dual, no ل + صين), so the plural is
taken from its whole (كبار: كبير, no ك + بار). The whole stands only against a clitic or article cut, never against
the analyzer's lemma alone (السيدة is سيدة; تكون read as the auxiliary is كان), and only where its part of speech is
the one the analyzer reads (قانونية read as the adjective is قانوني). A form row is no evidence when it is an
alternative spelling, when its word's pronoun ending and proclitic are both cut, or when the proclitic is و or ف.
A ي ending is «my» unless the analyzer's lemma is the whole word (رأسي: رأس + my; قانوني «legal»). A preposition
letter that both of the analyzer's readings cut off stands (باسم: بِ + اسم, no باسم «smiler»). With no analyzer, the
look-up's order holds (لم أكتب: كتب). The evidence that a
cut is the commoner reading after all is the closed lists': one proclitic letter before a function word (فلا, وما,
وقد), or a function word with a pronoun ending where the whole is a content word (أمامي: أمام + me, no «frontal»).
Where the text writes its vowels or a shadda on the word, they and the analyzer's vowelled reading decide instead
(فسُرّ: سر). A host the dictionary has only as a name never beats the look-up's common word (فمي: فم + my, no ف + مي);
one preposition letter with a pronoun ending as the look-up reads it is the preposition (لي «to me»: ل, no لَيّ). Of
the entries the vowelled lemma sounds as, the part of speech the analyzer reads comes first (فضحك: ضحك the verb
«laughed», no ḍaḥik «laughter»). Persian's ب / که / را cuts already hold the same rule: a word is cut only where no
source knows it whole (above). Not mended here, for others: مَن where the text's vowel is a slip for مِن (the text's
vowel decides), وما as the negation (the grammar tables' place rules), الامي «maternal» or «unlettered» (one sound,
one part of speech: a sense choice).

**The text's own vowels choose the form.** Where the text writes a vowel inside an Arabic word, each form its
spelling can be is laid against the dictionary's sound of it (its transliteration). The lemma chosen as above stands
where the written vowels agree with it (لِيناً: لين); where they refuse every row of it, the first form they agree
with takes its place (تُلقَى: ألقى's tulqā «is delivered», no تلقّى talaqqā «to receive», whatever the parse says).
The last letter's vowel is the case or the mood and is not compared. A shadda written must be the form's doubling;
an unwritten one says nothing in a modern sentence, which writes a damma alone (يُغير for يُغيّر), but refuses the
form in a sentence that writes its vowels (a third of its words vowelled inside, or a shadda and two such words:
لسنا على غارة نُغيِرُها، بل على نفوس نُغيِّرُها, أغار «raid» and then غيّر «change»). Where no listed form agrees
and the verb's first letter carries a damma with no kasra before its last letter, the text writes the passive the
dictionary does not list, and the word's endings say so (يُعرفَ «was known», تُقهرَ «be defeated», حُرقت: `form` …
passive). A form that agrees only by leaving its doubling unwritten does not unseat a choice the opening damma
makes passive (أُطلق: أطلق's ʔuṭliqa «was launched», no طلّق uṭalliqu «I divorce»); a transliteration that opens on
a vowel is its hamza's (أَنَمُّ: no unammi). So does a lone damma the parse reads passive (يُكتب «is written» is كتب, never form IV أكتب «to dictate»,
which a lone damma would fit as well). The ending's vowel alone writes nothing (يأكلُ, أكلتُ). Persian's marks are
not read this way: a Persian book writes them as a reading help on a word the dictionary keeps unmarked (they are
taken off before the look-up, above), and Hindi's script writes every vowel, so there is nothing to choose.

**A verb's verbal noun or participle is listed as itself.** Where the parse reads a noun and the look-up found the
word only as a verb's form noted «noun-from-verb», «verbal noun» or «participle», the unit is named as written and
filed under the verb's entry, with `note` «the verbal noun of «عنى»» (عناء «hardship»; هناء; خاطف, موجع the
participles). A verb's headword with a pronoun ending that the parse reads a noun, after كيف or ما or with its case
vowel written, is the verbal noun spelled as the verb, and the pronoun is the noun's (كيف ظنها بنا: «her opinion of
us», ها «her», never the verb's object); قال إنه ظنها صادقة stays the verb. **For core:** such a unit carries an
`entry` whose headword is the verb and a `lemma` that is not: gloss the noun the note names. Not done here: a word
in a participle's pattern the dictionary has nowhere (باكياً «weeping», diag-b S-ar-participle), خطية «manuscript»
(this computer's dictionary has no خطّي, only خطيئة's spelling), عُنِيَ بـ «to care for» (a government, S-gov-sense).
**The varieties** have no analyzer: they are read at the dictionary level only. A word is looked up as a page in the
variety looks it up, the variety's dictionary first and then the standard one (الجهاز in an Egyptian sentence), so
the standard's endings hold for every standard word in them. The variety's look-up rules
(`lib/lang/ar.<variety>.lookup.json`, this lane's data) take the dialect's own pieces off, and each is named at its
place: the negation's ما in front and its ش at the end, the present's ب-/بي-/بت-/بن-, the future's ه-/ح- (and their
two-letter forms), the pronoun's -لي/-له/-لك…. A variety's dictionary lists many forms whole with the tense in its
note (هقول: Egyptian Arabic; first-person future): the person and tense are read from it (I, fut.; بيفهم: he,
present). A final ة written ه (حاجه, بسيطه) is put back on a noun or an adjective before the pronoun -hu is tried, so
a known noun is no "his". Lane `sound` reads a dialect verb from the look-up's peeled stem: the unit's `lemma` (كتب
for مابيكتبش) and its endings, each with its `span` and its `piece` as written: مابيكتبش is ما [0, 2] not, ش [7, 8]
not (…ش), and the form "he, present" over the whole word; حيكتب is حي [0, 2] will. Moroccan's dictionary is
offered by `lib/getdict.py` as for every variety (the reading help's row "Dictionary · Moroccan Arabic": kaikki's extract, 1,930 entries, 2 MB);
the owner's install has none built, Parseh has the door.

**Catalan, French, Spanish, German, English.** Each has a recipe with its gaps, auxiliaries, articled
prepositions (del: de, au: à, zum: zu, pel: per), titles and placeholders, and they all take Italian's endings: the
parse's features where there is a parse, else the dictionary's form note («first-person imperfect indicative
plural»: 1pl imperfect). A word as the dictionary has it is no plural whatever its note says (see), and an auxiliary
written onto another word names nothing of it (I've). German writes every noun with a capital, so a capital is no
name's witness there, and a name entry beside a noun is none either (Haus). A grammar word is never the name the
dictionary lists first (die: der, not CIA), nor another word's form listed first (eine: ein, not einen); of the
pronouns that list one form, the word's own (je, los, sie), else the one whose own table writes it (mich: ich). A
form note that is a flat list of tags names every person it lists (hielt: 1sg/3sg p.r.); a determiner's ending
shared with a singular (deine) is no plural. Catalan's present of anar before an infinitive is the periphrastic past
(va dir: 3sg past). These languages read grammar words literally (`literal_grammar`): two grammar words with an
auxiliary, a placeholder or an article are what the sentence says (I am, be to, something to, de la), a placeholder
never stands for an article, a preposition, an auxiliary or a verb (you know the, this is called), an idiom a pronoun
opens is none after an auxiliary or where it does not stand apart (did you see; you know the answer), and an article
between a phrase's pieces makes it none (a la casa is no a casa). In English a past after its subject is the verb's
(I saw: see), a capital the dictionary has as a name is one before another word's spelling (Mary: no marry), and with
the analyzer a possessive is its own word (my, her: no I, she).

**Japanese, Chinese** (the dictionary level only: the analyzer is not asked for an unspaced language, its native
backend gives no lemma or part of speech). Each run between punctuation is cut into words by the line's own cutter
where it is installed here (SudachiPy, pkuseg: `lib/words.py`; never one that would fetch its model), else by the
dictionary's longest match (`lookup._segment(..., cutter=True)`). The cutter's word stays whole where the dictionary
has it or the cutter tags it a name (ブルック 固有名詞, 海吉拉 nr); a word the dictionary knows only through a rule
or not at all is cut by longest match where every piece is a word (回|中国, 上|表现, 这|本|教科书). The look-up's own
cut, for a tap, stays longest match, which is what finds an entry the cutter splits (電話をかける). A Latin word is
looked up whole, never as its letters (Tim), and a capitalised one no dictionary has is a name. A Japanese verb's or adjective's form comes from its
ending and the look-up's tag: 読んだ past, 食べました polite past, いなかった progressive, not, past, してない not, 行動しろ
imperative. Chinese does not inflect: its units only. A Chinese lemma is the dictionary's traditional headword of a
simplified word (怀疑: 懷疑), as lane `dict` built it.

**Japanese kana and the cutter's lemma** (turn 7). A word written in kana takes the page of the cutter's spelling of
it, else the kana page, never a kanji homograph read the same (ひげ: 髭 or ひげ, no 卑下); a form that is only its own
page (言った, している) gives way to the cutter's dictionary form; no one-kana auxiliary is a lemma.

**Persian from the readers** (turn 8). The spoken pass (`lib/spoken*.py`, lane `units` since turn 8) keeps a verb's
object clitic (نمی‌رسوندمت: رساندن, past continuous, «you» as object), the same formal word read with the fewest rules
(نمی‌رسوندم is the 1sg, no «me»); an object clitic on any verb, or on a preposition (برات: برای + «you», بهش: «him, her,
it»), or on a presentative (ایناهاش: «here it is», no «his»), is named as the object. داشتن's present, written without می (دارند, داره, دارم),
is a present, whatever «past» or «aorist» its note merges in; any other verb without می or ب keeps the
subjunctive (کار کند). -هایی is two pieces, -hā plural and -yi «a, one». A spoken possessive (-شون, -مون, -تون) is
named on a written page too, without «coll.» (بچه‌شون: their child). The progressive's داشتن finds its می- verb up
to five words on in the same clause (داشت نامه را باز می‌کرد). A written shadda puts first the entry whose sound
doubles the letter (سرّ: secret, مادّه: matter, کلّ: whole). A noun with its ezafe's glide (پای, تای) before a
word of its phrase is that noun (پای او: his foot), where the dictionary's word spelt the same has no meaning in
the learner's language or the own dictionary glosses it as the noun (پای: «پا.»); جوی, گوی stay themselves. A form without می that the note
calls both aorist and present is the subjunctive (بلند شوم), داشتن and بودن aside; بودن's باش, باشید, باشین is
the imperative where nothing before it in its clause asks for a subjunctive (باید, اگر, که, تا, شاید, خواستن,
توانستن, a participle: زود باشین!, but لذت برده باشین). The progressive's داشتن is never a compound's light verb
(دوست دارن) and is not sought across a conjunction (چون, اما). A possessive ending closes its noun: no ezafe after
it, whatever the parse says (پسرشون هری); -ات is «your» only where the dictionary does not give the word as a
plural (تغییرات). A noun the parse takes for a preposition keeps its own reading (پی, not پا «with»). The future's verb (خواهند ماند) is named
by its auxiliary's person and tense on its own line too, «they, fut.». A noun with a possessive written on (جلوی
پاتون: «your feet») is the noun, never a reading of the same headword that leaves the clitic unread; a preposition
of the language keeps its clitic as its object (بهش). A counted noun (چندین بار, یک دست, هر جا) is no compound
verb's noun; هر دو, هر سه is «both», «all three», no count (هر دو جا بخورند: جا خوردن). A compound verb of the dictionary holds one benefactive or addressee
between its noun and its verb (اتفاقی برام افتاد, نگاهی به او انداخت, سری بهت می‌زنم): a preposition with its
clitic, or به / برای and a pronoun; not with دادن or گفتن, whose «to someone» is their own (آب به او داد), nor
after a number other than یک (بیست بار به شما خواهند گفت). Where the own dictionary is absent, the bilingual one's «alternative» form row
tells a noun's ezafe glide (پای چاشت: پا), and names the homograph it belongs to (لای: لا «fold»). The
dictionary's spoken participle (اومده, وایساده) with بود is the pluperfect; a placeholder (کسی, چیزی) is never
filled by an adverb (به اینجا آمد is no به کسی آمدن); a participle written onto the noun before it is the compound
adjective's participle (کرم‌خورده). WRITTEN ENTRIES (lane dict's trial, lib/written.py): with its switch on, the
written heads of several words are one more list of entries, read as a dictionary's (split forms, را, the ezafe's
complement, a benefactive between), the unit's `source` "written" and its entry `{"dict": "written"}`; with the
switch off, or no lib/written.py, nothing is read. TRANSLATION-TABLE HEADS (lane dict, lib/tableheads.py, TABLE_HEADS): the heads
of several words English Wiktionary's translation tables give and no entry table holds (به نظر رسیدن, بعد از ظهر)
are one more list, read the same way; a head whose last word is a verb of the dictionary is a compound verb, the
rest a phrase; the unit's `source` "translation table". They join only in a read whose caller confirms each such
unit against a translation of the sentence (`translation_guard=True` on read, units and groups: core's guard); a
bare call (the Words door, the levels without a translator, the tests) joins none, whatever tableheads.READ says,
and its output is the switch-off one byte for byte. The entry lists are cached on both switches' stamps, so
with both off the output is the same byte for byte. A joined head's verb keeps its endings where the look-up read it as a word of its
own (بهتر نبود: نبود is بودن's past with «not», by the dictionary's form row of بود); a negative the dictionary does
not list takes the positive form's note (نمی‌رسید as می‌رسید: imperfect, he). A shape of two tenses, (ن)می + the past stem where that stem is the present stem
+ د (نمی‌خورد: he does not eat / was not eating) or + ید (می‌رسید: you (pl.) arrive / he was arriving), takes the
tense of the nearest verb of one shape in its sentence (no stop between); with none it says both, the likelier first («he,
she, past continuous or present»: where a neighbour decides in the collections, the past is twice as common or more). On a written page the dictionary's colloquial spelling of a grammar word beats a noun
spelled the same (منو: مرا) unless را, an ezafe or a preposition says the noun. A perfect's or progressive's auxiliary
written apart is grammar, its verb carrying the one name (انداخته اند). A word nothing read is tried in the
dictionaries' spellings (به‌کلی: بکلی, دلجوئی: دل جویی, جرئت: جرأت), then in the language's own dictionary with its
endings off (گودیهای: گودی); two words written together that no dictionary has whole are cut into their pieces
(ازمیان: از | میان, کرم‌خورده: کرم | خورده); a spoken stem behind its preverb is the verb (دراومد: درآمدن).

**Turkish from the readers** (turn 8). The verbal noun -mA and the negative -mA are told apart by what follows: a case
or a possessive after -mA is the verbal noun (ağla-ma-ya başladım: to crying), a tense, a mood, a participle or -sIn the
negative (gel-me-di, gel-me-yen, gel-me-sin); the analyzer's NEG+OPT on -mA(y)A is read so. -sIn with no tense before it
is the third person's imperative «let» (olmasın), with a tense «you» (gelirsin). The genitive after a vowel is one piece
(dere-nin, zavallı-nın: of), never «your» + «of». The hit leaving the fewest endings is the stem (oyun-dan, not oy-u-ndan;
çiftlik-te-ki, not çift-lik), at both levels; a noun spelled as the word is no other verb's optative or imperative (dere,
not der-e; yıl, not yılmak); evimiz is ev's. A participle takes a noun's possessive and case (gid-diğ-i); the copula's
past, reported and conditional stand on a noun or adjective (sivri-ydi, ev-de-ydi), and the plural before the copula's
past on a verb (in-miş-ler-di). An adverb spelled as the word (yazın «in summer») comes before the parse's noun with a
genitive, unless the next word is owned.

**French, Catalan, Arabic, German from the readers** (turn 8). A French verb with no subject in its clause, only ne
and object pronouns before it, is the imperative its ending allows (Ne touche pas, Regarde: 2sg; -ez 2pl, -ons 1pl), and
after ne a word is the verb. The Catalan personal article (en, na, la, el) before a person's name is one name unit with
it (en Joan, la Mary); before a place the dictionary calls a city or a country it stays the preposition (en Girona).
In a question or an exclamation a Romance noun gives way to an asking word spelled the same (quina: quin «which»). An
Arabic jussive is read only after its particle (لم، لا، إن): elsewhere تخطط is خطط «plan», never خط; a 1sg imperfective
comes before a form IV spelled the same (أذهب، أكتب: ذهب، كتب). German werden is named «passive» where its clause holds a
past participle (wurde gebaut, wird angeboten) and «fut.» where it holds an infinitive (wird kommen), else nothing more
(wird kalt).

**Persian lemmas and units** (turn 9). `names` may hold the translation's names in Latin letters: a word whose
consonants are the name's, in order, is that name, sure (Tom: تام; تمام, two م, is not). With no translation a
conjunction carrying a spoken clitic (تام: تا + م) is a name, a guess, where the parse keeps it whole as a subject or
an object, or with no parse where it opens the sentence or follows و; a noun with its clitic (پام) stays. A letter of
the alphabet is never a stem. می or نمی written apart gives its verb the tense of the two together (می داند: present;
نمی: «not», never نم + «a»), in a compound verb too; a past's person is its ending, whatever else the note merges.
After a preposition no word is a verb (به شکست), and a bare stem is none (نام). The ی after an adjective is the noun
it makes («-ness») where only a noun stands (after a preposition, before را, opening the sentence), the indefinite
after a noun (فکر خوبی). The parse's light verb stands with کردن, with شدن where the dictionary has the noun with
کردن, with any other only where the dictionary has the pair; two nouns the parse makes one (fixed, compound) and the
کردن or شدن after them are one compound verb (ثبت نام کرد: ثبت‌نام کردن). The parse's ezafe is believed only where the
next word hangs from this one, at once or through its own phrase, and never into a compound verb's noun.
A bare verb stem is no word of its own, whether the dictionary notes it «present stem» or «present, stem» (کار is no
کشتن), and a word written with the ezafe's kasra is never a verb (کارِ). The degree (-تر, -ترین) is peeled only onto
an adjective or an adverb of the own dictionary (اسلیترین, Slytherin, is no اسلی + -tarin), and -انه on a word no
dictionary has whole is the adverb, «-ly» (مشتاقانه: مشتاق + -āne, not the plural -ān).
A Persian lemma keeps the zero-width joiner its sentence writes (راه‌اندازی کرد: راه‌اندازی کردن, where the
dictionary writes راهاندازی کردن). A closed noun the dictionary has as a word is also found written in two words
(خاطرنشان کردن over «خاطر نشان کرد», never نشان کردن), where both halves are words and neither a grammar word nor
a placeholder. Two nouns the parse both gives the light verb right after them are one compound verb only where the
dictionary has the two as one word (عقب نشینی کرد: عقب‌نشینی کردن, never عقب کردن over نشینی; قصد اخراج کرد stays).
**A Words pack's compound** helps choose between readings only where its first word is the sentence's word as written, or a verb's lemma (gave up: give up): «آشنا کردم» is آشنا کردن, never the pack's شنا کردن reached by the look-up's peel of آشنا (`_attested`).
**A form of شدن is never کردن.** The analyzer lemmatizes شد, شده, شود as کرد#کن (the copula over an adjective or
a noun); the look-up's own light verb wins over the parse's other one. A form of شدن right after the word its copula
hangs on (an adjective or a noun the dictionary has) is one compound verb X شدن: the dictionary's entry where it has
it (بیدار شدن, باز شدن, the own Wiktionary's included); where only X کردن is listed, the unit is still X شدن, with
`passive_of` (the X کردن entry, `{dict, id, headword}`) and `note` («the passive of «X کردن»»), so that the gloss
turns that entry's senses (خاموش شد: «went out / was turned off», never «turn off»). A word no dictionary has with
either light verb stays itself, and شدن «become» (معلم شد). **For core:** where a unit carries `passive_of`, gloss
the unit from that entry's senses made passive or intransitive (the model is told «the passive of X کردن»), and
never show that entry's headword as the unit's.

**Turkish from the readers** (turn 9). A noun the dictionary gives as its own nominative singular is neither a
shorter word's possessive (sorun, kalem) nor, before its clause's end, a verb's form (Yardım istedi); with the parse,
only the parse's own lemma (not its candidates') can take it away. A compound verb's noun is the entry's own (devam
etti). -(I)n before a case is the third person's in a sentence with no «you» and after a genitive, the pronoun's
person after a pronoun's genitive (senin evinde). -mAdAn is one piece, «without»; -DIk with nothing after is the
past's «we»; a vowel root drops before -Iyor; a pronoun with -lA is the pronoun and «with» (onunla); a postposition
spelled as the word is itself (hakkında); -mA where the parse has a noun is the verbal noun.

**Chinese and Japanese grammar words** (turn 9). `lib/lang/zh.lookup.json` and `ja.lookup.json` hold a `grammar`
table: each word's class and its name in each gloss language (的 «of, 's», 了 «done», 把 «(object)», は «(topic)»,
を «(object)»). The class makes the unit `grammar`; the name is an Ending of key `grammar`, the whole word's. A row
may say where it holds: `after` a verb's て-form or stem (いる «-ing», にくい «hard to», kept as the lemma, never 憎い), or
a number (本, 张); `before_verb` another name (在: «at», before a verb «-ing (now)»); `before_noun` a coverb only with a
noun and a verb after it (给他打电话: «to, for»; 给我一本书 is «give»). A name in characters takes the translation's
spelling where `names` gives it in Latin letters and the dictionary's transliteration sounds as it (汤姆: Tom).

**A capital opening the sentence** (turn 10). A word no dictionary has in any form is a name, a guess, even
opening the sentence (Tom). "Any form" means: as written, folded (case, Turkish I ı and İ i), with the language's
affixes peeled, in the parts it is written in (Parlaient-ils), and in Turkish with a stem and a chain of endings
(Zavallının, Çiftlikteki) or its circumflexes (Pekala: pekâlâ). A title is never a name (Sayın, Bey'e). German, where
every noun has a capital, never takes a capital as a sign.

**Clauses** (6.M.1). `glossunits.clauses(code, text, cuts=None, variety=None, analysis="auto")` gives the sentence's
clauses as character ranges `[(start, end)]` that cover it in order, each a stretch a translator can take alone.
- With a parse: each word belongs to the nearest clause head above it (a verb heading the root, a complement, an
  adverbial or relative clause, a conjunct, a parataxis), its subordinator and its «and» with it. A cut falls where the
  clause changes and neither side comes back later, so an embedded clause stays inside the one around it (مردی که
  دیروز آمد، دوست من است is one).
- Without one: at punctuation, before a conjunction or a subordinator (each language's list and its grammar table's
  CCONJ and SCONJ); Japanese after から ので けど が after a predicate; Chinese at its own commas.
- Never through a unit or a group. A quotation of up to a dozen words is whole and cut at its edges. Where `cuts`
  gives the chunks' boundaries (character offsets), a cut falls only where one lies between the two words.
- A stretch with no verb, or of one or two words, joins its neighbour: the next in a verb-final language, else the
  one before. One clause answers `[(0, len(text))]`, and so does a language with no dictionary.

**The closed classes of eight languages.** fr, es, ca, de, hi, ar, ja and zh had no list of grammar words, so an
auxiliary, an article or a possessive was counted as a word to learn («va anar a casa seva», «ist zu seinem Haus
gegangen»). Each language now has lib/lang/<code>.grammar.json, its `grammar_words` classed AUX, NEG, DET, ADP, CONJ,
PRON and PART. They were counted from the analyzer's tags: UDPipe, SudachiPy for ja, jieba for zh. The text was the
dictionary's example sentences plus the prose on this computer. A word is kept when its tokens carry the class at
least 70% of the time and it occurs four times or more; then a reader struck what is no function word.
Only `grammar_words()` reads that file, besides the chunk file's `function_words`; the chunker never does, so every
book's cut is byte-equal before and after. When they were tried as the chunk file's `function_words`, on 20 changed cuts a reader
preferred the old ones 10 to 6, the new ones leaving articles and prepositions at a chunk's end. Taking the lists
into the cut is a later change of its own. **Behind a switch** (coordinator, after c410d177): the lists make a word a grammar word only while
`glossunits.GRAMMAR_FILE_KINDS` is on. It is off by default until de-en's and fr-en's 150 chunks are read with it on
and off. `grammar_words(code)` holds the lists either way, for models' check. On or off, they never refuse an entry: the
entries' own rules (an article and a possessive side by side, «i suoi»; an idiom a pronoun opens; the literal grammar
words) read the classes without them (`grammar_words(code, files=False)`). So ein paar, rien que, lo cual, los cuales,
अपने आप and हर कोई stay units. With the switch off, the eight languages read exactly as before the lists (0 changes in
400 sentences each). `_literal_pronoun` (an idiom a pronoun opens is the sentence's words) now
asks only in a language whose recipe names its `subjects` (en, fr), and never where the recipe's `idiom_openers`
open the run (fr ça, il y). So lo que, me gusta, es war einmal, il y a and ça va stay units.

**A contraction's piece has its citation form.** Each piece's lemma is the word a learner looks up, as every
unit's is: «isn't» is be + not, «I'm» is I + be, «he'd gone» is he + have. The form spelled out (is, am, had) is in
the unit's `expanded`, and the written word in `contraction`.

**A form of several words filed under another phrase** is named as written. Where a content word of the headword
is not among the written words, their lemmas or a near spelling of them (meters, metres), the unit keeps the entry
for its senses, but its lemma is the written phrase and `note` says «an alternative form of «X»» (en.db files «for
a moment» under «for a minute», «heaven knows» under «God knows»); a form the dictionary calls a misspelling (do to:
due to) or a phrase cut short (when it's: when it's at home) gives no entry. «went to bed» is still go to bed.
**For core:** the unit's `entry.headword` is then the phrase it is filed under; gloss the written lemma.

**English auxiliaries of several words.** When a bare infinitive follows, be going to, have to, used to, be able to,
ought to, would rather and be about to become one unit. Its kind is grammar and its lemma is the key of
glossphrase.PERIPHRASTIC. The verb after it is a unit of its own («I had to go»: had to + go). The pieces the
contraction split makes count among its words: 'm gonna, 'd rather, 's going to, gotta. A verb that opens a unit
of its own stays in it («had to go back»: have to + go back). A negation after its first
word stays a unit of its own, inside its gap («isn't going to»). Without a bare infinitive after it, the matching
stays as it was: «I am used to it», «has to do with», «going to the station».

**The names of endings in Persian and Turkish.** `glossendings.NAMES` named an ending in English or Italian only; a
Persian or Turkish learner now reads its name in their own language, from `lib/lang/fa.names.json` and
`lib/lang/tr.names.json` (loaded at import; any `lib/lang/<code>.names.json` is read the same way). Every name is a word
of English Wiktionary's translation tables for the key's English term (`dict/en.db`) or of the language's own
Wiktionary as installed, chosen by a reader among those and checked against the dictionary's own definition; a suffix
stays a suffix (-den, ـمان). A key with no fitting word keeps its English name, and `glossendings.ENGLISH_KEPT[code]`
lists them: Persian names 101 of 127 keys, Turkish 113.

**An entry's «one's» and «oneself».** English entries write «one's», «someone's» for any possessive and «oneself»
for any reflexive. A placeholder took any word but a determiner, so «one's» never matched «their» (a determiner) and
«oneself» matched anything («talk to him» read as talk to oneself). The recipe's `slots` now say what such a
placeholder stands for: a possessive (my, your, his, her, its, our, their) or a reflexive (myself … themselves). A
possessive slot ends no entry («her» in «get her a present» is the next noun's, no «get one's»). On 2,000 Tatoeba
sentences: 21 entries now join (make up one's mind, raise one's hand, out of one's mind, to someone's face), 25 wrong
«oneself» joins are gone (talk to oneself 11, come to oneself 4); a reader found 17 of 20 better, 1 worse (found
himself a seat), 2 doubtful.

**A light verb's noun with its own modifier.** The parse's light verb (rule 3) is no compound when a modifier of the
noun (amod, advmod, an adjective or adverb) stands between noun and verb: «دست بالا می کنیم» is a phrase of three no
dictionary has, never دست کردن (126 uses in dict's tally of the collections). A complement between stays the
compound's («تسلیم وی کنم», surrender to him). On 1,500 example sentences of fa.db: no change.

**Hindi: spellings, auxiliaries, dashes and names** (the hi-en read's rows M, K, D, L, N).
- *The nuqta both ways.* A word written without the nuqta finds the dictionary's spelling with it (फैशन: फ़ैशन,
  शौकीन: शौक़ीन) and the other way (lookup.py `_folded_variants`, `_nuqta_spellings`); an entry that only points at
  the nuqta's spelling ("nuqtaless form of लायक़") gives way to it, before an obsolete homograph (लायक "bringing").
  A headword differing only by the nuqta is the word itself, so no name for it (दिमाग).
- *A hyphen.* A hyphenated word the dictionary lacks is tried joined (जान-बूझकर: जानबूझकर); where neither is there
  and both pieces are, it is two words (हाथ-पैर, सोच-समझकर, «पूछा-कैसे», a dialogue dash typed as a hyphen); an em or
  en dash always parts two words (कहा—मेरा). A typed candra + anusvara is read as the candrabindu (लगूॅंगा).
- *The auxiliaries' closed set* (`HI_AUXILIARIES`): after a verb of the right shape, -ने लगना "begin", -ने देना "let",
  -ता रहना "keep on", रहा after a stem "-ing", सकना "can", चुकना "already", -ना पड़ना "have to" are a grammar unit
  keyed so, with that `note`; the verb before takes the verb its shape gives (पहुँचा before रहा: पहुँचाना).
- *By their place.* चाहे not after a verb is the conjunction "even if"; दो before तो, न, ना, कि or a stop is देना.
- *A name the translation gives.* A word whose sound (its IAST, consonants in order) is a Latin name the caller
  passes is that name (सोना: Sona, दुलारे: Dulaire); without it, gold and caressed.
On 1,428 sentences of eval-a's Hindi texts: 793 changed stretches in 593 sentences (hyphen partings 351, the em dash
276, the nuqta 110, auxiliaries 226, चाहे/दो 11, joined hyphens 14); a reader found 16 of 20 better, 2 worse, 2 the
same, and 20 of 20 hyphen partings better.

**What I would change in the contract** (lane `core` decides):
- Kind `name` and `units(..., names=)` (turn 4, above).
- `units(..., bounds=)`, `groups(..., names=, bounds=)` (turn 5, above).
- `endings()` takes an optional `sentence` (and `variety`): a Unit carries spans, not its sentence's text, and an
  ending is read in its sentence (the Turkish parse, the Persian ezafe).
- A Unit's `checked` says only whether the parse agreed; `sure` is needed besides, for a unit the dictionary's pieces
  give over lemmas with nothing to link them. I added it rather than a third value of `checked`.
- `ezafe` and `phrase` (in the sense of a verb group) as kinds of Unit: they are `groups()` instead (above).


### E. The chooser (`core`)

### F. The sound line (`sound`)

### G. The chunk's phrase and the cut (`core`)

### H. The models' door (`models`)
