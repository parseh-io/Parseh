# a0.7.1 app mode — an independent UI/UX review

Branch reviewed: `a071-integration` at `445382e` (worktree `a071-ux`, same commit). Reviewed 2026-11-27.

How: the launcher's device (`tests/applaunch.mjs`, app mode, a device's limits on, seeded tree) paired with a real
partner install, driven by touch in headless Chromium at five forms: phone 390×844, **large phone 430×932**, phone
sideways 844×390, tablet upright 800×1280, tablet sideways 1280×800. Light and dark; Persian, Arabic, Japanese and
English content. 435 screenshots in this folder (`sweep/` every page × four forms with `measure.json`; `scenes/` the
sheets, edit modes, select modes and flows; `dark/`, `large/`, `p/` single probes). The scripts are in `tools/`
(not part of Parseh). Paths below are relative to this file.

*In the repository copy only the shots this report cites are kept, scaled to CSS pixels with 256 colours (1.8 MB);
the full set (174 MB, full size, with the whole-page shots) is in the main checkout's `.claude/a071-build/ux-review/`,
as is `../gallery-before/`.*

---

## Verdict

The app mode is **close, and it is coherent where it was designed as a whole** (the add flows, Settings, the kit's
sheets and select bars, the edit bands). It is **weakest where an old page and the new kit meet**: the old pages
kept their own top bars, sheets and widths, so the same thing looks and acts differently from page to page, and in
one place the two collide outright.

* **One blocker: studying and cramming show no card in the app mode, in every form.** The studio has used a class
  `dk-sheet` on its study card since the first commit; the device kit uses the same name for its sheets
  (`position:fixed`, off screen until opened). Nothing in the suites looks at the study page in the app mode.
* **Seven faults a person meets in the first minutes**: unreadable exercise rows and a white editor in the dark
  theme; a Persian document's title cut at the edge (part one's own fault 7, still there); the Persian source in the
  editor scrambling every line of Latin markup; a book that arrived without its reader is a dead card; the video's
  "have the computer make the transcript" promises and then refuses; the shelves' select bars offer different
  actions on each shelf.
* **The organisation problem behind most of the rest**: there is no single top bar. Seven surfaces have seven ways
  back (brand only, پ + ▤, پ + ‹ Library, ‹ Decks, ‹, ←, a "‹ Settings" link inside the page), the reader's and the
  player's bars wrap to two rows on a phone, and the old ⚙ sheet is still a centred tray on a tablet. One bar
  pattern, built once in the kit, fixes most of section B below at once.

What is good and should be kept: the hub's doors; the add flows' first steps (one question, big cards); Settings'
list beside the open section on a tablet; the edit band (*Editing · tap a chunk* … *Done*), which makes the mode
unmistakable; the kit's side sheet for a chunk on a tablet; the study rail on a sideways phone; the Devices page's
plain sync choices.

**Not verified by me** (say so before building on it): the keyboard states (my keyboard shots acted on the
launcher's other page, so I discarded them; the rule suite covers 3.2), real TalkBack (I read names and focus by
script only), sepia, font scale 2.0 with zoom 200 %, the split form (part one covered it), a real device's fingers,
the jobs end to end, the streamed film.

---

## Findings by surface

Severity: **blocker** = a main task cannot be done; **major** = a main task is slowed, confused or wrong-looking for
most people; **minor** = friction or polish. "Decision" quotes `docs/app-ui.md` where a proposal touches one; those
are owner questions (last section). Lane letters refer to "Build lanes" below.

### A. Decks and studying

