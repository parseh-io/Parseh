# Sync between computers: the contract

From a0.7.0 several Parseh may keep one shelf: every computer with a full install
holds its own copy and works alone, and paired installs bring each other up to date,
peer to peer, when both are on and can reach each other. This page is the contract
that sync is built on. It lists every store Parseh writes, which unit each one
is, which rule each unit follows, and which settings follow the person and which
stay with the device. It also gives the programming interfaces of the foundations
(lane W0) that the other lanes build on: pairing and transport (A), the exchange
(B), the rules (C), jobs (D) and the pages (E).

Parseh has **one user**. Two computers editing the same thing at the same time is a
mistake, not a way of working, so sync never merges two versions. It makes sure
nothing is lost without a word. It asks only when both sides really changed, and it
always leaves a way back to what a choice threw away.

## The rules

| rule | for | what happens |
|---|---|---|
| **choice** | most units | Changed on one side: the change goes everywhere, with no question. Changed on both sides since they last agreed: the **newest change wins** (by when each was made, whenever its change log heard of it, equal times by the larger hash), never asked (a0.8.0). Nothing is merged. The version replaced is kept for a day and given back as a diff file, with one line under **Settled by sync**. |
| **progress** | an exercise's schedule | Never asked. Exercises studied on different computers simply combine. When the same exercise was studied on both, the state with the newest latest answer wins, judged by the answers' own times. |
| **latest** | a reading place | Never asked. The place set last wins. The reader already asks whether to jump to another device's place. |
| **additions** | an entry of a list | Each side gets the other's: a clip, a Review-later flag, an Anki card, the notes the Anki store has seen. |
| **immutable** | media nobody edits | Named by the hash of its content and copied whole. It cannot conflict. |
| **build** | a book's reader and PDF, a document's or a note's PDF, the drawings of LaTeX blocks | Never asked. Each build records the source it was made from, and travels with that source: a partner's build is taken when it was made from the source this computer has now and this computer's own is missing or was made from another. |

The same three rules apply to every unit, whatever its rule above:

- **A deletion is chosen where it is made, and never asked after** (a0.8.0).
  With a partner, the delete box offers **Delete on every device** (a tombstone
  that every partner takes at its next sync, unasked) and **Remove from this
  device only** (`remove_here`, refused in words when `can_remove` says no).
  A deck is ONE deletion. Deleted on one side and edited (or studied) on the
  other: **the edit wins**, and the whole thing comes back everywhere
  (`syncexchange.comeback`), with one line per book, video, document or deck.
- **Every version sync replaces or deletes is kept for one day.** This covers an
  incoming change, a newer version from the other side, a deletion and "make
  identical".
- **A unit open in an editor is never written by sync,** and a unit that sync is
  writing cannot be opened in an editor.

**Never synced:** caches, `.tmp`, runtimes, models, dictionaries, the working
files of a build (LaTeX's `.aux`, `.log`, a document's staged fonts and pictures),
and this device's own settings. **Builds travel** (lane G, below): a computer
without LaTeX, and a phone, read what another computer built. One exception to
dictionaries, asked and never synced: a dictionary in its own language may be
copied from a paired computer by a person's press of "Get it from <computer>"
(a0.8.7, docs/dictionary.md "A copy from a paired computer").

## The inventory

The rows below were found by reading the code's write paths (`os.replace`,
`open(…, "w")`, `storeguard`, `pathlock`, `rmtree`, `unlink`) on 2026-11-24, at
a0.7.0's opening (`c21ca0f`). The column "kind · id" is the unit's kind and its
id in `lib/syncunits.py`. Ids name a unit by its place on the shelf and never by
a path on one disk, so two installs call the same thing by the same name.

### Books: `books/<language folder>/<slug>/`

