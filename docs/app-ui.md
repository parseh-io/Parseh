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

* **The hub and the shelves** (2B, 3B, 4A) — below, for the owner to agree.
* **Settings** (3A) — below, for the owner to agree.
* **Every add flow** (3B) — to be written.
* **The exercise form and the deck pages** (3C) — to be written.
* **The editor** (3D) — to be written.
* **Editing inside a video and a book** (3E) — to be written.
* **The recordings list** of a book held without them (4A) — to be written.
* **The jobs** (4B) — to be written.

---

## The hub and the shelves (2B, 3B, 4A)

Lane 3A design, a0.7.1. Seen through the launcher: `.claude/a071-build/design-3a/index.html` (the prototypes are in
`.claude/a071-build/proto-3a/`, served at their future addresses by `page.route`; nothing in Parseh changed).

### What it is today

* **The hub** (`serve.py`, the `hub-mobile` block): the brand, the language chips, five doors (Books, Videos,
  Studio, Exercises, Review later), then the Guide and *As an app* (gone in the app mode, 2B), then the licence, the
  version and the author's links. **No Settings door**: the browser hub's door to `/settings/` is drawn in the
  browser layout only, because the mobile hub "administers nothing".
* **The shelves**: `/m/books/` (`lib/mobile.py`, `books_page`), `/m/videos/` and a channel's page
  (`videos_page`, `channel_page`), the studio's library `/studio/` and the decks `/exercises/` (the studio's
  templates, which load the kit through `MODE_SCRIPT`). They only read. One column under 600 px, two from 600 px, in
  a column of at most 880 px; a language's heading always takes the whole width.

### What goes, what comes

* Goes: *As an app* (2B, done); every "added in the browser interface" sentence (2B, done: an empty shelf names the
  partner, `_arrive`).
* Comes: a **Settings** door on the hub; an **Add** on each shelf (3B fills what it opens); **"on <partner>"
  cards** with **Fetch** (4A fills them); a **wider column and more columns** on a tablet.

### The Settings door

* **First of the lower doors**, before the Guide: below the five doors that are what Parseh is for, since Settings
  is visited now and then. A solid card (the Guide's is dashed: it leads out of the app's own pages).
* It says *Computers to sync with, backups, reading help*, and carries up to two tags: the sync state (*synced
  4 min ago*, *Desk computer cannot be reached*, nothing with no partner) and the backup warning of question 5.
* **Not a ⚙ in the top bar.** The ⚙ is the settings sheet of the page in front (the brief); a second gear meaning
  something else would be one button with two meanings.

### Add on each shelf

| shelf | the button | what it opens (3B, 3C, 3D) |
|---|---|---|
| `/m/books/` | + Add a book | a bundle or a shelf zip from the device (`pickFile`); never "make a book" |
| `/m/videos/`, a channel's page | + Add a video | 3B's video flow; on a channel's page the channel is filled in |
| `/studio/` | + New document | a new document, or a `.md` from the device (3B, 3D) |
| `/exercises/` | + New deck | a new deck, or a deck file (3B, 3C) |

Review later and the hub have no Add: a flag is made in the reader and the player, and each shelf has its own.

| form | where Add is |
|---|---|
| phone upright (`narrow`) | a floating button low at the right, 56 px high, *+ Add* (TalkBack: *Add a book*), above the gesture bar; the shelf keeps 110 px free at its foot so the last card is never under it |
| phone sideways (`short`) | the same button, low at the right: the right rail of rule 3.8 with one action in it |
| tablet upright and sideways | a button beside the shelf's title, *+ Add a book*; no floating button |
| an empty shelf, any form | the same button also inside the empty shelf's words: one tap from nothing |

It hides while the on-screen keyboard is up. Why not a bar across the bottom: a shelf is for reading, and a bar
always there for an action used now and then takes a tenth of a phone's height (question 4).

### "on <partner>" cards and Fetch (4A fills them)

