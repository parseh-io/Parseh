# Parseh on a device: the interface

This is the design of Parseh's pages inside the app (the app mode, `docs/app.md`). It has two parts.

* **Part one** (this text): how today's mobile pages fare on a phone and a tablet, held both ways; the four forms
  a page must serve; the rules every page keeps; what the shared kit must give; and the questions only the owner
  can answer.
* **Part two**: one section per surface, each written and agreed just before that surface is built.

Nothing here applies with the app mode off. The phone's browser on a computer and the installed web app stay as
`docs/mobile.md` describes them.

---

# Part one — the evaluation and the rules

## 1. Today's pages, judged

### How this was judged

The launcher's "before" gallery (`tests/applauncher/gallery.mjs`, kept in `.claude/a071-build/gallery-before/`)
opened 23 of today's mobile pages in five forms, under a device's limits, with a seeded tree: 115 screenshots, plus
a whole-page shot of each. For every screen it measured three things: a page error, a sideways scroll, and the
number of links, buttons and fields on the first screen that are under 48 px wide or high.

| form | size (CSS px) | targets under 48 px, all 23 pages |
|---|---|---|
| phone, upright | 390 × 844 | 40 |
| phone, sideways | 844 × 390 | 32 |
| tablet, upright | 800 × 1280 | 60 |
| tablet, sideways | 1280 × 800 | 46 |
| tablet, split screen | 600 × 900 | 48 |

* **No page error and no sideways scroll in any of the 115.** Today's pages do not break on a device.
* **Small targets on 15 of the 23 pages.** They are never the main buttons. They are the second-rank controls:
  "fold all", a sheet's ×, a checkbox, a chip such as "Hide transliterations", the speed chip "1×", the grip under
  a video. The tablet counts are higher because more of the page is on the first screen, not because the tablet is
  worse.
* **The real faults are not in the numbers.** They are in how space is used (a narrow column in the middle of a
  wide screen, bars that eat a sideways phone), in sheets that are always bottom sheets, and in words written for a
  mouse and a computer.
* The gallery was taken before the pages carried the app mode's mark (`data-app` is empty in every cell). So it
  shows exactly today's pages, with their Browser | Mobile switch, their keep and offline layer and their install
  door. 2B removes those in the app mode; they are noted below only where they take space.
* One limit of the measure: it counts links inside running text (the licences page has 11 on a tablet), and it
  misses text that is cut off when the page hides the overflow (the Persian title below). Part one's tests
  (section 3) fix both.

The contact sheet `.claude/a071-build/gallery-before/evaluation.html` (not in the repository) shows each finding
beside its screenshots.

### The hub and the shelves

Pages: the hub `/`, the books `/m/books/`, the videos `/m/videos/`, the decks `/exercises/`, the studio's library
`/studio/`.

What works:

* One column of cards on a phone, two from 600 px wide. 0 small targets on the hub, the books and the videos, in
  every form.
* A phone held sideways already shrinks the brand and the headings (`lib/mobile.css`, the rule
  `(orientation:landscape) and (max-height:500px)`).

What fails:

* **A tablet held sideways shows an 880 px column in the middle of a 1280 px screen**: 200 px empty on each side.
  The books shelf there is two cards side by side, each about 430 px wide; the videos shelf, with one channel, is
  one card on the left half and nothing beside it.
* **A tablet upright**: the hub ends halfway down the screen. Nothing uses the lower half.
* **The language chips run off the right edge** on a phone and in split screen, with no sign that the row
  scrolls.
* **The studio's library and the decks on a phone upright: the top bar wraps.** The "?" drops to a second line, so
  the bar is two rows high (about 100 px).
* The studio's library shows the server's own state to a reader: "XeLaTeX ✗ missing · Italian hyphenation ✗ ·
  library: /home/…/device/library" (a path on the device), and a "no PDF yet" chip on a device that cannot make
  one.
* Words that name a computer: "Its reader has not been built yet: that is done in the browser interface", "Empty:
  exercises are added in the browser interface".

What it means for the app: a tablet gets more columns, not a wider column. The bar must fit 390 px in one row.
Each shelf needs a place for *Add* (3B) and for "on <partner>" cards (4A). The words say what the device can do.

### The reader

Pages: a Persian and an English book, the ⚙ sheet, the contents.

What works:

* Persian reads right to left, glosses under each chunk on a phone, beside it from 600 px.
* The play controls (back 10 s, play, forward 10 s, speed) sit low, in the thumb's reach.
* **The contents is a side sheet on a tablet** (about 520 px at the right, the text dimmed behind) and full screen
  on a phone. This is already the right shape.

What fails:

* **The contents has 7–9 small targets in every form**: the filter's ×, "fold all" and "open all" (about 24 px
  high), the ▾ of each chapter.
* **The play controls float over the text** in every form and stay over the contents sheet. On a phone sideways
  the bar (48 px) and the controls (about 60 px) leave about 280 px of the 390 for text, and nothing folds away.
* The speed chip "1×" is about 28 px.
* On a phone upright, Persian glosses change side from chunk to chunk: some sit under the right edge, some start at
  the left.
* On a tablet sideways the text keeps to the 880 px column; the gloss column is about 440 px of a 1280 px screen.

What it means for the app: 3E's chunk sheet must share the screen with the play controls (a bottom sheet on a
phone, a side sheet on a tablet, like the contents). Bars must fold on a sideways phone.

### The player

What works:

* **On a phone sideways and on a tablet sideways the video sits beside the transcript**: two panes, the best
  tablet layout Parseh has today. Upright, the video is on top and the transcript below.

What fails:

* **4 small targets in every form**: the "•••" grip under the video (about 60 × 12 px), the "⋮" handle between the
  panes, the speed chip. The grip and the handle work by dragging, and nothing else does what they do.
* On a phone upright the title crowds the "Aa" button.
* On a tablet upright the video takes almost half the height.

What it means for the app: 3E's editing goes into the transcript pane, beside the video on any sideways screen.
The size of the video needs buttons as well as the drag.

### The ⚙ sheets (reader, player, document)

What works: one sheet, one subject per row, each row 48 px or more, a grip on top.

What fails:

* **It is always a bottom sheet at most 560 px wide** (`lib/pagesettings.css`, `.pg-sheet`, `width:min(560px,100%)`),
  centred at the bottom also on a 1280 px tablet: a tray in the middle of the screen.
* **On a phone sideways it shows 3 to 5 of its 7 rows** and covers the whole page.
* Its × is 36 × 36 px.
* It offers "Interface: Mobile pages" and a link "Parseh's own settings (network, updating, dictionaries)" that
  leads to a browser page. 2B removes both in the app mode.

What it means for the app: the kit's sheet becomes a side sheet on a tablet. On a sideways phone it takes the full
height of one side, not the whole screen.

### Decks and studying

What works:

* **Studying is good on a phone.** The card on top, *Skip* and *Show answer* low, in the thumb's reach.
* **On a phone sideways, the buttons become a rail at the right**, beside the card. A good use of width.
* **The deck page already has a select mode**: a checkbox per exercise, Select all, Deselect all, Select shown,
  Deselect shown, Select by tag.

