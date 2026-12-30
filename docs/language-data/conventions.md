# Conventions and starter documents

Two texts are written for each language, and both are for people as well as for the program. The **conventions** say how a text in the language is glossed: how the
sound is written, what a vocabulary entry looks like, which words never get one. A chatbot that is asked to gloss an Italian video is given them, so its answer looks like
the rest of Parseh. The **starter** is the document the studio opens when a learner presses *+New*: a tour, in the language, of everything a page can hold.

## 1. What it is, and who reads it

**The conventions**, `docs/lang/<code>.md`:

- `_language_file` in `lib/promptkit.py` opens the file, and `language_text` cuts it to what one prompt needs. Every prompt Parseh hands to a chatbot goes this way:
  a video, a book, a stretch of either, a studio document.
- `instructions_text` in `lib/making.py` puts them in the instructions of a book made in place by an agent, and names the file there.
- `_never_gloss_block` in `lib/glossunits.py` takes the word list of the section "Never gloss". Parseh's own glossing engine gives those words no vocabulary entry.
  So this section is data, not only advice.
- `lib/langprompts.py` makes a prompt with which a chatbot writes the file for a new language, and checks the answer. `lib/langfeatures.py` shows on the
  Languages page of Settings whether it is there. `lib/newlang.py` writes the first version from `docs/lang/_template.md`.

**The starter**, `markdown/exlex/starters/<code>.md`: `new_template` in `markdown/app/server.py` reads it. The pictures and the recording it shows are in
the folder `markdown/exlex/starters/assets/`; `starter_media` in `markdown/app/store.py` serves them, and `adopt_starter_media` copies them into the learner's document at its first save.

**Without them.** With no conventions the prompts for a video or a book say in one line that they are not written yet and ask for a standard, consistent
romanisation; the studio's prompts say nothing; the engine has no list of words to leave alone. `python3 lib/newlang.py --check` calls the file missing. With no starter the studio opens a
short document built from the language's row, and nothing is wrong.

**A variety** has no file of its own. A text in Egyptian Arabic gets the Arabic conventions, with a paragraph in front that says which variety it is and that the conventions
hold where the variety does not differ. The file may speak of its varieties, as `ar.md` does.

**When a change is seen.** In a prompt and in the studio at once: the files are read each time. In the glossing engine, which keeps the list of words, when Parseh is started again. A prompt already copied and a document
already made do not change.

## 2. The form, field by field

### The conventions

A Markdown file with these headings. The names are fixed: the code finds a section by its name. The order is the shipped files' own; only
`## Words` moves (before Transliteration in Japanese, after it in Chinese).

| section | what it says | which prompts take it |
|---|---|---|
| before the first heading | what the file is | all but the studio's |
| `## The text field` | what is copied from the original, and how exactly | video and book; a stretch takes the first paragraph; the studio takes the paragraph on marking words |
| `## Reading` | the reading over the words, or that there is none | all |
| `## Words` | the word line. Only Japanese and Chinese | all but the studio's |
| `## Transliteration` | how a sound is written, and when | all |
| `## Vocabulary` | what an entry is; the three forms of a verb; what goes in brackets | all but the studio's |
| `## Never gloss` | words that get no entry, as a list between two lines of three backquotes | all but the studio's |
| `## Chunking` | where a sentence is cut | a whole video or book only |
| `## Example` | one sentence answered as a chatbot should answer it | all but the studio's |

A section with another name goes to every prompt.

The list under "Never gloss" is words with spaces between them. Only the first list in the section is read, and another section must follow it. From `it.md`:

````
## Never gloss

The articles, the simple prepositions and their contractions, and the
clitic pronouns never get a vocabulary entry:

```
il lo la i gli le l' un uno una un'
di a da in con su per tra fra
...
```
````

A part that belongs to some prompts only stands between marks, `{{?video}}…{{/video}}`:

| mark | kept when |
|---|---|
| `book`, `video`, `studio`, `region`, `new` | the prompt is for that: `region` is a stretch, `new` a whole text |
| `classic`, `ipa` | the learner chose the usual way to write sounds, or the phonetic alphabet |
| `marks`, `nomarks` | the short vowels are asked for, or not (Persian and Arabic) |
| `note` | never. It is a word to whoever keeps the file |

So everything about sounds is written twice, once for `classic` and once for `ipa`. This is needed most in the Example: a model copies the example before it follows
the rule. English and Chinese need only one of the two. [The prompt kit](../prompt-kit.md) has the rest.