**A1 — Studying and cramming show no card (blocker, everyone who studies).**
`scenes/study--phone.png`, `scenes/study-answer--phone.png`, `scenes/study-answer--tablet-sideways.png`, all four
forms in `sweep/study-en--*.png`; before a0.7.1: `../gallery-before/study--phone.png`.
The card is drawn inside `<article id="study-stage" class="sheet dk-sheet">` (`markdown/app/templates/study.html:58`,
same in `cram.html:57`, `export_deck.html:40`). `lib/devkit.css:134` styles every `.dk-sheet` as a fixed sheet
parked below the screen; in the app mode the kit's CSS loads, so the card sits at y = 849–1146 on an 844-px screen
and the page does not scroll. *Show answer*, the grades and *Next* still work — blind.
Eight more class names are shared by the kit and the pre-a0.7.1 studio: `dk-current dk-done dk-grip dk-held
dk-label dk-now dk-off dk-row`.
*Proposal:* the kit draws a mark on what it makes (`data-dk` or a `dkit-` prefix for the nine shared names) and its
rules require it; `tests/app_exercises.mjs` gains "the card is on the screen while studying and cramming, in every
form" (fails today). No decision touched. **Lane A.**

**A2 — Exercise rows unreadable in the dark theme (major).** `dark/deck-en--phone.png`, `p/large.png` (last column).
The deck page's rows (`.ad-exc`, 3C) keep a white card under the dark theme's text: rgb(219,205,210) on white,
about 1.4 : 1. *Proposal:* the rows take the theme's card colour. **Lane B.**

**A3 — "To study 5 · 0 · 0" (minor).** `sweep/full--decks--phone.png`, `scenes/study--phone.png`. Three bare numbers on
the shelf and in the study bar; the deck page says the same in words (*5 new · 0 learning · 0 review*).
*Proposal:* the words everywhere (*5 new · 0 learning · 0 due*), the numbers kept only where space forces it, with
their names for TalkBack. **Lane F.**

**A4 — The select bar wraps and its primary action is live with nothing selected (minor).**
`scenes/deck-select--phone.png`. *0 selected · Cram · Move… · Delete · More* then *Done* on a second row; *Cram* is
the filled button at 0. *Proposal:* *Done* at the start, the actions after it in one row (the rest in *More*), all
disabled at 0. **Lane F.**

**A5 — The type picker speaks the computer's names (minor).** `scenes/deck-new-ex--phone.png`: *Embedded vocabulary
flashcard*, *Embedded opposites flashcard*, *Embedded Jolly flashcard*. *Proposal:* *Vocabulary card*, *Opposites
card*, *Two-field card*; the grouping (decision 7 of 3C) stays. **Lane F.**

**A6 — The deck page's *+ Exercise* floats on a tablet (minor).** `p/tablet-up.png` (deck-en). The shelves put Add
beside the title on a tablet ("tablet upright and sideways: a button beside the shelf's title … no floating
button"); the deck page does not. *Proposal:* the same rule. **Lane F.**

### B. Every page's top bar, and getting back (the organisation finding)

**B1 — Seven ways back, none the same (major, everyone, every page).**
| page | what is at the top left | shot |
|---|---|---|
| hub, shelves, Review later, Settings | the brand (to the hub) | `sweep/books--phone.png` |
| reader, player | ✎, پ (hub), ▤ (its shelf) | `sweep/reader-fa--phone.png` |
| document | پ, ‹ (Library) | `sweep/doc-fa--phone.png` |
| deck | ‹ (Decks) | `sweep/deck-en--phone.png` |
| study | ‹ | `scenes/study--phone.png` |
| editor, add flows | ← | `sweep/edit-fa--phone.png`, `scenes/add-video-steps--phone.png` |
| a Settings section | brand, then a "‹ Settings" link inside the page | `scenes/settings-reading--phone.png` |

A person cannot learn where "back" is; on Android the system back works, but the bar's way out is part of "where
am I". *Proposal:* **one app bar, a kit piece** (`Devkit.bar`): `←` to the parent (named for TalkBack: *Back to
Books*) · the page's title · at most two page actions · ⚙. The brand only on the hub. Every app-mode page uses it.
**Lane C.** Owner question 1.

