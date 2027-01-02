# Parseh as an app: the app mode, the bridge, the launcher

The Android app is built from a pinned Parseh release in its own repository. It carries its own Python, starts Parseh's
server inside the app on `127.0.0.1`, and shows the mobile pages in a WebView, on phones and tablets. Everything
the app needs from Parseh is built in this repository and seen working here, on a computer, through an internal
launcher. This page says how the app mode is switched on, what the bridge between the page and the app is, and how
to run the launcher.

## The switch

The app mode is a state the server is started in; nothing else turns it on. The app sets four environment variables
(and two more, optional) before it starts the server, and `lib/appmode.py` reads them once, at start (`on()`,
`platform()`, `key()`, `device_id()`, `name()`, `inbox()`; nothing else reads them). Nothing is written to disk, so nothing stale survives.

| variable | meaning |
|---|---|
| `PARSEH_APP` | the platform, e.g. `android`. Set and not empty: the app mode is on. Unset or empty: off, exactly a0.7.0. |
| `PARSEH_APP_KEY` | the launch key, 32 characters at the least. Required when `PARSEH_APP` is set: the server refuses to start without it. |
| `PARSEH_APP_DEVICE` | the device's identity, as the app gives it (`ParsehApp.deviceId()`), for the fingerprint by which sync tells a copied install. |
| `PARSEH_APP_PORT` | the port, if the app chooses one; otherwise serve.py's usual port argument. |
| `PARSEH_APP_NAME` | optional: the device's name as the person knows it (Android's *device name*, `Settings.Global.DEVICE_NAME`, else `Build.MODEL`). Sync calls the device by it the first time (`syncid.default_name()`; the person can rename it in Settings). Unset, empty or `localhost`: *Android device*. Never the host name, which is `localhost` on a device. |
| `PARSEH_APP_INBOX` | optional: an absolute path of a folder the app owns, outside Parseh's tree, where its share receiver leaves Review later files (*Shared into Review later*, below). Unset, empty or relative: no inbox. Never set outside the app mode (it is ignored there). |

In the app mode the server sets the cookie `parseh_app=<platform>` on every answer, and the pages carry
`<html data-app="android">` before the first paint. The launch key travels as the cookie `parseh_app_key=<key>`,
which the app puts into its WebView before the first page: a request without the right key is refused (403, one line,
nothing read). With the app mode off nothing changes: the phone's browser on a computer and the installed web app
work as in a0.7.0. The server's side of the switch is described in `docs/network.md`.

### First page and palette

For a0.7.2 and later, the shell’s `launch()` readiness request is **`GET /__ready`** on its loopback
server with the new launch key cookie. HTTP 200 with `{"ok": true}` means that the server can serve the WebView.
This request touches no shelf. The hub and the shelves can then open while their counts load. On a warm return,
keep the WebView, its draft and the current authenticated connection. Renew the cookie when the engine restarts.

The first app palette is **Sepia**. A native splash can use the hub’s sepia background, **`#ece5d4`**.
The page records `parseh_theme` locally and in the personal settings that sync. A saved palette, including
*Follow the system*, takes precedence. A fresh computer follows its system appearance.

### The launch: what the last one knew, and the heavy work last (a0.8.0)

A launch is busy: sync's walk of the shelves and its first exchange with each computer, the studio loaded, the
start's steps after the bind, the tidying. The answers the pages ask for at load came a second or more after the
page on the computer's emulation of a slow device (`tests/app_launch_measure.mjs`, 1/10 of a computer), and later
on a real one with a bigger shelf: the hub's doors without their counts, Settings' list without its second lines,
Devices without its computers, the Words door saying *Loading…*. Three things changed, in the app mode only (the
computer's pages and start are as they were):

- **The pages draw what the last launch knew** (`lib/lastknown.py`). The server keeps the last answer it gave to
  each of those — the hub's counts (`/__hub/counts`), Settings' summary and what the device holds
  (`/m/settings/api/summary`, `holds`), the Words door's languages (`/words/api/overview`) and each pair's state
  (`/words/api/state`, one per pair, the forty newest) — in `config/lastknown.json` (beside `prefs.json`; never
  synced, never backed up; an answer written by another version is not used), and writes them into the page it
  serves next, in `<script type="application/json" id="parseh-last-known">`. The page draws them at once, marked
  `data-last-known` (a little faded), asks as before, and draws the fresh answer in the same places. Where a tap
  would act on what is drawn — a Words pair's cards, Devices' computers — the drawing is `inert` until then. It is
  kept on the device by the server, not in the WebView's storage: a launch on another port (the shell keeps its
  port when it can) finds that storage empty. **Never drawn from it**: a sync running now and whether a computer
  can be reached (an offline verdict is reached anew every launch, docs/mobile.md); Settings' line for the
  computers says the last whole sync, a time that stays true, and Devices leaves reachability to the fresh answer.
  The first launch after an install has nothing kept, and its pages wait as before.
- **The heavy work goes last** (`serve.py` `launch_settled`, `LAUNCH`). The start's tidying — the LaTeX drawings'
  cache above all, which reads every document (`_repair_latex_cache`) — began two seconds after the first page,
  beside sync's walk, its first exchange and the studio's start-up. It now waits, on its lowered thread, until the
  start's steps after the bind are done, sync's walk is done, no sync is running and the pages have asked nothing
  for `LAUNCH_QUIET` (2 s; the work polls do not count), and never longer than `LAUNCH_MOST` (120 s) from the
  bind. Nothing waits for it.
- **The books follow the update** (a0.8.7, `lib/readerpass.py`). An app's update replaces Parseh's files and leaves
  each book's `reader/` as an older version built it; a computer's updater builds them all. After the tidying, a
  device builds again every reader that another version built (`<meta name="parseh-by">` in its page), one at a time,
  the smallest book first, in the `:build` process. Before each book it waits while a sync, an import or any other
  work runs on the device. Closed halfway, the next start goes on. A build that fails leaves the old reader, says so
  on the activity list, and is noted beside the book (`.reader-tried.json`): it is tried again by the next version or
  when the book's text changes. A build in which the app ended three times counts as failed. A reader whose build the
  app's end cut, after an edit, is made again here too (a0.8.9; the build says in that file that it has begun). One sync is asked for
  when the pass is over. A book opened before its turn opens at once, with the reader it has.
- **Every book on a device has a reader** (a0.8.11, `lib/readerpass.py` `owed`). A backup, a bundle, a sync from a
  computer that holds no reader of the book, a version or the bin put back: none of these brings one. On a device a book
  with no reader is owed it, whoever brought it. The doors say so (`readerpass.soon()`), and `serve.py` `readers_soon`
  makes them in the background: first those noted in `.reader-tried.json` (a backup, a bundle, an add cut short), once no
  load or add is running; then any other. A book waits for a sync only while a computer that has answered is bringing its
  text or its reader (`syncexchange.bringing`), and the others go first; a computer that is only being asked, or that has
  left a question without an answer, holds nothing. Should the two meet, the reader that was begun last stands, and one
  made from a text that the sync has just replaced is made again. A
  version put back over a book has its reader made again too (`behind`). The shelf says *being prepared* meanwhile, and
  asks for it itself if nothing did. Stopped, it goes on at the next start, where the books an older Parseh left without
  a reader are found as well. One that this version cannot make says so, and its card offers another computer. A Books
  page left open follows it (`lib/shelfcounts.js` `follow`): while it is looked at and no book is being
  picked, it asks `/books/__glossing?made=<book>` for the cards still *being prepared*, and each that is over gives way to
  its new card, where it stands. It asks after 3 s, then less often, and stops after ten minutes in which nothing
  changed; shown again, it begins anew. On a computer nothing of this happens: a book's card has its **build** button, as
  before.