What fails:

* **The checkboxes are about 20 px** (6 small targets on the deck page on a tablet).
* "Hide transliterations" and "Enlarge" are small chips (about 20 px high): 2 small targets on every study screen.
* On a tablet sideways the rail puts *Skip* at the top right and *Show answer* at the bottom right, 700 px apart;
  the card is about 570 px wide on a 1280 px screen.
* On a tablet upright the card sits in the top fifth and *Show answer* at the bottom, with about 850 px of
  nothing between.
* "Keep on this phone" and "Take it out" (the keep layer) take a whole row on the deck page. 2B removes them.

What it means for the app: 3C's lists use the select mode that is there, with 48 px checkboxes and a bar. A tablet
centres the card and keeps the answer buttons close to it.

### Documents

What works: the text reads well, Persian right to left; the exercise's answer buttons are large.

What fails:

* **On a phone upright the document's tools take three rows** (Contents, Glosses, Linked from, Aa, Keep on this
  phone): about 260 px before the title.
* **On a phone sideways the bars take about 260 of the 390 px**; the document starts halfway down. There is a "hide
  bars" button, but the page does not fold them by itself.
* **The Persian title is cut at the right edge on a phone upright** ("سلام و احوالپرسی" loses its first letter).
  The gallery did not see it, because the page hides what overflows instead of scrolling.
* The hint line says "click the target text to copy · hover it for its pronunciation · click an image": words for a
  mouse.

What it means for the app: the document's tools go into one row and a *More* sheet. Long titles wrap. Every hint
speaks of tapping and holding.

### Settings and Devices (browser pages today)

What works: on a phone they fall into one column of cards with the mobile bar; 0 small targets, except 3 on
Devices on a tablet upright.

What fails:

* **On Devices, the list of all 13 sections comes first and the Devices section starts below it.** On a tablet
  sideways the list fills the first screen and "DEVICES" is at its bottom edge.
* A lock chip "changed on the computer only" on most sections: on a device it is false.
* The mobile pages have no door to them.

What it means for the app: `/m/settings/` (3A) shows the list of sections beside the open one on a tablet, and one
or the other on a phone.

### Kept, install, Review later, licences

* Plain text in one column; fine in every form. Kept and install go in the app mode (2B).
* Review later says "Point at a chunk and press L": a keyboard first, a finger second.
* Licences: 3–11 "small targets", all links inside running text. The rules exempt them (section 3).

### The top eight

1. A tablet sideways gets an 880 px column in the middle of 1280 px; a tablet upright leaves half the screen empty.
2. Every sheet is a bottom sheet at most 560 px wide, also on a tablet.
3. On a phone sideways the bars take half the height (documents: ~260 of 390 px; reader: ~110 px plus floating
   controls), and nothing folds by itself.
4. The second-rank controls are small: 226 targets under 48 px across the gallery, on 15 of 23 pages (checkboxes,
   ×, chips, "fold all", grips).
5. Two drags with no other way: the grip and the pane handle of the player.
6. Words for a mouse and a computer: "click", "hover", "press L", "done in the browser interface", "changed on the
   computer only", a server path on the studio's library.
7. Overflow hidden instead of wrapped: a Persian title is cut on a phone; the chip rows run off the edge with no
   hint.
8. What already works and should be kept: the player's two panes sideways, the contents as a side sheet on a
   tablet, the study rail on a phone sideways, the deck page's select mode, the low thumb-reach buttons.

---

## 2. The four forms

The brief's table, checked against the gallery and the launcher (`tests/applaunch.mjs`, `FORMS`):

| form | launcher size | typical range (CSS px) | keyboard takes | what dominates |
|---|---|---|---|---|
| **phone, upright** | 390 × 844 | 360–430 × 640–930 | 42 % (about 490 px left) | one column; the thumb reaches the lower half |
| **phone, sideways** | 844 × 390 | 640–930 × 360–430 | 60 % (about 156 px left) | height; bars must fold |
| **tablet, upright** | 800 × 1280 (split: 600 × 900) | 600–900 × 900–1280 | 33 % (split 38 %) | room for a second column or a side sheet |
| **tablet, sideways** | 1280 × 800 | 960–1366 × 600–900 | 45 % (about 440 px left) | two panes; often a hardware keyboard |

The gallery confirms the table. One correction: **a tablet's split screen (600 × 900) behaves as a tablet
upright**, not as a phone; a split narrower than 600 px is a phone upright.

### How a page knows its form

By the **width and the height** of the window, never by `pointer`, `hover` or the user agent (a tablet with a mouse
is still a tablet; a phone with a stylus is still a phone):

| form | rule | the kit's mark |
|---|---|---|
| phone, sideways | height under 500 px (any width) | `short` |
| phone, upright | width under 600 px (height 500 px or more) | `narrow` |
| tablet, upright | width 600–959 px (height 500 px or more) | `medium` |
| tablet, sideways | width 960 px or more (height 500 px or more) | `wide` |

* The width is the width the page lays out in, after Parseh's zoom: a tablet at 200 % zoom is laid out as the
  narrower form its width then gives.
* **The keyboard does not change the form.** The height that decides is the window's height with the keyboard
  down. A tablet sideways with its keyboard up has 440 px, but stays `wide`; the keyboard is its own state
  (`keyboard up`), which the kit marks separately (section 4).
* The kit puts the form on `<html>` (`data-form`), and pages style by it, so CSS and script agree. Today's
  `@media (min-width:600px)` and `(orientation:landscape) and (max-height:500px)` in `lib/mobile.css` keep working
  outside the app mode.

### What each form gets

| | phone upright | phone sideways | tablet upright | tablet sideways |
|---|---|---|---|---|
| columns of cards on a shelf | 1 | 2 | 2 | 3 |
| two panes (list and item, source and preview, video and editing) | no: one, then the other | the player's two only | no, except where a surface says | yes |
| a sheet (settings, a chunk, an exercise form) | bottom sheet, up to 86 % high | side sheet at the end, full height, up to half the width | side sheet, 400–480 px | side sheet, 400–480 px, the page still usable beside it |
| a dialog (a question, a name) | bottom sheet | centred, as small as it can be | centred | centred |
| a flow of steps (adding) | one step per screen, *Next* low | one step per screen, *Next* at the right | one page if it fits | one page if it fits |
| the top bar | one row, 56 px | one row, 48 px, folds away while reading or typing | one row | one row |
| the main actions | a bar at the bottom | a rail at the right | a bar at the bottom | beside what they act on |

"The end" is the right side; the side sheets keep to the right also in a Persian or Arabic book, since the
interface around the book is in the interface language (open question 4).

---

## 3. The rules every surface keeps

Each rule has a number or a fact a test can check, and the way it is checked through the launcher's harness
(`tests/applaunch.mjs`: `startDevice`, `open`, `turn`, `keyboard`, `insets`, `fontScale`, `back`, `background`,
`resume`, `killBySystem`, `shots`, `calls`, `queueFiles`). Every check runs in the four forms plus split screen,
with touch on.

