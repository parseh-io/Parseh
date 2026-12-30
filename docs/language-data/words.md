# Word lines of the unspaced languages

Japanese and Chinese are written without spaces. A learner needs to know where each word begins, and how it is read. This file tells Parseh how to turn the output of a word analyzer (a program that cuts text into small pieces) into words with readings. Example: from 三人で住んでいました the learner gets two words and a particle, `三人(さんにん) で 住んでいました(すんでいました)`, not eight fragments.

The result is a **word line**, a string kept with each piece of text (chunk) of a book or a video. Its form is in [languages.md](../languages.md), "Words: the word line". It is a proposal: a person can correct every cut and reading.

## 1. What it is, and who reads it

One JSON file for a language, `lib/lang/<code>.words.json`. `lib/words.py` opens it, in the function `rules`. The functions there that use it:

| function in `lib/words.py` | what it gives | who asks |
|---|---|---|
| `propose`, `line` | the words with their readings | the drafts and the pages that add or edit a text (`lib/draft.py`, `lib/assemble.py`, `lib/fill_words.py`, `serve.py`, `youtube/lib/ytpages.py`), the Words line (`lib/wordgen.py`), the sound line of a gloss (`lib/glosssound.py`), the words of a translation (`lib/glosstranslate.py`) |
| `parsed` | the words with their parts of speech | the cutting into chunks (`_by_words` in `lib/chunker.py`), `lib/analyzer_native.py` |
| `zh_syllables` | the pinyin of Chinese words | `zh_tones` in `lib/wordsound.py`, `composed_head` in `lib/glosssound.py` |

Three places call `rules` themselves: `lib/chunker.py` (`_by_words`) and `lib/lookup.py` (`_cutter_words`), to see which analyzer it is, and `lib/glosssound.py` (`composed_head`), for `head_from_characters`.

**A language without the file**, or a computer without the analyzer: no word line is proposed. The text can still be added, and a person can divide it by hand. The cutting into chunks then reads the characters ([chunk.md](chunk.md)), and the look-up takes the longest word the dictionary has. A language written with spaces needs no such file and is never asked for one.

**A variety** has no file of its own: `rules` reads the language's, under its plain code.

**The chunk's own reading comes first.** Where a chunk already has its kana or pinyin, each word gets its stretch of that, and the readings of this file only help to choose where to cut it.

