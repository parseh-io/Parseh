---
title: Several computers, one shelf
linkTitle: Several computers
weight: 9
description: Pairing two computers in Settings → Devices, what syncs and what does not, what happens when a thing changed on both and the diff of what was replaced, deleting on every device or on this one only, making one computer identical to another, undo for a day, jobs one computer lends another, and why sync is not a backup.
---

Each computer with Parseh installed holds its own shelf and works alone.
**Pair two of them, and they keep each other up to date**: a document you
wrote on the laptop is on the desktop the next time both are on, a book
narrated on the desktop is on the laptop. There is no server in between:
the two talk directly, peer to peer, whenever both are on and can reach
each other.

Use **Settings → Devices** on a computer or **Settings → Your computers** in the Android app.

## Pairing

On one computer, open **Settings → Devices** and press **Show a code**. A
code such as `KP4-R7M` appears, with a QR code, the addresses this computer
answers at and its fingerprint. On the other computer, open the same page,
type the code and one of the addresses under **Type a code shown on another
computer**, and press **Pair**.

- **Fifteen minutes.** The code lasts that long and is used once; **Throw
  the code away** ends it sooner.
- **The fingerprint is optional.** Typed too, it makes sure the computer you
  reach is the one whose screen you are reading.
- **A name.** Each computer has one, which its partners show; change it
  under **This computer**.
- **Remove.** It forgets a partner: from that moment the partner is
  refused, until you pair the two again. The partner is told, if it
  answers within a few seconds: its own page then says this computer
  removed it, with a button to remove it there too. If it does not
  answer, it is removed here all the same, and the page says it was not
  told.

**A copied Parseh folder is not a new computer.** A copy carries the
identity of the computer it came from, so its partners cannot tell the
two apart, and pairing the copy with the original is refused. On the
copy, open **Settings → Devices** and press **This is a copy of another
computer: give it its own identity** under **This computer**. It gets a
new identity and keeps its name. Its list of partners is emptied, because
those partners belong to the original; pair the copy with them again. The
original is not changed. When Parseh sees that its identity was made on
another machine, the page says so and offers the same button, or **It is
the same computer** if you only moved your system to a new disk. It never
changes the identity on its own.

Both computers must reach each other — the same Wi-Fi, or a VPN — through
the third door on **Settings → Network**, **Paired computers**. It lets in
only a computer paired with this one, never a browser, and it opens by
itself when you show a code or pair a computer: you need not open the Wi-Fi
door for sync. Shut it when you want this computer left alone; your partners
stay paired, **Settings → Devices** says that sync from them is paused, and it
resumes when you open the door again.

The installed Android app calls its paired computer to exchange changes in both
directions. The computer needs to be reachable from the app. A browser on another
device can also open the computer’s pages directly.
[From a phone or another computer](other-devices.md).

## Watching a sync

Open **Settings → Devices** on a computer or **Settings → Your computers** in the app.
During a sync the app’s hub shows progress too. The first sync says how many books, videos,
documents and decks this device will keep. On a large shelf, **Looking through this device’s
shelf…** means Parseh is checking what is here before comparing it with the partner.

Once the transfer starts, the bar names the item and counts how many there are, for example
*Receiving A Book Far Away · 3 of 12*. During a large recording or film it also shows the
bytes transferred. After the transfer, the line reports what changed. If the connection or
the engine stops, open Parseh again with the partner available. It keeps the files and
verified chunks already received and tells you when it resumes.

A sync is one line from its first step to its last, on both sides, and between two steps it
says what it waits for: **Getting ready to sync…**, **Waiting for the other computer…** (or
*device*), **Saving**. After a sync that was cut off, the line says **Finishing a sync cut off
earlier…** while Parseh puts the last write right; its pages open meanwhile, and the next sync
waits for it.

Each partner's row also says how its last sync ended. After a good one it says *synced today
10:42 · all received*, or what is still waiting. After one that failed it says why and when the
one before went through, for example *the last sync failed today 10:40: Unreachable: laptop did
not answer within 30 s · the one before succeeded yesterday 21:10*. The next good sync replaces
that line.

### In the app's notification

