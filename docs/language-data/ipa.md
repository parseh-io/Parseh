# Pronunciation rules

A dictionary writes how a word is said in its own way: in the international phonetic alphabet (IPA), or in a romanisation (the word in Latin letters) of its own choosing. This file tells Parseh which of a word's several pronunciations to take, and how to write it in the letters the language's conventions ask for. Example: Wiktionary romanises the Persian کتاب as `kitāb`, which is how it was said centuries ago. With `fa.ipa.json` the learner reads `ketāb`, as in Tehran today.

It does not guess a sound from the spelling. It only rewrites a sound that a dictionary gives.

## 1. What it is, and who reads it

One JSON file for a language, `lib/lang/<code>.ipa.json`. `lib/translit.py` reads it, in the function `ipa_rules`; everything else asks that module:

| function in `lib/translit.py` | what it does with the file | who calls it |
|---|---|---|
| `prefers` | which pronunciations are wanted | `lib/getdict.py`, `_ipa`, while a dictionary is being **built** |
| `from_ipa`, `speaks` | IPA → the language's letters | the look-up (`lib/lookup.py`), the verb entries (`lib/verbs/__init__.py`), the Words packs (`lib/wordpack.py`), the Words line (`lib/wordgen.py`), and the building of dictionary pages that only point to another word |
| `tidy_roman` | the dictionary's own romanisation → the language's letters | the look-up, the packs, the verb recipes of Arabic, Persian and Hindi |
| `form_sound` | which of an inflected form's rows says how that form is said | the look-up |
| `in_variety`, `pausal` | a standard Arabic romanisation → as a dialect says it | the look-up, in a text of a dialect |

`lib/getdict.py` also reads `avoid_mode` from `ipa_rules` itself, and `lib/langfeatures.py` looks whether the file is there.

**The order of the look-up** (`_hit` in `lib/lookup.py`): the form's own sound, else the headword's IPA rewritten, else the dictionary's romanisation tidied.

**A language without the file:** the dictionary keeps the first pronunciation it lists, whatever its region. Its IPA is not turned into letters. The dictionary's romanisation is shown exactly as the dictionary writes it, and where there is none no sound is shown. For a language written in Latin letters that is often all that is wanted.

**Not this file:** the Japanese romanisation of kana ([romaji.md](romaji.md)); Chinese pinyin (`lib/words.py`, [words.md](words.md)); the English sound line, which has its tables in `lib/ensound.py`; Hindi words read by their letters (`hi_letters` in `lib/translit.py`).

**A variety** (`ar.egy.ipa.json`) is read first and the language's file after it. A section both have, such as `roman`, is the language's with the variety's keys laid over it; anything else the variety says replaces the language's.