`docs/lang/_template.md` is the same file with names in double braces, filled by `lib/newlang.py`, and `TODO` where a person must write.

### The starter

A studio document. It begins with the lines `title`, `subtitle`, `note`, `lang` and `target`. `lang` is the language of the prose, English in all of them; `target` must be the language's code.

```yaml
title: New Italian note
subtitle: a guided tour of everything a note can hold
note: the prose is English, every Italian word is marked
lang: en
target: it
```

What follows shows, once each and with real words: prose, words of the language, colour and sound, lemma headings, a table, footnotes, links, blocks, mathematics, a picture and a recording, and
every type of exercise. A language in a script of its own needs no marks on its words. One in Latin letters marks each: `[pesca]{tl}`.

The pictures and the recording are the same for all languages. Their names begin with `starter-`. They have no text and no direction.

## 3. How each file was made, and where it stopped

Files of the first commit (b1f8ceb4, 2026-09-21) have no earlier history: who wrote them first and from what grammar is not recorded. No reader's measure of a conventions file is recorded either.

### The conventions

Two rounds of work touched every file then there. From 2026-09-29 a video's vocabulary line is written like a book's. On 2026-10-05 each got its worked Example and its part on the phonetic alphabet
where it lacked one, both released in a0.4.4. An AI model did both. Tests hold that every Example is a valid answer in every kind of prompt; whether its language is good is
for a speaker to say.

| file | made | later | read by a speaker, and where it stopped |
|---|---|---|---|
| `fa.md` | by 2026-09-21, from the scheme of the first Persian book and videos | 50e8fc0f and others, to 2026-10-05 | the file has no note asking for a reader |
| `ar.md` | by 2026-09-21, new | d5f75dbf 2026-10-05; the dialects, 2026-11-22 to 2026-12-04 | the Example is not reviewed. Notes at its end keep the measures of the dialects |
| `it.md` | by 2026-09-21, new | 72ee1b8f 2026-10-05 | no note asking for a reader |
| `ja.md` | by 2026-09-21, new | 9f7293d7 2026-10-05; a sentence on readings, e097b29a 2026-12-21 | the Example is not reviewed |
| `fr.md` | by 2026-09-21, new | fc3cce57 2026-10-05 | the Example is not reviewed |
| `de.md` | by 2026-09-21, new | 9ba76ccd, 54ed032d 2026-10-05: prepositions in or out of an entry | the Example is not reviewed |
| `tr.md` | by 2026-09-21, new | 032da4c6 2026-10-05 | the Example is not reviewed |
| `en.md` | by 2026-09-21, new | a86f93d9 2026-10-05 | no note asking for a reader |
| `hi.md` | by 2026-09-21, new | 68b8066f 2026-10-05 | the Example is not reviewed |
| `es.md` | by 2026-09-21, new | b4399efe 2026-10-05 | the Example is not reviewed |
| `zh.md` | by 2026-09-21, new | c1b2d059 2026-10-05; the word line, 04e6edbc 2026-12-21 | the Example is not reviewed |
| `ca.md` | 2026-11-03, a0.6.1 (1129e666) | none | the Example is not reviewed |
| `_template.md` | by 2026-09-21 | the same two rounds, last d9678536 2026-10-05 | 14 lines with a `TODO`, on purpose |

"New" is what `docs/languages.md` §9 says: Persian's was lifted out of older notes, the others written from the template.

### The starters

| file | made | later |
|---|---|---|
| `fa.md`, `ar.md`, `it.md`, `ja.md`, `fr.md`, `de.md`, `tr.md`, `en.md`, `hi.md`, `es.md`, `zh.md` | by 2026-09-21 | e1207e3e 2026-10-26, a0.5.4: exercises that follow one another |
| `ca.md` | 2026-11-03, a0.6.1 (1129e666) | none |

They stop at everything the studio's language can do, which a test asks of each. Who read them in each language: not recorded.

### Their pictures and recording

| file | what it is | made |
|---|---|---|
| `starter-apple.svg` | an apple | by hand, as drawing code; by 2026-09-21 |
| `starter-house.svg` | a house | the same |
| `starter-chime.mp3` | two notes, 1.5 seconds. It stands where a word should be said | with ffmpeg, by the command in the README; by 2026-09-21 |
| `README.md` | what they are, their rules, that command | by 2026-09-21 |

## 4. Making one for a new language

1. Run `python3 lib/newlang.py <code> …` ([printed books](tex.md) has the command). It writes `docs/lang/<code>.md` from the template.
2. Open the conventions of a near language beside it: Italian for Latin letters, Arabic for a script from right to left, Japanese for a language with no spaces,
   Hindi for another script.