On a phone or tablet, the Android app shows what Parseh does in the background in a notification
with a bar: a sync, a file it fetches, a job a computer does for the device, and the device's own
long work — a reader being built, a book, video or backup being brought in, a speech pack,
dictionary or the word analyzers being fetched, and the tidying after a start when it takes a
while. A job on a computer says what the computer is doing, for example *drawing 2 of 5…* or
*transcribing…*, with a bar where the computer counts. The app asks whether it may show
notifications when you first pair it with a computer, and again at the first sync if you have
not answered yet; refusing them changes nothing else.

## What syncs, and what does not

Sync compares **units**, and a unit is always taken whole:

- **A studio document.** Its text, its settings and its own pictures and
  recordings, together.
- **A note** beside a book or a video.
- **A video's own edited files.** The transcript, its times, the glosses,
  the phrase notes, together — never half of one with half of the other.
- **A book's source**, all its chapters together.
- **An exercise of a deck, and a deck's options.**
- **A word of the Words door**, a pair's settings, and the sentences you
  marked bad ([Words on another device](../words/other-devices.md)).
- **A prompt and a LaTeX theme.**
- **Your personal settings**, one at a time: the theme, the levels of each
  language, the reading places.

**This computer's own settings never sync**: the zoom, the port, the network
doors, the certificate, the job switches, what it holds and its partners.
Caches, downloaded models, dictionaries and sentences never sync either:
each computer fetches its own. A computer builds its own Words practice
packs or takes one another computer built; a device in the app gets a
paired computer's; either way the sync keeps it up to date. What your own books and videos give a deck is
made on each of them, and does not sync
([Words on another device](../words/other-devices.md)).

**Pictures, recordings and built pages** are copied whole; they never
change once written, so they cannot disagree.

**Builds travel with their source.** A book's reader and its PDF, a studio
document's PDF and the drawings of its LaTeX blocks go to the other
computer with the source they were built from. A computer **without
LaTeX** — and, later, a phone — can therefore read a book, open a
document's PDF and see its drawings built elsewhere. A build is taken only
when it was made from the very source that computer has; nothing is asked.
A book this computer leaves out never brings its build either.

**Additions to a list** — a
clip added to the tray, a chunk flagged to review later, a card in the Anki
store — combine: each computer gets the other's.

**Exercise progress combines too.** Different exercises studied on the two
computers simply add up; the same exercise studied on both keeps the state
of the most recent answer. A word of the Words door does the same, and the
sentences marked bad on either are joined. A personal setting or a reading place changed on
both keeps the most recent, with no question.

## Changed on both {#the-choice}

A thing changed on **one** computer goes to the other, with no question.
Sync asks no questions at all: when a thing changed on **both** since they
last agreed, it settles it by itself. It never merges two versions.

- **The newer change wins.** The version changed last, by the time of the
  change, goes everywhere. The other one is kept for a day on the computer
  where it was replaced, and the difference is written as a **diff file**.
- **One line says so.** **Settings → Devices → Settled by sync** lists what
  sync settled, with its time — *Lesson 3 was changed here and on laptop.
  The change on laptop is newer, so it replaced this computer’s, which is
  kept for a day and as a diff file.* — with **Put this computer’s back**,
  **Read the diff** and **Dismiss**. On a device the same lines are under
  **Settings → Your computers**, with **Put this device’s back** and
  **Dismiss**; the first five are shown, and **Show all** shows the rest.
- **Asked as an editor opens.** When you open a thing in an editor — the
  studio, a video's phrase editor, an exercise's form — while another device
  that can be reached holds a newer version of it, a box says when it
  changed there and offers **Take <partner>'s version** (the version here is
  kept for a day), **Look at the difference** (the lines taking it would
  replace and bring, nothing changed) or **Keep editing this one**. It waits
  only a moment for the other devices, and opens the editor anyway when none
  answers.

**The diff file** shows the lines a newer version replaced: lines taken
out in red, lines added in green. Text gets a line-by-line diff, structured
files the fields that differ, and a picture or a recording the name of the
file put aside. It stays in **Settings → Devices → Diff files** until you
delete it. With it you can copy back by hand whatever you wanted from the
version that was replaced.

## Deleting with a paired device {#deletions}

With a paired device, deleting a book, a video, a document, a note or a deck
asks how, each choice explained under its button (the box starts on
**Cancel**, so Enter alone deletes nothing):

