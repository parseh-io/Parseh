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
| **choice** | most units | Changed on one side: the change goes everywhere, with no question. Changed on both sides since they last agreed: sync stops for that unit and asks which version to keep, this computer's or the partner's. Nothing is merged. What the choice throws away is given back as a diff file. |
| **progress** | an exercise's schedule | Never asked. Exercises studied on different computers simply combine. When the same exercise was studied on both, the state with the newest latest answer wins, judged by the answers' own times. |
| **latest** | a reading place | Never asked. The place set last wins. The reader already asks whether to jump to another device's place. |
| **additions** | an entry of a list | Each side gets the other's: a clip, a Review-later flag, an Anki card, the notes the Anki store has seen. |
| **immutable** | media nobody edits | Named by the hash of its content and copied whole. It cannot conflict. |
| **build** | a book's reader and PDF, a document's or a note's PDF, the drawings of LaTeX blocks | Never asked. Each build records the source it was made from, and travels with that source: a partner's build is taken when it was made from the source this computer has now and this computer's own is missing or was made from another. |

The same three rules apply to every unit, whatever its rule above:

- **Deletions are always asked.** A deletion leaves a tombstone in the change log,
  and the tombstone stays until the question is answered and every partner has it.
- **Every version sync replaces or deletes is kept for one day.** This covers an
  incoming change, a choice, an answered deletion and "make identical".
- **A unit open in an editor is never written by sync,** and a unit that sync is
  writing cannot be opened in an editor.

