# Traditional and simplified characters

Chinese is written in two scripts: simplified in mainland China and Singapore, traditional in Taiwan and Hong Kong. The word for "sleep" is 睡觉 in one and 睡覺 in the other. These two tables pair the characters. With them, a learner who reads the traditional 我能在這裡睡覺嗎 gets the right words and the pinyin *shuìjiào*, and a word the dictionary holds only in the other script is found. The text on the page stays as it was written.

## 1. What it is, and who reads it

Two tables with two different jobs, and the licence of each beside it.

| file | its job | who reads it |
|---|---|---|
| `lib/lang/zh.simplified.json` | **one answer**: a traditional character → its simplified one | `_zh_ts` in `lib/words.py`; `_twin` in `lib/glossgrammar.py` |
| `lib/lang/zh.unihan.json` | **every possibility**, in both directions | `_unihan_table` in `lib/letters.py` |

The first is used through `zh_twin` in `lib/words.py`, which gives a text in simplified characters, one for one, so every position stays the same. It serves:

- the cutting into words and the pinyin (`_chinese_words`, `zh_syllables` in the same module; [words.md](words.md));
- the order of the look-up's results: a word is ranked by how common its simplified form is (`_zh_twin_of` in `lib/lookup.py`);
- the grammar tables, which are written in simplified characters and must also match a traditional text (`_twin` in `lib/glossgrammar.py`, with its own copy of the reading code);
- the tool that counted words for the written entries (`tools/written/clean.py`), which is no part of the running program.

The second gives **spellings to try**. `variants` in `lib/letters.py` offers a word in the other script, and the dictionary decides which spelling exists. It is asked by the new lookup (`lib/resolve.py`), the Dictionary door (`lib/dictdoor.py`) and the phrases of a gloss (`lib/glossunits.py`). Two parts of `lib/letters.py` use the table: `_unihan`, and `_bilingual_pairs`, which checks the pairs the Chinese dictionary itself lists. That Chinese asks for them is written in `lib/letters.json` ([letters.md](letters.md)).

**A language without the files** loses nothing: they are Chinese's. If they were missing for Chinese, a traditional text would be cut and read as it stands, with more mistakes (part 3); without `zh.unihan.json` `variants` would fail with an error for Chinese, since `_unihan_table` does not expect the file to be absent.

