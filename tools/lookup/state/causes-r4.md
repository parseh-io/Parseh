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

### M43–M46 (12-26 night), as accepted by the coordinator
- **M43** f606372d: Turkish pointers. Accepted.
- **M44** 294bff1b: the analyzer's first lemma, through a form row. Accepted.
  - Refused: a version that followed every candidate lemma (Arabic وقع → قَعَا, يوشك → آشَى).
- **M45: MEASURED AND REFUSED.** Never try it again blind.
  - The rule tried: an entry with no part of speech passes a rule's part-of-speech check.
  - On all eleven languages (2,000 forms each) it moved only 4 Persian forms:
    - right: متنفریم and متنفرند → متنفر;
    - wrong: نباید (×15) and نبايد → نبا, reached by a verb-ending peel.
  - 2 right against 2 wrong, and the wrong one is a frequent word: it fails the rule.
  - A missing part of speech is not neutral on a verb-ending peel.
  - Not narrowed by a guard: four forms are too few to tune one on.
- **M46** e9559b34: the base of a derived word (Persian -ی, -یت).
  - Measured on the 2,000 Persian forms of tools/lookup/draw.py (seed 2412): 12 of them gain an entry, 12 right by two blind readers.
  - Before the "bilingual knows the base" guard it was 13, with شوروی → شورو wrong.
  - The rule does not read the analyzer, so the same in both states.
  - The row promises only that measure.
- **M47, the joined words read as two** (`resolve.read_as_two`, the coordinator's ruling 3).
  - **Measured and OFF in every language.** No `split` in any lookup.json.
  - **What it does:** where no dictionary answers the form by any step, the form is split in two.
    - A mark the writer left splits first (any length).
    - Else the leftmost-longest first part, each part at least 3 letters, both answered as written or by a form row, the links as data (German s/es/n/en).
  - **The read:** the unanswered sample of the page, seeds 1234 and 4321, 60 forms each, seven languages. 103 forms split.
    - Two blind readers, in full agreement: 6 right, 97 wrong.
    - de 3/15 right (landeerlaubnis, außenteam, ich-ich); fa 3/30 (سوءتفاهم, بسیارخوب, همونجور); it 0/4, es 0/11, fr 0/28, tr 0/6, ca 0/9.
    - The wrong ones are almost all names cut into words (christie = chris + tie, آریزونا = آری + زونا, skywalker = sky + walker).
  - Nowhere near under 1 in 20. A guard on part length or part of speech does not separate names from compounds in these lists.
  - What would: knowing that the form is a name. No dictionary on the machine says so for an unknown form; a gazetteer or name list would be a new source, the owner's decision.

### The Persian round (the coordinator's ruling of 12-26 night), before the final tip
- **(a) M49** c5d30ae3, the stop rule per dictionary. IN.
  - Where the bilingual holds the form as a word, a dictionary without it is still peeled: the safe routes first, then the others, each only onto a base whose bilingual senses share a word with the form's (M28's property). Never M46's base.
  - Unguarded it failed: ایده آید, شام شا, نسبت نسب, راحتی راح, شوروی شورو, ذلك ذَلَّ, portami porta.
  - Guarded: Persian gains تعطیلات, متشکرم, ورقه, right by both readers. Arabic لو → و is wrong; لكي gains ل (right).
  - The page per dictionary: fa 40 → 37 with the analyzer, 39 → 35 without.
  - Turkish without the analyzer: 23 → 22. The bilingual has no senses of senin or benim to compare, so the guard refuses; Turkish stays "with analyzer".
- **(b) MEASURED AND LEFT OUT:** the copula endings an adjective takes, as data (-اند -ایم -اید -یم -ید -ند, pos adj).
  - Placed before the clitics: 3 right (مهربانند, برابراند, نگرانیم) against 6 worse: نمیداند → نمید, ندارید → ندار, نشاید → نشأ, برآیند → برا; گوهرند and پستاندارند lose their noun.
  - Placed at the end: 2 right against 3 worse (گوهرند, پستاندارند, نشاید); the page per dictionary 37 → 39.
  - The cause: lookup._routes keeps the first rule that makes a stem, so a rule for the same ending shadows the noun's. That is the engine's code (lib/lookup.py), not this lane's.
  - What would reopen it: _routes keeping every rule that makes a stem, its pos lists joined. Engine code: core's decision, with the 180 sentences.
