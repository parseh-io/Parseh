# Texts: a short text pasted, glossed by Parseh (a0.8.7)

The **Texts** shelf is a home of its own beside Books and Videos. A text is something short a person pastes, such as
a message, a paragraph or a news item. Parseh glosses it and shows it the way the player shows captions: rows, or
chunks side by side. This page is the contract. The computer's pages and the Android app's pages are both built
against it, so it says what a text is, which files hold it, how it syncs, and what a device may do with it.

The **sentence store** under it is shared. A sentence glossed once is kept by its hash and reused wherever the same
sentence comes again: in another text, or in a dictionary entry's examples (the Dictionary door,
`docs/dictionary.md`). A dictionary entry is a source of sentences without being a text on the shelf.

## What a text is

- **One small JSON file** per text: `texts/<key>/<id>.json`, where `<key>` is the language's key (`persian`,
  `arabic-egyptian` for a variety: `languages.json`'s `key`) and `<id>` is 12 hex characters, random, made once.
  - The fields:
    - `v`: 1, the format.
    - `id`.
    - `code`: the language code.
    - `variety`: the variety's code, or null.
    - `gloss`: the code of the language it is glossed in.
    - `title`: the first words, cut at 60 characters, or what the person typed.
    - `made`: seconds since 1970.
    - `changed`: the same, on each change.
    - `text`: the text exactly as pasted, with its line breaks.
    - `paras`: a list of paragraphs, each a list of **sentence hashes** in order.
  - Nothing glossed is in this file: the glosses are in the sentence store. A text of 30 sentences is under 4 KB.
- **The language** is guessed when the text is pasted (`texts.guess(text)`, below) and is always shown and
  changeable before the text is kept, and after. Changing it changes `code`/`variety`, recuts the sentences and
  asks again for those not glossed in the new pair.
- **The sentences** are cut by the rule a new book's draft uses for every language of the registry
  (`lib/draft.py` `paragraphs` and `sentences`): a blank line ends a paragraph, and a run of terminators ends a
  sentence. The terminators are the full stops of each script, the full-width ones included, and a lower-case
  letter, an initial or a known title after one keeps the sentence whole.
- **A sentence's hash** is `sha256` of `code:gloss:` plus the sentence with its spaces made single and its ends
  trimmed, cut to 20 hex characters. The hash names the pair, so the same Persian sentence glossed in English and in
  Italian is two records. A variety glossed in its own way (Egyptian Arabic) uses the variety's code.

## The sentence store