- **An add that Android ended is cleared up after** (a0.8.8). A book added on a device lands with a note that its reader
  is owed (`lib/readerpass.py` `owe`, in `.reader-tried.json`); the add makes the reader last and takes the note away.
  Ended before that, the next start makes the reader (`serve.py` `readers_owed`), and until then the add page and the
  shelf say that it is being made. One that cannot be made, or whose build the app's end stopped three times, is said to
  be so, and the shelf offers another computer. What the add had unpacked beside its place (`.parseh-install-*`,
  `.staging-*`: as large as the film) is removed at the start (`lib/scratch.py` `sweep_stages`), and so is a deck's
  (`.import-*`). The old copy that a replacing had moved away (`.parseh-replaced-*`) is put back when the new one had
  not come yet (the latest, of several); when it had, the replacing is finished (`lib/bundle.py` `settle`): what the new
  one came without, its recording first of all, is carried over, and the old copy goes. A recording that would be lost
  so, because another is in its place that the bundle is not known to have brought, stays held.
  A computer waits a day first, since another program may be installing there.
- **A reader is replaced only when it is whole** (a0.8.7, `lib/readerfiles.py`, on a computer too): every file is
  written into a hidden folder beside `reader/`, then moved. A move that was cut short is finished at the next start,
  before the first page.
- **A book held without its recording keeps its player** (a0.8.7, `lib/tex2html.py`). A recording named in the book's
  `.held-without.json` is written into the page as if it were there: the device builds the page the computer builds,
  and it plays once the recording is fetched. One that is simply gone is left out, as before.
- **The launch's sync on the hub** (`lib/syncprogress.js`): a launch syncs in several short sessions, and the
  meter at the top came and went between them, moving every door, then stayed as *0 received · 0 sent · 0 waiting
  · 0 failed*. Between two sessions it now stays as it is for three seconds, and a sync that moved nothing leaves
  no line on the hub.
