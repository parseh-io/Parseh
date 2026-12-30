# Pinned models of the analyzers, the aligner and the translators

Some of what Parseh can do for a language needs a large file that somebody else made: a model that tells nouns from verbs, one that finds when each word is said,
one that translates. Parseh ships none of them. It ships their **pins**: the exact address of each file, its size and its SHA-256. A person presses *Get it*,
and the file that comes is refused if it is not the one that was examined. A learner of German who has the analyzer sees *verb* beside a word that can also be a noun.

## 1. What it is, and who reads it

| file | what it pins | who reads it |
|---|---|---|
| `analysispins.py` | UDPipe with a model for each language, Farahidi (Arabic), Starlang (Turkish), the Arabic vocaliser | `lib/getanalysis.py` (getting, checking), `lib/analyzer_udpipe.py`, `lib/analysispage.py` (Settings → Linguistic analysis) |
| `alignerpins.py` | a network for each language that finds when a word is said | `lib/getstt.py` (Settings → Speech to text), `lib/notices.py` |
| `opusmtpins.py` | OPUS-MT's translation models, for the Android app | `lib/getopusmt.py` |
| `sentmodelpins.py` | LaBSE, the sentence model, and the program that runs it | `lib/getsentmodel.py`, `lib/sentmodel.py` (`knows`: is the language one of the model's) |

`lib/langfeatures.py` reads the first two in `_pins`, for the list of what each language has (Settings → Languages, and `python3 lib/newlang.py --features`).

Other pins and lists of languages stand in the modules that use them, and are told on this page too:

| where | what |
|---|---|
| `lib/getstt.py`, `WHISPER_LANGUAGES` | the hundred languages Whisper knows. A language outside it is not offered speech to text (`whisper_code` refuses it) |
| `lib/getarasaac.py`, `LOCALES` | the forty languages in which ARASAAC names its pictograms. `offered` leaves out a language with hardly any words |
| `lib/translators.py`, `ORDER` | the four translators, each in its own module |

**A language without a pin** is not offered that tool, and nothing else changes: without an analyzer words are read without their sentence, without an aligner the times come from Whisper, without a translator a phrase
is not translated.

**Varieties** have none. The analyzers are not used for a text in a variety, because they read the standard language; the sentence model and the translators take the variety as its language.

**When a change takes effect.** At the next start. An aligner fetched at another revision is shown as older. A UDPipe model is known by its name and size, a translator's files by their sizes: when these differ, it counts as
not there and can be got again.

## 2. The form, field by field

These are Python files with values and hardly any logic.

**`analysispins.py`**

| name | what it is |
|---|---|
| `UDPIPE_MODELS` | code → the model: its `treebank`, `file`, `bitstream` (the file's number at the publisher), `bytes`, `sha256`, `licence` |
| `UDPIPE_VERSION`, `FARAHIDI_VERSION`, `STARLANG_VERSION`, `PACKAGES` | the programs. Their files' hashes are in the requirements files beside it |
| `MODEL_HOST`, `MODEL_PAGE`, `MODEL_LICENCE`, `MODEL_LICENCE_URL`, `MODEL_CREDIT` | the address, and what the page says of the models |
| `VOCALISER` | the Arabic vocaliser: its folder, address and files |
| `PROGRAM_MB`, `VOCALISER_MB` | measured sizes, shown |

```python
"ca": _model("catalan-ancora", "af6b22b0-9e1f-4af8-80b9-95fa911d5987", 18142787,
             "a706a200017c3968e2c23ee229d7680d22140d948358e5a667cdece4a997d8ad"),
```

**`alignerpins.py`**: `_ROWS` has for each code the commit, the licence, the model's hash and bytes, and the hashes of `vocab.json`, `meta.json` and `NOTICE`. `_PRE` has the hash of the file that says how the sound is prepared. `ALIGN_PINS` is
made from them: the repository `parseh/aligner-<code>`, `revision`, `licence`, `files`.

**`opusmtpins.py`**: `FILES`, the names of the eight files of a model; `PINS`, for each folder `revision`, `licence`, `directions` (each with the mark that tells the model its target language, or none) and `files`. One model can serve several
directions: `opus-mt-roa-en` reads French, Italian and Catalan.

**`sentmodelpins.py`**: `LANGUAGES`, the 109 languages of the model's card; `MODEL_REPO`, `MODEL_REVISION`, `MODEL_FILES`; `WHEELS`, every file of the program for each kind of computer; `GENERATION`, raised when a file of the program changes, so that it is
installed again; the other names are versions, licences and measured sizes.

**The translators' modules**: `PINS` in `lib/getquickmt.py`, by direction; `REVISION`, `FILES` and `FLORES` (Parseh's code → the model's) in `lib/getnllb.py`. `lib/getmt.py` pins only its engine: which pairs exist it asks the service.

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `analysispins.py` | 2026-11-02, a0.6.0 (3e27f5a0); Catalan 2026-11-03, a0.6.1 (1129e666); the vocaliser 2026-12-22, a0.8.7 (96c60c7d, 4f50d93c) | UDPipe's models for Universal Dependencies 2.5, at LINDAT | each file fetched and hashed; the use of the analyzers in lookups measured (below) | the ten languages that a UDPipe model serves. Japanese and Chinese use what the word line already has |
| `alignerpins.py` | 2026-09-30, a0.4.3 (12ccb570); Catalan 2026-11-03, a0.6.1 (1129e666) | speech networks published for each language, converted for Parseh in a repository of its own | the converted network compared with the original on made-up sound; no measure on people's speech | the twelve languages |
| `opusmtpins.py` | 2026-12-11, a0.8.3 (a23a843d, 1798df9a, 359e8a9b); Chinese replaced 2026-12-12 (6f3f78e8) | Helsinki-NLP's models, converted for Parseh | every file compared from its public address on the day | 17 models. Japanese was not converted, as asked |
| `sentmodelpins.py` | 2026-12-17, a0.8.5 (f7215e5a, 4a55e0a7) | LaBSE as sentence-transformers publishes it; PyTorch's processor build | the lists written by the module's own `measure`; installed from the page on one Linux computer | the model's own 109 languages |

**The analyzers.** On sentences written after the rules were tuned, the right entry of a word came first in 92 % of the Persian cases against 79 % without, and in 97 % of the Turkish against 84 %. The measure is `tests/analysis_bench.py`; the sample is small and one person judged it. No other language was measured so. All are off until a person turns them on.

| language | word forms | sentence | UDPipe's model |
|---|---|---|---|
| English | UDPipe | UDPipe | `english-ewt`, 16 MB |
| German | UDPipe | UDPipe | `german-gsd`, 21 MB |
| Spanish | UDPipe | UDPipe | `spanish-ancora`, 20 MB |
| French | UDPipe | UDPipe | `french-gsd`, 24 MB |
| Italian | UDPipe | UDPipe | `italian-isdt`, 19 MB |
| Hindi | UDPipe | UDPipe | `hindi-hdtb`, 26 MB |
| Persian | UDPipe | UDPipe | `persian-seraji`, 11 MB |
| Catalan | UDPipe | UDPipe | `catalan-ancora`, 18 MB |
| Arabic | Farahidi | UDPipe | `arabic-padt`, 20 MB |
| Turkish | Starlang | UDPipe | `turkish-imst`, 8 MB |
| Japanese, Chinese | the word line's own | none | none |

UDPipe's models are under CC BY-NC-SA 4.0 (not for commercial use), and the page says so before they are fetched.

**The aligners** are about 356 MB each (Chinese 378, Japanese 359). All are under Apache-2.0, except the Turkish one, under CC BY 4.0. [Word times](../word-times.md) tells how they are used.

**The translators**, described only by what they cover:

| translator | runs | languages | licence |
|---|---|---|---|
| the page's own (`lib/getmt.py`) | in the page | to and from English, those the service lists | MPL 2.0 |
| quickmt (`lib/getquickmt.py`, 2026-12-11) | on the computer | ten with English, both ways: all but Catalan | CC BY 4.0 |
| NLLB-200 distilled 1.3B (`lib/getnllb.py`, 2026-12-11) | on the computer | all twelve, any two | CC BY-NC 4.0, not for commercial use |
| OPUS-MT (`lib/getopusmt.py`) | in the Android app | ten with English, both ways: all but Japanese | CC BY 4.0 or Apache-2.0, by model |

Only those that run on the computer are asked when Parseh glosses ([tables per pair](pairs.md)).

**The two lists in the code.** `WHISPER_LANGUAGES` is copied from the program Parseh fetches, faster-whisper 1.2.1, and a test compares the two. `LOCALES` was copied on 2026-10-02 from the message ARASAAC's service gives when asked for a language it lacks. It has no Japanese. Hindi is in it with a single word, so it is not
offered.

Not recorded: a comparison of the translators (by the owner's choice no page says that one is better); how accurate the aligners' times are on people's speech, language by language.

## 4. Making one for a new language

Each is separate and optional. Begin with what costs nothing: `python3 lib/newlang.py --features <code>` prints what the language has and what would add the rest.

1. **Sentence model, NLLB, Whisper**: see whether the language is in the list. LaBSE's list needs no change. For NLLB add its code to `FLORES`, as the model writes it (`cat_Latn`). Whisper's list is not to be touched.
2. **Analyzer**: look for a UDPipe 2.5 model of a treebank of the language. `python3 lib/getanalysis.py measure <treebank>` (for example `catalan-ancora`) fetches it once and prints the line to add to `UDPIPE_MODELS`. Then set `analysis` in the
   language's row ([the registry](registry.md)): `"morphology": "udpipe", "syntax": "udpipe"`. A test holds the two together.
3. **Aligner**: a speech network with a letter-by-letter output (wav2vec 2.0 or alike) trained on the language, with a licence that lets it be converted. Convert it to ONNX, publish it as `parseh/aligner-<code>` with the same files as the others, then add the rows to `_ROWS` and `_PRE`.
4. **quickmt**: if there is a repository for the direction, add the commit and the files' sizes and hashes to `PINS`.
5. **OPUS-MT**: convert, publish and pin; only the app uses it.
6. **Pictograms**: ask nothing. If the language is in `LOCALES`, it is offered.

Always pin a commit and a hash that you computed on the file, never a branch or a number read on a web page.

| after | run | and open |
|---|---|---|
| an analyzer | `python3 tests/smart/run.py dictionary-analyzer`, and `tests/analyzer_real.py` with the model installed | Settings → Linguistic analysis: get it and use *Try it* on a sentence |
| an aligner | `python3 -m unittest tests.test_ctcalign`, and `python3 tests/smart/run.py speech-program` | Settings → Speech to text; then transcribe a video and look at the words' times |
| a translator | `python3 tests/smart/run.py glosses-providers glosses-ct2`, then `python3 -m unittest tests.test_opusmt` and `python3 tests/smart/run.py --journeys glosses-programs` | Settings → Reading help: the pair lists it |
| the sentence model | `python3 -m unittest tests.test_sentmodel` | Settings → Sentence model |

The two languages without spaces, Japanese and Chinese, have no UDPipe model: `lib/analyzer_native.py` gives what the word line already knows. For such a language an aligner times characters. A right-to-left language needs nothing different.

## 5. Enlarging one language's file

Here to improve is to replace a model by a better one, which means moving a pin. [The analyzers](../analyzers.md), "Installing, and moving a pin", tells how for them. Measure before and after on the same text:

- an **analyzer** with `python3 tests/analysis_bench.py <analysis folder> <dictionary folder>`, on sentences written after the rules, in `tests/fixtures/analysis_bench/`;
- a **translator** by what it does to the glosses: two readers who do not know which is which, better at least twice as often as worse, wrong not rising;
- an **aligner** on speech whose word times are known.

Moving a pin makes everyone who has the model fetch it again. For the sentence model, `python3 lib/getsentmodel.py measure <torch> <transformers>` writes the lists anew.

### What is left, language by language

- **Catalan**: only NLLB translates it on the computer. A second translator would let Catalan into English use the newer way of glossing ([tables per pair](pairs.md)). quickmt has none, and none was ordered.
- **Japanese**: no OPUS-MT model for the app, and no pictogram words.
- **Hindi**: ARASAAC has one word.
- **Arabic**: Farahidi's reading of the same word can differ from one run to the next.
- **Persian, Turkish, Arabic, Hindi, German**: errors of the analyzer are among the known causes of a wrong entry in the lookup (a name read as a common word or a verb, a Turkish passive read as a noun). They are dealt with in the lookup's rules, not by another model.
- **Arabic's varieties**: no analyzer. A model of a dialect would be needed; none is chosen.

## Not yet a file alone

Everything here is code. What changes for a new language:

- UDPipe: a line in `UDPIPE_MODELS` (`lib/analysispins.py`) and `analysis` in the language's row of `lib/languages.json`. This is the smallest change. A language of a person's own cannot get one from the pages.
- Aligner: `_ROWS` and `_PRE` in `lib/alignerpins.py`.
- NLLB: `FLORES` in `lib/getnllb.py`. quickmt: `PINS` in `lib/getquickmt.py`. OPUS-MT: `PINS` in `lib/opusmtpins.py`, and the number of models in `tests/test_opusmt.py`.
- The page's own translator: nothing, unless the service writes the language otherwise (`_SERVICE` in `lib/getmt.py`: Chinese is `zh-Hans`).
- Whisper: `WHISPER_LANGUAGES` in `lib/getstt.py`, only when the pinned program changes. Pictograms: `LOCALES` in `lib/getarasaac.py`, only when ARASAAC adds a language.
- Sentence model: `LANGUAGES` in `lib/sentmodelpins.py`, only when the model changes.

An analyzer of another make also needs an adapter beside `lib/analyzer_udpipe.py`.

## 6. Which languages have it

All twelve have an aligner, the sentence model, Whisper and NLLB. Japanese and Chinese have no UDPipe model: they are read from the word line. Catalan has no quickmt model because none
is published; Japanese has no OPUS-MT model because none was asked for. The table names OPUS-MT by direction: one model may
serve several.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | UDPipe model; aligner; OPUS-MT `en-fa`, `fa-en`; sentence model |
| Arabic | `ar` | UDPipe model; aligner; OPUS-MT `ar-en`, `en-ar`; sentence model |
| Italian | `it` | UDPipe model; aligner; OPUS-MT `en-it`, `it-en`; sentence model |
| Japanese | `ja` | aligner; sentence model |
| French | `fr` | UDPipe model; aligner; OPUS-MT `en-fr`, `fr-en`; sentence model |
| German | `de` | UDPipe model; aligner; OPUS-MT `de-en`, `en-de`; sentence model |
| Turkish | `tr` | UDPipe model; aligner; OPUS-MT `en-tr`, `tr-en`; sentence model |
| English | `en` | UDPipe model; aligner; OPUS-MT `ar-en`, `ca-en`, `de-en`, `en-ar`, `en-ca`, `en-de`, `en-es`, `en-fa`, `en-fr`, `en-hi`, `en-it`, `en-tr`, `en-zh`, `es-en`, `fa-en`, `fr-en`, `hi-en`, `it-en`, `tr-en`, `zh-en`; sentence model |
| Hindi | `hi` | UDPipe model; aligner; OPUS-MT `en-hi`, `hi-en`; sentence model |
| Spanish | `es` | UDPipe model; aligner; OPUS-MT `en-es`, `es-en`; sentence model |
| Chinese | `zh` | aligner; OPUS-MT `en-zh`, `zh-en`; sentence model |
| Catalan | `ca` | UDPipe model; aligner; OPUS-MT `ca-en`, `en-ca`; sentence model |

Without one: none.
<!-- languages:end -->
