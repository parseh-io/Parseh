# Printed books

A book of Parseh can be read on the screen or printed. In print each passage comes twice or more: first the whole sentence, then the same sentence in small chunks
with their sound, words and meaning, then, in some languages, once more without help. This file tells the typesetting program (LuaLaTeX) what that takes in one
language: the font, the direction, which of those passes exist, and the page "How to read this" at the front. A Persian book is set from right
to left and ends with the text in a calligraphic hand; an Italian one has two passes and no font of its own.

## 1. What it is, and who reads it

`lib/frank-preamble.tex` is the part of the layout that all languages share. It takes in `lib/lang/<code>.tex` by the book's language, and does by its switches
what differs. `lib/frank-frontmatter.tex` prints the "How to read this" page.

`lib/newlang.py` writes the file for a new language from `lib/lang/_template.tex` (`render_tex`), and checks every one of them:
`tex_vb_labels` and `tex_switches` read the two labels of a verb and the passes back from the file, and `check` compares them with the language's [row](registry.md).

Other readers:

- `lib/langprompts.py` writes a prompt with which a chatbot can write the "How to read this" page, and puts the answer into the file;
- `lib/langfeatures.py` says on the Languages page of Settings whether the file is there and whether it still has a `TODO`;
- `lib/configbackup.py` and `lib/syncunits.py` carry the file of a language a person added to a backup and to their other computers;
- `build.sh` watches all these files.

**Without the file** a book in the language cannot be printed: the build stops. The same book on the screen, the videos and the studio do not need it.

**A variety** has no file. A book in Egyptian Arabic is set with `ar.tex`.

**When a change is seen**: at the next build. `build.sh` builds every book again when any of these files has changed, whichever language it is
of. The screen version is not made from them.

## 2. The form, field by field

It is a LaTeX file of definitions. The shipped ones have 94 to 299 lines, most of them notes. The names below are fixed; the shared part looks for them.

| name | what it says |
|---|---|
| `\FrankLangName` | the name of the language in the LaTeX package babel |
| `\FrankRTLtrue` or `\FrankRTLfalse` | the text goes from right to left, or not |
| `\FrankHasBaretrue` / `false` | there is a pass without help: the vowel marks or the reading taken off |
| `\FrankHasAlttrue` / `false` | there is a pass in another typeface; `\FrankAltFont` then selects it |
| `\FrankHasReadingtrue` / `false` | there is a reading over the words (kana, pinyin) |
| `\FrankHasVerttrue` / `false` | the last pass is set in vertical columns |
| `\FrankHasAloudtrue` / `false` | there is a pass of the reading alone. Left out of the older files, which means no |
| `\babelprovide[…]{…}` | babel's settings: hyphenation, spacing before punctuation, digits |
| `\FrankPickFont{…}{code}{…}{…}`, `\babelfont` | the font, and what to use when it is not installed. Only for a script the main font has not |
| `\FrankVbPres`, `\FrankVbPast` | the labels before the second and third form of a verb. The same two words as `vb_labels` in the row |
| `frank_strip(s)`, `frank_latin(s)` | two small Lua functions: take the marks off, and turn the language's digits into 0–9. Both must exist, even if they return their text unchanged |
| `\FrankHowTo` | the page "How to read this", in English |

A few are written only where they are needed:

| name | what it says |
|---|---|
| `\FrankChunkSep` | what stands between two chunks when the sentence is put together again. A space if it is left out; nothing in Japanese and Chinese |
| `\jruby`, `\FrankRuby` | how the reading is set over the characters |
| `\FrankAloudText` | how the pass of the reading alone is set |
| `\FrankVertPass` | how the vertical pass is set |

From `it.tex` (its notes left out):

```tex
\newcommand{\FrankLangName}{italian}
\FrankRTLfalse
\FrankHasBarefalse
\FrankHasAltfalse
\babelprovide[import=it]{italian}
\newcommand{\FrankVbPres}{pres.}
\newcommand{\FrankVbPast}{p.p.}
\directlua{
  function frank_strip(s) return s end
  function frank_latin(s) return s end
}
```

Inside the braces of `\directlua` do not write `#`, `%` or a backslash: LaTeX reads them before Lua does.

`_template.tex` has the same definitions with names in double braces (`{{BABEL}}`, `{{FONT_BLOCK}}`, `{{VB_PRES}}`), which `lib/newlang.py` fills from the row. What it cannot know
it marks with `TODO`. It is not read when a book is built.

## 3. How each file was made, and where it stopped

All were in the repository's first commit (b1f8ceb4, 2026-09-21), but Catalan's. What was done before that day is known only from the
files' own notes. On 2026-09-22 (959e25fe) they were only cleaned. No file has a `TODO` left. Who judged the printed pages, and how many: not recorded.