- **The decks door answers before the studio is ready** (`serve.py` `_decks_page_before_the_studio`,
  `markdown/app/deckroutes.py`, `static/decks.js` `drawLastKnown`). The owner, on a shelf of 3440 exercises: a
  tap on the decks door at launch showed nothing for seconds (7 s on the slow emulation, 4–5 s at any time
  after). The decks page needed the studio loaded (its renderer, the decks, the exports — under the stand-in's
  lock) and started (`studio_started`: its fonts, the library brought up to date, run by the page itself when it
  came before the start's own step), and then read every exercise twice: once for the page's language chips,
  once for `/api/decks`. Now the chips count `deck.json` files only (`decks.count_decks`), the page and the
  decks list are kept as last given (`decks-page`, `decks-list`), until the studio is ready (`studio_ready`)
  the decks page is the kept one, and the files it links (the studio's sheet, its scripts) no longer wait for
  the start-up (only for the studio's load, a fifth of a second here). Every decks page carries the kept list:
  the cards are drawn from it at once, faded and inert, until `/api/decks` — which still waits for the studio
  and reads every exercise — draws this launch's in their place. The books and videos doors never waited for
  the studio.

`tests/app_doors.mjs` holds the doors: with the studio's start-up held (`<tree>/hold-studio`) on a shelf the size of
the owner's, a tap on the books, the videos and the decks door shows its list within 5 s (a fifth of a second
here), the decks the last launch's and inert, and this launch's cards replace them once the studio is let go.
`tests/app_doors_measure.mjs` measures a tap on each door, a book and a video from the bind, at full speed and at
1/10.

`tests/app_launch.mjs` holds it on the real app mode with the pages' answers held (`<tree>/hold-answers`, a seam
of `tests/app_device.py`): the hub, the Words door and a pair, Settings and Devices are drawn from the last launch
while their answers wait, marked so and never saying a sync running or a computer reachable; the fresh answers
replace them; the LaTeX drawings' cache starts after all of that, with no sync running, and completes; and the
hub's meter leaves no line of zeros. `tests/test_lastknown.py` holds the store and the wait, and
`tests/smart/fn/settings-app.py` that a summary taken while a sync runs keeps the last whole sync.
`tests/app_launch_measure.mjs` writes the timeline of a launch (`tests/launch_timeline.py`: every piece of the
start's work, its start, end and CPU, and every request) and a screenshot every 250 ms.

## The bridge

The app and the page meet in three places: the **switch** (the environment above, read by `lib/appmode.py`), the
**key** (the cookie `parseh_app_key`, without which nothing is answered) and the **identity** (`PARSEH_APP_DEVICE`,
which the page reads back as `ParsehApp.deviceId()` and sync fingerprints as `app:<id>`, `lib/syncid.py`). Beyond
those, two objects: `window.ParsehApp`, which the app puts into its WebView, and `window.ParsehPage`, which the page
offers the app. The launcher's stand-in for the first (`tests/app_bridge.js`) follows this text and nothing else.

### `window.ParsehApp`: what the page may ask of the app

Optional. **A page uses it only when it is there**; without it (a browser, the phone's browser on a computer, the
launcher's door to a real phone) the page does what it does in a browser. Pages do not call it directly: they call
`window.ParsehBridge` (`lib/appbridge.js`), which calls `ParsehApp` when it is there and falls back when it is not.

| call | answers | what it does | without `ParsehApp` (`ParsehBridge`'s fallback) |
|---|---|---|---|
| `scanCode()` | `Promise<string \| null>` | the camera reads a QR code: the pairing payload (3A); `null` when cancelled | `null` |
| `pickFile(accept, multiple)` | `Promise<File[]>` | the device's own chooser; `accept` a string or an array of types/extensions as `<input accept>` takes them; `[]` when cancelled | an `<input type=file>` (call it from a tap) |
| `save(name, mime, bytes)` | `Promise<{saved: boolean, path?: string}>` | what a page makes or downloads, kept where the person chooses (a backup above all) | a `blob:` download |
| `saveUrl(path, name)` | `Promise<{saved: boolean, path?: string, name?: string}>` | a **big** file of this server's (a backup of everything, 1.3 GB and more): the app reads `path` from its own server, with the launch key, and writes it where the person chooses, streamed; it **never crosses the bridge as text**. `name` `""`: the server's own (`Content-Disposition`). Settings → Backups' *Save…* (3A) | an app without it: the bytes through `save`; a browser: its own download of the address |
| `freeSpace()` | `Promise<number>` | the bytes free on the device, so a download that will not fit is refused **before** it starts (docs/app-ui.md, Settings, decision 6) | what the server finds free on its own disk (`GET /m/settings/api/free`), else `null` (nothing refused) |
| `network()` | `Promise<'wifi'\|'metered'\|'none'>` | the kind of network in use (a0.7.1, 4A): a fetch's sheet says *on mobile data*, and a film streamed from a computer says *on mobile data, about 300 MB an hour* the first time (docs/app-ui.md 4A, decision 3) | `navigator.connection`'s guess, else `null` (nothing said) |
| `share(name, mime, bytes, text)` | `Promise<{shared: boolean, path?: string}>` | the same, handed to Android's share sheet, with `text` beside it | `navigator.share` with the file where it can, else `save` |
| `notify(title, text, link)` | `Promise<{shown: boolean}>` | a notification (a job's end, 4B); tapping it opens `link`, a path of this server | `{shown: false}` |
| `busy(record)` | optional signal | work started or its progress changed. The record is one entry from `GET /__work` with a displayable `line`. | no action |
| `idle()` | optional signal | previously announced work has finished. A page reopened in the same tab can deliver this transition. Read the initial state from `GET /__work`. | no action |
| `deviceId()` | `string`, **at once** | `PARSEH_APP_DEVICE` | `""` |
| `version()` | `string`, **at once** | the app's own version (Parseh's is the server's) | `""` |
| `backgroundSync()` | `Promise<"hourly-wifi" \| "hourly-any" \| "open-only">` | the person's choice (3A); the app always syncs at once when opened | `null` |
| `setBackgroundSync(choice)` | `Promise<choice>` | stores the choice and schedules by it; anything else rejects | rejects: only the app syncs in the background |
| `player` | an object, or absent | the video door's YouTube player in a WebView of the app's own (a0.8.3, *The video door's player*, below); absent in an app that does not offer it | absent: the door embeds YouTube in the page, as before |
| `translator` | an object, or absent | the app's own translator: OPUS-MT's models run by ONNX Runtime inside the app (a0.8.3, *The app's translator*, below); absent in an app that does not offer it | absent: the translator is not listed and not used on that device |

`bytes` is a `Blob`, an `ArrayBuffer`, a typed array or a string (UTF-8 text). The request/response calls except `deviceId()` and
`version()` answer a Promise, because on Android each crosses to Kotlin and back (`@JavascriptInterface` plus a
callback); the two that answer at once are values the app has before the page loads.

**A background sync also follows the jobs** (4B, docs/app-ui.md "The jobs a device sends"): while the app is in the
background no page polls, so after each background sync the app lets the device's server run its jobs' loop (it
asks `jobs.state` of every job under way and pulls the results home, `lib/syncjobs.py` `step()`), then reads
`GET /__jobs/news` (`[{id, title, text, link}]`), posts one notification per entry (`link` is where its tap lands:
open it in the WebView) and answers `POST /__jobs/news/seen {ids}`. While a page is open it does this itself
(`lib/jobs.js` and the device kit), skipping a job whose own page is already showing its result. A foreground
page that gets `{shown: false}` presents a linked, dismissible notice in place, then acknowledges it. A restored
editor keeps its focus and draft. When a submission succeeds the page dispatches **`parseh:job-sent`** on
`window`, a `CustomEvent` with `detail: {id, kind}`. The shell can request notification permission on the first
such event.

**When notifications start to matter** (a0.7.3): a sync can run, and a computer can take a job, before any job was
ever sent from the device, so the first `parseh:job-sent` comes too late. The page therefore also dispatches
**`parseh:wants-notifications`** on `window` (`ParsehBridge.wantsNotifications`, `lib/appbridge.js`), a
`CustomEvent` with `detail: {reason, why, text}`: `reason` is `pairing` (a computer was just paired, from Settings →
Devices on the device or the desktop devices page) or `sync` (the device's first sync with a computer has started,
`first: true` in its `/__work` record, `lib/syncprogress.js`); `why` (the name the shell reads) and `text` both carry the sentence that says why, for the shell's
request: *Parseh shows what it does in the background — a sync with your computer, a file it fetches, work a
computer does for this device — in a notification with how far it has got, and tells you when a job is done.* The
event comes only in the app mode and may come more than once (each pairing); the shell asks for
`POST_NOTIFICATIONS` once, on the first event of either kind, and does nothing on the next ones.

**Work with the screen locked.** Build 1 released the final service binding after 30 seconds off screen. In the
shell’s reproduction the engine stopped at 30.4 seconds, after receiving 11 MiB of a 24 MiB film. Build 2 keeps
the engine in a foreground service while there is work and reconnects a live WebView without a restart splash.
The released a0.7.1 scheduler’s `running` meant its thread existed. A partner could report idle between pulling
and uploading, and individual fetches had a separate queue. The shell consequently observed several internal
states at three-second intervals during work. The tagged screen-lock runs completed transfers on all four
emulators. The shell also reported that individual fetches retain their partial file when a process dies and
that the one-off request can be repeated. [Android screen-lock report](https://github.com/parseh-io/Parseh-android/blob/785a649961a796ba4bbda8192e82560e31c6c0a2/docs/screen-lock.md)

For a shell pinned to a0.7.2, use the optional page signals above and the **keyed `GET /__work`** from the
headless worker. An immediate JSON snapshot looks like this.

```json
{"busy":true,"cursor":"opaque","work":[{"what":"sync","phase":"receiving","partner":"peer-id","partner_name":"Desk",
 "kind":"book","title":"A Book Far Away","done":3,"total":12,"bytes_done":1048576,"bytes_total":8388608}],"last":{}}
```

Entries describe a sync (`sync`), an individual heavy-file fetch (`fetch`) or an accepted sent job (`job`).
**Since a0.7.3 a `job` entry also carries `stage`**, the words of what it is doing now, and the entries cover every
piece of background work (`lib/workstate.py`):

* **A job a computer runs for the device** (`phase: "job"`): `stage` is what the computer said at the last look
  (`jobs.state`, every two seconds while the device's server runs: "building the PDF…", "drawing 2 of 5…",
  "transcribing…"), or "taken by <computer>" before it said anything. `done`/`total` count where the computer
  counts (drawings made of all; a transcription's seconds of the recording done of its whole); `0`/`0` elsewhere,
  and the notification then shows an indeterminate bar with the stage named. A job's files going out first are
  `phase: "sending"` with `bytes_done`/`bytes_total`.
* **Work on the device itself** (`phase: "here"`, `partner: ""`, `partner_name: "this device"`): a reader built or
  rebuilt, a book, video or backup brought in, a speech pack, dictionary or the word analyzers being fetched,
  packages being added, and the start's tidying or the readers built again after an update when they take more than
  three seconds. `kind` is the kind of
  work (`build`, `install`, `restore`, `lookup`, `upload`, `tidy`, `readers`, …), `title` a whole sentence ("Rebuilding the
  reader of …"), `stage` what it is on, `id` stable while it runs; `done`/`total` count items where the work counts
  them, `bytes_done`/`bytes_total` bytes. These are the running entries of the pages' own list of long work
  (`/__activity`, `lib/activity.py`) and of the device's Settings tasks, read at the moment of asking: a waiting
  `GET /__work?after=` looks at them every two seconds, so a change of stage or count is a new cursor.

**Since a0.7.5, work left open when Parseh stopped is in `/__work` from its first answer after a start**
(`lib/tasks.py`, the task registry under `config/tasks/`): a task that goes on after the restart is a
`phase: "here"` record with `resumed: true` and its task id as `id` (the same id before and after the restart, and
while it runs); a task that waits for something has `waiting: true` and its reason as `phase` ("waiting for Wi-Fi"),
and is busy too. Both are listed, busy, from the first answer (snapshot or long poll): they are read from disk before
the server answers anything, not when their work gets going again. Work left open that cannot go on is closed at the start with a sentence and is not listed.
**`GET /__work/pending`** (keyed like `/__work`, answered at once, never a long poll, right after `/__ready`) says
whether anything waits to resume: `{"pending": <n>, "needs_unmetered": <true when every such task waits for an
unmetered network>}`.

**`POST /__network`** `{"metered": true|false}` (keyed like `/__work`; 204, 400 for another body) is the shell's
report of the network, at its start and at every change (a0.7.5, `lib/metered.py`). Parseh keeps the last one in
memory; before the first, and on a computer or in a plain browser, the network counts as Wi-Fi. In the app mode a task
resumed in the first seconds after a start waits for that first report until four seconds after the server LISTENS
(not after its start: on a slow device the import alone takes seconds, and the shell can report only once it listens). A download, a fetch from a
computer or a film's send that RESUMES after a restart over a metered network waits (`waiting`, `phase` "waiting for
Wi-Fi", `unmetered: true`, its line "Waiting for Wi-Fi — 340 MB left") unless Settings → Network (on the device: Your
computers → Mobile data) has *Resume large downloads on mobile data* on (off by default); it starts by itself when a
report says `false`, and its page's **Go on over mobile data** lets that one go. Work the person starts by pressing is
never held back.

`what` stays `job` for both, with a `partner_name`, so a shell built for a0.7.2 (Parseh for Android build 3) shows
work on the device as "Following work on this device", keeps its service while it runs and lets go when it ends.
A newer shell tells them apart by `phase` and words the card from `title` and `stage`.
A heavy fetch stays busy in its `saving` phase during the final disk copy and verification. When an
editor holds the item, saving resumes after the editor closes. **A sent job keeps the device busy, and so the
shell's foreground service, for as long as the job runs on the computer**: from the moment a computer takes it
until its result is ready there, which for a film's transcript or a long book can be many minutes, with the
device doing nothing but asking. A job waiting for a computer to take it, or for a person, is not busy and
waits with the service idle. A device's sync is its pull and then its send in one record: the snapshot stays
busy from the first to the last (its `direction` turns from `receiving` to `sending`), and its completion
line in `last` names both, for example `3 received · 1 sent · 0 waiting · 0 failed`. **Since a0.7.5 a sync is one
record from the moment it is asked for to its end** (docs/sync.md "The session"): a pairing, the start, a change,
**Sync now** open it at once; it stays busy between its steps with the phase named (`starting`, `recovering`,
`waiting for the other computer`, `applying`, besides `scanning`, `asking`, `receiving`, `building`, `sending`), and
its `id` does not change while it lives, nor across a kill of the engine (the start opens the same session again,
`recovering` from the first answer when a write was cut). Every record now has an `id`. Keep the
existing service and its platform time limits. While observing the engine, pass the latest opaque cursor as
`GET /__work?after=<cursor>`. The request returns when something changes or after 20 seconds. Concurrent
work has one entry per operation; a sync entry's `direction` (`receiving` or `sending`) says which way it moves
things, and a computer pulling from a partner while that partner pulls from it has one entry each way. Update the ongoing notification with the direction, partner, shelf title and
progress available in the record. Release foreground protection when the snapshot is idle. A new engine has a
new cursor. For an older pinned release, keep the shell’s existing observer. The completed-job notification
retains its own destination.

**A file the server already has goes through `saveUrl`, not `save`**, when it may be large (a backup, 3A): `save`
carries the bytes through the page, which a WebView's bridge cannot do for a gigabyte. A file picked to come in
(`pickFile`) is sent by the page to the server as the body of one request (`/m/settings/api/backup-look` for a
backup), never read into a string.

**Every download goes through `save`** in the app: a WebView has no download bar. `ParsehBridge.save` is what a page
calls for bytes it made (the studio's exports, `markdown/app/static/app.js`, `madeSave`); and in the app mode
`lib/appbridge.js` catches every `<a download>` in the capture phase — a `blob:` a page made or a file of the
server's (a backup, a narration's export, a video's `.zip`, `lib/devicespage.py`'s diffs) — fetches its bytes and
hands them to `ParsehApp.save`, with the name from `download`, `Content-Disposition` or the path. Other `blob:`
URLs in Parseh (`lib/cardkit.js`, `youtube/lib/tabcapture.js`, `markdown/app/static/export.js`,
`lib/tex2html.py`) play or run something and are not downloads.

### The video door's player (a0.8.3)

**`ParsehApp.player` is there only when the app offers it**: the Android shell does when the installed Parseh
carries `youtube/lib/appplayer.html`. Without it — an older app, the internal launcher, every browser — the door
embeds YouTube in the page exactly as before. With it, a YouTube video's player (never a film or a sound of the
device, never the transcript editor's, the recordings' or the studio's) is a WebView the app makes underneath the
page, loaded with the player page and the base URL `https://<application id>/` (docs/network.md). The door
(`youtube/lib/ytapp.js`) makes its player with a `lib/ytbridge.js` handle of `YT.Player`'s shape, so
`youtube/lib/player.js`, `ParsehPlayer`, `lib/narrctl.js` and `lib/appmedia.js` do not know the difference.

| call | answers | what it does |
|---|---|---|
| `open(video, fs)` | `Promise<true>` | makes the player WebView (one per page; a second `open` replaces it) and loads the video, an 11-character id; `fs` `1` turns YouTube's own ⛶ on, `0` (a phone) off |
| `send(command)` | `Promise<boolean>` | one of `{cmd: 'play'}`, `'pause'`, `'seek'` with `t` (s), `'rate'` with `r`, `'mute'`, `'unmute'`, `'volume'` with `v` (0–100), each with its `seq`; anything else rejects. `false`: a `play` before any touch or key since the player opened, which the app refuses — the player never starts without the person |
| `place(box, over)` | `Promise` | the door's box `{x, y, w, h}` in CSS px of the page's viewport (`w` or `h` 0: hidden), and the rectangles of what the page draws over it; the app lays the player out under the box and, when a finger goes down, gives the whole gesture to the player only in the box and outside those rectangles |
| `close()` | `Promise` | takes the player away; the app also does when the page goes (a navigation, the page's WebView ended, the activity's end) |
| `listen(fn)` | — | the one channel back: `fn({kind: 'ready' \| 'state', snap})` with `snap = {t, d, state, rate, muted, volume, rates, ack}` (`ack` the `seq` of the last command carried out), sent on every change and about every 100 ms while it plays; `{kind: 'error', code}` YouTube's `onError`; `{kind: 'failed'}` YouTube's script could not be fetched; `{kind: 'gone'}` the player's renderer ended |

**The see-through box.** With the player offered the page puts `yta` on `<html>`: `#yt` (the same place, size
and id) paints nothing, nor do `html`, `body`, `#playerwrap` and `#vid`, and every child of `<body>` that lies
below `#playerwrap` (the transcript under the pinned video, the page under the whole-screen layout) has the box
cut out of it with a `clip-path`, kept in step as the page moves. The app paints its window in the page's
`--bg`, so the page looks as before; on the whole screen the black around the picture is a shadow of `#vid`.
What lies over the box is what `document.elementFromPoint` finds there, sampled every 16 px: the line being
said, ⛶, the dock, a word's cloud, a sheet. The door says it again on a resize, a scroll, a mutation of the
page, the end of a transition, and, looked at twice a second, only when it changed.

**What is said when it does not start** is the door's own, as before, over the box: *YouTube's player could not
be fetched* on `failed`, *YouTube's player has not arrived yet* after 25 s without `ready`, YouTube's error
codes in the same words; **Try again** opens the player anew. The box (`#novid`) paints its own black over the
see-through box, so its words are read whatever the player shows under it; it scrolls where it is taller than the
picture; where YouTube's error says the video can still be watched on youtube.com (codes 5, 101, 150) it carries
**Watch it on YouTube ↗** — the app shows no note under the player, so the box is the way there — and the line
about Tailscale's DNS is in it, as on every device that is not the computer itself (a0.8.3 review).
**Decided with the owner (2026-12-11)**: the app's ⚙ *This video* does not always offer *Watch it on YouTube*; his
earlier decision keeps the note and its link out of the app, and the box of a refused video (codes 5, 101, 150)
carries the link (V1).

The app's address never reaches the page, so nothing Parseh stores, syncs or exports holds it.

### The app's translator (a0.8.3)

**`ParsehApp.translator` is there only when the app can run it** (ONNX Runtime's Android library in the app, and
the app's code for Marian models). Without it — an older app, a browser, the internal launcher without its
stand-in — the translator that needs it (lib/translators.py `needs: "app"`) is not listed on the device's Reading
help and is never asked: `lib/mt.js` passes it by, and the next installed translator for the direction, if any,
makes the line. So a page newer than the app, or an app without the library, simply does not offer it.

The page never names the engine: it calls `ParsehMT.reading` as everywhere, and the provider's page-side adapter
calls these. **The page sends text and gets text**: cutting into sentences is done before (the computer's cutter,
`POST /mt/api/cut`, on the device's own server), and the tokenising, the search for the best output and the
memory are the app's.

| call | answers | what it does |
|---|---|---|
| `about()` | `Promise<{engine, version, kinds}>` | what the app can run: `engine` `"onnxruntime"`, its `version`, `kinds` the model kinds it can decode (`["marian"]`) |
| `load(model, spec)` | `Promise<true>` | loads one model ahead of its first sentence. `model` is the model's folder **relative to Parseh's home on the device** (`mt/opusmt/<folder>`, e.g. `mt/opusmt/opus-mt-roa-en`), which the app reads from disk itself (the files never cross the bridge); `spec` is the model's facts for one direction (below). **One model in memory at a time**: loading another lets the first go |
| `translate(model, spec, texts)` | `Promise<string[]>` | translates each string of `texts` (each one sentence), loading the model first if it is not loaded; one answer per text, in order, `""` for an empty text. Never on the main thread; one call at a time (a second waits for the first). The same sentence gives the same answer every time (no sampling) |
| `unload()` | `Promise` | lets the model go. The app also does on its own when the system asks for memory, and after `idle` minutes unused (10) |

**The `spec`** is built by the provider (`lib/getopusmt.py` `spec()`) from the model's own `meta.json` (written by
the conversion, `../Parseh-translator-models/`, and pinned by its hash like every other file of the model), plus
Parseh's choices of decoding. It is the same object for every direction of a model but for `direction` and the
target token. Every key is always there:

| key | example | what it is |
|---|---|---|
| `kind` | `"marian"` | the model kind (`about().kinds`) |
| `format` | `1` | the `format` of `meta.json` this spec was read from |
| `direction` | `"en-it"` | Parseh's direction, `<from>-<to>` |
| `encoder` | `"encoder_model.int8.onnx"` | the encoder, in the model's folder: inputs `input_ids`, `attention_mask` (int64 `[1, n]`), output `last_hidden_state` (float32 `[1, n, d_model]`) |
| `decoder` | `"decoder_model_merged.int8.onnx"` | the decoder, ONE graph for every step (`decoder_form`) |
| `decoder_form` | `"merged"` | optimum's merged decoder with past key values (below) |
| `source_spm`, `target_spm`, `vocab` | `"source.spm"`, `"target.spm"`, `"vocab.json"` | the two SentencePiece models and the one vocabulary (piece → id) both sides share |
| `vocab_size` | `45448` | the logits' last dimension |
| `pad_id`, `eos_id`, `unk_id` | `45447`, `458`, `716` | the pad, end and unknown ids |
| `decoder_start_id` | `45447` | the decoder's first input: Marian's is the pad id |
| `bar_ids` | `[45447, 716]` | ids never chosen: set their logits to -inf at every step: the pad (chosen, it loops) and the unknown id (chosen, the page shows " ⁇ ": the 2022 en→zh model did on plain sentences, the en→X models of 2022 for € and emoji) |
| `target_token`, `target_token_id` | `">>ita<<"`, `754` | the target-language token a multilingual model needs, put FIRST in the input; `""` and `null` where the model has one target language |
| `layers`, `heads`, `head_dim`, `d_model` | `6`, `16`, `64`, `1024` | the decoder's layers, attention heads, size of a head, and the model's width: the past key values' shapes |
| `max_len` | `512` | the model's longest output, in tokens |
| `max_ratio`, `max_extra` | `2.0`, `10` | the output's length cap: at most `min(max_len, floor(max_ratio × n) + max_extra)` tokens, `n` the input's ids (target token and end included) |
| `beams` | `1` | `1`: greedy, the highest logit at each step. More than one: beam search of that width. Never sampling |
| `no_repeat_ngram` | `0` | `0`: off. `k > 0`: an id that would repeat a `k`-gram already in the output is barred |

**Encoding one sentence**: `target_token_id` first where there is one; then the sentence cut by `source_spm` into
pieces (SentencePiece's encode as pieces, no normalisation added), each piece mapped to its id by `vocab` (a piece
not in it is `unk_id`); then `eos_id`. `attention_mask` is all 1.

**Decoding** with the merged decoder. Its inputs: `input_ids` (int64 `[1, 1]`), `encoder_hidden_states` (the
encoder's output), `encoder_attention_mask`, `use_cache_branch` (bool `[1]`), and for each layer `i` of `layers`
`past_key_values.<i>.decoder.key`, `.decoder.value`, `.encoder.key`, `.encoder.value` (float32 `[1, heads, t,
head_dim]`). Its outputs: `logits` (`[1, 1, vocab_size]`) and `present.<i>.decoder.key`/`value`,
`present.<i>.encoder.key`/`value`.
- Step 0: `use_cache_branch = [false]`, `input_ids = [[decoder_start_id]]`, every `past_key_values.*` an EMPTY
  float32 tensor `[1, heads, 0, head_dim]`.
- Step n > 0: `use_cache_branch = [true]`, `input_ids = [[the id chosen last]]`, `past_key_values.<i>.decoder.*` =
  `present.<i>.decoder.*` of the step before, `past_key_values.<i>.encoder.*` = `present.<i>.encoder.*` of step 0
  (the cross-attention's keys and values, computed once).
- Every step: the logits of `bar_ids` set to -inf (and `no_repeat_ngram`'s, where on), then the choice by `beams`;
  stop at `eos_id` or at the length cap.
- The text: the chosen ids, without `pad_id`, `eos_id` and any `>>xx<<` token, mapped back to pieces by `vocab`
  (inverted) and joined by `target_spm` (decode pieces).

**When it fails** each call rejects with an `Error` whose `message` is a sentence a person can read and whose
`code` says why: `"memory"` (not enough free memory to load it: the device's page says so, and nothing is
loaded), `"files"` (a file missing or unreadable: the Reading help offers to get it again), `"runtime"`
(anything else). The page's seam writes the failure in the log (`POST /mt/api/fault`) and asks the next installed
translator.

**The files** are Parseh's to get, list and remove, not the app's: the device's Reading help gets a model through
the device's own server (`lib/getopusmt.py`, `lib/download.py`, each file checked against the SHA-256 Parseh pins in
`lib/opusmtpins.py`, fetched from Hugging Face, `parseh/<folder>` at the pinned revision) into `mt/opusmt/<folder>/`: `encoder_model.int8.onnx`, `decoder_model_merged.int8.onnx`,
`source.spm`, `target.spm`, `vocab.json`, `meta.json`, `LICENSE`, `NOTICE`. A folder the app is given is whole (it
appears by one rename when its last file is in). One folder may serve several directions (`opus-mt-roa-en`: French,
Italian and Catalan into English): the `model` is the same, the `spec`'s `direction` and target token are each
direction's. The app never fetches, moves or deletes these files.

The launcher's stand-in (`tests/app_bridge.js`) offers `translator` only when its test asks for it, and answers
from a table the test gives, so that the whole Parseh side is tested without the app; it refuses a `spec` without
every key above, as the app would (`tests/smart/page/glosses-opusmt.mjs`, `tests/smart/page/glosses-translators.mjs`).

## The Texts shelf in the app (a0.8.7)

The Texts shelf (`docs/texts.md`) is pages the app shows as it shows the others. What only the app can do:

* **Its paths, for Back.** `/texts/` is the shelf, a top shelf like `/books/`: Back there leaves the app as it does on
  the other shelves (`MainActivity.TOP`). `/texts/<folder>/<id>/` is one text (`<folder>` a language's folder such as
  `persian` or `arabic-egy`, `<id>` twelve hex digits): Back goes back in the WebView's history, to the shelf it was
  opened from. A text's page takes Back first while a chunk's sheet is open (`ParsehPage.pushBack`), and closes it.
* **Nothing new for the glossing.** A device glosses nothing itself: *Gloss it* sends the `gloss` job through
  `lib/jobs.js` (`ParsehJobs`, and `parseh:job-sent` on `document`, which the bridge already hears). The glosses come
  back by sync. The page reads the text again on `onResume` (`parseh:resume`), so a text glossed while the app was in
  the background is drawn when it comes back.
* **Everything else is the pages':** Rows or Side by side, a chunk's sheet (*Review later*, a flag of kind `text`;
  *Add to your words*, a link into the Words door), *Make it a book…* (a link to *Add a book*), the quiet mark on a
  doubtful gloss.

### `window.ParsehPage`: what the app may ask of the page

Defined on every page by `lib/appbridge.js` (loaded by `lib/parseh.js`, and named in the head of the studio's and
the exercises' templates, which do not load `parseh.js`). It fires `parseh:bridge` on `document` once it is there.

| call | answers | when the app calls it |
|---|---|---|
| `onBack()` | `boolean`, at once | Android's back (gesture or button): `true` when the page used it (a sheet closed, a step went back), `false` and the app goes back in the WebView's history, or closes at its start |
| `onResume()` | — | the app came back from the background: the page re-reads what sync or a job changed meanwhile (it fires `parseh:resume` on `window`) |
| `setInsets({top, right, bottom, left})` | — | only where the WebView does not give the safe-area insets to CSS: they land on `<html>` as `--app-inset-top`, `-right`, `-bottom`, `-left` (CSS px) |
| `setKeyboard(height)` | — | only where the WebView does not resize for the on-screen keyboard: its height in CSS px (0: down), on `<html>` as `--app-keyboard`, and `parseh:keyboard` on `window` with `{detail: {height}}` |

And the registry the device kit (2C) and every sheet or flow uses for back:

* `ParsehPage.pushBack(fn) → fn`: when a sheet opens or a flow moves on a step. **One-shot**: the next back calls the
  newest `fn`; when it takes the back (returns anything but `false`) it is taken off, so `fn` closes its sheet and
  nothing else needs undoing. Returning `false` passes the back to the one pushed before.
* `ParsehPage.popBack(fn)`: the sheet closed by its own × or by Escape takes its `fn` off; with no `fn`, the newest.
* `ParsehPage.backs()`: how many are waiting.
* A page that set its own `ParsehPage.onBack` before `appbridge.js` loaded keeps it, asked last and never taken off.

### `window.ParsehBridge`: the page's side, in one place

`lib/appbridge.js` also carries the app mode's words and its frame, so that no page writes its own:

* `on()`, `app()`: the app mode, and `ParsehApp` or `null`.
* `words`: the far end named (docs/app-ui.md, decision 8). `partner()` is the paired computer's name, *a paired
  computer* when there are several, `""` with none (the server says it in the cookie `parseh_app_far`);
  `cannot(what)` is what the device cannot do, with no computer promised (`latex`, `build`, `pdf`, `whisper`,
  `ffmpeg`, `record`); `elsewhere(what, verb)` is "made on <partner>" or that; `offline()` is "no paired computer
  can be reached"; `touch(text)` says a mouse's hint for a finger ("click" → "tap", "hover" → "hold"; a Shift-click
  sentence goes). The server's twin is `lib/appframe.py` (`partner()`, `cannot()`, `elsewhere()`, `offline()`).
* `allowed(url)`: whether a link may be drawn in the app (`docs/mobile.md`, *In the app mode*).

With the app mode off `lib/appbridge.js` defines these three objects and does nothing else.

## Shared into Review later

Other apps send words and sentences to Review later as a **Review later exchange file** (`.parseh-later.json`,
`application/vnd.parseh.later+json`; the format, the id rule and what a sender does are `docs/later-exchange.md`).
On Android they arrive through the share sheet. The person already chose Parseh there, so a received file is added
at once, with no question, and **Parseh does not come to the front**: a toast says what happened and the person
stays in the app they shared from.

**The share-receiving activity** (in the `parseh-android` repository):

* exported, with no window of its own: a translucent theme (`Theme.Translucent.NoTitleBar`), `excludeFromRecents`,
  `noHistory`, and its own empty `taskAffinity` (`android:taskAffinity=""`), so that it never brings Parseh's task
  forward;
* its intent filters: `ACTION_SEND` and `ACTION_SEND_MULTIPLE` with `mimeType="application/vnd.parseh.later+json"`,
  category `DEFAULT`; and `ACTION_VIEW` of the same type, categories `DEFAULT` and `BROWSABLE` (a `.parseh-later.json`
  opened from a file manager). No `text/plain`;
* it reads each `EXTRA_STREAM` (at most 20; for `ACTION_VIEW` the intent's data URI), or, with none, `EXTRA_TEXT`
  when it starts with `{`. Anything over 2 MB (2 097 152 bytes) is refused **before** it is copied, from the
  stream's declared size or by stopping the copy at 2 MB + 1 byte;
* it writes each into the inbox, `PARSEH_APP_INBOX`, as `<inbox>/<any unique name>.parseh-later.json.part`, and
  renames it to `<inbox>/<that name>.parseh-later.json` when it is whole (the server never reads a `.part`);
* if the server is running, it pokes `POST /__later/inbox` (with the launch key) and toasts the answer, which is
  `{"ok": true, "files": [{"name", "ok", "source": {"id", "name"}, "added", "ignored", "error"?}]}`: *Added to
  Review later: 3 from Example Reader* (`added` and `source.name`), *Already in Review later: 3 from Example Reader*
  when `added` is 0, or the file's `error` as it is. With no inbox the poke is 404. If the server is not running, it
  toasts *Saved for Review later; Parseh adds it when it next opens*, and **does not start the server for it**;
* then it finishes.

Senders may address Parseh directly (`Intent.setPackage("io.parseh.app")`) or through the chooser; the filter covers
both.

**The server's side** (`lib/later.py` `take_inbox`, `receive`): it takes the inbox at start, on the poke, and when
the Review later page or the hub is served (a `listdir`). Oldest first, at most 200 files at a time, each through the
same `later.receive` as `POST /__later/receive` and *Import…* on `/later/`. A file taken is deleted. A file refused is
moved to `<inbox>/refused/` with `<name>.why.txt` holding the words, and is said on Review later (*A file sent to
Review later could not be read: <the words>.* with **Dismiss**, `GET /__later/inbox` and `POST /__later/inbox/dismiss
{name}`) until it is dismissed or 30 days old. A file the disk could not take stays where it is, for the next time.
For two minutes the server keeps a result for each unique file name in memory (up to 1,000 receipts).
The poke includes those recent results even if a startup or page read took a file first. The receiver uses the
receipt whose name it wrote. A refusal and a duplicate have receipts too. The inbox is outside Parseh's tree: it never syncs, and is in no backup and no bundle.

**Links back to the sender.** An entry may carry a link back into the app that sent it (`docs/later-exchange.md`,
*Links*). In the app mode Review later also draws a custom scheme (`exreader://item/118`); the app's shell opens any
link that leaves `127.0.0.1` outside the WebView, an `http(s):` one in the browser and a custom scheme as
`Intent(ACTION_VIEW, uri)` (with nothing to open it, a toast says so).

## What a device runs

An embedded Python cannot start another program the way a computer does, and a device carries none of the tools a
computer may have (no TeX, `ffmpeg`, `ffprobe`, Whisper, `openssl`, `git`, `tailscale`, a file manager or a second
Python). This is the inventory of every `subprocess`, `Popen`, `os.system` and `shutil.which` in `serve.py`, `lib/`,
`markdown/` and `youtube/` (a0.7.1), sorted by what the app mode does with it. The launcher's limits
(`tests/app_limits.py`) write down every command a device's server ran or was refused in `limits.log`, so a new one
shows the day it is reached.

**Run in this process instead** (1C, `lib/inproc.py`): `tex2html.py` and `make_index.py` (a unit arriving by sync,
a book added, the shelf's index), `bookbuild`'s Python fallback and its `timestamp.py --from-sidecar`
(`lib/bookbuild.py`: never `sh build.sh`, never `lualatex` in the app mode), the video add's `merge_parts` and
`check_annotations` (`youtube/lib/ytpages.py`), `runtime.build_readers` (no `sh`).

**Not run in the app mode** (guarded by `appmode.on()`):

| where | what | why |
|---|---|---|
| `serve.py` `cert_names()`, `addresses()`, `_sync_where()` | `hostname -I`, `tailscale ip -4`, `tailscale status --json` | the device binds 127.0.0.1, makes no certificate and is never called: it has no address to give (fix A) |
| `lib/syncpeer.py` `_me()` | (the same, through `WHERE`) | a side that only calls gives no address when it pairs, so it no longer asks where it is (fix A) |
| `serve.py` `/books/<book>/__making/open` → `making.open_folder` | `xdg-open` / `open` | no file manager in an app: answered 404 (fix A) |
| `lib/syncjobs.py` `switches()` | a partner's jobs: `ctcalign.py`, the aligner (`_run_align`, `_run_words`), Whisper (`lib/sttjobs.py`), LaTeX (`lib/latexbatch.py`, `lib/latexdraw.py`), `bookbuild` | the device never accepts a job: `accept` is always false in the app mode (fix A), so nothing a partner asks is run here |
| `serve.py` `make_cert()`, `_openssl`, `_made_here`, `_ends_soon` | `openssl` | plain http only: no certificate is made (1A) |
| `lib/syncid.py` `_mint_openssl` | `openssl req` | the key pair is made by the `cryptography` wheel the app carries; `openssl` is only the launcher's stand-in where the computer's Python lacks it |
| `lib/updater.py` | `git`, `sh`, the installer | updating in place is refused (an app is updated by its store) |

**Reachable, and nothing is found** (`shutil.which` answers `None` on a device; the path says the tool is missing,
or the device's words say where it was made, docs/app-ui.md decision 8): `lib/audiofile.py` (`ffmpeg`, `ffprobe`: a
recording's length, a playable copy, the envelope for "by the sound"), `youtube/lib/filmkind.py` (`ffprobe`,
`ffmpeg`: a film or a sound added), `lib/timestamp.py` (`ffprobe`, `ffmpeg`'s silences), `lib/clips.py` (`ffmpeg`),
`serve.py` `have_ffmpeg()`, `lib/latexdraw.py` `compiler()` (TeX: a LaTeX block's drawing is shown, never made, on
the device), `markdown/app/server.py` (`xelatex` for a document's PDF; `kpsewhich` in `ensure_web_fonts()` at
start, after the shipped fonts are copied), `lib/latexpage.py` (`fc-list`), `lib/faultlog.py` (which TeX there is,
for a fault report), `lib/jobsrecord.py` `find_chrome()` (no Chromium among its candidates: the device never records).

**Only a computer** (no mobile page leads there; the app's frame draws no link to them, `docs/mobile.md` *In the
app mode*): `lib/launcher.py` (the Windows launcher), `lib/release.py` and `lib/guidebuild.py` (a release, the
guide), `lib/newlang.py` (Settings → Languages: `deno`, `fc-list`), `lib/getstt.py`, `lib/sttprobe.py`,
`lib/sttjobs.py` (Whisper's install, probe and runs: `pip`, `nvidia-smi`, `sysctl`, `taskkill`),
`lib/getanalysis.py` (the analyzers' worker and `pip`), `lib/lmlikelihood.py` and `lib/lmlikelihoodconfig.py`
(the language model's Python), `lib/texpackages.py` (TeX's packages: `tlmgr`, `mpm`, `kpsewhich`),
`lib/runtime.py` (the reading environment: `conda`, `pip`, a probe of another Python), `lib/jobsrecord.py`
`headless()` (a Chromium recording a tab), `lib/ownprograms.py` (what ends them all when Parseh stops: `ps`, `taskkill`), `lib/latexbatch.py`, `lib/extract_pdf.py` (`pdftotext`: a book made
from a PDF), `lib/making.py` `_finish` (a book's Finish), `markdown/exlex/exlex.py` and `markdown/exlex/envsetup.py`
(`xelatex`, a deck's PDF), `markdown/app/server.py` `main()` (`webbrowser`: the studio started on its own),
`youtube/lib/import_old_video.py` (a command-line tool), `lib/syncid.py`'s `ioreg` (macOS only).

## How to run the launcher

The launcher is internal: it lives under `tests/`, which no release carries, and no Parseh page links to it. It is
for whoever works on the app mode, to see what a device shows, check that it works, and judge it as an interface,
before the app exists.

The launcher and the gallery live in `tests/applauncher/`, out of the loop that runs every `tests/*.mjs` at a
release (neither is a suite: one waits for a person, the other takes an hour); `tests/app_launcher.mjs` is the suite.

It needs what the browser suites need: Deno, a Chromium (`CHROME_BIN`) and the Python that runs Parseh
(`PARSEH_PYTHON`), from the root of a checkout:

```bash
export CHROME_BIN=/path/to/chromium
export PARSEH_PYTHON=/path/to/python3
deno run --allow-all tests/applauncher/launch.mjs
```

That starts a **device**: Parseh's server in the app mode (the variables above, a random key, an identity the
way the app gives one), in a tree of its own under `~/.cache/parseh-tests-tmp/applauncher/run-…/`, on plain HTTP
`127.0.0.1`, under a device's limits; then a Chromium window emulating a phone held upright (touch on, an Android
WebView's user agent, its size and density), with the key put in as a cookie before the first page and the bridge's
stand-in in every page before its scripts. A second window is the **panel**. Ctrl-C, or closing the device's
window, stops everything and removes the run's folder.

The choices:

| option | what it does |
|---|---|
| `--form F` | `phone` (390×844), `phone-sideways` (844×390), `tablet` (800×1280), `tablet-sideways` (1280×800), `split` (600×900, a tablet's split screen) |
| `--tree T` | `seeded` (the default: built books in English, narrated, Persian, Arabic, Japanese, Hindi and Chinese, an Italian one never built; a video; three exercise decks; a Persian and an English document), `empty` (a fresh install), or `copy:<path>` (a copy of a tree or of a Parseh install's data: never the original) |
| `--partner` | a second install beside it, as a computer: over TLS, its job switches on (send and accept), Whisper and LaTeX as this computer has them |
| `--pair` | the partner, and the device paired with it at once by its pairing payload |
| `--no-limits` | the device's limits off |
| `--door` | a real phone or tablet let in for this run (below) |
| `--run DIR`, `--keep` | the run's folder chosen, and kept at the end (start again with the same `--run` to come back to it) |
| `--open PATH` | the first page (default `/`) |
| `--headless` | no window: the panel's address is printed, to open in any browser |

```bash
deno run --allow-all tests/applauncher/launch.mjs --form tablet-sideways --tree empty
deno run --allow-all tests/applauncher/launch.mjs --partner --pair
deno run --allow-all tests/applauncher/launch.mjs --tree copy:/path/to/a/parseh --keep --run ~/.cache/parseh-tests-tmp/applauncher/mine
```

### A device's limits

On by default. The device's server runs with a `PATH` that is a folder of its own: `sh` and the commands Android's
toybox has, linked to the computer's, and no `openssl`, TeX (`xelatex`, `lualatex`, `kpsewhich`…), `ffmpeg`,
`ffprobe`, `whisper`, `pdftotext`, `git` or Python. And a subprocess of a Python (`sys.executable` or any other) is
refused with an error naming the caller (`tests/app_limits.py`: `subprocess.Popen`, `os.system`, `os.posix_spawn`,
`os.exec*`, `os.spawn*`), since an embedded Python cannot start another. Every command the server ran, and every one
refused, is written down in `<run>/device/limits.log` and shown on the panel. What would fail on a device fails here.

One stand-in: the device's sync key pair is made by the `cryptography` wheel the app will carry. Where this
computer's Python lacks it, the computer's `openssl` is called by its full path in its place, and `limits.log` says so.

### The panel

A page of the launcher's own, never a Parseh page:

* **Form**: the five forms; the page is turned without a reload, as Android turns it (the viewport and the screen's
  orientation changed through Chromium's device emulation). The user agent stays the one the device started with.
* **Back**: `ParsehPage.onBack()` when the page has it and takes it, otherwise the history; with nothing to go back
  to, the panel says Android would close the app.
* **To the background / Back to the foreground**: `document.visibilityState` and `visibilitychange` as a paused
  WebView shows them, then `ParsehPage.onResume()`.
* **Stopped by the system**: the server killed (SIGKILL) and started again on the same tree, port and key, and the
  same page reopened — its draft expected back.
* **Keyboard up**: the viewport's height shrunk by the keyboard's share for the form (phone upright 42 %, sideways
  60 %, which leaves about 150 px; tablet upright 33 %, sideways 45 %; split 38 %), as a WebView that resizes for the
  keyboard does.
* **Notch and gesture bar**: the safe-area insets (32 px at the camera's edge, 24 px at the gesture bar), given to
  Chromium through its device emulation (`Emulation.setSafeAreaInsetsOverride`), so `env(safe-area-inset-*)` answers
  them in the page's own CSS.
* **Font scale**: Android's font scale, as a WebView's text zoom reaches a page: the default font sizes.
* **Screenshot this page in every form**: the same address opened once per form, one PNG each, in `<run>/shots/`.
* **Partner**: pair by its payload; the partner **away** (SIGSTOP: silence, as an unreachable computer gives) and
  back (SIGCONT).
* **scanCode()**: a page that asks to scan gets the payload pasted here; with a partner and nothing pasted, the
  partner's own pairing payload, as its page shows it.
* **Share into Parseh…**: a file chosen on the panel, or the sample (`tests/fixtures/later-exchange/`), handed to
  the device as the app's share receiver would hand it: written into `<run>/inbox/` (the device's
  `PARSEH_APP_INBOX`) as a `.part` and renamed, then the poke, and the answer shown as the app's toast, in the
  notifications. With the server stopped the file waits, and the toast says so.
* The bridge's calls, in order; notifications (a link in one opens it on the device); files saved or shared, which
  are written into `<run>/downloads/`; the limits' log.

### A real phone or tablet

An emulator's touch is a mouse pretending. **Open the door** on the panel (or start with `--door`): a small proxy
of the launcher's own listens on this computer's Wi-Fi address (or `--door-host` for a VPN address) for this run
only, and the panel shows a one-time link and its QR code. Opened on the phone, the link puts the launch key in as a
cookie and the mobile mode with it; a request without the key is refused at the door. The proxy rewrites the Host,
Origin and Referer to the device's loopback address, which is what the server expects of the app's own WebView. The
app mode itself binds `127.0.0.1` and nothing else; the door is the launcher's, and it shuts when the launcher ends.

On the phone the pages come over plain HTTP from another address, so its browser gives them no service worker
(that needs a secure origin) and there is no `ParsehApp`: what is judged there is touch, sizes and the feel.

### The before gallery

```bash
deno run --allow-all tests/applauncher/gallery.mjs --out .claude/a071-build/gallery-before
```

Today's mobile pages (the hub, the shelf, readers, the videos, the player, the decks, studying, the studio's library,
documents, the ⚙ sheets, what is kept, Review later, Settings and Devices), one screenshot per page per form, under a
device's limits, and an `index.html` grid with what was measured of each page. `--only hub,shelf` and
`--forms phone,split` narrow it.

### In the suites

The suites use the same setup without the window (`tests/lib/applaunch.mjs`):

```js
import { startDevice } from './lib/applaunch.mjs';
const dev = await startDevice({form: 'phone', tree: 'seeded', partner: false, limits: true, headless: true});
await dev.open('/m/books/');
await dev.turn('phone-sideways');
await dev.keyboard(true);
// dev.page, dev.calls, dev.limitsLog(), dev.queueFiles([...]) for pickFile, dev.paste(payload) for scanCode, ...
await dev.share(bytes, 'words.parseh-later.json');   // -> {toast, files, answered}: Android's share sheet, by the inbox
await dev.close();
```

`tests/app_frame.mjs` holds the app mode's frame (lane 2B) in the four forms: no switch, no install door, no worker,
no keep layer, no Anki, the walk over every link of every mobile page, the words with and without a partner, back
through `ParsehPage`, `save()` through the stand-in.

`tests/app_launcher.mjs` is the launcher's own test: a device in each form, the hub, a screenshot, the bridge's
stand-in, a turn without a reload, the keyboard, the insets, and the limits refusing a Python subprocess on a real
path of the server.

`tests/app_latency.mjs` (a0.7.3) times what a person's taps ask of the device's server while it works: idle, with
a store of big drafts, during a first sync of a computer's shelf (`tests/latency_harness.py`), and at once after a
cold start. A tap's request and a page's load must each come within 1 s, a loaded page must hold fewer than 5
requests open (Chromium gives a host 6 connections), no answer may pay Nagle's 40 ms, and Settings' summary must
answer at once, saying `pending`, while the start's walk of the shelves runs (slowed by `<tree>/walk-delay`, the
seam in `tests/app_device.py`). A request slower than 1 s gets a stack of every thread of the server
(`startDevice({threads: <file>})`, faulthandler on SIGUSR1). `LAT_MEASURE=1` measures without judging;
`LAT_SLOW=N` runs the server at about 1/N of the computer's speed (SIGSTOP/SIGCONT), `LAT_BOOKS`, `LAT_VIDEOS`
and `LAT_FILM_KIB` size the shelf.
