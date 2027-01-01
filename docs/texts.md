# Texts: a short text pasted, glossed by Parseh (a0.8.7)

The **Texts** shelf is a home of its own beside Books and Videos. A text is something short a person pastes, such as
a message, a paragraph or a news item. Parseh glosses it and shows it the way the player shows captions: rows, or
chunks side by side. This page is the contract. The computer's pages and the Android app's pages are both built
against it, so it says what a text is, which files hold it, how it syncs, and what a device may do with it.

The **sentence store** under it is shared. A sentence glossed once is kept by its hash and reused wherever the same
sentence comes again: in another text, or in a dictionary entry's examples (the Dictionary door,
`docs/dictionary.md`). A dictionary entry is a source of sentences without being a text on the shelf.

## What a text is

- **One small JSON file** per text: `texts/<folder>/<id>.json`, where `<folder>` is the language's folder (`persian`,
  as books use it), and `<folder>-<variety>` for a variety (`arabic-egy`). `<id>` is 12 hex characters, random,
  made once.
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
    - `paras`: a list of paragraphs, each a list of **sentence hashes** in order, by the split of the day the file was
      written. What the page shows is cut anew (`texts.shown`).
  - Nothing glossed is in this file: the glosses are in the sentence store. A text of 30 sentences is under 4 KB.
- **The language** is guessed when the text is pasted (`texts.guess(text)`, below) and is always shown and
  changeable before the text is kept, and after. Changing it changes `code`/`variety`, recuts the sentences and
  asks again for those not glossed in the new pair.
- **The sentences** are cut by the rule a new book's draft uses for every language of the registry
  (`lib/draft.py` `paragraphs` and `sentences`): a blank line ends a paragraph, and a run of terminators ends a
  sentence. The terminators are the full stops of each script, the full-width ones included, and a lower-case
  letter, an initial or an abbreviation of the text's language keeps the sentence whole.
- **A text glossed when its sentences were cut otherwise** (`texts.shown`). A sentence is found by its words, so a
  change in where sentences end would hide the gloss kept for it. Up to a0.8.10 a short list of titles was all the
  abbreviations known; `texts.split_before` is that split, frozen.
  - Where not every sentence of today's split is glossed, and every one of that split is, the text is shown by that
    split: whole, with its corrections, counted as glossed. The two splits are never mixed in one text, and looking
    writes nothing.
  - *Gloss again* then glosses today's sentences, and the text changes over when all of them are glossed.
  - **A correction holds it.** Where a person or a review corrected a sentence that only the old split has, *Gloss again*
    glosses the text's other sentences as they are cut, and the correction stays in view. A corrected sentence that
    both splits have stays either way.
- **A sentence's hash** is `sha256` of `code:gloss:` plus the sentence with its spaces made single and its ends
  trimmed, cut to 20 hex characters. The hash names the pair, so the same Persian sentence glossed in English and in
  Italian is two records. A variety glossed in its own way (Egyptian Arabic) uses the variety's code.