**When a change takes effect.** The file is kept in memory: restart Parseh. The words already compiled for the glosses are compiled again as they are next asked for ([what that costs](README.md#words-compiled-for-the-glosses)).

- `prefer`, `avoid` and `avoid_mode` choose what is *stored*, so the dictionary must be built again (Settings → Reading help, or `python3 lib/getdict.py <code>`).
- The other keys act at the look-up. A few sounds are written when the dictionary is built (those of pages that only point to another word, for a language with `map` or `respell`): they need the same rebuild.
- A Words pack keeps the sounds it was made with. Nothing marks it as old after such a change: build it again.

## 2. The form, field by field

Every key is optional.

**Which pronunciation, when the dictionary is built:**

| key | what the code does with it |
|---|---|
| `prefer` | the tags of the wanted pronunciation (`["Iran", "Tehrani"]`). The first sound with one of them is taken |
| `avoid` | tags of the unwanted ones. A sound with one is passed over, and a word with no other gets no IPA |
| `avoid_mode` | `"all"`: a sound is avoided only when *every* tag it has is in `avoid`; a "weak form" (*do* as /də/) is taken only when nothing else is left; and /broad/ IPA comes before [narrow]. English only. Without it, one avoided tag is enough |

**IPA → letters:**

| key | what the code does with it |
|---|---|
| `map` | IPA sign → letters; the longest match first. Marks above and below a sign are taken off before the walk, so a key that carries one (`n̪`, `t͡ʃ`) never matches: write the bare signs (`n`, `tʃ`). A sign that is in neither `map` nor `drop` comes out as it is |
| `drop` | signs to leave out: stress, brackets, aspiration |
| `strip_leading` | a letter not written at the start of a word (Persian's glottal stop) |
| `respell` | for a language no table can write: the name of a function in `RESPELL`, `lib/translit.py`. Only `"fr"` exists. It replaces `map`, `drop` and `strip_leading` |

**The dictionary's romanisation → letters: `roman`**, an object:

| in `roman` | what the code does with it |
|---|---|
| `drop_marks` | combining marks taken off first (the accents of stress) |
| `map` | text → text, replaced one after another in the order written, so put a longer key before a shorter one it contains |
| `drop_initial` | a letter taken off the start of every word (Arabic's hamza) |
| `keep_initial` | letters of the script: a word written with one of them keeps its first `drop_initial` letter. In Egyptian ق is said as that very hamza |
| `prefer` | a regular expression. Of an inflected form's rows, the first that matches is taken |
| `after_last` | where a cell gives two readings, the mark after which the wanted one stands |
| `refuse` | a regular expression: when the form's first row is empty, a later row that matches is not taken |

**A dialect of Arabic:**

| key | what the code does with it |
|---|---|
| `from_standard` | in a variety's file. `map`: a letter of the standard romanisation → the dialect's, one character each. `pausal`: `true` turns on the rule below |
| `pausal` | in the language's file, never used for standard Arabic itself: how a word loses its case ending (*kitābun* → *kitāb*). `verb`, `noun`: the parts of speech it touches. `short`, `long`: the vowels it cuts and keeps. `tanwin`: the endings in *-n*. `feminine`: the letter ة, whose *-a* stays. `verb_keep`: an ending that is a pronoun and stays. `contract`: *-iy* and *-uw* → the long vowel |

Keys that begin with `_` are notes and are never read.

Example, `ar.gulf.ipa.json` without its notes: in a Gulf text the standard dictionary's *qalbun* is shown as *galb*.

```json
{
  "from_standard": {
    "pausal": true,
    "map": {"q": "g", "Q": "G"}
  }
}
```

## 3. How each file was made, and where it stopped

"First commit" is b1f8ceb4 (2026-09-21), into which all earlier history was folded: for what is older only the notes in the file speak. Who wrote those files, and in which version, is not recorded.

| file | made | from what | evidence | where it stopped |
|---|---|---|---|---|
| `fa.ipa.json` | before the first commit; `roman.refuse` in a0.8.3 (36e275f5, 2026-12-10); a wider `roman.prefer` in a0.8.7 (3997e830, 2026-12-22) | [the Persian conventions](../lang/fa.md), and the signs Wiktionary's Persian pages use | below | no rule recorded |
| `en.ipa.json` | before the first commit | the tags of Wiktionary's English pages; [the English conventions](../lang/en.md) ask for General American | of 387 common verbs, all forms had a sound for 271 before and for 351 after (the note in `_ipa_tiered`) | no rule recorded |
| `ar.ipa.json` | before the first commit; `pausal` in a0.6.3 (eb6ba60c, 2026-11-22) | the letters in which Wiktionary and [the Arabic conventions](../lang/ar.md) differ | four asserted cases in `tests/smart/fn/core-whole-chunks.py` | four letters and one habit: "in all but" these the two agree |
| `hi.ipa.json` | before the first commit | the letters in which Wiktionary and [the Hindi conventions](../lang/hi.md) differ | not recorded | the nasal vowels and two letters |
| `fr.ipa.json` | before the first commit | [the French conventions](../lang/fr.md), as code: `respell_fr` | 26 of the 27 verb sounds a fixture book has by hand came out the same; the other is another pronunciation in Wiktionary | a sound the conventions have no letter for gives no sound at all |
| `ca.ipa.json` | a0.6.1 (1129e666, 2026-11-03) | [the Catalan conventions](../lang/ca.md) take Central Catalan as reference | before it, 1 of 172 verb entries that stress an *e* or *o* said whether the vowel is open; the figure after it is not recorded | no table on purpose: the conventions write a pronunciation by hand |
| `ar.egy.ipa.json` | a0.6.3 (78f54fcf, `pausal` eb6ba60c, both 2026-11-22) | the descriptions named in its `_sources` | `tests/test_arabic_variety_words.py` | only the consonants every description gives; vowels and stress untouched |
| `ar.lev.ipa.json` | the same | the same; ج stays *j* because 304 of the dialect dictionary's 325 entries with it write *j* | the same | the same |
| `ar.gulf.ipa.json` | the same | the same | the same | ق alone; what changes from town to town (ج as *y*, k as *č*) is left out |
| `ar.mor.ipa.json` | the same | the same; ج stays *j* (142 of 151 entries) | the same | the dropped short vowels (*kataba* → *kteb*) are left out |

**Persian.** Before the file, eight test phrases came out in the old register (`kitāb`, `xwāndan`); after it none did. In a0.8.7, 14,881 of the 115,355 romanised forms in the dictionary carried an old letter (ī ū ē ō), and `prefer` took a modern row only if it had an *ā*. It now takes any row with *ā*, *e* or *o* and no old letter. Together with a rule in `lib/wordsound.py` that rebuilds a form given only in the old way, this changed 69 lines of a Persian–English practice pack's sample and of a test set of 600 chunks: one reader found the new line better in 65, worse in none, the same in 4.

**The dialects.** One sound of each letter was chosen, that of everyday words. In words taken from the written language Egyptian and Levantine say the same letters differently (ق as *q* in *qurʾān*): that goes word by word and is not in the files.

## 4. Making one for a new language

1. **See if it is needed.** Look some words up without the file. If the sounds are in the right accent and in the letters you want, stop: a file that changes nothing is not worth having.
2. **Write the conventions first**: the "Transliteration" part of `docs/lang/<code>.md` ([conventions.md](conventions.md)). The file only carries out what is written there.
3. **Several accents or registers?** Read the tags in Wiktionary's raw data (each `sounds` row has `tags`), and write `prefer` and `avoid`. Start from `ca.ipa.json`, or from `en.ipa.json` if one sound often carries many tags. Build the dictionary again.
4. **Does the dictionary have a romanisation?** If it is nearly yours, write `roman.map` for the letters that differ, as `hi.ipa.json` does. Nothing more is needed.
5. **Is there only IPA, or is the romanisation in the wrong register?** Write `map`, starting from `fa.ipa.json`: list every sign the dictionary's IPA uses, and give each a letter.
6. **Does the spelling need rules, not a table** (silent letters, words joined in speech)? Write a function beside `respell_fr` in `lib/translit.py`, add it to `RESPELL`, and name it in `respell`. This is the one case that needs code.
7. **Inflected forms with several rows?** Look at what comes first in the dictionary's form table, and write `roman.prefer` only if it is the wrong one.

What another type of language needs: a script without vowels (Arabic, Persian) depends on this file most, because the learner cannot read the sound off the page. Chinese and Japanese do not use it: their sound comes from the word analyzer. A language in Latin letters usually needs `prefer` at most.

Checks:

- Write ten or more pairs of IPA and the wanted result, one for each rule, as `tests/smart/fn/core-whole-chunks.py` has for Persian, French and Arabic. Try them with `python3 -c "import sys; sys.path.insert(0, 'lib'); import translit; print(translit.from_ipa('fa', '[xɒːn̪.d̪æn]'))"`, which prints `xāndan`.
- `python3 tests/smart/run.py core-whole`; `python3 tests/smart/run.py --journeys glosses-programs`; for a dialect of Arabic also `tests.test_arabic_variety_words`.
- Open the Dictionary and type a few words, an inflected form among them: the sound beside the headword is in your letters, with no IPA sign and no stress mark left in it.

## 5. Enlarging one language's file

**Finding what is missing.** Take a few hundred headwords with IPA from the built dictionary, rewrite them with `from_ipa`, and list every character in the results that your conventions do not have. Each is a sign missing from `map`. For `roman`, do the same with the romanisations. For the register, count how many romanised forms carry a letter the edition does not use.

**Before it ships.** A new sign in `map` where none was needs only a test. A change that makes a word sound *different* is measured: write the sound line of a few hundred sentences before and after, keep the lines that differ, and have a reader who does not know which is which say which is right. The a0.8.7 change was accepted at 65 better, 0 worse. Then run the checks of part 4, `tests.test_words_line_vowels_a087` for Persian, `tests.test_words_line_hi_zh_ja` for Hindi, and the verb tests (`tests/smart/fn/core-whole-chunks.py`) for a language with a verb recipe.

### What is left, language by language

- **Persian:** مثل is still shown as *misl*, the old reading: the dictionary's page for the preposition has no IPA and only the old romanisation. Mend: a sound for that word from another source.
- **Egyptian and Levantine Arabic:** ق ث ذ ظ in words taken from the written language get the everyday sound. Mend: a list of such words, from a dictionary that marks them.
- **Moroccan Arabic:** a word from the standard dictionary keeps its short vowels. Mend: a rule for where Moroccan drops them, with a source.
- **Gulf Arabic:** ج as *y* and k as *č* are not said. They depend on the town, so a choice would have to come first.
- **Every language:** the file can only be written by hand. An editor with a preview on real words was wanted and is not built.

Nothing is recorded as open for English, French, Hindi and Catalan.

## 6. Which languages have it

Six languages and the four dialects of Arabic. German, Italian, Spanish and Turkish have none by design: their conventions ask for a pronunciation only where the spelling misleads, and a person writes it. Japanese and Chinese take their sound from elsewhere (part 1).

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `lib/lang/fa.ipa.json` |
| Arabic | `ar` | `lib/lang/ar.ipa.json` |
| Arabic, Egyptian Arabic | `ar.egy` | `lib/lang/ar.egy.ipa.json` |
| Arabic, Levantine Arabic | `ar.lev` | `lib/lang/ar.lev.ipa.json` |
| Arabic, Gulf Arabic | `ar.gulf` | `lib/lang/ar.gulf.ipa.json` |
| Arabic, Moroccan Arabic | `ar.mor` | `lib/lang/ar.mor.ipa.json` |
| Italian | `it` | — |
| Japanese | `ja` | — |
| French | `fr` | `lib/lang/fr.ipa.json` |
| German | `de` | — |
| Turkish | `tr` | — |
| English | `en` | `lib/lang/en.ipa.json` |
| Hindi | `hi` | `lib/lang/hi.ipa.json` |
| Spanish | `es` | — |
| Chinese | `zh` | — |
| Catalan | `ca` | `lib/lang/ca.ipa.json` |

Without one: `it`, `ja`, `de`, `tr`, `es`, `zh`.
<!-- languages:end -->
