# Round four: the state of the dict lane (a087-dict3), for after a compaction

Branch claude/a087-dict3. Tip: 0b979542 and after (git log).
The numbers of round four are in `read-round4.md` (this folder).

## Done and reported

- Mends M33 to M39, each with what core must prove:
  - every one: the 180 reference sentences byte-equal;
  - M39 also: the Persian own dictionary is rebuilt from the 20261201 dump.
- The browser suites for core: `tests/lookup_choice.mjs` and `tests/dict*.mjs`.
- Points 1, 2, 3 and 5 are answered. The rows: fr tr es it de ca pass, Persian fails and stays off; nothing switched.
- Point 4: the numbers. Persian: the bilingual answers 102 of the 185 unanswered of the 2,000 rightly, 12 of the page sample's 39, 17 of the Bahari forms' 18. Italian: 24 of the 25 dropped words.

## The owner's decision (relayed by the coordinator)

"Yes, show it": the door shows the bilingual dictionary's entry where the own dictionary has none. This is
point 4, built by the dictdoor lane.

## Ownership from now

- **Not mine:** `lib/dictdoor.py` (search) and `lib/dictdoor.js`, which belong to the dictdoor lane (local_a3fc83f1-…). I do not touch them again.
- **Mine alone:** `lib/resolve.py`, `lib/owndict.py`, `lib/wikiparse.py`, `lib/letters.*` and the lang data.

## The bilingual door source: written, 0b979542 (sent to the dictdoor lane)

- **The keyword:** `bilingual=True` on `owndict.sources`, `entries`, `units` and `starting`. Only the door passes it; it is held for the call's reach by a context variable.
- **The source:**
  - id `<code>.bilingual`, file `dict/<code>.db`, read from `lookup.DICT_DIR`;
  - each variety: `<code>.bilingual-<v>`, file `dict/<code>.<v>.db`;
  - English keeps `_BILINGUAL_OWN`, unchanged.
- **Order:** with the flag, the declared sources' entries are exactly as without it; the bilingual's come after.
- **Measured on the 2,000 forms:**
  - own lists unchanged in all 11 languages, with the flag and without;
  - the bilingual answers what the own dictionaries leave: fa 103/185, it 33/66, es 18/46, de 7/48, tr 1/43, ca 43/111, ar 423/513, hi 108/296, zh 165/166, ja 78/456, fr 0/10.
- **Still to do:** once the lane's section is built, re-read the page sample 1234 and count the "an entry exists" forms the bilingual section answers as answered. Tell the lane each time the tip moves.

## Work files

`~/.cache/parseh-a087-dict3/work/read3/`:

- `p5.*`: the seed-1233 page read;
- `bil.*`: the bilingual blind read;
- `fa.prose60.*`: the prose read;
- `drop.*.json`: the dump/extract counts;
- `fa.unans185.bil.json`, `it.dropped.bil.json`.

Scripts are in `~/.cache/parseh-a087-dict3/scripts/`. The Persian database before M39 is at `owndb-m39/fa.own.wiktionary.db.pre39`.

## The last read (the coordinator, after round four): waiting for the dictdoor lane

- **The trigger:** the dictdoor lane says its bilingual section is committed. Then cut from its commit.
- **(a) The row read.** A FRESH seed. 60 words of prose a language, typed alone. The page under the established lookup against the page under the new one, BOTH with the bilingual section. Each row by the rule.
  - Persian: حواس, راستش and the like should be answered by the section on both sides.
  - Turn Persian ON in a commit of its own if it passes; report it, with the items, if not.
- **(b) The unanswered sample.** 60 forms a language the page still leaves unanswered, each against the closed list.
- **Then the stopping statement per language,** in its record and in the section-1 file: what is left, why nothing more can be done with what Parseh has, and what would allow more. The four named:
  - the Italian dump with its code;
  - the Persian prose definitions, if a better test of a definition is found;
  - a link from a word of a text to the door;
  - French headword accents.