- **Delete on every device.** It goes to the trash here; on every paired
  device it is deleted at the next sync, with no question there, and kept
  there for a day (**Settings → Devices** can put it back).
- **Remove from this device only** (on a computer; a device in the app has
  [Leave on <computer>](#choosing) instead). It goes from this computer and stays on
  the others; this computer stops taking it, and lists it as **on
  <partner>** with a button to fetch it again. When that is not possible
  yet, the box says why under the button — *Not possible here: sync has not
  finished with it yet: sync first, then try again.*, or *… this is the only
  copy: removing it here would delete it.*

**A thing that is no longer here.** A page left open may still show a book,
a video, a document or a deck that sync has taken away since. Its delete then
says so instead of offering what cannot be done:

- **Already deleted.** *“hp1” was already deleted on bruno-kubuntu
  (yesterday 21:10).*, with one button, **OK**: the card goes. Nothing else
  happens anywhere.
- **On another device only** (removed from this computer, or never fetched).
  *“hp1” is not on this computer. It is on bruno-kubuntu.*, with **Delete on
  every device**, which deletes it there at its next sync (kept there for a
  day), and no **Remove from this device only**.

The Books page itself never keeps a card for a book that has gone: it is
written again after a sync that changed a book, and checked whenever it is
opened; a page already open is drawn again when you come back to its tab. So
are the pages of videos and of exercise decks, on a computer and on another
device.

A deck is one thing: deleted, it goes whole, its exercises and their
scheduling with it.

**Deleted on one, changed on the other: the change wins.** When a thing was
deleted on one computer while it was edited or studied on another — a deck
deleted on the laptop while you reviewed it on the desktop — it is not lost:
it comes back whole, on both, and **Settled by sync** has one line for it:
*Big came back: it was deleted here and changed on desktop, so the change
won and it is on every device again.*

A deleted thing never comes back from a partner that still had it unless it
was changed there.

### A video moved to another language {#moves}

A video whose language was [changed](../videos/video-info-and-drafts.md#language)
is not a deletion and a new video: it travels as a **move**. The partner
moves its own copy to the new language, takes only what changed (the
video's details and glosses — never its film again) and asks nothing; on
a third computer the move arrives the same way. Only a copy changed on the
partner since the two last agreed is not moved silently: the video comes
under its new language, its film found on that computer rather than sent,
and the copy under the old language is settled as above.

## Making this computer identical to another

Each partner in **Settings → Devices** has **Make this computer identical
to <partner>**. It is meant for a computer Parseh was not opened on for a
while, and for a computer just paired that holds nothing yet, which is
offered it as its first sync.

- **A summary first.** It says how many things will be replaced, added and
  deleted here, and lists this computer's own changes that will be lost.
  One button runs it.
- **It goes one way.** This computer takes the partner's state; the partner
  is not changed.
- **It touches the synced things only.** This computer's own settings, what
  it holds and its partners stay.
- **Jobs.** Jobs this computer had waiting are listed in the summary and
  cancelled.
- **Nothing lost silently.** The lost changes are written as one diff file,
  and everything it replaced is kept for a day.

## Undo for a day

Every version a sync replaced or deleted on a computer — a change that came
in, a newer version from the other side, a deletion, "make identical" — is **kept on that
computer for one day**. **Settings → Devices → Kept for a day** lists them,
each with **Put back**. Put back, a version becomes this computer's change
and syncs like any other. After a day it is gone; the diff files stay.

## While you edit

A thing open in an editor — the studio editor, a video's phrase editor, a
note, an exercise's form, a deck's options — **is not touched by sync until
the editor is closed**. Its incoming change waits; if both sides changed,
the newer wins once the editor closes. The other way round, while a
sync is writing a thing, its editor says *Sync is writing this just now* and
opens by itself a moment later.

## Out of date

A book's reader or a studio PDF records the source it was built from. When
the source has changed since — through sync or here — and no paired computer
has a build of the new source, the build is marked **Out of date** on its
page, with a button to build it again. Nothing rebuilds by itself: when the
other computer rebuilds, its build arrives at the next sync and the mark goes
by itself.

## Jobs

Heavy work — glossing with Parseh, transcribing with Whisper, building a
book, estimating or aligning times — runs on the computer you choose: this
one, or a paired one that can do it. The result comes back through sync. Two
switches in **Settings → Devices → Jobs** allow it:

- **Send heavy jobs to paired computers.** Each heavy action then lets you
  choose where it runs. While it is off nothing leaves this computer, and the
  page says that a paired one could do it, with a link to this switch.
- **Accept jobs from paired devices.** A partner's job runs here.

**Both are off on a fresh install**, and a computer with both off still
syncs. The page lists what this computer can run, and every job sent or
taken, with its state; a job not finished can be cancelled there.

### Where it runs {#where-it-runs}

**Before you press**, the page lists this computer and each paired one, with
what each has for the work. For a gloss that is its dictionaries, translators
and models, and how long it takes there, where that was measured; a computer
that has never been timed says so. One that cannot do the work says why, and one
that lacks a dictionary it could have says which: *without the Persian
dictionary in Persian*.

- **It starts on this computer**, when it can. After that it starts on the
  one you chose last for that kind of work; this computer keeps that choice
  for itself.
- **It never changes by itself.** If the computer you chose last does not
  answer, or no longer takes jobs, the page says so and leaves the choice to
  you. A job already sent waits for the computer you chose: it is never moved
  to another, and it never gives up by itself. The page says since when it
  waits, *waiting for Desk since 14:20: it does not answer*, and so does the
  list of what Parseh is doing, on every page and after a restart. **Cancel**
  ends the wait; **Choose again** takes the job back and lets you send it
  elsewhere.
- **A button with little room**, such as **build** on a book's card, asks when
  you press it: **Do it on this computer**, or **Send to <partner>**. Nothing
  starts before you answer.
- **While it works** the page says where, beside the progress: *Glossing on
  Desk — 3 of 12 sentences*. So does the list of what Parseh is doing. Afterwards
  a gloss and a transcript still say which computer made them.
- **From another device**, in the browser or in the app, the same choice is
  there, and every computer is called by its name.
- **Two computers with the same name** are told apart by the start of their
  code, *Desk (3f2a)*. Give one another name in **Settings → Devices**.
- **A quick question**, such as what a word you tap means in its sentence,
  offers no choice: a device asks the computer you last chose for glossing
  where it can, else another one, and the answer says which computer gave it.
  Neither of the two writes your sentence down in its list of jobs.

What each kind of work does:

- **Glossing with Parseh.** A stretch of a book or a video, a book or a video
  as you add it, a short text, a Dictionary entry. The glosses arrive by sync.

- **Transcribing a video.** The sound is recorded on this computer as
  always — a YouTube video's sound is the tab's, which a partner cannot
  fetch — and the recording travels to the Whisper of the computer chosen. If
  that computer does not answer, the recording stays here and you can send it to
  another one, or transcribe it here, without recording again. The
  transcript, with its word times, comes back into the add page's usual
  review ([Speech to text](../videos/adding-a-video.md#speech-to-text)).
- **A book out of date.** Its mark's **Rebuild** rebuilds that book there and
  then; where a paired computer can build it too, it asks which one.
- **A studio document's PDF.** The choice is beside **Build PDF**, and
  **Build again** on a PDF marked out of date follows it. A partner's PDF
  comes back with the source it was built from, so it is not marked out of
  date.
- **Aligning a narration.** The choice is under the recording's buttons.
- **Estimating by the sound.** The choice is beside **by the sound**. The page follows the job for as long as it
  waits, past its usual two minutes.
- **Exact word times.** On a computer that has Whisper but no aligner for the
  language, **Exact word times** can be ticked when a partner has one: the
  transcription runs here, the alignment there, and the review says where the
  times were made. If that computer does not answer, **Keep Whisper's own word
  times** goes on without it.
- **How common each meaning is.** The counts stay on the computer that makes
  them, where its own glossing reads them.
- **An AI assistant's review.** The folder is prepared on the computer you
  choose, where your assistant then works.
- **The graphics card or the CPU.** A transcription sent to a partner runs on
  what you chose here; a partner without a graphics card ready uses its
  CPU, and the review says so.
- **LaTeX drawings.** A drawing another computer made travels as a build
  (above). One that no computer has made yet shows a frame saying this
  computer cannot make it; with **Send** on, the frame has **Have a paired
  computer draw it**, which sends every such drawing of the page as one
  job, and the page shows them once they are back.

## What this computer holds

A computer holds everything by default. Under **What this computer holds**
you can leave a language out: nothing is deleted here, but this computer
stops taking it. A thing left out shows as **on <partner>**, with a button
to fetch it, and from then on it is held here again.

## What a device holds {#choosing}

A computer holds everything. A device in the Parseh app chooses.

**Asked once, at pairing.** Before anything of the library comes, the app asks
**What comes onto this device?** with the computer’s figures, for example *Desk
computer holds 41 things: 98 MB, and 352 MB more of recordings and films*, and the
room free on the device. **What I choose** brings nothing yet: the shelves show
what is on the computer, and you take what you want. **Everything** brings it all
and keeps it up to date. Either can be changed later in **Settings → What this
device holds**, and a change takes nothing away.

**Three states, the same words everywhere.** A thing is **On this device**, **On
this device, without its recordings** (a video: *without its film*), or **On Desk
computer**. A card *On Desk computer* has **Take**; a thing here has **Where it
is…** (in the shelf’s select bar, the ⚙ of its page, a deck’s ⋯, and Settings),
which says where it is and holds **Leave on Desk computer**: it frees the room
here and deletes nothing anywhere. A thing made on the device and not yet on a
computer stays: the sheet says *Only on this device*.

**Rules.** With **What I choose**, Settings has a grid of languages and kinds:
tick *Persian · Books* and every Persian book comes, now and when the computer
gains one. Exercise decks of every language are ticked to begin with. Unticking
takes nothing away. A thing outside every rule is said, not sent: the shelf shows
**1 new on Desk computer** and marks its card *New*. What the computer held when
you paired is not new.

**One list.** Settings → What this device holds lists every thing, here and on
the computer, with its state and size, the total and the room free; what is
**On Desk computer** has **Take**.

**Finding your way in a big library.** Every list of things a device can take —
the books, the videos, the studio’s documents, the exercise decks, the Words
pairs and Settings → What this device holds — has the same bar at its head:

- **Find by title or language.** Type: the list shows only what matches, as you
  type. A language’s name in English or in its own script finds its things.
- **The chips.** **Every language ▾** picks one language; in Settings,
  **Every kind ▾** picks books, videos, documents, exercise decks or Words pairs. **On this
  device**, **Without its recordings** (a video: *Without its film*) and **On Desk
  computer** show one state; tap the chip again to show them all. **3 new on Desk
  computer** shows what came onto the computer since you last looked. Each chip
  says how many it would show.
- **Grouped by language.** Each language is a heading with its counts (*2 here ·
  14 on Desk computer*); a long list starts folded, and a tap on a heading opens
  or shuts it. A search or a filter opens the groups where it finds something.
  **Show all** clears the search and the chips.
- **Kept.** Open a thing, go back: the list is as you left it, the same search,
  chips and open groups, at the same place.
- **Still under your finger.** A list appears once what is here and what is on the
  computer are in order, and nothing in it moves by itself after that. If that takes
  longer than two seconds, what is on this device appears as it is, and a line under
  the list, *31 books more on Desk computer*, brings in the rest when you press **Show**.
- **Take all, in the studio.** Under the bar, **Take all 37 shown · 12 MB** takes
  every document the search and the chips show that is still on the computer.
  It says the count and the size, and the room left on the device, before
  anything is fetched. Its bar has **Stop** and **Start again**, and a download
  cut by closing the app goes on when Parseh starts again.

**From the computer.** Settings → Devices says what each device holds (*holds 12
of 41 · 230 MB*) and has **Also on <device>…**: what you tick there is taken
by the device at its next sync.

On a device the delete box only deletes (**Delete on every device**); to make
room without deleting, use **Where it is → Leave on Desk computer**. The
browser’s **Kept on this phone** is something else: a copy of pages kept in a
browser for when the computer is away ([Mobile mode](mobile-mode.md)).

## Sync is not a backup

**A deletion on every device travels to every paired computer.** A mistake
synced is a mistake on both. Keep backups as before — **Settings →
Backups** and each shelf's own Backup button ([Backups](backups.md)): a
backup is a copy that nothing changes afterwards, which sync is not.