**B2 — The reader's and the player's bars wrap to two rows on a phone (major).**
`sweep/reader-fa--phone.png` (7 buttons, ~128 px), `sweep/player--phone.png` (title squeezed between icons, ⚙ on a
second row; still two rows on the large phone: `p/large.png`). Part one, rule: "The bar must fit 390 px in one row."
In it: ✎ first (the most prominent place, for the rarest action), two homes (پ the hub, ▤ "all books" — a glyph
nobody reads), *Aa* which opens the ⚙ sheet at *Text* (a second button into the same sheet), ⚙, ?. The player's ▤ is
named *": all its videos"* (empty channel name); the contents is named *"jump to a paragraph (C)"* (a keyboard
hint, against decision 8).
*Proposal* (with B1): `←` (its shelf) · ☰ contents · title · ✎ · ⚙; *Aa* goes (it is the ⚙ sheet's *Text* row);
the hub is one tap from the shelf. Decision 1 of 3E is kept: "Editing is entered by a ✎ Edit switch in the top
bar" — it stays in the bar, at the end beside ⚙. **Lane C.** Owner question 1.

**B3 — The theme button "○" in every bar (minor).** `sweep/hub--phone.png`. A bare circle (its name is good: *theme:
light — tap for dark*); the same choice is in ⚙ → *Colours* and Settings → *Languages and look*. It takes a bar slot
B1 needs. *Proposal:* out of the bars in the app mode. **Lane C.** Owner question 1.

**B4 — The document's tools take three rows (major on a phone, worse sideways).** `sweep/doc-fa--phone.png` (bar +
*Contents · Glosses* + *Linked from (0) · ⋯ · Aa*: ~200 of 844 px before the title),
`p/phone-side.png` (doc-fa: bar, tools and a hint row, ~130 of 390 px). *Glosses* is drawn disabled and *Linked from
(0)* is a button for nothing. Part one already concluded: "the document's tools go into one row and a *More*
sheet". *Proposal:* the app bar (B1) + one row: *Contents* · *Glosses* (only when the document has them) · *⋯*
(Linked from, only when there are links; PDF; Make a copy). **Lane C.**

**B5 — The page ⚙ sheet is still a tray in the middle of a tablet (major on tablets).**
`scenes/reader-gear--tablet-sideways.png` (a 560-px bottom tray centred on 1280 px, over the text). Part one, top
eight, 2: "Every sheet is a bottom sheet at most 560 px wide, also on a tablet"; §2's table: "side sheet,
400–480 px, the page still usable beside it". The kit's sheets do this; `lib/pagesettings.css` (`.pg-sheet`) does
not. *Proposal:* in the app mode the ⚙ sheet opens as the kit's side sheet on `medium`, `wide` and `short`.
**Lane D.**

### C. The reader and the player, and their edit modes

**C1 — A Persian book's side sheet hides the chunk being edited (major on tablets, every right-to-left book).**
`scenes/reader-edit-sheet--tablet-sideways.png`: the chunk sheet at the right covers the right-aligned start of
every line, including the chunk just tapped; the text under it is cut, not moved.
Decision 4 (part one): "**Side sheets on the right**, also in a Persian or Arabic book, since the interface around
it is in the interface language." *Proposal* (keeps the decision): while a side sheet is open the reading column
narrows to the space beside it (§2: "the page still usable beside it") and the marked chunk is scrolled into view.
**Lane E.** Owner question 5.

**C2 — The book's vocabulary is edited as LaTeX (major for anyone but the owner).**
`scenes/reader-edit-sheet--phone.png`: *Vocabulary* `\dw{جا}{jā} place, \nobreak+\,ezafe \textit{-ye}`; the
*＋ word / ＋ verb* buttons add more of it. The player's sheet edits the same fact without macros.
Decision 4 of 3E: "**The words themselves are editable as on a computer** … with the computer's *need not
reproduce* box and the same checks". That decision is about the words, not the vocabulary, but its spirit is "as on
a computer". *Proposal:* the vocabulary as rows (word · transliteration · meaning, each row ✎ and ×, *＋ word* adds a
row), written back as the same macros; the source itself behind *More → Edit the source*. **Lane E.** Owner question 4.

