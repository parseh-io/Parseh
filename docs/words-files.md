# The Words door's files: a backup for oneself, an export for other people (a0.8.11)

Two files that are never one with a tick: a **backup** holds everything the person did, how far each word is learned
included, and is of use to the same person only; an **export** holds what somebody else could use, and nothing about
learning. The code: `lib/wordsbackup.py`, `lib/wordsexport.py`, `lib/textsbackup.py` (the Texts shelf, in the backup of
everything), `lib/storeswap.py` (every write, all or none), `lib/wordskeep.py` with its `.js` and `.css` (the card, the
sheet, the export's page, the doors).

## What each holds

| Store (`words/<pair>/`) | Backup | Export |
| --- | --- | --- |
| `schedule/*.json`: answers, due dates, learning state | yes | never |
| the same file's `added`: a word put in by hand, its meaning chosen or typed | yes | the word and its meaning; the sentence it was added with only when ticked |
| `sets/*.json`, `sets/<id>/*.json` | yes | the name, the words in order, their typed meanings |
| `sentences/*.json` | yes | the two texts, the words tied, their meanings, the credit |
| `meanings/*.json`: the pack's meanings corrected (`lib/wordfixes.py`), and those read and kept or taken back | yes | those corrected or dropped: the word, what the pack says, what it says now, why |
| `pair.json`: settings, the placement marker, a reset's mark | yes | never |
| `blocked.json`: sentences flagged as bad | yes | never |
| `undo/*.json`: forgotten words and resets that can be brought back | yes | never |
| `here.json`: this computer's own mark | yes | never |
| `corpus/<pair>.words.db` and everything fetched or built | never: the manifest names the packs that were there | never |

`wordsbackup.STORES` is the one table of the first column. `tests/smart/fn/words-backup.py` fails when
`lib/syncunits.py` has a kind of the door that no row names.

An export never holds a date of study, an id of the computer, a setting, or the name of a book or a video: only the
fields named in `wordsexport` (`SENT_FIELDS`, `LINK_FIELDS`, `WORD_FIELDS`, `MEAN_FIELDS`, `CREDIT_FIELDS`) are written, so a field a
later Parseh adds to a store does not leave by itself. The day is in it, never the hour (the zip's own times included).

## The backup: `parseh-words-backup/1`

A zip, `parseh-words-backup-<day>-<hour>.zip`:

- `parseh-words-backup.json`, the manifest: `format`, `software`, `version` (Parseh's), `words_format` (`wordstore`'s), `exported`
  (local time with its offset), `pairs` (each pair's numbers and when its practice pack was built, if there was one), `files` (every member with its
  `sha256` and `size`), `notes` (what was left out because it could not be read).
- `<pair>/…`: the files of the table, byte for byte.

Putting it back is two buttons, each its own act:

- **Add what is missing.** What is here does not change. A word is missing when it has no schedule here; a word that is
  here and never answered takes the backup's answers, and keeps the meaning typed here and the choice made here. A set of the same name gets the words it lacks; a sentence is the
  same one when its two texts are.
- **Put back as it was on <day>.** The pairs become the backup's, and what it has not goes. What was here is first
  saved as a backup in `words/saved/`, and the card lists them: save one, or put it back. They are numbered
  (`parseh-words-before-<n>-<day>-<hour>.zip`) and the five last made are kept, by the number: a clock set back changes
  nothing. An older one goes only once the backup is put back; a press that failed leaves no copy, and one that holds
  what the last copy holds makes no other.
  Before it is pressed the sheet says it in numbers: the words studied here and in the backup, how many are not in the
  backup and go, how many were answered here since. It says that each paired computer follows at its next sync, and
  asks them (`file-partners`, `syncrules.newer_there`) whether one has learned something newer: that learning stays as
  it is there, and comes here at the next sync. The button waits for their answer, a few seconds at most; one that cannot be asked is named.

## The export: `parseh-words-export/1`

A zip, `parseh-words-<pair>-<yyyymmdd>.zip`, of one pair:

- `parseh-words-export.json`: `format`, `software`, `version`, `exported` (a day), `pair` (codes and names), `files`.
- `words.json`: `{"sentences": […], "sets": [{"name", "words": […]}], "words": […], "meanings": […]}`. A list
  that is missing is an empty one.

Taking it in asks nothing, because the rule decides: what is not here is added, nothing here is overwritten or
deleted, and what is here already is counted and said. A set of the same name (whatever its capitals) gets the words it
lacks. Words in no set go in the set **Words from others** and wait there: nobody's list fills another person's next
session. A sentence whose word or meaning the pack here does not have comes in marked **needs a look**. A
corrected meaning is added beside the pack, never in it, unless the same meaning was already judged here (a correction
taken back here stays taken back). The same file
twice adds nothing, and two computers of one person give the same things the same ids.

### Credits and licences

- A sentence that is word for word a collection's in the practice pack here goes with its credit and its licence, and
  keeps them on the other side: in the list, under an exercise, and in an export made from there. `of` says what is the
  collection's: `"both"`, or `"sentence"` when the translation is the person's own. Without a pack here Parseh cannot
  tell, and the page says so before the file is made.
- A sentence of a book or a video goes with nobody's name; the page says it may be one.
- **A source with `"derive": false`** (`owndict.whole_only`, the one test; zh.moe today) gives nothing: no thing that
  names it in any field, no sentence glossed from one of its entries, no meaning or correction that is a piece of an entry. An entry
  whole and unchanged with its credit would be allowed, but the door keeps none, so nothing of it is ever written. The
  Texts' backup leaves such a sentence's gloss out likewise. What is left out is counted on the page.

## Both

- **Checked whole before anything is written**: every member by its checksum, every file by its shape and its name (a
  name that is no place in the store is refused). A newer `format` is refused in words ("a newer Parseh made it"); so is
  an export of a language this Parseh does not have. A backup's pair of such a language is put back and waits for it.
- **What Parseh writes, Parseh reads.** The limits (2 GB unpacked, 500,000 files; 50,000 things in an export) stand
  where a file is made and where it is read (`wordsbackup.fits`), and no single file of a list has one of its own. What an
  export's reader would refuse is left out as it is made, and named.
- **One rule for names** (`storeswap.safe`), for every file of every backup: no drive, no step up, no hidden file, no
  backslash or colon, whatever the system. A file of the card store or a review whose name breaks it is left out of the
  backup of everything and said.
- **All or none** (`storeswap.apply`; the Words, an export taken in, Texts, `dictionary/`, `review/`). The new files and
  copies of the old ones are written and flushed in `<store>/.swap-<id>/`, then a journal (each file's checksum before
  and after), then each is put in place, one rename a file; the journal goes last. An error on the way puts back what was
  there at once; a Parseh ended in between does it at its next start (`recover`), or as the next backup is put in
  (`ready`).
  - *Nothing another hand wrote is replaced.* A file that is no longer what the plan was made from stops the change. Going
    back, only a file that is what the change put there is touched: one that is as it was is left alone, and one that is
    neither was written since (a word answered), and stays. What was there before it is then kept in
    `<store>/.before-<id>/`.
  - *A file that cannot go back* (its folder refuses it) stops none of the others. It is named on the sheet and, until it
    is back, on the card (`file-state`'s `stuck`); it alone stays in the journal, each start tries again, and no other
    backup is put in over it. Words are studied meanwhile as ever.
  - *One at a time, for every Parseh on the folder* (`lib/onewriter.py`). Whoever puts something in holds the store's own
    lock from reading what is here to the end: every pair's for the Words, `texts/.texts.lock`,
    `dictionary/.dictionary.lock`; and `<store>/.swap.lock` inside it. So does the sync for each word and text it
    writes (`synclock.sync_write`), and a start that looks for something to undo.
- **A file here that cannot be read** is in no copy and no backup, and is never lost: it stays where it is, or, where the
  file put in has one of its name, beside it as `<name>.damaged-<day>-<hour>` (`lib/storeguard.py`'s name). The sheet
  names it before and after; the card says what the last backup made here left out.
- **Ordinary changes for the sync** (docs/sync.md, "A backup put back, an export taken in").
- **No pack is needed**, and any device that may study may do both: the files hold data, never a program. In the app a
  file is saved by `ParsehBridge.saveUrl` and chosen by `pickFile`.

## In the backup of everything

`lib/wholebackup.py` holds `words.zip` (a Words backup) and `texts.zip` among its parts, named in the manifest's `more`:
an older Parseh loads the parts it knows and ignores them. Each part goes in whole or not at all, one after the other: a load that is cut has the parts it
had finished, and goes on with the rest. A transcript and a draft are each a thing of its own. Loading it adds what is missing; with **Replace** the Words
are put back as they were, what was here being saved first. `texts.zip` is `parseh-texts-backup/1`
(`parseh-texts-backup.json`, then `<language>/<id>.json` and `sentences/<pair>/<id>.json`): a text that is here is kept
unless **Replace**, and a person's own gloss of a sentence is never written over by Parseh's.

Four more stores have no backup of their own and are parts of this one (a0.8.11, `lib/otherstores.py`), each left out
when it is empty. Each is a zip, `parseh-personal-backup/1`: `parseh-personal-backup.json` (`format`, `part`,
`software`, `version`, `exported`, `notes`, `files` and, for big ones, `media`, each with its `sha256` and `size`), then
the files. Each is checked before anything of it is written; what is here is kept and named, unless **Replace**.

| Part | It holds | Not in it |
| --- | --- | --- |
| `dictionary.zip` | `<language>/<entry>.json` of `dictionary/`: what was translated and glossed of each entry, put together text by text with what is here | anything of an online dictionary, whose text stays on the computer that fetched it; anything of a dictionary never derived from |
| `reviews.zip` | `review/<name>/`: what an AI assistant was asked, answered and changed. One of a book or a video is carried by its place on the shelf (`reviews` in the list) and filed under that folder's name here; its `REVIEW.md` names the folder here | one whose book or video is not on the shelf (said on both sides); those of the entries above |
| `transcripts.zip` | each transcript that waits for its review, with its film (`films/<id>/<name>`) or the sound recorded (`sound/<id>.pcm`), as a video's backup has its film. A film that is where it was is used from there; else it waits in `youtube/videos/.incoming/` for as long as its transcript does (`filmkind._pinned`) | one made for another device; one whose film was moved or changed, which cannot go on here either |
| `drafts.zip` | `drafts.json`: what was being typed in the app. Put back as if just typed; none of this device's is pushed out | |

The sentences of an online dictionary's entries are left out of `texts.zip` likewise, unless a text holds them too.

**Every store is in one of two lists** in `lib/wholebackup.py`: `HOLDS` says its part, `LEFT_OUT` (with
`configbackup.LEFT_OUT`) why it is in none. The manifest's `left_out` and **Settings → Backups** say the second.
`tests/smart/fn/words-everything.py` fails on a store found in the code, in `release.CONTENT` or in `.gitignore` that is
in neither.

## The doors (`lib/wordskeep.py`)

`GET /words/api/backup` (the file), `file-state` (the card: also `stuck` and `left_out`), `file-partners` (what each paired
computer has newer), `file-saved?name`, `export-list?code&gloss`,
`export-file?token`; `POST file-look` (the file as the body: what it is and what it would do; held for an hour under a
token), `file-look-saved {name}`, `file-do {token, do: "add" | "put-back" | "take-in"}`, `export-make {code, gloss,
sentences, sets, words, meanings, said}`.