- **M49 as data** (the coordinator's ruling of 12-26 night): the rules' "peel_per_dictionary".
  - ON for Persian (3 right) and Turkish: without the analyzer sizin → siz, right; nothing moved with it.
  - OFF for Arabic: لو → و wrong, so its strict wrong rose.
  - OFF for it, es, fr, de, ca, hi, zh, ja, where it moved nothing in the 2,000 forms. The rule: M49 is on only where it was measured to help.
  - At this tip the ten other languages are byte-identical to c5d30ae3 (doorsig); Arabic is as before M49.
- **(b), the adjective copula as data: CLOSED for a0.8.7.** Persian's next: the engine's route list (lib/lookup.py _routes) keeping every rule that makes a stem, its pos lists joined. That is core's code, with the 180 sentences' proof.

## M50, a lone pronoun keeps its adjective (the last read, seed 1235)
- Cause: the four-way read at 7935d3e2 failed es (3 better / 3 worse) and ca (3/2) on the door's path.
  - Each loss was the same entries reordered: a word typed alone that the analyzer reads as a pronoun put the pronoun entry before the same word's adjective (the determiner, as es/ca/it Wiktionary write it).
  - Over the five reads, that move was 5 worse (aquest ×3, muchas, tutto) against 3 better.
- Mend: the rules' "lone_pronoun_keeps_adjective". In shown_order and in analyzer_chooses under alone(), the adjective (or det) entry keeps its place beside the pronoun's.
  - Only where the word has a pronoun entry of its own (never fr prunes).
  - Door-only: the engine never sets alone() nor asks quoted=True.
- Measured on the forms whose first entry moves, two blind readers each ("typed alone, which first entry serves a learner better"):

| lang | better | worse | split | verdict |
|---|---|---|---|---|
| ca | 20 | 0 | 1 | ON |
| es | 16 | 4 | 1 | ON |
| fr | 7 | 2 | 0 | ON |
| it | 10 | 7 | 2 | OFF: fails 2× |
| de | 0 | 1 (paar) | 0 | OFF |

  - ar, hi, zh, ja, fa and tr: it moved nothing.
- Arabic's door answers change from run to run (خيمته, بلدتك), in HEAD too and under one hash seed: the analyzer's readings differ between runs. This is for core; the off row's counts wobble by a form or two.
- The noun/adj order of a lone plural (indonesios, ambulants) is the analyzer's guess: 7 better / 5 worse over five reads. No clear cause; left as is.

## M53, the French particle after a hyphen (the unanswered sample, seed 1236)

**TAKEN OUT (12-26):** core's proof on French text found livre-ci → Livre, the proper-name entry, before the noun livre, where the row said nothing before; soir-là and gens-là were better. It reopens when a peeled stem keeps its own case, so a lower-case stem never takes a capitalised name entry: the lemma pick after a peel, core's code. The measures below stand as measured.
- Cause: French "ce jour-là", "ce mois-ci" written as one token went unanswered (coup-là, jour-là in the sample).
  - These forms are frequent in the corpus: jour-là 5,433, moment-là 4,200, nuit-là, soir-là, gens-là.
- Mend: two safe peel rows in lib/lang/fr.lookup.json, -là and -ci (class "particle"). A word written with the particle as its own entry stays itself, as written (celui-là, jusque-là, là-bas).
- Measured:
  - Of the 46 "-là"/"-ci" forms in the first 30,000 ranks, 34 gain an answer. Two blind readers: 30 right, 2 usable, 2 wrong. The wrongs are viens-là → Viens (a name) and ferme-là → ferme (adj), where both should be the imperative's verb, and both had no answer before.
  - None of the 2,000 forms moves (doorsig).
  - lost.py fr, installed: per headword 0, per dictionary 1 (the same fair one). Bare: 0 and 0.

## The rows on the pooled fresh seeds (the coordinator's stopping rule, 12-26)
The 2,000-form door lists of it, de and es are byte-identical at 0ad2a71d, 7935d3e2 and 04e90a2e.

| row | seeds | better / worse | strict wrong (est → new) | row |
|---|---|---|---|---|
| it | 1235 + 1236 + 1237 | 12 / 6 | 26 → 20 | ON |
| de | 1235 + 1236 + 1237 | 6 / 2 | 21 → 16 | ON |
| es | 1236 + 1237 | 4 / 3 | 8 → 8 | OFF |
| fr | 1236 | 6 / 0 | 15 → 11 | ON |
| ca | 1236 | 3 / 0 | 4 → 3 | ON |

tr ("with analyzer") and fa (OFF) stand on 1235.

The pooled worse forms, by class:
- **A lone word that is truly two things**, ordered by the analyzer's guess without a sentence: es Fui, fui (ser before ir); it secondo (adp before adj), loro ×2, Altri (pron before adj); de Einem (pron before det). Irreducible typed alone; the sentence link answers it.
- **A name that is also a form:** it Andrei (andrei, andare's conditional) and El (Spanish in an Italian text). Only a source saying a form is a name, or the sentence, would reach these.
- **The analyzer's lone lemma choosing an archaic homograph:** de letzten → letzen.
- **The analyzer's lemma put before the word as written:** es eso → ese, though eso is its own pronoun entry. Improvable, but found on the deciding seeds, so not built for a0.8.7. The mend: an entry written as the form, of the part of speech the analyzer reads, comes before another lemma's.

## Persian خندید (part (a), seed 1235)
Not a peel and not invented. fa.wiktionary itself has خندید as a form row of خندسن, a dialect verb of western Fars whose one sense is "خندیدن in western Fars"; fa.wiktionary has no خندیدن entry. The answer is the dictionary's own statement.