**C3 — The two edit bands are mirror images (minor).** `scenes/reader-edit--phone.png` (⋯ left, *Done* right) and
`scenes/player-edit--phone.png` (*Done* left, ✱ 0 and ⋯ right). Same mode, same words. *✱ 0* is a button for no notes.
*Proposal:* one band from the kit: *Done ✓* at the end (thumb side), ⋯ before it; *✱* only when there are notes
(decision 7 of 3E keeps ✱ in the band). **Lane E.**

**C4 — The contents' small targets (major for a dense book).** `scenes/reader-toc--phone.png`: *fold all* / *open all*
58×28, ▾ 22×22, × 34×41, no larger hit area (checked by touching 8 px outside each). Decision 7: "One size for
every target: 48 px … the contents gets taller rows rather than smaller ones." The rule suite walks the kit's sheets,
not this one. *Proposal:* 48-px rows and buttons, and the play controls hidden while the contents is open; the rule
suite walks the contents. **Lane D.**

**C5 — A book that arrived without its reader is a dead card (major for a device that syncs).**
`sweep/books--tablet-sideways.png` (*A Book Far Away*, *Il pezzo di legno*: "Its reader has not been built yet: a
book is built on bruno-kubuntu."). The card is a `div` with no action; tapping does nothing. 4B built *Have
<partner> build it* only in the add flow's last step. *Proposal:* the card opens a sheet: *Have <partner> build it*
(the `book-build` job, its waiting state on the card) · *Remove from this device*; with no capable partner, the
sentence says what the device cannot do. **Lane F.**

### D. The shelves

**D1 — Each shelf's select mode offers something else (major: a person can delete a video everywhere when they
wanted room).** `p/books-hold.png` (Remove only), `p/channel-hold.png` (videos: Delete only), decks and studio library
(Remove only, read from the bar). 4A decision 6: "**Remove from this device** is offered on the shelves too: hold →
select → *Remove from this device*". 3E decision 8: delete a video "from the videos' shelf, where a hold on a card
enters the select mode with *Delete*". So the videos shelf breaks 4A's decision, and the other three lack a delete
the videos have. *Proposal:* one select bar on all four shelves: *Remove from this device* (when a partner holds
it) · *Delete…* (asks, to the bin, *Put back* 30 days), neither filled red; *Done* first. **Lane F.** Owner question 2.

**D2 — The videos shelf opens on channels (minor–major).** `sweep/full--videos--phone.png`: *Another channel far
away · 1 video*, *Unknown channel · 2 videos*. Two taps to any video; "Unknown channel" is the shelf's own word for
"no channel". *Proposal:* the videos themselves, under their channel as a heading (like books under their language);
a channel's page stays for a channel's whole list. **Lane F.** Owner question 3.

**D3 — Headings, Add buttons and chips differ from shelf to shelf (minor).** Books and Videos: a bold sans title;
Exercises: a serif *Exercise decks*; the studio's library: no title (`sweep/full--studio--phone.png`). Add reads *+ Add*,
*+ New*, *+ Exercise*, *+ Add a book*. The chips scroll off the edge on the books and hub, wrap on the decks, and are
28 px in the library. *Proposal:* the shelf head from the kit: title, chips in one scrolling row with a fade at the
edge, Add with the same words (*+ Add* on a phone, *+ Add a book / video / document / deck* beside the title on a
tablet). **Lane F.**

**D4 — The studio's library starts with three rows of search controls (minor).** `sweep/full--studio--phone.png`:
search field, *search in text too* (a 13-px checkbox), a sort select, then the chips; each card ends with
*updated 2026-11-27 00:23 · created 2026-11-27 00:23*. *Proposal:* a 🔍 in the head opening the field (with the two
options under it); one date (*changed 3 h ago*). **Lane F.**

### E. Adding