- **What the key leaves out: a names list.** A gloss can depend on a list of names (a book's `names`, which glossing
  reads so that "Ali" is a name and not a word). Keyed by pair and sentence alone, two texts would share one record.
  So:
  - **A shared record is glossed with no names list.** Every dictionary entry uses only shared records, since an
    entry has no names list, and so does every text that has none, which is every text today.
  - **A text with a names list of its own** keeps its own records. They sit under a key that adds the list's digest:
    the hash is taken over `code:gloss:n=<first 12 hex of the sha256 of the sorted list>:` plus the sentence. A text
    whose list changes asks again for the sentences whose key changed. A text keeps only names a person gave by hand
    (`by_hand`, as a book's list does) while the names pass is being mended (core, 12-25), so it gets no list of its
    own unless a person makes one.

## The sentence store

- **One file per sentence glossed:** `texts/sentences/<code>-<gloss>/<hash>.json` with:
  - `v`: 1.
  - `s`: the sentence.
  - `chunks`: a list of `{fa, kana?, tr?, voc?, en, tl?, words?, doubt?}`, the same chunk record a video's caption holds
    (`annotations.json`), so the player's row draws it as it is. `doubt` is that chunk's stored doubt record
    (`glossing.json`'s `evidence.en.doubt`, dv 1), or absent; the quiet mark and the review door read it there, as on
    a book or a video. `chunks` may be empty.
  - `by`: `parseh`, `llm` or `person`, for the chunks.
  - `at`: when it was written.
  - `made`: what made the chunks, so that a record made by an older engine or a poorer install can be seen as such:
    - `levels`: the levels installed for the pair when it was glossed (`dictionary`, `analyzer`, `translator`,
      `chooser`, …; glosslevels' names);
    - `line`: glossjob's signature for the pair (the levels and the writing model in use);
    - `sources`: core's lexicon stamp, `glosslexicon.sources_stamp(code, gloss)`, which names the dictionaries, the
      rules version and the packs a word was compiled from.
  - `translation`: `{text, by}`, the whole sentence's translation (`by` is the translator's name), or absent.
    - **The engine writes it whenever a translator is installed** for the pair, because every page shows it above
      the chunks.
    - The Dictionary door's *Translate* writes it too.
    - A record may hold a translation and no chunks yet. A gloss written later fills `chunks` and keeps the
      `translation`, and a translation added later keeps the chunks.
  - `reviewed`: the REVIEWED mark, or absent.
- **The chunk division** is THE one door for "a text → its chunks": `texts.chunks(sentences, code, variety)`
  (`lib/texts.py`). It is the cut a book added and glossed by Parseh gets (`lib/draft.py` `_cut_all`, way `phrase`,
  sense groups): the analyzer's help where Settings → Linguistic analysis chose it, and a variety's own word lists.
  It runs on the computer when the sentence is glossed. Where that language has no word lists, the chunker gives one
  chunk a sentence. **`texts.gloss_sentences` calls it, and no caller cuts for itself:** not a page, not the
  Dictionary door, not a job. A sentence handed in is a sentence, and the store cuts it.
- **Gloss again.** A record is offered *Gloss again* where this install could now do better:
  - its `made.levels` lack a level installed now (a translator added, an analyzer installed);
  - or its `made.sources` differ from the stamp now (a dictionary rebuilt, the rules raised), since a recompiled
    word may differ;
  - or the text is shown by the split of a0.8.10 (above), and no correction holds it there.
  The page never shows a gloss made with no translator as if it were the engine's best. Where `made.levels` has no
  `translator`, the sentence's row says so in a line (*glossed with the dictionary alone*), and a gloss again is
  offered where a translator is now there. A record with no `made`, written before it existed, counts as made by an
  older engine.
- **Reused by its hash.** Before anything is glossed, every hash of the text is looked up in the store; only those
  not there are glossed. A sentence written by a person (`by: person`) is never written over by Parseh.
- **Kept until no source names it: one rule on every install.**
  - **Who counts:** each install counts the references on its own copy, from its texts (synced, so the same
    everywhere; a text names the sentences in its file, today's split's and a0.8.10's) and from its own dictionary entries' sentence lists (the Dictionary door's files; an entry may exist
    on one install only).
  - **When it goes:** a sentence that, counted there, no text and no entry has named for 30 days is removed from
    that install by its own tidy-up, once a day. The days give a text or an entry still on its way by sync time to
    arrive.
  - **Never by sync:** the tidy-up's removal is local and is not sent. A sentence file never leaves an install
    because another install removed it, and the deletion of a text by sync removes only the text. A sentence a
    dictionary entry still names stays.
  - A device runs the same tidy-up on its copy.

## How it syncs (docs/sync.md)

Both are new units. Both follow the **choice** rule, where the newest change wins and a change on one side beats its
deletion on the other, as `wordsent` does:

| what | unit | rule |
|---|---|---|
| a text: `texts/<key>/<id>.json` | `text:<key>/<id>` | choice; a change beats a deletion |
| a sentence glossed: `texts/sentences/<code>-<gloss>/<hash>.json` | `textsent:<code>-<gloss>/<hash>` | choice for a change (the newest wins; a person's record beats Parseh's); a removal is the tidy-up's, local, and never sent |

- A **Review later** flag on a text's chunk is the existing `later:<id>` unit. Its address is `text:<key>/<id>`
  with the sentence's hash and the chunk's index (`#<hash>.<j>`), so a flag stays on its sentence when the text
  around it is edited.
- A **word sent to the Words door** goes as it does from a book (`docs/words.md`, "From what you read"), with the
  sentence as its context.

## The pages and their doors (lib/textspage.py, lib/texts.js)

One page serves a computer's browser, another device's browser and the app: `/texts/` (the paste box and every
text kept) and `/texts/<folder>/<id>/` (one text). The hub has a Texts door beside Books and Videos. The doors are
open to every device let in, as the Words door's are:

| door | what it does |
|---|---|
| `GET /texts/api/list` | every text, with how many of its sentences are glossed |
| `POST /texts/api/guess` `{text}` | the language guessed (`texts.guess`), shown and changeable |
| `POST /texts/api/new` `{text, code, variety?, gloss, title?}` | keeps the text |
| `GET /texts/api/text?folder&id` | the text and each sentence's record, `better` where *Gloss again* could do better |
| `POST /texts/api/change` `{folder, id, text?, title?, code?, variety?, gloss?}` | a change, the language included |
| `POST /texts/api/delete` `{folder, id}` | deletes the text, on every device |
| `POST /texts/api/gloss` `{folder, id, again?}` | glosses here (a task), or answers 409 with the computers that can, and with `send_to` lends the `gloss` job (202) |
| `GET /texts/api/words?code&variety&chunk` | a chunk's words as written (`lookup.look_up`'s division), for the sheet |
| `GET /texts/api/task?id` | the task glossing here |

The page draws a sentence's translation above its chunks, and the chunks in **rows** (each over its gloss, as the
player shows captions) or **side by side** (a column each); the choice is kept in the browser. A chunk Parseh is
unsure of carries the quiet mark.

### A chunk, and the text as a whole

A chunk is tapped (or chosen with Enter) for its sheet: the chunk and its gloss, its vocabulary line, why Parseh was
not sure of it (where it was not), each of its words with *Open in the Dictionary*, and a button for each thing that may
be done with it.

- **Review later.** A flag of the kind `text` (`lib/later.js`, `lib/later.py`; `docs/sync.md`), kept and synced as
  every flag is. A flagged chunk wears the dotted line, and the ▶ on `/later/` opens the text on that chunk
  (`#later=<id>`), its sheet open.
- **Add to your words** (a0.8.11: a word's, no longer the chunk's). Each word's row has its own, beside *Open in the
  Dictionary*: the Words door's *Add a word* on that word, `/words/<code>-<gloss>/#add=<the word>`. The word under the
  finger (or the mouse) when the chunk was tapped is marked among them. A chunk of several words goes whole only by a
  button of its own, *Add the whole chunk to your words*.
- **Make it a book…** (on the text's tools). *Add a book* (`/books/add/?path=new&from=text`) with the language, the
  gloss, the title and the whole text as the first chapter, handed over once in `sessionStorage`
  (`parseh_book_from_text`); the person makes the book there with its own buttons, and the text stays on the shelf.
  On another device, *Add a book* is the same page and drafts the book there, as every device let in may.
- **Have an AI assistant review the glosses…**, the whole text's; and **Review a part…** (a0.8.11): the first sentence of
  the part is tapped and the last, in either order, and the review (`docs/glossing.md`, *The review by an AI assistant*)
  opens on them with the whole text beside it. The part is `{first, last}`, sentences counted from 0 over the whole text.

### A text another app shares

What is shared to the app as text arrives at the door for a chatbot's answers (`docs/chatbot-round-trip.md`, section 3).
Its page offers **Read it in Texts**: `/texts/?shared=<token>`, the paste box with the text in it and the language
guessed, for the person to see before *Keep it and gloss it*. Kept, it is claimed, so no page offers it as an answer;
until then it stays with what was shared.

## What the app must do itself

The pages serve the app as they serve a browser. Two things are the app's, written out in `docs/app.md`, "The
Texts shelf in the app":

- Back: `/texts/` is a top shelf, `/texts/<folder>/<id>/` goes back in history. The page takes Back first for an open
  chunk sheet.
- Come back from the background: `onResume` makes the page read the text again, so glosses that arrived by sync
  meanwhile are drawn.

## What a device may do

On another device (the app mode, and a device's browser on the mobile layer):

- **Write:** paste a text and keep it, change its language, edit its title, delete it, flag a chunk to Review
  later, send a word to the Words door. A text is the person's own small unit, as a sentence of their own in Words
  is: it is written on the device and synced.
- **Not itself:** gloss. The glossing is a `gloss` job of a0.7.0 (`docs/sync.md`, "Jobs") with
  `args = {"surface": "text", "code", "gloss", "variety"}` and the text's unit `text:<folder>/<id>`, sent to a
  paired computer that has the pair (its capabilities' `gloss`). The sentence files come back by sync, and the page draws each one as it arrives. The page
  says the waiting in words: *Sent: waiting for <computer>*, *Glossing on <computer> — 3 of 12 sentences*; where it runs is chosen before the press (`docs/sync.md`, *Where a job runs*), and the text says afterwards where it was glossed (`made_on`).
- **Make it a book:** *Add a book*, as above: every device let in may draft a book there, so no job is needed.

On a computer, the same buttons run here when the pair is installed. Otherwise, with send on, they are sent like a
device's.

## What the Dictionary door uses (lib/texts.py)

A dictionary entry's example sentences are glossed and kept in the same store without a text on the shelf. The
seam, agreed with the Dictionary door's lane:

```python
import texts
texts.split(text, code) -> [[sentence, ...], ...]               # paragraphs of sentences, the draft's own cut
texts.shown(text, code, gloss) -> (the same, "" | "before" | "held")   # the split the text is shown by
texts.to_gloss(text, code, gloss, again=False) -> [[sentence, ...], ...]   # what a press of Gloss acts on
texts.chunks(sentences, code, variety=None) -> [[chunk, ...], ...]   # THE cut: as a book added and glossed by Parseh
texts.sentence_hash(code, gloss, s) -> "a1b2…"            # 20 hex
texts.sentence(code, gloss, s) -> record or None          # the store, by the hash
texts.keep_sentence(code, gloss, s, record, source)       # writes it; `source` = "dictionary:<entry id>" or "text:<key>/<id>"
texts.gloss_sentences(code, gloss, sentences, source, variety=None, again=False) -> task id or None
                                                          # those not in the store, here (Parseh's engine); raises
                                                          # ValueError where it cannot, and the caller sends the
                                                          # `gloss` job {"surface": "sentences", "code", "gloss",
                                                          # "sentences": [...], "source", "again"?}.  again=True:
                                                          # those Parseh glossed too (never a person's), the old
                                                          # record standing until the new one is written
texts.here(code, gloss, variety=None) -> (levels, stamp, can)   # what this install glosses the pair with now
texts.better(code, gloss, record, variety=None, now=None) -> ["the dictionaries changed", ...]
                                                          # why Gloss again would do better; [] for none (a
                                                          # person's, not glossed, or a pair it cannot gloss here)
texts.name_sentences(code, gloss, hashes, source)        # an entry names these (refreshed when it is kept again)
texts.unname(code, gloss, source)                        # the entry is gone: it names nothing
texts.sources(code, gloss, hash) -> ["dictionary:…", "text:…"]   # who names it: the tidy-up keeps it while any does
texts.tidy(now=None) -> ["<code>-<gloss>/<hash>", ...]   # the daily tidy-up: what it removed here
```

- A dictionary entry names its sentences in its own file (the Dictionary door's), never in a text. The shelf lists
  only `texts/<key>/*.json`.
- `code` is the sentence's key code, `texts.code_of(code, variety)` (`ar.egy` for a variety).
- `source` is kept in a small index beside the store: `texts/sentences/<code>-<gloss>/sources.json`, holding
  `{"sources": {source: [hash, ...]}, "unnamed": {hash: since}}`. It is not synced: each install keeps its own.
  A text's sentences are counted from the texts themselves, never from the index.
- A text holds at most `texts.TEXT_MAX` (20,000) characters: longer, `new_text` and `change_text` refuse it in
  words that point to *Add a book*.
- `gloss_sentences` glosses one sentence per call to the engine, so a shared record never depends on the sentences
  asked with it. It answers None where every sentence is kept already, and raises where this computer cannot gloss
  the pair: the page then sends the `gloss` job.

## Every language of the registry

The paste box, the sentence cut, the chunker's division and the rows are written for every language in
`languages.json`. That means right-to-left scripts, readings over the words (Japanese, Chinese), Devanagari, and a
variety glossed as its own (Arabic dialects). A language with no dictionary on the computer still gets a text: its
sentences are cut, and each is glossed as one chunk with what the computer has. The page says why.