**When a change takes effect.** At the next start: both tables are kept in memory. No dictionary has to be built again. Word lines already saved in books and videos do not change. The words already compiled for the glosses are compiled again as they are next asked for ([what that costs](README.md#words-compiled-for-the-glosses)).

## 2. The form, field by field

`zh.simplified.json`:

| key | what it is |
|---|---|
| `chars` | traditional character → simplified, 3,222 of them. A character that does not change is not listed |
| `_comment`, `_source`, `_licence` | notes, read by no code. `_source` holds the exact version and checksum of the original; a test checks that they are there |

`zh.unihan.json`:

| key | what it is |
|---|---|
| `simplified` | character → the list of its simplified forms, 6,874 characters |
| `traditional` | character → the list of its traditional forms, 6,827 characters |
| `unicode_version`, `date` | those of the original file. No code reads them; a test does |
| `_comment` | a note, read by no code |

A character is in its own list where Unicode puts it there. That matters: 后 "queen" is a traditional character of its own, and also the simplified form of 後 "after".

```json
"traditional": {"后": ["后", "後"], "发": ["發", "髮"], "干": ["乾", "干", "幹"]}
"simplified":  {"髮": ["发"], "乾": ["乾", "干"]}
```

When a character has several forms, or its simplified form stands for several, the spelling is marked "one of several" and the look-up treats it as a guess. When the dictionary pairs two characters that Unicode does not pair (球 and 毬), it is marked "unconfirmed".

**Characters whose pair reads differently.** 髮 "hair" is *fà*, but its simplified 发 is mostly *fā*. The code compares the two readings: if they differ, the character is read as written, unless the whole word is one pypinyin knows in simplified characters.

## 3. How each file was made, and where it stopped

| file | made | from what | evidence | where it stopped |
|---|---|---|---|---|
| `zh.simplified.json` | a0.8.5 (04e6edbc, 2026-12-21) | OpenCC, release ver.1.4.2, `TSCharacters.txt`, pinned by commit and checksum; the first candidate of each row, as JSON | below | the whole table, except rows that change nothing |
| `zh.simplified.OPENCC-LICENSE.txt` | the same | the licence of OpenCC, Apache 2.0 | – | complete |
| `zh.unihan.json` | a0.8.7 (9be90302 and d6ab3c0f, 2026-12-25) | Unicode's Unihan database, version 18.0.0 (2026-07-31), `Unihan_Variants.txt`; made by `lib/unihantable.py` | below | two fields only, `kSimplifiedVariant` and `kTraditionalVariant` |
| `zh.unihan.UNICODE-LICENSE.txt` | the same | the Unicode License v3 | – | complete |

The script that turned OpenCC's file into JSON is not in the repository. What it did is simple: keep the first candidate of each row, and leave out a row whose first candidate is the character itself.

**`zh.simplified.json`, measured** on 2,000 Tatoeba sentences, of which 892 are traditional: 359 were read like the same sentence in simplified characters before, 862 after (with the Chinese dictionary installed, and with the other rules of that day, [words.md](words.md)). One AI reader found four faults in 100 changed lines. One came from this table: 那隻好 was cut as 那 and 只好 "had to". So for the cutting 隻 is now taken as 个, and 乾 髒 髮 stay as they are.

**`zh.unihan.json`, measured** on 2,000 Chinese words from running text, looked up in the Chinese dictionary written in Chinese, without the analyzer: found 67.5 → 69.0 % of the different words, 84.7 → 86.1 % of the running text. An AI reader judged 60 of the words found through another script: 3 were wrong, all from pairs in the dictionary that Unicode does not make. Since then those are marked as guesses, and among the 54 still given as certain none was wrong.

**Why two tables.** Cutting and reading need one answer for each character, and OpenCC chooses it. Looking up needs all the possibilities. They differ: 169 characters of the first have no simplified form in the second, and for 39 more the second does not list the first one's choice.

## 4. Making one for a new language

You need this only for a language that is written in two sets of characters that pair one to one: Cantonese, or old and new Japanese characters. For a language with two alphabets (Serbian) the variants of [letters.md](letters.md) are the place. For any other, stop here.

To renew the tables for Chinese:

1. **Unicode's.** Download `Unihan.zip` from https://www.unicode.org/Public/UCD/latest/ucd/, take out `Unihan_Variants.txt`, and run `python3 lib/unihantable.py <path to Unihan_Variants.txt>`. It writes the table with the new version and date, and prints how many characters it has. If the licence text has changed, replace the file beside it. Change the version in `lib/notices.py` and in `html-guide/markdown/reference/licences.md`.
2. **OpenCC's.** Take `TSCharacters.txt`, in the dictionary folder of its data, from a release, never from the moving branch. Keep the first candidate of each row. Write the release, the commit and the SHA-256 into `_source`, and the same version in `lib/notices.py` and the licences page of the guide.

To make them for another language: a source with a licence that allows it; the same two forms; the licence text beside each; an entry in `lib/notices.py`; and the code changes listed below.

Checks:

- `python3 -m unittest tests.test_letters tests.test_words_line_hi_zh_ja tests.test_resolve`, `python3 tests/smart/run.py --journeys glosses-programs`
- `python3 lib/words.py zh "我的朋友在這兒等了一會兒。"` in Parseh's own environment. The words come back in traditional characters, with 朋友 *péngyou* and 這兒 *zhèr*.
- Open the Dictionary, choose Chinese, and type a word in each script: 睡覺, then 睡觉.

## 5. Enlarging one language's file

Do not add characters to these files by hand: they are copies of published tables, and the next renewal would undo it. A missing pair belongs in the source. What Parseh decides for itself is in the code: the characters the cutting treats apart are `_ZH_CUT_KEEP` and `_ZH_CUT_AS` in `lib/words.py`.

**Finding what is missing.** Take traditional sentences, turn them into simplified ones by another program, write the word line of both, and look at the lines that differ. For the look-up, collect the words no dictionary finds, and see which have a character that neither table holds.

**Before a change ships.** Write the lines of a few thousand sentences before and after (`RULE_ZH_TWIN` in `lib/words.py` turns the first table off) and give the changed ones to a reader who does not know which is new. Better must be at least twice worse, and wrong must not rise. For the look-up, read a sample of the words that now find an entry: a wrong entry is worse than none.

### What is left, language by language

- **Chinese:** the dictionary's own form lists pair some characters that are different words (既 with 旡). They are marked as guesses, but in a language set to the new lookup such a guess can answer although another dictionary holds the word as written. A change that asks all dictionaries for the word as written first is prepared and not measured.
- **Chinese:** in a gloss, the vocabulary line does not show the traditional form beside the simplified one.
- **Chinese:** the usage of Taiwan and of Hong Kong is not told apart. The tables pair characters, not words, so a word that is different there (*software*, 软件 and 軟體) is not paired. OpenCC has tables of phrases that would be the place to start.

## Not yet a file alone

The names of the files, and the language, are written in the code. For another language these places must change:

| file | where | what is fixed |
|---|---|---|
| `lib/words.py` | `_zh_ts` (line 426) | the name `zh.simplified.json`; `zh_twin` (432) takes no language |
| `lib/words.py` | `_ZH_CUT_KEEP`, `_ZH_CUT_AS` (456–457) | the exceptions, which are data |
| `lib/glossgrammar.py` | `_twin` (line 630), and the condition at line 782 | the same name again, and `zh` |
| `lib/lookup.py` | `_zh_twin_of` (line 1023) | only `zh` is ranked by its twin |
| `lib/letters.py` | `_unihan_table` (line 130) | the name `zh.unihan.json`, whatever language asks for the provider `unihan` |
| `lib/unihantable.py` | `OUT` (line 19) | the file it writes |

The smallest change: `zh_twin(code, text)` and `_unihan_table(code)`, which open `lib/lang/<code>.simplified.json` and `lib/lang/<code>.unihan.json` and answer "no twin" when there is none; `_twin` in `lib/glossgrammar.py` calling the first instead of reading the file again; and the exceptions moved into the table under a key of their own.

## 6. Which languages have it

Chinese only. No other language of Parseh is written in two sets of characters. Japanese has old forms of some characters, but modern texts do not use them, and nothing was made for them.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | — |
| Arabic | `ar` | — |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | — |
| German | `de` | — |
| Turkish | `tr` | — |
| English | `en` | — |
| Hindi | `hi` | — |
| Spanish | `es` | — |
| Chinese | `zh` | `lib/lang/zh.simplified.OPENCC-LICENSE.txt`; `lib/lang/zh.simplified.json`; `lib/lang/zh.unihan.UNICODE-LICENSE.txt`; `lib/lang/zh.unihan.json` |
| Catalan | `ca` | — |

Without one: `fa`, `ar`, `it`, `ja`, `fr`, `de`, `tr`, `en`, `hi`, `es`, `ca`.
<!-- languages:end -->
