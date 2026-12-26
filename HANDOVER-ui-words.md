# ui-words: the Words door, the UI review of a0.8.7 (2026-12-26)

Read from a deck of my own: the Words lane's 847a4d77, its small fixture pack made by the real builder, in
`~/.cache/parseh-ui-words/`. No real deck was built.

## Forms

- App: phone upright and sideways, tablet upright and sideways, split screen; light and dark; fa-en. Pair page, a word's
  page, study before and after the answer, the tap's cloud, Your words. Cram: its suite's pictures (it-en), those forms.
- Browser: 1280 and 390 light, fa-en and it-en; 1000 light and dark, 1280 dark.
- Existing suites on that tree: words_written 50, words_compound 37, words_cgloss 127 passed.

## Findings

| # | kind | what | became |
|---|---|---|---|
| 1 | WRONG | no page says how many words the written entries brought | fixed 52ae7acd (counts once the Words lane's build writes meta has.written.units) |
| 2 | WRONG | a word only they have was credited to Wiktionary | fixed 52ae7acd |
| 3 | WRONG | their credit: seven lines in a cloud | fixed 52ae7acd: one line there, whole on the word's page |
| 4 | WRONG | a device with no dictionary offered "What the other lookup finds" | fixed 52ae7acd |
| 5 | WRONG | "Licences" 3.89:1 and 17 px; "What the other lookup finds" 28 px in the app | fixed 52ae7acd |
| 6 | WRONG | "Not in the dictionary:" twice for a word they brought | fixed here once that lane was placed (5d1a8578): said once |
| 7 | ROUGH | the note after the mark | fixed 52ae7acd |
| 8 | ROUGH | an example's two languages on one line | fixed 52ae7acd |
| 9 | ROUGH | "shows … only where" read as cut off | fixed 52ae7acd |
| 10 | ROUGH | the whole credit says "the dictionaries on the computer" on a device | fixed by the dictdoor lane (618d187e) |
| 11 | ROUGH | "Right." 4.43:1 in the app, light | fixed 52ae7acd |
| 13 | ROUGH | after the answer, a word nothing knows lost its "Open in the Dictionary" | fixed, offered as before the answer |
| 14 | ROUGH | dark: a near-white frame round the dictionary block on the study page | fixed |
| 12 | ROUGH | "What Parseh chose" repeats the pack's meaning under it | left: J1's design |

Looked like a fault, is a decision: where the deck read the sentence and refused the compound, the word comes first and
the compound under it.

## Chosen without asking

- The credit in one line after an answer (the readers' own line, lib/written.js: "Written by an AI model, checked by a second · Licences"): a
  cloud must fit a phone. The other way: the whole credit everywhere, as it was.
- The count is one number, words and expressions together. The other way: a number for each kind.

## Not driven

- it-en in the app beyond the cram pictures; a real deck.

## Tests

- tests/test_words_written_pages.py (7), tests/app_words_written.mjs (15 checks: findings 4 and 5; red without the
  fixes, at 4).
- tests/words_written.mjs failed about half its runs on "drawn dark": the theme the light pass left on the server won
  over the dark pass's own. Each pass now sets it there too: four runs in a row, 52 checks each.