| store | written by | unit (kind · id) | rule |
|---|---|---|---|
| the source: `main.tex`, the chapters' `.tex`, `book.json`, `reading.json`, `timings.json`, `review-corrections.json`, `making.json`, `ASKS.md` / `NOTES.md` / `AGENTS.md` / `CLAUDE.md`, `original/`, `annot/`, `source/`, the recording and transcripts in `audio/` | `lib/texwrite.py` `_write`, `lib/structure.py`, `lib/bookmeta.py`, `lib/draft.py`, `lib/reading.py` `save`, `lib/making.py`, `lib/timestamp.py` (a subprocess), and `serve.py` (`set_book_meta`, `set_variety`, `_subtimes`, `_save`, the narration routes) | **the book's source, together** · `book:<folder>/<slug>` | choice |
| a note: `markdown/<language>/<id>/` (`source.md`, `meta.json`, `images/`, `audio/`) | the studio store, through `markdown/app/notes.py` | `note:book/<folder>/<slug>/<language>/<id>` | choice |
| built: `reader/` and the `*.pdf` at the top, with `.built-from.json` (the source each was built from); a note's `build/*.pdf\|.tex\|.html` | tex2html, `lib/bookbuild.py`, a lent build (`lib/syncjobs.py`) | the book's (or the note's) build, beside its source | build |
| built, not carried: LaTeX's other output files at the top (`.aux`, `.log`, …), `review.json`, `review.html` | `build.sh`, `lib/timestamp.py` | — | never (working files of a build) |
| hidden: `.reader-key`, `.reader-turn`, `.build-key`, `.claude/`, `.agents/`, the `*.tmp` and `*.part` files | the builds, `lib/making.py` (an agent's skills) | — | never |
| `books/.trash/` | `lib/books.py` `trash` | — | never (a deletion travels as a tombstone) |

### Videos: `youtube/videos/<language folder>/<id>/`

| store | written by | unit | rule |
|---|---|---|---|
| **the video's own edited files, together:** `video.json`, `annotations.json` (the glosses and chunks), `transcript.txt`, `wordtimes.json`, the film `media.<ext>` and `media-orig.<ext>` | `youtube/lib/ytpages.py` `edit_meta` and add, `annwrite.write`, `captimes.move`, `reflow._commit`, `wordtimes._write`, `filmdoor.receive`, `filmkind`, `serve.py` `set_variety`, `vidlang.change` (the folder renamed: a move, below) | `video:<folder>/<id>` | choice |
| a note: `markdown/<language>/<id>/` | the studio store; `captimes._move_notes` rewrites a note's `source.md` directly | `note:video/<folder>/<id>/<language>/<id>` | choice |
| `waveform.json`, `parts/` (an older layout) | `wavefile.write` | — | never (it is rebuilt from the media) |
| `<folder>/.pending-transcriptions/`, `.waveforms/`, `.words/`, `.incoming/`, `.staging-*`, `.trash/` | `lib/asrpending.py`, `wavefile`, `wordtimes`, `filmkind`, `ytpages` | — | never (working files of this device) |

### The studio: `markdown/library/<language folder>/<id>/`

| store | written by | unit | rule |
|---|---|---|---|
| **a studio document:** `source.md`, `meta.json`, `images/`, `audio/` (and the older `_prompt.md`) | `markdown/app/store.py`: `_create`, `_save_text`, `_write_source`, `_write_meta`, `save_image`, `save_audio`, `delete_audio`, `_copy_in`, `import_library`, `delete` | `doc:<folder>/<id>` (`doc:<id>` for a document from before languages, sitting directly in `library/`) | choice |
| `build/main.pdf`, `build/main.tex` (and any `build/*.html`), with `.built-from.json` | `markdown/app/server.py` `build_pdf` | the document's build | build |
| the rest of `build/` (staged fonts, pictures, drawings, LaTeX's working files), `.seeded-*` | `build_pdf`, `seed_example` | — | never |
| `markdown/open/<session>/` (a file opened from the computer) | `markdown/app/openfile.py` | — | never (a working copy of this device) |
| `markdown/latex/` (the drawings of the LaTeX blocks): `<key>.svg\|.pdf\|.json\|.tex\|.log`, filed by content in `.content/` | `lib/latexdraw.py`, `lib/latexbatch.py` | a drawing, by its content key | build (taken only by a computer that cannot compile it) |
| `markdown/latex/owners.json`, `.preview/`, `.batch/`, `*.fail.json` | `lib/latexdraw.py` | — | never (this computer's bookkeeping) |

### The decks: `exercises/<language folder>/<deck>/`

| store | written by | unit | rule |
|---|---|---|---|
| `deck.json` | `markdown/app/decks.py` `_write_json` / `_write_bytes` | **a deck's options** · `deck:<folder>/<deck>` | choice |
| `items/<id>.json` **and the pictures and recordings it names** (`images/`, `audio/`) | `decks.add_item`, `update_item`; `_remove` unlinks it | **a deck's exercise** · `item:<folder>/<deck>/<id>` | choice |
| `schedule/<id>.json` | the answers (`srs`, through `decks`) | **an exercise's progress** · `progress:<folder>/<deck>/<id>` | progress |
| a picture or recording that no exercise names | `decks` | `deckfile:<folder>/<deck>/images/<name>` | immutable |
| `checkout.json` | `decks` (the phone's checkout) | — | never (this device's) |
| `exercises/.trash/` | `decks._to_trash` | — | never |

### The clip tray, Review later, the Anki store

| store | written by | unit | rule |
|---|---|---|---|
| `clips/<name>` with `clips/<name>.json` | `lib/clips.py` `_place`, `_write_json`, `delete` | `clip:<name>` | additions (a deletion goes everywhere unasked) |
| Review later: `later.items.<id>` inside `config/prefs.json` | `lib/later.py` `apply_ops`, through `prefs._write` | `later:<id>` | additions (it already keeps tombstones for 90 days) |
| `youtube/anki/<folder>/<deck>/deck.json` | `youtube/lib/anki_store.py` `write_json` | `ankideck:<folder>/<deck>` | choice |
| `…/cards/<id>.json` | `anki_store.add_card`; `sync_apkg.retire_card` moves a card to `deleted/` and `unretire` moves it back | `card:<folder>/<deck>/<id>` | additions |
| `…/media/<file>` | `import_apkg.extract_media`, the card writers | `ankimedia:<folder>/<deck>/<file>` | immutable |
| `youtube/anki/notetypes.json` | `youtube/lib/notetypes.py` `capture` | `ankinotetypes:` | choice |
| `youtube/anki/seen.json` (the notes ever seen in Anki) | `sync_apkg.save_seen` | `ankiseen:` | additions (a union) |
| `…/deleted/`, `youtube/anki/inbox/`, `youtube/anki/build/` | `sync_apkg`, the upload routes, `anki_export.build_deck` | — | never (a retired card travels as the card's tombstone) |

**Review later's three kinds** (a0.7.1). A flag is of the kind `book`, `video` or `outside`: an entry another app
sent (`docs/later-exchange.md`; ref `@<the sender's id>`, id `later:outside:@<id>:<hash>`). All three are the same
unit, `later:<id>`, by the same rule, and every flag may carry `sentenceEn`. The app's inbox, where Android's share
sheet leaves those files (`PARSEH_APP_INBOX`, `docs/app.md`), is outside the tree and never syncs: what syncs is the
flags made from it.

**A fourth kind, `text`** (a0.8.7, `docs/texts.md`): a chunk of a text of the Texts shelf, ref the text's page
`/texts/<folder>/<id>/`, `where` {`h` the sentence's hash, `j` the chunk's index}. The same unit `later:<id>` by the
same rule; an older partner keeps it as an entry it cannot read, as below.

**What an older partner receives.** Sync writes a flag into `config/prefs.json` as its value
(`syncexchange._apply` → `synckeep._set_key`); it never asks the receiver's `lib/later.py`, so an a0.7.0 partner,
whose `later.clean_record` refuses the kind `outside`, never has the chance to refuse it, and nothing fails. There
it is an entry that Parseh cannot read (`later._sound`): never shown, never counted, never dropped by its tidying,
and kept when that Parseh writes the file for a flag of its own; the sync that brought it does not fail. So outside
flags, and `sentenceEn` on book and video flags, are sent to every partner, whatever its protocol: left out for an
older one, they could never reach the devices beyond it. An a0.7.1 device in the middle hands them on unchanged
(`tests/test_later_receive.py`, `Sync`, runs that path with a0.7.0's own `lib/later.py` on the middle install); an
a0.7.0 one does not hand on any config unit it only received (the next paragraph).

**A config unit handed on (fixed in a0.7.1).** Until a0.7.1, `synclog.adopt` kept a unit first heard of from a
partner without its key, so a setting, a place or a Review later flag that a device had only *received* was later
rebuilt as a file-made unit at `config/prefs.json`, found empty, and recorded as deleted: the next partner took it as
a deletion, and the deletion travelled back. `adopt` now takes the key from where the unit lives, and `synclog._unit`
repairs a row an older `adopt` left without one. An a0.7.0 computer still has the fault: what it only received from
one partner it hands to another as deleted. Until a0.8.0 the partner the thing came from was asked about that
deletion; since a0.8.0 that partner's version, changed there since, wins and comes back (a deletion meeting an edit),
and an untouched one is deleted there too.

### The Words door: `words/<code>-<gloss>/` (a0.8.0)

| store | written by | unit | rule |
|---|---|---|---|
| `schedule/<file>.json` (one word or one sense; the file is the key percent-encoded, `cane%7Cdog.json`) | `lib/wordstore.py` (every answer at once, a split, a merge, adding by hand) | **a word's progress in Words** · `wordprog:<pair>/<file>` | progress (the newest answer; between equal answers the newer rest, split or bring-forward) |
| `pair.json` (the pair's settings, the placement marker) | `wordstore.set_settings`, `placement_done` | **a pair's settings in Words** · `wordpair:<pair>` | choice |
| `blocked.json` (the sentences flagged as bad) | `wordstore.block` | **the sentences flagged as bad in Words** · `wordblock:<pair>` | additions, a union never asked (not even a deletion) |
| `sets/<id>.json` (a set of your own: its name; a0.8.4) | `wordstore.make_set`, `rename_set`, `delete_set` | **a set of your own in Words** · `wordset:<pair>/<id>` | choice (the newest name wins); its deletion against a word put in it on the other side brings the set back whole |
| `sets/<id>/<file>.json` (a word in a set, the order it was put in) | `wordstore.put_in_set`, `remove_from_set` | **a word in a set of your own in Words** · `wordsetword:<pair>/<id>/<file>` | choice; a removal is a deletion every partner takes; owned by its set (`owner_of`) |
| `sentences/<id>.json` (a sentence of your own, its translation and its words' ties; a0.8.5) | `lib/wordsentences.py` `save`, `delete`, `delete_all` | **a sentence of your own in Words** · `wordsent:<pair>/<id>` | choice (the newest change wins); a change on one side beats its deletion on the other |
| `meanings/<file>.json` (a meaning of the pack an AI assistant's review corrected or kept, or the correction taken back; a0.8.11) | `lib/wordfixes.py` `save`, `take_back` | **a corrected meaning in Words** · `wordmean:<pair>/<file>` | choice (the newest change wins); taking a correction back is a state of the file, never its deletion |
| anything else in a pair's folder | — | — | never |
| `corpus/<pair>.words.db` (the practice pack) | `lib/wordpack.py` on a computer only | no unit | carried from a computer to a device or another computer beside the change log, as builds are ("Practice packs ride the pull", below) |

Titles name the word, never the file: "Words, Italian–English: cane (dog)". docs/words.md "Sync" says why a
word rested by a split on one device and answered on another loses nothing.

#### Sets of your own (a0.8.4)

docs/words.md "Sets of your own" says what the person sees. A set's name is its `wordset` unit, each word put in
it a `wordsetword` unit: words put in on either side are additions of new units, so both sides' words meet; a word
taken out is a tombstone the partner takes; a rename is a change of the set's unit, the newest wins; a deletion of
the set deletes its units, an ordinary change the partner takes. A set deleted on one side while a word was put in
on the other comes back whole on both (`wordset` is one of `COME_BACK_ROOTS`, its words owned by it), its name
with it. "On this device only" for a deletion is `change_quietly`, as for a forgotten word. A typed word that waits
in a set travels as any schedule (`added.set`). Tested through the real exchange in
`tests/test_sync_words_sets.py`.

#### Your own sentences (a0.8.5)

docs/words.md "Your own sentences" says what the person sees. A sentence is one file and one `wordsent` unit: an
edit is a change of it, the newest wins; a deletion is an ordinary change the partner takes, and a deletion on one side
against an edit on the other keeps the edited sentence (`syncrules.on_deletion`). **Delete all…** is one deletion a
sentence. "On this device only" is `change_quietly`, as for a set. A word of his own a sentence added travels as any
schedule. The title names the sentence: "Words, Italian–English: your sentence «Il cane dorme sul divano.»" (60
characters at most). Tested through the real exchange in `tests/test_sync_words_sentences.py`.

#### A corrected meaning (a0.8.11)

docs/words.md "A meaning corrected" says what the person sees. The pack is no unit, so a correction is kept beside it,
a file a meaning, named by the word's key and the meaning as the pack folds it: every install that has the word with
that meaning shows the correction, whoever built its pack. The title names the word and what it says now: "Words,
Hindi–English: the meaning of धरना (to put)". An older Parseh has no such unit: it keeps nothing of it and shows the pack's.

#### A reset, a forgotten word, and bringing them back (a0.8.4)

docs/words.md "Your words, forgetting a word, resetting a pair" says what the person sees; here, what travels.
Tested through the real exchange between two installs in `tests/test_sync_words_reset.py`.

- **A reset or a forgotten word, on every device, is deletions.** `wordstore.reset` and `wordstore.forget` delete
  schedule files (a word added by hand and waiting is rewritten, its answers gone), each an ordinary change of its
  `wordprog` unit: the partner takes the tombstone as it takes any deletion of a unit it has not changed since. A
  reset also takes the placement marker out of `pair.json` and writes there `reset: {id, at, until, by}`, a
  change of the `wordpair` unit like any setting, so the partner's pair's page can say "Reset on <device> on
  13 Dec; it can be undone there". `blocked.json` is not touched.
- **A word studied after the reset comes back.** A word answered on the partner after the reset is a change that
  is ahead of the deletion, so it travels back to the device that reset; answered there before the deletion
  arrived, it is an edit meeting a deletion, and the edit wins (`syncexchange.comeback`).
- **The copy for bringing back never travels.** It is `words/<pair>/undo/<id>.json`, "anything else in a pair's
  folder", on the device where the reset or the forgetting was done; it expires by itself after
  `wordstore.UNDO_DAYS` (30) days.
- **Bringing back wins over the tombstones on every device.** `wordstore.bring_back` writes the files as they were,
  each a new change on top of the deletion its unit's log already holds, so every partner, which took the
  deletion, takes the file back as the newer version. A word that has a schedule with an answer now (studied again
  here or on a partner since) is left as it is. The placement marker comes back, and the `reset` mark goes, as a
  change of `pair.json`, unless a placement test was taken since.

#### A backup put back, an export taken in (a0.8.11)

docs/words-files.md. Both write the door's own files and touch them, so each is an ordinary change of its unit: a word
the backup brings back is a change of its `wordprog`, one it has not is a deletion, and the partner takes either as it
takes any change of a unit it has not changed since. A word answered on the partner since the two last agreed keeps
that answer (the newest answer wins), and the page says so before the button is pressed. Two computers of one person
that take in the same export write the same files by the same names (ids are made from what a thing is). What was there
before a put-back, `words/saved/*.zip`, is no unit: it stays where it was made. What sync brings while a backup is
put back waits for it, and is then judged against what the backup left. Tested in `tests/smart/fn/words-backup.py` and
`words-restore.py`.

#### On this device only, for a word or a pair (a0.8.4)

The person may forget a word, or reset the pair, here only, with the partners keeping theirs
(`syncexchange.change_quietly(uids, do)`). It is the one write of the door that is meant not to travel, and it
does so without a rule of its own:

- **Settled quietly.** Under every unit's write lock, `do()` deletes (or rewrites) the files, then
  `synclog.settle_quietly(uid)` records the new state with the unit's **existing** version vector, unbumped (op
  `quiet`). A partner compares vectors: the same vector is nothing to do, both ways, so the partner keeps its
  version and this device keeps its deletion.
- **A later change travels.** Studied on a partner later, the word's vector is ahead of this one's: it comes back
  here. Studied again here, this device's new start is ahead of the partner's: it travels as any change does (the
  newest answer, the progress rule).
- **Only when everything is agreed** (`syncexchange.quiet_ok`). Settling quietly is right only for a unit every
  partner holds at the very vector this device has; a change made here that has not reached a partner yet would be
  lost to it. So the box first syncs with the partners that answer, then offers "on this device only" only if no
  unit is pending or agreed at an older hash; otherwise it says why ("a change made here has not reached Laptop
  yet: sync first") and offers "on every device" alone.
- **A pair reset here only** leaves `pair.json` alone (rewriting it would travel) and hides the placement marker
  here instead: `words/<pair>/here.json` (never a unit) holds `reset_at`, and `wordstore.placement_rank` counts no
  marker placed before it. A placement test taken later counts here, and travels.

### The Texts shelf: `texts/` (a0.8.7)

docs/texts.md is the contract.

| store | written by | unit | rule |
|---|---|---|---|
| `<folder>/<id>.json` (a text: its words and its sentences' hashes) | `lib/texts.py` `new_text`, `change_text`, `delete_text` | **a text on the Texts shelf** · `text:<folder>/<id>` | choice (the newest change wins); a change on one side beats its deletion on the other |
| `sentences/<code>-<gloss>/<hash>.json` (a sentence glossed, its translation) | `texts.keep_sentence` | **a sentence glossed, in the sentence store** · `textsent:<code>-<gloss>/<hash>` | choice; a removal by the tidy-up is never sent |
| `sentences/<code>-<gloss>/sources.json` (who names each sentence) and anything else | `texts` | — | never |

**The tidy-up's removal is local.** The daily tidy-up removes a sentence that nothing has named for 30 days. It
removes the file while sync holds the unit (`synclock.sync_write`), and `synclog.drop_here` drops the unit's row
with no tombstone (`texts.remove_here`). So a partner never hears of it, and a partner that still holds the sentence
may send it back. The title names the text, or the sentence: "Texts: «…»", "Texts, Italian–English: the sentence
«Sono qui.»". Tested through the real exchange in `tests/test_sync_texts.py`.

### Settings: `config/*.json`, key by key

**Personal** settings follow the person, one key at a time, as units. **This
device's** settings never sync. Settings a page keeps in the browser are this
device's by construction, because they never reach the server: the zoom, which
levels are open, the side-by-side layout, a page's own theme switch.

| file | key | label | unit | rule |
|---|---|---|---|---|
| `prefs.json` (`lib/prefs.py`, through `storeguard`) | `settings.bk_rate`, `bk_gap`, `bk_skip`, `bk_stopbnd`, `bk_cont`, `parseh_theme` | personal | `setting:<key>` | choice (only the value is compared, not its `at` or `by`) |
| | `settings.bk_lvl:<language>:<level>` (a level's name) | personal | `setting:bk_lvl:…` | choice |
| | any other key under `settings` | — | — | `prefs` refuses to write such keys |
| | `places.<reader path>` | personal | `place:<path>` | latest |
| | `later.items.<id>` | personal | `later:<id>` | additions |
| `prompts.json` (`lib/prompts.py`) | `prompts[]`, one per `id` | personal | `prompt:<id>` | choice |
| | `moved` | personal | `setting:prompts.moved` | choice |
| | `unread` (rows this install could not read) | this device's | — | never |
| `latex.json` (`lib/latexthemes.py`) | `themes[]`, one per `name` | personal | `latextheme:<name>` | choice |
| | `default`, `timeout` | personal | `setting:latex.default`, `setting:latex.timeout` | choice |
| | `format` | the file's own | — | — |
| `analysis.json` (`lib/analysisconfig.py`) | `lookup`, `chunking`, `evidence` | personal (a choice for an analyzer this computer does not have falls back, as it already does) | `setting:analysis.<key>` | choice |
| `speech.json` (`lib/speechconfig.py`) | `second_pass` | personal | `setting:speech.second_pass` | choice |
| | `models_by_language.<language>` | personal (the models themselves are fetched again on each computer) | `setting:speech.model.<language>` | choice |
| | `format_version` | the file's own | — | — |
| `languages.json` (`lib/languages.py` `write_store`; `lib/newlang.py`, `lib/langprompts.py`) | `<code>`, with that language's own files `lib/lang/<code>.tex` and `<code>.*.json`, `docs/lang/<code>.md` and `markdown/exlex/starters/<code>.md` | personal | `language:<code>` | choice |
| `network.json` (`lib/network.py`) | `port`, `vpn`, `lan`, `extra`, `cert`, `devices` (with their tokens) | this device's | — | never |
| `lm-likelihood.json` (`lib/lmlikelihoodconfig.py`) | every key (interpreter paths, backend, graphics card, …) | this device's | — | never |
| `updates.json` (`lib/updater.py`) | every key | this device's | — | never |
| `backups.json` (`lib/backupdays.py`) | every key | this device's | — | never |
| `digests.json`, `wheres.json` (`lib/offline.py`) | every key (derived, by this disk's paths) | this device's | — | never |
| `llm.json` (the retired LLM connection, which may hold a key) | every key | this device's | — | never |
| `damaged-seen.json`, `*.damaged-*` (`lib/storeguard.py`) | — | this device's | — | never |
| `sync/` (identity, key pair, change log, the versions kept for a day, the diff files) | — | this device's | — | never |
| `peers.json` (lane A: the partners, the job switches, what this device holds) | — | this device's | — | never |

### Everything else Parseh writes (never synced)

| store | written by | why it never syncs |
|---|---|---|
| `dict/`, `corpus/`, `mt/`, `components/`, `stt/`, `analysis/`, `llm-scoring/`, `arasaac/` | `lib/get*.py`, `lib/download.py` | Fetched again on each device. |
| `texmf/` | `lib/texpackages.py` | Fetched again. |
| `.runtime/`, `.parseh-update/`, `.tls/` | `lib/runtime.py`, `lib/updater.py`, `serve.py` | This install's own. |
| `.tmp/` | `lib/scratch.py`, `lib/sttjobs.py` | Temporary files, emptied after a day. |
| `serve.log`, `.setup-done`, `.serve.pid` | `lib/faultlog.py`, `lib/launcher.py`, `serve.sh` | This install's own. |
| `lib/languages.json`, `lib/langs.css`, the studio's static fonts | `languages.migrate`, `write_css`, `server.ensure_web_fonts` | Part of the software, written again at start. |
| the original file of a document opened from the computer | `openfile.write_file` | It belongs to the computer's own folders, not to Parseh's shelf. |

### What the inventory found that the brief did not say

- **Some files are rewritten in place, with no temporary file.** These are
  `timings.json` (`serve.py` `_subtimes` and the `lib/timestamp.py` subprocess),
  a chapter's `.tex` lines written by `timestamp.write_comments`,
  `review-corrections.json`, and a studio document's `source.md` and images
  (`store._create`, `_save_text`, `save_image`). The change log does not depend on
  them going through a chokepoint: the scan catches them. The exchange must still
  never read a unit while it is being written, so it reads a unit only under
  `synclock.sync_write` and checks the hash again after reading.
- **Alignment writes outside the book's lock.** `__narration/align` runs
  `lib/timestamp.py` as a subprocess that writes `timings.json` and the chapters,
  and that route is not among `BOOK_WRITES`. The end of the route's
  `pathlock.held` does not cover it, so the scan does.
- **Several modules write one file.** `book.json` has five writers and
  `video.json` has four. `config/languages.json` is written both by
  `languages.write_store` (its own temporary file) and by `configbackup`
  (`storeguard`). A note's `source.md` is written both by the store and by
  `captimes._move_notes`. Units are made of files, never of writers, so this does
  not matter to sync.
- **A personal language writes into the software's own tree:** `lib/lang/`,
  `docs/lang/`, `markdown/exlex/starters/`. Only the files of languages listed in
  `config/languages.json` are part of a unit. The shipped languages' files never
  are.
- **Some deletions keep no trash:** a studio document (`rmtree`), one exercise, a
  clip, and an Anki deck replaced by a backup. Sync keeps every version it deletes
  for a day. A deletion the person makes here is theirs, as before.
- **Two settings live in the browser, not in config/:** the zoom and the open
  levels. They are this device's by construction. The brief listed "levels per
  language" as personal. What follows the person is a level's *name*
  (`bk_lvl:…`), and that is what syncs.
- **Decided by the owner on 2026-11-24** (lane C builds it, below):
  - The reading place: the most recent wins, never asked.
  - `youtube/anki/seen.json`: additions, a union of guids, never asked.
  - A personal setting changed on both sides: the most recent wins, by the
    value's own `at`, never asked. The table's "choice" for a setting means
    only that its kind is compared as a whole value.

## The foundations: modules and interfaces

All of these are standard library only, run no subprocess (except one way of
making a key, which has an alternative), and keep their state in `config/sync/`.
That folder sits beside `prefs.STORE`, so a test harness that points prefs at a
temporary tree points sync there too. Phones will run the same modules.

```
config/sync/identity.json   identity.key   identity.crt     lib/syncid.py
config/sync/log.sqlite                                       lib/synclog.py
config/sync/kept/<id>/                                       lib/synckeep.py
config/sync/diffs/*.diff                                     lib/synckeep.py
```

### `lib/syncunits.py`: what syncs, in code

```python
KINDS                      # kind -> (rule, what it is in words, editor)
CHOICE, PROGRESS, LATEST, ADDITIONS, IMMUTABLE
Unit(id, kind, rule, where, key)   # where: the folder (or config file) on THIS disk; key: the path inside a config file
configure(books=, videos=, anki=, library=, exercises=, clips=)   # serve.py passes its modules' own folders
walk()                     # every unit held now
locate(uid) -> Unit        # where an id lives here, held or not; KeyError for ids that are never synced or climb out
files_of(u) -> {inner: abs path}   # a file-made unit's files ({} for a setting)
path_of(u, inner) -> abs path      # where the exchange writes one of them
value_of(u)                # a setting's value (None when it is not there)
snapshot(u, filehash=…) -> None | {"hash", "files": {inner: sha256}} | {"hash", "value"}
units_for(path)            # the units a write at `path` may have changed (that are still there)
rule_of(uid), kind_of(uid)
```

Inner names are relative to `u.where`, with `/` as the separator. The one
exception is a language, whose inner names are `lang/…`, `docs/…` and
`starters/…`. A unit's hash is the sha256 of its sorted `inner\0sha256` lines, or of
a setting's value as canonical JSON, without the fields that say when and by
whom. Two computers that hold the same content therefore hold the same hash.

### `lib/synctouch.py` and the hooks

`touch(path)` adds one path to a set under a lock, and nothing more. It is
called at these points:

- `lib/storeguard.py` `write_text`, which covers every personal config store;
- `lib/pathlock.py` `tmp` and the end of `held`, which cover every book and video
  route;
- `markdown/app/store.py` `_doc_dir`, `_create` and `delete`, which cover every
  studio document and note;
- `markdown/app/decks.py` `_write_bytes`, `_remove` and `_to_trash`;
- `lib/clips.py` `_write_json` and `delete`;
- `youtube/lib/anki_store.py` `write_json`, and `sync_apkg` `retire_card` /
  `unretire`;
- `lib/books.py` `trash` and `youtube/lib/ytpages.py` `trash_video`.

A touch is a hint: one too many costs a few `stat` calls, and a missing one costs
only time, because the scan finds the change anyway.

### `lib/synclog.py`: the change log

```python
home()                     # config/sync (follows prefs.STORE unless HOME is set)
touch(path)                # = synctouch.touch
flush() -> [change]        # record the units under what was touched (the server's thread does this 2 s after the last write)
scan() -> [change]         # walk everything, compare with the log, tombstone what went: at start and BEFORE EACH SYNC
                           # (joins the start-up scan while it runs; any other scan under way is waited for and
                           # followed by ONE more, shared by every caller meanwhile: it may have walked past an edit)
refresh(uid) -> change|None
get(uid) -> {"unit","kind","rule","place","key","hash","files","vv","deleted","at","seq"} | None
rows(prefix="", deleted=None) -> [row]
changes_since(seq=0, limit=1000) -> [{"seq","unit","op","hash","added","install","vv","at"}]
last_seq()
compare(a, b) -> "same" | "ahead" | "behind" | "both"      # version vectors
merge(a, b), bump(vv, install)
adopt(uid, hash, vv, files=None, deleted=False, by=None, place=None, made=None)   # lane B, inside sync_write: a partner's version written here, made when the partner says
chosen(uid, other_vv)      # lane C: this computer's version kept; its vector is now ahead of both
forget(uid)                # lane C: drop a tombstone once answered and synced everywhere
start(shelves), stop()     # serve.py
```

**When a version was made (a0.8.8).** A row's `at` says when its version was
MADE, and is what "the newest change wins" compares; a change's own `at`, in the
list of changes, says when this log HEARD of it. The log may hear hours late: a
program that Parseh starts tells it nothing, and a file written while Parseh is
closed is found at the next start. So `at` is the later of a file's own two times
(written, and put there), the newest of the files that differ from the version
before (`_made`). A book edited by hand at noon where Parseh is closed, and
edited elsewhere at 15:00, keeps the 15:00 edit when Parseh opens at 17:00.

- Never after now: a file dated in the future counts as made now.
- Never before the log last heard of the unit, when it was still the version
  before. That is what is left for a new content with an old date on a disk that
  does not say when a file was put there (Windows for a file written over, a FAT
  stick). Elsewhere a backup put back or a zip unpacked with its old dates
  counts from when it was put there.
- A deletion, a file taken away from a unit and a setting kept with others in one
  file say no time: they count from when the log heard, as before.
- A version taken from a partner keeps the partner's time (`adopt(made=…)`; the
  partner says it in `sync.unit`'s answer, an older one in its rows), so a third
  computer weighs it by when it was made. `chosen()` and a move carried out here
  keep the time the version had.

The operations are: `put` (changed here), `add` (an additions unit that appeared
here, with `added` = its files or value), `delete` (a tombstone), `adopt` (a
partner's version, with no count of this install's) and `choose`. **Equal hashes
mean agreement, whatever the vectors say.** Two installs that got the same book
from one zip hold `{A:1}` and `{B:1}`. The exchange then adopts the other's vector
instead of asking.

File hashes are cached by size and modification time, so a scan reads only the
files that moved. A unit that `synclock` says sync is writing is skipped by both
`flush` and `scan`, and is looked at again afterwards, so a version brought in by
sync is never recorded as this computer's own change.

### `lib/syncid.py`: who this install is

```python
identity() -> {"install", "name", "created", "key": {"fingerprint", "made"} | None, "protocol"}
install_id(), name(), set_name(new), default_name()
ensure()                   # at start: the key pair made if missing (cryptography, else openssl, else MINTER)
paths() -> {"identity", "key", "cert"}
fingerprint(cert_path)     # sha256 of the certificate's DER, in hex
reset()                    # a new id and key pair (an install copied to another computer), the name kept
machine() -> (fingerprint, host)   # this computer: its machine id, else its hardware address, else its name
copied() -> None | {"made_on", "here"}   # the identity was made on another machine than this one
same_computer()            # "it is not a copy": this machine noted as the identity's own
device() -> {"send_only", "holds_little", "calls_only"}; set_device(send_only=…, holds_little=…, calls_only=…)
calls_only()               # this device never listens (always True in app mode, lib/appmode.py)
PROTOCOL                   # the version of the sync protocol (2 since a0.7.1); lane A says it at pairing
OLDEST, SENDS              # the oldest still spoken (1, a0.7.0's), the first with the send direction (2)
MINTER                     # function(key_path, cert_path, common_name), for a platform with neither way
```

The key is EC P-256 with a self-signed certificate, `CN=Parseh <install id>`,
`CA:TRUE, pathlen:0`. Lane A can use it as this install's pinned authority and sign
its TLS certificates for partners with it.

**A copied install.** `identity.json` notes the machine the identity was made on
(`machine`: a sha256 of `/etc/machine-id`, the Windows MachineGuid, the Mac's
IOPlatformUUID or the hardware address, else the host name; and the host name, to
say it in words). An identity from before has the machine it runs on noted at the
next start. When the two differ, `copied()` says so and Settings → Devices shows a
notice offering a new identity, or "it is the same computer" (a system moved to a
new disk changes the machine too). **Nothing is reset by itself.** The control is
also there without a notice: "This is a copy of another computer: give it its own
identity". It calls `syncpeer.new_identity()`: `reset()`, and the partners list
**emptied**, because those partners were paired with the original. They pinned its
certificate, which the copy no longer shows, and would refuse every call. They are
**not told**: they were not removed, since the original still syncs with them under
the old id. The change log's history stays.

**What a device says of itself** (`identity.json` `device`): "send only",
"holds little" and "calls only" (a0.7.1), all false on a computer; a phone's
build sets them, and in app mode "calls only" is always true. Lane A carries
them at pairing and in `hello` (see "For the phones").

### `lib/synclock.py`: one lock per unit

```python
open_editor(uid, holder) -> token     # Busy(retry_after) while sync writes the unit
keep(token) -> bool                   # renew the lease (LEASE = 120 s); False: it had run out
close_editor(token) -> uid | None
on_close(callback)                    # callback(uid) when the last editor lets go (lane C: a waiting change becomes a choice)
editing(uid) -> [holders], writing(uid) -> bool, state(uid)
with sync_write(uid): ...             # Busy when an editor holds it; for a book or a video it also holds the route's pathlock,
                                      # for a thing of the Words or a text its store's own lock (store_lock(uid), a0.8.11)
```

The editors that take a lease are the studio editor, a transcript's editor, a
note, an exercise's form and a deck's options. The pages and routes that open and
renew leases are lane E's work. The leases are in-process, like `lib/pathlock.py`; `store_lock` is
`lib/onewriter.py`'s, so an answer, or a backup put back, by this Parseh or another on the folder never falls between
what sync read and what it writes. Whoever holds several units of the Words at once has them of one pair; only a
backup takes several pairs' locks, in the order of their names.

### `lib/synckeep.py`: undo for one day, and the diff files

```python
keep(uid, why, partner=None) -> entry | None    # why: incoming | choice | deletion | identical; BEFORE sync writes
entries() -> [entry]                            # newest first
put_back(entry_id) -> uid                       # becomes this computer's change; Busy while an editor holds it
drop(entry_id), clean(now=None) -> count        # clean: entries older than KEEP_FOR (one day); at start and hourly
text_diff(kept, discarded, kept_label, discarded_label) -> unified diff
fields_diff(kept, discarded) -> ["a.b: old → new"]
write_diff(uid, text) -> {"name", "path"}, diffs(), delete_diff(name)   # never cleaned: the person deletes them
```

## How the lanes use this

- **Lane A (pairing and transport)** reads `syncid.identity()` and the key pair,
  keeps the partners in `config/peers.json`, and says `syncid.PROTOCOL` at
  pairing.
- **Lane B (the exchange)** syncs in these steps:
  1. It calls `synclog.scan()`, then compares its `rows()` with the partner's by
     `compare(vv)` and by hash.
  2. It fetches the files it lacks by their sha256, which lets immutable files
     and media be shared across units.
  3. For each unit it writes inside `synclock.sync_write(uid)`, in this order:
     `synckeep.keep(uid, "incoming")`, then the files written, then
     `synclog.adopt(...)`.
- **Lane C (the rules)** decides on "both" and on tombstones. It uses
  `chosen()`, `forget()`, `synckeep.write_diff()` and `synclock.on_close()`.
- **Lane E (the pages)** shows `syncid.name()` / `set_name()`, `synckeep.entries()`
  / `put_back()` and `synckeep.diffs()`, and makes the editors take and renew
  leases.

## Pairing and transport (lane A)

<!-- lane A: lib/syncpeer.py, lib/syncroutes.py; the end of this section is marked -->

### Pairing

One install shows a code on Settings → Devices (`pair-start`); the other types
it with the first one's address (`pair-enter`). The code follows the rules of
the Network page's code (`docs/network.md`): six characters, fifteen minutes,
spent when used, thrown away at the eighth wrong guess. It is a code of its own,
so letting a phone's browser in and pairing a computer never use up each other's.

- The typing side calls the showing side with no certificate and sends its own
  install id, name, `syncid.PROTOCOL`, its sync certificate (PEM), its port and
  the names it can be found by. The answer carries the same from the other side.
- The answer must carry **the very certificate the handshake showed**, or pairing
  stops: something on the network would be in between.
- The QR payload is `parseh-pair:<protocol>?code=…&fp=<sha256 of the DER>&at=host:port,…`.
  A device that scans it pins the other side's fingerprint before it sends
  anything (`pair-enter` takes it as `fingerprint`). Typing the code is as safe as
  the Network page's code. A machine on the same network that relays the
  connection during those fifteen minutes could pair itself in place of the
  typing side, but the typing side then fails with "the code has run out", and
  Settings → Devices lists the partner by name and fingerprint.
- A partner speaking another protocol is refused, in words, and the code is
  not spent: "This computer speaks version 1 of the sync protocol and … speaks
  version 2, so they cannot sync. Update … Parseh to the same version as the
  other, then pair them again." The same words come back from an op called
  with another protocol.

Partners are kept in `config/peers.json`, beside `prefs.STORE` as `config/sync/`
is, so a harness that points prefs at a temporary tree points this there too:

```
{"format": 1, "partners": {"<install id>": {"id", "name", "cert", "fingerprint",
  "protocol", "addresses": ["host:port", …], "last_ok", "paired", "last_seen",
  "device": {"send_only", "holds_little", "calls_only"}, "removed_you": {"at", "by"} (only when it did)}}}
```

**Removing a partner tells it.** `remove_telling(id)` first calls the partner's op
`removed` (`{"name": <this install's name>}`), waiting at most `TELL_WAIT` (5 s),
then forgets the partner here whatever the answer: `{"removed", "told", "why"}`, where
`told` is True (it heard), False (silence or a no, with `why` in words, and the page
says so), or None (not asked, because it had removed this computer already). The
partner told so marks the remover `removed_you` and **keeps it**: its Devices row says
"<name> removed this computer on <date>" and offers "Remove it here too". Nothing is
removed there silently. Pairing the two again writes a fresh record, without the mark.

### Mutual TLS with pinned certificates

Each install presents its `syncid` certificate (EC P-256, `CA:TRUE, pathlen:0`)
to its partners, a chain of one, and trusts only the pinned certificates of its
partners. The calling side trusts only that one partner's certificate. The
answering side asks for a client certificate and checks it against every
partner's. A certificate that no partner's authority signed fails the
handshake, so a stranger is refused before any handler runs. A call with no
certificate gets through the handshake for one request only, `POST /sync/pair`,
and is refused everything else with a 403. A removed partner leaves the
context at once, and a request still arriving on a connection it had open is
refused by id. The browsers' certificate (`.tls/`, or the person's own,
`network.own_cert`) is never used between partners.

**How one port serves both: by the name in the ClientHello (SNI).** A partner
always asks for `sync.parseh.invalid`. No browser ever asks for that name,
because `.invalid` is reserved (RFC 6761). `Server.finish_request` already
peeks at the first byte to tell TLS from plain http. It now also peeks at the
whole ClientHello (`syncpeer.hello_name`, `MSG_PEEK`, at most 3 s) and wraps a
partner's connection in the partners' context, never in the browsers'. This
was chosen over the alternatives for these reasons:

- **A second port** would need a second door in every firewall, VPN and router,
  and a second number to find. It gains nothing.
- **OpenSSL's SNI callback** (`sni_callback`) swaps the certificate but keeps
  the browsers' verify mode, so the client certificate could not be asked for
  only from partners. Asking every browser for one makes some browsers show a
  certificate picker.
- **ALPN** is read in the same place and has the same limits. SNI is what every
  TLS stack sets, and setting it is all a phone's Python needs to call a
  computer. A phone never listens on the network. It only calls.

**The doors are for browsers.** `/sync/` on any connection that is not a
partner's (plain http, or TLS without the partners' name) is refused with a
403, whatever the Wi-Fi and VPN doors let in. Partners have a door of their
own, the third on Settings → Network, **Paired computers** (`"paired"` in
`config/network.json`; [network.md](network.md), "The third door"). It opens
by itself when a code is shown or a computer is paired, and can be shut at any
time: shut, a partner's hello is answered nothing on every connection (the
partner reads silence, `Unreachable`, never "pair them again"), a live code is thrown away, Settings → Devices says
sync from partners is paused, and with the browsers' two doors shut too the
socket is `127.0.0.1` again, partners or not. While that door is open and this
install has a partner or shows a code, it listens beyond 127.0.0.1
(`network.BIND_WANTED`) even with the browsers' two doors shut. In that case
`Server.verify_request` lets an
address from this computer, a VPN or the local network reach
`finish_request`, which closes everything that is not a partner's ClientHello.
Nothing from the internet at large (`network.AWAY`) is let through. A pairing
that changes the bound address moves the socket the way saving the Network
page does: the answer says `"moving": true`, and http://localhost keeps
answering.

### Finding a partner

`call` tries, in order:

1. the last address that worked;
2. every address the partner gave at pairing: the address it called from, and
   the names its browsers' certificate carries (`cert_names`: the host name,
   the tailnet's `.ts.net` name, the addresses), with `<host>.local` added.

Each address gets at most `TRY_EACH` (3 s) to answer the handshake, and all of
them together at most the call's `timeout`. **mDNS (`_parseh._tcp`) is left
out.** No library for it is in `environment.yml` (zeroconf is not), and
publishing on mDNS by hand is more code than it is worth while the `.local`
name already reaches most networks through the system's own resolver.

### Silence is not refusal

A partner that answers nothing within the deadline is `Unreachable`, never
`Refused` (`lib/offline.py`'s rule, and the memory "offline is silence, not
refusal"). A partner frozen with SIGSTOP accepts the TCP connection and never
answers the handshake. It is reported unreachable after `timeout`, and
`partners()` says `reachable: False` until a call gets through again.

### The contract with the exchange (lane B)

```python
# lib/syncpeer.py
call(partner_id, op, payload: dict, *, body: bytes | None = None, timeout: float)
    -> (dict, bytes | None)          # Unreachable (silence), Refused(reason) (said no)
partners() -> [{"id", "name", "last_seen", "reachable", "away", "fingerprint", "addresses",
                "last_ok", "paired", "protocol", "device", "removed_you"}]
                                     # reachable: True / False / None (not tried this run, or it only calls)
                                     # away: it only calls and has not called for AWAY_AFTER (90 min)
partner(id) -> dict | None, remove(id) -> bool, has_partners()
remove_telling(id) -> {"removed", "told", "why"}   # the page's "Remove": the partner told first
hello(id, timeout) -> its answer     # what it says of itself is kept (note_device)
new_identity() -> {"install", "forgot"}            # a copied install: syncid.reset(), partners emptied
MAX_BODY = 64 MiB                    # one call's body: move files in chunks below it
# lib/syncroutes.py
register(op, handler)                # op: [a-z][a-z0-9_.-]{0,63}
handler(partner_id: str, payload: dict, body: bytes | None) -> (dict, bytes | None)
raise syncroutes.Refuse("words")     # -> the caller's Refused("words"); any other exception -> Refused too
```

The server dispatches `POST /sync/api/<op>` to the handler only after the
partner check, on the handler's own thread. A handler that needs a unit takes
`synclock.sync_write` itself. The ops `hello` (name, protocol, time, `device`; the
caller's own `device`, when it sends it, is kept), `echo` (the payload and the body
back, which is what the transport's own test uses) and `removed` (the caller removed
this computer: marked, not forgotten) are built in. An op the other side does not know is refused in words ("…does
not know the sync step…: is it an older Parseh?").

**The wire:** POST, with a body made of the JSON and then the raw bytes.
`X-Parseh-Json` gives the JSON's length, `X-Parseh-Protocol` gives the
protocol and `X-Parseh-Device` what the device says of itself. The answer comes
back the same way.

### Settings → Devices (the JSON for lane E's page)

Every route is a POST. All of them belong to this computer alone
(`lib/settingspage.py` `sync.devices`, REACH):

| route | body | answer |
|---|---|---|
| `/settings/api/devices/state` | — | `this` {install, name, protocol, key, fingerprint, copied, device}, `partners`, `pairing` (seconds the code has left, 0 when none), `ops` |
| `/settings/api/devices/pair-start` | — | `code`, `said` (KP4-R7M), `left`, `addresses`, `qr`, `fingerprint`, `name`, `protocol` |
| `/settings/api/devices/pair-stop` | — | the code thrown away |
| `/settings/api/devices/pair-enter` | `code`, `address`, `fingerprint`? | `partner`; 409 with `error` in words, 504 with `unreachable` |
| `/settings/api/devices/rename` | `name` | `name` |
| `/settings/api/devices/remove` | `id` | `removed`, `told` (True / False / None), `why` |
| `/settings/api/devices/new-identity` | — | `install`, `forgot` (how many partners left the list) |
| `/settings/api/devices/same-computer` | — | the machine noted as the identity's own (the copy notice goes) |

Every answer carries `moving` (see "The doors are for browsers").

### For the phones

`syncpeer` and `syncroutes` use the standard library only (`ssl`,
`http.client`). A phone calls computers and never listens. The QR payload
carries everything a phone needs to pin a computer before it sends anything.
A device says of itself **"send only"** (never accepts jobs) and **"holds little"**
(leaves things out by default): `syncid.device()`, false on a computer. Both travel in
the pairing exchange, both ways; in every `hello`, both ways (the caller sends its
own as `device`); and in the header `X-Parseh-Device` (`{"send_only":…,"holds_little":…}`)
of every call and every answer, so a phone that changes its mind after pairing is heard
at the next sync. Each side keeps what the other said in `peers.json` (`device`, written
only when it changed), and
Settings → Devices shows it on the partner's row. What they change is lane D's and
lane B's: `syncjobs.capabilities()["send_only"]` should come from `syncid.device()`
(it is a constant False today), and a partner that holds little should be offered
less. Nothing here assumes the partner can run a subprocess.

<!-- end of lane A -->

<!-- lane B: the exchange -->
## The exchange: `lib/syncexchange.py` (lane B)

Every exchange is a **pull**. This install asks a partner for its rows
(`sync.have`), compares each with its own log and takes what it lacks. "Both
directions" is a pull followed by `sync.nudge`, which makes the partner pull
from here in turn. Only the receiving side ever writes, so every write is under
that side's own locks.

Per unit:

| this side's row against the partner's | what the exchange does |
|---|---|
| equal hashes (or both tombstones) | agreement: the vectors are merged (`adopt`), nothing moves |
| ahead, or the same vector | nothing here; the partner takes it when it pulls |
| behind, the partner's live (or none here) | **taken**, with no question |
| behind, the partner's a tombstone (a deletion of a unit untouched here) | **taken**: deleted here too, kept for a day, with no question (a0.8.0; Words' blocked list excepted) |
| anything else | a **situation**, handed to `RULES[situation]` (lane C) |

**An edit meets a deletion: the whole thing comes back** (a0.8.0,
`comeback(mine, theirs)`, run before the loop of every pull). Units are grouped
by the whole thing they belong to (`owner_of`) when that thing's root —
`COME_BACK_ROOTS`: a book, a video, a document, a deck, an Anki deck — is a
tombstone on one side and live on the other; an exercise and its schedule are
one group; anything else is a group of one. A group is a conflict when a live
unit in it has a change the deleting side lacks (its vector is ahead, or the
deleting side never had it — an exercise's first answer, say). Then the edit
wins for the WHOLE group: a unit live here is put ahead of the tombstone
(`synclog.chosen`) so it travels back; a unit live there is taken even over a
tombstone here (`take(force=True)`) and then put ahead of that tombstone too
(`synclog.chosen`): taken back with no more than the deletion's vector, it would look
"the same" as the deletion to a partner that read this side half-way through the
comeback and took the deletion of some of its units, which then never came back
there (a0.8.0 review, 2026-12-05). One entry per group in the summary's
`"back"` and one line through `ON_SETTLED` (`what: "back"`). Before a0.8.0 a
deck deleted on one computer while studied on the other left the deleter with a
lone `schedule/<id>.json` and no `deck.json`, and both computers asked a
question per exercise.

**Files travel by content.** A unit's description (`sync.unit`) names each file
by its sha256. A file whose sha this computer already has anywhere on its shelf
is copied locally and never sent. The others come in chunks (`sync.blob`,
`CHUNK` bytes, each chunk's own sha256 checked) into
`config/sync/incoming/<sha>.part`, which the next sync continues from where it
stopped. If this computer pulls the same file from two partners at once,
both pulls use the same download. Only when every file of a unit is here and checked is the unit
written, inside `synclock.sync_write(uid)`, in this order:

1. `synckeep.keep(uid, "incoming" | "deletion", partner)`;
2. the journal `config/sync/applying.json`;
3. the files, each through a temporary file and `os.replace`, and the ones
   the partner's version lacks removed;
4. the hash checked against the partner's, then `synclog.adopt(...)`;
5. the journal removed.

A crash between 2 and 5 is finished by `recover()`, which `serve.py` runs
before the change log's first scan, and which every sync runs first. A sync cut
off at any point therefore leaves each unit either as it was or as the
partner's. A unit that changed here while its files were coming is left for
the next sync. A complete sync can clear `incoming/` once the other exchanges
and any interrupted write have finished using it. Unused partial files expire
after `PART_DAYS`. Updating Parseh preserves the saved chunks and the journal,
so it can finish an interrupted write before placing the next partner's files.

A journal never holds up the other units. A write that ends in a refusal (the
written files do not match the partner's hash) removes its journal at once: that
unit fails for this sync, as before, and the next unit is written. `recover()`
drops a journal that can never be finished (a unit this Parseh does not know, a
damaged journal, its staged files gone). One whose unit an editor has opened
since is set aside in `config/sync/applying-waiting/`, one per unit: that unit
waits ("editing") until the editor closes, then `recover()` finishes it, and the
others go on. Only a disk error keeps `applying.json` in place, refusing new
writes until it can be finished. With no journal, `recover()` returns without
taking the apply lock, so another partner's `sync.have` or `sync.offer` never
waits behind a film being placed.

The ops, registered through lane A's `syncroutes.register` and called through
`syncpeer.call`:

```
sync.have   {}                           -> {"ok", "install", "rows": [{"unit","kind","hash","vv","deleted","at"}]}   ("at": a0.8.0)
sync.unit   {"unit"}                     -> {"ok", "unit", "hash", "vv", "deleted", "files" {inner: sha} | "value", "lang_files"?}
sync.blob   {"sha", "offset", "length"}  -> {"ok", "size", "chunk": sha256 of the bytes}, the bytes
sync.nudge  {"ask"?, "new"?}            -> {"ok", "queued"}   (the partner pulls from the caller)
sync.units  {"units": [uid]}             -> {"ok", "units": {uid: what sync.unit answers}}      (a0.8.0, at most UNITS_BATCH)
sync.blobs  {"shas": [sha], "max"}       -> {"ok", "files": [{"sha","size","chunk"}], "big", "missing", "later"},
                                            the files' bytes one after another                  (a0.8.0)
```

**Batched (a0.8.0).** A deck of 500 new exercises was 500 `sync.unit` calls and
1,000 `sync.blob` calls. A pull now asks for descriptions `UNITS_BATCH` (200)
at a time (`Pull.prefetch`), and for small files many at once
(`prefetch_blobs`): a file of at most `BLOB_SMALL` (one `CHUNK`) travels whole
inside `sync.blobs`, up to `BATCH_BYTES` (8 MiB) and `BLOBS_BATCH` (400) files
a call; a bigger one is named in `"big"` and comes in chunks with `sync.blob`,
as before, and what did not fit is `"later"`. Each file is still checked by its
sha256 and written into `incoming/` whole: the files of one answer are written,
put on disk together (`_flush_files`: these files only, never the whole
filesystem, which would wait for every other program's data), and only then
renamed to their names, and the folder after them. What a deck's sync still spends
its time on is the write of each unit: its journal is written and synced to
disk (file and folder) one unit at a time. The send direction batches the same
way (`sync.puts`, below). A partner older than a0.8.0 refuses the unknown op
(`_unknown_op`), and the pull falls back to one call per unit and per file for
the rest of that sync. `Pull.calls` and `SEND_CALLS` count the calls by op.

An answer with `"ok": false` carries `"error"` in words. `sync.blob` serves only
a file of a live synced unit, found by its sha.

### Moves (a0.7.3)

A unit's id is its place on the shelf, so a whole thing that changes place
changes id. The one case so far is **a video whose language changed**
(`youtube/lib/vidlang.py`, from the video info sheet and the player's gear):
`video:english/<id>` becomes `video:persian/<id>`, and its notes
`note:video/english/<id>/…` become `note:video/persian/<id>/…`. Recorded as
a deletion and a new unit, every partner would be asked about the deletion
and would take the new unit whole. So it is recorded as a **move**:

- **Here** (`synclog.moved(pairs)`, inside `sync_write` of every id named,
  after the folder was renamed): the old id becomes a tombstone and the new
  id a live row, both with the old vector plus one of this install's; the
  table `moves` (in `log.sqlite`) says where the old id went, and its
  tombstone's row in `sync.have` carries `"moved_to": <new id>` (an older
  partner ignores the field and asks the deletion, as before). The new id's
  row keeps the old one's origin, so `made_here()` answers for it as it did
  for the old one; `syncexchange.rename_owner` carries what this device
  chose for it (left out, held without its film, fetched).
- **On a partner** (`syncexchange._carry_moves`, at the start of every pull,
  and of the pull a device's send runs on the computer): a tombstone with
  `moved_to`, of a kind in `MOVABLE` (`video`), whose old id is held here
  live and *behind* the tombstone (not changed here since), with nothing at
  the new id, is carried out **by renaming the folder** under
  `sync_write` of both ids and of each note; `synclog.moved_in` gives the
  new id this install's old row (the same hash and vector) and agrees the
  old id's tombstone, keeping its `moved_to` so a third install hears of
  the move from this one. The pull then goes on as usual: the new id is
  *behind* the partner's, so it is taken, and `take()` stages only the
  files whose content differs from what is in place (`_in_place`: a
  `video.json` and an `annotations.json`, never the film); the tombstone is
  already agreed and asks nothing. The summary lists `"moved": [[old, new]]`.
- **Anything else** falls to the plain rules: changed on the partner too,
  held at one id and not the other, an editor holding it. The new id is
  taken whole (its files found on this shelf by content, copied locally and
  never sent), and the old id's deletion is settled by the rules (an edit
  there wins and the old id comes back), so nothing is lost without a word.

A crash between the rename and the log's rows is not journalled: the next
scan records the halves as a deletion and a new unit made here, which the
rules then settle.

### The seam for lane C

```python
SITUATIONS = ("both", "setting", "progress", "additions", "latest", "deletion")
RULES = {situation: handler}        # default: hold
HELD = "held"
def handler(case) -> HELD | anything else   # HELD: listed in pending(); else settled
class Case:
    unit, situation, partner        # ids
    mine, theirs                    # log rows {"unit","kind","hash","vv","deleted"}; mine may be None
    info()                          # the partner's version now (as sync.unit answers)
    staged()                        # {inner: local path} of the partner's files, fetched and checked
    take(why="incoming") -> bool    # write the partner's version (or its deletion) here: kept, written, adopted
ON_TAKEN = [callback(uid, partner)] # after a partner's version was written here ("out of date")
ON_SETTLED = [callback(partner, entry)]  # a thing that came back: {"what": "back", "unit", "units", "deleted_here"}
COME_BACK_ROOTS; comeback(mine, theirs, holds=None, only=None) -> {group: {"units", "deleted_here"}}
pending(partner=None, situation=None) -> [{"unit","kind","rule","situation","partner","mine","theirs","at"}]
clear_pending(uid, partner=None)    # once a case is answered
decide(mine_row, theirs_row) -> None | "adopt" | "take" | a situation
```

- **"both"** is a choice unit changed on both sides. **"setting"** is a personal
  setting changed on both sides. **"progress"**, **"additions"** and **"latest"**
  are those rules' units changed on both sides.
- **"deletion"** covers a tombstone on either side against a live version
  that `comeback` did not already settle: deleted on one side and edited on
  the other. (Deleted there and untouched here is simply taken.)
- A partner that recreated a unit after its tombstone reached it is ahead, and
  is simply taken.
- The pending list also holds **"editing"**: an editor held the unit here when the
  partner's version came. The exchange asks for a sync with that partner when
  the editor closes (`synclock.on_close`).
- A held case stays listed until a complete sync no longer finds it, or until
  `clear_pending()` is called.
- "Make identical" and "out of date" are lane C's own. They can use `Case.take`,
  `Pull(partner)` with `.info(uid)` and `.take(uid, why="identical", force=True)`,
  and `ON_TAKEN`.

### Holding, and what is elsewhere

```python
holding() -> {"leave_out": {"languages": [language folders], "units": [book|video|deck|doc|ankideck ids]}}
set_holding(languages=None, units=None)   # config/sync/holding.json, this device's
holds(uid), owner_of(uid), language_of(uid)
elsewhere(partner=None) -> [{"unit","kind","owner","partners":[ids]}]   # "on <partner>"
fetch(uid, partner) -> summary            # the whole owner (a book and its notes...), held from then on
```

Leaving something out deletes nothing here. It stops this device from taking
it. "What this device holds" is kept in `config/sync/holding.json` for now. If
lane A keeps it in `config/peers.json`, `holding()` / `set_holding()` are the
only places to change.

### When it runs, and what the pages read

```python
start(tick=None, change_debounce=None), stop()   # serve.py starts it; tests stop it
request(partner=None, why="")       # a sync soon (every partner when None)
sync_now(partner=None, wait=False)  # "sync now"; wait=True -> {partner: summary}
sync_from(partner, only=None, why="", wait=True) -> summary   # one pull
sync_with(partner, why="") -> summary                           # pull, then nudge (a device that only calls: pull,
                                                                # then send, in ONE live record: never idle between)
status() -> {"running", "partners": {id: {"state","last_ok","last_error","last_error_at","last","why",
              "progress"? {"receiving"?, "sending"?}}}, "pending", "elsewhere"}
```

How the last sync ended (a0.8.3): `last_ok` is the time of the last sync that went through; `last_error` and
`last_error_at` are the newest failure, and a later good sync clears both. A device's send that fails after a good
pull makes the whole sync a failure: its `last_ok` goes back to the one before. A failed pull's stored summary
(`runs`) carries `ok_before`, so after a restart the page still says when the one before succeeded. Settings →
Devices and the app's *Your computers* draw it as one phrase: *synced today 10:42 · all received*, or *the last
sync failed today 10:40: <why> · the one before succeeded …* (the why without its list of addresses).
**Said once, in words that agree (a0.8.3 phase 2).** `syncpeer.call`'s `Unreachable` says what happened by the
addresses' answers -- *did not answer within 30 s* when all were silent, *none of its addresses answered (is Parseh
running there?)* when all refused, *it did not answer within 30 s, and its other addresses refused* for a mix -- the
list of addresses tried kept in brackets for the log; the pages leave out the brackets and the kind (*Unreachable:*),
and the line under a row (`lib/syncprogress.js`) shows only what a sync moved, never the error a second time. A
device's row on the computer says its times as the sync's (*it called today 15:44*) and what it holds as a sentence
(*it holds 3 of the 40 things here, 12 MB*). The first sync's offer (*This computer holds nothing yet…*) is gone once
a sync with a computer went through, and names computers only. Unpairing is **Remove…** on both sides.

A summary is `{"partner", "taken", "adopted", "held", "waiting", "elsewhere",
"failed" {uid: reason}, "complete", "error", "blobs" {"chunks", "bytes",
"local"}}`.

A sync runs at start, when a partner becomes reachable, `CHANGE_DEBOUNCE`
seconds after the log recorded a change made here (synclog's flush already
waits for the writes to settle, and an `adopt` does not count; a partner that
has agreed with every one of those changes since it was made, because another
sync brought them over meanwhile, is not asked: `_untold`, which scans the
shelves first), on `request`, and on a nudge. A request for something new here
(a build, a change, an answer) always nudges the partner, with `new: true`, also
in a session the partner opened and has already pulled in. One lock per partner means never two syncs with the same
partner at once. A request that comes while one runs is queued behind it.

### Live progress and interrupted transfers (a0.7.2)

`POST /settings/api/devices/state` with `{"progress": true}` returns a small in-memory snapshot. The device’s
keyed `GET /__work` exposes the same work to the app with an optional change cursor. Neither needs a shelf walk.
The active record names the partner, phase and current shelf item, its position among the items to move, and
the byte counters for the current heavy file. The phases are `scanning`, `asking`, `sending`, `receiving`
and `building`. Before a total is known the control describes the phase. The first sync includes the counts
of books, videos, documents and decks to bring over; only the side that pulls says so (the computer receiving
a device's first send does not), and an install from before a0.7.2 whose last run went through, took
anything, or holds the partner's version of any unit is not at its first. Each record carries its
`direction`, `receiving` or `sending`; a computer pulling from a partner while that partner pulls from it
shows one meter each way. "Resuming where it stopped" belongs to the one item it resumed. The most recent result per partner supplies the completion
line. Active records live in memory and disappear when the engine stops. Durable sync state lives in the log
and the verified partial files.

Settings → **Devices** on a computer, **Your computers** in the app, and the app’s hub show the current work.
After an interruption the receiver uses the verified offset of a partial blob and reuses completed files.
It can ask for an uncommitted chunk again. The progress line says when the transfer resumes. A sync requested
while the initial scan is running shows **Looking through this device’s shelf…** until the scan is complete.
At start the scanner waits two seconds after the first HTML response, with a five-second fallback for a
headless engine. Requesting a sync starts the scheduled scan immediately and waits for it to finish.
The scan walks eight units per batch, allows five milliseconds between batches and releases the
database lock while hashing the files.
The shell's long-poll contract and the lifetime of its service are described in [the app contract](app.md).

### The session: one sync, one record (a0.7.5)

A **session** is one sync with one partner from the moment it is asked for to the end of its last step. It opens
when the sync is asked for: a pairing (`syncpeer.ON_PAIRED`, at once, not at the scheduler's next look), the start
(the app's periodic wake starts the engine), a change made here, **Sync now**, a nudge. It is one record in
`/__work`, whose `id` is the session's, and it does not close between its steps: queued it says `starting`; while a
write a crash cut off is finished, `recovering`; between the pull and the partner's pull back that the nudge asks
for, `waiting for the other computer` (`waiting for the other device` on a computer about a device); and `asking`,
`receiving`, `applying` (the write itself), `building`, `sending` as it goes. It ends when its last step has
ended: at once, or, after a nudge the partner queued, when the partner's pull back says it ended.
A session waits for the pulls it asked for, never for the partner's session to end (two that did waited for each
other): each nudge has a number, `ask`, and the partner's `sync.end` with `last` says `answered`, the last ask its
pulls have answered, as soon as the step that pulled ends, also when its own session goes on. A side keeps waiting
while an ask of its own is not answered, whatever steps it takes meanwhile. An older version sends neither: its
`sync.end` answers every ask. A `sync.alive` whose phase says no work (the partner waits too) renews no wait.

* **The id travels.** Every call to the partner carries `"session": <id>`; the partner's record of the caller's
  work is keyed by it and carries it as its `id` (`workstate.remote`), so one sync is one record on both sides
  with the same id. A nudge that carries it makes the partner's pull back part of the same session, and the
  partner does not nudge back (before a0.7.5 two computers nudged each other after every pull, for ever). The
  receiving computer's apply of a device's send runs under the device's session id, so its record continues. An
  older partner sends no id: its records are keyed by phase, as before.
* **Steps that call nothing** (a write, a build, the wait for the partner's apply) do not let the partner's
  record lapse: while a session has not called its partner for `ALIVE_EVERY` (10) seconds it sends
  `sync.alive {"session", "phase"}`, which moves the record's deadline (`REMOTE_LAPSE`, 32 s) and its phase
  (`starting`, `recovering`, `scanning`, `applying`, `building`) and never makes a record. An older partner
  refuses the op; the caller ignores the refusal.
* **A kill does not change the id.** An open session's id is kept in `config/sync/sessions.json`; the next start
  opens it again (before the server answers anything) and tells the partner at once that it goes on, so the
  record keeps its id on both sides across the restart.
* **The start's recovery runs after the bind.** `serve.py` calls `syncexchange.prepare()` before it binds
  (cheap: the ops registered, the start's sessions opened, `recovering` while a journal waits) and
  `sync_after_bind` after it (`AFTER_BIND`, a thread): `recover_at_start()`, then `synclog.start`,
  `syncexchange.start` and `syncjobs.start` (its ops registered before the bind). `/__ready` and the pages answer
  meanwhile. `sync.have` and `sync.offer` wait for the recovery at most `RECOVERY_WAIT` (20) seconds and then
  answer `{"ok": false, "busy": true}`; the caller's pull or send waits `BUSY_PAUSE` and asks again, its session
  `waiting for the other computer` meanwhile. A recovery inside a pull, a send or a partner's call says
  `recovering` in that work's record, or in one of its own.

The tests drive two installs in one process: `tests/syncfake.py` stands in for
lane A's `syncpeer` and `syncroutes`, and `tests/test_sync_exchange.py` runs them.
<!-- end lane B -->

<!-- lane C -->
## The rules: `lib/syncrules.py` (lane C)

`syncrules.install()` (serve.py, after `synclog.start`, before
`syncexchange.start`) fills `syncexchange.RULES`, adds three callbacks
(`ON_TAKEN`, and the two hooks lane C added to the exchange: `BEFORE_PULL`
(partner) before a pull asks for the rows, `AFTER_PULL` (partner, their rows,
summary) after a complete one) and registers its own ops with lane A's router.
Its state is this device's: `config/sync/rules.sqlite` (the outbox, the diff
files' units, the out-of-date marks, and **settled**: the lines of "Settled by
sync"). Sync asks no questions since a0.8.0: the `questions` and `decisions`
tables of an older version are dropped on upgrade.

| situation | what the rule does |
|---|---|
| `setting`, `latest` | Never asked. The most recent wins, by the value's own `at` (`prefs` stores it); a value with no time is judged by the time in each side's change log (`rules.when`). Equal times: the larger hash, so both computers agree. The newer partner's is taken; this computer's newer one is put ahead of both (`synclog.chosen`) and travels. |
| `progress` | Never asked. Different exercises are different units and simply combine. The same exercise: the state whose latest answer (`history[].at`, `state.last_review`) is newest. A word of Words (`wordprog:`) likewise; between two versions with the same latest answer, the newer rest, split, bring-forward or adding wins. |
| `additions` | Never asked. `ankiseen:` is the union of both sides' guids, written here and put ahead of both; `wordblock:` (Words' blocked list) the union of both sides' refs, each keeping its first flagging, and a deletion of it against a live list keeps the list (never asked). Any other entry changed on both (a clip's record, a card, a Review-later flag): the most recent wins. |
| `both` | Never asked (a0.8.0, `on_both`): the **newest change wins**, by when each side's version was made (`at` in the log's row, below, and in the partner's rows; `rules.when` for an older partner), equal times by the larger hash, so both computers decide the same whichever pulls first. Only the side that loses writes: it takes the newer version (`case.take(why="newer")`), keeps its own for a day and as a diff file, and records one settled line (`what: "newer"`). The side that wins changes nothing and records a line with `here_won`. |
| `deletion` | Never asked (`on_deletion`): what `comeback` did not group (above) is settled the same way, **the edit wins**: a live unit here is put ahead of the tombstone, a live unit there is taken; one settled line (`what: "back"`) for its whole thing. |

**The delete box.** With a partner, every page that deletes a book, a video, a
document, a note or a deck first asks `/settings/api/devices/delete-choice`:
**Delete on every device** (the page's own deletion, asking no more: the
tombstone goes everywhere, unasked) or **Remove from this device only**
(`remove-here`, i.e. `syncexchange.remove_here`), offered or refused in
words from `can_remove` (*sync has not finished with it yet*, *it is open in
an editor*, *this is the only copy*…). With no partner the page's own box is
unchanged. `lib/syncpage.js`: `ParsehSync.askDelete(thing)` → `'plain'` (no
partner) | `'everywhere'` | `'here'` | `null`.

**A thing that is not on this device** (a0.8.5). The box is asked for a thing
a page still shows after sync took it away, or one kept on a partner only.
`delete-choice` then also answers `gone` (`devicespage.gone_words`, from
`syncexchange.gone(owner)`), and the box says which of two cases it is:

- **deleted** (the whole thing's own row is a tombstone here: a partner's
  deletion taken, or this device's): no red button, a notice in the box's own
  style, *“hp1” was already deleted on bruno-kubuntu (yesterday 21:10).*, and
  one button, **OK**, which presses the page's own delete door; the door
  answers that it was already gone, and the page takes it away;
- **elsewhere** (`elsewhere` rows: removed from this device, or never fetched):
  *“hp1” is not on this computer. It is on bruno-kubuntu.*, with **Delete on
  every device** and no *Remove from this device only*. The page presses its
  own door, and the door, for a thing that is not here, calls
  `devicespage.delete_gone` → `syncexchange.delete_elsewhere(owner)`: a
  tombstone is written HERE for each of its units, its vector the partner's last
  seen one (`elsewhere_vv`, kept at every pull and by `remove_here`) merged and
  bumped once by this install, so the partner takes the deletion at its next
  sync as any other (kept there for a day) and nothing comes back. A version
  changed there since this device last pulled is not behind the tombstone: the
  edit wins, as always. The pull no longer lists as *on <partner>* a unit whose
  tombstone here is ahead of the partner's row.

The doors that answer for a thing that is gone, in words and never a bare 404:
a book's `__delete` (`{"ok": true, "gone": true, "said", "state", "everywhere"}`,
the Books page written again), a video's `/youtube/api/delete` (the same, the
video found by its id in the log, `devicespage.video_unit_known`), a deck's
`DELETE /exercises/api/decks/<folder>/<slug>` (the same, `deckroutes._deck_gone`;
one sync knows nothing of is still "deck not found"). The studio's document door
answers 404 for a gone document, which its page takes as gone: the card goes and
the toast says *“…” was already gone from this computer*. The app's select bar
(`lib/appholds.js`, every shelf) asks `delete-choice` first: one thing not on
this device gets the notice (**OK**, or **Delete on every device** for one kept
on the computer only), never "to the bin", and the shelf then says the door's
words. A Words set's door (`wordlist` `set-delete`) still refuses one ("there is
no such set"): the Words lanes'.

**What a deletion by sync leaves behind** (a0.8.5). The deletion takes the
unit's own files; a book's build (`reader/`, its PDF, LaTeX's files) and a
video's derived files (`waveform.json`, `parts/`, `build/`) are no unit's and
stay in the folder for the day the kept copy lasts, so a thing put back finds
them. When `synckeep.clean` lets that kept copy go, the folder goes with it
(`synckeep._leftover`) -- unless the thing is back (`book.json` or `video.json`,
or a row that is not a tombstone) or a note kept in it is still alive.

The sentence under **Delete on every device** says what happens: *It goes to
the trash here. On <partner> it is deleted at the next sync, and kept there for
a day.* A deletion that arrives by sync is kept by `synckeep` for a day
(Settings → Devices puts it back), never put in a trash.

**Another version as an editor opens.** `other_versions(uid)` asks every
reachable partner (not one that only calls) at once with `rules.when`, at most
`OTHER_TIMEOUT` (2.5 s); one whose vector is ahead (`"newer"`) or diverged
(`"both"`) is listed. The editor's page (`syncpage.js` `hold()`, through
`otherVersion`, which waits at most 4 s and then opens the editor anyway)
offers **Take <partner>'s version** (`take_version`: `Pull.take(force=True,
why="newer")` under the partner's lock, this computer's kept for a day) or
**Keep editing this one** (the next sync's newest change wins).

The ops, on lane A's router: `rules.when {units, prefix}` → `{rows: {uid: {at, hash,
deleted, vv}}, prefix}` (`vv` since a0.8.0; `prefix` since a0.8.11: every unit there whose
name begins so, named or not, at most 50,000; an older Parseh ignores it and does not repeat
it), `rules.outbox {upto}`. `newer_there(prefix)` asks every partner so, and says what each
has newer (the Words, before a backup is put back). The old ops
`rules.decided`, `rules.ask`, `rules.answer` and `rules.drop` still answer an
older partner, harmlessly: nothing is recorded, nothing is asked.

### The Python API the pages call (lane E)

```python
settled() -> [{"id", "what": "back" | "newer", "unit", "title", "partner", "partner_name", "at",
               "units"?, "deleted_here"?, "here_won"?, "kept"? (a kept id), "diff"? (a diff id)}]
settled_drop(sid) -> {"ok"}
note_settled(partner, entry)        # one line per thing and partner, replaced by a later one; 14 days, at most 40
other_versions(uid, timeout=OTHER_TIMEOUT) -> [{"partner", "name", "state": "newer" | "both", "at"}]
take_version(uid, partner) -> {"ok", "taken", "kept"} | {"ok": False, "error": words}
identical_summary(partner_id) -> {"replace", "add", "delete", "lost": [{"unit", "title"}], "jobs": [...]}
                                                                  # RuntimeError: unreachable
make_identical(partner_id) -> {"ok", "diff_id", "replaced", "added", "deleted", "failed"}
kept() -> [{"id", "unit", "title", "why", "partner", "partner_name", "at", "until"}]
put_back(kept_id) -> {"ok", "unit" | "error"}
diffs() -> [{"id", "unit", "title", "at", "size"}]
diff_path(diff_id) -> path            # KeyError when there is none
delete_diff(diff_id) -> {"ok"}
out_of_date() -> [{"unit", "title", "what": ["the PDF", "the reader", …]}]
is_out_of_date(uid) -> bool
JOBS, CANCEL_JOBS                     # lane D: fn(partner) -> [job]; fn(partner, jobs)
```

The same API is one JSON door for the page and the tests:
`POST /settings/api/devices/rules {"do": "settled" | "settled_drop" |
"other_versions" | "take_version" | "identical_summary" | "make_identical" |
"kept" | "put_back" | "diffs" | "diff" | "delete_diff" | "out_of_date", …}`
(gated as `sync.devices`; `"diff"` answers the file's text).

### Make this computer identical

`identical_summary` compares this computer's log with the partner's rows for
every unit held here: **replace** (both live, different), **add** (only there),
**delete** (only here, or a tombstone there), and **lost**: units where this
computer has a change of its own the partner lacks. `make_identical` then, under
the partner's sync lock and with no question: takes each of the partner's
versions (`why="identical"`, kept for a day), deletes here what the partner does
not have, drops this computer's pending rows with that partner, cancels the
jobs `JOBS` listed, and
writes ONE diff file of the lost changes. The partner is not written. Settings
that are this device's, `holding.json` and the partners are not units and are
never touched.

### Diff files

Text gets a unified diff, a `.json` file its changed fields, a setting its
changed fields, a media file one line saying the discarded version is kept for a
day. Each file is headed with the unit's title and id and which side was kept.
They stay in `config/sync/diffs/` until the person deletes them.

### Out of date

Read from the builds' own records (lane G, `lib/syncbuilds.py`, below):
`is_out_of_date(uid)` is true when this computer's build of the unit was made
from a source hash other than the current source's, and no partner has said
(in its last `sync.have`) that it holds a build of the current source. A
partner that rebuilds after a change sends its build at the next sync, and its
arrival clears the mark by itself; a rebuild here clears it as well. Nothing
rebuilds on its own. `out_of_date()` names the parts: "the reader", "the PDF".
A build from before the records (no `.built-from.json`) is marked as made
from another source when a partner's version of its source is written here
(`ON_TAKEN` -> `syncbuilds.note_taken`), so it shows out of date and a
partner's recorded build replaces it.

Tests: `tests/test_sync_rules.py` (every rule through `tests/syncfake.py`), and
`tests/smart/two/exchange.py` tests 3–7 (two real installs, kept apart by
freezing one process with SIGSTOP: the newer change, a deletion unasked, a
deck deleted while studied elsewhere coming back whole, make identical, an
editor offered the newer version, the delete box).
<!-- end lane C -->

<!-- lane E: the pages -->
## The pages: Settings → Devices, the delete box, the leases (lane E)

`lib/devicespage.py` draws **Settings → Devices** (`/settings/devices/`) and a
diff file (`/settings/devices/diff/<id>`, `?download=1` to save it); its
**Settled by sync** list (`[data-settled]`, a0.8.0) replaces the questions:
one line per thing sync settled by itself, with **Put this computer's back**
(while the replaced version is kept), **Read the diff** and **Dismiss**. An old
link to a question (`/settings/devices/question/<id>`) says that sync asks no
more questions. `lib/syncpage.js`, loaded by `lib/parseh.js` on every page and
by the studio's templates, draws the **out-of-date mark**, holds the editors'
**leases**, offers **another version** as an editor opens, and draws the
**delete box** (`window.ParsehSync = {askDelete, otherVersion}`). The other
lanes' modules are imported lazily, by name: until one is there the page says
which part is missing.

| route (POST) | who | body | calls |
|---|---|---|---|
| `overview` | computer | — | C `settled` `kept` `diffs` `out_of_date`; D `switches` `capabilities` `jobs`; B `holding` `status` `elsewhere` |
| `sync-now` | computer | `partner`? | B `sync_now` |
| `identical-summary`, `make-identical` | computer | `partner` | C `identical_summary`, `make_identical` |
| `switches` | computer | `send`?, `accept`? | D `set_switches` |
| `holding`, `fetch` | computer | `languages`/`units`; `unit`, `partner` | B `set_holding`, `fetch` |
| `put-back`, `diff-delete`, `job-cancel`, `settled-drop` | computer | `id` | C `put_back`, `delete_diff`, `settled_drop`; D `cancel` |
| `unit` | any device let in | `unit` or `path` | C `is_out_of_date`; synclock `editing` (a count) |
| `other-version`, `take-version` | any device let in | `unit` or `path`; `partner` | C `other_versions`, `take_version` (409 with the reason in words) |
| `delete-choice`, `remove-here` | any device let in | `unit`, `path` or `kind` + `id` | the owner (`owner_of`); B `can_remove`, `remove_here` (refused in words) |
| `lease-open`, `lease-keep`, `lease-close` | any device let in | `unit` or `path`, `holder`; `token` | synclock `open_editor` (409 in words when Busy), `keep`, `close_editor` |

All under `/settings/api/devices/`.

A page names its unit by `body[data-sync-unit]` (the studio writes it for a
document or a note) or by its address: `/books/<folder>/<slug>/…`,
`/youtube/v/<id>/` (found among the language folders), `…/deck/<folder>/<slug>`.
The leases: the studio editor for as long as its page is open (its text is
read-only while a sync writes, with a note that says so), the video player's
phrase editor, an exercise's form on a deck (`item:<deck>/<id>`) and a deck's
options (`deck:<folder>/<slug>`); renewed every minute, given back on close and
on `pagehide`.
<!-- end lane E -->

<!-- lane D -->
## Jobs: `lib/syncjobs.py` (lane D)

A heavy piece of work runs where the person chooses: on this computer, or on a
paired one that accepts jobs and can do it (*Where a job runs*, below); the
result comes back. (Until a0.8.7 a job left only a computer that *could not* do
it.) Two switches, **both off on a fresh install**,
kept in `config/sync/jobs-switches.json` (this device's, never synced):
"send heavy jobs to paired computers" and "accept jobs from paired devices".

### The record, and why it is not a synced unit

A job is a record in the **asking** computer's `config/sync/jobs.json`: `kind`
and `args` (what to do), `unit` and `unit_hash` (on what, at which version, or
the values themselves in `args`), who asked, who took it, its state, the
reason. The asker alone decides who has it, so taking is an exchange and not a
race. A job whose computer was chosen (`prefer`) is offered to that one and to
no other, ever; one without a choice (an older install's, a quick kind) is
offered in turn: it offers the job to **one** partner at a time (`jobs.offer`), and only
the answer "taken" makes that partner the holder. An offer that got no answer
is asked about (`jobs.state`) before anyone else is offered the job. A synced
record would have made two partners that took one job a conflict for the
rules to settle afterwards.

| state | the page says | |
|---|---|---|
| `waiting` | "waiting for <the computer chosen>" ("waiting for a computer" where none was) | nobody has it; it waits whatever the silence, never failing for it and never ending by itself. `stuck` in the view: that computer does not answer or does not take it now; `say` is then "waiting for Desk since 14:20: it does not answer" (`since`: when the waiting began, the day too when that is not today), on the page, in the list of tasks and after a restart, with **Cancel** and **Choose again** |
| `taken` | "on <partner>" | the holder answers `jobs.state`; silent for more than `DEADLINE` (120 s), the job is given back (`waiting`) and the partner told so (`jobs.drop`) when it is reached again |
| `done` | "done" | the result is here |
| `failed` | the reason in words | the partner said why |
| `cancelled` | | taken back here; the holder is told |

**The result comes back as ordinary changes.** Before it works on a unit, the
partner **holds** it at the asker's version: a different hash makes it answer
"retry" and pull the owner from the asker (`syncexchange.fetch`, which also
takes in a book it had left out). What the pipeline writes into the unit reaches
the asker through the exchange (`sync_from(taker, only=owner)` as soon as the
job is done, and the scheduler anyway). What sync never carries -- a built PDF,
a reader -- comes back as the job's **output files** (`jobs.blob`, by sha256, in
chunks), written into the asker's copy under the book's `pathlock`. A small
answer (an estimate's times) comes back in `result`.

### Where a job runs: `lib/jobplace.py`, `lib/jobs.js` (a0.8.8)

The owner's rule: *it must be clear where the operation is being performed*, and pressing a button must not decide it
in secret. One piece of page and one answer serve every kind.

**Before the press.** `ParsehJobs.where(host, {kind, args})` (`Parseh.where` waits for the script) draws this computer
and every paired one: what each has for the job and how long it takes there, in that computer's own words; a computer
that cannot says why. It asks `POST /__jobs/where {kind, args}`:

```
{"ok", "kind", "send", "app", "here": {id: "here", name, label, can, why, has, time} | null,
 "computers": [{id, name, can: true|false|null, reachable, why, has, lacks, time}],
 "chosen": "here" | id | null, "lost": why the last choice is not taken, "kept", "off", "off_link"}
```

`has` for a gloss is its parts by the names of the cards in Settings → Reading help; `lacks` (a0.8.11) the own
dictionaries of the pair's two languages that it could have and has not (*without the Persian dictionary in Persian*), from
its capability `own_missing`, "" where an older Parseh says nothing of them; `time` is that computer's own
measured pace for the pair (the capability `gloss_pace`, only what was timed with the parts installed now), and *not
timed yet on <name>* where nothing was measured: no number is made up. Other kinds have no time. Asked from another
device's browser, `label` is the computer's name, since "this computer" would be the wrong one there. A page with
little room asks for the one-line form (`compact`), and `quiet` draws nothing where there is nothing to choose.

**The press** carries `send_to`: `"here"` or a computer's id. `jobplace.decide(kind, args, body)` is what every door
asks: `here` (it does the work), `send` (202 with the job), `refused`, or `ask`: 409 with `jobs.places`, which the
panel draws as *Do it on this computer* and *Send to <name>*. A press that names no place runs here only where no other
computer could have done it. So a button with no room for a choice (a card's **build**) asks, and nothing starts before
the answer. An add page's transcription has two places: `send_to`, and `align_on` for the exact word times alone.

**The choice a page opens with** (a0.8.8). In the bar at the head of a page (a book's PDF, a document's) the choice is
drawn as the page opens, from the last answer: drawn when the answer came, it added a row and moved the text down. The
answer is kept in `config/sync/jobs-before.json` (this install's, never synced) and goes with the page in the cookie
`parseh_where_<kind>`; it cannot be used until the fresh answer is there. `syncjobs`' own thread asks the paired
computers once after a start, a pairing, a computer that came back and the switch turned on, so a browser's first
opening has it too. With nobody to send to there is no cookie.
In a book the room for the whole bar, this choice and every other late button, is kept from the first frame: `lib/parseh.js`
`barRoom`. A script that adds a control to the reader's bar adds it to `measured()` there.

**The start of the choice.** The last one of that kind (`config/sync/jobs-places.json`, this install's, never synced),
else this computer when it can, else the one computer that can. A remembered computer that is silent, no longer accepts
or can no longer do it is said (`lost`) and **nothing** is chosen in its place. A choice made on the page behaves the
same: when its computer cannot any more, the choice is empty, never another computer.

**Never moved, never given up.** A job sent to a computer waits for that one, however long; only the person ends the
wait. *Choose again* in the list of tasks takes the job back and opens the page it was asked from (`meta.asked_at`, the
press's `Referer`). A transcription is chosen again **with its recording**: `POST /youtube/api/transcribe/move {job,
send_to}` (`sttjobs.move`) takes the job back and runs it here or on another computer, and the add page draws the choice
again under *Waiting for Desk since 14:20…*. A lent word alignment waits in the same way (it used to give up after
fifteen minutes); it can be sent elsewhere, or done without (*Keep Whisper's own word times*).

**While it runs, and after.** The page says it beside the progress (`ParsehJobs.said`: *Glossing on Desk — 3 of 12
sentences*), the list of tasks in its label or stage (`jobplace.here_said`), and what stays says it later: a gloss's
record keeps `on`, `{"id", "name"}` of the install that made it (`jobplace.stamp`): the id, since a computer can be
renamed and two can carry one name, and the name it had, since a record outlives a pairing. `jobplace.on_said` says the
name the computer has now where it is this one or a paired one, else the name kept, and nothing where this install is
paired with nothing. Two computers of one name are told apart by the start of their ids, *Desk (3f2a)*, wherever a job
names one (`syncjobs._told_apart`). A book or video exported for someone else carries no `on`, and one that comes from
an older Parseh with it loses it as it is put in (`lib/bundle.py`).

**An older install at the other end.** Nothing new travels in a job: which computer was chosen, and since when it is
waited for, are the asker's alone. `gloss_pace` is one more key of the capabilities, which an older asker keeps and does
not read; from an older partner it is absent, and the choice says *not timed yet*. a0.8.7 keeps the keys it does not know
in `glossing.json`, so `on` passes through it whole; but when it glosses a chapter again it writes its own `at` and
leaves the earlier `on` there. So `on` in that file repeats the landing's `at`, and is believed only while the two agree
(`glossjob.made_on`). A sentence's record it writes anew, without `on`.

**Work that starts without a press**, and what decides its place. The list of tasks names the computer for each:

| work | started by | its place |
|---|---|---|
| exact word times after a transcription | the transcription's end | chosen before the press (`align_on`); sent whole, a transcription has them made where it runs |
| the reader made again after glosses land | the gloss job | the computer that glosses; its files come back with the job |
| the machine's readings of a practice pack | the pack's end | this computer, where the pack was built (never lent) |
| the LaTeX drawings of many documents | the person, once for all | this computer (never lent as a batch: one drawing is, from its frame) |
| the readers an older Parseh built, made again | the start, on a device | that device |
| glossing, counting, a pack, left open when Parseh stopped | the start | where it was running: a task goes on where it is, a sent job goes on waiting for its computer |
| a job accepted from a paired device | that device's person | this computer, said "for <device>" |

**The doors that ask** answer 409 with `jobs.places`, and every page that presses one goes through `Parseh.lend` (`ParsehJobs.fetch`,
waited for where `lib/jobs.js` has not arrived yet), which draws the question: no page shows it as a bare error.
The studio's pages do not load `lib/parseh.js`: they call `ParsehJobs.fetch` themselves.

**Sending off.** Nothing leaves, nothing is asked: the page says *Runs on this computer* and that a paired computer
could be asked to do it once sending is on, with the link to the switch.

A kind that cannot be sent says so before it starts: **Gloss those passages again** of a book's names (passages
scattered through the book, and a `gloss` job is one stretch).

Not chosen before the press: the quick kinds (`translate` in the Words page, `choose`, a word read), which a page waits
for and which say which computer answered (asked first: the one last chosen for glossing, where it can, then the others:
`syncjobs.asked_first`); and a LaTeX drawing, which this computer makes by itself when it can, and
which another one makes only from its frame's button. A YouTube recording is always made where the page is open; only
its transcription moves, and the chosen computer's line says so before the press.

### The kinds, each an existing pipeline called as it is

| kind | args | a computer can when | runs |
|---|---|---|---|
| `book-build` | `what`: pdf / html | `reader` (+ `latex` for the PDF) | `bookbuild.start`, polled; the PDF and the reader come back as files |
| `estimate` | `kind`, `start`, `end`, `texts`, `values`+`times` (read here), or `inner` (the recording in the unit) and `rate` | `estimate` (NumPy) (+ `ffmpeg` without values) | `wavealign.estimate_pieces`; `FINISH["estimate"]` (serve.py) makes the door's answer |
| `narration-align` | `narration`, `force` | always | `lib/timestamp.py`, then the reader: the `.tex` comes back through sync, the reader as files |
| `transcribe` | `lang`, `model`, `exact`, `duration`, `marks`, `source`, `second_pass`, `mode` (the CPU or the graphics card chosen here; the partner falls back to its CPU when it has no card ready, and the review's notes say so); the recording as an input | `whisper` holds the model | `sttjobs.run_lent`; the finished job comes back as `transcript.json` (lane D2) |
| `word-align` | `lang`, `audio` (the input's name); the recording (`audio.pcm`, or the film) and Whisper's `segments.json` as inputs | `aligners` holds the language | `lib/ctcalign.py` in the speech runtime, as the worker runs it; the aligned segments come back as `segments.json` (lane G) |
| `doc-build` | `scale`, `size`, `mono` (the page's PDF options); the unit is the document | `compilers` holds `xelatex` | the studio's `build_pdf` (`studio.build_lent`, handed in as `DOC_BUILD`), under the document's lock; `build/*.pdf|.tex|.html` come back as files, `meta.json` (which says it was built) through sync, and the asker records the PDF's source (lane J) |
| `latex-draw` | `blocks`: `[{tex, theme, inline, ck, compiler}]`, every drawing of one page this computer cannot make, ONE job | `compilers` holds a block's compiler | `latexdraw.draw` for each block whose content key the partner resolves to the same `ck`; each drawing's svg/pdf/json/tex/log come back as `<ck>/<name>` and are written by `syncbuilds.put_drawing` -- filed by their content key, as lane G files a drawing sync brought (lane J) |
| `translate` | `from`, `to`, `text` (one sentence, at most `TRANSLATE_MAX` = 2000 characters; none where it is only asked which computer can: a job without one is refused); no unit, no file | `translate` lists `"from-to"`: a translator that runs on the server is installed for it (`translators.installed_for`, `runs == "server"`; one that runs in the page needs an open page and serves no job) | `translators.translate` for each such translator in the seam's order; the result is `{"text", "by": the translator's credit with `runs: "server"`, "from", "to"}` in `jobs.state`; no file (a0.8.3, the Words page after the answer: `docs/words.md`, *After the answer*) |
| `gloss` | `surface`: book / video, or (a0.8.7, part B) text / sentences: a text's unit `text:<folder>/<id>`, or `sentences` with a `source` (`dictionary:<entry id>`) and no unit, glossed into the computer's sentence store by `texts.gloss_sentences` and back by sync as `textsent` units; `code`, `gloss`, `variety`, `first`, `last` (the stretch, as the sheet picked it on the asker's copy), `mode`: fill / perfield / regloss; the unit is the book or the video | `gloss` holds `"code-gloss"`: Parseh can gloss the pair there (`glossjob.installed`, a dictionary at the least); its value lists the levels installed (`dictionary`, `analyzer`, `chooser`, …), which `who_can` gives each partner's row as `levels` | `glossjob.start` on the computer's copy, polled every second and said as the sheet says it (*Glossing — 12 of 57 sentences*); a re-gloss is confirmed there (the asker pressed it); the glosses come back by sync with the unit (`glossing.json` with its doubt record, the `.tex` or `annotations.json`), and a book's reader as files (a0.8.7, part A) |
| `review` | `do`: `prepare` / `take`; `surface`: book / video / text (their unit), deck (`where`: the pair; the computer reads its own pack, and the corrections come by the exchange as `wordmean` units; a0.8.11) or entry (`where`, `headword`, `sentences`: the computer reviews the entry the sender showed, told by its headword and sentences, never by its row's number, `glossreview.sent_entry`); a text's and an entry's `prepare` brings its `records`, the glosses (a0.8.8); `share` or `count`, `level` and `older` (a0.8.8), `part`, `replace` | `reviews`: 3 on every install but the app (2 from a0.8.8 to a0.8.10, which know no deck and are sent none; `true` at a0.8.7, which knows the level `doubted` alone and is sent no other, nor an entry: it would take its own row of that number) | `glossreview.prepare` or `take` on that computer: the result is the folder, the request and the counts, or what was changed; the glosses go back by the exchange, a book's reader as the job's files (`docs/glossing.md`) |
| `gloss-count` | `code`, `gloss`; no unit | `gloss_count` lists `"code-gloss"`: the pair's sentences people translated are there (or both halves through English are counted), by the files alone | `glosscount.start`, polled and said in its own steps; the counts **stay on that computer** (`lexicon/<key>-<gloss>.corpus.db`), where its glossing reads them; the result is `{words, pairs, line}` and nothing else (a0.8.7, part A) |

**Who sends a `gloss` job.** The reader's sheet and the player's panel, on Parseh's way: a device in the app mode
always (it glosses nothing itself), and a computer whenever the person chose a paired one (a0.8.8; before, only a
computer without the pair's dictionary).  The same press asks the door (`__glossjob/start`,
`/youtube/api/glossjob/start`), which answers 409 with the partners that can (`ParsehJobs.fetch`, `{defer: true}`:
*Send to <computer>*); sent, the sheet follows `/__jobs/state` in words (*Sent: waiting for <computer>*,
*Glossing on <computer> — 12 of 57 sentences*, *Done on <computer>:
the glosses are back here.*) and offers *show the new glosses*, which loads the page again.  The state answer says
`sends` and, on a device, who glosses it (`installed.say`: *This device glosses nothing itself: <computer> does it
(with dictionary, analyzer)*); a job sent from the page and not ended is followed again when the page opens.  The
app's add-a-video flow has a third way, *Parseh, on a computer of yours*, drawn only where a paired computer has the
pair: the video is started empty, then the whole of it is sent as one `gloss` job.  The meaning count's row (Reading
help, the app's and the computer's) sends `gloss-count` the same way from a device.

### A button's job: `translate` (a0.8.3)

The one kind a person waits for with the page open, so it is **quick** (`QUICK = ("translate", "choose")`) and is
handled apart from the rest:

- **It never makes a computer busy.** `op_offer` counts busy without the quick kinds and takes one even while it
  works on `MAX_DOING` others; it runs inline in the offer's own request's place (`_work` returns before
  `syncexchange.request`: nothing to fetch, nothing to bring back but the line).
- **It is followed fast.** While one is open, the asker's loop runs `step(QUICK)` every `QUICK_TICK` (0.2 s) between
  its full steps (`TICK`); the page follows `/words/api/live-job` every 250 ms.  Measured on two installs over the
  real pairing on this computer (`tests/app_words_after.mjs`): the tap to the line in 0.4 to 0.8 s with the made-up
  translator; see the hand-over for quickmt's.
- **It is refused at once, in words.** Where the chosen computer said it cannot (`_need` false, or its offer
  refused: does not accept jobs; has no translator for X into Y), `_place` fails the job with that reason instead
  of waiting for it, so the page says it at once.  The page's own deadline (`wordsafter.DEADLINE`, 30 s) covers the
  silence of another device's computer that is off or out of reach -- silence, not refusal: the job is cancelled
  then, and the page says so and how long it waited.
- **It is announced nowhere.** No notification, no line in the activity, no row in Settings → Devices' Jobs list
  (`jobs()` and `news()` leave the quick kinds out): the page that asked shows it.
- **It is kept no longer than it is read.** `forget_result(job_id)` -- called by the page's door once the line is
  read, or when it gives up -- strips the sentence and the reading from the asker's record, and the partner drops
  its copy (`jobs.drop`); an ended quick job goes from the record after `QUICK_KEEP` (10 minutes), not `KEEP_DONE`.
- Who may ask: an install whose **send** switch is on -- always on a device in the app mode, off by default on a
  computer, as for every kind.  Only computers already linked are offered (`_partners()`): the page pairs nothing.

**`choose` (a0.8.7) is the other quick kind:** what Parseh itself chose for a chunk's words, or for a word tapped in a
Words sentence (`glosspage.here`), read for a device by a computer whose capabilities say `choose` and the pair under
`gloss`.  Since a0.8.11 it is a job only towards an older Parseh: `syncjobs.choose_now(q, lacks, deadline)` asks the first
computer that can by ONE CALL, `jobs.choose`, and the next where one is silent or refuses, inside the page's own request
-> `(result, None)` or `(None, why in words)`.  A computer whose capabilities do not say `choose_now` is asked by the quick
job (`ask_now`), whose record is emptied as it returns.

**No sentence of a quick job is ever in `jobs.json`** (a0.8.11), on either side: `_save` writes such a record without its
text and without its answer, which are held in memory alone (`_written`). So a restart ends it: the asker's is cancelled,
and the one working on it answers `unknown`, as for any job it lost.

### The ops (registered through `syncroutes.register`)

```
jobs.caps   {}                              -> {"ok", "caps", "name", "install"}
jobs.offer  {"job": {id, kind, title, args, unit, unit_hash, asked_by_name}}
                                            -> {"ok", "taken", "name"?, "why"?, "retry"?}
jobs.read   {"code","text","at","len"}      -> {"ok", "reading", "why", "token", "name"}: a word read in its
                                              sentence by this computer's analyzer (docs/dictionary.md); no job
jobs.choose {"q": glosspage.here's question} -> {"ok", "result"}: what this computer chooses for a chunk's words (a0.8.11);
                                              no job
jobs.state  {"id"}                          -> {"ok", "state": running|done|failed|cancelled|unknown,
                                                "say", "reason", "result"?, "outputs"? [{inner, sha, size}]}
jobs.blob   {"id", "inner", "offset", "length"} -> {"ok", "size", "chunk"}, the bytes
jobs.drop   {"id", "cancelled"}             -> {"ok"}   (the asker has the result, cancelled, or gave it back;
                                            "cancelled" true: an offer of that job read after this is refused,
                                            as the two may wait together on a computer that was silent)
jobs.input  {"id", "inner", "offset", "length"} -> {"ok", "size", "chunk"}, the bytes
                                            (served BY THE ASKER: a job's input file, lane D2)
```

Only the computer that asked a job may ask about it, fetch its files or drop it.
A computer works on `MAX_DOING` (1) job for others at a time; a busy one says
so and the job waits for it or goes to another.

### The Python API (lane E's pages call these)

```python
switches() -> {"send": bool, "accept": bool}
set_switches(send=None, accept=None) -> switches()
capabilities(partner_id=None) -> {"whisper": [models], "latex": bool, "aligners": [langs],
        "analyzers": [langs], "gpu": bool, "accepts": bool,
        "reader", "estimate", "ffmpeg", "narration", "compilers": [the TeX compilers latexdraw finds],
        "send_only": bool, "known": bool,
        "translate": ["it-en", ...],   # the directions a translator that runs on it reads (a0.8.3)
        "gloss": {"fa-en": ["dictionary", "analyzer"], ...},   # the pairs Parseh glosses there, with the levels (a0.8.7)
        "own_missing": ["fa", ...],   # the languages whose own dictionary it could have and has not (a0.8.11)
        "choose": bool, "choose_now": bool,   # says what it would choose for a word; and in the call itself (a0.8.11)
        "gloss_count": ["fa-en", ...]}   # the pairs whose meanings it can count (a0.8.7)
        # None = this computer, worked out from what Settings has installed; a partner's = what it last said
jobs() -> [{"id", "kind", "title", "state", "asked_by", "asked_by_name", "taken_by",
            "taken_by_name", "reason", "at", "unit", "say", "mine"}]   # newest first; mine=False: done here for another
cancel(job_id) -> {"ok"}
waiting_here() -> [the jobs asked here that are waiting or on a partner]   # lane C's "make identical"
# and for the pages that start jobs:
can_here(kind, args) -> (bool, why);  who_can(kind, args) -> [{"id", "name", "reachable", "can"}]
ask(kind, args, title, unit=None, prefer=None) -> job;  view(job_id);  latest_for(kind, unit)
start(), stop(), step(), register()        # serve.py starts the asker's loop after the exchange
activity_entries(entry, keep, now)         # kind "job" on the activity list
```

### A job cancelled while it runs

The computer that has the job stops working on it (a0.8.8, `lib/stopping.py`): within about half a second of the
asker's `jobs.drop`, by one mechanism for every kind. The job's thread says how it learns of the cancel
(`stopping.job`); a program is started through `stopping.run` (a process group of its own, all of it ended), and work
of Parseh's own asks between two steps (`stopping.check`: an estimate, the sound it reads).

- **Only what the job began is ended.** A build or a count already running there, or asked for there since, goes on.
- **On the disk before it is answered.** A count and a glossing are tasks (`lib/tasks.py`), and the task's record names
  its job (`lent`): the cancel tells the task itself, so a computer killed right after does not go on with it at its
  next start, and a cancel that arrives after a restart stops what went on (`_end_lent`). A drop that is no cancel (the job failed,
  or was given back) stops nothing by itself.
- **Offered again, it goes on.** A computer that was restarted, or was silent for too long, is offered the same job
  again: it takes up the task that carries the job's name, running, stopped or done, and starts none beside it
  (`_taken_up`).
- **What it writes over is whole after.** A book keeps the last whole PDF, a document its last PDF
  (`stopping.whole`); a book's reader is never half written, and an edit's made meanwhile stays (`lib/readerfiles.py`); a chapter and the times are written whole or not at all (`lib/timestamp.py`).
- **Kept:** the glosses already made; and once a narration's new times are in the book, its reader is made with them.
- **Left to finish, a few seconds each:** one sentence translated, *What Parseh chose*, a review prepared or taken in.
- **Parseh itself stopped** in the middle (the page's Stop, SIGTERM, Ctrl-C, the terminal's window closed):
  `stopping.end_all()` ends every such group and puts back what was being written over. A build pressed on this
  computer's own page, of a book or of a document, goes the same way under `stopping.ours()`: no cancel of a job ends
  it, Parseh's own end does, and the last whole PDF stays. Every other program of Parseh's is ended by
  `lib/ownprograms.py`, asked first. With neither `job` nor `ours` round it `stopping.run` is `subprocess.run`.

### The doors the pages use

A door whose work this computer cannot do answers, when "send" is on, **409**
with `error` (why, in words) and `jobs: {"kind", "send": who_can(...)}`; the
same request with `send_to: <partner id>` answers **202** with the job.
`lib/jobs.js` (loaded by `parseh.js`) wraps `fetch` for such a door: it draws
"Send to <partner>", then follows the job at `GET /__jobs/state?id=` ("waiting
for a computer", "on <partner>", "done", with Cancel: `POST /__jobs/cancel`),
and hands the page the result as if the work had been done here. With "send"
off nothing changes: the action runs here or says it cannot, as before.

- a book's build (`<book>/__build`, the library's card and the reader):
  `__build/status` follows a lent build in its own shape;
- estimate by the sound (`/youtube/api/estimate`, `<reader>/__clip/estimate`).

- a transcription (`/youtube/api/transcribe/start`, lane D2, below).

- a studio document's PDF (`/studio/api/docs/<id>/build`, lane J): the Build
  PDF button, and the out-of-date mark's "Build again", which clicks it.
  Without XeLaTeX here and with "send" on, the door answers 409 with the
  partners; `send_to` makes a `doc-build` job; `lib/jobs.js` (loaded by the
  document page) follows it and hands the page the build's answer
  (`result.build`), the PDF already written into this computer's copy.
  With "send" off nothing changes: `build_pdf` says there is no XeLaTeX.
  Only a document of the studio's own library is lent: a note beside a book
  or a video is never built, and a file opened from the computer is not a
  unit.
- the drawings a page cannot make (`/studio/api/docs/<id>/drawings/lend`,
  lane J): `{"look": true}` answers `{"send", "missing"}`; the document page
  (`markdown/app/static/latexlend.js`) then puts "Have a paired computer draw
  it" in every frame that says "This drawing is made with …, which this
  computer does not have" (`data-latex-kind="compiler"`, on a block's frame
  and an inline mark's), only when "send" is on. Pressed, the door makes ONE
  `latex-draw` job of all the page's missing drawings (409 with the partners,
  then `send_to`), and the page opens again when it is done. With "send" off
  the door answers 409 in words and the page offers nothing.

**A transcription lent by its sound (lane D2).** The partner cannot fetch a
YouTube video's sound (Parseh has no downloader: the sound is a browser tab's
capture, real time, on the device that plays it), so the asker records it as
always and the RECORDING TRAVELS:

- `start` without Whisper here and "send" on answers 409 `not-installed` with
  `jobs.send` (`/lookup/api/speech` also carries `lend`: the partners and their
  models, so the add page offers a partner's model); `send_to` answers **202**
  with the add page's usual token and `lent: {to}`. `lib/jobs.js` with
  `defer` hands that answer back to the page, which follows its own job.
- `sttjobs.start(…, lend_to=)` makes a job that asks nothing of speech to text
  here; its pieces, marks and wave arrive as always. Sealed, `lend_ask` asks a
  `transcribe` job whose INPUT is the recording (`ask(…, inputs={"audio.pcm":
  path}, deliver=folder)`; a film is sent whole as `film.<ext>`); `lend_look`
  follows it and the add page's status says the job's words ("Waiting for a
  computer…", "On A: …").
- The partner fetches the input from the asker: **`jobs.input {"id", "inner",
  "offset", "length"}`** -> `{"ok", "size", "chunk"}` + the bytes, by sha256,
  in pieces, served only to the partner the job was offered to or that has it.
  It runs the add page's own pipeline (`sttjobs.run_lent`: `start(lent_for=)`,
  `audio`, the real worker, word times and dictionary check included; nothing
  of it is kept there, no pending review, no activity entry) and hands back the
  finished job, in `asrpending`'s shape, as the output `transcript.json`.
- The asker takes it in (`_adopt`): the review's fields, the word times held
  under its own token, the recording kept for the review's listening; then
  "done", the usual review, a note "Transcribed on <partner>." The Whisper
  rechecks of the review need Whisper here, and say so.
- A partner silent past `DEADLINE` gives it back; nobody reachable, it waits.
  A restart of the asker cancels its open transcriptions (the recording was a
  temporary file).
- **What arrives whole, and what is no transcript (a0.8.3).** Every input and
  output travels by sha256, each piece and the whole (`_fetch_file`): a file
  damaged or cut on the way is refused where it arrives. A film is further
  checked where it is READ (`sttworker.load_media`): a decoded sound shorter
  than the file says (PyAV: the sound stream's length, else the file's) by more
  than `SHORT_SLACK` (5 s) and `SHORT_SHARE` (2 %) fails `film-short`, "The
  film's sound is 1:40:14 long, but only 0:12:03 of it could be read: …".
  A result whose segments are one line over and over is not a transcript
  (`sttjobs.looping`, the rule itself in `lib/looprule.py`): `LOOP_RUN` (5) or
  more segments in a row with the same words make a run, and runs covering
  `LOOP_SHARE` (half) of the recording or more fail `transcript-loops`, "From
  0:12:03 to 1:40:14 the transcript is the same line again and again (“…”, N
  times): …". The rule runs where Whisper ends (`_finish`) AND where a lent
  result arrives (`_adopt`), since a partner of an older Parseh does not apply it.
- **A loop is heard again before it is refused (a0.8.3).** The worker
  (`sttworker.listen`) keeps the same rule (`looprule.Watch`, the numbers sent
  in the spec's `loop`) as Whisper's segments come. The first time it holds
  over the part heard so far, that decode stops; the segments from the loop's
  first one on are dropped, and the rest of the sound, from that segment's
  start, is decoded again by the same model with `RETRY`: no
  `condition_on_previous_text`, the temperature ladder 0.0–1.0 with
  `compression_ratio_threshold` 2.4, `log_prob_threshold` −1.0 and
  `no_speech_threshold` 0.6 (faster-whisper's own defaults; beam, language and
  VAD as before). Its segments, moved onto the whole recording's clock, follow
  the ones before. Once, never more. If the rule then holds over the whole
  recording, the worker stops at once and fails `transcript-loops`, "… (“…”, N
  times), even when heard a second time with other settings, so it was not
  kept. …" (at most 300 characters, so it reaches the asker whole); the CPU is
  not tried after a card for it. The worker says `{"t":"retry","from":s}`,
  which the server passes over; its progress then goes back to that point.
  **The retry needs the WORKER at a0.8.3**, as the cut-film check does: a
  partner left at a0.8.2 hears a loop once, and the asker still refuses the
  looping result where it arrives, whatever the worker's version.
- **The review of a long video is kept (a0.8.3).** A pending review
  (`lib/asrpending.py`) may weigh `LIMIT` 256 MiB (the twelve-hour longest
  recording; a 1 h 40 min film's is about 17 MiB, over the 16 MiB of before),
  all of them `TOTAL_LIMIT` 2 GiB. A done job is forgotten `KEEP` (15 min)
  after it ended and comes back from disk when asked; one whose review could
  NOT be kept (`draft_save_error`, which says why and what to do) is never
  forgotten while Parseh runs, so its page, and the film it plays through
  `/youtube/api/transcribe/media`, keep working.

Tests: `tests/test_sync_jobs_stt.py` (two installs through `tests/syncfake.py`,
the real pipeline on the partner with the faster-whisper stand-in),
`tests/smart/fn/speech-lent.py` (two computers, each its own process and its own
speech to text over the faster-whisper stand-in),
`tests/sync_jobs_stt_page.mjs` (the add page in Chromium, the tab capture
stood in for).

**Exact word times on a paired computer (lane G).** The optional ONNX aligner
(`lib/ctcalign.py`, `getstt.ALIGNERS` / `aligner_ready`) runs inside a
transcription, after Whisper. A transcription made HERE with "exact word times"
asked, no aligner here for the language, "send" on and a partner whose
capabilities list that language answers **409** `aligner-elsewhere` with
`jobs: {"kind": "word-align", "send": who_can(…)}`. "Send to <partner>" posts the
same request with `send_to` while Whisper is here: the transcription runs here
(`sttjobs.start(…, align_on=)`), and when Whisper is done its segments and the
recording go to the partner as a `word-align` job; the aligned words come back,
replace Whisper's, and the review says "Exact word times made on <partner>." --
the video's `wordtimes.json`, written when the video is added, then travels
with the video like any edit. "Not now" starts the same transcription with
Whisper's own times (`align_here`). A partner that fails or stays away
`ALIGN_WAIT` leaves Whisper's times, with a note. Only one Activity entry
shows for a lent transcription or alignment: the add page's own.

**The drawings of LaTeX blocks travel as builds, and the missing ones are a
job (lane J).** A drawing another computer made travels as a build (lane G,
below), found by its content, so a computer without TeX shows it. A block NO
paired computer has drawn yet is the `latex-draw` job above: asked from the
frame that says it cannot be made here, never by itself and never with "send"
off; a page's missing drawings go as one job, to a partner that has one of
their compilers. The partner draws a block only when its own theme resolves
it to the asker's content key (themes sync, so they normally agree); one that
does not, or that fails, is named in `result.failed` and the others still come
back. A job that made none fails in words.

**Leftovers settled by lane G.** A device that says it only sends
(`syncid.device()["send_only"]`, a phone) shows it in `capabilities()` and
refuses every offer; a partner marked "removed you" (lane H) is never called by
the exchange (no pull, no nudge) until it is paired again; a runner that
answers `True` instead of a dict ends its job done.

Tests of lane J: `tests/test_sync_jobs_latex.py` (two installs through
`tests/syncfake.py`: the PDF with its record, a failure in words, the drawings
by the real runner with TeX stood in for, a block whose theme differs, a
partner without the compiler), `tests/smart/two/jobs.py`
`LatexJobsEndToEnd` (two real installs; B without any TeX engine on its PATH,
A's drawings made by its real TeX and its XeLaTeX for a document a script that
writes a real PDF), `tests/sync_jobs_latex_page.mjs` (the document page in
Chromium: the frame's button, Build PDF, both through "Send to <partner>").

The test seams: `CAPS_FORCE`, `RUNNERS`, `INLINE` (tests/test_sync_jobs.py) and
`SYNC_JOBS_FAKE` in tests/sync_harness.py (tests/smart/two/jobs.py,
tests/sync_jobs_page.mjs, which drives a card's build in Chromium).
<!-- end lane D -->

<!-- lane G -->
## Builds travel with their source: `lib/syncbuilds.py` (lane G)

A second computer that received a book's source and not its reader could never
read it without LaTeX, and a phone never has LaTeX. So builds travel, as files
that never change once written, named by their sha256 like every file in
transit.

**What a build is, and its record.** Per source unit, the parts:

| source | part | files (inner names, relative to the unit's folder) |
|---|---|---|
| a book | `reader` | `reader/**` |
| a book | `pdf` | the `*.pdf` at the book's top (`main.pdf`) |
| a document, a note | `pdf` | `build/*.pdf`, `build/*.tex`, `build/*.html` |

At a build's end the builder calls `syncbuilds.record(folder, parts)`:
`lib/bookbuild.py` (when a build job ends well: `pdf` -> reader and PDF,
`html` -> the reader), `lib/tex2html.py` (the reader, also from `./build.sh`
in a terminal), `markdown/app/server.py` `build_pdf` (after `store.set_build`,
so the record names the source with its `meta.json` saying it was built), and
a lent build written here (`lib/syncjobs.py`). The record is
`<unit folder>/.built-from.json`: `{"parts": {part: {"source": the unit's
hash (syncunits.snapshot), "at", "from"?}}}` -- a hidden name, so never part of
the source unit itself. The source is the one the build BEGAN with (a0.8.8): a
book edited while its PDF was made has a PDF out of date, and says so.

**Of two builds of one reader at once, the one that began last stands**
(a0.8.8, `lib/readerfiles.py` `turn`), whichever ends last: a build pressed on
a page never lies over the reader of an edit saved meanwhile, and neither does
a partner's. `<book>/.reader-turn` holds when the one in place began. It is in
no download and no backup, and a book brought in over this one throws it away
with the reader (`lib/bundle.py` `_is_derived`).

**A lent job's writing that was not kept** (a0.8.8, `lib/syncjobs.py` `WRITES`,
`_edited_over`). An alignment, a glossing or a review's answers taken in on
another computer, and an edit made here after it, before it came: the edit is
kept (the newest wins, whole), so what the job wrote is not in the book, the
video or that sentence of the text. The job then ends failed and says so, with
what to do again (*Align it again*, *Gloss it again*, *Prepare the review
again*), where the page said it was done. The computer that worked sends the
versions its job made (`wrote`); it is said only when the sync after the job
went through and neither the last of them nor a later one of that computer's
came here. Where a part is here (other sentences, or an earlier version) it
says "not all in it". A computer of an earlier version sends none, and nothing
is said of its glossings and reviews.

**A lent job's reader and PDF, and a book edited meanwhile** (a0.8.8,
`lib/syncjobs.py` `_write_outputs`). The computer that made them says which text
each was made from (`jobs.state`'s `made_from`, its own record), and hands over
the files as it made them, kept beside the job (`_keep`,
`config/sync/jobs/<id>/made/`: no part of a book, of sync, of a backup or of an
export) -- the reader's linked, or copied where the disk has no links, the PDF
copied, since LaTeX writes into the one there is. The edit, brought there by
sync before they were fetched, replaced the files, and the job never ended.
They go with the job: fetched, failed, cancelled on either computer, given
back, or forgotten by a restart; after `KEEP_DONE` if the asker never comes.
The asker,
after the sync that brings the job's own changes, compares that text with the
one it has: the reader is taken when the two are the same, else refused, and
made here if the one here is not of this text either; the PDF is taken, as one
out of date if it is of another text, unless the one here is of this text. No
time of the other computer is compared. A partner before a0.8.8 does not say:
its build is of the text it was sent, its alignment's or glosses' reader is
made here. WHICH TEXT stays is the ordinary rule's (the newest change of the
whole book): new times written there before the edit arrived replace the edit
if they are the later of the two, or go if they are the earlier.

**Builds are not units of their own.** They are files attached to their
source's unit, carried beside the change log rather than in it: a build has no
history to compare and nothing to ask, so it needs no version vector,
tombstone, question or day of keeping, and its id is its source's. The
partner's builds ride `sync.have`'s answer (`"builds": {uid: {part: {"source",
"files": {inner: sha}}}}`), their files come through `sync.blob` (which serves
a build's file by its sha too), and the receiving side writes them after the
units (`syncexchange.Pull.run`'s last step, `syncbuilds.after_pull`).

**The matching rule.** A partner's part is **taken** when the source it was
built from is the source this computer has NOW (the same unit hash), and this
computer's own part is missing, unrecorded, or recorded from another source.
Never asked, never a conflict: two builds of one source are the same reading.
A reader is put in place in one rename. A unit left out (`holding`) never has
its build fetched; a book being built here at that moment is left for the next
sync. A book whose build arrived has its library page written again
(`syncbuilds.ON_ARRIVED`, serve.py); the phone's shelf (`/m/books/`) and the
studio's library read the folders as they are.

**The Books page never lists what is not on the shelf** (a0.8.5). The page is a
file (`books/index.html`, so that it also opens from the disk), and sync changes
the shelf from outside every door that writes it. Two mends for one cause:

- **When `/books/` is asked** the server compares the shelf with the page
  (`serve.books_page_fresh`): `make_index.shelf_stamp` (each book's folder, its
  `book.json`'s and its reader's time and size; a few stats) against the stamp
  the page was written with (`<meta name="parseh-shelf">`), and writes the page
  only when they differ. This is the guarantee, for whatever changed the shelf:
  sync, a folder put there by hand, a restore, a crash between a move and a
  write. *write the list again* stays.
- **After a sync that changed a book here** the page is written once
  (`serve.books_page_soon`): `ON_TAKEN` and `ON_MOVED` for a `book:` unit,
  `ON_REMOVED` (new: after `remove_here`) and `AFTER_PULL`, debounced, so a
  sync taking ten books writes it once. A page that cannot be written says so in
  the server's log; it never fails the sync.

An open page learns it too: `/books/__glossing` answers the shelf's stamp, and
the page, which asks it when it opens and when its tab is shown again, is drawn
again when the stamp is not its own (once a stamp, never in a loop). Every
other shelf a person can have open does the same when it is shown again (the
tab, or the app brought back), from one door, `/api/shelf-stamp?kind=books |
videos | decks | docs | texts | names | words` (`make_index.shelf_stamp`, and `make_index.dir_stamp` over the
videos', the decks' and the studio documents' folders): the phone's `/m/books/`, `/m/videos/` and a
channel's page, and the computer's `/youtube/` and a channel's page
(lib/parseh.js `shelfWatch`, which reloads them), and the decks' page, on the
computer and in the app (`decks.js`, which draws its list again), and the studio's
library, on both (`app.js`, likewise); never while
cards are being picked. Since a0.8.8 the pages that draw a list of their own ask
too, through `Parseh.follow` (lib/parseh.js; the stamp is
`make_index.files_stamp`, each file's name, time and size): the Texts and an open
text (`texts`), the names of a book or a video (`names&book=` or `names&video=`),
and Your words and a pair's front page with Your sets (`words&code=&gloss=`).
They draw the list again in place, and only when nothing is being typed or
picked there: a sheet, a question or a field in use leaves the page as it is
until it is next shown. A study session is never drawn again under the learner;
what it writes is merged as ever. `make_index.py` writes the shelf it is told (`PARSEH_BOOKS_DIR`, which
the server passes), in one rename. A build made here asks for a
sync with every partner (`syncexchange.request`), so a rebuild travels without
waiting for an edit.

**Drawings of LaTeX blocks, found by their content.** A drawing's KEY holds
the drawing computer's TeX installation, so a computer without TeX would never
find a drawing made elsewhere by its own key. Every kept drawing is therefore
also filed by its CONTENT KEY -- the same hash without the installation: the
block, the resolved theme's preamble, the compiler's name, the shape --
in `markdown/latex/.content/<ck[:2]>/<ck>.key` (`{"key", "compiler"}`;
`latexdraw.content_key`, `by_content`, `aliases`). `latexdraw.plan` falls back
to it only when this computer CANNOT compile the block (no such compiler, or a
theme's package missing): a computer with TeX keeps its own key and its own
cache exactly as before. Drawings ride `sync.have` as `"drawings": {ck: {"key",
"compiler", "files": {svg|pdf|json|tex|log: sha}}}`, and a computer takes one
only when it lacks the drawing's compiler, has no drawing of that content, and
a document, note or exercise it holds names it (`latexdraw.content_keys` over
the held sources). A drawing that arrives is filed by its content and enters
the owners' record as a new drawing does (`latexdraw.arrived`); the next
repair of `owners.json` finds it owned, since `plan` answers its key.

**Out of date** (lane C's API, rebuilt on these records) is above, in the
rules.

Tests: `tests/test_sync_builds.py` (two installs through `tests/syncfake.py`:
a book's reader and PDF, out of date and its clearing, holding, a document's
PDF, a build from before the records, a drawing on a computer without TeX, a
partner that removed this computer), `tests/smart/two/builds.py`
(two real installs over TLS; `SYNC_BUILDS_FAKE` in tests/sync_harness.py fakes
A's book build through bookbuild's `runner` seam and makes B a computer
without TeX; A's drawing is compiled by A's real lualatex, A's XeLaTeX is a
script writing a real PDF), `tests/test_sync_jobs.py` `LaneG` (the aligner
lent, a send-only device, a runner's `True`), `tests/test_sync_jobs_stt.py`
(the graphics card's choice passed on, and the partner's fallback).
<!-- end lane G -->

## Practice packs ride the pull (a0.8.0, `lib/syncpacks.py`)

A Words practice pack (`corpus/<pair>.words.db`, docs/words.md) is assembled on a computer only, and a device
gets its computer's with the sync -- and, since a0.8.2, so may a computer that has not built its own. It is no unit, for the reasons a build is none: it is derived, has no history
to compare and nothing to ask, so it needs no version vector, tombstone or day of keeping. It is carried
**beside the change log**, as builds are:

- A computer's `sync.have` answer carries `"word_packs": {pair: {"sha", "size", "made_at", "format", "lang",
  "gloss"}}` (`syncpacks.rows()`); `sync.blob` and `sync.blobs` serve a pack by its sha
  (`syncpacks.local_file`, after a unit's file and a build's). `sync.packs` answers the rows alone, for a
  device's tap. A device lists none and serves none.
- **A device or a computer takes one**, at the end of its own full pull from a computer (`Pull.run`, after
  `syncbuilds.after_pull`: `syncpacks.after_pull`), and only for a pair it already has **from that computer**
  (`fetched_from_id` in the pack's meta), when the computer's is newer (`made_at`), of the format it reads and of
  this very pair. The bytes come by `sync.blob` in chunks into `config/sync/packs/` (resumed from the part), are
  checked by their sha and installed by `wordjobs.install` (its checks and one `os.replace`). Nothing is asked.
- **The rules for large things** apply (`syncpacks.refusal`): a language the device leaves out (`holding`), a
  metered network with the setting off (lib/metered.py), less than twice the size free. A pack held back, or one
  whose fetch failed, stays as it was and is tried at the next sync; neither is a failure of the sync.
- **On Devices**, under *Settled by sync*: one line per pack replaced, with its size (`what` `pack`), and one per
  pack held back, with the reason (`pack-held`, dropped when the pack comes; on a device with **What this device
  holds**, the place to make room). A pack fetched on a tap has no line there (nothing was settled: the pair's
  page says it came). The pull's line counts a pack it brought among what it **received**, and a session's line counts all its steps
  (a sync asked while another runs is its next step: one record, one line -- `_in_session`).
- **A copy is the same pack**: a fetched pack is offered on with its maker's `made_at` and `origin_sha` (meta
  `source_sha`), and a partner offering the pack here or a copy of it is not offered (a0.8.2).
- **Never**: a device's pack to anybody, a pack a computer built replaced by a sync, a build started by a sync (a
  computer sends the pack it has, even one it calls behind), a pair the install does not have (its Words page
  offers it, with its size and the room left, and fetches it on a tap: `syncpacks.start_get`; a pack deleted
  there is such a pair), a pack another computer made replacing the one here by itself (only on a tap).

Tests: `tests/test_sync_packs.py`, `tests/app_words_pack.mjs` (two real installs, the device in the app mode),
`tests/words_pack_computers.mjs` (two real computers).

<!-- a0.7.1, lane 1D -->
## A partner that only calls (a0.7.1, lane 1D)

A device never listens: the app's server answers on `127.0.0.1` only, and a
phone moves between networks. As a0.7.0 was built, both partners had to
listen: "both directions" was a pull and a nudge that made the partner pull
back, and a job's taker called its asker for the input, to hold the unit at
the asker's version and to bring the result home. a0.7.1 adds a way for a
partner that only calls, **with the rules unchanged**.

### "Calls only"

A third flag in `syncid.device()`, `calls_only`, carried exactly like "send
only" and "holds little": in the pairing exchange both ways, in every `hello`
and in `X-Parseh-Device` on every call and answer, kept in `peers.json`
`device`. It is its own flag, **never inferred from "send only"** (a device
that only calls could one day take jobs in its own call, and a computer could
send only). In app mode (`lib/appmode.py`, lane 1A) it is always true.

- **A computer never tries to reach such a partner.** `syncpeer.call` raises
  `Away` (a subclass of `Unreachable`) before any connection is opened, and
  leaves `reachable` and `last_seen` untouched; above it, nothing asks: the
  exchange never pulls from it nor nudges it (`_partners`, `request`,
  `sync_from`, `op_nudge`), the rules never call it (`syncrules._call`
  returns None, so what it must hear waits in the outbox), the jobs never
  offer it anything nor ask it for an input (`syncjobs._partners`), and
  removing it does not call it (`remove_telling`: `told` False, "it learns it
  at its next call", which the handshake then refuses).
- **Its silence is never "unreachable".** `partners()` gives it `reachable:
  None` and `away`: true once it has not called for `syncpeer.AWAY_AFTER` (90
  minutes; its calls refresh `last_seen`). Settings → Devices says "it called
  <when> · it only calls: it syncs when it calls this computer", or **"away:
  it last called <when>"**, and draws no "Sync now" or "make identical" for it
  (both would ask it first).
- **It gives no address.** At pairing a device that only calls sends port 0
  and no names, never opens the paired computers' door, and never makes the
  server listen beyond `127.0.0.1` for partners (`wants_network`).

### The send direction: a pull whose transport is the caller's upload

A device that only calls syncs both ways **in its own call**:
`sync_with(partner)` is its pull (as always), then `push(partner)` in place
of the nudge. The receiving computer runs **an ordinary `Pull`** whose
transport (`syncexchange._Upload`) answers `sync.have`, `sync.unit` and
`sync.blob` from what the caller sent, so every rule is the pull's own code:
`decide()`, `RULES` (the newer change and the edit over a deletion, additions and progress
combined), `Pull.take` (the version replaced kept for a day, the journal,
`synclog.adopt`), the open-editor rule (`synclock.sync_write`: a unit an
editor holds waits, listed as "editing"), `ON_TAKEN`, the builds' step, the
pending list, under **the same per-partner lock** (`_plock`). The ops:

```
sync.offer  {"rows": [{"unit","kind","hash","vv","deleted"}], "only"?}
                                   -> {"ok", "units": [uid]}   (what decide() would take or weigh here)
sync.need   {"infos": {uid: sync.unit's answer}}
                                   -> {"ok", "blobs": [{"sha", "have"}]}   (files it has nowhere; have = bytes already here)
sync.put    {"sha", "offset", "size", "chunk": sha256 of the bytes}, the bytes
                                   -> {"ok", "have", "done"}   (a piece at another offset is not written: go on from "have")
sync.puts   {"files": [{"sha", "size"}]}, the files' bytes one after another
                                   -> {"ok", "done": [sha], "failed": {sha: why}}   (a0.8.0: many small files at once;
                                      an older computer refuses it and push() sends each with sync.put)
sync.apply  {"rows", "infos", "only"?}
                                   -> {"ok", "summary": a pull's summary}   (sync_upload: the Pull run here)
rules.outbox {"upto": n}           -> {"ok", "rows": [{"n", "op", "payload"}]}
                                   (what this computer could not tell the caller; rows up to n were applied there and go)
```

- **Files by content, in pieces, resumable.** A file the computer has
  anywhere (its shelf, `incoming/`) is never sent. The others go in `CHUNK`
  pieces into `config/sync/uploads/<partner>/<sha>.part`, each piece and the
  whole checked by sha256; a send cut off is continued by the next from
  `have`. The Pull moves a finished upload into `incoming/` after checking it
  again; a complete apply sweeps the partner's uploads (a partial one is kept
  `PART_DAYS`).
- **Stateless.** Each step carries what it needs (`sync.apply` carries the rows
  and descriptions again), so a computer restarted between two steps loses
  nothing but the step.
- **The outbox.** What the computer could not tell a caller that only calls
  waits in the outbox. The device collects it before every pull
  (`BEFORE_PULL`) and right after every send (`AFTER_PUSH`) and applies each
  message with its own op, as if it had been told. Since a0.8.0 sync asks no
  questions, so the `rules.ask` / `rules.answer` / `rules.drop` rows an older
  version left there are dropped on upgrade.
- **Hooks:** `syncexchange.AFTER_PUSH` (callbacks(partner, summary)), and the
  test seam `SEND_CUT` (fn(sha, offset)).

```python
push(partner, only=None, why="") -> {"partner", "offered", "sent" [uids], "blobs" {"chunks","bytes","files"},
                                     "theirs" (the computer's pull summary), "complete", "error", "at"}
sync_upload(partner, rows, infos, only=None) -> a pull's summary      # the receiving side (op sync.apply)
calls_only(partner), calls_only_here()
```

`sync_with` on a device that only calls answers `{…the pull…, "sent": push()}`;
on a computer, `sync_from`/`sync_with` with such a partner answer at once
`{"complete": false, "calls_only": true, "error": "<name> only calls: it syncs
when it calls this computer"}`, calling nothing.

### Jobs whose asker does not listen

- **The input travels with the offer.** The asker's offer says `"pushed":
  true`; a computer that would take the job answers `{"taken": false, "need":
  [{"inner", "have"}]}` until every input file is there whole. The asker puts
  them (`jobs.put`, in `CHUNK` pieces, each piece and the whole checked by
  sha256, continued from `have` after a cut: a film of a few hundred MB is
  sent like any blob, `MAX_INPUT` 8 GiB) and offers again in the same step.
  The files land where the taker's runner looks for them
  (`config/sync/jobs/<id>/in/<inner>`), so `jobs.input` is never called.
  Files put for a job never offered again go after `KEEP_DONE`.
- **The unit at the asker's version.** A computer that lacks it answers
  `{"taken": false, "retry": true, "send": true}` instead of pulling it from
  the asker; the asker sends the unit's owner at once (`push(pid, only=owner)`)
  and offers again at its next step.
- **Followed by asking.** The asker follows with `jobs.state` as before; the
  deadline give-back stays. **The result comes home on the asker's pull**
  (`jobs.blob`, and `sync_from(taker, only=owner)`), never pushed: the taker's
  `syncexchange.request(asker)` at the end of a job does nothing for such an
  asker.

```
jobs.offer  {"job": {…, "inputs": [{inner, sha, size}], "pushed"?: true}}
                                   -> {"ok", "taken", "name"?, "why"?, "retry"?, "send"?, "need"?: [{inner, have}]}
jobs.put    {"id", "inner", "sha", "size", "offset", "chunk"}, the bytes
                                   -> {"ok", "have", "done"}
```

Test seam: `syncjobs.PUT_CUT` (fn(inner, offset)).

### The protocol

`syncid.PROTOCOL` is **2**. A Parseh speaks every protocol from
`syncid.OLDEST` (1) to its own, and with a partner the older of the two
(`syncpeer.spoken`, sent as `X-Parseh-Protocol`; the partner's record is
updated from the protocol its answers carry, so a partner updated since
pairing is spoken to in its newer one).

- **A newer computer still speaks to a0.7.0 computers** for everything that
  already worked. Pairing with one: the a0.7.0 side refuses protocol 2 before
  it looks at the code (409 with `"protocol": 1`), and the a0.7.1 side pairs
  again in protocol 1. An a0.7.0 computer typing an a0.7.1 computer's code is
  answered in its own protocol.
- **An older computer cannot serve a device that only calls**: the device is
  told, in words, "The computer at <address> runs an older Parseh (version 1
  of the sync protocol), which cannot sync with a device that only calls:
  update Parseh on <it> first, then pair them again." The code is not spent.
  A device already paired with a computer whose answers say protocol 1 still
  pulls from it, and its send says the same words.

The QR payload carries the protocol: `parseh-pair:2?…`.

Tests: `tests/test_sync_calls_only.py` (in one process, `tests/syncfake.py`,
whose transport refuses and counts every call to a partner that only calls:
the flag, both ways under every rule, a send cut and resumed, jobs with their
input sent and resumed, a unit sent first, the result pulled home),
`tests/smart/two/calls_only.py` (three real installs over TLS:
the device's address in the computer's record is a socket that counts every
connection, which stays at 0 through a document both ways, the computer's
"Sync now", a lent book build and its scheduler; "away"; the protocol with
an a0.7.0 computer, `SYNC_PROTOCOL=1`), `tests/smart/page/sync-devices.mjs` (the row of a
partner that only calls, away).
<!-- end a0.7.1, lane 1D -->

<!-- a0.7.1, lane 2D -->
## What a device holds (a0.7.1, design)

A design for the owner to read and agree before lane 4A builds it. It changes
what the exchange counts as present, so every place where that matters is
named below. Nothing here changes a computer's behaviour: a computer holds
everything whole, as in a0.7.0, unless someone chooses otherwise.

### What the person sees, and what is promised

- **What this device made, it keeps whole.** A book or a video added on the
  device, a document written there, a note written in a seam, an exercise made
  there: all its files stay on the device, recordings and films included.
  Nothing on these pages can take a byte of it away.
- **What came from a computer may come without its heavy files.** On a device
  that holds little, a book arrives with its text, pictures, reader and timings
  but not its narration; a video with its transcript and glosses but not its
  film; a note without its recordings. The book is on the shelf and readable.
  Each missing recording is listed in the reader's gear (the player's, for a
  film) with its chapter and section, its size and a **Fetch** button. It is
  fetched alone, one at a time, and several ticked are fetched one after
  another. A fetched recording stays until the person frees it again.
- **A missing heavy file is never a change.** It is not an edit, not a
  deletion, and never a reason to send anything. The computer never learns that
  the device lacks the narration, and nothing the device does without it can
  remove the narration on the computer.
- **Remove from this device.** On a book's, a video's, a deck's or a document's
  own page: the device's copy goes, and the thing stays on the computers. The
  shelf shows it as "on <partner>" with **Fetch**. Nobody is asked anything and
  no computer hears of it. This is offered only when a partner is known to hold
  exactly this version. Otherwise the page says so ("this is the only copy:
  removing it here would delete it") and offers the ordinary deletion, which is
  asked on every computer as every deletion is.
- **Getting it back** is *Fetch* on its "on <partner>" card. It comes as it
  came the first time: without its heavy files if the device holds little.

### The heavy files, per kind

A file is heavy when its unit is a book, a video, a note or a studio document
and its name ends in one of `offline.SOUNDS + offline.FILMS` (`.mp3 .m4a .ogg
.opus .wav .flac .mp4 .webm .mkv .mov`). This is the split of
`lib/offline.py`, whose `media` lists are exactly those files, said as one
predicate over the inner name. It is therefore the same on every install and
needs no file to be read:

| kind | heavy | stays whole |
|---|---|---|
| `book` | the narrations: `audio/*` and any narration `book.json` names at the top (`offline._narrations`), that is, every sound or film file in the source | the `.tex`, `book.json`, `timings.json`, `original/`, `source/`, `annot/`, pictures |
| `video` | the film `media.<ext>`, `media-orig.<ext>`, and any recording beside them | `video.json`, `annotations.json`, `transcript.txt`, `wordtimes.json`, pictures |
| `note` | `audio/*` (the notes' recordings, offline.py's decision 6) | `source.md`, `meta.json`, `images/` |
| `doc` | `audio/*` | `source.md`, `meta.json`, `images/` |
| `deck`, `item`, `deckfile`, everything else | nothing | all |

**A deck's recordings are not heavy.** `offline.py` treats them as media; sync
does not. An exercise's recording is part of answering it, a study session goes
from exercise to exercise with no network, and the recordings are seconds long.
Pictures are never heavy anywhere. Builds (a reader, a PDF) are never heavy:
they are not files of the source unit, and they travel as lane G says.

`syncheavy.heavy(uid, inner) -> bool` is the predicate (a new module,
`lib/syncheavy.py`, standard library only).

### Made here

`synclog.made_here(uid) -> bool` is true when the **first change of the
unit's current life** was made by this install. The change log already holds
it: take the earliest row of `changes` for the unit after its last deletion
(the last change whose `hash` is NULL). The unit was made here when that row's
`op` is `put` or `add` and its `install` is this install's id. A unit that
first came from a partner starts with `adopt`, whose `install` is the partner
(`synclog.adopt`, `by`). No new store is needed, so there is nothing to keep in
step.

Why not the version vector: it has no order. `{A: 3, D: 1}` does not say who
began, and a unit made on two installs from one zip holds `{A: 1}` and
`{D: 1}`, merged. Why not a mark written when a page creates something: there
are dozens of writers (the inventory above), and a mark that one of them forgot
would let the device drop the only copy. The change log sees every unit,
whoever wrote it.

- Added on the device from a bundle or a shelf zip (3B): its first change is
  this install's `put`, so it was made here and is kept whole. That is right:
  it was added whole, and the device may hold the only copy.
- Made here, then edited on a computer: it is still made here, because the
  origin does not move. The computer's version is taken **whole**, its heavy
  files included.
- Made on a computer, then edited here: not made here. It may stay without its
  heavy files, and the edit travels as any edit does (below).
- A note written in the seam of a book that came from a computer is made here,
  since it is its own unit. Its recordings stay; the book's narration may not.
- Removed and fetched again, or deleted and made again: a new life, judged
  again by its first change.

"Kept whole" governs what the exchange and the free and remove buttons may do.
It never invents files. A unit made here and restored from a backup made
without its recordings (below) lists them with *Fetch*, like any other.

### A unit held without its heavy files

**The policy.** `holding.json` gains `"light"`:

```json
{"leave_out": {"languages": [], "units": []},
 "light": {"kinds": {"book": true, "video": true, "doc": true}, "units": {"<owner id>": false}}}
```

`kinds` defaults to all true when `syncid.device()["holds_little"]` is true,
and to all false otherwise (a computer). `units` overrides it per owner: a book
and its notes, or a video and its notes. `syncheavy.light(uid) -> bool` is
`not synclog.made_here(uid)` and the policy for `owner_of(uid)`.
`set_holding(..., light=…)` writes it. 3A's *What this device holds* shows the
kinds; a unit's own page has "keep its recordings on this device" (`units`).

**The record.** Each unit held without some of its heavy files has
`<unit folder>/.held-without.json`:

```json
{"format": 1, "files": {"audio/ch1.mp3": {"sha": "…", "size": 41234567}}}
```

It is a **hidden name in the unit's own folder**, deliberately:

- `syncunits._skip` already leaves every name beginning with a dot out of a
  unit's files (`lib/syncunits.py` 157, `_files_under` 173), and the exchange
  refuses to write one (`_safe_inner`). The record never travels and is never
  part of a hash, so it is this device's by construction.
- It lives and dies with the folder: *Remove* deletes it with the unit.
- `syncunits.snapshot` can read it with no database and no import of the
  exchange (synclog imports syncunits, and the exchange imports synclog). No
  seam is left for a harness or a script to forget to install.

**The unit's hash is over the description, not over the files present.**
`syncunits.snapshot(u)` (`lib/syncunits.py` 571) becomes:

1. `files_of(u)`, hashed as now: the files **present**.
2. If none is present: `None` (the unit is not here). A record alone never
   keeps a unit alive.
3. For each entry of `absent_of(u)` whose inner name is **not** present:
   `shas[inner] = entry["sha"]`. `syncunits.absent_of` reads the record and
   gives `{}` for a unit with none. A present file always wins over an entry.
4. The hash over the sorted `inner\0sha` lines, as now. `"files"` includes the
   absent ones.

So a unit without its narration has **exactly the hash it has on the
computer**. Its log row lists every file (`files`), and `describe()`
(`lib/syncexchange.py` 386) describes it whole, because it answers from the
row. This was checked against the code as it is, with a scratch run of
`synclog.scan` on a temporary tree. Today, a video whose `media.mp4`
disappears is recorded as a `put` with this install's counter moved on
(`{D:1}` → `{D:2}`), which a partner would take, deleting its own film. Its
folder removed is a `delete`, a tombstone asked about everywhere. A hidden file
in the folder is not among the row's files.

**Where the invariant must hold, place by place.**

| place | what must be true |
|---|---|
| `syncunits.snapshot` | as above: present ∪ absent, present wins; `None` only when nothing is present |
| `synclog._record` (212) and `scan` (324, the loop at 346 over rows not walked) | they follow from the snapshot: a recorded missing heavy file gives the same hash, so no `put`; a unit whose folder *Remove* deleted has no row any more (below), so no `delete` |
| `synclog.flush` / `_known_under` | the same snapshot; a touch at an absent file's path finds the same hash |
| `decide()` (955) | unchanged: it compares hashes and vectors, which are the full unit's |
| `describe()` (386), `sync.unit` | unchanged, since it answers from the row; it **adds** `"sizes": {inner: bytes}` for the heavy files (optional; an older partner ignores it, and a missing one reads "size not known") |
| `local_file()` (440), `op_blob` | unchanged: `local_file` already checks `os.path.isfile` and the file's hash, so an absent file is never served, and `sync.blob` for it answers "no such file" |
| `op_have`, `op_offer` (512), `push` (1226) | unchanged rows: a unit held without its film is offered with the hash the computer has, `decide()` there says `None`, and nothing is sent |
| `push` → `sync.need` | when the computer asks for a file that is absent here, the unit is left out of `sync.apply`'s `infos`, and the summary says why in words ("<computer> does not have its film, and this device does not either: fetch it here first"). Today `_send_blob` (1277) returns silently when `local_file(sha)` is None, and the unit then fails on the computer with "that file was not sent in this call" at every sync |
| `Pull.take` (806), `_write_files` (1026), `_apply` (1043) | the light take (next) |
| `syncbuilds.after_pull` | unchanged: a build's `source` is the unit hash, which is the full unit's, so the computer's reader matches and is taken |

**Taking a partner's version without its heavy files** (`Pull.take` when
`syncheavy.light(uid)`). Of the partner's files (`_all_files(info)`):

- heavy files **present here** (with any sha) are wanted. The person fetched
  them, so a newer version of a fetched recording is fetched in the same take;
- heavy files that are absent here or in the record are **not staged**. They
  become the new record's entries, `{sha: info's sha, size: info's "sizes" or
  null}`;
- everything else is taken as now.

`_write_files(u, want, …)` gets `want` without the absent files. It therefore
removes any older present copy of an inner name that is now absent, which is
right, since that copy is an older version. `_apply` writes the record
(temporary file and `os.replace`) **after** the files and **before** its hash
check, so the check (`snap["hash"] != info["hash"]`) sees the full description
and passes. The journal (`applying.json`) carries `"absent"`, and `recover()`
writes the record again, so a crash leaves the unit either as it was or as the
partner's, as now. A unit made here, or held whole, is taken as in a0.7.0.

**Fetching one heavy file.** `syncheavy.fetch_file(uid, inner, partner=None)`
queues it. One fetch runs at a time per device; the others wait in order.

1. The partners to ask: first those whose last sync agreed with this version
   (the `agreed` table, under *Remove*), then the others.
2. The bytes come through the **existing `sync.blob`** (by sha, offset and
   length). The device makes the call, so it works for a device that only
   calls, and no new op is needed. They come in `CHUNK` pieces, each checked,
   into `config/sync/heavy/<sha>.part`, and then the whole file is checked. A
   cut fetch continues from the part's size. The fetch uses its own folder,
   not `incoming/`, and does **not take the partner's sync lock**: a film of
   300 MB must not stop syncing for minutes, and `_sweep_incoming` after a
   complete pull must not sweep it. Parts not continued for `PART_DAYS` go.
3. Placing it, inside `synclock.sync_write(uid)`: the record is read again. If
   it still lists `inner` with that sha, the file is placed at its inner path
   (temporary file, `os.replace`), the entry is removed, and the snapshot's
   hash is checked against the log row's. The hash cannot have moved; a
   mismatch puts things back and says so. Nothing is written to `synclog`.
4. If the unit changed meanwhile (the record now names another sha for
   `inner`), the fetched file is dropped and the same inner is fetched again in
   its new version, since the person asked for that recording. If the inner
   name is gone from the new version, the fetch ends with "this recording is
   no longer part of the book".
5. If an editor holds the unit (`synclock.Busy`), the file waits, whole, in
   `heavy/` and is placed when the editor closes (`synclock.on_close`).
6. If no partner has it (every `sync.blob` answers "no such file", or none is
   reachable), the page says "on <partner>, who is away" or "<partner> no
   longer has this recording: sync, then fetch again".

`syncheavy.fetching()` gives `[{"unit", "inner", "have", "size", "partner",
"state", "error"}]` for the page and for the app's notification.
`syncheavy.listing(uid)` gives each heavy file as `{"inner", "sha", "size",
"here", "state", "where"}`, where `where` is the chapter and section that
`offline.py` already writes for a narration.

**Freeing one.** `syncheavy.drop_file(uid, inner)` is refused when
`made_here(uid)`, or when no partner's agreed version holds that sha. Inside
`sync_write(uid)`, the entry is written to the record **first** and the file
unlinked after. No change is recorded (the hash is the same), and nothing is
kept for a day (the partner has it).

**The device edits a unit whose heavy file is missing** (a chunk's gloss, a
chapter name, a note's text). The small file changes and the absent entries do
not, so the new hash is the full unit with that one change. It is recorded as
this install's `put` and sent like any change. The computer's `sync.need` asks
only for files it has nowhere (`op_need`). It has the narration, so only the
changed file travels.

- An edit that **removes** a heavy file (deleting a note's recording on the
  device): every Parseh writer that deletes a heavy file also drops its entry
  (`syncheavy.forget(path)`). Otherwise the hash would keep naming the file and
  the deletion would never travel. Today's writers are `markdown/app/store.py`
  `delete_audio` (2019; documents and notes), the book's narration routes in
  `serve.py`, and the video's film replacement (`filmdoor.receive`,
  `filmkind`). 4A lists them again by grepping for `unlink` and `remove` under
  those units.
- An edit that **replaces** a heavy file (a linked bundle's recording attached,
  3B): the new file is present, so it wins over the entry, and the entry is
  dropped at the next `syncheavy` write of that unit.
- A file deleted **by hand**, outside Parseh, with no entry: a real change, as
  today. Only Parseh's own freeing writes an entry.

**The unit changes on the partner while a heavy file is missing here.** The
pull takes it as above: the small files are replaced and the record's entries
are set to the new version's shas. A narration the partner recorded again
becomes the new sha in the record. Nothing is fetched unless the person had
fetched the old one. If it changed on both sides, the newer change wins as
for any unit; its diff file covers the small files, which are what differ.

### Remove from this device

`syncexchange.remove_here(owner)` answers `{"ok", "partners"}` or `{"ok":
False, "why", "would_delete": bool}`. `can_remove(owner)` makes the same check
for the page and does nothing.

**When it is allowed.** Every live unit of the owner here must be held by **one
paired partner at this very hash**. The owner's units are the `synclog.rows()`
whose `owner_of` is `owner`: a book and its notes, or a deck with its
exercises, its progress and its files. That is known from a new table in
`exchange.sqlite`, `agreed(unit, partner, hash, at)`, written:

- by `Pull.run`, on every full pull, for each of the partner's rows. Equal live
  hashes (`decide` → `None` or `adopt`) upsert the row; a taken unit records
  its new hash; the partner's tombstone or a different hash deletes the row;
- by `push`, from the computer's summary (`theirs["taken"]`, `["adopted"]`),
  with the hashes sent;
- emptied for a partner that is forgotten.

The `elsewhere` table cannot tell this, because it lists only what this device
leaves out.

**When the partner is away**, the record of the last sync is enough, provided
the units have not changed here since (their hash is the one agreed). The page
says "on <partner>, as of its sync <when>". When the partner is reachable,
*Remove* first runs `sync_with(partner)` and checks after it.

**It is refused**, in words, when:

- a unit has a change here the partner does not have yet ("sync first"; the
  button syncs and checks again);
- no partner holds a unit at all ("this is the only copy: removing it here
  would delete it"), with *Delete on every device* beside it;
- sync has not finished with one of its units ("pending": a case held for
  the next sync);
- an editor holds one (`synclock.Busy`).

**What it does**, under every unit's `synclock.sync_write` (taken in id order):

1. The owner is put in `leave_out.units` and taken out of the `fetched` table.
   (`fetch()` puts it there, and `holder()` (309) lets `fetched` win over
   `leave_out`.)
2. Its folder is removed (for a deck, its files), with its builds and its
   record.
3. Its log rows are dropped by **`synclog.drop(uid)`**, which is new and
   written for this alone: it deletes a live row with no tombstone and no
   change. `forget()` (425) drops only tombstones.
4. `elsewhere` rows are written at once for the partners that agreed, with
   their hashes, so the card says "on <partner>" before the next sync.
5. Nothing is kept for a day (the partner holds it, and *Fetch* is the way
   back). No call is made and no question asked.

The rows are gone before the lock is released, so no `scan` meets a row without
its unit, and none writes a tombstone. (`_record(…, None, …)` at `synclog.py`
347 is reached only for the rows the scan walks.)

**What a computer sees: nothing.** The device's `sync.offer` lists its log rows
(`push`), and the removed units have none, so `op_offer` never weighs them.
`sync.have` is never asked of a device. There is no tombstone, no question and
no call.

**The partner deletes it later.** On the computer that deletion is asked
there, as always. On the device, the next full pull meets the tombstone of a
unit the device does not hold (`if not holds(uid)` at 868 does not list a
tombstone), and the `elsewhere` rows for that partner are rewritten (894), so
the "on <partner>" card goes. Nothing is asked on the device, which had nothing
to keep. Its `leave_out` entry stays: a book made again later under the same
name is shown "on <partner>", which is true.

**Fetching it again.** `fetch(uid, partner)` takes the owner out of
`leave_out.units` and puts it in `fetched` (as now, for something left out by
language), then runs `sync_from(partner, only=owner)`. The units arrive as from
any pull: `decide(None, theirs)` gives `take`, recorded by `adopt` with the
partner's vector, and on a light device without their heavy files.

### With the rest of sync

- **1D's push.** A unit held without its heavy files is offered with the full
  unit's hash and costs the computer nothing. One edited here sends only its
  changed files. A removed unit is not offered at all. The only new case is a
  file that the computer lacks and the device lacks too (a film the computer's
  partner had from a third Parseh). That unit waits, said in words, instead of
  failing at every sync.
- **Jobs.** A job whose input is a heavy file absent here (a film's transcript
  on a video held without its film) names the input by the sha and size in the
  record. Before answering `need`, the taker takes any input it already has by
  content (`syncexchange.local_file(sha)`, copied into `jobs/<id>/in/`), so a
  computer that holds the film transcribes it without a byte uploaded. Only
  when the taker lacks it too does the asker say, in words, "fetch the film
  first". Today `syncjobs._inputs_needed` (848) asks for every input not yet
  put, and `_put_inputs` (916) refuses one whose file is not here. The device
  may ask only a partner that holds the unit (`agreed`), so the job's
  `unit_hash` is that partner's.
- **Backups.** A backup made on a device holds what the device holds. The shelf
  zips (`lib/shelf.py` `pack`, which packs each book `full`) pack a book held
  without its narration as a `linked` bundle (`bundle.MODES`: everything except
  the recording), and a video without its film. Each manifest gains
  `"held_without": {uid: {inner: {sha, size}}}`. Restoring writes the record
  back for every listed file that is not in the bundle, so the restored unit
  has the full unit's hash and agrees with the computer at the next sync,
  without a question. The page says before saving: "not in this backup: 12
  recordings, 1.4 GB, on <partner>". `wholebackup._walk` (102) skips hidden
  names, so the record travels in the manifest, never as a file.
  *As built (a0.7.1, fix A):* jobs: `syncjobs.input_of`, `_take_by_content`; backups: `bundle.held_without`,
  the bundle's and the shelf's `"held_without"`, `bundle.install` writing the record back; tests 18 and 19 in
  `tests/test_sync_holding.py`. A partner removed (`syncpeer.remove`, `new_identity`) takes its `agreed`,
  `elsewhere`, `elsewhere_info`, `runs` and `uploads/<partner>/` with it (`syncexchange.forget_partner`).
- **Make identical** (from the device). The partner's versions are taken by the
  light take, so units stay without their heavy files, and recordings already
  fetched are fetched in their new versions. Removed units stay removed: they
  are left out, and `identical_summary` counts only units held here. A unit
  held light against the same version is "same", never "lost".
- **The one-day store.** `synckeep.keep` (61) copies the files present and
  records `"absent"` (the record as it was) in `entry.json`. `put_back` (168)
  writes the record back as it was, minus the names it puts back, so the
  version put back has its own hash. A kept version never holds heavy files the
  device did not have, so keeping a light unit costs only its small files.
  *Remove* and freeing keep nothing, since the partner holds it.

### The tests 4A writes

`tests/test_sync_holding.py`, through `tests/syncfake.py` (a computer and a
device that only calls), plus one end-to-end case against 1B's partner install:

1. `test_missing_heavy_file_never_changes_hash`: freeing a narration leaves the unit's hash, row and vector unchanged across `flush` and `scan`.
2. `test_light_take_matches_partner_hash`: a book taken without its narration has the computer's hash, is `adopt`ed, and has no `put`.
3. `test_partner_keeps_film_when_device_lacks_it`: after many syncs both ways the computer's film is still there and its log has no change from the device.
4. `test_computer_never_hears_of_removal_as_deletion`: after *Remove*, a push and a pull, the computer has no tombstone, no question and no `put`, and no call to the device was counted.
5. `test_remove_refused_when_only_copy`: no partner agreed → `would_delete`, nothing removed, and the ordinary deletion is still asked.
6. `test_remove_refused_with_unsent_change`: an edit not yet pushed → refused; after a sync → allowed.
7. `test_remove_with_partner_away`: the last sync's `agreed` is enough, and the card says "as of".
8. `test_removed_then_partner_deletes`: the card goes at the next pull, and nothing is asked on the device.
9. `test_fetch_again_after_remove`: *Fetch* brings it back light, with `leave_out` and `fetched` right and equal hashes.
10. `test_made_here_kept_whole`: a unit added on the device is taken whole after a computer edits it, including a changed recording; freeing is refused.
11. `test_note_made_here_in_light_book`: the note's recording stays, and the book's narration does not.
12. `test_fetch_one_file_resumes`: a fetch cut at half continues from the part; the file is placed and no change is recorded.
13. `test_fetch_after_partner_changed_it`: a new sha in the record queues the same inner again; an inner that is gone ends in words.
14. `test_fetch_waits_for_editor`: the file is placed when the editor closes.
15. `test_edit_light_unit_sends_only_small_files`: a gloss edited on a video without its film travels, and `sync.put` carries no byte of the film.
16. `test_delete_absent_recording_travels`: a note's absent recording deleted on the device is deleted on the computer.
17. `test_push_withholds_unit_with_missing_blob`: the computer lacks a file the device also lacks; that unit waits, said in words, and the others go.
18. `test_job_input_taken_by_content`: a transcription of a film absent here uploads no byte of the film.
19. `test_backup_of_light_device_restores_same_hash`: a shelf backup restored on a fresh tree has its record rebuilt; the next sync adopts and asks nothing.
20. `test_put_back_light_unit`: the one-day store puts a light version back with its own hash.
21. `test_crash_mid_light_take`: with `applying.json` left behind, `recover()` writes the files and the record again, and the hash is equal.
22. `test_computer_unchanged`: with `holds_little` false nothing is held light, and the a0.7.0 exchange suites stay green.

Where today's code is wrong (1–4, 15, 16 and 19: today the missing film is a
`put` that deletes the film on the computer), each test is first shown failing
on it.

### Decided with the owner (2026-11-25)

All six were put to the owner with the recommendation below; he took every
recommendation. 4A builds them as written.

1. **Are a deck's recordings and a document's recordings heavy?** Decided:
   a deck's never (exercises are studied offline one after another, and the
   recordings are seconds long); a document's and a note's yes, as in
   `offline.py`.
2. **On a device, do books, videos and documents arrive without their heavy
   files by default?** Decided: yes for all three kinds, since films and
   narrations are what fill a phone, with "keep its recordings on this device"
   per book or video and the kinds switchable in Settings.
3. **May something made on the device be removed once a computer holds it?**
   "Kept whole, always", read strictly, forbids it. Decided: yes, *Remove*
   is allowed when a partner holds that exact version; only freeing its heavy
   files stays forbidden.
4. **Remove while the computer is away: trust its last sync?** Decided:
   yes, saying "as of its sync <when>", with a sync first whenever the computer
   is reachable.
5. **A backup made on a device that lacks recordings.** Decided: say what
   is missing and its size, and save without it. No "fetch everything first",
   since a phone may not have the room.
6. **A recording the person fetched, then changed on the computer: fetched
   again in its new version in the same sync, whatever the network?**
   Decided: yes when the background-sync choice allows the network in use,
   otherwise at the next sync on Wi-Fi.
7. **A video's film or sound that is on the partner: copy it in, or play it
   from there?** Added by the owner the same day: **both**. Beside *Fetch*,
   a video whose film (or sound, for a video that is only sound) is on the
   partner offers **Watch from <partner>**: it plays streamed, nothing of the
   film is written to the device, and the device keeps holding it without.
   * The page plays an address of the device's own server, which passes each
     range request on to the partner over the pairing's channel (the device
     calls, as for every sync op; the launch key and the pairing's secret are
     never in the page). Seeking works because the ranges are passed through.
   * Only while the partner can be reached. Away, the player says *Desk
     computer cannot be reached* and offers *Fetch* for later.
   * The light parts (transcript, glosses, chunks) still come in first, as for
     Fetch's light choice: they are small, and the player needs them to show
     the lines.
   * A video linked to YouTube is unchanged: it plays from YouTube.
   * Only the device streams from the computer; a computer never calls a
     device (1D), so the other way does not exist.
   * **Books' narrations are not streamed.** They stay as decided in 2 above:
     a book may hold none, some or all of its recordings, chosen per recording,
     and a recording is fetched before it is heard.
<!-- end a0.7.1, lane 2D -->

<!-- a0.8.1, lane B: workstream 2 -->
## Choosing what a device holds (a0.8.1)

Settled with the owner on 2026-12-07 (he accepted the eighteen recommendations of lane B's design as they stood).
It builds on "What a device holds" (a0.7.1) above. Two computers that hold everything sync exactly as in a0.8.0;
a device set to *Everything* behaves as before, with the words of the states below.

What a0.8.1 found when it was driven (lane B, 2.1): the first sync took everything without a word about how
much; the only bulk choice, *+ Leave a language there…*, asked for a folder name (its own example `ja` did
nothing) and **froze** the things of that language already here (the computer's later edits never reached them);
*Remove from this device* sat beside *Delete…*; every page said the states in its own words.

### The decisions

1. **Asked at pairing, with this library's figures.** A device's first pairing (it `holds_little`, never chose,
   has no other partner, and the partner is a computer) puts it in the mode `"ask"`: its first sync takes the
   small things and **nothing of the library**, and fills `elsewhere` with every thing's sizes. The pairing sheet
   then asks *What comes onto this device?*: *Desk computer holds 41 things: 98 MB, and 352 MB more of recordings
   and films*, the room free, and two answers, **What I choose** and **Everything**. While it is unanswered,
   Settings → What this device holds shows the same question as a card.
2. **What I choose** is the pre-selected answer on a device (the sheet's filled button); nothing is taken
   before an answer.
3. **Any install may choose**; only a device is asked at pairing. A computer pairing with a computer is never
   asked and holds everything.
4. **An install already paired keeps what it has**: a format-1 `holding.json` reads as *Everything* with its old
   language and unit exceptions.
5. **Changing the choice takes nothing away.** *Everything* → *What I choose*: every thing here is marked as
   chosen by itself. *What I choose* → *Everything*: the rest comes at the next sync.
6. **Standing rules by language × kind** (*Persian · Books*, *Every language · Decks*): what falls under a rule
   comes at the next sync, and so does what the computer gains later.
7. **Unticking a rule freezes and removes nothing.** A thing here stays and is kept up to date until it is left
   on the computer (`holds = present or chosen`, below). This is the fix of the frozen language.
8. **Decks are chosen like the rest**; choosing *What I choose* for the first time ticks *Every language · Decks*.
   **Decided with the owner (2026-12-11)**: the grid heads that column *Exercise decks*, the kind's one name on
   the app's pages (docs/app-ui.md, *Finding what is on <computer>*).
9. **New things outside every rule are said, not sent**: *1 new on Desk computer* above the shelf, the card
   marked *New*; a tap scrolls to it; the mark goes once the shelf has been seen. No notification.
   **Decided with the owner (2026-12-11)**: what the computer held at the pairing is not new, mended in a0.8.3.
   A device's first pull from a computer (`_first`: never synced with it, or its first sync not yet complete)
   records what it hears of as heard at time 0, before any *seen*, so the first look shows nothing new even when
   the pairing's answer (which sets *seen*) came before that first sync. Things added on the computer later are
   heard at the sync that brings them, and are new.
10. **One set of states, the same words on every page and kind**: **On this device** · **On this device, without
    its recordings** (a video: *without its film*) · **On Desk computer**. *Made on this device* is a mark, never a
    state a choice can change.
11. **Leave on <computer>** takes a thing off (nothing is deleted anywhere) and **Take** brings it; *Remove from
    this device* is retired on a device, and *Fetch* with it.
12. **One control, *Where it is…***, from the shelves' select bar, the ⚙ of a thing's page, a deck's ⋯, the
    sheet of a book without its reader and every row of Settings' list: one sheet that says the state, that it is
    also on the computer (as of its sync), and holds *Leave on <computer>* (or says in words why it stays: *Only on
    this device*, *not yet on <computer>* with *Sync now, then leave it there*). A card *On <computer>* has *Take*
    (and *Take with everything*).
13. **The delete box on a device has no *Remove from this device only***: it asks *Delete on every device* or
    Cancel, under the line *To make room without deleting, use Where it is → Leave on <computer>*. The select bar
    never has the holding pair beside *Delete…*: it has *Where it is…* and *Delete…*. A computer's delete box is
    a0.8.0's.
14. **The small things sync whatever is chosen** (reading places, Review later, clips, settings, Words progress,
    a pair's settings and blocked sentences), and **a deck's progress goes with its deck**: it is the deck's
    (`owner_of`), so it does not reach a device that does not hold the deck, comes when the deck is taken, and a
    device's study travels back as before.
15. **Words pairs stay as they are** (updated by the sync alone, a new pair taken on a tap) and join the one list:
    *Words pairs · n · size*, each pair *On this device* with its pack's size (and why it is behind, which the next
    sync mends), or *On Desk computer* with its size and *Take* (the Words page's door `pack-get`). No rule takes or
    keeps a pair (`appholds.words()`).
16. **Also on <device> from the computer**: Settings → Devices, on a device's row, *Also on <device>…* lists what
    the computer holds, ticked and greyed for what the device has; the ticked ones are taken at the device's next
    call (a computer never calls a device). The row says *holds 12 of 41 · 230 MB*, from the device's last offer.
17. **"Kept on this phone" keeps its name** (it exists only in a browser) and its page says: *This keeps pages of
    the computer's Parseh in this browser for when it is away. The Parseh app holds a library of its own instead.*
18. **One list**, Settings → What this device holds: each kind with its count and size, opened to its things,
    each with its state, its size and *Where it is…*; *Together 230 MB · 3.1 GB free on this device*; *On Desk
    computer only*, each with its sizes and *Take*. The *Leave a language there…* field is gone. Under it, *What
    comes from Desk computer*: *Everything* | *What I choose* (with the language × kind grid), and a0.7.1's three
    switches for coming without recordings or films.

### The model: `holding.json`, format 2

```json
{"format": 2, "mode": "chosen",
 "rules": [{"lang": "persian", "kind": "book"}, {"lang": "*", "kind": "deck"}],
 "units": {"book:italian/it-two": "take", "book:persian/fa-two": "leave"},
 "languages": [], "light": {"kinds": {"book": true, "video": true, "doc": true}, "units": {}},
 "seen": 1796618746.9, "offered": true, "set": true}
```

- `mode`: `"all"` (a computer, an install that never chose), `"chosen"`, or `"ask"` (a device just paired,
  the question unanswered: as `"chosen"` with no rule).
- `rules`: a language folder or `"*"` × `book`, `video`, `doc` or `deck`. A note follows its book or video, an
  exercise, its progress and its files their deck (`owner_of`).
- `units[owner]`: `"take"` (Take, a wish of the computer, or every thing here when *What I choose* was chosen) or
  `"leave"` (Leave on <computer>). `"leave"` always wins.
- `languages`: format 1's languages left out, kept only in `"all"`; `light` as in a0.7.1; `seen` is when the shelf
  last showed what is new; `set` that the person chose (a device is asked at pairing only while it is false).
- Format 1 (`leave_out.languages`, `leave_out.units`, the `fetched` table) is read as `"all"` with those
  languages and units as `"leave"`, and written as format 2 at the first change. `holding()` still returns a
  derived `leave_out` for the callers of a0.8.0.

`chosen(uid)` is the one predicate of the choice: a unit that is not a book's, video's, document's or deck's is
chosen; then `"leave"` → no, `"take"` or the `fetched` table → yes; `"all"` → yes unless its language is left out;
otherwise any rule matching its language and kind. And **`holds(uid) = present(owner) or chosen(uid)`**, where
present is "this install has a live row of the owner": a thing here is kept up to date whatever the rules say,
and only Leave on <computer> takes one off. With `"all"`, no language, no unit and no fetch, `holder()` is the
constant yes of a0.8.0.

### Where "only what is chosen counts as present" matters

A thing not held is never an edit, a deletion or a reason to send anything, and the computer's copy cannot be
touched by it, as a missing heavy file in a0.7.1.

| place | what is true |
|---|---|
| `holder()` / `holds()` | present or chosen, over one reading of `holding.json` per run |
| `Pull.run`, the partner's rows | a row not held: no take, no adopt, no case; it goes to `elsewhere` with both sizes, and `first_seen` gets its first sight, 0 in the first pull from that partner (*N new* is `first_seen > seen`; what was there at the pairing is never new) |
| `Pull.run`, the first sync's counts | count only what is held; the progress line says *what this device holds and what you chose* when the mode is not `"all"` |
| `Pull.run`, a pull from a computer | the answer's `wishes` become `units[owner] = "take"` before the rows are read |
| `comeback()` | takes `holds`: a deletion meeting an edit of a thing not here brings nothing |
| `decide()` | never reached for a thing not held |
| `push` / `sync.offer` / `op_offer` | the device offers its own rows only (a thing left there has none: `remove_here` drops them); the offer carries `holding` = `holding_summary()`, which the computer keeps in `device_holds` and which ends the wishes it lists |
| `sync.have` (op_have) | to a device, the computer adds `wishes`; an older device ignores it |
| `remove_here` (Leave on <computer>) | writes `units[owner] = "leave"`; the rest as in a0.7.1 (rows dropped, folder removed, `elsewhere` written, no tombstone) |
| `fetch` (Take) | writes `units[owner] = "take"` and the light choice, then a sync with only that owner |
| a rule ticked or the mode changed | a sync is requested; nothing is fetched by the page itself; nothing is taken away |
| `_carry_moves` | a move of a thing not here is not carried; its `elsewhere` row follows at the next pull |
| `syncbuilds.after_pull` | skips what is not held |
| `syncpacks.refusal` | reads the derived `leave_out` languages, empty unless the mode is `"all"` |
| `syncheavy` | a thing taken comes light or whole by `light` |
| `can_remove` | a thing made here and held nowhere else is refused in words (*Only on this device*) |
| a deletion on the computer of a thing not here | its tombstone meets no row: the `elsewhere` row goes at the next pull, nothing asked |
| `ask_at_pairing` (in `_paired`) | the one place the mode `"ask"` is set |

### Pages and doors

- `lib/syncexchange.py`: format 2 (`holding`, `set_holding`, `chosen`, `holds`, `present_owners`,
  `holding_summary`, `new_on_partners`, `mark_seen`, `wish`, `wishes`, `device_holds`, `ask_at_pairing`), the
  tables `first_seen`, `wishes`, `device_holds` in `exchange.sqlite`.
- `lib/appholds.py` (app mode only): `state_words` (decision 10), the doors `GET choices | offer | new` and
  `POST mode | rules | forget | seen | offered` under `/m/holds/api/`.
- `lib/appholds.js`: the shelf cards (*On <computer>*, *Take*, *New*, *N new on <computer>*), *Where it is…*,
  the ⚙'s state row, the pairing question (`AppHolds.pairQuestion`, called by `lib/appsettings.js` after a
  pairing), the one list and *What comes from <computer>*.
- `lib/syncpage.js` `askDelete` and `lib/devicespage.py` `delete_choice` (`device: true`): decision 13.
- `lib/devicespage.py` (a computer's Settings → Devices): *holds n of m · size*, *Also on <device>…* (doors
  `wish-list`, `wish`).
- `lib/mobile.py`: the *Kept* page's line (decision 17).

### Tests

`tests/test_sync_choosing.py` (through `tests/syncfake.py`): a device in `"chosen"` holds nothing and lists every
thing with its sizes; asked at pairing, then *Everything*; one book taken light, a deck's progress going with its
deck and back; *Persian · Books* takes what is there and what comes later, an Italian one is *new*; a thing left
under a rule stays unchanged on both sides after two syncs both ways; unticking or a language left out freezes
nothing; a thing made on the device is refused with its reason; format 1 reads as before; a wish arrives once and
`device_holds` is kept; the summary's bytes are the files'. `tests/test_sync_choosing_words.py` (the fixture of
`tests/test_sync_packs.py`): a pair offered is in the list *On A* with its size, taken it is *On this device* and
counted in the total, and the computer's newer pack changes its size by the sync alone. `tests/app_choosing.mjs` (the app mode, two real
installs, a phone's width): the question with the figures, thirty things and nothing taken, Take and read with
the computer stopped (SIGSTOP), *Persian · Books* and a later one, *1 new*, the list adding up, *Where it is…*
beside *Delete…* and never the pair, the delete box. The harness (`tests/lib/applaunch.mjs` `dev.pair`) answers
*Everything* for the suites written before, so they run unchanged.
<!-- end a0.8.1, lane B -->