* **Where:** in the group of their language, after what is on the device (question 2). A dashed card, the title
  dimmed, a line *on Desk computer · 6 MB* and a **Fetch** button (48 px). A tap anywhere on the card opens the
  same sheet as Fetch: a bigger target, and a card that opens nothing reads as broken.
* **Fetch's sheet:** what comes and its size first (the text, pictures and reader; the narration or the film stays,
  each fetched later from the reader's or the player's ⚙), the room left on the device (question 6), then *Fetch ·
  6 MB* and *With everything · 218 MB*. The card then shows its progress (`Devkit.progress`, kept on the server, so
  it survives the background and a kill) and becomes an ordinary card in place when it is in.
* **The partner away:** the cards stay; Fetch is greyed and says *Desk computer cannot be reached*
  (`appframe.offline()`), here because here is where it matters.
* **No partner:** no such cards.
* **Videos:** a channel with no video on the device is a dashed channel card; on a channel's page each video not
  here is a dashed video card. The studio's library and the decks use the same card in their lists.
* **Counts:** a language's heading says what is here and what is elsewhere (*1 · 2 on Desk computer*); the chips
  and the hub's doors count what is here.

### Columns on a tablet

Decision 5 holds (1, 2, 2, 3). Two things are added:

* **The column widens with the form:** 760 px on a tablet upright, 1180 px on a tablet sideways (today 880 px in
  both: 200 px empty on each side sideways). The hub's doors go 1, 2, 2, 3 like the shelves.
* **A language's group is a block** (question 3). A language with fewer things than there are columns takes only
  their width, and the next language starts beside it; its heading stays above its own cards. Today the seeded
  shelf on a tablet sideways (seven languages, one book each) is seven rows of one card, two thirds of each row
  empty; as blocks it is three rows. The chips hide whole groups, so filtering still works.

### The keyboard, back, the background