**E1 — The transcript step promises a computer that then refuses (major).** `p/addv-4.png`, `p/addv-sendsheet.png`.
Step 4 offers *Have bruno-kubuntu make it — It records or transcribes the video with Whisper*; tapped, the sheet says
"No paired computer can do this now: bruno-kubuntu — it has no speech to text installed." Above it, a 300-px empty
box and the advice "On a phone … a .srt or .vtt file is the easier way" (a person on a phone rarely has one; on a
tablet it says "phone").
*Proposal:* with a partner that can, its card first and the paste box as the second way; with none, the card
greyed with the reason, as *Fetch* is when the partner is away. "Whisper" → "speech to text". 4B decision 6 ("the
add flow waits at the transcript step") is kept. **Lane G.** Owner question 6.

**E2 — A choice step needs a choice and *Next*; step 1 shows a dead *Back* (minor).** `scenes/add-video-steps--phone.png`.
And the count changes under the person: *1 / 5* then *2 / 6*. *Proposal:* a tap on a choice card goes on; *Back*
hidden on the first step; the count named by the step (*Step 2 · The address*) or fixed once the path is known.
The brief's rule "steps on a phone (one thing per screen, the next button low)" still holds for steps with fields.
**Lane G.** Owner question 7.

**E3 — The languages step lists every language twice (minor).** `p/addv-2.png` → step 3: 12 + 19 buttons.
*Proposal:* this device's languages first (the shelf's), the rest under *More languages*. **Lane G.**

### F. The editor

**F1 — Persian source scrambles its Latin lines (major for every right-to-left document).**
`scenes/editor-fa-kb--phone.png`, `scenes/editor-fa-kb--tablet-sideways.png`: *title:* shows as "سلام و احوالپرسی :title",
`:::exercise single-choice` as "exercise single-choice:::", `- [x] thank you` as "thank you [x] -". The textarea is
`dir=rtl`, `unicode-bidi: isolate`. Rule 3.10: "each line in its own direction (`dir="auto"` per line where the
field allows, `unicode-bidi: plaintext`)". *Proposal:* `unicode-bidi: plaintext` on the field in the app mode (each
line takes its first strong letter's direction); *⇄ Written right to left* in ⋯ stays for the rare override. **Lane H.**

**F2 — The editor stays light in the dark theme (major at night).** `dark/edit-en--phone.png`: body rgb(243,239,241),
the field white. *Proposal:* the editor takes the theme. **Lane B.**

**F3 — The insert row's glyphs (minor).** `scenes/editor-en-kb--phone.png`: ↺ · [tl] · ● · [^] · ZWNJ · ⋯. Decision 1
of 3D fixed the row's content: "↺ undo · [tl] · ● colour · [^] footnote · ZWNJ … · ⋯ More". *[tl]*, *[^]* and *ZWNJ*
mean nothing to a learner. *Proposal:* the same buttons with a small word under the glyph (*Undo · Translit ·
Colour · Note · ZWNJ*), 48 px kept. **Lane H.** Owner question 8.

