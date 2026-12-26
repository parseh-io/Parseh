# Romanisation of a reading in kana

A Japanese line shows its reading in kana over the characters, and under it the same sound in Latin letters: 今日はいい天気ですね is
*kyō wa ii tenki desu ne*. This file is the table that turns the kana into those letters.

It is for a language whose text already carries a reading in a syllabary. A language whose romanisation comes from the
dictionary's pronunciation uses [pronunciation rules](ipa.md) instead.

## 1. What it is, and who reads it

`lib/translit.py` reads it in `romaji_rules` and walks it in `romaji`, word by word over the line's words and their readings.
`lib/glosssound.py` asks for it when it writes a sound line, and only for a language whose [row](registry.md) says `reading` (it has a
reading) and `require_tr` (its line must have a transliteration). The table is read once, so a change is seen at
the next start.

A language with no file gets an empty transliteration. So does a line where a word written in characters has no reading: no
romanisation rather than one with a hole.

## 2. The form, field by field

| key | what it is |
|---|---|
| `about` | the note: the scheme and its choices. Read by no code |
| `kana` | the table: one or two kana → Latin letters. Two are tried before one. Katakana is read as hiragana first, so only hiragana is listed |
| `geminate` | the sign that doubles the next consonant (っ); before *ch* it writes *t* |
| `moraic_n` | the sign for the lone *n* (ん) |
| `n_apart_before` | the letters before which that *n* is written *n'* |
| `long_mark` | the sign that lengthens the vowel before it (ー) |
| `long` | two vowels written as one long one: `ou` → ō |
| `macron` | each vowel with its long sign, used by `long_mark` |
| `apart` | endings the word line keeps on their word and the romanisation writes apart (です: *ii desu*) |
| `particles` | a word that is only this kana, and is said otherwise: は *wa*, へ *e*, を *o* |
| `words` | whole words said otherwise than they are written: こんにちは *konnichiwa* |
| `marks` | punctuation → its Latin mark |

A verb's own last う after its characters (思う) stays *u* and is not made long. That rule is in the code, not in the file.

From `ja.romaji.json`:

```json
{"kana": {"きゃ": "kya", "しゃ": "sha"}, "geminate": "っ", "long": {"ou": "ō", "oo": "ō", "uu": "ū"},
 "particles": {"は": "wa", "へ": "e", "を": "o"}}
```

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `ja.romaji.json` | 2026-12-25, a0.8.7 (4b359fb6) | modified Hepburn, as Parseh's own Japanese conventions already wrote it ([ja](../lang/ja.md)) | by rule, by an AI model. The evidence is the test's sentences; no reader's measure is recorded | the whole kana table and the exceptions the test's sentences needed: two greetings, three particles, six forms of the copula. No stop rule is recorded |

It was made because the sound line of every Japanese chunk was left empty although the row requires one. It stands behind
`RULE_JA_ROMAJI` in `lib/glosssound.py`, which is on.

## 4. Making one for a new language

1. Check that this is the right kind: the text's words must carry a reading in kana or another syllabary where one sign is one sound.
2. Start from `ja.romaji.json`. Write the whole table in `kana` first, then the signs for doubling, lone consonants and length.
3. Set `reading` and `require_tr` in the language's [row](registry.md). The words themselves come from [word lines](words.md).
4. Save `lib/lang/<code>.romaji.json` and start Parseh again.

It works when `python3 -m unittest tests.test_glosssound` passes with a case of yours beside the Japanese one, and a chunk
glossed by Parseh shows the Latin line under its words.

Two things in the code are about Japanese: katakana is folded into hiragana, and a word with characters is known by the Chinese
character ranges. A syllabary of another script passes through both unchanged.

## 5. Enlarging one language's file

Look for a word whose Latin line does not say how it is pronounced: a greeting, a fixed phrase, a particle glued to its word. Add it to
`words`, `particles` or `apart`, never a rule for one word in `kana`. Add the line to
`tests/test_glosssound.py` and run it. A whole class of changes (another scheme, *ei* as *ē*) changes every line of every text: compare the old
and the new line on text you did not look at before, as [the index](README.md) says.

### What is left, language by language

- **Japanese**: nothing is recorded as open for this table. A wrong *reading* of a character is not its fault but the word
  line's: see [word lines](words.md).

## 6. Which languages have it

Only Japanese is written with a reading in a syllabary. For every other language the dash is right, not a gap: their
transliteration comes from the dictionary, from [pronunciation rules](ipa.md) or from the text itself.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | — |
| Arabic | `ar` | — |
| Italian | `it` | — |
| Japanese | `ja` | `lib/lang/ja.romaji.json` |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | — |
| English | `en` | — |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | — |
| Catalan | `ca` | — |

Without one: `fa`, `ar`, `it`, `fr`, `de`, `tr`, `en`, `hi`, `es`, `zh`, `ca`.
<!-- languages:end -->
