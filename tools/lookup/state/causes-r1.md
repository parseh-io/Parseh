# Round one of the owner's order of 2026-12-25 evening: causes, sorted before building

At `a61d5123` (the integration's tip), branch `claude/a087-dict3`. Dictionaries: the own dictionaries rebuilt
with the current builder (`~/.cache/parseh-a087-dict/owndb-mix3`: every declared source, KeNet for Turkish too),
the bilingual as core ships it (`~/.cache/parseh-a087-core/dict`), the analyzer installed (core's `analysis/`).
The door: `owndict.entries(code, form, quoted=True)` under the new lookup, a word typed alone, as the reads
judged it. Work files: `~/.cache/parseh-a087-dict3/work/` (`unans/<code>.r1.json`, `r1/top60.json`,
`<code>.outcomes.json`: every page of the Persian and Catalan dumps with its parse outcome).

Two sets:

- **Development**: every item of the read of seed 1232 (after M6) whose new-lookup door answer is not "right" for
  both readers (fa 13, fr 7, es 8, de 7, it 4, tr 6, ca 9). The reads of seeds 1227 to 1231 were judged against
  older code and were diagnosed and mended by the lane before; they are not re-sorted here.
- **Unanswered**: the 2,000 forms of each language (seed 2412, by frequency) the new lookup answers with nothing,
  the 60 most frequent sorted one by one.

## The unanswered forms of the 2,000 (new lookup, typed alone), before any mend

| lang | forms unanswered | share of occurrences | names / foreign words among the top 60 | the rest of the top 60 |
|---|---|---|---|---|
| fa | 246 | 3.4 % (1,450 of 42,718) | 2 / 0 | 58 |
| tr | 43 | 11.0 % (233,893 of 2,131,731) | 31 / 7 (tom alone: 141,751) | 5 |
| it | 82 | 5.9 % | 25 / 4 (tom, mary: 153,080) | 31 |
| es | 49 | 2.4 % | 21 / 6 | 22 |
| fr | 10 | 0.2 % | 7 / 1 | 2 |
| de | 49 | 0.2 % | 14 / 7 | 28 |
| ca | 117 | 1.3 % | 20 / 7 | 33 |

The record's earlier reach figures (Turkish 89.0 %, Persian about 89.5 %) were on core's folder, which holds no
KeNet and the older Persian build; Turkish's mı, mi, mu are KeNet's. On the rebuilt folder Turkish's unanswered
share is almost all names written in lower case (tom, tom'un, mary'nin ...): no answer is the right answer.

## The causes

Columns: the items each cause holds in the development set (dev) and in the top-60 unanswered sample (unans),
with one example; then the mechanism with its reach, or why it is irreducible (the closed list).

### Mechanisms (to build, largest reach first)

| # | cause | languages, dev / unans items | example | mechanism | where |
|---|---|---|---|---|---|
| M7 | **Persian pages the parser rejects although they hold definitions**: Moin's definitions pasted under another language's heading (عربی, پهلوی, سنسکریت, "زبان دیگر") beside an empty ==فارسی== part; a page with no language heading at all; a broken heading (`===اسم==`); a definition before the first heading; a definition under a "meaning" heading the recipe skips | fa: dev 4 (شد, خیس, مکث, شده) / unans about 28 forms, 380 occurrences, among them شدن, whose 16 verb forms (میشود, شدند, شوند ...) all go unanswered | قرمز: `==سنسکریت== ===صفت=== # سرخ` then `==فارسی==` with its etymology only; نظر: no language heading, `===اسم=== # فکر، اندیشه، رأی` | the parser reads a page's definitions as the language's where its own part has none and the page names a dictionary of the language (Moin, Sokhan, Dehkhoda by name) or has no language heading at all; the recipe's data says which headings and names. A guess about pasted text: built, then the pages it lets in read blind (60, seeded) before it is kept | `lib/wikiparse.py`, `lib/lang/fa.ownwiki.json`; a rebuild of the Persian dictionary |
| M8 | **the safe peel never fires** where a language lists the same rule twice, unsafe then safe: `lookup._routes` keeps the first, `_safe_routes` sees it unsafe. Where the bilingual dictionary holds the form (it does: trovarmi), only safe routes are tried, so none is | it: unans 10 forms (about 600 occurrences); ca, fr: to count | trovarmi (trovare has its entry), sposarmi, avervi, insegnarvi, mettilo, mettetelo, fissarmi | a route is safe where ANY rule giving that form from its parent is safe | `lib/resolve.py` `_safe_routes`, all languages |
| M9 | **an elided word the rules lack**: Italian's elision rules have dell', all', quest' ... but not dov', com', cos', dev', cinquant' | it: unans 5 forms, about 3,330 occurrences | dov'è, com'è, cos'hai, dev'essere | the elided forms as elision rules (a closed class: data) | `lib/lang/it.lookup.json` |
| M10 | **the spoken pass is not a step of the new lookup**: `lib/spoken.py` (the rule-based colloquial→formal normaliser) is reached only from the bilingual look-up; at the door اون lands on آون through the madda fold | fa: dev 1 wrong (اون → آون) / unans about 6 (چطوره, نمیشه, میشه, بشه, مگه, چیکار) | اون: spoken gives آن | the spoken pass's formal word as a step after the variants, its entry placed before one reached only by a fold, marked as the spoken pass marks it | `lib/resolve.py`, data in `lib/lang/fa.lookup.json` `spoken` (exists) |
| M11 | **Spanish has no affix rules at all**: an enclitic pronoun after a verb, with its written accent, is never peeled | es: unans 2 (explicámelo; quedárselo below the top 60) | explicámelo → explicar | the enclitic pronouns (me, te, se, lo, la, le, nos, os, los, las, les and their pairs) with the accent taken off, as Catalan's and Italian's clitic rules | `lib/lang/es.lookup.json` |
| M12 | **the door's order, an uninflected entry as written before a form row's word**: an abbreviation or a letter's name written like a common form | it: dev 1 (ha → "ha" the hectare first, avere second); es: dev 2 (ve → the letter's name first, ir and ver after; sus → the interjection first, su after) | ha | an entry whose part of speech is an abbreviation, a symbol, or (by the source's own gloss, as data) a letter's name goes after every word's, as M1 already does for a letter | `lib/resolve.py` `shown_order`, data per language |
| M13 | **German: a capital is a noun** | de: dev 1 (Tagen → tagen the verb first, Tag after) | Tagen | typed with a capital, the noun's entries first (data: `capital_is_noun`) | `lib/resolve.py` `shown_order`, `lib/lang/de.lookup.json` |
| M14 | **Persian: an imperative or subjunctive whose spelling is also a noun's** | fa: dev 1 (برو → the noun برو only; رفتن absent) | برو | the verb rules' reading of a form that is ALSO written as an entry, added after it (رفتن after برو), labelled; to be read before it is kept | `lib/lang/fa.lookup.json` (rules marked as such), `resolve.find` |
| M15 | small closed classes, counted after the large ones: a straight quote for the apostrophe (Turkish siyaset"i), a hyphenated French imperative clitic (égoutons-le) | tr 1, fr 1 | siyaset"i | data rows | `lib/letters.json`, `lib/lang/fr.lookup.json` |

### Irreducible with what Parseh has (closed list)

| cause | class | languages, dev / unans | example | shown how |
|---|---|---|---|---|
| a name, a foreign word, a number | **a name (no answer is right)** | fr dev 6, es 4, de 3, it 3, tr 2, ca 5 / unans: tr 38, it 29, es 27, fr 8, de 21, ca 27, fa 2 | tom'un, Erdoğan, 2013'de | both readers said "none-rightly" on every dev item of this class |
| Persian pages with translations only (an English list under ترجمه), no Persian definition anywhere on the page | **no entry in any source Parseh has** | fa: unans about 95 forms, 611 occurrences (چیزی, اینکه, چقدر, تقریبا, پسر, جلوی, اندکی); dev 1 (خونش: خون's page is translations only) | چقدر: `==فارسی== ====برگردان‌ها==== ;{{انگلیسی}}: [[what]]` | checked: the Persian Wiktionary dump of 2026-12-01 (all 157,355 articles, every page's outcome in `fa.outcomes.json`); KaamelDict (pronunciations only, no definitions); the bilingual dictionary has these words in ENGLISH and is by design no source of the door for Persian (`docs/dictionary.md`: only English's) |
| Persian pages left out by the Bahari ruling (12-25) | **ruled** (not in the closed list: a decision already taken and read) | fa: dev 1 (آخر → آخُر), and بور / unans 16 forms, 152 occurrences (عاشق, باور, ایده, احترام, شام) | آخر's page carries «زبان بهاری» among its categories | the ruling's own read: of the 1,645 such pages, 27 of 60 ordinary Persian; of those citing Moin or Sokhan 47 of 60; of those the bilingual holds 27 of 31. Re-opening it is the coordinator's or the owner's |
| Persian pages that are a Wikidata lexeme stub (`{{#invoke:Lexeme|…}}`) | **no entry in any source Parseh has** | fa: dev 1 / unans 1 (گربه, 31 occurrences) | گربه | the page's text is only the invoke; Wikidata's Persian lexemes are not on the machine (Arabic's are a declared source; Persian's would be a NEW download) |
| Italian and Spanish lemmas whose record kept form rows but no definition | **the source's own data is wrong**, OR a builder filter: not yet told apart | it: unans 16 forms (casa 10,201, lungo, stanotte, incontrare, sparare, trascorrere); es: unans about 14 (casualidad, rescatar, cantinero, chillar, desconectar, detectar) | rescatar: 50 form rows, no entry | the scale: es 20,328 of the 75,222 lemmas its form rows name have no entry, it 11,992 of 33,815, de 32,380 of 196,605, fr 9,554 of 291,642. The builder's comment names Italian casa's gloss as "casa ( approfondimento) f sing" (shorthand, no definition). Telling kaikki's gap from a builder filter needs the raw extract, NOT on the machine: re-fetching it is the coordinator's call (the same files Parseh's own Settings door fetches) |
| German compounds with no entry of their own | **wording** (the limits: "the last part as a labelled part") | de: dev 2 (Computernutzer, Fortführung) / unans about 14 (lieblingsjahreszeit, schokoladenküchlein, hochzeitsempfang) | Computernutzer → Nutzer | a new label is a page's wording: described, not built |
| the order's choice needs the word's sentence | **needs a sentence** | es: dev 1 (indios: noun or adjective); tr: dev 2 (Adamın: ada or adam; sondan: son noun or adjective); ca: dev 2 (pots: poder verb or noun; dues) | pots | both readings are common; the door has no sentence (no link from a word of a text to the door) |
| a lemma the source lacks or gives as another part of speech | **the source's data** | tr: dev 2 (geliştirecektir → gelişmek: geliştirmek absent; yayınlanan → yayın: yayınlamak absent); fa: dev 1 (تعدادی → تعداد as a verb); ca: dev 2 (tràiler, prosaic: no page in the dump's understood set); fr: dev 1 (qu’ → the qu' page's entries are grammar terms) | yayınlanan | checked in the rebuilt source and KeNet |
| the two readers disagree | **readers disagree** | fa: dev 3 (پدرم → پدِر; شده; سست: right / none-but-an-entry-exists) | پدرم | one reader each way |

## What is NOT done in this sort

- The reads of seeds 1227 to 1231 were not re-run at this commit.
- Lost (`tools/lookup/lost.py`) at `a61d5123` on the rebuilt folder: 0 in all eleven languages, readings and notes 0 (`lost/<code>.r0.json`).
- Arabic, Hindi, Chinese, Japanese: counted only (lost, and their unanswered forms before and after each mend).