- **The counted languages,** one line each, for the owner's page. Unanswered forms the section now answers: ar 423 of 513, hi 108 of 296, zh 165 of 166, ja 78 of 456.
- **Machine:** until the coordinator says the timing run has ended, only subagent readers and a single light process.

## M40 (5cb672f9), for the dictdoor lane's red

- **The red:** `test_dictdoor_sources` evler, red whenever the Turkish analyzer is missing.
- **The mend:** where the form is known, another source is still peeled by every rule, but kept only where the landing is a word the knowing dictionaries reached, written exactly so.
- **Measured:** lost 0 in all 11. it bentornata → bentornato; Arabic second entries only.
- **Told:** the lane has the new tip, 5cb672f9.

## The per-dictionary count, with and without the analyzer (12-26 night)

- **lost.py --page.** The page (dictdoor.search) under the established lookup against the new one, per DICTIONARY: a form is lost for a source where the established page showed an entry of it and the new page shows none.
- **Without the analyzer.** A copy of the checkout in `~/.cache/parseh-a087-dict3/bare-<rev>`, without the `analysis/` folder: `analyzer.available` is False for every language. No file of the checkout moved.
- **A first count was wrong.** It ran in a copy made with git archive, which lacks VERSION and analysis/. Its numbers were in fact the bare count.
- Forms that lost a dictionary's entry, 2,000 forms:

| | with the analyzer | | | without | | |
|---|---|---|---|---|---|---|
| lang | before M41 | M42 | M43 | before M41 | M42 | M43 |
| tr | 9 | 7 | 7 | 74 | 33 | 26 |
| fa | 61 | 52 | | 71 | 58 | |
| it | 4 | 4 | | 4 | 1 | |
| de | 2 | 2 | | 2 | 0 | |
| fr | 1 | 1 | | 0 | 0 | |
| es | 0 | 0 | | 0 | 0 | |
| ca | 9 | 9 | | 0 | 0 | |
| ar | 299 | 227 | | | | |
| hi | 7 | 3 | | | | |
| zh | 134 | 132 | | | | |
| ja | 376 | 372 | | | | |

- **M41** (ceca88d3): a word one dictionary reaches is asked of every other.
- **M42** (a81ae3a3): where no own dictionary answers, the bilingual's word is asked of them, as written.
  - A first version moved 15–337 first entries a language (the bilingual's paradigm tables: ich → er, du). It was refused.
- **M43** (f606372d): Turkish Wiktionary's form pages point to their word (geçmeden → geçme → geçmek).
- **M44** (being measured): the analyzer's lemma, where the source holds it only as a form row (UDPipe ca menjem → menj, a form of menjar).

### Classes left
- **With the analyzer:**
  - a form the analyzer cuts into several words: no piece's lemma is its own (the read of 12-25): it cinquant'anni, dell'unione, fuorviatemi; de pipi-fetisch; ca l'horitzont → el, d'èsser, etiquetar-hi; fr égoutons-le;
  - Wiktionary's wrong m/Mu/mi for Turkish mı/mısın/musun, now gone: fair.
- **Without the analyzer, Turkish:** the stop rule where Wiktionary holds the pronoun form as its own word ("Sana ait"): KeNet's sen for senin is not reached; its on for onu and ben for bizim were wrong.
- **Persian:** sent to the coordinator. 31 the bilingual holds as its own word; 11 the bilingual's form row, where Persian Wiktionary lacks the lemma (آسان, ساختن, راحت); 19 with no bilingual word, ~8 of them refused by the source's part of speech (باید adj; 38,980 entries have none).

### The coordinator's rulings (12-26)
1. The derived-word rule: a base written exactly, shown as the base of a derived word; a two-reader read, wrong under 1 in 20.
2. No part of speech is no refusal.
3. The joined-words split, two-reader read per language.
4. Not built: typos, names, Latin script, Kurdish, نمی typed alone.
- **Order:** M43, M44, then those three, then the final counts in both states, the row rule, the final tip, the last read in three parts, the stopping statements.
