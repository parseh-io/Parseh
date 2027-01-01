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
                 "en": {"from": "alone" | "span" | "part" | "composed", "agree", "model"?,
                        "learned"?: [<the translation's words two witnesses gave>], "smoothed"?: true},
                 "tr": {"how": <the sound line's how>}, "weak": <bool>}
```

Witness names, fixed: `unit`, `grammar`, `pos`, `government`, `neighbours`, `translation`, `links`, `nearness`,
`field`, `earlier`, `frequency`, `first`, `model`, `written`.

`en.learned`: A word the translation and the chunk alone both give is used for that chunk's `en` (the chunk weak, `en.learned` naming the words) and is NEVER written into the lexicon, never shown by the vocabulary tools as an equivalent, never reused for another chunk from memory (the owner: "Keep it out").

Kept per book and per video in `glossing.json` beside `reading.json` (books) or `annotations.json` (videos):
`{"v": 1, "chapters" | "captions": {<address>: {"by": "parseh" | "llm" | "hand", "rules": <int>, "level": [...],
"on": <the id of the install that glossed it, a0.8.8; docs/sync.md "Where a job runs">}},
"chunks": {"<address>#<j>": {"fa": "...", "evidence": ChunkEvidence, "words": [the word kept]}}}`. A chunk
whose `fa` no longer matches is stale and ignored. **The word kept** is what the engine chose, in its place (a doubt's
`certainty` is keyed by it): `lemma`, `upos`, `span`, `said`, `equivalent`, `sense` by where it is (`source`, `entry`,
`line`; `source` and `definition` for a sense without them, never the lexicon's row id), `unit` {`kind`,
`certainty`, `entry` with its headword} and `evidence` {`chose`, `weak`} (`glossjob.slim_word`). Everything else is
read anew from the dictionaries and may differ after an update. A file written before is still read, and slimmed at
its next write. Sync carries the file with the book (`lib/syncunits.py`).

## The compiled lexicon (C)

`lib/glosslexicon.py` (schema and signatures now, built by `core` after `dict`). One SQLite file per language and
learner's language, `lexicon/<key>-<gloss>.db`, made on the computer, never synced, a word compiled the first time a
book, a video or a pack needs it. One Parseh at a time makes the file or writes a word in it (`lib/onewriter.py`: a
lock the system itself takes back when a process ends, killed or not, on Windows too; `words/<pair>` is written under
one as well). `LEXICON_FORMAT` is raised when a reader before would read it wrong; `rules` in
`meta` when compiling changes, so a word compiled before is compiled again when next asked. The folder is the
install's own, like `dict/`: never shipped, never updated over. A launcher running Parseh from a copy (a test's server)
points it with one variable, `PARSEH_LEXICON_DIR`, and every file of it follows: the lexicon, the translations'
`.mt.db`, the scores' `.score.db`, the writer's `.write.db` and the counts' `.corpus.db`.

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

The language's own dictionary, read through `lib/owndict.py`. The tables are `dict`'s (section B); the files are
`dict/<code>.own.<source>.db`, one per source, several sources per language allowed. A source's id is
`<code>.<source>` (`fa.wiktionary`), an entry's `<code>.<source>:<row>`, valid only while that file is installed: a
rebuilt file numbers anew, so whatever keeps an entry (the lexicon) keeps its headword and sense number beside the id
and finds it again by them. A variety has no source of its own. **It does not peel**: pass it the lemma (the
look-up's or the analyzer's), not the running word.
**A source marked `"derive": false`** on its record in `lib/languages.json` (`zh.moe`, the Ministry's dictionary,
CC BY-ND 3.0 TW) is quoted, never derived from: the Dictionary door shows its entries whole as the Ministry wrote
them, with its credit, and nothing that COMPOSES (the lexicon's candidate senses and their equivalents, the resolver's
`OWN_READER` callers, a pack, an export) takes anything from it. Every such caller asks the flag; asking whether a word
HAS an entry, and of which part of speech, takes nothing and is allowed.

```python
owndict.available(code)            # can it be read (code may be a variety's key)
owndict.sources(code)              # [{"id", "name", "licence", "url", "pages", "entries", "yield"}]: more than one per language allowed (KeNet)
owndict.entries(code, word)        # -> [Entry] whose headword, redirect or written form folds to `word`
owndict.entry(code, id)            # -> Entry
owndict.multiword(code)            # -> iterator of (id, headword, kind): every entry of more than one word
```

```python
Entry = {"id", "source", "headword", "pron",      # pron: the pronunciation as the edition writes it (/دَست/), '' if none
         "prons": ["..."],                        # every reading in the page's order, pron first (Chinese: each
                                                  # Mandarin Pinyin reading, 这 zhè, zhèi); [pron] or [] elsewhere
         "pos", "kind",                           # word | idiom | compound-verb | proverb | phrase
         "under": <id> | None,                    # the entry an idiom or compound is listed under
         "senses": [Sense]}
Sense = {"n", "definition", "labels": [...],      # labels in the edition's words ("عامیانه") and, mapped, in the
                                                  # bilingual dictionary's tags ("colloquial", "figurative")
         "gov": "...",                            # what it governs, where the edition says ("يتعدى بالباء");
                                                  # '' for fa, tr, it
         "examples": ["..."], "synonyms": ["..."]}
```

The translations lists of an edition are not read (B2). The yield per edition goes on the Settings page.

## What `units` gives (D)

`lib/glossunits*.py`, `lib/glossendings*.py`.

```python
glossunits.units(code, sentence, analysis=None, variety=None, register=None, names=None, bounds=None)
                                                                 # -> [Unit], every word of the sentence covered once
glossunits.groups(code, sentence, analysis=None, variety=None, register=None, names=None, bounds=None)
                                                                 # -> [Group]: ezafe groups and verb groups
glossendings.endings(code, gloss, unit, analysis=None, sentence=None, variety=None)   # -> [Ending]
```

```python
Unit   = {"span": [s, e],                        # from its first piece to its last
          "pieces": [[s, e], ...],                # a split verb or an ending written apart has several
          "kind": "word" | "idiom" | "compound-verb" | "split-verb" | "clitic" | "suffix-chain"
                  | "phrase" | "proverb" | "grammar" | "name",
          "lemma": "...",                         # the headword it is looked up by
          "entry": {"dict": "own" | "bilingual" | "pack", "id", "headword"} | None,
          "checked": "parse" | "dictionary",      # parse: the analyzer agreed (relation compound:lvc, ...)
          "sure": <bool>,                         # false: pieces found over lemmas with nothing linking them
          "words", "sort", "source", "relation", "attested"}   # extras, section D
Group  = {"span", "pieces", "kind": "ezafe" | "verb-group", "units": [indexes into units()], "sure", "source"}
Ending = {"span": [s, e], "piece": "...", "name": "...",     # name in the learner's language, by template
          "feature": "Number=Plur" | ..., "key": "plural" | ..., "label": "-hā"}
```

`sentence` is given AS WRITTEN, with a reading edition's vowels: units and sound read the written kasra
themselves (the analyzer and the translator are given the bare text by the caller). `names` is the words the
caller knows are names: the chooser gives the capitalised or unknown words a book or a video repeats that no
dictionary has (G). A name is the kind `name`: never looked up for a sense, said as the translation spells it or,
with none, as its sound. `bounds` is the page's cut, the chunks' spans `[(start, end), ...]` on the sentence given:
every unit and group stays inside one chunk (portare a casa | il gioco da tavolo: no chunk left empty); the chooser
gives it whenever it glosses a page's chunks. A Group that the parse alone gives (`sure: false`) is never written
as sure. The sound
line is given the same sentence as written, `names={the word as written: the translation's spelling}` for each
name whose letters are like exactly one capitalised word of the translation (گرنجر: Granger), `english=` the
translation where the learner's language is English, and `register="spoken"` on a video's page (units too): a
video's line follows speech (منو man-o).

`analysis` is `lib/analyzer.py`'s `Result` for the sentence, or `None` (no analyzer). `grammar` is a word of the
closed lists (never glossed, function words). An ezafe group or a verb group is not a Unit (its words are each
one, and a group may hold a compound verb): it is a Group. The cut (`lib/chunker.py`) asks `units` so it never cuts inside one
(G).

## What `sound` gives (F)

`lib/glosssound*.py`: one function for a line's sounds, the same for the Words line, the panel and the option.

```python
glosssound.line(code, sentence, units=None, analysis=None, variety=None, chunks=None)
# -> {"tr", "kana", "pieces": [{"span", "sound", "tr", "how", "alts", "sure", "source"}],
#     "chunks": [{"tr", "kana"?, "sure", ...}]}
```

A chunk's `tr` is NEVER cut out of the sentence's string (a hyphen or a mark would be cut in two): the seam passes the
chunks' spans as `chunks` and takes `chunks[j]["tr"]` (and `kana`). `tr` of the whole is for a caller with no chunks.
`how` is `wordsound.choose`'s; `sure` is `sure | chosen | likely | guess | none`.

## The models (H)

`lib/glossmodel*.py`, the `models` lane's. Every call answers `None` when no model is there or the job was not
earned; the caller always has a path without.

```python
glossmodel.installed(code, gloss=None)
                                  # -> {"sentence": {"name", "kind", ...} | None,
                                  #     "writing": {"name", "size", "jobs", "glosses"} | None}
                                  #    smoothing is earned per learner's language: with `gloss`, "smooth" is in
                                  #    `jobs` only where it was earned for that gloss; `glosses` lists those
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
their listed forms); `glossmodel.same_meaning(phrase, smoothed, gloss)` is that check (only order and the
language's small words may differ). The earning on install asks `glosslexicon.earning_items` FIRST, and the
corpus and the dictionary only where it gives none, and records per language the jobs passed; `jobs` in
`installed` is that record.

The chooser asks only where nothing else decided: `order` where the witnesses leave the first two meanings within a
tie (it replaces the dictionary's first sense, `usual_first`, as the fallback: never as sure); `pick` there too,
written as sure only where one other witness names the same meaning; `smooth` on a `composed` or `part` chunk's
phrase, kept only by `same_meaning`, never on a `span` (the translation's own words), and never for a source in
`glossing.SMOOTH_BY_SOURCE` "off": Persian, the job earned or not (the five-level review: smooth made Persian worse
at every size, and smoothing only a chunk whose every unit is sure was worse too: fa-en 3 better, 8 worse, fa-it 3
better, 5 worse on the chunks it changed).

## What was measured (lib/glossquality.json)

One data file ships with Parseh and says what Parseh's own glossing was measured to give: a row per language pair
and set of parts. `lib/glossquality.py` reads it and nothing else does.

```json
{"v": 1, "rows": [{"pair": "tr-en", "variety": null,
                   "parts": ["dictionary", "analyzer", "translator", "sentence"],
                   "set": "sentences of short stories", "chunks": 150, "right": 66, "usable": 60, "wrong": 24,
                   "default": true, "line": "joint"}]}
```

- A row is **reached** when every part it names is installed for the pair. The measure said is the reached row with
  the most parts (`glossquality.reached`, `said`): *On 150 chunks of sentences of books, with dictionaries, the word
  analyzer and a translator: 84 right, 44 usable, 22 wrong.* A pair with no row reached is said nothing about.
- **The default way** (`glossquality.way`) is Parseh itself where a reached row is marked `default`, the LLM
  elsewhere. A person's own choice on a glossing sheet (`parseh.glossway` in the browser) always stands.
- A variety has its own rows. With none, the language's rows stand for it.
- `glossjob.installed` carries `measured` (the words), `measures` (every row of the pair) and `way` to the pages: the
  reader's and the player's glossing sheets, and Settings → Reading help's *Glossing by Parseh*.
- A row may say the line it was measured on: `"line": "joint"` (absent = any). Such a row is reached, and makes
  Parseh the default, only where the joint division applies for the pair on this install (`glossing.line_for`, the
  line per pair above): with fewer translators than the pair's row in `lib/glosspairs.json` needs, the reader gets
  the old line, and the measure is not said.
- The rows are of 2026-12-25, measured at engine head 371db048 (035c2122 for English → Persian, c530a466 for German
  and French), before the later mends: strict counts, two blind readers. A pair's row is replaced when it is measured
  again. Eighteen pairs have one, every one on the joint line and the default way (the owner: "Yes, where it's on").
  No row, so nothing said and the LLM the default: Catalan → English, and English → Japanese, Chinese and Italian.
- The parts a row names are those the joint line reads: dictionaries, the word analyzer, a translator and a sentence
  model, whose word links shape every chunk's share. The measures ran with all six parts. The corpus and the writing
  model are not required: the corpus exists for few pairs (Italian's row was measured with none), and on the joint
  line the writer was asked about once in 150 chunks. With the corpus the vocabulary is richer, and the line moves
  little: Persian → English's 60 sentences at the tip, the corpus there or not, differ in 40, 38 of them in the
  words alone and 2 in a chunk's line.
- Tests read `tests/fixtures/glossquality.json`; `Shipped` holds the shipped rows.
- A reader takes the default once it is built again: the sheet's code is the book's own page (`lib/tex2html.py`).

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
definitions.

**How common each sense is, from the sentences on the computer** (`lib/glosscorpus.py`, lever L2 of section 6.L;
the owner, 2026-12-23: "actually add all five"). `compile(code, gloss, say, cancel)` reads every pair of the
collection the Words door fetched (`corpus/<pair>.db`: `pair`, and `xpair` but pivoted rows), the source side by
glossunits (a lexical unit one key, any other word its first lemma, grammar's words and names kept for the aligner and
given no meaning), aligns it word to word (IBM Model 1 both ways on numpy, intersected and grown as lib/wordalign.py;
wordalign's own tables where numpy is missing) and counts, per lemma and unit, what its sentences' translations give
it. What enters is the Words builder's rule (lib/wordsense.py `find`'s constants): an equivalent the dictionaries name
on any sentence, one they lack on three and a share, three times likelier than in the corpus. The file is
`lexicon/<key>-<gloss>.corpus.db`, never synced; a stop keeps the chunks read, and the next call resumes. The sentences
are read, and the dictionaries asked, by up to eight processes, each a new Python started for it and never a fork of the
server (a0.8.8): a fork takes with it the locks the server's other threads hold, SQLite's among them, and nobody lets
those go in it. They are told to end and end between two sentences; none is killed. A pair
without English is composed through English from xx-en's and en-yy's files. `counts(code, gloss, lemma)` ->
[(equivalent, count, share)]; `details`, `examples`, `about`. The lexicon (lane core) calls it as a rung.

**What the reader of a line gives, measured** (rules 2, a0.8.7). The reader of a line is held to the old cutter on
the senses of the 3,000 commonest headwords of each bilingual dictionary: how many senses it leaves with no
equivalent, and how many headwords. Three shapes are read for what they are. A describing label, then a colon, then
a short list gives the list ("connecting two clauses: and"). A short phrase is an equivalent even when it describes
("not at all", "husband of maternal aunt", "must, had to"); "X, one who ..." gives X. A grammatical description
("the indefinite article") is no equivalent, and a counter's line says what it counts, not what it means. A synonym's
line gives the other word's quoted gloss ("synonym of قطار (qatâr, “train”)" gives train). `table_items` reads a
translation table's row with marks of gender and number ("tuo m tua f tuoi m pl tue") as its forms. A headword the
reader leaves empty and the old cutter did not is, outside English, one whose old pieces were labels: a name's, a
letter's, an affix's, a pointer. `tests/test_glossline.py` pins the counts on a frozen sample of those lines
(`tests/fixtures/glossline_common.json`).

**The yield** is in `meta.yield` and on the Settings row (entries, senses, idioms and proverbs, size). The numbers of
each build, per language, are in the lane's hand-over; Persian (dump of 2026-12-01): 157,355 pages, 76,208
understood, 83,759 entries, 103,716 senses, 312 idioms and 13 proverbs with their own definitions, 2,724 compound
verbs, 11,505 written pronunciations.

**Rules.** `OWN_RULES` is written to `meta.rules`; a file of lower rules says so on its row, with Get it again.

**Heads from the translation tables (`lib/tableheads.py`, OFF: `TABLE_HEADS`).** A source, not a trial: a
language's heads of two or more words that the English dictionary's translation tables give (به نظر رسیدن under
"seem" and "look", gibi görünmek under "seem") and that no entry table of the language holds. Their meanings are
the English headwords they translate, in the table's order, and the table's sense line is their gloss. The joiner
makes a unit only of what an entry table holds, so these were never units, though the lexicon already reads their
English backwards ("en-tables") once they are. `tableheads.heads(code)` gives {folded head: [rows]}, the shape of
`written.heads`, or {} when off. Left out: a head opening on a degree word (`SKIP_FIRST`: çok sıcak "sweltering", a
plain sum whose parts gloss it better), over five words, or a note ("but see Kuchen"). Left out too, as plain sums (RULES 2): a word
plus only the copula (جالب بودن "to be interesting") or an article or the numeral one plus a noun (یک روز "one day"),
where the English side has the same shape (a sense line "to be ...", an English head "one ...") or one English entry
gives two or more such heads. The copula and the articles are the tables' own: the one-word translations of "be" on
its linking senses, of "a", "an", "the" as articles and "one" as a numeral (Persian بودن and یک, Turkish imek and
bir, German sein and der/die/das/ein). It removes 20 Persian heads (12 that occur in the collections, all plain sums
when read), 10 Turkish, 11 Hindi, 102 German, 16 French, 62 Spanish, 34 Italian, 13 Catalan, none Arabic; twenty Persian heads kept read 19 right, 1
usable. RULES 3: ONE word that has an entry of its own or is a form of one, plus only the copula, is left out
whatever the English side (معتقد بودن "believe", بهتر بودن "ought", which turned «چندان بهتر نبود» into "much
better"): its parts gloss it, the join only hid them. It removes Persian 12 (the 10 that occur: none with a meaning
its parts lack, four lose a one-word English verb, hate, loathe, believe, deserve), German 37, Hindi 6 (a known loss: शुरू होना "to begin" and ख़त्म होना "to end", conjunct verbs
that are arguably units, left out because the tables give no sign of होना as a light verb; their parts have entries, so
they still compose; a Hindi read will say whether it matters), Spanish 3, Arabic, Catalan 1, Italian 2. Heads now come with their marks off, as the
language's entries are written (`L.strip`), and keep the table's vowelled spelling in `marked` (Persian 886, Arabic
6,567), the one place the tables give the vowels: a hint for the sound. Taking the marks off lets the absence test
find the entry a vowelled head was spelt past: 141 more Persian heads and 275 Arabic turn out held. Counted on the files as
built: Persian 4,085 heads, Turkish 6,269, German 10,449, Spanish 17,930; Chinese and Japanese, written without
spaces, have next to none. Read against collection sentences, thirty each: Persian 24 right, 5 usable, 1 wrong;
Turkish 21, 8, 1. THE REBUILD RULE: nothing is rebuilt to make the list; it is read from en.db and the language's
dictionaries when asked, and cached on their stamps. `tableheads.stamp(code)` is "" when off and changes with
`RULES` and those files when on, so whatever caches the joiner's units (and the lexicon compiled from them) keys on
it and is made again. `tests/test_tableheads.py`. On by default (TABLE_HEADS None) for the languages whose heads passed a read, `tableheads.READ`;
TABLE_HEADS True or False overrides it for every language, for measuring. The read is thirty heads that occur in
the collections, drawn at random with a fixed seed, each against one sentence it stands in; it passes at 27 right
or usable with at most 1 wrong. Hindi 23/6/1 is in. Persian is out: an independent
reader gave 22/5/3 (the builder's own 24/5/1 and core's blind A/B on fa-en's 150, 3 of 3 better, do not
outweigh the bar). Turkish is out: an independent 23/5/2; out, each by one independent reader: Arabic 22/5/3, Catalan 23/4/3, French
18/9/3, Spanish 17/8/5, German 14/9/7. The wrong ones are mostly words that stand side by side without being the
unit (German nicht zu hören "inaudible" in "not to hear me", Spanish en más inside "de ahora en más"), or a
table's narrow sense where the sentence has the plain one (otro mundo "afterlife" for "another world"). Italian
is out until its collection can be counted. Read again THROUGH core's translation guard (a head joined only where a machine translation of the
sentence confirms one of its meanings, none where no translator exists), on sixty new collection sentences per
language, thirty kept joins each against the human English side: fa 25/5/0, tr 25/2/0 (27 kept), ar 26/4/0, hi
28/1/1, fr 25/5/0, ca 26/4/0 pass and make READ; es 27/1/2 and de 11/3/2 (16 kept) stay out. The guard's cost,
refused heads the human English side would have confirmed: fa 3 of 22, tr 2/22, ar 6/27, hi 4/12, de 4/44, fr
3/32, es 3/29, ca 5/18. READ means on with the guard: a pipeline without it should not take the default. RULES 4, by the tables' own labels and not a word list: an English side labelled
offensive, derogatory or vulgar lends a head no meaning, and a head with no other side is none (French coucher
avec keeps "go to bed with" and loses "screw"); a side labelled a slur makes it never a head (Arabic هندي أحمر
"redskin"); a hedged label ("possibly offensive": Indian summer; "sometimes derogatory": Third World) is no
verdict. A table hangs from the sense line whose text holds its own sense line, the table's line number where
none does (it points past it at times: cattle's table at the figurative "people who resemble cattle"). It removes
fa 21, tr 59, ar 46, hi 28, de 106, fr 147, es 219, it 97, ca 45, mostly the vulgar and the slurs, with some
plain terms the tables label derogatory (banana republic, police state).

**Written entries (`lib/written.py`, a pair's own switch).** The one exception to "a meaning comes from a source,
never from us", reopened by the owner on condition it is measured before anything is kept: entries an LLM wrote ONCE,
shipped as plain data (`data/written/<code>-<gloss>.written.tsv`; how they are made and checked:
[written-database.md](written-database.md)). The switch is `"written": true` in the pair's row of
`lib/glosspairs.json`, set only where the measure of written-database.md "Before the switch" passed; a pair without it
reads none of them. `written.WRITTEN_ENTRIES`, `DIR` and `BESIDE_SOURCES` are a test's or a tool's override.

What an entry may do in a gloss:

- **Fill an absence.** A head no source gives in English has the entry's meanings; a unit of several words only where a
  translation of the sentence says one of them (else it is read in its words: موفق شود is no "to manage").
- **Correct a meaning a source gives** (a0.8.11, `glossing._written_first`, after the vote). The written meaning is the
  word's only where a translation of the sentence says it, in words no other unit says, and none says a meaning of the
  sources; never where the entry itself begins with the source's meaning (it confirms it: رفتن "to go ; to get
  (somewhere)"), nor where its part of speech is not the parse's. A meaning of small words alone (هیچ کس "no one") is
  said where they stand together as written. In every other case the written meanings come after the sources', among the
  word's other meanings.
- **Make one unit of several words** (قرار داشتن "to be located"), only where a translation says one of its meanings:
  `glossing._units_confirmed` gives `glossunits` a `Guard(gloss, refused)`, and a head no translation says is refused and
  the sentence read again without it, so its words are read as if the entry were not there. A read with no translation
  (the chunker's, the Words door's) joins none, whatever the switch.

In the lexicon each row is a sense of its own, origin `written`, last, entry `<pair>:<batch>`, its `when` the gov, its
tag the labels, its checked example the example; each meaning an equivalent of trust 8 with one proof of kind
`written`, ref `<proof.ref> <check>[:<checker>]`. A word whose meaning is a written one alone is named in the chunk's
stored doubt (`written_sense`). The stamp's `written=` holds the file's name, time and size and the batches read, so a
new band compiles that pair's heads again. The database's columns are read by the header's names: `head kind parts pos
form_of meanings when own_sense proof tag teach example rank batch` (form_of, proof and example are JSON cells;
`own_sense` names a row of the own dictionary as it was built then, so nothing is read by it here); a trial file's
first seven columns still read. `written.entries(code, gloss, head)` gives a head's rows, `written.heads` the whole
table, `written.units` a unit from any of its parts. `tests/smart/fn/glosses-written.py`, `tests/test_written.py`,
`tests/smart/fn/glosses-lexicon.py`.

### C. The compiled lexicon (`core`)

`lib/glosslexicon.py`, `tests/smart/fn/glosses-lexicon.py`. The learned equivalent is not a rung: A word the translation and the chunk alone both give is used for that chunk's `en` (the chunk weak, `en.learned` naming the words) and is NEVER written into the lexicon, never shown by the vocabulary tools as an equivalent, never reused for another chunk from memory (the owner: "Keep it out").
`tests/test_glossing.py` `test_a_learned_word_never_reaches_the_lexicon` fails if one reaches a lexicon row.

Built as the contract's schema says; `origin` has one more value,
`en`: a sense only the English dictionary's tables give (its heading is the definition). `lexicon/` is in
`.gitignore`, in `lib/updater.py` PERSONAL and `lib/release.py` CONTENT: never shipped, never synced, made again when
its format or a source changes (`sources_stamp`: the bilingual, English, own and pack files' stamps, `RULES`, the code, and the data files of the
text's language and the learner's, `lib/langstamp.py`, and the lookup in force for the text's language: the person's choice, else its default).

How each rung is read, for one headword (a word, or a unit's lemma):

1. **human**: a Words pack of the pair (`corpus/<key>-<gloss>.words.db`), and since a0.8.11 the person's own glosses in
   the file beside it (`lib/wordown.py` `said_of`, added to `n`; docs/words.md): each `trans` row with sentences (`n > 0`),
   by its `shown` text, put with the bilingual sense its `meaning` row names (entry, line), else the sense already
   holding it (or its lemma in the learner's dictionary: mani → mano), else a `pack` sense. `seen` is its sentences;
   `neighbour` counts the content words within three of the word in those sentences (grammar words left out). A
   corpus with no pack gives no human rung yet: the Words builder's alignment is what makes the pack.
2. **en-tables**: `dict/en.db` `translation` rows of the language whose `folded` is the headword's: the English
   headword (learner en), or the learner's words in the same English entry and line (another learner).
3. **bilingual**: each line of the bilingual entry, its first items (`short_items`: no parentheses, no "e.g.", no
   line that says "form of", "plural of"); for a learner whose language is not English, each item through
   `dict/en.db`'s tables into that language, the table whose heading shares most words with the line, a verb's
   ("to trust") among the verb's tables only (fidarsi, never the noun's fiducia). How a line is read is lane dict's
   `glossline.read(line, pos, tags)`: kind `parts` ("see live, in") makes no sense at all (the composition writes the
   unit from its words), `explanation`, `form` and `name` keep the line as the sense's definition and give no
   equivalent (`head`, "God" of "God, seen as…", is left alone), `equivalents` gives its pieces; an own definition's
   synonyms are `glossline.synonyms(definition, code)`. `RULES = 2 + glossline.RULES`: a new reading compiles again.
4. **definition**: an own sense's synonyms, or a definition that is a short list of words (دسته، جناح، لشکر), each
   looked up in the bilingual dictionary (its first live line), depth one. A word of the definition that is only a form
   of a verb there gives nothing to a head that is no verb (a0.8.11, `_explains`), unless the two end alike (برخاسته «ایستاده»: stood up): Turkish explains an adverb by a converb
   (nöbetleşe «Değişerek»), and "to change" is another meaning. Read blind, on 140 fresh sentences that hold such a word
   (tr 83 heads, hi 8, fa 6, de 2, es and fr 1; one translator): 27 passages changed, 17 better, 4 worse, wrong 25 → 12.
   With two translators: 25 passages, 16 better, 6 worse, wrong 24 → 13. An own sense whose words give an
   equivalent another rung gives is `matched`: it carries that rung's proofs too.

5 (round trip) and 6 (a writing model) are left for the translator's and the models' levels; 7 is the translator's
reading of a definition (*The definition*, below), made while a sentence is glossed and kept in no lexicon table: each
text translated is kept in `<pair>.mt.db`. A word is compiled in about 10 ms once the files are open (fa-it `دست`, 12 senses: 0.18 s cold).

**The definition** (`lib/glossdefine.py`, a0.8.10). The rung above takes only what the bilingual dictionary already has:
a definition that explains gave nothing, and پشت‌صحنه, whose only entry in the lexicon is the Persian Wiktionary's, had no
meaning at all (owner, 2027-01-01: "The persian only dictionary MUST BE USED IN THE GLOSSING"; "it serves the goal of
understanding the meaning as well as matching the translator"). With the level `translator`, `glossing._define` asks, for
every unit whose equivalents no translation of the sentence shows, in two steps (`define`): the word alone; then the
definitions, cut where one line numbers its senses, of the words with no equivalent, and, of the others, only where a
translation shows the word alone. `candidates` gives the chooser, in this order: what a translation of the sentence
shows, word for word; what two translators say alike; a definition's short piece; the word alone where its definition
names it. Never the word alone with nothing beside it (عزل, "the Departure of Iran"). Over the dictionary's own
equivalents it takes only what a translation shows AND the definition or a second translator bears out (کرگدن, rhinoceros: one
translator said "raven", alone and in the sentence). A unit written as several
words takes a definition only where a translation shows it or two sources agree (yemek vermek is "to invite to dinner", and she gave a
warm meal). A verb is given a verb in its base form (`as_verb`). The
candidates then vote as any other, and through them the spans match the translation. Proof kinds `definition` and
`translated`, trust 7. General: any language with an own dictionary; one whose licence forbids derivatives (zh.moe) is
left out by `owndict.entries` itself. Cost: on twelve sentences of `set-fa` with one translator, 1.5 s a sentence before and
2.2 s with it, the first time a word is met.

**What a share loses** (`glossing._lost`, a0.8.10). A division can leave a word of the chunk out: زندگی نکرد «lived», و پدر
«and». The judge's `unnamed` notes every unit a share does not name, but most such shares are right (پرداخت کرد «paid»), so two signs
alone refuse a share: the chunk's verb is negative and the share says no negation; or the share has no content word while
the chunk, with no verb in it, has one the dictionary knows. The composed line then stands, only where it says what was
lost; the doubt's judgement keeps `lost`.

**A word nothing explains** (`glossing.GAP_SHOWN`) stands in a composed line as `[…]`, and the chunk is `unread` and weak. Its
sound is never printed for it (`SOUND_NEVER_MEANING`); until a0.8.10 it was left out with no mark.

**An expression said word for word** (`glossing._in_pieces`, a0.8.11). گرگ و میش is twilight, and a translator may say "the wolf
and the sheep"; شیر آب is a tap, not "water with milk". A line that says none of the meanings of a dictionary's expression and the
meanings of two of its words is refused like one that lost a word: the other translator's line stands where it says the
meaning, else the chunk's own words do. Never for a verb, whose light verb's own meaning is often said. Fresh sentences that
hold an expression, 220 in five languages: two lines changed, both better (böses Erwachen "a bad wake-up call", now "a rude
awakening"; rat de bibliothèque "a library rat", now "a bookworm"). A composed English line says "a" or "an" by the word after it
(`_articles`).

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
glossunits.groups(code, sentence, analysis=None, variety=None, register=None, names=None, bounds=None)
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

**A dictionary's word the translation has as a name (a0.8.11).** تام is an adjective of the dictionary ("complete") and
مری a noun ("oesophagus"): beside "Tom" and "Mary" they were glossed so. Where no meaning of the word is said by a
translation, and a capitalised word there is a name of the learner's dictionary with the word's own consonants, the
word is that name. Never a verb or a pronoun (کن is no Ken), nor a capital that only opens the sentence, unless the
word written small is a mere noun or verb (Tom). Over public pairs' own translations it makes about 86 words of 15,000
Persian ones names, 82 of them rightly, and 238 of 14,100 Arabic ones, 237 rightly. Fresh sentences that hold such a word: 49 passages better, 0 worse, wrong 49 to 3 with one translator; 48 and 0, wrong 48 to 4 with two.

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
say on one chunk). `chunker.UNITS_HOLD` switches it off, `UNITS_HOLD_ALONE` where no analyzer helps: there only what the
dictionary alone is sure of holds (`chunker.wholes`, a0.8.11; the sentence is cut anew only where its cut had parted something), and the book's or the video's own list of names. It costs one `units()` call a sentence at the assisted cut. A unit holds only where the parse joins its pieces (a
name of several words needs no parse): «n’a connu encore que le succès» is ne … que, not encore que «although».

**Two more seams from the parse, every language.** A negation particle stays with the verb it negates, one or two
words on (لا أكاد, non vedevano). A mark or conjunction opens a cut only before what it introduces. One that comes
after its head is a postposition, which the parse calls a mark, and it closes on that head (Hindi आने में).

These two seams, and a unit's inside, HOLD rather than join, and no cut ever falls there: a held chunk may run past
the language's longest (`max`). A rule that let the size rule part a held seam once a chunk ran two words past
`max` was measured and reverted: it parted weit und breit, क्यों न हो, नहीं हो सकता है, बैठा न जाता था. A long title
before a long name (Turkish) therefore stays one long chunk; a mend would cut at the unit's edge, never inside it.
Arabic holds its units too since a0.8.11 (`units_hold` was `false` there: a unit's edge drew a word of the next phrase to
it, which it no longer does). Only a mark that is a word of its own closes on its head; a proclitic و or
ف is its host's.

**A unit the cut parted (`unit_links`).** `glossunits.unit_links(code, sentence, spans, analysis)` gives the
division (lane A) every place the cut has parted what belongs together. With it, the unit's translation words can
go to its head's chunk, and the other chunk's piece is "said with" it. Each link is
`{"lemma", "kind", "certainty", "senses_one", "entry", "source", "relation", "head": {"chunk", "span", "word"},
"others": [{"chunk", "span", "word"}], "chunks"}`. Two sources give links:
- `units`: a sure unit that the parse joins, read without the chunks' bounds. The head is the piece the parse makes
  the unit's root.
- `parse` (kind `bound`): a word that cannot be said without its head, by the parse's relation, cut from that head
  (`BOUND_RELATIONS`: expl, compound:prt, aux, fixed, flat …; a negation; a reflexive, Reflex=Yes). Also a
  preposition its verb governs, where the dictionary has the two together (venir de; with the reflexive, sich
  handeln um).

**A text word with marks its dictionary does not write (`text_marks`).** `lookup.headwords()`, which the lexicon
store and units read, first looks for the spelling as written. Only if that finds nothing does it try the spelling
without the marks its text may carry (`lookup.text_marks_off`). The marks are data, `"text_marks"` in
lib/lang/<code>.lookup.json:
- Arabic and Persian: the harakat, the dagger alef and the tatweel go. ar.db lists the full vowelling of half its
  forms and the bare spelling of the rest, never a partial one, so حَسْبُه reached nothing.
- Hindi: a nukta the dictionary does not write goes, and a bare spelling is tried with the one it writes
  (फैशन: फ़ैशन).
- Turkish: â, î, û are read as a, i, u (dikkât: dikkat).
A language whose file says nothing gets nothing.
After the marks, an Arabic word is tried with the hamza seats `look_up` tries (`lookup.hamza_seats`, one rule
for both). A word opening ال is read with the article first, then as a word of its own: اَلاف is آلاف.

**A separable verb under its dictionary's headword (`split_verb`).** A verb and the particle the parse gives it
(`compound:prt`) are looked up as the language's dictionary writes them, by a template in
lib/lang/<code>.lookup.json: German `"{particle}{verb}"`, so fauchte … an is anfauchen and gab … zurück is
zurückgeben. Before, the pair was named in the sentence's order (fauchen an) and reached no entry: every one of 17
in 149 unseen German sentences. Where the data says `"reach": null`, no count of words between the two parts them:
the parse itself joined them, and the German particle closes its clause, however far from the verb. English needs no
template: the parse already names a phrasal verb as its dictionary does (give back). A language whose file says
nothing is unchanged.

**A form no dictionary lists (`unlisted`).** When nothing else reads a word, units try it as a form of a listed
one, by the language's data (`"unlisted"` in lib/lang/<code>.lookup.json). Each step runs only if the ones before
found nothing:
- `endings`: the feminine or plural ending of an adjective listed only in its base form (Spanish hospiciana:
  hospiciano; Catalan tranquila: tranquil). This step is for adjectives only: the feminine of a noun was mostly a
  noun of its own (saca, perola, censa).
- `separable`: a prefix written onto a listed verb (German herüberjazzen: jazzen).
- `compound`: two listed words, the last a noun and the head, with a linking element between them (German
  Hinhaltezug: hinhalten + Zug; Gutsinspektor: Gut + Inspektor). An abbreviation is no part. An ending put back
  makes a verb's stem.

The unit then carries `parts` and a `note`. The gloss says the compound with its parts.

**The passive (`voice`).** A word's unit says `"voice": "passive"` in three cases:
- the parse marks the word Voice=Pass;
- the parse links a child to the word as aux:pass, nsubj:pass, csubj:pass or expl:pass;
- the text's own vowels show it (`passive_written`, Arabic فُعِلَ / يُفْعَل).
An auxiliary is never the passive word. Where the entry is a passive verb itself (Turkish seçilmek «to be chosen»),
`voice_in_entry` says that the gloss turns nothing. A language whose parser's passive was measured wrong says
`"passive_parse": false` and is read by its writing alone: Hindi 1 right of 12, Italian 0 of 5, Arabic unvowelled
4 of 12.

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

**Persian's future, passive and «not» (a0.8.11).** The future's verb (`future` in the language's data) is no «want»: من خواهم
رفت is "I will go", نخواهم توانست بیایم "I will not be able to come", and the verb it parts is found whole (بر خواهم گشت:
برگشتن). A participle and شدن (`passive` in the data) are one passive verb with شدن's tense, person and «not»: کشته خواهد
شد "will be killed", می‌تواند خورده شود "can be eaten"; until then they were "is killed became". A noun and شدن that only شدن's future parts are still one verb (انتخاب خواهیم شد "we will be
chosen"). The participle's own «not» was lost in every perfect (ندیده بودم: "had seen", its opposite), and a present whose form the dictionary gives without a person
was always «they» (می‌تواند). Fresh Persian sentences, blind readers, passages changed: the future and the passive
with no translator 83 better, 0 worse, wrong 69 to 16, with one 65 and 1, wrong 25 to 10, with two 76 and 2, wrong 34 to 9; the negative participles and the persons with none 74 and 1, wrong 75 to 23, with one 97 and 1, wrong 96 to 14, with two 95 and 2, wrong 95 to 14.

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
adjective's participle (کرم‌خورده). WRITTEN ENTRIES (lib/written.py): under a `Guard` (the
caller confirms each against a translation) the pair's written heads of several words are one more list of entries,
the last (a head another source gives is read as it was), read as a dictionary's (split forms, را, the ezafe's
complement, a benefactive between), the unit's `source` "written" and its entry `{"dict": "written"}`; with none, or
the pair's switch off, nothing is read. TRANSLATION-TABLE HEADS (lane dict, lib/tableheads.py, TABLE_HEADS): the heads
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

**Names, after the evaluation rows** (Catalan, Spanish, Italian, German, Arabic; blind reads of 2026-12-25).
- *The capital is the witness in a cased script.* A parse's PROPN is no name where the capital says nothing (the
  sentence's first word, after a quote, ¡ or a dialogue dash, a heading in capitals) and the word or the parse's
  lemma is a common word of the dictionary (Denkst, Himbeeren); inside a sentence the capital beats a common word
  (Nuto, Tirafogo). In a script with no capitals the parse's name stands as before: there it gave 9 right to 7
  wrong, under the bar.
- *A dialogue dash opens* what follows as a quote does (-Mireu.-: mirar's «look»), and no name runs on across an
  opening sign to the next capital («en València- ¡Mireu»: València alone). A hyphen inside a word is no dash.
- *The book's own capital.* In a cased script a word is on a book's names list only where the book itself writes
  it with a capital inside a sentence: a common word the translation alone capitalises is none (l'oncle Ventura,
  «Uncle Ventura»: no oncle).
- *A sentence's own Latin words* are never names heard in it where the sentence is in another script (Tatoeba's
  transliteration «(Bastani …)» is بستنی, ice cream).
- *A common word whose entry was not found* carries `common` on its unit: no look-up finds the word, and the parse
  reads it as a noun, adjective, verb or adverb whose lemma the dictionary has (الفضائل: فضيلة, «virtue», a broken
  plural). The names pass leaves it out where it asks the parse (lane `core`); on Zaydan's Rihla, 400 sentences,
  the Arabic list went from 43 to 32 names, all 11 out common words.

**Persian, after the database's rows.**
- *A written ezafe is a noun's sign:* a ‑ی word the form table reads as a verb is the noun after a kasra or a ‑ه's
  hamza on the word before (اثرِ چاپی, نسخهٔ چاپی).
- *An adjective made a noun by its ی:* where the parse calls adjective + ی a NOUN with the whole word its lemma,
  the ی is «-ness» (برخورداری, دلکشی); after its noun it stays the indefinite (مرد خاصی).
- *A peel the parse contests is no entry piece:* a word reached only by taking an ending off, which the parse reads
  whole as a noun or adjective the peeled word is not, joins no entry of several words by the peeled form
  (گروه مراقبت بود: no مراقب بودن).
- *The perfect's person ending written apart* (گم کرده ام, بوده ای), closing its clause, is بودن's: never آمدن's
  ام, the vocative ای or a possessive.

**Entries and grammar from other lanes.** A written entry's part of speech, a UD tag as lib/written.py writes it
(VERB, ADV), is read as the dictionary's (verb, adv). The grammar lane's compound prepositions
(glossgrammar.compounds) are one unit since a0.8.11 (`GRAMMAR_COMPOUNDS`): بالرغم من is "despite", not "to force" and
"of". They are kept whole even where they end in a preposition (Catalan davant de). Read blind on 146 fresh sentences
that hold one (ar, fa, hi, de, fr, ca, it; one translator): 72 passages changed, 71 better, 1 worse, wrong notes 44 → 13. With two translators: 71
changed, 48 better, 2 worse (both به صورت before an adjective: "in a … way", never "in the form of"), wrong 41 → 14.
A possessive holds the first word of one in itself (Hindi उनके is "of them"; the grammar data's `holds`), so what stands
after उनके, मेरे, अपनी is the compound postposition the dictionary has with के or की before it, and not its words one by one:
उनके बारे में is "about them", never "time", and मेरे लिए "for me", never "to take" (`_held_compounds`). Read blind on 90 fresh
Hindi sentences that hold one: one translator, 86 passages changed, 84 better, 1 worse, wrong notes 15 → 5; two translators, 86
changed, 85 better, 1 worse, wrong 16 → 5.
A grammar word
whose own rows are a character's never takes for its class another word's alternative spelling (才, never 儕).

**What I would change in the contract** (lane `core` decides):
- Kind `name` and `units(..., names=)` (turn 4, above).
- `units(..., bounds=)`, `groups(..., names=, bounds=)` (turn 5, above).
- `endings()` takes an optional `sentence` (and `variety`): a Unit carries spans, not its sentence's text, and an
  ending is read in its sentence (the Turkish parse, the Persian ezafe).
- A Unit's `checked` says only whether the parse agreed; `sure` is needed besides, for a unit the dictionary's pieces
  give over lemmas with nothing to link them. I added it rather than a third value of `checked`.
- `ezafe` and `phrase` (in the sense of a verb group) as kinds of Unit: they are `groups()` instead (above).


### E. The chooser (`core`)

`lib/glossing.py` (tests: `tests/test_glossing.py`). `read_sentence(code, gloss, sentence, chunks=None, variety=None,
context=None, levels=None, earlier=None)` reads one sentence whole, once: the analyzer (`syntax=True`) where its
level is here, `glossunits.units` and `groups`, `glossendings.endings` with the sentence, and `glosssound.line` with
the chunks' spans. `gloss_units` calls it per sentence of `glossland.region`'s units; `choose_at` gives one
WordChoice for a span.

- **Candidates**: every unit that is not a grammar word gets `glosslexicon.senses`; the first three equivalents of
  each sense are candidates.
- **The word as written** (`written` 1.6): a one-word unit whose lemma is a peel of the word (چای read چا, درود read
  درودن) where the word as written is a headword of its own whose meanings are not the lemma's: its meanings join
  the candidates, its usual one (the sense with the largest share, else the first) witnessed `written`, and the
  units' `unit` witness, the peel's, is dropped. Never for a living verb (`LIVING_FORMS`: two of the verb's personal
  forms among the 20,000 commonest words of the installed frequency list: کرد is "did", never "Kurd"), never where
  the dictionary lists the form under the lemma's meanings (رفت). The analyzer's part of speech and the translation
  still decide over it. The WordChoice's lemma is then the word as written.
- **`how`**, in a reader's words and never against the choice: "an auxiliary", "a grammar word", "a name", the
  witnesses that spoke ("the translation uses it", "the dictionary's usual meaning", ...), else "its only meaning"
  or "the dictionary's usual meaning"; "nothing in the dictionaries" only where there is no meaning.
- **The vote**, each witness only at the level that has it (`WEIGHTS`): `unit` 1.5 (the entry the units lane
  matched), `pos` 1.0 (the analyzer's UPOS against the sense's part of speech, `UPOS`), `neighbours` 1.2 (the
  sentence's content words among the sense's neighbours in the pack), `translation` 2.5 (the candidate in the
  sentence's translation, `context["translation"]` or a translator), `earlier` 0.8 (the same lemma's choice earlier
  in the run), `frequency` 1.5 (the human rung's count, a log), `first` 0.3 (the dictionary's order).
- **Weak**: no witness beyond `first` and `unit`, or a margin under 0.3 over the next candidate.
- **Grammar words** take a setting of the language (`MARKERS`: را → "(obj.)", the indefinite ی → nothing), or a
  candidate of at most two words from rung 1–3; never a definition. **Names** (Unit `sort` "name", or PROPN) are
  written by their sound, capitalised.
- **The reading a translation says** (a0.8.11, `glossing._readings_said`, before the chooser). One spelling is often two
  words (بکشید "pull", "kill"; الأم "respire thirstily", "mother"). Where no translation of the sentence says any meaning
  of the word chosen, and one says a meaning of another word of the same spelling, in words no other unit says, the
  sentence is read again with that word (`Guard.readings`, `glossunits.other_readings`: the look-up's and the parse's
  readings, of the parse's part of speech). Where the look-up has only verbs and the parse has a noun of its own, or the
  other way, the parse's word is taken (سرش: سر "head", no سرشتن "knead"). Nothing is changed where the two are of one
  family (آزادی, آزاد), where the chosen word is said, or with no translation or no parse. A small word that is a meaning by
  itself (also, why: `meant_alone` in the learner's language's row) counts as said where the translation has it; an
  English comparative is said by its adjective. Read blind, what changed beside a0.8.11's written entries, on sentences
  the rule was not made on (160 ar, 180 tr/hi/ja with one translator; 149 fa/ar/tr with two): 21 chunks, 17 better, 3
  worse, 1 the same; wrong notes 19 → 7, and it rose in none. Most of it is Arabic (11 better, 2 worse; 12 → 3). Read again on 360 fresh
  Persian and Arabic sentences drawn by chance (one translator): 13 chunks changed, 11 better, 2 worse, wrong 14 → 5.
  `READINGS = False` turns it off. Tests: `tests/smart/fn/glosses-readings.py`.
- A sense whose label is in `STALE` loses to any other.
- **The translator and the sentence model** (`lib/glosstranslate.py`). Only a translator that runs on the computer is
  asked (NLLB, quickmt: `runs: "server"`); each sentence once, kept in `lexicon/<key>-<gloss>.mt.db` with the
  sentence model's links. `translation` 2.5: every content word of the candidate is in the translation, in any of the
  learner's language's forms (its dictionary's form table, the regular endings, one letter changed at the end of a
  word of five or more); `links` 2.0: the sentence model (`glossmodel.sentence` when the models lane's module is
  there, else LaBSE through `lib/sentmodel.py`, layer 4) links the unit to one of those words. A candidate that names
  more of the translation's words gets 0.3 a word more ("ice cream" over "ice").

### F. The sound line (`sound`)

`lib/glosssound.py` (tests: `tests/test_glosssound.py`). It reads a sentence with the Words door's own line
(`wordgen._sentence_reading`, which it calls and never reshapes), so the Words line, the panel and the option say one
thing; what only `tr` needs is added beside the line, not in it.

```python
glosssound.line(code, sentence, units=None, analysis=None, variety=None, chunks=None, scheme="", other=None,
                english=None, names=None, register=None, diacritised=None)
# -> {"tr", "kana", "levels",
#     "pieces": [{"span", "w", "sound", "tr", "how", "alts", "sure", "source"}],
#     "chunks": [{"text", "at", "end", "tr", "tr_spoken"?, "kana"?, "words"?, "unread", "sure", "word_index"}]}
glosssound.chunk_sounds(code, sentence, chunks, scheme="", other=None, english=None, analyzer=None, pack=None,
                        analysis=None, names=None, register=None, diacritised=None)
                                                # the same, chunks as texts or (start, length)
glosssound.word_at(code, sentence, at)          # one piece as its sentence reads it: the dictionary panel's
```

- **`other`, `english`, `names`, `register`.** `other` holds the sentence's translations in Latin letters
  (`wordnames.other_side`: one string, or a list of strings, which is joined). The line reads a name from them
  (هاگوارتز hāgvārtz from Hogwarts), and something that is not text is dropped. A fault in that guess costs the
  name, never the line: the sentence is read again without it. `english` is the English, a cue for an Arabic
  verb's person. `names` maps a name to the Latin spelling the page gives it. `register` "spoken" reads a video's
  spoken objects (منو man-o).

- **A chunk's `tr` is asked with `chunks`, not cut out of the sentence's string.** The sentence is read whole (an
  ezafe whose qualifier is in the next chunk is still said), then each chunk's `tr` is written from its own pieces:
  its punctuation in the Latin marks, quotation marks left out, a gap as `…`, the hyphens of `docs/lang/fa.md`, the
  scheme. A substring of the sentence's `tr` would cut a hyphen or a mark in two. So the seam passes the chunks'
  spans and takes `chunks[j]["tr"]` (and `kana`); `tr` of the whole stays for a caller with no chunks.
- **`sound`, `tr` of a piece.** `sound` is the Words line's (dastam, the ezafe included: xāne-ye); `tr` the same with
  the hyphens `tr` writes (dast-am, be-šenāsam, ketāb-hā-ye), only where the pieces prove them.
- **`sure`**, of a piece and of a chunk (its least sure piece): `sure` (one sound, or a closed rule), `chosen` (the
  sentence, the analyzer or the own dictionary chose among sounds), `likely` (the dictionary's weight, a list of
  sounds, a word read in two pieces, a source of `SOURCES`), `guess` (the line's own guess mark, or the first of
  several with nothing deciding), `none` (a gap). `source`: `dictionary`, `rule`, `analyzer`, `list`, `name`,
  `letters`, `split`, or an own dictionary's name. ChunkEvidence's `tr.how` is the chunk's `sure`.
- **What each level adds**: a dictionary alone reads Persian, Arabic and Hindi; the analyzer adds Persian's part of
  speech and the parse's ezafe, Arabic's Farahidi choices (an `analysis` the caller made is used, never parsed
  twice); a list of sounds (KaamelDict) reads words the dictionary lacks; the language's own dictionary
  (`owndict.entries(code, word)`'s `pron`, read by `fa_vowelled` / `wordsound.vowelled_ar`) fills a gap and chooses
  among a word's sounds, never a verb's person nor the ezafe. The analyzer level's optional **Arabic vocaliser**
  (rawi-ensemble, Settings → Linguistic analysis, `getanalysis.vowel`) is one witness of a Modern Standard Arabic
  line: its vowels choose among the line's sounds and read a word the line has none for (`how` `vocaliser`), never a
  verb's person, voice or mood (the line's rules and `english` keep them), never a name or a particle's rule, and
  never over the vowels the text writes; `levels["vocaliser"]` says it was used. `diacritised` gives that text
  instead (False: never); without the vocaliser the line is what it was. Not for a variety: on the Egyptian sample it
  made the line worse. Japanese and Chinese: `lib/fill_words.py`'s way per
  chunk (`words.line`, `wordline.reading_from`). A Latin-script language: no `tr`.
- **Beside the line, for books**: a sentence of more than 20 words is read in windows cut at its clause marks
  (`lookup.look_up` reads 24 different words at most); a word the text runs together (بمن) or splits by a mark with
  no space («گفتم:باید») is read again in pieces; the parse's ezafe is not said after a clitic pronoun.
- **Where nothing in the sentence chose** (core's review of the bare text, a0.8.7): a spelling that is a common
  verb's past stem is that verb (برد bord, کرد kard; the frequency list decides, so مرد stays mard), and the own
  dictionary's rarer noun does not take a common verb's form; ـاه says its h (eštebāh); a sound in another
  romanisation (ē ō ī ū, dj) gives way to one in the line's letters; no ezafe on an -an adverb (sābeqan), on a
  preposition with its clitic (barāyam), after a spoken clitic (pesar-ešun), nor twice (be-surat-e); a word in
  ZWNJ pieces whose sound lost one is read piece by piece (kerm-xorde); a name is not read from a translation whose
  vowels cannot be its letters' («Haggard» for هاگرید), and Mc is mak. Arabic: a doubling the analyzer adds to a
  word the text vowels in part is not said where a sound without it agrees (أُدين udīn). Hindi: the passive's
  जाना after a perfective participle is j (लिए जातें jāteṁ). Two rules act only while `wordgen.GLOSS_LINE` is set,
  which this line sets around its reading: تو before a second-person verb is to, and a possessor before a verb that
  is no light verb keeps its noun's ezafe (be qesmat-e xazandegān raftand). They reach the Words line through this
  line (below), never wordgen's own reading of it.
- **The Words line is this line** (the owner, a0.8.7: "Yes, use it"): `wordgen.sentence_reading` takes each word's
  sound from `glosssound.words_sounds` (`chunk_sounds` of the whole sentence, what the pack stores first: its
  readings, ezafes, choices and list sounds; the analyzer's where it stores none) and keeps its own frame: a cloze's
  gap, the studied word read through the card's entry, the spoken line, the popover (the reading it had stays there
  as another reading). Persian, Arabic and Hindi; Japanese keeps its kana reading, Chinese its pinyin written in citation
  tones (the tone changes this line says are the Words line's spoken line). `wordgen.RULE_LINE_AS_A_BOOK` off: the line as a0.8.6 drew it. At
  assembly (`line_gaps` with `NO_LIST`) a word the line reads only by its letters still counts as a gap, so the
  analyzer reads it and the pack stores that. Packs already built keep what they stored (`PACK_RULES` not raised).
  What the line and the glosser beneath it ask again is kept, none of it changing an answer: the dictionary's
  look-ups (`wordgen.looked`, per dictionary file), a Persian word's hyphens (`glosssound._hyphens_kept`), and the
  analyzer's parse, asked once with its syntax for both the choices and the ezafe (`wordgen.RULE_ONE_ANALYSIS`).
  `wordgen.RULE_ASSEMBLY_ANALYZER` off: at assembly the glosser reads without this computer's analyzer.
- `units` is not needed: a unit the dictionary holds is read as itself by the line already; the line reads each
  word by itself and does not read units' spoken stems (منو, برات: units' and the line's mends are two). `variety`
  reads `code.variety` (ar.egy).

### G. The chunk's phrase and the cut (`core`)

A chunk's `en` is the part of the sentence's translation its units claim (`from: "span"`) where there is a
translation and that part agrees; else it is composed in the chunk's order from its units' chosen equivalents
(`from: "composed"`). `alone` (the chunk translated by itself) is not used: a chunk out of its sentence is
translated wrongly too often.

- **A unit over two chunks** (گردن … زد on both sides of a cut): the unit's meaning is said on the chunk of its first
  piece ("he/she beheaded …"), and each piece lying in another chunk is read there as its own word in its own form
  ("he/she struck."), its WordChoice marked `evidence.piece_of` with the unit's lemma: no chunk of a sentence is
  left with no `en`.

- **The writer's forms** (`glossphrase.features`, `verb`): every form name the units give reads into the
  feature bundle the templates say -- pluperfect (شده بود: had become, era diventato), the progressive after its
  colloquial mark (داره شروع می‌شه: is beginning, sta cominciando), Hindi's should, could, would have and having …,
  Japanese -te, let's, if, want to and the causative (make …), Turkish's optative (bakayım: let me look; gidelim:
  let's go) and its conditional (söylersem: if I say, "if" once after eğer). A name's pieces are split at commas
  and semicolons, never inside brackets; an Italian name is read back through its English, piece by piece where it
  has several (passato, riferito); a name that says nothing to the verb on purpose (coll., polite, a bracketed
  source particle, two persons at once) is `SILENT`; the endings the composition says itself are `NOT_A_FORM`.
  A test walks every name of `glossendings.NAMES`, the note tables, the persons with each form and the
  periphrastic past, and fails on a name the writer neither reads nor lists. Turkish's own copula on a noun or an
  adjective (küçüktü, doktordu, hastaymış, evdeyse) is "be" in its form with the word's modifiers after it: was
  very small, was a doctor, was apparently ill, if at home; in Italian a state's past is the imperfect (era).
  An Italian equivalent the pack gives conjugated (legge, gioca) is read back to its infinitive by the Italian
  dictionary's form table where it names one verb only.
- **Where a span ends** (`_span_en`, `_carries`): a small word of the translation just before or after the span
  goes with it where the chunk's own words carry it (an ending's key or name: -ken while, -A to, -DA in, -(y)I and
  او را him/her/it; a grammar word's meaning: که that/which/who) and no neighbouring chunk carries it too and no word
  claims it -- "I saw him", "When I saw him", "while Dadaruh was asleep". At most two words each side.
- **A part never loses a word** (`_compose_parts`, `_borrow`): the translation's small words alone never stand for a
  word that has a meaning (kuzu gibi: obediently, never "like"); a composed part whose content words a borrowed part
  already says is not said again (کرم‌خورده split by the units: "worm-eaten teeth", never "he has eaten … worm-eaten
  teeth"); a lone article beside a borrowed part that brings its own is dropped (never "this these"); a converb's
  subordinator is kept through a borrowing and a join (açarken: while opening the door) and goes before the
  converb's subject where the chunk is that clause (while Dadaruh was asleep). Inside a verb-final chunk with no
  subject the verb goes first, its object before the rest (filling grass into the feeders), a converb no second
  verb; a name the parse or its ending makes the object is never the subject (we saw Dadaruh crying).
- **A converb says its subordinator** (`_phrase`): -ken while …ing, -madan without …ing, -arak by …ing, -ince
  when …ing, gelir gelmez as soon as. Turkish o as a pronoun is he/she, in its case where its ending says one (onu
  him/her, ona to him/her) and after its verb; an object pronoun is never the verb's subject.
- **What units names, the writer says** (turn 9). The translation is read before units, and its names in Latin
  letters go to units as `names=` (`_latin_names`: its capitalised words, none a small word of the learner's language
  nor one it writes in small letters elsewhere; a sentence's first word only when dict/en.db has no adjective, adverb or small word of that spelling: "Poor guy…", "All right!" none; and for a source in Latin letters only the names the sentence writes itself, Hasan'ın: no "Poor" made of Zavallının), so دیروز تام آمد is Tom, not تا + م "until my"; a name of several
  words is spelt for the sound line word by word. A grammar word carrying units' ending keyed `grammar` says that
  name (`_grammar_name`: 的 of, 了 done, は (topic), 被 by (passive)), in Italian from the look-up's own table (的 di),
  never a dictionary's sense (的 "bright", 了 "to end"). The ی that makes a noun of an adjective (key `ness`) says
  smallness, yellowness, "being frightening" where English takes no -ness, "l'essere piccolo" in Italian; a pronoun
  with -lA (key `with`) is "with him/her", parsed or not.
- **A character's row is no word** (`_head_sound`, `_candidates`). The head's sound is the chosen entry's where it
  is a reading, else the first word entry's: never a `character` row's (ja.db holds "First grade kyōiku kanji" in
  its sound column: 車 kuruma, 君 kimi, 庭 niwa, 猫 neko), and a sound that describes a character is no sound. A
  character's senses are no candidates where the lemma has another entry (君 never "king"), nor a counter's, a
  suffix's or a prefix's where it has a word's (本 book, never "falcons").
- **A word of one character is its page** (a0.8.11, `_character_words`). The Chinese dictionary files 你, 三, 走, 會 under
  "character", so the rule above threw their meanings away, and what was left came from the English tables alone (你
  "thee", 三 "statues"). Where the language's row says `characters_are_words`, that page's senses are the word's, in this
  order: the one the grammar data says the word has (會 "can", on a page that begins with "union"), then one it only allows (讓 "let", then "by"), the one both
  dictionaries give, the page's own order, and last what is regional, literary or old. Which of the page's entries the
  line's cutter met first is no witness there. Read blind on fresh Chinese sentences, 120 a set,
  together with a0.8.11's other Chinese change, a simplified word's traditional pages: one translator, 121 passages changed, 84
  better, 12 worse, wrong notes 126 → 63; two translators, 122 changed, 83 better, 7 worse, wrong 103 → 51 (this set had been
  read once while the order was being made). Still wrong: a character whose first meaning is the rare one (次
  "second", 像 "image"), and 有 "many" where the translation says "many" for 很多.
- **The voc line and the verb group** (turn 9). A verb's form is named in the voc line only beside a verb's meaning
  (درود greeting, never "greeting (he, she, past)"); a compound verb no entry heads takes its words' sounds (گردن زدن
  gardan zadan). A modal reaches up to four words on to its verb where no other verb stands between (نمی‌تونن نقشه یا
  تابلو بخونن: they cannot read maps or …, never "does not can"); a participle units give as its own lemma before بود
  is the pluperfect (برخاسته بود: had stood up); a subject's own modifiers stay with it before the verb (خاله پتونیا
  می‌خواست: Aunt Petunia was wanting), and only those the parse hangs on it (Ben Hasan'ın yanına gideceğim: I will go
  to the side of Hasan, Hasan'ın being yanına's).
- **A second translator as a witness** (`TWO_TRANSLATORS`, `glosstranslate.others`): where the computer has another
  translator for the pair (quickmt besides NLLB: fa-en, tr-en, it-en and the other English pairs; none for fa-it), the
  sentence is translated by both. A chunk whose span the first translation refuses (it dropped or merged the word)
  takes it from the second; a span the second says with one or two more small words the chunk carries (him, with)
  takes those; a span both say alike is marked `agreed` in the evidence, and one from the second names it in
  `translator`. The sentence model's links belong to the first translation, so the second is read by the words'
  equivalents alone. Measured on the working 150: 6 to 7 more spans a pair, the readers' wrongs on the changed chunks
  4 to 0 (fa-en), 2 to 2 (tr-en, more right), for about 0.05 s a sentence.
- **The translation divided among the chunks at once** (`DIVIDE`, off until measured; lever L1). Instead of each
  chunk looking for its own span left to right, the sentence is decided as a whole: the translation is cut into
  pieces, each piece one chunk's or left over, every word in exactly one (`_divide`, a search over divisions; the
  pieces in any order against the chunks). What the search weighs: the words each chunk's units claim
  (`_sentence_claims`: the lexicon's equivalents, the sentence model's links where they are, and the word the chunk
  translated alone says too, the second witness); a word said again ("Ali came, and Ayşe came too") claimed in each
  place, so the chunk it completes takes it; a piece holds no word another chunk alone claims and at least one of
  its own; a small word nothing claims goes to the piece it belongs to (an article or possessive before its word, a
  verb's pronoun or auxiliary before the verb, a word the chunk's endings carry), else it is left over; a piece that
  says every content unit of its chunk is worth more. A chunk then takes its piece under the span's own rule
  (`_span_accept`: every content unit, its verb and its negation in it, no content word nothing explains unless the
  chunk alone agrees), else it is composed as before. The second translator's translation is divided the same way,
  read by the words' equivalents alone. With no translator there is nothing to divide and the switch stands aside; at
  dictionary level with a translator and no sentence model it divides by the equivalents alone; a sentence of more
  than ten chunks keeps the chunk-by-chunk span. Switched on, it takes the place of the chunk-by-chunk window and its
  edge rules (the leads before a span, `EDGE_WORDS`, the verb's pronoun, the `taken` words), which stay only for the
  switch off.
- **The learner's rules** (`_learner_rules`, after each word's own form and before any borrowing): what composes
  the phrase in the order the learner's language says it.
  - An ezafe's name keeps its "of", and the head an "of" follows takes "the" (the book of Parviz; the table of
    Slytherin), unless a possessive, an indefinite or a determiner already stands there.
  - A pronoun in an ezafe is the head's possessive (خانه‌ی من: my house).
  - A Turkish possessive compound (the owner, bare or genitive, then the owned with its own -(s)I) is said with the
    case first and the owner after: evin kapısına "to the door of the house"; a postposition-like owned word says
    the owner after it (üstüne: onto the animal). The owner is said inside the owned word's phrase, which no
    borrowing then takes apart.
  - A pronoun after a preposition, or marked as the object, in its object form (with us, between me, for them); a
    Persian خود with its possessive as the reflexive (خودت: yourself).
  - One possessive over a coordination: پدر و مادرش "his father and mother".
  - A word nothing reads (no meaning, and no name: not a name by the units, by the translation's spelling, or by a
    capital) is left out of `en`, and the chunk is weak; never printed in its letters as if it were English.
  - Inside a verb-final chunk, a time, frequency or question adverb that leads it stays before the verb (now must,
    why must); a name the translation spells counts as the subject the verb follows; an infinitive is said after
    the finite verb it completes (okumak istedim: I wanted to read).
  - In a source with no articles (`ARTICLELESS`), a bare subject, or an object marked as one (Turkish -I, Persian
    را), takes "the" (the doctor came; I opened
    the door), unless it is a name (a capital counts after the sentence's first word only), has its own possessive,
    indefinite or determiner, or is a word like "something" (`NO_ARTICLE`).
  - he/she, him/her, his/her as the translation says them where it says the one only, and then a possessive
    clitic's "his" too (`_third_person`; never on a span, which is the translation's own words).

  Borrowing never takes a verb's part as its person alone ("they" for خارج شدند), and a span that would start on a
  particle after the verb's subject ("they out of the school") is refused: a chunk with a verb keeps one.

- **The span**: each unit claims the translation's words its links show for its chosen equivalent (else the first
  place the translation names it, else an alternative its links show); a name claims the capitalised word that
  sounds like it. The span runs from the chunk's first claimed word to its last, with the article or possessive just
  before it and the chunk's grammar word's own word (در → "in") pulled in. A chunk with a verb takes the pronoun or auxiliary just before (never across a mark),
  and a span that starts at its verb says the verb's subject ("they learn"). It is KEPT ONLY WHERE every content
  word in it is claimed by this chunk, no word in it by another chunk, EVERY content unit of the chunk is in it, and
  it has at least half as many words as the composed phrase, and it says a negation where the chunk does
  (Non penso is never "think") and every verb of the chunk, the second witness or not ("Doktor geldi." is never
  "The doctor's"). Where a unit or a word of the span is not explained,
  the chunk translated alone (cached like the sentence) is a second witness: where it says the span's content words,
  every one and no other, and the lexicon agrees with half the chunk's content units at least, the span is kept.
- **Two witnesses** (`en.learned`): a content unit the lexicon gives no word of the translation for may claim the
  translation's word the sentence model links it to where the chunk translated alone says that word too (عصبانیت
  "angrily", sofa "couch"); never a capitalised word inside the sentence (a name: دین is not "Dean"), a grammar
  word, an auxiliary or a negation. Such a span is written but the chunk is weak. A word the translation and the chunk alone both give is used for that chunk's `en` (the chunk weak, `en.learned` naming the words) and is NEVER written into the lexicon, never shown by the vocabulary tools as an equivalent, never reused for another chunk from memory (the owner: "Keep it out").
- **A part** (`en.from: "part"`): where no span is kept, a word whose chosen equivalent the translation says, which
  it alone claims, takes the translation's own words for it (its tense, number, article: "the letters", "was
  opening"), with the auxiliaries or article just before; never where they drop what its endings said (his, was,
  not, the person). The borrowed words stand in the translation's order in the slots they hold; two that the
  translation says together, with only this chunk's grammar words between, are one part; a word a part already says
  is not said again; in a verb-final language the translation's order is taken only where every word was borrowed,
  and a borrowed word never takes a genitive "'s" its endings do not say. `part` only where a borrowed word changed
  the words.
- **A learner's Italian** is matched by every form its own dictionary lists (dire: disse, detto, dìssi with the
  stress marks off), so an Italian translation confirms the lexicon as an English one does; a word a source gives
  as a note ("unhamzated form of الآن") is never a meaning. An idiom whose entry's words the translation does not
  say claims the stretch the sentence model links its words to (at most four words).
- **Names** are matched to the translation's capitalised word by their sound, or by their letters where there is no
  sound (فلیتویک ~ Flitwick), and written as the translation spells them, in a composed phrase too.
  A bare machine translation is never written.

- **Verbs** (`lib/glossphrase.py`): the endings' names and keys read into one feature bundle (person, tense, aspect,
  mood, negative, ability, evidence), a verb group's auxiliary added (`combine`: Persian participle + بودن, Italian
  avere / essere + participle; essere + the participle of a verb whose own auxiliary is avere is a passive, "was
  dismissed", "has been written"), and the bundle said by template: past perfect "had gone", progressive "was opening",
  habitual "would say", ability "could not sleep", future "will do", negative "did not / do not", present perfect
  "has finished". The verb's forms come from the learner's language's own dictionary's form table (dialectal,
  nonstandard, archaic forms left out), the regular endings where it lists none. An auxiliary or a modal is taken
  into its verb (`glossunits.groups()`'s verb groups; where there are none, the auxiliary or modal and the verb just
  after it, and Persian's داشت … می‌کرد by its own rule) and never glossed as a word. A first or second person is
  written, a third where the parse shows no subject, and never when the sentence says its subject before the verb.
  Italian as a learner's language is conjugated from its own dictionary's forms by the same bundle (disse, apriva,
  sono andati, aveva detto, stanno bombardando, non potevo dormire), with no subject pronoun, since Italian says the
  person in the verb; another learner's language keeps the base form. "The" or "a" never stands before a possessive
  ("his friends").
- **Grammar words** from a closed list per language (`glossphrase.GRAMMAR`: را "(obj.)", در "in", senza "without",
  il "the", the indefinite ی nothing), never the dictionary's first short equivalent.
- **The part of speech alone** chooses only among the dictionary's first two senses.
- **Order inside a chunk** of a verb-final language (Persian, Turkish, Japanese, Hindi): the verbs at its end said
  after its subject and leading conjunction, where the parse says which word is the subject; never across chunks.
- **Nouns**: the plural's form (hands), the indefinite "a", the prefix endings in front.
- **Ezafe groups** (`glossunits.groups`, kind `ezafe`): an adjective qualifier goes before its head (big forest), a
  noun qualifier after it with "of".
- **An unknown word** (no equivalent) is written by its sound, capitalised, so a gap shows; a name or a word with no
  sound either, as it is written.
- The chunk's trailing mark is kept, in the Latin marks (، ؟ ؛ » to , ? ; ").
- `voc`: `\dw{lemma}{head_sound} meaning` per content unit, with `; \textit{-label} name` per ending; a grammar word
  gets none.
- `landable(glossed)` gives the JSON document `glossregion.book_apply` / `video_apply` take, the same as an LLM's.

### H. The models' door (`models`)

Files: `lib/glossmodel.py` (the seam above), `lib/glossmodelsent.py` + `lib/glossmodelsentworker.py` (the light
sentence model), `lib/glossmodelwrite.py` + `lib/glossmodelwriteworker.py` (the writing model and its questions),
`lib/glossmodelwriteget.py` (its install and earning), `lib/glossmodelearn.py` (the earning's questions and rules),
`lib/sentmodelpage.py` (the door). Everything they keep is in `glossmodel/` at the checkout's root: never synced,
kept by an update, left out of a release, a backup, a book and an export.

**What `installed(code)` answers.** It reads files only (a few ms):

```python
{"sentence": {"name": "multilingual MPNet", "kind": "light", "pin": "..."}     # or LaBSE's: {"kind": "labse", ...}
             | None,
 "writing": {"name": "Qwen3 0.6B", "size": "small" | "medium" | "large" | "own",
             "jobs": ["pick", "order", "smooth"],      # earned here; [] while nothing is
             "glosses": ["en"]}                        # the learner's languages whose phrases it may smooth
            | None}
```

`pick` and `order` are earned per language (`code`); `smooth` per learner's language, so `jobs` lists `smooth` when
it was earned for at least one and `glosses` says which. `smooth(code, gloss, ...)` answers only for an earned
`gloss`. I propose `installed(code, gloss=None)` (with a gloss, `jobs` is exact) for `glosslevels.earned`.

**Which sentence model.** `sentence(code)` gives the light model when it is installed and knows the language (a
variety by its base code), else LaBSE when it is installed (`near` through `score`, links at
`wordmodel.MODEL_LAYER`), else `None`. Both have `.kind`, `.pin`, `.score`, `.links`, `.near`, `.close`. The light
model: `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`, its own ONNX export at 8 bits (279 MB,
Apache-2.0), run by ONNX Runtime in the program speech to text already uses: no PyTorch, no graphics card. At
install one middle layer (5) is added to the graph as an output for the word links, the made file is checked
against a pinned size and SHA-256, and a page of a book is timed on the computer (the door says it). Links answer as
LaBSE's: mutual best pairs of word groups, `[[i, j, score]]` per item.

**The program it runs in** (`lib/llamaruntime.py`, a0.8.8): llama.cpp through llama-cpp-python, in an environment of its
own, `llm-scoring/runtime/`. That module alone says where it is, whether it is here (`here()`: its Python and pip's
finished record of a version in `VERSIONS`), installs it (`build`), removes it and starts it once to be sure. The writing
model and the transcript review (LM likelihood) both use it and neither owns it; the class both workers load a model
with is `lib/llamabackend.py`'s `Backend`. An install or "Try it" of a writing model installs the program first where it
is absent (`glossmodelwriteget._program`), as step 1 of the same job.

Two roads (`road()`), decided before anything is fetched. **Ready-made**: the files of `lib/llamapins.py` (name, address,
size, SHA-256, for Python 3.12), from llama-cpp-python's GitHub releases and PyPI, fetched by `lib/download.py` into
`llm-scoring/wheels/` (Stop keeps them) and installed by pip with `--no-index --no-deps --require-hashes`. 0.3.35 on Linux
x86-64 and arm64 and on Windows x64; 0.3.38 on Apple-chip Macs, whose 0.3.35 file is damaged as published. On 150 pick
questions (Persian into English, 539 options, Qwen3 0.6B, Linux x86-64, 2026-12-28) the two versions put the same option first
148 times and the whole list in the same order 144 times. Only the Linux x86-64 files were ever run. **From source**:
wherever `no_ready()` gives a reason (another kind of computer, no AVX2, FMA, F16C or BMI2, glibc before 2.17, macOS before
11, another Python, or a ready-made program that did not start here: `llm-scoring/ready-failed`), and always for the transcript
review's own install. `windows_lacks()` asks Windows for Microsoft's C++ runtime before the fetch.

A build from source is the computer's alone to
start (`glossmodel.build`, `lib/settingspage.py`). `glossmodel.installed` counts a writing model only with its program.

**The writing model.** Any GGUF file, in that program, on the processor only. It
generates nothing: each answer weighs the candidates after a prompt and returns one of them.

- `pick` / `order`: "<Language> sentence: … In this sentence, the <language> word “…” means, in <learner's
  language>: “" followed by each option's `equivalent`; the options by their whole log-probability (one weighing).
- `smooth(code, gloss, phrase, meanings)`: the candidates are the phrase itself, its reorderings (every order up to
  four words, neighbours swapped beyond) and the phrase with one of the learner's language's small words added or
  dropped (`glossmodelwrite.SMALL`: articles and prepositions that are never pronouns; none yet for fa, tr, ar, hi,
  zh, ja, so no smoothing there). The one with the highest log-probability after "A natural <language> phrase: “"
  is the answer. No candidate has a content word the phrase lacks, so the caller's check holds by construction;
  `glossmodel.same_meaning(phrase, smoothed, gloss)` is that check, offered to `core`: the same words once `SMALL`
  is set aside.
- Three sizes by name: small Qwen3 0.6B (639 MB, Apache-2.0), medium Qwen3 1.7B (1.42 GB, Apache-2.0), large
  Phi-4-mini (2.49 GB, MIT), each pinned by repository, revision, file, size and SHA-256; or a file of the person's
  own (`glossmodel.own`: from the computer only).

**The earning.** On install and on "Ask it again", per language, against one learner's language (English first):
40 pick questions from `glosslexicon.earning_items` where it has them, else from the corpus and the bilingual
dictionary (a corpus sentence whose human translation names the equivalents of exactly one of a word's senses; the
dictionaries' meanings are English, so only against English); `order` is judged on the same questions. 30 smoothing
questions per learner's language: a short sentence a person wrote, damaged once (two neighbours swapped, a small
word dropped or added), the original among the candidates. A job is earned when pick is right ≥ 55 % and ≥ the first
sense + 5 points; order puts the answer higher than the dictionary's own order by ≥ 0.05 (mean 1/place); smoothing
gives the sentence back ≥ 85 %. With fewer than 20 questions nothing is earned. The record is
`glossmodel/writing.json`; the reasons (how many right) stay there and never go on a page.

**What it costs**, on an i9-12900K with 8 threads: the light model ~6 s a page of 250 words; the writing model a
question 0.3–0.4 s (small), 0.6–0.8 s (medium), 1.0–1.7 s (large), so up to 1, 2 and 4 minutes a page if every word
with two or more meanings were asked. The chooser asks it only where nothing else decided.

**The line per pair** (`lib/glosspairs.json`, a0.8.7; read in one place, `glossing.line_for`). Which line a pair is
read by is data, a row per pair: `{"pair": "fa-en", "joint": true, "similar": true, "why": …, "measured": …}`.
`joint` runs the joint division (the translations divided among the chunks at once) wherever a translator of the pair
is installed on this computer. `translators` (absent = 2) is how many the row was measured with. With fewer the line
runs all the same, on one reading with nothing to check it; `line_for` says how many are `short`, and no page calls the
measure reached (*One translator*, below). English → Catalan carries `"translators": 1` (measured with NLLB alone: no
second translator has Catalan); every other joint row was measured with both, and its `why` says "needs both
translators for this pair". `similar` holds a chunk against each
translator's share with the sentence model (margin 0.02, `glossdistribute.SIMILAR_MARGIN`), only under `joint` and
only where the sentence model is installed. A pair not named keeps the old line. `glossing.JOINT` and
`glossing.SIMILAR_CHOICE` are only a test's or a tool's override (`None`: the file decides; `PARSEH_JOINT=1`,
`PARSEH_SIMILAR_CHOICE=1` turn them on for an arm). A later release changes one row.

**One translator** (a0.8.10; until then a pair fell back to the old line with one of its two). The joint line reads
with what is here: one translator divides its own translation, with nothing to check it against (`line_for`'s `short`, said as
such by the pages and noted as no quality measured). Measured on fresh public sentences, none of them read while it was
made (Tatoeba, Mizan, Global Voices, CoVoST, StoryWeaver; phrase cuts), with NLLB-200 alone, by an automatic count against the human
translation: the share of the human's content words the glosses say / the share of the glosses' content words that are
the human's. It ranks ways; it is no count of right and wrong glosses.

| pair | sentences, chunks | old line, one translator | joint line, one | joint line, two |
|---|---|---|---|---|
| fa → en | 180, 568 | 50.8 / 44.4 % | 59.1 / 56.9 % | 60.4 / 58.7 % |
| tr → en | 70, 214 | 69.2 / 61.0 % | 76.5 / 76.1 % | not measured |
| it → en | 70, 231 | 83.4 / 81.3 % | 89.2 / 89.0 % | not measured |

Judged blind by a reader (right / usable / **wrong**), on 297 chunks of 90 other fresh Persian sentences that no rule was
made on: the old line with one translator 141 / 80 / **76**, the joint line with one 208 / 52 / **37**, with two 232 / 42 / **23**. (On 194
chunks of the first set, before `_lost`, which was made on them: 54, 34 and 28 wrong.)

The definitions (*The definition*, below) do not move these counts (they touch 15 of the 568 Persian chunks); what they
change is the vocabulary line, and a word nothing else explains.

**The chooser between the two translators' shares** (`lib/glossmodelchoose.py`, a0.8.7; `glossing.CHOOSER`, off;
`PARSEH_CHOOSER=1` turns it on as well). Under JOINT, a chunk whose two shares differ (lowercase, spaces and stops
set aside; neither unexpressed) is put to the measured model as "A or B?", in both orders: the sentence, the chunk,
the two shares and the dictionary lines word by word (the bilingual entries, the own-language dictionary, the
corpus's equivalents; for English as the text, the units' meanings), Qwen3's chat with an empty think block, one
letter under the grammar `A | B`. Where the two orders give the same share it is the chunk's (`judge()` is given that
share alone); where they do not, lane A's stronger share stays. The doubt record says it in `share.chooser`
`{asked, agreed, pick, strength_pick}`. Only the measured model acts: Qwen3 8B, 4 bits (5.03 GB on disk, about
8.5 GB in memory), at `glossmodel/writing/Qwen3-8B-Q4_K_M.gguf` or named by `PARSEH_CHOOSE_MODEL` (a path or a
name). Any other model named, the three writing sizes included, does nothing: the strength's share stays and
nothing is written in the record. Parseh never fetches it. The answers are kept in
`lexicon/<key>-<gloss>.choose.db`, keyed by the model, the question's version and the question's whole text, so a
second run asks nothing. Measured on 736 development chunks of eleven pairs (no Persian): the strict wrong went from
129 to 84 (the ceiling, both shares wrong, is 45), with wrong falling in ten pairs and flat in de-en. About 25 s an
answer, so about 50 s a chunk the first time.

**A silent share** (`glossing.SILENT_SHARE`, a0.8.7, ships `"narrow"`; `PARSEH_SILENT_SHARE` sets it for a run) is a
share that names none of the chunk's content units, yet `judge()` lets it stand. Narrow refuses it in one case only:
the chunk is the whole sentence, its content words are one unit with a dictionary equivalent, and the sentence as
written folds to that unit's headword. The chunk then falls to the own dictionary's line, then to the composed line,
and the doubt record says `judgement.silent_refused`. Measured blind on 75 development pairs and recounted under the
headword condition: 15 better, 1 worse, 5 the same, wrong 17 → 4. The broad form (every silent share refused) failed on prose. What narrow does not cover: an entry's
item of several words that is no dictionary unit (پی افکندن, منعقد داشتن) still goes to the translators as a sentence,
and they answer with an invented one ("They'll find out."). A probe on 122 such items found neither the broad form
nor the item sent without its full stop plainly better, so nothing ships for it.

**The doubt of a pair kept on the old line** (`glossing._old_doubt`; the row's `doubt` in `lib/glosspairs.json`: ca-en,
en-ja, en-zh, en-it). No translator gives a strength there, so the record holds only what the line knows once it is
final: `old: {"refused", "unfound", "left", "thin"}`: the translation's words for the chunk did not pass the span's
rules; none were found for it; the words left out of the line because nothing here reads them; meanings chosen on
little evidence. It has no `joint`. Each kind named ranks the review; on the page only
a kind the row sets true, one seen on at most about a fifth of the chunks (84 chunks, 2026-12-27: `refused` 23 to 38 %, so
in the review only; `unfound` 6 to 19 %, but 38 % in en-zh; `left` never; `thin` 6 to 19 %, 38 % in en-zh, kept off so that
two kinds do not add up). The record keeps the choice (`page`), so a changed row acts on what is glossed after it. None is a
measured chance of being wrong, and no gloss moves. The sentence's translation is kept once, on its first chunk (`tl`).
A joint pair with no translator here still records nothing: its page says which part is missing.

**A verb phrase in its citation form** (`lib/glossverbphrase.py`). Where the whole sentence is a verb in its dictionary
form with its words (a dictionary's item: شکایت کردن, *parler dans sa barbe*; the row's `verb_phrase` in
`lib/languages.json` says where the verb stands and how the form ends), it is glossed as one verb phrase if

1. the phrase is itself a verb headword of the dictionary or of the pair's written file: its first meaning; else
2. two answers that name one of its words agree on the verb and on half of their content words or more. The answers are
   the line as it was made, the sentence's translations, and each translator asked once more with the phrase inside the
   language's carrier («برای {}», "for …"), one by one and only while no two agree; else
3. (glosses in English) the first such answer alone, or the line's own words. The chunk is then marked as doubtful; else
4. (glosses in English) where the caller says the text is a dictionary's item (`context["item"]`: the pages that gloss a
   dictionary, `lib/texts.py`) and the line says somebody did it: no line.

**Nobody is in the phrase** (`subjectless`). A translator makes a subject up for an item that has none, so for a gloss
language whose row says how to tell one (English: `subjects`, `possessives`, `persons`, `be`, `ahead`, `modals`, `light`,
`not`) every answer is read without it: "They fell in love." and "I'm going to fall in love." are "to fall in love",
"Close your eyes" is "to close one's eyes". What has no verb there ("It's a great way to …") or denies ("I'm not going to
…") is no answer. The verb's base comes from the English dictionary; where that is not installed, from the irregular
forms' table and the endings, a base only if a dictionary here names it ("to write").
For a gloss language whose row says nothing of it, two translators must agree, as before.

**Arabic, Japanese, Chinese**: their dictionary form is a finite one or has no mark of its own, so `verb_phrase` has
`"item": true`: read only where the caller says it is an item, and not where a word of `subject` (は, が, も) stands in it.

Read blind by two readers on 264 fresh items of dictionary text, 24 a language, one translator installed (a0.8.11): 169
lines changed. Where an invented "they" counts as wrong: 125 better, 3 worse, wrong 99 → 45; by the meaning alone: 117
better, 11 worse, wrong 57 → 44. They rose by one in one language for each reader
(Spanish 1 → 2; Catalan 4 → 5). Two translators, one reader: 172 passages changed, 133 better, 12 worse, wrong 89 → 44, and
in no language more. What is still wrong is the translator's word
("to prepare the urine" for *preparare l'ordito*), which one translator alone cannot show.
Two forms measured before, which also put the phrase together from its words' meanings, failed (the second: 13 better, 16
worse), so nothing is put together. `PARSEH_VERB_PHRASE=off` turns it off for a run. The record says
`spoke: "verbphrase"` and `verb_phrase: {"verb", "way", "by"}`, `way` being entry, translators, translator, translation
or none.

The mark ("no dictionary here has this verb phrase, and no two translations agree on it", the doubt's
`phrase: {"verb"}`) is on every line of 3 and 4, and on a phrase whose line stayed as it was made; also where the
division fell back. The review by an AI assistant reads it before every other doubt. A right gloss can be marked so. A pair
on the old line is not asked this, so this mark is never drawn there.

### I. The pages (`pages`)

The pages call the seam and nothing below it: `glossing.gloss_units`, `glossing.choose_at`, `glosslevels.installed`,
`glossland.region` / `land`.  Two modules of their own, `lib/glossjob.py` (the job) and `lib/glosspage.py` (the
vocabulary tools' answer), and one script, `lib/glosspage.js`, shared by the reader and the player.

**Parseh itself, as a job.**  Wherever an external LLM is chosen to write glosses -- the reader's and the player's
"gloss a stretch" sheet (fill, per field, re-gloss), adding a video, adding a book by hand -- the sheet has a second
way, *Parseh itself — on this computer*, which says in words what is installed (`glosslevels.installed`: the sentence
model by kind and name, "a light sentence model (multilingual MPNet)" or LaBSE; a writing model by name and size, with
the questions it earned for the language, or "not asked for Persian: it earned none of its questions here"), with
Settings' doors each named with what it has that is not installed here (Reading help, Linguistic analysis, Models),
and is offered even when only a dictionary is.  No promise of quality anywhere.

**How long, before it starts.**  A stretch picked, the sheet asks `…/__glossjob/estimate` (the start's body): the
server glosses the stretch's first sentences (up to three, eight seconds after the first, the first one taken as the
dictionaries' warm-up), writes nothing, and says "About 3 minutes for 42 sentences on this computer, with what is
installed".  The pace is seconds per word of the chunks to write, kept per language and per what is installed (a
writing model's size changes it tenfold), so the next estimate starts from the newest measure ("as the last stretch
went") and a job's bar from its own batches: "Glossing — 6 of 13 sentences · less than a minute left".  On the real
book with every level (a large writing model among them), 13 sentences were estimated "about a minute" (55 s) and
took 41 s.  The page asks the server, which
runs `lib/glossjob.py` as a task (`lib/tasks.py`, kind `gloss`): six sentences glossed, then landed by `glossland.land`
with the job's mode, so a Stop loses no finished sentence and every sentence lands whole or not at all.  Go on reads the
region again.  A sentence with a chunk Parseh could not finish (no `en`, say, where a compound was glossed on the
chunk before) is held back whole and listed, never landed with that chunk dropped, as glossregion would drop it alone.
A re-gloss glosses everything first (kept in a side file), lands once without confirm, stops on the
number glossregion says it would replace, and lands again with confirm on the page's "Replace N glosses".  What it
writes is not marked differently on the page.

| door | does |
|---|---|
| `POST <book>/reader/__glossjob/state`, `POST /youtube/api/glossjob/state` `{video}` | the newest job (task, progress, offer) and `whole: [first, last]`, the whole book's or video's range |
| `POST …/__glossjob/start`, `POST /youtube/api/glossjob/start` | `{first, last, mode}` or `{whole: true}` or `{after: N}` (what was added after chunk N); one job per book or video |
| `POST …/__glossjob/act`, `POST /youtube/api/glossjob/act` | `{task, do}`: `stop`, `go-on`, `confirm`, `close` |
| `POST …/__glossjob/estimate`, `POST /youtube/api/glossjob/estimate` | the start's body -> `{sentences, words, seconds, timed, basis, say}`; writes nothing; 409 while a job runs there |
| `GET /__glossjob/installed?lang&gloss&variety` | `glosslevels.installed` in words, `can`, and `device: true` in the app mode |

**The record.**  Each landing writes `glossing.json` beside `reading.json` / `annotations.json`, under the book's or
video's own lock: per chapter (a book) or caption (a video) which way and which level wrote it, and per chunk Parseh
wrote its evidence and words (the newest 400 chunks kept); the LLM's door writes the same record with `"by": "llm"`.
It is never shown, but for the computer that made it (`on`: `{id, name, at}`, true of the landing whose `at` it repeats; `docs/sync.md`, *Where a job runs*).  **It travels with sync**, with the book or the video, as `reading.json` does (`lib/syncunits.py`
does not list it in `_DERIVED_TOP`): another device shows the quiet mark on the glosses Parseh was not sure of, a later
review skips what was reviewed, and chapters added on another computer are glossed with the book's same names.

**The vocabulary tools.**  `lib/glosspage.choices(code, gloss, sentence, text, at)` finds the chunk in its sentence,
asks `glossing.choose_at` for each of its words, and gives each unit once: the written form (pieces side by side
joined by the sentence's own space, pieces apart by " … "; `unit.pieces` counts them), its sound and lemma, the chosen equivalent with its endings, the `how` line, the definition
with its explanation, up to six other equivalents, and a ready `voc` line (TeX `\dw{}{}` for a book, the plain text of
`texparse.voc_text` for a video).  A word for which the chooser has neither an equivalent nor a definition is left
out.  The doors are `POST <book>/reader/__choose` and `POST /youtube/api/choose` (`{text, sentence}`; the video's
language and gloss from `video.json`); they answer `{ok, choices, ms}`, and an empty list -- never an error -- when the
chooser fails.  A device in the app mode has no analyzer and no models to read a sentence with: `glosspage.ask` asks a
paired computer that accepts jobs (the direct call `jobs.choose`, docs/sync.md) and waits for it inside the page's
request, 30 s at most; with none, `choices` is empty and `why` says so in words.  The Vocabulary list, which offers a button, first asks
the door `{can: true}` (`glosspage.can`): a device never offers what it cannot get done.  A cloud or a sheet on a
device asks the same as its page opens, and where a computer can, `ParsehChoice.wait` says at once "Asking your computer…"
in a place kept at the top for the answer: what does not fit is behind "show the other …", and nothing under it moves
when the answer lands.  The pages ask AFTER the bare look-up is drawn and
add the block above it: the dictionary cloud of books and videos ("what Parseh chose in this sentence", a button "copy
the vocabulary line"), the chunk editors' sources column ("→ vocabulary" and "meaning →"), and the Vocabulary list
("what Parseh chose here", on a press, per word).  A word nothing chose (no meaning, or evidence `chose: none`; the
`how` line's words are not read) gets no block; a cloud draws
it only for a chunk nobody has written a vocabulary line for, whose gloss is otherwise the answer.  `choose_at`
caches by sentence: on the real Persian set the first word costs 0.6–1.6 s cold, the next ~0.03 s, which is why a
chunk is one request.  A unit over two chunks (گردن … زد over a cut) is the same unit from either chunk, shown
once with where its other piece is; its vocabulary line and "meaning →" are offered only on the chunk of its first
piece, where the job writes its meaning (a later piece is glossed in its own form, `piece_of`).

**The Words door.**  A word tapped in a Words sentence (`lib/words.js` `askChose`, after the pack's look-up is
drawn) asks `POST /words/api/chose` `{text, sentence, at, hidden, closed, card}`; `glosspage.for_word` answers the one
unit the word at `at` belongs to, with its absolute `pieces`, or `chose: null`: where nothing chose, where a piece
touches a span the card hides before the answer (`hidden`, `sv.marks`), where the unit is the word the card asks
(`closed`, or the card's key with a meaning the card's translations already give), and where the cloud's own entry
already gives that one meaning (`glosspage.said_already`, a0.8.11: an entry that lists several, endings to name or an
explanation keep the block; on a device the kept place says "<computer> chose the meaning below.").  Never a learned equivalent:
`choose_at`'s word equivalent carries none.  The same `ParsehChoice.block`, headed "What Parseh chose in this
sentence", first in the cloud.  In the app mode a paired computer reads it (the same `glosspage.ask`);
with none at hand the pack's stored gloss stays the answer.

**Closing a job.**  `glossjob.state` reads the newest job, closed ones included, and answers none when that one was
closed: an older job, finished and never closed, does not come back when a newer one is closed.

**A device.**  The app runs none of it: the job doors answer 409 there, and the vocabulary tools show the bare look-up
(`data-app` hides the Vocabulary list's button).  The add pages offer the LLM; the reader's and the player's reading-help
sheet offers "gloss on <the computer chosen>" (a0.8.8; `docs/sync.md`, *Where a job runs*) in place of "gloss with Parseh" where a computer of the person's can take the job
(the job sent through sync, `lib/syncjobs.py`), the LLM otherwise.  What a computer wrote shows on the device as any
gloss does.

**Writing a chunk's gloss (6.L).** `glossmodel.write(code, gloss, sentence, translation, chunk, units)` asks the
writing model for one chunk's gloss, in the GGUF file's own chat format (read from its `tokenizer.chat_template`:
ChatML, ChatML with Qwen3's empty think block, Phi, or plain text) with one worked example, under a llama.cpp GBNF
grammar that allows only words of the learner's language's letters, at most `3 × units + 2`, closed by a quote
mark. A gloss is kept only where `write_check` holds: each content word (a word not in the learner's language's
closed list) is a meaning of one of the chunk's units, a sense of their lemmas in the lexicon, or a word of the
sentence's translation, and there are at most one more content word than units. A gloss that fails is thrown away
and the composed gloss stays. `glossmodel.compose(code, gloss, sentence, translation, chunk, units, composed)` is
core's seam: the written gloss, or None to keep the composed one; `seconds_per_chunk(size)` what one chunk costs on
this computer at the size installed. The job is earned per computer, per source and learner's language, and per
size, with a translation ("write") and without ("write_alone"): 30 windows of 2–3 words from corpus pairs, judged by
the sentence model's nearness to the human translation's words for the window; earned where the written gloss is
kept ≥ 30 %, nearer than the composed one at least twice as often as farther, and the gain is ≥ 15 % of what is kept.
A pair whose question without the translation kept `WRITE_ALONE_BY` (5) or more of 30 than the one with it writes
without it even where one is there (the record's `ask`; Settings → Models says so in the pair's row): with the
translation, medium copied the source's words (de-en kept 13 against 27, fr-en 18 against 25; all 29 thrown were
the German or French words left as they were, none a right gloss the check refused). Large and the other 11 pairs
keep the question with the translation (the difference 3 or fewer).

A written gloss is KEPT (`lib/glossmodelkept.py`, `lexicon/<key>-<gloss>.write.db` beside the pair's `.mt.db` and
`.score.db`), so a page glossed again does not ask the model again or load it. The key holds everything that can
change the answer: the model file (its name, size and the hash of its first 64 KB, its chat format), the record's
date and the pair's entry (its `ask`), the whole request the program is sent (the question, its grammar, the most
tokens), the units and the check's version (`WRITE_CHECK_VERSION`). What the model wrote is kept with the check's
verdict, and the check judges it again each time it is read back, so a refused gloss is never served. No failure
and no empty answer is kept. The file is stamped with what every question of the pair is made of (the model, the
record, the switches, instructions and examples, the check's version): under another stamp it is emptied first. A
pair keeps at most `MOST` (50,000) rows; past that the least used tenth goes. `glossmodel.close_all()` lets the
files go, as `glosstranslate.close_all()` and `glossscore.close_all()` do.

Into English the question is the FAITHFUL one (`WRITE_FAITHFUL`): a unit's meanings as equals ("one of: other / any
more / else", the one the sentence means taken, not the first listed), every word of the part said and each verb in
the tense, person and voice its form names, and a worked example whose word's first meaning is not the one meant and
whose verb is in the past perfect. Against the earlier question (large, with the translation, two readers on the
glosses that changed): right 8 → 15.5 of 36 fa-en, 4 → 10 of 17 it-en, 6 → 6 of 23 tr-en; the check kept as many.
Naming the parts before and after in the question made the model take their words (fa-en right 11.5 → 6.5 of 32)
and was dropped. A gloss into another language keeps the earlier question until it is measured.

How a unit's meanings are listed is the writing model's own (`WRITE_MEANINGS`, its value on the model's record,
`"meanings"`, which the record takes from its size's pin when it is made; a record made before that field takes its
size's pin's; a model of the person's own lists four as equals). The large model lists a unit whose chosen meaning
core confirmed with that meaning alone and any other with up to four as equals (`"confirmed"`); the sentence about
several meanings, and the worked example's several meanings, stay only where some unit of the question has more than
one. The medium model lists four as equals (`None`). Against four as equals, on fa-en's 150 chunks, two readers,
blind: with the large model 10 glosses changed, better 5, worse 1, same 4; with the medium model 13 changed, better 2,
worse 7.5, same 3.5 (wrong 5 against 1.5). Both verdicts rest on few chunks, 10 and 13, and may turn on more. One
meaning for every unit (`1`) changed 19 with the large model and was better 7, worse 5; every meaning listed changed
40 and was worse 26; neither is a default. A value set in `glossmodelwrite.WRITE_MEANINGS` wins over the record's,
for measuring. The value in force is in the kept writings' stamp, so each model's kept writings stay its own.

**Into a learner's language other than English.** Two things kept English as the text from being earned and from
being written well. (a) The earning took a word's meanings in
the learner's language only from a Words pack of the pair; without one it now reads the compiled lexicon
(`glosslexicon.senses`), which holds them, while into English the dictionary serves as before. (b) The write question
had a worked example and its letters for English and Italian only; into Persian and Hindi the large model wrote the
English chunk back 5 and 7 times of 10. Each learner's language now has a worked example (`WRITE_EXAMPLE`) and its own
letters (`WRITE_LETTERS`; Persian's half space inside a word, `WRITE_INNER`), so the grammar allows no Latin letters
where they are not the language's own. The check reads a gloss's words as the language writes them. A half space and a vowel sign stay inside their word
(«خانه‌اش» is one word, «गया» is not «गय»). Into a language core's STOP has no list for, the grammar words of the
closed lists Parseh already holds (`glossunits.grammar_words`: `lib/lang/<key>.chunk.json`'s function words, the
look-up's grammar table, `docs/lang`'s never-gloss list) are no words of meaning. So «est allé chez lui» and «fue a
su casa» are kept for two units. Into English and Italian it is as before. Two readings wait for others' files, and
their tests are marked as expected to fail. Catalan and German: their lists hold no auxiliary and no possessive («va
anar a casa seva», «ist zu seinem Haus gegangen» are one word too many), so Catalan's worked example is in the
present. Chinese and Japanese: the check asks `glosstranslate.words` for their words, which reads a run of letters
as one word until the engine lane mends it.

**A join no dictionary lists (`WRITE_JOINED`, off).** Core marks the pieces of a join no dictionary lists with
`joined` (fa-en «دست کردم»: دست "hand" + کردن "to do", each chosen alone); `write_units` carries it, with the piece's
place, on those pieces only. With the switch on, the chunk's consecutive pieces of one join are named in the write
question as one unit, as the sentence writes it ("an expression no dictionary lists, its pieces hand + to do", the
last piece's form), so the model reads it in its sentence. A piece whose partner stands in another chunk is listed as
itself. The check, the grammar and the words allowed stay those of the pieces; with the switch off the question is
the same, byte for byte, as without the mark. Not measured yet.

**Verdicts earned by the makers, and a pair's own earning.** The install's earning asks only the pairs whose corpus,
dictionary and sentence model are on the computer at that moment. For every other pair, each size's pin carries the
write verdicts its model earned on the makers' computer (`glossmodelwrite.SIZES[size]["earned_write"]`, large and
medium; small has none under today's question; English as the text has none, it waits for a reading of real glosses).
They were earned on 2026-12-23 with 30 questions with the translator's translation and 30 without one per pair, from
chunks of sentences people translated drawn at random from at most 4,000 rows of the pair's corpus (Tatoeba and the
Reading help door's collections). The translations came from the translator Parseh chose there (quickmt or NLLB), and
the judge was multilingual MPNet (`PIN_WRITE_ON`). They are the makers' measure, not this computer's.
`glossmodel.write_entry(code, gloss)` gives, per job, the verdict earned here, else the pin's; a verdict earned here
always wins, and a job not asked here keeps the pin's (no translator here: "write" stays the pin's).
`glossmodel.write_from()` (and the door's status, `write_from`) says per pair and job which is in force: "here" or
"pin". A pair whose corpus or sentence model arrives after the model earns its own write verdicts in the background
(`glossmodelwriteget.poke`, called by the door's status, by a page asking for a pair not earned here, and at the end
of either sentence model's install). It runs one pair at a time as a task the person sees and can stop, and only once
no book has been glossed for a minute: no live gloss task and no glossing question to the model. It gives way between
two questions when a glossing starts. A Stop ends the background earning until the next install or "Ask again".
An earning that is stopped or gives way writes nothing, and one whose record changed meanwhile (another model or
install) writes nothing either. Otherwise only that pair's entry is added, with `earned_at`, and the record's other
verdicts and seconds stay as they were. A pair with nothing to ask (no meanings in the learner's language: no Words
pack and not English) is not tried and loads no model. `PARSEH_EARN_PAIRS=0` turns it off, for a tree that measures.

Measured on core's working samples (the chunks glossed as composed today: fa-en 70, fa-it 67, tr-en 51, it-en 51),
two low-effort readers, blind: the check keeps 70 % of small's glosses, 79 % of medium's, 93 % of large's (with a
translation). Read against the composed gloss, large with a translation is better on every pair (better 100 of 203,
composed 26.5, same 76.5; right 91.5 against 31.5); large without a translation is better too, by less (67.5 against
30 of 145); medium is better only on it-en and tr-en; small is worse than composed everywhere but it-en. Small is not
as good as large. Seconds a chunk, median, on a loaded computer (1-minute load 16–63, never quiet): small 3.5–4.8,
medium 8.9, large 4.5–5.8.

**Dividing a translation (6.M.2).** `glossmodel.divide(code, gloss, sentence, translation, chunks, meanings=None)`
asks the writing model, one question a sentence, to copy onto one line a chunk the words of the translation that
say it. The grammar, built for that sentence, allows only the translation's own words, each line one unbroken run
of them, and a line may be empty. In code a word given to two chunks goes to neither, and words given to none are
left over. A collision is resolved, not voided: a line that holds another whole keeps what is left of it where that is still
one run, two lines the same go to the chunk whose dictionary meanings name their words (else to neither), and each
line is read where it stands in the translation. It returns `{"pieces", "left", "words", "chunk_of"}` (word index →
chunk), and answers only where the job was EARNED on this computer for the source and learner's language: 20 of the
person's sentences cut into chunks of 1–3 words, judged on the words whose chunk two witnesses agree on (the
sentence model's link and the word's dictionary meanings); earned at ≥ 60 % of them given to their part and ≤ 20 % to
another; a pair within one question's worth of that line (it flipped between two installs at 20) is asked 20 more
and judged on 40, about 30 s more with small and 75 s with large for each such pair. Calibrated here: large 75 / 18 % (it-en), 62 / 19 % (tr-en), 47–49 / 27 % (Persian); small 74 / 10 % (it-en),
25–52 % right elsewhere. The question is in English;
the chunks' dictionary meanings go in it only where the learner's language is English (they helped fa-en and it-en
and hurt fa-it; a question in Italian divided no better). On chunks whose gloss is a span today, large gives exactly
the span's content words on 32 % (fa-en), 41 % (fa-it), 65 % (tr-en), 82 % (it-en) as shipped (before collisions
were resolved: 28, 33, 60, 77 %; an example with an empty line gave 35, 38, 60, 79 % and was dropped). On
chunks composed today its piece is not better than the composed gloss on any pair, and an empty line is wrong more
often than right: divide is a witness for core's division beside the links, never a gloss alone. Seconds a sentence,
median, loaded: small 2.7, medium 3.3, large 3.9.

**The translation rewritten literally (6.M.1b).** `glossmodel.literal(code, gloss, sentence, translations, chunks,
allowed)` asks for the translation rewritten one line a chunk, in the source's order, each line under a grammar of
the translations' words, that chunk's `allowed` equivalents and the learner's language's small words, no longer than
twice the chunk's words and two. The rewriting is kept whole or thrown away whole: lane sound's `glossscore.keeps`
where it is installed, otherwise the sentence model's nearness to a translation ≥ 0.96. It is OFF
(`LITERAL_ON`): on the same 222 chunks composed today, two readers, no size's rewriting was better than the composed
gloss (large: better 55.5, composed 94.5, same 72) but large's on it-en (22.5 against 15), where divide's piece was as
often right for less time; the meaning check kept 26, 55 and 43 of the 222 (small, medium, large), and as many of
those were wrong as right. Seconds a sentence, median, loaded: small 3.3, medium 3.9, large 4.5.

A write question has 120 seconds (`glossmodelwrite.CALL_SECONDS`). On a loaded computer a question can take longer,
and the gloss used to be lost before any check, silently. Now a question lost to time or to a stopped worker is asked
once more on a fresh worker, and a measuring run may lengthen the deadline with `PARSEH_WRITE_SECONDS` (the product
keeps 120). `glossmodel.write_report()` gives a run's line: `WRITE asked N, kept K, thrown T, none Z, cached C,
retried R; thrown by the check: {reason: n}; none by cause: {cause: n}` (`write_tally()` the same as a dict,
`write_tally_reset()` to start counting). An earning is not bent by time: a question lost there stops the pair's
earning, and no verdict is written.

Two more readings of a written gloss, both off until measured. `WRITE_SAYS`: a gloss with fewer words of meaning
than its chunk has content units dropped a unit, and is refused, or asked once more naming the units it did not say.
`WRITE_NEIGHBOUR`: a word of meaning whose only source is the translation is allowed only where that translation
word is linked to a word of this chunk, never where it is linked to another chunk's words only. It is refused, or
the word is dropped. The caller gives the links (`glossmodel.write(..., links={"here": [...], "elsewhere":
[...]})`, spans of the translation's words); the earning makes them with the sentence model. A name the chunk
writes is a source of the check as itself ("Boston ile Tom"), but not from a language that capitalizes every noun.

## Glossing by Parseh in Settings (a0.8.7)

Settings → Reading help opens on **Glossing by Parseh**, one card per pair the person reads: the languages on the shelf
(books and videos) and the Texts shelf's pairs. `lib/glossladder.py` answers a card, `GET
/settings/api/glossing?pairs=fa-en,ar.egy-en` serves it, and `lib/glossladder.js` draws it on the computer's page
(`lib/lookuppage.py`) and the device's (`lib/appsettings.js`).

- **The ladder**, in `STEPS` order: dictionaries, word analyzer, translated sentences, translator, sentence model,
  writing model. Each step says what it adds, its size where it is known without asking anybody
  (`lookuppage.known_plan`), and either "installed" or an Install button that posts to the part's own door. "Its row"
  links to the part's row: Reading help's card or anchor, Linguistic analysis, or Models.
- **A second sentence model.** A pair marked `"similar"` in `lib/glosspairs.json` is also read with LaBSE
  (`glosstranslate.similar`), which the light model does not replace. Its card has LaBSE as a step of its own, and
  `glossquality.needs` calls the pair `complete` only with it. Where the computer cannot run it, the card says why.
- **Install what this pair needs** installs what `glossquality.needs` says is missing and needs no choice (dictionary,
  sentences, translators, sentence models), one after another, the dictionary first. The total is said first, with "Install them"
  and "Not now". The analyzers are chosen on their own page.
- **The writing model's step has a button of its own** (a0.8.8, `glossladder._writing`). It names the model's file and the
  program it runs in, which are here, their sizes and what one press does; it draws the install's progress, Stop, and a
  failure in words. The button takes the small size. "Install what this pair needs" leaves the writing model out: no
  pair's default row in `lib/glossquality.json` was measured with it, and it makes glossing slower.
- **The time a page takes** (250 words) is from glossjob's pace. The pace is measured by an estimate or a job, and is
  now kept per computer and per set of parts in `config/glosspace.json` (`parseh-glosspace`, never synced). A pair
  never measured with what is installed now says so instead of guessing.
- **What was measured** (`lib/glossquality.json`, above) and the sheets' default way are said under it.
- **On another device** nothing is installed for glossing. In app mode the card lists each paired computer that
  glosses the pair, with the steps it has (`syncjobs.who_can`). In a device's browser it shows the computer's ladder
  without buttons.
- **The online dictionaries' switch** (the Dictionary door's, `lib/onlinedict.py`) is a row under the cards. It reads
  `GET /dictionary/api/online` and writes `POST /dictionary/api/online-switch`, and is drawn only where that route
  answers.

## The list of names and its page (a0.8.7)

Each book and each video keeps its own list of names (the owner, 2026-12-24: "a book should keep a own list of names
and reuse it across that book"). Texts keep none: a text is no gloss job's surface.

- **Where it lives.** In the book's or the video's `glossing.json`, key `names`: `{"v": the names pass's version,
  "names": [as the text writes them], "book_names": {name: spelling}, "by_hand": {name: the person's spelling},
  "added": [names the person typed], "not_names": [words the person took off]}`. `lib/glossjob.py` grows it at each
  job (`book_names_kept`) and keeps it with the job's first landing (`_keep_names`). A list made by another version of
  the pass is made again, but what the person did (`by_hand`, `added`, `not_names`) is kept whatever the version
  (`_names_current`).
- **What a job hands the engine.** `context["names"]` is the list less `not_names` (a word found again by the pass is
  never put back) plus `added`; `context["book_names"]` the spellings, the person's winning; `context["not_names"]`
  the words taken off, for the engine to never take as names by another path (the parse, a capital, the
  translation). Until `lib/glossing.py` reads `not_names`, only the list handed in leaves them out. With every name
  taken off, the list handed in is empty, and the engine makes its own list as it does with none.
- **The page.** `/names/book/<path under /books/>/` and `/names/video/<id>/` (`lib/namespage.py`, `lib/names.js`,
  `lib/names.css`; the edits in `lib/booknames.py`). The doors are `GET /names/api/list`, and `POST /names/api/change`
  with `{book | video, do: add | off | back | spell, name, shown?}`. Where a name was first met is not stored: it is
  read from the text, the first passage holding the word as a whole word (vowel marks and case set aside), linked as
  `<reader>/#parseh-chunk-<n>` or `<player>#t=<s>`. It is reached from `lib/names-reader.js`, which `lib/parseh.js`
  loads into every reader and player: «names» beside «gloss a stretch» on a computer, and a row of the ⚙'s first
  theme, registered by `lib/parseh.js` before any gear mounts (`window.ParsehGearGroups`, `takes`: added later it would remount the gear).
- **What an edit does.** It changes the next glossing and writes no gloss. The page says how many glossed passages
  hold the word. **Gloss those passages again** (`POST /names/api/again`: without `start` the time from
  `glossjob.estimate`, with it the job) is `glossjob.start(..., "regloss", only=[the passages' keys])`. That job
  re-glosses those passages alone and asks **Replace N glosses** before it writes. A device glosses nothing: there
  the page points to the reader's **gloss a stretch**.
- **Sync.** `glossing.json` is one of the book's or the video's files. An edit is a change of that unit on this side:
  it reaches the other installs, and their older list does not bring a removed name back
  (`tests/smart/two/booknames.py`). The app edits its own copy, offline too, and sync carries it. **Changed on both
  sides while apart** (the list on one, the list or any gloss on the other: a gloss landing rewrites `glossing.json`
  too), sync decides for the whole book, never name by name (docs/sync.md, the rule "choice"). The newer change wins on
  both, so a name taken off on one side can be back. The replaced copy is kept for a day on the side that lost, with
  one line under Settings → Devices → **Settled by sync**. Putting that version back there brings that side's list
  back, its removals with it, and they go to the other side. It puts back that side's whole copy of the book,
  its glosses with its list.

## The review by an AI assistant (a0.8.7)

The owner's answer to the gap between the new line and a large LLM: an outside agent reads Parseh's own glosses, as
many as the person chooses, in a folder Parseh prepares, and corrects them. Parseh never launches it. One mechanism for
a book, a video, a short text, a dictionary entry and, since a0.8.11, a practice deck's least sure meanings (surface
`deck`, two levels of its own: docs/words.md "A meaning corrected") (`lib/glossreview.py`, the page script `lib/glossreview.js`, the
skill `parseh-review` in `lib/skills.py`).

- **It is offered wherever Parseh glossed** (a0.8.8), doubted or not: the button is never simply absent. Until a0.8.7
  the Dictionary page drew it only where a chunk was doubtful. A dictionary's entry has it on its own page, not on the
  cards of a search.
- **The level** (a0.8.8, `LEVELS`) is chosen in the dialog before the folder is made. Each level is a line with the
  passages it would send and about how many tokens the assistant reads and writes (`offer`, `tokens`); the lowest that finds something is ticked, one that finds
  nothing says so, and the line names the next.

  | level | shown as | what is sent | what the assistant is asked |
  |---|---|---|---|
  | `doubted` | Only what Parseh doubted | the chunks the page marks with dots: glossdoubt's reasons, the fifth drawn over the whole text even for a part | correct what is WRONG, keep the rest |
  | `odd` | Also what looks odd | those, and every chunk with a smaller sign (below) | correct what is WRONG, improve what is only USABLE |
  | `all` | Everything | every chunk Parseh glossed, in the order of the text | read each, and make it right |

  RIGHT, USABLE and WRONG are defined in the skill, with examples in more than one pair.
- **The smaller signs** of `odd`. Four are read from the stored doubt: the two translators disagree
  (`share.translators == "disagree"`, the chooser's `agreed: false`, or two different `share.cands`), a unit cut across
  chunks (`links`), the line from the dictionary alone (`spoke: own`), a meaning from the written entries
  (`written_sense`). The others are read from what the engine kept of the chunk whether or not a doubt was recorded
  (`signs`): the line put together from its words, a fallback, little evidence, a guess, words left between two chunks.
  So a text glossed from the dictionaries alone, which records no doubt, still has an `odd` level. A text or an entry
  glossed before a0.8.8 lacks two of them (`signless`): the dialog says so beside the count.
- **A sign on most of a text separates nothing in it.** Which one that is depends on how the text was glossed, so it is
  counted in each text (`_common`): a smaller sign on more than half of its glosses (`SIGN_MOST`; from `SIGN_LEAST`, ten,
  on) brings none in by itself and weighs nothing in the ranking. The gloss is left to `all`; where another sign brings
  it in, the common one is still said. Reviewed glosses are counted too (a changed one's signs stay in its mark), so a
  review brings no sign back. Measured 2026-12-28 on seven short texts written for it, share of the glosses with
  each sign (none of these is a rate of errors):

  | sign | de-en | ca-en | ja-en | zh-en | tr-en | en-ca | fa-en |
  |---|---|---|---|---|---|---|---|
  | translators | none | none | none | none | two | one | two |
  | glosses | 29 | 11 | 37 | 32 | 20 | 28 | 36 |
  | put together word by word | 41 % | 54 % | 72 % | 59 % | 0 | 3 % | 0 |
  | the translations differ | 0 | 0 | 0 | 0 | 60 % | 0 | 58 % |
  | little evidence | 10 % | 27 % | 48 % | 31 % | 25 % | 25 % | 16 % |
  | cut across chunks | 0 | 0 | 0 | 0 | 0 | 35 % | 0 |
  | only guessed | 0 | 0 | 0 | 0 | 0 | 0 | 5 % |
  | a word left out or said twice | 0 | 0 | 0 | 0 | 0 | 0 | 5 % |
  | sent at `doubted` / `odd` / `all` | 0/14/29 | 0/3/11 | 0/18/37 | 0/10/32 | 6/9/20 | 12/20/28 | 8/13/36 |

  The Catalan text also had "the translation's words did not fit it" on 54 %, unmarked for that pair. The line from the
  dictionary alone, the written entries and "could not be divided" fired in none of the seven.
- **What is never offered**: a gloss a person or an assistant wrote or edited (`_own`), one a review changed, one whose
  record no longer belongs to it, one glossed before records were kept. The dialog says each number, so that they add up
  to the glosses here (`offer`).
- **Parseh's line not kept** (`_lineless`). Until a0.8.8 the record of a book's or a video's chunk kept Parseh's line only
  beside a doubt. Without it nobody can tell a gloss a person edited, so these are left out of every level, their number
  is said, and a tick includes them (`older`): the person says they changed none by hand.
- **The budget** of `doubted` and `odd`: all of them (the default), a share of the glossed chunks, or a count, ranked by
  `WEIGHT` and then the weakest share. `all` has none: a part is how it is made smaller, and above `LARGE` tokens the
  dialog proposes one. A folder holds at most `COUNT_MOST` passages, which is said beside the level's whole number;
  once its answers are taken in, the same level is ticked and offers the rest.
- **The stored doubt keeps the review's evidence** (additive, dv stays 1): `share.cands` {translator: {text,
  strength}}, each translator's share of the chunk, on a chunk with a doubt only, and `tl` {translator: the
  sentence's translation}, once per sentence, on its first chunk; Parseh's own line (`en`) is kept with every record,
  doubt or none, since a review of everything holds a chunk to it (the real Persian run: +9.8 % on the stored
  glossing; Arabic +5.6 %). A record
  written before says `"shares": "not recorded"` in the folder. A text's sentence uses its own `translation`.
- **The folder**, `review/<surface>-<name>-<hash>/folder/` (`glossreview.STORE`, a harness points it at its tree):
  `REVIEW.md` (the request header `Parseh request · parseh-review · … · level: <its name>`, the level and what it asks
  in full, the pair, the names list with the spellings
  kept), `chunks.jsonl` (per chunk: `id`, `fa`, `s` the sentence with the chunk in ⟦⟧, `now`, `before`/`after` the
  neighbours, `why`, `tl`, `shares`, `took`, `dict` the dictionary lines, `quoted`, `units`), `answers.jsonl`
  (empty) and `skill/SKILL.md`. The page shows the request line (`… · folder: <path>`) with its own *Copy the
  request*, beside *Open the folder*; *Remove this review folder* deletes it. `review/` is kept by an update, never
  synced, exported or shipped. What Parseh asked is kept beside it in `state.json`, outside the folder, with every
  change made.
- **Nothing is said twice in a folder** (a0.8.8, `_line`): a neighbour that is a passage itself is its id in
  `before`/`after`; `why` holds the reasons' names, and `REVIEW.md` says each in words once; an own-language definition
  stands where its word is met first, `at r4` after. A word's senses are short and stand each time. On 58 passages of a
  Persian text (2026-12-28) one reader read the folder made so and one the folder as before: 22 of Parseh's glosses were
  WRONG; after the reviews 0 were, and 1 with the folder as before; usable 10 and 8.
- **The language's own dictionary is left out where the pair's dictionary has senses** (a0.8.8, `_dict_lines`), an entry
  of one marked `"derive": false` too; a word with no sense keeps its definition. It was half of a folder's bytes. The test
  behind it, 2026-12-28: 164 passages, every one of three texts written for it (Persian and German as texts, Japanese as a
  book), each folder made twice, with the definitions and without, before any result was seen. One reader a folder (Claude
  Opus 5.6, low effort), at `all`. One judge a language, the same model, saw each passage's distinct glosses (Parseh's and
  the readers') in a random order, not told whose each was, and said right, usable or wrong of each and ranked them.

  | | passages | definitions | changed | better | same | WORSE | usable after | Parseh's WRONG | stayed WRONG |
  |---|---|---|---|---|---|---|---|---|---|
  | Persian | 58 | with | 44 | 39 | 5 | 0 | 10 | 22 | 0 |
  | | | without | 45 | 41 | 4 | 0 | 6 | 22 | 1 |
  | German | 46 | with | 33 | 31 | 2 | 0 | 3 | 23 | 0 |
  | | | without | 32 | 31 | 1 | 0 | 2 | 23 | 0 |
  | Japanese | 60 | with | 41 | 41 | 0 | 0 | 3 | 30 | 0 |
  | | | without | 42 | 41 | 1 | 0 | 1 | 30 | 1 |

  Reader against reader, without was ranked better on 19 passages, with on 8, neither on 137. One run each, so a small
  difference is not told from chance; Chinese, whose own dictionary is given whole, was not in it. The passages' bytes fell
  by 35 % (Persian), 54 % (German) and 46 % (Japanese).
  The two that stayed WRONG: به این در ("at this door", of an idiom cut across chunks) became "one way", and しなかったが ("did not,
  but") became "tried, but". Neither missed a definition. The first had only pointers to where its words stood, in both
  folders: the senses now stand in every passage, 3 % more bytes. The second had its negation in both (`(not, past)` in
  `voc`), and the reader gave it to the neighbour: the skill now says that a chunk's negation, tense and own word stay in
  its gloss. One more reader on each new
  folder answered "at this door" and "did not, but"; the other passages of those two runs were not judged.
- **A dictionary marked `"derive": false`** (owndict.whole_only) goes into `quoted` whole, with its credit, or not
  at all; nothing of it is cut into a `dict` line. Met again, `quoted` names the passage that has it (`at`).
- **The answer**: one JSON object a line, `{"id", "fa", "en"?, "tr"?, "voc"?, "kana"?, "class", "why"}` or `{"id",
  "keep": true}`. Held to what was asked: the id, the chunk's words, its gloss as it was when the folder was made (an
  edit meanwhile wins), each field one line of at most 400 characters, a meaning never emptied.
- **The way back** is the parseh-gloss answer's door: `glossregion.book_apply` / `video_apply` on the chunk's one
  sentence or caption, a re-gloss confirmed, every other chunk given as it stands, so only the fields the answer
  changed land, through texwrite's or annwrite's checks; then `glossjob.record_llm` as for any LLM answer. A text's
  sentence record is written with `by: llm` after check_annotations' check. Every chunk answered gets
  `glossing.reviewed(…, "an AI assistant", "changed" | "kept")` (a text: its chunk's `reviewed`).
- **An older skill and a newer folder, and the reverse.** The folder carries its own skill, and `REVIEW.md` says in full
  what its level asks. A `parseh-review` installed before a0.8.8 finds that its number differs from the folder's, says
  so and goes on: at worst it corrects only what is wrong. A new skill on a folder made before finds no level in it and
  works as at `doubted`.
- **The mark keeps the level** (`reviewed.level`, a0.8.8; a mark without one is `doubted`). A chunk found right at a level
  is offered again only at a higher one; a chunk a review changed is never offered again, unless the change is taken
  back.
  The weakest fifth is drawn over the reviewed chunks too (`glossdoubt.drawn`; a changed one's strength stays in its
  mark): drawn over the rest alone, each review made the next weakest ones doubted, and the first level never ended.
- **The reviewed mark holds**: `glossjob._land` gives a reviewed chunk back its fields as they stand
  (`glossreview.held`), so a re-gloss by the engine never overwrites it; a person's own edit or explicit re-gloss
  wins, because the record then no longer belongs to the chunk (`glossdoubt.belongs`) and the mark is gone; *Gloss again* on a text leaves a sentence
  with a reviewed chunk whole (`texts._wanted`, `texts.better`).
- **Take back**: a change is written back as it was and its record restored (its doubt is marked again), refused
  when the gloss was edited since.
- **The doors**: `<reader>/__review/<what>`, `/youtube/api/review/<what>` `{video}`, `/texts/api/review/<what>`
  `{folder, id}`, with `what` = `state` (`share` or `count`, `level`, `older`: `levels`, each with its passages and about how many tokens), `prepare`
  (`level`, `older`),
  `open`, `take`, `remove`, `back` `{n}`. A device, the app or another device's browser let in on
  this computer, has `state`, `prepare` and `take` alone (`serve.py` `REVIEW_FROM_A_DEVICE`), and its `prepare` never
  replaces answers not taken in; for a browser, `state` names the computer the folder is on (`on`), and by it the dialog
  draws no *Open the folder*, *Take back* or *Remove*.
- **On a device, in the app** (the owner, 2026-12-27; `serve.py` `_review_sent`, tests `tests/smart/fn/glosses-reviewed.py` and
  `tests/smart/two/glossreview.py`): each level's passages are counted on the device, from the records sync brought.
  *Prepare the review on <computer>* sends the job `review` (`docs/sync.md`, `do`: `prepare`) to a paired computer that
  accepts jobs; the dialog follows it and then shows the folder there and the request to send. The level travels in the job. A computer still at a0.8.7 knows the first level alone
  (its capability `reviews` is `true`, not 2): the dialog says so and sends it no other. *Take the answers in
  on <computer>* sends the same job with `do`: `take`; the computer's own page can take them in too. The corrected
  glosses come back as a glossing's do. *Take back* stays on the computer. **Which entry**: the one the
  device showed (`glossreview.sent_entry`). An entry's id is a row of one dictionary file, and a rebuilt file numbers
  its rows anew, so an entry's review is filed on every install by its content: `review/entry-<word>-<hash>`, from its
  dictionary, headword and sentences (`_entry_name`). After a rebuild it stays with its word, and the job's review and
  the computer's own page of the same entry are one. The job's sentences are kept in the review's `state.json` (`lent`).
  A folder filed otherwise (a0.8.7's, by the row, or from before one line of the entry changed) is read where it is when
  every sentence it asked about is this entry's; else it is left alone and shown nowhere.
  The job brings a text's and an entry's glosses too (`records`, a0.8.8): the computer keeps each, as it is on
  the device, only for a sentence it has no chunks for (`texts.keep_missing`), so nothing needs syncing first.
- **Tokens**: the skill and REVIEW.md once, then each line, from UTF-8 bytes at `BYTES_PER_TOKEN`; a long level's from a
  sample of its lines (`SAMPLE`). It is what the assistant reads of the folder, not what its own program adds.
- **Not in a0.8.7**: the surprise of a local model over the glosses as a second signal, any launch of an agent.