**Never synced:** caches, `.tmp`, runtimes, models, dictionaries, the working
files of a build (LaTeX's `.aux`, `.log`, a document's staged fonts and pictures),
and this device's own settings. **Builds travel** (lane G, below): a computer
without LaTeX, and a phone, read what another computer built.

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
| hidden: `.reader-key`, `.build-key`, `.claude/`, `.agents/`, the `*.tmp` and `*.part` files | the builds, `lib/making.py` (an agent's skills) | — | never |
| `books/.trash/` | `lib/books.py` `trash` | — | never (a deletion travels as a tombstone) |

### Videos: `youtube/videos/<language folder>/<id>/`

| store | written by | unit | rule |
|---|---|---|---|
| **the video's own edited files, together:** `video.json`, `annotations.json` (the glosses and chunks), `transcript.txt`, `wordtimes.json`, the film `media.<ext>` and `media-orig.<ext>` | `youtube/lib/ytpages.py` `edit_meta` and add, `annwrite.write`, `captimes.move`, `reflow._commit`, `wordtimes._write`, `filmdoor.receive`, `filmkind`, `serve.py` `set_variety` | `video:<folder>/<id>` | choice |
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
| `clips/<name>` with `clips/<name>.json` | `lib/clips.py` `_place`, `_write_json`, `delete` | `clip:<name>` | additions (deletions asked) |
| Review later: `later.items.<id>` inside `config/prefs.json` | `lib/later.py` `apply_ops`, through `prefs._write` | `later:<id>` | additions (it already keeps tombstones for 90 days) |
| `youtube/anki/<folder>/<deck>/deck.json` | `youtube/lib/anki_store.py` `write_json` | `ankideck:<folder>/<deck>` | choice |
| `…/cards/<id>.json` | `anki_store.add_card`; `sync_apkg.retire_card` moves a card to `deleted/` and `unretire` moves it back | `card:<folder>/<deck>/<id>` | additions |
| `…/media/<file>` | `import_apkg.extract_media`, the card writers | `ankimedia:<folder>/<deck>/<file>` | immutable |
| `youtube/anki/notetypes.json` | `youtube/lib/notetypes.py` `capture` | `ankinotetypes:` | choice |
| `youtube/anki/seen.json` (the notes ever seen in Anki) | `sync_apkg.save_seen` | `ankiseen:` | additions (a union) |
| `…/deleted/`, `youtube/anki/inbox/`, `youtube/anki/build/` | `sync_apkg`, the upload routes, `anki_export.build_deck` | — | never (a retired card travels as the card's tombstone) |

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
refresh(uid) -> change|None
get(uid) -> {"unit","kind","rule","place","key","hash","files","vv","deleted","at","seq"} | None
rows(prefix="", deleted=None) -> [row]
changes_since(seq=0, limit=1000) -> [{"seq","unit","op","hash","added","install","vv","at"}]
last_seq()
compare(a, b) -> "same" | "ahead" | "behind" | "both"      # version vectors
merge(a, b), bump(vv, install)
adopt(uid, hash, vv, files=None, deleted=False, by=None, place=None)   # lane B, inside sync_write: a partner's version written here
chosen(uid, other_vv)      # lane C: this computer's version kept; its vector is now ahead of both
forget(uid)                # lane C: drop a tombstone once answered and synced everywhere
start(shelves), stop()     # serve.py
```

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
with sync_write(uid): ...             # Busy when an editor holds it; for a book or a video it also holds the route's pathlock
```

The editors that take a lease are the studio editor, a transcript's editor, a
note, an exercise's form and a deck's options. The pages and routes that open and
renew leases are lane E's work. The locks are in-process, like `lib/pathlock.py`.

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
| anything else | a **situation**, handed to `RULES[situation]` (lane C) |

**Files travel by content.** A unit's description (`sync.unit`) names each file
by its sha256. A file whose sha this computer already has anywhere on its shelf
is copied locally and never sent. The others come in chunks (`sync.blob`,
`CHUNK` bytes, each chunk's own sha256 checked) into
`config/sync/incoming/<sha>.part`, which the next sync continues from where it
stopped. Only when every file of a unit is here and checked is the unit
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
the next sync. Finished files in `incoming/` are swept after a complete sync,
and a partial one after `PART_DAYS`.

The ops, registered through lane A's `syncroutes.register` and called through
`syncpeer.call`:

```
sync.have   {}                           -> {"ok", "install", "rows": [{"unit","kind","hash","vv","deleted"}]}
sync.unit   {"unit"}                     -> {"ok", "unit", "hash", "vv", "deleted", "files" {inner: sha} | "value", "lang_files"?}
sync.blob   {"sha", "offset", "length"}  -> {"ok", "size", "chunk": sha256 of the bytes}, the bytes
sync.nudge  {}                           -> {"ok", "queued"}   (the partner pulls from the caller)
```

An answer with `"ok": false` carries `"error"` in words. `sync.blob` serves only
a file of a live synced unit, found by its sha.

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
pending(partner=None, situation=None) -> [{"unit","kind","rule","situation","partner","mine","theirs","at"}]
clear_pending(uid, partner=None)    # once a case is answered
decide(mine_row, theirs_row) -> None | "adopt" | "take" | a situation
```

- **"both"** is a choice unit changed on both sides. **"setting"** is a personal
  setting changed on both sides. **"progress"**, **"additions"** and **"latest"**
  are those rules' units changed on both sides.
- **"deletion"** covers a tombstone on either side against a live version: deleted
  there and untouched here, or deleted on one side and edited on the other.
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
sync_with(partner, why="") -> summary                           # pull, then nudge
status() -> {"running", "partners": {id: {"state","last_ok","last_error","last","why"}}, "pending", "elsewhere"}
```

A summary is `{"partner", "taken", "adopted", "held", "waiting", "elsewhere",
"failed" {uid: reason}, "complete", "error", "blobs" {"chunks", "bytes",
"local"}}`.

A sync runs at start, when a partner becomes reachable, `CHANGE_DEBOUNCE`
seconds after the log recorded a change made here (synclog's flush already
waits for the writes to settle, and an `adopt` does not count), on `request`,
and on a nudge. One lock per partner means never two syncs with the same
partner at once. A request that comes while one runs is queued behind it.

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
Its state is this device's: `config/sync/rules.sqlite` (questions, decisions,
the outbox, the diff files' units, the out-of-date marks).

| situation | what the rule does |
|---|---|
| `setting`, `latest` | Never asked. The most recent wins, by the value's own `at` (`prefs` stores it); a value with no time is judged by the change log's time of each side (`rules.when`). Equal times: the larger hash, so both computers agree. The newer partner's is taken; this computer's newer one is put ahead of both (`synclog.chosen`) and travels. |
| `progress` | Never asked. Different exercises are different units and simply combine. The same exercise: the state whose latest answer (`history[].at`, `state.last_review`) is newest. |
| `additions` | Never asked. `ankiseen:` is the union of both sides' guids, written here and put ahead of both. Any other entry changed on both (a clip's record, a card, a Review-later flag): the most recent wins. |
| `both` | A **question** (`choice`): this computer's version or the partner's. |
| `deletion` | A **question**: `deletion` (deleted on one side, untouched on the other: delete it everywhere / restore it everywhere) or `deletion-edited` (deleted on one side, edited on the other: send the edited version everywhere / delete it everywhere). All the untouched deletions one pull meets are **one** question with the list. |

### How a question is asked on both computers, and how an answer travels

- The computer whose pull meets the situation holds it (the exchange lists it in
  `pending()`), records the question with a discard preview of each side, and
  sends it to the partner (`rules.ask`), so the computer that deleted sees the
  question too. A question's id is the same on both sides.
- **Answering** on either computer records a **decision** per unit: which
  install's version wins, for which pair of versions. Then, on the answering
  computer: the winner's side is put ahead of both (`synclog.chosen`); a losing
  side takes the winner's version at once (`Pull.take(force=True)`, under the
  partner's sync lock, kept for a day as `choice` / `deletion`). The diff of
  what was discarded is written as a file. Then the partner is told
  (`rules.answer`, with the units, their winners and the diff text), and
  nudged.
- **The partner**, told, records the same decisions, drops the question and
  pending rows, writes the same diff file, and asks for a sync. When its pull
  meets the case, the decision settles it: the winner's vector goes ahead, or
  the loser takes the winner's version.
- **Away:** an answer the partner cannot hear waits in the outbox and is sent
  before the next pull from that partner (`BEFORE_PULL`). A computer that
  meets a situation first asks the partner whether it was already answered
  there (`rules.decided`), so a question never comes back.
- A question and a decision go once the two computers agree on the unit
  (`AFTER_PULL`); a later conflict on the same unit is asked again.

The ops, on lane A's router: `rules.when {units}` → `{rows: {uid: {at, hash,
deleted}}}`, `rules.decided {unit, pair}` → `{winner}`, `rules.ask {question}`,
`rules.answer {units: [{unit, winner, pair, title}], choice, diff}`,
`rules.drop {units}` (make identical: the partner's questions go).

### The Python API the pages call (lane E)

```python
questions() -> [{"id", "kind": "choice" | "deletion" | "deletion-edited",
                 "units": [{"unit", "kind", "title"}], "partner", "partner_name",
                 "mine": {"at", "summary"}, "theirs": {"at", "summary"},
                 "discard_preview": {"mine": diff text, "theirs": diff text}, "at"}]