### 3.1 Touch first

* **Targets.** Every control is at least **48 × 48 CSS px** where it takes a tap (its drawn size may be smaller if
  its tap area is not). **At least 8 px** between the tap areas of two controls. Exempt: links inside running text
  (a paragraph, a licence).
* **Feedback** within 100 ms of a finger landing: a pressed state on the control.
* **No gesture is the only way.** A drag, a swipe or a long press always has a button that does the same.
* **A long press** (500 ms) opens what a right-click opens on a computer, and nothing else.
* **Nothing needs a fingertip's precision**: no caret placed between two letters as the only way, no handle
  thinner than 48 px, no × smaller than 48 px.
* **A mouse works, but never decides.** Nothing appears only on hover. With hover there (`(hover:hover)`), the same
  controls show as on touch, and a hover may add a highlight, never a control. A tap does what a click does.

Checked by: a walk of every visible `a[href], button, input, select, textarea, [role=button], summary,
[tabindex]` on the first screen **and after opening each sheet**, measuring the tap area (the element's box grown
by its own padding and any `::before` hit area), skipping links whose parent is running text; the count must be 0.
A second check fires `pointerover` on every element and fails if a new control becomes visible.

### 3.2 The keyboard on the screen

* When a field gets the focus, **the field and the bar above the keyboard stay in view**; nothing else is promised.
* The bar rides on the keyboard's top edge, read from `visualViewport` (its `height` and `offsetTop`), and from
  `ParsehPage`'s keyboard height when the WebView passes it.
* **What stays, per form, with the keyboard up:**
  * phone upright (about 490 px left): the field, the keyboard bar, and the page's top bar;
  * phone sideways (about 156 px left): **the field and the keyboard bar only**, the top bar folded;
  * tablet upright (about 860 px left): everything; a side sheet keeps its field in view;
  * tablet sideways (about 440 px left): the top bar, the field, the keyboard bar; a second pane stays beside.
* The keyboard going down gives everything back where it was.

Checked by: `dev.keyboard(true)` after focusing a field; the field's box and the bar's box are inside the visible
height; on a phone sideways, the top bar's box is out of view or zero-height. Then `dev.keyboard(false)` and the
same scroll position as before.

### 3.3 A hardware keyboard

A tablet sideways often has one. When a key arrives with no field focused, the page answers the shortcuts of
open question 6. In a field, the system's own keys (copy, paste, undo, select all) always work, and **Escape is the
back of section 3.6**. Shortcuts never fire while an IME composes (section 3.10).

Checked by: `dev.page.keyboard.press(…)` with no field focused, and the effect read from the page.

### 3.4 Turning and windows