**F4 — Two bars of tools on a phone (minor).** `sweep/edit-fa--phone.png`: ← title Save, then Preview · Layout · ＋ · ⋯.
*Preview* and *Layout* overlap (Layout's *one at a time* is what Preview toggles). *Proposal:* with the app bar
(B1): ← · title · Preview/Text toggle · Save; *Layout*, ＋ and the rest in ⋯. Decision 2 of 3D (the layout switch on
every form) is kept, one tap deeper. **Lane C.** Owner question 1.

**F5 — "Live preview · rendered 00:34:27" (minor).** `scenes/editor-fa-kb--tablet-sideways.png`. A computer's words.
*Proposal:* *Preview*, and the time only when it is stale. **Lane H.**

### G. The document page

**G1 — The Persian title is cut at the right edge (major; part one's fault 7 still there).** `sweep/doc-fa--phone.png`,
`p/large.png` (also at 430 px). Measured: the `h1` is 386 px of content in a 326-px box, and the page's layout
viewport grows to 418 px. Rule 3.10: "Long words and long titles **wrap**, never cut". The kit's test checks a
sample title, not this page. *Proposal:* the title wraps (and shrinks a step on `narrow`); `tests/app_rules.mjs`
checks every page's `h1` (scrollWidth = clientWidth, innerWidth = the form's). **Lane C** (with B4).

**G2 — *Check exercises* is 31 px high (minor).** `sweep/doc-fa--phone.png`. **Lane C.**

### H. Settings, and how sync is explained

**H1 — Two "free" numbers for one device (major for trust).** `p/tablet-up.png` (settings-holds): the list says
*242.1 GB free on this device* (the server's disk), the open section *17.2 GB free on this device*
(`ParsehApp.freeSpace()`). On a device these may differ too (app storage vs. the volume). *Proposal:* one source,
the bridge's when there, the server's otherwise, said once (in *What this device holds*); the list's subtitle says
what it holds: *14 MB here · 17 GB free*. **Lane I.**

**H2 — The words of sync and jobs (minor).** Devices: "The computers this device keeps one shelf with. This device
calls them; they never call it." (the second sentence is the mechanism, not something a person can use);
*Jobs* is a computer's word for "work a computer does for you"; About says *the app launcher* (launcher only).
*Proposal:* *Your computers* (section) — "Your books, videos, documents and decks stay the same here and on these
computers. Parseh brings them up to date when it opens and when you tap *Sync now*." *Jobs* → *Work sent to a
computer*. **Lane I.** Owner question 9.

**H3 — Reading help is one long list (minor).** `scenes/settings-reading--phone.png`: every language × 3–4 downloads,
many "size unknown". *Proposal:* this device's languages first, each folded to one row (*Persian · 3 of 3 · 73 MB*),
the others under *Other languages*. **Lane I.**

**H4 — The tablet's bar does not line up with Settings' panes (minor).** `sweep/settings-devices--tablet-sideways.png`:
the bar's contents sit in the centred 1180-px column, the panes run edge to edge. Goes with B1. **Lane C.**

### I. Small things across pages

* The channel page's *‹ all channels* is browser blue (`p/channel-hold.png`). **Lane F.**
* The floating *+ Add* peeks out behind the select bar (`p/channel-hold.png`). **Lane F.**
* The hub's *Studio* door says "Notes on the language, to read"; in the app it is also where documents are written:
  *Documents you read and write*. **Lane F.**

Accessibility notes (checked by script): every visible control on the first screens has a name; the kit's sheets take
the focus and give it back to the button that opened them (deck ⋯: back → focus on *The deck: rename, options,
export, delete*); the page ⚙ sheet pushes a history entry, so Android's back closes it (I first suspected it did
not; it does). Names to mend: B2's two.

---

## The pages as a whole: before and after

### Phone, before

```
Hub ─┬─ Books ──────── reader ─┬─ ⚙ sheet (tray)      top bar: ✎ پ ▤ ☰ Aa ⚙ ?  (2 rows)
     │   (hold: Remove)        ├─ ☰ contents           ✎ → edit band (⋯ … Done)
     │                         └─ dead card: book not built
     ├─ Videos ── channel ──── player                  top bar: ✎ پ ▤ title Aa ? ⚙ (2 rows)
     │   (hold: Delete)                                ✎ → edit band (Done … ✱ 0 ⋯)
     ├─ Studio library ─ document ─ editor             bar: پ ‹ ✎ ○ ⚙ ? + 2 rows of tools / ← title Save + 1 row
     │   (hold: Remove)
     ├─ Exercises ─ deck ─┬─ study (card invisible)    bar: ‹ title ⋯ ○ ⚙ ?
     │   (hold: Remove)   └─ exercise form
     ├─ Review later
     ├─ Settings ── section ("‹ Settings" link in page)
     └─ Guide
Add: a floating + on each shelf → add flow (← … ⋯, Back/Next)
```

### Phone, after

```
Hub (brand, doors, Settings door) ── the only page with the brand
 ├─ Books ───────── reader        [← Books] [☰] title [✎] [⚙]
 │   select: Remove · Delete…      unbuilt card → sheet: Have <partner> build it · Remove
 ├─ Videos (videos under channel headings) ── player   [← Videos] title [✎] [⚙]
 │   select: Remove · Delete…
 ├─ Documents (library) ── document [← Documents] title [✎] [⚙], one row: Contents · Glosses · ⋯
 │   select: Remove · Delete…          └─ editor [← document] title [Preview] [Save], ⋯ holds Layout
 ├─ Exercises ── deck [← Exercises] title [⋯] [⚙] ── study [← deck] (card on screen)
 │   select: Remove · Delete…
 ├─ Review later
 ├─ Settings ── section [← Settings] title
 └─ Guide
Every bar: ← parent · title · ≤ 2 actions · ⚙. No theme button, no Aa (both in ⚙). Same select bar everywhere.
Every edit band: ⋯ · words · Done (thumb side).
```

Two taps or fewer: every page is reachable from the hub in two taps except a video (hub → Videos → video, now two
instead of three) and the editor (hub → Documents → document → ✎, three; unchanged and acceptable, since editing
starts from what one is reading).

### Tablet, before → after

```
before                                              after
shelves: 2/3 columns (good)                         same; head from the kit (title, chips, Add beside)
reader/player ⚙: a 560-px tray, centred             ⚙: the kit's side sheet, 400–480 px
reader edit sheet: side sheet OVER the text          side sheet BESIDE the text (column narrows), chunk in view
contents: side sheet (good), 22–34-px buttons        same sheet, 48-px rows
Settings: list + section panes (good), bar misaligned   bar spans the panes
deck: two panes (decided)                           same
editor: side by side on sideways (decided)          same, bar from the kit
study: card invisible                               card on screen, answer buttons beside it (part one)
```

---

## Build lanes

Each lane names its files; lanes marked **∥** touch no file another lane touches and can run in parallel.

| lane | items | files (main) | runs |
|---|---|---|---|
| **A** kit namespace | A1 | `lib/devkit.css`, `lib/devkit.js` (the mark), `tests/app_exercises.mjs` | **∥ first, alone: a blocker** |
| **B** dark theme | A2, F2 | the deck page's app CSS (`.ad-exc`), the editor's app CSS | ∥ |
| **C** the app bar | B1–B4, F4, G1, G2, H4 | `lib/devkit.js/.css` (new `Devkit.bar`, after A), `lib/parseh.js`, `lib/mobile.css`, the reader/player/document/deck/editor/settings heads, `tests/app_rules.mjs` | after A (same kit files); after the owner's question 1 |
| **D** old sheets on tablets | B5, C4 | `lib/pagesettings.css/.js`, the reader's contents CSS | ∥ |
| **E** edit modes | C1, C2, C3 | `lib/appmedia.js/.css`, `tests/app_media_edit.mjs` | ∥ (after questions 4, 5) |
| **F** shelves | A3–A6, C5, D1–D4, I | `lib/appshelf.js/.css`, `lib/mobile.py` (cards), the decks' and library's app scripts | ∥ (after questions 2, 3) |
| **G** add flows | E1–E3 | `lib/addflow/*.html`, the add flows' script | ∥ (after questions 6, 7) |
| **H** editor | F1, F3, F5 | the editor's app script/CSS | ∥ with all but B (B touches only the editor's colours: merge B first or give both to H) |
| **I** Settings | H1–H3 | `lib/appsettings.py/.js/.css` | ∥ (wording after question 9) |