question_for(uid) -> question | None            # the banner on a unit's page
answer(qid, choice, unit=None) -> {"ok", "diff_id" | None, "waiting"?: {uid: why}}
    # choice: "mine" | "theirs"; "delete" | "restore"; "send-edited" | "delete"
    # unit: answer one unit of a grouped deletion ("go through them")
    # "waiting": units the partner's version will reach at the next sync
identical_summary(partner_id) -> {"replace", "add", "delete", "lost": [{"unit", "title"}],
                                  "questions", "jobs": [...]}     # RuntimeError: unreachable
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

`discard_preview["mine"]` is what choosing the partner's side throws away
(this computer's version against the kept one), `["theirs"]` the other way.
The same API is one JSON door for the page and the tests:
`POST /settings/api/devices/rules {"do": "questions" | "question_for" | "answer"
| "identical_summary" | "make_identical" | "kept" | "put_back" | "diffs" | "diff"
| "delete_diff" | "out_of_date", …}` (gated as `sync.devices`; `"diff"` answers
the file's text).

### Make this computer identical

`identical_summary` compares this computer's log with the partner's rows for
every unit held here: **replace** (both live, different), **add** (only there),
**delete** (only here, or a tombstone there), and **lost**: units where this
computer has a change of its own the partner lacks. `make_identical` then, under
the partner's sync lock and with no question: takes each of the partner's
versions (`why="identical"`, kept for a day), deletes here what the partner does
not have, drops this computer's questions and pending rows with that partner
(and the partner's, through `rules.drop`), cancels the jobs `JOBS` listed, and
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
`tests/test_sync_end_to_end.py` tests 3–5 (two real installs, kept apart by
freezing one process with SIGSTOP).
<!-- end lane C -->

<!-- lane E: the pages -->
## The pages: Settings → Devices, the questions, the banner, the leases (lane E)

`lib/devicespage.py` draws **Settings → Devices** (`/settings/devices/`), one
question (`/settings/devices/question/<id>`) and a diff file
(`/settings/devices/diff/<id>`, `?download=1` to save it). `lib/syncpage.js`,
loaded by `lib/parseh.js` on every page and by the studio's templates, draws
the **banner** on a unit's own page and the **out-of-date mark**, and holds the
editors' **leases**. The other lanes' modules are imported lazily, by name:
until one is there the page says which part is missing.

| route (POST) | who | body | calls |
|---|---|---|---|
| `overview` | computer | — | C `questions` `kept` `diffs` `out_of_date`; D `switches` `capabilities` `jobs`; B `holding` `status` `elsewhere` |
| `sync-now` | computer | `partner`? | B `sync_now` |
| `identical-summary`, `make-identical` | computer | `partner` | C `identical_summary`, `make_identical` |
| `switches` | computer | `send`?, `accept`? | D `set_switches` |
| `holding`, `fetch` | computer | `languages`/`units`; `unit`, `partner` | B `set_holding`, `fetch` |
| `answer` | computer | `id`, `choice`, `units`? | C `answer(qid, choice)`; with `units`, `answer(qid, choice, units)` |
| `put-back`, `diff-delete`, `job-cancel` | computer | `id` | C `put_back`, `delete_diff`; D `cancel` |
| `unit` | any device let in | `unit` or `path` | C `question_for`, `is_out_of_date`; synclock `editing` (a count) |
| `lease-open`, `lease-keep`, `lease-close` | any device let in | `unit` or `path`, `holder`; `token` | synclock `open_editor` (409 in words when Busy), `keep`, `close_editor` |

All under `/settings/api/devices/`. Two readings of lane C's interface the
page relies on:

- `discard_preview[choice]` is the diff that `choice` would throw away: under
  "keep this computer's" the page shows `discard_preview["mine"]`.
- "Go through them" on a grouped deletion calls `answer(qid, choice, [uid])`,
  one unit at a time; the question stays asked for the rest.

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

A computer that cannot do a heavy piece of work may send it to a paired one
that can; the result comes back. Two switches, **both off on a fresh install**,
kept in `config/sync/jobs-switches.json` (this device's, never synced):
"send heavy jobs to paired computers" and "accept jobs from paired devices".

### The record, and why it is not a synced unit

A job is a record in the **asking** computer's `config/sync/jobs.json`: `kind`
and `args` (what to do), `unit` and `unit_hash` (on what, at which version, or
the values themselves in `args`), who asked, who took it, its state, the
reason. The asker alone decides who has it, so taking is an exchange and not a
race: it offers the job to **one** partner at a time (`jobs.offer`), and only
the answer "taken" makes that partner the holder. An offer that got no answer
is asked about (`jobs.state`) before anyone else is offered the job. A synced
record would have made two partners that took one job a conflict for the
rules to settle afterwards.

| state | the page says | |
|---|---|---|
| `waiting` | "waiting for a computer" | nobody has it; it waits whatever the silence, never failing for it |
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

### The ops (registered through `syncroutes.register`)

```
jobs.caps   {}                              -> {"ok", "caps", "name", "install"}
jobs.offer  {"job": {id, kind, title, args, unit, unit_hash, asked_by_name}}
                                            -> {"ok", "taken", "name"?, "why"?, "retry"?}
jobs.state  {"id"}                          -> {"ok", "state": running|done|failed|cancelled|unknown,
                                                "say", "reason", "result"?, "outputs"? [{inner, sha, size}]}
jobs.blob   {"id", "inner", "offset", "length"} -> {"ok", "size", "chunk"}, the bytes
jobs.drop   {"id"}                          -> {"ok"}   (the asker has the result, cancelled, or gave it back)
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
        "send_only": bool, "known": bool}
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

Tests: `tests/test_sync_jobs_stt.py` (two installs through `tests/syncfake.py`,
the real pipeline on the partner with the faster-whisper stand-in),
`tests/test_sync_jobs_stt_end_to_end.py` (two real installs over TLS;
`SYNC_JOBS_FAKE` `"stt"` gives each `tests/addstt_fakes.py`'s speech to text),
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
partner without the compiler), `tests/test_sync_jobs_end_to_end.py`
`LatexJobsEndToEnd` (two real installs; B without any TeX engine on its PATH,
A's drawings made by its real TeX and its XeLaTeX for a document a script that
writes a real PDF), `tests/sync_jobs_latex_page.mjs` (the document page in
Chromium: the frame's button, Build PDF, both through "Send to <partner>").

The test seams: `CAPS_FORCE`, `RUNNERS`, `INLINE` (tests/test_sync_jobs.py) and
`SYNC_JOBS_FAKE` in tests/sync_harness.py (tests/test_sync_jobs_end_to_end.py,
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
the source unit itself.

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
studio's library read the folders as they are. A build made here asks for a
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
partner that removed this computer), `tests/test_sync_builds_end_to_end.py`
(two real installs over TLS; `SYNC_BUILDS_FAKE` in tests/sync_harness.py fakes
A's book build through bookbuild's `runner` seam and makes B a computer
without TeX; A's drawing is compiled by A's real lualatex, A's XeLaTeX is a
script writing a real PDF), `tests/test_sync_jobs.py` `LaneG` (the aligner
lent, a send-only device, a runner's `True`), `tests/test_sync_jobs_stt.py`
(the graphics card's choice passed on, and the partner's fallback).
<!-- end lane G -->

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
`decide()`, `RULES` (the choice and deletions asked, additions and progress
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
- **Questions both ways.** A question the computer meets while applying is
  sent with `rules.ask` as always, which for a caller that only calls waits in
  the outbox; so do answers given on the computer (`rules.answer`). The device
  collects the outbox before every pull (`BEFORE_PULL`) and right after every
  send (`AFTER_PUSH`) and applies each message with its own op, as if it had
  been told. An answer given on the computer that keeps the device's version
  waits, in words ("<device> only calls: taken when it next calls"); one given
  on the device is followed by a sync of its own (`request`) instead of a nudge.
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
`tests/test_sync_calls_only_end_to_end.py` (three real installs over TLS:
the device's address in the computer's record is a socket that counts every
connection, which stays at 0 through a document both ways, the computer's
"Sync now", a lent book build and its scheduler; "away"; the protocol with
an a0.7.0 computer, `SYNC_PROTOCOL=1`), `tests/devices_page.mjs` (the row of a
partner that only calls, away).
<!-- end a0.7.1, lane 1D -->