- **One file per sentence glossed:** `texts/sentences/<code>-<gloss>/<hash>.json` with:
  - `v`: 1.
  - `s`: the sentence.
  - `chunks`: a list of `{fa, tr?, voc?, en, tl?, words?, doubt?}`, the same chunk record a video's caption holds
    (`annotations.json`), so the player's row draws it as it is. `doubt` is that chunk's stored doubt record
    (`glossing.json`'s `evidence.en.doubt`, dv 1), or absent; the quiet mark and the review door read it there, as on
    a book or a video. `chunks` may be empty.
  - `by`: `parseh`, `llm` or `person`, for the chunks.
  - `at`: when it was written.
  - `translation`: `{text, by}`, a machine translation of the whole sentence (`by` is the translator's name), or
    absent. A record may hold a translation and no chunks yet. A gloss written later fills `chunks` and keeps the
    `translation`, and a translation added later keeps the chunks.
  - `reviewed`: the REVIEWED mark, or absent.
- **The chunk division** is THE one door for "a text → its chunks": `texts.chunks(sentences, code, variety)`
  (`lib/texts.py`). It is the cut a book added and glossed by Parseh gets (`lib/draft.py` `_cut_all`, way `phrase`,
  sense groups): the analyzer's help where Settings → Linguistic analysis chose it, and a variety's own word lists.
  It runs on the computer when the sentence is glossed. Where that language has no word lists, the chunker gives one
  chunk a sentence.
- **Reused by its hash.** Before anything is glossed, every hash of the text is looked up in the store; only those
  not there are glossed. A sentence written by a person (`by: person`) is never written over by Parseh.
- **Kept until no source names it.** A sentence file is removed when no text and no dictionary entry names its hash.
  A computer does that tidy-up on its own copy, once a day. A device never removes one.

## How it syncs (docs/sync.md)

Both are new units. Both follow the **choice** rule, where the newest change wins and a change on one side beats its
deletion on the other, as `wordsent` does:

| what | unit | rule |
|---|---|---|
| a text: `texts/<key>/<id>.json` | `text:<key>/<id>` | choice; a change beats a deletion |
| a sentence glossed: `texts/sentences/<code>-<gloss>/<hash>.json` | `textsent:<code>-<gloss>/<hash>` | choice; a person's record beats Parseh's |

- A **Review later** flag on a text's chunk is the existing `later:<id>` unit. Its address is `text:<key>/<id>`
  with the sentence's hash and the chunk's index (`#<hash>.<j>`), so a flag stays on its sentence when the text
  around it is edited.
- A **word sent to the Words door** goes as it does from a book (`docs/words.md`, "From what you read"), with the
  sentence as its context.

## What a device may do

On another device (the app mode, and a device's browser on the mobile layer):

- **Write:** paste a text and keep it, change its language, edit its title, delete it, flag a chunk to Review
  later, send a word to the Words door. A text is the person's own small unit, as a sentence of their own in Words
  is: it is written on the device and synced.
- **Not itself:** gloss. The glossing is a `gloss` job of a0.7.0 (`docs/sync.md`, "Jobs") with
  `args = {"surface": "text", "key": <key>, "id": <id>}`, sent to a paired computer that has the pair (its
  capabilities' `gloss`). The sentence files come back by sync, and the page draws each one as it arrives. The page
  says the waiting in words: *Sent: waiting for a computer*, *on <computer>: 3 of 12 sentences*.
- **Make it a book:** also a job (`text-book`), since the book's draft is made on a computer
  (`lib/newbook.py`). The book comes back by sync, and the text stays.

On a computer, the same buttons run here when the pair is installed. Otherwise, with send on, they are sent like a
device's.

## What the Dictionary door uses (lib/texts.py)

A dictionary entry's example sentences are glossed and kept in the same store without a text on the shelf. The
seam, agreed with the Dictionary door's lane:

```python
import texts
texts.split(text) -> [[sentence, ...], ...]               # paragraphs of sentences, the draft's own cut
texts.chunks(sentences, code, variety=None) -> [[chunk, ...], ...]   # THE cut: as a book added and glossed by Parseh
texts.sentence_hash(code, gloss, s) -> "a1b2…"            # 20 hex
texts.sentence(code, gloss, s) -> record or None          # the store, by the hash
texts.keep_sentence(code, gloss, s, record, source)       # writes it; `source` = "dictionary:<entry id>" or "text:<key>/<id>"
texts.gloss_sentences(code, gloss, sentences, source) -> job or task id
                                                          # those not in the store, here (Parseh's engine) or as a
                                                          # `gloss` job with {"surface": "sentences", "code", "gloss",
                                                          # "sentences": [...], "source"}
texts.sources(code, gloss, hash) -> ["dictionary:…", "text:…"]   # who names it: the tidy-up keeps it while any does
```

- A dictionary entry names its sentences in its own file (the Dictionary door's), never in a text. The shelf lists
  only `texts/<key>/*.json`.
- `source` is kept in a small index beside the store (`texts/sentences/<code>-<gloss>/sources.json`, not synced:
  each computer works it out from its texts and entries).

## Every language of the registry

The paste box, the sentence cut, the chunker's division and the rows are written for every language in
`languages.json`. That means right-to-left scripts, readings over the words (Japanese, Chinese), Devanagari, and a
variety glossed as its own (Arabic dialects). A language with no dictionary on the computer still gets a text: its
sentences are cut, and each is glossed as one chunk with what the computer has. The page says why.