A is small and should go first, alone, whatever the answers. C is the largest and the only one that touches many
pages; the others do not wait for it, but C's bar must be merged before anyone re-shoots "after" screens.

---

## Questions for the owner

Each with my recommendation first. Where a proposal touches a "Decided with the owner" block, the decision is quoted.

**1. One app bar on every page (B1–B4, F4).** `←` to the parent · title · at most two actions · ⚙. On the reader and
the player: `←` · ☰ · title · ✎ · ⚙ — *Aa* goes (it is ⚙'s *Text*), the theme "○" goes from the bars (⚙ → *Colours*,
Settings → *Languages and look*), the two homes become one `←` to the shelf (the hub is one more tap). On the
editor, *Layout* moves into ⋯. 3E decision 1 is kept: "Editing is entered by a *✎ Edit* switch in the top bar" (it
moves to the end, beside ⚙). 3D decision 2 is kept in content: "A layout switch in the editor's bar offers *One at a
time*, *Side by side* and *Stacked*" — **this moves it from the bar into ⋯**, so it does touch that decision.
* **Recommended:** all of it.
* Alternative a: the one bar, but *Layout* stays in the editor's bar (3D decision 2 untouched).
* Alternative b: keep each page's bar; only fit the reader's and player's in one row by dropping *Aa* and "○".
* Where does "?" (*explain the buttons*) go? **Recommended:** a row at the end of the ⚙ sheet, beside *The guide to
  this page*; alternative: it stays in the bar as a third action.

