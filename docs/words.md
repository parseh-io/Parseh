# Words: the design as built (a0.8.0)

*The owner's specification is of 2 December 2026. This page is the
developer's contract that the modules below are built against: what each file holds, what each function
takes and gives, and the numbers that were measured before anything was written. Where it and the
specification disagree, the specification wins and this page is corrected.*

## What was measured first (step 1 of the order)

Counted on 3 December 2026 over the owner's built corpora (Tatoeba, as `lib/getcorpus.py` builds them).
A sentence is *usable* for a word when it has 6 to 15 words and no word of it is in a rarer band than
that word (the level of a sentence is the level of its rarest word). Bands are ranks by `df`, most
common first: 1–500, 501–1500, 1501–3000, 3001–6000, 6001–12000, 12001 and above.

| Pair | Pairs | Band 1 | Band 2 | Band 3 | Band 4 | Band 5 | Band 6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Italian–English | 721,766 | 499 | 999 | 1,491 | 2,911 | 4,839 | 6,061 |
| Japanese–English | 280,448 | 461 | 974 | 1,476 | 2,908 | 5,450 | 8,932 |
| Persian–English | 8,464 | 159 | 156 | 71 | 0 | 0 | — |

(words of the band with at least three usable sentences)

Taking "the word is the rarest" by exact rank instead of by band leaves band 1 almost empty (Persian 11
words, Italian 426), because a common word is almost never the rarest word of its sentence; the rule is
therefore by band. Persian with 4-word sentences allowed doubles its counts (237, 338, 171), so a word with
fewer than three 6–15-word sentences may take 4- and 5-word ones, scored lower.

Decided from it:

- `BAND_EDGES = (500, 1500, 3000, 6000, 12000)`; everything rarer than 12000 is level 6.
- A band *exists* (is shown as a level) when at least `BAND_MIN_WORDS = 50` of its words have three
  usable sentences. Italian and Japanese have six levels, Persian three — as the specification guessed.
- Pivoting is built only for a pair with fewer than `PIVOT_BELOW = 50000` direct pairs: Persian needs it,
  Italian does not.

**Measured again for the a0.8.0 review (lane N, 3 December 2026)**, on copies of the owner's format-1
corpora and dictionaries, words with three sentences per level, Persian / Italian / Japanese–English:

| Pack | fa L1–L3 | it L1–L6 | ja L1–L6 | sentences fa / it / ja |
| --- | --- | --- | --- | --- |
| before the review | 333 · 440 · 184 | 490 · 1037 · 1557 · 3065 · 4836 · 466 | 460 · 983 · 1488 · 2966 · 5511 · 3232 | 7095 / 70635 / 102990 |
| only 6–15 words (the specification) | 254 · 227 · 74 | 487 · 1029 · 1546 · 2791 · 3150 · 184 | 459 · 983 · 1487 · 2936 · 5050 · 2439 | 5562 / 63253 / 99269 |
| a sentence only for its single rarest word | 148 · 221 · 23 | 478 · 1029 · 1551 · 3022 · 4644 · 371 | 409 · 975 · 1486 · 2943 · 5317 · 2267 | 4407 / 67379 / 93380 |
| all three rules as filters | 50 · 71 · 9 | 473 · 1029 · 1544 · 2665 · 2276 · 86 | 390 · 974 · 1485 · 2904 · 4693 · 1537 | 3049 / 54885 / 88488 |
| **as built: near-duplicates by NEAR_DUP, the rarest preferred** | 332 · 431 · 178 | 490 · 1037 · 1558 · 3057 · 4348 · 347 | 460 · 983 · 1487 · 2965 · 5496 · 3173 | 7035 / 65413 / 102209 |

(The single-rule rows were built with the multi-word rule unchanged, so their baseline is a few words lower.)
As filters the two rules took Persian from three levels to two (level 1 at exactly `BAND_MIN_WORDS`) and
broke the fixtures of word alignment and the trust rules, so they are a preference and a fallback:
the sentence whose rarest word it is comes first (the taught word is the sentence's rarest in 96.0% of
Italian's direct sentences, 94.0 before; Japanese 91.0, 86.5 before; Persian 69.1, 68.9 before: its
words have few enough sentences that all are kept), and 4–5 words only while a word has fewer than three
of 6–15. **The owner decides whether the specification's letter is worth those levels.** Near-duplicates
dropped 5,200 of Italian's sentences (two that differed by one word).

Also verified on 3 December 2026: Tatoeba's `<iso>_sentences_detailed.tsv.bz2` carries `id, lang, text,
username, added, modified` (username may be `\N`); ARASAAC's `/v1/pictograms/<locale>/<id>` and
`/all/<locale>` carry `categories` and `tags`; wiktextract's senses carry `topics` and `examples`
(`{"text", "english" | "translation", "ref"?}`), e.g. Italian *cane*: "Oggi fa un freddo cane!" → "Today is
freezing cold!".

## Files

| File | What |
| --- | --- |
| `lib/corpus.py`, `lib/getcorpus.py` | corpus format 2: Tatoeba numbers and authors; the `pivot` table; format 3: `solo`, `stok`, `coll` (sentences with no translation) |
| `lib/getdict.py`, `lib/lookup.py` | the `example` and `topic` tables; small readers for them |
| `lib/getarasaac.py`, `lib/arasaacsearch.py` | categories kept (`c`); pictures fetched for a list of ids |
| `lib/getsyn.py` | `mt/lexnames.en.json`, WordNet's coarse classes |
| `lib/wordpack.py` | the practice pack `corpus/<key>-<gloss>.words.db`: schema and builder |
| `lib/wordmachine.py` | the pack's machine readings (a0.8.3): made by the computer's translator, kept by the sentence's hash, offered to the exercise |
| `lib/wordsense.py` | translations of a word from the corpus (and the dictionary); sentences to senses |
| `lib/wordalign.py` | word alignment (IBM Model 1, both directions): which gloss words are which word's |
| `lib/wordgen.py` | a unit and its state in, an `:::exercise` block and its origin out; typed-answer judging |
| `lib/wordstore.py` | `words/<key>-<gloss>/`: schedules, settings, placement, blocked list, the queue, adding |
| `lib/wordspage.py`, `lib/words.js`, `lib/words.css` | the door's pages and their client |
| `lib/outside/` | sentences from outside Tatoeba: six readers, each from a fixed address with its digest (lane E, below) |
| `lib/getfreq.py` | a language's frequency list, `corpus/<key>.freq.txt` (lane I) |
| `lib/wordlevels.py` | a CEFR list imported for a language, `corpus/<key>.cefr.txt`, and the names it gives the bands (lane I) |
| `markdown/exlex/mdparser.py`, `markdown/app/htmlgen.py`, `markdown/app/static/app.js` | typed blank, `translate-sentence` |

## The corpus, format 2 (`lib/corpus.py` `DB_FORMAT = 2`)

`pair` gains `src_no INTEGER, dst_no INTEGER, src_by TEXT, dst_by TEXT` (Tatoeba's sentence numbers and
authors; `''` for an author Tatoeba does not name, `NULL` numbers in a format-1 file). Built from
`<iso>_sentences_detailed.tsv.bz2`. A reader asks for the columns first (`corpus.has_numbers(code, gloss)`)
so a format-1 corpus keeps working everywhere, Words included (its references are then text hashes).

Pivoted pairs live in their own tables, never in `pair`, so the reading help never shows one:

```
pivot(id INTEGER PRIMARY KEY, src TEXT, dst TEXT, src_no INTEGER, dst_no INTEGER,
      src_by TEXT, dst_by TEXT, via TEXT /* ISO 639-3 of the middle */, mid TEXT, mid_no INTEGER,
      routes INTEGER /* how many different middle languages gave this same dst for this src */,
      mid_by TEXT /* the middle sentence's author ('' when Tatoeba names nobody) */)
ptok(word TEXT, pivot_id INTEGER)      -- folded like tok; index ptok_ix
```

Built only when the direct pairs are fewer than `PIVOT_BELOW`, through at most two of
`("eng", "fra", "deu", "spa", "por", "rus", "ita", "jpn")` that are neither side of the pair, only for
source sentences with no direct translation in the gloss language. `plan()` says the extra size.

As built: the direct pairs are counted on the links export (before sentences are read); the two middles
are the two that link most (two HEADs each), a middle counting as much as its thinner leg: the language's
links to it and its links to the gloss language. So a pair and its reverse take the same middles: English
in Persian went through Russian and Italian (English links millions of sentences to each; 364 pivoted
pairs) until 4 December 2026, and goes through German and French as Persian in English does (7,075). A
middle under `PIVOT_MIN_BYTES` (4 KB, about 600 links) is not fetched — so a dialect of Arabic is never
pivoted, and neither is Hindi: its largest middle, Japanese, is 1,753 bytes (284 links, 202 of them Hindi
sentences with no direct English one), the other six 279–835 bytes; the seven together link 294 Hindi
sentences that English does not (counted 4 December 2026). Not a fault: there is almost nothing to pivot. One
pivot row per (src, dst) text, naming the first route; `df` counts direct pairs only. `meta` gains
`pivots` (rows) and `via` (the middles used, comma-separated). `corpus.has_pivots(code, gloss)` says
whether the table exists.

`mid_by` came with the a0.8.0 review (point 7: CC BY names every sentence shown, the middle one too).
**`DB_FORMAT` was not raised for it**: format 2 is a0.8.0's own and no earlier Parseh reads `pivot`,
and a corpus built before the column keeps working with no re-download: `wordpack` asks for the column
and, without it, writes the middle's author as `null` in the origin, which every sheet says as *an
author not known to this copy of the sentences* (fetching the sentences again names it). Measured 2026-12-03: Persian–English 8,506 direct pairs and 6,973 pivoted (5,741
through German, 1,232 through French, 20 with two routes), 74.8 MB downloaded instead of 35.8, 6.3 MB
built; Italian–English 726,229 pairs, 201.9 MB built (182.6 in format 1), not pivoted.

## The corpus, format 3: sentences nobody translated (`DB_FORMAT = 3`, the improvements' workstream 5)

People wrote many more sentences than were translated. A sentence of the language learnt with **no direct
link to the gloss language and no pivoted pair** is kept in tables of its own, never in `pair`, so the reading
help (`look_up` reads `pair` only) never shows one; only the Words door reads them, and shows the word's
dictionary meaning beside them, never a translation:

```
solo(id INTEGER PRIMARY KEY, src TEXT, coll TEXT /* 'tatoeba'; lane E: 'commonvoice', the treebanks */,
     grp INTEGER /* the collection's order inside the source: corpus.SOLO_GROUPS */,
     ref TEXT /* solo:<Tatoeba's number>; a collection's own kind elsewhere */,
     src_no INTEGER, src_by TEXT /* Tatoeba's number and author, as pair's */,
     skill INTEGER /* the author's declared level in the language, 0..5, NULL: none declared */,
     licence TEXT, credit TEXT /* JSON, {} for Tatoeba */, ana TEXT /* a collection's own analysis, '' */)
stok(word TEXT, solo_id INTEGER)       -- folded like tok; index stok_ix
coll(key TEXT PRIMARY KEY, grp INTEGER, name TEXT, licence TEXT, url TEXT, sha256 TEXT, fetched TEXT,
     sentences INTEGER, kind TEXT /* 'pairs' | 'solo' */, credit TEXT /* JSON, the collection's own */,
     left_out TEXT /* JSON, the reader's counts by reason */)
                                       -- one row a collection held: where it came from, how many kept
xpair(id INTEGER PRIMARY KEY, src TEXT, dst TEXT, coll TEXT, grp INTEGER, ref TEXT,
      credit TEXT /* JSON for a story or Global Voices, '' where coll.credit says it */,
      piv INTEGER /* 1: Global Voices, a translator on both sides */)
xtok(word TEXT, xpair_id INTEGER)      -- folded like tok; index xtok_ix
```

`xpair`/`xtok` hold the pairs a person translated from outside Tatoeba (lane E, below): never in `pair`,
so the reading help never shows them either.

`SOLO_GROUPS = {"tatoeba": 1, "commonvoice": 2, "treebank": 3}`: the order of groups inside the source
(brief 6.8); a sentence of a later group only fills a place an earlier one left open. Lane E puts its rows in
the same tables with its own `coll`, `grp`, reference kind, `credit` and `licence`.

Kept (`getcorpus._solo`), read from the language's own `<iso>_sentences_detailed.tsv.bz2`, which the build
already downloads:

- no link to the gloss language and not the source of a pivot row; a text already kept in `pair` or `pivot`
  (another sentence number with the same words) is not kept again;
- the corpus's own length range (`wordpack.lengths_from` of the direct pairs' word counts, as a pack uses
  it: `meta.solo_lengths`) and the language's own script (`_own_script`: every letter one of the registry's
  `chars`, or a Latin letter for a Latin-script language);
- **only what a word can use**: a sentence is kept only if one of its words has fewer than `SOLO_NEED = 32`
  sentences so far (`wordpack.POOL`: what the pack reads for a word), counting each distinct source sentence
  of `pair` and `pivot` once and every solo sentence kept. Without the bound English glossed in Persian kept
  1.9 million sentences (644 MB);
- **a native speaker's first**: two passes over the export, the sentences of authors who declare the
  language at level 5 first, then the others. The levels come from Tatoeba's `user_languages.tar.bz2`
  (`Lang, Skill level, Username, Details`, CC BY 2.0 FR, 0.8 MB, fetched once with the pair's files). Its
  page does not say what the levels mean; read from the file (2026-12-04): 158 of the 181 members whose
  details call the language native declare 5, so `NATIVE_SKILL = 5`. A level is a help, never a condition:
  without the file (offline, refused) every sentence is read in one pass and `skill` is NULL.

`meta` gains `solo` (sentences kept), `solo_native` (of them by a native speaker) and `solo_lengths`
("lo-hi"). `corpus.has_solo(code, gloss)` says whether the table exists; `corpus.format_of(code, gloss)` reads
1, 2 or 3 from the file's tables. **A corpus of format 2 keeps working everywhere** and simply has none; the
Words pair's page then offers *Get the sentences again* (below, *The pages*). So does a corpus fetched before a
collection was offered, and one with a collection fetched by older fetch rules (a0.8.5: *Sentences fetched before
a collection, or by an older Parseh*, below).

`plan()` says the extra size before the download: the user_languages file joins the download, and the
kept size gains `solo` (`SOLO_MEASURED` for a measured pair, else `SOLO_PER_BYTE = 4.0` bytes for each byte
of the language's own sentences export) with `solo_measured`. The build's bar weighs the solo read as
`SOLO_WEIGHT = 4` times that export.

Measured 2026-12-04 on real data (Tatoeba's exports of that week, the extra is format 3 less the same pair's
format 2):

| Pair | Kept | Of them native | Range | Built (MB) | Extra (MB) | Build |
| --- | ---: | ---: | --- | --- | ---: | --- |
| fa-en | 15,499 | 9,962 | 4–20 | 6.4 → 12.9 | 6.5 | 11.5 s |
| ca-en | 3,059 | 1,085 | 4–22 | 3.0 → 4.0 | 1.0 | 8.6 s |
| hi-en | 1,542 | 327 | 4–17 | 6.0 → 6.7 | 0.7 | 6.3 s |
| ar-en | 12,598 | 8,701 | 3–16 | 16.1 → 19.8 | 3.7 | 14 s |
| tr-en | 45,908 | 37,163 | | 206.0 → 221.2 | 15.3 | 28 s |
| es-en | 96,498 | 79,273 | | 90.6 → 129.3 | 38.7 | 18 s |
| it-en | 101,120 | 94,027 | 4–15 | 201.9 → 237.6 | 35.8 | 26 s |
| en-it | 313,916 | 239,740 | | 198.0 → 310.8 | 112.9 | 43 s |
| en-fa | 442,623 | 347,564 | 4–19 | 3.1 → 165.5 | 162.4 | 41 s |

English learnt is where the size goes (Tatoeba's English is huge and little of it is translated into a given
language); `SOLO_NEED` 12 would keep 276k for en-fa, 64 would keep 594k.

**A Chinese character's own page is its word** (a0.8.11, `RULE_CHARACTER_PAGE`). That dictionary files most one-character
words under "character", which the pack sets aside where another word's page claims the form. A word that names the character
only as an alternative of its own took it: 家 "home" and 加 "to add" stood under 虼 "flea", and 你 "you" was in no deck. Now
the character's page comes first there; a page whose simplified writing it is (傢) still comes before it. In 105,054 public
sentences 32 forms changed, in 14,266 places (`load_words` alone, the rule off and on).
Tests: tests/test_words_character_page.py.

## How an unspaced language's sentences are cut (a0.8.11; `lib/corpus.py`, `lib/recut.py`)

`corpus.words_of(code, text, cut)` cuts a sentence of Chinese or Japanese into the words its `tok`, `ptok`, `stok` and
`xtok` rows hold. `cut=1` is the dictionary's longest match (every corpus before a0.8.11); `cut=2` is the language's
cutter (pkuseg, SudachiPy: `lookup._segment(cutter=True, alone=True)`), its word kept where the dictionary knows it and
the dictionary's pieces taken where it does not. Longest match made 大家都知道 into 大家|都知|道, and 都知 (a title) was then
"found" in every 都知道.

- **Which rules cut a corpus** is its meta `cut_rules` (none written: 1). `CUT_RULES_FOR` is today's number per language;
  a computer with no cutter of the language goes by 1 (`_cut_here`).
- **A question is cut as its index was** (`look_up`, `wordpack`): an older corpus goes on matching its own words, and an older
  Parseh reads a newer corpus with its longest match, finding a little less.
- **A sentence is cut by itself** (`alone`): only the names the cutter tagged in this sentence are kept whole, not those of the
  sentences before it, so the same collection gives the same index in whatever order it is read. A word in Latin letters is
  never cut into letters.
- **Two cuts of Chinese made one** (`fewest_words` of `lib/lang/zh.lookup.json`, `lookup._fewest`): between two places where the
  cutter and longest match both end a word, the cut of fewer words is taken, and the cutter's where they are equal. The
  cutter breaks what it does not know (修洗|衣機, then 修|洗|衣|機: 修|洗衣機); longest match takes from the next word (不知|道:
  不|知道). Measured on 1,800 sentences a language of public text, Tatoeba alone, by a reader who did not know which cut a word came from
  (60 words of each difference), against longest match: Chinese +122 words rightly found and 116 fewer wrong ones, Japanese,
  by the cutter alone, +525 and 770 fewer. With `fewest_words` Japanese would find about as many right ones and 150 more wrong.
- **Cut again where they are.** `corpus.cut_older` says so of a corpus under today's number, only where a cutter is here.
  `recut.build` (job kind `cut`, `/lookup/api/getcut`) cuts every sentence again into `corpus/<pair>.db.cut`, a thousand at
  a time, each kept as it is done: stopped, or ended with the program, it goes on from there. Then a copy of the corpus gets
  the new rows, `df` and `cut_rules`, and takes its place whole. Until then the old one is read. Nothing is downloaded. Sentences
  got again meanwhile (another stamp) begin it anew. One of the two jobs, fetching and cutting, runs for a pair at a time.
- **Where it is asked for**: Settings, Reading help (*Cut them again*, beside the pair's sentences; the app's page too) and the
  pair's page in Words, in *What this deck needs*. A pack records the cut it was made from (meta `corpus_cut`), and is called
  behind when its sentences were cut again; it is built again by itself after, as after a fetch.

## The dictionary (`lib/getdict.py`, additive: no format raise)

**What it was made with** (a0.8.11, meta `made_of`): the digests of the language's sounds (`ipa.json`, `romaji.json`) and
spelling rules (`letters.json`), by what they say; either one changed gives `"rules"` below, for that language alone. See
"What a pack was made with".

**`DICT_RULES`** (a0.8.5, 1): written to the dictionary's meta as `rules` at the build; one without it counts as 1.
It is raised by hand when a change to what `getdict` WRITES cannot be applied when the dictionary is read
(`lib/lookup.py`) or when a pack is built (`lib/wordpack.py`). `lookuppage.older(code)` then gives a reason, not a
yes or no: `"index"` (no `form_entry_ix`: reads correctly, only more slowly), `"rules"` (built by lower rules: *Built
by an older Parseh, which read Wiktionary differently: Rebuild to have this version's dictionary*), or `""`. The
row's `older` stays true in both cases; `older_why` says which, and Reading help (computer and app) makes its
**Rebuild** primary. A dictionary rebuilt makes the pack behind through the pack's `dict_built` stamp
(`wordjobs._behind`, checked in `tests/test_older_downloads.py`).

```
example(entry_id INTEGER, sense INTEGER /* 0-based line of entry.sense */, text TEXT, trans TEXT, ref TEXT)
topic(entry_id INTEGER, sense INTEGER, topic TEXT)
```

Examples are kept only with a translation, at most 3 a sense, at most 220 characters. A dictionary built
before a0.8.0 has neither table; `lookup.examples(code, entry_id)` and `lookup.topics(code, entry_id)` then
answer `[]`, and the pair's page offers **Fetch the dictionary again · size…** (below, *A thin pair gets a
missing dictionary first*).

**A subpage is its page's word** (`getdict._page_word`, 4 December 2026). English Wiktionary splits a page too
long to edit into subpages (`i/languages A to L`, `i/languages M to Z`) and keeps the biggest translation
tables on `<word>/translations`; wiktextract names an entry by the page it read, so Catalan's *i* ("and") was
the headword `i/languages A to L` three times and stood at Catalan's level 1 under that name (ca, de, fr,
it, ja, zh had it; es and tr had `i/languages M to Z`). The entry is kept under the page's word: skipping it,
as first proposed, would have lost Catalan's commonest word. A slash in a word of its own (*and/or*, *24/7*,
*AC/DC*, *9/11*: en.db's 193 headwords with a slash) is no subpage and stays. The `/translations` subpages
need nothing: kaikki joins them to their word already (*he* has 378 rows, *and* 662 in the extract).

A sense's examples go on the line of its last gloss (`_senses` makes a line per gloss, drops repeats,
and the cap cuts lines; a sense whose lines were all cut loses its examples). `meta.examples` counts them.
`lookup.headwords(code, folded_form) -> [{"entry", "headword", "pos", "senses", "note"}]` reads the form
table only (no affix rules): `senses` are every line of `entry.sense`, unranked, so their indexes are
the `sense` of `example` and `topic`.

### Translation tables (C10, 2026-12-03; additive: no format raise)

```
translation(entry_id INTEGER, line INTEGER /* entry.sense line, -1 */, heading INTEGER, sense TEXT /* the table's heading */,
            lang TEXT, word TEXT, folded TEXT /* lookup's fold in `lang` */, roman TEXT, tags TEXT)
   -- indexes translation_ix(entry_id), translation_word_ix(lang, folded); meta.translations counts the rows
```

What the kaikki extract carries (verified on the English extract of 30 October 2026, 3.4 GB, read once):
an English entry's translation tables, each row `{lang, code, word, sense, roman?, alt?, tags?}`; `sense` is
the table's own heading ("animal", "male canine"), a short gloss of its own. wiktextract puts a table under
the sense its heading matched (`senses[i].translations`: most of them) or, when it could not, under the
entry (`translations`); `line` is the entry's line of that sense, found by its gloss as an example's is, or
-1. Only Parseh's languages are kept (the registry; a variety's kaikki codes; Mandarin's `cmn` as `zh`,
Cantonese and the other Chinese lects not; a code with a region after the language's, `getdict._code_of`:
`fa-ira`, `fr-ca`, `de-AT`, `ca-val`, `zh-hans` — Classical Persian `fa-cls` and Dari's own `prs` not), the
name of a variety ("Dari", "Iranian Persian", "Egyptian Arabic") in `tags`,
Japanese's kana `alt` as a row of its own. Only English entries have tables: an Italian or Persian entry of
the English Wiktionary has none (cane: 0), so every other dictionary is unchanged.
`lookup.translations(code, entry_id, lang=None) -> [{"line", "heading", "sense", "lang", "word", "roman",
"tags"}]`, `[]` for a dictionary built before.

Measured: 942 353 rows in en.db (de 161 339, es 146 320, fr 127 829, ja 103 608, it 97 239, zh 94 433,
ca 57 369, tr 50 599, ar 43 285, hi 37 627, fa 22 705; 90 % on a sense line); en.db 321.8 → 435.5 MB
(+113.7 MB, +35 %), built in 194 s from the downloaded extract, 343 MB peak.

**Iranian Persian was left out** (found 4 December 2026, improvements brief 4.2). English Wiktionary writes
Persian's row as "Persian:" with an "Iranian Persian:" line under it, and wiktextract codes that line
`fa-ira`: 7 893 rows of the extract (beside 23 087 `fa`), among them Persian's only rows for *he* (او),
*she*, *I* (من), *and* (و) and *do* (کردن). The reader skipped them as a language Parseh does not have.
Read since: fa rows 22 705 → 30 565 (de +2, fr +4, ca +2, zh +9 from the other regions); en.db 436.7 MB,
built in 2 min 23 s from the extract (3.43 GB, downloaded in about 6 minutes), 345 MB peak. The hypothesis
that the commonest words' tables sat on `/translations` subpages the reader did not join was wrong: kaikki
joins them; *is* simply has no table (Wiktionary keeps them on the lemma, *be*).

## ARASAAC (`lib/getarasaac.py`)

`pictograms.json` facts gain `"c": [category, …]` (the API's `categories`). An install fetched before has
none until its lists are fetched again (no pictures re-downloaded). `getarasaac.get_pictures(ids, …)`
fetches the pictures of a list of pictograms only: what a device does for the pictograms of its pack.

As built: an install fetched before gains `c` from an ordinary update (the lists again; only pictures
whose record date moved are asked again, as always). `get_pictures(ids, locales=("en",), resolution=None,
*, refresh=False, say, progress, cancel) -> pictures here` asks `/v1/pictograms/<locale>/<id>` for ids not
known (every id with `refresh`), writes their words into a `partial` index for a language whose whole
list is not here, and marks the install `subset` in `manifest.json` (never `complete`); an update of a
subset install is `get_pictures(every id, refresh=True)`, and a `get` of a language makes it whole.
`start(locales, resolution, ids=[…])` runs it as the Settings job. `status()` gains `subset` and
`partial`. `build(locales, lists_only=True)` (a0.8.11) fetches the word lists and the records and no picture, which is
all a pack is built from; the install then says it is not whole. Readers: `getarasaac.categories(pid=None)`, `arasaacsearch.categories(pid)`,
`arasaacsearch.named(locale, word) -> [pid, …]` (keyword or plural, folded, exact).

## WordNet classes (`lib/getsyn.py`)

`mt/lexnames.en.json`: `{"source", "licence", "built", "classes": {lemma: [lexname, …]}}`, lemma lowercase
with spaces, the class of the lemma's first sense in each part of speech (`noun.food`, `verb.motion`).
Built from the same WordNet download as the synonyms. `getsyn.lexnames() -> {lemma: [class, …]}` or `{}`;
`getsyn.get()` fetches WordNet again when either file is missing, and `remove()` takes both. Measured:
147,478 lemmas, 4.6 MB (`dog`: noun.animal, verb.motion).

## The practice pack (`lib/wordpack.py`)

`corpus/<key>-<gloss>.words.db`, derived, never a unit of sync, built on a computer only (a device gets a
computer's with the sync: "The pack on a device", below). `wordpack.SCHEMA` and
`wordpack.create(path)` are the contract; everything the door needs at study time is in it, so a device
can hold the pack without the corpus.

```
meta(key TEXT PRIMARY KEY, value TEXT)
   -- format, lang, gloss, built, corpus_built, dict_built, bands (JSON: [{level, words, usable, ready}]),
   -- has (JSON: which sources and helps the pack had: numbers, pivots, examples, topics, chunks, pictograms, senses_by),
   -- lengths (JSON: the sentence lengths this corpus's pack used, {short, min, max, mid: [lo, hi], by: corpus|default,
   --          pairs}; about() decodes it; a pack built before it has none: read as 4, 6-15)
   -- core (JSON: the basic-concept check, C8; '' or absent in a pack built before)
   -- shelf, shelf_off, shelf_read, shelf_kept: in a pack built before a0.8.11 only, which held the person's books and
   --   videos ("Your books and videos beside a pack"); what stands there is not read any more
   -- kept (JSON: words and meanings taken from the pack this one replaced, because they were being studied; a0.8.11)
word(key TEXT PRIMARY KEY,   -- the unit key of the whole word: the folded headword
     head TEXT,              -- the headword as written
     pos TEXT, rank INTEGER, level INTEGER, multi INTEGER /* 1: several words, give up */,
     gloss TEXT,             -- the dictionary's plain gloss the sentences use (first_gloss), '' when none
     nsent INTEGER)          -- usable sentences, all sources
form(form TEXT, key TEXT)    -- folded surface forms -> word key; index form_ix
trans(key TEXT, trans TEXT /* folded gloss-language word */, shown TEXT, n INTEGER,
      dict_sense INTEGER /* line of the entries' senses, -1 */, split INTEGER /* 1: own unit */)
syn(key TEXT, other TEXT)    -- target words that share a translation: never a distractor, "another word"
topic(key TEXT, topic TEXT, source TEXT /* wiktionary|arasaac|wordnet|book:<slug>|video:<id> */)
leftout(form TEXT PRIMARY KEY, why TEXT)   -- a0.8.11, additive, absent before: the forms of the sentences the builder left
     -- out ON PURPOSE, and why (wordpack.LEFT_OUT: name, grammar, interjection, affix, script, contraction).  A form that is
     -- neither here nor in `form` is a word the pack simply does not know
variant(key TEXT, trans TEXT, word TEXT)   -- a0.8.11, additive, absent before: the other words of the gloss language a
     -- translation is recognised by in a sentence (wordsense.Translation.variants: its forms, a synonym that stands for it)
sent(id INTEGER PRIMARY KEY, key TEXT, trans TEXT /* '' = unsorted */, source INTEGER /* rank 1..5, 6 the word alone (not a row) */,
     src TEXT, dst TEXT, form TEXT /* the word as the sentence has it: the answer */,
     at INTEGER, len INTEGER /* where it is in src, in characters */, hit TEXT /* the gloss word matched in dst */,
     level INTEGER, words INTEGER, whole INTEGER /* 1: a whole sentence (form 4 may use it) */,
     ref TEXT /* the stable reference: tatoeba:<src_no>-<dst_no> | pivot:<src_no>-<mid_no>-<dst_no> |
                 wiktionary:<headword>:<sense>:<n> | chunk:<book or video>:<chunk> | text:<sha1 of src+tab+dst, 12 hex> |
                 solo:<number> (a sentence with no translation; lane E's collections their own kind) */,
     origin TEXT /* JSON: what the origin sheet says, see wordgen */,
     others TEXT /* JSON: the folded word keys of the sentence's other words; a0.8.4 (rules 4): a compound
                    standing in it is one key, "سفارش دادن", never its pieces */,
     help TEXT /* '' or JSON [{key, at, len, gloss}]: the sentence's words harder than the word's band,
                  where they stand in src (characters) and the meaning the study page shows on a tap;
                  a0.8.4 (rules 4): `gloss` is the meaning THIS sentence gives the word, and a help that is a
                  compound also has `pieces` [[at, len], ...]: see "A compound in a sentence" below */)
pict(key TEXT, pid INTEGER, names INTEGER /* how many pictograms the word names */, flags INTEGER,
     spelled INTEGER /* 1: the keyword met is the word as written, no fold of accents or hamza */,
     fits INTEGER /* 1: the pictogram's ARASAAC type fits the word's part of speech */,
     first INTEGER /* 1: the word is the pictogram's first keyword; all three a0.8.3, fixes.md 6, read by
                      wordgen's order R where the pack has them; an a0.8.2 pack has none */,
     meant TEXT /* the word's meaning the pictogram pictures: a `trans` of the word, '' the gloss alone */,
     agree INTEGER /* how: 2 a meaning a unit of the word teaches, its keyword as written; 3 the same by a word of
                      the longer one; 4 by an English synonym; 1 another translation of the word, which no card
                      teaches; 0 none; -1 not compared.  Both a0.8.5, additive (no format raise): see "What a
                      picture pictures" below; a pack built before has neither */)
alt(dst TEXT /* a gloss sentence of a kept whole sentence */, src TEXT /* a target sentence the corpus links to it */)
                             -- index alt_ix; PACK_FORMAT 2 (a0.8.0 review)
span(sent INTEGER /* sent.id */, at INTEGER, len INTEGER /* a piece of the card's word(s) in src, characters */)
                             -- index span_ix; a0.8.1, additive (no format raise): see "A sentence goes to a
                             -- meaning only when its translation supports it" below
   -- meta gains `rules` (wordpack.PACK_RULES; a pack built before has none, read as 0)
   -- meta gains `made_of` (a0.8.11, JSON {part: digest}; a pack built before has none): "What a pack was made with"
reading(src_h INTEGER /* a sentence of the pack: wordgen.sentence_hash(src), 64 bits of its SHA-1 */,
        at INTEGER, len INTEGER /* a word of it the line leaves unread */,
        sound TEXT /* the analyzer's reading of it at assembly, '' where none */)
                             -- index reading_ix; a0.8.3, rules 3 (no format raise): a Persian or Arabic pack
                             -- only; see "The transliteration line reads more words" below
compound(sent INTEGER /* sent.id */, key TEXT /* the compound's word key: word.key, "سفارش دادن" */,
         nth INTEGER /* which of its finds in this sentence, 0 for the first (a sentence may hold one twice) */,
         at INTEGER, len INTEGER /* one piece of it in src, characters */)
                             -- index compound_ix ON (sent); a0.8.4, rules 4 (no format raise): every compound
                             -- of the pack standing in the sentence, a row per piece; see "A compound in a
                             -- sentence" below
   -- meta gains `bridge` and `check` (a0.8.4, rules 4; JSON; absent in a pack built before): see "A pair without
   -- English: English's material" and "The pack checks itself" below
```

`alt` holds **every known human translation** the full sentence (form 4) accepts (the specification's table:
"compared with every known human translation"): `_Builder.alternatives`, after the sentences are written,
reads `pair` once in row order (its `dst` has no index) and keeps, for each `dst` of a kept whole sentence
that is not a pivot, every `src` the corpus links to it, deduplicated as written and capped at `ALT_MAX = 20`
(only for sanity: Tatoeba's most translated short lines have dozens, a 6–15-word sentence a handful, and a
list longer than that is not read). A `dst` whose only `src` is the kept sentence adds nothing and is not
written. They are in the pack because a device may hold the pack without the corpus. `meta.has.alternatives`
counts the rows. `PACK_FORMAT` went to 2 with it: a pack of format 1 is built again.

**The sources** (`wordpack.SOURCE_DIRECT … SOURCE_SOLO = 1 … 5`, `WORD_ALONE = 6`): 1 Tatoeba's direct
pairs, 2 Wiktionary's examples, 3 the learner's own chunks, 4 pivoted pairs, 5 sentences with no translation,
6 the word alone (no row). `PACK_FORMAT` is 3 for source 5 and lane E's collections in it.

**A sentence with no translation** (source 5) as a row: no `dst` (`''`) and no `hit`, `whole = 0` (never the
full sentence), `ref` `solo:<number>` (a collection's own kind elsewhere), `trans` the meaning it was
sorted to or `''`, `help` every other word of it with its meaning, and `origin`:

```
{"source": "solo", "collection": "tatoeba", "group": 1, "licence": "CC BY 2.0 FR",
 "sense": "one" | "several", "native": true?, "tatoeba": [{"no", "by", "lang"}]}
                 -- lane E adds "credit", "link", "cite", "name" for its collections
```

`sense` "one": the word has one meaning, the sentence is that meaning's and may introduce the word; "several":
unsorted, reviews only.

**How the builder takes them** (`_Builder.solo_of`, `whose`, `choose`; lane D, the improvements' 5.2):

- **Only for a word short of three**: `short_of_three` (the dry run of `choose`) after the direct pairs, the
  examples, the chunks and the pivots; a word of several words (`multi`) has none. A corpus without the
  `solo` table (format 2) skips all of it (`has.solo` false).
- **Read**: up to `SOLO_READ = 200` of the word's rows through `stok`, ordered by the collection's group, then
  a native speaker's (`skill = NATIVE_SKILL`), then the number. Before the read, the word's own forms that its
  dictionary entries list and no translated sentence holds (and no other headword has) become forms of the
  word (`own_forms`): *metto* of *mettere*.
- **The rules of any sentence**: the length range (`length`); every other word known (`solo: a word not
  known`) — a word of the pack at its level, a form the dictionary reaches through its form rows, headwords
  or affix rules to a word of the pack (`known_key`: it becomes that word's form), or a word only the
  dictionary knows, counted as the rarest and glossed by the dictionary (`dict_gloss_of`); a name or a
  number needs nothing; the band: at most `HELP_WORDS` (one) word harder than the word's band
  (`solo: another band`), which must have a meaning (`harder word without a meaning`, then at the end
  `taken out at the end`); names (`is_name` over the translated and the untranslated sentences) and
  near-duplicates and the caps against every sentence of the word (`choose`).
- **The score**: as a pivoted pair's (`score`, rarest-first, `HELP_COST` per harder word), less
  `NATIVE_BONUS = 1.5` for a native speaker's: preferred, never required.
- **The sense rule** (`solo_meaning`): one dictionary sense line at most and one translation at most named
  by the word's translated sentences → `sense` "one", `trans` that translation (or `''`, the dictionary's
  gloss then shown); more → "several", `trans` `''`; neither a gloss nor a translation → none read
  (`solo: no meaning to show`). A form another headword also has (`form_other`) is used only where the
  collection's own analysis (`solo.ana`, the treebanks') says it is this word's (`whose`); without it, or
  where it names the other word, `solo: a form another word shares`.
- **Order in `choose`**: after the translated sentences, the pivots and the second harder word's fallback,
  as a group of their own (the long ones, then the short ones while the word is short of three).
- **Help**: every other word of the pack or the dictionary where it can be found in the sentence (`help`
  entries; a word only the dictionary knows carries its gloss from the build), so each answers a tap; a
  word with no meaning at the end is simply not tappable, and the sentence goes only where its harder word
  has none.
- `sent.level` is the word's, as for sources 1 and 4. `has.used.solo` counts the rows, `has.solo_words`
  the words with one (both counted again at the end, on what stays).

Rules of the build: sentences 6–15 words (4–5 kept, scored lower, only when a word has fewer than three) for
Italian, **each corpus its own range** (below, *Sentence lengths*), the word in the sentence's own band or a
commoner band with one harder word glossed (below, *One harder word, glossed*) and preferably its rarest word, no near-duplicates (`NEAR_DUP = 0.7`:
two sentences sharing 70% of their folded words, shared over all), at most five kept per
translation and five unsorted; names filtered (a cased script: written capitalised mid-sentence in 80%
of its occurrences; or only a proper noun in the dictionary; an uncased script — Persian, Japanese — by its
translations (`_Builder.gloss_name`): one gloss key, capitalised mid-sentence in 80% of the word's
translations, whose own count is within a third and three times the word's, and both meet in at least
three sentences and `NAME_BOTH = 0.3` of the name's, unless a non-name dictionary sense holds that key);
with a dictionary installed, a word must be
known to it. Forms are grouped under their headword with the dictionary's form table, then the reader's
affix rules and joins (below); with none, each
folded form is its own word. The rank comes from `df` unless `corpus/<key>.freq.txt` (one word a line,
most common first) exists and holds the corpus's words (`FREQ_COVER`, below); a thin pair's build fetches
it first (lane Q, below).

As built (lane C, 3 December 2026), in more detail:

- **Words.** Every folded form of the corpus (`df`, and `ptok` where the pivot tables are there: a
  pivoted sentence is a sentence of the language too). With a dictionary, a form goes to one headword:
  the form that is a headword itself first, then a reading whose form-table note is not stale (archaic,
  poetic, Latinism, alternative …), then the headword the corpus holds most often; entries that are a
  kanji's own, a syllable or an affix lose to any other; a form with only `name` entries is a name; a
  form row noted as an abbreviation, initialism or acronym groups nothing (`_ABBREV_NOTE`: Italian `ad`, `c`,
  `l` were amministratore delegato, cavallo and lira; German `km` Kaltmiete), nor does a lone letter of a
  spaced language that is only a letter's page. A
  word's count is the sum of its forms' `df`; the rank orders words by it (or by the frequency list).
  A word gets a row when it has a sentence, a gloss or a pictogram; `nsent` is the sentences kept.
- **Forms no row names: the reader's affix rules** (wave 5, the owner's A1; `_Builder.peel_rest`, `peel`,
  `form_is_name`). A corpus form the dictionary names under no headword and in no form row is given the
  headword the reader's own lookup reaches (`lookup._routes` and `lookup._route_hits` over
  `lib/lang/<code>.lookup.json` `affixes`, every guard of a rule applied: `pos`, `after`,
  `min_stem_length`, `begins`): Persian نمیتوانم, نکرد, خودش, بیشتری, پدرم; Italian l'acqua, dimmelo,
  comprata. Every answer of the shallowest depth that finds anything is weighed (`lookup._routes` fills
  `depths` for it), never one deeper: the entry the stem IS before one it is a form of, then the longer stem,
  then the commoner headword (کجاست is کجا + ست, برایم برای + م, اوست او + ست). Not peeled: a name
  (`form_is_name`: `is_name` or `gloss_name` put to the form's own sentences, for a form in
  `PEEL_NAME_MIN = 3` sentences or more: ماری is Mary, not مار + ی; dell'India by the capital after the
  apostrophe), an affix or join word standing alone
  (ها, ترین, نمی), and, in a language written with spaces, a word the corpus would hold only through peeled
  forms whose headword is shorter than `PEEL_NEW_MIN = 4` (لغزش as لغز + ش). A form the dictionary knows
  only as a name is peeled in a cased script when its own sentences do not write it as one (dell'acqua, the
  surname Dell'Acqua's page, is "of the water" in 488 Italian sentences). A peeled form is a form of
  its word everywhere: the `form` table, highlighting (`locate`), form 2's `near`, the distractors' forms.
  Persian's verb affixes now ask for a verb (`pos` on na-, be-, mi-, nemi- and the rebuilt infinitive in
  `fa.lookup.json`): they read نکرد as کرد (a Kurd) and نزن as زن (a woman), in the reader too.
  Measured (3 December 2026, the shared real data, words of the corpus count ≥ 1 / ≥ 3 before → after
  A1+A2): fa-en 3,734 / 1,826 → 3,918 / 2,004; ar-en 6,530 / 4,035 → 6,833 / 4,352; fr-en 19,127 / 12,537 →
  19,641 / 12,966; it-en 19,370 / 12,860 → 19,705 / 13,110. Build time +2 s (fa), +4 s (ar, it, fr), peak
  memory +10 to +30 MB. A sample of 20 peels a language read by hand: fa 20 right, fr 20, ar 19, it 19.
- **Words written apart** (the owner's A2; `_Builder.joins`, `joined`, `apart`). Persian writes می / نمی
  before its verb and ها (and the copula's ام, ای, اند) after its word with a plain space. `tok` keeps a
  sentence's words once each in first-appearance order, so adjacency is gone there; the CORPUS IS NOT
  CHANGED (a new format would have every installed corpus built again): the build reads again, by `src`,
  only the pairs whose words hold a join word, and joins as the reader does: `join_next` through
  `lookup._joined` (the two must make a verb: می ناب stays wine and pure), `spoken.join.suffix_words`
  (the reader's spoken pass, `spoken._suffix_window`) where the joined word reaches an entry and the word
  before is no name. Per pair (`rejoin`) the joined form is added to its words and a word all of whose
  places went into a join is taken out; `df` follows, so the form is counted and ranked as any other. The
  scan, `place`, `others_of` and the alignment read a pair's words through `joined`; the length rule still
  counts `tok`'s words. The joined form's spelling with the space (`می کنم` for `میکنم`) is a form of the
  word too: `locate` finds it where it stands, and form 2 accepts the answer written apart, joined or with
  the joiner (`wordgen`: a form of the word that differs from the answer only by its spaces is one more
  `- [w]` row and in `accept`). `meta.has.joined` counts the pairs. A pivoted sentence (`ptok`) is not
  joined.
- **Bands.** `meta.bands` is `[{level, words, usable, ready}]`: `usable` the words with `nsent >= 3`,
  `ready` = `usable >= BAND_MIN_WORDS`. A form the dictionary does not know still has a level (where its
  count would rank it), so it makes a sentence harder; a name has none.
- **The scan.** `tok` is read once in row order (which is pair order); a pair of `short`–`max` words
  (4–15 for Italian) is a candidate for its words of the sentence's own band, and for the words of a
  commoner band when `HELP_WORDS` (1) words or fewer are harder than it, scored (the mean log rank of its
  other words, a middling length preferred (`mid`), shorter than `min` penalised, `RAREST_FIRST = 2.0`
  added for a word that is not the sentence's single rarest, `HELP_COST = 6.0` for each harder word) into
  a bounded pool per word (`POOL = 32`). The pool holds each sentence of the language learned once: the
  corpus has one row per translation, and the first row of a sentence stands for it (`push`, by `dup`, the
  set of its words). A sentence with a second harder word (`HELP_FALLBACK = 2`) goes into the pool too,
  `HELP_FALLBACK_COST = 100` worse, so after every sentence with one. `words` is
  the count of the sentence's distinct words, as `tok` holds them.
- **Source 2** (Wiktionary examples) is scarce, so its band is a score penalty, not a filter; so is that of **source
  3**, the learner's chunks, which since a0.8.11 are not in the pack but in a file beside it ("Your books and videos
  beside a pack"). A chunk is a `\ch…` of a book or a chunk of a video with a meaning (`en`), on
  the shelf in this language glossed in this gloss language, of 3–15 words; `whole = 1` when it ends a
  sentence and starts one (the first of its subparagraph or segment, or after a chunk that ended one)
  and has 4 words or more. Its `ref` is `chunk:<book slug | video id>:<n | segment.chunk>`; its origin
  `{"source": "chunk", "kind": "book"|"video", "book": title, "slug", "place"}`. Source 4 (pivots) is read
  for a word that sources 1 and 2 leave short of three (`short_of_three`: what `choose` would keep of them),
  keeps the band rule with the one harder word a direct pair may hold (glossed and scored as a direct
  pair's), `whole = 0`, two routes or more preferred.
- **What `choose` takes, in order**: the direct pairs and examples of 6–15 words, then their 4–5
  word ones while the word has fewer than three; then the pivoted pairs the same way; last, a direct pair
  with a second harder word, while the word still has fewer than three. A sentence whose harder word's
  meaning is still a guess does not count towards the three (`sure`).
- **Multi-word headwords** (spaced languages): the headword and up to three multi-word forms of its
  entries, each looked for contiguous (folded) in at most `MULTI_SAMPLE = 300` sentences of its rarest
  word, and no more once `MULTI_ENOUGH = 2 × POOL` of them hold it (`POOL` where its rarest word is too rare
  to lift it above the last level: its count changes nothing); their count is extrapolated from the
  sentences read (`_Builder.multi_read`). There is no budget for all of them together: one of 400,000
  sentences, the commonest first, was spent after some 1,300 expressions once CoVoST's pairs gave each its
  300, and English in Persian lost 305 of its 400 expressions of levels 1–3 (the second evaluation). What an
  expression finds depends on its own sentences only (`SecondEvaluationFaults` in `tests/test_wordpack.py`).
- **Translations** (`lib/wordsense.py`): counted over the word's candidate sentences and a sample of
  `SAMPLE = 100` more of its sentences from any band (a common word's band-limited sentences are all
  alike). Corpus-led: a gloss word in ≥ 15% (and ≥ 3) of them, three times likelier than in the corpus,
  not written with a capital mid-sentence (a name), and not mostly inside a stronger one's sentences (a
  collocate). Dictionary-led where the dictionary's senses are in the gloss language: each sense line's
  words (brackets and usage notes left out, widened by `mt/synonyms.en.json`) and its translation is the
  one the sentences use most; then a corpus-only translation needs 30%. `trans` is the folded word, for
  an English gloss also getsyn's stem with be/have/do/go forms joined (`hous` for house, `be` for is; `care` for
  care, caring and cared, apart from `car`: a short word keeps its e, decided with the owner 2026-12-11, below):
  stable across rebuilds; `shown` is the spelling the sentences use. A gloss language with no stemmer
  joins a word and the same word plus a short ending (chien, chiens). `dict_sense` is the line number
  in the word's entries' `sense` lines taken in entry-id order as one list. `n` = candidate sentences
  assigned to it; `split = 1` when two or more translations have `SENSE_MIN` kept sentences each.
- **`syn`**: words sharing a translation that each have at least two sentences of it (groups of 2–30).
- **Topics**: WordNet's class needs only a dictionary (its glosses are English whatever the gloss
  language); an English word is looked up by its own headword, any other by its first English gloss's
  head word (a verb's first, "to move swiftly": move; a noun's last, "a small dog": dog); the class of
  the word's part of speech where the dictionary gives one (bark, verb: `verb.communication`, not
  `noun.plant`); generic classes (`noun.Tops`, `adj.all`, `verb.stative` …) are left out; `noun.` is taken
  off. `book:<slug>` / `video:<id>`, for every word of a book or video, are the own file's (a0.8.11).
- **Pictograms**: word by word (owner, C9, 2026-12-03): the target language's own ARASAAC list by the
  word's forms, and for a word it does not name (or for a language with no list) the English list
  through the head of the word's English gloss (the dictionary's first meaning when the gloss language
  is not English; the commonest translation the sentences name when the word has no dictionary gloss
  and the gloss is English). Through English only the pictograms whose ARASAAC type fits the word's
  part of speech (`_PICT_TYPES`: a noun 1, 2, 4, 6; a verb 3; an adjective 2, 4; an adverb 4–6; a grammar
  word only 5–6, AAC's own pictures of because, with, against: از قبیل "like" is no fondness); a keyword
  with no type passes, except for a verb (4 December 2026, the improvements brief's 7.1: a verb's picture is
  one ARASAAC files as a verb; the English list of 2026-12-03 has 13 keywords with no type), and an affix or
  a character gets none. **Read by hand** for 7.1: the first 100 Hindi verbs' pictures (Hindi has no list of
  its own, so every one comes through English), fetched from ARASAAC's static server: all 100 were typed a
  verb already, 89 right; the 11 wrong share a picture with another sense of the English word (take:
  eating; keep, to have: a clock, "last"; make: hands, "prepare"; beat: whisking; save, rescue: a piggy
  bank; increase: a magnifying glass; lie, fib: lying down; try: a court; choose: turning a page; read: a
  story told; open: cutting a ribbon). The brief's second rule, a verb only where its gloss is one word,
  would have taken away 7 of the 11 wrong and 57 of the 89 right, so it was not built. This filter applies to a language with no list
  too: Italian (it-en, English list only) went L1 73.9 → 70.8 %, L2 58.5 → 55.1 %; of 30 words it took a
  pictogram from, about half had a wrong one (stancarsi "to tire": a tyre; traccia: to draw).
  An English word has its own list only. Up to six kept, `names` counts them all, `flags` as ARASAAC's.
  `meta.has.pictograms_through_en`: words the own list missed and the English one named (the pair's
  page says it). Measured fa-en (own fa list + en list), share of a level's words with a pictogram,
  before → after: L1 72.2 → 81.2 %, L2 53.5 → 65.3 %, L3 41.6 → 55.1 %, L4 35.1 → 51.6 % (514 words);
  of 2 × 40 new matches read, about 35 right each time, the rest a homonym's other sense (اراده "will":
  testament, قطب "pole": a stick, واقعه "incident": a sign) or the dictionary's own odd first gloss (حاضر
  "now", داد "justice"). On the merged code (with lanes P, S, Q; 3 December 2026, late), share of
  usable words with a pictogram, a080-integration → with C9: fa-en L1 72.7 → 81.4 %, L2 54.3 → 67.2 %,
  L3 52.5 → 61.0 % (547 words through English); it-en (no own list, the filter alone) L1 74.3 → 71.2 %,
  L2 59.0 → 55.5 %.
- **What a picture pictures** (a0.8.5, the pictures-by-meaning brief; `RULE_PICT_BY_MEANING`, `pict_meanings`). The
  owner's card matched پیش, دور, پر and بخش with a ring, two discs and a shop's departments: a word's pictograms are
  found by its spelling, and a word of several meanings is a keyword of the pictograms of all of them. So at the
  assembly each pictogram the word found is compared with **the meanings each of the word's units teaches**: the word's
  own unit, its gloss's items and the translations of that unit that come from **the same dictionary entry as the
  gloss** (دور "far" and "distant"; پر's "feather" is another entry's, 316); a unit of its own (the meanings brief E,
  `پر|feather` where the sentences earned it), its translations. The keywords compared are the gloss language's
  (`index.<gloss>.json`) with the meanings as the pack shows them, and, for a gloss language that is not English,
  English's with the dictionary's English lines the meanings come from (an English word glossed in a language whose
  list is not here: English's with its own lines). As written: folded as `_exact_form`, a leading article and "to"
  off, an English plural's ending (`_pict_items`); wider, measured and not taken (see C below): a word of a longer
  meaning that is the whole other ("piece of" and "piece", `of` and the like aside; agree 3) and English's synonyms
  (`mt/synonyms.en.json`, already on the computer, or the same stem; agree 4). **The part of speech is the unit's
  entry's**, not the word's first entry's: the function-word rule (I) and the type test (F) are asked again per unit
  (پیش "ago" is entry 4623, an adverb: no picture, though its first entry, "front", is a noun). The row says what it
  pictures (`meant`, `agree`); the pictures of a meaning taught are kept first among the six. A picture that
  agrees with no unit is still compared with the word's other translations (`agree` 1: the feather, for the word's
  page). `meta.has.pictures_by_meaning` counts the rows by `agree` and the words with a picture of a meaning taught.
  `PACK_RULES` is not raised by this lane (the coordinator's: the a0.8.5 lanes share one number); a pack built before
  has neither column and shows its pictures as a0.8.4 did. A pair without English (fa-it) has no line of its own
  dictionary: each meaning's English is the English headword and sense its table stands under (`word_heads`,
  `word_origin`), its entry and part of speech that headword's.
  **Measured** (2026-12-18, fa-en, fa-it, en-it built from the same material before and after; a low-effort Opus
  reader saw 50 pictures per group and pack, blind). Pictured words, before → after: fa-en 4,824 → 4,189, fa-it
  1,559 → 1,160, en-it 4,868 → 3,605. The reader's share right: agrees as written (A, the picture a card now shows)
  86 / 92 / 82 %; agrees only by the wider comparison (B) 86 / 54 / 60 %; agrees with nothing (C, the pictures
  dropped) 40 / 32 / 54 %. A card's picture was right about 79 / 74 / 75 % of the time before, 86 / 92 / 82 %
  after. B is not near A in two packs of three, so `PICTURE_AGREE` stays `(2,)`; C is not mostly right, so a word
  without an agreeing picture asks no picture. The owner's words in his fa-en: پیش and بخش no picture, دور 30385 and
  36759 (far), پر 4688, 26176, 31190 and 5455 (full), the feather (5545, 7208) kept as another translation.
- **Translation tables** (C10, `load_tables`), where the English dictionary has them. An English word
  glossed in another language (en-it): its dictionary's meanings are English definitions, so it had no
  gloss; each table's words in the gloss language ("cane, cagna") stand for a sense (`table_senses`,
  `dict_sense` = the entry's sense line the table is under, counted as `senses_of` counts them, or a number
  past the last line for a table under the entry), the sentences choose among them as among a dictionary's
  lines (`wordsense.find`), and `gloss` is the table's words they use. `has.senses_by` = `tables+corpus`,
  `has.table_glosses` the words glossed so. Another language glossed in English (fa-en, it-en) with the
  English dictionary installed: an English entry whose table names the word (by `folded`) confirms that
  English word; `wordsense.find(confirmed=…)` keeps it on `CONFIRMED_HITS` = 2 sentences, no lift asked, never
  explained away or taken for a collocate; `has.table_confirmed` counts the pack's translations so
  confirmed. `has.translation_tables`: `senses` | `confirm` | false (an older dictionary: built as before).
  A table row of more than three words or with sentence punctuation is an example, not a word ("would":
  "Vuole spegnere la televisione"), and is skipped. With table senses an English preposition the tables
  translate is kept as `grammatical` keeps senza "without", so `_GLUE` gains the gloss languages an English
  pack is glossed in (it, de, fa, ja: "into" is no word to learn as in or di).
  **A form takes its base word's tables** (`base_entries`, 4 December 2026): where the word's own entries
  have no table in the gloss language, the entries of the word it is a form of are read (the dictionary's
  form rows: *is* "present singular third-person" of *be*). Of several bases, the one of the word's own part
  of speech, then the plainest note, then the commonest headword (*them*: *they*'s "objective", not *it*'s
  "objective plural"; *is*: *be*, not the letter *i*'s plural). A name, a letter, an abbreviation and an
  alternative or rare spelling are no base, nor a form row that is a spelling, a clipping, slang or a
  contraction (`_SPELLING_NOTE`): *d* is a "pronunciation-spelling" of *the* in Wiktionary, and en-fa's *d*
  was glossed این "this" by it.
  **And then the gloss language's own dictionary, read backwards** (`load_backward`, `backward_senses`):
  `{English word: [(headword, pos)]}` from every line of `dict/<gloss>.db` one of whose parts *is* the
  English word ("he"; "to do" for *do*; the part after a colon too: و "connecting two clauses: and"),
  never a word inside a longer gloss (نر "male, he-goat" is no *he*), and a part of one letter only as it
  is written (Persian ر is the note "D", no meaning of *d*; من "I" is *I*); only the pack's own words are kept,
  and only entries of the English word's part of speech (or its base's) are used, commonest first by the
  gloss language's frequency list. They stand as one sense past the entry's own lines (`BACKWARD_LINE`), and
  the sentences choose among them as among a table's words. `has.backward` says the reading was there,
  `has.backward_glosses` how many words it glossed. It works where the English dictionary has no table in
  that language at all (`en_senses` = tables or the backward reading).
  Measured (3 December 2026, the shared real tree, en.db rebuilt with the tables): **en-it** (no en-de
  corpus exists yet, so en-it only) words with a gloss in Italian 0 → 398 of 482 at level 1, 836 / 1 026 at
  level 2, 1 212 / 1 489 at level 3, 12 288 in all; words with a translation L1 429 → 473, L6 323 → 1 910;
  23 more words at level 1 (prepositions the tables translate: against `contro`, behind `dietro`); 40
  glosses read: 38 right (shoulder `spalla`, goodbye `arrivederci, addio`), silent `silenzio` and a noun
  for an adjective the faults; build 37 → 40 s. **fa-en**: 1 120 of the pack's translations confirmed, 28
  gained (2 711 → 2 737; enemies, major, already, must, banana), 3 of them wrong (جان `John's`, بیل `bill`).
  **it-en**: 10 013 confirmed, 400 gained (17 565 → 17 945, 20 lost to the new order), 40 read: 36 right
  (rintracciare `track`, sbarazzarsi `rid`, collirio `eyedrops`), passo `time` and allungare `reached`
  wrong, persiana `Persian` and ceca `Czech` homographs the tables are right about. A pack glossed in a
  language other than English for a target other than English (fr-it) has no use for them: the tables are
  on English entries only.
- **Basic concepts** (C8, `core_check`): each of the 207 concepts of `lib/lang/en.concepts.json` (the
  Swadesh list, from Wiktionary's Appendix:English Swadesh list, CC BY-SA 4.0: concepts every language has a
  word for, not a frequency list, so it does not compete with the ranking) is looked for among levels 1–2
  (`CORE_LEVELS`): by their translations (`n >= 2`) and glosses, or for an English pack by the words
  themselves. One with none is `deeper` (its word is at a later level), `another meaning` (its word is at
  these levels, taught with another meaning: پر full, not feather), `left out` (in the sentences, left out by
  the build's rules), `seeded` or `no word`. Its word is the dictionary's: an English entry's translation
  table (first sense first) or an entry of the language whose first meaning is the concept, a verb for a
  verb concept ("to fly": not the insect); the pack's own word first. A word in no sentence that the
  dictionary names is SEEDED: a `word` row at level 1, rank 500, `nsent` 0, `gloss` the concept word (an
  English pack: the table's first word in the gloss language; none, so no seed, for another gloss), a
  `form` row, and the topic `basic concepts` with source `core`; the door teaches it as the word alone
  (wordgen forms 6–8, origin `dictionary`), as any word with a gloss and no sentence. `meta.core` (JSON):
  `{list, source, licence, levels, concepts, covered, seeded, moved, missing: [{n, concept, status, word?,
  level?}]}` (`moved`: the words `core_moves` moved up, below);
  `has.core_seeded`. The pair's page (`wordspage.core_summary`, `pack.core` of the state) shows it inside
  "Where the levels come from", closed (a builder's check, not the pack's status: the a0.8.0 UI review,
  decision 4), in plain words: "How many everyday meanings the first levels cover" -- "N of the 207 everyday
  meanings of a basic list … have a word in levels 1 to 2", the words moved up, those taught as word cards,
  and the meanings not covered.
  Why this list: the New General Service List (CC BY-SA 4.0, verified on newgeneralservicelist.com) is a
  frequency list of 2 809 words, which is the ranking's business (lane Q), not a set of concepts; the
  Swadesh list is meanings, small, and under the dictionary's own licence (the page's footer: CC BY-SA).
  Measured (3 December 2026, real tree, en.db with the tables): **fa-en** 155 of 207 covered; 27 deeper,
  10 with another meaning at levels 1–2 (پر full, not feather; دور round, not far), 14 seeded (زوجه wife,
  شپش louse, روده guts, هل دادن to push; کساد for "dull" and شناوری for "to float" are the dictionary's
  wrong senses), 1 with no word (to squeeze). **it-en** 151 covered, 51 deeper, 4 another meaning, 1 seeded
  (interiora guts). **en-it** 139 covered, 62 deeper, 1 seeded (louse), 5 left out: at, in, with (grammar),
  and `know` and `one`, which the en-it pack has no word row for at all (as before this change: a grouping
  question for the word list, not for this check). Cost: under 0.2 s a build.
- `meta.has`: `numbers`, `pivots`, `dictionary`, `examples`, `topics`, `multi` (how many), `chunks` (how
  many), `pictograms` (the list's language or false), `categories`, `lexnames`, `synonyms`,
  `frequency_list`, `frequency_list_cover` (a list was read: the share of the corpus's 500 commonest forms
  it held), `senses_by` (`corpus` | `dictionary+corpus`); and what the words really got (the
  a0.8.0 review, point 8: an installed source is not a used one): `used` `{tatoeba, examples, chunks,
  pivots}` (sentences kept of each source) and `topics_by` `{wiktionary, wordnet, arasaac, shelf}` (words
  given a topic of each). The pair's page says them in words (`wordspage.helps(has, code)`): which
  topic sources, whether the dictionary helped split senses, ARASAAC's pictograms "through the words'
  English meanings"; a pack built before these counts is read as before.
- The corpus and dictionary are opened read-only. Measured on the owner's data (3 December 2026, this
  computer): Italian–English 18 s, 250 MB peak, 29 MB pack; Japanese–English 14 s, 263 MB, 48 MB;
  Persian–English 2 s, 118 MB, 4 MB.

### Which word, and what is a word (the second round, lane B, 4 December 2026)

These run in `load_words`, where the words and their ranks are made, before any sentence is chosen.

- **The sentences say which word a form is** (2.1, `contest`). A form with more than one possible word (its
  own page, the words whose form rows name it, in a language written with spaces also the word the affix
  rules reach past the whole form and the word the Persian normaliser reaches) is given the one its
  sentences name. Up to `CONTEST_SAMPLE = 60` of its sentences are read; each candidate's meanings are the
  gloss keys of all its entries (`meaning_keys`: a short gloss keeps its common words, a definition only its
  rarer ones, each gloss word with its forms in the gloss language's own dictionary where that is on the
  disk, so "be" is also "am" and essere is also sono; an English pack reads its translation tables). A
  candidate wins when its meanings are named in at least `CONTEST_HITS = 3` sentences, more than twice as
  often as any other reading plus two, and `CONTEST_Z = 2.5` deviations above chance. Candidates whose first
  meanings meet (Catalan ser and ésser, "to be") are one reading, and the dictionary's order chooses between
  them. Without a winner the dictionary's first is given up only when none of the sample names it and another
  is named in a tenth of it, or in `CONTEST_HITS` where the dictionary's own table inflects the form from it
  (Persian کرد, "Kurd" in none of 60, is کردن's past: a compound verb's translation seldom says "do"). From `CONTEST_FEW = 3` to `CONTEST_MIN = 10` sentences, only all of them together
  decide. Nothing is contested for a form more than `CONTEST_MAX = 4` of the dictionary's readings share (a
  pronoun's paradigm; headwords whose first meanings meet are one reading, and the affix rules' guesses are
  not counted: Persian نیست, a form of هست, بودن, هستن, است and its own "annihilated", goes
  to هست), nor among grammar's words only. Catalan soc, era, estic, vas, pot, sap, vol, tens, he go to ser, estar, anar,
  poder, saber, voler, tenir, haver; Hindi सकता, आया, होता, कर to their verbs; Arabic أعرف, تفعل, نحب;
  German einen, weiß; English are, longer; French est, une. A Persian colloquial form the dictionary holds
  stays as the dictionary and its sentences decide (کنه is کنه's or کردن's by the contest); one the dictionary
  does not hold is read by the reader's spoken pass (`lib/spoken.py`) before the affix rules peel endings, so
  نشیم is شدن's (نشویم) and not the north-east wind نشی (decided by the owner on 2026-12-10, reversing the decision
  of 2026-12-04 that kept the spoken pass out of the builder: `peel_rest`, `spoken_entry`,
  `RULE_SPOKEN_CANDIDATE`; never for a form the door's name test takes for a name); Arabic وقد goes to قد
  (2.4, `peel(f, beyond=True)`). `has` gains
  nothing; `_Builder.contested` and `regrouped` hold what was decided, for the evaluation.
- **A page that is only a form of another word is no word apart** (a0.8.11, `RULE_FORM_PAGE`, `_only_a_form`, in
  `spelling_pages`): Japanese いた, "past tense and perfective aspect of いる", くれ, している, Turkish *dilinde*, "possessive form of
  dil in the locative case", were cards whose meaning to type was that line. Their sentences are the word's. Only a line in
  grammar's words alone counts, never a participle or a plural: 207 pages of the Japanese dictionary, 30 French, 20 Turkish,
  7 Italian.
- **A page that only names a letter heads no word that has another page** (a0.8.11, `RULE_LETTER_PAGE`): Turkish *ve*,
  "and", was headed by "The name of the Latin script letter V/v."; Spanish *de* and Persian *بی* have such a page too.
- **German nouns and verb forms by the capital, sentence by sentence** (2.2, `split_by_case`, for a
  language whose `lib/languages.json` entry says `noun_capitals`). Where a form is a capitalised noun's and a
  word written small (Macht and machen's macht, Glaube, Tat, Sucht, Jünger), each sentence goes to one of
  them: in the middle of a sentence the capital says which; at its start the translation (which of the two words' meanings it names), else the form's
  habit in the middle of its sentences. The corpus is not changed: as for Persian's joins, a noun's
  sentence reads the capitalised spelling through `rejoin`, and `df` counts it apart. Each word ranks by
  its own count; the list's line goes to whichever has more of the form's sentences, and the other ranks
  by the corpus (below). Only a noun is split (Ihnen and Sie are pronouns), and only where the two are
  different words. `has.split_by_case` counts the sentences given to the noun. A noun headed as the
  form is comes before one that only has it as a form (a0.8.11): *Scheiß* and *Scheiße* had each other's sentences, and
  where neither is written small the build ended with an error. Tests: tests/test_words_own_verbs.py.
- **A page that is only another word's spelling** (2.5, `spelling_pages`): an entry whose every meaning
  says "… form of X" or "… spelling of X" stands for X (Hindi जरूरत, फोन, काफी, Italian bel), so its form,
  sentences and rank are X's. Not a person's female form (German Gattin) and not a page whose X is no word
  of the dictionary.
- **Names** (3.3). `is_name`'s exemption for a capitalised headword filed as no name is for a language
  that writes every noun with a capital (`noun_capitals`, German only); in English George and David are
  put to the capital test and are names. A form that has a name's page as well is put to a name test even
  there, the one a capital cannot answer: whether the translation writes it as it is in nearly all its
  sentences (`kept_in_translation`: German Charlotte and Molly are names; Zeit, Gott, Buch are words). A
  German word with a capitalised noun's page among its pages is exempt too (plan is "flat" and Plan "plan").
  A word with a pronoun's page is never a name (English I, German Sie). The second evaluation (2.3): a
  word with a name's page that is written in the middle of fewer than three of its sentences is told by
  its translations alone (`kept_in_translation`: English Scott, mostly at a sentence's start); a German
  noun with no name's page is a name when the translations keep it as written, with a capital in the
  middle of the translation, in nearly all of at least three sentences (Molly, which the dictionary has
  only as the drug).
- **The grammar filter by the sentences** (3.1, `grammatical`). A pronoun and a numeral stay (I, one),
  and so does a social word (yes, no). Another word with a page as a preposition, postposition, particle or
  contraction goes only when the meanings its sentences use are grammar's: a translation counts for the
  dictionary line that names it, also in another form (`lines_named`: sai and posso are sapere's and
  potere's, which know's and can's tables name), and a line of any part of speech but grammar's and a
  conjunction's is a meaning to learn (out's only table is the interjection's, fuori). Under
  `GRAMMAR_RANK` such a translation found only through its form needs two sentences. NO EVIDENCE EITHER
  WAY (the second evaluation): a word with a content entry stays when its sentences name no meaning at all;
  it goes only when a sentence names a meaning and that meaning is grammar's (English come, a verb with a
  page as a preposition, left English in Persian when CoVoST's colloquial Persian named none of its
  meanings; knowing, times, up the same). A word with grammar's entries only goes as before. A sentence
  names a grammar line also where half its translations, one at least, hold a gloss-language article or
  preposition that one of the word's grammar lines gives (`glue_named`: Persian به "to; toward", whose
  sentences say "I go to school" and whose meanings the counting leaves out as glue). An English pack's
  `table_senses` fills `line_pos` as `senses_of` does (the brief asked: it does). Still out in en-it: off
  (its sentences say libera, dosso, scendere; its tables name spento and putrido) and times.
- **The frequency list where the corpus agrees** (3.2, `corpus_rank`). The list's rank is believed only
  where the corpus agrees: a word whose count is below `FREQ_TRUST = 0.05` times the median count of its
  `FREQ_NEAR = 50` neighbours either side in the list ranks where that smoothed count (never rising again
  down the list) falls to its own count. A social word keeps the list's rank. A word takes the list's line
  of its own spelling only where that form is its own: once Arabic كبيرة went to كبير "big" (2.1), the
  "great sin" left with another form no longer stood at level 1 by it; likewise the pack's `form` table
  gives a regrouped form to its word alone. The factor was fitted on the
  six deep pairs (de-en, fr-en, es-en, it-en, en-it, en-de): the log of the ratio over the list's first
  3,000 words has a median of 0 and a robust deviation of 0.37–0.50; three deviations below is 0.03–0.08.
  It moves t, s, m, don, d, l, h, haven, cheering, Ltée and ku down. A list line of a form the corpus
  holds less often than the word's own headword ranks the word only where it is the headword's line (2.3,
  the second evaluation: "gasps" stood 1,144th in a list of subtitle captions, "gasp" 5,808th, and gasp
  and groan were level 1 by the captions' form). `has.list_ranks_not_believed` counts the words.
- **No word of the pack** (3.4, 3.5, 3.7). In a language written with spaces, a form whose every entry is
  an affix's, a letter's, a symbol's or another of `_NOT_WORDS` is no word and is not peeled (German de-,
  -al, -e; Arabic ان). A form not written in the language's script (`foreign`: none of its letters for a
  language with its own, a letter of another script for a Latin-script one) is no word either, and counts
  as a name in a sentence: it makes none harder (the Chinese corpus's in, what, do, I, A); so does a form
  with no letter (3.6: English 24/7 and 9/11 have pages). A word the
  dictionary files first as an interjection (`interjection`: its first entry, as a page orders them; a
  Chinese character whose first meaning is "Used as an interjection") is left out unless one of its
  meanings is a social word's (`_SOCIAL`: hello, goodbye, thanks, please, sorry, excuse me, yes, no,
  welcome, congratulations, cheers, good morning, good evening, good night, and hi, bye, thank you, ok, okay,
  all right; a usage note's own gloss after it counts, and is the line's gloss (`_social_tail`): Persian
  باشه "Used to indicate acceptance. OK" stays, glossed OK and not by its other page's "sparrowhawk"), read
  against the dictionary's English meaning whatever the gloss and against the word itself in an English
  pack: uh, hmm, oh, wow, 嗯, äh go; hola, ciao, danke, はい, hello stay. Its forms count as a name's.
  In a language with its own script, a headword written in another script groups none of its forms (the
  Chinese dictionary listed 苏 and 积 as forms of so and J). A word made from an affix's entry is written as
  its word's page writes it (gate, not -gate).
  `has.interjections_left_out`.
- **A basic concept that sits deeper is moved to level 2** (7.2, `core_moves`). After the ranks are made,
  each concept of the basic-concept list that levels 1–2 have no word for (read as `core_check` reads them,
  but by each entry's first dictionary meaning, as no translation is counted yet, a verb's for a verb concept
  and any other's for the rest: Italian nuoto "swimming" is no word for "to swim") and whose word the
  dictionary names is in the pack at a later level: that word moves to the end of level 2 (since the
  second evaluation, 2.3, only the concept's own word decides: another level-1–2 word whose page names the
  concept no longer stands for it, as German weit "wide", taught "far", stood for breit, and French super's
  verb page "to suck" for sucer), so that its
  sentences are chosen for level 2. Level 2 keeps its size; the words it displaces open level 3, and a
  concept's word already at level 2 is never one of them (Bauch, Berg, Brust had been pushed out). Never an
  `another meaning`. A moved word left with fewer than three sentences gets the topic `basic concepts`, and
  one left with none is seeded as any other. `meta.core.moved` and `has.core_moved` count them; the pair's
  page says "N of them moved up to level 2 from deeper levels".

### What the second evaluation still found (2.3, 4 December 2026)

Rules in `load_words`, each held by a test of `SecondEvaluationChecks` on the fixtures.

- **What a contraction is cut into** (`contraction_pieces`, a language written with spaces): the
  dictionary's headwords with an apostrophe in two parts give the pieces a corpus's tokeniser leaves
  (don't → don, t; I'd → d; we'll → ll; French qu' → qu). A piece form that, in a sample of its sentences,
  stands cut from its other half in at least `NAME_SHARE` of its occurrences is no word and counts as a name
  in a sentence (Global Voices "didn’ t", CoVoST "don t", Tatoeba "I ' d"). `has.contraction_pieces`.
- **A head is a word**: an entry whose headword has no letter or holds a slash (-2, n/t) makes no word,
  nor does a numeral's entry for a single letter (English l, h); a word made from an affix's entry takes a
  plain entry's headword when the form has one (gate, not "-gate").
- **A head in another script** (a language with its own script): a word whose headword has letters but
  none of the language's is left out, its forms counted as names (Japanese AIDS, web, OK, YouTuber).
  `has.other_script_left_out`.
- **Said as an interjection by the translations**: a single-word word with three sentences or more whose
  translations give one word in nearly all of them, an interjection in the gloss language's dictionary
  (Arabic أوه, a verb "to moan" on its page, translated "Oh"), is left out unless it is a social word.
  `has.interjections_by_translation`.
- Names, the list line of a form and the basic concepts: in the paragraphs above.

### Sentence lengths (lane S, 3 December 2026; the owner's proposal A4)

The fixed 6–15 (4–5 short) was Italian's. A Turkish word holds what two Italian ones do, a Japanese or
Chinese sentence is counted in segmented pieces with its particles, and each corpus's Tatoeba community writes
its own lengths. So `_Builder.lengths()` reads `tok` once before the scan (under a second for 700,000 pairs)
and `lengths_from(hist)` sets the cuts that leave the **same share of this corpus's pairs** below the short
range, below the preferred range and above it as 4, 6 and 15 leave of Italian-English's
(`LENGTH_SHARES`, measured on its 721,766 pairs: 17.0% have 3 words or fewer, 57.0% 5 or fewer, 0.5% more than
15; the middling 7 and 10 of the score sit at 74.1% and 97.2%). Each cut is the length whose cumulative share
is closest; the short range starts at 3 at least (`LENGTH_FLOOR`); the ceiling only rises, never under 15 (cut
to Turkish's own 12 it took 71 level-5 words' last sentences: a long sentence is scored lower anyway, and
fifteen words are no paragraph in any language). A corpus under `LENGTH_MIN_PAIRS = 2000` pairs keeps
Italian's. The range is in `meta.lengths` and `about()`; the build's progress line says it, and the pair's page
too (`wordspage.helps(has, code, lengths)`: "sentences of 7 to 20 words (4 to 6 when a word has few), the lengths
this pair's sentences have" — "pieces" for Japanese and Chinese — and "a harder word in N sentences, its meaning
shown on a tap" from `has.helped`).

Why shares and not words: the measured distributions (3 December 2026, `tok`'s words, every pair of each corpus)
put Italian among the SHORTEST, not the longest — Persian is 56% at 6–15 because its sentences are longer than
Italian's 43%, not shorter. Shares make "preferred" mean the same thing in every corpus: the longer 43% or so.

| corpus | pairs | before: 4–5 / 6–15 | range now: short, preferred | now: short / preferred |
|---|---|---|---|---|
| it-en | 721,766 | 40% / 43% | 4, 6–15 | 40% / 43% |
| en-it | 726,229 | 42% / 45% | 4, 6–15 | 42% / 45% |
| fr-en | 444,075 | 30% / 57% | 4, 7–21 | 45% / 42% |
| de-en | 586,873 | 33% / 59% | 5, 7–21 | 36% / 43% |
| es-en | 283,957 | 32% / 52% | 4, 7–22 | 47% / 38% |
| ca-en | 4,660 | 30% / 48% | 4, 7–22 | 43% / 37% |
| fa-en | 8,464 | 30% / 56% | 4, 7–20 | 44% / 43% |
| ar-en | 48,727 | 38% / 25% | 3, 5–16 | 45% / 42% |
| hi-en | 13,776 | 34% / 53% | 4, 7–17 | 51% / 36% |
| tr-en | 718,752 | 45% / 30% | 4, 5–15 | 24% / 51% |
| ja-en | 280,448 | 20% / 71% | 5, 8–20 | 41% / 43% |
| zh-en | 78,071 | 34% / 51% | 4, 7–21 | 50% / 36% |

(Integer cuts are coarse: Turkish's 4-word sentences are 24% of its pairs, so its short range is that one length.)
The near-duplicate rule (`NEAR_DUP`) and the rarest-first preference are unchanged (the owner's decision).

### One harder word, glossed (lane S, 3 December 2026; the owner's proposal A5)

A sentence used to be a candidate only for the words of its own band (its rarest): a common word is seldom in a
sentence whose every word is as common, so Persian's levels 1 and 2 lost most of their words to that rule (the
coordinator's count on the old pack: 155 of level 1's 157 short words, 563 of level 2's 580, "lost to rules" —
in three sentences or more of the corpus, kept in fewer). Now a sentence also serves the words of a commoner band
when at most `HELP_WORDS = 1` of its words is harder than that band, and that word is a word of the pack with a
meaning to show: its gloss (`word.gloss`), else its commonest translation (`trans`). The sentence is scored
`HELP_COST = 6.0` worse for it (below every own-band sentence of the word, which come first while the per-sense
caps allow), so it fills in where a word is short. `sent.help` says which word, where (`at`, `len` in `src`) and its
meaning. The meaning is checked before the sentences are chosen (`_Builder.early_meaning`: with a dictionary in
the gloss language its first gloss, else three sentences or more, enough for a translation of its own), so a
sentence that will have no meaning to show takes no word's place; the final meaning is written at the end
(`help_glosses`: the harder word's own gloss or translation, the early gloss failing those), and a sentence whose
harder word still has none is dropped then (`has.help_dropped`, 0 on every pair measured). The scarce sources
(Wiktionary examples, chunks), which a harder word never kept out, get the same `help` where they hold one such
word, as an offer only. A pivot keeps its band rule with the same one harder word (since 4 December 2026).
`has.helped` counts the sentences with help.

Measured (3 December 2026, the shared real tree; fa-en is the copy without pivots; levels 4–6 of fa-en empty,
levels of it/ja/tr with every word usable left out; "lost" = short of three, in three or more corpus sentences;
"before" is de0cea8; the three after it have the place fix below):

| pair | level | usable ≥3 before → lengths only → help only → both | lost before → after | words with a helped sentence |
|---|---|---|---|---|
| fa-en | 1 | 332 → 334 → 465 → 466 | 156 → 24 | 398 |
| fa-en | 2 | 431 → 443 → 672 → 687 | 572 → 321 | 572 |
| fa-en | 3 | 178 → 201 → 221 → 253 | 166 → 94 | 266 |
| pair | level | usable ≥3 before → after (both) | lost before → after | words with a helped sentence |
|---|---|---|---|---|
| it-en | 4 | 3,057 → 3,071 | 31 → 17 | 700 |
| it-en | 5 | 4,348 → 4,492 | 1,669 → 1,525 | 674 |
| ja-en | 1–3 | 460, 983, 1,487 → 461, 986, 1,489 (all) | 4 → 0 | 52, 94, 419 |
| ja-en | 4 | 2,965 → 2,977 | 16 → 4 | 1,680 |
| ja-en | 5 | 5,496 → 5,726 | 482 → 252 | 2,742 |
| ja-en | 6 | 3,173 → 3,407 (the longer ceiling, 20 pieces) | 1,697 → 1,462 | 0 (no band above) |
| tr-en | 4 | 3,141 → 3,153 | 69 → 55 | 478 |
| tr-en | 5 | 2,193 → 2,193 | 527 → 527 | 0 (no band above) |

Build seconds before → after (this computer, alone): fa-en 4.2 → 4.6, it-en 46.3 → 46.7, ja-en 64.3 → 65.9,
tr-en 40.6 → 40.9. Sentences with help: fa-en 2,061 of 8,699, it-en 1,941 of 67,140, ja-en 9,221 of 99,982,
tr-en 916 of 60,381; dropped after choosing because the harder word had no meaning: 0 on all four.

Shown levels (`ready`) did not change on these four (every level that had words was already shown, fa-en 1–3,
it-en and ja-en 1–6, tr-en 1–5). Two harder words (`HELP_WORDS = 2`, each tappable; the page takes a list) were
measured on fa-en too: level 1 483, level 2 718, level 3 265 usable — 17, 31 and 12 more words than one, for
sentences with two words beyond the learner's band; one is built (the owner's proposal), the constant raises it.
Why the rest of Persian's commonest words are still short (fa-en after, levels 1–2, 345 words lost to rules, and
their corpus pairs by the first rule that drops them): one harder word the dictionary does not know 350 (the
unjoined می/نمی forms and the affixes lane P groups), two harder words 122 and 282 more where one of them is
unknown, three or more 340, length 232; 195 with one known harder word and 345 with none, which went to
near-duplicates, the per-sense cap, the place or a harder word with no meaning.

Also fixed in `locate` (the place): a mark that folds away after a word (Persian's tanvin, کاملاً folded is
کاملا) was read as a letter of a longer word, so کاملا, معمولا, واقعا lost every sentence.

### Sentences the data had and the pack lost (lane A, 4 December 2026; brief workstream 1)

- **One sentence, once in the pool.** The corpus holds one row per translation, and one sentence may have
  eight (Italian's tu, Lei, voi, masculine, feminine): "Have you ever climbed Mt. Fuji?" is six rows. All of
  them have the same words and so the same score, and they filled a word's pool of 32; `choose` then kept one
  of them. English in Italian: *ever* had 3,960 sentences in the corpus and 2 in the pack, *worried* 1, *proud*
  2; English in German *another* 2. Now `push` turns away a sentence already in the pool (by `dup`, counted
  as "same sentence again"): *ever* 5, *worried* 10, *proud* 10, *another* 13. The copies had also made
  translations of their own: six rows of one sentence named a "translation" that only that sentence held
  (*and* was `andare` from ten copies of one sentence, *isn't it* `pistola`, *on the* `accendere`); 39 such
  words of en-it's levels 1–2 have no translation now, which is right. English in Italian levels 1–2, the
  words lost though the corpus has their sentences: 38 before (*ever*, *worried*, *proud* and *prepared* among
  them, their sentences "out of the pool" 2,011, 1,256, 1,703 and 439 times), 35 after, all of them names,
  interjections, pieces of the frequency list or subtitle captions (*t, d, l, uh, haven, gotta, Dr, em, hmm,
  daddy, Charlie, gasp, groan*), each in 3 to 44 sentences of the corpus, turned away by length, band and
  near-duplicates: workstream 3's words, not this rule's.
- **Pivoted pairs for every word short of three**, after the direct pairs, examples and chunks, with the
  one harder word a direct pair may hold (scan and `pivoted` above). Persian in English levels 1–3 went from
  1,451 usable words to 2,034, Catalan 801 to 1,242, Arabic 2,453 to 2,542 (with 1.2 to 1.4 together).
- **A pair and its reverse take the same middles** (the corpus, above): English in Persian 470 → 730 usable
  words at level 2.
- **A second harder word, as a fallback** (the owner's decision): `HELP_FALLBACK = 2`, for a word every other
  sentence leaves short of three, at every level, both words glossed on a tap, taken after every other
  sentence. Both settings measured on the fifteen pairs (levels 1–3 usable words, off → on; the mean number
  of harder words in a level-1 sentence, off → on): fr-en +10 (0.041 → 0.041), de-en +11 (0.029 → 0.029),
  es-en +14 (0.051), ca-en +43 (0.417 → 0.450), tr-en +7 (0.049), ar-en +64 (0.336 → 0.343), hi-en +28
  (0.319 → 0.334), zh-en +115 (0.343 → 0.350), it-en +9 (0.028), ja-en 0 (0.041), fa-en +69 (0.483 → 0.507),
  en-it +16 (0.038 → 0.040), en-de +13 (0.030 → 0.031), en-ja +16 (0.060 → 0.063), en-fa +41 (0.506 →
  0.526). Level-1 sentences with two harder words: 0 to 44 a pair.
- **A harder word with no meaning** (`has.help_dropped`, sentences taken out at the end) is not answered
  here: it is the English packs' missing meanings (brief 4.2) and the forms without their word (2.1). It
  rose with the sentences these changes add: en-it 1,842 → 2,115, en-de 3,221 → 3,674, en-ja 3,164 →
  3,567, en-fa 786 → 1,555; 0 on every other pair. A guessed meaning never counts towards a word's three
  (`sure`), so these cost sentences, not usable words.
- **English in Japanese's memory** (brief 7.3). A Japanese translation is cut into words once per build and
  kept (`wordsense.TOKEN_MEMO`, 400,000; en-ja keeps 280,705). Kept as a tuple of (surface, key) pairs each
  cost about 2 KB; it is now one string, split again on a hit. Measured on en-ja (the same tree, other builds
  running beside it): tuples 229 s and 1,297 MB at the peak; one string 236 s and 1,084 MB; tuples bounded to
  100,000 649 s and 1,147 MB; no memo at all 1,084 s and 1,027 MB. Bounding the count costs far more than a
  fifth more time and still does not bring the build under 1 GB: what is left is the word list (about 400 MB
  after `load_words`) and the alignment's tables (about 280 MB kept, 200 MB more while it trains).

### Where the levels come from (lane I, 3 December 2026)

**The frequency list** (`lib/getfreq.py`, one more reading-help kind, `freq`, keyed by the language's code):
Hermit Dave's FrequencyWords, OpenSubtitles 2018 counts (content CC BY-SA 4.0, the repository's code MIT;
checked on its README 3 December 2026), pinned to commit `525f9b5` and to each file's sha256. Every language
of `lib/languages.json` has one: `<l>/<l>_50k.txt` (50,000 words), Japanese and Hindi `_full` (34,504 and
21,309 words: there is no `_50k`), Chinese `zh_cn`. A variety (`ar.egy`) has none. Downloads 0.4–0.8 MB; the
file written keeps only the words, in the source's order (`wordpack`'s reader folds each whole line), with a
note `corpus/<key>.freq.json` (source, licence, commit, date, words). `plan(code, probe=)`, `build(code, say,
progress, cancel)`, `remove(code)`, `about(code) -> {have, available, size, words, built, source, licence}`,
`has_list(code)`, `languages_with()`. Routes: POST `/lookup/api/getfreq {code}` (`reading.get`), `dropfreq`
(`reading.remove`), `freq {code}` -> `{freq, plan, job}` (open: the pair's page polls it). Offered on Settings
→ Reading help (a row per language; "None to get" where the source has none), the mobile Settings' language
card, and the pair's page ("Get the frequency list · size…", one button, its sheet says size, room, licence).
`wordjobs._behind` calls a pack built here behind when a list was installed after it (`has.frequency_list`
false), fetched again after it (the file newer than the pack), or removed after it (`has.frequency_list` true,
no file).

**The CEFR list** (`lib/wordlevels.py`): imported on the pair's page ("Import a CEFR list…", a file the person
picks, read in the page and POSTed as text to `/words/api/cefr-import {code, gloss, name, text}`; "Remove the
list" -> `/words/api/cefr-remove {code, gloss}`; both under `reading.get`). Kept per LANGUAGE in
`corpus/<key>.cefr.txt` (a `# CEFR list imported from <name> on <date>` line, then `word<TAB>level`), local,
never synced. Read: text/CSV/TSV/semicolons/spaces, the word and the level in either order, other columns let
be, a first line without a level is a header, `a2`/`A2.1`/`A2+` are A2; a line with no level, two levels or no
word is refused and handed back (`{line, text, why}`, the first 50); a word at two levels keeps the lower; over
4 MB is no list. **Naming:** each band keeps its rank cut; `band_names(code, gloss)` matches the listed words to
the pack's `word.key` or `form.form` (folded as the builder folds: `lookup._fold(lookup._bare(…))`, a phrase
word by word) and names a band by the CEFR level most of its matched words carry (ties to the lower), when it
has at least `NAME_MIN = 20` of them; else the band keeps its plain name. Worked out when the page asks
(remembered by the two files' times and sizes), so **a CEFR list never makes the pack behind**: no rank or level
changes, and a device names its fetched pack by its own list. `wordspage.state` carries `freq`, `cefr`
(`have, name, imported, words, matched, name_min, bands`) and `level_names {"2": "A2"}`; the Levels card says
"Level 2 · A2" and that the names come from the person's own list, or "They are not CEFR levels" without one.

### A thin pair gets its frequency list by default (lane Q, the owner's A3, 3 December 2026)

A pair ranks its words by `df` (in how many sentences each appears), and a few thousand sentences give most words a df of 1–3:
Persian–English has 1,377 forms tied at df 2 where its third band ends and 4,826 at df 1. Inside a tie
the order is the words' keys, so the band edges and the band rule fall by chance. **Thin** is measured,
not guessed (`getfreq.tied_share(code, gloss)`): of the corpus's first `THIN_RANKS = 3000` ranks (by
`df`, its folded forms), the share whose df is shared by `TIE = 50` forms or more (a level's minimum,
`BAND_MIN_WORDS`, placed by key order alone). Measured on every corpus Parseh builds:

| ca-en | fa-en | hi-en | ar-en | zh-en | es-en | de, fr, it, ja, tr -en, en-it |
| --- | --- | --- | --- | --- | --- | --- |
| 0.87 | 0.81 | 0.77 | 0.64 | 0.44 | 0.04 | 0.00 |

`THIN_SHARE = 0.25` sits in the wide gap between 0.44 and 0.04. The direct-pair count would not do:
zh-en (78,071 pairs, above `PIVOT_BELOW`) ties a sixth of its third band. The share is one grouped
query, cached until the corpus file changes, so the page can afford it.

- **What happens.** `getfreq.pack_plan(code, gloss) -> {freq, why, plan, tied}` (`why`: `thin`, `here`,
  `removed`, `not thin`, `no list`, `cut apart`); the pair's page gets it as `state.pack_plan`. When
  `freq` is true the pack card says, before the button, that the build first gets the frequency list
  (its size, source, CC BY-SA 4.0) and the button carries the size ("Build the practice pack · 0.8 MB").
  The build task (`wordspage._build_work`) and a computer's build for another device
  (`wordjobs.build_for_job`) call `getfreq.fetch_for_pack(...)` before `wordpack.build`: the list's
  download is the task's bar and its Stop (a Stop stops the build). The note `.freq.json` gets
  `"by": "pack"`; the sources card then says it was fetched by the build because the sentences cannot rank the words.
- **Offline.** `fetch_for_pack` never fails a build: no network, a refused or changed file and the pack
  is built by its sentences; the task's line ends "ranked by its sentences" and its `note` (shown under
  the build button, `build.note`) says why and to build again once online. Its socket timeout is 30 s
  (offline is silence; the pack must not wait two minutes).
- **Mobile data.** A build the person presses fetches at once (lib/metered.py: a pressed download is never
  held). A build resumed after a restart (`build_resume`) calls `metered.hold(t, size)` before the list:
  on a metered network with *Resume large downloads on mobile data* off it waits for Wi-Fi with **Go on
  over mobile data**, as every resumed download does. A computer building for another device uses its
  own network and never holds.
- **Removing it** (Settings → Reading help, the existing door) writes `corpus/<key>.freq.declined`: the
  next build ranks by the sentences, and the sources card says the person removed it. Their own Get
  deletes the mark.
- **Credit.** `wordspage.helps` names "word ranks from Hermit Dave's FrequencyWords (OpenSubtitles 2018,
  CC BY-SA 4.0)" among the pack's sources when `has.frequency_list`; the list is on /licences/ already.
- **A list cut into other words is not used** (`wordpack.FREQ_COVER = 0.8` of the corpus's
  `FREQ_COVER_OF = 500` commonest forms must be in the list). Every word the list lacks ranks after
  all it holds, so a list of other words empties the first levels. Coverage measured (corpus's top 500
  in the list / top 3000): ar .97/.96, ca .93/.81, de 1.00/.99, es 1.00/.99, fa .99/.92, fr .90/.90,
  hi .99/.87, it .98/.96, **ja .37/.28** (its subtitles are cut into kanji and kana pieces: 言, 行, 知),
  tr .97/.98, zh .94/.92, en .92/.97. Japanese ranked by its list kept 0 · 1 · 0 · 8 words with three
  sentences in levels 1–4 (460 · 983 · 1,487 · 2,965 by the sentences), so the build reads the list,
  leaves it unused, records `has.frequency_list_cover` (the pack is then not behind for it,
  `wordjobs.wordpack_stale`), and the sources card says why. Japanese is never fetched by default
  (`getfreq.CUT_APART`).

**Should a pair that is not thin get it too? Measured, no** (built on the real corpora and dictionaries,
format-1 fa/it/ja copies of the owner's; words with three sentences per level, `ready` levels):

| Pack | by the sentences | by the list |
| --- | --- | --- |
| fa-en (thin) | 332 · 431 · 178 (3 levels), 7,035 sentences | 183 · 266 · 413 · 87 (4 levels), 6,763 |
| it-en | 490 · 1037 · 1558 · 3057 · 4348 · 347 | 480 · 991 · 1432 · 2536 · 3376 · 1770 |
| ja-en | 460 · 983 · 1487 · 2965 · 5496 · 3173 | (unused, as above) |
| tr-en | 502 · 1016 · 1558 · 3141 · 2193 · 0 | 479 · 971 · 1450 · 2710 · 2545 · 0 |

For Persian the list does what the owner expected: level 1 is truer (the subtitles' commonest words:
که, من, و, تو, نه, ما, هم … instead of the key order of ties) and its completeness worse (332 → 183
words with three sentences: spoken forms such as رو, باشه, کنه, منو rank high and Tatoeba's written
sentences rarely hold them), and the tied middle spreads into a fourth level. For a corpus that is not
thin, `df` already orders the common words (Tatoeba's bias aside: Tom, Sami); the list costs every level
some words (it level 4: 3,057 → 2,536) for a re-ordering a person may still choose with Get. So it stays
a choice there. Seen by the way, for lane P: with the list, Italian's level 1 holds *lira* (rank 13) and
*cavallo* (38) because the corpus forms `l` and `c` are grouped under them, and a word ranks by its
best-ranked form.

`wordpack.build(code, gloss, say=print, progress=None, cancel=None) -> path`, `available(code, gloss)`,
`path_for(code, gloss)`, `about(code, gloss) -> dict`, `open(code, gloss) -> sqlite3.Connection | None`.
`python3 lib/wordpack.py <code> <gloss>` builds one from a terminal (for developers).

### A thin pair gets a missing dictionary first (4 December 2026, the improvements brief's 7.4)

A thin pair (`getfreq.thin`, above) leans on the dictionary more than any other: its words are grouped,
glossed and given examples by it. `wordspage.dict_plan(code, gloss) -> {have, examples, fetch, again, why,
plan}` (`why`: `thin`, `not thin`, `no examples`), in `state.dict_plan` when the pair has sentences:

- **A thin pair with no dictionary of its language** (`fetch`): the card *What this deck needs* says that
  the build first gets the dictionary, with its download and what it keeps (Wiktionary via kaikki.org,
  CC BY-SA 4.0), and the button carries the size, summed with the frequency list's when both come
  (`data-wd-build-dict`; Persian–English: "Build the practice pack · 96 MB"). `_build_work` calls
  `wordspage.fetch_dict_for_pack` before `getfreq.fetch_for_pack`: `getdict.build` with the build's bar and
  Stop, the dictionary read before the pack; never a failure (no network: the pack is built without it,
  its line ends "without a dictionary" and the note says to build again once online). A device builds
  nothing, so it never fetches a dictionary for a pack.
- **A dictionary without examples** (`again`: no `example` table, a dictionary built before a0.8.0): the
  card *What this deck needs* says the pack has none of the dictionary's own sentences, with **Fetch
  the dictionary again · size…** (`data-wd-dict-get`): the reading help's own sheet and door
  (`/lookup/api/plan` kind `dict`, then `/lookup/api/getdict`; its job is followed through
  `/lookup/api/dicts`), the old dictionary used until the new one is whole. The pack is then behind, as for
  any dictionary fetched again.
- **The sizes are said without a request**: `getdict.MEASURED` holds every extract's size and every built
  dictionary's, measured on 4 December 2026 (`plan(probe=False)`), so a page drawn offline still says them.

## Translations the pack does not trust (2026-12-03)

Measured on the owner's Italian-English corpus and dictionary (11 475 words with three sentences or
more), after the owner found zucchino glossed "German-speaking Swiss" and sfiga taught as `luck`.
Each warning sign was counted and a sample of each read by hand; the ones that were nearly always a
wrong translation became rules of the build (`lib/wordsense.py`, `lib/wordpack.py`):

| Sign | Before | After | The rule |
|---|---|---|---|
| A sense of two words cut to one (sfiga `luck`, cavia `guinea`, melo `apple`, vecchiaia `old`) | 324 | 30 | `wordsense.phrases`: a part of a sense line of two to four words is one translation wherever the sentences write it (in order, one other word allowed between), in at least half the sentences that hold its leading word (`PHRASE_SHARE`). The sentence's hit is the phrase as written. |
| A corpus translation another word of the sentence accounts for (novello `beach` from spiaggia, cucchiaino `tea`, battesimo `name`) | 613 | about 140 | `explained`: dropped where, in at least half its sentences (`EXPLAINED_SHARE`), another word of the source sentence names it: a rarer word by its dictionary senses, one of the commonest hundred (`EXPLAIN_RANK`) by its own confirmed translations, whose dictionary names everything. The word's own senses, and a compound's base word's, are never explained away. |
| A gloss no sentence uses, from a marked sense only (zucchino, Swiss slang) | — | — | `first_gloss`: such a sense gives no gloss; a plain one is taken where there is one. Marked here also means colloquial, informal, or a place's tag (Switzerland), besides lookup's tiers. |
| A gloss that is a dictionary note ("compound of the infinitive inviare with le") | 2 754 unconfirmed glosses | 1 877 | the compound's gloss is its base word's first plain gloss (`base_of`, `base_gloss`) |

**Grammar is left out** (the owner, 2026-12-03: "articles and prepositions are not useful, we can
just remove those"), `_Builder.grammatical`, for every language: every word with an `article`
entry; a word with a `prep`, `postp`, `particle` or `contraction` entry unless a translation with
sentences is one the dictionary names and is not one of the gloss language's own articles and
prepositions (`_GLUE`, English: of, to, in, at, from, than …). Among the commonest hundred
(`GRAMMAR_RANK`) that translation must come from a content word's entry (noun, verb, adjective,
adverb, number, pronoun) with two sentences at least, and a word written in kana alone is a
particle: their translations are noise (a `but`, per `do`, に `see`). So senza `without`, sotto
`under`, dopo `after`, più `more`, だけ `only`, بدون `without` stay; di, a, da, in, con, per, su, the
articles and al/alla/dei, は の を に が で, را به از با go (Italian 32 words, Japanese 88, Persian 42).
A corpus translation that is itself a gloss-language preposition ("than" for più) is dropped where
the dictionary names another.
**Since a0.8.5 a preposition its own line names is taught** (the owner's aim in the function-words brief,
2026-12-18, reverses the rule above for these): where a translation with sentences is a small word a closed-class
line of the word names (`Translation.small`: با *with*, برای *for*, English *with* "con"), the word stays. Articles
still go, and so does a particle no sentence translates (را).

**For a common word the dictionary's gloss leads** (4 December 2026, the owner's decision on the improvements
brief's 4.1: "for the commonest words the dictionary's gloss leads"). A closed-class word (`_CLOSED_POS`:
conjunction, pronoun, determiner, numeral, particle) and every word under `GRAMMAR_RANK`
(`GLOSS_LEAD_RANK`, `gloss_leads`): its translation is among the gloss language's commonest words (*und* is
"and", which every English sentence holds), so the corpus cannot name it, and what the corpus did name led:
*und* "between", و "number", یک "boy", من (Arabic) "make", English *and* in Italian `andare`.
`lead_with_gloss` puts the gloss first: of its parts (split at commas and semicolons, three words at most),
the one most of the word's sentences write; a part the translations do not have yet is made one (on the
gloss's own line, so `dict_sense` ≥ 0), and the sentences that were unsorted or under a translation only
the corpus named, and that write it, are put under it; a sentence under another of the dictionary's senses
keeps it (من "who" is not "of" because the sentence says "of"). Then the dictionary's other senses, then
the corpus's. **Only with a meaning the sentences carry, where they carry one** (the coordinator's
correction of 4 December 2026, from en-fa's readings): where no sentence writes any part of the gloss, and
two sentences or more (`GLOSS_YIELDS_MIN`) write another of the dictionary's translations (en-ja *go*: the
gloss 鳴く, an animal's cry, in none, 行く in three) or a third of them or more (`GLOSS_YIELDS_SHARE`) one only
the corpus names (*just*: عادل "righteous" in none of its 22 sentences, فقط in 11; *oh*: the vocative اِی in
none, اوه in one of two), the gloss does not lead. A stray translation of the corpus's displaces nothing
(en-de *is*: "tun" in 6 of 32, from questions with *do*, leaves werden first), nor one sentence (Hindi कर:
"tax" in 1 of 33 leaves "hand"). And where more than half of the word's sorted sentences write a
translation the dictionary also names, two at least and twice as many as write the gloss, that one leads
(en-de *me*: mir in 24, the gloss ich in 8; the gloss is counted by the sentences sorted under it, not by
every one that holds it: 13 hold an "ich", the subject's). **A gloss is found in the sentences by its
forms** (`lead_forms`): where the gloss language is not English, the forms its own dictionary gives the
gloss word count as that word (en-it *is*: essere is in no sentence, "è" in 22; "fare", from *fa freddo*,
had led). The leading translation is written first, even with no kept sentence of its own, and read
first: `wordgen._trans` reads a word's translations in the pack's row order (it read them by count). For
such a word `first_gloss(closed=True)` also takes a line's gloss after its colon ("connecting two clauses:
and"), where it is shorter than the explanation or a list of a word or two each (Arabic من "having
partitive effect: of, some of, parts of, one of" is "of": the whole line was its gloss, and "some of" led); for every word a line that ends in a colon heads the lines under it and is no gloss (و's "expressing
two elements to be taken together or in addition to each other:" was its gloss).

**An expression of the dictionary owns its translation** (`_Builder.expressions`, `expr_keys`):
where a sentence holds a headword of two to four words that the word stands in, that expression's
sense words count as explained for the sentence, so orologeria is not `time` ("bomba a orologeria",
a time bomb), luna and miele not `honeymoon` (luna di miele), pupazzo not `snowman`, verde not `broke`
(al verde), grado not `able` (essere in grado), favore not `please` (per favore). On Italian it drops
86 corpus translations, nearly all such; a word whose only translation came from an idiom falls back
to its dictionary gloss (favore "favour"). Spaced scripts only (an unspaced one has no word edges to
match). Tried first and dropped: "a candidate beside the same explained word" -- Tatoeba repeats its
sentence frames ("Tom has studied French"), and it took 500 good translations with the bad.

Left for later: an idiom the dictionary does not list (cognizione `track` from "perdere la
cognizione del tempo") is still taken.

### A meaning is earned (a0.8.5, rules 5)

The owner met Persian عده *edde* shown "Number, woman": "woman" came from one sentence that holds "woman" anywhere
in its translation, the word of a dictionary line that EXPLAINS the meaning ("waiting period upon a woman after
her marriage has ended…"); "Number" from a sentence whose "Number One" is شماره's. Four rules of
`lib/wordsense.py`, each on its own constant:

- **A. A line names its glosses, not the words of its explanation** (`RULE_EXPLANATION_HEAD`, `read_part`,
  `line_names`). A line is read part by part (commas, semicolons, a spaced slash; brackets out). A part of at most
  `GLOSS_WORDS` (2) content words, or of at most `PHRASE_MAX` with no word that opens an explanation, is a gloss:
  its words name the meaning, as before. A longer part is an explanation and names only its HEAD, the words before
  the first that opens the rest (a closed word, an adverb in -ly, a participle, an -ing after the first word,
  `_EN_OPENERS`): "mat woven of rushes" names *mat*, "waiting period upon a woman…" *waiting period* (a phrase).
  A part that opens with such a word ("Having small…", "one of the seven…", "not having eaten…") names nothing,
  nor does a head that is a verb's -ing ("taking off from fright") or a definition's GENUS (`_EN_GENUS`: person,
  thing, act, place, name, kind…: "a person who is guilty of…"). The synonym table widens a gloss, never a head.
  English only: every dictionary Parseh fetches writes its senses in English, and another gloss language's
  lines come from translation tables. Chosen by reading the 177 translations of the owner's fa-en pack that came
  out of an explanation and a sample of the gloss-led ones.
- **B. A dictionary meaning is found at the word's place** (`RULE_MEANING_AT_WORD`). In a sentence the alignment
  speaks of, a meaning the dictionary names counts (in `find`) and sorts the sentence (in `assign`) only where it
  is among the words the alignment gives this word, or is a phrase of the line written whole ("fountain pen").
  Found elsewhere in the translation it is another word's, the word's own dictionary words included. A sentence
  the alignment says nothing of (a rare word, a dictionary's example, a pack built without alignment) is read
  whole, as before. The alignment is the pack's own (IBM Model 1, through English for a pair without it), or the
  sentence model's where it is installed and used (D of the sentence-model brief). **Only where the lines are the
  gloss language's own** (`find(at_word=...)`: fa-en, tr-en, a pack whose dictionary is written in the language it
  glosses in). A translation table's words (en-it) and a bridge's (fa-it) are found anywhere in the sentence, as
  before, and marked `whole` (C then keeps them on one sentence too): read on en-it, B there left out three right
  meanings for each wrong one (*focaccia*, *notevole*, *polvere da sparo*), where on tr-en it halved the wrong ones
  and kept the right.
- **C. One sentence is weak** (`RULE_ONE_SENTENCE`, `one_sentence`). A meaning that is not the word's first and
  rests on one sorted sentence is kept only when it is a gloss of the dictionary itself (kind `gloss`: not a
  head, not a synonym, not the sentences' own) and the alignment does not put it at another word (a sentence
  the alignment says nothing about counts as found at the word, as in B: en-it aligns 83,288 of its 726,946
  pairs, and reading that as "elsewhere" dropped *stivale* for *boot*, *pascolare* for *graze*). Otherwise the
  sentence is unsorted (it reviews the word, never introduces it) and the meaning is not written. Counted in the
  build's rule counts as "one sentence: meaning left out".
- **D. Shown as the dictionary writes it** (`RULE_SHOWN_DICTIONARY`, `dictionary_spelling`). A meaning the
  dictionary names is shown in the line's spelling (`Translation.spelled`): the part whole where it is the word
  alone, its bracket kept where the word has several lines ("number (of people)"), a leading article or "to" off
  as the gloss that leads has always had it. A meaning only the sentences name keeps their spelling, in lower
  case in English unless it is "I" (its one sentence wrote "Number One"; a name is never such a meaning).

What is left as it is: a closed-class word is no translation, so عده's "some" and "several" (عده‌ای) are not
found and those sentences stay review-only.

Each meaning's kind is kept in the pack (`meaning.kind`, below): `gloss`, `head`, `synonym`, `corpus`, `table` or
`name`.

### A function word's own meaning (a0.8.5, rules 5)

The owner's fa-en taught در *door, lid* and never *in*, می *wine*, و *two* and *numbers*, جان *life, John*. a0.8.4
made the rule that no meaning is one of the gloss language's small words (E2 below); its one exception is here.

- **A. A closed-class line names its small word** (`RULE_CLOSED_SMALL_WORDS`, `read_part(closed=)`,
  `find(closed_lines=)`, `wordpack.closed_lines`). A line of a closed-class entry (a preposition, postposition,
  conjunction, determiner or article, pronoun, particle or auxiliary: `_CLOSED_LINE_POS`) whose part is only small
  words of the gloss language, at most `CLOSED_SMALL_WORDS` (3) of them, names them: در's "at, in, inside, within"
  names *in*, و's "connecting words to each other: and" *and*. Such a meaning (`Translation.small`) is kept by the
  sorter's rule against the commonest words, and still needs the sentences: the alignment must put it at the word
  (B above), so را, which no sentence translates, earns nothing. A content entry's line never names one: a content
  word is never taught "the" or "of". It is its own unit when it is another entry's (در *in* apart from *door*), and
  the meaning with more sentences comes first.
- **B. The gloss after the colon** (`RULE_COLON_GLOSS`, `colon_gloss`). Wiktionary writes a function word's lines
  as an explanation, a colon and the gloss ("connecting two clauses: and"); the explanation named و *two*, *clauses*
  and *numbers*. The part after the colon is the line; a line that ends at its colon names nothing
  but a short heading (below). Only where the explanation has two words and the gloss at most `PHRASE_MAX`.
- **B. A name is a name** (`RULE_NAME_APART`, `NAME_CAPS`). A translation the tables confirm that the sentences
  write with a capital (0.8 of its places inside a sentence) is a name (kind `name`): shown with its capital (جان
  *John*) and never one unit with a meaning (`units`), so a card of جان *life* never reviews *John*.
- **C. A piece written apart is its word's** (`RULE_PREFIX_APART`, `joined_words`, `prefix_free`). Persian writes
  the verb's prefix می, نمی apart from its verb («می توانم»), and the endings ها, ای, ام… apart from their word
  («گربه ای»). The corpus's pairs were already read as the reader reads them (`joins`); a book's chunk, a dictionary's
  example, a pivoted pair and a sentence nobody translated were not, and so «مَن می دانَم» was می *wine*'s. Now every
  sentence is read so: a chunk's words are joined as the pairs' are (its length still the words as written), and a
  word that is such a piece keeps only the sentences where it stands free («تا مِی خوریم», «ای برادر»). The forms
  decide (the two joined are a form the lookup knows, `lookup._joined`, or reach an entry, `peel`); the analyzer does
  not (below). Where the reader does not join (هوشمندانه ای: the dictionary does not know the word before), the
  builder does not either. Turkish *mi* is left alone. Every other language of the registry was looked at.

- **The second round** (after the reader's notes on the full fa-en):
  - **A closed-class usage note's gloss** (`usage_glossed`): به's lines are "Expresses the indirect object: to; for";
    a line opening with a usage word (`_USAGE`) named nothing, so به was taught nothing. A closed-class line with a
    gloss after its colon names that gloss.
  - **A preposition is a word to learn** where its own line names its small word (`grammatical`, above).
  - **A line that is one word alone** (`RULE_ALONE_WORD`, `alone_word`) is the dictionary's whole gloss: it names
    the word though the index counts it noise (یک *one*) and keeps it though it is one of the gloss language's
    commonest (چطور *how*, Turkish değil *not*). Never an article or a preposition alone.
    **A verb's "to" is set aside** (a0.8.11, `RULE_ALONE_TO`, English): "to go" is one word alone, and so is the
    first word of a line that opens with one ("to come, move closer"). Left out as common words, *go*, *know*,
    *want* and *say* were in no deck's verbs: gitmek "to go" was taught as *lead* and *pass away*, जाना as *be lost*.
    In the public Hindi deck 23 words change, all of them verbs that gain their first meaning.
    An article is set aside the same way (थोड़ा "some, a little").
  - **A gloss with its explanation after a colon** (`RULE_HEAD_EXPLAINED`, `colon_gloss`, a0.8.11) names by the gloss: हम
    "we: first-person plural personal pronoun, plural of मैं" is *we*, and *through, via: used in indicating ...* is *through*
    and *via*. A heading in the word's own writing is no gloss: Japanese's pages in kana ("校長: principal") name what
    follows it, on 7,569 lines. The last of a list loses its "or" ("a means, method, or trick").
  - **Common words say a gloss only together** (`RULE_GLOSS_WHOLE`, `first_gloss`, a0.8.11): şey is shown as "thing", not
    as "uh, you know", whose *you* is in every other sentence.
    *be*, *have* and *do* push no first line out (شدن "to become", never its "to be").
    The dictionary's first line is held to it too: رجل is "man", not "to go on foot" (*go*); *bir* "one", not "briefly, for a
    minute". Of the public decks' words 888 change in Arabic, 201 in Turkish, 194 in Persian, 45 in Hindi; 150 read blind: 88 better, 27
    worse, the wrong ones 40 before and 10 after. A line counts by its best part, not by all its parts together (देना was "to
    lay (eggs), give birth to"). To ask the other lines for a part whole too was read blind as well, and is worse (120: 41
    better, 52 worse): a long line is seldom in a sentence whole.
    The part of speech written with the word (the tapped word's panel, the word's page, which words its wrong answers come
    from) is that meaning's entry's (`RULE_POS_OF_GLOSS`, `shown_pos`): رجل "man" is a noun, where its first entry is a verb.
    Tests: tests/test_words_own_verbs.py.
  - **A short heading line** (`COLON_HEAD_WORDS`): a line ending at its colon whose first part has at most three
    words names it (رفیق "a companion:", بلند شدن "to rise, in particular:"); only an explanation names nothing.
  - **A particle whose first line is a note on its use** (`RULE_USAGE_FIRST`, `grammatical`, a0.8.11) is grammar unless
    one of its meanings has three sentences or is that first line's: Turkish *mı*, "used to form interrogatives", was a
    card, "once". Test: tests/test_words_own_verbs.py.
  - **No stray small word** (`RULE_RARE_SMALL`, `rare_small`): a small word that is not the first meaning, on fewer
    than `RARE_SMALL_N` (3) of the word's drawn sentences where the first has `RARE_SMALL_RATIO` (10) times as many,
    is no meaning; its sentences are unsorted (و *by*, the oath's line; ما *me*).
  - **A name the gloss dictionary writes so** (`find(capital=)`, `gloss_capital`): a capitalised translation is a
    name only where the gloss language's dictionary has that spelling as a headword or a form of one (John, India,
    Poles); "the Tablet of …", "the Killer" are common nouns written as titles (لوح, آدمکش). Without that
    dictionary, as before.
  - **A compound's sentences with their joins** (`multis`, `pivoted_compound`): a sentence is kept for a compound
    when its other words are within the compound's band, read as the reader reads them (`rejoin`, `joined_words`).
    Once most نمی are joined, نمی and توانم alone counted as rare, and «نمی توانم … تحمل کنم» was lost to تحمل کردن.

### Which word went where: word alignment (2026-12-03, the owner: "by helping with the translator")

`lib/wordalign.py`, used by `_Builder.align_pass` / `aligned_for` and `wordsense.find` / `assign`.
A language written without spaces reads its pairs' words from `tok` 900 pairs at a time (a0.8.11): `tok` has no index by
pair, and one reading a pair was the whole table each time (Japanese: 150,000 pairs, 2.2 million rows; the alignment took
hours, now 75 s). Test: tests/test_words_build_reads.py.
IBM Model 1 trained by EM in both directions over each word's best `TRAIN_PER_WORD` (8) pairs,
seeded by the dictionary (a compound's base word's gloss seeds it too); a link both directions agree
on, grown to neighbouring gloss words, then any word left unlinked takes its likeliest free gloss
word. Pure Python (a device has no numpy); training pairs are held as arrays of ids and let go after
training; every sentence, trained on or not, is aligned when the word is built.

What it changes:

- **Two views of a sentence.** A translation a dictionary sense names is still confirmed, counted
  and assigned on the whole translation ("fountain pen" for stilo stays whole). A translation found
  only in the sentences must be aligned to the word: `beach` is spiaggia's, not novello's.
- **A phrase the alignment keeps whole** is a translation (cognome `last name`, not `last`), where
  it recurs; it takes in its own words as variants. Pronouns, auxiliaries, prepositions and the like
  (`_EN_CLOSED`; other gloss languages: the commonest words) come off its ends, and are never a
  sentences-only translation on their own ("wouldn't" for vinto); demonstratives stay (questi `these`).
- **A form another headword also has** (chiese: churches, and chiedere's "asked"; sole: sun, and the
  feminine plural of solo): that headword's senses explain a translation away -- only where the
  word's own meaning, one the two do not share, is in its sentences. fiori (whose own entry is the
  suit of clubs) keeps `flowers`; venduto keeps `sold`.
- A word linked to nothing in a sentence (a rare one the model knows too little of) counts that
  sentence whole, as before; a rare word (`ALIGN_SAMPLE_BELOW`) has its wider sample aligned too.

Measured on the owner's data against the build before alignment: Italian 852 of 14 769 leading
translations changed (read by hand: mostly better -- sfiga `bad luck`, cavia `guinea pig`, cognome
`last name`, stilo `fountain pen`, vivo `alive`, chiesa `church` not `asked`; a few worse, costa
`Meat` where its sentences are costare's), 129 words lost every translation (nearly all junk: aiutarci
`us`, saputo `you'd`); Persian 39 of 2 524 changed, Japanese 1 435 of 20 316 (about two better for
one worse). Cost: Italian 27 s / 254 MB → 46 s / 458 MB, Japanese 30 s / 277 MB → 66 s / 666 MB.
So a build leaves alignment out (`has.aligned` 0) with less than `ALIGN_MIN_FREE_MB` (1 000) free,
or under `ALIGN_MIN_PAIRS` (2 000) training pairs, where a model learns nothing.

Measured under a device's limits (one core, a 1.5 GB address-space cap, on this computer's i9-12900K):
Italian 48 s at 460 MB, Japanese 92 s at 666 MB, both finished. A phone's core is two to four times
slower, so a phone builds Italian in about two to three minutes and Japanese in three to six; a
real phone is the owner's to try.

### The analyzer only says which of a word's entries a sentence uses (decided 2026-12-04, 2026-12-11, 2026-12-18); Persian's spoken pass is a candidate (decided 2026-12-10)

A pack is built the same whether Settings → Linguistic analysis has installed an analyzer or not, for
every language, Persian included, **but for three tables**, each the analyzer's reading of a sentence and nothing
else: the sound of the words a sentence's transliteration line leaves unread (the owner, 2026-12-11:
`_Builder.readings`, the table `reading`; "The transliteration line reads more words", under Generating), the line's
choice among a word's sounds (a0.8.5: `choices`, the table `choice`), and the role a word is read in (a0.8.5, the
function-words brief: `roles`, the table `role`; `has.roles` its count, and the pair's page says the pack was built
with the analyzer). The analyzer files no sentence and makes no meaning.

**Why it files nothing (2026-12-18).** The function-words brief asked the builder to file by the analyzer's reading
(در read as a preposition never *door*, می read as a prefix never *wine*, a proper noun the name). Measured on the
owner's fa-en with UDPipe's Persian model (Seraji): در is ADP in 30 of 30 sampled sentences whose translation says
*door* (3 of the 4 the pack filed there), جان NOUN where it is *John*, می NOUN both where it is the verb's prefix
written apart and where it is wine. So the alignment and the forms file, and the reading is kept only where it
agreed with that filing: for a word with entries of more than one part of speech, at each place, once
`ROLE_TRUST` (0.8) of `ROLE_MIN` (3) or more of its filed sentences agreed (`_UPOS_CLASS` maps the reading to the
dictionary's labels); for a word the pack does not teach whose dictionary has one class (را, a particle), once
(`at` −1), where the reading confirmed it. At a place the pack filed under another entry no row is written (UDPipe
reads the door's در ADP in 20 of 20 sentences that say *door*: «او در را بست»), so the cloud never calls the door a
preposition. A device reads `role` from the pack and needs no analyzer.

**What the tapped word's cloud says of it here (a0.8.5, the function-words brief D; `wordspage.look_word`,
`_filed_here`, `_say_here`, `_no_translation`).** With the sentence and the tapped word's place, the pack's `sent` row
whose form covers the place (a scan of `sent` by its text, about 10 ms on a full fa-en pack) gives:
- `here`: the meaning the pack filed the sentence under, first among the entry's meanings; the page marks it *Here*
  and lists the others under **Elsewhere it also means**. Without such a row (a sentence the pack does not keep, no
  sentence), the pack's order — the commonest first — and no claim.
- `role`: the `role` row at the place, in the dictionary's words (`wordsound.pos_said`: "a preposition"); the page
  says **Here: a preposition.** Nothing is guessed without a row.
- `no_own` (a word the pack does not teach with a `role` row for its spelling): **را has no translation of its own:
  it is a particle, which the translation says by the order of its words, or not at all.**
- A piece written apart (C): where the covering row's form is of several words and its key one word (`_apart`:
  «می دانم» under دانستن, never a compound such as تماس گرفتن, whose tap keeps its own rules), a tap on either piece
  opens that word first, `pieces` lit, and `one_form` says **Here می دانم is one word, written in two pieces: a form
  of دانستن.** Before the answer, a piece of the word asked stays closed.
An entry that says something of *here* is drawn even where the dictionary's block says every meaning of it (the
review's "said once" keeps the block alone otherwise). The pair's page says in one line whether the pack was built
with the word analyzer (`pack.analyzer.used`, from `has.roles`; `analysis`: whether the language has one and this
computer has it). Held by `tests/test_words_function_words.py` (`Tap`), `tests/words_funcwords.mjs` (computer and
phone, light and dark) and `tests/app_words_funcwords.mjs` (every form of the app, a device with no analyzer and no
dictionary).

Held by `tests/test_wordpack.py`, `NoAnalyzer`: the fixtures' packs built with a stand-in analyzer made available
and without have the same rows in every table but `reading`, `choice`, `role` and `has.roles` (Italian, German,
Catalan: `reading` too; Persian: that one too, as no Persian sound is read by its analyzer; Arabic: the same words
unread, the stand-in's readings in it), a build of Italian, Persian and German in a Python of its own never loads
the analyzer, and no module of the build names it outside `readings`, `ezafes`, `choices`, `roles` and
lib/wordsound.py's reading of an answer. The second evaluation measured it before it was taken out: −8 to +6 usable words of
levels 1–3 a pair, the same named checks passing, builds one to eight times longer. What stays is a
collection's own analysis: a treebank sentence's lemma (`solo.ana`) still says whose a shared form is
(`whose`). The reading help's analyzer is untouched.

The reader's spoken pass (`lib/spoken.py`, the colloquial normaliser, which is no analyzer and ships with Parseh)
was kept out of the builder by the same decision of 2026-12-04. The owner reversed that part on 2026-12-10 (the
Words evaluation, `fixes.md` 27: بهت and نشیم taught as the words the affix rules happened to reach): a Persian form
the dictionary does not hold is first asked of the spoken pass, and its reading is the form's word before the affix
rules peel endings (`spoken_entry`, `peel_rest`, `RULE_SPOKEN_CANDIDATE`, default on). It is asked only for such a
form, and never for one the door's own name test takes for a name: the pass was wrong on names and misspellings
in translated text. A form the dictionary holds (بهت, its own page "consternation") is still the dictionary's and
its sentences'.

**The reading is a guess, so each sentence has to say it** (a0.8.8, `RULE_SPOKEN_NAMED`, `keep_to_meaning`): a sentence
whose form only the spoken pass reads as the word is kept for the word where its translation names one of the word's
meanings, and left out where it names none, as a sentence of a form that is another headword's too already was. In a
pack whose dictionary lacks تو, «من و تو آمدیم.» ("You and I came") stood under در "in" with no meaning; the fault came
in with the spoken readings themselves (a0.8.3). A full dictionary has تو, and showed it on names and rarer words
(بوساک "Boussac" under بساک "anther"). Measured on a Persian-English pack built on 2026-12-29 from the collections alone
(no book or video): 5,961 translated sentences were reached by a spoken reading and 4,294 of them named no meaning. Of 60
drawn at random from the 3,964 the rule took out (seed 20261229; a development sample, read by the model that wrote the
rule), 49 were wrong readings, 9 right ones with a free translation, and 2 could not be told. The word itself in another
keyboard's letters (تباهي for تباهی) is no guess and is not asked (`spoken_guess`; that build still asked it). The affix rules' readings are not asked this: they are grammar, and in Turkish most of theirs
with no meaning named are right (a free translation). Packs built before are called behind (`PACK_RULES` 8), only for a language
with spoken rules: Persian today.

### A sentence goes to a meaning only when its translation supports it (lane C, a0.8.1, workstream 3)

The owner's Persian pack taught باشه "OK" on *کرده باشه* ("may have done"), شد "be" on *باز شد* ("it opened"),
داشتم and دارم "be", and marked only دوست of *دوست داشتن*. Followed on his pack (`fa-en.words.db`, built
2026-12-06, read only):

- **Where the sentence's own translation stopped being read.** The builder did read it: `wordsense.assign`
  found no "OK" in "I doubt if he had ever once thought of it before" and left the sentence UNSORTED (`trans`
  `''`); `choose` kept it all the same (`KEEP_UNSORTED`, five a word), as a sentence of the spelling باشه. Then
  `wordgen._meaning_here` gives an unsorted sentence of a word with ONE translation that translation ("an
  unsorted one carries a meaning only when the word has a single translation"): the meaning choice asked "OK"
  of it. So the meaning was settled for the spelling at the study page, not for the spelling in this sentence.
  All five sentences of باشه in the pack were unsorted; its seven "OK" replies were short (4–5 words) and lost
  to the longer unsorted ones, since an unsorted sentence counted towards the three that close the short ones.
- **The fault is general** for a word of one translation, in every language: its unsorted sentences are shown
  with that meaning (fa-en levels 1–3: 820, 2,006 and 3,583 such sentences; en-it 660, 1,174, 1,441). A word
  of several translations is not asked a meaning on an unsorted sentence.
- **شد and دارم "be" came from the translation read too simply**: "be" was a dictionary line of both (شدن's
  second, داشتن's "to be (doing something)", which Wiktionary tags `auxiliary`), and every English helper
  ("they ARE separated", "I AM proud", "I AM going") named it. شدن had be 167, become 82; داشتن have 226,
  be 67. And شدن's "be" led because it had just over twice become's sentences (`lead_with_gloss`).
- **دوست داشتن was known and drawn wrongly**: the dictionary has it with 30 forms, but `multis` looked only for
  the headword and the first three form rows written together (a spelling with marks, a romanization, the
  present stem دوست دار), never دوست دارم and never دوستت دارم or دوست ندارم. It found no sentence, so it is no
  word of the pack, and its sentences went to دوست as "like" (41, a translation only the corpus named) and to
  داشتن as "be".

What the builder does now (`_Builder.keep_to_meaning`, after each sentence's translation is read and before
the sentences are chosen; one rule for every language, nothing named for Persian, no analyzer):

- **A form that is another word's too.** A sentence whose translation names none of the word's meanings,
  while its form is also, in the dictionary's form rows, a form of another one-word headword (`form_also`: not
  an archaic, poetic, literary or alternative spelling), is left out for the word (`another word's form`); a
  word of the word's own dictionary lines counts too, function words included (essere's "to be" in "I am
  very tired", not as a helper). It
  is not given to the other word: forms are not grouped (decided 2026-12-04). باشه keeps its replies, with
  "OK" in their translation; the verb's sentences go.
- **A helper of another verb.** `wordsense.helper_keys(dst)`: the English words that stand in a translation
  only as helpers (be + -ing / a participle / *to*, have + a participle, do + *not* or a subject). A
  translation that is one of them is not found there (`assign`), and a sentence whose only reading was such
  a helper is left out (`a helper of another verb`). A dictionary line tagged `auxiliary` is no meaning to
  teach (`senses_of` skips it); its gloss word ("be") stands for that helper. A pack of English learned
  reads its own sentences the same way (*have* in "I have eaten" is not taught as *avere*). Only English is
  described: it glosses nearly every pack; another gloss language is read as before. So داشتن is "have" and
  *دارم می‌روم* teaches it nothing; شدن's "be" keeps only the sentences where "be" is no helper, and "become"
  leads.
- **Inside an expression.** A word standing as a piece of a dictionary expression in a sentence
  (`in_expressions`) leaves the sentence to the expression, unless the translation names a meaning of the
  word's own that the expression does not have (`inside an expression`): *باز شد* is باز شدن's, *دوست دارم*
  دوست داشتن's, and دوست keeps "friend" only.
- **Expressions found by their words.** `expression_list`: a headword of two to four words, and a one-word
  headword whose form rows hold its pieces apart (a separable verb: anrufen's "rufe an"; never a verb's own
  form with its helper, as کرده است). Each is found where its pieces' WORDS stand in order (any form the pack
  groups under each piece: دوستت is دوست, ندارم داشتن), at most `MULTI_GAP` = 4 words between two (`seq_at`),
  every multi-word form row read. A find that is not one of the dictionary's spellings written together
  (`BY_KEYS`, or apart) is kept only where the translation names the expression (`expression not in the
  translation`). A separable verb whose infinitive no sentence writes is a word of its own.
  A tense of several words whose participle the pack gives to another word (गाड़ी है, of गाड़ना "to bury", where गाड़ी is
  "car") counts only where the translation names one of the verb's meanings (a0.8.11, `RULE_OWN_TENSE`,
  `own_tense_unnamed`): सोच रहा हूँ "I am thinking" stays सोचना's. In the public Hindi deck 23 verbs no sentence held left,
  and 30 changed sentences. Tests: tests/test_words_own_verbs.py.
- Measured on the owner's pack, each kept sentence put to the rules as `keep_to_meaning` reads it (no pack
  built from the real corpus, so no sentence that would take a freed place is counted): `another word's form`
  leaves out 1,216 of the 3,572 sentences of the 363 level 1–3 words concerned (95 · 123 · 145 a level; 46
  words would fall under three before any refill): باشه's five, بره (رفتن's "let her out"), بیا (آمدن),
  مرده (مردن), گذشته (گذشتن), روی (روی دادن), and loose translations of grammar words (با, در, که).
  The light verbs, sentences kept / in a dictionary compound / of those naming none of the verb's meanings /
  kept after: شدن 16 / 5 / 0 / 12, کردن 10 / 9 / 4 / 2, زدن 7 / 3 / 3 / 4, دادن 8 / 3 / 3 / 5, گرفتن
  17 / 7 / 5 / 12, داشتن 16 / 9 / 4 / 10 (داشتن's remaining "be" goes with its auxiliary line); the
  dictionary has 84, 448, 63, 68, 37 and 28 compounds of each, 51, 283, 31, 48, 25 and 10 of them words of
  the pack; the pack has 94 words of several words at levels 1–3 (996 in all). Turkish's dictionary has 228
  compounds in *etmek* and 48 in *olmak*, found the same way (no Turkish pack is on this computer to count);
  Hindi has no data here; Japanese する compounds (178 headwords) are written as one word and not handled.
  Italian *sale*: 425 of its 438 pairs say "salt", 6 "goes up / rises": the real it.db lists no form row of
  salire for it, so those six stay unsorted under *sale* (the fixture, with the row, is held). Turkish *yüz*:
  hundred 468, face 92, swim 4, the swims left out by yüzmek's imperative rows.
- Then a word left with fewer than three sentences falls under the rules the pack had (a later sentence
  takes its place, or the word alone); nothing new. `meta.has.left_to_meaning` counts the sentences each
  rule left out, `has.spans` the sentences with pieces.

**Which words of a sentence are the card's** (the contract for the study page's marking, a later step after
lanes C and D merge). `sent.at`, `sent.len`, `sent.form` stay the card's place, what a cloze blanks and asks: the
whole expression where its words stand together (باز شد, دوستت دارم), else its FIRST piece ("rufe" of "rufe dich
morgen an"). The `span` table lists EVERY piece where the card is more than one word: one row per piece, `at`
and `len` in `src` characters, as `at` is. `wordpack.spans(pack, sent_id, at, len) -> [(at, len)]` reads them in
order, and gives `[(at, len)]` for a sentence with no rows and for a pack built before the table. The page
must: mark every piece of `spans()` as the asked word (each in the colour `_asked` gives one word), treat the
pieces as one thing in the cloze, the tap and the feedback, and never offer a piece as a harder word (the
builder already keeps them out of `help`). `word.multi` is 1 for an expression of several headword words; a
separable verb (anrufen) is `multi` 0 with pieces.

`PACK_FORMAT` stays 3: the table is additive and every reader asks for it (as for `help`), so a pack built
before keeps working, and one built now is read by a0.8.0 as before. Instead `meta.rules` (`PACK_RULES` = 1)
says the rules a pack was built by: a computer calls a pack of older rules behind
(`wordjobs._behind`: "it was built before Parseh kept each sentence to the meaning its translation gives"),
so its page offers *Build it again*; a device gets the rebuilt pack with the sync.

Not done: Japanese and Chinese expressions (`multis` runs for a spaced language only, so 勉強する is not
found as one); a gloss language other than English has no helper table. (`wordgen._meaning_here` giving an
unsorted sentence of a one-translation word that translation was closed on the page side, lane F: see "A compound
on the study page".)

Tests: `tests/test_wordpack_meaning.py` (باشه, باز شد, دارم می‌روم, دوستت دارم and دوست ندارم, German anrufen …
an, Italian sale, Turkish yüz; each failed on the builder before).

### Measuring the packs (`tests/words_eval/`, the evaluations of 4 December 2026 and after)

The evaluations of a0.8.0 were made with these, and a later one measures with the
same code (a changed measure is said in its report):

* `tree.py` makes a throwaway tree that copies a checkout's `lib/` (the code measured: `lib/` finds
  its tree by its own path) and links every downloaded file of a data tree, so several trees build
  at once and never write over each other; `--own` copies a file a lane rebuilds.
* `prelude.py`, run inside a tree, fetches what Settings would: WordNet, ARASAAC, the dictionaries,
  the frequency lists, the corpora.
* `measure.py <tree> <code> <gloss> <out>` builds one pack with `wordpack.TRACE` set. Each step
  that turns a sentence away from a word counts it under its name (`wordpack.STEPS`: length, band,
  harder word unknown, pivot of another band, out of the pool, harder word
  without a meaning, same sentence again, cap per translation, not placed, near-duplicate, taken out
  at the end, and for the sentences with no translation solo: another band, solo: a word not known,
  solo: a form another word shares, solo: no meaning to show); `TRACE` is `None` in Parseh, where each hook is one comparison. It writes, per level:
  usable words (three sentences or more, and with translated sentences only); the words short of
  three split into *not in the data* (their forms, as the pack joins and pivots them, are in fewer
  than three of the corpus's sentences) and *lost to the rules*, with the named steps; the short
  words' classes (a name, an interjection, a letter or affix or piece of the list, a word of another
  script, a word); sentences by source; harder words per sentence; size, seconds, peak memory. And
  `<pair>.sheet.md`, the first 100 words of level 1 with their gloss, main translation (marked
  where the dictionary names it) and first sentence, for a person to read.
* `compare.py` gives how many main translations word alignment changes (two packs, off and on).
* `expect.py` checks `expect.json`: the words the improvements brief names, each with what must be
  true after it.
* `run.sh <tree> <out>` measures the fifteen pairs one at a time (`PAIRS` picks others;
  `--align-both` adds the comparison), then runs `expect.py`.

## Sentences from outside Tatoeba (`lib/outside/`, lane E)

Workstream 6 of the improvements brief. Phase 1 is the readers: each yields its pairs
(`outside.Pair(src, dst, ref, credit, group)`) or its sentences (`outside.Solo(text, ref, credit,
words)`) with every check of its section, and counts what it takes and what it leaves out by reason
(`outside.Counts`: `taken`, `left out: <reason>`, notes). Phase 2 (below, *Into the corpus, the pack and
the pages*) puts them in the corpus.

The package is `lib/outside/`, not `lib/collections/`: `lib/` is first on `sys.path`, and a package
named `collections` would hide Python's own.

Every reader fetches from a fixed address and checks a SHA-256 written in the code (a GitHub commit,
a Hugging Face commit, a file of Facebook's), or, where the store gives no digest
(the OPUS object store), the size and the ETag (Mizan's zip, fetched whole, its SHA-256 too). A file that does not match is refused and deleted.
The User-Agent is `lib/project.py`'s (`Parseh/<version> (+<repository>)`), never a person.

| Reader | Collection | Fetched | Licence | Gives |
| --- | --- | --- | --- | --- |
| `covost.py` | CoVoST 2 (fa, ca, ar both ways with English) | Parquet files of `fixie-ai/covost2` at a fixed commit, read in parts; the authors' own TSV files | CC0 | pairs, group 0 |
| `storybooks.py` | African Storybook (Global Storybooks) | three commits of `global-asp`, `sbc-source`, `asp-source` as codeload archives | CC BY 3.0 | pairs page by page, group 0 |
| `storyweaver.py` | StoryWeaver (Pratham Books) through `global-asp/pb-source` | one codeload archive | CC BY 4.0 | hi-en pairs page by page, group 0 |
| `globalvoices.py` | Global Voices from OPUS (v2018q4) | link files whole; the English zip read in parts | CC BY 3.0 | pairs, group 2 (4 where both sides name a translator: pivoted) |
| `mizan.py` | Mizan from OPUS (v1), Persian with English | one Moses zip of 59 MB, whole, read a line at a time | CC BY 4.0 | pairs, group 2 where English is learned, 3 (`outside.TRANSLATION_STUDIED`) where Persian is |
| `commonvoice.py` | Common Voice's sentence collector (`server/data/<lang>/sentence-collector.txt` at a commit) | one file per language | CC0 | sentences, solo group 2 |
| `treebank.py` | UD 2.19 PerDT, Seraji, AnCora | three CoNLL-U files each at the tag's commit | CC BY-SA 4.0 / CC BY 4.0 | sentences with each word's lemma and part, solo group 3 |

### Reading a file in parts (`outside/httpparts.py`)

`Remote` is one file object over HTTP ranges, for both the English Global Voices zip (366 MB, of which
only the stories linked are read: its central directory, 13.9 MB, then each member checked by its
CRC-32) and CoVoST's Parquet files (whose rows hold the recordings). The first request is
`Range: bytes=0-0` without following redirects: Hugging Face's 302 carries `X-Linked-ETag` (the
SHA-256) and `X-Linked-Size`, which are checked against the code before any byte is read; a server
that answers 200 to a range is refused. `allow(ranges)` restricts what may be fetched: a read outside
the allowed ranges returns zeros and is never sent. For CoVoST the allowed ranges are the last 8
bytes, the footer, and the column chunks of `sentence`, `translation` and `file`, taken from the
footer; a footer whose wanted chunks overlap another column is refused. Without that guard pyarrow's
own coalescing pulled audio bytes in (found in the first trial run, held in memory only; the test
`test_no_recording_crosses_the_line` fails without the guard).

Where pyarrow is missing CoVoST is left out with the reason "CoVoST 2 is left out: its sentences are
read with the Parquet library (pyarrow), which this installation lacks. Settings, Updating Parseh,
adds it." pyarrow is in `environment.yml`, `lib/runtime.py` PACKAGES and on the licences page
(Apache License 2.0).

### The checks, by reader

* **CoVoST 2.** Left out: not in CoVoST's own file (the authors' TSV) · not the authors' translation ·
  empty · written by a template (Catalan only: `frases_agenda.txt`, `wikidata_sentences.txt` of Common
  Voice) · not in the language's script · the same pair again (another recording of it). Reference
  `covost:<config>:<recording>`.
* **Stories.** Left out: a story not marked CC BY (on either side) · a story with no text in the other
  language · a story whose two texts have a different number of pages · a page with no text on one side ·
  a page whose sentences do not pair and is too long to be one (a page whose sentences pair one to one
  gives one pair per sentence; otherwise the page is one pair if both sides fit) · not in the
  language's script. Reference `story:<number>:<page>.<sentence>` (`storyweaver:` for StoryWeaver).
* **Global Voices.** Left out: a story missing from the files · a story with no author named · not one
  sentence to one sentence · inside a quote · a title, headline or caption · empty · not in the
  language's script · outside the length range · the two sides do not say the same thing · the same
  pair again. Same meaning = the share of words linked both ways by IBM Model 1 (`lib/wordalign.py`)
  trained on the candidates plus the pair's Tatoeba sentences, at least `MEANING_FLOOR = 0.20`.
* **Mizan** (a0.8.4). Tatweel and direction marks taken out first (`mizan.mend`). Left out: empty · a
  fragment, not a whole sentence (English not beginning with a capital or not ending in . ! ? …; Persian
  ending in a comma, semicolon or colon) · a semicolon where a quotation mark was · not in the language's
  script · far longer than the Words door draws (`MAX_WORDS = 40`) · the two sides' lengths too far apart
  (Persian words over English words outside `RATIO = (0.5, 2.5)`) · outside the length range · the same
  sentence again (the studied side). Reference `mizan:<line>`. Credit the same for every row (in
  `coll.credit`): "Mizan (Kashefi 2018), CC BY 4.0, from OPUS", the paper as `cite`, with OPUS's thanks.
  Rank: the rule of CoVoST's translated half (RULE_COVOST_RANK) applied at the fetch: the group is kept in
  the row (`mizan.group`), so the pack needs no rule of its own.
  An English quotation mark that opens or closes nothing at the line's start or end is taken out
  (`mizan.mend_quotes`), not the sentence.
  **The checked list** (`lib/outside/mizan-keep.gz`, pinned by `mizan.KEEP_FILE`, read before anything is
  fetched; a list that does not match is refused). A machine's alignment of a novel to its translation
  pairs a sentence with the wrong one often: 17-18 % of the Mizan exercises a reader drew from the packs
  before the list. Every line the checks above keep in either direction (462,210) was checked ONCE, on the
  computer Parseh is written on, and only the result ships, one code per line of the file: `k` kept · `m`
  the meaning differs ("the two sides do not say the same thing") · `b` a word run together or split ("a
  word run together with the next, or split in two") · `-` never checked ("not on Mizan's list of checked
  lines"). No model is fetched or run on a user's computer; the fetch and the build cost what they did.
  * *Meaning:* the cosine similarity of the two sides' sentence embeddings by LaBSE
    (`sentence-transformers/LaBSE`, Apache-2.0, revision `836121a0533e5664b21c7aacc5d22951f2b8b25b`, made
    for finding translations), at least 0.60. Chosen on 300 checked pairs drawn at random and labelled
    aligned or not by a reader (Claude Opus 5.5, three batches of 100): 29 misaligned (9.7 %). Kept at
    0.50 / 0.55 / **0.60** / 0.65 / 0.70: 90 / 85 / **81** / 69 / 58 % of the pairs, misaligned among them
    5.2 / 3.9 / **3.3** / 1.4 / 1.2 %, aligned pairs lost 6 / 9 / **13** / 24 / 37 %. Over all 462,210:
    79 % kept at 0.60. Scoring them took 1 h 49 min on 16 threads of an i9-12900K, 9.5 GB at most.
  * *Words* (against Parseh's Persian and English dictionaries and frequency lists): a Persian word glued
    to a function word (از را به با در که و تا بر) whose rest is a word, "رادنبال"; two Persian tokens,
    neither among the 1,000 most frequent, that join into a dictionary word, "بلر زه"; an English word that
    is two words run together, "treatedher"; a mark between two English words without a space,
    "Hello,Harry"; an English contraction without its apostrophe, "youre". On the same 300 labels
    (77 broken: split names, stray quotation marks, run-together words) it flagged 21 of the 243 the meaning
    kept, 17 of them broken, and left misalignment at 3.2 %. A name split in two ("کار من" for Carmen) is
    not caught.
  The lines' numbers are the file's, which its SHA-256 fixes: a new release of Mizan needs a new list
  (the scripts that made it are not in the repository; the list's own head says how it was made).
* **Common Voice and treebanks.** Not in the language's script · the same sentence again. Right-to-left
  sentences that begin with their full stop are turned round.

### Measured (2026-12-04)

Word counts "in range" are 3 to the pair's ceiling (the ceilings of the measuring code: fa 20, hi 17, ar 16, ca 22, de 21, es 22, it 15,
ja 20, tr 15, zh 21, fr 21, en 15).

CoVoST 2 (bytes transferred of the file sizes, read with four parallel requests):

| Config | Rows | Bytes read | Of | Seconds |
| --- | --- | --- | --- | --- |
| fa_en | 60,839 | 5.3 MB | 1.68 GB | 79 |
| ar_en | 5,736 | 0.54 MB | 160 MB | 20 |
| ca_en | 121,314 | 15.5 MB | 4.96 GB | 164 |
| en_fa | 320,492 | 45.2 MB | 13.8 GB | 715 |
| en_ca | 320,492 | 43.0 MB | 13.8 GB | 697 |
| en_ar | 320,492 | 44.1 MB | 13.8 GB | 696 |

The three `en_*` configs name the same recordings with the same sentences in the same order
(320,492 rows each): English's side is read once per pair, about twelve minutes.

Pairs (both configs of a pair together; the same pairs serve both directions):

| Pair | Rows | Taken | Same pair again | Not in script | Not the authors' | Empty | In range (fa/ca/ar side · en side) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| fa-en | 381,331 | 251,605 (fa_en 11,235, en_fa 240,370) | 104,235 | 25,473 | 14 | 4 | 247,604 · 248,637 |
| ca-en | 441,806 | 343,558 (ca_en 79,632, en_ca 263,926) | 98,242 | 3 | 1 | 2 | 339,620 · 330,291 |
| ar-en | 326,228 | 245,598 (ar_en 5,482, en_ar 240,116) | 54,706 | 25,916 | 6 | 2 | 240,750 · 243,410 |

No row was missing from CoVoST's own file, and no Catalan sentence matched a template line. Most
pairs come from the `en_xx` side: English sentences with a translation the authors paid for.

Share of CoVoST's sentences found word for word in Common Voice's public sentence folder (measured
once, 2026-12-04, the folder at the pinned commit): fa 82.0 % (9,218 of 11,237), ca 63.9 %
(50,884 of 79,633), ar 99.2 % (5,438 of 5,482), en 74.2 % (195,953 of 264,037).

Stories (taken / in range): fa 743/693, hi 738/615, ar 349/317, ca 25/23, de 740/718, es 792/739,
it 801/677, ja 135/124, tr 764/711, zh 253/228, fr 766/722. The archives are 1.17, 0.75 and 1.47 MB;
global-asp has no English, so the English comes from sbc-source and asp-source. StoryWeaver hi-en:
137 stories in both, 110 with the same number of pages, 1,890 pairs, 1,632 in range (archive 1.68 MB);
ten stories read by hand line up page by page, though the English is free and one story's last pages
are shifted by one.

Global Voices (links read → in range → taken at 0.20, pivoted):

| Language | Links | In range | Taken | Pivoted | English read | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| fa | 9,381 | 1,993 | 1,635 | 136 | 7.8 MB | 40 |
| ca | 21,414 | 6,345 | 5,845 | 1,111 | 8.7 MB | 32 |
| hi | 2,414 | 440 | 346 | 13 | 1.1 MB | 11 |
| ar | 59,196 | 13,708 | 10,551 | 818 | 77.2 MB | 113 |

The floor was fitted on 100 Catalan pairs read by hand (7 not the same): at 0.20, 90 kept, 4 good ones
lost, 1 bad one kept. On 30 Persian pairs, 2 wrong kept and 5 good lost (Persian scores run lower).
A translated English story does name its translator (32 of the 940 English stories linked to Persian).

Common Voice (taken / in range): fa 44,088/36,779, hi 29,072/28,938, ar 57,908/53,222, ca 24,806/24,750,
en 61,514/61,314, it 3,314/3,215, de 39,447/38,759, es 13,026/11,831, fr 95,759/94,693, ja 9,467/8,872,
tr 47,781/30,088, zh 540/447; files 0.04 to 4.5 MB.

Treebanks (taken / in range): PerDT 29,033/22,048 (53 MB), Seraji 5,996/2,979 (16 MB), AnCora
16,672/6,984 (51 MB).

### Into the corpus, the pack and the pages (lane E, phase 2; brief 6.8)

**Which collections a pair has** is `outside/collect.py` `offered(code, gloss)`, in drawing order:
CoVoST 2, African Storybook, StoryWeaver, Global Voices, Mizan (the translated ones), then Mozilla
Common Voice and the treebanks (the ones nobody translated). Each entry names its licence, where it comes
from, its download and what it keeps (measured where measured: `DOWNLOAD`, `SENTENCES`, the archives' and
pages' sizes; `PAIR_BYTES = 350` and `SOLO_BYTES = 220` a kept sentence), and `why` where it cannot be had
here (CoVoST without pyarrow). A variety gets only what is written in it, and none of these is: Egyptian
Arabic gets nothing from outside. `fetch(key, ...)` runs the reader.

**The person's choice** is `corpus/<pair>.leave.json` (`getcorpus.leave_out`, `left_out`): every collection
is ticked at first; the pair's page sends the ones unticked with *Get* (`/lookup/api/getcorpus`
`{code, gloss, leave: [...]}`), and the next *Get the sentences again* starts from them.
`getcorpus.collections_for` is `offered` with `ticked`. `plan()` gives `collections`, and adds the ticked
ones' download and kept size to its own (`outside`, `outside_kept` said apart).

**The build** (`getcorpus.build`, after Tatoeba's pairs and pivots are written):

1. the translated collections, in order, into `xpair`/`xtok` (`_outside_pairs`);
2. Tatoeba's sentences with no translation (`_solo`), then Common Voice's and the treebanks' into
   `solo`/`stok` with their `coll`, `grp`, `ref` and the treebank's analysis in `ana` (`_outside_solos`).

Each sentence is held to the corpus's length range (`wordpack.lengths_from` of Tatoeba's pairs), and each
translated pair to `outside.wrong_language`: **English on both sides** (on a Latin-script language's side,
a quarter or more of the words, at least two, from `ENGLISH_ONLY`, English words no Latin-script language
of the registry shares) or **the same text on both sides** (four fifths of the words, at least two).
**Near-duplicates** are found by the sentence's folded words (`corpus.words_of`) against everything kept
before it -- Tatoeba's pairs and pivots first, then each collection in turn: "already Tatoeba's", "already
in another collection", "the same sentence again". A sentence nobody translated is kept only where one of
its words needs one (`SOLO_NEED`, as Tatoeba's). The reasons and their counts go in `coll.left_out`.
**A collection that fails never fails the pair**: its rows are removed and `meta.outside` says
`could not be had` with the reason; `meta.outside` holds, for each collection offered, `{name, state:
taken | left out by you | could not be had | cannot be had, why, sentences, seconds, read}`. The bar weighs
the translated collections 0.35 and the solos 0.05 of the build.

The credit of a story's or a Global Voices pair is kept with the row (it names its own story); the others'
is the same for every row and is kept once in `coll.credit`. `outside.origin_fields(credit)` makes it
`{name, credit, link, link_other, cite, licence}`, worded as the brief asks.

**The practice pack** (`wordpack.Build.merge_outside`) reads `xpair` through TEMP tables named `pair`,
`tok`, `df` (and `pivot`, `ptok` for Global Voices' pivoted rows) that shadow the read-only corpus's for the
build, with the outside ids moved past Tatoeba's. `lengths()` reads `main.tok`: the length range stays
Tatoeba's own. The groups (`corpus.PAIR_GROUPS`: Tatoeba, CoVoST and the stories 0, Global Voices and Mizan 2, Mizan's fa-en rows 3; `corpus.SOLO_GROUPS`: Tatoeba 1, Common Voice 2, the treebanks 3) are kept by `choose()`,
which takes the groups one after another (the long sentences, then the short, of each): **a later group
only fills a place an earlier one left open**. Outside pairs are source 1 (a pivoted Global Voices pair 4);
outside solos are source 5. The origin carries `collection`, `group`, `licence`, `credit`, `link`,
`link_other`, `cite`. `has.collections` in the pack's `about` is `{collection: {sentences, words, reached}}`:
the distinct sentences used, the words they serve, and the words that reach three sentences because of them.

**The pages.** The pair's page *Get the sentences here…* sheet lists each collection with a tick, its
licence, size and source (`[data-coll]`); unticking one lowers the download said. After, the page says
which collections the sentences came from and how many (`[data-coll-taken]`), which could not be had and
why (`[data-coll-failed]`, with *Get the sentences again…*), and which were left out
(`[data-coll-left]`). The ⓘ sheet of a sentence shows its credit and links (`[data-credit]`); the
footnote and the export say the same; the licences page (`lib/notices.py` "Words: sentences from other
collections") and the reading-help size line name each collection with its licence.

**Global Voices' aligner is trained on a bounded sample** (`globalvoices.TRAIN_MAX = 30,000` candidates and
`EXTRA_MAX = 60,000` Tatoeba pairs, taken at even steps): every pair measured when the floor was fitted
trains on all of its own. Trained on all of Spanish's (250,000 candidates, 284,000 Tatoeba pairs) the build
held 5.4 GB (2.8 GB with the sample). Spanish's Global Voices is also the largest download: 649 MB read for 215,036 pairs.

**Not checked**: whether pyarrow is in the Android app's Python. Where it is missing CoVoST is listed,
unticked and greyed, with its reason; the other collections need only the standard library.

Tests: `tests/test_outside_corpus.py` (the build, the choice, the plan, the language check),
`tests/test_outside_pack.py` (the groups, credits, the reading help, the lengths), `tests/words_outside.mjs`
(the page, driven: a fake server for Tatoeba's exports, the stories and Common Voice; a word studied from a
story with its credit), `tests/test_outside_gone.py` (a collection Words dropped: never offered, fetched,
drawn or named).

**A collection Words dropped** (one was, on 2026-12-04, after the second evaluation; it is named nowhere now): its
reader and every row of it are gone. A corpus fetched with it is a corpus whose collections changed:
`getcorpus.no_longer_offered` names what it holds that the pair is no longer offered, `wordspage.corpus_state`
leaves it out of `collections` and says `changed`, and the pair's page says so without naming it
(`[data-coll-changed]`) and offers *Get the sentences again…*. `merge_outside` reads only the rows of the
collections `corpus.PAIR_GROUPS` names, so a pack never draws one, whatever corpus it is built from.

## The sentence model: the seam between the builder and the model (a0.8.5, contract)

*Two lanes build to this: the model's runtime and its
door (A: the module below, its worker, its install), and the builder (B, C, D: `lib/wordpack.py`). The builder
reaches the model only through what this section names; a test reaches it through a made-up scorer of the same
shape. A change to it is a commit of its own titled `[a085-model] contract: ...`.*

The model is LaBSE (`sentence-transformers/LaBSE`), optional, installed and removed from the pages; it runs in a
worker process of its own environment (PyTorch, `transformers`), never in Parseh's. A device never runs it: a pack
carries what it gave.

### What the builder calls: `lib/sentmodel.py` (the door lane's)

- **`sentmodel.status()`** -> `{"installed": bool, "pin": str | None}`. Cheap: reads files, starts nothing. `pin`
  is an opaque string that changes whenever anything that can change a score or a link changes (the model's
  revision and files, the worker's code that scores, pools or rounds). The builder only compares two pins for
  equality.
- **`sentmodel.knows(code)`** -> bool: whether the model was trained on this language. `code` is the language's
  code as `lib/languages.json` writes it, a variety's included (`ar.egy`); a variety is answered as its language
  (Arabic). A language a person added that the model does not know is `False`.
- **`sentmodel.open(say=None, cancel=None)`** -> a scorer, or raises `sentmodel.Unavailable(why)` (not installed,
  the worker would not start: `why` a sentence a person can act on). It starts the worker and loads the model once;
  `cancel` is the build's (a `download.Cancelled` goes up out of any call while the worker works). The scorer:
  - **`.pin`**: as `status()` gives it, for the model actually loaded.
  - **`.score(pairs)`**: `pairs` a list of `(a, b)` sentence texts, as the corpus holds them, each side in its own
    language. -> a list of the same length: the cosine of the two sentences' LaBSE vectors (the pooled output,
    normalised), **rounded to 4 decimals**, as a float. Symmetric. The same input gives the same output on the same
    machine (the worker fixes its thread settings and its batch order does not change a result). The builder calls
    it with at most `SCORE_CHUNK` pairs at a time (its own constant) so that it can say progress, check its Stop and
    keep what it has between calls; the worker batches inside a call as it likes.
  - **`.links(items, layer)`**: word links for sentence pairs, by the vectors of the model's hidden layer `layer`
    (0 is the embeddings, 12 the last; the builder chooses it, `MODEL_LAYER`). Each item is
    `{"a": text, "b": text, "a_spans": groups, "b_spans": groups}`, where `groups` is a list, one per token the
    builder counts, of that token's character spans in its text, `[[start, end], ...]` (one span for a word, more
    for a compound whose pieces stand apart: سفارش ... دادم). The worker runs the model on each whole text, gives
    each of its word pieces to the group whose spans hold it (a piece in no group is not used), pools a group's
    pieces by their mean, and returns, for each item, `[[i, j, sim], ...]`: the pairs of groups that choose each
    other (`i`'s most similar group on the other side is `j` and `j`'s is `i`: SimAlign's "argmax"), `sim` their
    cosine rounded to 4 decimals, sorted by `i`. A group with no piece links to nothing. Deterministic as `.score`.
  - **`.close()`**: the worker ends. The scorer is also a context manager. A build that opened it closes it.
- **A made-up scorer for the suites.** When the environment names `PARSEH_SENTMODEL_FAKE` (a path to a Python file),
  `sentmodel.status`, `knows` and `open` are that file's functions of the same names; no worker is started and
  nothing is downloaded. The builder's own tests also pass a scorer object straight to the builder (below).

### The model's runtime and its door (as built, the door lane)

*Workstream A of the brief. The files: `lib/sentmodel.py` (the seam above), `lib/getsentmodel.py` (getting,
removing, the program's client), `lib/sentmodelpins.py` (every file pinned), `lib/sentmodelworker.py` (the program),
`lib/sentmodelpage.py` (Settings → Sentence model); tests `tests/test_sentmodel.py`, `tests/sentmodel_door.mjs`
(harness `tests/sentmodel_harness.py`, made-up download `tests/sentmodelfake.py`).*

- **Where.** `sentmodel/` beside `analysis/`: `runtime/` (a `venv` of Parseh's own Python), `wheels/` (only while
  they are fetched), `models/labse-836121a0533e/`, `tmp/`. Git ignores it; backups take only their own parts, so
  never it; an update leaves a folder it never shipped alone.
- **The analyzers' way, with one change.** The analyzers let pip fetch; here every wheel and every model file is
  fetched by `lib/download.py`, so that Stop, a dropped connection and a restart all resume (`.part` and sidecar),
  and the page's bar is in bytes. pip then installs the checked wheels with the network shut
  (`--no-index --no-deps --require-hashes`), and `import torch, transformers` must answer the pinned versions before
  the runtime's mark (`parseh-sentmodel.json`, with `GENERATION`) is written. The model's mark (`parseh-model.json`)
  is written after its last file. `installed()` is both marks and every file at its size; it reads files only.
- **The pins.** PyTorch 2.16.0's CPU build (`download.pytorch.org/whl/cpu`; a Mac's from PyPI) and transformers
  5.27.1 with their 40 dependencies, for Python 3.12 on four kinds of computer (Linux x86-64 and aarch64, macOS arm64,
  Windows amd64; Windows adds colorama), each file by URL, size and SHA-256. No NVIDIA library. An Intel Mac is told in
  words that PyTorch is no longer made for it. LaBSE `sentence-transformers/LaBSE` at `836121a0533e…`, twelve files
  (the BERT network in `model.safetensors`, the tokenizer, the sentence-transformers Dense layer `2_Dense/`), by size
  and SHA-256. `python3 lib/getsentmodel.py measure <torch> <transformers>` writes the WHEELS and MODEL_FILES blocks
  again; `KEPT` is measured by hand after an install from the page.
- **Measured** (2026-12-17, Linux x86-64, 24 threads, the worker on 8): the download 2.18 GB (program 282 MB,
  model 1.90 GB; aarch64 233 MB, macOS 177 MB, Windows 186 MB for the program); on disk 3,235,646,665 bytes
  (runtime 1.4 GB, model 1.8 GB); the install 69 s at ~100 MB/s; the model loads in 2.6 s; 2,000 pairs scored in
  13.7 s (~146 a second); links for 500 pairs at layer 8 in 3.6 s; the program's peak memory 1.18 GB.
- **The pin** (`getsentmodel.pin()`): `LaBSE@836121a0533e torch 2.16.0 transformers 5.27.1 worker <8 hex>`, the
  last part the SHA-256 of `lib/sentmodelworker.py`, so that any edit of the worker scores again.
- **The program.** `sentmodel/runtime/bin/python -I -u lib/sentmodelworker.py <model folder> <threads>`, one JSON
  line each way (`load`, `score`, `links`), with `HF_HUB_OFFLINE`/`TRANSFORMERS_OFFLINE` and the threads fixed at
  `min(8, cores)`. A sentence vector is the CLS of the last layer through the Dense layer and tanh, normalised:
  sentence-transformers' own `encode` agrees to 7e-8. Sentences are never padded: they run in batches of the same
  length in tokens, so a pair's score is the same alone, in a batch and in reverse order (0 of 400 differed). A
  link's group is the mean of the hidden layer's vectors of the word pieces inside its spans ([CLS], [SEP] and a
  piece across two groups are in none), and the links are the pairs of groups that choose each other, ties to the
  lower index. The program is started by `sentmodel.open()` and ended by `close()` (the last scorer of the process);
  a build's Stop kills it and raises `download.Cancelled`; Remove and Install are refused while a scorer is open.
- **The door.** Settings → Sentence model (`/settings/sentence-model/`, routes `/settings/api/sentence-model/
  state|get|stop|remove`, keys `sentmodel.get` and `sentmodel.remove`, open to any device let in as the analyzers'
  are). Its card on the hub comes after Linguistic analysis. The phone form hides the card and its place in the row
  of doors, as it hides LM likelihood's; the app mode serves no computer Settings page, and the routes refuse every
  change there. The install is a task of `lib/tasks.py` (`sentmodel-install`, manual): a restart leaves it stopped
  with **Go on**, which resumes the downloads.

### What the builder does with it (`lib/wordpack.py`)

- **`wordpack.build(code, gloss, ..., sentence_model=None)`**: `None` uses the model where `sentmodel.status()`
  says it is installed and both languages are known (the owner's default: on once installed); `False` builds
  without it, exactly as without the model installed (the pair page's tick taken off); a scorer object is used as
  given (tests). Without the model the pack is built as a0.8.4 built it.
- **Which pairs are scored (B):** the pair's pivoted pairs a rule would let into the pack (never the whole pivot
  table blindly), and the directly translated pairs that set the threshold; with C, every pair a word's sentences
  are drawn from. **Which are aligned (D):** the sentences that reach the pack and those a meaning is learnt from.
- **Where the results are kept: the corpus's own database**, written by the builder (the corpus is otherwise read
  only by it), additive tables that a fetch never writes and a fetch again simply drops with the file:

  ```
  mscore(h TEXT PRIMARY KEY,   -- the pair: the first 16 hex digits of SHA-1 of a + "\x1f" + b (UTF-8), a the
                               -- side of the corpus's language, b the gloss side, both as the corpus holds them
         pin TEXT,             -- the model's pin it was scored by
         score REAL)           -- as .score gave it
  mlink(h TEXT PRIMARY KEY,    -- the request: SHA-1 (16 hex) of a, b and the two span lists, as JSON
        pin TEXT, layer INTEGER,
        links TEXT)            -- "i-j-sim i-j-sim ..." as .links gave it
  ```

  A score of the same `h` and the same `pin` is read, never asked again; another pin is asked again and replaces
  it; a link likewise, and with another `layer`. A pair's score lives in the corpus of that pair: fa-it's pivoted
  pairs in `corpus/fa-it.db`, fa-en's direct pairs (the thresholds of a thin pair without English) in
  `corpus/fa-en.db`. Written in chunks and committed as they come, so a stopped build resumes with what it scored.
  Not synced: another computer scores for itself. A corpus whose file cannot be written (a read-only disk) is
  scored in memory for this build only.
- **The pack's `meta` `model`** (JSON; absent in a pack built before a0.8.5):

  ```
  {"used": true, "pin": "...", "percentile": 10, "threshold": 0.6123,
   "threshold_from": "direct" | "english",     -- the pair's own direct pairs, or its two English legs' (a thin pair)
   "direct_scored": 8506,                      -- the pairs the threshold was taken from
   "pivots_scored": 6973, "pivots_out": 1210,  -- pivoted pairs a rule let in, scored; left out under the threshold
   "bands": [0.55, 0.75], "short_words": 4,    -- C: the bands' edges; under this many words a pair is in the middle
   "layer": 4, "aligned": 31000,               -- D: the layer, the sentence pairs the model aligned
   "seconds": {"score": 412, "align": 233}}
  {"used": false, "why": "not installed" | "off" | "language not known: <code>" | "<Unavailable's why>"}
  ```

  `meta check` gains `"pivots_out"` (the same count, 0 without the model). What the pair page says about it is
  below ("On the pair's page").

### On the pair's page (E, as built)

The owner kept the builder as built (2026-12-18: "keep as built"). The page says what it does as measured, in a
learner's words, with no figure of one pair and no promise of better meanings.

- **The setting.** `wordstore.DEFAULTS["sentence_model"]` (True), a pair's bool in `pair.json` (it travels with
  sync, as every pair setting; only a computer reads it). `wordspage._build_work` passes `sentence_model=False` to
  `wordpack.build` when it is off, and nothing otherwise (None: the model where installed and both languages known).
- **The state.** `wordspage.state` gives `sentmodel`: None on a device (the app mode), else `sentmodel_view` ->
  `{"installed", "knows", "unknown": [language names it does not know], "page"}`; `wordjobs.pack_state` gives
  `model: {"used"}` from the pack's meta.
- **The card** (`lib/words.js`, a computer's build branch): installed and knowing both languages, the tick
  `[data-wd-sentmodel-tick]` *Build with the sentence model* and a line `[data-wd-sentmodel-note]`: what it does
  (some sentences joined through English left out, with the few words only they gave; faithful translations first;
  each word matched by the model), that the build takes about twice as long and twice the memory, and whether the
  pack here was built with it (not said for a pack fetched from another computer). Installed but a language unknown:
  one line `[data-wd-sentmodel-unknown]`. Not installed: one line `[data-wd-sentmodel-none]` with a link to Settings
  → Sentence model. The tick posts `/words/api/settings {sentence_model}` and says what the next build does.
- **Driven** 2026-12-18 with the real install, on `tests/words_shelf_harness.py`'s tree (its real builder): the tick
  on, a build's meta `model` is `used: true` with the real pin; off, `{"used": false, "why": "off"}`; the card in the
  browser and phone forms, light and dark; nothing in the app.

### The builder's side as built (B, C, D; rules 5)

`lib/wordmodel.py` holds what the builder does with the model's answers (the store, the threshold, the bands, the
spans), `lib/wordpack.py` where it does it. Every number is one named constant in `lib/wordmodel.py`.

- **Rules 5.** `PACK_RULES` is 5 for all of a0.8.5's builder (raised once, here). What 5 covers of this brief: with the
  model, pivoted pairs checked (B), faithful pairs drawn first (C), words aligned by the model (D). A pack built
  without the model is, table for table, what rules 4 built (`tests/test_words_sentence_model.py` `SameAsBefore`
  builds both on the same fixtures, the a0.8.4 tag's `lib/` in a process of its own); only meta `rules`, `model` and
  check's `pivots_out` are new. A pack of rules 4 says "it was built before Parseh's a0.8.5 rules for sentences and
  meanings" and is called behind. The lanes built after this one (meanings, pictures, transliteration) add what 5
  covers of theirs in their own sections.
- **What 5 also covers: the meanings brief** (lane `meanings`, built on 5, no raise): a line names its glosses, a
  meaning is found at the word, one sentence is weak, the dictionary's spelling ("A meaning is earned"); units by
  distance ("Units and keys"); the tables `meaning` and `dentry` ("The dictionary's entries in the pack"). So
  "SameAsBefore" now holds with those rules off (`tests/test_words_sentence_model.py` patches them): with them on,
  a pack of rules 5 built without the model is no longer rules 4's.
- **When.** `_Builder.model_open` at the start of `run` (after the outside collections are merged): `wordmodel.resolve`
  answers the seam's three questions; no model, the build is rules 4's and meta `model` says why. The worker ends
  with the build (`build`'s `finally`, `model_close`); a scorer the caller gave is the caller's to close.
- **The progress bar.** With the model the build's bar has two more stretches: the pair's translations and its
  pivoted pairs scored (the first 12 %), the pairs the words can draw scored (43–62 %); each says itself in the
  build's line ("the sentence model: checking 6,973 pivoted pairs"). Stop works inside them; what was scored is kept
  (written to the corpus every `FLUSH_SECONDS`, 120, at the end of each step and when the build ends or is stopped: a
  commit for every call cost the owner's fa-it build minutes of the disk's syncs, and one every five seconds made the
  build's own connection read the corpus again after each, 67 GB in an hour of fa-en).
- **B, `pivot_check`.** The threshold (`model_edges_from`): a sample of `THRESHOLD_SAMPLE` (4,000) of the pair's
  direct pairs, every k-th by id, of the lengths the pack takes; for a pair without English with fewer than
  `THRESHOLD_MIN_DIRECT` (1,000) direct pairs, half that sample from each of its English legs (xx-en, en-yy), scored
  and kept in the legs' own corpora; fewer than `THRESHOLD_MIN_SCORED` (50) scores: no threshold, nothing left out,
  every pair in the middle band. The threshold is the `PIVOT_PERCENTILE` (5th; the brief's 10th left out five faithful pairs for each unfaithful one on fa-en, by a reader's counts) by nearest rank. Then every pivoted
  pair of the lengths the pack takes is scored (the outside collections' pivoted pairs too), and those under the
  threshold are deleted from the build's own copy of `pivot` and `ptok` (temporary tables, as `merge_outside` makes
  them; the corpus file is not changed): they give no card, no meaning, no alignment (`align_pass`'s training,
  `bridge_pass`'s middle sentences) and no compound's find. A direct pair is never left out.
- **C, `rank_pass` and `choose`.** With the model `scan` weighs a word's pool without the group (`GROUP_STEP`), so that
  a later group's pair is not pushed out before its score is known; after `scan` and `multis`, every pair in a pool
  is scored and given its band (`band_for`: `BAND_PERCENTILES` 5th and 50th of the same direct sample as edges,
  0 the most faithful; a pair with fewer than `SHORT_WORDS` (4) words on either side, or with no score, in the middle
  band), and every pool is ordered again by band (`BAND_STEP`, 400), then group, then its score. `tatoeba()` and
  `pivoted()` carry `band` on each sentence; `choose` sorts by source, band, group, score and takes its groups by
  (band, group). A sentence with no score (a dictionary's example, a chunk, a sentence nobody translated) is in the
  middle band. Without the model every band is 0 and the order is rules 4's. The places a sentence is ranked or
  picked, all treated alike: the pool (`scan`, `push`), the training sample of the statistical aligner
  (`align_pass`'s `TRAIN_PER_WORD` best of the pool), `tatoeba()` and `pivoted()`/`pivoted_compound()` (the scores
  `choose` reads), `choose` (its groups); the card's sentence is the first `choose` keeps. Nothing is ranked at a
  fetch: a corpus row keeps its group, and no score is written into `pair`, `xpair` or `pivot`.
- **D, `align_sentence`.** With the model and the sentence as written (`src`, passed by every caller), the request is
  made from the builder's own tokens: `src_groups` finds each word of `sent_toks` in the text (its joins one group;
  a compound of `cpd_finds` the spans of all its pieces, as `align_keys` makes it one key), the translation's
  `GlossIndex.tokens` likewise; a side whose words cannot be found for at least half its tokens is left to the
  statistical aligner. The model's links replace the statistical ones (the owner's default 6), so a pair without
  English is aligned directly; the statistical aligner is still trained and answers for every pair the model did not
  align. In `per_word` the model aligns a word's first `MODEL_LINKS_PER_WORD` (8) sentences of its pool, asked in
  one call (`model_prefetch`; `model_ids` names them for `aligned_for`); the rest of the pool and a rare word's wider
  sample are aligned by the statistical aligner (by the model only in a pack that has none). Every kept sentence is
  asked again in `compounds_pass`, in batches of 256. Asking for the whole pool took fa-en 4,680 s of an 85-minute
  build (217,150 sentences). Links are kept in `mlink` and in the build's `link_cache`. The guards of
  a0.8.4 (E1–E3, no meaning a function word unless named) read the model's links as they read the others.
- **What a lane building on this can call.** `self.scoring` (None without the model); `self.align_sentence(toks, dst,
  en, finds, joined, src=...)` / `self.links_of(..., src=...)` for links whichever aligner gives them;
  `self.model_links(toks, dst, finds, joined, src)` for the model's alone (None where it cannot); `self.model_band`
  {pair id: band} and `self.pair_band(pid)`, `self.pivot_score` {pivot id: score}, `self.threshold`,
  `self.model_edges`; `self.scoring.score(corpus path, [(a, b)])` -> {`wordmodel.pair_hash(a, b)`: score} for any
  other pairs (kept in that corpus).

### Sentences fetched before a collection, or by an older Parseh (a0.8.5, the new-collections brief)

The owner's Persian–English sentences were fetched on 2026-12-07 with six collections; Mizan came in a0.8.4,
and nothing said that his sentences held none of it.

**A collection offered after the sentences were fetched** is *new*: `getcorpus.newly_offered(code, gloss, keys)`
gives the collections offered now (`collections_for`) and ticked -- neither left out by the person nor unavailable
here (`why` empty) -- whose key is in none of `keys`, the keys the recorded `outside` state names in any state and
those the corpus holds (`coll`). One the state names "taken", "could not be had" or "left out by you" is never new.

**Fetch numbers.** Each collection has one in `outside/collect.py` `FETCH_RULES`, Tatoeba's own part
`getcorpus.TATOEBA_RULES`; all start at 1. **The rule:** a number is raised by hand when a change made ONLY AT
THE FETCH alters what the corpus holds -- a new release or file pinned (a `RELEASE`, a `COMMIT`, a `FILE`'s size
and digest, Mizan's checked list `KEEP_FILE`), or a fetcher that keeps different rows. A fix that can be applied
when the pack is built is made there (`wordpack.mend_outside`, `RULE_GV_CUT`, `RULE_COVOST_RANK`: the a0.8.3
fixes) and raises nothing. `tests/test_older_downloads.py` `PINNED` ties each collection's pins to its number: a
pin changed without a raise fails, and says to raise it.

**New meta keys** (written by `getcorpus.build`; the corpus's other keys are described above):

- `tatoeba_rules`: Tatoeba's fetch number (a string); none counts as 1.
- `outside` -> each collection's entry gains `rules` (an integer) where it was taken or could not be had; none
  counts as 1 (`collect.rules_of`). So no corpus of before a0.8.5 is flagged the day this lands.

`getcorpus.fetched_older(code, gloss, state, meta)` gives `[{key, name}]`: Tatoeba first where `tatoeba_rules` is
lower, then each collection *taken* by a lower number; one left out (then or now in `<pair>.leave.json`), one that
cannot be had here, one that failed and one no longer offered is never older. `getcorpus.outside_news(code,
gloss)` reads both from the corpus on disk -> `{"new", "older"}`; Settings -> Reading help's row carries them
(`lookuppage.held_sentences`), and the pair's page reads them through `wordspage.corpus_state`.

**What the pages say.** The pair's collections note adds `[data-coll-new]` (*New since these sentences were
fetched: Mizan (CC BY 4.0, about 266 102 translated sentences, 59 MB). Get the sentences again to add it…*) and
`[data-coll-older]`, each with *Get the sentences again…*, whose sheet has the collection ticked. Reading help's
row says the same in one line each (*Mizan is new since these were built: Rebuild adds it.*), its **Rebuild**
primary. A refetch takes every collection ticked, as always, and the old file stays until the new one is whole;
`wordspage.rebuild_after_corpus` then builds a pack that is here again (one fetched from another computer too).

**Settings -> Reading help credits every source and offers the choice.** `notices.collection_credits()` is each
collection's name, licence, the licences page's sentence and the citation it asks for (Mizan's, the treebanks');
`notices.outside_collections()` (the licences page, `#outside`) and `notices.sentence_credits(code, gloss)` (the
rows: Tatoeba first, then what the recorded state took, or for a pair not yet got what its kept choice ticks) both
read it. The view's `corpus_credits` carries one per sentences row, on the computer and in the app. The row's facts
count the parts: `meta.pairs` is Tatoeba's direct pairs alone, so `held_sentences` adds each collection taken
(`total`, `parts`). **Get** and **Rebuild** always ask the plan and show the choice (the computer in the row, the
app in a sheet): Tatoeba always taken, each collection with its tick, licence, size, sentences, where it comes
from and "read by the Words door only", a new or older one marked, the download following the ticks. The get
posts `leave`, which the server keeps (`serve.py` `_reading` "get", `getcorpus.leave_out`): one choice per pair,
the pair page's.

**A device is offered no collection** (E4, driven 2026-12-17: before, a device's plan for English–Italian ticked
the stories, Global Voices and Common Voice, 212 MB against Tatoeba's 54 MB). Nothing on a device reads them --
only `wordpack.build` reads `xpair` and the outside `solo` rows, and a device builds no pack. `getcorpus.on_device()`
(`syncpacks.is_device`, the app mode) makes `collections_for` and the build take none, and `plan()` says why in
`collections_note`, which the app's sheet shows. Sentences already on a device keep working; nothing removes
their collections, and a **Rebuild** there fetches Tatoeba's alone.

**Not built:** fetching only the new or older collection into the existing file. It would be cheap for a
translated collection (`_outside_pairs` reads `done`, `texts` and `wkeys`, which a second pass would have to
rebuild from the file: one read of `pair`, `pivot` and `xpair`), less so for one with no translation, whose
`SOLO_NEED` counts depend on every sentence before it.

## Units and keys

The unit of a word is its folded headword: `cane`. After a split by translation it is the headword, a bar
and the folded translation: `cane|dog`. A key never holds a pair id, a cluster number or a sentence id.
A schedule file is named by `wordstore.file_of(key)`: the key, UTF-8, percent-encoded with nothing safe but
letters and digits of ASCII, `.json` added.

Splitting (`wordstore`): a word is one unit until the pack marks two of its translations `split` — then each such
translation is a unit and inherits the whole word's schedule at the moment of the split; the rest stay with the
word.

**Which meanings are apart (a0.8.5, rules 5; the meanings brief E; `wordsense.units`, `wordpack.units_of`).** By how
far the meanings are, not by how many sentences (before: three each, `SENSE_MIN`, still the rule with
`RULE_UNITS_BY_DISTANCE` off):

- two **forms of one gloss word** (oppression and oppressing; acqua and l'acqua; seme and semi, an ending of one
  letter): together, even from two entries — English's dictionary has an entry per part of speech, and *shop*'s
  noun (negozio) and verb ("andare per negozi") were two cards on en-it;
- meanings from **two entries** of the dictionary (words written alike: بارون *baron* and *rain*): apart;
- from **one line**: together;
- from **two lines of one entry**: together where the lists say they are near — a word one line names, brackets
  included, is on the other (the commonest words and the definitions' genus aside: عدد's "number (entity
  representing quantity)" and "quantity, figure"), one is a synonym of the other (WordNet's table, where it is
  installed: the owner's machine has none), the gloss language's own dictionary names one in the other's first
  `GLOSS_LINES` lines (summit: "The highest point of a mountain; peak"), or one is the other plus an ending or an
  elided article (oppression and oppressing; acqua and l'acqua); where the lists are silent, the sentence model,
  where it is used, compares the two lines (cosine at least `NEAR_SCORE`); else apart (دنده *rib* and *gear*). For a
  pair without English the lines are English's tables, read as English, and two tables of one English headword are
  near (rain the noun and rain the verb);
- a meaning **only the sentences name** goes with the nearest of the dictionary's by the same lists; else it is its
  own, and apart only on `CORPUS_SPLIT_SENTENCES` (3) good sentences, as every split was before (the sentences are
  all its evidence: fa-it's "fan" and "morire" for جانی were units of one sentence each).

A unit is apart as soon as it has `SPLIT_SENTENCES` (1) good sentence (after C), and a word splits when two units
are. The pack marks `split` on each such unit's LEADING translation (its first in the pack's order) and writes, in
`meaning.unit`, the leading translation of every translation of a split unit; `wordgen.unit_map` reads it and
`wordgen.members_of` gives a unit's translations. A unit `عدد|number` takes the sentences and meanings of every
translation of its unit; the whole word leaves them all. A pack built before has no `meaning` table: each `split`
row is a unit of its own, as before, and an older Parseh reading a new pack sees the leaders only (the members
stay with the whole word). The three-failures rule (`"split": "evidence"`) stays. Keys keep the contract: the
headword, a bar and a folded translation, a unit of several named by its leading one.

**A unit never holds two parts of speech (a0.8.5, rules 6; the seven-points brief B; `wordsense.RULE_UNIT_ONE_POS`).**
The meanings of a word's noun and its verb, or its noun and its adjective, are two units even when their glosses
are one family (pesce and pescare, rent's affitto and noleggiare, مشکل problem and difficult, yabancı stranger and
foreign): `units` never joins two roots whose parts of speech differ (`_POS_KINDS`: the dictionary's labels folded,
"Verb" and "verb" one kind; a meaning with none joins either). The part of speech is the dictionary entry's, or
for a bridged pair English's table's (`wordpack.meaning_pos`). A sentence goes to the unit of its part of
speech. Measured: units holding two parts of speech that both have
sentences, before and after -- tr-en 26 → 0, en-it 74 → 0, the owner's fa-en 28 → 0; what remains mixed has
sentences under one part of speech only. A word already studied that the new pack splits BY PART OF SPEECH (its
parts' kinds differ, `wordgen.unit_pos`): the part with the word's first meaning -- the translation most of its
answers were given on, else the first in the pack's order -- keeps the schedule and the history; a part of ANOTHER
part of speech starts as new; a part of the keeper's own part of speech (or of none) inherits the word's state, as a
split within one part of speech (banca: bank, bench) always did (the owner's rule, `wordstore._pos_keeper`,
`RULE_POS_SPLIT_FIRST_KEEPS`). Driven on a copy of the owner's store with a pack of rules 6: آخر keeps its three
answers on *last* (adj), *end* (noun) starts new; پیش keeps them on *ago* (adv), *ahead* (adv) inherits its state,
*front* (noun) and *with* (prep) start new. **The card and the word's page say the part of speech** where a word is studied as two
(`wordspage.pos_label`, the exercise's `pos_label`: the dictionary's word, *noun*, *verb*; nothing for a word of one
part of speech): beside what is asked on the card, beside the part's name on the word's schedule.

**What happens to a word already studied** when a rebuild changes its units (driven on a copy of the owner's
store): a split the new pack no longer supports is merged back into the whole word, which takes
the state with the newest answer, as before; a split part whose translation is now a member of another unit
(`عدد|figur`, now in `عدد|number`'s) is merged into that unit's schedule, which takes the newer state of the two,
the part resting `retired: "merged"` with its history kept; a word the new pack splits is split at its next
showing and each part inherits the whole word's state (by part of speech, the rule above). No answer is lost: every history stays in its file. A whole word left with only unsorted sentences rests
(`retired: "split"`); a part reviews in the production direction with unsorted sentences too. While a
split word has parts, its parts and the whole are one word for the day: after one of them is answered the
others are held (`_held`, passed to `srs.queue(buried=…)`) and the day's counts are made over every file,
the rested ones included, so one answer is one word due, never three. Or on evidence: when a word's last three answers on one
translation's sentences all failed while the other translation's passed, that translation becomes a unit
(`"split": "evidence"` in its file). A split the pack no longer supports is merged back: the whole word takes
the state with the newest answer.

## Generating (`lib/wordgen.py`)

`wordgen.make(pack, unit, sched, cfg, known, seed, direction=None, avoid=()) -> dict`:

```
{"markdown": ":::exercise …\n:::", "form": 1..8, "direction": "production"|"comprehension",
 "answer": "the form as written", "accept": [folded answers], "near": [folded synonyms],
 "graded": "auto"|"self", "hint": {"first": "c", "gloss_hit": "dog", "picture": pid|None},
 "sentence": ref|None, "trans": folded translation|"",
 "origin": {"source": "tatoeba"|"wiktionary"|"chunk"|"pivot"|"solo"|"dictionary"|"pictogram"|"added",
            "says": "plain words", "licence": "CC BY 2.0 FR", "tatoeba": [{"no", "by", "lang"}],
            "via": "fra", "mid": "…", "book": "…", "place": "…", "entry": "…", "added": "2026-12-03"}}
            -- wordgen.origin_of adds `name` to each Tatoeba sentence and `via_name` (a language by its
            -- name, the middle's from MIDDLE_NAMES: "through German", not "through deu"), keeps a chunk's
            -- `kind` (book | video: "your own video") and writes its place as people count ("line 2,
            -- chunk 1"); a Tatoeba `by` of null is an author the corpus did not keep
```

`wordgen.judge(code, accept, near, typed) -> "right"|"typo"|"near"|"wrong"`: folded as the dictionary folds
(`lookup._fold(lookup._bare(…))`), typo = one edit away and counted as wrong.

`wordgen.judge_detail(code, accept, near, typed) -> {"verdict": …, "spelling": bool}` (a0.8.3, fixes.md 13
`fold`); `judge` is its verdict alone, so the a0.8.2 study page keeps working. Both sides are also folded as a
keyboard writes them (`judge_fold`, `RULE_FOLD_KEYBOARD`): NFKC (full-width letters), one apostrophe, and ONE
TABLE PER LANGUAGE (`KEYBOARD`): Persian ي ى ك → ی ک, Arabic ی ک → ي ك, German ä ö ü ↔ ae oe ue, French
œ æ. `make` accepts besides (`script_twins`): a Chinese answer in the other script (a form of the pack of the
answer's length) and the kana of a Japanese answer (`kana_of`, lib/words.py's reading; none on a device without
the analyzer). **Right, mind the spelling** (`RULE_FOLD_SPELLING`, `SPELLING`, `ACCENTED`): an answer right
but for the accents of fr es ca it de tr en, the hamza's seats, ة for ه or ى for ي (Arabic; Persian the seats
and ة), the nukta (Hindi) or Turkish's dotless ı is `{"verdict": "right", "spelling": true}`: it counts as
right, and the page says "Right — mind the spelling" with the answer as written. Order: right, near, right
but for the spelling, near but for the spelling (near), a spoken twin (near), typo, wrong. `found_in` (recall) folds as `judge_fold`.
**A spoken twin is "another word is wanted"** (a0.8.3, fixes.md 15 `spoken-near`, `RULE_SPOKEN_NEAR`, on):
`spoken_twin` -- Persian by the tables the reader's spoken pass reads (`spoken_formal`: a word's row of
`lib/lang/fa.spoken.words.tsv`, a verb's forms through `lib/spokenverb.py`), both ways (کارخونه typed for
کارخانه, یک typed for یه); Turkish by the rule for -yor (`_tr_spoken`: geliyom for geliyorum). No other
language has such tables: nothing changes there. The judge door answers it with `"spoken": true`
(`judge_detail`), and the page says what it is -- "The same word, spelt as it is said or as it is written: type it
as it is spelt here." -- never "another word"; a `near` of either kind is drawn as a second try (`.dk-result.near`,
the text's colour), never in the error's red (the phase-2 review's A 2).
The dictionary's own fold (`lookup._fold`) is unchanged: the pack's keys are made with it.

As built (lane D):

- `cfg` is `wordstore.settings(code, gloss)`: the settings plus `lang` and `gloss`. `unit` is a key or
  `{"key", "exclude": [translations split off into units of their own]}` (the whole word then leaves their
  sentences). `avoid` is the blocked list: never used. **The sentence is drawn along one list** (a0.8.5,
  "Your own books first", below: `_pick_sentence`, `sentence_order`): not shown lately first; his own books and
  videos, then the collections a person translated, Wiktionary, pivots, sentences with no translation; the sentence
  at place *i* with weight `PICK_FALL ** i`. Until a0.8.4 it came from the most trusted source the unit had, his
  books after every Tatoeba pair (`RULE_PICK_DRAWN` off).
- **The trust order** is the list's order: a translated sentence is drawn more often than one with no translation,
  Tatoeba's more often than a later collection's -- never always.
- **A sentence with no translation** (source 5): forms 1, 2 and 5 only (`s["source"] < PIVOT` for forms 3 and
  4: build the sentence and the full sentence never use one). The meaning choice's answer is `_meaning_here`:
  the sorted meaning, else the dictionary's gloss for a word of one sense; an unsorted sentence of a word of
  several meanings asks no meaning choice. Bank cloze and typed cloze carry the word's meaning as the cue
  where the translation would be: `ex["cue"]` (the sentence's own meaning, else every translation the word
  shows, else the dictionary's meanings) and the prompt "Complete the sentence. The word means: …". A new
  word is introduced from such a sentence only when its `origin.sense` is "one". `origin_of` says "A sentence
  a person wrote on Tatoeba, with no translation: the meaning shown is the dictionary's", with the number,
  author and licence (a later collection's credit, link and cite in the `[^o]` note).
- `lowest_source` below 6 holds back the word alone (rank 6), below 5 also the sentences with no
  translation: forms 6, 7 and 8 are never made below 6, and a word
  with no sentence of an allowed rank gives `None`; `wordstore._new_candidates` leaves such words out of the
  new words (`_Pack.with_source`). A word added by hand with a meaning the learner typed keeps its gloss card
  (form 6): that meaning is the learner's, not the dictionary's.
- `pictures` false takes the pictogram off forms 1, 2 and 5 (the hint) only: forms 7 and 8 stay.
- **A card shows only a picture of the meaning it teaches** (a0.8.5, `RULE_PICTURE_BY_MEANING`, `PICTURE_AGREE` =
  (2,): as written only). `_pictures(pack, key, …, unit)` keeps, of a pack with `agree`, the rows whose `agree` is in
  `PICTURE_AGREE` and whose `meant` is a meaning of the unit asked (`unit` its leading translation, `''` the word's own
  unit, None the unit of the word's leading meaning: the word's page, another word's picture in a choice or a match);
  a row not compared (`agree` -1) passes, as a pack built before does. So the four picture types, the hint and the
  picture after the answer show only such a picture, and **a word with none is not asked by picture** (`_can`): it
  keeps its other exercises. A picture of another translation is shown only on the word's page, under that meaning:
  `picture_meanings(pack, key)` gives `{trans: [pictogram]}` and `entries(pack, key)["meanings"][i]["pictures"]` carries
  it (the page drawing it is the Your words lane's). In a choice among four pictures (`_distractors`, `right_meant`)
  and in a match, **no two pictures picture one meaning** (`picture_meant`) and **no wrong one is a picture of the word
  asked**, of any of its meanings (one of its own pictograms, or a picture of one of its translations).
- **A hint picture only for a word of one meaning** (a0.8.3, fixes.md 5 `picture-per-meaning`): a word's
  pictograms were stored per word, not per meaning, so a word with two or more translations in the pack has no
  hint picture on forms 1, 2 and 5 (`RULE_HINT_ONE_MEANING`, on); its picture exercises (7, 8, a match) keep
  it. Rule (b), `RULE_HINT_GLOSS_MEANING`, off: in a pair glossed in English, no hint beside a sentence filed
  under another meaning than the dictionary's first line's (`trans.dict_sense` 0). The guide no longer says
  the hint picture tells the sense apart.
- **The order of a word's pictures** (a0.8.3, fixes.md 6 R, `RULE_PICTURE_ORDER`, on; no picture is removed by
  it): `_pictures` orders by the word's spelling as written, a type that fits, the word as the picture's first
  keyword, then the number -- from the pack's optional `pict` columns `spelled`, `fits`, `first` (INTEGER 0/1,
  written by the builder where it has them), else, with no such columns, the spelling and the first keyword from
  ARASAAC's words installed on this computer (`picture_entries`); with neither, a0.8.2's order (`names`, then the
  number).
- The matched gloss word (`sent.hit`) is highlighted on form 1 and on form 2 while hinted: bold in a
  left-to-right gloss, and in a right-to-left gloss (one `{rtl}` run, where bold is not read) the line becomes
  one segmented colour run, `[[before[hit]{crimson}after]]` (`_glossline`). The page's Hint offers the
  gloss word only when the line shows neither.
- A wrong meaning is never one the asked word's own dictionary line names (a0.8.11, `_named`: Hindi मत, "not, do not", had
  "not" among its wrong answers); and a word that is no verb and that its dictionary gives as "do not" is shown "don't",
  never "do" (`wordpack.says_do_not`, `wordsense.shown_forms(negative=)`), on the sentences whose translation has it
  (`assign(negative=)`: there "do" is everyone else's helper, and the sentence counted for no meaning). Tests: tests/test_words_character_page.py. Two answers that
  differ only by the apostrophe's shape are one (`wordgen._option`).
- Distractors (`_distractors`): similar rarity (a window of 200 ranks, widened when short), the same topic,
  the same part of speech where known. A mature word's (form 5, and form 1 with typed answers off) are
  harder: the same part of speech first, then the words that look most like it (`difflib` ratio of the
  folded headwords, in tenths) with the same topic worth 3 tenths. Measured on the real it/fa/ja packs, 400
  mature words each: look-alike ratio of the distractors 0.30 → 0.60 (it), 0.26 → 0.56 (fa), 0.04 → 0.27
  (ja); same part of speech 95–97% → 98%.
- The result also has `"footnotes"` (the definition lines `[^o]: …` and, with a pictogram, `[^p]: …` in
  ARASAAC's words — what a deck item keeps beside its markdown, so **Copy into a deck…** is
  `decks.add_item(markdown, footnotes, origin)`), `"unit"`, `"judge_lang"` (the language `accept` and `near`
  are in: the gloss language for a meaning typed or chosen) and `"word"` (`key`, `head`, `level`, `rank`).
  `None` when the word is in neither the pack nor the learner's own words.
- `"label"` (`label_of`): what the exercise asks, which the study page sets over it in place of the renderer's
  subtype name — "Choose the missing word" (1), "Type the missing word" (2), "Build the sentence" (3),
  "Translate the sentence" (4), "Choose the meaning" (5), "Type the word" / "Type the meaning" (6 typed),
  "Recall the word" / "Recall the meaning" (6 flip), "Type the word for the picture" / "Name the picture" (7),
  "Choose the picture" / "Choose the word for the picture" (8). The word a prompt asks about is marked as the
  meaning choice marks it, in colour inside one target run (`_asked`), in every language.
- The options of a bank or a choice are one set (`tidy_options`): no end punctuation, and a capital lowered
  where most options start lower-case (never in German, whose nouns have one; never an acronym or a single
  letter) — no option stands out by its look.
- Pictures are named `images/arasaac-<id>.png`, the name the studio gives a pictogram it copies
  (`lib/pictograms.js` NAMED), so the block parses as any exercise and a deck copies the file. **The door's
  page serves that name from `/studio/arasaac/<id>.png`.**
- Syntax per form: 1 `fill-blanks`, `text: [… [[w]] …]{tl}`, `- [w] [form]{tl}` and three `- [ ]` rows (a
  distractor in the answer's inflection where its form table has one); 2 the same with `answer-mode: typed`
  (`hint: first-letter` while learning), one `- [w]` row per accepted answer; 3 `construct-sentence`, one
  `- [n] [token]{tl}` per word, 2 to 8 of them (`BUILD_MAX_WORDS`); an unspaced script (Japanese, Chinese)
  is cut into segments as its corpus was (`build_pieces`: lookup's longest match on the dictionary's forms, or
  the pack's `form` table on a device without the dictionary; punctuation joins the piece before it; unknown
  characters of one script join), rejoined with nothing between them, and "short" counts segments, which are
  what the corpus counts as words; 4 `translate-sentence`, `text:` the gloss
  sentence, a `- [x] [translation]{tl}` row for every human translation of it: the word's own sentences with
  that gloss sentence and the pack's `alt` rows for it (`wordgen._alternatives`; none for a pack without the
  table), deduplicated by their folded text; 5 `single-choice`, the
  word marked in colour inside its `{tl}` sentence (a segmented colour run,
  `[[before[word]{crimson}after]]`, since bold is not parsed inside `[…]{tl}`), the right answer the meaning
  that sentence carries (`_meaning_here`: its sorted translation, else the shown form, else the dictionary's
  gloss for a word-alone card), no distractor any translation, meaning or gloss of the same word; 6 typed: `fill-blanks` typed, `text: [[[w]]]{tl}` (production) or
  `text: [[w]]` with the meanings as rows (comprehension); flip: `flashcard` vocab (`direction: reverse` for
  production) with `reading`/`transliteration` from the dictionary; 7 typed: form 6's block with `image:`;
  flip: `flashcard` vocab with `front-image:` the pictogram, `front:` the question, `back:` the word and
  `notes:` its reading or transliteration; 8 `single-choice`, four pictures as `![…](images/…)` rows,
  or one `image:` and four words.
- `sent.origin` (written by the builder) is read for `tatoeba` (`[{"no", "by", "lang"}]`), `via`, `mid`,
  `book`, `place` and `entry`; wordgen adds `source`, `says` and `licence` from the sentence's rank. A
  sentence the learner typed has the ref `own:<sha1 12 hex>`.
- `cfg["pictured"]`: the pictogram ids on this computer (`wordstore.gen_cfg` adds
  `arasaacsearch.pictured()`); a picture not among them is never shown, and the `[^p]` credit names every
  pictogram shown. None means unfiltered (tests).
- The target sentence's reading or transliteration (the specification's modifiers), forms 1, 2 and 5, for a
  language not written in Latin letters, unless `reading` is `off`: `sentence_reading(code, text, blank)` ->
  `{"reading", "translit"}`, fields `reading:` / `transliteration:` (the renderer: docs/studio-exercises.md).
  `sentence_tokens(code, text)` gives each word's reading and sound: lib/words.py's proposal for Japanese
  (kana) and Chinese (pinyin, its transliteration), else the dictionary word by word (`look_up`, each hit's
  `translit`, the form's own sound); [] where neither is here (a device without them: no line). **A word's
  sound is its own** (a0.8.3, fixes.md 3 `translit`; `own_sound`; since a0.8.5 the line shows the most plausible
  of a word's own sounds and keeps the others on it: "The transliteration line", below): a spoken form's own sound where
  the spoken pass gave one; a gap (`…`) for a word reached by taking an affix off (`kind` "affix": نکرد was
  printed `kard`, "did"; `RULE_TRANSLIT_PEELED_GAP`) and for a word that is not its headword and has no
  romanisation of its own (هستند was printed `budan`, "to be"; `RULE_TRANSLIT_LEMMA_GAP`); both on. The
  dictionary side: a form whose first row has no romanisation takes a later row's, never one in a register the
  language refuses (`roman.refuse` in `lib/lang/fa.ipa.json`, the Dari letters; `translit.form_sound`,
  `RULE_FORM_SOUND_LATER_ROW`), and a bare row no longer makes a form its headword (`lookup._hits_for`,
  `RULE_OWN_ROW_IS_HEADWORD`): بودند is `budand`. Japanese: a piece that is exactly a key of `alone` in
  `lib/lang/ja.words.json` takes that reading (私 alone is わたし; SudachiPy's lexicon has three pronoun
  readings of it and picks わたくし, and nothing in it tells the everyday one: a table, not a rule). A cloze's
  words that overlap the blank are one gap (`＿＿`, `___`): the line never says the answer. A
  transliteration knowing fewer than two words in three is not given. Forms 3 and 4 have none: it would give
  the order or the answer away. **The line reads more words** (a0.8.3, the owner's answers of 2026-12-11): below.
- **The transliteration line reads more words** (lib/wordsound.py). A word `own_sound` leaves a gap is read, in this order, by (1) the analyzer's reading the
  pack keeps for that word of that sentence (`pack_readings`, the table `reading`; `RULE_TRANSLIT_PACK_READINGS`),
  made at assembly where the language's analyzer was installed, so every install the pack reaches draws the same
  line and an exercise never waits for an analyzer; (2) **the closed table of affix sounds**
  (`wordsound.affix_sound`, `affix_sounds` in `lib/lang/fa.lookup.json` and `ar.lookup.json`;
  `RULE_TRANSLIT_AFFIX_SOUNDS`): the word taken apart by the table alone (three affixes at most, one prefix), the
  shallowest way that reaches a form whose own sound the dictionary holds (a headword, or a form row with its own
  romanisation: the present stem ده `dah`), that sound with the affixes' sounds put back -- نکرد `nakard`,
  می‌دهد `mi-dahad`, نیروها `niruhā`, بيتها `bayt-hā`, والشمس `wa-š-šams`. Only through an entry the lookup found
  the word under, where it found one (پست, a word with no sound, is not پس `pas` with -at put back); two sounds at
  that depth, or a sound the table cannot say there (an enclitic after a vowel; a ی after a vowel, the ezafe's
  glide or the indefinite, written alike), leave the gap. Persian's ezafe is said only where it is sure
  ("The ezafe", below; a0.8.4); without it a word written with its glide, نیروهای, keeps its gap (a sound
  without the ی is a word whose last letter is not said, and the evaluation's check counts it so); Arabic has no case endings (a hyphen stands where the case vowel before a
  pronoun is not said: bayt-hā; Arabic's -ī and -ka/-ki joined the table in a0.8.5, below). (3) Otherwise one gap `…` at the word's place, distinct from the answer's `＿＿`/`___`; the study page
  puts a title on it (`words.js` `markUnread`, `[data-wd-unread]`: "A word not read: neither the dictionary nor the
  analyzer gives its own sound."). The two-in-three rule stays. Japanese, Chinese and Hindi are untouched (their
  line does not come from here, or has no table).
  - **The analyzer's reading** (`wordsound.analyzer_readings`; only Arabic: `reads_by_analyzer`). Farahidi gives a
    candidate's vowelled form (`Candidate.vocalized`) and its clitics; the sound follows letter by letter
    (`vowelled_ar`: vowelled Arabic is written as said; held against the Arabic dictionary's own pairs of vowelled
    form and romanisation, 1,262,288 of 1,267,777 single words give exactly its sound, the rest loanwords whose
    vowels the script does not write) with the case vowel left out, at the end as at a pause (`ar_pausal`:
    kitābun > kitāb, madrasatun > madrasa) and before a pronoun (bayt-hā; a verb keeps its own vowel there:
    katabahā). A reading is taken only where the analyzer chose the word by the sentence (`CONTEXTUAL`) and every
    candidate of the lemma it chose sounds the same; `wordsound.READING_FIRST_CANDIDATE` takes the first candidate
    instead. Persian is not read by its analyzer: UDPipe gives a lemma and features and no vowels, so a sound is
    the dictionary's stem with the affixes' sounds -- what the table does already; counted on the Persian pack, the
    analyzer would read at most 9 % of the unread words the table leaves.
  - **At assembly** (`_Builder.readings`, `wordpack.RULE_READINGS`; a language with a table of affix sounds only):
    every sentence of the pack, its words neither the dictionary nor the table reads (`wordgen.unread_words`) into
    `reading`, with the analyzer's reading where it reads one. The pair's page says, for such a pack, how many of
    its sentences keep a gap, and for Arabic built without the analyzer that installing it (Settings → Linguistic
    analysis, linked) and building again reads more (`wordjobs._unread`, `[data-pack-unread]`; a computer's page
    only). A device adds nothing: its line is drawn where it was before. `PACK_RULES` stays 3 (raised for the
    sorter's rule B the same day): a pack of rules 2 is behind, and has no `reading`; its line has the table.
  - Tests: `tests/test_wordgen_a083.py` `Readings`, `VowelledArabic`, `StandInAnalyzer`, `PairPageLine`;
    `tests/test_wordpack.py` `NoAnalyzer`; `tests/words_readings_page.mjs` (the study page at a desk and at a
    phone's width, the pair pages).
- "Mature" is Anki's: a review interval of 21 days or more. `reading`: `cards` (on the cards), `always`
  (also after a meaning choice), `off`.
- `judge`'s `near` holds the synonyms (`syn`) and the word's other forms: right, but another word is wanted.
- **The ezafe** (a0.8.4; `wordgen.ezafe_sound`, lib/wordezafe.py). Persian
  only, and its varieties. The line writes it after the word's own sound as the books' romanisation does (docs/lang/fa.md):
  `-e` after a consonant, `-ye` after a vowel (ketāb-e xub, xāne-ye man, sedā-ye mard). It has two sources, and the
  line's rule holds for both: a wrong sound is worse than a gap.
  - **Written signs** (`RULE_TRANSLIT_EZAFE_WRITTEN`, on): a kasra (U+0650) at the end of a word or on its own after
    it (دنبال ِ منی: the lone kasra is not printed), ۀ (U+06C0), or ه with the hamza above (U+0654). Sure; in the
    owner's fa-en pack 1,538 sentences carry one. Drawn where the line is made, with no analyzer, so every pack on
    every install has them, the app's included once it pins a0.8.4. A ۀ word is read through its ه (خانۀ: خانه
    `xāne`, then -ye), and where the dictionary's own sound of it already runs the ezafe on (درباره `darbāreye`,
    from its IPA) it is said once: darbāre-ye. A kasra on a ی after ا or و is the glide, sure: جایِ jā-ye (the
    dictionary's جا `jāy`, its IPA's optional glide, loses its y there).
  - **The parse** (`RULE_TRANSLIT_EZAFE_PARSED`, on: the builder fills the table; `RULE_TRANSLIT_EZAFE_SAID`, OFF in
    a0.8.4: the line does not read it, see the check by reading below): where the Persian analyzer (UDPipe, `persian-seraji`) is
    installed on the computer that assembles the pack, the builder parses each sentence once (`wordezafe.parsed_ezafe`)
    and keeps the places where a word takes the ezafe in the table `ezafe (src_h, at)`: `src_h` is
    `wordgen.sentence_hash(src)` as for `reading`, `at` the offset in `src` of the END of the word that takes it.
    The line reads them (`wordgen.pack_ezafe`) and a word whose end in the sentence is one of them takes it; a word the
    dictionary reads as one with the next (a fixed phrase, آب انبار) is not split by it. Additive: no rise of
    `PACK_RULES` or of the format; a pack without the table is drawn without it, and an older Parseh ignores it. Old
    packs get it when they are assembled again; nothing starts by itself.
  - **The rule over the parse** (`wordezafe.ezafe_ends`, checked against the model's own parses of the corpus): a
    NOUN, PROPN, ADJ or PRON takes the ezafe when a word after it depends on it as `amod`, `nmod:poss` or `nmod`, that
    word a NOUN, PROPN, ADJ, PRON or NUM with no `case` of its own (an nmod with an adposition is a prepositional
    phrase). The chain: the head and its modifiers, each with its own dependents, follow one another without a gap,
    and the last word of every piece but the last takes it (xāne-ye bozorg-e pedaram); the chain stops at the first
    piece that does not follow on. Never across a punctuation mark; never on a word whose last part is a clitic the
    parser split off (پدرم); never on the indefinite (ه‌ای, ـیی, a ی after a consonant its lemma has not); never on a
    superlative (ـترین), which stands before its noun; never before an adjective that is the last word before a copula
    (کتاب خوب است, "the book is good", which the model often parses as amod), nor a noun or adjective that is the last
    word before a verb (به پلیس گزارش کرد: a light verb's noun the model parses as nmod); never through بعد, قبل, پیش
    (یک سال بعد). `flat` makes none: the model gives it to a name (علی رضایی, said without it) as well as to شهر تهران
    (said with it), so it is missed rather than guessed. ها or های written apart after its noun (مرغ های) is that
    noun's: the model makes it a word of its own.
  - **The guards from the first check** (a0.8.4; each from a line the first reader counted wrong, on the model's own
    parse in tests/fixtures/ezafe_sample_parses.json). None before: an adverb said twice (دوان دوان); an adjective
    after به نظر; a suffix written apart (لعاب دار, نفت خیز, کج کاران); a piece holding a verb the model read as a
    noun (طول می کشد, بهبود نیافت); a comparative with از (بالاتر از); a time with بعد / قبل / پیش (سال بعد); a
    noun after a counted unit (چندین جلد سفرنامه). None on: a number (صد دانشجو); a verb read as a noun, or the
    stem after می written apart; an adverbial phrase (`advcl`, `advmod`: در آخر); a plural in -ات with the
    indefinite (حرکاتی). Each turns a wrong ezafe into a missing one; none adds one.
  - **The ی after ا or و** (صدای, نیروهای, مرغ های, دانشجوی, خانه‌ی) is the ezafe's glide or the indefinite -i,
    written alike: it is taken for the ezafe only where the parse says so, and then the word is said without it, with
    -ye (sedā-ye, niru-hā-ye). Without the parse it stays what it was (a gap, or the dictionary's sound of the word).
  - **A gap stays a gap** (never `…-e`), and **the answer's gap** (`___`) never carries one: the word before it keeps
    its own. A word with both a written sign and the parse takes it once, and a sound that already ends in it (the
    dictionary's خانهٔ `xāne-ye`) is not given it twice. Forms 3 and 4 have no line.
  - **The check by reading** (D): a low-effort reader counted right, wrong and missing ezafe on 100 lines of a real
    pack: 160 right, 32 wrong, 31 missing (16.7 % of what the parse adds wrong). After the guards a fresh reader
    read 100 new lines of a pack assembled again: 158 right, 28 wrong, 31 missing (15.1 %). Over one in ten both
    times, so a0.8.4 ships the line without it (`RULE_TRANSLIT_EZAFE_SAID = False`); the table is still made and
    travels in the pack.
- **The transliteration line** (a0.8.5; the owner reversed "its own
  sound or nothing": «با این کار احساس می‌کنم کنارت هستم.» printed `… mi-konam … hastam.`, کنار having four
  entries, kenār three times and konār, the jujube tree). `RULE_TRANSLIT_CHOICE` and `RULE_TRANSLIT_SPOKEN`, on.
  - **The candidates** (`wordgen.word_choice`): every sound of THIS VERY FORM -- the dictionary's own for each
    entry it reached the word under (`own_sound`, whose guards stay: نکرد is never `kard`, هستند never `budan`),
    the table of affix sounds' compositions through each of those entries (`wordsound.affix_ways`: کنارت
    `kenārat`, `konārat`), and the analyzer's reading the pack keeps. A sound the dictionary writes as two
    (`lī / liya`) is its first; one sound written two ways is one reading (`wordsound.same_sound`: Hindi's
    `hameṁ`, `hamẽ`).
  - **The choice** (`wordsound.choose`), the first that decides: (1) the studied entry -- the exercise's word in
    colour is the meaning taught (the pack's `meaning` table, `studied_entries`); (2) the analyzer by the
    sentence -- the pack's stored choice (`pack_choice`), else, on a computer whose analyzer is installed, the
    sentence parsed where the line is made (`line_parse`): Persian UDPipe's part of speech (`UPOS_POS`) and lemma,
    Arabic Farahidi's contextual choice taken even where its candidates sound differently (`analyzer_choices`);
    (3) the sound whose entries weigh most, an entry weighing its live lines (those the dictionary does not mark
    archaic or obsolete) over the square root of its headword's place in the frequency list
    (`corpus/<key>.freq.txt`; کرد `kard` over `kord`, Kurd; سه `se` over `sah`) -- Arabic takes the dictionary's
    order here instead (`BY_ORDER`: أنا `ana`, never `unnā`; the weights took the rarer reading), after its own
    rules (below); (4) the
    dictionary's first. Never shown while another is there: a letter's name or a numeral (و `wāw`), an entry all
    of whose lines are archaic, a form noted as another spelling, a dialect's or an old one (او `ow`, a spelling of
    آب; `wordsound.variant`), and a Persian sound with the classical ē, ō (`dihēd`). The popover says which rule
    chose (`how`, `said`: "the word you are studying", "chosen by the sentence: a preposition", "what most of the
    dictionary says", "the standard language's (the others are …)", "the dictionary's first entry") and lists each other sound
    with its part of speech and first meaning (`alts`).
  - **The pack** (`choice` table: sentence hash, `at`, `len`, `sound`, `how`, `pos`, `alts`, `full`; a row at -1
    marks a sentence parsed): filled at assembly by `_Builder.choices` where the language's analyzer is installed
    (Persian, Arabic), so a device with no analyzer draws the computer's choice. A sentence the pack did not parse
    is chosen where the line is made; an older pack has no table and the rules alone choose. `PACK_RULES` and
    `PACK_FORMAT` unchanged: the table is extra.
  - **The spoken form** (`RULE_TRANSLIT_SPOKEN`): a word's `spoken` sound where it differs, and the line's
    `translit_spoken` / `reading_spoken`. Persian, "everyday speech in Tehran" (`wordsound.fa_spoken`,
    `fa_spoken_after`; `lib/lang/fa.spoken.say.json`): the spoken table read backwards (`fa.spoken.words.tsv`, a
    single formal word said one way: نان `nun`, آن `un` -- ān > un only from that list; a contraction carrying an
    enclitic the formal word lacks is not one: بشون is not به), the verbs' spoken stems (می‌رود `mi-re`), the
    endings -ad, -and, -id > -e, -an, -in, the enclitics -at, -aš > -et, -eš (کنارت `kenāret`), است after a word
    > `-e` said with it (`xub-e`), را > `-o` after a consonant and `-ro` after a vowel (`ketāb-o`, `xune-ro`; the
    brief wrote the two the other way round). Japanese: the particles は, へ, を said わ, え, お (`JA_PARTICLES`).
    Chinese: the written line in citation tones (一 yī, 不 bù even where pypinyin's list of words writes the
    change: 一百), the spoken with the tone changes of 不, 一 and the third tone (`zh_tones`: `bù qù`, `bú qù`;
    `nǐhǎo`, `níhǎo`). Arabic: the line is said at a pause; the full form with its case ending, from the
    analyzer, is the written one (`full`). Nothing else gives a spoken form: "said as written".
  - **Other readings**: Japanese, the dictionary's other readings of the same written form that SudachiPy's
    lexicon holds as a word (`ja_word_reading`: 今日 きょう, こんにち; 手紙 てがん is not); Chinese, pypinyin's
    heteronyms of a character standing alone that its list of words uses twice or more (`zh_in_use`: 行 xíng,
    háng; 他 tuó is not).
  - **The tables**: Hindi's endings (`affix_sounds` in `lib/lang/hi.lookup.json`: तुम्हारे `tumhāre` from
    तुम्हारा, गए, the plurals -eṁ, -oṁ, and the anusvara for the candrabindu); Arabic's -ka and -ki both, and -ī
    (`ar.lookup.json`), the page's shadda and tanwin taken off before the table. The Arabic varieties (`ar.egy`,
    `ar.gulf`, `ar.lev`, `ar.mor`) read with the Arabic table, and with their own dictionary first where one is
    installed (since a0.8.5, below). Latin-script languages draw no line.
  - **The Arabic line by its own rules** (a0.8.5, lib/wordarabic.py,
    `RULE_TRANSLIT_ARABIC` in wordgen and one `RULE_AR_*` per proposal there, all on; an investigation
    found 139 of 150 lines with a word read as another). The
    closed list in `ar.lookup.json` → `line` decides first: `particles` (لم `lam`, never *lamma* "to gather"; من
    `man` only opening a question, else `min`; أن/إن `anna`/`inna` before the article, a name or a pronoun, else
    `an`/`in`), then the page's own marks (`agrees`: a sound the harakat contradict loses, هاتِفِكِ `-ki`; a mark
    that fits one sound only makes it sure), then `names` (the collections' frequent names, a hand-written sound
    each; `names_feminine` for the verb's person), then the rules. A word the dictionary does not hold is taken
    apart by the affix table, which now has the article and لل with the sun letters assimilated (`aš-šams`,
    `li-š-šurb`; one convention, `al-` written, the vowel elided after a vowel: *fī l-bayt*, the owner's choice),
    -ka -ki -ī -hu -hā after ة as `-at-` (`muhimmat-ka`) and -āh stems (`ḥayāt-hu`), the feminine, plural and
    tanwin endings (`not_end`, `gap_only`: never read over a dictionary sound), then the spelling variants
    (hamza seats, ى/ي, ة/ه), then a name the English side shows read from its letters and marked `guess`.
    Linking: ة is `-at` before an article word or a name (the construct, `madīnat al-qāhira`), not before a time
    word (`no_construct_before`) or across a mark; a citation's pausal -iyy is -ī; -ī wins over the dual's -ay
    where nothing shows two. **Verbs**: every person, voice and mood sound of the form is kept (`lookup`
    `hit["forms"]`, `RULE_AR_EVERY_FORM_SOUND`), the commonest verb first (`common`, not the dictionary's first
    entry), and the sentence chooses its form: the particle before (لم, لما, لا of the prohibition: the jussive;
    أن, لن, كي, لـ: the subjunctive; nothing: the indicative, never the energetic or the imperative), a subject
    pronoun (one right before it may choose another verb: أنا أكتب `aktubu`, never *aktaba* "he dictated"), -nī
    (never "I … me": أخبرتني `aḫbartanī`), a feminine subject after it, the pack's English side ("you", "she"),
    one person where nothing says more, the active voice. A cue chooses a form of the commonest verb, never
    another verb (كنت `kuntu`, never *kannat*). A verb form chosen with nothing deciding is a `guess` (the same
    mark as Persian's, drawn lighter), its other persons in `alts`. **Farahidi** (Settings → Linguistic analysis):
    its contextual lemma, and the person among its analyses by the same cues (`rank_analyses`); its own vowels,
    written by a program (*aḥḍur* for aḥḍara, *la-li-nawm*), only for a word the dictionary cannot say: else it
    chooses the dictionary's sound nearest its own (`nearest`, `RULE_AR_ANALYZER_SNAP`), the sentence's cue the
    form of that same entry; also for a line
    outside a pack (`line_choice`, kept in memory for the session; the pack keeps it in `choice`). **Varieties**
    (`ar.egy` and the others): the variety's own dictionary first where it is installed, the standard one for the
    words it lacks (`miš fī l-bayt`). Written | Spoken: not offered for Arabic -- the line is already the pausal
    spoken form, and the only other true form, the full one with its case endings, is the analyzer's and shows in
    the popover (`full`). Tests: tests/test_words_line_arabic.py.
  - **Names read from the other side** (a0.8.5,
    lib/wordnames.py, `RULE_NAMES_OTHER_SIDE`, `RULE_NAMES_FA`, on). Arabic and Persian, one function, each
    language's letters in its own tables (`LETTERS`, `CLASS`, `VOWELS`). A word the line would leave a gap is read
    as a name when its consonants are those of a capitalised word of a translation of the sentence written in Latin
    letters (`other_side`: the card's own translation whatever its language -- fa-it has the names in Italian --
    and the English between the two sides of a bridged pair, `origin.mid`): its sound from its letters, the short
    vowels the letters do not write taken from the Latin spelling consonant by consonant (`sound_of`: تام «Tom»
    `tām`, شیکاگو «Chicago» `šikāgo`, کریمو «Karimo» `karīmū`). Guards: two consonants at least, every one
    agreeing (`latin_pattern`); a capital at the start of a sentence counts only for no ordinary word
    (`capitals`); a word any dictionary or rule reads is never touched. A guess, `mark_guess` "a name, read from
    its letters": the consonants are right by the match, the vowels the other language's spelling, often wrong in
    length or quality (هرمیون «Hermione» `hermyun`). The order for such a word: the dictionary, the rules, the
    hand list (`line.names` of fa.lookup.json and ar.lookup.json: the commonest unread names of the owner's
    packs, sounds by hand), a list of sounds (**`wordgen.list_sound`**, asked in `word_choice` after the hand list of names: the one path)
    (Persian's KaamelDict list, Part 1; "A list of sounds" below) -- and the name guess last. The line gets the other side from the card
    (`line["other"]` in `_match`); the builder's count (`line_gaps(code, src, other)`) reads it too, so the pack's
    count and the card agree. Also: Arabic's article written apart before a figure (الـ 24, ال 24) is `al-`;
    ة is not `-at` before a word chosen as an adjective; each word of the lookup is placed where it stands as a
    whole word (ال is not the end of خلال), and a word the sentence says twice is read at both places
    (`RULE_AR_REPEATED`). Tests: tests/test_words_line_names.py.
  - **A list of sounds** (a0.8.5, more Persian sounds; `lib/soundlist.py`, docs/languages.md §1 `sound_lists`):
    Persian's KaamelDict says how 116,000 words are said, no meanings. THE ORDER for a word of the line: the
    dictionary, the rules (the ezafe glide too: `glide_reads` -- the list never takes a word the line's own glide
    reads, کارهای is `kār-hā-ye`, never the list's `kāre-i`), the hand sounds, the hand list of names, the list's
    word AS WRITTEN, the name guess, the list's word WITH AN ENDING (`soundlist._stem_ways`: every sound of the
    stem, never a one-letter ending nor ات). Several sounds, or a word with an ending, are guesses (`mark_guess`
    "this spelling has more than one sound", "the list's word with an ending"), the others in `alts`.
    AGAINST A NAME OF THE OTHER SIDE (`wordgen.list_or_name`, settled 2026-12-21 by a reader's 150 words of the
    owner's pack where the list's sound had replaced the name guess: the list right 93 times, the name guess 97;
    where the list's vowels can be the name's (`wordnames.vowels_agree`: the name's vowel classes a/ā, e/i/y,
    o/u in order among the sound's) the list was right 72 times in 93, where they cannot 21 in 57; the rule below
    picks the right one 115 times in 150): a word the list holds AS WRITTEN keeps the list's sound where its vowels
    can be the name's, the name guess where they cannot (کلی `kolli` "general" for Kelly → `keli`); the list's
    word with an ending always gives way to the name guess; whichever loses goes into `alts`, and the word is a
    guess whenever the two differ. On the owner's 89,425 sentences: sentences with a gap 29.2 % with names only,
    13.4 % with the list; the rule moved 399 words in 388 sentences to the name guess.
    THE PLACES, each with the one source mark `.p-src` "sound from KaamelDict" (upright, outlined, never italic):
    the readers' panels and the phone's sheet (`Parseh.listed`), the Vocabulary list (one request after it is
    drawn, its own deadline, nothing away from the computer), the line's sheet (`.wd-lp-from`), a tapped word's
    cloud (`look_word`'s `listed`, an entry's `translit_from`), the readers' door after the answer
    (`wordsafter.js`), **In the dictionary** (the pack's `dsound`, written at the assembly by `entry_rows`), Your
    words' Sound column (`wordstore._SOUND_FROM`), a card's reading (`reading_of`'s `from`, the exercise's
    `sound_from`), a Persian infinitive's `\vb` sound (`verbs/fa._listed_inf`, a note), and the prompt's context
    (llm.js, only where it already carries sounds). The pack's `listed` table carries the line's list sounds, so a
    device draws them with no list of its own. Tests: tests/test_soundlist.py, tests/smart/page/dictionary-sounds.mjs,
    tests/words_sounds_page.mjs, tests/app_sound_row.mjs.
  - **How the tapped word is read here** (a0.8.11; `lib/readhere.py`): a tapped word's cloud, the panel of a book and a
    video (on another device too) and a text's chunk say how each word is read IN ITS SENTENCE, for the form written
    there (مرد: `mard` in one sentence, `mord` in another; گرفتم `gereftam`, not گرفتن), by the same reader of sounds
    as the line (`glosssound.chunk_sounds`), so the two never differ; in the Words door the pack's own choices come
    first. English is in IPA, for the form (lived, houses). A sound the sentence does not settle says **most likely**,
    with up to three others, and one no source has, read by its letters, **a guess, by its letters** (a case ending more, or the article said otherwise, is no other sound); in English, where
    no analyzer chose, a spelling said in two ways (live, read, record) does too. A language written in Latin letters
    other than English has no such line and says nothing. It is asked after the panel is drawn and drawn by one script
    (`ParsehChoice.readHere`, lib/glosspage.js), so the dictionary never waits for it: `read_here` in the body of the
    readers' look-up, `/words/api/read-here`, `/texts/api/words?…&sentence=`; no answer, and the panel is as it was. A
    row that has its sound already (the person's own word line, the list's) does not say it twice. A device with no
    dictionary says nothing here; a computer paired with it gives the sound with what it chose. Tests:
    tests/smart/fn/read-here.py, tests/smart/page/dictionary-read-here.mjs.
  - **The sentence under an Arabic line drawn without the analyzer** (a0.8.5, the page part): where neither the pack
    nor this computer chose among the words' readings (no `choice` row, no Farahidi here), the card's `line` says
    `bare`, and the Study page says once a visit (the tab's sessionStorage, `parseh_wd_bare_line_said`), under the
    line of the first such card: "Arabic is written without its short vowels, so a verb may be another person. Italics are guesses; tap one for its other readings." Under the
    line, not beside its controls or Another sentence; hidden with the line (words.js `lineNote`, words.css
    `.wd-line-note`). Tests: tests/smart/page/languages-arabic-line.mjs, tests/app_words_arabic_line.mjs.
  - **What the page receives** (`line_view`): `ex.line` and `ex.after.line` = `{"reading"|"translit": {"words":
    [{"t", "s"?, "lean"?, "blank"?, "how"?, "said"?, "alts"?, "pos"?, "full"?}], "spoken": "…"}}`, the line
    word by word: `t` written, `s` spoken where it differs (a leaning word has `s` "" and `lean`: است said with the
    word before), `blank` the cloze's gap, which carries nothing else. The old strings stay.
  - **Measured** on 2,000 sentences a language: words left a gap, before and after
    -- Persian 9.1 % > 7.3 %, Arabic 11.3 % > 6.1 %, Hindi 8.3 % > 5.6 % (the rest mostly names: Tom alone 227),
    Japanese and Chinese none either time; a low-effort reader per language read 100 alternatives and 100 spoken
    forms.
- **The Persian line, read further** (a0.8.5, rules 6; the owner's
  three lines: «… پشت سر گذاشته‌ایم» *pošt-e sar*, «نمی شه تو خو نه پیش تو باشم؟» *nemi-še tu xune piš-e to bāšam*,
  «… بین ما هست» *beyn-e mā*, tests in tests/test_words_line_ezafe.py). Each rule is a switch in `lib/wordgen.py`, on.
  - **One function for the count and the line** (A1): `line_gaps` is the line's own gaps (`_sentence_reading`'s
    spots), so `unread_words`, the pack's `reading` table, the pair page's count and the card agree; the builder
    counts a word the analyzer read as read (meta `line_words`). A spoken form gives no sound of another spelling
    (`RULE_TRANSLIT_OWN_FORM`: خو نه was `xu na`).
  - **The ی endings** (A2): ‌ای and یی are the indefinite, said -i (مزه‌ای `maze-i`, never with the ezafe; a sound
    ending -i takes none); ه‌ی (or ه ی) is the ezafe, sure. A ی after ا or و is the glide where the parse says so,
    the other reading in the alternatives; a word whose ی is its own (حاوی) keeps its sound (`hāvi-ye`); a line that
    already says the glide (روی `ruy`) is read `ru-ye`. Clitics after a vowel (`affix_sounds`: -m, -t, -š after ی;
    -yam, -yaš after ا and و), the tanwin (`-an`).
  - **Prepositions** (A3, `RULE_TRANSLIT_EZAFE_RULES`; the list in `lib/lang/fa.lookup.json` `line`): a closed list
    (`ezafe_before`: بین, پشت, پیش, روی, زیر, کنار, برای, مثل, آقای …) and a word the dictionary gives as a preposition
    whose romanisation ends -i/-e take the ezafe before a word, sure: never before a verb, a function word
    (`no_ezafe_before`: پیش از) or a punctuation mark; پیش not after a time word or a number (دو سال پیش: ago);
    سر, زیر not where the word after next is a verb (سر تکان داد). A dictionary entry of two words is read as
    itself; one whose sound carries the ezafe («پشت سر گذاشتن» `[poʃ.tʰe sær …]`) gives its own.
  - **The guess mark** (`wordgen.mark_guess`, for every language's line): a word of `translit_words` whose sound
    nothing decided carries `"guess": "<a short reason in English>"`, its other readings in `alts` and, where no
    choice said otherwise, the reason as its `said`; a word with no guess has no key. Persian's reasons are
    `GUESS_EZAFE_PARSE` and `GUESS_EZAFE_GLIDE`. Where only the word's end is the guess (the ezafe: kār-e), the
    word carries `"guess_end": "-e"` as well. The page draws every guess one way (`.wd-lw-guessed`, lib/words.css):
    the line's own italic in the line's own colour -- the line is already in the secondary text colour, so a lighter
    one would no longer read as text (contrast measured 4.8 to 6.9 : 1 in sepia, light and dark) -- only the end
    where `guess_end` is given, else the whole word; its sheet says "A guess:" and the reason, then the other
    readings. A line whose only mark is a guess (a Hindi word read by its letters has no other reading) is sent
    word by word all the same (`line_view`, a0.8.5: it was the plain line, the guess unseen). Italic does not show
    in kana: in the line's face the kana of row two of the probe barely slant; no Japanese or Chinese word is a guess today, so no line draws one. **Every word whole on its
    row** (a0.8.5): each word of the line is one box (`.wd-lw`, `display:inline-block`), so the row breaks between
    words, never at a word's own hyphen (at 320 px `fī l-` | `masāʾ.` had; kār-e, mi-kardim alike); a word longer
    than the row still wraps inside its box. Tests: tests/smart/page/languages-arabic-line.mjs (at 320 px),
    tests/words_otherlines_page.mjs, tests/app_words_otherlines.mjs (Hindi, Chinese and Japanese on the page and in
    the app). **The share of words** (A7): the pair page says, beside the sentences the line cannot read all of, the
    share of the pack's words it cannot read (`_unread`'s `words` and `word_gaps`, meta `line_words`; a pack built
    before rules 6 says the sentences only).
  - **The parse's ezafe said** (A4, `RULE_TRANSLIT_EZAFE_SAID` on, the owner's yes): as a guess (the mark above,
    "the ezafe is the parse's, not written in the sentence", the alternative without it); never inside a two-word entry, between two names
    (`wordezafe.RULE_NO_EZAFE_IN_A_NAME`), or on a function word (به, از, که, آنکه).
  - **The text mended at the build** (A5, `wordpack.RULE_MEND_TEXT`, `wordgen.mend_text`): letter for letter, so
    every offset stands: ك ي ى ە as ک ی ی ه, ة as ه where the dictionary has it, a space as the ZWNJ in می/نمی + a
    verb, a lone ی after ه/ا/و, an ending the spoken pass reads with its word (کتاب ها, قهوه ای; ای only after ه), a
    word the dictionary writes with the ZWNJ (هیچ‌وقت), and a word the source split (خو نه, as long as the whole is
    among the 5,000 commonest and the piece is no word of its own). Never onto a lone mark, a tatweel, و or یا, nor a
    word under a kasra. The pack keeps the text as written in `origin.as_written`; a card whose word was a piece of a
    split word is dropped. Harakat and the tanwin are read off at the line, a final kasra kept (the ezafe's sign).
  - **The hand list** (A6, `line.sounds`, 71 words the dictionary gives no sound of their own: اینکه `inke`, بوده
    `bude`, توی `tu-ye`, broken plurals); digits and Latin letters are read as themselves (۱۹۸۰ `1980`).
  - **Colloquial تو** (`RULE_TRANSLIT_TU`): `tu` (in) before a noun that is not a verb's subject, else `to` (you): no
    word after it, after a preposition, before a verb, a demonstrative or را, or in a sentence whose verb is the
    second person singular. The line's choice carries `pos` "prep", so the tap opens the preposition.
  - **Measured** on a copy of the owner's fa-en pack (89,425 sentences, drawn as a device draws them): words left a
    gap 6.91 % → 4.56 %, sentences with a gap 48.9 % → 35.3 %; the count and the line disagreed on 14,443 sentences,
    on 426 after, each a word the analyzer's reading fills, which the builder now counts as read. The ezafe sample (300 sentences, 854 places, 470 said by a
    speaker as three low-effort readers judged): right / wrong / missing 20 / 0 / 450 before, 352 / 77 / 118 after,
    75 of the 77 wrong among the guesses.
- **The line in Hindi, Chinese and Japanese, mended** (a0.8.5, the seven points: the other languages;
  rules 6 is the Persian line lane's, nothing here raises it). Every
  language: a sound that is "or" (Hindi ओर) is no longer split as the English "or" between two sounds, which
  dropped the whole sentence's line (`wordsound._ONE_OF`).
  - **Hindi** (`wordgen.hi_line_word`, `RULE_HI_LETTERS`, `RULE_HI_SAID`, `RULE_HI_SPOKEN`): a word the
    dictionary leaves unread is read as the dictionary holds another spelling of it (a nuqta left out or
    written, the owner's choice: खतम *xatam*; the anusvara for the candrabindu and back; a half nasal), a
    hyphenated pair half by half, figures as figures, Latin letters as written, and anything else BY ITS LETTERS
    (`translit.hi_letters`: the schwa dropped at the end and by the rule V C _ C V; the anusvara by the next
    stop): that reading is a GUESS, the word carries `guess` (the Persian line's mark) and the popover says
    "read by its letters (the dictionary does not hold the word)", drawn as a guess. `deva_to_iast`, the classical languages' walk, is unchanged. A hit's sound
    takes the dictionary's IPA where the two differ only in a schwa (इंतज़ार *intazār*, कृपया *kripyā*), an
    inflected form drops its stem's schwa before -eṁ/-oṁ (बहनें *bahneṁ*: the table's `syncope` and the
    dictionary's own rows), never after a glide (नियमों *niyamoṁ*); the table writes ṁ (*garīboṁ*); a glide y
    only between i/ī and e (*liye*, *āī*, *gae*). Spoken: `line.spoken` of `hi.lookup.json` (वह *vo*, यह *ye*),
    ज्ञ *gy*, and the first syllable's ah said eh (*pehlā*, *śehar*). Measured on the investigation's 2,000
    Tatoeba sentences: gaps 711 > 2 words, sentences with no line 30 > 0, 612 words read by their letters; a
    low-effort reader found 0 wrong words in 150 lines, 10 wrong in 200 former gaps (8 of 164 letter readings)
    and 2 regressions in 100 changed lines (both the IPA's: सहन, बदतमीज़). Not done: a ड or ढ typed without its
    dot between vowels stays ḍ (the dictionary holds 126 loans and names with a plain ḍ there: रेडियो, कनाडा).
  - **Chinese** (`words.zh_syllables`, one reading for the word strip's proposal of books and videos and for the
    Words line, `wordsound.zh_tones`; switches `RULE_ZH_TWIN`, `RULE_ZH_LONE`, `RULE_ZH_ERHUA`, `RULE_ZH_NEUTRAL` in
    `lib/words.py`, on):
    - **Traditional through its simplified twin** (Z4): a traditional text is cut as its twin
      (`words.zh_twin`, character for character, so every offset stands) and each word read as pypinyin reads its
      twin (睡覺 *shuìjiào*, 認為 *rènwéi*, 音樂 *yīnyuè*), a character whose twin reads otherwise read as written (髮
      *fà*, 隻 *zhī*: `_zh_same_sound`; for the cut, 隻 is cut as 个 and 乾 髒 髮 kept); the sentence is shown as
      written. The table is OpenCC's `TSCharacters.txt` (release ver.1.4.2, Apache-2.0, pinned by commit and sha256
      in `lib/lang/zh.simplified.json`, the licence beside it, an entry on the licences page).
    - **A lone character by its neighbours** (Z1, `zh.words.json` `lone`): 得 *de* after a verb, *děi* after a
      pronoun or 还/就/也 before a verb, *dé* before 了 after one; 地 *de* between two words; 只 *zhī* after a number
      or 这/那/了; 着/著 *zhe* after a verb, *zháo* after 睡 or before 急; 长 *cháng* after 很/有/倍; 教 *jiāo*; 觉
      *jiào* after 睡/一; 为 *wéi* after 认/成/选; 还 *huán* before 给; 弹 *tán*. Inside a word pypinyin does not
      hold, only a rule about the character beside it (pypinyin's list leaves out 教授, read as its characters).
    - **Erhua** (Z3): a word ending in 儿 is said with -r (这儿 *zhèr*, 一会儿 *yīhuìr*), a lone 儿 after
      这/那/哪/点 is cut with it; 女儿, 婴儿 … keep *ér* (`erhua.not`).
    - **Neutral tones** (Z5): a short shipped list (`neutral`, 175 words: 朋友 *péngyou*, 东西 *dōngxi*, 爷爷 *yéye*;
      -们 after one), and where the Chinese dictionary is installed, a word whose FIRST reading there has a toneless
      syllable (知识 *zhīshi*, 要是 *yàoshi*), the other reading kept as the alternative; a neutral syllable takes no
      tone change in the spoken line. Written and spoken alike.
    - **Figures and Latin letters** (Z2): written as themselves by the line's `as_itself` (full-width too: ３ *3*,
      ＪＡＬ *JAL*), and inside a word (1990年 *1990 nián*, 3个 *3 gè*); 〇 read *líng*.
    - Measured on the investigation's 2,000 Tatoeba sentences (before = this branch before the change; the
      dictionary changes 54 words more): lone 得 read *dé* 49 > 0, 地 *dì* 19 > 0, 只 *zhǐ* 10 > 3, erhua said *ér*
      18 > 0, words of the investigation's neutral-tone list read neutral 64 > 364 of about 430, traditional lines
      read as their twin's 359 > 862 of 892, "…" 1 > 0 (53 before the Persian lane's `as_itself`). A low-effort
      reader: 150 lines, 8 wrong words and 3 missing neutral tones (pkuseg's cut of 請待, a Japanese name, 砍倒
      *kǎndào*); 100 changed lines, 4 regressions, all mended after it (教 inside a word, 那隻好), 66 better; 122
      lone characters, 118 right; the neutral list, 165 of 176 right, 10 right for the commoner sense, 照顾 taken
      out. Not done: the directional complements (回来, 起来) and 父亲/母亲 keep their full tones, as pypinyin
      gives them.
  - **Japanese** (`words._japanese_words` and `words._japanese`: the word strip's proposal of books and videos and
    the Words line alike; switches `RULE_JA_KATAKANA`, `RULE_JA_NUMBERS`, `RULE_JA_READINGS` in `lib/words.py`, on):
    - **Readings Sudachi's costs choose wrongly** (J1, `ja.words.json` `readings`, `prefix_readings`,
      `next_readings`, `suffix_readings`): 何 *なに* before を, が, も, か, に, へ, より or a verb, else *なん* (何の,
      何で, 何です); 何時 *なんじ*; 日本 *にほん*, and in a word that starts so (日本海 *にほんかい*; 日本銀行 kept);
      明日 *あした*; 箱 *はこ*; 一列 *いちれつ*; 一日 *いちにち*, *ついたち* after a month; 行った *いった* (after を
      行う's *おこなった*); 行き
      after a place *ゆき*; 十分 *じゅうぶん*.
    - **Katakana stays katakana inside a word** (J2): each morpheme's reading is taken apart, a katakana morpheme
      kept as written (スペイン語 *スペインご*, ホワイト氏 *ホワイトし*, ビル君 *ビルくん*); a word of katakana alone
      has no reading and stands as written, as before. The line writes katakana where the sentence does.
    - **Numbers and counters** (J3, `ja.words.json` `counters`, 60 counters: `words.ja_number`, `ja_counted`,
      `_ja_numbers`): a number in figures (half or full width) or kanji numerals is joined with the counter after
      it into one word and read with the counter's sound changes (三人 *さんにん*, 一個 *いっこ*, ９月 *くがつ*, ２つ
      *ふたつ*, 四人 *よにん*, 二日 *ふつか*, 一本 *いっぽん*, 十四日 *じゅうよっか*, 二十歳 *はたち*, 三百五十円
      *さんびゃくごじゅうえん*, 2024年 *にせんにじゅうよねん*); 第 and 約 before it are read with it. A kanji numeral
      alone is read (十 *じゅう*), a figure alone stays a figure, a code with a leading 0 (００２) is no number, and a
      kanji numeral before a kanji word the table does not hold stays unread (一晩中): a wrong reading is worse than
      none. Never across a space.
    - Measured on the investigation's 2,000 Tatoeba sentences (before = this branch before the change): a figure
      before a counter left apart and unread 67 > 0, a word with its kanji unread 50 > 9, katakana written in
      hiragana 39 > 1, 何 always *なん* 45 > 14 (31 now *なに*, the 14 before の/で/です/と), 何時 *いつ* 4 > 0,
      日本 *にっぽん* 18 > 0, 明日 *あす* 17 > 0, a lone 箱 *ばこ* 6 > 0; 209 lines changed. A low-effort reader: 150
      lines, 2 wrong (映画観に cut as えいがかん, 一曲, mended after it), 0 unread, 0 katakana in hiragana; 100
      changed lines, 1 regression (３０日 *さんとおか*, mended), 84 better; 208 numbers, 199 right, 8 wrong (all
      mended or left unread); the counter table, 1 wrong (６キロ, mended). Not done: 一晩中, 一日中, 一等賞 keep
      their numeral unread (Sudachi cuts 一 from them); 行う's 行った without を before it is read *いった*; 後 *ご*
      where it is *あと*.
- **A word on its own shows the dictionary's gloss first** (a0.8.3, fixes.md 7 `gloss-first`,
  `RULE_GLOSS_FIRST`, on): forms 6 to 8 and a match's meaning (`word_alone_meanings`): `word.gloss` (never a
  usage note), then the translations that are a dictionary line's (`trans.dict_sense` >= 0) and not already a
  part of the gloss; never a meaning only the sentences gave. A split unit, a word added with the learner's
  meaning, and a word the rule would leave with nothing keep the translations in pack order. A typed meaning is
  still right if it is any meaning of the pack (`pack_meanings`). On the pack's side (`wordsense.shown_forms`,
  `RULE_SHOWN_OWN_WORD`): a dictionary line's translation is shown as its own word, the shortest spelling of it
  the sentences write (snore, not snored), a joiner not counted; a meaning only the sentences gave keeps its
  commonest spelling.
- **The wrong options in the right one's form** (a0.8.3, fixes.md 19 `option-form`, `RULE_OPTION_FORM`, on): in
  a meaning choice glossed in English, the right meaning's form is read by its ending (`form_tag`: a phrase,
  -ing, -ed, -s, the base), and each wrong option is the other word's translation in that form where it has one
  (`_distractors(like=…)`); three such words are taken where they exist, else the options are a0.8.2's (each
  word's first translation). Measured before building on the a0.8.2 packs (600 sorted sentences a pair): three
  exist in 94.0 to 98.7 % of the meaning choices of the eleven pairs glossed in English, and today's options hold
  one in another form in 59.7 to 73.7 %. Other gloss languages: no form is read, nothing changes.
- **No picture beside "Choose the meaning" before the answer** (a0.8.3, fixes.md 4 `picture-meaning`,
  `RULE_MEANING_PICTURE_AFTER`, on): the hint pictogram of a meaning choice (form 5) is not in its markdown and
  `hint.picture` is None; it is sent as `after.picture` (every exercise carries `after: {"picture": id | None}`),
  for the page to show with the feedback, and credited in `footnotes` (not in `footnotes_before`). An a0.8.2 page,
  which does not read `after`, simply shows no picture there.
- **After a miss the learner may rate the answer** (a0.8.3, fixes.md 14 `self-rate`, `RULE_SELF_RATE_AFTER_MISS`,
  on): "Type the missing word" (form 2) sends `self_rate: "gap"` (a gap has several fillers, one is stored), "Build
  the sentence" (form 3) `self_rate: "order"` (a sentence has several orders); the page says so beside its "I was
  right". The inflected forms of the pack's synonyms are in `near` (`RULE_SYNONYM_FORMS_NEAR`), and a mature word's
  cloze keeps the marked word and the first letter (`RULE_MATURE_CLOZE_HINT`; the hint picture stays a learning
  word's).
- **After a typed gap, the other words that fit** (the owner's answers of 2026-12-11, workstream B,
  `RULE_GAP_OTHER_WORDS`, on; `GAP_OTHERS_MAX` 12): the marking and the hint of "Type the missing word" are as they
  were; form 2 also sends `after.others` = `gap_others(pack, key, trans, answer, code)`: the pack's words of the same
  meaning (`syn`, words that share a translation, kept to those sharing the exercise's `trans`; a sentence filed
  under no meaning takes the word's every meaning), the word asked left out, a tagged meaning (`trans_ok`) never one,
  the commonest meaning first -- `[{"key", "word", "meaning", "form", "keys"}]`. Words, not forms: `near` keeps the
  raw forms for the marking. `form` is the synonym's form that agrees with the one asked (`_like_form`, as the wrong
  options of entry 19 are chosen), "" where the answer is the headword or the synonym has no such form; `keys` its
  folded forms (at most `GAP_OTHERS_FORMS`). Nothing of it is in the markdown or the page's document before the
  answer. Once answered, whatever the outcome (right, after the hint, wrong, one letter off, "I was right", "I meant
  this one"), the page (`words.js` `othersOffer`) draws **Other words that fit** (`[data-wd-others-go]`,
  `aria-expanded`), closed; a press opens the list (`[data-wd-others-list]`: each word with its meaning and the agreeing
  form in brackets, and the line "The pack's other words of the same meaning. Not every one suits every sentence.").
  The word the learner typed, if one of them, is marked "yours" (`[data-wd-other-mine]`: the judge door asked with
  the word's `keys`, so the marking's own folds decide). Opening it posts nothing and changes no rating. Where the
  list is empty there is no control. Only "Type the missing word"; the typed word cards are not part of it. Tests:
  `test_wordgen_a083.GapOthers`, `tests/words_fixes_page.mjs` part j (on a computer and at a phone's width).
- **The cue of a sentence with no translation** (a0.8.3, fixes.md 16 `cue`, `RULE_CUE_GLOSS`, on): the dictionary's
  gloss; where it has none (or a note), the dictionary's lines (`dict_sense` >= 0) with three sentences or more; a
  word with neither keeps a0.8.2's cue. Never a row only the sentences gave. A split unit's translation and the
  learner's own meaning stay the cue as before.
- **The line under the exercise before the answer** (a0.8.3, fixes.md 18 `source-note`, `RULE_NOTE_AFTER`, on):
  `footnotes_before`, the same line without a Wiktionary entry's name, a collection's credit (a story's title) and
  the links and citation -- the collection's name and the licence stay; `footnotes` is the full line, for after the
  answer and for a deck.
- **The study page's side of these** (a0.8.3, lane 3): `wordspage.exercise_view` passes `after`, `self_rate` and
  `footnotes_before`, draws the exercise's `html` with `footnotes_before` (where the exercise has it), and, where the
  full line differs, adds `after.notes_html` (`wordspage.notes_html`: `footnotes` drawn by the decks' renderer, every
  label of it, so a picture held back from the meaning choice is credited too). Once answered, the page puts
  `after.notes_html` in place of the drawn `.footnotes`, and `after.picture` under the verdict
  (`[data-wd-after-picture]`). After a "wrong" with `self_rate` it says when "I was right" applies
  (`[data-wd-self-rate]`: another word that fills the gap, another order of the sentence). `/words/api/judge`
  answers `{"verdict", "spelling"}` (`judge_detail`); a right answer with `spelling` is "Right — mind the spelling",
  the answer shown as written, counted as right. The match's empty `topic` is not read by the page: the prompt is
  the generator's. A machine's reading (`[data-wd-machine-line]`) carries what its translator says of its
  reliability, "Often wrong: …" for the first one (`[data-wd-machine-warn]`, fixes.md 24; workstream D), as do the
  pair's card and the ⓘ sheet's credit. The first value of `lowest_source` is labelled
  "Only sentences a person translated directly" (fixes.md 11 (c): source 1 is every collection a person
  translated, not Tatoeba's alone). Driven by `tests/words_fixes_page.mjs`, `tests/smart/page/glosses-machine.mjs` and
  `tests/test_wordspage.py` (`ExerciseView`).
- **Every card is marked: the marker's bound** (a0.8.3, after the second measurement of these fixes). One bound, in
  `wordgen`: `JUDGE_MAX_ANSWERS` (3000 entries of `accept` and `near` together, and of recall's `forms`),
  `JUDGE_MAX_BYTES` (128 KiB, their UTF-8 together), `JUDGE_MAX_TYPED` (500 characters). `/words/api/judge` refuses
  a request past it (`judge_fits`), `/words/api/found` reads that many forms, and `make` never draws an exercise past
  it (`judge_bound`, at its end: `accept` keeps its order and its answer first, `near` has the room left). The door
  took 50 accepted and 200 near until then, and rule (A) of `typed-meaning` outgrew it: a typed word card holds every
  form and synonym, up to 1,362 in the measured packs (Turkish), so such a card answered 400 and could not be marked.
  An answer the door still refuses (600 characters pasted, say) is said on the page -- "This answer could not be
  marked here: compare it with the answer, and say how well you knew it." (`[data-wd-unmarked]`), the answer shown --
  and the learner grades it on the bar (`result: "self"`); a computer that cannot be reached is said, and Check tried
  again. Driven by `tests/words_fixes_page.mjs` (h, i), `tests/test_wordgen_a083.py` (`JudgeBound`) and
  `tests/test_wordspage.py`.
- **A match names no topic and holds no two words of one meaning** (a0.8.3, fixes.md 8 `match-topic`,
  `RULE_MATCH_NO_TOPIC`, `RULE_MATCH_NO_SYNONYMS`, on): the words are still drawn from one topic, but no topic is
  named (`match.topic` ""); a pack synonym of a word already in the match, or a word sharing a translation with one,
  is passed over for another met word.
- **Never a word the dictionary tags vulgar, offensive or a slur** (a0.8.3, fixes.md 29 `block-list`,
  `RULE_BLOCK_TAGGED_GLOSS`, `BLOCKED_TAGS`): read from the pack's table `register` (wordpack `RULE_REGISTER_TAGS`;
  absent in a0.8.2's packs, where nothing changes): a translation row so tagged by the rules below (`register.trans` =
  the row's), and a word's own gloss where its dictionary tags every sense
  (`trans` '', `every` 1), are never a meaning, a cue, an option, a match card or an answer (`gloss_ok`,
  `trans_ok`).
  - **The owner's decision of 12 December 2026:** "hide vulgar meanings, if possible", knowing some will fall between
    the cracks. The word stays, with its clean senses; the dictionaries' tags are the only signal (no word list of
    Parseh's own, no filter on sentences), and nothing costs a pack much time.
  - **The gloss the pack writes** (wordpack `RULE_GLOSS_ITEM_TAGS`, on; below under the builder) loses its tagged
    items, and a word left with none has gloss '', which the page reads exactly as a gloss `gloss_ok` withholds: the
    word keeps its sentences and pictures and is asked with no meaning (no meaning choice, word card or match by
    meaning; a gap with no cue). A translation row from a tagged line of the word's own dictionary is written with
    `every` 1, `share` 1 and `own` 1, so `trans_ok` hides it.
  - **A translation row is judged by the studied word's own sense** (the owner, 12 December 2026: "isn't it possible
    to hide only the vulgar associations instead of hiding the whole word?"; `RULE_TRANS_OWN_SENSE`, on): a row that
    is a sense of the word's own dictionary (`dict_sense` 0 or more) whose line the pack could read (`register.own`
    0 or 1: a sense line, a table under one, the backward reading's line, a table under the page's heading only where
    its whole entry is tagged) is hidden only where THAT line is tagged; the gloss word's tags in its other senses
    are not read, so buono keeps "good", arrivare "arrive" and asino "donkey". A row only the sentences gave
    (`dict_sense` -1), or one whose line could not be read (`own` -1), is judged by the gloss word's own tags.
    **`TRANS_OWN_SENSE_ALSO`, `"every"` since 12 December 2026**, adds the gloss word's tags back for a row of a
    clean own line: one whose gloss word the gloss language's dictionary tags on every sense is hidden all the same
    (an own dictionary that says only "informal" or "slang": scopare "fuck", cock "cazzo"), and buono keeps "good",
    arrivare "arrive", bambino "boy". It may be None (never) or `"half"`. Measured by drawing on the packs of
    12 December 2026: at `"every"` مزخرف still shows "bullshit" in 3 of its 81 exercises (the typed word card, form
    6) and on the tap cloud, the add box and the word's page, since its Persian line "silly, absurd, foolish,
    nonsensical, bullshit" is untagged and "bullshit" is tagged on 6 of its 7 English senses; at `"half"` it shows
    in none of them. The cost of `"half"`, measured on the same packs: it hides beside it every row of a clean own
    line whose gloss word is tagged on half its senses or more but not all, fa-en 1 word (5 sentences), it-en 13
    (41), en-it 9 (57), en-de 13 (66), en-fa none; most of them clean meanings (coconut for cocco,
    sauerkraut for crauto, natural selection, pesce for fish, salsiccia for sausage, feucht for damp and moist,
    Dosenöffner for can opener, behindert for disabled), the rest vulgar or a slur (crap, slut, Sambo, Schlampe,
    Kotze, bullshit).
  - **`TRANS_TAGGED_SENSES`, that second rule's threshold:** how many senses of the row's word the gloss language's
    dictionary must tag vulgar, offensive or a slur (the pack's `register.share`): `"any"`, `"half"` (the default
    since the owner's answer) or `"every"`. One constant; changing it needs no
    rebuild. A row with no share (a pack built before it) is hidden.
  - **The sentences filed under a hidden row go with it** ("hide only that sentence"): `make` never asks one, and the
    word's page does not list it; the word's other meanings and sentences stay, and a hidden row is no split of its
    own (`wordstore` split units). A sentence with no person's translation, or one left unsorted, follows the word's
    remaining meanings (an accepted crack).
  - **Where it is hidden:** every exercise form; the tap cloud (`wordspage.look_word`); the add box
    (`wordstore.add_word`: `gloss` and `meanings`); the word's page (`wordstore.word_page`, so `wordspage.word_page`:
    its gloss and its senses, a hidden meaning not listed at all); and the placement test (`placement_items`: its
    answer). Each reads `gloss_ok` and `trans_ok` as the exercises do.
  - **The known cracks:** a pictogram (the dictionaries tag no picture: bum's 2730 is shown); a wrong option or a
    bank word that is another pack word's form ("faggot" beside fag); a sentence that uses a slur itself (no filter on
    sentences); a gloss item tagged on only some of its senses (کون in butt's gloss); a tap help on another word's
    sentence where that word's gloss is empty and the help falls back to its commonest translation; a dictionary that
    tags nothing.
- And ARASAAC's categories of violence and sex (`SENSITIVE_CATEGORIES`, `RULE_SENSITIVE_CATEGORIES`)
  join its violence and sex flags: the builder sets the flags for three of them (wordpack `_CATEGORY_FLAGS`); the
  generator also checks the
  categories ARASAAC gave this computer. Measured on the a0.8.2 packs: 37 to 183 pictured words a pair lose a
  picture, 20 to 124 are left with none.
- **A typed card takes the ordinary right answers** (a0.8.3, fixes.md 12 `typed-meaning`, three constants, on):
  (A) on "Type the word" and "Type the word for the picture" (forms 6 and 7, production) `near` is moved into
  `accept` (`RULE_TYPED_CARD_NEAR_RIGHT`): another form or a synonym of the word is the word; (C) "Type the
  meaning" (and the flip card's `accept`) adds the parts of the dictionary's gloss (`word.gloss`, never a usage
  note), each with its bracketed note left off, and in an English gloss a leading "to" (`_meaning_answers`,
  `RULE_TYPED_MEANING_GLOSS`); (D) "Type the word for the picture" accepts the pictogram's other names
  (`picture_names`: the other pack words with the same `pict.pid`, and ARASAAC's keywords and plurals of it in
  the language where its words are installed, `picture_keywords`; `RULE_PICTURE_WORD_NAMES`).
- `"help"`: the sentence's harder words with their meanings, `[{word, gloss, side: before|after, nth}]`
  (`help_of(s)` from `sent.help`; a pack without the column has none), on forms 1, 2 and 5; [] on the
  others. The harder word's key is passed to `_distractors` as `avoid_keys` and its meaning kept out of the
  meaning choice's options: a tap must not name a wrong answer.

## The renderer's typed answers (as built: `docs/studio-exercises.md`, *Typed answers*)

Form 2 is `:::exercise fill-blanks` with `answer-mode: typed` (rows `- [slot] answer`, several for one slot =
the accepted alternatives, no `- [ ]` row) and `hint: first-letter` for the hint. Form 4 is
`:::exercise translate-sentence` with `text:` (the gloss sentence) and rows `- [x] [translation]{tl}`; it cannot be
a step of a follow-up. The door renders them with `htmlgen` and binds them with `bindExercises(container)`, which
returns `{judge, compare, hint, exercises, chains}`:

- `judge(ex)` -> true/false for a typed blank; afterwards the exercise carries `data-typo="1"` when every wrong blank
  was one letter off (one letter wrong, missing or added, or two neighbours swapped) and `data-hint-used="1"` once
  the Hint was pressed. The study page (lib/words.js) reads `data-hint-used`: a right answer after the
  exercise's own Hint is `hint` (Hard), as after the page's; where the exercise has its own Hint, the page's
  Hint leaves the first letter out (one button for one hint). Folding is `lookup._fold(_bare(…))` done in the page (plus NFC and one space between
  words), from `data-fold-lang` / `data-fold-strip` on `.ex-fill-typed`; `wordgen.judge` should fold the same way.
- `compare(ex)` (or the learner's Compare / Enter) -> `{match, typed}`; the same is sent as the bubbling event
  `parseh:translated` and left on the exercise as `data-translated="match"|"compare"`. A match is right; any other
  answer is shown beside the known translations for the learner's rating.

## The store (`lib/wordstore.py`)

```
words/<key>-<gloss>/
    pair.json            {"settings": {sparse}, "placement": {"rank": N, "at": iso}}
    blocked.json         {"refs": {ref: {"at": iso, "src": "…", "key"?: the ref its text is under}, "<ref>#<print>": {"at", "said": a book's chunk}}}
    sentences/<id>.json  your own sentences (a0.8.5; "Your own sentences", below)
    schedule/<file>.json {"key", "head", "trans", "level", "rank", "introduced": iso,
                          "added": {"at", "meaning", "sentence", "own"?}?, "split": "pack"|"evidence"?,
                          "form1": {"on", "at"}?,
                          "state": {srs state}, "history": [{"at", "rating", "result", "before",
                          "form", "ref", "trans", "typed"?, "override"?}]}
```

Settings keys (sparse over these defaults): `direction` ("production"), `new_per_day` 20,
`reviews_per_day` 200, `build_sentence` false, `full_sentence` true, `typed` true, `pictures` true,
`lowest_source` 6 (1 to 6; a pair.json without `source_scale: 6` had the old scale, where 5 was
everything: its stored 5 is read as 6 and the mark set, `_pair`), `reading` "cards", `cards` "typed" | "flip".
`shelf_build` and `shelf_study` `{"off": [], "videos": true}` (a0.8.3: which books and videos the build uses, and which
the study uses of those the pack holds; "Which books and videos a pack uses", below).
`own_sentences_first` true (a0.8.5: his own sentences first in the draw; "Your own sentences", below).

Ratings from outcomes: right → good, right after the hint → hard, wrong or typo → again, near → none (try
again), right at first sight on a new word → easy, self-rated forms → the learner's rating; an override
is recorded with the answer, and counts as right after the hint (hard) when the outcome says `hinted`.

`wordstore` writes every answer at once (a device's engine may be stopped any moment).

As built (lane D). The module docstring lists the API; what a later lane needs to know:

- Roots: `wordstore.WORDS_DIR` (`<root>/words`) and `wordpack.CORPUS_DIR`; tests point both at a temp tree.
  The clock is read only by `wordstore._wall()`, when a caller passes no `now`.
- `next(code, gloss, filter, now, skip)` → `{"state": "ok", "unit", "kind": review|learning|added|new|ahead,
  "exercise": make()'s dict, "post": {"unit", "form", "ref", "trans", "reps", "first_sight"}, "counts":
  {"review", "learning", "new", "added"}, "next_due", "preview": {rating: label}}`, or `{"state": "done",
  "counts", "next_due"}`, or `{"state": "no pack", "pack": "missing"|"out of date", "pair"}`. `filter`:
  `{}`, `{"level": n}`, `{"levels": [..]}`, `{"topic": name}`, `{"added": true}`, plus `"below": true` to
  include words under the placement marker. The filter holds for the whole session (`_filter_units`): the
  reviews, learning words and words studied ahead are those it names, and so are `counts` -- a word studied is
  judged by its stored `level` (the one it had when first shown, as `levels()` counts it) and by its word's
  topics; `added` by the `added` mark. Words added by hand and still waiting come first under any filter
  (they ignore the level and topic filters); the day's limits stay the pair's. A pair where nothing has been
  answered yet (`_fresh`: files holding only a choice, or added words waiting, are not study) and no
  `direction` set starts in comprehension, and at its first answer `answer()` writes `direction:
  "comprehension"` into `pair.json`'s settings (`_start_direction`): it lasts until the learner changes it.
- `answer(code, gloss, unit, outcome, now, reps)`: `outcome` = `{"form", "result":
  right|hint|wrong|typo|near|self, "rating" (self), "override", "hinted", "typed", "ref", "trans", "first_sight"}`;
  `{"state": "again"}` for `near` (nothing written), else `{"state": "ok", "rating", "schedule", "split"}`.
  `Conflict` (`.reason` "reviewed" or "moved") for a stale `reps` or a merged part.
- `first_sight` is true only for a unit with no history whose state is new (a part split from a word
  inherits the word's state and is not at first sight). `add_word(text)` finds a word by its own form or by a
  meaning typed in the gloss language, folded as the pack keys translations (an English stem) and as shown;
  each found word says `studying`, `unit` (the unit whose review comes soonest: what bring-forward takes) and
  `waiting` (added and not yet shown). A file holding only a choice is not study (`_studying`): such a word is
  added, and its `form1` goes into the added file. `add_confirm` answers `{"state": "already", "key", "due",
  "waiting"}` for a word studied; the page offers "Bring its next review forward" whichever road found it, or
  says a waiting word comes first already. `bring_forward` returns `moved` (false for a word not yet shown).
- `added.own`: the learner typed the meaning (true) or tapped one the door offered (false); the page
  sends it with `add-confirm` (`own`). A file without it is judged by `wordgen.own_meaning` (a meaning
  neither the pack's translations nor the word's gloss give is the learner's). The ⓘ sheet then names
  the pair as theirs: "The word and its meaning, both typed by you", "A sentence and its meaning, both
  typed by you", or, beside a door's sentence that shows it, "The meaning “…” is the one you typed".
- `form1` (`keep_on_form1(code, gloss, word, on, now)`, POST `/words/api/form1 {word, on}`): the word is kept
  on the bank cloze (the specification: "where typing the target script is a barrier, the learner can keep a
  word on form 1"). Written into every file of the word; a part split later inherits it; a word never studied
  gets a file holding only the choice (`_choice_only`: still offered as new). wordgen then gives form 1 in
  production at every stage and flip cards for a word with no sentence; comprehension is unchanged. `next()`
  says `form1` for the ⓘ sheet's button; the word's page has the same button, with a line saying which is on.
  The button names the change it makes, in the learner's words (never "the bank"): **Let me choose this word,
  not type it** / **Ask me to type this word again** (`words.js` FORM1_LABEL, `wordspage.form1_line`). Sync: `form1.at` is a change
  that is not an answer (`syncrules._latest_change`), so between two versions with the same latest answer
  the newer choice wins.
- An added word is the first of the next session, before the reviews due (several in the order added).
- History rows carry `added: true` on the first answer of a word added by hand: such an answer is not
  counted against `new_per_day` (the door counts its own day, not `srs.today_counts`).
- Schedule files may also hold `retired` (`"split"`: the parts took every translation; `"merged"`: a part
  merged back) with `retired_at`, `split_at`, and `brought` (bring_forward). A retired file is never
  scheduled; sync carries it like any other.
- Counts: `hub_counts` (`due` = learning + reviews due today within the limit, `added`, `new_room`,
  `next_due`), `hub_stats(now)` over every pair, `levels` (`words`, `with_sentences`, `new`, `learning`,
  `known` = mature, `placed`, `ready`), `topics` (offered at `TOPIC_MIN = 20` words with sentences, with
  `hidden` = how many were too small; "Added by me" first, key `added`; the rest in the order of "The order of the topics", below).
- Placement: `placement_items` gives 12 meaning choices at log-spaced ranks; `placement_done(answers=[{"rank",
  "right"}])` sets the marker at the last right answer before two misses in three; `[]` clears it.
- Measured (`tests/words_bench.py`, 20,000 words, 80,000 sentences, 2,000 schedule files, this computer):
  hub due count 41 ms cold, 17 ms warm; `next()` of a review 44 / 25 ms; of a new word 307 ms the first time
  (the curriculum's sentence index is built once per pack), 14 ms after; `answer()` 49 ms with its fsync.
  (Since a0.8.5 the new word is drawn and no sentence index is built: "Your own books first", below.)

## The pages (`lib/wordspage.py`, `lib/words.js`, `lib/words.css`, lane E)

- Addresses: `/words/` (the door), `/words/<key>-<gloss>/` (a pair), `/words/<pair>/word/<file>` (a word's
  page, its schedule file's name without `.json`), `/words/<pair>/study` (studying, the studio's look and
  `app.js`, as a deck's study page). `/words/` sends the hub's chosen language to its pair at once;
  `/words/?all` lists every language, and a pair's heading links there (not to `/words/`, which would send
  the same language back).
- The study page after the a0.8.0 UI review (lane U1): a typed field takes the `lang` and `dir` of the language
  its answers are judged in (`judge_lang`: English, left to right, for the meaning of a Persian word); a field
  that is the whole answer is 48 px high and half the line wide. A fill-in's pieces on one line stay inline
  (`htmlgen._fill_piece`: a Persian sentence's blank sits in its right-to-left run, where the transliteration
  puts it), and on the study page a blank shows no slot name (`w` names the slot for the markdown; an
  author's `[[verb]]` elsewhere stays the hint the guide says it is). The Note under the exercise is set
  flush to the start, unnumbered when single; a footnote mark is a finger's target. On a phone the answer bar is
  ⓘ and **+ Add a word** on top (folded away while the on-screen keyboard is up: a typed field has the focus and the window has shrunk), Hint or **I was right** a row
  of its own, Skip and Check/Next at the foot; the toast and the Working pill stand above it (`--wd-bar-b`,
  `--wd-bar-r`, `words.js liftAbove`), and with a sheet open the toast is the sheet's status line. The ⓘ sheet
  says a licence once (not again after a collection's credit that names it) and the pictogram's credit in
  plain words (ARASAAC's own line stays in the Note and in a copied exercise). The study page is the studio's
  page (app.css, sheet.css): the sheet and its line take the studio's colour names (`--sheet-bg`, `--graytx`,
  `--rulec`), so they are dark in a dark theme; a choice one missed is tagged "correct answer" after a space,
  not after a bullet that read as the option's full stop.
- API under `/words/api/`: GET `state`, `overview`, `word`, `decks`, `build`, `reach`; POST `next`, `judge`,
  `answer`, `add`, `add-confirm`, `bring-forward`, `block`, `keep`, `settings`, `placement`, `placement-done`,
  `build`, `pack-get`, `cefr-import`, `cefr-remove`. `state` carries `pack` (`wordjobs.pack_state`'s state and
  why, plus `has`, `bands`, `pictograms`), `device` (the app mode) and, on a device, `offers`, `free` and
  `held` (`wordspage.pack_offers`, "The pack on a device"). `pack-get {from}` is a device's tap
  (`syncpacks.start_get`, 409 in words off a device or for a computer that offered nothing); its fetch is a
  task of kind `words` with `get_from`, which `build` and `state`'s `build` follow as they follow a build. The
  pair's page says the pack's state in words ("Build it again" when behind on a computer; on a device "it
  comes with the next sync", with **Sync now with <computer>**); on a computer it builds when the sentences are
  here, else offers **Get the sentences here · size…** -- **Get the sentences and build · size…** when a pack is
  here, which the sentences build again (`rebuild_after_corpus`), the card saying so (`state.corpus_plan`: the
  reading help's measured size, no request); on a device it lists the computers that have the pack
  (**Get it from <computer> · size**, the room left, a warning under twice the size), or, with no computer
  paired, **Pair a computer** (to Settings → Your computers), or says that the paired computer offered none.
  A device with no pack shows that card alone (the UI review's decision 3): no levels, CEFR import, machine's
  reading, topics, placement test or settings until the pack is here. `GET reach` (`wordspage.reach`: each
  paired computer's `hello`, all at once, `REACH_WAIT` = 4 s each) is asked after the page is drawn and adds
  "<computer> does not answer just now", its offer's button off. Where ARASAAC has nothing the card says it in
  one sentence; a pack that names pictograms gets **Get the pictures for Words · size…** there (`state.pictures`,
  `wordjobs.pictures_plan`; the Settings job `/settings/api/arasaac/words`), and the path to every pictogram is
  Settings → Reading help on a device, Settings → Pictograms on a computer. What a build could not get first
  (`build.missing`: `{"dict"|"freq": reason}`, `wordspage._why_not`) is said once, in the line of what the next
  build gets first; the build's note says only what came. Every size on the page is `lib/lookuppage.py`
  `SIZE_JS`, the reading help's own (decimal units); "Get the translation model" carries a size always: a pair
  not measured yet (`getmt.MEASURED`) shows the range of those that are (`machine.range`).
  A conflict of `answer` is a 409 with its `conflict` reason; a refusal of the store a 400.
- Who may write: every device that has been let in, as for decks (`serve._gate`); nothing more is asked.
  Building a pack is a task (`lib/tasks.py`, kind `words`, resumed as `wordpack` after a restart) and
  refuses with 409 on a device ("A practice pack is made on a computer…"), 501 while `wordpack.build` is
  absent, 409 while the pair has no sentences. Getting the
  sentences goes through the reading help's own doors (`/lookup/api/plan`, `/lookup/api/getcorpus`) and
  their gate.
- **Copy into a deck…** (named "Keep this one" before the a0.8.0 review; the guide's anchor
  `words/origin.md#keep-this-one` kept): the exercise (with its `[^o]` origin and `[^p]` credit as footnotes, its pictograms copied
  in; an `image:` whose picture is not on this computer is dropped and the credit names only the copied ones,
  and an exercise that is only its pictures is refused with 409) goes into an ordinary deck of the Exercises door, by default a new one named `Words · <Language>`.
- The hub has six doors on both layouts, in the same order (Books, Videos, Studio, Exercises, Words,
  Review later); the computer's grid is three to a row (full rows at three, two and one columns), so the
  51-px reserve a waiting row of counts kept at four to a row is gone. The door's count is `nwdue`.
- **A harder word, tapped for its meaning** (lane S, A5): `next`'s answer carries the exercise's `help`
  ([{word, gloss, side, nth}], from `wordgen.help_of`). `words.js` `markHelp` finds the word as drawn — the
  nth time it is written on that side of the blank or of the word in colour, in the sentence's own run, so
  a Japanese or Chinese word is a run of characters and a Persian one stays in its right-to-left run — and
  makes it the one control for it: a `button.wd-help` (dotted underline) whose tap shows "word — meaning"
  on a line under the sentence (`p.wd-help-says`, `role=status`) and hides it on a second tap. In the
  app mode and on a touch screen the button is 48 px tall and wide (its padding taken back by a negative
  margin, so the line's height does not change). It is no hint: neither the page's Hint nor the
  exercise's `data-hint-used` is touched, and a right answer after it is still Good. On forms 1, 2 and 5
  only (wordgen: build the sentence's pieces are the controls; the full sentence's target sentence is the
  answer), and the harder word is never one of the bank's or the choice's wrong answers.
- **Sentences with no translation** (workstream 5): Settings' *lowest source* lists six (5 "Down to sentences
  with no translation, with the dictionary's meaning", 6 "Everything, the word alone too": each says itself with
  the list closed, the phase-2 review's B 33). The pair's
  page's *what the pack has* names them and how many words they help ("sentences with no translation, shown
  with the dictionary's meaning (N words had too few translated ones)", from `used.solo` and
  `has.solo_words`). A word's page shows such a sentence with "No translation: the exercise shows the
  meaning from the dictionary." The ⓘ sheet says what it is; Bad sentence blocks it as any other.
- **A corpus of an older format**: `state`'s corpus carries `format`, `old` (format < `DB_FORMAT`) and
  `solo`; with `old`, the pair's page says the sentences are of an older kind, with **Get the sentences
  again…**: the same sheet as getting them, titled so, its size said first and how much of it is sentences
  with no translation (`plan()`'s `solo`), through the reading help's doors. The reading help's own size line
  says it too ("X of it sentences with no translation, for the Words door").
- **A download is followed to its end** (a0.8.8), the same for the sentences, a dictionary, a frequency list, a
  list of sounds and a translation model (`watchCorpus` and its sisters): a question that gets no answer is asked
  again after four seconds; the card's line is looked for in the card that stands now, which another build's end may
  have drawn again under the open sheet; and a run that ended after the state the page was drawn from (`state`'s
  `at`, the server's clock) draws the page again as one seen to end does. An error gives the button back.
- Not in the offline shell: the door studies against the server (the app mode runs one locally).
- The door's own data attributes are `data-wd-*` where `lib/parseh.js` listens on the whole document: a
  `[data-build]` button is a book's PDF build there, and posted the pair's page.
- Tests: `tests/test_wordspage.py`, `tests/words_solo.mjs` (sentences with no translation), `tests/smart/page/words.mjs` with `tests/words_harness.py` (the builder is a
  stand-in there: four steps a second apart writing a fixture pack).

### What this deck needs (a0.8.11; `lib/deckneeds.py`, `needsCard` in `lib/words.js`)

One card on the pair's page of a computer, in place of the lines the pack's card and *Where the levels come from* had each
for itself. A part is a row: what it is for, whether it is here, and where it is not its own button with its size (each
through the door it had: `/lookup/api/plan`, then `getcorpus`, `getdict`, `getfreq`, `getsounds`, or Settings' pictures).

| Part (`data-need`) | Shown | *Get everything* |
|---|---|---|
| `dictionary` | always; *again* where it has no examples. Since a0.8.11 offered to a pair that is not thin too | gets it first: it cuts Japanese and Chinese sentences |
| `sentences` | always; *again* where they are of an older kind, or a collection is new, older, out of use or could not be had | gets them where there are none; never again |
| `english:<piece>` | a pair without English (`wordbridge.plan`), each piece by itself | the build gets them |
| `freq` | where the language has a list that ranks (not Japanese or Chinese, whose list is cut another way) | yes |
| `sounds:<key>` | where the language has a list of sounds | yes |
| `pictures` | always | last, once the pack is built and names them |
| `analyzer`, `model` | where the language has one: a choice, with a link to its own page | no |

`state.needs` is `deckneeds.needs(state)`; every part keeps its own rule of when it is offered. **Get everything and build**
says what it gets and how much, then starts the pack's build with `everything` (`POST /words/api/build {"everything": true}`):
one task, one bar, one Stop, gone on with after a restart. What cannot be had is passed and said in its row; only the
sentences are needed, and a build that cannot have them fails and says why. It is refused (409) while one of its parts is
being fetched from its own button. The card is open by itself where there is no pack, no sentences, or something to get
again; else folded, its heading saying what it offers. A device builds nothing and has no such card.

### How long a build takes (a0.8.11; `lib/wordpace.py`)

Above **Build the practice pack** and **Build it again** the card says how long it takes: as the last build of this very pack
took on this computer, with the same parts (the sentence model, the analyzer, a dictionary), by as many more or fewer
sentences as there are now. Where none was timed, or the sentences are over twice or under half what they were, it says
that the time is not known yet: another pack's pace would be a guess (the public Hindi and Persian collections have 8,661
and 8,514 usable pairs, and Persian's build takes about four times as long). Only the build is timed, not what is fetched
first; a build that was stopped or failed leaves no time. Kept with glossing's paces in `config/glosspace.json`, never synced.

### A pair with few sentences says so (4 December 2026; brief after the second evaluation, workstream 4)

`wordspage.few_sentences(bands)` reads the pack's meta `bands` (per level `words` and `usable`: the words with
three sentences or more, counted by the builder) and answers `{"words", "usable", "levels": [1, 3]}` when
fewer than `FEW_SENTENCES_LINE` (0.95, the evaluation's own line) of the words of levels 1-3 are usable, else
`None` (also for a pack built before `bands`). `pack_state` carries it as `few_sentences`, so the pair's page
on a computer and on a device that got the pack says it alike: a `[data-few-sentences]` line in the status
card, above Study, with the figures and the reason (few sentences in the language with a translation are free
to use). One rule for every pair; Hindi-English is the only one under it as the second evaluation measured it.
The name is not `thin`: `getfreq.thin(code, gloss)` is a pair whose sentences tie most ranks (a frequency list
and a dictionary are offered for it), another thing, and the pages say it in other words: "few sentences" is the
line's alone, and a pair whose sentences tie is said as one whose sentences "cannot tell common words from rare
ones" (most words appear in one or two of them). Tests: `tests/test_words_few.py`, `tests/words_few.mjs` (two
fixture packs, one under the line and one over it; a Hindi page that is both, its two things in their own
words), `tests/test_sync_packs.py` and `tests/app_words_pack.mjs` (the line on a device whose pack a sync
brought, under the line and then over it).

### A machine's reading of a source 5 sentence (lane C, 4 December 2026; brief 5.2)

**Decided with the owner, 2026-12-12: the packs carry the computer's readings, made when the pack is assembled**
("yes let's change it and let's do it in a0.8.3 version"). This reverses, for these readings, his decision after the
second evaluation (brief 5.2: a reading made on a tap and stored nowhere, "not in the sync"), so that a phone shows
the computer's readings without a translator of its own. Where the pack carries none, a reading is made on the
computer or device when asked, through the translators' seam (`lib/translators.py`, `lib/mt.js`;
`docs/languages.md`, *Adding a translator*), and kept nowhere: the page remembers it in `MACH` until it is closed.

- **In the pack** (`lib/wordmachine.py`; no format nor rules raise: a pack without them is whole, and its sentences
  keep the tap): `CREATE TABLE machine (src_h INTEGER PRIMARY KEY, text TEXT NOT NULL)`, keyed by
  `wordgen.sentence_hash(src)` as the transliteration line's `reading` table is, so the pack does not grow by the
  sentences' text; and meta `machine`, the credit read from the translator at assembly: `provider`, `name`,
  `source`, `licence`, `licence_note`, `engine`, `engine_licence`, `reliability`, `reliability_card`,
  `reliability_credit` (`translators.credit`), `from`, `to`, `model` and `model_built` (its `about()`), `made`
  (the day), `made_on` (this computer's name), `count`, `of`, `empty` (answers that were empty: no reading, so the
  tap), `bytes` (what the table takes in the pack). Meta `assembled_at` keeps the pack's file time from before the
  readings were written: `wordjobs.assembled` gives it to `_behind`, so writing them never hides a corpus or a
  dictionary fetched again after the build.
- **Which translator**: `translators.serving(lang, gloss)`, the one a tap gets, no second choice; it must run on the
  computer (`runs: "server"`). One that runs in a page (`runs: "page"`, in the browser or in the app) cannot serve
  it, and the pair's page says so, pointing to Settings → Reading help. Every pair it can serve,
  not only the ones studied. Never on a device, never on a pack fetched from another computer (it follows its
  maker: `fetched_from_id`).
- **The work** is a task, resume kind `wordmachine` (`wordmachine.start`, `resume`; serve.py registers it), counting
  sentences (`unit: "items"`), `BATCH` (8) at a time through `translators.translate`. **A build starts it** when it
  ends well (`wordspage._build_work` -> `wordmachine.after_build`), where a translator can; before the build,
  `keep_old` puts the old pack's readings into the part, so a rebuild reads only the sentences it adds. What was read
  is kept in `<pack>.machine.part` (the same table and the translator's `ident`; emptied for another translator), so
  **Stop** keeps it, **Start again** and a restart go on from there, and the memory rule's refusal
  (`ct2translate.Refused`) ends the task `stopped` with its sentence and "What was read is kept: Start again goes on
  from there." A translation program that stops under the work (a restart takes it down a moment before Parseh) is
  asked once more after `WAIT_AGAIN` (5 s), so a restart leaves the task running in its record and it goes on at the
  next start; a second stop ends it `stopped`, said in words. At the end the pack is copied, the table written into the copy (an old table dropped and the copy
  vacuumed first), and the copy put in place with one `os.replace`; the file's time moves, so the next sync carries
  it to every device that has it (`syncpacks.offered`'s `made_at`). A build replacing the pack meanwhile is seen (its
  time and size) and its new sentences are read in another round.
- **The exercise** (`wordgen.py`): `ex["machine"] = wordmachine.offer(pack, src, text, when)` -- where the pack holds
  the sentence's reading, also `"stored"` (the line) and `"by"` (the credit's `CREDIT_KEYS`, `made`, `made_on`, and
  `runs: "pack"`; never the model's id).
- **The study page** (`words.js` `machineOffer`/`machineDraw`): a `stored` reading is offered on the same press, in
  the same forms and at the same moment, whatever the device has, and drawn with no translator asked (section 7,
  choice 2: no second button for the device's own); its line, *Made by …* and caution are the stored credit's; its
  title and the ⓘ sheet say *Made on <computer> when the pack was assembled, and kept in the pack.* Without one, the
  tap below, as before. `stageText()` still strips `[data-wd-machine]`, so a stored reading never reaches the list of
  bad sentences.
- **The pair's page**: `state()["pack_machine"]` = `wordmachine.state(code, gloss)` = `{count, of, by, bytes,
  current, can, again, translator, why, fetched_from, task, kept, before}` or null without a pack (`before`, a0.8.4:
  the pack's `rules` below 3, assembled before a0.8.3 made the readings with it; said on every install). The card
  `data-wd-machine-card` is drawn where `machine` or `pack_machine` is, and says first (`data-wd-pack-machine`:
  `here` | `none` | `none-needed`) whether the pack carries readings, of how many sentences, by whom, on which day
  and computer, and the room they take; where they are made (`data-wd-pack-machine-where`, a device or a fetched
  pack); why none can be made here (`data-wd-pack-machine-why`, with Settings → Reading help); that another
  translator is in use now (`data-wd-pack-machine-other`). **Make the machine's readings with <name> · N sentences**,
  **Make the readings it lacks with <name>**, or **Make them again with <name>** (`data-wd-machine-make`, `POST
  /words/api/machine-make {code, gloss}` -> `{task, pack_machine}`, 409 in words when it cannot) is its own button;
  readings by another translator are offered again, never remade by themselves (choice 4). The work is drawn with
  every download's piece in `data-wd-machine-tasks` (lib/tasklist.js: its bar, Stop, Start again, Close).
  `wordjobs.delete` refuses while the readings are made.
- **When a reading is made, on the card** (a0.8.4, the owner's question of 2026-12-12: the paragraph said the
  exception as the rule). The card's paragraph under the translator (`data-wd-mach-how`, drawn where `machine` is;
  `words.js` `machineStage`/`machineHow`) says, in this order: the readings are made when the pack is assembled, by
  the assembling computer's translator, and kept in the pack (who made them is `packMachine`'s, not repeated); this
  computer's or device's translator (name, licence) reads a sentence here only where the pack has none, and keeps
  that reading nowhere, naming the case that applies; after the answer it can also translate any sentence, a
  person's included (**Translate it on this computer**); then the translator's own caution (`data-wd-machine-warn`).
  The case is `data-wd-mach-stage`: `nopack`, `none-needed`, `running` (the task runs), `here` (the pack carries
  readings: all of them, or the number it lacks), `fetched` (a pack made elsewhere, or any pack on a device, with
  none), `none-here` (`why`: no translator here can make them), `stopped` (an ended task, or `kept` readings beside
  the pack), `old` (`pack_machine.before`: assembled before a0.8.3, its readings made by the button -- the owner,
  2026-12-12: "Keep the button"), `not-made` (none, no task, nothing kept, `before` not said: an old pack or a step
  stopped and closed, said for both). The line's title and the ⓘ sheet of a reading made on a press say *when you
  asked, the practice pack having no reading of this sentence, and kept nowhere*.

- **Which exercises** (`wordgen.py`): `ex["machine"] = {"text": the sentence, "when": "now" | "after"}` (and the
  pack's `stored`, `by`, above) on a
  source 5 sentence (`SOLO`, no `dst`) only. Forms 1 and 2 (the blanks) are `now`: the reading sits where a
  person's translation would be. Form 5 (the meaning choice) is `after`: shown once answered, since it would
  give the answer away. Forms 3 and 4 never take a source 5 sentence; 6, 7 and 8 have no sentence. The block
  changes nothing else of the exercise (`tests/test_words_machine.py` compares with wordgen run without it).
- **The page** (`words.js` `machineOffer`/`machineDraw`): only where `ParsehMT.has(code, gloss)` names a
  translator; otherwise nothing is drawn and nothing is said. **Show a machine's reading** (`data-wd-machine-go`)
  says *Reading it…* with `aria-busy` while the model loads; the line `data-wd-machine-line` is tagged *A
  machine's reading*, the gloss in a `<bdi lang>`, then *Made by <the translator's name>.* (`data-wd-machine-by`,
  a0.8.3 phase 2: credited where it is shown, as the readers and the players credit theirs). The ⓘ sheet puts
  `data-wd-machine-credit` (the translator's name and its licence; never the model's internal id) above the
  sentence's own credit. The study page loads `/lib/mt.js`.
- **The pair's page**: `state()["machine"]` = `wordspage.machine_state(code, gloss)` = `{have, name, source,
  licence, size, plan, provider, shared, others}` or null where no translator can have the pair: the translator in
  use (a0.8.3: more than one may be here; Settings → Reading help chooses). The card `data-wd-machine-card` gets
  the model (`/lookup/api/plan` then `/lookup/api/getmodel`, the reading help's own doors, so also on another
  device: the translator a get fetches, `translators.offering`) and removes **the one in use alone**
  (`/lookup/api/dropmodel` with its `provider`). The card names it (*<its name> reads Italian into English here
  (42 MB)*, the one in use alone) and its button says what goes (**Remove <its name> for Italian → English…**; a
  `shared` one's names it alone); its sheet names it, names the one that reads after it
  (`others`), and says first that a `shared` one goes for every pair. A get or a removal here calls
  `ParsehMT.forget`, so every open page asks again who translates.
- **What is said of its reliability is the translator's own** (the owner's answers of 2026-12-11, workstream D):
  the line under a reading (`data-wd-machine-warn`), the card's sentence and the ⓘ sheet's are the serving
  translator's `reliability`, `reliability_card` and `reliability_credit` (`translators.reliability`, carried by
  `describe`, `ParsehMT`'s `by` and `machine_state`); `lib/words.js` names no model. The first translator's are
  a0.8.3's words ("Often wrong: a small model made it, and no person checked it."), in that one wording under the
  reading and beside its name on the ⓘ sheet (no `reliability_credit` of its own: answer W3 below); the card keeps
  its sentence ("A machine’s reading is often wrong: it is a small model’s guess, and no person checked it."), which
  says the same; one that says nothing gets
  `translators.RELIABILITY_UNKNOWN`, which claims nothing of its size. The reading stays as it is, so that better
  translators serve it the day they are added: `docs/languages.md`, *Adding a translator*, step 6.
- Tests: `tests/test_wordmachine.py` (the pack's readings: made, keyed, credited, offered, Stop and Start again, the
  memory rule, a rebuild, a copy), `tests/test_sync_packs.py` (`test_the_computers_machine_readings_come_with_its_pack`),
  `tests/words_machine_pack.mjs` (a real computer and a real app-mode device with no translator: the card, the memory
  refusal, Stop, a restart, the next sync, the press and the ⓘ sheet there), `tests/test_words_machine.py`,
  `tests/smart/fn/glosses-providers.py` (`Preference`), `tests/smart/page/glosses-machine.mjs` (the
  made-up translator of `tests/fixtures/translators/fixedline.py`, also preferred over the first one for the same
  direction (part a2), in the app mode at 390 px; with `PARSEH_MT_FROM=<an mt/>` also a real model, never
  fetched), `tests/smart/page/glosses-translators.mjs` (two made-up translators for Italian into English, one run in the page and one on
  the server: the line is the chosen one's, then the other's after the choice changes; the pair's Remove) and
  `tests/test_translator_callers.py`.

### The exercise's sentence, its words and its translation (a0.8.1, lane D: workstreams 4 and 5)

- **Data** (`wordgen.make`, forms 1 to 5): `ex["sentence_view"]` = `sentence_view(s, code)` = `{"text", "lang", "dir",
  "marks": [[start, length], ...]}` -- the sentence as the exercise writes it (`_clean`ed) and the spans that are the
  card's word, in UTF-16 units (the page's).  A list of spans, so a word of several pieces (the compound verbs of
  workstream 3) needs no new shape: `wordgen.marked_run(view)` (the meaning choice's coloured run) and `words.js`
  `markedSentence(view)` / `gapped(view)` are the one place each side draws the marks.  `ex["translation"]` =
  `translation_of(s, gloss)` = `{"text", "lang", "dir"}` for a sentence a person translated (`dst`), None for a
  source 5 sentence (no `dst`) and for forms 6 to 8; a pivoted pair's is shown plainly, as the cue shows it (the
  ⓘ sheet says it came through a third language).  `exercise_view` adds `translation.html` =
  `wordspage.translation_html`: the translation written as an `explanation-correct` and drawn by the renderer
  (`htmlgen._ex_explanations`, the decks' block, `.ex-explanation ex-explanation-neutral`), taken out of that drawing
  and given `lang`, `dir` and `data-wd-translation`.  A cloze's cue for a sentence with no translation is a mark of
  its own: `The word means: [meaning]{no-bold}`.
- **Blocks** (`words.js` `layoutBlocks`): the prompt keeps the instruction; the prompt's `{no-bold}` run (the
  translation, a cue) moves into `div.wd-gloss[data-wd-gloss|data-wd-cue]` with the gloss language's `lang`/`dir`;
  the meaning choice's target run moves into `div.wd-sentence[data-wd-sentence]` with the target's; a cloze's
  `.ex-fill` (already its own line with `lang`/`dir`) is marked `data-wd-sentence`; the full sentence's
  `.ex-translate-text` gets the gloss's `lang`/`dir`.  A wrong verdict's answer is `[data-wd-answer]`, a line of its
  own in `judge_lang`.  After the check (`afterAnswer`, right or wrong): `translation.html` is appended to the
  exercise, after any explanation of its own; forms 3 and 4 get the sentence under the body (`markedSentence`).
  Before the check the translation is in the page only where the form shows it as the question (1 to 4).
- **A tap on a word** (`wordsInto`: `Intl.Segmenter` word segments, else a letters regex, each a
  `span.wd-w[role=button]`; the gap, the word in colour, a harder word's button, the transliteration left out).
  POST `/words/api/look {code, gloss, text, closed}` -> `wordspage.look_word`: the pack's entry by the form
  (`wordstore._pack_key`), then `lookup.look_up(code, text)` (inflected forms, unspaced scripts, short words the pack
  leaves out), a headword the pack has given the pack's meanings (gloss language), else the dictionary's
  (`_dictionary_meanings`: senses in the gloss language, an English entry's translation table, else its senses with
  `in` saying their language).  `closed` = the asked word's key while the exercise is open: a word that resolves to
  it answers `{"state": "closed"}`.  The asked word in colour is `[data-wd-asked]`, a control that says "opens after
  the answer" (left plain, Chrome's touch adjustment moved a finger's tap to the neighbouring word and opened it);
  after the check it and a cloze's gap open (`data-wd-asked-open`).  The answered body is inert except the cloze's
  line (`lockBody`: its fields read-only, a tap on its gap taken by the page's capture listener).  The cloud
  (`[data-wd-cloud]`) says where its entry came from and offers **Add to my words…** (`addWord(null, head)`: the
  door's own Add a word, opened on the word).  It counts as nothing: no hint, no answer.  `.sheet .fa:hover` (the
  renderer's, which lit the whole sentence and stayed lit after a tap on a touch screen) is off on the study page;
  a harder word's button is no longer widened sideways inside a sentence (its neighbours are controls now).
- **Copy** (`lib/roundtrip.js` `RT.copy`: the app's `ParsehApp.copyText`, read back; else the browser's clipboard;
  else `execCommand`): **Copy the sentence** (`data-wd-copy`) before the answer on forms 1, 2 (with `___` for the
  gap) and 5, after it on every form with a sentence (whole); **Copy the translation** (`data-wd-copy-tr`) after the
  answer where there is one.
- Tests: `tests/words_sentence.mjs` (`tests/words_sentence_harness.py`: English glossed in Persian and in Italian,
  Japanese, dictionaries with the short words), `tests/app_words_sentence.mjs` (a device whose computer is
  SIGSTOPped: the cloud from the device's dictionary, the copy, the translation).

### After the answer: the readers' help (a0.8.3)

The owner: for a sentence a person translated, keep the choice to ask a translation model, and everything the
books and the videos allow, such as looking up a word that is not glossed -- on a computer with its own
translator, on another device with its own or a linked computer's through a job; not the machine translation of
the decks' making, and only after the answer.  Files: `lib/wordsafter.py` (the doors), `lib/wordsafter.js` and
`lib/wordsafter.css` (the page's part), one block each in `lib/wordspage.py` (`_api` hands the doors over; the
study page loads the two files) and `lib/words.js` (`afterAnswer` hands the answered exercise over, `openCloud`
hands over a tap the pack has no entry for, `stageText` leaves the live line out of the list of bad sentences;
`afterCtx` and `afterCloud` are the seam).

- **The gate is the answer.** Nothing of this is drawn, fetched or asked before the check, right or wrong, in any
  form: `ParsehWordsAfter` is handed nothing until `afterAnswer`.  Before it a tap on a word opens the tap's short
  entry as before; the asked word stays closed (`closed`, the dictionary's door refuses it too).
- **The word, as a reader shows it.** After the answer a tap on a word the pack has no entry for (the pack's entry
  stays first and unchanged) POSTs `/words/api/dict {code, gloss, text, sentence, closed}` ->
  `wordsafter.dictionary` -> `serve.Handler._lookup_answer` (the code behind a book's `__lookup` and the player's
  `/youtube/api/lookup`, now a method that returns its answer): **The dictionary — not a gloss**
  (`data-wd-dict`), up to four entries with the headword, its sound, part of speech, the analyzer's chip
  (`data-wd-dict-here`) where one is chosen, the source's register note (`data-wd-dict-note`), a verb's parts
  (`data-wd-dict-vb`), the meanings in the gloss language (`_dictionary_meanings`, as the tap's), how the word was
  reached and the dictionary's source and licence (`data-wd-dict-src`); then **A sentence somebody translated —
  not this one** (`data-wd-pairs`): the corpus's sentences that share the word, the exercise's own left out, the
  corpus credited (`data-wd-pairs-src`), **Load more** (`data-wd-pairs-more`); then *From the dictionary on this
  computer|device, as a book's reader shows it.* and **Add to my words…**.  Nothing found: the tap's own words.
- **The sentence, read by a machine now.** One action of its own on every answered sentence, beside the stored
  reading's **Show a machine's reading** (source 5): **Translate it on this computer** (or *this device*;
  `data-wd-live-go="here"`) where `ParsehMT.has` names a translator, through the page's seam; and **Translate it on
  <computer>** (`data-wd-live-go=<its id>`) for each linked computer that said it accepts jobs and has a translator
  for the direction that runs on it (`GET /words/api/live-where`: `send`, `computers [{id, name, can, why}]`).  A
  linked computer that cannot says why in words where its button would be (`data-wd-live-why`); a computer with no
  translator of its own says *No translator reads X into Y on this computer: Settings → Reading help gets one.*
  (`data-wd-live-none`); a device with neither draws nothing.  The choice is made at each press and remembered
  nowhere.
- **Through a job** (`docs/sync.md`, *A button's job*): `POST /words/api/live-ask {code, gloss, text, to}` ->
  `syncjobs.ask("translate", ...)` offered to that computer first; the page follows `GET /words/api/live-job?id`
  every 250 ms, saying *Asking <computer> to translate it… N s. You can leave this page: nothing waits for it.*  At
  the page's deadline (`wordsafter.DEADLINE`, 30 s) it cancels the job and says *<computer> did not answer in 30
  seconds: it may be off, asleep or out of reach of this device, so the job was taken back.*; a failure says
  *<computer> could not translate it: <why>.*; both then offer the own translator's button (*... instead, if you
  like.*).  Leaving the page cancels the job (`pagehide`, `sendBeacon` to `live-cancel`).  Refused at once, in words
  (409): send off, a computer not linked, one that said it cannot.
- **The line** (`data-wd-live-line`): tagged *A machine's reading*, the reading in a `<bdi lang>`, *Made by <the
  translator's name> on <this computer|this device|the computer's name>, when you asked.* (`data-wd-live-by`),
  and the translator's own caution sentence (`data-wd-live-warn`, its `reliability`).  Kept nowhere: not in the
  store, not synced, not in the list of bad sentences; the job's record loses the sentence and the reading once the
  page has read them (`syncjobs.forget_result`).
- **What the readers have that this leaves out**: the chunk's share marked in the reading (`ParsehMT.align`: a
  second call, and a second job through a computer; the exercise's sentence is the whole of what is read); the
  definitions switch (the meanings are in the gloss language already); the variety note (the pair's variety is the
  pack's, said on the pair's page); the chatbot's prompt (an editing source of the studio); Anki and Review later
  (the copy buttons and Add to my words do that here).
- **The words of a picture card** (a0.8.4, the owner: "a pictogram-only word should allow the user once it has
  answered to see the word from the dictionary"). The four types with pictograms and no sentence --
  `picture_choice`, `picture_name`, `picture_word` and `match_pictures` -- have no `sentence_view`, so nothing on
  them opened. After the answer every word on them is a control as a sentence's asked word is (`wd-w-open`,
  `data-wd-pic`, `data-wd-asked-open`, a button role, a focus ring, Enter and Space, Android's back closes the
  cloud): `picture_choice` the word of its question; `picture_name` the four words of its options
  (`r.after.words`, `[{text, key}]`, wordgen); `picture_word` the typed field, the verdict's answer and a flip card's
  back; `match_pictures` each word of the match (`r.match.rows`, in the order of its items), once the whole match is
  answered. Each opens BY ITS KEY (`/words/api/look` `key`: a compound its own entry): the pack's entry first, then
  `ParsehWordsAfter.more` adds under it the readers' dictionary entries and the sentences somebody translated that
  hold it, with Load more (`/words/api/dict`, no sentence left out). Before the answer the word of a
  `picture_choice` question says "This is the word the exercise asks: it opens after the answer."; the options and
  the match's words stay plain. The options and items that hold the words are no buttons once answered (`role
  group`, out of the tab order), the body's presses but on a word stopped before the renderer, so the answer stays
  as it was. Nothing is drawn by itself. `words.js` `pictureClosed`, `pictureOpen`; tests
  `tests/words_picture_open.mjs` (`tests/words_picture_harness.py`: a Persian pack with pictograms and its
  dictionary, the Spanish one; a computer at 1280 px and the app mode at 390 px).
- Tests: `tests/test_words_after.py` (the kind and the doors, two installs through `tests/syncfake.py`),
  `tests/words_after.mjs` (the gate, the line, the readers' entries, the list of bad sentences, a pair with no
  translator: a computer at 1280 px and a finger at 390 px), `tests/app_words_after.mjs` (a device in the app mode
  and a computer over the real pairing: both buttons, the job's round trip timed, the record, accept off, a
  SIGSTOPped computer given up within the deadline; `WAFTER_REAL=1` gets quickmt through the computer's own
  Settings → Reading help from Hugging Face).

### A compound on the study page (a0.8.1, lane F: workstream 3's page side)

The builder's contract above (`span`) read by the study page, one rule for every language:

- **Every piece marked.** `wordgen.pieces_of(pack, s)` reads the `span` rows as `wordpack.spans` does (without
  importing the builder: a device draws exercises too), `[(at, len)]` for a sentence with none and for a pack built
  before the table. `sentence_view(s, code, pieces)` gives a mark per piece (دوستت and دارم, "rufe" and "an"), so the
  meaning choice colours each (`marked_run`), and the sentence after the answer of forms 3, 4 and 9 marks each
  (`words.js markedSentence`).
- **The cloze blanks the compound whole.** Where its words stand together, `sent.at/len` already covers them: one gap
  (دوستت دارم). A piece standing apart gets a blank of its own (`_gaps`): `text: [Ich [[w]] dich morgen früh wieder
  [[w2]].]{tl}` with `- [w2] [an]{tl}`; the bank offers each piece among the wrong words; typed, the page joins the
  fields in order and `accept` is the pieces joined ("rufe an"); the answer said after a wrong one is "rufe … an".
  The reading or transliteration line has a gap for every piece (`sentence_reading` takes a list of blanks). **Copy
  the sentence** gives a gap a piece apart ("Ich ___ dich morgen früh wieder ___."), one for pieces together.
- **The tap.** Before the answer each piece is the word asked: it says "opens after the answer", and none is a word
  of its own to open. After the answer a tap on any piece (a coloured word, a filled gap) sends `key` with the text
  to `/words/api/look`, and `wordspage.look_word(..., key)` answers with the pack's entry of that word alone: the
  compound's (دوست داشتن: like, love), never a piece's (دوست "friend").
- **Never a harder word.** `help_of(s, pieces)` leaves out a harder word that overlaps any piece (the builder already
  keeps them out; a pack's `help` is not trusted to).
- **The meaning a sentence carries, in a pack of lane C's rules.** `wordgen._strict(pack)` (meta `rules` >= 1): an
  unsorted sentence of a word with one translation carries no meaning (`_meaning_here(..., strict)` gives None), so
  no meaning choice is asked of it; the builder read its translation and found none of the word's meanings there. A
  pack of older rules reads as before. The cloze may still review the word from it.

Tests: `tests/test_wordgen_compound.py` (packs built from fixtures: دوستت دارم, دوست ندارم, anrufen, give up; five of
its six failed on 39960c32), `tests/words_compound.mjs` (the study page driven: the marks, the closed and opened
taps, the two fields, the copy, the bank's one gap; Chromium on a computer and a phone, WebKit on a phone and a
tablet; failed on 39960c32).

### A compound in a sentence (a0.8.4, rules 4)

One rule for every language: **a compound is one word wherever it stands**, not only on its own card (above). Here
is the contract the builder writes and the pages read; how the builder finds them is "Compounds found in every
sentence" below.

- **`compound`**, a table of its own, additive as `span` and `reading` were: for each sentence (`sent.id`), every
  compound that is a word of the pack (`word.key`, a key with a space, or a separable verb's one-word key) standing in
  that sentence, **a row per piece**: `(sent, key, nth, at, len)`, `at`/`len` in `src` as `span`'s, `nth` 0 for the
  first find of that compound in the sentence and 1, 2 … for another. The card's own word is listed too where it is
  a compound (its pieces are also its `span`). A pack without the table (built before a0.8.4) reads as before: the
  pieces are words of their own.
- **`sent.others` names the compound, never its pieces**: `["آن","چیزی","نیست","من","سفارش دادن"]`. A sentence is
  readable (a sentence's known share, `wordgen._known_share`) only once its compound is known.
- **No card asks a piece of a compound standing in its sentence.** A sentence holding سفارش دادم is no sentence of
  دادن's or سفارش's card: the piece's card takes another sentence. (Where the translation and the alignment carry
  none of the compound's meanings, the pieces are words of their own in that sentence, and the sentence has no
  `compound` row for it.)
- **The harder word is never a piece.** When the word a sentence glosses on a tap (`help`) stands inside a
  compound, the help is the compound: `{"key": "سفارش دادن", "at", "len", "gloss": "ordinare", "pieces": [[at, len],
  [at, len]]}`. `at`/`len` are the whole where the pieces stand together and the first piece where they stand apart,
  as a card's `at`/`len` are; `pieces` lists every piece, the first included, in order. A help with no `pieces` is
  one word, as before.
- **A help's `gloss` is the meaning its sentence gives** (E3): the word's sense whose translation the sentence's
  translation carries, as the alignment chooses it; where no sense names the aligned words, those words as the
  translation writes them. A harder word whose sentence gives it no meaning takes no help there (and a pair kept only
  for that help is not kept, as before).
- **On the page** (a0.8.5): **a word tapped in a sentence opens the
  compound it stands in, first, and then the word alone**, before the answer as after it, on a computer, a phone and
  in the app.
  - The study page is sent the sentence's compounds (`compounds`, `lib/wordpieces.py`: each piece as written, its side
    of the word asked, which occurrence there, every piece of the word asked left out of the count) and `compounds_read`
    (the pack looked at this sentence: one of its own, in a pack with the table). `wordspage.exercise_view` passes a
    fixed list of an exercise's fields (`PAGE_FIELDS`), and every other is named with the reason it is kept back
    (`KEPT_BACK`); a test fails on a field in neither (a0.8.4's `compounds` never reached a page).
  - Every piece is marked, however it is written: a piece the page draws as several word controls (می کنم: «می»
    and «کنم») is marked on each, a piece with the non-joiner (می‌کنم) or punctuation beside it (گرفتم.) on its one
    control, the pieces apart (rufe … an), the same compound twice (each place its own group: a pack of a0.8.4 wrote
    the second place at the first's offsets, which the page's server mends), two compounds in one sentence.
  - The word asked stays closed until the answer ("This is the word the exercise asks: it opens after the answer."),
    and so does every piece of its own compound. A compound the card's options could name (one of its meanings an
    option of "Choose the meaning", the compound itself an option of the bank) opens after the answer only
    (`before: false`).
  - The cloud: the compound first, as its own entry (its headword, its sound where the dictionary has one, its part
    of speech, its meanings as the pack teaches them), every piece lit; then **"The word alone"**, smaller (تماس:
    call, contact; گرفتم: گرفتن, to take). "From the …" is said once; "Add to my words…" adds the compound.
  - **A compound the pack has no row for** (a sentence of one's own, a book's, a compound that is no word of the
    pack): `/words/api/look` is told the sentence and the tapped word's place, and asks the pack's rows first, then
    the dictionary, through `lookup.around`: the tapped word with its neighbours, a run of two to four written
    words looked up as one form (تماس گرفتم is a form of تماس گرفتن; فکر می کنم, the prefix joined, of فکر کردن),
    and a verb whose pieces stand apart (rufe … an, a form of anrufen). Where the pack looked at the sentence and
    refused the compound (a word of the pack, no row: the translation did not carry it), the word alone comes first
    and the compound under it, "Also, with <the other words>: …". A device with no dictionary answers from its pack
    alone, as before.
  - **Never a compound that is not in the sentence**: an entry of several words reached through one word is offered
    only where its other words stand in the sentence (`lookup.in_sentence`, `RULE_COMPOUND_IN_SENTENCE`, at reading
    time: a conjugation cell that lost its first word made گرفتم a form of اندازه گرفتن, "to measure", in 39 of
    the 927 two-word verbs of a Persian extract). With no sentence (the dictionary's own search box) nothing changes.
  - **The readers** (a book's and a video's look-up, the gloss editor's sources sidebar, the door after the answer)
    send their sentence to `serve.py _lookup_answer`, which reads the chunk in it (`lookup.in_context`): the same
    rule, and each word carries `compounds`, the entries of several words standing around it. The sidebar shows them
    first; the book's and the video's clouds do not draw them yet.
  - **Unspaced languages** (Japanese, Chinese) have no compound table: the page's cutter gives 勉強する whole, and
    `lookup.around` asks the dictionary's own segmenting of the sentence for the entry that covers the tapped word and
    is longer than it (電話 in 電話をかけた opens 電話をかける). The readers' `compounds` are for spaced languages only.

### A pair without English: English's material (a0.8.4, rules 4; the brief's A, the owner's rule of 2026-12-13)

The builder's side of the contract. A pair in which neither side is English (fa-it, it-fa, ja-it, de-fa, ar.egy-it)
is built with English's material when it is on the computer: the sentences of xx-en and en-yy and the English
dictionary's translation tables. What fetches them, and what the pack card says, is the pages lane's (`_build_work`).

- **`wordpack.bridge_pieces(code, gloss)`**: `[]` for a pair with English on a side; else, in the order a build gets
  them, `[{"id": "sentences:fa-en", "piece": "sentences", "pair": ["fa", "en"], "path": corpus/fa-en.db},
  {"id": "sentences:en-it", "piece": "sentences", "pair": ["en", "it"], "path": corpus/en-it.db},
  {"id": "dictionary:en", "piece": "dictionary", "lang": "en", "path": dict/en.db}]`. A variety's half is its own
  corpus (`ar.egy-en`).
- **`wordpack.build(code, gloss, ..., missing={id: why})`**: the pieces the caller could not get, with why in the
  learner's words ("no network", "too little disk: 3.9 GB needed"). A piece with no file and no reason given is
  "not on this computer".
- **meta `bridge`** (JSON; absent in a pack with English on a side and in a pack built before a0.8.4):
  `{"sentences:fa-en": {"built": "2026-12-07", "pairs": 92663}, "sentences:en-it": {"built": "2026-12-07",
  "pairs": 110000}, "dictionary:en": {"built": "2026-12-07"}}`; a piece built without is `{"missing": "<why>"}`.
  `built` is the piece's own meta `built` (its date); `pairs` the sentence pairs the build trained on from it.
- **`wordpack.bridge_behind(meta)`**: the ids of the pieces the pack was built without (`missing`) whose file is here
  now: the pack is behind, and the page offers "Build it again". A piece fetched again (a newer `built` than the
  pack's) does not make it behind.
- **meta `has`**: `aligned` the training pairs (every translated pair together, `ALIGN_MIN_PAIRS`), `aligned_through`
  "en" where the pair was aligned through English, else absent; `translation_tables` "bridged" where English's tables
  named the senses (C).

**The pages' side** (`lib/wordbridge.py`; lane `pages`):

- **Always.** Every pair in which neither side is English (`wordbridge.needs`): no tick box, no threshold on its
  direct pairs, so a richly linked pair (es-pt) gets it too. The packs of xx-en and en-yy are not built.
- **`wordbridge.plan(code, gloss)`**, for the pack card (wordspage `state`, beside `dict_plan` and `pack_plan`):
  each piece of `bridge_pieces` with its name, `have`, its credits (Tatoeba, CC BY 2.0 FR, and each outside
  collection that pair has ticked with its own licence; Wiktionary via kaikki.org, CC BY-SA 4.0) and its
  `download`/`kept`/`peak` from the getters' own plans with `probe=False` (getcorpus.MEASURED and its collections,
  getdict.MEASURED): **a page looked at sends no request**. `get` lists the ids a build fetches, in order; the totals
  are theirs (the peak is the dictionary's on top of what the corpora before it keep). `get` empty: the card says
  nothing extra. `wordbridge.said(plan)` is the card's words and the button's total (`· 3.90 GB` for fa-it on a
  computer with nothing: 255 MB + 213 MB + 3.43 GB to download, 875 MB kept).
- **The gloss language's own dictionary** (the owner, 2026-12-14: "Yes, add it to the pieces"): a fourth piece of
  every pair without English, `dictionary:<gloss>` (`dictionary:it` for fa-it, `dictionary:fa` for de-fa), after the
  English dictionary: its word forms ("devo", "mani", "libri") count as forms of the meanings English's tables name
  (the builder reads its form table, `has.gloss_forms` "dictionary"). Its sizes are getdict.MEASURED's (Italian's
  779 MB to download, 159 MB kept, 939 MB peak; Persian's 96 MB, 23 MB). The card says it with its source and
  licence, "for its word forms", and the intro names it ("English's material and the Italian dictionary, which help
  it find each word's meaning"); fa-it on a computer with nothing is then `· 4.7 GB` (4.68 GB to download, 1.03 GB
  kept). It is fetched as the English dictionary is (`getdict.build("it")`: "Getting the Italian dictionary, 4 of 4
  (779 MB)"), with the same Stop, disk check, `missing` and "no network" rule; nothing is said where it is here.
  `wordpack.bridge_pieces` names English's three pieces; `wordbridge._pieces` adds this one where it does not, and
  **`wordbridge.record(path, code, gloss, missing)`**, after `wordpack.build` in `_build_work`, writes its line into
  meta `bridge` as the builder writes its own (`{"built"}` or `{"missing": why}`), leaving a line the builder wrote
  alone; `wordbridge.behind` counts it as `bridge_behind` counts English's. Settings' Remove lists it as `dict:it`.
  `wordbridge.what(ids)` names the pieces a pack went without ("English's sentences and dictionary", "… and the
  Italian dictionary") for F2's line and the behind line.
- **A variety's half not offered** (`getcorpus.offered`: ar.gulf has 81 pairs with English) is `skipped` with why,
  said once on the card, and goes to `missing` with that why; F2's line offers no action for it.
- **`wordbridge.fetch(...)`**, first in `_build_work`, before the thin pair's dictionary and frequency list: each
  missing piece in order, the sentences first (`getcorpus.build(xx, "en")` with `collections=None`, the person's
  choice on that pair's page) and the dictionary last (`getdict.build("en")`), on the build's bar, with its Stop
  (`download.Cancelled` goes up; what came is kept) and its Wi-Fi hold for a resumed build. A piece whose peak is
  more than the disk has is not started ("too little disk: 3.87 GB needed"); a getter that fails is "no network"
  where it could not download, and **after a "no network" the next pieces are not tried** (offline is silence: each
  would wait out its own timeout) and are missing for the same reason. -> `{"fetched", "missing"}`; `missing` goes
  to `wordpack.build(missing=...)` and the task's result, so the pair's page says it once.
- **Behind:** `wordbridge.behind(code, gloss)` is `wordpack.bridge_behind` on the pack's meta: a piece built
  without and here now. A piece fetched again does not make a pack behind.
- **Get the sentences** of such a pair says under its button `wordbridge.corpus_note`: "Building the practice pack
  will also get English's material: …, 3.90 GB to download."
- **Settings → Reading help** (the computer's `lib/lookuppage.py` and the app's `lib/appsettings.js`): `/lookup/api/
  status` carries `pack_uses` (`wordbridge.uses()`: `{"corpus:fa-en" | "dict:en": ["Persian glossed in Italian",
  …]}`, every pack here without English, `{}` on a device), and Remove adds "The practice pack of Persian glossed in
  Italian is built with it; its next build gets it again."
- **A device builds nothing**, so it never fetches any of this, and its card says none of it.

### The dictionary's entries in the pack (a0.8.5, rules 5; the meanings brief G)

The pack keeps, for every word, the dictionary's entries of its spelling, whole, and where each meaning comes from,
so a device with no dictionary and a prebuilt pack (a0.8.6's) can show them. Made at assembly on a computer
(`wordpack.entry_rows`, `RULE_PACK_ENTRIES`); it travels with the pack by sync. `PACK_FORMAT` stays 3: tables
added, read with a fallback.

- **`dentry`** (key, entry, nth, head, sound, pos, parts, lines, said, words): one row per entry of the word, in the
  dictionary's id order (`nth`); `sound` as the readers say it (`translit.from_ipa`, else the source's
  romanisation tidied); `parts` a verb's parts as the readers' panel writes them (`verbs.build`'s short line);
  `lines` JSON `[{"t": the line as written, brackets and all, "tags": its tags, "stale": 1 obsolete or archaic as
  lookup ranks it, "aux": 1 an auxiliary's line}]`, every line, the stale ones included; `said` the language the
  lines are in; `words` the gloss language's words an entry's translation tables give it where the lines are not
  in the gloss language (a pair without English), as `wordspage._dictionary_meanings` reads them. A compound's
  entries are its own.
- **`meaning`** (key, trans, entry, line, via, unit, kind): one row per `trans` row. `entry` and `line` say which
  entry and which of its lines (0 the first) the meaning comes from, -1 and -1 for a meaning only the sentences
  name ("Not in the dictionary"); `via` the English sense a translation table stood under, for a pair without
  English; `unit` as "Units and keys" says; `kind` as "A meaning is earned" says. (`trans.dict_sense` is still the
  line counted over all the word's entries.)
- **`role`** (src_h, at, len, key, pos; a0.8.5, the function-words brief): the role the analyzer read a word in, as
  the dictionary labels it, where the reading agreed with the pack's filing ("The analyzer only says which of a
  word's entries a sentence uses"); a row with `at` −1 for a word the pack does not teach (را). Empty in a pack built
  without the analyzer, absent from one built before.
- **Read by** `wordgen.entries(pack, key)` -> `{"entries": [...], "meanings": [...]}` (a meaning `trans_ok` hides is
  left out), empty lists for a pack built before; `wordstore.word_page` returns it as `dictionary`. The pages' block
  "In the dictionary" (the brief's H) is drawn from it: "The dictionary's entries on the pages" below.
- **The credits.** The entries are the dictionary's own text, under the source and licence the pack's credits name
  already (meta `has`, the pair page's sources): no new source.

### The dictionary's entries on the pages (a0.8.5; the meanings brief H)

One block, **"In the dictionary"**, drawn by one renderer wherever it stands (`wordspage.dictionary_view` reads
`wordgen.entries`, `wordspage.dictionary_html` draws it; `lib/words.css` `.wd-dicts`).

- **The marks.** Given the card's meaning (`card`, the folded trans; `''` a card of the word's own unit, as a gloss
  card asks the word whole: every meaning of that unit; a word with no `meaning` row, taught by its gloss alone: the
  line that reads as its gloss, case and spaces aside), its line is `this` ("this card's meaning") and its entry
  first; the pack's other meanings `also` ("also taught"), with "a unit of its own" where the meaning's unit is not
  the card's. No card (the word's page, Add a word, a match's other row): `taught`. `entry`/`line` -1: "Not in the
  dictionary: this card's meaning, "…", comes from N translated sentences." (another taught meaning: ""…", also
  taught, comes from …"). A verb's parts are drawn `dir="auto"` (labels and forms mixed). Tags in brackets, stale lines dimmed, the fourth entry and after
  in `<details>` "N more entries", `getdict.SOURCE` and `getdict.LICENCE` under it. A pack with no rows for the word
  (built before rules 5): `None`, nothing drawn.
- **After the answer.** `GET /words/api/entries?code&gloss&key&card&asked=1` -> `{"html", "has"}`; the study page asks
  it from `afterAnswer` and the self-rated card's Show only (the gate of "After the answer: the readers' help"), and
  puts it after `.dk-answerbar` (the bar is fixed at the foot on a phone and in the app; on a computer the block is
  under Next). A match adds one `<details data-wd-dicts-fold>` per other row, asked when opened.
- **The cloud.** `look` with `closed` empty and `card: {key, trans}` adds `entries_html` for the pack's first entry
  (the card's line marked only when the tapped word is the card's), its first entry open and the rest behind "N more
  entries" (`shown=1`: the cloud stays a cloud); before the answer nothing changes.
- **The word's page** draws it in place of Senses (with each taught line's sentences); a pack built before keeps
  Senses. **Each meaning's pictures** (a0.8.5, pictures by meaning): `dictionary_view` gives each line and each
  "not in the dictionary" meaning `pics`, from `wordgen.picture_meanings` (a taught meaning's and another
  translation's alike, under the meaning they picture), only those on this computer, at most `PICS_SHOWN` = 4;
  `pics_else`, those of a translation no meaning row names. Drawn on the word's page only (48 px, on white, as
  ARASAAC draws them), `wordgen.CREDIT_SHORT` once at the foot; none for a meaning with none, nor in a pack built
  before (no `agree`). `types_left_out` counts a word askable by picture only by a pictogram `PICTURE_AGREE` or not
  compared (`agree` NULL or -1). **Add a word**: `add` marks each found word `entries`, and those get the folded block.
- **Your words, one row per unit.** `wordstore.word_list` gives each row of the page `per_unit` (`_per_unit`: one
  item per unit not retired, `{unit, meaning, stage, step, due, due_in, last, answers, again}`, its meaning through
  `wordgen.unit_map`/`members_of`, "bank, bench" for a unit holding both; a pack before rules 5: one per schedule;
  additive, the row's own fields unchanged). `lib/wordlist.js` `rowsOf` draws a word of two units or more as one
  row each (`data-wl-row` = the unit's key), its Study again and Forget… on that unit; the count stays in words.

### The pack checks itself (a0.8.4, rules 4; the brief's F)

At the end of every build the pack measures itself, into meta `check` (JSON; absent before a0.8.4) and the build's
log:

```
{"meanings": {"words": 875, "function": 509, "examples": ["non", "il"]},
     -- words with a meaning; those whose first meaning is a function word of the gloss language that no dictionary or
     -- table names for the word; the commonest such words, most words first (at most three)
 "helps": {"helps": 1204, "unsaid": 3},
     -- helps, and those whose meaning is not in their sentence's translation
 "aligned": 8030, "through_english": true,
     -- the training pairs (0: not aligned), and whether the pair was aligned through English
 "compounds": {"found": 120, "kept": 44, "sentences": 310},
     -- the compounds found in the sentences, those that are words of the pack, the sentences whose word list names one
 "piece_cards": 0,
     -- cards whose own word stands inside a compound in their sentence (a compound's card counts, inside a longer one)
 "unnamed": 52,
     -- meanings of a pair without English that only the alignment gave, left out (RULE_BRIDGED_NAMED_ONLY)
 "over": ["meanings"]}
     -- the measures over their limit (wordpack.CHECK_LIMITS: meanings 0.05, helps 0.05)
```

The pack card's line (lane 2, F2; `wordbridge.check_line(meta)` -> `{"line", "action"}` or None) reads `over` and
the numbers, nothing when `over` is empty:
- meanings: "509 of 875 meanings are words like "non" or "il"" (the first two `examples`; "function words" with
  none); helps: "300 of 1,204 helps show a meaning their sentence does not give"; both joined by "; ".
- the action, only where the pack's `bridge` names a missing piece that building again could bring: "; it was built
  without English's sentences: Build it again once online" (every why "no network"), "… once there is room" (every
  why the disk), "… Build it again" (the piece is here now, or another why), `action` "rebuild". A half never
  offered (a variety) gives no action. With nothing to do, the numbers alone.
- the card says the build's story once (pack_state adds `numbers`, the line without its action): where the card
  already draws the missed piece's own line ("The last build went without X (why). The next build tries again." /
  "…, which is here now.") or the pack is behind, the check gives its numbers alone; a device always does.

### What a pack was made with (a0.8.11, `lib/madeof.py`)

A pack is behind when its sentences or its dictionary are newer (their dates are in its meta), and when Parseh makes it
otherwise now. The second was a number somebody had to raise. Now the build writes `made_of`, a short digest of each part
of Parseh it was made with, and the pair's page names the parts that say something else today: *the tables of everyday
speech changed in Parseh after the pack was built (Persian)*.

| part | what it is |
|---|---|
| `lookup` | the language's `lookup`, `verbs`, `words`, `simplified` and `unihan` files of `lib/lang/` |
| `spoken` | its `spoken.*` tables |
| `sounds` | its `ipa` and `romaji` files |
| `grammar` | its `chunk` and `grammar` files |
| `letters` | its block of `lib/letters.json` |
| `concepts` | the list of first meanings (`en.concepts.json`) |
| `blocked` | its sentences in `lib/words-blocked.json` |
| `rules` | the builder's switches and numbers: the constants of `wordpack.py` and `wordsense.py` |
| `rules_written`, `rules_spoken` | those of them about written entries and everyday speech, for a pair that has them |

- **By what the files say, for that language**: a note, a comment, the order of the keys change nothing (`lib/langstamp.py`),
  and an edit for Turkish leaves the Hindi packs alone.
- **A pack without the stamp says nothing of it**, so no pack is called behind for having been built before. It has the
  stamp from its next build.
- **Only on the computer that built it.** A pack that came from another computer may be older or newer than this Parseh, and
  a digest does not say which: its own computer calls it behind, and the new one comes with the sync.
- **`PACK_RULES` stays** for a change that is neither in a file nor a constant, and for what an older pack lacks, in words.
- `tests/test_madeof.py` builds small packs and fails on any data file a build opens that no part counts.

### Compounds found in every sentence (a0.8.4, rules 4; the builder's side of D, B, C and E)

How the builder writes the three sections above (`lib/wordpack.py`; every rule on its own constant).

- **Which compounds (D1, `cpd_build`).** The dictionary's expressions (`expression_list`: multi-word headwords and
  the separable verbs) that are words of the pack, indexed by their first piece. A sentence's words (`sent_toks`)
  are matched longest first, the pieces together preferred to the pieces apart (`MULTI_GAP` words between them at
  most, a separable verb's particle after its verb), no word in two finds (`cpd_finds`). Every spaced language reads
  the same way; an unspaced one has its compounds as one token already.
- **As the reading finds them (a0.8.11, `cpd_read`, RULE_COMPOUNDS_AS_READ).** A sentence that holds every piece of one is
  read by `lib/glossunits.py` (the dictionary alone, no analyzer), and its units that are words of the pack are the finds,
  first. One the reading is sure of stands there whether or not the translation names it. A verb with its own helper
  (दौड़ रहा है, खुल गया) is one word and no compound, and the helpers a unit carries are no pieces of the compound. What is
  left to the search above is an expression of several words with others between, and, in a language whose verbs part (the
  `split_verb` of its `lookup.json`: German), a verb in pieces: elsewhere a one-word headword's pieces were two words
  (*गाड़ी चला*, "drive the car", was गाड़ना, "to bury").
  Measured on Tatoeba, no analyzer, the finds only one side has read blind: Hindi, in 8,136 sentences, 1,300 gained and 301
  lost (of 60 gained 55 right, none wrong, 5 a single word; of 60 lost 23, 14, 23); Turkish, in 64,811 sentences, 7,001
  gained and 365 lost (of 240 gained 224 right, 16 wrong; of 60 lost 48, 11, 1); Persian, in 81,391 sentences (most of them its
  outside collections'), 20,769 gained and 1,755 lost (of 60 gained 54 right, 6 wrong; of 60 lost 44, 12, 4); German, in
  34,992 sentences of a sixth of Tatoeba, 1,442 gained and 45 lost (of 60 gained 46 right, 14 wrong; of 45 lost 12, 27, 6).
  The wrong ones left are set phrases meant word by word (*bunun için* "for this", not "therefore"; *sehr gut* as the school
  mark). To ask the translation to name those too would lose 85 right finds for 5 wrong ones in Turkish, 24 for 11 in German.
- **Is it there? (`cpd_carried`)** A find is the compound only where the sentence carries it: a sentence nobody
  translated where its pieces stand together; a translated one where the translation holds a word naming one of the
  compound's meanings (its dictionary gloss, or English's tables for a pair without English: `cpd_named`), a form of
  it counting (`kin`: the first `KIN_SHARE` 0.6 of the shorter word's letters, four at least: rinunciare and
  rinuncerà); where nothing names its meanings, where the alignment links the compound to a content word. Elsewhere
  the pieces are words of their own in that sentence (*he gave the order* is دادن and سفارش).
- **The compound's own sentences (D2).** `multis` looks for each expression in the pivoted pairs too
  (`pivot_finds`), and `pivoted` gives a compound pivot sentences as a single word gets them, so a compound of a thin
  pair (fa-it: 271 direct pairs) has sentences. A compound word is created where its pool or its pivots hold it.
- **No card of a piece (D3, `piece_here`).** A word's card does not take a sentence where every occurrence of the word
  is inside a carried compound ("inside an expression" in `has.left_to_meaning`); its solo sentences likewise.
- **The table and the word list (D6, `compounds_pass`).** At the end of the build every sentence is read again: a
  `compound` row per piece of each carried compound that is a word of the pack, `others` with the compound's key in
  place of its pieces, and a help that stood on a piece becomes the compound's (`at`/`len`/`pieces`).
- **The help's meaning (E3, `help_meaning`, RULE_HELP_FROM_SENTENCE).** The word's senses, its dictionary gloss's
  first, then its translations (the dictionary's first, most sentences first): the first whose word the alignment
  links to the help in this sentence (a form of it counting, `kin`), else the linked words as the translation writes
  them; without links, the first sense the translation holds; else none, and the help is not given.

**Through English (B, RULE_ALIGN_THROUGH_ENGLISH).** A pair without English whose xx-en and en-yy are here
(`bridge_pieces`) trains two English models in `bridge_pass` -- xx→en on the pivots' first legs, the direct pairs'
English found by Tatoeba's numbers (`en_by_src`, `en_by_dst`) and `BRIDGE_PER_WORD` (24) pairs of each pack word;
en→yy on the pivots' second legs and the pairs of the English words met -- `BRIDGE_PAIRS` (110 000) each at most,
English's function words left out of the middle sentence (`mid_keys`), each seeded by English's tables
(`bridge_table_seeds`: سفارش دادن to order, order to ordinare). A sentence pair with an English sentence between its
sides (a pivot through English, a direct pair found by number) is aligned leg by leg, a link kept where the two
chain (`wordalign.Bridge.chain`); any other by the pair's own model, trained on its direct pairs and its pivots
(`TRAIN_PIVOTS` 50 000, RULE_ALIGN_PIVOTS: both count against `ALIGN_MIN_PAIRS`) and seeded through English
(`Bridge.seed`, the composed table) and by English's tables (C4). A compound is one token in both models.

**English's tables name the senses (C, RULE_TABLES_BRIDGED).** For a pair without English whose dictionary does not
gloss in the gloss language, two words in one table of an English entry translate each other (`bridged_senses_of`):
سفارش is ordine, ordinazione; دادن dare; سفارش دادن ordinare. They are the word's senses (`has.translation_tables`
"bridged", `has.senses_by` "tables+corpus"), named as a dictionary's senses are; the sentences add what they
plainly agree on.

**The gloss language's function words (E1, RULE_FUNCTION_WORDS_WIDE).** They are counted on the largest corpus here
that holds the gloss language (`FUNCTION_SAMPLE` 60 000 of its sentences), where it is larger than the pair's own:
fa-it's Italian on en-it. Else on the pair's own sentences where they reach `STOP_MIN_CORPUS`; else `_GLUE` (the
prepositions and articles; not the frequency list, whose commonest words are pronouns and verbs a small pair's
sentences rightly give: English "he" is Persian او). `has.function_words` names the source ("en-it", "corpus",
"glue").
The pair's own index counts its pivots' sentences too. **No meaning is a function word (E2, RULE_FUNCTION_NAMED)**
unless the dictionary or English's tables name it (`dict_sense` ≥ 0) or it is a phrase; a word that is a function
word itself (its part of speech a pronoun, preposition, conjunction, determiner, particle, adverb or interjection:
English "he" is Persian او) keeps what its sentences say. **Its one exception (a0.8.5):** a closed-class entry's
line that names a small word names it for a closed-class word ("A function word's own meaning", A): در *in*, و *and*.

**Measured (2026-12-13, the owner's data, copies; `--alone` on this computer).** Before (2cb0b6c2) and after:
fa-it 164 s / 117 MB → 96 s / 537 MB (English's two models: 44,151 fa-en and 110,000 en-it pairs), fa-en
1,614 s / 777 MB → 1,322 s / 798 MB, it-en 849 s / 557 MB → 140 s / 677 MB (the expressions' pass no longer copies
the corpus's words for each form it counts: it-en's took 675 s, now 7 s). fa-it: function-word first meanings 348
→ 0 of 2,455; aligned 0 → 7,924 pairs, through English; compounds kept 1 → 270, standing in 1,844 sentences; the
owner's screenshot sentence's help سفارش "non" → سفارش دادم "ordinare", and no card of دادن on it. After D3 for
a compound's own card and C2's named senses (same day, ordinary slots): cards that ask a piece fa-it 2, fa-en 99,
it-en 217 (from 122 and 362) -- what is left is two spellings or forms of one compound overlapping (یکبار دیگر and
یک بار دیگر, a ogni costo and ad ogni costo) and one-word compounds inside one another (باستانشناس in
باستانشناسی); fa-it leaves out the meanings only its alignment gave that are no form of a named word
(articles peeled, inflections through the gloss language's dictionary or a pack of it): 317 on the owner's
material, which has no Italian dictionary (a fresh reader: 199 wrong, 52 right, 66 unsure -- دادن "posso" and
پول "verde" go, but so do مردم "persone" and باید "devo"), 301 with Italian's dictionary on the disk (38 right
among them: the forms come back, the other words do not). The first compound
verb a learner meets on fa-en (the owner's progress, every answer right): new word 60 with COMPOUND_EVERY (110
without it, 188 before a0.8.4), then one in every ten new words until level 1 has none left (new word 362).

### A level inside a topic; a book's or a video's sentences as the questions (a0.8.1, lane F: workstream 10)

- **The filter.** `wordspage._filter_of` reads `levels` as a range ("2-3", as before), the levels ticked ("1,3") or a
  list, and `only` ("1"). `wordstore._filter_keys`/`_filter_units` already took a topic and levels together.
  `wordstore.topics()` gives each topic its words per level (`levels: [{level, words}]`) and `shelf: true` for a
  book's or a video's. `wordstore.filter_said` -> `filter` in `next`'s answer (and in "done"): `{topic, name,
  levels, only: {words, without}}`.
- **The page** (`words.js levelsCard`): a checkbox a level (the from/to selects and each row's Study are gone); a
  topic chosen in **Topic**, the counts are that topic's and a level with none is disabled; none ticked = every
  level, said ("No level ticked: every level is studied."; a default chosen by the lane, open to the owner); a shelf
  topic shows **Only sentences from this book|video** (default off). The choice is kept on the device, per pair
  (`localStorage parseh_words_filter_<code>-<gloss>`). The folded topics card now sits right after the levels card.
  The study page names the filter (`#study-filter`).
- **A book's own sentences** (`wordgen.make`, `cfg["shelf"] = {name, only}`, set by `wordstore._next_once` for a
  `book:`/`video:` topic): the word's chunks of that book (`ref chunk:<slug|id>:…`) are its only candidates where it
  has some (only off), or always (only on: none -> None, and never the word alone; `wordstore.shelf_keys` keeps the
  words with none out of the new words and the reviews, and counts them).
- **Chunks reach the deck by themselves** since a0.8.11, with no build ("Your books and videos beside a pack").

Tests: `tests/test_wordfilter.py` (all six failed on 39960c32+F1), `tests/words_filter.mjs` (Chromium computer, phone,
tablet, light and dark; WebKit phone and tablet).

### What to study: a topic and its levels chosen together (a0.8.5, the seven points, point 5)

The owner: "one must be able to select the intersection between levels and theme for studying, currently it seems
like theme and levels are independent things". **Found:** the
store already crossed them (`_filter_keys`/`_filter_units`); the pages chose in three places (the Levels card's
checkboxes and Topic select, a topic row's Study link, the Study card's plain Study), kept the choice in the
browser's `localStorage` (not synced), counted new/learning/known but no due, and a crossing that ran out said only
"Nothing more to study now". **Now** one place, one choice per pair:

- **The choice** is `study_choice` in the pair's settings (`pair.json`, synced with them): `{topic, levels, only}`
  (`wordstore.study_choice` checks it: a topic string, not a set; levels 1..99; `only` kept for a book's or a
  video's topic only). `next(filter)` with no filter of the page's own studies it (`choice_filter`); a set, Cram…
  and a link with its own filter still win for their session (`_study_filter`). An old link
  (`?topic=…&levels=…`) is saved as the choice by the study page and the address cleaned.
- **The counts** (`GET /words/api/choices` -> `wordstore.choices`): every topic (sets left out; "Every topic",
  "Added by me", books and videos among them) against every level, each crossing `{words, new, due}` (`_tally`,
  `_cells`: due = due by the end of today; new = not met, not placed, with a sentence); a book's or a video's row also
  `only` (its words with a chunk there); `said`, the current choice with its count.
- **Said as one** (`next`'s `filter` gains `count`: `_said_with_count`): "food, levels 1 and 3: 14 words, 3 due".
- **Runs out** (`next`'s "done" gains `widen`, `_widen`): for a topic and levels, the topic at the next level, the
  topic at every level, every topic at the same levels; at most two that hold something due or new (new only while
  the day has room), each with its count; the study page offers them and changes nothing until one is pressed.
- **The page** (`words.js studyChooser`, sheet "What to study", classes `wd-wt-*`): opened from the "Studying: …"
  line's **Change…** (pair page and study page), **Choose what to study…** under the levels, a topic row's
  **Study…** (opens on that topic). A computer draws a table (`@media (min-width:760px)` outside the phone layout
  and the app: grid with `display:contents` rows); a phone and the app a sheet from the foot that fits 320 px, the
  chosen row's levels only, every control 44–48 px. The Levels card keeps its rows with counts, no checkbox; the
  Topic select, "Study these" and the topics card's chosen-topic chip are gone.

Tests: `tests/test_words_choice.py` (red: 4 errors before), `tests/words_filter.mjs` (rewritten; red on the old page:
timeout on `[data-wd-choice-line]`), `tests/app_words_choice.mjs` (app mode, phone and tablet, light and dark: the
sheet, Android's back closes it). Brought along: `tests/test_wordfilter.py` (`count` in `filter`),
`tests/words_pair_topics.mjs` and `tests/words_sets.mjs` (the Topic select gone), `tests/words_cram.mjs` (Study…).

### Another sentence for the same word (a0.8.5, the seven points, point 7)

On a card whose sentence's translation is held back until the answer (form 5, the meaning chosen in a sentence,
with or without its hint picture: no `data-wd-gloss` or `data-wd-cue` block), **Another sentence** draws another
sentence of the SAME unit and makes the card again on it.

- **One draw.** `POST /words/api/another {unit, shown, form, direction, filter | cram}` -> `wordstore.another` ->
  `_exercise_of(…, shown=, prefer_form=, direction=)` -> `wordgen.make(…, avoid=blocked ∪ shown,
  need_sentence=True, prefer_form=form)` -> **`wordgen._pick_sentence`**, the generator's one draw, weighted along
  **`wordgen.sentence_order`** (a class of sentences is placed by the sort key's `SOURCE_PLACE`; each place `i`
  drawn with weight `PICK_FALL ** i`). Seeded with the card's seed and `|another<n>`: the same on every device.
  `need_sentence`: never the word alone nor a match (None -> `{"state": "none"}`); `prefer_form` keeps 5 (or 8)
  where the sentence allows it, else the generator's kind, said by the page over the sentences. Nothing written.
- **The meaning in front is kept** (the coordinator's decision of 2026-12-21, after the Study lane's reader found 6
  of 30 cards misleading -- کت coat then suit, koç coach then ram, *too* anche then troppo -- the meaning switched with
  nothing on screen to say so): `another` passes the sentence in front (`shown[-1]`) as `make(…, keep_meaning_of=)`;
  `make` reads the meaning it carries (`_meaning_here`: a sorted sentence's translation, his sentence's meaning) and
  marks every candidate with its own (`here`); `_pick_sentence(…, keep=)` draws among those of that meaning where the
  unit has one, and only then among all. A preference inside the one draw, never a second one; the unit is the same.
  **How far the data can say it**: an unsorted sentence of a word of several meanings carries none (`trans` empty,
  never "kept"); in the packs built for a0.8.5 that was 26 % (en-it), 38 % (fa-en),
  34 % (fa-it), 27 % (tr-en) of the sentences of such words. The card Another sentence is offered on (form 5) always
  has a sentence that carries a meaning in front (make re-draws among the sorted ones), and the meaning in front has a
  second sentence for 89 % (en-it), 97 % (fa-en), 52 % (fa-it), 94 % (tr-en) of those words. Tested in
  `tests/test_words_another_meaning.py` (red first: `['peach', 'fishing', 'fishing']`).
- **`sentences_left`** (in `make`'s exercise and `PAGE_FIELDS`): the unit's other candidates this card could still
  draw. The button says "Another sentence · N more", or "No other sentence", disabled.
- **The answer**: one for the unit; the page sends `also` (the earlier refs), kept on the history row; `sentence_order`
  and "never twice running" read every ref a row showed (`wordgen.shown_refs`), so those come last. A cram writes
  nothing, as always.
- **The page** (`words.js anotherOffer`, `anotherSentence`, `drawEarlier`, `earlierAfter`): the earlier sentences
  above the card in `[data-wd-earlier]` (the learned language only, words tappable, the card's transliteration line
  cloned and redrawn by `keepLine`), stacked on a computer, one at a time with "n of m" and ‹ › on a phone and in
  the app. After the answer each gets its translation, ⓘ (its own sheet, with **Bad sentence** for that ref),
  Copy the sentence / Copy the translation, a machine's reading where the card has one, the word marked open; on a
  phone and in the app the list scrolls inside its box (`max-height:55vh`). The key **A** (never Enter, Check, nor
  1–4, the ratings) presses it. Bad sentence in the card's ⓘ marks the sentence in front.

Tests: `tests/test_words_another.py` (red: 6 errors, 2 failures before), `tests/words_another.mjs` (computer wide and
narrow, phone 390 and 320, light and dark; right to left; a cram), `tests/app_words_another.mjs` (app mode, phone
and tablet, light and dark), over `tests/words_another_harness.py`'s packs.

### Your own books first; the sentence and the word drawn (a0.8.5)

The owner (2026-12-17): "the own books ... should have higher priority
in the proposed sentences, still the given sentence is random with lower likelihood the lower one goes in the
priority"; "the words extracted from the deck should be extracted at random", his choice "Random, commoner likelier".
Until a0.8.4 a word's chunks were kept inside the caps and then asked only where no Tatoeba pair was, and the next
word was the one that made the most sentences readable.

- **His chunks have places of their own** (since a0.8.11 `wordown.Deck.choose_own`, in the own file). The
  word's collection sentences are chosen as if it had no chunk; then up to **`OWN_KEEP` = 5** of its chunks are kept beside them, counted in
  neither `KEEP_PER_SENSE` nor the word's three: the best of each book or video before a second of any (whole before
  not whole, then of the pack's length, then the score), none the same sentence or a near-duplicate
  (`NEAR_DUP`) of one kept (the same clip glossed twice is asked once, by one of its two titles, and by the other when
  that one goes), none that cannot be placed or holds a name. A book or video the pair's choice leaves
  out gives none. The chunks come first in the word's sentences.
- **The sentence: one list, a falling draw** (`wordgen.RULE_PICK_DRAWN`, `sentence_order`, `_pick_sentence`, the
  same signature): the unit's candidates (after the meaning, the book's topic, `shelf_off`, recall and its usual
  equivalents first, the blocked list, as before) in one order -- the sentences not shown in the last `RECENT`
  answers, then those shown (the longest ago first); inside each, by source **3 (his books and videos), 1 (the
  collections a person translated, by their group), 2 (Wiktionary), 4 (pivots), 5 (no translation)**
  (`SOURCE_PLACE`); inside each, never shown before shown, the larger share of known words, six words or more before
  shorter. The sentence at place *i* is drawn with weight **`PICK_FALL ** i`, `PICK_FALL` = 0.6**, from the
  exercise's seeded `rng` (the word, the day, its answers): the same state gives the same sentence on every device;
  every sentence the word has can come; a word with one has it; the last answer's sentence is left out of the draw
  where the form's candidates hold another, so none comes twice running. Every call in `make` draws from its own
  candidates by this rule; no device chooses a sentence by code of its own.
- **"The sentences the door may use"** (`lowest_source`, `wordgen.source_allowed`): his books and videos at every
  setting; the setting limits the outside sources only (`make`, `wordstore._Pack.with_source`, `shelf_gone`).
- **The new word: drawn, the commoner likelier** (`wordstore.draw_new`, `_new_word`): the lowest level's waiting
  candidates (`_new_candidates`: the filter, the placement marker, the day's room, as before) in the order of their
  rank; the one at place *i* with weight **`1 / (i + NEW_SPREAD)`, `NEW_SPREAD` = 20**: the commonest about twice as
  likely as the twentieth, every word of the level possible, never a word of a higher level while a lower one waits.
  A compound still comes once in every `COMPOUND_EVERY`, drawn the same way among the level's compounds. The
  curriculum's rule (`_curriculum`, `CURRICULUM_WINDOW`, `CURRICULUM_SCAN`, `_Index`, `_Pack.index`) is removed.
- **The review: drawn among those due** (`wordstore.draw_review`): each review due now as likely as another;
  `wordstore._queue` adds `reviews` (the due ones within the day's limit, soonest first, read with srs's own rules in
  `_due_reviews`); `markdown/app/srs.py` and the decks' order are unchanged. A learning step due now still comes
  first, as `srs.queue` says; words ahead of time as before.
- **Steady between two answers** (`wordstore.draw_seed`): the draw is seeded from the day (`srs.day_number`), the
  answers given in the pair so far and the words skipped: asked twice with nothing answered, the same word; after an
  answer, another draw; two devices in step, the same. A word added by hand still comes first, a set in its order.
- **Cram** (`wordstore.cram`): the same draw as an order (`draw_order`): every word once, the commoner likelier early.

Tests: `tests/test_words_own_first.py` (all written first and seen red), and the tests that pinned the old order
rewritten to pin the new list or a named word (`test_wordgen.py`, `test_wordstore.py`, `test_words_sets.py`,
`test_words_cram.py`, `test_words_compound_curriculum.py`).

**On the pages** (part D, the Your words lane's files):

- **"The sentences the door may use"** (`lib/words.js` `SETTINGS`): 3, "Down to your own glossed chunks", allows what
  2 allows and is no longer offered; a stored 3 shows as 2 (the stored values stay 1-6). A line under the choice
  (`data-setting-hint`, the select's `aria-describedby`): "Your own books and videos are used at every setting: this
  limits the other sources." and the order of the sentences.
- **The order, said** (`ORDER_SENT`, `ORDER_NEW`): "Sentences from your own books and videos come first; the others
  follow, each a little less often." on the card Your books and videos and under the setting; "New words come at
  random, the commoner ones more often; reviews come in a random order." under New words a day and in the levels'
  line.
- **The word's page** (`wordspage.sentences_in_order`): its sentences in `wordgen.sentence_order`'s order, with the
  word's history and the words met; `wordstore.word_page` returns them as before.
- **`wordspage.types_left_out`** counts source 3 at every `lowest_source`, as the draw asks it.
- **The book named**: a sentence of his books or videos says its book or video and where in it on the card's Note
  and in the ⓘ sheet, on every exercise type that shows it, on the computer, the phone form and the app.
- **Copy the sentence** is 48 px tall on a phone and in the app, as every other control there.

Tests: `tests/smart/page/words-study.mjs`, `tests/test_wordspage.py`, `tests/test_wordtypes.py`; the suites that pinned the
first new word (`tests/smart/scenes/words.py`, `words_sources.mjs`, `words_solo.mjs` b)) reach it by moving the pair's seed.

### Your books and videos beside a pack (a0.8.11; `lib/wordown.py`)

The owner (2027-01-01): "make the building of the decks modular so that one can for instance later add a book without
rebuilding everything from scratch, as well as in the future for instance download a pre-made pack and then add a book".

A deck is a **base**, the practice pack (`corpus/<pair>.words.db`: the dictionary and the sentence collections, built
here, come from another computer, or ready-made), and beside it **one file of the person's books and videos**,
`corpus/<pair>.chunks.db`, one part a title. A book or video glossed, changed, added, removed or brought by the sync is in
the deck shortly after, by itself: no build, no button. Everywhere: on a computer, on a device, with a dictionary or none.

- **Made here only.** Not synced, not exported, not in a backup, not published: each Parseh makes it from the books and
  videos on its own shelf, and it can be deleted at any time (it is made again). `packpublish` refuses a pack that holds
  anything of a book (source 3, or meta `kept`).
- **The file** (`wordown.SCHEMA`): `title` (one row a title: its glossed chunks, a print of their text, a stamp of its
  files, why it could not be read, and whether the choice uses it; meta `folders` says where each stands, since a slug need
  not be its folder's name), `chunk` (its glossed chunks), `has` (which words a
  chunk holds), and, shaped as the pack's own tables, `sent` (source 3), `topic` and `compound`, and `lacks` (the words
  of each title the pack does not have), `vote` (below), and `cut`: a text in a language written without spaces, cut into
  words once, good while what cut it, the dictionary or else the pack, is the same.
- **Joined in one place** (`wordown.onto(c, code, gloss)`, called by `wordstore._open_pack`): the file is attached read
  only to the pack's connection, and temporary views named `sent`, `topic`, `word`, `meta` and `compound` stand over
  the pack's, so every reader of the deck sees both and none knows of it. `main.sent` is the pack alone. Sentences of
  books still inside a pack built before are not read: nothing is asked twice.
- **Which word, which meaning** (`wordown.Deck`): a chunk's word is looked for in the pack's `form`, then its `dform`,
  then in this computer's dictionary where there is one; its meaning is the one of the pack's meanings its gloss names
  (`wordsense.assign`, as in the builder). Where no meaning is named, the sentence is kept and says no meaning. For a
  gloss language written without spaces (Chinese, Japanese) and no dictionary here, the pack's own translations are
  looked for inside the gloss, the longest first (`_meaning_uncut`); two words that both fit leave it without one.
  Four things keep a wrong one out. **A meaning with too little behind it is not said** (`Deck.given`, `WEAK_MEANING` =
  5): one that no line of the word's dictionary names, that five of the pack's sentences or fewer give, and that fewer
  than half of the word's sentences hold; the sentence is kept and says no meaning. An entry written for the word is
  enough, and a pack whose dictionary names few meanings is not judged so. The pack keeps the meaning and its own
  sentences (this is not `wordsense.RULE_SORT_DICTIONARY_ONLY`, which stays off), and the votes the glosser hears are as
  before. **A form two words share** is not asked as the word whose meaning only the sentences gave, where the dictionary
  gives that meaning to the other (`named_for_another`). **One character beside one the pack does not know**, in a
  language without spaces and with no dictionary here, is not asked (`torn`: 風 in 兜風), unless the script
  changes there (猫が).
  **The gloss's word may be another's**: the builder's aligner says which word of a sentence each word of its
  translation belongs to, and nothing says it here. So no meaning is said where the dictionary gives the same one to
  another word of the sentence and the gloss holds it once (`claimed`), nor, for a grammar word, where the gloss holds a
  longer phrase of the word's own dictionary lines (`longer`: कितना in "how many" is no "how").
  *The measure* (2027-01-02: made books of 700 public pairs, Hindi, Chinese and Japanese with English; no sentence model,
  no analyzer; every row where the two differ read blind). Wrong rows with the book inside the pack, as before a0.8.11,
  and now, with a dictionary / without, on a fourth set, which no rule was made from: hi-en 21 to 22 / 21 to 18, zh-en
  35 to 28 / 41 to 33, en-hi 23 to 10 / 23 to 7, en-ja 27 to 28 / 34 to 17; en-zh on the third set, before the last of
  the four: 17 to 17 / 19 to 22 (the last takes three or four right meanings there, and no wrong one). The last costs
  about two right meanings for each wrong row it takes, the others three to five.
- **Two tables every base carries for it** (`_Builder.beside_rows`, a0.8.11): `also(form, word)`, another word the
  dictionary gives for a form, and `phrase(form, keys)`, the set phrases of the dictionary and what they mean: the
  words inside one ("at once", "black sheep") are not asked there as themselves. A pack without them is read all the
  same, with this computer's dictionary where there is one. `PACK_RULES` stays 8.
- **When** (`wordown.start`, a thread of the server's at a low priority; `wanted`, `shelf_changed`): at the start, for
  every pack; after anything that writes on the shelf (any request that changed something, a task that ended
  (`tasks.AFTER_END`), a sync that brought something (`syncexchange.AFTER_PULL`)); after a pack is built, comes or is
  replaced. Under these, a pair being studied is compared with its shelf every 20 s (`LOOK_EVERY`). Only a title whose
  files changed is read, and only the words of its chunks that changed are chosen again; the new file takes the old one's place whole. Two
  Parseh on one folder take turns (`lib/onewriter.py`).
- **In the app** (Android keeps it alive only for work it can see, and may end it at any moment). While titles are read
  there is a record of `lib/workstate.py` (GET `/__work`), and none where nothing is behind. What is behind is known by
  the files' times alone (`wordown.behind`; the file says which pack it was made for by its time and size, meta
  `pack_at`): 200 titles and two packs are looked at in 4 to 10 ms, after the first page. The reading is put in place
  every `STEP` = 10 s of work, each title with the stamp of what was read; in the app (`appmode.on`) also after every
  title, its words written down as still to be chosen (`tochoose`, meta `choosing`), and every `STEP_APP` = 2 s of the
  choosing and of the cutting of a text without spaces (nine tenths of the work of reading it; kept in `cut`), the first
  times sooner. What waits to be chosen is chosen before another title is read, so what was read can be asked whatever
  comes after it. So a stop loses two seconds of work, and stops that come often only make it longer (ja-en, titles of
  28, 579, 581 and 2,929 chunks, on a disk: 23 s in one go; stopped every 5 s, 6 starts and 29 s; every 1.5 s, 37 starts
  and 56 s; the same rows). The unfinished file is written without flushing (`synchronous` off; flushed at each save it
  took 53 s), and flushed once when it is put in place. The cuts take 6 MB there, beside a pack of 120; the next
  look reads the rest, and clears an unfinished file (`.<pair>.chunks.db.part`, its journal too). It runs in the app's
  second process (`lib/inproc.py`; `python3 lib/wordown.py`) where there is one, else in the server's own.
- **A file that can be studied with is not taken away for one that holds less.** Where only the dictionary here or this
  version's rules changed, the file there is still good for its pack: the new one is made beside it
  (`.<pair>.chunks.db.next`, put in place in the same steps, so a stop costs as little), and takes its place when it has
  every title the old one has and the shelf still has, their sentences chosen. Until then a title ticked or unticked
  meanwhile waits. Where there is none, or it was made for another pack, the parts go in place as they come.
- **A torn file** (a page overwritten, a copy cut short). Everything put in place is flushed to the disk before it has its
  name (150 ms for 16 MB). A books' file that cannot be read is removed and made again (`wordown.heal`), and what asked,
  Study, the page, a build or a pack that comes, goes on with the pack alone. Of a damaged *pack* the words studied that
  can be read are copied into the new one, and it is said how many could not; where none can, the new one is refused and
  the person reads what to do (`wordown.PACK_DAMAGED`): delete the pack and build it or fetch it again.
- **Nobody waits for it** (`wordown.still`): a pack about to be deleted or replaced raises a flag
  (`corpus/.<pair>.chunks.db.stop`), and whoever reads for it, in this process or another, stops within a moment, closes
  the pack and begins again after. So a deletion takes no time, and on Windows, where an open file can be neither deleted
  nor replaced, nothing has it open.
- **One title that cannot be read is that title's** (`title.why`, its row "failed"): the others are read, and what was
  read of it before stays, also when its own `book.json` or `video.json` is the file that is broken. One broken before it was
  ever read, or that names no language Parseh knows, is said too: nobody knows its pair, so in every pair of the language
  whose folder it is in, unless another pair's file knows it (`wordown._of_pair`). Nothing on the shelf ends the
  background's thread. A title is not "ready" while sentences of its words are still to be chosen. What is no one
  title's (a full disk, a folder that cannot be written) stops the pair: `state` gives `why`, in words, until a reading
  comes to its end, and nothing is then said to be going on.
- **A sentence put away is known by what it says.** A chunk's `ref` is its place (`chunk:<title>:<place>`), and a place
  moves when a chunk is put before it. A report of one (`blocked.json`) keeps the chunk's text as `said`, once, under the ref with a print of the text, so
  that two reports of one place are two; the ref itself, which an older Parseh reads, names that entry (`key`).
  `wordstore._blocked_now` follows the text. A report made before is given its text by `settle_reports`, before the
  places move: the text of the chunk its card showed (`src`; `_said_by`: whole, without the word asked for, in another
  order, or its translation), which need not be the one now at its place; where no chunk of the title is that, it stays as
  it was. The app's second process may write it: the sync finds it in the scan each sync begins with.
- **No package is asked for** by the reading: the same chunks give the same rows with numpy, spacy-pkuseg and pypinyin
  alone as with everything a computer has (tr-en, ja-en). What differs is a dictionary of the language, which a device
  may not have.
- **Nothing learned goes with a pack** (`wordown.keep_words`): when a pack takes another's place (a build,
  `wordjobs.install`), a word being studied, or in a set of the learner's own though not studied yet, or with a sentence
  of a book, that the new one lacks, or names and has no sentence of, is copied into it with its meanings, pictures and
  sentences, and how each of these is read aloud (meta `kept`), and so is a meaning studied by itself. Either pack may be
  an older Parseh's, with fewer tables. Where the copying fails the new pack does not take the old one's place, and the
  person reads why (`wordown.NOT_KEPT`). They go into the pack, and not into the file beside it, because that file is made again from the shelf whenever
  need be and they could not be; a pack that came from a computer is known by `fetched_from_id`, `made_at` and
  `source_sha`, and a published one by meta `published`, never by its bytes, so neither is fetched again for it. They are
  copied before the new pack takes the old one's place: a stop leaves the old one. A ready-made pack is therefore put in
  place by `wordjobs.install`, never by copying the file over. A pack *deleted* and built anew has nothing to take from:
  the schedule of such a word stays, and it is asked again when a pack has it.
- **A deck already there** gains the file at the first start; no build is asked, and the "your books and videos changed"
  reason of a pack behind is gone (`wordjobs._behind`). An older Parseh given a new pack finds no sentence of a book in it
  until it builds its own.
- **The words the deck does not have** (`lacks`, `wordown.missing`) are written as they stand inside a sentence; one met
  only at the start of a sentence, as this computer's dictionary writes it, else with its capital. A sentence begins also
  after an opening quotation mark, a dash, a bracket or a colon; a capital inside one is a name, and is not listed. Where
  a text is written without spaces and there is neither a dictionary nor a `phrase` table to cut it by, `state` says
  `cannot_tell`, and no count.
- **The glosses** (`lib/glosslexicon.py`) hear the person's books as they did when the chunks were inside the pack:
  `vote` counts the glossed chunks that give a word each of the pack's meanings, and `wordown.said_of` adds them to the
  pack's own counts (from `VOTES_FROM` = 30 on). A word is compiled again when the votes have grown or shrunk by about
  a half (`votes_step`), not at each meaning saved. A meaning or a word the pack does not have gets no vote.
- **Not here**: a chunk has no analyzer's rows (`reading`, `ezafe`, `role`): those stay the base's.

**The choice** (the owner, 2026-12-08: a badly glossed video teaches wrong meanings). One choice a pair: `{"off":
[topic, …], "videos": true|false}`, a topic being `book:<slug>` or `video:<id>`; `videos: false` is **Books only**,
which leaves out every video, one added later too. Everything glossed is used by default. It is kept in the pair's
settings (`pair.json`, synced) under the two names an older Parseh reads, `shelf_study` and `shelf_build`; where the
two differ (chosen before a0.8.11), what either left out is out (`wordown.choice_of`). A title left out is asked at
once no more, its topic is not offered, and its sentences stand on a word's page as "Left out: <title>"; taken back,
all of it returns. A word left with no sentence is asked alone where the pair allows it, else not at all
(`wordstore.shelf_gone`).

**The page** (`words.js shelfCard` over `wordown.state`, `missing`, `wanted` and `choose`; `/words/api/shelf`,
`shelf-words`, `shelf-read`, `shelf-choice`; `state` -> `{titles, busy, why, cannot_tell}`): one row a title with what the deck can ask of it, whether it is being read,
and the words the deck does not have, each added from its own button with the title's line as its sentence.
`wordstore.next` at the end of a session says `reading: true` while the pair's books are out of the deck only because they
are being read (a new pack), so that Study waits for them; one changed title read again does not count. Where that reading
stopped, or the title asked for could not be read, it gives `why`, and Study says that instead of its end, and looks
again every 3 s. A book or video
chosen for study that left the shelf is chosen no more.

**Measured** (2027-01-01; made books of public sentences, about 700 chunks a pair; packs built with and without them).
Words a pack had only because of a book: 1 to 4 of 3,576 to 12,504 (hi-en 3, en-hi 3, zh-en 4, en-zh 1, en-ja 3).
Sentences given a wrong meaning, estimated from a blind reading, the old builder against this file: with a dictionary
hi-en 28 → 17, zh-en 29 → 24, en-hi 15 → 9, en-zh 12 → 6, en-ja 18 → 15; with none, hi-en 27 → 14, zh-en 30 → 24, en-hi
15 → 9, en-zh 14 → 16, en-ja 27 → 12; more sentences right in all but en-zh with none (428 → 406).
The glosses, on sentences the book does not hold (746, 1,017, 710 and 739 pieces), the pack with the book inside against
the pack and this file, blind where they differ: wrong hi-en 9 → 4, zh-en 42 → 2, en-hi 2 → 6, en-zh 1 → 3; better 56,
worse 20 in all.
Time, on a busy computer, a title of 600 and of 6,000 chunks as the first one of a pair, with a dictionary: hi-en 4 s and
9 s, en-hi 3 s and 11 s, zh-en 11 s and 27 s, en-zh 52 s and 115 s (the first title of a pair also pays, once, for
cutting the pack's own sentences; a second one of 600 takes 1 s in hi-en, 3 s in zh-en, 14 s in en-zh). One meaning changed
in the large one: 1.5 to 2 s; nothing changed: some milliseconds; the large one removed: about 1 s. Meanwhile an exercise
comes in 57 ms instead of 38.
As a device has it (published packs, no dictionary), a title of 3,000 chunks: tr-en 16 s, ja-en 50 to 90 s, and the first
of 600, 8 s and 31 s. An exercise asked meanwhile, in the server's process: median 146 and 125 ms, at most 294 and 252 ms;
with the second process: 64 and 90 ms, at most 207 and 209 ms (with nothing going on: 34 and 86 ms, at most 52 and 146).
Tests: `tests/smart/fn/words-own-file.py`, `tests/smart/fn/words-own-review.py`, `tests/smart/journey/words-older_pack.mjs`
(a deck built and studied by a0.8.10's own code), `tests/test_words_own_first.py`, `tests/test_wordshelf.py`,
`tests/test_words_no_dictionary_shelf.py`, `tests/smart/page/words-shelf.mjs`, `tests/smart/page/words-titles.mjs`, and
`tests/app_words_own.mjs` (a device with no dictionary and a computer, paired: a video read by itself, a meaning changed
and asked, a word added from the list, the sync, the video removed, the server killed while it reads; no pack built).

## The types of exercise (a0.8.1, lane D: workstream 6)

One menu on the pair's page, **Types of exercise** (`typesCard` in `lib/words.js`, `details[data-wd-types]`, a block
of its own after "Settings of this pair"): a box per type, in `wordgen.TYPES` order, each with its name and a line on
what it is. The ten types (twelve with the match's two, a0.8.1 lane F, below) are what a learner tells apart, not the forms: a form asked the other way round, or by a
picture, is a type of its own.

| id | name | drawn as (`wordgen.TYPE_FORMS`) |
|---|---|---|
| `meaning` | Choose the meaning | form 5 |
| `bank` | Choose the missing word | form 1 |
| `typed` | Type the missing word | form 2 |
| `build` | Build the sentence | form 3 |
| `whole` | Translate the whole sentence | form 4 |
| `word` | The word from its meaning | form 6, production |
| `word_meaning` | The meaning of a word | form 6, comprehension |
| `picture_word` | The word for a picture | form 7 |
| `picture_choice` | Choose the picture | form 8, the pictures as options |
| `picture_name` | Choose the word for a picture | form 8, the words as options |

**Stored.** `build` and `whole` are the settings `build_sentence` (default off) and `full_sentence` (default on): their
two rows left "Settings of this pair" for this menu, and their stored values did not move. Every other unticked type
is in the new setting `types_off` (a list of ids, kept in `wordgen.TYPE_IDS` order; default `[]`), in `pair.json`
with the rest, so it travels in the pair's `wordpair:` unit like any setting (the newest wins). `wordgen.types_off(cfg)`
is the union. `wordstore.set_settings` refuses a change that would leave no type on ("At least one type of exercise
stays ticked: with none, no word could be asked.", 400).

**Drawn.** `make()` draws the form as it always did; then, if its type (`wordgen.type_of`) is off, the word gets the
first type of `wordgen.NEAREST[type]` that is on and that the word's material allows (`_can`: a sentence, a
translated sentence of a direct source for build and whole, a sentence that carries a meaning, a meaning alone, a
pictogram, a single-name one for the choices). Moving to form 5 re-picks a sentence that carries its meaning; moving
to forms 6–8 drops the sentence. No type fits: `make()` returns None and the word is not asked (it waits). The
picture choice's two ways round are drawn before this (`variant8`), with the same number from the same generator as
before, so with every type on nothing drawn changes and no extra number is drawn (`tests/test_wordgen.py` passes
unchanged, and `tests/test_wordtypes.py` compares the draws with `types_off: []`).

**Said before it is kept.** A change in the menu is not saved at once: `POST /words/api/types-check {off}` answers
`{left_out, of}` (`wordspage.types_left_out`: the pack's words, within the pair's lowest source, that none of the types
left on can ask; it counts from the pack's tables, so a word whose only sentence carries no sorted meaning may be
counted as askable by "Choose the meaning"), and the menu says "This leaves out N words of M: …" with **Keep this
choice** and **Put it back**. The last ticked box is disabled, with the line "One type stays ticked: with none, no word
could be asked." under the list.

In the app the menu is the same page, the count comes from the pack the device holds, and the choice syncs as the
pair's settings do.

### The match (a0.8.1, lane F: workstream 11)

**Form 10**, two types of `wordgen.TYPES` (and two lines of the menu above, ticked by default): `match` (**Match**,
the meanings) and `match_pictures` (**Match with pictures**). `wordgen.MATCH_TYPES` names them; `wordgen.LADDER_IDS`
is every other type, and the rule "one type stays ticked" (`set_settings`, the menu's disabled last box) counts only
those: a match is never the only way a word could be asked.

**Drawn** (`wordgen._match`) in `make()` before the hint, for a word already answered (a schedule not new), when the
store passes `cfg["met"]` (`wordstore._next_once`: the keys with an answer in their history), not in recall, not for
a word kept on form 1 (its own choice stays the bank), not with "only sentences from this book/video": with its own generator (`seed|key|match`) so the other draws are unchanged,
`MATCH_SHARE` = 0.2 of those exercises. The others are `MATCH_N - 1` = 3 words **met already**, never new ones: of the
filter's topic first where the word is in it, else the word's topics in `topicorder.order`; the first topic with three
met words wins; with none, the topic with most is filled up with other met words and no topic is named. Fewer than
three rows, or two alike in head or meaning: no match. **Pictures** where every row has a pictogram on this computer
(`_pictures(…, here)`, ARASAAC's flagged ones left out as for form 8; the card word's of the unit asked, the others'
of their leading meaning), all distinct, none two of one meaning and none of the card word's other meanings (a0.8.5),
and `match_pictures` ticked; else the meanings, if `match` is ticked; else none.

**Made with the studio's matching engine**: the markdown is `:::exercise match-translations`, a row `- [head]{tl} =>
meaning` (or `![picture N](images/arasaac-<id>.png)`); comprehension sets `direction: translation-to-target` so the
words are the fixed side. The prompt names the topic ("Words of the topic “food”."); the footnotes credit the topic
and, for pictures, every pictogram shown with `CREDIT_SHORT`, as form 8 does; `origin` carries `licence`. The answer
has `ex["match"] = {topic, pictures, rows: [{key, head, meaning, card}]}` (`exercise_view` passes it) and `answer` =
"head — meaning" of the card's word; the label is "Match the pictures" or "Match the meanings".

**Graded and scheduled per word** (`words.js checkMatch`): Check asks for every place filled ("Put a word in every
place first."), runs the engine's own judge, and reads the card row's mark: **the card's word** is right or wrong by
its own row and written to its schedule as any answer (history `form: 10`). **The other three** were not due and
their places can be found by elimination: their schedules are not written; a wrong row of theirs is said under the
verdict ("Of the others, not right: … They were not due, and wait as they were."). Recall never draws a match.

On a device the match is the same page: the pictures come as form 8's do (the pack's pictures on the device, served
under `/studio/arasaac/`). Tests: `tests/test_wordmatch.py`; `tests/words_match.mjs` (place-first taps, a drag on a
computer, a wrong row of another word, the menu's lines, Arabic right to left beside English, light and dark, a phone
and a tablet).

## Recall, a way of practising chosen per pair (a0.8.1, lane D: workstream 7)

The owner's case: Persian glossed in English is learned the door's own way; English glossed in Italian is practised
for **recall** -- he reads and hears English like a native and wants the words to come when he writes and speaks.

**The setting.** `practice`: `"door"` (the default) or `"recall"`, in `pair.json` with the pair's other settings (so
in its `wordpair:` sync unit; another pair is untouched). On the pair's page, "How this pair is practised"
(`practiceCard`, `section[data-wd-practice]`, a block of its own before "Types of exercise"): two radio rows, each
with a sentence on what it is for, saved at once.

**What recall asks** (`wordgen.make`, `recall = cfg["practice"] == "recall"`):

- always from the language of the glosses to the language practised: `direction` is "production" whatever the pair's
  own direction (which stays stored, for the door's way);
- only sentences a person translated, directly (`wordgen.recall_ok`: source 1-3 with a `dst` -- Tatoeba, Wiktionary's
  examples, the person's own glossed chunks; never a pivot, a sentence with no translation, a machine's reading, nor a
  word's own sentence added by hand with no translation). A word with none gives None: it is not asked, and
  `wordstore._new_candidates(recall=True)` never brings it in as new (`_Info.recallable`);
- **the usual equivalent first** (a0.8.3, fixes.md 25 `recall`, `RULE_RECALL_USUAL_FIRST`, on): among those, the
  sentences filed under a translation of which the word has at least half as many sentences as the pack's commonest
  word for it (`recall_usual`; an unsorted sentence marks no word and is not one of them) are asked first; the others
  only for a word that has none. A rank, not a removal: measured on the a0.8.2 packs, keeping only the usual
  equivalent would have left 30 to 64 % of the recall sentences (strict: 22 to 54 %) and taken recall away from 8 to
  31 % of the words of levels 1 to 3 (strict: 21 to 47 %), against a fault the evaluation found in 15.9 % of recall
  exercises. `recallable` (which words recall may bring in) is unchanged;
- **the lighter step**: a word never answered (stage "new") is asked once in the typed cloze (form 2; form 1 where
  typing is off), its sentence's translation as the cue; from its next showing on it is the **recall card** (form 9).
  A word already met -- learned the door's way -- is a recall card at once, when it is next due;
- the types of exercise (workstream 6) are not consulted: recall is the set {Type the missing word, the recall card};
  the menu says so while recall is on and keeps the door's choice for when the pair goes back.

**The recall card (form 9, "Recall the sentence").** A `translate-sentence` block like form 4, its prompt "Say it in
<language>: write the sentence, or think it, then show the answer.", the translation as the text with the card's
word marked in it (`hit`). `graded: "self"`; `recall.forms` = the word's head, the sentence's form and the pack's
forms. On the study page the button is **Show the answer**, typing is optional, and the renderer's own Compare is
taken off (it would judge the sentence). After it: "Compare yours with the sentence, and grade how well the word
came."; the line `[data-wd-found]` -- `POST /words/api/found {forms, typed}` (`wordgen.found_in`: a whole word of what
was typed, folded as a typed answer is; a run of it in an unspaced script) says "The word is in what you wrote:
“ran”." or "“run” is not in what you wrote, in any of its forms.", or "Nothing typed: compare the sentence you thought
of."; the sentence with the word marked, what was typed still in its field, the translations people wrote, and the
rating bar. The machine never marks the sentence right; the person's grade schedules the word (`result: "self"`).
Everything of workstreams 4 and 5 holds: the blocks, a tap on a word after the answer, Copy the sentence / the
translation.

**Switching** changes no schedule file. A word learned the door's way gets its first recall card at its existing due
date and is scheduled by that grade from then on; a word met in recall, back on the door's way, is drawn by its stage
as any word (its recall answers are ordinary answers in its history, `form: 9`).

**What recall can reach**, on the pair's page under the two ways: `wordstore.recall_reach` per level, "Level 5: 531 of
5419 words cannot be practised for recall: no translated sentence." Measured on the owner's own pack
(`Parseh-mine/corpus/en-it.words.db`, read-only, 2026-12-07): words with a directly translated sentence, level 4 2,665
of 2,764 (96 %), level 5 4,888 of 5,419 (90 %), level 6 26,236 of 28,696 (91 %). The second evaluation's builds
(`data/levels.json`, s4a: words with three or more usable translated sentences, a lower bound) give for levels 4/5/6:
en-it 81/51/20 %, en-de 87/66/27 %, en-ja 78/48/18 %, en-fa 93/78/31 %.

In the app the device asks recall from the pack it holds and judges "found" on its own server: it works with its
computer away (`tests/app_words_sentence.mjs`, with the setting made on the computer and brought by the sync).

### Choosing the pair (a0.8.1, lane E; brief workstream 8)

What the owner met (8.1, reproduced on the real hub at 1280 and 390 px, `tests/words_pair_topics.mjs`): an English
book glossed in English (a monolingual reader) made `serve._glossed_in()` say English is glossed in English;
`overview()` took that as the row's pair, so the door's English row and `/words/` with the stored language
(`parseh_lang` = en) went to `/words/en-en/`, which answered serve's bare "not found" (no chooser, no link to the door's
list); `/words/` sent the stored language straight back there, and only `/words/?all` typed by hand got out. The pair's
own chooser could show en/en too (an error after the fact, the selects left as they were). A folder of a language since
removed (`words/xx-en/`) was listed as Persian's (`languages.get_or_default`), and a `words/en-en/` folder counted in the
hub's due count and synced like any other.

As built:

- **One judge of what a pair is.** `wordstore.pair_ok(name)`: two languages of the registry, not one twice (`en-en`,
  `ar.egy-ar`), named as `pair_name` names them. `wordspage.refusal(name)` says why not in the learner's words ("English
  cannot be learned with its meanings shown in English: …", "This Parseh has no language with the code “xx” …");
  `parse_pair` raises it. `hub_stats` and `overview` skip every other folder and leave it on disk as it is.
- **The door's own default** (`wordspage.first_gloss`): the gloss of the language's books and videos unless it is the
  language itself, else the first pair of it studied here, else English (Italian for English). Never the language.
- **A pair that cannot be, at any address of it** (`/words/en-en/`, `/words/en-en/study`, `/words/xx-en/word/…`) is
  answered with the door's page at that address (status 404, `data-why`, `data-want`): the chooser with the line saying why,
  starting from the language asked to learn. Nothing is stored and nothing redirected (a redirect to `/words/` would send
  the stored language back). The API refuses the same pair with 404 and the same sentence.
- **The chooser** (`words.js` `pairChooser`, its own block; CSS `.wd-ch-*`): **The language I learn** and **The language
  the meanings are shown in**, each a select with its words before it (above it on a phone, 48 px). The second never
  offers the first; choosing the first's value from the second's swaps the two. Each language of the meanings says its
  state, from `GET /words/api/pairs?code=<key>` (`wordspage.pair_choices`, `gloss_state`): "a pack is here",
  "sentences here, a pack to build", "sentences to fetch first", "an older pack: build it again", on a device "a pack on
  <computer>" or "a pack comes from a computer"; "too few sentences exist" (a dialect glossed in anything but English,
  `getcorpus.offered`) is offered disabled. Nothing moves until **Open <language>, its meanings in <language>** (a link,
  so the arrow keys on a select never leave the page). On the door it is the first card ("Choose the pair"), above
  "Every language"; on a pair's page it is folded to one line, "<language>, its meanings shown in <language> · Change the
  pair", and the Open button shows only once another pair is chosen. When the pair's state cannot be had, the pair's page
  draws the chooser (open) with the error as its line; when the overview cannot be had, the door does, from the registry
  written into the page (`#langs-json`).
- **The stored language** (`parseh_lang`): `/words/` sends it to its row's pair only when that pair is two languages,
  never on a refused address; an overview the app mode's last launch kept from before (`lastknown`) is held to the same
  rule.
- **Sync** (`syncunits.word_pair_ok`): a pair folder of one language twice is never offered and one a partner offers is
  never taken (`locate` refuses it, so the exchange skips it); the partner's own files stay as they are. The registry is
  not asked there: a language this Parseh lacks still travels between two that have it.
- Every page of the door reaches the chooser: the door and a pair's page carry it, a word's page and the study page lead
  to their pair's page (the heading, ← <language>).
- Tests: `tests/test_words_pair_topics.py`, `tests/test_sync_words.py`
  (`test_a_pair_of_one_language_twice_is_neither_taken_nor_sent`), `tests/words_pair_topics.mjs` with
  `tests/words_pair_harness.py` (an English book glossed in English, `words/en-en/` and `words/xx-en/` left on disk).

### The order of the topics, and their menu (a0.8.1, lane E; brief workstream 9)

`wordstore.topics()` listed the topics `sorted()` by name, where a capital sorts before every small letter: Persian
opened with Wiktionary's "Islam" (108 words) before ARASAAC's "accessories" and WordNet's "act"; the page drew them in
that order on the Topics card and the Levels card's topic select, on a computer and a phone alike.

As built, the order is made at READ time (`lib/topicorder.py` `order`, called by `wordstore.topics`), so a pack built in
a0.8.0 shows it with no rebuild, by one rule for every language:

1. "Added by me" first (as before);
2. the EVERYDAY topics, from the fixed rows of `topicorder.EVERYDAY` (basic concepts, food, family, the body, the house,
   time, numbers, colours, travel, work, then clothes, feelings, animals, nature and weather, school, leisure, common
   verbs, the little words of grammar), each row's names being the sources' own (ARASAAC's categories, WordNet's
   classes, Wiktionary's labels), taken IN TURN: the first topic the pack has of each row, then the second of each, so
   the first ten are ten things and not thirteen of ARASAAC's "core vocabulary-…";
3. the learner's own books and videos (`book:`, `video:`), by title: right after the everyday ones (before a0.8.1 they
   sorted by their key among the b's and v's); never moved down as sensitive, whatever their title says;
4. every other topic by how common its words are: the median rank of its words (`word.rank`), never by how many were
   tagged;
5. last, the topics of a sensitive kind, by the same commonness: ONE list, `topicorder.SENSITIVE` (religions and their
   branches; politics, ideologies, war and the military; sexuality, vulgar and offensive terms, slurs; drugs; death and
   disease; ethnic and national groups; narrow specialist fields such as heraldry, mythology, taxonomy, a science's
   nomenclature, a sport's jargon, Wiktionary's "anatomy").

Nothing is hidden: such a topic keeps its name and works as a filter; vulgar terms keep what the door already did with
them. A row of `topics()` now also carries `sources` (the sources that tagged it). Names are compared folded (lower case,
WordNet's `noun.` dropped, hyphens as spaces). The same order on the Topics card and the Levels card's topic select, on
a computer and on the phone's pages and the app (the door's hub lists no topics).

The menu (`words.js` `topicsCard`, `topicChosen`; CSS `.wd-tp-*`): folded on arrival, its heading a button ("Topics ·
N", `aria-expanded`); left open, it opens again on that device only (`localStorage` `parseh_words_topics_open`). The
topic chosen for **Study these** (the Levels card's select) is named beside the folded heading with **Drop it**, which
empties the select. Opened: **Find a topic**, which narrows the rows as one types by the name as shown (a book's or
a video's title included), case and accents folded (`topicFold`: NFD less the marks, Arabic's vowel marks and the
half-space, ı = i, Arabic and Persian kaf and yeh as one); "No topic matches “…”." when none does; Esc empties the box.
The list scrolls inside itself (24 em, 26 em on a phone). The smaller topics stay a line under the list, as before.

## Your words, forgetting a word, resetting a pair (a0.8.4)

The owner asked for a reset of a pair, and for a list of the words learned, how far each is learned and when it
comes back, with a search bar and a reset for one word, worked out for the computer and the app alike. As built: `lib/wordstore.py` (the files), `lib/wordlist.py`
(the doors and the page), `lib/wordlist.js` and `lib/wordlist.css` (the page's two layouts and the sheets),
`lib/syncexchange.py` and `lib/synclog.py` ("on this device only").

### The list

- **Where.** `/words/<pair>/list`, reached from the pair's page by **Your words (N)** (a line of its own under the
  title, drawn into `[data-wl-mine]` by `wordlist.js`: the pair's page is otherwise `words.js`'s).
- **What it lists**, one row a word (`wordstore.word_list`): the words studied (a schedule file with an answer),
  the words added by hand and waiting, and the words below the placement marker with no schedule (**known**). A
  file that holds only a choice of form 1 (`_choice_only`) is not a word met. A word split into senses is one row
  that names its senses. A row: `key`, `file` (the word page's address), `head`, `sound`, `meanings` (as the
  exercises show them: no meaning `trans_ok` hides), `kind` (`studied` | `added` | `known`), `stage` (`new`,
  `learning`, `young`, `mature` -- review under or over `wordgen.MATURE_DAYS` -- or `known`; the least advanced of
  its active units), `step` (the type of its last answer, `FORM_SAID`: the step of the ladder it reached), `due`,
  `due_in` (days from today, the door's own day), `last` (the last answer), `level`, `rank`, `answers`, `senses`,
  `units`.
- **The sound** is the word's reading or transliteration from the dictionary (`wordgen.reading_of`), for a
  language whose line has one (`reading`, or a transliteration it requires), asked once per word and kept in
  memory; a device without a dictionary has none, and the column is left out where the language has no line.
- **The search** (`q`) matches a part of the word as written, its key, its sound, or any of its meanings, as the
  person types. Both sides are folded by `wordstore.search_fold`: the door's spelling fold (`wordgen.spelling_fold`:
  case, the language's marks, the hamza's seats, ة, ى, the nukta, ı, the accents of the accented languages, the
  keyboards' letters), then for every language the marks on a Latin, Greek or Cyrillic letter, and the letters a
  Persian or an Arabic keyboard writes differently (ي ى ی, ك ک, ة ه ۀ, the alef's seats, the tatweel, the
  zero-width joiners). `città` is found by `CITTA`, `کتاب` by `كتاب`, `كِتَاب` by `کتاب`, `مدرسة` by `مدرسه`,
  `ingenuo` by its meaning `naive`.
- **Filters and order**: `stage` (one or several), `level` (the pack's levels), `topic` (the pair's page's topics,
  and "Added by me"), and `order`: `due` (the words added and waiting first, then by the due, the known ones last),
  `alpha`, `last` (the newest answer first). `counts` are the whole list's, before the search.
- **Pages of rows.** The server answers `LIST_PAGE` (50) rows at a time, at most `LIST_PAGE_MAX` (200), with the
  `total` the search matched: a search over 3,000 words, its schedules read for the first time, took 0.4 s here
  (`tests/test_words_list.py`). The words' sounds are asked of the dictionary in the background once the list
  opens (`_warm_sounds`): a real Persian pack of 410 words made the first search wait 1.3 s without it, 0.09 s with it.
- **Offline on a device**: the device's own server answers from its own schedules and pack.

### The two layouts (`#wl-root[data-wl-layout]`)

- **Computer** (`table`): the search bar and the filters in one row above a table -- Word, Sound (where the language
  has a line), Meaning, How far, Comes back, Last answer, and the row's button (**Forget…**, or **Study it** for a
  known word). Word, Comes back and Last answer sort it (`aria-sort` said). A narrow window gets the rows.
- **Phone and the app** (`rows`; `html[data-mode=mobile]`, `html[data-app]` or a window under 640 px): one row a word
  in two lines -- the word, its sound and its meaning; how far and when it comes back. A right-to-left word is set
  right, its meaning at its left. The row is a link to the word's own page, where its actions are. The filters are
  a sheet behind **Filters (n)**; the next rows come by themselves at the foot (and by **Show more**).
- **Both**: the search bar is sticky at the top, below the phone's own bar while that shows (`--wl-top`); `/` puts
  the focus in it; Escape empties it; every row's link is reached by Tab and named to a screen reader ("cane, dog:
  young · Type the missing word, comes back in 3 days, last answered yesterday"). Every sheet closes with Escape,
  its backdrop, its ×, and the Android app's back (`ParsehPage.pushBack`).

### Forgetting a word

- **Forget this word** on the word's page (and **Forget this sense** beside a sense of its own), **Forget…** on the
  computer's row. `wordstore.forget` deletes the word's schedule files (every sense, or the one unit), so the word
  is new again. The sheet says what goes (its answers and its schedule) and that it can be brought back on this
  device for `UNDO_DAYS` days; with a partner it offers **Forget on every device** and **Forget on this device
  only** (below), the second greyed with the reason when it cannot be done.
- **A word the placement test counted as known** has no schedule to forget: its row and its page offer **Study it**,
  which adds it by hand with its first meaning (`add_confirm`, `own: false`): first in the next session, in "Added
  by me".

### Resetting the pair

- **Reset this pair…** in the pair's settings (`ParsehWordList.resetSheet(code, gloss)`, which `words.js` calls).
  `wordstore.reset`: every schedule goes, a word added by hand goes back to waiting (its `added`, head and choice
  of form 1 kept, its answers gone), and the placement marker goes, so the pair starts from the beginning, the
  placement test included. Kept: the practice pack, the pair's other settings, the sentences flagged as bad, a
  word's choice of form 1, the words added and still waiting.
- The sheet says it in numbers first (`reset_plan`: "Forget 313 words you have studied; 17 words added by hand go
  back to waiting; the placement test is offered again, and the 10 words it counted as known are new again"; `known`
  counts them), then asks a second press ("Yes, reset on every device"),
  and with a partner offers the two choices.
- On every device, `pair.json` keeps a mark `reset: {id, at, until, by}` (`by` this device's name), so another
  device's pair's page says "Reset on <device> on 13 Dec; it can be undone there" until the copy expires.

### Bringing back (the owner's answer of 2026-12-13: "Yes, undoable")

- **A copy, kept for a while.** A reset or a forgetting first writes what it deletes (the schedule files as they
  were, and for a reset the placement marker) into `words/<pair>/undo/<id>.json` -- written before anything is
  deleted -- on the device where it was done. Sync never carries it (anything else in a pair's folder is no
  unit). `UNDO_DAYS` = 30: a copy past its `until` is thrown away by itself the next time the pair's copies are
  read. Removing the pair's folder takes its copies with it.
- **Where.** A reset leaves **Reset on 13 Dec: Bring back 330 words** on the pair's page until its copy expires;
  forgotten words are listed under **Forgotten recently** at the foot of Your words, each with **Bring it back**.
- **A word studied since wins.** `bring_back` leaves a word that has a schedule with an answer now (studied again
  here, or through sync) as it is, and says how many were left so; the placement marker comes back unless a
  placement test was taken since. The copy is then thrown away.
- **Across sync**, see docs/sync.md "The Words door": the files brought back are ordinary changes, ahead of the
  deletions that went out, so every partner takes them back.

### On this device only

With a partner, "on this device only" forgets (or resets) here while the partners keep their versions
(`syncexchange.change_quietly`, docs/sync.md "On this device only, for a word"). Offered only where every partner
that holds those words agreed with them as they are here (`quiet_ok`); otherwise the box syncs first with a partner
that answers and says what is true then ("a change made here has not reached Laptop yet: sync first"). A reset on
this device only leaves `pair.json` untouched (it would travel) and hides the placement marker here instead:
`words/<pair>/here.json` `reset_at` (never a unit) makes `wordstore.placement_rank` count no marker set before it;
a placement test taken since counts. The word comes back here when it is studied on a partner; studied again here,
this device's new start travels as any change does.

### The API

```
word_list(code, gloss, q, stage, level, topic, order, offset, limit, now) -> {"rows", "total", "counts", "forgotten", "sound_line", ...}
search_fold(text, code)
forget_plan(code, gloss, key, unit) / forget(code, gloss, key, unit, now, quiet)
reset_plan(code, gloss) / reset(code, gloss, now, quiet, by)
bring_back(code, gloss, copy_id, now) -> {"kind", "back", "left", "placement"}
forgotten(code, gloss, now), resets(code, gloss, now) -> {"here", "elsewhere"}
placement_rank(code, gloss)
GET  /words/api/list | mine | forget-plan | reset-plan       POST /words/api/forget | reset | bring-back | study-it
```

## Sets of your own (a0.8.4)

The owner asked for sets of his own, filled with Add a word and studied as a topic. His two answers: a word put in a set comes first **"Only when I study the
set"**, and words are put in from **the Words door only** (Add a word's chooser, the word's page, Your words). As
built: `lib/wordstore.py` (the files, the topic, the session's order), `lib/wordlist.py` (the doors),
`lib/wordlist.js` and `lib/wordlist.css` (the pair's page's card, the word page's line, the sheets), the sync's
`lib/syncunits.py`, `lib/syncrules.py`, `lib/syncexchange.py`.

- **A set.** A name (60 characters at most, one name a pair, case ignored) and words in the order they were put
  in, per pair: `words/<pair>/sets/<id>.json` `{name, made}` and one file a word,
  `words/<pair>/sets/<id>/<file>.json` `{key, head, at, meaning?, own?}` (the file is the key percent-encoded, as a
  schedule's). The id is eight hex digits. Never in the practice pack: a set survives a rebuild, and a word the
  rebuilt pack no longer has stays in the set.
- **What a set holds.** Pack words, words already studied, and words of one's own typed with their meaning. A pack
  word or a studied word gets only its line in the set: its schedule, if any, is not touched. A word the pack does
  not have gets a schedule as Add a word writes one, marked `added.set = <id>`: it **waits in the set**, not in the
  session. Such a word is not counted as waiting (the hub's count, "Added by me"), and is not first in an ordinary
  session; its first answer outside the set is not counted against the day's new words either.
- **A set is a topic.** `wordstore.topics` lists each set right after "Added by me", with `own_set: true` and its
  name; no `TOPIC_MIN`. Its filter is `{"topic": "set:<id>"}` (the Topics card's Study, "Study these", the pair's
  page's Study, `/words/<pair>/study?topic=set:<id>`). In a set's session the new words come **in the order put
  in** (the draw is not asked), the typed words waiting in it among them, the placement marker aside (a word
  counted as known is one to learn there). Day limits hold. Outside its sessions a set's word is an ordinary word.
- **Your words.** A row carries `sets` (the names of the sets it is in); a set's word not studied yet is
  `kind: "set"`, said "in Colours, not studied yet" and, for when it comes back, "with the set"; counted as such (`counts.set`).
  `?topic=set:<id>` lists a set's words only (the pair's page's **See its words** opens the list so); the Topic
  filter names a set "Colours (your set)". A row's **Add to a set…** on a computer; on a phone, on the word's page.
- **The pair's page.** A card **Your sets** under Your words (`[data-wl-sets-card]`): each set by its name, which is
  the link to its words, with its counts, **Study**, **Cram…** and **More…** (a sheet with **Rename…** and
  **Delete…**; a0.8.5, the UI review D4), and **New set…**.
- **A word's page.** "Your sets": the sets the word is in, each with **Remove from this set**, and **Add to a set…**
  (a sheet with the sets and "New set…"). Taking out a typed word that waited only in that set and was never
  answered deletes its schedule too: nothing of it was learned.
- **Deleting a set** takes away the grouping only: every schedule stays; a typed word that waited in it loses the
  mark and waits for the next session as any word added by hand. No undo (the brief's default). With a partner the
  sheet offers **on every device** and **on this device only**, as forgetting a word does (docs/sync.md).
- **The doors** (`lib/wordlist.py`): `GET /words/api/sets` (`?key` also the sets that word is in, `?id` the set's
  words), `GET /words/api/set-plan?id`, `POST set-make {name}`, `set-rename {id, name}`, `set-delete {id, where}`,
  `set-put {id, word, meaning?, sentence?, own?}`, `set-remove {id, key}`. `GET /words/api/mine` carries `sets`.
- **A set already deleted** (a0.8.5): `set-plan` and `set-delete` for a set this install no longer has -- a sync took
  it away while a page still showed it -- answer `{ok: true, gone: true, said, state, everywhere}`
  (`wordlist.gone_answer`), not a 400. The words are the books', videos' and decks' (`devicespage.gone_words` for the
  plan, `devicespage.delete_gone` for the delete, on the unit `wordset:<pair>/<id>`): *It was already deleted on
  bruno-kubuntu, on 17 December.*; sync knowing nothing of it is *It was already deleted here.* A set removed here
  "on this device only" is deleted here to sync, so the shelf's "elsewhere" never arises for a set; were it to, the
  page offers **Delete on every device**. The page lets the set go and says `said` as news, not as an error.
- **Tests.** `tests/test_words_sets.py` (the store), `tests/test_sync_words_sets.py` (two installs),
  `tests/words_sets.mjs` (the pages, a computer and a phone).

## Study again and Cram (a0.8.5)

The owner asked to "bump up" a word in the priority of the words asked, "somewhat resetting its learning
progression without removing it", and for a "cram" on topics, his own sets included, that "ignores the learning
level", asks on each click whether to draw only from the words met or from any of the topic, and "does not
contribute to the learning progression". As built:
`lib/wordstore.py` (the store), `lib/wordspage.py` (the doors, the study page), `lib/words.js` (the Topics card, the
word page, the study page's cram), `lib/wordlist.js` (Your words' rows, the sets' rows, the sheet).

### Study again

- **What it does** (`wordstore.study_again(code, gloss, unit, now)`). A word studied already goes back to the
  scheduler's first relearning step: a review becomes `relearning`, step 0, with the interval a lapse would give it
  to return to; a word still learning goes back to its first learning step. It is **due now**, and marked
  `again: {"at"}` and `brought` in its schedule. Its answers, its history, its ease, its counts (`reps`, `lapses`),
  its sets and its choices (form 1, the sentences flagged as bad) are kept. `unit` is a unit's key, or a word's key:
  then every sense of it studied. A word never studied, or added and waiting (first already), is refused.
- **First in the next session.** `next()` brings the words studied again right after the words added by hand and
  waiting, ahead of every other due word, **even when the day's review limit is reached** (`kind: "again"`), in
  the order they were asked for. Its first answer since is counted among the day's reviews (`before: "review"`,
  `again: true` on the history row); then it is an ordinary relearning word.
- **The form.** The exercise is the one its new stage gives: a word that was typed may come on the bank again.
- **Undo** (`study_again_undo(code, gloss, copy_id, now)`). The files as they were go first into
  `words/<pair>/undo/<id>.json` (`kind: "again"`, the files' text itself), on this device only, never synced; Undo
  writes them back byte for byte and throws the copy away -- unless the word was answered since, which then stands.
  The page offers Undo in its notice until the page is left or another notice replaces it.
- **Sync.** It is a change of the word's schedule: it travels at the next sync, and the newest change wins. With the
  same answers on both copies the newer `brought` wins; an answer given on another device after it is newer and wins
  (docs/sync.md's rule for a word, unchanged). There is no "this device only".
- **Where.** On Your words, a studied word's row on a computer, beside **Forget…** (one press, no sheet: the row says
  "learning · comes back: now · first in your next session" at once); on a phone and in the app, on the word's page,
  under the schedule line. Not shown on a new word, a word added and waiting, or one the placement test counted as
  known (that one has **Study it**).
- **The door.** `POST /words/api/study-again {code, gloss, unit}` -> `{ok, key, units, due, stage, undo}`,
  `POST /words/api/study-again-undo {code, gloss, id}` (`lib/wordlist.py`).

### Cram

- **Where.** **Cram…** beside **Study** on every row of the Topics card and every set of yours, on the computer, the
  phone and in the app. A set with no word has it greyed, with the reason.
- **The question, on every click** (a sheet): **Your words in this topic** -- the words met at least once, that is,
  answered at least once (or a sense split off a word answered) -- or **Every word of the topic**: those met, the
  words added by hand and waiting in it, and every word of the topic the pack can make an exercise for, as a session
  would bring it in, whatever the levels, the placement marker and the day's limits (a placement-known word is
  among them). Each says how many words it draws; one with none is greyed, with the reason. The pre-selected choice
  is the last one made for the pair: the setting `cram_met` (true: Your words), in `pair.json`, so it travels.
- **The session.** `/words/<pair>/study?topic=<topic>&cram=met|all`. Every word of the choice once, in a random
  order of its own; the form each word's own stage gives (a word never met: a new word's); a pair practised by
  recall crams with recall's cards. A wrong answer goes to the end of the queue and comes back until it is answered
  right, as the decks' cram does. The bar says "Cram · In the kitchen · 12 of 40", and one line says that nothing
  answered here changes when a word comes back. At the end: how many words, how many right at the first try, then
  **Cram again** (the same choice, a new order) and **Back** to where it started.
- **It changes nothing.** No schedule file is written, no answer recorded, no count moves, nothing is touched for the
  sync, and no word is added to Your words: "I was right" and Skip (the word to the end of the queue) work inside the
  cram only, the choice "let me choose this word" and **+ Add a word** are not offered there. Hints, the dictionary
  after the answer and a machine's reading work as in a session. **Bad sentence** is the one action that still
  writes: it is about the sentence, not the word's progress.
- **The store** has its own functions, and `next()` and `answer()` no flag (a forgotten flag would write):
  `cram_plan(code, gloss, topic)` -> `{met, all, name}`; `cram(code, gloss, topic, met_only, seed)` -> `{units,
  name}`; `cram_exercise(code, gloss, unit, topic, now, turn)` -> `next()`'s shape with `kind: "cram"`, made by the
  same `_exercise_of` a session uses (`turn`: another exercise each time a word comes back); `cram_answer(code,
  gloss, unit, outcome)` -> `{rating, again}`, written nowhere.
- **The doors** (`lib/wordspage.py`), with no write path: `GET /words/api/cram-plan?code&gloss&topic`,
  `GET /words/api/cram?code&gloss&topic&cram=met|all`, `POST /words/api/cram-next {unit, topic, turn}`,
  `POST /words/api/cram-answer {unit, outcome}`.
- **In the app and offline** it works wherever study works: a device reads its own schedules and pack.
- **Tests.** `tests/test_words_cram.py` (the store: a snapshot of the pair's folder and of the sync's touched paths,
  byte for byte, after a cram of a topic and a set in both choices with wrong answers, "I was right" and Skip; then a
  sentence blocked is the one change), `tests/test_sync_words.py` (Study again between two installs),
  `tests/words_cram.mjs` (the pages) and `tests/app_words_cram.mjs` (the app, offline).

## The files: a backup for oneself, an export for others (a0.8.11)

docs/words-files.md: the two formats, what each holds and never holds, and how each is taken in. The card **Backup and
export** stands on `/words/`, on a pair's page and in both Settings → Backups; `/words/<pair>/export` is where an
export is chosen (`lib/wordskeep.py`, `.js`, `.css`). **A new store of the door gets its row in
`wordsbackup.STORES`** (a test fails for a sync kind no row names), and a place in `lib/wordsexport.py` only if somebody
else could use it.

## Your own sentences (a0.8.5)

The owner asked to add sentences of his own to a pair, each word tied to its word or words in the translation, its
meaning chosen (or typed), and the words of the pack it counts for chosen by him; kept apart from the pack, so no
rebuild drops them, and drawn before every other kind. As built: `lib/wordsentences.py` (the store, the reading of the words, the candidates, the doors and the
pages), `lib/wordsentences.js` and `lib/wordsentences.css` (Your sentences and the page that adds or edits one), the
sync's `lib/syncunits.py` and `lib/syncrules.py`; serve.py hands `/words/<pair>/sentences…` and the `own-*` doors to
`wordsentences.route` (one place).

- **The store.** One file a sentence, `words/<pair>/sentences/<id>.json`, the id eight hex digits:
  `{id, made, at, src, dst, words: [link]}` (`at` the last change). A link is one word of the sentence that the sentence counts for:
  `{at, len, form, pieces?, key, head, meaning, trans, own, word_own?, ties: [[at, len], …]}` -- where the word is in
  the sentence (a word written apart, Persian *می کنم*, has `pieces`), the pack's key and head, the meaning as shown
  and the pack's `trans` it is (`own: true` for a meaning typed by him, `trans` empty), and its words in the
  translation by place. Never in the practice pack: a rebuild, a pack fetched from a computer, or a pack deleted
  leaves the folder as it is.
- **What a page sends is checked** (`save`): a sentence with no word ticked, a ticked word with no meaning, a tie
  outside the translation, are refused with a sentence that says so. A word the pack does not have is added as Add a
  word adds one (`wordstore.add_confirm`, the sentence as its `added.sentence`, `own`): it joins Your words. A pack
  word gets no schedule from being ticked: the sentence comes when the word does.
- **Found again after a rebuild** (`_found`): each link is looked up in the pack as it is now, by key and by
  meaning (`trans`, or the meaning's unit under a0.8.5's `meaning` table). Found: `ok`. The word gone, or the
  meaning no longer given to it: `look`, with `why` ("The practice pack no longer has the word “banca”.", "… no
  longer gives “banca” the meaning “bench”."). A sentence with such a link is listed first with **needs a look**,
  its chip drawn dashed with a "!" on its page; nothing is dropped and nothing is changed until he saves it again.
  A link of a typed meaning, or of a word of his own, is always `ok`. No pack yet: `unchecked`.
- **Reading the words** (`analyse`, `POST /words/api/own-words`): the sentence is cut by the language's own rules,
  the ones the cards use -- `lookup._spans` for spaced scripts, `wordgen.build_pieces` for Japanese and Chinese,
  Persian's prefix and endings written apart joined (`lookup._join_rule`) when the joined form is one word of the
  dictionary, a compound of the pack (`lookup.around`) offered as one word. Each word says whether the pack has it,
  its units with their meanings, its dictionary entries, and a **proposal**: the pack's meaning whose word or words
  stand in the translation (folded, an ending of three letters at most allowed), with those words tied. A proposal
  is ticked on the page but marked "Proposed by Parseh from the translation" until he changes it or saves. With
  the sentence model installed (`POST own-align`, `sentmodel.open().links`) the ties of words with no proposal are
  offered too, but never for a word the person tied or untied, or saved so, or has open, however late the answer comes; no machine ever judges the translation itself.
- **The candidates** (`candidates(code, gloss, unit)`): for the generator, his sentences that count for a word's
  unit, as rows of the pack's sentence shape with `source 0`, `ref "mine:<id>:<n>"`, the hit the tied translation
  words, and `mine: {id, meaning, own, ties, pieces}`. A link that needs a look is never asked; a link counts for
  exactly the unit it resolves to.
- **In the draw** (`wordgen.make`): the unit's sentences of his join the pack's candidates (source 0, `SOURCES[0]`
  "mine"), never one in `avoid`. `SOURCE_PLACE[0] = -1`: the first place of `sentence_order`, before his books and
  videos, still drawn with `PICK_FALL ** place` through the one `_pick_sentence` -- so Another sentence draws them
  the same way, and one shown comes last as any. The pair's setting **Your sentences first**
  (`own_sentences_first`, on by default; the tick on the pair's page) off gives each row `place = MINE_AMONG` (1.5):
  after the collections a person translated, before Wiktionary's examples. His sentences pass every
  `lowest_source` (source 0).
- **The card.** `_meaning_here` of his row is his meaning, so the meaning choice's right answer, `accept` and the
  card's `trans` are his; the hint `gloss_hit` is the translation's words he tied; `pieces_of` his pieces (a verb
  written apart). ⓘ (`origin_of`): source "mine", `mine` the id, "Your own sentence, with your translation and the
  meaning you chose" (or "typed"); in the sheet **Edit…** (`/words/<pair>/sentences/<id>?from=study`) in place of
  **Bad sentence**, in the card's ⓘ and an earlier sentence's. The footnote says the same.
- **The cloud.** A tap sends the sentence's ref when it is one of his (`mine`, the card's or an earlier sentence's);
  `look_word` finds his link (`wordsentences.filed_by_ref`, or `filed_here` by the sentence and the place) and says
  his meaning as **Here** (`_say_here`), the pack's others under "Elsewhere it also means".
- **The doors.** The pair's page: a card under Your sets (`lib/wordlist.js sentencesCard`, `[data-wl-sents-card]`):
  **Your sentences (N)**, **Add a sentence…**, how many need a look, and the tick **Your sentences first**. The study
  page: a line at the foot of **+ Add a word**'s sheet, "Or add a sentence of your own…" (`?from=study`): no new
  button beside Another sentence or the line "Studying: … Change…" (320 px and the app looked at, light and dark).
- **The pages.** `/words/<pair>/sentences` (**Your sentences**: a search by either side, "needs a look" first then
  the newest, **Edit…**, **Delete**, **Delete all…**, **Add a sentence…**), `/words/<pair>/sentences/new` and
  `/words/<pair>/sentences/<id>` (the sentence and its translation; **Show the words**; the words it counts for;
  **Save**, **Cancel**). **Translate it** is offered only when a translator for the pair is installed
  (`ParsehMT.has`). The words: on a computer at 900 px and wider, the two sides in rows with the ties drawn
  between them and one word's panel beside them (tick, its meaning by unit, **My own:**, the dictionary's entries,
  its words in the translation); in a narrower window, on a phone and in the app, a word opens a sheet from the
  foot, tap a word then tap its words in the translation. Leaving with changes asks once (the page, the back link,
  Android's back). `?from=study` sends Save and Cancel back to the study page.
- **Deleting.** One sentence or all of the pair's, each saying first what goes; with another device, **on every
  device** or **on this device only** (`wordlist.choice`, `_quiet`), as a set. A sentence already deleted by sync
  answers `{ok, gone, said: "It was already deleted."}`. Deleting never touches a schedule.
- **The doors** (`lib/wordsentences.py`): `GET /words/api/own-list?code&gloss&q`, `own-get?id`, `own-count`,
  `own-delete-plan?id` or `?all=1`; `POST own-words {code, gloss, src, dst}`, `own-align`, `own-save {id?, src,
  dst, words}`, `own-delete {id, where}`, `own-delete-all {where, confirm: true}`.
- **In a file** (a0.8.11, docs/words-files.md): they are in the backup of one's Words, and in an export for other
  people with the sets. One taken in from somebody's export carries `taken: true`, and `credit` when it is a
  collection's (Tatoeba's numbers, its licence; `of: "sentence"` when only the sentence is, the translation being a
  person's own). Both stay through an edit while `src` stays; another sentence written in its place drops them, and a
  changed translation makes the credit the sentence's alone. The list shows them under the sentence, and ⓘ says
  "another person's" in place of "your own". An older Parseh ignores the two fields.
- **Tests.** `tests/test_words_own_sentences.py` (the store, a rebuild, the proposals, the candidates, the draw),
  `tests/test_sync_words_sentences.py` (two installs), `tests/words_own_sentences.mjs` (the pages: a computer, 820
  px, 390 and 320 px, light and dark), `tests/app_words_own_sentences.mjs` (the app on a phone and a tablet, light
  and dark, Android's back; the pair's card and the study page's ⓘ and door), `tests/words_own_study.mjs` (the
  study page and the pair's page: a computer and 320 px, light and dark; his sentence in front and earlier).

## Ready-made packs (`lib/packpublish.py`, `lib/packbuild.py`, a0.8.11)

A practice pack built on a computer for everybody, published in a repository of its own, `parseh-io/parseh-packs`. That
repository holds one program, `pack.py`, and the list of what is published, `packs.json`. **No page of Parseh offers such a
pack yet**: that is a0.8.12's. What is here is what a pack built today must have, so that a0.8.12 reads it as it is. How a
person uses `pack.py`: the guide's page *Making the ready-made packs* (`html-guide/markdown/words/ready-made-packs.md`) and
that repository's README.

Who does what: `pack.py` keeps the order of the steps, the record, the report and the publishing, and has none of Parseh's
code; `lib/packbuild.py` is each step; `lib/packpublish.py` is the form of the published files. The pack itself is
`lib/wordpack.py`'s, as any computer builds it, in a tree with no books, videos, words or settings.

### The published form

| File | What is in it | Licence |
|---|---|---|
| `<pair>.words.db` | every table of the pack but the next ones | CC BY-SA 4.0; each source's own, named in meta `credits` |
| `<pair>.pict.db` | `pict`, and the topics that are ARASAAC's | CC BY-NC-SA 4.0 |
| `<pair>.sounds.db` | `listed`, `dsound` and the sounds themselves (`said`), for a language that declares a list of sounds | the list's own: the GPL for KaamelDict |

- **A table left out is dropped, not emptied** (`LEFT_TABLES`): a reader of a pack with an empty `listed` takes it that the list
  was asked and had nothing, and would not ask the computer's own.
- The list of sounds is **not asked during the build** (`soundlist.not_asked()`), but after it, of the finished words, by the builder's
  own two functions (`wordpack.list_reads`, `entry_list_sound`). So no sound of it is ever in the words' file. A pack built with the
  list on is refused by `split`.
- Meta `published`, the same in the three: `{form, pair, build, parseh, inputs: [{id, date, licence, sha256}]}`. `build` is the
  build's name, `<pair>-<date>` and `-2` after it for a second of the day. Meta `credits`: made from what the file holds, never from a
  list typed by hand. Meta `has` of each file promises only what that file carries.
- A file made twice from one pack, by one SQLite, is the same byte for byte: its tables are written anew in a fixed order.
- `pressed(path)`: a file is sent compressed (`.gz`) where that saves a third of it or more; the list has both sha256.

**What a device with no dictionary could not work out** is written into the words' file by `split`, while the dictionary and the
analyzers are there (`MADE_HERE`; a pack built for oneself has none of these, and nothing draws from them yet but the joining):

| Table | What it is for |
|---|---|
| `ask` (src_h, at, len, alts), `ask_entry` (key, entry) | the places of the sentences, and the dictionary's entries, a list of sounds may be asked about: the words nothing reads (`alts` empty) and those the dictionary reads by the first of several sounds (`alts`, JSON). Only for a language that declares a list |
| `dform` (form, key) | the forms the dictionary gives the pack's words, beside those its sentences have (`form`): a sentence of somebody's own book may hold one |
| `line` (src_h, words) | the line under each sentence in a script that needs one, `[[at, len, said], …]`, the kana for Japanese; what there is to show where `wordgen.sentence_reading` can make none |

With `variant` (the builder's) and `leftout`, they are what a0.8.12's own books need of a hosted pack: a pack already published
cannot be given them later.

**The guard** (`guard(folder)`) reads the files themselves and answers in sentences, all of them: a source that is not in `SOURCES`, or
whose licence is no longer the one somebody read for it; anything that names a source declared `"derive": false`; a book's or a
video's sentence, a word of somebody's shelf, a machine's reading; a folder of a computer; a table, a record or a figure it does not
know. So a table or a figure added to the builder has to be put in one of `WORDS_TABLES`, `LEFT_TABLES`, `HAS…`: a test is red until it is.

**Joining** (`join(words, dest, pict, sounds, from_list)`) gives one ordinary pack, equal row by row to the one a computer with
everything builds. A part that is missing or damaged is left out, and meta `parts` says so. Nothing calls it yet but the trial below.

- **The sounds come from our file or from the list itself.** With `from_list` and no file, the list that is on this device, fetched
  from its authors (`soundlist.build`), is asked about the places of `ask` and `ask_entry` (`sounds_from_list`, which also makes our
  file, so the two cannot differ: the joined packs are the same row for row). No dictionary is needed. Compare rows (`rows_say`), never a
  digest of the files: SQLite writes its version into each. Meta `parts` then says `list` for the sounds, and not a sha256 that no
  published file has.
- **No word is dropped in silence.** `join` returns `unsaid`: how many of the pack's words have no sound and why (`NO_SOUND`:
  `no_list`, `not_in_list`, `two_words`, `no_entry`, `by_rule`), the commonest of them, and the same count for the words of the sentences.
  `unsaid_said` says it in a sentence. None for a language with no list.

**The trial** (`tried(folder, pair, work)`): the files joined in an empty place, opened by Parseh's own code, and exercises made of each
kind, in both directions, with pictures and without. Where there is a file of sounds, it is joined once from the file and once from the
list, and a difference stops the work.

`PUBLISH_SOUNDS` is off: one of the dictionaries KaamelDict gathers reserves all rights. The file is built, its line in the record
says why it is kept back (`held`). A device gets these sounds by itself, from the list's authors, and this file is kept in case that
ever fails. Proved on 2027-01-01 in the app's own Python on an Android emulator, with a small pack: the list's rows and those of every
table of the joined pack are a computer's. Not proved: a real ARM device, mobile data, a full-size pack. If it fails, the sounds of a
pack **already published** can be published by themselves, with nothing built again: `python3 pack.py publish <folder> --sounds`. They
are a release of their own, `<build>-sounds`, since a published one is never changed, and the pair's line in `packs.json` then gives
`files.sounds` an address and no `held`. So every build's folder is kept until the person deletes it.

### The steps, a contract with `pack.py`

`python3 lib/packbuild.py <step> …` prints JSON objects, one a line; the module's first lines name them. `CONTRACT` is raised when
yesterday's `pack.py` could not read them, and `pack.py` then asks for its own newest version. The steps: `pairs` (worked out: each
language to English, English to each, and `VARIETIES`), `environment` (this tree's own `.runtime/`, never one found elsewhere), `needs`,
`get`, `build`, `sounds`, `split` (the guard is in it), `try`, `guard`.

- A piece has a `recipe`, the print of the code that makes it: another Parseh that makes it in another way fetches it again.
- `set_aside`: the builder looks at what else is in `corpus/` and `dict/`, so another pair's files wait in `corpus-aside/` and
  `dict-aside/`. The same pack comes out whatever was built before.
- The order is the dictionaries, what divides Chinese into words (`cutter:zh`, pkuseg's two models), then the sentences: those of a
  language without spaces are cut by both. A corpus that was not cut by the language's own program stops the work (`_well_cut`), where
  a computer of somebody's goes on with the dictionary's longest match.
- On a computer of somebody's, a collection that does not answer is left out and the page says so. Here it stops the work.

### `packs.json`

`{"form": 1, "packs": {"<pack format>": {"<pair>": line}}}`. A line: `build`, `date`, `parseh`, `rules`, `format`, `sentences_date`,
`dictionary_date`, `inputs` (a print of each), `levels` (`level`, `words`, `usable`, `ready`, `sentences`, `pictures`), `words`, `sentences`,
`pictures`, `content` (the sha256 of what the pack says, dates aside), `without`, and `files`: for `words`, `pict` and (kept back)
`sounds`, its `bytes`, `sha256`, `licence`, `credits` and `download` (`url`, `bytes`, `sha256`, `gzip`). A format's last build stays
in the list when a newer format comes, so an older Parseh still finds its own. Unknown keys are to be passed by.

Tests: `tests/smart/fn/words-publish.py`, `tests/smart/fn/words-packbuild.py`; those of `pack.py` are in its repository.

## A meaning corrected (a0.8.11; `lib/wordreview.py`, `lib/wordfixes.py`)

The pack chooses each word's meanings by rules, from the dictionary's senses and from what its sentences say, and some
are wrong: धरना was taught as "earth", लगाना as "hard". **Have an AI assistant review the meanings…**, under the pack on
the pair's page, gives the least sure ones to an assistant of the person's by the review a book has (docs/glossing.md "The
review by an AI assistant"): the same folder, request, dialog and list with **Take back**, as the surface `deck`.

**Which meanings are doubted** (`wordreview.why_doubted`; each only where the word's own gloss does not say the same):

- `few`: no sense of the dictionary has it, and three sentences at most say it;
- `late`: a sense of the dictionary's that is not its first, and one sentence at most says it.

A written entry's meaning (checked when it was written) and a name are not asked about. Two levels: the first meaning of a
word (what a card teaches first), and every doubtful one; no level sends every meaning. Of the Hindi pack of the public
collections (built 2027-01-01 without the analyzer: 4,534 words, 3,811 meanings) the first is 168 meanings and the second
436. The word's gloss is in the rule because without it the first would be 1,352, three in four of them simply the
dictionary's first sense.

**A line of the folder** is the word, its part of speech, the meaning now, its other meanings, the dictionary's lines the
pack keeps, and up to three sentences of the meaning and two of the others, the word between ⟦ and ⟧. The skill has a
section for it ("A practice deck").

**Where an answer is kept.** `words/<pair>/meanings/<file>.json`, named by `<key>|<the meaning as the pack folds it>`
(`wordstore.file_of`):

    {"key", "trans", "head", "was", "now", "outcome": "changed" | "dropped" | "kept" | "back", "by": "assistant", "level", "why", "class", "at"}

Never in the pack: a pack built again, fetched or deleted leaves it, and a pack whose word no longer has that meaning leaves
it asleep. `kept` is not offered again at that level; `back` (Take back, in the review's list, on the word's page or
under an answered card) gives the pack's meaning again and is offered again. Forgetting a word and resetting the pair
leave the corrections: they are about the deck, not about what the person knows. The unit's key stays the pack's, so a
word's progress is not touched.

**How it is read.** `wordstore._open_pack` opens the pack as `wordfixes.Pack`, a connection that carries the pair's
corrections; the readers of `lib/wordgen.py` show them: the meanings (so the cards, the options, what is accepted), the
word marked in a translation, a harder word's gloss, the dictionary's block. A correction to another meaning (no word in
common) also takes away the old meaning's pictures, the words that shared it, and each of its sentences whose translation
does not say the new one: such a sentence is often another word's (मान "respect" had मानो "believe it").

`dropped` is the answer `{"drop": true}`, for a wrong meaning whose right one has a card already (की तरफ़ "looked" beside
"toward"): `wordgen.trans_ok` hides the row and its sentences as it hides a vulgar one. It is refused for a word with no
other meaning and no gloss.

*Tried by an assistant* (Claude Opus 5.6, low effort, 2027-01-01): the 40 commonest first meanings of the Hindi folder,
about 23,000 tokens by Parseh's count; all 40 answered and taken in, 21 changed. It asked what to do where the right
meaning is already taught, and whether an inflected form is wrong: `dropped` and a line of REVIEW.md are the answers.

## Sync

`words/<pair>/schedule/<file>.json` is a `progress` unit (`wordprog:`), newest answer wins, never asked;
`pair.json` a `choice` unit (changed on both: the newer change wins, never asked); `blocked.json` combined by
union (`wordblock:`), never asked. The pack is no unit: a device gets its computer's pack with the sync ("The
pack on a device", below).

As built (lane F; `lib/syncunits.py`, `lib/syncrules.py`, docs/sync.md "The Words door"):

| File | Unit | Rule |
| --- | --- | --- |
| `words/<pair>/schedule/<file>.json` | `wordprog:<pair>/<file name without .json>` (`wordprog:it-en/cane%7Cdog`) | `progress` |
| `words/<pair>/pair.json` | `wordpair:<pair>` | `choice`: changed on both, the newer change wins everywhere, never asked (a0.8.0, `ec7e022f`); the version replaced is kept for a day, with one line under **Settled by sync** ("Words, Italian–English: the settings was changed here and on …") |
| `words/<pair>/blocked.json` | `wordblock:<pair>` | `additions`, combined by union: never asked, not even a deletion |
| `words/<pair>/sentences/<id>.json` (a0.8.5) | `wordsent:<pair>/<id>` | `choice`: the newest change wins; a change on one side beats a deletion on the other; "Words, Italian–English: your sentence «Il cane…»" |

| `words/<pair>/meanings/<file>.json` (a0.8.11) | `wordmean:<pair>/<file>` | `choice`: the newest change wins; "Words, Hindi–English: the meaning of धरना (to put)" |

- Only these are units (with the sets of a0.8.4, your own sentences of a0.8.5 and the corrected meanings of a0.8.11). Anything else in a pair's folder (a cache of due dates, a temporary file, a
  name `wordstore.file_of` never makes) is never carried; a folder that is not `<code>-<gloss>` is no pair.
  `syncunits.SHELVES["words"]` is `wordstore.WORDS_DIR` (serve.py passes it; the harnesses point it at their
  tree).
- **A word on both devices: the newest answer wins** (`history[].at`, `state.last_review`, compared in UTC
  whatever each device's time zone). Only between two versions with the same latest answer does the newer
  non-answer change win: a rest (`retired_at`), a split (`split_at`), a bring-forward (`brought`), an
  adding (`added.at`). So a whole word another device answered beats this device's rested copy of it.
- **Splits across devices.** Two devices' packs may disagree about a split (another corpus, another date).
  The store then hands the word back and forth as each studies it, and loses nothing: (1) when the store
  rests a whole word whose file came back to life with an answer given elsewhere on a translation's
  sentences, newer than anything that part reflects, the part takes the whole word's state
  (`wordstore._reconcile`); (2) a part merged back and split again keeps its own history (it used to start
  with an empty one), by the pack or by evidence.
- **Titles.** A unit is named to the learner as the word, never as its file: "Words, Italian–English: cane
  (dog)", "Words, Italian–English: the settings", "…: the sentences flagged as bad" (`syncrules.title`).

## The pack on a device (`lib/syncpacks.py`, `lib/wordjobs.py`; the brief after the second evaluation, workstream 6)

**A pack is assembled on a computer only.** "A device" is an install in the app mode (`appmode.on()`,
`syncpacks.is_device()`); a phone's browser on a computer's Parseh is the computer. On a device
`wordjobs.can_build` and `wordspage.can_build()` are false, `wordspage.build_start` refuses with 409 ("A practice
pack is made on a computer, and comes to this device from a paired one."), `rebuild_after_corpus` starts nothing
(its sentences serve the reading help alone), and `pack_state` never answers `build`: its `action` is `sync`.
The pair's page shows no build button there, nor what only serves a build: the frequency list's row, the
dictionary's, the collections the sentences hold, "Get the sentences again" (`state.pack_plan` and
`state.dict_plan` are null on a device). A device studies with a pack and no corpus: `wordstore` opens only the
pack.

**The pack comes with the sync** (decided with the owner, 11 and 12). How it is carried: **beside the change log,
as builds are** (docs/sync.md "Practice packs ride the pull"), not as a unit and not as a job:

- A computer's `sync.have` answer carries `"word_packs": {"it-en": {"sha", "size", "made_at", "format", "lang",
  "gloss"}}`, every pack of the format this version reads (`syncpacks.offered()`; `made_at` is the file's time,
  the sha cached per version of the file), and `sync.blob`/`sync.blobs` serve a pack by its sha
  (`syncpacks.local_file`). A device offers none, and serves none. `sync.packs` answers the same rows alone.
- At the end of every full pull **of a device** (and, since a0.8.2, of a computer) from a computer (`syncexchange.Pull.run`, after the builds:
  `syncpacks.after_pull`), what that computer offered is written down (`config/sync/word-packs.json`,
  `heard`), and each pack here **that came from that computer** (`fetched_from_id`) is replaced when the
  computer's is newer (`made_at` greater than the one kept in this copy's meta), of this format and of this very
  pair: fetched by `sync.blob` in chunks into `config/sync/packs/<sha>.part` (a cut fetch goes on from its size),
  checked against its sha, then `wordjobs.install` (the format, the pair, `PRAGMA quick_check`, meta
  `fetched_from`, `fetched_from_id`, `made_at`, `fetched_at`, one `os.replace`). No question. One line under
  **Settled by sync** on Devices: "The Italian–English practice pack came from <computer> in its newer
  version (29 MB)." (`what` `pack`, with `size`), counted among what that sync **received**.
- **The rules for large things** (`syncpacks.refusal`): a language this device leaves out (Settings → What this
  device holds), a metered network with *resume large downloads on mobile data* off (`lib/metered.py`), and
  less than twice the pack's size free where packs go (it arrives beside the old one). A refusal leaves the pack
  as it is, is one line on Devices (`pack-held`: "The Italian–English practice pack has a newer version on
  <computer>, which did not come. There is too little room on this device (…). The next sync tries again.", with
  **What this device holds**), and is the pack's state (`behind`, "<computer>
  has a newer one, which did not come with the last sync: <why>"); the next sync tries again, and the line goes
  when the pack comes. A pack whose fetch fails (the computer rebuilt it meanwhile, a damaged piece) is held the
  same way.
- **A pair the device does not have** is never sent by itself. The pair's page lists the computers that offered it
  at their last sync (`syncpacks.offers`: name and size, newest pack first; a computer since forgotten is left
  out), with the room left, as **Get it from <computer> · 29 MB**; a tap (`POST /words/api/pack-get {from}`)
  starts a task (`syncpacks.start_get`: `sync.packs` asked afresh, the room checked -- a pressed download is
  never held back for mobile data --, the fetch, the install; no line on Devices: nothing was settled). From then on the
  sync keeps it up to date.  **The fetch outlives its page** (a0.8.3 items 6 and 7): it is a task with a recipe
  (`words-pack-get`, `syncpacks.resume_get`), so a restart that cut it goes on by itself; the page draws it with
  every download's piece (lib/tasklist.js: bar, sizes, **Stop**, **Start again**), and a press of Get on a stopped or
  failed one goes on under the same record (`tasks.again`).  While a fetch stands stopped or failed its piece's
  **Start again** is the one way on: the *Get it from …* offers are hidden beside it (a0.8.3 phase 2), and the piece
  and the button say a size the same way (decimal units, `ParsehSize`).  It writes `config/sync/packs/<sha>.part` and goes on
  from its size; a pull's sweep (`_sweep_parts`) leaves every part being written (`_FETCHING`) and every part of a
  pack a heard computer still offers -- before a0.8.3 a sync in the middle (the app syncs when a page is left) swept
  the part under the fetch, which then failed, and the next tap began from zero. With no computer offering it: that a practice pack is made on a computer and
  comes from a paired one -- with **Pair a computer** when none is paired, else that the paired one offered none
  so far (build it there) and, once asked, that it does not answer just now.
- **Follows the computer it came from** (the brief's chosen 1): another computer's newer pack of the pair is
  offered on the page (**Take <computer>'s pack instead · size**) and replaces it only on that tap.
- **A sync starts no build**: the computer's pack is sent as it is, even one it calls behind; building is the
  computer's own affair. A device's pack goes to nobody (a device offers none). A pack whose machine readings were made after it
  was assembled (`lib/wordmachine.py`, a0.8.3) has a newer file time, and is carried as a rebuilt one is.
- **Removed on the device** is a pair the device does not have: not sent again by itself, offered again on a tap.
- **While studying**: `wordstore` reads the pack per request and keeps what it built of a pack by the file's
  time and size, so a pack swapped in under an open study page is read at the next exercise; a word's schedule
  is keyed by the word, so progress is untouched by a replacement (driven: `tests/app_words_pack.mjs`).

### A computer gets one too (a0.8.2)

The owner: "shouldn't a computer connected to another who built a deck in the words door, be able to sync
(basically acquire) that built deck the same way an android device would?" Since a0.8.2 a computer takes a paired
computer's pack exactly as a device does, by the same code (`syncpacks.after_pull`, `offers`, `start_get` no longer
ask `is_device()`):

- A computer without the pack sees, on the pair's page, **Get it from <computer> · 29 MB** as the primary button,
  first, with "get the sentences and build one here" beside it, not primary. The tap fetches it; from then on the
  sync keeps it up to date, with the same lines on Devices and the same rules for large things ("this computer",
  and a language left out points to Devices, What this computer holds).
- **A fetched pack follows its maker, not this computer's sentences.** `pack_state` judges a pack whose meta has
  `fetched_from_id` by `syncpacks.newer` (action `sync`), on a computer too: what its own corpus or dictionary
  say of it is beside the point -- it was not made from them. When the maker's newer pack was held back, the
  card has **Sync now with <computer>**.
- **A pack this computer built never follows anybody**: a sync never replaces it; another computer's newer one
  is offered (**Take <computer>'s pack instead**) and replaces it only on that tap, or "Build it again".
- **A copy is the same pack.** `wordjobs.install` writes meta `source_sha` (the sha of the pack as its maker built
  it: a copy's own bytes differ by its meta), and `offered()` gives a fetched pack's row `origin_sha` and the
  maker's `made_at`, not its arrival time. `offers()` leaves out a partner whose row has the sha or origin sha of
  the pack here, so a copy is never offered back to its maker, nor two copies of one pack to each other, and a
  copy never looks newer than its maker's own.
- A computer's copy is offered on to others (a third computer, a device) like any pack it holds.

### Deleting a pack (a0.8.2)

The owner: "another missing thing is the ability to delete a built deck (currently we can only rebuild it)". The
card has **Delete the practice pack…** on its own button whenever a pack is here (current, behind or of an old
format) and nothing builds or fetches it. A sheet says what goes and what stays: "Delete the practice pack?",
what you learned stays (a word's progress is keyed by the word), the pair's settings stay, and on a computer with
sentences that they stay too, with the reading help -- **Keep it** / **Delete it**. Then: "The practice pack is
deleted: 102 KB freed."

`POST /words/api/pack-delete {code, gloss}` -> `{"ok", "freed"}` (`wordjobs.delete`; behind the same gate as a
get), 409 while a words task of the pair is running or waiting ("the pack is being built / fetched: wait for it
to end, or cancel it"). Only the file goes: progress, `pair.json`, `blocked.json` and the corpus stay, and
`syncpacks.forget_held` drops a "did not come" line. A deleted pack is a pair this install does not have: no
sync brings it back by itself, and the page offers it again (**Get it from <computer>**, or build it here).

A pack built here on a computer is `behind` when the pack's `corpus_built`/`dict_built` differ from the corpus's
and the dictionary's `built` now, or their files are newer than the pack (a corpus fetched again the same day
has the same date stamp), or a frequency list came, went or was fetched again after it: "Build it again" with
the reason. **A rebuilt corpus rebuilds the pack** on a computer (the owner's spec): when the reading help has
fetched a pair's sentences again -- `serve._reading_work`, which a Get, a Rebuild, a step of "get everything" and
a resume after a restart all run -- and the pair has a pack here, `wordspage.rebuild_after_corpus(code, gloss)`
starts its build as an ordinary task (`build_start`: the activity list, the pair's page's progress line, Cancel).
It runs after the corpus's job has ended well, never as part of it. A build stopped or failed leaves the old pack
(`wordpack.build` writes beside it), which `pack_state` then calls behind. A pair with sentences and no pack gets
none. Schedules are untouched: their keys are words. ARASAAC or WordNet installed after the pack are not
compared (the pack's `has` says what it had; a rebuild adds them).

Replaced (a0.8.0, before release): the job `words-pack` ("Build it on another computer…", "Fetch it again
from…"), its capabilities `word_corpora`/`word_packs` and `wordjobs.build_for_job`, `packs_here`,
`estimate_size`: a device asked a computer to build, and a computer with no sentences could ask another.

### A pack built by older rules, and the progress kept across it (a0.8.3, the fixes of the Words evaluation)

**The mark.** A pack's meta `rules` (`wordpack.PACK_RULES`) says which rules of the build made it, apart from its
format: 1 since a0.8.1 (a sentence kept to the meaning its translation gives), 2 since a0.8.3 (the fixes of the
Words evaluation: the sorter's rules, the light verb, CoVoST's translated half ranked down, the refused sentences
and examples, the level-1 length, the stricter pictograms, the block list and the gloss tags), 3 since the owner's
answers of 2026-12-11 (the sorter's rule B off, so the meanings only the sentences gave come back; and the English
stem that keeps a short word's e, so care is no longer `car`: answer W1 below, which raised nothing more, the same
rules 3 covering it). A pack of an older
rules number is read as it is and called `behind`, with one clause per rules number it lacks
(`wordpack.rules_lacked`, `RULES_LACKED`): "it was built before Parseh's a0.8.3 rules for meanings, sentences and
pictures". The mark travels inside the pack: `wordjobs.install` copies the maker's file whole and adds only its own
`fetched_*` rows, so a pack carried by sync says what its maker's says. `pack_state` asks, in this order: a pack
built here -- `_behind`, the rules first, action `build` (the page's **Build it again**); a fetched pack --
`syncpacks.newer` first (the computer offers a newer one: action `sync`); when it offers none and the pack is of
older rules, on a computer the action is `build` (build it again here, from its own sentences, or get them first),
and on a device `maker`: the why ends "<computer> must assemble it again, and the new one comes with the sync",
and the page offers no button (nothing on the device can do it).

**Progress across a new pack.** Nothing of the study is keyed on what the rules change. A schedule is keyed by the
folded headword, or `headword|translation` after a split ("Units and keys"); a history row and "Bad sentence"
(`blocked.json`) by the sentence's `ref` (a chunk of a book by its text, a0.8.11: "Your books and videos beside a
pack"), which no rule of the build changes (a sentence moved out of a meaning, ranked
lower or left out keeps its ref, or is gone with it). So: a split the new pack no longer marks is merged back and
the whole word takes the newest state (`wordstore._reconcile`); a sentence no longer filed under a meaning is still
offered, unsorted; a blocked ref is never offered whether the new pack holds it or not; a word that loses its
picture keeps its schedule and its history; no schedule file is deleted by a new pack. Driven by `tests/test_words_fixes_progress.py` (a store written against a rules-1
pack, opened against the rules-2 pack of the same pair) and, the other way, by `test_words_fixes_build.SorterBuilt`
`test_progress_survives_the_meanings_that_come_back` (a store written against a pack assembled with rule B on,
opened against one with it off: the meaning that comes back splits the word, each part takes the word's state, one
live card per meaning, the history and its refs kept).

### The phase-2 review's mends (a0.8.3)

- **A press is never lost** (A 1): the answer is written by the server (`/words/api/answer`), which takes a moment on
  a big pack (1.3 s, once 6 s, measured on the evaluation's Persian pack). Meanwhile **I was right** / **I meant this
  one** is disabled and `aria-busy` (taken, not pressed twice), and a **Next** pressed before the answer is written
  goes on once it is (`cur.nextAfter`).
- **The verdict before the writing** (a0.8.8): a right answer is said right at once (`finish`), and `/words/api/answer`
  answers when the word's file is on the disk, up to 4 s on a busy one: then "Good — back in 14d" is added to the
  verdict, and Next and Skip, off until then, are on. An answer not saved (an error, or 20 s of silence) is said on the
  card (`[data-wd-unsaved]`) with **Save again**; Skip leaves the word as it was. A wrong answer is said at once too, and
  written at Next.
- **The verdict in view** (A 6, B 25): after Check the page scrolls so that the verdict and the lines after it (the
  correction, the line on "I was right", the picture after the answer) end above the answer bar, fixed on a phone
  (`verdictInView`), never so far that the verdict's first line leaves the top.
- **One letter off says when "I was right" applies** (A 14), as a miss on a gap or a built sentence does.
- **A pack that is behind is said on the hub** (A 4): `overview`'s row `here` on a computer too, only then:
  `{"pack": true, "behind": "build" | "sync" | "maker"}` ("pack behind: build it again", "… the next sync brings it
  up to date", "… its computer builds it again"); the pair chooser's state says "a pack is here, out of date".
- **A build running says so** (A 5): with a build live the practice pack's card says "Building the practice pack
  again. The pack here still works until the new one is ready." (`data-pack-state="building"`) instead of Ready or
  behind, and the books card's "does not follow this choice yet" with its button is replaced by "The pack is being
  built again, and follows this choice once it is ready." Its button is **Build it again**, the practice pack's name
  for the same act (A 10), and each part's **Books only** says when it acts (A 11).
- **A tap's fetch from a computer** (item 19; B 1, B 2, B 4, B 5, B 8): the line counts what arrived from its start
  (`syncpacks._part_size`: Start again and a restart go on from the part, never "1 KB of 12 MB"); it says only
  "Arriving" under its heading "Getting the practice pack from …"; with no piece for `SILENT_SAY` (6) seconds it says
  "<computer> has not answered for N s: waiting for it, and what arrived is kept"; while a fetch of a computer is
  stopped or failed, that computer's "Get it from …" is not offered beside its Start again.
- **A machine's reading that could not be made is said under its button, and stays** (B 14): "The machine’s reading
  could not be made: this browser cannot reach Parseh just now. Press the button again once it can." (offline), or
  the translator's own reason (`data-wd-machine-failed`); a reading made later takes it away. The ⓘ sheet says a
  reading of a translator that runs in the page was made "in this browser" (B 17; `ParsehMT`'s `by.runs`).
- **The transliteration line whole after the answer** (B 20): `after.translit` (wordgen, forms 1 and 2), the line
  with the answered word's sound in place of its gap; nothing of it before the answer. An unread "…" before a
  full stop keeps a thin space (B 21).
- **A letter's numeral is a letter** (B 19, `lookup._tier_of`): pos `symbol` goes last with `character` and
  `letter` in a language written with spaces -- Arabic و read "wāw" (the numeral six) for the conjunction "wa".
- **A quoted title in its own direction** (B 30): each “title” of a collection's credit on the ⓘ sheet is isolated
  (`<bdi dir="auto">`), the quotation marks outside it.

### Decided with the owner, 2026-12-11 (the phase-2 questions W1 to W3)

The owner's answer to all three: "Yes, all fourteen".

- **W1. The English stem keeps a short word's e: mended in a0.8.3.** `getsyn.stem` and `lib/mt.js`'s `stem` (the
  same rule, `SHORT_CVC`) took the e off care, caring, cares and cared, and made them `car`: in the Arabic–English
  pack رعاية ("care") shared سيارة's translation `car`, so "Other words that fit" listed care-words for "cars" and
  typing رعاية there was told "another word is wanted". Now a one-syllable word ending consonant-vowel-consonant
  keeps its e, and gets it back when -ing, -ed or -es came off: care, caring, cared, careful -> `care`; car, cars ->
  `car`; dare, share, scare, bare, fare the same. The rule, what it parts and joins among the 50,000 commonest
  English words, and how a synonym file built before it is read: `docs/languages.md`, *A short word keeps its e*.
  **No raise of the packs' rules**: `PACK_RULES` was 1 in the released a0.8.2 and is already 3 in a0.8.3, so every
  English-glossed pack is built again once anyway, and rules 3 includes this stem ("one raise of the packs' rules for
  the version"). Tests: `tests/smart/fn/core-whole-fetched.py` (the stem's answers, an old table, Python against
  `lib/mt.js` under deno), `tests/test_wordpack.py` `CareIsNotCar` (رعاية and سيارة built by the real builder: two
  translations, no synonyms), `tests/smart/fn/core-align.mjs`.
- **W2. Both names stay.** **I was right** after a miss and **I meant this one** after "another word is wanted" both
  count the answer as right; each names its own case, so neither is renamed.
- **W3. One wording, the long one.** The first translator's caution reads "Often wrong: a small model made it, and no person
  checked it." under the sentence and beside its name on the ⓘ sheet alike; the short "Often wrong: no person checked
  it." is gone (`lib/getmt.py`'s `PROVIDER` has no `reliability_credit`, and `translators.reliability` gives the
  line in its place). The pair card's sentence is unchanged, as are the other translators' lines. Tests:
  `tests/smart/page/glosses-machine.mjs`, `tests/smart/fn/glosses-providers.py`, `tests/test_words_machine.py`.

### The rules of the build after the Words evaluation (a0.8.3)

Each rule that removes or hides something is one constant `RULE_<WHAT>`, default on, at the top of the module
that applies it, with the `fixes.md` entry it comes from; turning it off builds as a0.8.2 did. A rule's counts in
a build are in `_Builder.rule_counts` (`wordpack.RULE_COUNTS` after it), never in the pack; a sentence a rule turns
away is counted in `TRACE` under its step (`STEPS`).

**Rank before removal.** A sentence refused by the rules of entries 9, 20 and 23 is not thrown away: it is marked
`low` with the rule's name and `LOW_STEP` (`10 * GROUP_STEP`) on its score, and `choose` takes it after every
other sentence, the solos included, only while the word has fewer than three ("kept though ranked last: <rule>").
The block list (29) always removes.

**Sentences.**

- **CoVoST, unquoted** (22): `covost.unquote` takes off the quotation marks a whole field is wrapped in (its inner
  quotes doubled), at import and again when a pack is built from an older corpus (`mend_outside`).
- **Global Voices** (20): the split apostrophe of a contraction is closed (`globalvoices.close_apostrophe`); a
  sentence that ends in a colon or a comma, a lead-in cut from its quotation, is ranked last
  (`globalvoices.cut_off`, `RULE_GV_CUT`). Its credit names a translator only on the translated side
  (`globalvoices.mend_credit`).
- **CoVoST's translated half** (2): where the studied language is the side CoVoST 2 translated (from English), the
  pair is in group `corpus.COVOST_TRANSLATED_GROUP` (3), after everything written in the language
  (`covost.studied_is_translation`, `RULE_COVOST_RANK`), and its credit says so (`COVOST_CREDIT_TRANSLATED`).
- **Dictionary examples** (23): an example dated before `getdict.DATED_BEFORE` (1900) by its reference is ranked
  last (`getdict.dated`, `RULE_DATED_EXAMPLES`); Wiktionary's placeholder translation ("(please add an English
  translation of this quotation)") is no translation, and the example is left out (`getdict.placeholder`,
  `RULE_EXAMPLE_PLACEHOLDER`; its number still counts, so every ref stays).
- **Level 1** (9): a sentence of more than `LEVEL1_MAX_WORDS` (8) different words is ranked last
  (`RULE_LEVEL1_LENGTH`), counted from a0.8.11 as the language's sentences are (`level1_max`, `RULE_LEVEL1_OWN_LENGTH`): two
  words above the shortest the corpus prefers (`lengths_from`), as 8 is in Italian. Japanese 11; Hindi, Persian, Chinese,
  German, French, Spanish, Catalan 9; Turkish, Arabic 8. Japanese prefers nine words and more, so none fitted both, and each
  of its 490 commonest words had only the three sentences of the last resort; a dictionary example with more words harder than its word's band than `HELP_WORDS` is
  ranked last at any level (`RULE_EXAMPLE_LEVEL`). A book's or a video's own chunk is not judged (`too_hard`).
- **Expressions and names** (26): an expression that is no verb is found only where its pieces stand side by side
  (`multis`, `RULE_EXPRESSION_ADJACENT`; a verb's pieces may stand apart: "ruft dich morgen an", a Persian
  compound verb with its object between); a word is refused in a sentence where it is part of a name -- a capital
  in mid-sentence where the word is written small, or a neighbour with a capital carried over unchanged into the
  translation (`name_here`, `RULE_NAME_PER_SENTENCE`).
- **The block list** (29): `lib/words-blocked.json` lists, by language and text, the sentences the evaluation's
  readers settled to block (the one place a fix names sentences); `choose` never uses one, whatever collection
  holds it, matched by `blocked_key` (NFKC, case folded, spaces collapsed) so a rebuilt pack leaves it out too
  (`RULE_BLOCK_LIST`).

**Meanings.**

- **The sorter** (1, `lib/wordsense.py`): after `keep_to_meaning`, `strict_sort` leaves a sentence unsorted (kept,
  no meaning shown, nothing highlighted) where (A) its highlighted words are not the meaning's own (`own_hit`; a
  compound verb's form counts as its own: `RULE_SORT_HIGHLIGHT`), (C) its meaning's
  key is one of the gloss language's commonest words or, in English, of its closed classes and be, have, do, go
  (`RULE_SORT_NOT_COMMON`). C also drops the meaning from the word's translations. An unsorted sentence counts
  under the cap of the meaning it had (`was`), so the word keeps as many. Rule (B), no meaning only the sentences
  gave for a word whose dictionary named a meaning the sentences have (`RULE_SORT_DICTIONARY_ONLY`), is built and
  OFF by the owner's decision of 2026-12-11: on the evaluation's readings it dropped 90 right meanings for 35 wrong
  ones; with A and C on it took wrong meanings from 15.8 % to 15.0 % but doubled the sorted sentences left with no
  meaning (8.4 % to 16.9 %). No selective form, and not the wide one, is built: nothing the pack knows of a
  meaning separated the right ones from the wrong ones. Packs are `rules` 3 since (below).
- **The light verb** (10): where the gloss language's dictionary has a verb of two to four words that the aligned
  words are a form of (بالا رفتن for "بالا بروید", "give up" for "gave up"), the translation is that verb and the
  light verb is not cut off the end (`gloss_verb`, `aligned_for`, `RULE_COMPOUND_VERB`); the highlight stays the
  sentence's own words.
- **Interjections** (21): a form of an interjection left out stays the form of another word the dictionary makes
  it a form of (Spanish vamos, ir) -- never a name's, an abbreviation's or a symbol's page
  (`interjection_fallback`, `RULE_INTERJECTION_FALLBACK`).
- **Persian spoken forms** (27): a form the dictionary does not hold is read by the spoken pass before the affix
  rules peel it (`spoken_entry`, `RULE_SPOKEN_CANDIDATE`; see "The builder uses no analyzer" below), and keeps the sentences whose translation names the word
  (`RULE_SPOKEN_NAMED`, a0.8.8).
- **A word with no meaning** (28): a word with no gloss, no translation and fewer than three sentences is left out
  (`RULE_NO_MEANING_FEW`).
- **Register** (29): the table `register (key, trans, tags, every, share, own)` carries the dictionary's tags vulgar,
  offensive, slur and derogatory (`REGISTER_TAGS`): for the word itself (`trans` '') from its own language's
  dictionary, for a translation row from the gloss language's; `every` is 1 where every sense has one
  (`register_of`, `RULE_REGISTER_TAGS`), and `share` is the share of the senses tagged vulgar, offensive or a slur
  (`blocked_share`), which the generator's `TRANS_TAGGED_SENSES` reads, and `own` for a row that is a sense of the
  word's own dictionary: 1 where that line is tagged vulgar, offensive or a slur, 0 where it is read and not, -1
  where it cannot be read (`own_lines_read`), which `RULE_TRANS_OWN_SENSE` reads. It hides nothing; the study page
  says it.
- **Vulgar gloss items** (29, the owner's decision of 12 December 2026; `RULE_GLOSS_ITEM_TAGS`, on): the gloss
  written to `word.gloss` loses an item (cut at "," and ";") when (a) every line of the word's own dictionary it was
  read from is tagged vulgar, offensive or a slur (`GLOSS_BLOCKED_TAGS`; "derogatory" is not one: it takes in
  ordinary words) -- the sense line for a language glossed in English, the line a translation table stands under, a
  table under the page's heading where every line of its entry is tagged, the gloss language's line the backward
  reading took it from (`own_tagged_lines`, `backward_blocked`); or (b) the gloss language's dictionary tags it so
  on as many senses as `GLOSS_ITEM_TAGGED_SENSES` says (`"every"`, the owner's choice for the gloss; read by the same
  `wordgen.senses_tagged_enough` as `TRANS_TAGGED_SENSES`, but not that constant, as `"any"` would take "venire" from
  be), as written and, for English, without "to " (`gloss_kept`). The kept items are joined as before; none kept
  writes ''. A translation row from such an own line gets `every` 1, `share` 1 and `own` 1. Every earlier decision (pictures,
  topics, `RULE_NO_MEANING_FEW`, `lead_with_gloss`, the sorting) reads the
  whole gloss. `PACK_RULES` stays 3: a0.8.3 raises it already.

**Sentences with no translation** (source 5).

- **Help** (17): only the one harder word is glossed, as on a translated sentence, never a form with a capital in
  mid-sentence or a word of a closed class (`no_help_here`, `RULE_SOLO_ONE_HELP`).
- **The cue** (16): such a sentence is filed under a translation only where the word's translated sentences named
  it `SOLO_CUE_MIN` (3) times or more; else it is unsorted and the cue the study page shows is the dictionary's gloss;
  a word with neither has no such sentence (`solo_meaning`, `RULE_SOLO_CUE_FROM_DICT`). It is admitted only for a
  form that no other headword and no name shares (`shared_form`, `RULE_SOLO_OWN_FORM`).

**Pictograms** (6). `pictograms_of`: (E) through the English gloss only for a noun or a name whose gloss is one plain
sense, no comma, semicolon, colon or bracket (`RULE_PICT_EN_PLAIN_NOUN`) -- built, and OFF by the owner's decision of
2026-12-10: it took 37 to 60 % of the pictured words of Arabic, Chinese, Japanese and Hindi; (F) the part-of-speech test on the
language's own list as on the English one (`RULE_PICT_OWN_POS`); (G) the own list by the spelling as written --
case, width and Arabic vowel marks folded, not accents, hamza or final letters; Chinese as before
(`RULE_PICT_AS_WRITTEN`, `_exact_form`); (I) none for an adverb, a preposition, a conjunction, a determiner, a
pronoun, a particle or an interjection (`RULE_PICT_FUNCTION_WORDS`); (J) none by a keyword of ARASAAC's types 5 and 6
only (`RULE_PICT_TYPE56`). ARASAAC's categories join its flags: "gender violence" the violence bit, "sexual
practice" the sex bit, "sexual crime" both (`flags_of`, `RULE_PICT_CATEGORY_FLAGS`), and the generator never shows a
flagged picture (`wordgen.SENSITIVE`).

### The API

```
syncpacks.is_device() -> bool                         the app mode
syncpacks.offered() -> {pair: {"sha", "origin_sha", "size", "made_at", "format", "lang", "gloss"}}   {} on a device
syncpacks.local_file(sha) -> path | None              a computer's pack by its content
syncpacks.after_pull(pull, have) -> [{"pair", "what": "replaced" | "held", "size" | "why"}]   a device's or a computer's step
syncpacks.offers(code, gloss) -> [{"id", "name", "size", "made_at", "heard_at"}]   not the pack here, nor its copy
syncpacks.held(code, gloss) -> {"why", "partner", "size", "at"} | None
syncpacks.newer(code, gloss, meta) -> "" | why        the pack here is behind its computer's
syncpacks.start_get(code, gloss, partner) -> task id  ValueError in words when not offered
syncpacks.forget_held(code, gloss)                    a deleted pack: its "did not come" line goes
wordspage.pack_offers(code, gloss) -> {"offers", "free", "held"}   in state() on every install
wordjobs.delete(code, gloss) -> bytes freed           WordsJobError while built or fetched
wordjobs.pack_state(code, gloss) -> {"state": "missing"|"old format"|"current"|"behind", "why": "" | words,
    "action": ""|"build"|"sync", "built", "size", "words", "fetched_from", "fetched_from_id", "fetched_at",
    "corpus": bool}
wordjobs.can_build(code, gloss) -> (bool, why)        never on a device
wordjobs.install(src, code, gloss, built_on, built_by, made_at, source_sha) -> path
wordspage.rebuild_after_corpus(code, gloss) -> task id | None  (serve._reading_work; None on a device)
wordjobs.wordpack_stale(code, gloss) -> "" | why        "" also for a missing pack (missing is not behind)
wordjobs.pair_words(code, gloss) -> "Italian–English"
```

Tests: `tests/test_sync_packs.py` (a computer, a device and another computer in one process: the rules above),
`tests/app_words_pack.mjs` (a real computer and a real device in the app mode at a phone's width: the offer,
the tap, a rebuilt pack replaced under an open study page with one line on Devices, a refusal for room and its
retry, and progress both ways: words answered on either, the newest answer on both, a sentence flagged bad on
the device gone on the computer, the pair's settings changed on both settled with no question).

### Pictures for Words only

A device that wants pictures only for Words fetches the pictograms its packs name (their `pict` tables),
not 160 MB: `wordjobs.pack_pictogram_ids(code, gloss)`, `wordjobs.words_pictogram_ids()` (every pack here),
`wordjobs.pictures_plan()` (`{"ids", "locales", "resolution", "plan"}`: the size before), and
`wordjobs.start_pictures(update=False)`, which runs lane A's `getarasaac.start(locales, resolution,
ids=[…], refresh=update)` as the Settings job (English and each pack's language ARASAAC offers). Settings →
Pictograms (`/settings/api/arasaac/words`, `{"update": bool}`, the `arasaac.get` setting) and the mobile
Settings' ARASAAC card offer it as its own button ("Pictures for Words only · N pictures, size"), say such
an install as it is ("pictures for Words only: N", never "part of it"), and offer "Update the pictures for
Words" (the packs' pictograms again, new ones included) beside "Get every pictogram". `getarasaac.status()`
gains `categories` (whether the records carry ARASAAC's categories); an install without them says "Update
to get the categories Words offers as topics". The reading help's English synonyms row says whether
WordNet's classes of words came with them.

**A pack built again names pictures that are not here** (a0.8.5, the new-collections brief D1): sentences got
again with a new collection bring new words, and their pictograms were never fetched by an install of the
packs' pictures only. `wordspage.pictures_for_pack` no longer stops where some pictures are here: it counts the
ids the packs name (`words_pictogram_ids`) against those on the disk (`arasaacsearch.pictured`) and gives
`{"ids", "missing", "plan"}`, the download being the missing ones alone, or None where none is missing. The
pair's page says it in one line (`[data-some-pictures]`: *2 words of the practice packs here have no picture on
this computer yet…*) with **Get the missing pictures · size…**, the same Settings job (`get_pictures` fetches only
what is not here); the page is drawn again once none is missing. `tests/test_older_downloads.py` `D1_Pictures`,
`tests/words_outside.mjs` d1.