| file | made | model | what is its own | where it stopped |
|---|---|---|---|---|
| `fa.tex` | by 2026-09-21 | the first; the others follow it | right to left, vowel marks taken off, its own digits, a last pass in the nastaliq hand | in use |
| `ar.tex` | by 2026-09-21 | copied from Persian, one pass fewer | right to left, vowel marks taken off, its own digits | in use |
| `it.tex` | by 2026-09-21 | the model of the Latin script | nothing: two passes, the main font | in use |
| `ja.tex` | by 2026-09-21 | the model for a text with a reading | kana over the words, a pass of kana alone, another typeface, vertical columns | in use |
| `fr.tex` | by 2026-09-21 | as Italian | the thin space before ? ! : ; | in use |
| `de.tex` | by 2026-09-21 | as Italian | hyphenation by the present spelling | in use |
| `tr.tex` | by 2026-09-21 | as Italian | labels of its verbs | in use |
| `en.tex` | by 2026-09-21 | as Italian | a pronunciation line for every chunk; a font check for its letters | in use |
| `hi.tex` | by 2026-09-21 | written by `lib/newlang.py`, then finished by hand | a Devanagari font, its own digits | hyphenation undecided, see part 5 |
| `es.tex` | by 2026-09-21 | as Italian | labels of its verbs | in use |
| `zh.tex` | by 2026-09-21 | as Japanese | pinyin over the characters, a pass of pinyin alone, vertical columns | no second font if the first is missing |
| `ca.tex` | 2026-11-03, a0.6.1 (1129e666) | written by `lib/newlang.py`, then finished | labels of its verbs | in use |
| `_template.tex` | by 2026-09-21 | | the pattern `lib/newlang.py` fills | four `TODO` lines, on purpose |

Some choices were measured, and the files' notes say how:

- **French**: babel puts the space before a question mark whether the text has one or not. `Oui?` and `Oui ?` were 23.2 and 26.0 points wide without that
  setting, and both 24.6 with it.
- **German**: the words' break points were printed for the two spelling rules, and the present one was chosen (*Zu-cker*).
- **English**: taking in babel's English settings does not move the break points.
- **Japanese**: vertical columns of a fixed height made the test book 22 pages long, so they are now balanced over half a page's height.
- **Chinese**: the font must be asked for with the language name "Chinese Simplified". With "Chinese" the build stopped.

## 4. Making one for a new language

1. Run `python3 lib/newlang.py <code> --name <Name> --native <its own name>`, with `--script`, `--chars`, `--font` and `--web-font` for a script that is not Latin. It writes the row, this file and the
   [conventions](conventions.md) together. `--dry-run` shows what it would write. The Languages page in Settings does the same.
2. Decide the passes. They must be the same in the row and here.
3. For a Latin script there is nothing more to do than the hyphenation: put its name under `tex` → `hyphen` in the row, and see that the TeX installation has its patterns.
4. For another script, give the font and two or more to fall back on.
5. For a language from right to left, compare with `fa.tex` or `ar.tex`: marks to take off, digits.
6. For a text with a reading over the words, copy the blocks the template points to from `ja.tex` or `zh.tex`. They are not written for you.
7. Write `\FrankHowTo`: what each pass is for, how the sound is written, what the three forms of a verb are. `python3 lib/langprompts.py <code> howto` prints a prompt for a chatbot, and with
   `--answer FILE` checks what came back and puts it in. The Languages page has the same.
8. If the verbs' labels are not *pres.* and *past*, write them here and in the row.

It works when:

```
python3 lib/newlang.py --check
python3 -m unittest tests.test_languages_easier
python3 tests/smart/run.py core-whole-registry print-words languages-store
python3 tests/smart/print words
python3 tests/smart/run.py --journeys glosses-programs
```

pass, and `build.sh` makes a PDF of one short book. Look at the PDF: the direction, a line broken inside a word, the marks over the letters,
a verb with its two labels, the front page.

## 5. Enlarging one language's file

There is nothing to enlarge as in a list of words. The file changes when a printed page is wrong.

**Find it.** Read a printed chapter, not only the first page. Look for empty boxes where a letter should be, words broken at a wrong place, lines too
long, a reading that touches the line above.

**Change it.** If the fault would be there in every language, it is in `lib/frank-preamble.tex`. If it is of this language, it is here. A font, a digit
or a label is changed in the row *and* here; `python3 lib/newlang.py --check` finds the labels and the passes that do not agree.

**Check it.** Build the same chapter before and after, and compare the pages, not the source. The count of pages must not jump. Then run the tests of part 4.
A change in the layout needs no blind readers; a new "How to read this" page is best read by somebody who does not know the program.

### What is left, language by language

- **Hindi**: the row says no hyphenation, but babel's Hindi settings ask for it. So a Hindi book is hyphenated on a computer whose TeX has the patterns and not on another. One
  of the two should be chosen.
- **Chinese**: the row names no font to fall back on.
- **English**: ten of the sixteen letters of its pronunciation line need the font DejaVu Serif, and the installer does not look for it.
- **Any language with a font of its own**: `--check` does not try the font's language name nor whether the hyphenation patterns are installed.
- **Persian, Arabic, Italian, Japanese, French, German, Turkish, Spanish, Catalan**: nothing is recorded as open.

## 6. Which languages have it

Every language must have one: it is the only file, after the row, without which something does not work at all. `lib/newlang.py` writes it with the row, so a
language is never without it unless it was added by hand.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.tex` |
| Arabic | `ar` | `lib/lang/ar.tex` |
| Italian | `it` | `lib/lang/it.tex` |
| Japanese | `ja` | `lib/lang/ja.tex` |
| French | `fr` | `lib/lang/fr.tex` |
| German | `de` | `lib/lang/de.tex` |
| Turkish | `tr` | `lib/lang/tr.tex` |
| English | `en` | `lib/lang/en.tex` |
| Hindi | `hi` | `lib/lang/hi.tex` |
| Spanish | `es` | `lib/lang/es.tex` |
| Chinese | `zh` | `lib/lang/zh.tex` |
| Catalan | `ca` | `lib/lang/ca.tex` |

Without one: none.
<!-- languages:end -->
