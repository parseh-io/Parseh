# Round four: the state of the dict lane (a087-dict3), for after a compaction

Branch claude/a087-dict3. Tip at the time of writing: the commit that adds this file, whose parent is 27f5c0c3.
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

## Pending: the resolver call the dictdoor lane will ask for

- The call treats the bilingual dictionary as a source: the same steps, the same guards, lost 0. I write it, red first, and give my tip's hash. I tell that lane each time the tip moves.
- What already exists: `resolve.find(code, word, sources=[code])` runs the resolver on the engine (bilingual) source alone. It was used in `~/.cache/parseh-a087-dict3/scripts/bilcount.py`, read under `resolve.reader(code, True)` and `resolve.alone()`.
- The call still needs a function in `owndict` that turns those candidates into the door's entry shape. That shape is the one `_bi_entries` gives for `_BILINGUAL_OWN` (English).
- Once the lane's section is built: re-read the page sample 1234 and count the "an entry exists" forms the bilingual section answers as answered.

## Work files

`~/.cache/parseh-a087-dict3/work/read3/`:

- `p5.*`: the seed-1233 page read;
- `bil.*`: the bilingual blind read;
- `fa.prose60.*`: the prose read;
- `drop.*.json`: the dump/extract counts;
- `fa.unans185.bil.json`, `it.dropped.bil.json`.

Scripts are in `~/.cache/parseh-a087-dict3/scripts/`. The Persian database before M39 is at `owndb-m39/fa.own.wiktionary.db.pre39`.