**When a change takes effect.** The file is kept in memory: restart Parseh. Word lines already saved in books and videos do not change, because a person may have corrected them; `python3 lib/fill_words.py` fills only the chunks that have none. No dictionary has to be built again. The words already compiled for the glosses are compiled again as they are next asked for ([what that costs](README.md#words-compiled-for-the-glosses)).

## 2. The form, field by field

Keys that begin with `_` are notes and are never read.

**In both files:**

| key | what the code does with it |
|---|---|
| `analyzer` | `"sudachipy"` (Japanese) or `"spacy_pkuseg"` (Chinese). It picks the code that reads the rest |
| `reading` | `"hiragana"` or `"pinyin"`. Says what the readings are written in. **No code reads it** |

**Japanese.** SudachiPy gives very short pieces, each with a part of speech; the first keys say which to join.

| key | what the code does with it |
|---|---|
| `split_mode` | how SudachiPy treats compound nouns: `"C"` keeps them whole, `"A"` and `"B"` cut finer |
| `attach_forward` | parts of speech joined to what follows (prefixes: お + 母さん) |
| `attach_back` | parts of speech joined to what precedes (suffixes: 学生 + たち) |
| `inflected` | parts of speech an ending can follow: verb, adjective, auxiliary |
| `tail` | pairs `[part of speech, subtype]` that continue such a word, `*` for anything. This makes 住ん, で, い, まし, た one word |
| `alone` | word → reading, only where the word stands as a word by itself: 私 → わたし |
| `oov_reading` | `false`: a word the analyzer does not know gets no reading, because the one it gives is invented |
| `readings` | whole word → its reading, or `{"reading", "not_after"}`: not after one of these words |
| `prefix_readings` | rows `{"surface", "from", "to", "keep"}`: a word that starts with `surface` and is read `from`… is read `to`…, except the words in `keep` |
| `next_readings` | word → `{"reading", "next", "next_pos"}`: that reading before one of these words or parts of speech |
| `suffix_readings` | a suffix → its reading |
| `counters` | how numbers are said with each counter, below |

A row of `counters` has the full readings with `1` to `10`; `plain`, the counter after any other number (`null`: not said past ten); `100` and `1000`, where the sound changes there too; `compound`, the last digit of a larger number where it differs (二十一人 にじゅういちにん, not ひとり); `special`, whole numbers with their own word (二十歳 はたち); `date`, readings after a month (五月一日 ついたち). For 本, long things:

```json
"本": {"1": "いっぽん", "2": "にほん", "3": "さんぼん", "4": "よんほん", "5": "ごほん",
       "6": "ろっぽん", "7": "ななほん", "8": "はっぽん", "9": "きゅうほん", "10": "じゅっぽん",
       "plain": "ほん", "100": "ひゃっぽん", "1000": "せんぼん"}
```

**Chinese.** spacy-pkuseg cuts the words, and pypinyin reads them.

| key | what the code does with it |
|---|---|
| `model` | pkuseg's word model |
| `tone_change` | the characters whose tone is written as the sentence says it: 一 and 不. What the change is stands in the code (`_changed`), so another character here does nothing |
| `lone` | character → rules for reading it by its neighbours, below |
| `classes` | named groups of words or characters, which a rule calls as `@name` |
| `erhua` | `not`: the words in which a final 儿 is a syllable of its own (女儿 *nǚ'ér*). In all others it is an *-r* (这儿 *zhèr*) |
| `neutral` | word → its pinyin with the unstressed syllable unmarked: 朋友 *péngyou* |
| `head_from_characters` | `true`: a dictionary word with no sound of its own is read character by character. Not for Japanese, where a character's reading depends on the word |

A rule of `lone` has a `sound` (pinyin with a tone number, none for an unstressed syllable) and conditions that must all hold. The first rule that fits wins; if none does, pypinyin's commonest reading stays.

- `prev`, `next`, `not_next`: the word before or after is, or is not, one of these.
- `prev_end`, `next_start`: its last or first character is one of these (`@han`: any Chinese character).
- `first`, `last`: there is no word before, or after. `prev_any`, `next_any`: there is one.
- `inside`: the rule is only for a character inside a longer word that pypinyin does not know; with `word_end`, only for its last character.

Words are compared in simplified characters. The rules of 只, *zhǐ* "only" or *zhī* (counting animals):

```json
"只": [{"sound": "zhi1", "prev_end": "@num"},
       {"sound": "zhi1", "prev_end": "这那每哪"},
       {"sound": "zhi1", "prev": ["了"], "next_any": true}]
```

## 3. How each file was made, and where it stopped

"First commit" is b1f8ceb4 (2026-09-21), into which all earlier history was folded; who wrote the first form of the two files is not recorded.

| file | made | from what | evidence | where it stopped |
|---|---|---|---|---|
| `ja.words.json` | joining rules before the first commit; `alone` in a0.8.3 (36e275f5, 2026-12-10); readings and 60 counters in a0.8.5 (e097b29a, 2026-12-21); counters 度目, 発, 箇所 in a0.8.7 (4b359fb6, d1976ba0, 2026-12-25) | SudachiPy's parts of speech; readings found wrong in evaluations; the counters written for Parseh and each row checked by a reader | below | words the reads turned up, and 63 counters |
| `zh.words.json` | before the first commit; `lone`, `classes`, `erhua`, `neutral` in a0.8.5 (04e6edbc, 2026-12-21); `head_from_characters` in a0.8.7 (b95ba8e4, 2026-12-25) | faults found in 2,000 sentences; the unstressed syllables as the standard dictionaries write them (Xiandai Hanyu Cidian is named in the file) | below | the characters most often misread, and 175 words |

The readers named below were AI models, not native speakers.

**Japanese.** On a small test book, the joined words were the ones the book's editor had chosen in 26 cases of 32. 私 was read as the very formal わたくし in 378 of 2,423 lines of the a0.8.2 evaluation: that is why `alone` exists. For a0.8.5, on 2,000 Tatoeba sentences:

| | before | after |
|---|---:|---:|
| a figure and its counter apart, unread | 67 | 0 |
| a word whose characters are unread | 50 | 9 |
| 日本 read にっぽん | 18 | 0 |
| 明日 read あす | 17 | 0 |

209 lines changed. Of 100 a reader saw, 84 were better and 1 worse; that one was mended. Of 208 numbers, 199 were right; the wrong ones were mended or are now left unread. In a0.8.7, missing counters left 3 of 6 empty sound lines in two test sets (210 chunks).

**Chinese.** For a0.8.5, on 2,000 Tatoeba sentences:

| | before | after |
|---|---:|---:|
| 得 alone read *dé* | 49 | 0 |
| 地 alone read *dì* | 19 | 0 |
| 只 alone read *zhǐ* | 10 | 3 |
| final 儿 read *ér* | 18 | 0 |
| unstressed syllables written so, of about 430 | 64 | 359 (364 with the dictionary) |

A reader found 66 of 100 changed lines better and 4 worse (all mended), 118 of 122 characters standing alone right, and 165 of the 176 words of `neutral` right. Ten more are right in the commoner sense, and one was taken out.

`head_from_characters` is there because 32,705 of the 170,140 words in the Chinese dictionary have no sound.

**Left out on purpose.** Chinese: 行 has no rule (alone it is nearly always *xíng*); 回来, 起来, 父亲 and 母亲 keep full tones, which is debatable. Japanese: a number before a word that is no counter in the table stays unread (一晩中), as a wrong reading is worse than none.

## 4. Making one for a new language

This is for languages written without spaces (Thai, Khmer, Burmese). For one with spaces, stop here.

1. Find an analyzer: a Python package, with a licence that allows it, that cuts text into words. If it also gives readings and parts of speech, so much the better.
2. Set `words` to `true` in the language's row ([registry.md](registry.md)); `lib/newlang.py --words` does it. Write what a word and a reading are in `docs/lang/<code>.md` ([conventions.md](conventions.md)).
3. Make the changes in the code listed under "Not yet a file alone".
4. Write the file with `analyzer` only. Start from `ja.words.json` if the analyzer cuts too fine and gives parts of speech, from `zh.words.json` if it gives whole words.
5. Cut a few hundred sentences, compare them with words a person has cut, and add joining rules until the pieces are words a dictionary has.
6. Then look at the readings, and add a table only for words you have seen read wrongly.

Checks:

- `python3 lib/words.py <code> "<text>"` prints the line. (With `--fetch <code>` it downloads the analyzer's models.)
- The words joined together must give the text again, or the proposal is thrown away. Try figures, Latin letters, spaces and brackets.
- `python3 -m unittest tests.test_words_line_hi_zh_ja tests.test_wordalign tests.test_fillwords tests.test_phrase_cut`, `python3 tests/smart/run.py --journeys glosses-programs`, and `python3 tests/smart/run.py core-whole`. Run them in Parseh's own environment: without the analyzers most of them skip.
- Open a book in the language, edit a chunk, and press **propose** at its words.

## 5. Enlarging one language's file

**Finding what is missing.** Write the lines of a few thousand new sentences. List the words that have characters but no reading, and count, for each character or word with several readings, how often each came out. What is always read one way, though it has two readings, is suspect.

**Adding.** A Japanese counter: a row with all ten readings and `plain`; check 1, 3, 6, 8 and 10, where the sounds change, and 14, 20 and 30. A Chinese character: a rule on its neighbours, never on one sentence. A word: `readings` or `neutral`.

**Before it ships.** Write the lines before and after on sentences you did not look at while making the rule. Give the changed ones to a reader who does not know which is new. Better must be at least twice worse, and wrong readings must not rise. If a rule cannot decide, leave the word unread. Each group of rules has a switch in `lib/words.py` (`RULE_JA_READINGS`, `RULE_JA_NUMBERS`, `RULE_JA_KATAKANA`, `RULE_ZH_LONE`, `RULE_ZH_ERHUA`, `RULE_ZH_NEUTRAL`), so you can write both versions. Add the case to `tests/test_words_line_hi_zh_ja.py`.

### What is left, language by language

- **Japanese:** the number stays unread in 一晩中, 一日中 and 一等賞, because the analyzer cuts it off. 後 is read *ご* in places where it is *あと*. 行った from 行う "carry out" is read as "went" unless を stands before it. Mend: whole-word readings for the first, a rule on the neighbours for the others.
- **Chinese:** 种, 几, 干 and others with several readings still get the first one in the dictionary when it is shown for a word of a gloss, not the one the sentence needs. Mend: rules in `lone`, and the same reading used there. 得 is wrong in 得不出 and in 使…得…: no simple rule was found. 便宜货 is right only with the dictionary installed; a row in `neutral` would do.
- **Both:** no native speaker has read the lines.

## Not yet a file alone

A new language needs code. The program knows two analyzers, and takes every one that is not SudachiPy for the Chinese one.

| file | where | what must change |
|---|---|---|
| `lib/words.py` | `propose` (lines 952 and 961), `parsed` (986) | the choice between `_japanese` and `_chinese`: a third way to cut |
| `lib/words.py` | `tagger_available` (381–384), `fetch_models` (1030) | whether the analyzer names parts of speech; its models |
| `lib/segmenter.py` | `BACKENDS` (line 23), `MODELS` (38), `why_not` (106) | the packages and models it needs, and the sentence a person reads when they are missing |
| `lib/runtime.py` | the packages (lines 73–76), the fetching of models (442) | the packages to install; also `environment.yml` |
| `lib/lookup.py` | `_cutter_words` (line 1701) | how the words are taken from the analyzer |
| `lib/chunker.py` | `_by_words` (line 1258) | where a sentence may be cut, by the analyzer's parts of speech |
| `lib/wordgen.py` | from line 2297, and from 2754 | the Words line: a language with a `reading_label` in its row is handled as Japanese, any other as Chinese |

Some Chinese and Japanese data is also in the code and not in the files: the words that take a joined 儿 (`_ZH_ERHUA_JOIN`, line 420), the tone changes (`_changed`, line 672), and the plain Japanese numbers (`_JA_SAY` and its neighbours, lines 153–157, and `_ja_pieces`).

The smallest change that would make the file enough: one table in `lib/words.py` from an analyzer's name to a function that returns, for a text, each word with its reading and its pieces, and all the places above asking that table. Then only an analyzer Parseh does not know would need code.

## 6. Which languages have it

The two languages Parseh knows that are written without spaces. The others have their words in the text already, so the file would have nothing to do.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | — |
| Arabic | `ar` | — |
| Italian | `it` | — |
| Japanese | `ja` | `lib/lang/ja.words.json` |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | — |
| English | `en` | — |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | `lib/lang/zh.words.json` |
| Catalan | `ca` | — |

Without one: `fa`, `ar`, `it`, `fr`, `de`, `tr`, `en`, `hi`, `es`, `ca`.
<!-- languages:end -->