**2. One select bar on every shelf (D1).** *Remove from this device* (when a partner holds it) and *Delete…* (to the
bin, *Put back* for 30 days) on books, videos, documents and decks alike. 4A decision 6: "*Remove from this device*
is offered on the shelves too: hold → select → *Remove from this device*"; 3E decision 8: "from the videos' shelf,
where a hold on a card enters the select mode with *Delete*". This adds *Delete* to three shelves.
* **Recommended:** both actions on every shelf, neither filled red.
* Alternative a: only mend the videos shelf (add *Remove*); deleting a book, a document or a deck stays on its own page.
* Alternative b: *Remove* only on every shelf, *Delete* only on a thing's own page (this undoes 3E decision 8's
  shelf half).

**3. The videos shelf shows the videos (D2)**, under their channel as a heading, as books are under their language.
* **Recommended:** yes; a channel's own page stays.
* Alternative: keep channel cards, but open straight on the videos when there is one channel.

**4. The book's vocabulary as rows, not LaTeX (C2).** 3E decision 4: "The words themselves are editable as on a
computer … with the computer's *need not reproduce* box and the same checks against the transcript (or the book's
source) that the computer makes."
* **Recommended:** rows (word · transliteration · meaning), the macros written back unchanged, the raw source behind
  *More → Edit the source*.
* Alternative: keep the source field, add a rendered preview of it under the field.

**5. A right-to-left book and the side sheet on a tablet (C1).** Part one, decision 4: "**Side sheets on the
right**, also in a Persian or Arabic book … (The other way: on the left whenever the interface language is right to
left.)"
* **Recommended:** keep the sheet on the right; the reading column narrows beside it and the marked chunk is
  scrolled into view. No change to the decision.
* Alternative a: the sheet on the left when the *book* is right to left (changes the decision).
* Alternative b: a bottom sheet (half height) for a right-to-left book on a tablet.

**6. The transcript step puts the computer first (E1)** when a paired computer can make the transcript, and greys
its card with the reason when none can.
* **Recommended:** yes.
* Alternative: keep the order; only grey the card with the reason.

**7. A tap on a choice goes on (E2).** On the add flows' choice steps a card is the answer: tapped, the next step
comes; *Next* stays for steps with fields. The brief: "steps on a phone (one thing per screen, the next button low)".
* **Recommended:** yes (one tap instead of two; the choice is shown on the next step's head and *Back* changes it).
* Alternative: keep select-then-*Next* everywhere.

**8. Words under the insert row's glyphs (F3).** 3D decision 1: "The insert row is ↺ undo · [tl] · ● colour · [^]
footnote · ZWNJ (« » outside Persian documents) · ⋯ More."
* **Recommended:** the same buttons, each with a small word under its glyph.
* Alternative a: glyphs only, a first-time hint naming them once.
* Alternative b: as built.

**9. The words of sync (H2).** Settings' *Devices* → *Your computers*, with one sentence of what it does for the
person; *Jobs* → *Work sent to a computer*.
* **Recommended:** yes, both.
* Alternative: keep the section names; only replace "This device calls them; they never call it." with the
  sentence.

Not asked, because they mend agreed rules or plain faults: A1, A2, A4–A6, B5, C3, C4, C5, D3, D4, E3, F1, F2, F5,
G1, G2, H1, H3, H4 and section I. I will build those once you say go, lane A first.
