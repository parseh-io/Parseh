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
