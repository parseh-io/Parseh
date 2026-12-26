# Round four of the owner's order (2026-12-26): what the lookup loses, what the sources lack

Branch claude/a087-dict3. Dictionaries: own rebuilt (`~/.cache/parseh-a087-dict3/owndb`; Persian rebuilt with
M39), bilingual as core ships it, analyzer installed. The kaikki extracts measured equal today's fetch by sha256
(it es fr de tr); the Wikimedia dumps read (fa ca it es) are the newest finished ones (20261201). Readers: two blind
Opus 5.5 readers at low effort; strict wrong = either reader; better/worse only where both agree.

## 1. The worse of round three, got back

| form | round three | now | by |
|---|---|---|---|
| it candeline | (nothing) | candela | M33 lemma_reduce |
| ca rosats | (nothing) | rosar | M33 |
| tr ben- | (nothing) | ben | M34 edges |
| es cds | (nothing) | CD | M35 abbrev_plural |
| fa بياريم | یارستن | آوردن first, یارستن second | M39 (the builder had lost آوردن) |
| fr appellé, tr eee | | none, rightly | |
| fa موقعيته, بسازی, کليدي | | the source lacks a Persian definition (see 2) | |

## 2. The page's "an entry exists" forms, sorted against the raw record

- **Built** (a lookup mechanism): problemes, sabeis, avro, costera, işığa, bakalim (M36/M36c accents); dra, dell
  (M37 edge mark); déme, dármelo, decírtelo (M38 enclitics; decírtelo reaches the entry decirte).
- **Built** (a builder mechanism): آوردن (M39: a stray bold line had renamed the entry).
- **Measured and refused:** Persian prose definitions (استراحت, بارور, یارو: a line of text with no #).
  `prose_definitions` on would add 2,233 entries. Of 60 drawn at random, 8 and 10 were judged no definition (8 by
  both). The bar is under 1 in 20, so it stays off, as for Arabic.
- **Withheld by an earlier decision:** French headword accents (numero, noel, pére): the forms lane left French
  out, because its landings were foreign words. French has the form rows only (M36).
- **The source lacks it** (no record as typed, and none for its lemma):
  - de: transmitter, landeerlaubnis, paarmal, zuende, reingekommen;
  - es: neural, dá;
  - it: epinefrina, riconsiderare, droide, bla;
  - ca: 15 of 16 have no page in the dump (remordiment, hologràfica, modernitat, errònies, injustícies, vàlvules …).
- **The source has no definition:**
  - tr silahşör (a record with 0 glosses);
  - it rilassa, comparso, sparare ("definizione mancante"); fornendo (fornire has no record);
  - ca escorxar ("sense accepcions");
  - fa: translations only on the page (موقعیت, درگیری, شادی, شباهت, روبرو, سرچشمه, کلیدی, همینطور, رومانتیک);
  - fa ساختن (one wrong line), fa دخترانه ("# Girlish", in English).
- **Misspellings:** fr apparement, appellé, appellez; es limosina; ca tranquila (tranquil·la).
- **Ruled:** fa قصه (the Bahari ruling).

No mechanism is left in this list.

## 3. Italian's missing everyday words: NUMBERS (no build)

- **Italian:**
  - 233 Italian pages of the dump are not in kaikki's extract. 24 of them are in the frequency list (top 50,000), 0.03 % of its occurrences: lungo 35,357, finora 8,876, raccontare 6,192, amano, tremare, dipendere, educare …
  - Cause: the page has no part-of-speech heading (`{{Transitivo|it}}` right under the language) or a language heading without `==` (finora); lungo starts with `[[]]`.
  - casa is a second class: its senses are written as `#*` lines under a headword line, and the extract reads them as examples. 9 pages are like this (casa 349,304 occurrences, pianoforte, casaccio, gazzosa), 0.15 % of occurrences.
  - No other file of the same source holds them: kaikki's raw extract is the one read, and it lacks them.
  - The dump: 71.9 MB, against the 44.2 MB fetch.
  - `lib/wikiparse.py` needs CODE: Italian writes its sections as template lines (`{{-sost-|it}}`), not as `==` headings. The rest (labels, examples) would be a recipe.
- **es:** 6 of 838,974 Spanish pages are missed by the extract, none in the frequency list. The dump (89.7 MB) adds nothing.
- **fr, de, tr:** of the frequency list's unanswered words, none has a raw record with a gloss, so the builder drops nothing it is given. Whether the extract misses pages needs the dumps, not fetched: fr ~895 MB in six parts, de 272.7 MB, tr 81.1 MB.
- **ca:** built from the dump itself (no extract between). Its missing words have no page in the dump.

## 4. The bilingual entry where the own dictionary has none: NUMBERS (no build)

| set | forms | the bilingual answers | right (both readers) | strict wrong | names |
|---|---|---|---|---|---|
| fa, unanswered of the 2,000 (after M39) | 185 | 113 | 102 | 8 | 3 |
| fa, page sample 1234 unanswered + the 4 worse | 39 | 16 | 12 | 2 | 2 |
| fa, the Bahari ruling's forms among the 185 | 18 | 17 | 17 | 0 | 0 |
| it, dropped words (casa lungo case sparare finora …) | 25 | 25 | 24 | 1 (spostata) | 0 |

How the page could show it: the door already shows a bilingual dictionary as a group under its own name, with the
existing layout. That is `owndict._BILINGUAL_OWN`, today English only ("English Wiktionary"). A language added
there is one data row; its name and its credit are wording, the owner's.

## 5. The rows: seed 1233 as the PAGE shows it, typed alone (old lookup vs new)

| lang | strict wrong old → new | differ | better / worse / disagree | rule | row |
|---|---|---|---|---|---|
| fa | 2 → 3 | 9 | 4 / 3 / 1 | FAILS (strict wrong rises; better < 2× worse) | off (stays) |
| fr | 0 → 0 | 3 | 3 / 0 / 0 | passes | on |
| tr | 1 → 1 | 14 | 6 / 3 / 3 | passes (6 = 2×3); alınmıştır now better | on (stays) |
| es | 2 → 0 | 12 | 6 / 1 / 0 | passes | on |
| it | 0 → 0 | 9 | 5 / 1 / 0 | passes | on |
| de | 1 → 0 | 3 | 3 / 0 / 0 | passes | on |
| ca | 0 → 0 | 7 | 6 / 0 / 0 | passes | on |

Persian's reasons:
- لستر is now the same on both sides (لس), so it no longer counts against the new lookup.
- The new strict wrong is دیدنش: one reader said wrong, the other usable.
- The worse are حواس, راستش and دیدنش:
  - حواس: the source files حس as a verb and an adjective, never a noun, so the part-of-speech guard refuses the bilingual form row (plural of the noun حس). The source's data.
  - راستش: the bilingual dictionary holds راستش as a word of its own, so the stop rule makes no guess at راست. That is by design.

Nothing to turn on. Work files: `~/.cache/parseh-a087-dict3/work/read3/p5.*`, `bil.*`, `fa.prose60.*`,
`drop.*.json`.
