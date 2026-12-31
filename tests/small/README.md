# The small parts

What the tests of the glosses, the dictionaries and the Words line ask of the real dictionaries and models, and nothing
else, so that they run on any computer with nothing installed. `tests/smallparts.py` made these files and reads them; nobody
edits them by hand. When and how they are cut again: [`tests/README.md`](../README.md).

They are part of the tests: no release of Parseh carries them.

| File | What it is |
|---|---|
| `dict/<name>.jsonl.xz` | the rows of `dict/<name>.db` that a test reads: the tables on the first line, then a row a line |
| `corpus/<pair>.jsonl.xz` | the same of a corpus of sentence pairs |
| `answers.jsonl.xz` | what the analyzers, the sentence model, the translators and the writing model answered to the tests' questions |
| `files.jsonl.xz` | the names and lengths of the models' files (not the files), the lists of how common a word is, and WordNet's lists for the tests' words |

## Whose they are

Each is an excerpt, changed only in form (made a table by Parseh, then cut to the rows the tests read), under its own licence:

| Of | By | Licence |
|---|---|---|
| `dict/<code>`, `dict/ar.<variety>` | Wiktionary's contributors, extracted by kaikki.org (wiktextract) | CC BY-SA 4.0 |
| `dict/<code>.own.wiktionary` | the contributors of each language's own Wiktionary; the Hindi one with the Hindi Shabdsagar they pasted in | CC BY-SA 4.0 |
| `dict/ar.own.wikidata` | Wikidata's contributors (lexicographical data) | CC0 |
| `dict/tr.own.kenet` | KeNet: O. Bakay, O. T. Yıldız and the Starlang team, Özyeğin University | CC BY-SA 4.0 |
| `dict/fa.sounds.kaamel` | KaamelDict, Mahta Fetrat | GPL (no version named), as Parseh is |
| `corpus/` | Tatoeba's contributors (tatoeba.org), each sentence with its number and its author's name | CC BY 2.0 FR |
| the lists of how common a word is | Hermit Dave's FrequencyWords, from OpenSubtitles 2018 (opus.nlpl.eu) | CC BY-SA 4.0 |
| the synonyms and the classes of nouns | WordNet 3.1, Copyright 2006 by Princeton University, all rights reserved; provided "as is", without warranty | [the WordNet 3.0 licence](https://wordnet.princeton.edu/license-and-commercial-use): free to copy, change and pass on with this notice |

The Chinese dictionary of Taiwan's Ministry of Education may be passed on whole or not at all (CC BY-ND): nothing of it is here. Nor is
anything of anybody's books or videos.
