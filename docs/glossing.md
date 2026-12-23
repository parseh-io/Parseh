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


**A pointer to the parts is no sense** (turn 7). English Wiktionary's `{{&lit}}` writes "Used other than figuratively
or idiomatically: see live, in." under a phrase, in every language's entries and so in every bilingual dictionary
(2,857 such lines in dict/en.db, 233 in zh.db, 134 in it.db, 83 in es.db, 77 in de.db, fewer elsewhere); Chinese
Wiktionary's own edition writes 仅按字面意思，并无比喻或俗语义；参见… (74 senses). `owndict.unpoint(line)` is the one
test: the line without its pointer, "" for a line that is nothing else. The build (lib/getdict.py) keeps a line's
definition and drops the pointer beside it ("old cow; used other than …: see 老, 牛" -> "old cow"), and keeps a line
that is only a pointer as it is (it is all the page says, and its translation tables hang on it); the own
dictionaries give no sense for it, at the build and when an older file is read. Every reader of equivalents asks
`unpoint` first. The other editions write a literal meaning as a meaning ("Au sens propre, …"), and keep it.

**A kanji's school grade is no romanisation** (turn 7). On a `character` page of the English extract the Japanese
head says the kanji's grade (車 "First grade kyōiku kanji", 常 "Jōyō kanji"); 1,269 rows of dict/ja.db held it as
their translit. Such a row has none; the word pages beside them keep theirs (君 kimi). getdict's rules are raised for
Japanese, so a dict/ja.db built before is offered Rebuild.

**The reader of a dictionary line** (`lib/glossline.py`, turn 8; the owner, 2026-12-23: "the thing that cuts the
dictionary line should be smarter"). `read(line, pos, tags)` says what a sense's line gives: `equivalents`, an
`explanation`, a pointer to the `parts`, a `form` of another word, or a letter's `name`, and why (`why`).
`synonyms(definition, lang)` gives the synonyms of an own dictionary's definition by each language's punctuation, []
when it explains. It decides by what the line says it is, then by its grammar (`;` before `,`, notes in parentheses,
coordination read, each piece judged alone, a clause after the comma makes an explanation), then by dict/en.db, which
refuses a contradiction only (a verb's bare word must be a verb); without dict/en.db the first two still read.
Unsure is an explanation. The lexicon (lane core) calls it; measured blind on 2,400 bilingual lines and 1,100 own
definitions in TODOs/a0.8.7-dict/.

**The yield** is in `meta.yield` and on the Settings row (entries, senses, idioms and proverbs, size). The numbers of
each build, per language, are in the lane's hand-over; Persian (dump of 2026-12-01): 157,355 pages, 76,208
understood, 83,759 entries, 103,716 senses, 312 idioms and 13 proverbs with their own definitions, 2,724 compound
verbs, 11,505 written pronunciations.

**Rules.** `OWN_RULES` is written to `meta.rules`; a file of lower rules says so on its row, with Get it again.

### C. The compiled lexicon (`core`)

### D. Units and endings (`units`)

### E. The chooser (`core`)

### F. The sound line (`sound`)

### G. The chunk's phrase and the cut (`core`)

### H. The models' door (`models`)