* **Keyboard:** the shelves have no field (the `/` filter of decision 6 would be one; Add hides while it is up).
* **Back:** an open Add or Fetch sheet closes first; then the page goes back; on the hub, back leaves the app.
* **Background:** a fetch goes on in the server; its progress is read again on the way back (`Devkit.progress` by
  the unit's id). `onResume` re-reads the shelf, because a sync may have brought or removed things meanwhile: the
  cards are drawn again in place, the scroll kept on the same card (`Devkit.anchor`), never a reload.
* **Turning:** the columns follow the form at once (`devkit:form`); an open sheet stays open.

### Still open

* The studio's library and the decks: their top bars wrap on a phone (part one). 3B and 3C put Add there and mend
  the bar in the same change.
* Whether an "on <partner>" card says its light or its whole size (4A).
* A tablet upright's hub still ends two thirds of the way down (seven doors in two columns). Left as it is.

---

## Settings (3A)

### What it is today

* **On a computer**, `/settings/` is thirteen doors, each a page of its own (`lib/settingspage.py`, `DOORS`):
  Reading help, Network, Devices, Updating Parseh, LaTeX drawings, Speech to text, LM likelihood, Your prompts,
  Pictograms (ARASAAC), Linguistic analysis, Languages, Skills for your chatbot, Backups, About. Each page opens with
  the list of all the doors, and most carry a lock line *changed on the computer only*.
* **Devices** (`lib/devicespage.py`, `lib/syncpage.js`): this computer (its name; *a copy of another computer: give
  it its own identity*), the partners (state, *Sync now*), pairing (*Show a code*, or type a code, an address and a
  fingerprint), the questions waiting, the jobs (*send* and *accept*), what this computer holds, *Kept for a day*,
  the diff files, *Out of date*.
* **Backups** (`lib/backupspage.py`): everything (`lib/wholebackup.py`), your settings (`lib/configbackup.py`) and
  each shelf, each with the day of its last backup (`lib/backupdays.py`); loading a shelf's backup is done on that
  shelf's page.
* **In the app mode today** `/settings/` answers *not on this device* (`lib/appframe.py`, `PAGES`), and the hub has
  no door to it.

**What moved against the brief:** the brief speaks of "the day's automatic backups (`backupdays.py`)". There are
none, on a computer either: `backupdays.py` writes down **the day each backup was last downloaded**. The device
shows those days; whether it also reminds is question 5.

### The page

`/m/settings/`, one mobile page (added to `appframe.PAGES`, `lib/appbridge.js`'s `PAGES` and `MOBILE_PAGES`: without the second, the frame hides the hub's door to it, as the prototype found), built on `Devkit.panes`: **pane a
is the list of sections, pane b the open one.** Each row of the list says the section's name and one line of its
state (*Desk computer · synced 4 min ago*, *Last backup of everything 23 days ago*), so the list is itself the state
of the device. A section has its own address, `/m/settings/<section>/` (the same page, opened on it), so a link from
a notification or from the hub door's tags lands on it.

The sections, in this order: **Devices**, **Jobs**, **What this device holds**, **Backups**, **Reading help**,
**Languages and look**, **About**. What syncs and what could be lost first; what is set once last.

| form | layout |
|---|---|
| phone upright | the list alone; a tap opens the section on the whole screen, with *‹ Settings* at its top; back returns to the list. The section scrolls with the page, not inside a box |
| phone sideways | the same, one pane; the top bar folds while reading down; sheets are side sheets |
| tablet upright | the list beside the open section from 720 px wide (an 800 px tablet); one at a time below that (a 600 px split screen). Question 1 |
| tablet sideways | the list (about a third) beside the open section, each scrolling on its own; Devices open at first |

Sheets and dialogs are the kit's. The QR scanner is **the app's own screen**, full screen in every form (below).

### Devices

* **This device**: its name, which partners see, with *Rename*. *Give it its own identity* is absent: the app gives
  the identity (`PARSEH_APP_DEVICE`).
* **Each partner**: a card with its state (*reachable*, *cannot be reached*, *away since …*), when it last synced,
  what it holds that this device leaves out; *Sync now*, and *Forget…* (a dialog: nothing is deleted on either).
  *Sync now with every computer* when there are several.
* **Syncing in the background**: drawn **only when `ParsehApp.backgroundSync` is there and a partner is paired**.
  Three rows of 56 px: *Every hour, on Wi-Fi only*; *Every hour, on any network* (saying it may use mobile data);
  *Only while Parseh is open*; and the line *Parseh always syncs as soon as it is opened*. Read with
  `backgroundSync()`, written with `setBackgroundSync()`; Parseh stores nothing of it (the app is its store).
* **Pair a computer.** A line first: *On the computer: Settings → Devices → Show a code.* Then three buttons:
  * **Scan its code** (primary), drawn only when `ParsehApp.scanCode` is there (not through the launcher's door to
    a real phone). `scanCode()` opens the app's camera on the whole screen; the page draws nothing meanwhile. The
    camera screen (the Android app's to build) shows a frame, *Point the camera at the code on the computer*, where
    the code is on the computer, and *Cancel*; its back is *Cancel*. `null` comes back and the page does nothing. A
    payload (`parseh-pair:2?code=…&fp=…&at=…`) comes back and the page asks once: *Pair with Desk computer? At
    192.168.1.20:7654, fingerprint 4F:2A:…:9C.* Then the pairing runs with its progress, and the partner's card
    appears.
  * **Paste what it shows**: a dialog with one field, for a payload copied from the computer.
  * **Type its code**: a sheet with the code (capitals), the address (`inputmode=url`) and the fingerprint
    (optional), as the computer's Devices page asks them. Kept as a draft (`Devkit.draft`), since the person looks
    away at the computer and may switch apps.

  *Show a code* is absent: a device never listens, so nobody can pair with it from the other side.
* **Questions waiting**: a row each; a tap opens it in a sheet (the two versions and the choice, as the computer's
  question page has them); a diff goes out through `save`.
* **History**: *Kept for a day* and the diff files, folded under one row.
* Absent: *Out of date* (rebuilding is a job sent from the thing's own page, 4B), the notice *the Paired computers
  door is shut* (a device has no doors), the lock lines.

### Jobs

* **One switch: *Send heavy jobs to Desk computer***, with the line *each job is asked for on its own page; nothing
  is sent by itself*. The *accept* switch is absent; one sentence says the device never runs another's jobs.
* **The jobs sent** (4B fills it): the kind, the thing, its state in words (*waiting for Desk computer*, *recording
  on Desk computer*, *waiting for the review on Desk computer*, *done*, *failed: …*), and *Open* on the thing.
* No partner: *No computer is paired*, and a button to Devices. No switch.

### What this device holds (4A fills it)

What Parseh takes on the device and what is free, per kind and in all; the choices of `holding.json`'s `light`
(books without their narration, videos without their film, documents without their recordings, for what comes from
partners); the languages left out, as chips. The line *What this device made stays whole, always*.

### Backups

A device used alone is the only copy of what was made on it; the section opens by saying so in one sentence.

* **Everything** (the four shelves and the settings), **Your settings**, and **each shelf** (books, videos, studio
  documents, exercise decks): each with its **size said first** (*about 1.3 GB*), the day of its last backup, and
  *Save…* (`ParsehBridge.save`), *Share…* (`ParsehBridge.share`) and *Load…*.
* **Loading** starts with `pickFile`; then a sheet says the file's name, its size and what it holds (*7 books,
  3 channels, 12 documents, 4 decks and your settings*), the *Replace* switch as on a computer, then *Load · 1.3 GB*.
  Progress by `Devkit.progress`, so it is there again after the background or a kill. **Every load is here**
  (question 8): the mobile shelves have no backup buttons.
* What a device cannot hold is said, not failed on: a computer's backup carries the Anki card store and the clip
  tray, which a device has not; the load sheet says they are left out.

### Reading help

As the computer's page (`lib/lookuppage.py`) orders it: **your languages first** (those with books or videos), each
with its dictionary, translated sentences, translation model (run in the page, `lib/mt.js`) and, for Japanese and
Chinese, character parts; **other languages** folded under one row; **shared by every language** (English synonyms,
character components); and **Pictograms (ARASAAC)**, with its two sizes and its licence.

* Every *Get* opens a sheet first: the size (*61 MB*), the room left on the device, and *on mobile data it counts
  against your plan*; then *Get · 61 MB*. The row then shows its progress, which goes on in the background.
* *Remove* asks first: what is removed is large to fetch again.
* Absent: Linguistic analysis (the analyzers), Speech to text, LM likelihood, and the speech part of the reading
  help's status.

### Languages and look

* **Theme**: *As the device*, *Light*, *Dark*, *Sepia*, as four chips (the ◐ in the bar still turns through them).
* **The levels' names**, per language (`prefs`, twelve characters at most): a tap on a level opens a dialog.
* **Languages**: the eleven, read only, with what each has on this device. One line: *a new language is added on a
  computer*.
* Page zoom stays in the ⚙ sheet of each page.

### About

Parseh's version and the app's (`ParsehBridge.version()`); *When something goes wrong*: the fault report, *Share the
report…* (`share`, as text) and *See it* (a sheet); the guide and the licences. Absent: the installation paths and
the server's log path, which mean nothing on a device.

### Absent, not merely shut

Network (who may reach Parseh, the code shown, the port, the certificate), Updating Parseh, the stop button, LaTeX
drawings, Speech to text, LM likelihood, Linguistic analysis, adding a language and writing its prose, *Show a
code*, *accept jobs*, a new identity, *Out of date*, the list of all doors at the top of every page (pane a replaces
it), and every lock line *changed on the computer only* (a device administers itself). Your prompts and Skills:
question 7. Reached by address, each answers *not on this device* (`appframe.absent_page`), as it does today.

### The keyboard, back, the background

* **Keyboard.** The fields: the device's name, the code sheet, the paste dialog, a level's name. With the keyboard
  up on a phone sideways only the field and the sheet's foot stay (the kit). In the code sheet Enter goes to the
  address, and in the address Enter pairs; never while an IME composes. On a hardware keyboard Escape is back.
* **Back**: a sheet or a dialog closes first; then the section returns to the list (where the two are not side by
  side); then the hub. Where the list is beside the section, back goes to the hub: choosing another section is not
  a step.
* **Background.** The person leaves to read a code on the computer, to find a backup file, or while a dictionary
  downloads. The code typed and the open section are kept (`Devkit.draft`, the address); a download, a backup being
  packed or loaded, and a pairing are the server's tasks, shown with `Devkit.progress` and found again after a
  kill. `onResume` re-reads the partners' states, the time of the last sync and the jobs.
* **Turning**: the section stays open; from tablet sideways to phone upright the open section stays the one shown,
  and back leads to the list.

### Still open

* **Big files and the bridge.** `save(name, mime, bytes)` and `pickFile` carry the bytes through the page. A 1.3 GB
  backup cannot cross a WebView's bridge as text. Proposal for `docs/app.md`: `ParsehApp.saveUrl(path, name)` (the
  app reads the server's own file, with the key, and writes it where the person chooses) and a `pickFile` that hands
  the file to the server and gives the page a token. Small files keep today's calls.
* **The size before packing**: a new answer in the backups API, the sum of the files' sizes, quick, before the zip
  is made.
* **The kit**: two panes on a tablet upright need an option of `Devkit.panes` (two from a width, not only on
  `wide`), if question 1 is yes.
* A question waiting, drawn in a sheet: the computer's question page is a browser page; its content needs a mobile
  version.
* Where a job's notification lands (4B).

### Questions for the owner

1. **Settings on a tablet held upright.** (a) The list beside the open section, from 720 px wide: an 800 px tablet
   gets both; a 600 px split screen gets one at a time. (b) One at a time, as on a phone; two only sideways (the
   kit's default). *I recommend (a):* at 800 px a 300 px list beside a 500 px section is comfortable, and part one
   found a tablet upright half empty.
2. **Where things on a computer appear on a shelf.** (a) In their language's group, after what is on the device,
   dashed, with Fetch. (b) In a section of their own at the foot, *On Desk computer*. (c) Hidden until a chip *also
   on Desk computer* is on. *I recommend (a):* a person looks for "my Persian books", the chips already sort by
   language, and the dashed card and Fetch make the difference plain.
3. **A tablet's shelf when a language has one or two things.** (a) The groups as blocks side by side, each heading
   over its own cards. (b) A heading across the whole width, as today: one card and empty columns. (c) No headings
   on a tablet, the language a tag on each card. *I recommend (a):* the seeded shelf goes from seven rows to three,
   and the headings stay.
4. **Add on a phone.** (a) A floating *+ Add* low at the right. (b) A bar across the bottom. (c) A button beside the
   title, as on a tablet. *I recommend (a):* low for the thumb, and it costs no height; (c) is out of the thumb's
   reach, and (b) takes a tenth of the screen for something used now and then.
5. **A reminder to back up.** (a) The Backups row and the hub's Settings door say *last backup 23 days ago* in
   amber, once something made on the device is newer than the last backup and that backup is more than 14 days
   old. (b) As (a), and a notification once a week then. (c) Only the date, no colour. *I recommend (a):* a device
   alone is the only copy, but a notification about housekeeping is soon turned off.
6. **The free room on the device.** (a) A new bridge call, `ParsehApp.freeSpace()`, so every size said before a
   download also says what is left. (b) Say only the size. *I recommend (a):* a 342 MB dictionary or a 1.3 GB
   backup on a full phone should be refused before it starts, not half way.
7. **Your prompts and Skills on the device.** (a) Your prompts in Settings (export through Share, import through the
   file chooser, delete); Skills absent. (b) Both. (c) Neither: both stay on a computer. *I recommend (a):* copying
   a prompt into a chatbot app is the device's main way to make things, while a skill is a file a chatbot's phone
   app mostly cannot install.
8. **Where a backup is loaded.** (a) Every load in Settings → Backups; the shelves have no backup buttons. (b) Also
   on each shelf, as on a computer. *I recommend (a):* one place, and the shelves stay for reading.