* A turn, a split screen, a floating window or a foldable changes the size at any moment. **Nothing reloads,
  nothing unsaved is lost, the same words stay at the top of the screen** (anchored by the block's words, as the
  studio's preview already does), and an open sheet stays open (a bottom sheet becomes a side sheet, or back).
* The focus stays in the field it was in, with its selection.

Checked by: open a page, scroll to a block, type into a field, open a sheet; `dev.turn(form)` through all five
forms; after each turn: the page is the same document (a marker set on `window` before the turns is still there),
the field's text and selection are as they were, the sheet is open, and the top block on the screen is the same.

### 3.5 Sent to the background

* The main way a document, a gloss or an exercise is made on a device is: **copy a prompt, leave Parseh for a
  chatbot app, come back and paste.** Android may stop Parseh meanwhile.
* **Every draft is on the server, saved as it is typed** (a short pause after the last key, at most 1 s, and at
  once on `visibilitychange` to hidden). Coming back, the page is as it was: the same field, its text, the open
  sheet or step.
* `onResume` re-reads what sync or a job may have changed meanwhile, and says so if it touched what is open.

Checked by: type, `dev.background()`, `dev.killBySystem()` (the server killed and started again, the page
reopened), and the draft and the step are back; `dev.resume()` calls `ParsehPage.onResume` (read in `dev.calls` or
the page).

### 3.6 Back

* Android's back, in this order: **closes the open sheet or dialog; then goes back one step in a flow; then one
  page.** It never throws away unsaved work without asking. A draft kept on the server is not unsaved work.
* Escape on a hardware keyboard is the same back.

Checked by: open a sheet inside a step of a flow; `dev.back()` three times: the sheet closes, the step goes back,
the page goes back; with an unsaved change and no draft, the page asks first.

### 3.7 The edges

* The page keeps out of the notch, the rounded corners and the gesture bar: `env(safe-area-inset-*)` on every bar,
  sheet and floating control. The launcher's insets: 32 px at the camera's edge, 24 px at the gesture bar.
* **No swipe starts within 24 px of the left or right edge** (Android's back gesture lives there).

Checked by: `dev.insets(true)`, then every fixed or sticky element's box lies inside the insets.

### 3.8 Thumbs and reach

* On a phone, **what a page is for sits low**: the main action in a bottom bar or a bottom sheet, within the lower
  40 % of the screen. The top bar holds the way out, the title, ⚙ and ?.
* On a phone sideways, the main actions sit in a rail at the right (the study page already does this).
* On a tablet, the actions sit beside what they act on, not at the far edge of the screen.

Checked by: each surface's test names its main action; its box is in the lower 40 % on a phone upright and in the
right third on a phone sideways.

### 3.9 Selection

* To wrap selected text (a colour run, `[…]{tl}`), **the selection survives the tap on the button**: the kit keeps
  the field's `selectionStart` and `selectionEnd` from before the tap, and the button does not take the focus.
* The page's own gestures (a tap on a chunk, a long press for Review later) are switched off inside a field and
  while a selection is being made, so the selection handles work.

Checked by: select a range by script in a field, tap the insert button (a touch tap through CDP), and read the
field: the markup wraps exactly that range.

### 3.10 Every language

* **Right to left.** A field holding Persian or Arabic with Latin markup in it shows each line in its own direction
  (`dir="auto"` per line where the field allows, `unicode-bidi: plaintext`), and the caret moves with the text.
* **ZWNJ** (U+200C) is one tap on the keyboard bar for Persian, and a field never strips it.
* **IME composition** (Japanese, Chinese, and any keyboard that composes): **no action while composing** — no save,
  no shortcut, no Enter acting as *Next* — until `compositionend`. Today only `lib/pagesettings.js` checks
  `isComposing`.
* Long words and long titles **wrap**, never cut (the Persian title of section 1).

Checked by: a field gets a composition by CDP (`Input.imeSetComposition`), then Enter: nothing is sent until the
composition ends. A Persian title at phone width: its `scrollWidth` equals its `clientWidth`, and the overflow is
not hidden.

### 3.11 Long work

* Uploading a 300 MB film, a backup, a job that takes an hour: **progress drawn from the server's state**, so it is
  right after the background, a kill, or a reopened page. A line says what happens if the network goes.
* A long task never ties the page: the person can leave it and come back to it.

Checked by: start a long task, `dev.background()`, `dev.killBySystem()`, and the progress is back, read from the
server.

### 3.12 Size of things

* Android's font scale (up to 2.0), its display size, and Parseh's zoom (70–200 %) **all at once**, in the four
  forms, in light, dark and sepia. Text wraps; nothing is cut; no sideways scroll; targets stay 48 px.

Checked by: `dev.fontScale(2)` with Parseh's zoom at 200 %, in every form and theme: no sideways scroll, no
overflow hidden on text, and the target walk of 3.1 passes.

### 3.13 TalkBack

* Every control has a name; every sheet is a dialog with a label, takes the focus when it opens and gives it back
  when it closes; a change made by a background task (a job done, a draft saved) is said by a live region.

Checked by: the accessibility tree through CDP (`Accessibility.getFullAXTree`): no button or link without a name,
every open sheet has `role=dialog` and a name, and the focus is inside it.

---

## 4. What the kit (2C) must give

The pieces, built once, used by every surface. Each with its test in the four forms by touch, on a page of samples
the launcher opens.

* **The form.** `data-form` (`narrow`, `short`, `medium`, `wide`) and `data-keyboard` on `<html>`, updated on any
  resize without a reload; one event when either changes.
* **Sheets.** One call; a bottom sheet on `narrow`, a side sheet on the other three (full height on `short`). A
  grip and a 48 px ×; back closes it (`onBack`); it turns into the other kind on a turn and stays open; the focus
  goes in and comes back.
* **Dialogs.** A question or a name: a bottom sheet on `narrow`, centred elsewhere; Enter confirms (not while
  composing), Escape and back cancel.
* **Steps.** A flow of one step per screen on `narrow` and `short`, one page on `medium` and `wide` when it fits;
  *Next* low (right rail on `short`); back goes back a step; the step is part of the draft.
* **A select mode.** A long press or a *Select* button enters it; 48 px checkboxes; a bar at the bottom (a rail on
  `short`) with the count and the actions; back leaves it; it builds on the deck page's selection that is there.
* **The keyboard bar.** A row that rides on the keyboard, from `visualViewport`; horizontal scroll inside the row
  only; keeps the field's selection across a tap; a *More* button that opens a sheet with the rest.
* **Two panes.** On `wide`, two panes side by side with a divider moved by buttons (and a drag for a mouse);
  falling to one pane, with a way to the other, on narrower forms; never a reload on a turn; scroll anchored by
  words in each pane.
* **Bars that fold.** On `short`, the top bar slides away while reading or typing and comes back with a tap at the
  top or a scroll up.
* **Drafts on the server.** One small store and one page helper: saved as typed (at most 1 s after the last key,
  and on hidden), brought back on a reload, a resume, or a restart of the server; cleared on save or discard.
  Where it lives, and that it does not sync, is 2C's to say.
* **Progress.** A line or a bar drawn from the server's state of a task, so it survives the background and a kill.
* **Words.** One place for the device's words: "tap", "hold", the partner's name, what a device cannot do.

---

## 5. Decided with the owner (2026-11-25)

All ten were put to the owner with the recommendation below; he took every recommendation. They are rules now.

1. **The forms by width and height.** A page decides its form by the window's width and height (under 500 px high
   = phone sideways; under 600 px wide = phone upright; 600–959 = tablet upright; 960 and more = tablet sideways),
   never by mouse or touch. *Decided: yes.*
2. **The keyboard does not change the form.** A tablet sideways with its keyboard up stays a tablet sideways (440 px
   high), with the keyboard as its own state. *Decided: yes*, or every keyboard would turn a tablet into a
   phone in the middle of an edit.
3. **Editing on a phone sideways.** Offered everywhere, with the keyboard up showing only the field and its bar;
   never "turn your phone". *Decided: yes* (a turn must lose nothing anyway). The video's own case is 3E's.
4. **Side sheets on the right**, also in a Persian or Arabic book, since the interface around it is in the
   interface language. *Decided: yes.* (The other way: on the left whenever the interface language is right to
   left.)
5. **A tablet's shelves: more columns, not two panes.** Three columns on a tablet sideways, two upright. Two panes
   only where there is a list and an item worked on together (Settings, a deck and its exercise, the editor, the
   video and its editing). *Decided: yes.*
6. **The hardware-keyboard shortcuts.** A small set: Escape = back; Ctrl+S = save; Ctrl+Enter = save and close a
   sheet; in the reader and the player, Space = play/pause, ← and → = 10 s; in studying, Space = show the answer
   and 1–4 = the grades; `/` = the filter on a list. The computer's other letter keys (`E` and the rest) stay off.
   *Decided: this set.*
7. **One size for every target: 48 px**, no smaller exceptions for dense lists (the contents, the chips), only
   links inside running text exempt. *Decided: yes*; the contents gets taller rows rather than smaller ones.
8. **Touch words in the app mode.** Every hint says "tap" and "hold"; a keyboard hint ("press L") shows only when a
   hardware keyboard has been used. *Decided: yes.*
9. **Font scale and zoom together.** Parseh's zoom stacks on Android's font scale, with no cap; the pages must hold
   at both set to 200 %. *Decided: stack, no cap*, tested at that extreme.
10. **The two drags of the player** (the grip under the video, the handle between the panes) get buttons: a video
    *smaller* / *larger* in the ⚙ sheet or beside the grip. *Decided: yes*, keeping the drag for those who
    like it.

---

## 6. The kit, as built

2C, a0.7.1. Two shared files, `lib/devkit.js` (the whole API, `window.Devkit`) and `lib/devkit.css`, and a store,
`lib/drafts.py`. Phase 3 builds every surface on these and on nothing of its own for the same job.

### Where it loads

* **In the app mode only.** `lib/parseh.js` writes the two tags into the head of every page that loads it when
  `<html data-app>` is set (as it writes the zoom's), and `markdown/app/deckroutes.MODE_SCRIPT` does the same for
  the studio's and the exercises' pages, which do not load `parseh.js`. Written where the parser is, so
  `data-form` is on `<html>` **before the first paint**. With the mode off neither file is asked for.
* Inert until used: every rule of `devkit.css` hangs off a `dk-` class the kit itself draws, or off
  `data-form` / `data-keyboard`. A page that calls nothing looks as it did.

### The marks on `<html>`

| mark | values | set |
|---|---|---|
| `data-form` | `short` (under 500 px high), `narrow` (under 600 wide), `medium` (600–959), `wide` (960 and more) — section 2's names | in the head, and on every resize, turn and focus change; event `devkit:form` `{form, was}` |
| `data-keyboard` | `up`, or absent | the window shrunk while a field has the focus, `visualViewport` shrunk, or `Devkit.setKeyboard(px)` from the bridge; `--dk-kb` holds its height; event `devkit:keyboard` `{up, height}` |
| `data-hwkb` | present once a key came from a hardware keyboard | shows `.dk-kbhint` (decision 8) |
| `dk-folded` (class) | on `short`, while reading down | folds every `[data-dk-fold]` bar; with the keyboard up on `short` they are gone |

**The keyboard never changes the form**: the height that decides is the window's height with the keyboard down,
remembered per width; a turn while typing guesses it from the screen.

### The API

```js
Devkit.form()                         // 'narrow' | 'short' | 'medium' | 'wide'
Devkit.keyboard()                     // the keyboard's height in px, 0 when down
Devkit.setKeyboard(px | null)         // for the bridge, when the WebView gives the height itself
Devkit.composing(event?)              // true while an IME composes: every kit handler asks it first
Devkit.pushBack(fn) -> entry; Devkit.popBack(entry); Devkit.back()
                                      // the back order (3.6): ParsehPage.pushBack/popBack when 2B's bridge is
                                      // there, else one history entry each (popstate); Escape = back

Devkit.sheet({title, content, actions: [{label, primary, run(sheet)}], dialog, dir, onClose(why), initialFocus})
  -> {el, body, foot, open, close(why), setTitle(t)}
                                      // narrow: bottom sheet (≤ 86 %); short: side sheet, full height, ≤ half;
                                      // medium/wide: side sheet 400–480 px at the right (decision 4); wide: no
                                      // scrim, the page usable beside it. role=dialog + name, the focus in and
                                      // back, a 48 px ×, drag down by the grip on narrow; back closes it first
Devkit.dialog({title, text, field: {label, value, dir}, ok, cancel}) -> Promise<value | true | null>
                                      // bottom sheet on narrow, centred elsewhere; Enter confirms (never while
                                      // composing); Escape and back cancel (null)
Devkit.steps(box, {draft, next, done, back, onDone, onStep}) -> {go(i), next(), back(), index(), mode()}
                                      // box's [data-step data-title] children; 'one' per screen on narrow/short
                                      // (Next sticky at the bottom; a rail at the right on short), 'all' on
                                      // medium/wide when it fits the height; back = a step; Enter in a field =
                                      // Next (not composing); `draft` keeps the step reached on the server
Devkit.select(list, {item, actions: [{label, primary, run(items)}], button, done, label(item), countText(n),
                     onChange}) -> {enter(item?), leave(), selected(), active()}
                                      // hold 500 ms or the Select button; 48 px boxes; a tap toggles; the bar
                                      // low (a floating bar on tablets, a rail at the right on short); back leaves
Devkit.keybar(fields, {buttons: [{label, title, text | wrap: [before, after] | run(field, range)}], more: [...]})
  -> {el, show(), hide(), wrap(field, before, after), insert(field, text)}
                                      // shown while one of the fields has the focus, on the keyboard's edge
                                      // (visualViewport); the field kept in view above it; pointerdown stopped and
                                      // the range kept, so a tap keeps the selection AND the focus; More = a sheet
Devkit.panes(box, {labels: [a, b], show, split, step, backToA}) -> {show('a'|'b'), shown(), two(), split()}
                                      // [data-pane=a] + [data-pane=b]; wide: side by side, the divider moved by
                                      // two 48 px buttons or dragged by a mouse or pen; else one pane with a
                                      // switch, back from b to a; each pane keeps its words in view on a turn
Devkit.anchor(scroller, {blocks}) -> {save(), restore(), kept()}
                                      // the first block on the screen by its words, restored after a change of
                                      // form (opt-in for a page: Devkit.anchor(document.scrollingElement))
Devkit.draft(key, field | {get(), set(v)}, {delay, onRestore}) -> {ready, save(), flush(), clear(), reload()}
                                      // saved 600 ms after the last key (never > 1 s, never mid-composition), at
                                      // once on hidden and pagehide (keepalive); restored on load, on a resume
                                      // (visibilitychange: what the server holds, unless something new was typed),
                                      // after a server restart. A field's value is {text, sel}. clear() on save
                                      // or discard. Devkit.draft.list() = every draft kept
Devkit.progress(box, {key, poll(id) -> {state: 'running'|'done'|'failed', done, total, line}, every, note, onEnd})
  -> {track(id), stop(), id(), ready}
                                      // the task's id kept as a draft under `key`: after the background, a kill
                                      // or a reopened page the same call finds it and polls on; a resume polls at
                                      // once; a live region says the end
Devkit.say(text)                      // a polite live region (TalkBack)
Devkit.button(label, cls, title)      // a 48 px button, pressed the moment a finger lands
Devkit.insert(field, text, range?) / Devkit.wrap(field, before, after, range?) / Devkit.keepInView(field, barH)
Devkit.words                          // tap, hold, partnerName(), cannot(what, why)
```

### Drafts on the server

* **Where:** `config/drafts.json` (`lib/drafts.py`, `STORE`), one JSON file. Not `.tmp/`: that is swept of
  anything older than a day at every start (`lib/scratch.py`), and a draft left over a weekend must still be there.
  At most 200 drafts and 2 MB each; one untouched for 60 days goes at the next write.
* **Never synced:** `lib/syncunits.py`'s `config_files()` lists the config stores that sync and this is not one,
  so `lib/synclog.py` never sees it; `tests/test_drafts.py` holds it (no unit, `units_for` empty,
  `is_synced_path` false). Not in a bundle or a shelf backup either (they walk the shelves).
* **The door:** `GET /__drafts` (every key), `GET | PUT {"value": …} | DELETE /__drafts/<key>`, in the app mode
  only (404 with it off), behind the launch key like every request. `GET` answers the server's clock (`now`) too.
* Every harness that serves points `drafts.STORE` at its tree (`tests/test_harness_stores.py`).

### The page of samples

`/m/__kit/`, served from `tests/devkit_samples.html`: **in the app mode only and only where the file is** — under
`tests/`, which no release carries, so no released Parseh has it, and nothing links to it. Chosen over a fixture the
launcher serves itself because the launcher has no server of its own: the page must come from the device's server
to reach `/__drafts/` under the launch key. It shows every piece in Persian and English; open it with the launcher
(`tests/applauncher/launch.mjs`, then `/m/__kit/`).

### Its tests

`tests/app_kit.mjs` (through `tests/applaunch.mjs`, headless, by touch, in the five forms) and
`tests/test_drafts.py`. The suite proves itself on a deliberately broken kit (served through `page.route`): the
keyboard changing the form, and back leaving the sheet open, are each caught. `KIT_SHOTS=<dir>` writes the
samples page in every form.

### Not in the kit (left to the surfaces or to 2B)

* The hardware-keyboard shortcuts of decision 6 other than Escape (Ctrl+S and the rest are each surface's).
* The deck page's own selection is not yet moved onto `Devkit.select` (3C does that).
* `ParsehPage.onBack` / `onResume` themselves are 2B's; the kit pushes into them and listens to
  `visibilitychange`.

---

# Part two — the surfaces

Each section is written and agreed just before its surface is built.

* **The hub and the shelves** (2B, 3B, 4A) — to be written.
* **Settings** (3A) — to be written.
* **Every add flow** (3B) — below, proposed 2026-11-25, waiting for the owner.
* **The exercise form and the deck pages** (3C) — to be written.
* **The editor** (3D) — to be written.
* **Editing inside a video and a book** (3E) — to be written.
* **The recordings list** of a book held without them (4A) — to be written.
* **The jobs** (4B) — to be written.

---

## Every add flow (3B)

*Proposed 2026-11-25; not yet agreed with the owner.* How a person with only a phone or a tablet brings in a book,
a video, a document and exercises. App mode only: with it off, none of these pages exists (`lib/appframe.py`
answers "not on this device") and the phone's browser on a computer stays a reader.

A static prototype of every flow, on the kit, is in `.claude/a071-build/proto-3b/` (not a product path); it was
shown in the launcher (`tests/applaunch.mjs`, seeded tree, limits on) at the addresses below through
`page.route`, driven by touch, and photographed in the five forms: `.claude/a071-build/design-3b/index.html`.

### What every flow shares

**Addresses.** One page per kind, each a mobile page in the app mode only, added to `lib/appframe.py`'s `PAGES`
(and its twins in `lib/appbridge.js` and `lib/parseh.js`):

| flow | address | fills |
|---|---|---|
| a book, a shelf zip | `/m/books/add/` | the books shelf (`/m/books/`) |
| a linked bundle's recording | `/m/books/add/recording/?book=<id>` | that book |
| a video | `/m/videos/add/` | the videos shelf (`/m/videos/`) |
| a markdown document | `/m/docs/add/` | the studio's library (`/studio/`) |
| a document made by a chatbot | `/studio/prompt`, its device layout | the studio's library |
| exercises | `/m/decks/add/` | the exercises shelf (`/exercises/`) |

`/studio/prompt` keeps its address because it is a studio page with a browser layout already; the other five are
new, under `/m/`, so they can never meet a deck folder or a studio route.

**Where each is reached from.** Each shelf's *Add* door opens its flow's address. 3A places the door; what this
design needs from it:

* an *Add* on the books shelf, the videos shelf, the studio's library and the exercises shelf;
* where a flow has several ways in (a video, a document, exercises), the flow's first screen is the list of ways.
  The shelf may open that screen, or show the same tiles in a sheet and open the flow at `?way=<name>`: 3A's call,
  either works;
* a card for an add left half-way (question 1);
* elsewhere: *Attach the recording* on a linked book's card and in its reader; *Make a copy* in a document's ⋯
  sheet; *Add all exercises* and *+ Deck* on a document (3C and 3D own those pages).

**The shape.** A flow is the kit's steps (`Devkit.steps`) in two parts: the steps that **ask** (a file, an
address, the languages, a paste), and the steps that **report** (the work running, then *Ready* with what to do
next). On a phone upright one step per screen, the Next button low and named by what it does ("Add it", "Check and
add", "Make the document"), never just "Done". On a phone sideways the same, Next in the rail at the right. On a
tablet the asking steps make one page when they fit the height, with Done at the foot; the reporting steps then
take the page's place. On a tablet sideways a list of the steps stands at the left, the one open marked. Every
choice is a large tile (72 px and more) with a line under its name saying what follows from it.

**A file from the device.** Always `ParsehBridge.pickFile(accept, multiple)` (the system's picker in the app, an
`<input type=file>` in the launcher), never a typed path. The file is **copied in**: streamed as the body of the
door's POST, like the film door's send today. *Open a file in place* (`markdown/app/openfile.py`) is not offered in
the app mode: on a device it would browse the app's own sandbox. Files go back out through `save` and `share`.

**Copy and paste.** The way a device makes things is: copy a prompt, go to the chatbot app, come back and paste.
So every field that takes a paste has a *Paste* button beside it (the clipboard read; when the WebView refuses,
the button says "hold the field and choose Paste" and the field still takes a long-press paste). Every prompt is a
large *Copy* button, one per part when the prompt comes in parts, each ticked once copied. The prompt page also
has *Share to an app…* (`ParsehBridge.share` with the text), which opens the chatbot app straight away.

**Long work.** Copying a file in, unpacking, making a book's reader, checking a chatbot's answer: each is drawn by
`Devkit.progress` from the server's own state, the request's entry in `/__activity` (`lib/activity.py`: bytes
done and total, then the stage), so it is right after the background or a reopened page. While it runs, the person
may leave the flow; the shelf shows it in the card of question 1.

**Kept, and what survives the app being killed.**

| what | where it is kept | after the app is killed |
|---|---|---|
| the way chosen, every field typed or pasted, the step reached | `Devkit.draft`, key `add:<kind>` | all back, the same step |
| a file already copied in | the server's waiting copy (as the film door's `.incoming/` today), its token in the draft | kept; the step says the file is in |
| a file half copied in | nothing: the `.part` is thrown away | the step says "lesson-03.mp4 did not finish copying in; choose it again" |
| work that was running (an install, a reader being made, an answer being checked) | nothing half-done: each installs into a staging folder and moves into place at the end, as today | the page asks the server whether the thing is on its shelf: *Ready* if so, otherwise "It did not finish; nothing was added" and the step that starts it again |

The draft is cleared when the flow ends or when the person chooses *Discard* (in the top bar's ⋯). A waiting copy
nobody comes back to is removed after seven days.

**Back.** As 3.6: it closes an open sheet, then goes back a step, then from the first step to the ways, then to the
shelf. It never throws anything away: the draft stays. Back while work runs leaves the work running.

**The keyboard.** Enter in a one-line field is Next (never while composing); in a big paste field it is a new line.
With the keyboard up on a phone upright, the field and the Next bar stay above it; on a phone sideways, only the
field and the keyboard bar, whose last button is Next; on a tablet, everything stays. A hardware keyboard's
Ctrl+Enter is the step's Next (decision 6's Ctrl+Enter, in a flow).

**A refusal** from the server is its own sentence, shown in the step it concerns, which stays open with what was
typed.

**What the kit must add** (found while building the prototype; `proto-3b/proto.js` does each by hand on top of
`Devkit.steps`):

1. a step skipped by the way chosen (`data-when`), and the count "2 / 4" leaving skipped steps out;
2. a step's own name for Next (`data-next`);
3. reporting steps (`data-outcome`) kept off a tablet's one page and shown in its place after Done;
4. the list of steps at the left on a tablet sideways;
5. Next held back until the step has what it needs (a `ready(i)` option), with a line saying what is missing;
6. `Devkit.upload(file, door)`: the streamed POST, its progress read from `/__activity`, and the "choose it again"
   line after a kill.

**What the prototype showed** (the screenshots, driven by touch; no tap target under 48 px on any of the 188
screens):

* **The tools under a big field are hidden by the Next bar when the keyboard is up** on a phone upright (*Paste*,
  *Choose a .srt*, *More…* under the transcript: `video-08-transcript-keyboard-phone`). So the tools of a big
  field sit **above** it, beside its label, and the field takes the rest.
* On a tablet the Next bar sits at the foot of the screen, far from a short step (`video-10-prompt-tablet-sideways`):
  against rule 3.8 ("beside what they act on"). On `medium` and `wide`, Next follows the step's content.
* `lib/appbridge.js` **hides every link to a page not in its list**: the prototype's *Have a chatbot write it*
  (`/studio/prompt`) and *Attach the recording* vanished until they were made buttons. The six addresses above go
  into the three lists before any flow links to them.

**What the server must add** for the build:

* **look before installing**: a bundle, a shelf zip, a deck zip or a studio backup is copied in and *described*
  (kind, title, language, size, shape, what is already here) under a token, then installed from that token.
  Today `/books/__upload` inspects and installs in one request, and a deck import asks only after a 409; on a
  device the file is large and the person should see what it is before anything changes;
* the add work (`/youtube/api/add`, a bundle install, a reader made in process by 1C) registered in
  `/__activity` with a stage, so `Devkit.progress` has something to read.

### A book

**On a computer today.** A bundle is dropped on the books shelf's add page and goes to `/books/__upload`
(`lib/bundle.py` `install`); a book already here is refused with "exists" and the page offers *replace*. A shelf
backup goes back through `/books/__restore`, keeping what is newer unless *replace*. A book arrives grey and its
card's *build* makes the reader and the PDF. A **linked** bundle carries the timings and not the recording;
`book.json`'s `audio` names the file, which the reader's narration panel takes through `__narration/audio`.

**What goes.** Making a book from a text; the PDF (a device cannot run LaTeX); the *build* button (the reader is
made on arrival, in process); the narration panel's alignment, regions, import and export.

**The steps** (`/m/books/add/`):

1. **The file.** One button, *Choose a .zip*. Parseh looks inside and tells which it is, so the person never has
   to know the difference between a bundle and a shelf backup. A video bundle chosen here is named as one, with
   the way to the videos shelf.
2. **What it is.** A book: title, language and gloss language, chapters, its recording (in it / its times only /
   none), size. A linked bundle says it can take the recording file (named) after adding. A shelf zip: how many
   books, how many already here. A book already on the shelf: two tiles, *Replace it* or *Don't add it* (today's
   choice; question 3 asks about a third). Next: *Add it*.
3. **Adding.** Copying in (bytes), unpacking, making the reader chapter by chapter.
4. **Ready.** *Open it*; *Attach the recording* for a linked book. One line: "Its PDF is not made on this device",
   and, with a partner paired, 4B's *Have <partner> make it*.

**The recording of a linked book** (`/m/books/add/recording/?book=<id>`): one screen, not steps. It says the
file the book expects (`book.json`'s `audio`) and how far its times go (the last time in `timings.json`). *Choose
the recording* (audio files). The page reads the file's length with an `<audio>` element (no ffprobe on a device)
and says whether it plays here and whether it is long enough for the book's times; then *Attach it*, copied in
through `__narration/audio` under the name the book expects. Nothing is re-aligned: the times came with the book.
With a partner that has the recording, 4A's *Fetch it from <partner>* stands beside *Choose*.

**The forms.** Phone upright: four screens. Phone sideways: the same, Next at the right. Tablet upright (and
split): the file and what it is fit one page. Tablet sideways: in the prototype the two asking steps did not fit
800 px with the duplicate's tiles, so it goes one per screen with the steps' list at the left — acceptable, and
the kit measures it, not the page.

**Open.** Whether a recording whose length is clearly wrong (shorter than the book's last time) is refused or
attached with a warning; the prototype warns.

### A video

**On a computer today** (`/youtube/add/`, `youtube/lib/ytpages.py`). Two questions first (from YouTube or a file
on this machine; an LLM or nobody), then: the video (an address, or a path, or a file sent through `/api/film`,
which writes it into `.incoming/` and hands back a path), the languages and optional details, the transcript
(pasted from YouTube's panel, an `.srt` or `.vtt`, or speech to text; *Edit the transcript…*; a tool that drops a
repeated stray line), then either the prompt (`/youtube/api/prepare`, a word list, the prompt menu, copied by
`/lib/llmrow.js`, in parts when long) and the answer (`/youtube/api/add`, checked, *replace* to put the old one in
the bin), or *Start it empty* (`/youtube/api/empty`, cut into chunks by a chosen way). The form is kept in
`localStorage`.

**What goes.** A path typed, hard links, ffprobe's look, a playable copy, the waveform, speech to text on the
device, the tab recording, the transcript's review, editing its lines and times, *Continue pending
transcription*.

**The steps** (`/m/videos/add/`):

1. **Where from.** *On YouTube* (plays from YouTube, needs the network) or *A film or a sound on this device*
   (copied in, plays with no network).
2. **The address** (YouTube): a field and *Paste* ("In YouTube: Share → Copy link"); once it reads as an address,
   the title, channel and length fetched are shown, so the person sees it is the right video. —
   **The film** (a file): *Choose a film or a sound*; the size and the room left (`/api/film/look`); whether it
   plays here (the WebView tries it: no ffprobe, no playable copy). **Copying in starts at once and runs while the
   person goes on** (question 6).
3. **Languages.** What the video teaches (and the variety, where the language has them) and the gloss language,
   remembered. *Title, level, blurb… (optional)* opens a sheet.
4. **The transcript.** A large field, *Paste*, *Choose a .srt or .vtt*, and *More…* (a sheet: the stray-line tool,
   and which caption track to take for a variety). Under it, **the place left for 4B**: a tile *Have <partner>
   make it*, drawn only with a computer paired, which sends the job and leaves the flow waiting at this step.
5. **The glosses.** *A chatbot* or *Nobody yet*.
6. **The prompt** (a chatbot): prepared as the step opens, no *Prepare* button; the word list and the prompt
   (Parseh's or the person's own) above; one *Copy* per part. "Paste it into your chatbot app; when it has
   answered, come back: this page waits here."
7. **The answer**: the field, *Paste*, a line counting the blocks found as it is pasted. Next: *Check and add*.
   What the check refuses is shown here, with *Copy what was wrong* (question 8). A video already here: a dialog,
   *Replace it* (the old one to the bin) or *Don't add it*. —
   **Start it empty** (nobody): how to cut the captions. Next: *Start it*.
8. **Adding**: reading the answer, merging, checking (in process), writing; for a film, it waits for the copy in.
9. **Ready**: the chunks glossed and those left blank; *Open it in the player*.

**The forms.** Every form goes one step per screen: the transcript and the answer are big fields and nothing fits
on one page beside them. The tablet sideways gets the steps' list at the left. Phone upright with the keyboard up
in the transcript: the field and Next above the keyboard (screenshot `video-…-transcript-keyboard`).

**Open.** Copying YouTube's transcript on a phone is hard: the YouTube app does not let its transcript be selected,
and the mobile site does only with patience. The `.srt`/`.vtt` file and 4B's job are the realistic ways; the
transcript step's help says so. A video bundle (a video zip someone made) is not in the brief: question 4.

### A markdown document

**On a computer today** (the studio's bar). *+ New* (`/new`, the editor on an unsaved document); *With an LLM ▾*:
the prompt page (`/prompt`) and *Paste LLM answer* (a dialog; `/api/docs`, and the name dialog when the title is
taken); *Open / import ▾*: *Upload .md / .zip* (`/api/docs`, `/api/docs/zip`, the header dialog for a file
without its header lines, the name dialog) and *Open a file…* in place; *Backup ▾*: the backup and *Load from
backup* (`/api/library/zip`); a document's *Duplicate* (`/api/docs/<id>/duplicate`).

**What goes.** *Open a file…* in place. The *Stop server* button.

**The ways** (`/m/docs/add/`, first screen):

* **Write it yourself**: a sheet asks the title, the language it is written in and the language it is about,
  then opens the editor (3D) on the new document. On a computer the header is typed in the source; on a phone the
  first screen of the editor should be the text (question 7).
* **Have a chatbot write it**: the prompt page, below.
* **Paste a chatbot's answer**: steps *The answer* (field, *Paste*, "A document found: <title>" as it is pasted;
  Next *Make the document*) and, only when the title is taken, *Its name*. Then the document opens.
* **A .md or .zip from this device**: *Choose .md or .zip files* (several at once); a list with each file's state
  (ready / needs its header / a title taken); one step for each file that needs something (its header's fields,
  *Skip this file*); *Ready* with the count and the way to the library.
* **Put back a library backup**: choose; what it holds (how many documents, the same, changed since, new);
  *Keep mine* or *Take the backup's*; putting back; ready (question 2).

**Make a copy** (today's *Duplicate*) is not an add way: it is in the document's ⋯ sheet, one tap, and a line
"A copy, <title> (2)" with *Open it*.

**The prompt page's device layout** (`/studio/prompt`; `templates/prompt.html`, `static/promptpick.js`,
`/lib/llmrow.js`). It is how documents are made on a device, so it is a flow:

1. **The language**: the language it is about (and the variety), the language it is written in.
2. **What it may use**: the presets as chips; *Choose each thing…* opens a sheet with promptpick's boxes.
3. **Your question**: the field and the line of options (level, length, the transliteration's scheme).
4. **Copy**: one large button (or one per part), the size; *See the prompt* (a sheet); *Share to an app…*. Next:
   *I have its answer*.
5. **The answer**: as *Paste a chatbot's answer*, which it is. Next: *Make the document*.

The whole round trip is one draft: leaving for the chatbot app and coming back finds step 4 or 5 as it was. The
computer's long workflow hint goes; each step says its own one line. On a tablet the first three steps fit one
page.

### Exercises

**On a computer today** (`/exercises/`, `static/decks.js`; the studio's `static/app.js`). *+ New deck* (a dialog:
name and language, then the deck page); *Import deck…* (a zip; keep the scheduling it carries; an existing deck is
a 409, then *replace* or *keep both*); *Backup* and *Load from backup*. On a document: *+ Deck* on one exercise (a
dialog with the decks of its language, the last used chosen, *+ New deck…*) and *+ Add all exercises* (a dialog:
every exercise that can be copied, ticked, those with errors left out, *again*, the glosses' toggle).

**What goes.** Nothing; Anki stays out (the owner's decision).

**The ways** (`/m/decks/add/`, first screen):

* **A new deck**: a sheet, the name and the language; *Make the deck* opens it (3C).
* **A deck's .zip from this device**: choose; *What it is* (name, language, exercises, pictures and recordings,
  *Keep the study history it carries*, and the same deck already here: *Replace it* or *Keep both*, today's two);
  adding; *Ready* with *Study it*.
* **A document's exercises**: *The document* (search and a list of the documents with exercises); *The
  exercises* (a select list, all ticked, those with errors shown greyed with why; *None* / *All*); *The deck* (the
  last used first, then the others of that language, then *A new deck*, named in a field that appears); copying;
  *Ready* ("13 exercises in <deck>; 2 were in it already and were left out").

From a document page, *Add all exercises* opens this flow at its second step (`?from=<doc id>`); *+ Deck* on one
exercise stays a sheet with only the deck list. The decks' backup is question 2's.

**The forms.** The ways: one column on a phone upright and on a tablet upright, two on a phone sideways and on a
tablet sideways. The exercises' list keeps 56 px rows on every form.

### Still open

* `navigator.clipboard.readText` in Android's WebView: it may need the app to grant the permission or a
  `ParsehApp.pasteText()` in the bridge; the *Paste* buttons fall back to a long-press paste either way.
* A chatbot's answer of 100 KB and more in a textarea on a low phone: to be measured when built.
* Which film kinds a WebView plays differs by phone; the flow tries and says, but cannot promise a kind before.
* Where 4B's waiting state shows inside the video flow (at the transcript step, with the flow kept) is 4B's to
  confirm.

### Questions for the owner

1. **An add left half-way.** If someone leaves an add (to fetch a file, or the app is killed), how do they get
   back to it? (a) A card on the shelf, "Adding: At the bakery — step 6 of 9", with *Continue* and *Discard*.
   (b) Nothing on the shelf; tapping *Add* again asks "Continue where you left off?". **I recommend (a):** the
   chatbot round trip makes leaving the normal case, and a person should see that something is waiting.
2. **Library and deck backups.** Where are they put back on a device? (a) In Settings' backups only (3A).
   (b) In the Add flows only. (c) Both: a backup chosen in Add is recognised and put back there, and Settings has
   it too. **I recommend (c):** Parseh looks inside every zip anyway, so a backup chosen in Add needs no detour,
   and Settings keeps all backups in one place.
3. **A book already on the shelf.** Today the choice is *Replace it* or *Don't add it*. Add a third, *Keep both*
   (the new one as "Momotaro (2)")? (a) No, the two of today. (b) Yes. **I recommend (a):** two copies of one
   book confuse sync and the reading positions, and replacing keeps the notes.
4. **A video someone made, as a zip.** The brief lists only YouTube and a film. Add a third way, *A video zip from
   this device* (the same install as a book bundle)? (a) Yes, in a0.7.1. (b) Not now. **I recommend (a):** it is
   how a person with no computer gets a glossed video from a friend, and the code is there.
5. **Sending the prompt to the chatbot.** (a) *Copy* buttons and also *Share to an app…*, which opens the chatbot
   app with the prompt in it. (b) *Copy* only. **I recommend (a):** sharing saves a switch of apps; copy stays for
   chatbots that take no share, and for a prompt in parts.
6. **A film from the device.** When does it copy in? (a) As soon as it is chosen, while the person goes on through
   the steps. (b) At the end, when *Check and add* is tapped. **I recommend (a):** a 300 MB film takes minutes,
   and by the time the answer is pasted it is in.
7. **Write it yourself.** (a) A sheet asks the title and the two languages first, then the editor opens on the
   text. (b) The editor opens at once with the header in the source, as on a computer. **I recommend (a):**
   typing a header's syntax on a phone is the hardest thing to start with.
8. **When the check refuses a chatbot's answer.** (a) Show what was wrong and offer *Copy what was wrong*, to paste
   back into the chatbot so it fixes its answer. (b) Show it only. **I recommend (a):** on a phone, that copy is
   the only easy way to tell the chatbot what to fix.
