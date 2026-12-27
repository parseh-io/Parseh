# Collections of translated sentences

The Words door teaches a word with sentences and their translations. Most come from Tatoeba. Other collections stand beside it (people's translations of
recorded sentences, children's stories) or fill the places it leaves open (news, novels). A learner of Persian who opens the ⓘ of a sentence may read there
«Mizan (Kashefi 2018), CC BY 4.0, from OPUS». Each collection is fetched from its own public address by the person's computer; Parseh ships none of the
sentences. These files hold what is needed to fetch exactly the files that were examined, and, for one collection, which of its lines are good.

## 1. What it is, and who reads it

| file | who reads it | for |
|---|---|---|
| `covost_files.json` | `lib/outside/covost.py`: `remote`, `copy_bytes` | the size and hash of every file of CoVoST 2 |
| `globalvoices_files.json` | `lib/outside/globalvoices.py`: `offered`, `open_zip`, `fetch_pairs`. It is added to `FILES` in the module | the same for Global Voices, and by its presence which languages have it |
| `mizan-keep.gz` | `lib/outside/mizan.py`: `keep_codes` | which lines of Mizan may be used |

`lib/outside/collect.py` puts them together: `offered` lists the collections of a pair, in the order they are drawn, and `fetch` runs one. `lib/getcorpus.py` asks it when
a person gets the sentences of a pair, `lib/wordpack.py` draws from what came, and `lib/notices.py` credits each.

- **A language without a collection** is not offered it; the pair has Tatoeba's sentences and whatever else there is.
- **A pair without English** gets none of the translated ones.
- **A variety gets none**: nothing in them is said to be written in one.
- **Two more collections have translations and no file here**: African Storybook (`lib/outside/storybooks.py`) and StoryWeaver (`lib/outside/storyweaver.py`). **Two have only sentences**:
  Common Voice (`lib/outside/commonvoice.py`) and the treebanks (`lib/outside/treebank.py`). Their addresses are in the code.
- **A change takes effect** when the program starts again, the sentences are got again and the pack is built again. The pair's page says "fetched by an older
  Parseh" only if the collection's number in `FETCH_RULES` (`lib/outside/collect.py`) was raised. `tests/test_older_downloads.py` fails when a file changes and its number does not.

## 2. The form, field by field

### `covost_files.json`

The keys are the collection's own parts, each a text language and a translation language: `ar_en`, `en_ar`, `ca_en`, `en_ca`, `fa_en`, `en_fa`. Under each, 24 names, `test-0` to `test-7`,
`train-0` to `train-7` and `validation-0` to `validation-7`: one file each, as `[bytes, SHA-256]`.

```json
{"ar_en": {"test-0": [6972572, "e3872918e83ae9a100b9bbf9f2c69e5012d07330bb6a75dc237a1d7d7f946e3d"]}}
```

### `globalvoices_files.json`

The keys are OPUS's file names: `ar-en.xml.gz` says which sentence of a story goes with which, `ar.zip` holds the Arabic stories. The value is `[bytes, ETag, SHA-256]`.
The SHA-256 is null for a large archive, which is read in parts: then the size and the ETag are checked, and each story by its own checksum. The names are
OPUS's, so Japanese is `jp` and Chinese `zhs` (`OPUS_CODE` in the module).

```json
{"de.zip": [24295135, "4b1355a12b353d681bc8db14f1b9700d", null]}
```

### `mizan-keep.gz`

Text, compressed. Lines that begin with `#` say how it was made. Then one letter for each line of Mizan, in order:

| letter | meaning | how many |
|---|---|---|
| `k` | kept | 333,318 |
| `m` | the two sides do not say the same thing | 95,640 |
| `b` | a word run together with the next, or split in two | 33,252 |
| `-` | not checked, because another check had already left it out | 559,387 |

The file is itself pinned (`KEEP_FILE` in `lib/outside/mizan.py`). If it does not match, nothing is fetched.

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `covost_files.json` | 2026-12-04, a0.8.0 (41b97381) | the listing of `fixie-ai/covost2` on Hugging Face at one commit | read by a program | Persian, Catalan and Arabic, both ways with English. Why no other language is not recorded |
| `globalvoices_files.json` | 2026-12-04, a0.8.0 (41b97381) | the object store of OPUS, release v2018q4 | read by a program | the languages OPUS pairs with English. Persian, Catalan and English are in the module itself |
| `mizan-keep.gz` | 2026-12-15, a0.8.4 (e7817b83) | every line of Mizan v1 that the other checks keep in one direction or the other: 462,210 | LaBSE for the meaning, Parseh's dictionaries and frequency lists for the words; the threshold chosen on 300 pairs labelled by an AI reader | the whole collection, once. A new release of Mizan needs a new list |

**CoVoST 2** (CC0) is Common Voice's sentences with a translation the authors paid for. Sentences in the length range: Persian 247,604, Catalan 339,620, Arabic 240,750.
The recordings are never fetched: only the columns of text are read, 5 to 45 MB of files that hold up to 13.8 GB.

**Global Voices** (CC BY 3.0) is news and its volunteers' translations. A program matches the sentences, and sometimes wrongly. A pair is kept when at least a fifth of its words are found
to translate each other (`MEANING_FLOOR`, 0.20). That was set on 100 Catalan pairs read by hand, 7 of them wrong: 90 were kept, 1 wrong one among them, and 4 good ones were lost. On 30 Persian
pairs, 2 wrong were kept and 5 good lost. Kept: Persian 1,635, Hindi 346, Catalan 5,845, Arabic 10,551. Spanish read 649 MB for 215,036 pairs. The others were not measured.

**Mizan** (CC BY 4.0; Kashefi 2018) is English novels with their published Persian translations. Before the list, a reader found 17 to 18 % of its exercises with a translation of some other sentence.
The threshold for the meaning, tried on 300 pairs of which 29 were misaligned:

| least similarity | pairs kept | misaligned among them | good ones lost |
|---|---|---|---|
| 0.50 | 90 % | 5.2 % | 6 % |
| 0.55 | 85 % | 3.9 % | 9 % |
| **0.60**, chosen | 81 % | 3.3 % | 13 % |
| 0.65 | 69 % | 1.4 % | 24 % |
| 0.70 | 58 % | 1.2 % | 37 % |

The check of the words marked 21 of the 243 pairs that were left, 17 of them truly broken. It does not see a name split in two. In range after all checks: 266,102 sentences for learning Persian, 265,673 for English.

[Words](../words.md), "Sentences from outside Tatoeba", has every check and measure. The scripts that made the three files are not in the repository; the list's head says how it was made.

Not recorded: a second reader for the 300 labels.

## 4. Making one for a new language

**First see whether a collection already has the language.** African Storybook needs nothing. For Global Voices:

1. Look in OPUS's list of Global Voices v2018q4 for a link file of the language with English.
2. Add two rows: the link file and the stories' archive, each with its size, its ETag and, for one that will be fetched whole, its SHA-256. The names in a pair go in alphabetical order.
3. If OPUS writes the language otherwise than Parseh, add it to `OPUS_CODE`.
4. Raise `globalvoices` in `FETCH_RULES`, and the pins in `tests/test_older_downloads.py`. Every person who has the sentences is then told that theirs are older: do it with other changes.

For CoVoST 2: check that it has the language, list the 24 files of each part, add the language to `LANGS` and its own files' hashes (last part of this page).

**Before it ships**, get the sentences of the pair on a computer and read a hundred pairs at random. Count the ones whose two sides say different things. The floor of Global Voices was set on Catalan,
and languages differ.

Run `python3 -m unittest tests.test_outside tests.test_outside_corpus tests.test_outside_pack tests.test_older_downloads`. Then open the pair in the Words door: *Get the sentences here…* must list
the collection with its licence and size, and afterwards say how many came from it. Build the pack and open the ⓘ of a sentence of that collection: the credit and the link must be there.

A language without spaces: the length of a sentence is counted in Parseh's words, so see that not all fall outside the range. A right-to-left language: some sentences are typed with the full stop first, and the
readers turn it round.

## 5. Enlarging one language's file

The files cannot be lengthened by hand: they copy what the publisher has. What can be changed is what is kept.

- **A better threshold.** Label at least 300 random pairs, two readers, and make the table above again. Show how many good pairs are lost, not only how many bad ones go.
- **A checked list for another collection**, as Mizan's. It costs one pass of the sentence model, on one computer, and every person has the benefit without the model. Mizan's took 1 hour 49 minutes.
- **A new collection**: a module of its own in `lib/outside/`. See that its licence allows it, and that its publisher allows programs to fetch it. Give it a group (`PAIR_GROUPS` in `lib/corpus.py`): a later group is drawn only where an earlier one leaves a place.

A person whose computer has the sentence model may also have pairs checked when the pack is built; that is another mechanism ([Words](../words.md), "The sentence model").

### What is left, language by language

- **Chinese and Japanese**: cutting the sentences into the words the dictionary has was built and tried, and not shipped: Chinese was better, Japanese mixed. It would make every computer build its tables again.
- **German, Spanish, French, Italian, Turkish, Hindi, Japanese, Chinese**: no reader checked how well the floor of Global Voices fits them.
- **Hindi and Arabic**: their treebanks were left out: the licences forbid commercial use, and one Arabic treebank comes without its text.
- **Persian**: Mizan's list does not see a name split in two («کار من» for *Carmen*).
- **Every language but Persian, Catalan and Arabic**: CoVoST 2 is not offered. Whether it has them with English on one side was not recorded.

## Not yet a file alone

- **CoVoST 2**: `lib/outside/covost.py`, `LANGS` (the languages), `OWN_SHA256` and `OWN_SIZE` (the authors' own files), `COPY_BYTES`. The size shown is in `DOWNLOAD` of `lib/outside/collect.py`.
- **Global Voices**: nothing is needed for a language whose name OPUS writes as Parseh does. Persian, Catalan and English stand in `FILES` of `lib/outside/globalvoices.py` and not in the JSON; moving them there would put all in one place.
- **Mizan** is Persian and English, in its module's name and rules. Another language would be another collection.
- **African Storybook**: nothing. **StoryWeaver**: `LANGS` in `lib/outside/storyweaver.py`. **Common Voice**: `FILES` in `lib/outside/commonvoice.py`. **Treebanks**: `TREEBANKS` in `lib/outside/treebank.py`.
- **The number shown before fetching** is `SENTENCES` in `lib/outside/collect.py`. A language not in it is offered without a number.

The smallest change that gives a new language a collection is two rows in `globalvoices_files.json`.

## 6. Which languages have it

The table says what the program offers for the language with English (`offered` in `lib/outside/collect.py`), so it has also the collections that are written
in the code and have no file here.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | CoVoST 2; African Storybook; Global Voices; Mizan; Mozilla Common Voice; Universal Dependencies Persian-PerDT; Universal Dependencies Persian-Seraji |
| Arabic | `ar` | CoVoST 2; African Storybook; Global Voices; Mozilla Common Voice |
| Italian | `it` | African Storybook; Global Voices; Mozilla Common Voice |
| Japanese | `ja` | African Storybook; Global Voices; Mozilla Common Voice |
| French | `fr` | African Storybook; Global Voices; Mozilla Common Voice |
| German | `de` | African Storybook; Global Voices; Mozilla Common Voice |
| Turkish | `tr` | African Storybook; Global Voices; Mozilla Common Voice |
| English | `en` | CoVoST 2; African Storybook; Global Voices; Mizan; Mozilla Common Voice; StoryWeaver |
| Hindi | `hi` | African Storybook; StoryWeaver; Global Voices; Mozilla Common Voice |
| Spanish | `es` | African Storybook; Global Voices; Mozilla Common Voice |
| Chinese | `zh` | African Storybook; Global Voices; Mozilla Common Voice |
| Catalan | `ca` | CoVoST 2; African Storybook; Global Voices; Mozilla Common Voice; Universal Dependencies Catalan-AnCora |

Without one: none.
<!-- languages:end -->