3. Write the seven sections in the place of each `TODO`. Decide first how the sound is written, for all sounds, and keep to a scheme that dictionaries use.
   - A language with no spaces: write also `## Words`.
   - One whose verbs do not change: say in Vocabulary what the three places of a verb hold, or that a verb is a plain word.
   - One with vowel marks: say when they are written, for `marks` and for `nomarks`.
4. Under "Never gloss" write the list. Words that are both grammar and something else (*para*, *bank*) should stay out.
5. Write the Example: one sentence, two to four chunks, in both ways of writing sounds. Put a `note` there that says no speaker has read it, until one has.
6. Copy the starter of the near language to `markdown/exlex/starters/<code>.md`, set `target`, and put real words of the language in place of each one. Do not translate the old words: choose words that show what the paragraph is about.

A chatbot can do steps 3 to 6. `python3 lib/langprompts.py <code> conventions` prints the prompt, `starter` the other one, and `--answer FILE` checks the answer and writes it.
The Languages page in Settings has both.

It works when these pass:

```
python3 lib/newlang.py --check
python3 -m unittest tests.test_language_examples tests.test_example_per_scheme tests.test_prompts tests.test_prompt_options
python3 tests/smart/run.py studio-starters
python3 tests/smart/print starters
```

Then copy a prompt for a video in the language and read it as if you were to answer it; and press *+New* in the studio with the language chosen.

## 5. Enlarging one language's file

**Find what is missing.** Give a prompt to a chatbot and read the answer. If it makes the same mistake twice, the file does not say the rule, or the Example shows the contrary. Look
at the Example first.

**Keep it short.** The whole file is in every prompt for a new text. A rule nobody breaks costs room.

**Mark it.** A rule for a book only, or for a video only, goes between its marks.

**The list of words.** A word added under "Never gloss" loses its vocabulary entry in the glossing engine too. That is a change of what the engine says: compare the glosses with
and without it on text you did not look at, by readers who do not know which is which. It must be better at least twice as often as worse, and wrong ones must not rise ([the index](README.md)). The Spanish list is
repeated in the [verbs' hand table](verbs.md): change both.

**A rule in prose** has no such measure recorded for any language. The least is to ask for the same text with the old and the new file and to compare.

Then run the tests of part 4. For a starter, add whatever a new version of the studio can do, in every language at once; `tests/smart/fn/studio-starters-text.py` asks each for the same things.

### What is left, language by language

- **Arabic, Catalan, German, Spanish, French, Hindi, Japanese, Turkish, Chinese**: a speaker should read the Example, then take its `note` out.
- **All but Persian**: no check of a finished book asks whether it kept its language's conventions. `lib/check_batch.py` asks this of Persian only.
- **English**: its conventions want a sound for every chunk, but the row does not require it, so a missing one is not reported.
- **Hindi**: the conventions speak of glosses in Urdu, which Parseh does not offer. They ask for the gender of every noun, and no check asks for it.
- **All starters**: the recording is a chime where a word should be heard, so the exercises for the ear cannot be answered. A real recording of a few words in each language is needed.

## 6. Which languages have it

Every language has both files. The conventions are needed: without them each chatbot chooses its own way to write a sound. The starter is a help, and a language
can go without.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `docs/lang/fa.md`; `markdown/exlex/starters/fa.md` |
| Arabic | `ar` | `docs/lang/ar.md`; `markdown/exlex/starters/ar.md` |
| Italian | `it` | `docs/lang/it.md`; `markdown/exlex/starters/it.md` |
| Japanese | `ja` | `docs/lang/ja.md`; `markdown/exlex/starters/ja.md` |
| French | `fr` | `docs/lang/fr.md`; `markdown/exlex/starters/fr.md` |
| German | `de` | `docs/lang/de.md`; `markdown/exlex/starters/de.md` |
| Turkish | `tr` | `docs/lang/tr.md`; `markdown/exlex/starters/tr.md` |
| English | `en` | `docs/lang/en.md`; `markdown/exlex/starters/en.md` |
| Hindi | `hi` | `docs/lang/hi.md`; `markdown/exlex/starters/hi.md` |
| Spanish | `es` | `docs/lang/es.md`; `markdown/exlex/starters/es.md` |
| Chinese | `zh` | `docs/lang/zh.md`; `markdown/exlex/starters/zh.md` |
| Catalan | `ca` | `docs/lang/ca.md`; `markdown/exlex/starters/ca.md` |

Without one: none.
<!-- languages:end -->
