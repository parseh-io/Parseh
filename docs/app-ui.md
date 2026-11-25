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
* **Every add flow** (3B) — to be written.
* **The exercise form and the deck pages** (3C) — to be written.
* **The editor** (3D) — to be written.
* **Editing inside a video and a book** (3E) — to be written.
* **The recordings list** of a book held without them (4A) — to be written.
* **The jobs** (4B) — to be written.
