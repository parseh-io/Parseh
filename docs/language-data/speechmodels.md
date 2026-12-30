# Speech models

Parseh can write down what is said in a video, with Whisper, on the person's own computer. Two general models know a hundred languages. For most
languages there are also models that somebody trained further on that one language. This catalogue lists them all. A person who adds a
Persian video sees, beside the two general models, *Persian · Fast*, with its size, what it needs and where it is weak.

## 1. What it is, and who reads it

`lib/speechmodels.py` reads `speechmodels.json` when Parseh starts, and checks it whole (`validate_manifest`). **One wrong row stops the module from
loading**, with a message that says what is wrong. A change is seen at the next start. The module answers for the others:

- `choices` and `compatible`: which models a language is offered;
- `entry`, `decoding`, `file_url`, `bundled_file`, `validate_assets`, `provenance`: how one is fetched, checked, run and credited.

They are used by `lib/getstt.py` (getting, listing and removing), `lib/speechconfig.py` (the person's choice), `lib/speechpackages.py`, `lib/sttjobs.py` and
`lib/sttworker.py` (transcribing), `lib/syncjobs.py` (a transcription asked from another device: a model made for the language is taken first),
`lib/speechpage.py` (Settings → Speech to text) and `lib/notices.py` (the licences page).

**A language without a model of its own** is offered the two general models, `large-v3-turbo` and `large-v3`, if Whisper knows it. If Whisper does
not, speech to text is not offered: that list is in the code ([the pins' page](pins.md), `WHISPER_LANGUAGES`).

**Varieties** have no models: Egyptian Arabic is offered Arabic's, and one of them is trained on dialects.

A model already fetched whose pinned revision has changed is shown as older, and can be fetched again.

## 2. The form, field by field

### `speechmodels.json`

| key | what it is |
|---|---|
| `format_version` | 1; another number is refused |
| `models` | the models, one row each, in the order they are shown |
| `verified_on` | the day the pins were checked; read by no code |

| field of a row | what the code does with it |
|---|---|
| `id` | its name in the program, in settings and in folders |
| `label`, `tag`, `hint`, `memory` | shown |
| `language` | the language it is for, or null; for the page |
| `languages` | the languages it is offered for; an empty list means all |
| `source`, `revision`, `licence` | the original model, the exact commit, its licence |
| `option` | what sort of choice it is: `standard`, `fast`, `accuracy-candidate`, `dialectal`, `language-specific` |
| `limitations` | sentences shown to the person before they get it |
| `compatibility` | `established` for the two general models, `package-verified` for a package whose files were checked |
| `fully_compatible` | true only for the two general ones: another model needs a report of tests on real sound before it may say so |
| `architecture` | the network's sizes, compared with the files fetched |
| `decoding` | how it is run: beam size, temperature, whether it reads its own previous text |
| `package` | what is fetched: `repo`, `revision` and `files`, each with its `sha256` and `size`. A file with `bundled` is taken from Parseh's own folder; `file_sources` names another place for some files; `alignment_repair` says what was corrected in the attention heads that give word times, `licence` is the package's own licence. For a package got as an archive from this computer there are `distribution`, `package_name`, `package_sha256` and `package_size` (no model uses them today). `upstream_config`, in the Japanese row, is read by no code |
| `conversion` | how the package was made from the original; for whoever maintains it, not used when transcribing |
| `availability_reason` | why a model without a `package` cannot be had |

A model must have `config.json`, `model.bin`, `tokenizer.json`, `preprocessor_config.json` and `vocabulary.json`. From the row `fa-fast`, shortened:

```json
{"id": "fa-fast", "label": "Persian · Fast", "language": "fa", "languages": ["fa"], "option": "fast",
 "source": "vhdm/whisper-large-fa-v1", "licence": "MIT", "memory": "about 2.2 GB",
 "compatibility": "package-verified", "fully_compatible": false,
 "limitations": ["Fine-tuned on clean Persian audio; noisy, accented and dialectal speech may be less reliable."]}
```

### `lib/speechmodel-assets/`

| file | what it is |
|---|---|
| `LICENSE-MIT.txt`, `LICENSE-Apache-2.0.txt`, `LICENSE-CC-BY-4.0.txt` | the licence texts that go with a model whose own repository has none |
| `LICENCE-SOURCES.json` | where those texts were taken from: `repository`, `revision`, and `files` with each one's `sha256` and `size` |
| `kotoba-v2-config.json` | the corrected `config.json` of the Japanese model (part 3). Its keys are Whisper's own |

## 3. How each file was made, and where it stopped

| file | made | from | by, and on what evidence | where it stopped |
|---|---|---|---|---|
| `speechmodels.json` | 2026-10-04 (427eaf03) | public models on Hugging Face, each at one commit | by whom is not recorded; every file is pinned by its hash, and its structure (sizes of the network, vocabulary, heads) is checked when it is fetched | 15 models: two general, thirteen for ten languages. A model with no clear licence or origin, or with a file missing, was refused |
| `kotoba-v2-config.json` | 2026-10-04 (427eaf03) | the published configuration of the Japanese model | its list of heads named layers of the larger model it was made from, which it does not have; the list was replaced by all twenty heads of its last layer | the word times it gives were not measured |
| `LICENCE-SOURCES.json` | 2026-10-04 (427eaf03) | — | a record of the three below | — |
| `LICENSE-MIT.txt` | 2026-10-04 (427eaf03) | OpenAI Whisper's repository | copied | — |
| `LICENSE-Apache-2.0.txt` | 2026-10-04 (427eaf03) | the SPDX licence list | copied | — |
| `LICENSE-CC-BY-4.0.txt` | 2026-10-04 (427eaf03) | the SPDX licence list | copied | — |

| model | language | trained by | size | what it says of itself |
|---|---|---|---|---|
| `large-v3-turbo` | all | OpenAI | 1.6 GB | the one to start with |
| `large-v3` | all | OpenAI | 3.1 GB | more accurate, about five times slower on a processor |
| `fa-fast` | Persian | vhdm | 1.6 GB | trained on clean sound |
| `fa-accuracy` | Persian | nezamisafa | 3.1 GB | few details published |
| `ar-dialectal` | Arabic | oddadmix | 1.6 GB | 13 dialects, the Maghrebi ones hardest; writes no vowel marks |
| `it-turbo` | Italian | Corviinuss | 1.6 GB | little tested on conversation |
| `ja-kotoba-v2` | Japanese | kotoba-tech | 1.5 GB | from television speech |
| `fr-distil-dec4` | French | bofenghuang | 1.6 GB | depends on the recording and the subject |
| `de-turbo` | German | primeline | 1.6 GB | — |
| `tr-turbo` | Turkish | selimc | 1.6 GB | from Common Voice; little tested on conversation |
| `en-distil-v3.5` | English | distil-whisper | 1.5 GB | long recordings may differ |
| `hi-fast` | Hindi | Tachyeon | 1.6 GB | tested on read speech; conversation not verified |
| `hi-accuracy` | Hindi | Collabora | 1.5 GB | may be slower; asks to be credited |
| `es-turbo` | Spanish | adriszmar | 1.6 GB | from Common Voice |
| `zh-turbo` | Chinese | BELLE-2 | 1.6 GB | Mandarin |

Six were converted for Parseh and are published under `parseh/` on Hugging Face (Persian two, dialectal Arabic, Italian, fast Hindi, Spanish). The
program that converts is a repository of its own: [speech model hosting](../speech-model-hosting.md).

Not recorded: any comparison of these models with the general ones on the same recordings. Each publisher measured its own on its own test. That is
why the page repeats the limits and promises nothing.

## 4. Making one for a new language

1. See if Whisper lists the language ([the pins' page](pins.md)). If it does, the two general models already serve it, and this page may be all you need.
2. Look on Hugging Face for a Whisper model trained further on the language. Check its licence, what it was trained on, and that the
   tokenizer is there.
3. If it is published for CTranslate2, pin that repository. If not, convert it as
   [speech model hosting](../speech-model-hosting.md) says, publish it, and take the row that the program prints.
4. Add the row. Copy one with the same `option`. Give `revision` as the full commit, never a branch. Write its limits in plain sentences, as its card gives them.
5. Leave `fully_compatible` false.
6. Raise the number of models, and add the source, in `tests/test_speech_models.py`.

Run `python3 tests/smart/run.py speech-program` and `python3 -m unittest tests.test_speech_models tests.test_speech_packages tests.test_speech_preferences tests.test_stt_jobs`.
Start Parseh, open Settings → Speech to text and choose the language: the model is there with its size and limits. Get it, and
transcribe two minutes of a video you can follow. Look at the text and at the lines' times.

A language without spaces needs one check more: the words that Whisper times are not dictionary words, so look at where the captions break.
A right-to-left language needs nothing here.

## 5. Enlarging one language's file

A language may have several models. To propose one, compare it with `large-v3-turbo` on the same recordings: conversation,
not the read sentences it was trained on. Count wrong words, invented sentences where nobody speaks, and lines that start at the wrong time. No tool
in the repository does this count, and no measure was set for shipping one. Say what you measured in the commit.

### What is left, language by language

No item is recorded for this kind in the release's list. What the rows themselves leave open:

- **Japanese**: the times of the words, after the correction of the heads, were never checked on sound. Mend: transcribe a recording whose times are known.
- **Hindi**: `hi-fast` was tested on read speech only.
- **Italian and Turkish**: little is known of conversation.
- **Arabic**: the Maghrebi dialects.
- **Catalan** has no model of its own. The reason is not recorded.

## Not yet a file alone

The row is enough for the program, once the package it names is published. Three things stand outside it:

- `lib/getstt.py`, `WHISPER_LANGUAGES`: the language must be one of Whisper's hundred, or no model is offered, even one made for it. The list is Whisper's own and is not to be
  extended by hand; a model for a language Whisper lacks would need another program.
- `tests/test_speech_models.py`: the number of models and their sources are written in the test.
- `lib/speechmodels.py`, `STANDARD_MODELS`: the two general models are named in the code and must exist in the file.

For a language Whisper knows, the smallest change is one row and the test's number.

## 6. Which languages have it

The table says which languages have a model made for them. The two general models serve all the languages Parseh ships. Catalan alone has
no model of its own, and whether anybody looked for one is not recorded.

<!-- languages:begin -->
| language | key | has |
|---|---|---|
| Persian | `fa` | `fa-fast`; `fa-accuracy` |
| Arabic | `ar` | `ar-dialectal` |
| Italian | `it` | `it-turbo` |
| Japanese | `ja` | `ja-kotoba-v2` |
| French | `fr` | `fr-distil-dec4` |
| German | `de` | `de-turbo` |
| Turkish | `tr` | `tr-turbo` |
| English | `en` | `en-distil-v3.5` |
| Hindi | `hi` | `hi-fast`; `hi-accuracy` |
| Spanish | `es` | `es-turbo` |
| Chinese | `zh` | `zh-turbo` |
| Catalan | `ca` | — |

Without one: `ca`.
<!-- languages:end -->
