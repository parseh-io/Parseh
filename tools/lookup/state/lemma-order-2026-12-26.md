# Several lemmas for one written word: the commoner first (2026-12-26)

The UI review: Persian می‌روم listed رُفتن (to sweep) before رفتن (to go) at the Dictionary door. The rule is
`resolve.commoner_first`, on each dictionary's section of the door's search. A page's order only: `resolve.find`,
`owndict.entries`, the panels and the glossing engine are as they were (the panels already gave رفتن first).

## How often (the 2,000 forms a language, seed 2412; each language on its default lookup)

Forms whose first section holds two lemmas or more, and, of the forms one blind reader (Opus 5.5, low) could judge,
how often the first was not the commoner, before and after:

| Language | Two lemmas or more | Judged | Wrong first, before | after |
|---|---|---|---|---|
| fa | 313 (15.7 %) | 54 | 13 | 10 |
| it | 395 (19.8 %) | 57 | 16 | 15 |
| es | 442 (22.1 %) | 56 | 15 | 13 |
| fr | 32 % | 58 | 28 | 16 |
| de | 493 (24.6 %) | 58 | 11 (23 with no frequency list and no corpus) | 9 |
| ca | 382 (19.1 %) | 59 | 21 | 18 |
| tr | 356 (17.8 %) | 55 | 34 | 14 |
| ar | 930 (46.5 %) | 38 | 18 | 14 |
| hi | 57 (2.9 %) | 55 | 15 | off |
| zh, ja | 5.7 %, 23.8 % | 4, 5 | 0 | nothing to move: mostly the pieces of a longer word |

This sample is the one the rule was made on; the fresh reads are below.

## What decides, and what was measured and refused (on that sample, better / worse)

- the frequency list alone: a lemma's other forms, 98 / 52: refused (gioco → giocare, fuera → ser);
- a form's expected frequency from its grammatical slot: too few forms reached, up to 97 s to build: refused;
- the analyzer alone 109 / 43, the bilingual dictionary alone 85 / 32: refused;
- **the two agreeing: 56 / 3**, the three all Persian twins that differ in marks, which neither source can tell:
  there the bilingual dictionary's first romanisation decides, unless two entries bear out the marks shown (کُل).

## The fresh reads (forms whose order moved, not in any earlier sample; two blind readers, Opus 5.5, low)

| | Better | Worse | Split or neither |
|---|---|---|---|
| First read, 287 moves | 237 | 24 | 26 |
| the same with the frequency list's veto (3 times), chosen on them | 217 | 9 | 24 |
| **Second read, the final rule, 170 other moves** | **138** | **15** | **17** |

The second read by language: es 14/1, fr 38/1, de 17/5, ca 6/1, tr 36/2, ar 27/3, fa 0/0 (two split), hi 0/2.
Italian had no moved form left unread (first read, with the veto: 32/0; Persian 16/3 before the guard for کُل).
**Hindi is off** (`"commoner_first": false`): 6 of its 8 moves were wrong, both sources naming the bare stem.

Sections whose order moves on the 2,000 forms: ar 316, tr 181, fr 103, es 69, de 56, it 36, ca 34, fa 31, ja 1,
zh 0. The same entries in every one of the 22,000 answers: none added, none lost.

## Still wrong, not built

- German nouns typed small beside a verb about as common (frage, stimme, dinge: the analyzer reads the verb).
- A word that is a form and a word of its own, both common (blondes, creus, biri / bir).
- Persian twins where every headword carries marks and the bilingual dictionary gives no romanisation (پست).
