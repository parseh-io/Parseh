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

The brief's table, checked against the gallery and the launcher (`tests/lib/applaunch.mjs`, `FORMS`):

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
(`tests/lib/applaunch.mjs`: `startDevice`, `open`, `turn`, `keyboard`, `insets`, `fontScale`, `back`, `background`,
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

#### A tap while a sheet slides in (a0.7.5)

The Android session lost a tap on an exercise tile while the deck editor's add sheet slid in (tablet, 1 run of 2).
Measured with REAL touches (CDP `Input.dispatchTouchEvent`, touch emulation on, 50 taps
0–250 ms after **+ Add**, the slide forced to run; `tests/smart/page/app-foot.mjs` holds the slide at four moments and taps), a0.7.4's kit lost them: a finger at the place where the
vocabulary tile comes to rest opened its form 47/50 times on the tablet (3 fell on the scrim, which closed the sheet)
and 36/50 on the phone (3 opened another tile's form, 3 closed the sheet, 8 fell on a heading or the sheet's head and
did nothing); a finger on the tile where it was drawn at that moment did worse (28/50, 17/50: the browser acts on
what is under the finger when it comes **up**, and the tile had moved on). Scripted input lost nothing:
`element.click()` and Playwright's `tap()` (which waits for the tile to stand still) were 50/50 on both. So real
fingers were affected, and the fix is the kit's, for every sheet (`Devkit.sheet`): **a finger that comes down while
a sheet slides in ends the slide at once** (`.dk-snap`: no transition), so before it comes up the sheet is where it
rests, and the tap is hit-tested and acted on by the browser as any tap, against the sheet in its place. After: the
finger at the resting place 50/50 on both; click and `tap()` 50/50; a finger that chased the moving tile lands on
what rests under it (no finger follows a 200 ms slide, so that way is counted, not judged). A side finding: the slide
runs only when the browser computed the sheet's first place before the kit's next frame; otherwise the sheet is
simply there (the measurement forces the slide to run).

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

The kit holds them in one place (`Devkit.shortcut`, `data-dk-shortcut`, section 6): a plain key never acts from a
field (it types there); a Ctrl chord may (Ctrl+S saves the text being typed); while an IME composes no key that would
act (Enter, Space, a digit, `/`, an arrow, a Ctrl chord) reaches any handler of the page at all; with a kit sheet open
only that sheet's shortcuts act, and Ctrl+Enter is its primary action.

Checked by: `dev.page.keyboard.press(…)` with no field focused, and the effect read from the page
(`tests/smart/page/kit.mjs`, "a hardware keyboard's shortcuts"); then the same key in a field and mid-composition, and
nothing.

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

* Android's back, in this order: **closes the open sheet or dialog; then goes back one step in a flow; then to the
  page's parent** (below). It never throws away unsaved work without asking. A draft kept on the server is not
  unsaved work.
* Escape on a hardware keyboard is the same back, for what is open (a sheet, a step); it never leaves the page.

#### Back is up: the tree of parents (a0.7.3)

The owner, 2026-12-01: "the back button should not work like the back in a browser, it should always send to the
previous page instead": a back that followed the WebView's history had led him from one add to another one he had
left. **Back never follows history.** With nothing open on the page, the app's back key (`ParsehPage.onBack()`,
`lib/appbridge.js` `up()`) presses the bar's ← (`[data-dk-bar-item=back]`), and every ← goes to the page above:

| Page | Its parent |
|---|---|
| the hub `/` | none: back answers false and the app goes to the background |
| Books `/m/books/`, Videos `/m/videos/`, Exercises `/exercises/`, Documents `/studio/`, Settings `/m/settings/`, Review later `/later/`, Licences, *Not on this device* | the hub |
| a channel `/m/videos/<channel>/`, the player `/youtube/v/<id>/` | Videos |
| a reader `/books/…/reader/` | Books |
| a deck `/exercises/deck/…/` | Exercises |
| studying, cramming | the deck |
| a document `/studio/doc/<id>` | Documents |
| the editor (a document's) | the document |
| a note's editor | the book's reader, the video's player |
| a text `/texts/…` | Texts |
| the names page `/names/…` | the book's reader, the video's player |
| the prompt page `/studio/prompt` (on a device, the documents' add flow at its chatbot way) | Documents |
| add a book, its recording | Books |
| add a video | Videos |
| add a document | Documents |
| add exercises | Exercises |
| a Settings section on a phone | the section closes (its registry entry); then the hub |

A page with no bar and no `<meta name="parseh-up" content="/…">` goes to the hub. The parents are written where the
bars are made: `lib/appbar.js` (every page but the editor and the add flows), `lib/addflow.js` (`SHELF_OF`),
`static/appedit.js` (`leave()`).

#### Leaving never waits (a0.7.3)

The owner, the same day: the way back to the shelf "seems to not work for sooooo much time". The add flows' ← and
*Back to the shelf* waited for the draft's write to be answered before they moved, and a busy server held them.
Now every way out (the bar's ←, ⌂, *Back to the shelf*, the editor's ←, the back key) goes through `Devkit.leave(href)`:
each draft's last change is sent with `keepalive` (the browser carries it past the page's end) and the page goes at
once; a value too big for keepalive (over 60 KB: a video's transcript and prompt) is given 300 ms at most. What can
be lost: the changes of the last 300 ms to a value over 60 KB, when the server has not taken the request in that
time; every write before (each 600 ms of typing) is kept. A flow's *Done* clears its draft with keepalive and waits
1.5 s at most.

#### ⌂ Home (a0.7.3)

Every app page whose ← does not already go to the hub has **⌂** beside it in the bar (`Devkit.bar`, 48 px, named
"Home: the hub" for TalkBack): a plain way to the hub that waits for nothing the page is doing. The shelves have none:
their ← is the way home. With the app mode off nothing is drawn.

Checked by: open a sheet inside a step of a flow; `dev.back()` three times: the sheet closes, the step goes back,
the page goes back; with an unsaved change and no draft, the page asks first.

#### A back handler that throws (a0.7.5)

A handler in the back registry (`ParsehPage.pushBack`) that throws has **not** taken back: `onBack()` says the error
in the console and through the browser's own report of an uncaught error (`window.reportError`: the page's `error`
event and the WebView's console; the pages have no error report of their own), leaves the handler where it is, and asks the next one, then
the page's own `ParsehPage.onBack`, then `up()`. Until a0.7.4 a throw counted as taken, and a broken handler ate
Android's back key. Checked by `tests/app_back_home.mjs` (F): a throwing handler above a good one, and a throwing
only handler, which goes up to the parent.

### 3.7 The edges

* The page keeps out of the notch, the rounded corners and the gesture bar: `env(safe-area-inset-*)` on every bar,
  sheet and floating control. The launcher's insets: 32 px at the camera's edge, 24 px at the gesture bar.
* **No swipe starts within 24 px of the left or right edge** (Android's back gesture lives there).

Where the WebView does not give `env()` the insets, the app gives them through the bridge
(`ParsehPage.setInsets`, `--app-inset-*`): the kit's `--dk-safe-*` and `lib/mobile.css` take the larger of the two.

**The top edge is taken once, and followed at once** (a0.8.11). The insets come a moment after the page is drawn, and go
with a turn or a full screen, the bar's buttons as they were. So whoever measures a page's bar watches its whole box
(`ResizeObserver` with `box: 'border-box'`): the strip is the bar's border or padding, which the content box never shows.
One element keeps it: a page's own header, or the kit's bar where the bar is the page's (the editor's page keeps it
itself only while its bar is folded away); the kit's row *inside* a header never does, nor does it fold away without
that header. What a script places by hand asks `Parseh.insets()` ({top, right, bottom, left}, in pixels now): the gloss
cloud stays below the top bar while it is shown, and inside the insets everywhere, at every zoom: its last step, a book's and
a video's, is `Parseh.holdIn(top, height, roof, floor)`. `tests/smart/page/app-top.mjs`.

**Held sideways, the page keeps out of the notch by one rule** (a0.8.11): `lib/devkit.css` gives `<html data-app>` the two side
insets as its padding, so no page's column says it and a page added later has it. The bars in the page's flow run up under
the notch again, their insides clear of it. What is fixed to the window takes `--dk-safe-l` and `--dk-safe-r` itself, the
one pair every rule uses: never `env()` alone, which is 0 in the app (`tests/smart/fn/app-edges.py`). The player beside its
video measures its two columns from the window's edges, so each keeps clear at its own. `tests/smart/page/app-notch.mjs`
walks every page, and every page those lead to, with the notch at the left and at the right. The guide loads none of Parseh's
own scripts, so `html-guide/assets/guide.js` has a small `window.ParsehPage` of its own (the edges, back, resume) and
`guide.css` takes the edges as `--g-in-*`; until a0.8.11 its bar lay under the clock, where Android takes every touch.

**What is asked and what it is asked about share a short screen** (a0.8.11): the panel of a job sent to another computer
(`.pj-panel`, `lib/jobs.js`) takes 45 % of the height at most, 120 px held sideways, and scrolls inside; "gloss a stretch"
ends above it (`--pj-room`) and never has less than 9rem (11 in a video held upright).

Checked by: `dev.insets(true)`, then every control a fixed or sticky element draws lies inside the insets (the bar's
own background may run under an inset, edge to edge; what can be tapped may not) -- `tests/smart/page/app-pages.mjs` on every
app page; and the same with the bridge's insets and keyboard on a page whose window does not shrink
(`tests/smart/page/kit.mjs`, "the bridge's keyboard and insets").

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
* **Vertical text.** Japanese and Chinese may be set in columns (the reader's *Vertical* level, `.p4.vert` with
  `writing-mode: vertical-rl`; a studio block marked `vertical`). The columns scroll sideways **inside their own
  box**, never the page. What the kit draws -- sheets, dialogs, the keyboard bar, the select bar, a band, a pick bar,
  the ✎ -- is the interface's and is always read across (`writing-mode: horizontal-tb` in `devkit.css`), whatever
  it was opened from and even on a page whose body is set vertical; a sheet still comes from the bottom on a phone
  and from the right on a tablet. A field inside vertical text types across, as Android's own keyboards do.

Checked by: a field gets a composition by CDP (`Input.imeSetComposition`), then Enter: nothing is sent until the
composition ends. A Persian title at phone width: its `scrollWidth` equals its `clientWidth`, and the overflow is
not hidden. The Japanese fixture book in the reader with its vertical passage: a sheet and the keyboard bar are
across and in their places, and the page does not scroll sideways (`tests/smart/page/keys.mjs`, "vertical text").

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
  top or a scroll up. It goes only once the person has touched the page (a finger, a wheel, a key): a page that goes to
  a place by itself as it opens (a link to a paragraph, a saved place, a /later/ link) keeps it (a0.8.8).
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
| `data-keyboard` | `up`, or absent | the window shrunk while a field has the focus, `visualViewport` shrunk, or the bridge's height (`ParsehPage.setKeyboard(px)` fires `parseh:keyboard`, which the kit takes; `Devkit.setKeyboard(px)` is the same by hand); `--dk-kb` holds its height, `--dk-kb-over` the share lying over the window (all of it, from the bridge); event `devkit:keyboard` `{up, height}` |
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
Devkit.shortcut(keys, fn, {field, sheet, when}) -> off()
                                      // decision 6's keys ('ctrl+s', '/', ['1','2','3','4'], 'space', 'arrowleft'):
                                      // fn(e) for the key, newest first (false passes it on); a plain key never from
                                      // a field, a Ctrl chord only with `field`; not while a kit sheet is open unless
                                      // `sheet`. In markup: data-dk-shortcut="ctrl+s" on a button clicks it while it
                                      // can be seen (with a sheet open, only the sheet's own). Ctrl+Enter in a sheet =
                                      // its primary action. Mid-composition the keys that act are stopped at the
                                      // window, before any page's own handler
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
                                      // or discard. Devkit.draft.list() = every draft kept. A read of the server's
                                      // copy never puts an older copy over the page: it waits for a write in flight,
                                      // and one answered after something was typed is not applied
Devkit.progress(box, {key, poll(id) -> {state: 'running'|'done'|'failed', done, total, line}, every, note, onEnd})
  -> {track(id), stop(), id(), ready}
                                      // the task's id kept as a draft under `key`: after the background, a kill
                                      // or a reopened page the same call finds it and polls on; a resume polls at
                                      // once; a live region says the end
Devkit.say(text)                      // a polite live region (TalkBack)
Devkit.button(label, cls, title)      // a 48 px button, pressed the moment a finger lands
Devkit.insert(field, text, range?) / Devkit.wrap(field, before, after, range?) / Devkit.keepInView(field, barH)
Devkit.caret(textarea) -> {top, bottom, line}; Devkit.caretInView(textarea, barH)
                                      // (3D) a textarea's caret line in the window, measured in a mirror; keepInView
                                      // keeps a text that scrolls itself by its caret, then the page the rest
Devkit.lines(textarea, scroller) -> {fromText(), fromPreview(), toText(line, at), toPreview(line, at), save(), restore()}
                                      // (3D) a text and its preview by data-src-line; restore() by the block's words
Devkit.blockTap(container, {blocks, skip, onPick(block), scroller}) -> {clear(), picked(), mark(b), el}
                                      // (3D) a tap marks a block, a 48 px ✎ at its corner; back, a scroll, a tap
                                      // elsewhere clear it; what takes a tap inside the block keeps it
Devkit.panes(…, {layout: 'auto'|'one'|'two'|'stacked', onChange}) .layout(l) .mode() .toggle()
                                      // (3D) the layout the person chose, on every form
Devkit.keybar(…, {buttons: [{id, room, …}], more, moreLabel, moreTitle, moreSheetTitle})
                                      // (3D) More pinned at the row's end; on short with the keyboard up a second
                                      // row in place of the first (back or ‹ returns); `room`: the keyboard down first
Devkit.words                          // tap, hold, partnerName(), cannot(what, why)
Devkit.sheet({…, below: el, belowForms}) // (3E) on narrow and medium, keyboard down: its top at el's foot, the whole
                                      // width, the scrim only under it; the kit's own sheet otherwise. The head is a
                                      // <div role=group>, never a <header> (a page's `header > …` rules folded it)
Devkit.blockTap(…, {exclusive, when}) // (3E) exclusive: the page's own pointer/touch/click/contextmenu on a block never
                                      // run, the tap taken on its pointerup; when(): only while it says so. The ✎ acts
                                      // on its pointerup too (no click after a cancelled touchend)
Devkit.band({title, cover, actions, done, onClose}) -> {el, close(), setTitle(), buttons}
                                      // (3E) a bar for a mode over the page's top bar, as tall, ✓ Done first, in the
                                      // back order; on wide it ends at a side sheet's edge
Devkit.pickBar({text, actions, onClose}) -> {el, setText(), close()}
                                      // (3E) a bar at the foot while something is picked on the page; back drops it
```

### Drafts on the server

* **Where:** `config/drafts.json` (`lib/drafts.py`, `STORE`), one JSON file. Not `.tmp/`: that is swept of
  anything older than a day at every start (`lib/scratch.py`), and a draft left over a weekend must still be there.
  At most 200 drafts and 2 MB each; one untouched for 60 days goes at the next write.
* **Never synced:** `lib/syncunits.py`'s `config_files()` lists the config stores that sync and this is not one,
  so `lib/synclog.py` never sees it; `tests/smart/fn/app-drafts.py` holds it (no unit, `units_for` empty,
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

`tests/smart/page/kit.mjs`, `tests/smart/journey/kit.mjs` (through `tests/lib/applaunch.mjs`, headless, by touch, in the five forms) and
`tests/smart/fn/app-drafts.py`; and `tests/smart/page/app-pages.mjs`, which holds every app page (the hub, the shelves, Settings, the
add flows, a deck, the exercise form, the editor, a note's edit, `/studio/prompt`, the reader and the player in their
edit mode) to the checks of 3.1 (nothing only on hover), 3.7 (the edges), 3.12 (font scale 2 with zoom 200 % in
light, dark and sepia) and 3.13 (the accessibility tree), in the seven forms. The kit's tests prove themselves on a deliberately broken kit (`python3 tests/smart/run.py --prove kit`): the
keyboard changing the form, and back leaving the sheet open, are each caught.

### Not in the kit (left to the surfaces or to 2B)

* What each hardware-keyboard shortcut does on a page (the deck's `/`, the editor's Ctrl+S, the study page's grades,
  the reader's and the player's arrows) stays the page's: the kit gives the shared guard and `Devkit.shortcut` /
  `data-dk-shortcut` for a page that has none of its own yet.
* The deck page's own selection is not yet moved onto `Devkit.select` (3C does that).
* `ParsehPage.onBack` / `onResume` themselves are 2B's; the kit pushes into them and listens to
  `visibilitychange`.

---

# Part two — the surfaces

Each section is written and agreed just before its surface is built.

* **The hub and the shelves** (2B, 3B, 4A) — below, agreed 2026-11-25.
* **Settings** (3A) — below: agreed (2026-11-25) and built (its "As built").
* **Every add flow** (3B) — below: agreed (2026-11-25) and built (its "As built").
* **The exercise form and the deck pages** (3C) — below: agreed (2026-11-25) and built (its "As built").
* **The editor** (3D) — below: agreed (2026-11-26) and built (its "As built").
* **Editing inside a video and a book** (3E) — below: agreed (2026-11-26) and built (its "As built").
* **What a device holds** (4A), with the recordings list of a book held without them — below: agreed (2026-11-26)
  and built (its "As built").
* **The jobs a device sends** (4B) — below: designed, agreed (2026-11-26) and built (its "As built").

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
* **Videos: Watch from <partner>** (owner, 2026-11-25; `docs/sync.md` decision 7): a video card on the partner
  offers *Watch from Desk computer* beside *Fetch*: the light parts come in, the film plays streamed through the
  device's own server, nothing of it is written here. The same choice is in the player of a video held without its
  film. Away, it is greyed like Fetch. Books' narrations are not streamed: fetched per recording, as before.
* **Videos:** a channel with no video on the device is a dashed channel card; on a channel's page each video not
  here is a dashed video card. The studio's library and the decks use the same card in their lists.
* **Counts:** a language's heading says what is here and what is elsewhere (*1 · 2 on Desk computer*); the chips
  and the hub's doors count what is here.

### Columns on a tablet

Decision 5 holds (1, 2, 2, 3). Two things are added:

* **The column widens with the form:** 760 px on a tablet upright, 1180 px on a tablet sideways (today 880 px in
  both: 200 px empty on each side sideways). The hub's doors go two to a row in every form but the wide one, which has four (a0.8.7: serve.py `HUB_ROWS`).
* **A language's group is a block** (question 3). A language with fewer things than there are columns takes only
  their width, and the next language starts beside it; its heading stays above its own cards. Today the seeded
  shelf on a tablet sideways (seven languages, one book each) is seven rows of one card, two thirds of each row
  empty; as blocks it is three rows. The chips hide whole groups, so filtering still works.

### Finding things on a shelf (a0.7.3, P1)

The owner's point 5 of 2026-11-30: one video among fifty could not be found. Every shelf now carries **one find
bar**, the same script and style everywhere (`lib/shelffind.js`, `lib/shelffind.css`; the markup from
`lib/shelffind.py`): the computer's `/books/` and `/youtube/` and its channel pages, the device's `/m/books/`,
`/m/videos/` (the channel cards, or in the app the videos under their channels' headings) and `/m/videos/<channel>/`.
The studio's library keeps its own search row (a server search, `store.list_docs`, with "search in the text too"),
folded the same way and given the same orders.

* **The search** filters as it is typed, on what the page carries -- no network, so it works with the computer away
  and on a library opened off the disk. A thing's words are written into its card (`data-find`): titles native,
  Latin and English, channel, author, blurb, the language by its English name, its own name and its code. Every word
  typed must be found. Both sides are folded by `find_fold` (`lib/languages.py`, and the same function in the
  script; `tests/smart/page/hub-shelves.mjs` holds the two to each other): case; accents and vowel marks (NFKD, the combining
  marks, the harakat, the Hebrew points, the nukta; NFC again so the kana keep their voicing); the joins nobody types
  (tatweel, ZWNJ, the direction marks); the Persian and Arabic spellings of one letter (ي ى ئ → ی, ك → ک, ة ۀ ە → ه,
  أ إ آ ٱ → ا, ؤ → و) and the joining forms; the digits of Persian, Arabic and Devanagari. `languages.fold` (tags,
  slugs, alignment) is untouched.
* **The order**: Recently added (the default: `video.json`'s `added`, a book's `added`/`created` or else its
  `book.json`'s date), Recently opened, Title; remembered per kind of shelf on this device. "Opened" is this
  device's own record, `localStorage.parseh_opened` (an address → a time, the 400 latest), written by `parseh.js` when
  a reader or a player opens and by the find script when a card is followed; on `/m/books/` the toolbox's reading
  place (`prefs.places`, any device) counts too. A channel's group moves as one, its newest (or last opened) thing
  standing for it; the "No channel" group stays last; the languages keep the registry's order.
* **The channels** (videos): a select of every channel with its count. Picked, the page scrolls to the channel's
  heading and opens it; a page without that heading (a channel's own page) goes to the channel's page.
* **The folds**: each channel heading -- the channel card on the computer and on `/m/videos/`, the app's heading --
  gets a button (**▸ 8 videos** / **▾ 8 videos**) that shows or hides its things where they are, the card's link
  not followed. Shut at first on the computer and on the mobile pages (the shelf looks as it did: channels),
  open at first in the app (it showed the videos); remembered per page on this device
  (`localStorage.parseh_find_fold`). A search looks through shut groups.
* **With the chips**: the search hides with its own classes (`.find-out`, `.find-folded`), never `hidden`, which is
  the chips'; a thing shows when both let it. An empty result says so and offers **Clear the search**; when the chip
  hides what the search found, it says how many are in other languages and offers **Show every language**.
* **The keyboard and the screen**: the field, the order, the channels and the fold buttons are in the tab order; `/`
  puts the cursor in the field, Escape clears it. The field takes the direction of what is typed (`dir=auto`). One
  row on a wide screen, the field on its own row under 540 px; 44-px targets on a touch screen, 48 px in the app.
* **Offline**: the two files are in the app's shell (`lib/offline.py SHELL_EXTRA`).

### Finding what is on <computer> (a0.8.3, item 5)

The owner, 2026-12-08: with a large library the "On <computer>" cards could not be used (the studio least of all:
every document of the computer's in one long list after the device's own). His answers of 2026-12-09: one shared
bar, built at once, the same control in the same words and place in every door that lists things a device can take;
*Take all N shown* in the studio only. The data and the routes stay as they were; one route is added for Take all.

* **One piece**: `lib/takebar.js` and `lib/takebar.css` (`ParsehTakeBar.mount`), knowing no door. `lib/appholds.js`
  loads them and mounts the bar on each door, in the app mode only and only with a computer paired: the books
  (`/m/books/`), the videos (`/m/videos/`, its things under their channels' names) and a channel's page, the studio's
  documents (`/studio/`), the decks (`/exercises/`), the Words pairs (`/words/`, the list of every language) and
  Settings -> What this device holds.
* **The bar**, top to bottom: **Find by title or language** (filters as typed, folded as `lib/shelffind.js` folds,
  the language's English name, own name and code found too; no spell-checker, its clear button in the page's
  colours); the chips in one row that scrolls sideways, its ends fading where more chips are out of sight --
  **Every language ▾** (a select: each language with its count, its own name isolated so a right-to-left one keeps
  to itself: *Persian · فارسی · 14*), **Every kind ▾** (only where there are several: Settings), **N new on
  <computer>** when there is something new since the last look (the shelf's *New* mark, `/m/holds/api/new`; next to
  the selects, where a phone held upright still shows it), **On this device** · **Without its recordings** (*Without
  its film* on the videos; absent where a kind has none: decks, Words pairs) · **On <computer>**, one at a time,
  tapped again to clear; then a line saying what is shown and naming every filter that is on (*1 of 151 books
  shown: Italian · On Desk computer* · **Show all**), so a chip scrolled out of sight still says itself. Every chip
  says how many it would show. The colours are the kit's (`--dk-*`, worked out on `<body>`), so the bar takes the
  palette chosen in Settings on every door, the studio's documents and decks too.
* **New since the last look**: a door with the bar tells the device it was looked at 4 s after its list is drawn
  (`POST /m/holds/api/seen`), so at the next look only what came since is *new* (decision 9). What the computer
  held when the device first pulled from it was there at the pairing and is never *new*: that pull records its
  things as heard at time 0 (`lib/syncexchange.py`, `first_seen`), so it does not matter whether the pairing's
  answer (which sets *seen*) came before the first sync or after it.
* **The computer away**: a door asks at once whether its computer answers (`/m/holds/api/reach`, one cheap ask, 4 s)
  and again every 20 s while it does not, and when the app comes back; while it does not, a line over the list says
  *<computer> cannot be reached now: what is on it can be taken when it answers again* with **Try again**, and every
  card's Take waits. The line lies over the count, in the row of 48 px the count always has, and a card's own *<computer>
  cannot be reached* stands beside its buttons: neither moves the list (a0.8.11). The next press on the bar gives the
  line a row of its own, and the count is back.
* **What is taken stays in sight**: a thing taken while **On <computer>** is the filter stays in the list, drawn as
  it is now (on this device), until the person changes a filter or the search; the filter the person chose is never
  changed for them.
* **The list**: grouped by language in the registry's order, each group a 56 px heading (*▸ PERSIAN فارسی*, under it
  *2 here · 14 on Desk computer*) that folds it; within a language what is here first, then what is on the computer,
  and on the videos each channel's things together under its name (a link to the channel's page). A list of more
  than 24 things starts folded, and is so from its first picture (a0.8.11: the computer's things join the device's in
  one step, `bar.away`, and a list its page draws again is grouped at once: until then it stood open for 60 ms and closed
  under the finger); a search, a filter or a language chosen opens the groups that hold something. A
  list where every language holds one thing (the Words pairs) stays flat. One column on a phone, two from 600 px,
  three from 1000 px.
* **Nothing that can be pressed moves by itself** (a0.8.11). On a device with a computer paired, the six lists (books,
  videos, a channel's, documents, decks, the Words) stood open with the device's own things from about 65 ms, and were
  put in groups with the computer's at 200 to 400 ms: of eight books held in between, eight were gone from under the
  finger. Now the server, which knows that a computer is paired, sends such a page with its list out of sight
  (`lib/appholds.py waiting`, put in the head by `serve.py send_html`: `<html data-ah-wait>`, the room kept, after half a
  second a quiet *Putting together what is here and what is on <computer>…*). `lib/appholds.js` asks its questions all at
  once (`gather`), waits for the page's own list where the page draws it (`data-drawn`), for the styles and the letters,
  and groups, marks and shows the list in one step (`place`, `show`), at the place it was left.
  * **Never left hidden**: the head's own script takes the mark off after two seconds (`WAIT`), whatever became of the
    other scripts, the questions or the computer. The list is then as the page drew it, and stays so: when the answers
    come, a line under the list says *31 books more on <computer>* with **Show** (`later`), and only that press, or the
    page opened again, puts the list in order. A list that had nothing to press yet is put in order as it first comes.
  * **A finger already down** when the list appears presses nothing of it: it came down on an empty page.
  * **As the last launch knew it** (the decks, the Words: `lib/lastknown.py`): in sight at once, faded, and not to be
    pressed until this launch's is in its place; the Words' can be after the two seconds.
  * **The app brought back**: what is on the computer is asked again; the same, nothing is drawn again; changed, the line
    over the list says *What is on <computer> has changed*, with **Show**.
  * With no computer paired, none of this is in the page. `tests/smart/page/sync-holds-steady.mjs` holds each answer back
    in turn and looks, between any two tasks of the page, at everything that could be pressed.
* **Kept per door on this device** (`localStorage parseh_takebar:<door>`): the search, the chips, the open groups,
  and the place -- the thing at the top of the screen and its offset, written on a scroll, a tap on a thing and
  leaving the page. The list goes back to it once, as it is shown, and not again a second later (a0.8.11). Coming back (Back, the hub, a restart) finds the list as it was, at that thing.
* **The items**: each line of an item set the way its own words run (a Persian title or description at the right),
  where the page gave it no direction; the shelf card's second line stands down when it only repeats the title and
  the author; a thing of the computer's shows its title in three lines at most (the whole of it in its label); a page
  with the floating **+ Add** keeps room under its list for the last card's Take. On the Words door every language's
  row says what there is for it (*practice pack here*, *a pack on <computer> · size* with its own **Take · size** --
  the pack asked for, then its pair's page, where its coming is drawn -- or *no pack here or on <computer>*). The
  Exercises door counts *exercise decks*.
* **What stands down**: on the shelves the page's cards are moved into the bar's list and the shelf's own find bar
  (`lib/shelffind.js`: its search and order), its language headings and the head's language chips are hidden; on the
  studio and the decks the head's language chips are hidden (the page's `hidden` is overruled inside the list) and
  their lists stay the page's own, grouped in place and grouped again when the page redraws them; the studio's own
  count under its list (*2 documents*, the ones here) stands down for the bar's line. The *N new on
  <computer>* button over the shelf is the bar's chip now. The studio's 🔍 (its server search, *in the text too*)
  stays. A video whose computer named no channel stands under *No channel*. A thing taken on a shelf: the page is
  reloaded once the shelf's page has it (before, a reload could come first and show it nowhere).
* **Take all N shown · size** (studio only): under the bar, counting the documents the search and the chips show
  that are on the computer (one already on the device is not counted); the line over it says how many of what is
  shown that is (*14 of 110 documents shown: Persian · 12 on Desk computer*). Its sheet says the count, the size
  together and the room free and left after, before anything is fetched, in figures fine enough to differ (*2 MB
  free · 1.99 MB left after*); refused when it will not fit. Then ONE task of the
  device's, `POST /m/holds/api/take-all {owners}` (`lib/appholds.py take_all`: each document chosen at once, as a
  Take chooses it, then all brought light by ONE pull from the computer -- one exchange per document took minutes
  for a few dozen), drawn under the bar by `lib/tasklist.js` (its bar, Stop,
  Start again, in the bar's own buttons; its line says how many have come, *Taken 3 of 12 from Desk computer*, from
  the first moment); a restart goes on with what is not here yet (resumer `take-all`, `serve.py`). When it ends the list
  is drawn again, the place kept.
* **Settings -> What this device holds**: the rows by kind and *On <computer> only* became one list of every thing,
  here and on the computer, under the bar (the Kind filter stands for the rows by kind); each row says its kind,
  state and size (the size never alone on a line) and keeps its buttons (Free, Where it is…, Take, Open); the rows
  stand apart, each under a rule.
* **The finger**: every chip, heading and button 48 px or more, the Take all task's *Stop* and *Start again* under
  the bar too (the bar's rule outweighs the download piece's 44 px floor); *Take all* keeps the gesture bar's inset below it.
* **Decided with the owner (2026-12-11)**, his answers to the phase-2 review's questions:
  1. **The studio's own 🔍 stays** beside the bar's search field (T1): the bar finds titles and languages, the 🔍
     the studio's server search, *in the text too*.
  2. **"Take all N shown" keeps his wording** (T2), with the count line beside it saying the same number (*14 of
     110 documents shown: Persian · 12 on Desk computer*); the button does not name the computer.
  3. **A thing taken under *On <computer>* stays in sight** there until a filter or the search changes (T3), as
     *What is taken stays in sight* says above.
  4. **One name, *Exercise decks*** (T4): wherever the app's pages name that kind among others it is *exercise
     decks* -- the Exercises door's count, Settings' Kind filter, the rules grid's column (*Exercise decks*), a
     row's kind in What this device holds (*Exercise deck*), the select bar and Delete box on the Exercises door,
     Settings' *Recently deleted exercise decks*, the first sync's counts. A deck's own name, *this deck* on a
     deck's own page and Anki's decks are other senses and keep their word.
  5. **Not "new" after the pairing, mended in a0.8.3** (T5): what the computer held at the pairing is never *new*
     at the first look, whichever came first, the pairing's answer or the first sync (*New since the last look*,
     above).
* **Seen** (`tests/app_takebar.mjs`): right after the pairing nothing is *new* (the answer posted before the first
  sync, as the suite does); a computer holding 360 things in nine languages (`tests/app_device.py
  take-library`), at 390, 768 and 1133 px: in each door one thing found by search, narrowed by a filter, taken, and
  the place found again after going away and back; at 390 px, a fresh review of its pictures:
  new since the last look, a long title, Persian at the right, the room's figures,
  the field, the Settings rows, the computer away, dark chosen in Settings on the documents and the decks.

### The keyboard, back, the background

* **Keyboard:** the shelves' one field is the find bar's (a0.7.3, above; `/` reaches it); Add hides while the
  keyboard is up.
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
* **Each partner**: a card with its state (*reachable*, *cannot be reached*, *away since …*), how its last sync
  ended (*synced 5 min ago*, or *the last sync failed 2 min ago: <why> · the one before succeeded 1 h ago*),
  what it holds that this device leaves out; *Sync now*, and *Remove…* (a dialog: nothing is deleted on either).
  **As a person reads it (a0.8.3 phase 2):** the *why* is the reason in words, without its kind (*Unreachable:*) and
  without the addresses tried, and it is said once: the line under the card (`lib/syncprogress.js`) shows what a
  sync moved (*3 received · 0 waiting*), never a failure, which is the card's own line. Whether a computer answers is
  this launch's verdict: the faded first drawing (the last launch's) says nothing of it, and a computer synced with
  is never *not tried yet*. Unpairing is **Remove…** here and on the computer's Settings → Devices (it was *Forget…*
  here, *Remove* there). On two panes (tablet sideways) the bar says *Settings*, the list's own heading kept for a
  screen reader; unticked boxes and rounds take the palette's colours (`color-scheme: dark` in dark).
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

* **Everything** (the four shelves, the Words, the Texts and the settings), **Your settings**, **Your Words** (a0.8.11: the card of docs/words-files.md, its own two buttons), and **each shelf** (books, videos, studio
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

**The same offers as the computer's page** (a0.8.3, TO-DO §4). Each language's fold opens on a *Glossed in* picker
(every language, as `/settings/reading-help/`), its first choice what the shelf is glossed in, English where nothing
is; under it that page's rows for the pair picked: the dictionary and those of its varieties, the translated
sentences of the pair (and of every other pair already here, to remove) and of its varieties, the translation model,
character parts, word models (Chinese) and the frequency list. A row that cannot be got says so in the page's words
(*Not available*, *No model*, *Too few yet*, *After the dictionary*, *None to get*) with its reason, and no button.
The pictograms offer every language ARASAAC has words in, as boxes (English ticked where none is here; one that is
here has its *Remove*; Japanese and Hindi say why they are not offered), and both sizes; *Get* asks the server's plan
for what is ticked. Before a0.8.3 the fold had one pair (English studied gave English glossed in English: nothing)
and the pictograms were English only. `tests/app_reading_pairs.mjs` compares the two pages' lists, every language
by every gloss, and the pictograms' languages and sizes.

**As a person reads it (a0.8.3 phase 2).** A sheet's or a dialog's title keeps the
names' capitals (*Get translated sentences · English–Italian*: only a first common word is lowered). A row's *· 55 MB*
or *· No model* never leaves its dot at the end of a line. Chinese's *Word models*, once here, have their **Remove**
(`/lookup/api/dropwords`, `lib/getwords.py remove`, the app mode only: there the analyzer does nothing without them,
so nothing fetches them back behind the person's back; its dialog says a chunk's words are then divided by hand).
**Decided with the owner (2026-12-11)**: *Remove* for Chinese's word models is the app's only; a computer keeps them
with its analyzer, by design (S1).
The pictograms' fetch is drawn **in their own card**, where Get was tapped: the piece every download has (bar, count,
**Stop**, **Start again**, `lib/tasklist.js`), and no Get beside it while it runs. The pack's own pictures are one
button, worded as on the Words door: *Get the pictures for Words · 103 KB…*.

**Every download's piece, one name per action (a0.8.3 phase 2; `lib/tasklist.js`, `lib/tasksay.py`).** Whatever goes
on with an unfinished download or install is **Start again** on every page -- the piece, Settings → Pictograms,
Speech to text, Linguistic analysis, the computer's Reading help, this section, the Words door -- never *Carry on*,
*Try again* or *Install again*; a stopped download's other button is **Close** (the piece goes, what arrived stays),
not *Cancel*. Stopped, failed or done, the piece's heading names the thing (*The ARASAAC pictograms*), not what it
was doing (*Getting …*), and the Working… pill says *Done: the practice pack from …* on two lines at most. Its
buttons are 44 px tall at least in the app's forms and on any touch screen (48 px under the take bar, its own rule); sizes are said in decimal units, as
the buttons beside it say them. A failure is badged *Did not finish*, a stop *Stopped* (Speech to text).
**Decided with the owner (2026-12-11)**, his answers to the phase-2 review's questions:
1. **A stopped download's second button is *Close*, not *Cancel*** (S2): it dismisses the piece and keeps what came.
   A failed task, and a task that is not a download, keep *Cancel*.
2. **Linguistic analysis's *Start again* begins from the start** (S3), under the same name as the downloads that
   resume (one name for one action); pip cannot resume, and the note under it says so.
3. **Retries that are not downloads keep *Try again*** (S4): the player, the offline page, the html export, the
   decomposition.

**The translators, as built (a0.8.3, more translators; no design stop, by the owner's word "Yes, pictures after").**
Where there was one *Translation model* row for the pair picked there is one row per translator the device has, in
the registry's order (`lib/translators.py` `rows`; `/lookup/api/status` carries each pair's `translators` per
language, what changes with the pair, and `translators` once, what does not), drawn as the computer's page draws
them (`lib/lookuppage.py` `translatorRows`, `lib/appsettings.js` `trRow`), each `data-item="model:<a>-<b>~<id>"`:

* *<name> · Italian → English*, then ✓ and its size where it is here, or its size to get (*1.4 GB*); under it where
  it runs (*Runs inside the reader itself.*, *Runs on the computer Parseh runs on.*, *Runs in the Parseh app, on this
  device.*), *One download for every pair it translates.* for a `shared` one, *Needs about 2.4 GB of memory while it
  works.* where its `memory` is given; its maker and licence (the licences page's own credit), and *Its licence
  allows non-commercial use only.* where the licence is (`translators.noncommercial`).
* **Get** (the same sheet: size, room, mobile data) and **Remove** (the dialog says first, for a `shared` one, that
  it goes for every pair), through `getmodel` / `dropmodel` with `provider`. A model that serves several directions
  (OPUS-MT's, `lib/getopusmt.py`): the sheet of a second direction says *nothing to download: its files are on this
  device already, for another of its directions*, and Remove says first *Its files stay on this device for French →
  English, which the same model translates.* (the row's `keeps_for`) in place of the size to download again.
* The one in use says *● In use*, alone or among others (a0.8.3 phase 2: with one installed the page never said
  that it makes the pair's reading); where two or more are here for the direction, *, as you chose* after a choice,
  and each other one has **Show this one** (`POST /mt/api/prefer`). An installed row's buttons stand in one column at
  its end (`.as-acts`: **Show this one** over **Remove**), in every form.
* A licence is a link wherever it names one the licences page links (`notices.licence_links`: OPUS-MT's *CC-BY-4.0
  or Apache-2.0, by model* links both), drawn as the text it stands in, underlined, never the browser's blue.
* No translator the device has can have the pair picked (Persian glossed in Italian in the app): one more row,
  *A machine’s reading · Persian → Italian · Where to turn*, says so and where to turn (a gloss one of them has; a
  computer's Parseh, which can get a translator for any two of its languages).
* A translator that cannot have the pair: *– No model* and its `why_none` (the first translator's: its models go to
  and from English only), no button.
* A pair beside the one picked is listed for what it keeps, under its own heading (*Kept for Persian → English*,
  `data-beside`): its installed translators only, to remove; a `shared` one is the pair picked's and is not listed
  again. A card's *N of M* takes the translator a *get everything* fetches for the pair picked (`model_by`); its
  *… here* is every byte the card holds -- every installed translator, a pair beside included, a `shared` one once.
* A translator that needs the app (`needs: "app"`) is listed only where `ParsehApp.translator` is there.
* After a choice, a get or a removal the page calls `ParsehMT.forget` (the device's settings page loads
  `/lib/mt.js`), which every open page hears (a `BroadcastChannel`, `parseh:mt-forget`): a reader drops the lines it
  had and asks again who translates.

The four forms draw the same rows (each row's line wraps; nothing sideways): `tests/smart/page/glosses-translators.mjs`, the
computer's page too.

Chinese's word models are offered when the analyzer's packages are here (`segmenter.installed`), not when it can
already cut (`segmenter.available`, which in the app mode waits for the word model): asking the latter made the
models impossible to get on a device.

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

### Decided with the owner (2026-11-25)

Asked one by one; every recommendation taken.

1. **Settings on a tablet upright:** the list beside the open section from 720 px wide; one at a time below.
2. **Things only on the partner:** in their language's group, after what is here, dashed, with *Fetch*.
3. **A tablet's shelf with small groups:** the groups as blocks side by side, each heading over its own cards.
4. **Add on a phone:** a floating *+ Add* low at the right; beside the title on a tablet.
5. **A reminder to back up:** amber *last backup N days ago* on the Backups row and the hub's Settings door, once
   something made here is newer than a backup over 14 days old. No notification.
6. **The free room:** a new bridge call `ParsehApp.freeSpace()`; a download that will not fit is refused before it
   starts.
7. **Prompts and Skills:** your prompts in Settings (export through Share, import through the file chooser, delete);
   Skills stay on a computer.
8. **Where a backup is loaded** (this question and 3B's question 2, put as one): Settings → Backups is the one place
   with backup buttons, the shelves get none; a backup zip picked in an Add flow anyway is recognised and offered for
   restoring.

The owner added, the same day: **a video's film or sound on the partner can be watched streamed** instead of copied
in (see "on <partner>" cards above and `docs/sync.md` decision 7); books' narrations are not streamed.

### As built (3A, a0.7.1)

* **Files.** `lib/appsettings.py` (the page, `/m/settings/api/…`: `summary`, `free`, `sizes`, `holds`, `levels`,
  `fault`, `task`, and `backup-look` / `backup-load`), `lib/appsettings.js`, `lib/appsettings.css`;
  `lib/appshelf.js` / `.css` (Add, the groups as blocks, the hub's columns), loaded by `lib/appbridge.js` in the app
  mode only. The hub's door is `appsettings.hub_door()`. Tests: `tests/app_settings.mjs`, `tests/smart/fn/settings-app.py`.
* **Every action goes through the computer's own routes** (devices, backups, the reading help, the pictograms, the
  prompts, `/__prefs`); what is new is the device's: the reminder, the sizes before, the free room, a backup brought
  in (looked at under a token, then loaded as a task found again after a kill).
* **The reminder** (decision 5) counts what sync's log says THIS install changed (books, videos, documents, decks,
  prompts, languages, LaTeX themes), per shelf against that shelf's last backup (everything counts for all).
  Never backed up and something made here: *No backup yet of what you made here*.
* **Moved against the design:** *Your prompts* is a section of its own (decision 7), before About. Share is drawn
  only for a backup under 64 MB (a share sheet takes bytes); above, Save only. Saving a backup asks for room for two
  copies (packed in `.tmp/`, then written out). Loading always merges the settings as a computer's Load does with no
  choice made. The question waiting opens a sheet with its choices only: the two versions side by side still need
  a mobile version of the computer's question page. *Holds* shows the room per kind; the choices are 4A's.
* **The kit:** `Devkit.panes(…, {twoFrom: 720})`, two side by side on a tablet upright from 720 px (decision 1).

### As built (a0.7.1, fixes A)

* **A question waiting** is drawn as the computer's choice page is (`lib/devicespage.py`): a full sheet with the two
  versions, *This device* and the partner by name, each with its summary, its *Keep …* and the diff of what keeping
  it throws away; stacked on a phone (`narrow`, `short`), side by side from `medium` (a tablet, a 600 px split). A
  deletion says what happened, with its two answers. The list names each by its things' titles and what happened.
* **Words**: no sentence says *the computer* as if there were one: the partner by name, else *a paired computer*;
  pairing speaks of *your computer* (the one being paired) and *the Parseh at <address>*.
* **The device's name** is the app's (`PARSEH_APP_NAME`, else *Android device*; docs/app.md), never `localhost`.
* Tests in `tests/app_settings.mjs`: the question by touch in a phone and a tablet, answered; the typed code's draft
  back after a reload and after the server is killed and started again; the name seen on both sides.

---

## Every add flow (3B)

*Agreed with the owner 2026-11-25 (see "Decided" at the end).* How a person with only a phone or a tablet brings in a book,
a video, a document and exercises. App mode only: with it off, none of these pages exists (`lib/appframe.py`
answers "not on this device") and the phone's browser on a computer stays a reader.

A static prototype of every flow, on the kit, is in `.claude/a071-build/proto-3b/` (not a product path); it was
shown in the launcher (`tests/lib/applaunch.mjs`, seeded tree, limits on) at the addresses below through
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

**The round trip with a chatbot (a0.7.3; `docs/chatbot-round-trip.md`, `lib/roundtrip.js`).** A prompt goes as a
**file** first: *Send to a chatbot…* hands `parseh-prompt-<title>.md` to Android's share sheet
(`ParsehApp.shareFile`, else `ParsehApp.share` through the bridge, else the Web Share API, else a download) with
"Follow the instructions in the attached file", and the prompt's closing section asks for the answer as a file
(`parseh-answer.json`) or, chosen on the page, in batches of 40 captions. The answer comes back by *Choose the
answer file*, or shared to Parseh from the chatbot app (`POST /__answers/incoming`, given to the page whose draft
says it waits). Under *Or copy it in parts*, one *Copy* button per part, cut between captions to fit the chatbot
chosen (remembered on the device), each ticked **only when the copy worked** (`ParsehApp.copyText`, read back with
`ParsehApp.pasteText` and compared). Every field that takes a paste has a *Paste* button (the clipboard read; when
the WebView refuses, the button says "hold the field and choose Paste"); on a chatbot's answer *Paste* **adds** to
the box. The prompt made, the parts copied, the file sent and every answer received are in the flow's draft.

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

#### An add that is over, opened again (a0.7.5)

The owner, 2026-12-02: a finished import's add page, opened again, is **a fresh, empty add page at step 1**, with one
line at its top for a day: "Added: *Title* — **Open**" (Open goes to what was added; the title in a `<bdi>`, any
script); back goes up to the shelf. A Ready step calls `AddFlow.finished(F, {title, href})`: the flow's draft is
marked `finished` and the note is kept as the draft `added:<kind>` (`{title, href, at}`); a draft marked finished is
never brought back (nor shown as a half-way card on the shelf), and a page that sees an add end without having seen
it run (opened after it ended) becomes a fresh page. Under it, the fault mended: `Devkit.progress` let go of the
task's id (`addtask:<kind>`) the moment the task ended, while the page's own draft took its result 600 ms later; a
page opened in between, or one restored from an older draft, found no task and posted `/__add/install` again for a
file already gone, and landed on "What it is" with "that file is not here any more". Now the id is let go only once
onEnd's draft is written, a page follows the task its draft names (`F.data.task`, `pr.resume()`) before it ever asks
again, and `/__add/install` asked for a file whose work has finished answers that work (`finished: true`) instead of
a refusal. Checked by `tests/app_add.mjs` ("an add that is over"): opened again 0, 300, 600 and 900 ms after the end
and from an older draft, a day later (the page's clock moved), and back.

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
repeated stray line), then either the prompt (`/youtube/api/prepare`, a word list, the prompt menu, how the answer
comes back -- one file or batches; sent as a file or copied whole by `/lib/llmrow.js`, or copied in parts cut to the
chatbot chosen, a0.7.3) and the answer (*Choose the answer file* or a dropped file added to the box, what it covers
said by `/youtube/api/coverage`, `/youtube/api/add` checked, *replace* to put the old one in the bin, *add it with N
left to gloss* when only captions are missing), or *Start it empty* (`/youtube/api/empty`, cut into chunks by a
chosen way). The form is kept in `localStorage`.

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
   remembered. *Title, level, blurb… (optional)* opens a sheet. (a0.7.3) What it teaches starts on the person's
   language preference, else the language of the video added last (`/__add/languages` `last_video`), never on a
   hard-coded English; a choice restored from the draft before the languages arrive is kept pending on the select
   and applied when they do (`AF.put` / `AF.settle`), and one that cannot be applied is said beside it. Before
   anything is filed, a transcript mostly in another script than the chosen language's stops the add (409,
   `language_check`) with the two choices (`lib/vidlang.js`), the answer kept in the draft.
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

### Decided with the owner (2026-11-25)

Asked one by one.

1. **An add left half way:** a card on the shelf (*Adding: … — step 6 of 9*, *Continue*, *Discard*).
2. **Library and deck backups:** decided with 3A's question 8: loaded in Settings → Backups; a backup zip picked in
   an Add flow is recognised and offered for restoring.
3. **A book already on the shelf:** **three choices, *Replace it*, *Keep both*, *Don't add it*** (the owner's choice,
   against the recommendation). *Keep both* adds the new one as a book of its own: a new id, its title marked
   *(2)* until renamed, its own reading position and its own sync unit. The two never merge.
4. **A video someone made, as a zip:** a third way to add a video, in a0.7.1.
5. **Sending a prompt:** *Copy* buttons and *Share to an app…*.
6. **A film from the device:** copied in as soon as it is chosen, while the person goes on.
7. **Write it yourself:** a sheet asks the title and the two languages first, then the editor opens.
8. **An answer the check refuses:** shown, with *Copy what was wrong*.

### As built (a0.7.1, 3B)

* **Pages:** `lib/appadd.py` writes `/m/books/add/`, `/m/books/add/recording/`, `/m/videos/add/`, `/m/docs/add/` and
  `/m/decks/add/` (and `/studio/prompt` in the app mode: the document flow's "Have a chatbot write it") from
  `lib/addflow/<kind>.html` on `lib/addflow.js` and `lib/addflow.css`; 404 with the app mode off. In the three
  lists (`lib/appframe.py`, `lib/appbridge.js`, `lib/parseh.js` MOBILE_PAGES).
* **Doors** (app mode only, behind the launch key): `POST /__add/file?name=` (the file copied in, whole or not at
  all, on `/__activity`), `GET|DELETE /__add/file/<token>`, `GET /__add/look/<token>?for=<flow>` (what it is, written
  nothing), `POST /__add/install {token, choice, scheduling}` (a task, on `/__activity`), `GET /__add/task/<id>`,
  `GET /__add/book?book=` (a linked book's expected recording and the end of its times), `GET /__add/video?video=` (whether a video is on the shelf, and since when: what an add page opened again after a kill asks; a0.8.8), `GET /__add/languages`,
  `GET /__add/exercises?doc=`. Waiting copies and task records live beside the drafts (`config/adding/`), so every
  harness that points `drafts.STORE` already keeps them out of the owner's `config/`; seven days, then swept.
* **Keep both:** `bundle.install(..., as_name=)`; `<slug>-2` (-3 …), every title field marked `(2)`, `slug` written.
* **Kit (lib/devkit.js):** `Devkit.steps` gained `state` + `data-when`, `data-next`, `data-outcome`, `data-nonav`,
  `ready(i, el)`, `fit: false`, the outline on `wide`, `refresh()`; on `medium`/`wide` Next follows the content;
  `Devkit.upload(file, door, {key, name, onProgress})` and `Devkit.upload.check(key)`; the half-way card drawn on
  the four shelves (`Devkit.halfway`); `.dk-bigfield`/`.dk-tools` (a big field's tools above it); and, until 3D's
  page has its own ⋯, a ⋯ on a studio document with *Make a copy* (`Devkit.copyDoc`).
* **Moved from the design:** the video and document flows go one step per screen on every form (`fit: false`; the
  design wanted the prompt's first three steps on one page on a tablet); a `.md`/`.zip` needing its header or a new
  name is answered in a sheet on its row, not a step per file; a document's exercises are copied one request each
  (the draft keeps which are done, so a kill resumes); a YouTube address is checked by its form, its title is not
  fetched before the answer; *Write it yourself* opens the document page (`/studio/doc/<id>`) until 3D's editor has
  an address in the app; a backup of everything or of the settings is recognised and sent to `/m/settings/` (3A).
* **Tests:** `tests/app_add.mjs` (through the launcher, by touch, every flow with real files from
  `tests/app_add_fixtures.py`; `ADD_SHOTS=<dir>` photographs them), `tests/test_appadd.py`.

## The exercise form and the deck pages (3C)

*Designed and agreed with the owner (2026-11-25); built in a0.7.1 (see "As built" at the end of this section).* How a person with only a phone or a tablet
keeps a deck: renames it, sets its options, deletes it; lists, opens, edits, moves, copies and deletes its exercises;
and writes a new exercise of any type in the form, with pictures, recordings made with the microphone, and
pictograms. App mode only: with it off the deck page is a0.7.0's (a reader that crams, in the phone's browser on a
computer). Studying and cramming (`/study`, `/cram`) are already mobile and **stay as they are**; the deck page only
leads to them. 3D's editor reuses the form drawn here.

A static prototype on the kit is in `.claude/a071-build/proto-3c/` (not a product path): `deck.html` with
`proto.js` (the deck page) and `form.js` (the picker, the form and its sheets). It was served in the launcher's
device (`tests/lib/applaunch.mjs`, seeded tree, limits on) at `/exercises/__proto3c/<folder>/<slug>/` through
`page.route`, showing **the seeded deck's real exercises** (its own API) and **the server's real previews**, driven
by touch and photographed in the five forms, with today's deck page and form on a computer and today's deck page on
the device beside them: `.claude/a071-build/design-3c/index.html` (`shoot.mjs`, `today.mjs`, `sheet.py`).

### What it is today

**The deck page** (`markdown/app/templates/deck.html`, `static/decks.js`, `initDeck` at 1091), every control, and
what becomes of it on the device:

| today on the computer | on the device | why |
|---|---|---|
| hub, *← All decks*, *Stop server*, ◐, *guide*, *⚙ page* in the bar | the app frame's bar (2B): ←, the deck's name, ⋯, then its ◐ ⚙ ? | *Stop server* is the app's; the rest as every page |
| the name and ✎ (rename) | **moved**: *Rename…* in the deck's ⋯ sheet | one ✎ of 20 px beside a title is a poor target; the ⋯ sheet holds everything done to the deck |
| the language badge; *written in* (a language's varieties, Arabic) | kept: the badge under the name; *Written in* **moved** into the ⋯ sheet | a setting of the deck, changed rarely |
| the counts; the *To study now* line | kept | |
| the checkout banner (a deck out on a phone), *Take it out*, *Give it back*, the keep slot | **gone in the app mode** (2B already) | the device is a Parseh of its own: it holds the deck, nothing is lent out |
| *Study now*, *Cram all* (mobile layout) | kept, the head's two large buttons | they lead to the pages that stay as they are |
| *Add exercise…* | **moved**: the *+ Exercise* button low at the right (rule 3.8), opening the type picker | the main way to grow a deck on the device |
| *Export ▾* With / Without scheduling | **moved**: *Export…* in the ⋯ sheet: the two choices, then *Save to the device* or *Share…* (`ParsehBridge.save`, `share`) | a download link means nothing in a WebView |
| *Options…* (seven numbers) | **moved**: *Options…* in the ⋯ sheet, a sheet with the same seven, number keyboards, the sync lease held while open as today (`decks.js` 2027) | |
| *Delete deck…* | **moved**: last in the ⋯ sheet, in red, asked in a dialog; "goes to the bin on this device" | |
| the text filter | kept, the list's search field | |
| *All types*, *Any state*, *All tags*, *Sources ▾* | **moved** into one *Filters* sheet; a filter that is on shows as a chip with × above the list | four selects in a row do not fit a phone (the mobile layout today needs three rows of them) |
| the count of exercises shown | kept, in the *Filters* button's sheet and the list's head | |
| *Select all*, *Deselect all*, *Select shown*, *Deselect shown*, *Select by tag* | **moved**: in select mode, the bar's *More* sheet | the kit's select mode (2C) replaces the row of small buttons |
| **Shift-click** on a checkbox or a row: a range (`decks.js` 1583, 1624) | **moved**: *Select between the first and the last ticked* in the bar's *More* sheet (question 2) | no Shift on a touch screen; a hardware keyboard's Shift+tap still works |
| *n selected*, *Copy to deck…*, *Move to deck…*, *Add tag…*, *Remove tag…*, *Set to new*, *Make a follow-up chain of these…*, *Delete*, *Cram exercises* | kept, in the select bar: *Cram* (primary), *Move…*, *Delete*, *More* (the rest) | the bar holds three and *More*; Cram first since it is what the mobile list is for today |
| *Export selected to HTML* (browser layout only) | kept: *A web page that crams them…* in the bar's *More*, saved or shared | pure page and server work (`/export-html`), no reason to lose it |
| the tip "Shift-click…" | gone | |
| a row: checkbox, the type and the excerpt, *↔ linked*, *needs attention*, state, due, reviews and lapses, origin link, tags | kept, a 72 px row; the checkbox only in select mode (the kit's 48 px box); reviews and lapses move to the exercise | a phone row holds two lines of meta |
| a tap on a row: the solved exercise opens inside the list | **moved**: the exercise opens **beside the list on a tablet sideways, in its place on narrower forms** (back returns to the list), with its facts and *Edit* | decision 5: a deck and its exercise are the two-pane case |
| a row's *Edit*, *Duplicate*, *Copy to deck…*, *Move to deck…*, *Delete* | kept on the open exercise: *Edit* (primary) and *More* (the other four) | five buttons a row is 25 small targets on a phone |
| the linked-card questions (delete or edit one side of a pair) | kept, as kit dialogs | |
| the empty deck's text | kept, its words for the device: "*+ Exercise* below, or *Add all exercises* on a document" | |

**The exercise form** (`static/exform.js`, `openExerciseForm` at 1152; the picker `openExercisePicker` at 2072),
every control:

| today on the computer | on the device | why |
|---|---|---|
| the picker: sixteen tiles in one grid (`app.js` 2827: the 14 types of `mdparser.py`'s `EXERCISE_TYPES`, 188, with the flashcard as three cards: vocabulary, opposites, Jolly), *Paste markdown…*, Ctrl+V on the grid | kept, **grouped** under five heads (Cards; Choose; Put in order; Match; A chain), *Paste an exercise as markdown* first; Ctrl+V kept for a hardware keyboard | sixteen names in one list are hard to scan on a phone |
| the head: title, the type's description, ✕ | kept, in the kit's sheet head, with *Preview* beside the × on a phone | |
| the action bar: *LaTeX drawing…*, *∑ Maths…*, *Pictogram…*, *Cancel*, *Insert / Add to deck / Save* | the save button stays low, alone (*Add to deck*, *Save*, *Add to the chain*); *∑*, *Pictogram* **moved** into the bar above the keyboard (they act on the field being typed in); *LaTeX drawing…* into that bar's *More*; *Cancel* gone (× and back) | the inserts belong where the caret is (rule 3.9); one primary action low |
| ⇤ RTL beside every field | **moved**: every field takes `dir=auto` and `unicode-bidi: plaintext` per line (rule 3.10); a whole-field *⇄ Right to left* stays in the keyboard bar's *More* | twenty small buttons on a flashcard |
| a field's *Text appearance* (size %, colour treatment, custom colour; on context, notes and source *Show on the side shown first*) | kept, behind a 48 px *Aa* on the field's label, opening a sheet | |
| a picture field: the path, *Upload…*, *Pictogram…* | **a picture slot**: *Take a photo*, *Choose a picture*, *Pictogram*; once filled, its thumbnail, the path in small, *Change*, *Remove* | a path is typed on a computer, never on a phone |
| a recording field: the path, *Upload…*, ▶ | **a recording slot**: *● Record*, *Choose a file*; once filled, ▶, the length, *Change*, *Remove* | the owner's decision: the person records their own voice |
| a Jolly field's *Image…*, *Recording…*, *Pictogram…* (inserted at the caret) | kept, in the keyboard bar while that field is focused (*Picture*, *Record*, *Pictogram*) | |
| *Which side appears first* (a select of four, narrowed for a deck, fixed for a linked pair) | kept, as four tiles (two by two) | a select is a small target and hides the choices |
| the type's rows: a field each, ↑ ↓ *Delete*, *+ Add …*, *Reverse order*, *Correct* boxes, distractors | kept: each row a card with 48 px ↑ ↓ 🗑; the right-answer box a 56 px line | |
| the instructions' prompt, *Writing direction of the activity* | kept | |
| *Pictures (optional)* and *Recordings (optional)* of the other types, with *Size and position* and *Play from / to* | kept, as slots; their size, position and clip behind the slot's *Aa* | |
| *Explanation after checking* | kept, folded | |
| a follow-up's steps: tick boxes, *Select all / none*, *Move up / down / Delete* the ticked, **the grip** (drag; ↑ ↓ keys), **the place number**, ↑ ↓ *✎ Edit*, ⋯ (*Duplicate*, *⤴ Put back*, *Delete*), the six-second *Undo*, *+ A new step*, *+ From this deck…*, *remove the originals* | ↑ ↓ (48 px) and ⋯ per step; ⋯ holds *Edit the step*, *Move to place…* (a dialog with a number), *Duplicate*, *Put back in the deck*, *Delete the step*; the ticks and their bulk moves **moved** to the kit's select mode on the steps (hold a step); the grip **gone on touch** (kept for a mouse); *Undo* kept | the brief: reordered by buttons, not the grip |
| *Preview*, the last section of the form, drawn by the server 180 ms after a change | **moved**: a *Preview* button in the head on a phone (the form and the preview swap); above the form on a tablet upright; beside it on a tablet sideways | see "The layout" |
| Escape closes the form, **losing what was typed, unasked** | back and × close it and **keep the draft** (question 4) | rule 3.6: never lose work |
| "Already in this deck — *Add again*", the validation messages | kept, a kit dialog; a refused field is scrolled to and said | |
| the sync lease while an exercise is open (`decks.js` 698) | kept | |

Nothing is lost silently: every row above is kept or moved, and what goes (*Stop server*, the keep layer, *Cancel*,
the Shift-click tip, the per-field ⇤ RTL, the grip on touch) has its reason.

### Where it is reached from

* **The exercises shelf** (`/exercises/`, 3A's hub): a deck's card opens its page; *Add* opens 3B's flow
  (`/m/decks/add/`), whose *A new deck* ends on this page.
* **This page's *+ Exercise***: the type picker over the page. *Paste an exercise as markdown* is in the picker, so a
  chatbot's exercise comes in the same way as one typed.
* **This page's ⋯ → *Copy exercises from a document…***: 3B's flow at its second step with this deck chosen
  (`/m/decks/add/?way=doc&deck=<path>`), so the two kinds of adding meet.
* **A document** (3D) opens the same form for its own exercises, and *+ Deck* and *Add all exercises* stay 3B's.
* *Study now*, *Cram all*, and the select bar's *Cram* go to today's `/study` and `/cram` pages, unchanged.

### The deck page

**Its address** stays `/exercises/deck/<folder>/<slug>/` (already in `lib/appframe.py`'s pages); the app mode draws
its device layout. From top to bottom:

* The frame's bar: ←, the deck's name, **⋯** (the deck's sheet: *Rename…*, *Options…*, *Written in* where the
  language has varieties, *Export…*, *Copy exercises from a document…*, *Delete the deck…*), then the frame's own.
* The head: the language, the counts, **Study now** and **Cram all**, side by side.
* A **half-written card** when the form was left with a draft: "An exercise you were writing · Match translations ·
  kept 3 minutes ago", *Continue*, *Discard* (3B's half-way card, `Devkit.halfway`).
* The list's bar, sticky: the search field, *Filters*, *Select*. Filters that are on stand as chips with × under it.
* The rows, 72 px and more.
* **+ Exercise**, a 56 px button at the bottom right, hidden in select mode.

**Select mode** is `Devkit.select` on the rows: *Select* or a long press on a row enters it; a tap ticks; the bar at
the bottom says "2 selected" with *Cram*, *Move…*, *Delete*, *More*, *Done*. *More* is a sheet: *Select all*,
*Select every one the filter shows*, *Deselect every one shown*, *Select by tag…*, *Select between the first and the
last ticked*, *Copy to another deck…*, *Add a tag…*, *Take a tag away…*, *Set to new*, *Make a follow-up chain of
these…*, *A web page that crams them…*. Back leaves the mode. A move or a copy asks the deck in a sheet of the
decks of that language (tiles), with *A new deck…* last (today it refuses with "create another deck first").

**An exercise** opens as the second pane (`Devkit.panes`): its kind, the solved exercise drawn as today
(`GET …/items/<id>`), its state, reviews and lapses, where it came from (a link to the document, the book or the
video at its moment), its tags; *Edit* and *More* (*Duplicate*, *Copy to another deck…*, *Move to another deck…*,
*Delete…*).

| | phone upright | phone sideways | tablet upright (and split) | tablet sideways |
|---|---|---|---|---|
| the list | one column of rows | one column, the bar folds while scrolling down | one column, wider rows | the left pane (45 %) |
| an exercise | takes the screen; back returns | takes the screen | takes the screen | the right pane, the list beside it with the open row marked |
| sheets (⋯, filters, options, move) | bottom sheets | side sheets, full height | side sheets | side sheets |
| the select bar | at the bottom | a rail at the right | a floating bar | a floating bar under the list |
| + Exercise | bottom right | bottom right, clear of the rail | bottom right | at the foot of the list pane |

### The form

**A big sheet.** The kit's sheet, grown (question 1): **full screen** on a phone upright, a phone sideways and a
tablet upright (and the split); on a tablet sideways a **large side sheet**, about 1140 px of 1280, form and preview
side by side, a strip of the deck still showing at the left. Its head: × (back), "New: Vocabulary flashcard" or
"Edit: …", and on a phone **Preview**. Its foot: the one primary button, low.

**The type picker** is the same sheet: *Paste an exercise as markdown* first (dashed), then the five groups, a tile
each with its name and a line saying what it is: one column on a phone upright, two on a phone sideways and a tablet
upright, three on a tablet sideways. Inside a follow-up (a step), the chain group is left out, as today.

**The fields.** Grouped as the card is: a vocabulary card in *The word* (word, reading, transliteration), *The
meaning* (meaning, example, notes, source), *Pictures and recordings* (four slots), *Which side the card shows
first* (four tiles), and *Custom sides* folded. A Jolly card in *Front* and *Back*. The other types as today, a card
per row. Every field is 48 px high at least, grows with its text, and has its *Aa* on its label where today it has
*Text appearance*.

**The preview, one tap away.** The server draws it as today (`POST …/preview`, a short pause after a change):

| | where the preview is | with the keyboard up |
|---|---|---|
| phone upright | *Preview* in the head swaps the form for the preview (*Fields* swaps back); the field and its scroll are kept | the field and the keyboard bar only (as the kit's sheet) |
| phone sideways | the same swap | the field and the keyboard bar only; the head and the foot fold |
| tablet upright (and split) | **above the form**, at most a third of the height, sticky, scrolling on its own (question 3) | the preview folds to its title line; tap it to open |
| tablet sideways | **beside the form**, the right half of the big sheet, sticky | beside, unchanged (440 px high) |

**The bar above the keyboard** (`Devkit.keybar`) while a field of the form has the focus: *∑* (a formula, the
sheet that exists, MathJax in the page), *Pictogram* (at the caret), `[ ]{tl}`, `==`, ZWNJ for Persian; in a Jolly
field also *Picture* and *Record*; *More*: *LaTeX drawing…*, *⇄ Right to left*, `**bold**`.

**Pictures.** A slot offers *Take a photo* (`ParsehBridge.pickFile('image/*', {capture})`: the camera in the app, a
file in the launcher), *Choose a picture* (`pickFile`) and *Pictogram*. The picture goes into the deck's `images/`
by today's door (`POST …/images?name=`) the moment it is chosen, as on a computer; HEIC is taken as today. A photo
of 4000 px is kept as the camera made it (no resizing on the device in a0.7.1).

**Recordings by the microphone.** *● Record* opens the recorder sheet:

1. **Ready**: a 96 px *Record*, and the line "The first time, Android asks whether Parseh may use the microphone."
   The first tap asks the permission (`getUserMedia` in the page; the app grants the WebView's request when the
   system allows it).
2. **Recording**: the time, a level meter, a 96 px *Stop*. "Leaving Parseh stops it and keeps what was recorded."
3. **Recorded**: ▶ *Listen*, *Record again*, and *Use it* (the primary, low).

`MediaRecorder` in the page, **kept as the device records it**: WebM/Opus on Android's WebView, MP4/AAC where that is
what it makes; both are kinds `lib/audiofile.py` already takes (`HUMAN`: "MP3, M4A, AAC, Ogg, Opus, WAV, FLAC and
WebM"), so `POST …/audio?name=` stores it unchanged and no ffmpeg is needed. Refused: "The microphone is off for
Parseh. You can allow it in Android's settings, or choose a recording file." and *Choose a file* stays. The
launcher's Chromium records from a fake device (`--use-fake-device-for-media-stream`), so the build can test the
whole path.

**Pictograms** on either side of a card, in a picture slot or at the caret in a Jolly field: the ARASAAC picker that
exists (a0.5.3), in the big sheet; it needs the internet and says so when there is none; a pick is stored by the
form's uploader as any picture.

**A follow-up's steps.** Each step a card: "Step 2 · Choose one answer", its excerpt, **↑ ↓** (48 px) and **⋯**
(*Edit the step*, *Move to place…*, *Duplicate*, *Put back in the deck*, *Delete the step*). A move is said by the
live region ("Step moved to place 1"). A long press on a step enters select mode on the steps for moving or deleting
several. Below: *+ A new step* (the picker, without the chain group) and *From this deck…* (a select list in a
sheet), and *Take the exercises made steps out of the deck when the chain is saved*. Editing a step opens a second
big sheet over the first; back closes it first.

**Paste markdown.** A sheet with a big field, *Paste* above it (the clipboard; long-press paste where the WebView
refuses, as 3B), and *Open in the form*. A block the form cannot show opens as its markdown, as today.

**LaTeX.** A field holding a `::::latex` block (a Jolly field, a prompt) says so under it: "This field holds a LaTeX
drawing. A device cannot draw it. A paired computer draws it when it is next reached; until then the card shows the
drawing's text in a frame." The preview shows the frame the server already draws when no compiler is there
(`latex-fail`), and where *send heavy jobs* is on, a0.7.0's lend button (`static/latexlend.js`) sends it to a
partner; 4B owns how that job is announced. With no partner it is left undrawn: studied, the card shows the frame.
*LaTeX drawing…* (in the keyboard bar's *More*) opens today's sheet with its source and theme, and no live picture
(question 6).

**The draft.** `Devkit.draft('exercise:<deck path>:<new | item id>')` keeps the type, every field, the picture and
recording paths already stored, the open steps' sheets and the scroll, as typed and on hidden. After the app is sent
away and killed, the deck page opens the form again as it was. Closed by back or ×, the draft stays and the deck
shows the half-written card (question 4). Cleared on *Add to deck* / *Save* and on *Discard*.

### The keyboard, back, the background

* **The keyboard.** The form's field and the keyboard bar stay above the keyboard on every form; on a phone sideways
  nothing else. Enter in a one-line field goes to the next field (never while composing); in a big field it is a
  new line. A hardware keyboard: Ctrl+S saves and stays (decision 6), Ctrl+Enter saves and closes, Escape is back,
  `/` is the list's search on the deck page.
* **Back, in order:** the open small sheet (a field's *Aa*, a step's ⋯, the recorder, the pictograms) → a step's
  form → the form (draft kept) → the picker → select mode → the open exercise (narrower forms) → the shelf.
* **The background.** Mid-edit: the draft is saved on hidden; a resume finds the form as it was; a kill reopens it.
  Mid-recording: the recorder stops on hidden and keeps what was recorded, the sheet showing *Recorded* when the
  person comes back (killed before the stop, it is lost, and the sheet says the recording did not finish). Mid-upload
  of a large picture: `Devkit.upload`'s "choose it again" line (3B). A sync that changed the open exercise
  meanwhile: today's lease keeps sync off it while the form is open; on a resume after a kill, "This exercise was
  changed on <partner>: yours is kept as a draft" with *Look at theirs*.

### What the kit must add

Found while building the prototype (`proto-3c/` does each by hand):

1. **A big sheet** (`Devkit.sheet({size: 'full'})`): full screen on `narrow`, `short` and `medium`, a large side sheet
   on `wide`; with the keyboard up on `narrow` it spans from the top to the keyboard (the prototype's first try let
   it shrink to nothing above the keyboard).
2. **A head button** in a sheet (the *Preview* switch) beside the ×.
3. **`Devkit.panes` stacked** on `medium` (the preview above the form, folding with the keyboard), besides its two
   and its one.
4. **A select bar with a *More* sheet** whose items are given (the bar takes three actions and *More*).
5. **`Devkit.record({onState})`**: the recorder sheet, its permission line, stop on hidden, the blob uploaded by
   `Devkit.upload`.
6. **A media slot** (`Devkit.slot(kind, {take, pick, pictogram, record})`): empty, filling, filled, with *Change* and
   *Remove*.
7. **`Devkit.keepInView` inside a sheet**: the focused field scrolled into view within the sheet's own scrolling body,
   above the keyboard bar.

### What the prototype showed

154 screenshots, by touch, in the five forms (`design-3c/index.html`):

* **No tap target under 48 px and no sideways scroll on any prototype screen.** The nine screens flagged are all
  today's real deck page in the app mode: its 20 px box and its 36 px row toggles (`today-*`), part one's finding.
* **With the keyboard up, the focused field was not kept in view inside the big sheet**: on a phone upright the form
  stayed at its top with *Meaning* out of sight, on a phone sideways the field sat under the keyboard bar
  (`form-04-keyboard-up-phone*`). `Devkit.keepInView` scrolls the window; inside a sheet it must scroll the sheet's
  body (kit item 7 below).
* **The full sheet first shrank to nothing above the keyboard on a phone**: the launcher shrinks the window *and* the
  kit's sheet adds `bottom: var(--dk-kb)`. A sheet that reaches the top must span top to bottom of the window that is
  left (kit item 1).
* **The server's LaTeX frame says "which this computer does not have"** on a device (`other-01-jolly-latex-*`): its
  words come from `Devkit.words` in the app mode ("this device").
* On a tablet sideways the open exercise is a pane, not a step: back from the deck page goes to the shelf, as the
  design says (the prototype's script first expected one more back).
* The preview above the form on a tablet upright (`form-02-flashcard-tablet`, `-split`) leaves room for four fields
  under it and folds with the keyboard as planned; beside the form on a tablet sideways the two halves are each
  about 540 px, enough for a card.
* The rendered card's own *Enlarge* chip stays about 20 px in the preview (the exercise's HTML is today's).

### Still open

* `MediaRecorder`'s kind on each WebView and whether a WebM made by one plays in another phone's WebView (Opus in
  WebM plays in every Chromium; Safari on an iPad as a guest would not, which the guest entrance never asked of it).
* `capture` for *Take a photo* through `ParsehBridge.pickFile`: the app's side (the camera intent) is the Android
  brief's.
* Whether the follow-up step's second big sheet over the first is clear enough on a phone sideways (a crumb "Step 2
  of the chain" in its head is the prototype's answer).
* The rendered exercise's *Enlarge* and *Hide transliterations* chips (about 20 px) in the form's preview and in
  studying: studying stays as it is (the owner's decision), so they are mended, if at all, in the exercise's own CSS
  for every page at once.
* A photo kept at full size makes a deck heavy on a phone; resizing in the page (canvas) is possible later.

### Questions for the owner

1. **The form's sheet on a tablet sideways.** (a) A large side sheet (about nine tenths of the width), the form and
   the preview side by side, a strip of the deck visible. (b) A centred dialog of the same size. (c) Full screen as
   on a phone. **I recommend (a):** it is the kit's side sheet grown, the deck stays in sight, and it turns into the
   full-screen sheet on a turn without changing its kind.
2. **Shift-click's range on touch.** (a) *Select between the first and the last ticked* in the select bar's *More*.
   (b) In select mode, a long press on a second row ticks everything between it and the last one tapped (Android's
   Files does this). (c) Both. **I recommend (c):** the hold is quick for those who know it, the menu item says it
   exists for those who do not; both are small.
3. **The preview on a tablet upright (and the split).** (a) Above the form, a third of the height at most, folding
   to its title while typing. (b) The phone's *Preview* switch. (c) Beside the form, as on a tablet sideways (400 px
   each on 800, 300 on the split). **I recommend (a):** the brief wants it beside, and on a tall screen above is
   beside; (c) is too narrow for both, (b) hides it.
4. **Leaving a form with changes.** (a) Back and × close it at once and keep the draft; the deck page shows "An
   exercise you were writing" with *Continue* and *Discard* (3B's half-way card). (b) Ask first: *Keep it for later* /
   *Discard* / *Go on*. (c) Today's: closed and lost. **I recommend (a):** the chatbot round trip makes leaving
   normal, it matches 3B's decision 1, and a draft on the server is not lost work (rule 3.6).
5. **Exercises at a glance on a tablet sideways.** (a) Two panes: the list, and the open exercise beside it with
   *Edit* (decision 5). (b) One column with the solved exercise opening inside the list, as on a computer.
   **I recommend (a):** it is decision 5's case, and on a phone the same exercise view takes the screen, so there is
   one design.
6. **The LaTeX drawing sheet on the device.** (a) Offered (in the keyboard bar's *More*): the source and the theme
   are written, no picture is drawn; a partner draws it (4B) or it stays a frame. (b) Not offered: a drawing already
   in a field is kept and shown as a frame, a new one is written by a computer only. **I recommend (a):** a person who
   knows LaTeX can write a drawing on a tablet with a keyboard, and the frame says plainly that it is not drawn yet.
7. **Grouping the type picker.** (a) Five groups (Cards; Choose; Put in order; Match; A chain), *Paste* first.
   (b) Today's single list of sixteen in today's order. **I recommend (a):** sixteen tiles take three screens on a
   phone; heads make them scannable, and the words of each tile do not change.
8. **A deck's delete on the device.** Today a deleted deck goes to `exercises/.trash/` and is put back by moving a
   folder. (a) The same bin, and *Put back* for 30 days in Settings → What this device holds (4A's page). (b) The
   same bin, said, with no way back from the pages. **I recommend (a):** on a device nobody can move a folder, so a
   bin without a *Put back* is a delete.

### Decided with the owner (2026-11-25)

All eight were put to the owner with the recommendation above; he took every recommendation. They are rules now.

1. **The form on a tablet sideways** is a large side sheet (about nine tenths of the width), the form and the
   preview side by side, a strip of the deck visible; on a turn it becomes the full-screen sheet.
2. **A range on touch** is both *Select between the first and the last ticked* in the select bar's *More* and a long
   press on a second row in select mode, ticking everything between it and the last one tapped.
3. **The preview on a tablet upright and the split** sits above the form, a third of the height at most, folding to
   its title while typing.
4. **Leaving a changed form**: back and × close it at once and keep the draft; the deck page shows "An exercise you
   were writing" with *Continue* and *Discard*.
5. **A deck on a tablet sideways** is two panes: the list, and the open exercise beside it with *Edit*.
6. **The LaTeX drawing sheet** is offered on the device (keyboard bar's *More*): source and theme written, no picture
   drawn; a partner draws it (4B) or it stays a frame that says it is not drawn yet.
7. **The type picker** is grouped under five heads (Cards; Choose; Put in order; Match; A chain), *Paste* first.
8. **A deck deleted on the device** goes to the same bin, and Settings → What this device holds offers *Put back* for
   30 days.

### As built (a0.7.1, 3C)

* **Files.** The deck page on the device: `markdown/app/static/appdeck.js` and `appdeck.css`, asked for by
  `templates/deck.html`'s own loader only when `<html data-app>` is set; `static/decks.js` hands its helpers out as
  `window.ParsehDecks` in the app mode only (it keeps its names inside its own function) and starts `AppDeck`
  instead of `initDeck`. The form: `static/exform.js`'s app mode (`exApp()`, `exAppPicker`, `exAppPaste`,
  `exAppMount`, `exAppDress`, `exAppTiles`, `exAppLatexNote`, `exAppWords`), hooks in `openExerciseForm`
  (`appSlot`, the close hook, the field remembered) and in `buildChainSteps` (⋯ as a sheet, select mode on the
  steps). With the app mode off none of it runs: the computer's page and form are a0.7.0's.
* **The kit** (`lib/devkit.js`, `.css`): `sheet({size: 'full', head: [...]})` (the full sheet; nine tenths of the
  width on `wide`; the keyboard taken off once, `--dk-kb-over` being only the share lying over the window);
  `panes(…, {stacked: true, tabs: false})` (b above a on `medium`, a third of the height, folded to its
  `[data-pane-title]` while typing); `select(…, {more, range})` with `range()`, `tick(keep, off)`, `more()`, and a
  hold on a second row in the mode ticking the range; `Devkit.record({title, key, onState})`; `Devkit.slot(kind, …)`;
  `Devkit.pickFile(accept, {capture})` (`ParsehBridge.pickFile` gained a third argument, `{capture}`, passed on to
  the app); `keepInView` scrolls a sheet's own body; `keybar(…).add(field)`, `onFocus`, `remove()`. Two fixes found
  on the way: only the newest sheet holds the focus (two full sheets took it from each other without end), and the
  bar above the keyboard never covers a sheet's foot when no on-screen keyboard is up (a hardware keyboard).
  `tests/lib/applaunch.mjs` starts Chromium with `--use-fake-device-for-media-stream`.
* **The bin** (decision 8): `GET /exercises/api/trash` (the decks deleted in the last 30 days) and
  `POST /exercises/api/trash/<name>/restore` (back where it was, or beside a deck that took its place,
  `<slug>-2`), app mode only (404 off); `decks.list_trash`, `decks.restore_trash`. **4A's "What this device holds"
  page is not built yet**, so *Recently deleted decks* with *Put back* is a card in 3A's existing *What this device
  holds* section of Settings (`lib/appsettings.js`, `drawBin`); 4A takes it over.
* **3B's flow** takes `?way=doc&deck=<folder>/<slug>` (the deck's ⋯ → *Copy exercises from a document…*).
* **Tests.** `tests/smart/page/exercises-app-deck.mjs` (by touch in the five forms), `tests/test_decktrash.py`; `tests/smart/page/kit.mjs` gained 3C's
  additions (`python3 tests/smart/run.py kit`), with three broken kits caught (the keyboard counted twice, the field kept in view by
  the window only, no range). The built screens: `.claude/a071-build/built-3c/index.html`.
* **Moved against the design.** The form's fields are the computer form's own, dressed for a finger (a select of up
  to five choices becomes tiles, *Text appearance* an *Aa* sheet, the ⇤ RTL buttons gone, every button 48 px), not
  regrouped into *The word* / *The meaning* / *Pictures and recordings*: the flashcard keeps today's order. A
  follow-up's ticks and bulk moves are the kit's select mode on the steps (*Move up*, *Move down*, *Delete*); the
  grip shows only for a mouse. *Ctrl+S saves and stays* is not built (a new exercise saved and left open would be
  added twice); Ctrl+Enter saves and closes, Escape is back, `/` is the search. The deck page's top bar does not fold
  while reading down on a phone sideways (the list scrolls in its pane, not the window). The LaTeX, maths and
  pictogram sheets are today's overlays over the big sheet; each takes its place in the back order while open.
  Editing one side of a linked pair asks in a kit sheet; a step's edit opens a second big sheet whose head says
  "Step n · …".
* **Open.** The drafts of a step's own form are the chain's (a step being edited when the app is killed comes back
  as the chain's draft, without that step's last changes); a sync that changed an exercise during a kill is not yet
  said on reopening ("yours is kept as a draft"); the photo is kept at full size; *Take a photo* passes `capture`
  to `ParsehApp.pickFile` for the Android brief to honour; the rendered exercise's own chips stay ~20 px (studying
  is as it was).

### As built (a0.7.1, fixes B)

* **A step's own draft.** A follow-up's step being edited keeps a draft of its own as it is typed
  (`exstep:<the chain's draft>`, with its place; the `exstep:` name keeps it off the deck's half-written cards), and
  opening a step marks the chain's own draft open. After a kill the deck page opens the chain from its draft, then the
  step over it as it was, its last changes in it (`buildChainSteps` `stepKeep` / `resumeStep`); *Save step* or closing
  the step ends its draft, and a chain begun afresh drops one left from before. (The open item "a step … comes back as
  the chain's draft, without that step's last changes" is closed.)
* **Photos at full size**, as the design said: nothing on the device or in the deck's door
  (`store.intake_image`) makes a picture smaller; a 4000 × 3000 photo is stored byte for byte (proved by
  `tests/smart/page/exercises-app-deck.mjs`). The open item's line meant this, not a reduction.
* **The rendered exercise's own buttons are 48 px** in the form's preview, the deck's open exercise and the editor's
  preview (a style `exform.js` adds in the app mode only, `exAppTargets`); studying and cramming keep their own pages.
* **An exercise's LaTeX field is sent, not only said.** The field's note says what is true: with a computer paired,
  "Have <partner> draw it", in the preview's frame, sends it (`static/latexlend.js`'s `attachText` on the form's
  preview: the card's own text goes, nothing needs saving; drawn, the preview is drawn again with it); with none,
  "no computer is paired to draw it" and no button.
* **Every field has a name** the accessibility tree reads, in the form and its overlays (the maths sheet's field had
  none: `exAppLabel`), and **the big sheet keeps clear of a side inset** on a phone sideways (the notch:
  `max(env(safe-area-inset-*), var(--app-inset-*))` added to the sheet's own padding) — both found by lane C's rules.
* **Tests.** `tests/smart/page/exercises-app-deck.mjs` (step, photo, targets, latex, rules);
  the drawing sent and back in `tests/app_jobs.mjs` part B.

---

## The editor (3D)

*Lane 3D design, a0.7.1: for the owner's agreement.* A **minimal** studio editor for a phone and a tablet, not the
computer's editor made smaller: a person with only a device writes and corrects a markdown document, a note in a
book's or a video's seam, and the exercises inside a document. App mode only: with it off the editor is a0.7.0's
(the computer's page, unchanged; the phone's browser on a computer stays a reader). It is built on the kit (section
6) and on 3C's pieces (the big sheet, `Devkit.keybar`, `Devkit.record`, `Devkit.slot`, the draft), and opens 3C's
exercise form for its exercises.

A static prototype on the kit is in `.claude/a071-build/proto-3d/` (not a product path): `editor.html`, `proto.js`,
`proto.css`. It was served in the launcher's device (`tests/lib/applaunch.mjs`, seeded tree, limits on) at
`/studio/doc/<id>/__proto3d` through `page.route`, on **a real studio document** (`sample.md`: English prose about
Persian, `[…]{tl}` lines, a colour run, a footnote, a `::::latex` drawing, `{math}`, an exercise; made in the
device's tree through `POST /studio/api/docs`), its text fetched from the real editor page and its preview drawn by
the server (`POST /studio/api/preview`), driven by touch and photographed in the five forms (`shoot.mjs`), with
today's editor on a computer (`today.mjs`) and today's pages on the device beside them:
`.claude/a071-build/design-3d/index.html` (`sheet.py`).

### What it is today

**The page** (`markdown/app/templates/edit.html`, `static/editor.js`, `initEdit` at 13; `static/live.js` for the
double-click and the preview tab; `lib/syncpage.js` for the lease), at `/studio/doc/<id>/edit` (`server.py`
`page_edit`, 1101) and `/studio/new`; a note in a seam at `<book or video>/notes/doc/<id>/edit` (serve.py's notes
mounts, `_notes`). **In the app mode today this address is refused**: `lib/appframe.py`'s `PAGES` holds
`/studio/(doc/<id>/)?` but not `/edit`, so a document's editor is "Not on this device" (`today-01-…`); the document
page on the device shows the mobile bar with no *Edit* (the browser bar's *Edit* link, `doc.html` 63, is in the
`data-layout="browser"` header), and 3B's *Write it yourself* therefore lands on the document page (3B "As built").

Every control, and what becomes of it on the device:

| today on the computer | on the device | why |
|---|---|---|
| *Parseh* (hub), *← Back* | the app frame's ← (back order below) | the frame's |
| the title (`.doc-title`, read only) | **kept and made a button**: tap → *Title and languages* sheet | the only place a device names the document (no header typed by a person who does not know it) |
| ↺ ↻ (*History*) | ↺ **in the insert row** (question 1), ↻ in its *More* | Android's keyboards have no undo, and the editor's own history (`pushHistory`, 828) is what undoes an insert |
| *⇤ RTL editor* (`setEditorDir`, 668; remembered per document in the browser) | **moved**: *⇄ Written right to left* in the ⋯ sheet, remembered per document in prefs or the draft, not `localStorage` | changed once per document; the prototype showed `unicode-bidi: plaintext` per line (3C's rule 3.10 for fields) garbles a source line that mixes Persian and markup (`{tl}[کتاب]`): the source keeps the computer's one direction for the whole text |
| *ZWNJ*, *→*, *✗*, *✅*, *«»*, *=*, *note*, *link*, *colour* + ▾ palette, *tl*, *kana* (Japanese only), *block* (`{la}`), *math* (`{math}`), *⏎* | **moved** into the insert row above the keyboard (the owner's pick, question 1) and its *More* sheet; *colour* opens a sheet of the five colours, *No colour* and the custom colour; *note* a dialog for the note's text | the inserts belong where the caret is (rule 3.9); fifteen buttons do not fit a row |
| *Image* (upload, several, HEIC as JPEG), *Images…* (browse, re-insert, delete) | **moved**: *＋* → *A picture*: *Take a photo*, *Choose a picture*, *Pictogram…*; *Already in this document → Its pictures…* | 3C's slot words; a path is never typed on a device |
| *Pictograms…* | kept, the ARASAAC picker in a big sheet (as 3C) | |
| *Audio* (upload), *Recordings…* (play, re-insert, delete, add clips cut from books and videos) | **moved**: *＋* → *A recording*: *● Record with the microphone* (`Devkit.record`), *Choose a recording file*; *Its recordings…* keeps re-insert and delete; **the clip tray's clips stay** (they are files the device holds) | the owner's microphone decision |
| *Video* (a YouTube embed) | kept, *＋* → *A YouTube video…* (an address field) | it is a line of text; playing it needs the network, as the reader already says |
| *Doc link…* | kept, *＋* → *To another document…* (the library as a list) | pure page and server work |
| *✎ Text* (the `tl` text box, `openTlOverlay`, 1297) | kept, from the ✎ on a preview block and the insert row's *More* | a Persian paragraph is easier to write in a box in its own direction |
| *LaTeX drawing* (`openLatexOverlay`) | **question 3**: the brief says not offered, 3C's decision 6 offers it in the form | |
| *∑ Maths* (`openMathOverlay`, 1395) | **question 4** (3C offers it in the form's bar) | |
| *Exercises ▾*: *Add exercise…*, *Generate with LLM…*, *Load from a deck…* | kept, *＋* → *An exercise*: the three | the brief |
| *Save* (⌘S), *Save & view* | *Save* kept, the bar's primary button, low on the right; *Save and read it* in ⋯ | |
| *Stop server* | gone | the app's |
| ◐, ⚙ (the gear, `gear.js`) | the frame's own ◐ ⚙ ? | as every page |
| the *preview in its own tab* bar (`#editor-livebar`), *Own tab ↗* (`#pv-own-tab`), the double-click that lands on the text (`live.js` 288, `editor.js` 768), `BroadcastChannel` | **gone** (the brief: never the live-preview tab, one window only); the double-click's job is done by the ✎ on a preview block | |
| *Live preview* head, `#pv-status` | kept: the status in the preview's head (render errors said there) | |
| the panes side by side (`.split`), the panes' alignment (`alignPanes` 483, `syncFrom` 572: the source's line height fitted to the preview's blocks by `data-src-line`, then piecewise-mapped scrolling) | kept **on a tablet sideways** (and upright, question 2), the same alignment code; **one at a time** on a phone | 2A |
| **✎ on a hovered drawing** (`bindLatexPencil`, `mouseover` at **1477**) and **on a hovered `tl` block** (`bindTlEditCloud`, `mouseover` at **1528**) | **moved to a tap**: a tap on any block of the preview marks it and shows a 48 px ✎ at its corner (question 5) | nothing may hide behind hover (3.1). Verified: the two hover handlers are where the brief says (no formula has a ✎ today: `openMathOverlay`, `exform.js` 1985, is reached from the bar only) |
| **the word cloud on a hovered target-language run** (`bindWordCloud(sheet, …)`, `editor.js` 1605; `app.js` 2072: the run's lookup, and its transliteration and kana written back into the text) | **moved to a tap on the run**, the cloud as the mobile reader's bottom sheet with the same two fields | the third hover of the preview, missing from the brief |
| an exercise's *✎ Edit* in the preview (`bindExercises(sheet, {onEdit: editExerciseAt})`, 422) | kept: the block's ✎ offers *Edit the exercise…* → 3C's form | |
| a click on a figure (image knobs, `bindImageLayout`, `app.js` 2433), on a player's ⚙ (layout, clip), on a `{la}` block (`bindLaLayout`, 2623) | **not offered** (the brief): a tap on those blocks gives the ✎, whose sheet has *Go to its text*; a layout already written is kept and drawn | a panel of sliders over a phone's preview is the computer's |
| paste of an image (`clipboardFigure`, 1712), drop of files (1948, 1962) | **gone** (the brief: no paste or drop of images, no drag); pasting text stays | |
| the rename dialog on a name in use (`askNames`, `app.js` 283, on a 409 from the save) | kept, as a kit dialog (`Devkit.dialog`, one field, *Save under this name*) | |
| `beforeunload`'s "leave the page?" (985) | **gone**, replaced by the draft on the server (question 6) | a WebView has no such dialog |
| the lease (`lib/syncpage.js`: `ParsehLease.hold` on `data-sync-unit`, renewed each minute, let go on `pagehide`; a sync question shown on the page) | **kept**, unchanged: the page holds its unit's lease while open; the sync question is a kit dialog | the device syncs like any Parseh (decision) |
| Ctrl+S, Ctrl+Z, Ctrl+Shift+Z, Tab in the source | kept for a hardware keyboard (decision 6) | |
| the computer's *Generate with LLM* dialog's **Anki decks** box (`exercisePrompt`, 305: vocabulary from the person's Anki decks) | **gone** (no Anki on the device) | the owner's decision |

Nothing is lost silently: every row is kept, moved, or gone with its reason.

### Its address, and where it is reached from

**The address is the computer's: `/studio/doc/<id>/edit`**, added to `lib/appframe.py`'s `PAGES` (and its twins,
`lib/appbridge.js` and `lib/parseh.js`'s `MOBILE_PAGES`), with the app mode drawing the device layout (as the deck
page does: `templates/edit.html`'s loader asks for an `appedit.js` / `.css` only when `<html data-app>` is set). A
note in a seam keeps its own address, `<book>/notes/doc/<id>/edit` and `/youtube/v/<id>/notes/doc/<id>/edit`, added
the same way. `/studio/new` (an unsaved document) is **not** a device address: on a device a document is made first
(3B's *Write it yourself* sheet asks the title and the two languages and creates it through `POST /studio/api/docs`),
then this page opens on it, so a draft always has a document id to belong to.

* **3B's *Write it yourself*** lands here, on the text, the caret on the first empty line under the header (3B's
  decision 7), instead of on the document page as built.
* **The document page on the device** (`/studio/doc/<id>`) gets an **✎ Edit** in its mobile bar, and its ⋯ sheet
  (`Devkit.docMore`) gains *Edit*; the editor opens at the words that were at the top of the reading page.
* **A half-written card** on the document page and on the documents shelf: "Changes not saved yet · kept 3 minutes
  ago", *Continue*, *Save them*, *Throw them away* (3B's `Devkit.halfway`, question 6).
* **A note in a seam** — see below.

### The layout in the five forms

From top to bottom: **the bar** (←, the title as a button, the *Preview / Text* switch where one pane shows at a time,
**＋**, **⋯**, **Save**); a one-line state under it ("Not saved yet · kept on this device as you type", "Saved");
**the panes** (the text, a plain `<textarea>` in the computer's monospace, the preview drawn by the server 400 ms
after the last key); **the insert row** above the keyboard while the text has the focus.

| | the text and the preview | keyboard down | keyboard up |
|---|---|---|---|
| **phone upright** (390 × 844) | one at a time: *Preview* in the bar swaps them, the same words in view (the first block on the screen, by its source line) | the bar, the text, nothing else | the bar, the text, the insert row; the switch hides (`edit-05`): the caret kept above the row |
| **phone sideways** (844 × 390) | one at a time, as upright | the bar folds while scrolling down (`data-dk-fold`) | **the text and the insert row only** (2A): the bar and the state line gone, about 100 px of text above the row (launcher) |
| **tablet upright** (800 × 1280) | **question 2**: side by side, 400 px each (recommended), the scroll kept together | | side by side, unchanged (858 px high) |
| **split screen** (600 × 900) | one at a time, as a phone (under 760 px side by side is too narrow for either) | | as a phone |
| **tablet sideways** (1280 × 800) | **side by side**, the divider moved by its two 48 px buttons (`Devkit.panes`), **the scroll kept together** | | side by side, unchanged (440 px high) |

**The scroll kept together** is the computer editor's own pane alignment (`editor.js` 433–590: every top-level
block of the preview carries `data-src-line`; the source's line positions are measured in a mirror of the
textarea; scrolling either side maps through those anchors piecewise, aligned at 35 % of the height), reused as it is.
The prototype does the same with a mirror of its own (`proto.js`, `align`), and it holds on a real document
(`scroll-01-…-tablet-sideways`). **The live preview's anchor by a block's words** (`live.js` 172, `topAnchor` and
`restore`: the block found again by its first 80 characters, then the nearest line) is what keeps the place on a
**switch** between the two on a phone, on a turn and after a preview is redrawn; it moves into the kit's
`Devkit.anchor` (which already finds a block by its words) with `data-src-line` as its blocks.

**Sheets**: bottom sheets on a phone upright, side sheets full height on a phone sideways, side sheets on a tablet
(the kit's); the big sheet (3C) for the exercise form, the pictograms, the LaTeX drawing and the LLM's exercises.

### The ✎ on a preview block, by tap

A tap on a block of the preview (a paragraph, a heading, a list, a drawing, an exercise, a figure) **marks it** (an
outline) and puts a **48 px ✎** at its top corner; a tap elsewhere or a scroll takes it away. What inside a block
acts on a tap already (a link, a ▶, a flashcard's turn, a footnote's mark, a choice of an exercise) keeps its tap and
gives no ✎; **a tap on a target-language run opens its word cloud** (its lookup, its transliteration and kana,
as the computer's hover does) and also marks its block. A tap on the ✎ opens a small sheet named for the block (*This paragraph*, *This drawing*, *This
exercise*) with:

* **Go to its text** (primary): the text shown (on a phone), the caret at the block's first line, that line at a
  third of the height; the keyboard comes up because the field has the focus.
* **Edit in the text box…** on a `[…]{tl}` block (the `tl` box, its own direction and face).
* **Edit the exercise…** on an exercise (3C's form on that block, as `editExerciseAt` does).
* **Edit the drawing…** on a `::::latex` drawing (question 3) and **Edit the formula…** on a `[…]{math}` or `:::math`
  one (question 4; new: the computer has no ✎ on a formula).

On a tablet sideways the ✎ is the same; *Go to its text* puts the caret in the left pane and the scroll follows.

### The insert row

`Devkit.keybar([textarea], …)` while the text has the focus, on the keyboard's edge; **the selection and the focus
kept across a tap** (the kit stops `pointerdown`; proved in the prototype: a word selected in a Persian line and *tl*
tapped gave `[کتاب]{tl}`, on every form). **Six 48 px buttons and *⋯ More***, which fit 390 px with the kit's gaps
(the prototype's first row of seven with words — *● Colour*, *Note* — ran off the screen and took *More* with it;
the row scrolls sideways in the kit, so nothing said it was cut):

* **Proposed row (question 1):** **↺** undo · **[tl]** · **●** colour (a sheet of the colours) · **[^]** a footnote ·
  **ZWNJ** (only where the prose or the target is Persian, else **«»**) · **⋯ More**.
* **More** (a sheet, the kit's): ↻ redo, *Link*, «», =, →, ✗, ✅, ⏎, *[la]* block, *[math]*, *kana* (Japanese
  documents), **B**old, then *Picture…*, *Record…*, *Pictogram…*, *Exercise…* (the same as ＋, so a phone sideways
  with the bar gone reaches them), *Edit in the text box…*, *∑ Maths…* and *LaTeX drawing…* (questions 3, 4).
* Nothing fires while an IME composes (`Devkit.composing`); a Japanese document's row trades ZWNJ for *kana*.

### Media at the cursor

**＋** (the bar) and *More* (the row) open **Add at the cursor**, a sheet in groups: *A picture* (*Take a photo*,
*Choose a picture*, *Pictogram…*), *A recording* (*● Record with the microphone*, *Choose a recording file*), *An
exercise* (*Add an exercise…*, *Generate with an LLM…*, *Load from a deck…*), *A link* (*To another document…*, *A
YouTube video…*), *Already in this document* (*Its pictures…*, *Its recordings…*, with the clip tray's clips). A
picture goes through `Devkit.pickFile('image/*', {capture})` and the document's door as today (`POST
/api/docs/<id>/images?name=`, HEIC to JPEG); a recording through `Devkit.record` and `POST /api/docs/<id>/audio`
(kept as the device records it, as 3C); a pictogram through the ARASAAC picker with its credit
(`ensureArasaacCredit`). Each is inserted at the caret kept from before the sheet opened (the line the computer
writes: `![](images/…)`, the audio figure, the pictogram's figure). A large picture uploading when the app goes away:
`Devkit.upload`'s line, as 3B.

### Exercises in a document

* ***Add an exercise…***: 3C's type picker and form in the big sheet, **as built**, with *Insert* as its primary
  (the form's document mode, `openExerciseForm`'s insert path); the block is written at the caret.
* ***Generate with an LLM…***: a big sheet in three parts — *what to ask for* (the exercise types as tiles, the
  page itself always in it; the Anki box gone), ***Copy the prompt*** and ***Share to an app…*** (3B decision 5),
  and ***Its answer***: a big field with *Paste*, and *Put them at the cursor* (the answer checked by the server's
  parser first; a refused answer shown with *Copy what was wrong*, 3B decision 8). Today the computer only copies the
  prompt and the person pastes the answer into the source; on a device the paste step is part of the sheet. **The
  round trip is one draft**: leaving for the chatbot app and coming back finds the sheet at its part, the answer
  field as it was.
* ***Load from a deck…***: the decks of the document's language, then an exercise; copied in with its media as
  today (`loadFromDeck`, 207).
* *+ Deck* and *Add all exercises* stay the document page's (3B).

### The draft, save, the name, the lease

* **The draft on the server as typed**: `Devkit.draft('editor:<doc id>', textarea)` — the text and the selection,
  600 ms after the last key, at once on hidden; plus the pane shown and the scroll, and an open LLM sheet's part.
  Restored on load ("Your changes not yet saved are back", proved after a reload in every form, `doc-04-…`), on a
  resume, after a kill. Cleared on *Save* and *Throw away*. The computer's in-page history (↺ ↻) is not in the draft:
  after a kill, undo starts from the restored text.
* **Save**: `PUT /api/docs/<id>` as today (`save`, 915, with `since` and the names mark); the state line says
  "Saved". A name in use (409) → the kit dialog, one field, *Save under this name*; the computer's two-sided form
  (rename the other one) is offered only when the other is also being saved, which never happens on the device.
  A saved document syncs as today.
* **The name**: *Title and languages* (the title button, or ⋯): *Title*, *Written in*, *About* — written into the
  header lines of the text (`title:`, `lang:`, `target:`) and seen there too; a new title renames the document at
  the next save, every link following (store.save). The header stays in the text (question 7).
* **The lease**: held while the page is open, as today; let go on `pagehide`. A sync that touched the document
  while the app was killed: on reopening, the draft is kept and the page says "This document was changed on
  <partner>: your changes are kept" with *Look at theirs* (3C's open item, the same words).

### Notes in a book's or a video's seams

They **are** studio documents under the book's or the video's notes mount, and the same editor edits them (the brief).
On the device today the mobile pages hide both ways in: the seam's **+** (`.gap .plus`) and the note viewer's
**✎** (`#ntedit`) (`lib/mobile.css` 451–461, 775–785). In the app mode **both come back** (3E brings the rest of the
player's and the reader's editing):

* a tap on a seam's **+** makes the note (as on a computer) and opens this editor on it; the note viewer's **✎**
  opens it on an existing note;
* **the editor opens as a page of its own** at the note's `/notes/doc/<id>/edit` (question 8), full screen, not
  inside the note viewer's frame; ← returns to the reader or the player at the same seam (its position is kept
  already), which reloads the note (`ntShut` → `loadNotes`).
* A note's editor offers the same row and ＋ except *An exercise* (a note never had decks: `NOTES_SOURCE` with no
  deck routes) — as on a computer, where `decks_here` decides.

### Not offered

* **The live-preview tab** (`BroadcastChannel`, `live.js`): one window only.
* **The layout panels**: the image knobs, a player's ⚙ (layout and clip window), the `{la}` block's panel. What is
  written is kept and drawn; a person who wants a width types it in the source.
* **Paste or drop of a picture**, any drag.
* **The math editor and the LaTeX drawing sheet**: questions 3 and 4 (the brief says not; 3C offers both in the form).
* **`/studio/new`** (an unsaved document): a document is made first (above).
* **Stop server**, the *Own tab ↗*, `beforeunload`.

### The keyboard, back, the background

* **The keyboard.** The text and the row above it on every form; on a phone sideways nothing else. **The caret kept
  above the row**: the textarea scrolls its own lines so the caret's line stays above the row (measured in the
  prototype on every form: going to a block's text, typing, wrapping, and the end of the text). Enter is a new line,
  never an action. A hardware keyboard: Ctrl+S saves, Ctrl+Z / Ctrl+Shift+Z undo and redo, Escape is back,
  Ctrl+Enter *Save and read it*; the insert row stays off while no on-screen keyboard is up, and ＋ and ⋯ are in the
  bar (decision 6).
* **Back, in order:** an open small sheet (the colours, the note's dialog, a block's ✎ sheet, the recorder, More) →
  a big sheet (the exercise form keeps its own draft, 3C decision 4; the LLM's sheet keeps its part) → the ✎ mark on
  a block → **the preview back to the text on a phone** (the text is the editor's home) → leaving the editor (the
  draft kept, question 6) → the document page, the shelf, or the reader / player at its seam.
* **The background.** Mid-typing: the draft is saved on hidden; a resume finds the text, the selection and the scroll;
  a kill reopens the editor as it was (the app reopens the last page; the half-written card on the document page
  catches the rest). Mid-recording or mid-upload: as 3C. The lease lapses after two minutes away and is taken again on
  the resume (`lib/syncpage.js` already re-opens it).

### What the kit must add

Found while building the prototype (`proto-3d/` does each by hand):

1. **`Devkit.panes` with its switch placed elsewhere** (`{tabs: false}` and `show()` from the page's own bar
   button): the kit's tab row costs 56 px a phone sideways does not have.
2. **`keepInView` for a textarea's own lines**: today it scrolls a sheet's body or the window; a long textarea
   scrolls itself, and the caret's line must stay above the row (`proto.js`, `caretInView`, a mirror of the text).
3. **`keybar` that never pushes *More* off the screen**: the row scrolls sideways silently; *More* should stay pinned
   at the end and the row hold only what fits (the prototype pins it with `position: sticky`).
4. **`Devkit.anchor` keyed by `data-src-line`** for a textarea and a preview at once (the switch's same-words, a
   turn, a redraw), sharing `live.js`'s rule (the block's first 80 characters, then the nearest line).
5. **A tap-to-mark on rendered blocks** (`Devkit.blockTap(container, {skip, onPick})`): the 48 px ✎ at a block's
   corner, kept clear of what inside the block takes a tap; 3E's chunk editing wants the same.
6. **A sheet opened from the row while the keyboard is up** (*More*, the colours): the keyboard stays up (the row
   keeps the focus in the field, by design), so on a phone sideways the side sheet gets the ~150 px left and shows
   one row of its buttons (`edit-07-more-inserts-phone-sideways`). On `short` with the keyboard up, *More* should
   **replace the row by a second scrolling row** (the 2A rule: one row of inserts, nothing else), and a sheet that
   needs room (the colours with their names, the note's field) takes the keyboard down first.
7. **`ParsehLease` re-taken on a resume** said in the kit's words when it fails (today `syncpage.js` speaks the
   computer's).

### What the prototype showed

109 screenshots of the device, by touch, in the five forms, and 5 of today's editor on a computer
(`design-3d/index.html`):

* **No tap target under 48 px and no sideways scroll on any prototype screen.** The ten screens flagged are today's
  real pages on the device: the "Not on this device" page's 24 px brand link and the document page's 42 px *Aa*.
* **The caret above the row, measured on every form** in four places (a block's text reached by its ✎, typing, a
  selection wrapped, the end of the text): kept everywhere, **after one fix**: at first the end of the text sat
  17 px under the row on every form, because the textarea runs under the row and cannot scroll its last line clear
  of it. The text's bottom padding grows by the row's height while the row is up (`--dk-keybar-h`).
* **The selection survives the tap**: a word selected in an unmarked Persian line and *[tl]* tapped gave
  `[کتاب]{tl}` on every form, the keyboard still up.
* **The row of seven with words did not fit 390 px** and the kit let it scroll, carrying *More* out of sight: six
  short labels and a pinned *⋯* fit every form (kit item 3).
* **Per-line `unicode-bidi: plaintext` in the source garbles markup** in a Persian line (`{tl}[کتاب]` drawn
  backwards): the source keeps one direction for the whole text, as on a computer.
* **On a phone sideways with the keyboard up**, the text and the row are all there is (~100 px of text above the row
  in the launcher's 390 px with 60 % keyboard); *More* opened as a side sheet squeezed into that height (kit item 6).
* **The scroll kept together** holds on a real document side by side: the drawing's frame, the exercise and the
  footnote line up across the panes on a tablet sideways and upright (`scroll-01-*`).
* **The draft** came back after a reload in every form ("Your changes not yet saved are back").
* **Today on a computer at a phone's width**, the editor's bar wraps into seven rows and takes the top third of the
  screen (`today-05-editor-phone-width`), part one's finding for this page.
* The server's LaTeX frame in the preview says "which this computer does not have" on the device (3C's finding,
  `Devkit.words` in the app mode), and `{math}` stays as its LaTeX in the prototype only because it does not load
  MathJax.

### Still open

* The **source font** on a device: the computer's monospace is narrow for Persian; the `tl` box is the comfortable
  way to write a long Persian passage. Whether the source switches to the prose language's face when it is right to
  left (the computer does: `rtlFace`, 634) is kept as is.
* **Spell-checking and the keyboard's suggestions** in the source: off today (`spellcheck=false`); Android's
  keyboard still suggests and auto-corrects markup (`]{tl}` → `] {tl}`). `autocorrect="off"` and
  `autocapitalize="off"` on the textarea; the WebView honours them per keyboard.
* **A document of 2 MB** (a book-length note): the draft is capped at 2 MB (section 6); a longer text is saved
  directly without a draft, and the page says so.
* The undo history across a kill (not in the draft).
* How a **Japanese IME** behaves with the row's wrap while a phrase is being converted (no wrap fires mid-composition
  by the kit's rule; the converted text is wrapped on the next tap).

### Questions for the owner

1. **The insert row.** Which six go in the row (the rest in *⋯ More*)? (a) **↺ undo · [tl] · ● colour · [^] note ·
   ZWNJ (Persian documents; «» otherwise) · ⋯ More**. (b) As (a) with **＋ media** in place of ↺ (undo in More).
   (c) As (a) with **link** in place of the footnote. (d) Your own six from the computer's bar. **I recommend (a):**
   [tl], the colour and ZWNJ are what the computer's bar is used for in a Persian lesson; undo has no other home on
   an Android keyboard; the footnote is the dialect's one insert that needs two places in the text.
2. **The tablet upright (800 × 1280).** (a) **Side by side**, 400 px each, the scroll kept together, as on a tablet
   sideways (one pane at a time on the split, under 760 px). (b) **Stacked**: the preview above the text, a third of
   the height, folding to its title while typing (3C's decision 3 for the form). (c) One at a time with the switch,
   as on a phone. **I recommend (a):** the preview at 400 px is the width a phone reads it at, so it is a true
   picture; the scroll kept together only works side by side; with the keyboard up 858 px are left, room for both.
   (b) folds the preview away exactly while typing; (c) wastes the screen.
3. **The LaTeX drawing sheet: one rule for the form and the editor.** 3C decided (decision 6) the sheet **is**
   offered in the exercise form (source and theme written, drawn by a partner or shown as a frame); the brief says
   the editor does **not** offer it. (a) **Offered in both**: in the row's *More* and from a drawing's ✎ in the
   preview. (b) Offered in **neither** (3C's decision 6 reversed): a drawing is typed in the source as text. (c) As
   the brief: the form yes, the editor no. **I recommend (a):** the sheet is built and works over the big sheet
   (3C), the frame says plainly that it is not drawn yet, and one rule is easier to say than two.
4. **The math editor (∑) in the editor.** The brief offers it "if it fits"; 3C offers it in the form's row. (a)
   **Offered**, in *More* and from a formula's ✎ (the sheet as 3C shows it: the LaTeX field, MathJax's picture under
   it). (b) Not offered: `[…]{math}` and `:::math` typed in the source still render. **I recommend (a):** it fits a
   side sheet on every form (`add-07-maths-*`), MathJax is in the page, and 3C already offers the same sheet.
5. **The ✎ on a preview block.** (a) **A tap on a block** marks it and shows a 48 px ✎ at its corner; what inside
   the block already takes a tap keeps it, and a tap on a target-language word opens its cloud as well. (b) A **long press** on a block opens its sheet at once (no ✎). (c) An
   *Edit marks* switch in the preview that puts a ✎ on every block. **I recommend (a):** a tap is what a finger
   tries first, the ✎ says what will happen, nothing is hidden behind a hold, and it leaves taps on links, ▶ and
   cards alone.
6. **Leaving the editor with unsaved changes.** (a) **Back closes at once and keeps the draft**; the document page
   (and the shelf) show "Changes not saved yet" with *Continue*, *Save them*, *Throw them away* (as 3C's decision 4
   and 3B's decision 1). (b) Ask first: *Save* / *Keep for later* / *Throw away*. (c) Save automatically on leaving.
   **I recommend (a):** leaving for the chatbot app is the normal way of working, the draft on the server is not lost
   work, and it is the rule every other device surface follows. (c) would put half-written text into a synced
   document.
7. **The header lines in the text.** (a) **Kept in the text**, and *Title and languages* (the title button, ⋯)
   writes them for a person who does not know the syntax. (b) **Hidden** on a device: the text starts under the
   header, the sheet is the only way to change it. **I recommend (a):** what is written is what is saved, the
   preview's lines stay those of the text, and the sheet is there for those who never type a header; 3B already
   asks them in its sheet before the first screen.
8. **Where a note in a seam is edited.** (a) **A page of its own**, full screen, ← back to the reader or player at
   the same seam. (b) Inside the note viewer's frame over the reader or the player (as a computer does today,
   `ntShow(id, …, 'edit')`). **I recommend (a):** a frame inside a frame has no room for the keyboard and the row on
   a phone, its back order is the frame's, and the reader already keeps its place.

### Decided with the owner (2026-11-26)

All eight were put to the owner with the recommendation above. He took seven recommendations; on question 2 he chose
his own answer. They are rules now.

1. **The insert row** is ↺ undo · [tl] · ● colour · [^] footnote · ZWNJ (« » outside Persian documents) · ⋯ More.
2. **The layout is the person's choice, on every form** (the owner's answer, wider than the question). A layout
   switch in the editor's bar offers *One at a time*, *Side by side* and *Stacked* (preview above the text) on every
   form, phones included. The defaults: one at a time on a phone upright, a phone sideways, the split and a tablet
   upright; side by side on a tablet sideways. The choice is remembered on the device, one for each form, and
   whatever it is, a phone sideways with the keyboard up still shows only the text and the insert row. Side by side
   keeps the scroll together in every form where it is chosen.
3. **The LaTeX drawing sheet is offered in both** the exercise form and the editor (the row's *More*, and a drawing's
   ✎ in the preview): source and theme written, drawn by a partner (4B) or shown as a frame not yet drawn.
4. **The math editor (∑) is offered**, in *More* and from a formula's ✎ (new: the computer has no ✎ on a formula).
5. **The ✎ on a preview block**: a tap marks the block and shows a 48 px ✎ at its corner; what inside it already
   takes a tap keeps it; a tap on a target-language word also opens its cloud.
6. **Leaving with unsaved changes**: back closes at once and keeps the draft; the document page and the shelf show
   "Changes not saved yet" with *Continue*, *Save them*, *Throw them away*.
7. **The header lines stay in the text**, and a *Title and languages* sheet writes them.
8. **A note in a seam is edited on a page of its own**, full screen; ← returns to the reader or player at the same
   seam.

### As built (a0.7.1, 3D)

* **Files.** The page on a device: `markdown/app/static/appedit.js` and `appedit.css`, written into
  `templates/edit.html` by the server (`server.render_template`: `{{APP_EDIT_HEAD}}` = `deckroutes.MODE_SCRIPT` and the
  stylesheet, `{{APP_EDIT_FOOT}}` = the script) **in the app mode only**; with it off both are empty and the page is
  a0.7.0's (`tests/test_appedit.py`). `static/editor.js` gained one app-mode branch (`APP`, false with the mode off):
  its own functions handed out on `window.ParsehEditor` (undo, setSource, footnote, colour, images, audio,
  editExercise, editDrawing, editTl, …), the leave-the-page question, the layout panels and a pasted or dropped
  figure skipped, the alignment run only side by side (down to 120 px panes), the name in use asked through
  `ParsehEditorApp.askName`, and a `parseh:saved` event. The address in the three lists (`lib/appframe.py`,
  `lib/appbridge.js`, `lib/parseh.js`): `/studio/doc/<id>/edit` and `<book or video>/notes/doc/<id>/edit`.
* **The kit** (section 6, the API above): `Devkit.caret` / `caretInView` and `keepInView` for a text that scrolls
  itself (item 2); `keybar` with More pinned and the second row on `short` (items 3, 6), `room` for an entry that
  needs the keyboard down; `Devkit.lines` (item 4); `Devkit.blockTap` (item 5); `panes({layout})` (item 1, the switch
  is the page's own); `lib/syncpage.js` renews the lease at once on a resume and says a lease it cannot take in the
  device's words, and a question answered elsewhere says "Answered in Settings on <partner>" (item 7).
* **The document page and the shelf** (`lib/devkit.js`, `docEdit`, `unsaved`): ✎ Edit in the mobile bar (the ✎ alone
  on a phone upright, "✎ Edit" from medium up) and in the ⋯ sheet, opening the editor at the line at the top of the
  page (`?line=`); the card "Changes not saved yet · kept N minutes ago" with *Continue*, *Save them* (PUT with the
  library's names mark) and *Throw them away*, on the document page and on `/studio/`. The page's *Aa* is 48 px now.
* **Notes** (decision 8): `lib/mobile.css` hides the seam's + and the viewer's ✎ only outside the app mode; in it
  `lib/devkit.js` (`notesAsPages`) watches the note viewer's frame and opens an `/edit` address as the page itself;
  ← goes back in history to the reader or the player, which keeps its place. A note's editor has no *An exercise*.
* **3B's *Write it yourself*** lands on `/studio/doc/<id>/edit?at=end`, the caret on the empty line under the header.
* **The draft**: `editor:<the document's address>` holds {text, selection, pane, scroll, llm}; the LLM's answer has
  its own (`llm:…`), and an open LLM sheet comes back after a kill. *Throw away the changes…* in ⋯ drops it and
  reloads the saved text.
* **Tests.** `tests/smart/page/studio-app-editor.mjs` (by touch in the five forms, keyboard by a shrunken viewport; round
  trips read from the document kept; the draft across a reload and the background; back order; a note made from a
  book's seam and back at the same scroll), `tests/smart/journey/studio-drafts.mjs` (the draft when the system ends Parseh).
  `tests/smart/page/kit.mjs` gained the 3D pieces (`python3 tests/smart/run.py kit`) on the samples page's new section; `tests/test_appedit.py`;
  `tests/app_add.mjs` expects the editor after *Write it yourself*; `tests/test_appframe.py` the new addresses.
* **Moved against the design.**
  * The bar is **two rows on a phone upright** (← title Save; Preview, Layout, ＋, ⋯ and the state), one row from a
    phone sideways up: the layout switch (decision 2) did not fit one row of 390 px with a readable title.
  * The layout is remembered **per kit form** (narrow, short, medium, wide): the split (600 × 900) and a tablet
    upright are both *medium* and share one choice.
  * The insert row's buttons work the computer's own handlers (the hidden bar's `#ins-tl`, `#ins-link`, …), so a
    device writes exactly what a computer writes; the colour is a kit sheet (five colours, *No colour*, a colour of
    one's own), the footnote a kit dialog (its name is always `n<N>`).
  * The word cloud on a tap is the computer's cloud placed by the word (not the reader's bottom sheet).
  * *Edit the formula…* rewrites the first `[tex]{math}` of the block's lines (or its `:::math` fence).
  * *⇄ Written right to left* is the computer's switch, remembered in the browser's storage, not prefs or the draft.
  * The LaTeX drawing, maths, text-box, pictogram, doc-link, YouTube and the pictures' and recordings' managers are
    today's overlays, each in the back order (3C's rule); *Load from a deck…* is today's dialog.
  * *Generate with an LLM* checks the answer with `/api/preview` (an answer with no exercise is refused); its types
    are `ParsehPromptPick.boxes`, no Anki box.
* **Open.** The source font for Persian; spell-checking (autocorrect/autocapitalize are off on the field); a draft
  over 2 MB is refused by the store without a word; the undo history across a kill; "changed on <partner> while
  away" on reopening is not said yet; the 409 dialog renames only this document; the hover ✎s of the computer
  are hidden by CSS, not unbound; the layout sheet's choice is device storage (`localStorage`), as the owner's
  "on the device" asks.

### As built (a0.7.1, fixes B)

* **The PDF and the drawings from the editor** (the brief's 4B "from … the editor (3D)", against the 4B design's "the
  editor's preview has no PDF"). ⋯ → *PDF…* opens the document page's own PDF sheet (`Devkit.pdfSheet`) on the saved
  document; with changes not saved it asks first, "Save the changes first?" (*Save, then go on* / *Not now*). Every
  frame of the preview a device cannot draw carries *Have <partner> draw it*: the text as it is in the editor goes
  (`POST /__jobs/draw`, `lib/jobsdoors.py`: the drawings of a text not saved anywhere, as one `latex-draw` job; nothing
  is compiled on the device), and, drawn, the preview is drawn again. No computer paired: no *PDF…*, a sentence in ⋯
  ("Its PDF is not made on this device: a PDF needs LaTeX, and no computer is paired to make it."), no button on a frame.
* **A draft over 2 MB** (refused by the store without a word): a long text's draft holds only what changed against the
  saved text (what lies between the same start and the same end); when even that is over 2 MB, the state line and
  the voice say "too long to keep as you type: save it to keep it". A draft whose saved text changed since says so
  instead of putting back a wrong text.
* **The undo history goes with the draft**: as changes, one after another, the last hundred steps while they fit in
  256 kB (`ParsehEditor.history` / `setHistory`, `editor.js`'s app branch); after a kill ↺ and ↻ go on from there.
* **The source's face**: written right to left the source is in the language's face, as on a computer — the device's
  stylesheet had put the monospace back over `#src[data-face]`; left to right, a letter the monospace has not got falls
  to that face (`--ae-script-face`). On Android's monospace (no Arabic letters) that is the Persian face; on a computer
  whose monospace has them (DejaVu Sans Mono) it changes nothing, so the left-to-right case is not measured.
* **Spelling**: off for the markup (spellcheck, autocorrect, autocapitalize, autocomplete off); ⋯ → *Spelling
  suggestions: on* turns them on for prose, remembered on the device (`localStorage`).
* **Tests.** `tests/smart/page/studio-app-editor.mjs` (no partner, undo across a kill, a 2.1 MB document's draft across a
  kill and its refusal said, the face measured, spelling); the drawing and the PDF from the editor in `tests/app_jobs.mjs` part B.

## Editing inside a video and a book (3E)

*Lane 3E design, a0.7.1: for the owner's agreement.* What a person with only a device can correct in a video or a
book they already have: what is written **under** the words (a phrase's or a chunk's transliteration, vocabulary,
meaning, a video phrase's note, the colour marks), where a phrase or a chunk ends, a stretch glossed by an LLM, the
video's or the book's information, a book's chapter names, the notes in the seams, and deleting a video. **Never the
words themselves** (the transcript, the book's text), never a time. App mode only: with it off the player and the
reader are a0.7.0's, and the phone's browser on a computer stays a reader. Built on the kit (section 6) and on what
3C and 3D added to it (`Devkit.blockTap`, made for 3E too; the sheets; the draft; the lease's device words; notes as
pages of their own).

A prototype (`.claude/a071-build/proto-3e/`, not a product path: `proto.js`, `proto.css`) is **laid over the real
player and the real reader** in the launcher's device (`tests/lib/applaunch.mjs`, seeded tree, limits on): the Persian
fixture video (`tests/fixtures/videos/persian/fA6bK2mQ8sT`, given the seeded film `media.mp4` as its picture and a
model's note on two phrases) and the Persian fixture book (`mini-fa`). It reads the real annotations and the reader's own
`srcOf()`, asks the real server only what writes nothing (`/youtube/api/divide` and `__divide/chunk` with `preview`,
`/youtube/api/region/prompt` and `__region/prompt`), makes one real save into the book (`__edit/chunk`, the reader
rebuilt in-process), and is driven by touch and photographed in the five forms (`shoot.mjs`), with today's editing on a
computer beside it (`today.mjs`): `.claude/a071-build/design-3e/index.html` (`sheet.py`).

### What it is today

**On a computer**, the player (`youtube/lib/player.html`, `player.js`) and the reader (`lib/tex2html.py`, the page it
builds) write through these doors, each held one at a time per video or book (`serve.py`, `VIDEO_WRITES`,
`BOOK_WRITES`):

| door | the player | the reader |
|---|---|---|
| a chunk's fields and colour | `/youtube/api/edit` (cloud ✎ → `openEditor`, 1909; colours `colourRow`, 915) | `__edit/chunk` (`#chpen` → `openChunk`, 7968; `saveChunk`, 8366) |
| where a chunk ends | `/youtube/api/divide` (`dvStart`, 3692; preview / split / merge) | `__divide/chunk` (`#dvbox`; the page asks "reload the reader", 9853) |
| a stretch glossed by an LLM | `/youtube/api/region/prompt\|apply` (`#rgpanel`, `rgOpen`, 6708) | `__region/prompt\|apply` (`#rgbox`, 8675) |
| the information | `/youtube/api/editmeta` (`#vmbox`: title, native title, channel, level, blurb, kanbun order) | `__edit/meta` (`#bmbox`: title, its translit and English, author and translit, year, blurb, order) |
| chapter and section names | — | `__struct/chapter`, `__struct/section` (`#secbox`, `.tocedit` in the contents; "reload to see it", 4336) |
| the ✱ notes highlighter | `#notesbtn` ‹ › (writes nothing) | — (books have no `note`) |
| the notes in the seams | `.gap .plus`, `#ntedit` (3D: a page of its own) | the same |
| deleting the video | the shelf card's × (`ytpages.py` 407, `/youtube/api/delete` → `videos/.trash/`) | (a book is deleted from the shelf; not 3E) |
| not 3E (the brief) | `/api/times` (the timings), `/api/reflow` (move text), estimate, the sound, clips, the Anki card, `#subedit`, *send again* | the narration doors, `__reading/*` (folding), sections, the variety, clips, the Anki card, the PDF |

**On the device today** all of it is shut:

* the reader: `lib/mobile.css` **459–461** hides `#chpen`, `#anki`, `#bmbox`, `#chbox`, `#dvbox`, `#fdbox`, `#rgbox`,
  `#narrbox`, `#naskbox`, `#secbox`, the download sheet, `#ntread`, `.tocedit`, `#tocsecs`, the cloud's *card* and *✎
  edit*; **464** keeps `#ntedit` and the seam's + in the app mode (3D); the header rule at **302** hides every header
  button the reader's editing starts from (*book info*, *gloss with an LLM*, …);
* the player: `lib/mobile.css` **785–787** hides `#anki`, `#dvbox`, `#ntread`, `#vmbox`, the cloud's *card*, *✎ edit*,
  colours (`.colrow`, `.cstat`) and `#subedit`; **788** keeps the notes' + and ✎ in the app mode (3D); **790** the *send
  again* box; the mobile header keeps only the hub, the channel, *Aa*, ⚙ and ?, so *video info*, *the timings*, *move
  text*, *gloss with an LLM* and *✱ notes* are gone with it (`today-01-player-today-*`);
* the gestures: `lib/mobileplayer.js` **583–597** and `lib/mobilereader.js` **57–79** refuse a modifier-click on a
  phrase (a card) and the E key (the chunk's editor).

(The brief's 783–785 and 581–595 have moved by two to four lines; 459–461 is where it said.)

**A tap is taken already on both pages**: on the player a tap on a phrase opens its gloss, a hold its menu (*Copy*,
*Copy the caption*, *Review later*), a tap on a time plays from there; on the reader a tap on a chunk plays the
narration from it and opens its gloss or the dictionary's sheet (`today-02/04-*`). Editing cannot simply take the tap
over (question 1).

Every control, and what becomes of it on the device:

| today on the computer | on the device | why |
|---|---|---|
| the cloud's **✎ edit**, `#chpen` (hover), E | **moved**: the *✎ Edit* switch puts the page in its edit mode; a tap on a phrase or chunk marks it and shows a 48 px ✎ (`Devkit.blockTap`); the ✎ opens its sheet (question 1) | nothing behind hover (3.1); a learner's tap stays a learner's |
| the phrase's or chunk's **text** (`fa`), *this phrase / paragraph need not reproduce* | **shown, not edited** (question 4): the words at the top of the sheet; the box gone | the brief: not the transcript's editing; a book's text is not the device's either |
| reading (kana), transliteration, vocabulary (+ its four insert buttons, *reads as*), meaning, note (video) | **kept**, one field each in the sheet; the vocabulary's inserts as four 48 px buttons; *reads as* under it | the brief |
| the word line (Japanese, Chinese: `Parseh.wordstrip`) and *Propose* | **kept** as it is drawn (a strip of buttons), *Propose* only where the analyzers answer (never on a device: the venv) | it is page code |
| the colours (four dots and *none*, `colourRow` / `#chcol`) | **kept**: a row of five 48 px buttons with their names | each dot is 14 px today |
| *⊕ sources* (dictionary, a machine's reading, sentences, external chatbot) | **moved** to *More → Look it up…*, a sheet of its own over the chunk's | the side column has no room on a phone; all four run on a device (lookup, WASM MT, the corpus, a prompt) |
| *save* Ctrl+↵, *revert*, *delete gloss* / *undo delete* | *Save* (the sheet's primary), *Delete the gloss* in *More*, with an *Undo* for a few seconds (as 3C's steps); *revert* = × (the draft dropped) | |
| *✂ cut in two*, *join next*, *join previous* (`#dvbox`, the server's preview) | **kept** in *More*: a sheet with the words and a 48 px ✂ between each two (the preview's places), the halves' fields under them; *Join…* shows the joined fields | the server's preview is the same door |
| *gloss with an LLM* (`#rgpanel`: click a caption for *from*, another for *to*; two switches; copy; paste; fill) | **kept**: from the edit band's ⋯ or a chunk's *More*: the stretch picked **by tapping** on the text (a bar at the foot says "From caption 2 to caption 4", *Next*), then the big sheet: two switches, *Copy the prompt*, *Share to an app…*, *Its answer* with *Paste*, *Fill from the answer* | 3B's and 3D's LLM sheet; the round trip is one draft |
| *video info* (`#vmbox`) / *book info* (`#bmbox`) | **kept** in the band's ⋯: *Information and level…* / *The book's details…*, the same fields, the level a native select | |
| the contents' ✎ on a chapter (`.tocedit[data-kind=chapter]`) | **kept, in the edit mode only**, 48 px; a kit dialog with one field (*Save*; empty = by its number) | the brief: the chapter names |
| the contents' ✎ on a section, *sections…* (`#tocsecs`) | **gone** | the brief: not section names |
| *✱ notes* ‹ › | **kept**, in the edit band as *✱ 2* (the count); on: the phrases with a note lit, and a floating ‹ *1 of 2* › that walks them, marking each (its ✎ one tap away) (question 7) | it is how a model's doubts are found |
| the seam's **+** and the note viewer's **✎** | **kept** (3D, a page of its own); the + **only in the edit mode**, at 48 px (question 6) | it is 23 × 16 px today, and a learner's page carries six of them on one screen |
| the shelf card's × (delete a video) | **moved** into the video's band ⋯: *Delete this video…*, a kit dialog; to the bin, *Put back* for 30 days in Settings (3C's decision 8) | a × on a card is a mistap on a phone |
| *the timings*, *move text*, estimate, the sound, clips, *send again*, `#subedit`; the narration, folding, sections, the variety, the PDF | **not offered** (the brief) | |
| the Anki card (*card*, `#anki`) | **gone** (no Anki on the device) | the owner's decision |
| Escape, Ctrl+↵ | kept for a hardware keyboard (decision 6); E stays off | |

Nothing is lost silently: every row is kept, moved, or gone with its reason.

### Where it is reached from, and the edit mode

* **✎ in the page's top bar** (a 48 px button beside ⚙, on the player and the reader, in the app mode only) turns
  the **edit mode** on. The top bar is replaced by **the edit band**, a contextual bar of the same height: **✓ Done**
  (primary, at the start), "Editing · tap a phrase" (or *a chunk*), on the player **✱ n**, and **⋯** (*Information and
  level…* or *The book's details…*, *Gloss a stretch with an LLM…*, a book's *Name the chapters…* which opens the
  contents, a video's *Delete this video…*). Every phrase or chunk gets a faint dashed outline, so the person sees what
  a tap now does.
* **In the edit mode a tap on a phrase or chunk marks it** and puts the 48 px ✎ at its corner (`Devkit.blockTap`);
  the page's own tap (play from here, the gloss, the hold menu, the seek) does not happen. A tap elsewhere or back
  clears the mark. The ✎ opens **the chunk's sheet**.
* **Out of it**, the page is a reader exactly as today. The gear's sheet says nothing of editing; the switch is the
  one way in.
* The mode is per page, not remembered: a page opens reading. A draft found on load (below) is the one exception: the
  page comes back in the edit mode with the sheet open.

### The layout in the five forms

**The video stays in sight while a phrase is edited** in every form (the brief), and paused (question 2).

| | the player | the reader |
|---|---|---|
| **phone upright** (390 × 844) | the video on top; **the sheet under it, over the transcript** (its top at the video's foot, `video-03-*`); keyboard up: the sheet rises over the video (the field and its row, 3.2), the video is paused anyway | the kit's bottom sheet (≤ 86 %) |
| **phone sideways** (844 × 390) | the player's own sideways layout (video left, transcript right); **the sheet is the kit's side sheet over the transcript**, the video at the left (question 3); keyboard up: the field alone, ~156 px | the kit's side sheet, full height, half the width |
| **tablet upright** (800 × 1280) and **split** (600 × 900) | **the sheet under the video, over the transcript**, as on a phone upright (question 5), the whole width | the kit's side sheet (400–480 px) |
| **tablet sideways** (1280 × 800) | **the side panel beside the playing video** (the kit's wide side sheet, no scrim): the video and the panel both in view | the kit's side sheet, no scrim, the text usable beside it |

* **The chunk's sheet**, top to bottom: the head (the phrase's name, "Phrase 3 of caption 2" or "1.1 · chunk 4", a
  ▶ on the player that plays this caption once and stops at its end, ×); **the words**, large, in their direction, with
  "The words are the transcript's and stay as they are; what is written under them is yours"; **Colour** (five 48 px
  buttons with names); **Reading** (where the language has one); **Transliteration**; **Vocabulary** (a field, *reads
  as* under it, the four inserts the computer has: *word*, *verb*, *compound*, *word in a meaning*, 48 px each); **Meaning**;
  **Note** (videos); the foot: *More…* and **Save**. *More…* is a sheet: *✂ Cut in two…*, *Join it to the next…*,
  *Join the previous to it…*, *Gloss from here with an LLM…*, *Look it up…*, *Delete the gloss*.
* **Cut in two**: the words with a 48 px ✂ between each two (the server's preview says where a cut may fall: a space,
  or between any two characters for Japanese); the first ✂ chosen; under them the two halves' fields as the preview
  splits them (vocabulary entries go to the half holding their headword), each editable; *Cut it here*. **Join**: the
  joined fields to correct; *Join them*. Nothing is written before the button.
* **A stretch with an LLM**: the sheet folds to a bar at the foot ("From caption 2 · tap the last one", *Cancel*,
  *Next*); a tap on a caption or chunk sets the end (a third tap starts again); the stretch is tinted. *Next* opens
  the big sheet (3C's full sheet): the two switches as 48 px toggles, *Copy the prompt* and *Share to an app…*, the
  size and what it asks for (the server's own words: "Nothing here needs glossing" when all is glossed), *Its answer*
  with *Paste*, *Fill from the answer*; the report of what was kept and dropped (the server's) in the same sheet.
* **Information and level / The book's details**: a sheet with the computer's fields; *Save*.
* **A chapter's name**: the contents (the reader's own panel) shows a 48 px ✎ beside each chapter in the edit mode; a
  kit dialog, one field in the book's direction, *Save*; empty takes the name away.
* **✱**: on, the phrases with a note are lit (a yellow underline) and a floating ‹ *1 of 2* › walks them, each one
  marked with its ✎ (`video-09-notes-lit-*`).
* **Delete this video…**: a kit dialog, "It goes to the bin on this device; Settings → What this device holds puts it
  back for 30 days", *Delete* / *Keep it*; after it, the videos shelf.

### Saving, and the book rebuilt in place

* **A chunk's save** goes through the same door as a computer's (`/youtube/api/edit`, `__edit/chunk`), whose checker's
  refusals are shown in the sheet in its own words, the sheet left open. On the player the page repaints the phrase
  (as today); on the reader the server **rebuilds the reader in-process** (1C: `_rebuild_reader`, `inproc.run_python`
  of `tex2html.py`) and the page repaints the chunk's rows (`repaintChunks`, 8295) without a reload: the place, the
  narration's position and the edit mode stay. **Measured on the device** (limits on, the Persian fixture book): a
  chunk saved and saved back, both rebuilds included, in **about 120 ms** (118–123 ms in three runs), `reader.ok` true.
* **A cut, a join, a stretch filled, the details or a chapter's name** renumber or retitle what the page drew at build
  time. A computer then says "reload the reader" and waits for a click (9853, 4336); **on the device the page reloads
  itself** at once, at the same chunk (the computer's own `sessionStorage` mark, `MINE('at')`, which it sets for that
  reload), **back in the edit mode**, with "Cut in two" (or "Saved") said for a moment. A reload that fails to rebuild
  (`reader.ok` false) is said in the sheet, which stays open.
* **The PDF** is stale after any of these, as on a computer; a device never builds it (4B sends it).
* **The lease**: the page takes its unit's lease (`ParsehLease.hold({path}, …)`, as the player's editor does today at
  3073) **when the edit mode is turned on**, not per sheet, and lets go on *Done* and on `pagehide`; a resume renews it
  (3D's kit item 7, in the device's words). A sync waiting on the video or the book while the mode is on waits; one
  that touched it while the app was away is said on reopening: "This video was changed on <partner>: your changes are
  kept", *Look at theirs*.

### The keyboard, back, the background, the draft

* **The keyboard.** A field of the sheet with the focus is kept above the keyboard by the kit
  (`sheetFieldInView`); on a phone upright the sheet then rises over the video; on a phone sideways the field alone
  shows. Measured below. Enter in a one-line field (transliteration, a chapter's name) saves; in the vocabulary, the
  meaning and the note it is a new line. Ctrl+↵ saves, Escape is back.
* **Back, in order**: an open small sheet or dialog (*More*, a chapter's name, delete) → the big LLM sheet (its draft
  kept) → the stretch bar (the stretch dropped) → the chunk's sheet (its draft kept, 3D's decision 6) → the
  ✎ mark → **the edit mode** (as *Done*) → the page. Measured: from the phrase's sheet, back closed it (the mode on),
  a second back left the mode.
* **The background.** Mid-typing: the sheet's fields are a draft on the server (`chunk:<page address>`, which chunk,
  every field, the colour), saved 600 ms after a key and at once on hidden; a resume finds them; a reload or a kill
  reopens the page **in the edit mode with the sheet open** and the fields as typed ("Your changes not yet saved are
  back"), proved by a reload in every form. *Save* and × drop it. The LLM sheet keeps its part and the pasted answer
  (3D's `llm:` draft). The video is paused, so nothing runs on while away.
* **One draft per page**: a second chunk opened while one is unsaved asks *Save* / *Throw them away* first.

### What the kit must add

Found while building the prototype (`proto-3e/` does each by hand):

1. **A sheet's head is a `<header>`, and the player's and the reader's mobile rules for `header > …`
   (`lib/mobile.css` 302 and the player's twin) fold it to 13 px and hide its title and ×**; with the reader's
   `header` positioned, the head also lay over the first row of the sheet's body and took its taps. The kit's head
   should be a `<div role=group>` (or the page rules scoped to the page's own header). The prototype undoes it inline.
2. **`Devkit.blockTap` with `exclusive: true`**: while it is on, the page's own handlers for that tap (pointerdown,
   pointerup, touchend, click, contextmenu) do not run; today the player's hold menu and the reader's play-from-here
   fire under the mark (`video-02-*` before the fix).
3. **The ✎ must act without a synthesized click**: the reader cancels a touchend of its own, and the browser then
   makes no click from the tap on the ✎ (seen in the launcher on the reader, not on the player). The ✎ acts on its
   pointerup when no click follows within 80 ms.
4. **A sheet placed under an element** (`Devkit.sheet({below: el})`): its top at the element's foot while the
   keyboard is down, the scrim only over what it covers; the kit's own rules when the keyboard is up.
5. **A contextual bar** (`Devkit.band({done, title, actions})`) that takes the top bar's place for a mode, in the
   back order, as tall as the bar it covers; 3E's edit mode and the select mode share the idea.
6. **A pick-on-the-page bar** (`Devkit.pickBar`): a sheet folds to a bar at the foot while the person taps on the
   page, and comes back (the LLM stretch; 3C's range in select mode would use it too).
7. **On `short` with the keyboard up, a sheet's head and foot fold away** (the field alone, 3.2): the phone sideways
   sheet keeps its 56 px head and foot today, a third of the 156 px left (`*-keyboard-phone-sideways`).

### What the prototype showed

145 screenshots of the device by touch in the five forms (0 runs failed, 47 measures all as promised) and 12 of
today's editing on a computer,
`design-3e/index.html`:

* **The video stayed in sight and paused.** Playing when *✎* was tapped, it was paused in every form (`paused-on-edit`);
  the sheet sat under the video on a phone upright, a tablet upright and the split, beside it sideways
  (`video-03-*`).
* **No tap target under 48 px and no sideways scroll on any prototype screen.** Every screen flagged is flagged for
  today's controls of the reading pages (the caption times 37 × 22, the reader's paragraph numbers 30 × 18, the dock's
  speed chip 41 × 36, the contents' controls 22–41 px; and `today-*`, the seams' + at 23 × 16).
* **The field above the keyboard**, the meaning and the note of a phrase and the meaning of a chunk, kept in every
  form by the kit alone: field bottom / visible height 417 / 490 (phone upright), 148 / 156 (phone sideways),
  716 / 858 (tablet upright), 367 / 440 (tablet sideways), 446 / 558 (split). On a phone sideways the sheet's head
  and foot still take a third of the 156 px (kit item 7).
* **Back**: from the phrase's sheet, the first back closed it with the mode still on, the second left the mode, in
  every form.
* **The draft**: a meaning typed, the page reloaded: the page came back in the edit mode with the sheet open and
  "excuse me (polite)" in the field, in every form.
* **The server's doors answer on the device** under the limits: the division's preview (the ✂ places) and a stretch's
  prompt ("Parseh prompt · video-region · fa → en", 3 captions, 7 chunks, "nothing here needs glossing" since the
  fixture is glossed), for the video and the book.
* **A real save into the book**: a chunk's meaning saved and saved back through `__edit/chunk`, the reader rebuilt
  in-process each time: **118–123 ms** for both (three runs), `reader.ok` true.
* **Three faults of the pages under a kit sheet** (kit items 1–3): the sheet's head folded by the pages' `header`
  rules; the player's hold menu opening under the mark; the reader's ✎ getting no click.
* **On a tablet sideways the edit band runs under the side panel** (no scrim there), so *✱* and *⋯* are hidden while
  the panel is open (`video-03-*-tablet-sideways`): the band must end at the panel's edge (kit item 5).
* **The book's vocabulary is LaTeX** in the field (`\dw{…}{…}`, `\nobreak`), as on a computer (`book-04-*`).
* Today on a computer at a phone's width (`today-12-*`) the player's header wraps into three rows of buttons over the video,
  part one's finding for this page.

### Still open

* **The chunk's name** in the sheet's head: the reader numbers chunks from 0 across the book (`data-c`); a person
  reads "1.1 · chunk 4" (the paragraph and the place in it), which the page can derive (`paraOfChunk`).
* **The vocabulary is LaTeX in a book** (`\dw{…}{…}`, `\nobreak`): the field shows it raw (`book-04-*`), as on a
  computer, with *reads as* under it. A friendlier editor of entries (a row per entry) is a later piece; the four
  insert buttons are what a device gets now.
* **Japanese and Chinese word lines** on a phone: the strip's buttons are drawn by `Parseh.wordstrip`; their size on
  touch is not yet measured (no such fixture in the shots).
* **Today's small targets on these pages, outside editing**: the caption times (`.lab`, 37 × 22), the reader's
  paragraph numbers (30 × 18), the dock's speed chip (41 × 36), the contents' ×, *fold all*, *open all* and fold
  arrows (22–41 px). Part one's decision 7 wants them 48 px; they belong to the reading pages' own pass.
* **Several notes on one phrase's line** and long notes in the walk bar: the bar shows the count, not the note; the
  note is read in the sheet.
* **The build lane's tests**: a reader rebuilt by a save in a tree outside the checkout (every harness's) loses its
  relative climb to `lib/` and loads with no `parseh.js`, no kit and no mobile layer ("Parseh is not defined"):
  `tests/mobile_harness.py`'s `built_reader` relinks it at build time only. An installed Parseh keeps its books under
  its own folder, so the climb holds; the suite must relink after each save (or the harness serve `lib/` at the
  climb). Seen here: the prototype's book flows broke in every form after the real save until it ran last.
* **A book's sections** stay a computer's (the brief); a section heading drawn in the text is not tappable in the edit
  mode.

### Questions for the owner

1. **How editing is entered.** A tap on a phrase or a chunk is a learner's today (the gloss, play from here, the
   hold menu). (a) **An explicit *✎ Edit* switch** in the top bar: the page enters an edit mode (a band with *✓ Done*
   in place of the bar), where a tap marks a phrase and its ✎ opens the sheet; out of it the page is a reader exactly
   as today. (b) **No mode**: a *✎ Edit* button inside every gloss sheet and the dictionary's sheet (as the computer's
   cloud has *✎ edit*); the tap stays the learner's and editing is one button further. (c) **Both**: the switch, and
   *✎ Edit* in the gloss sheet as a shortcut. (d) A **long press** on a phrase opens its sheet. **I recommend (a):** a
   learner never meets editing by a stray tap; cutting, joining and picking a stretch need taps on the text to mean
   something else, which a mode makes plain; the pause, the lease and the seams' + all hang on one switch. (b) leaves
   chunks with no gloss sheet (a glossed pass-2 row, a plain chunk) without a way in; (d) hides it behind a hold (3.1).
2. **The video while a phrase is edited.** (a) **It pauses when the edit mode is turned on and stays paused**; the
   sheet's ▶ plays this caption once and stops at its end; *Done* leaves it paused. (b) **As on a computer**: it pauses
   while a sheet is open and plays on when the sheet closes, if it was playing (`editWasPlaying`, `player.js` 1919; the reader's `chWasPlaying`, 8007).
   (c) It keeps playing; the transcript stops following while a sheet is open. **I recommend (a):** one edit after
   another is how glossing goes, and (b) would run the video on between every two phrases; ▶ in the sheet is the
   listening a correction needs. The book's narration follows the same rule.
3. **A phone sideways.** (a) **Editing is offered**: the sheet is the kit's side sheet over the transcript, the video
   at the left, paused; with the keyboard up the field alone (part one's decision 3). (b) **Ask to turn the phone**:
   the ✎ says "Turn the phone upright to edit" and nothing opens. (c) Offered, but the video hidden while the sheet is
   open (the sheet the whole width). **I recommend (a):** part one decided "never turn your phone" for every other
   surface; the side sheet has 420 px of the 844 and shows every field (`video-03-*-phone-sideways`), and the
   keyboard's 156 px is the editor's case too (3D).
4. **The words themselves in the sheet.** (a) **Shown, never edited**: the phrase's or chunk's words at the top of the
   sheet, read only; the *need not reproduce* box gone. (b) **Editable within the check**: an edit is kept only when
   the caption (or the paragraph) still reproduces the transcript (or the source), as on a computer; the box gone, so
   nothing departs from it. (c) **As on a computer**: editable, with the box. **I recommend (a):** you said the
   transcript's editing is not for the device, and the brief lists the gloss, the vocabulary, the transliteration and
   the note; a typo in the words is a computer's job, where the transcript editor and the fidelity report are.
5. **A tablet upright (800 × 1280) and the split: where the video's sheet goes.** (a) **Under the video, the whole
   width, over the transcript**, as on a phone upright. (b) The kit's **side sheet** (400–480 px) at the right, over
   half the video and the transcript. (c) The video **beside** the sheet: the player's side-by-side layout while
   editing (video left, the sheet right, the transcript hidden). **I recommend (a):** the video stays whole and in
   view, the sheet gets the width its fields want, and it is the phone's layout, one less to learn; (c) moves the
   video under the person's eyes as the mode turns on.
6. **The seams' + (a note between two captions or paragraphs).** 3D left it shown in the app mode at its size today,
   23 × 16 px, six to a screen. (a) **Only in the edit mode, at 48 px**; a note already written still shows its mark
   and opens in the viewer as today. (b) **Always** in the app mode, made 48 px. (c) Always, as built. **I recommend
   (a):** writing a note is editing; a reader's page keeps its text close, and a 48 px + between every two lines would
   double the transcript's length on a phone.
7. **✱ notes (the phrases a model or a hand left a note under).** It writes nothing. (a) **In the edit band only**
   (*✱ 2*, then ‹ *1 of 2* › walking them). (b) **In the ⚙ page sheet for everyone**, and in the band. (c) In the ⚙ page
   sheet only. **I recommend (a):** it is how a person finds what to correct, and each note it lands on is one tap from
   its sheet; a learner reads a note in the gloss already.
8. **Deleting a video on the device.** (a) **In the video's edit ⋯** (*Delete this video…*), asked in a dialog, to the
   bin with *Put back* for 30 days in Settings (3C's decision 8 for decks). (b) As (a), and also **from the shelf**: a
   hold on a card enters the select mode with *Delete* (the shelves' own pass, 3A's). (c) From the shelf only. **I
   recommend (a):** the brief puts deleting in the video's editing; the shelf's select mode is 3A's to design, and can
   add it later without changing this.
9. **A book after a cut, a join, a stretch filled, its details or a chapter's name.** The page drew those at build
   time. (a) **The page reloads itself at once**, at the same chunk, back in the edit mode, saying what was done for a
   moment. (b) **As on a computer**: the sheet says "reload the reader" and waits for a tap. **I recommend (a):** the
   rebuild is in-process and quick (about 120 ms for two chunk saves with their rebuilds on the device), and a button whose
   only job is to make the page right is a step a person should not have to take; a chunk's own save needs no reload
   at all (it repaints).

### Decided with the owner (2026-11-26)

All nine were put to the owner with the recommendation above. He took seven; on questions 4 and 8 he chose another
answer. They are rules now.

1. **Editing is entered by a *✎ Edit* switch** in the top bar: an edit mode with a band and *✓ Done*; in it a tap
   marks a phrase or a chunk and its ✎ opens the sheet; out of it the page is a reader exactly as today.
2. **The video (and a book's narration) pauses when the edit mode turns on and stays paused**; the sheet's ▶ plays
   that caption once; *Done* leaves it paused.
3. **A phone sideways offers editing**: the kit's side sheet over the transcript, the video paused at the left; with
   the keyboard up, the field alone.
4. **The words themselves are editable as on a computer** (the owner's choice, wider than the brief's "does not touch
   the transcript"): the phrase's or chunk's words are a field in the sheet, with the computer's *need not reproduce*
   box and the same checks against the transcript (or the book's source) that the computer makes.
5. **A tablet upright and the split**: the video's sheet sits under the video, the whole width, over the transcript.
6. **The seams' +** shows only in the edit mode, at 48 px; a note already written keeps its mark and opens as today.
7. **✱ notes** live in the edit band only (*✱ 2*, then ‹ *1 of 2* ›).
8. **Deleting a video** (the owner's choice: both places): *Delete this video…* in the edit mode's ⋯, AND from the
   videos' shelf, where a hold on a card enters the select mode with *Delete*. Either asks in a dialog and sends the
   video to the bin, with *Put back* for 30 days in Settings (as decks, 3C's decision 8).
9. **A book after a cut, a join, a stretch filled, its details or a chapter's name reloads itself** at once, at the
   same chunk, back in the edit mode, saying for a moment what was done; a chunk's own save repaints without a reload.

### As built (a0.7.1, 3E)

* **Files.** The surface is one file pair, `lib/appmedia.js` and `lib/appmedia.css`, which `lib/parseh.js` loads **in
  the app mode only** on three addresses: a video's player (`/youtube/v/<id>/`), a book's reader
  (`/books/…/reader/`) and a channel's videos (`/m/videos/<channel>/`); `serve.py` serves them (its static list). With
  the app mode off nothing is asked for, and every rule of the CSS hangs off `html[data-app]` and the script's own
  `am-` classes. Rather than spreading the edit mode through `lib/mobileplayer.js` and `lib/mobilereader.js` (whose
  refusals of the computer's gestures stay as they were), the one layer serves both pages: it reads the reader's own
  globals (`srcOf`, `chTake`, `repaintChunks`, `paraOfChunk`, `FREESET`, `META`, `MINE`, `needChapters`) and, on the
  player, a handle `youtube/lib/player.js` now gives, `ParsehPlayer.edit` (`segs`, `lang`, `took` = a chunk replaced
  in place and repainted as `post()` does, `chunks` = a caption's list after a cut or a join and the transcript drawn
  again, `captions` = whole captions after a stretch filled, `close`); nothing calls it with the mode off.
* **The kit** (the seven items, all in `lib/devkit.js`/`.css`, API above): the sheet's head a `<div role=group>`
  (item 1); `blockTap({exclusive, when})`, the tap taken on its **pointerup** (item 2: the reader cancels its
  touchend, so a click never came; a click of the marking tap itself landing on the ✎ that came up under the finger is
  ignored); the ✎ acting on its pointerup (item 3); `sheet({below})` (item 4); `Devkit.band` (item 5, its right edge
  at a side sheet's on wide); `Devkit.pickBar` (item 6); item 7 was the kit's rule already (`short` + keyboard up
  hides the head and the foot) and only the prototype's inline `!important` had beaten it: now measured.
  `tests/devkit_samples.html` has a section of its own (`#s-3e`), with a page rule for `header > *` to fold a head by.
* **The edit mode** (decision 1): ✎ before ⚙ in the top bar, then the band (✓ Done, "Editing · tap a phrase", on the
  player ✱ n, ⋯); every phrase or chunk dashed; the page's own taps on the text are held (a caption's time, a
  paragraph's number too, and a tap there clears the mark). It pauses the video or the narration and leaves it paused
  (decision 2); the sheet's ▶ plays the caption once and stops at the next one's start. The lease
  (`ParsehLease.hold({path}, 'edit')`) is taken with the mode and let go on Done, on `pagehide`, before a reload and
  before a delete.
* **The chunk's sheet**: the words as a field with the computer's box (*This phrase need not reproduce the
  transcript* → the chunk's `free`; *This paragraph need not reproduce its source* → `__reading/free`, sent first, as
  the computer does), so a changed word is refused in the checker's words until the box is ticked (decision 4); the
  colour as five 48 px buttons; reading (where the language has one), transliteration, vocabulary with the four
  inserts (`ParsehVocButtons.insert`) and *reads as* (`ParsehVocline.render`), meaning, note (videos); a plain book
  chunk (`\chp`) gets its words and colour only. Only what changed is sent. On the player it repaints in place, on
  the reader `chTake` + `repaintChunks` (no reload, the place and the mode kept). Its place in the five forms is the
  design's (under the video on a phone and a tablet upright and the split, the side sheet sideways, the panel beside
  the video on a tablet sideways, no scrim).
* **More**: ✂ *Cut in two…* (the preview's pieces with a 48 px ✂ between, the first chosen, the two halves' fields
  with the vocabulary split by the preview's sides), *Join it to the next…*, *Join the previous to it…*, *Gloss from
  here with an LLM…*, *Delete the gloss* (the four gloss fields emptied through the save's door, *Undo* for six seconds
  in a pick bar). The band's ⋯: *Information and level…* / *The book's details…*, *Gloss a stretch with an LLM…*, a
  book's *Name the chapters…* (opens the contents, where each chapter has a 48 px ✎ in the mode only; a kit dialog;
  sections stay hidden), a video's *Delete this video…*.
* **A stretch**: the chunk's sheet folds away, a pick bar says "From caption 2 · tap the last one" (a book's unit is a
  sentence, `.sub`, as the computer's region sheet); *Next* opens the full sheet: the two switches as 48 px toggles,
  *Copy the prompt*, *Share to an app…* (`ParsehBridge.share`, else copied), the server's summary, *Its answer* with
  *Paste*, *Fill from the answer*; a replace the server wants confirmed is asked in a kit dialog; the report (written,
  dropped with the server's reason, not answered) in the sheet. The answer is a draft (`llm:chunk:<page address>`).
* **Decision 9**: a book after a cut, a join, a stretch filled, its details or a chapter's name reloads itself, the
  computer's `MINE('at')` mark set for the chunk and a mark of its own (`am-edit:<page>` in `sessionStorage`) that
  brings the page back in the edit mode with "Cut in two" / "Joined" / "Filled from the answer" / "Saved" said. A
  video's information reloads it too (as on a computer), back in the edit mode; a cut, a join or a stretch on the
  player draws the captions again without a reload.
* **Decision 6, 7**: the seams' + is hidden in the app mode outside the edit mode (`lib/mobile.css`, so no flash
  before the layer loads) and 48 px in it; ✱ n in the band only, lighting the phrases with a note and walking them
  (‹ 1 of 2 ›), each marked with its ✎.
* **Decision 8**: *Delete this video…* in the band's ⋯ (a kit dialog; then the videos' shelf), and on a channel's page
  a hold on a card enters the kit's select mode with *Delete* (the cards carry `data-video` in the app mode only,
  `lib/mobile.py`). Both use the computer's `/youtube/api/delete` → `videos/.trash/`; `ytpages.trash_video` now
  writes where the video stood (`.trashed-from`). New doors, app mode only (404 off): `GET /youtube/api/trash` and
  `POST /youtube/api/trash/<name>/restore` (`ytpages.list_trash`, `restore_trash`; a video whose id is on the shelf
  again is refused in words). Settings → *What this device holds* has *Recently deleted videos* with *Put back*
  beside 3C's decks (`lib/appsettings.js`, `drawVideoBin`).
* **The draft** (`chunk:<page address>`: which chunk, every field, the colour, the box) through one `Devkit.draft` per
  page, saved 600 ms after a change and at once on hidden; a reload, a kill or a server restart brings the page back
  in the edit mode with the sheet open ("Your changes not yet saved are back"). × throws it away; back keeps it;
  another chunk opened while one is unsaved asks *Throw them away* / *Go back to them* first.
* **Tests.** `tests/smart/page/app-edit.mjs`, `tests/smart/page/app-edit-saved.mjs` and `tests/smart/journey/videos-edit.mjs` (the five forms by touch, limits on; every part listed in its head; 3 broken
  versions caught: the page's tap under the mark, the sheet not under the video, the draft not saved),
  `tests/smart/page/kit.mjs` (`python3 tests/smart/run.py kit`: the seven items in the five forms, three broken kits caught),
  `tests/smart/fn/videos-shelf.py`; `tests/smart/page/studio-app-editor.mjs`'s note now enters the edit mode before the seam's + (decision 6).
  The built screens: `.claude/a071-build/built-3e/index.html` (`E3_SHOTS=<dir>`). The suite relinks the reader as it is
  served (a context route), since a save rebuilds it in a tree outside the checkout.
* **Moved against the design.**
  * The words are a field (the owner's decision 4), not "shown, not edited"; the sheet's note says what is checked.
  * The edit layer is a file of its own, not code in `mobileplayer.js` / `mobilereader.js`.
  * Back from the LLM sheet returns to the chunk's sheet with the stretch dropped, not to the stretch bar.
  * The book's stretch is picked by sentence (the computer's unit), not by chunk.
  * *Delete the gloss*'s undo is a pick bar with *Undo* for six seconds.
* **Fix D (a0.7.1), the open items closed.**
  * *Look it up…* in More: a sheet over the chunk's with what the computer's sources column shows from the same doors
    (`/youtube/api/lookup`, the reader's `__lookup`): the dictionary's entries and the sentences somebody translated,
    each with the computer's buttons (*romanisation →*, *→ vocabulary*, *meaning →*, *its meaning →*) that put into the
    chunk's sheet; nothing is written before its *Save*. The design was silent on the machine's reading and the
    external chatbot: they are left out (the stretch's LLM sheet is the device's chatbot path).
  * The word line of a language divided into words (Japanese, Chinese): the computer's strip (`Parseh.wordstrip`) under
    the reading, made again when the words or the reading change, its targets 48 px; saved with the chunk as the
    computer sends it (with any changed text of a chunk that has a line). *Propose* where the server says it can.
  * The *kanbun order* switch: a 48 px toggle in both information sheets, only where chunks have words (`reorders`).
  * An LLM sheet whose prompt was copied or shared, or whose answer was pasted, comes back after a kill or a reload:
    the page opens in the edit mode with the sheet on the same stretch and the answer as it was (`llm:chunk:` draft,
    now also saying the prompt went out).
  * The ✎ within reach: on a phone the top bar scrolls away while the video plays; while the bar's ✎ is out of sight a
    56 px ✎ floats at the foot, at the right (`#am-edit-float`), gone in the edit mode and when the bar is back.
  * "This video (book) was changed on <partner>": `lib/syncpage.js` draws it by itself (below, under the editor's
    and the deck's notice); `appmedia.js` hears `parseh:unit-reload` first (its sheet's draft sent, the lease let go,
    the edit mode to come back to).
* **The "changed on <partner>" notice (3C, 3D, 3E; fix D).** In the app mode only, `lib/syncpage.js` on every page whose
  unit the server knows. The `unit` answer carries the unit's version (`lib/unitchanges.py`: the newest change in the
  change log, and the newest *adopt*, with the partner's name; a deck counts its exercises); the page notes the
  version it drew and asks again every 20 s and on a resume (`{"only": "version"}`). Beside the page's drafts it keeps
  `sync-seen:<unit>` (the version they were typed on; never synced), so a page opened again after a kill says it too.
  The bar, at the top, 48 px: "This document was changed on <partner>. Your changes not yet saved are kept." with
  *Reload* (the drafts come back with it), *Look at theirs* (the drafts put aside under `sync-aside:<unit>`, the page on
  the partner's version, then *Bring mine back* / *Throw mine away*) and ×; with no draft, "Reload to see it". The
  page's drafts are the store's keys naming its address or its unit. Tests: `tests/app_changed_notice.mjs` (the editor,
  the deck), `tests/smart/page/app-edit-saved.mjs` (the video, the book).
* **Open.** The computer's sources column's machine reading and external chatbot are not in *Look it up*.

---

## What a device holds (4A)

Lane 4A design, a0.7.1. The mechanics are agreed in `docs/sync.md`, "What a device holds (a0.7.1, design)", with its
"Decided with the owner (2026-11-25)" (decisions 1–7, streaming included); this section designs **only what a person
sees and touches**. Seen through the launcher: `.claude/a071-build/design-4a/index.html` (the prototype is
`.claude/a071-build/proto-4a/`, laid over the real pages; nothing in Parseh changed). The device was really paired with
1B's partner; **what the partner holds, the recordings' list and the stream are faked** in the prototype, because
`syncheavy` is not built and a sync from the seeded device moved nothing to write `elsewhere()` rows from (taken [],
held [], `elsewhere` []).

### What it is today

| piece | where | in the app mode | 4A |
|---|---|---|---|
| *Keep on this phone* / *Change what is kept* / *Remove from this phone* | `lib/keep.js`, drawn in the reader's and the player's header or the gear's last group, a deck's and a document's page | **absent**: keep.js stands down in `data-app` (no worker, no keep sheet, "nothing kept") | **kept** for the phone's browser (still a reader, the owner's decision); **its sheet's design moves** into the app's recordings sheet below: two-line rows (chapter · section, then the paragraphs dim), rows four fifths wide with the clear strip that scrolls, 48 px+, *Select all* and *Clear all* as two buttons, the finger drawn down the boxes (`dragging`), what is broken said in its own row, the notes as one row |
| the reader gear's row *Away from the computer* | `lib/gear-reader.js` 773, borrows `.kp-btn` | an empty slot (the button is never drawn) | **replaced** by the group *On this device* |
| `lib/offline.py` (`small` / `media` / `notes`, `where`, sizes) | the doors `<thing>/__offline` | still served, read by nobody in the app mode | **kept**: its split *is* the heavy predicate (`syncheavy.heavy`), and its `where` gives each recording's chapter and section (`syncheavy.listing`) |
| `lib/sw.js` (the worker's caches) | browser mode | absent (2B) | unchanged |
| a deck's *Keep on this phone* / *Take it out* | deck page | removed (2B) | **gone**: a deck has no heavy files (decision 1); *Remove from this device* takes its place in the deck's ⋯ |
| the document's *Keep on this phone* | document page | removed (2B) | *Remove from this device* in its ⚙; a recording not here is drawn in place of its player (below) |
| *What this computer holds* (leave out a language or a thing, *on <partner>* list) | `lib/devicespage.py` (browser) | absent (3A: Devices is the app's own section) | **moved** into Settings → *What this device holds*: the languages left out as chips |
| Settings → *What this device holds* | `lib/appsettings.js` `drawHolds` (3A) | the room per kind with a meter; the card *What comes from your computers* says "chosen here once fetching is in place"; then 3C's *Recently deleted decks* and 3E's *Recently deleted videos* with *Put back* | **kept and filled**: the meter stays, each kind opens its things; the placeholder card becomes the three choices; the two bins **stay here under one heading** *Recently deleted, for 30 days* (now that this is 4A's page, they are where they belong, not a lodger) |
| the shelves | `/m/books/`, `/m/videos/`, a channel's page, `/studio/`, `/exercises/` (3A's groups as blocks) | only what is here | the "on <partner>" cards (3A's decision 2) |
| 3B's *Fetch it from <partner>* for a linked bundle's recording | the book add flow | not built | the same fetch as a recording's here |

### The shelves: "on <partner>" cards

3A agreed the place (in their language's group, after what is here, dashed, *Fetch*) and the counts. 4A draws it:

* **The card**: the title and the latin line dimmed; one line *⇣ on Desk computer · 6 MB, 24 recordings 212 MB*
  (question 1); then, low at the right, **Fetch** (48 px, the accent) and, for a video, **▶ Watch** before it. A tap
  anywhere else on the card opens Fetch's sheet. TalkBack reads *Shahnameh for beginners, on Desk computer*.
* **Fetch's sheet** (the kit's sheet: bottom on a phone upright, side elsewhere): the title, what comes with its size,
  what stays on the partner with its size (*the 24 recordings, each fetched later from the ⚙*; *the film, stays on
  Desk computer unless you take it*), the room free; then **Fetch · 6 MB** (primary) and **With everything · 218 MB**.
  A fetch that will not fit is refused before it starts (3A's decision 6), saying how much is missing.
* **While it comes**: the card's buttons give way to a line and a bar, *Fetching · 2 of 6 MB*, and **Stop**
  (`Devkit.progress`, kept by the server: found again after the background or a kill). When the light parts are in,
  the card becomes an ordinary card **in place** (the scroll kept on it). *With everything* opens as soon as the light
  parts are in; its card then says *recordings 4 of 24* until the rest is in.
* **Stopped**: *Stopped at 41 %: Desk computer could not be reached. It goes on from there by itself when Desk
  computer is back* and **Try now**. Other failures in words, from `syncheavy`/`fetch`: *Desk computer no longer has
  this book: sync, then look again*; *Not enough room: 120 MB more are needed*.
* **The partner away**: the cards stay; Fetch and Watch are greyed and the card says *Desk computer cannot be reached*
  (3A). The verdict is the frame's (`appframe.offline()`), never one slow answer.
* **Several partners**: the line names the one that agreed last (*on Desk computer*; *on Desk computer and Laptop*
  when both hold it); Fetch asks them in `syncheavy`'s order with no choice to make.
* **Where else**: a channel with no video here is a dashed channel card; on a channel's page each video not here is a
  dashed video card with **▶ Watch** and **Fetch**; the studio's library and the decks use the same card in their lists
  (no Watch: nothing there streams).

| form | the card |
|---|---|
| phone upright | one column; the buttons at the card's right foot, in the thumb's reach |
| phone sideways | two columns (3A); the same card |
| split (600) and tablet upright | two columns; the sheet is a side sheet |
| tablet sideways | three columns; side sheet without scrim, the shelf usable beside it |

### Watch from <partner>: the streamed player

Decision 7: the light parts come first, then the film plays through the device's own server; nothing of it is kept.

* **From the card**: *▶ Watch* turns the card into *Getting the transcript and the glosses · 180 kB · then it plays from
  Desk computer* with a bar; then the player opens, already playing (a tap asked for it).
* **The player of a video held without its film** shows, where the film would be, a cover: *The film is on Desk
  computer · 84 MB*, **▶ Watch from Desk computer** (primary) and **Fetch the film · 84 MB**, and under them *The lines,
  the glosses and the notes are here.* The transcript below works as ever (reading, glosses, notes, the edit mode).
* **Playing streamed**: a small chip at the film's top left, *⇄ from Desk computer · nothing kept here*, which fades
  after 4 s and comes back with the controls. Seeking is the film's own (the ranges are passed through). On mobile data
  the chip adds *on mobile data, about 300 MB an hour* the first time in a film (question 3; needs the bridge's
  network kind, kit gap 4).
* **The partner gone mid-film**: playback stalls; after the frame's verdict (silence, not one slow range) the film is
  covered: ***Desk computer* cannot be reached · Stopped at 0:12. It tries again by itself; the lines stay here.**
  **Try now** and **Fetch the film when it is back** (queued: it starts at the next reach). The lines and the glosses
  stay usable under the cover; the time stays where it was.
* **It comes back** (the frame sees it, or `onResume`): the cover says ***Desk computer* is back** with **▶ Go on from
  0:12**, and does not play by itself (question 2).
* **Background**: the WebView pauses the film as it pauses any; on the way back it is paused at its time, the stream
  opened again on ▶. A kill: the player reopens on the cover with the time remembered (the player's own place).
* **A video linked to YouTube**: unchanged, plays from YouTube; no cover, no Watch.

| form | the cover and the chip |
|---|---|
| phone upright | over the film's box at the top; the buttons wrap to two lines under 360 px |
| phone sideways | the film's box is the left half; the cover in it, the lines at the right |
| tablet, split | as phone upright, larger |
| tablet sideways | over the film beside the transcript |

### The gear: *On this device*

In the reader's and the player's ⚙ (and the document's), a group **On this device** before *The guide to this page*,
where *Away from the computer* stood. Shown only with a partner paired, or for a thing with heavy files absent.

* **A book**: *Recordings · 3 of 12 here · 11 MB* with the line *fetching 1, 2 waiting · 37 MB more on Desk computer*,
  and **Choose…**, which opens the recordings sheet. A book made here: *made on this device: its recordings stay*, no
  button (sync.md: freeing is refused).
* **A video**: *The film · on Desk computer · 84 MB* with **▶ Watch from Desk computer** and **Fetch · 84 MB**; with
  the film here: *The film · here · 84 MB* and **Free 84 MB** (not for one made here). Its notes' recordings, if any, as
  one more row *The notes' recordings · 5 · 2 MB* with Fetch / Free.
* **A document**: *Recordings · 2 of 3 here*, the same sheet; and in the text, a recording not here is drawn in place
  of its player as one 48 px button *⇣ Fetch this recording · 0.4 MB*, which becomes the player when in.
* **Remove from this device…** on every thing's ⚙ (book, video, document) and in a deck's ⋯, with the line *it
  stays on Desk computer; Fetch brings it back*.

### The recordings sheet (the keep sheet, in the app)

The design the owner gave keep.js in 2026-09, kept: what is ticked **is on this device** (checked by `syncheavy`, not
believed); a tick fetches, an untick frees.

* **Head**: *Recordings on this device*. First row a switch: *Keep all of this book's recordings here, new ones too*
  (`holding.json` `light.units`, sync.md); on, every row is ticked and new recordings come with syncs.
* **The lead**: *Ticked is on this device. Tick to fetch from Desk computer, untick to give the room back. A finger
  drawn down the boxes takes every one it crosses; the strip at the right scrolls.* Then **Select all** and **Clear
  all**, two 48 px buttons.
* **The rows**: **four fifths of the sheet's width**, at least 56 px (two lines), the box 24 px inside a row that is
  the target; the chapter and section on top (*2 · Kingston · Montmorency*), the paragraphs dim under them, the size at
  the right. A row being fetched has a thin bar and *fetching 61 %*; others *waiting*; a stopped one is edged in amber
  with *stopped: Desk computer cannot be reached*. The notes' recordings are one row at the foot.
* **The strip**: the last fifth, right of the rows, scrolls the sheet (nothing there takes the drag); in a right-to-left
  book the sheet stays in the interface's direction, so the strip stays at the right.
* **The foot**: one button that says what it will do: *Fetch 4 · 15 MB*, *Free 2 · 7 MB*, *Fetch 4 · 15 MB, free 2*,
  *Nothing to change* (greyed). Freeing asks nothing (the partner holds it); a fetch that will not fit is refused in the
  sheet. Closing the sheet keeps the queue running; the gear's row says *fetching 2 of 4*.
* **One at a time**: the queue is `syncheavy.fetching()`'s order; reordering is not offered (the order ticked).

| form | the sheet | list · row · strip (measured, px) |
|---|---|---|
| phone upright | bottom sheet, ≤ 86 % of the height | 358 · 286 · 72 |
| phone sideways | side sheet, full height, half the width | 390 · 312 · 78 |
| split 600 | side sheet 400–480 px | 368 · 294 · 74 |
| tablet upright | side sheet 400–480 px at the right, scrim | 368 · 294 · 74 |
| tablet sideways | side sheet 480 px, no scrim, the book readable beside it | 448 · 358 · 90 |

* **Opening it closes the ⚙** (the prototype left the page's own bottom tray under the side sheet on a tablet: two
  sheets at once); back from the recordings sheet returns to the ⚙.
* **The chapter as a heading, the section in the row**: at 286 px the line *1 · Getting ready · Harris has a list*
  is cut after 25 characters, losing the section, which is what tells two recordings apart. In the build the chapter
  is a small heading between its rows (the stroke passes over it), and the row says the section alone.

Question 4 asks whether a tablet keeps the kit's side sheet. The measures are in the gallery's *Measured*.

### The narration meets a recording not here

Playing on, the reader reaches a paragraph whose recording is on the partner. It stops at the end of the last one here
and a bar at the foot (`Devkit.pickBar`) says *The next recording, 3 · The maze, is on Desk computer · 4 MB* with
**Fetch and go on** (question 5). Tapping ▶ on such a paragraph says the same. With the partner away: *… is on Desk
computer, which cannot be reached*, no button.

### Remove from this device

A kit dialog (bottom on a phone upright, centred elsewhere), the words from `syncexchange.can_remove`:

* **Allowed**: *Remove "Three Men in a Boat" from this device?* — *It stays on Desk computer (as of its sync 4 min
  ago) and is shown there on the shelf; Fetch brings it back. Frees 48 MB here. Nobody is asked anything.*
  **Remove** / **Keep it**. Then the shelf, with the thing as a dashed card where it stood.
* **Partner away, last sync agreed**: the same, *Desk computer cannot be reached now, but had exactly this version at
  its sync yesterday at 21:40* (decision 4).
* **A change not yet there**: *Not yet on Desk computer* — *A change made here (a chunk's meaning, 2 min ago) has not
  reached Desk computer.* **Sync now, then remove** / **Not now**.
* **The only copy**: *This is the only copy* — *No paired computer has it, so removing it here would delete it.
  Deleting is asked on every computer, as every deletion is.* **Delete…** (the ordinary deletion) / **Keep it**.
* **A question waiting** / **open in the editor**: the dialog says so with **Open the question** / **Close the editor
  first**.
* **From the shelves** too (question 6): a hold enters the kit's select mode (as 3E's channel page), the bar has
  **Remove from this device**; one dialog for all, listing what cannot be removed and why.

### Settings → What this device holds

The section keeps 3A's head (Parseh's room and the free room, the meter by kind) and becomes:

1. **By kind**: *Books · 7 here · 2 on Desk computer · 1.2 GB*, *Videos*, *Documents*, *Exercise decks*, *Reading
   help*; each a 52 px row that opens its things **biggest first** (question 7), each with its state (*12 of 12
   recordings*, *without its recordings*, *made on this device: kept whole*) and **Free 388 MB** (its heavy files) and
   **Remove…** where allowed. Reading help opens nothing (its own section has Remove).
2. **What comes from your computers**: *What this device made stays whole, always.* Three switches, 56 px rows:
   *Books without their recordings*, *Videos without their film*, *Documents without their recordings* (on by default,
   decision 2); then *Languages left on Desk computer* as chips with × and **+ Leave a language there…** (a list).
   Turning a switch off asks nothing and fetches nothing at once: what is already here stays as it is; new things come
   whole.
3. **Fetching now**: the queue, each with its state and **Stop** / **Try now**; absent when empty.
4. **Recently deleted, for 30 days**: 3C's decks and 3E's videos, as built (`drawBin`, `drawVideoBin`), under one
   heading. Documents are not in it (the studio has no bin on a device yet: still open).

Phone: one column, the section on the whole screen. Tablet: the section beside the list (3A).

### Fetch: progress, failure, the background

* Every fetch is a server task (`syncheavy`, `syncexchange.fetch`), drawn with `Devkit.progress` keyed by the thing's
  id: after the background, a kill or a server restart it is found again. A cut fetch continues from its part.
* Failures are said where the fetch was asked (the card, the row, the gear) and in *Fetching now*; never a toast alone.
* **The background**: fetches go on while the app is in the background as far as the app keeps its server alive (the
  app's side, `docs/app.md`); on the way back `onResume` re-reads the cards and rows in place. Whether a fetch's end is
  a notification: question 8.
* **The network**: a fetch the person asks starts on any network, saying *on mobile data* in the sheet when it is
  (kit gap 4). A recording fetched again because it changed on the computer follows the background-sync choice
  (decision 6).

### The keyboard, back, the background

* **Keyboard**: no field, except *Leave a language there…*'s list filter, if any. Nothing here moves with it.
* **Back**: the sheet or the dialog closes first; then the gear; the player's cover is not a step. The select mode
  leaves on back.
* **Turning**: an open sheet stays open; the recordings sheet keeps its scroll on the same row.

### What the kit must add

1. **`Devkit.sweep(list, {row})`**: keep.js's `dragging`, lifted: rows with `touch-action:none`, a stroke sets every
   box it crosses to what the first became, the click after it swallowed, the strip left free.
2. **`Devkit.progress` in a card or a row**: a compact form (one line, a 6 px bar, Stop) inside another element.
3. **A dashed "elsewhere" card** in `appshelf.css`, for the four shelves alike.
4. **The network's kind from the bridge**: `ParsehApp.network()` → `wifi` | `metered` | `none` (docs/app.md), for
   *on mobile data* in the fetch sheet and the stream's chip.
5. **A cover over a media box** (`Devkit.cover(box, {title, text, actions})`): the film not here, the stream lost, it
   is back; above the native controls, out of the transcript's way.
6. **The gear's group from outside**: `ParsehGear.addGroup({id, label, rows})` for the reader's, the player's and the
   document's ⚙, so 4A does not reach into `.pg-group`s (the prototype had to).

### What the prototype showed

* Measured in the five forms (gallery, *Measured*): every row 56 px, the strip 72–90 px (≥ 48); a finger drawn
  (CDP touch events) down rows 7 to 10 changed exactly those four boxes in every form; the same stroke in the strip
  ticked nothing and scrolled the sheet by 118–260 px on a phone, the split and a tablet sideways. On a tablet upright
  the twelve rows fit the 1280 px sheet whole, so there was nothing to scroll: not a failure, but the strip is only
  ever needed where the list is taller than the sheet.
* No new target under 48 px and no sideways scroll on any prototype screen; the screens flagged are today's (the
  player's caption times 37 × 22, the reader's paragraph numbers 30 × 18, the player's 1× chip 41 × 36), seen under
  the sheets.
* The reader's ⚙ on a phone is a list of rows that open pages; *On this device* fits as one more group before the
  guide's link, without a page of its own.
* The phone's browser today (`browser-*`, app mode off): the harness's served reader drew no *Keep on this phone*
  (keep.js offers it only where it can keep), so the old keep sheet is described from `lib/keep.js` and
  `lib/parseh.css` (`.kp-row`, 80 %, the strip), not shot.
* Today's shots (`today-*`) show the app mode's gear with nothing where *Away from the computer* stood, and the
  holds section's placeholder.

### Still open

* `elsewhere()` gives ids and partners only: the card needs a title, a latin line and the two sizes, i.e. the
  partner's description (`describe()`'s `sizes`, sync.md) kept with the `elsewhere` row.
* A studio document's bin on the device (*Recently deleted documents*): not in 3D's or 3E's scope, nor here.
* How long the app keeps its server alive in the background for a big fetch (the app's repository).
* The index of part two still says "to be written" for this section: updated at the merge (4B edits the next line).

### Questions for the owner

1. **What an "on <partner>" card says of its size.** (a) Both, in one line: *6 MB, 24 recordings 212 MB*. (b) Only
   what Fetch brings (*6 MB*). (c) Only the whole (*218 MB*). *I recommend (a):* the light size is what a tap costs,
   the heavy one is why the book is not here; both fit one line on a phone.
2. **A streamed film whose partner comes back.** (a) The cover says *Desk computer is back* with *▶ Go on from 0:12*;
   nothing plays by itself. (b) It goes on playing by itself. (c) Nothing is said; the person presses ▶. *I recommend
   (a):* the person may have walked off or be reading the lines; a film starting by itself is a surprise.
3. **Streaming on mobile data.** (a) Allowed; the chip says *on mobile data, about 300 MB an hour* the first time in
   a film. (b) Follows the background-sync choice: refused on mobile data when that says Wi-Fi only. (c) Allowed,
   nothing said. *I recommend (a):* Watch is a tap the person made now; a warning is enough, and (b) would refuse
   what was just asked. Needs the bridge's network kind.
4. **The recordings sheet on a tablet.** (a) The kit's side sheet (400–480 px), rows four fifths of it, the strip at
   its right. (b) A wide dialog (about 720 px) in the middle, rows four fifths of that. (c) The side sheet, with rows
   in two columns. *I recommend (a):* the same sheet as every other on a tablet, the book visible beside it, and
   two columns would make the finger's stroke ambiguous.
5. **The narration reaches a recording not here.** (a) It stops after the last one here, and a bar offers *Fetch
   and go on*. (b) It skips to the next recording that is here. (c) It fetches by itself when the partner is
   reachable and goes on. *I recommend (a):* a skip loses the place silently, and (c) spends room and data unasked,
   against the owner's "nobody wants it by surprise" (2026-09-22).
6. **Remove from this device, from the shelves too.** (a) Also from a shelf: hold → select → *Remove from this
   device*, one dialog for all. (b) Only on a thing's own page and in Settings. *I recommend (a):* freeing room is
   usually several things at once, and 3E already put select-and-delete on the channel page.
7. **Settings' kinds: the things inside.** (a) Each kind opens its things biggest first, with *Free* and *Remove* on
   each. (b) Only the totals per kind; freeing is done on each thing's page. *I recommend (a):* a full phone is
   answered by "what is biggest", which no single page can show.
8. **A notification when a fetch ends.** (a) Only when the fetch ran while the app was in the background. (b) For
   every fetch. (c) Never. *I recommend (a):* in front, the card already says it; in the background, a 300 MB film
   is worth one line, as a job's end is.


### Decided with the owner (2026-11-26)

All eight were put to the owner with the recommendation above; he took every recommendation. They are rules now.

1. **An "on <partner>" card** says both sizes in one line: *6 MB, 24 recordings 212 MB*.
2. **A streamed film whose partner comes back**: the cover says *<partner> is back* with *▶ Go on from 0:12*; nothing
   plays by itself.
3. **Streaming on mobile data** is allowed; the chip says *on mobile data, about 300 MB an hour* the first time in a
   film (needs the bridge's network kind).
4. **The recordings sheet on a tablet** is the kit's side sheet (400–480 px), rows four fifths of it, the strip at its
   right.
5. **The narration reaching a recording not here** stops after the last one here, and a bar offers *Fetch and go on*.
6. **Remove from this device** is offered on the shelves too: hold → select → *Remove from this device*, one dialog
   for all; and on a thing's own page and in Settings.
7. **Settings' kinds** each open their things biggest first, with *Free* and *Remove* on each.
8. **A fetch's end** is notified only when the fetch ran while the app was in the background.

### As built (a0.7.1, 4A)

**The exchange** (docs/sync.md "What a device holds", built as written): `lib/syncheavy.py` (new: `heavy`, `light`,
`listing`, `fetch_file` and its one-at-a-time queue, `fetching`, `drop_file`, `forget`, `forget_films`, `stream`,
`reach`); `syncunits.absent_of` and `snapshot` counting the record `<unit>/.held-without.json`; `synclog.made_here`
and `synclog.drop` (a marker row with no hash and no install, so a later fetch is a new life); in
`lib/syncexchange.py` the `agreed` and `elsewhere_info` tables, `holding()["light"]` and `set_holding(light=…)`,
the light take (`_absent_for`, `_apply(…, absent)`, the journal's `"absent"`, `recover`), `describe()`'s
`"sizes"`, `sync.have`'s optional `"about"` per whole thing (title, latin line, light and heavy bytes, the count),
`elsewhere()` carrying it, `fetch(…, whole)`, `can_remove` / `remove_here`, `agreed`, `forget_partner`, and the
push withholding a unit whose file neither side has (`"withheld"`, said in words). `synckeep` keeps and puts back
the record; `store.delete_audio` and the film door forget their entries.

**The doors**: `lib/appholds.py` under `/m/holds/api/` (elsewhere, here, unit, kinds, fetching, task, reach; fetch,
fetch-files, free-files, free-all, fetch-notes, stop, can-remove, remove, keep-all, light, languages) and
`/m/holds/stream/<unit>/<inner>`, the range pass-through: each range asked of the device's own server is passed to
the partner as `sync.blob` pieces of 1 MB and written straight to the answer; a partner silent for 8 s ends the
answer (before any byte: 503 with `"away"`). `youtube/lib/ytpages.py` gives a video held without its film the
stream's address as its `media`, with `streamed`; `player.js` then opens it with `preload="none"`, so opening the page
fetches nothing.

**The page side**: `lib/appholds.js` + `.css`, loaded by `appbridge.js` on every page in the app mode; the shelves'
dashed card in `appshelf.css`; the kit's `Devkit.sweep`, `Devkit.mini`, `Devkit.cover` (a "4A:" block in
`devkit.js`/`.css`); `ParsehBridge.network()` (and the launcher's stand-in); `ParsehGear.addGroup` and
`window.ParsehGearGroups` in `pagesettings.js`, which `appbridge.js` fills with *On this device* before any gear
mounts. Settings' `drawHolds` hands its section to `AppHolds.settings` and keeps 3C's and 3E's bins after it, under
*Recently deleted, for 30 days*. 3B's fault is mended: `appshelf.js` draws no floating "+ Add" on an add page (the
channel pattern took `/m/videos/add/` for a channel).

**What moved against the design**

* The gear's group is registered by `appbridge.js` as a stub reading `#ah-gear` (so it is there before the gear
  mounts), drawn by `appholds.js` in a hidden holder the gear borrows; `addGroup` re-mounts a gear already up.
* The narration meets a missing recording at the **tap**: the reader's ▶ (or a paragraph's number) on an element
  in error never asks it to play (its seek waits for metadata), so a tap is looked at 350 ms later; `play()` of a
  missing recording is caught too. *Fetch and go on* fetches it, loads it and plays.
  Before any tap (a0.8.11) the reader's own line about a sound that did not load (`#warn`) says where it is, with the
  fetch there: *Its recording is on Study desk.* [*Fetch it · 3 MB*]; of a book of several, *The recording of chapter 1
  is on …*; the computer away, *…, which cannot be reached now.*; with no computer paired, *… is not on this device.*
* A whole thing's Fetch has no *Stop* (it is a pull of that owner; a cut pull goes on from its parts at the next
  try): *Try now* after a failure. The card's progress is the bytes arriving in `incoming/`.
* Fetched cards become ordinary by reloading the shelf at the same scroll, not by a swap in place.
* The *only copy* dialog offers *Keep it* and says to delete from the thing's own page (the ordinary deletions are
  per kind and have their own flows), rather than a *Delete…* that would run one of them.
* Select → *Remove from this device* is on `/m/books/` and `/m/videos/`; a channel's page keeps 3E's select and
  delete, the studio's library and the decks their own; a deck's ⋯ has no *Remove* yet (Settings has it).
* The whole-thing progress, the recordings' queue and the stream use the exchange's own `sync.blob`; nothing new
  is asked of a computer, so an a0.7.0 computer serves a device as it is (only its cards lack the sizes).

**Tests**: `tests/test_sync_holding.py` (22 of the design's 24 cases plus the stream, the door and the predicate;
18 and 19 are open below) and `tests/smart/page/sync-holds-*.mjs` with `tests/smart/journey/sync-film.mjs` (a device and its computer, by touch;
the gallery is `.claude/a071-build/built-4a/`).

**Still open**

* Test 18, a job's input taken by content (`syncjobs`, lane 4B's) and test 19, a shelf backup of a light device
  (`lib/shelf.py` / `bundle` manifests' `held_without`): not built here; the exchange side they need is in.
* `syncpeer`'s *forget a partner* should call `syncexchange.forget_partner` (the integrator's: `syncpeer` is 1D's).
* A deck's ⋯ *Remove from this device*; the studio's library and the decks in the shelves' select mode.
* The app keeping its server alive in the background for a long fetch (the app's repository).
* Seen while testing, not 4A's: on a phone turned sideways the reader's ⚙ button lies outside the viewport in the
  harness (the suite opens the gear by its handle in the five-form loop, by touch elsewhere).
* A channel's page shows every video "on <partner>", not only that channel's (`sync.have`'s `about` does not carry
  the channel's folder yet).

### As built (a0.7.1, fixes A)

What was open above, done:

* **Test 18**: `syncjobs.input_of(uid, inner)` names a heavy file held without by its record's sha and size; `ask`
  takes `{inner: {"sha", "size"}}`; the taker copies such an input from its own shelf (`_take_by_content`, through
  `syncexchange.local_file`) before it asks for the files, so nothing is sent; when neither side has it the job
  waits, saying *neither this device nor <partner> has it: fetch it to this device first*.
* **Test 19**: `bundle.held_without()` and the manifest's `"held_without"` `{inner: {sha, size}}` (every heavy file
  of a unit with a record that the bundle does not carry, fetched ones by their content); `bundle.install` writes
  the record back; `shelf.pack` packs a light book `linked` and its manifest says `"held_without"` by unit
  (`shelf.held_without(path)` reads it). A unit with no record packs exactly as before.
* **Forget a partner**: `syncpeer.remove` and `new_identity` call `syncexchange.forget_partner` (its agreed, elsewhere,
  last run and half-sent uploads) and `syncbuilds.forget_partner` (now written to disk). A conflict waiting stays.
* **A deck's ⋯** has *Remove from this device…*; on the decks' shelf and in the studio's library a hold selects,
  with *Remove from this device* (`appholds.js` `libSelect`; a deck card's own ⋯ menu is not drawn in the app mode),
  the same dialog and rules (the only copy, not yet sent).
* **A channel's page** shows only that channel's "on <partner>" videos: `about` carries a video's channel, the card
  its slug; a card from a computer that does not say it (a0.7.0) is shown on `/m/videos/` only.
* **The device never accepts a job** (`syncjobs.switches()`: accept is false in the app mode).
* **Found while driving it**: `can_remove` failed with a NameError for any thing of several units (a deck, a book
  with notes); and a document made a moment ago (before a scan) was neither selectable nor weighed: `here()` lists
  the library's documents the log has not seen yet, and `can_remove` records such an owner first (only copy).
* **Devices** is drawn from `state` at once and again when `overview` comes (it waits for the exchange during the
  first sync after pairing, which used to leave the section empty for a minute or more).

---
## The jobs a device sends (4B)

<!-- a0.7.1, lane 4B (design) -->

What a device cannot do — a transcript, a PDF, a LaTeX drawing — it asks a paired computer to do, as a **job**
(`docs/sync.md`, "Jobs" and "Jobs whose asker does not listen"). This section is the jobs' **surfaces**: the button
that asks, the sheet that sends, the waiting state on the thing's own card and page, the end (a notification and
where its tap lands), Settings → Jobs, failure and cancel; and, on the computer, the two things a person there may
have to do: *Record it now* and *a transcript from <device> to review*. The mechanics are 1D's, as built; what this
design needs from the backend is listed under "What the backend must add" below.

Prototype: `.claude/a071-build/proto-4b/` (a layer over the real pages of the launcher's device **paired with a real
partner install**; the job states are faked and say so); screenshots in the five forms with a contact sheet at
`.claude/a071-build/design-4b/index.html`.

### What it is today

**The job kinds** (`lib/syncjobs.py`), and which a device sends:

| kind | what | from a device |
|---|---|---|
| `transcribe` | Whisper on a recording or a film sent as the input | **a film's transcript** (the film goes as the input, `jobs.put`, resumable) |
| — (new) | record a YouTube video's sound on the computer, then Whisper | **a YouTube transcript**: the new kind of the brief, here called `record-transcribe` |
| `book-build` | a book's reader and/or PDF | **the PDF** (the reader is made on the device itself, in process, 1C) |
| `doc-build` | a studio document's PDF | **a document's PDF** |
| `latex-draw` | every missing drawing of one page, ONE job | **the drawings** of a document, an editor preview (3D), an exercise's LaTeX field (3C) |
| `estimate`, `narration-align`, `word-align` | | not sent from a device: the features that ask them are not on the device (3E: no estimate by the sound; no narration alignment; exact word times ride inside `transcribe`) |

**On a computer** the pages lend work through `lib/jobs.js`: a door that cannot do the work answers 409 with the
partners, a small panel at the bottom left says why and offers *Send to <partner>*, then follows the job ("waiting
for a computer", "on <partner>", "done") and hands the page the result. It is a **fallback after a refusal**, drawn
in a fixed 26 rem panel with 25 px buttons; nothing about it fits a phone.

**The computer's Activity** (`lib/activity.js`): a pill in the bottom corner of every page ("Working: …", "+N
more") that opens into the list, and on the hub a panel under the brand; each row has a label, a time, a bar where
bytes are counted, and *open the page* when it was started elsewhere. A job is a row of kind `job`
(`syncjobs.activity_entries`): "<title>, for <device>" on the taker. **A row can carry no button of its own, and a row
that waits on a person looks the same as one that runs**: both are gaps for this design (below). The videos library
shows *Continue pending transcription* cards (`asrpending`), which open the add page's review.

**Settings → Devices on a computer** lists the jobs both ways (`lib/devicespage.py` `#jobs`), with *send* and
*accept*.

**The hooks the device's surfaces left for 4B** (all checked in the code at `8c6d76a`):

* **3A, Settings → Jobs** (`lib/appsettings.js` `drawJobs`): the *send* switch ("Send heavy jobs to <partner>") and a
  *Sent* list that today prints `kind`, `title` and `state` raw from `/settings/api/devices/overview` (screenshot
  `today-02-settings-jobs-paired-*`). "None yet." when empty; with no partner, *No computer is paired* and a button
  to Devices.
* **3B, a video's transcript step** (`lib/addflow/video.html` `#job-place`): a tile *Have <partner> make it*,
  **disabled**, drawn only when the cookie `parseh_app_far` names a partner (`today-01-transcript-step-*`).
* **3B, a book's Ready step** (`lib/addflow/book.html`): the sentence "Its PDF is not made on this device; <partner>
  can make it." — words, no button.
* **3C, the exercise form**: a field holding `::::latex` says a partner draws it; the preview's frame
  (`latex-fail`) and a0.7.0's `static/latexlend.js` button where *send* is on.
* **3D, the editor**: drawings written in the source, "drawn by a partner (4B) or shown as a frame not yet drawn";
  the document's PDF absent.
* **3E**: "The PDF is stale after any of these … a device never builds it (4B sends it)."

### The rules for every job a device sends

* **Asked by a tap, on the thing's own page.** Nothing is ever sent by itself (a device's server never lends on a
  refusal as a computer's pages do). The button says who and what: *Have Desk computer make it*, *Have Desk
  computer draw them*. With several computers: *Have a computer make it*, and the sheet asks which.
* **No partner paired → no button**, anywhere. Where a thing's absence needs saying, a sentence says it in words
  ("Its PDF is not made on this device: a PDF needs LaTeX."), with no link and no button (screenshot
  `today-01-transcript-step-no-partner-*`).
* **One sheet sends** (`Devkit.sheet`): what is sent, how it will be made on the computer (said **before** sending,
  from the partner's capabilities), the review choice where there is one, which computer when there are several;
  *Send to <partner>* (primary) and *Not now*.
* **The state is the thing's own**: it is drawn where the thing is — the add flow's step, the shelf's card, the
  reader's or the document's PDF row, the drawing's frame — never in a floating panel. Settings → Jobs lists them
  all.
* **The device learns only when it calls.** A device never listens (1D): every state it shows is what the computer
  said at the last `jobs.state`; while Parseh is open it asks every few seconds, in the background only when the app
  syncs. So a state older than a minute says when it was heard ("last heard 25 min ago").
* **Words, not codes.** Every state is a sentence that names the computer; a failure is the computer's reason in
  words, and what to do next.

### The send sheet, per kind

Every form gets the kit's sheet: a bottom sheet up to 86 % on a phone upright, a side sheet full height on a phone
sideways, a 400–480 px side sheet on a tablet (`wide`: no scrim). Its foot keeps *Send* in reach without a scroll in
all five forms (measured: `send-sheet-open`, `several-sheet`).

* **A YouTube transcript** (`video-01-send-sheet-youtube-*`). Head: *Have Desk computer make the transcript*. The
  address (the add flow knows no title yet: 3B fetches none), the language from step 3. Then **how**, told before
  sending, from the partner's last capabilities:
  * *Recorded by itself on Desk computer.* "A hidden, silent Chrome plays the video there: it takes as long as the
    video. Then Whisper writes the transcript, with its word times." — when the partner found a Chromium (1E's
    recipe; a new capability, `recorder`).
  * *Somebody at Desk computer records it.* (amber, `variants-01-send-sheet-by-a-person-*`) "Desk computer cannot
    play YouTube by itself (no Chrome found there), so the job waits there until a person taps *Record it now*." —
    when it found none. Sending is still allowed (question 4).
  * Then **the review choice** (below), then "You can leave Parseh meanwhile: a notification says when it is back.
    Follow it in Settings → Jobs."
* **A film's transcript** (`variants-03-send-sheet-film-*`). The same, with the film's name and size, and *how*:
  "The film goes first: 312 MB. Keep Parseh open while it is sent (about 2 min on this Wi-Fi); if it stops, it goes
  on from where it was." (1D's resumable `jobs.put`.) A film still being copied in (3B decision 6) is sent once it is
  in; the sheet says so.
* **A book's PDF** (`book-02-send-sheet-pdf-*`). *Have Desk computer make its PDF*; no review choice; "it comes back
  and is kept with the book". If the book's reader could not be made on the device (1C failed on it), the same job
  carries `what: html` too and the sheet says "its reader too".
* **A document's PDF.** The document's own PDF options (scale, size) as a line, not editable here.
* **LaTeX drawings** (`doc-02-send-sheet-drawings-*`). *Have Desk computer draw them*: "All the page's missing
  drawings go as one job; each comes back into its frame." (`latex-draw`, as built.)
* **Several computers** (`variants-02-send-sheet-several-computers-*`). A *Which computer* group at the top: each
  partner a 64 px radio row with what decides — "Can reach it now · records YouTube by itself", "Away: last called
  3 h ago · it takes the job when it is on and this device syncs", "Cannot: it has no Whisper model for Persian"
  (dimmed, not choosable; `who_can`). The first that can and was heard from most recently is chosen; the primary
  button follows the choice (*Send to Laptop*).

**The review choice** (transcripts only), two 64 px radio tiles:

* **Receive it as it is** — "Whisper's transcript comes straight back, with its word times; you go on adding here."
* **Review it on Desk computer first** — "Somebody there listens and corrects it; it comes back when they say it is
  done."

The last choice is remembered (a pref of the device), *as it is* the first time (question 1). The device never shows
the review itself.

### The waiting state, where the thing is

**In the add flow** (the transcript step). Sent, the step's field and its tools give way to **the job's card** at
the top of the step (`video-03-sent-*` … `video-07-*`): a title line with a spinner or ⏳, one sentence, a bar
where something is counted, the job's steps as a short list (✓ past, ● now, ○ to come: *Sent · Recorded ·
Transcribed · Reviewed there · Back here*, the review step only when chosen; a film's *Film sent* first), a line
"The transcript · Persian · reviewed there first · sent 14:02", and *Cancel the job*. *Next* reads *Waits for the
transcript* and is shut; *Back* works (the address and languages may still change: changing them after sending asks
to cancel first). The states, in the device's words:

| state | the card says |
|---|---|
| the film being sent | *Sending the film to Desk computer* · "120 of 312 MB · about 1 min left. Keep Parseh open until it is sent; if it stops, it goes on from where it was." (bar) |
| offered, not yet started | *Sent to Desk computer* · "Waiting for it to start." |
| the partner away | *Waiting for Desk computer* · "Desk computer is away: last heard 25 min ago. It starts when the computer is on and this device syncs with it; nothing is lost meanwhile." (never a failure for silence) |
| recording by itself | *Recording on Desk computer* · "1:40 of 3:12 · it takes as long as the video. Nothing plays here." (bar) |
| waiting for a person | *Waiting for somebody at Desk computer* · "It cannot record YouTube by itself: the job waits in its Activity with *Record it now*. The recording then takes as long as the video." |
| transcribing | *Transcribing on Desk computer* · "Whisper, 2:05 of 3:12 written." (bar) |
| waiting for the review | *Waiting for the review on Desk computer* · "Whisper is done; somebody there is to listen and correct it. It comes back when they say it is done." |
| made, coming home | *Made on Desk computer* · "Bringing it here…" (the result rides the next pull) |
| done | the field comes back **filled**, with a green line: "Made on Desk computer by Whisper (large-v3), reviewed there; 48 lines, with word times. Check it above, then go on." *Next* opens (`video-10-*`) |
| failed | *Not made* · "Desk computer said: *YouTube will not play this video outside its own site* (error 150). Tried by itself and by a person." *Send it again* · *Paste a transcript instead* (`video-09-failed-*`) |
| cancelled | *Cancelled* · "The job was taken back; Desk computer was told." The field and its tools return |

The card is the flow's: the add flow's draft (`Devkit.draft`, 3B) keeps the job's id, so a kill, the background or a
reopened page finds the card again and goes on following (`Devkit.progress` with the job's state as its poll).

**On the shelf.** A video being added has no card of its own yet: its **half-way card** (3B decision 1, `Devkit.
halfway`) carries the job's line under "Adding: … — step 4 of 9": "Transcript: recording on Desk computer · 1:40 of
3:12" (`shelf-01-videos-shelf-half-way-card-*`). A book or a document that has a job gets a **chip** on its card
("⏳ PDF: on Desk computer · started 14:02"; then "✓ PDF made on Desk computer" for a day)
(`shelf-02-books-shelf-pdf-chip-*`).

**On the item's page.**

* **A book**: the reader's ⋯ gains a row **PDF** whose sheet says the state: no PDF ("a PDF needs LaTeX") with the
  tile *Have Desk computer make it* (`book-01-pdf-row-offer-*`); *Making the PDF on Desk computer* with the
  computer's last line ("XeLaTeX, the second of two runs") and *Cancel the job* (`book-03-*`); *Its PDF is here*
  "Made on Desk computer today at 14:06 · 2.1 MB" with *Open the PDF* and *Make it again on Desk computer*
  (`book-04-*`). Out of date (an edit made after it, 3E): *Its PDF is older than your last edit* and *Make it again
  on Desk computer*. 3B's Ready step gets the same tile under its sentence.
* **A document**: the document page's ⋯ (3D) gains **PDF**, the same three states (`doc-03-pdf-sheet-*`); the
  editor's preview has no PDF.
* **A drawing**: the frame that says "not drawn yet" (the server's `latex-fail`, on a document page, in the editor's
  preview and in the exercise form's preview) carries *Have Desk computer draw them* and "3 drawings on this page
  wait for it" (`doc-01-drawing-frame-*`); sent, every frame on that page says "Being drawn on Desk computer, with
  the page's two other drawings · sent 14:02" and *Cancel the job*; drawn, the picture takes its place. An exercise's
  LaTeX field (3C) sends from its preview's frame, the same way, and the form's draft keeps the job.

### Cancel and failure

* **Cancel** is on the card and in the job's sheet in Settings; it asks once (`Devkit.dialog`, `video-08-cancel-asked-*`):
  "Cancel the transcript? Desk computer stops recording and drops what it has. The address and the languages stay
  here; you can send it again or paste a transcript." *Cancel the job* / *Keep it going*. Back closes the dialog and
  leaves the job (measured). A film half sent: what was sent is dropped on the computer at the next call.
* **Failure** is the computer's reason, quoted, and the ways on: *Send it again* (to the same or, with several,
  another — the sheet opens again with the failed one marked), and for a transcript *Paste a transcript instead*
  (the field returns). Nothing is retried automatically, except the recorder's own one retry for a stalled take (1E).
* **Silence is never a failure** (1D): a partner that stays away leaves the job *waiting*, with when it was last
  heard; the deadline give-back stays the computer's business and is not shown.

### The end: the notification and where its tap lands

When a job ends (done, failed — not cancelled, which the person did), the device posts **one notification**
(`ParsehApp.notify(title, text, link)`, `end-01-*`, `end-02-*`):

| end | title | text | `link` (where the tap lands) |
|---|---|---|---|
| a transcript, as it is | Transcript ready | "youtu.be/Xk3p… — made on Desk computer. Tap to go on adding the video." | the add flow at its transcript step, filled (`/m/videos/add/` with its draft) |
| a transcript, reviewed | Transcript ready | "… made on Desk computer (reviewed there). …" | the same |
| a book's PDF | PDF ready | "<title> — made on Desk computer. Tap to open the book." | the reader, its PDF sheet open (`<reader>?job=<id>`) |
| a document's PDF | PDF ready | "<title> — made on Desk computer." | the document page, its PDF sheet open |
| drawings | Drawings ready | "3 drawings of <title> — drawn on Desk computer." | the page they are on, scrolled to the first |
| failed | <kind> not made | "<thing> — Desk computer: <its reason>. Tap to choose another way." | the same page as when done, its failed card in view |

The thing's own page, never Settings (question 3); a link whose thing is gone (deleted meanwhile) lands on Settings →
Jobs, `/m/settings/jobs/`. The page it lands on says, for a moment, what came back (`video-10-back-here-…`).

**Who posts it.** The device's server learns the end only when it calls the computer. So the server keeps, per job
it asked, whether its end was announced, and offers it (`GET /__jobs/news` → `[{id, title, text, link}]`, `POST
/__jobs/news/seen`). **The app** reads that door after every background sync and posts the notifications itself;
**a page** that is open reads it with its activity poll and calls `ParsehBridge.notify` — except when the page in
front is the job's own, which shows the end in place and marks it seen (question 2). So a background sync must also
ask `jobs.state` of the jobs under way and pull their results: a `docs/app.md` line for 1B.

### Settings → Jobs (3A's section, filled)

(`settings-01-jobs-list-*`, `settings-02-job-sheet-*`.) Under the *send* switch (question 5), **Sent**, in two groups:

* **Under way** — every open job, newest first;
* **The last day** — ended ones (`KEEP_DONE`), done in green, failed in red.

Each row is 64 px, a button: the kind's icon, the thing's name (`dir=auto`), one line "<what> · <state in the card's
words>". A tap opens **the job's sheet**: the thing, the state, the steps list, "Asked 14:02 on this device · to Desk
computer · received as Whisper gives it"; *Open <the thing>* (primary: the same landing as the notification), and
*Cancel the job* or, ended, *Send it again* / *Remove from the list*. The section's row on the Settings list says
"2 under way" when there are.

### Several partners

* The tile and the buttons say *Have a computer make it*; the sheet asks which (above).
* A partner that **removed** this device or is on the old protocol is not listed; one that **cannot** is listed,
  dimmed, with why.
* Every state names the computer that has the job; *Send it again* after a failure opens the sheet with the other
  computers first.

### On the computer: *Record it now* and *a transcript from <device> to review*

These are the only two jobs that wait on a person there. Both are rows of the computer's **Activity**
(`computer-activity-open-record-it-now.png`), which gains two things:

* **Rows that wait for a person**: no spinner, an amber dot, kept until done (not the 8 s `KEEP`); and the **pill**
  shows them even when nothing runs: "● Waiting for you: 2 · Working: 1", amber
  (`computer-activity-pill-waiting-for-you.png`). The hub's panel lists them first.
* **A row's own buttons** (an entry's `act: [{label, href}]`), in place of *open the page*.

The rows:

* **Record a YouTube video for Pixel 8** — "youtu.be/Xk3p… · 3:12 · Persian · asked 14:02. This computer cannot
  record it by itself (no Chrome found)." *Record it now* opens the add page (`/youtube/add/?job=<id>`) at its
  recording step with the address and the language filled and the review choice carried; the person shares the tab
  as today, and the job goes on (Whisper, then the review or straight back). *Not this one* gives the job back
  (failed for the device: "Nobody at Desk computer recorded it").
* **Recording youtu.be/… for Pixel 8** — "by itself, silent · 1:40 of 3:12", a bar, *Stop* (the automatic recording,
  1E; stopping hands it to a person: the row becomes *Record it now*).
* **A transcript from Pixel 8 to review** — "bazaar-walk.mp4 · Persian · Whisper done 14:20; Pixel 8 waits for it."
  *Review it* opens the add page's review (`/youtube/add/?pending=<token>`), which gains a bar at its foot
  (`computer-add-page-review-for-the-device.png`): "**For Pixel 8** · bazaar-walk.mp4 · the transcript comes back to
  it when you are done; it is not added here." *Leave it for later* and **Done: send it to Pixel 8**. The review's
  own steps after the transcript (languages, glosses, add) are not shown for such a review.
* The **videos library** shows the same as a card beside *Continue pending transcription*, dashed amber: "A
  transcript from Pixel 8 to review" (`computer-videos-library-to-review.png`).

The computer's Settings → Devices job list already shows "<title>, for Pixel 8"; it gains the same words.

### The five forms

| form | the send sheet | the waiting card | Settings → Jobs |
|---|---|---|---|
| phone upright (390×844) | bottom sheet, *Send* in the foot | at the top of the step, the field hidden | pane b alone |
| phone sideways (844×390) | side sheet, full height, the foot pinned | the same; the steps list folds to one line under 400 px high | one pane, the bar folding |
| tablet upright (800×1280) | right side sheet, 480 px | the step's page; the card under the step's title | list beside the section (3A, from 720 px) |
| split screen (600×900) | right side sheet over the page | as the phone | one at a time |
| tablet sideways (1280×800) | side sheet, no scrim, the page usable | the step's page beside the outline | list beside the section |

Measured in the prototype by touch: every target of the new pieces ≥ 48 px (rows 64 px, tiles 64 px, the sheet's
buttons 48 px), no horizontal scroll in any form, the send button in view without scrolling, back closing the
dialog first and leaving the card. The contact sheet lists the screens with a smaller target: all of them are of
today's pages beneath (see "Found on the way").

### The keyboard, back, the background

* The sheet has no typed field; the keyboard does not apply. Back closes the sheet, then the dialog, as the kit does.
* **The background**: a job goes on without the device. The one thing that needs Parseh open is **a film being
  sent**; the card says so, and a send cut by the background or a kill goes on from `have` at the next open or sync.
* A kill: the add flow's draft keeps the job's id; the reader's and the document's state is the server's
  (`latest_for(kind, unit)`).

### What the kit must add

* **`Devkit.job(box, {id, words})`**: the card (title, sentence, bar, the steps list, *Cancel*), following a job by
  `/__jobs/state` and kept as a draft like `Devkit.progress` — one piece for the add flow, the PDF sheets, the frames.
* **`Devkit.sendJob({kind, args, unit, title, review})`**: the send sheet (the partners from `who_can`, the *how*
  line from the capabilities, the review choice remembered).
* **`Devkit.halfway`** carries a job line from the draft (`v.job`).
* **A radio group of tiles** (`role=radiogroup`, 64 px, arrow keys): the kit has buttons and switches, no choice
  of one among several; the prototype made its own (`.p4b-choice`).
* **A chip** on a shelf card (`lib/appshelf.js`).

### What the backend must add (for the build)

* The new kind (`record-transcribe`, args `url`, `lang`, `variety`, `review`) and the capability `recorder`
  (a Chromium found, by 1E's list); the taker's recorder runs 1E's recipe, falling to *Record it now* on 1E's list of
  hand-overs.
* `review: true` on `transcribe` and the new kind: the taker keeps the finished transcript as a pending review
  instead of handing it back, with an Activity row; *Done: send it to <device>* ends the job with the reviewed one.
* `say` richer from the taker (recording 1:40 of 3:12; transcribing; waiting for a person; waiting for the review),
  and the asker's record keeps `heard_at`.
* `GET /__jobs/news`, `POST /__jobs/news/seen` (above); a background sync that follows the jobs under way.
* Activity: entries with `act` and `waits: "person"`, kept until done.

### Found on the way

* **The shelf's *+ Add* is drawn on the add flow's own page** (`/m/videos/add/`, every form; `today-01-*`), at the
  foot's right, and covers *Next* where the foot is long (*Waits for the transcript*, `video-03-sent-phone`). A 3B
  fault, outside 4B: reported, not mended here.
* `lib/jobs.js`'s panel (26 rem, 25 px buttons) is a computer's; nothing of the device uses it.

### Still open

* Whether the YouTube length is known before the recording starts (3B fetches no title or length): the card says
  "it takes as long as the video" until the computer reports the length.
* A recording that YouTube interrupts with an ad: 1E saw none; the computer then hands over to a person.
* The notification's text in the device's own language when the interface is not English: the words come from the
  server, which already has them per language where the pages do.

### Questions for the owner

1. **The review choice, the first time.** When sending a transcript, which choice is already marked? (a) The last
   one chosen, and *Receive it as it is* the very first time. (b) Always *Receive it as it is*. (c) Always *Review it
   on <partner> first*. (d) Neither: the person must tap one before *Send*. *I recommend (a):* most people settle on
   one way, and the first time the quicker way is the one that needs nobody at the computer.
2. **Who posts the notification.** (a) The app itself, after every background sync and while open, from a list the
   server keeps; while the job's own page is in front, no notification, the page shows it. (b) Only while Parseh is
   open (the page calls `notify`); in the background nothing, until it is opened. *I recommend (a):* a recording
   takes as long as the video, a review may take a day; the person is rarely in Parseh when it ends.
3. **Where a notification's tap lands.** (a) On the thing's own page, the result in view: the add flow at its
   transcript step, filled; the book or the document with its PDF sheet open. (b) On Settings → Jobs, the job's
   row. (c) On the hub. *I recommend (a):* the next thing to do is on that page; Settings is one tap further for a
   person who wants the list.
4. **A YouTube video the computer cannot record by itself** (no Chrome there). (a) Send it anyway; the sheet says in
   amber that somebody at the computer must tap *Record it now*. (b) Do not offer the job; say the computer cannot
   record and suggest a `.srt`. (c) Send it, and give up by itself after a day with nobody. *I recommend (a):* the
   person often is the one who sits at that computer later, and the sheet says plainly that it waits for them.
5. **The *send* switch on a device.** 3A drew it ("Send heavy jobs to <partner>"); on a device every job is asked by
   a tap anyway. (a) Remove it from the device: a paired computer is enough for the buttons. (b) Keep it; with it
   off the buttons are not drawn. (c) Keep it; with it off the buttons are drawn and the sheet offers *Turn it on and
   send*. *I recommend (a):* on a computer it guards against work leaving by itself after a refusal, which never
   happens on a device; a switch that only hides buttons is one more thing to find.
6. **While a transcript is being made, the add flow** (a) waits at the transcript step: the person can leave, the
   half-way card on the shelf carries the job, and the flow goes on when it is back. (b) lets the person go on to
   choose the glosses (a chatbot or nobody) and finishes by itself when the transcript is back, with nobody glossing.
   *I recommend (a):* the prompt for a chatbot needs the transcript, and an add that finishes by itself is a video
   the person did not see being made.
7. **The Whisper model and exact word times.** (a) The computer chooses: its best model for the language, exact
   word times where it has the aligner; nothing asked on the device. (b) A *More* fold in the sheet with the
   computer's models and the exact-times switch. *I recommend (a):* the device cannot judge the computer's models
   or speed, and fewer choices on a phone.
8. **A computer that waits on a person.** (a) Activity's pill turns amber, "Waiting for you", and the hub lists the
   row first, with its button. (b) As (a), and a browser notification on the computer (asked once). (c) Only
   Settings → Devices lists it. *I recommend (a):* the pill is on every page the person opens there; Parseh's
   computer pages have never sent a notification, and a review is not urgent.

### Decided with the owner (2026-11-26)

All eight were put to the owner with the recommendation above. He took seven; on question 7 he chose the other
answer. They are rules now.

1. **The review choice** already marked is the last one chosen; *Receive it as it is* the very first time.
2. **The notification** is posted by the app itself, after every background sync and while open, from the list the
   server keeps; none while the job's own page is in front.
3. **A notification's tap** lands on the thing's own page with the result in view (the add flow at its transcript
   step, filled; the book or the document with its PDF sheet open).
4. **A YouTube video the computer cannot record by itself** is sent anyway; the sheet says in amber that somebody at
   the computer must tap *Record it now*.
5. **The *send* switch is removed from the device**: a paired computer is enough for the job buttons.
6. **While a transcript is being made**, the add flow waits at the transcript step; the shelf's half-way card carries
   the job, and the flow goes on when it is back.
7. **The Whisper model and exact word times** (the owner's choice): the send sheet has a *More* fold with the
   computer's Whisper models and the exact-word-times switch, as the computer reports them; folded, the computer's
   own choice is marked (its best model for the language, exact times where it has the aligner).
8. **A computer waiting on a person**: Activity's pill turns amber, "Waiting for you", and the hub lists the row
   first, with its button.

### As built (a0.7.1, 4B)

* **The backend.** `lib/syncjobs.py`: the kind `record-transcribe` (args `url`, `id`, `lang`, `review`, `model`,
  `exact`), `review` on it and on `transcribe` (the finished transcript waits on the taker, `stage: "review"`,
  `waits: "person"`; `review_done(id, text)` ends the job with the reviewed text in the outputs' `transcript.json`),
  the capability `recorder`, the records' `stage` / `progress` / `waits` said by the taker (`jobs.state`) and kept by
  the asker with `heard`, `meta` `{link, thing}` given by the asking page, the news (`news()`, `news_seen(ids)`),
  `remove(id)`, `hand_to_person`, `decline`, and Activity rows for the jobs that wait for a person
  (`activity_entries`: `waits`, `act`). A job that waits for a person does not make the computer busy for others.
  The computer's own choice of model, when none is chosen, is its first installed model that suits the language,
  one made for it before the standard ones (`_best_model`). In the app mode `switches()["send"]` is always on
  (decision 5): a paired computer is enough for the buttons.
* **The recorder.** `lib/jobsrecord.py`: Chrome found by 1E's list (`PARSEH_CHROME`, `CHROME_BIN`, the usual paths per
  system; never a snap or the headless shell), started headless with 1E's recipe **without CDP**: it opens this
  server's own recorder page `/__jobs/record/<id>?auto=1` (plain http on 127.0.0.1), which starts by itself; the sound
  comes back in 2-second pieces (`/__jobs/recording`), checked by offset; a minute without a piece, the page's own
  end reason, Stop, or no Chrome hands the job to a person. The same page without `?auto` is *Record it now*.
  Parseh stopped in the middle ends it (a0.8.8): every program the server starts is on one list, `lib/ownprograms.py`,
  and those still running go with it, by process id, whatever stopped it (`tests/smart/journey/core-stop.mjs`).
* **The doors.** `lib/jobsdoors.py`, one line in `serve.py` (`/__jobs/…`); their list is in the module's head.
  The book's and the document's PDF and the drawings go through their existing doors (`__build`, the studio's
  build, `drawings/lend`) with `send_to` and `job_meta`.
* **The kit** (`lib/devkit.js`, the "4B" block; CSS near the top of `lib/devkit.css`): `Devkit.tiles`, `chip`,
  `jobWords`, `job` (the card), `sendJob` (the sheet), `pdfSheet` / `pdfSend`, `partnerSays`; the half-way card's job
  line (one line in `halfway`); the shelf's chips and the `?pdf=1` landing run from the kit, so `lib/appshelf.js` is
  untouched.
* **The surfaces.** The add flow's transcript step (`lib/addflow/video.html`: the card, *Waits for the transcript*,
  the field filled with a green line, the word times named to the add as `wordtimes`); the book's Ready step tile
  (`lib/addflow/book.html`); *PDF…* in the book's edit band ⋯ (`lib/appmedia.js`) and in the document's ⋯; the
  drawings' frames (`markdown/app/static/latexlend.js`, app-mode branch); Settings → Jobs (`lib/appsettings.js`,
  the switch gone); the notifications (`lib/jobs.js`, app mode); the computer's Activity (`lib/activity.js`: amber
  rows, their buttons, the amber pill, the hub lists them first); the review page `/__jobs/review/<id>`.
* **Tests.** `tests/test_jobs_device.py` (two installs in a process, the device calling only); `tests/app_jobs.mjs`
  (the launcher's device paired with a real partner install, by touch, limits on: part A the automatic recording
  through a real headless Chromium and a review on the computer; part B *Record it now*, the notification, *Not this
  one*, Settings → Jobs, a drawing, a document's and a book's PDF; part C a broken kit caught). Screenshots:
  `.claude/a071-build/built-4b/index.html`.
* **Moved against the design.**
  * *Record it now* and *Review it* open **pages of their own** (`/__jobs/record/<id>`, `/__jobs/review/<id>`),
    not the add page's recording and review: the recording is the same `tabcapture.js` call; the review is the
    transcript's text in one field with the bar *For <device> … Done: send it to <device>*, without the add page's
    correction tools. A review that changes the text drops the word times (they are kept only for Whisper's text).
  * The book's PDF row is in the **edit band's ⋯** (the reader has no ⋯ outside the edit mode) and on the landing
    `?pdf=1` (the notification's link), not `?job=<id>`.
  * The videos library's dashed card *A transcript from <device> to review* is not built: the hub and the pill
    carry it. The exercise form's LaTeX field (3C) sends from the document page's frames only where
    `latexlend.js` is loaded; its own preview is not wired.
  * *Its PDF is older than your last edit* is not said (the sheet offers *Make it again* whenever a PDF is here).
* **Found on the way, mended.** `lib/syncbuilds.py` `_write_part`: a book's reader offered with no files (a device
  that holds little) was moved aside with nothing to put in its place, and deleted: the device lost its reader the
  moment a lent PDF came back. Now nothing is touched when nothing came (`tests/app_jobs.mjs` checks the reader).
* **Open.** The books shelf's chip is drawn by the same code as the documents shelf's (verified there); with the
  harness's stand-in build (a reader of one file) the book's card leaves the shelf, so the book's chip is not
  measured. A link whose thing was deleted does not fall back to Settings → Jobs yet; the `jobs-back/` folders of
  delivered transcripts are not pruned; the film's own transcript (`transcribe` from the add flow) is driven by the
  unit tests' doors, not end to end in the browser; macOS and Windows Chrome paths are from 1E's knowledge, unrun.

### As built (a0.7.1, fixes B)

* ***Review it* opens the add page's own review** on that result, not a text field. `GET /__jobs/review/<id>` puts the
  job's finished transcript where the add page keeps a review to continue (`lib/asrpending.py`, under a token made
  from the job's id, marked `for_job` so no *Continue pending transcription* card lists it) and serves the add page
  itself with two pieces (`lib/jobsdoors.py` `REVIEW_HEAD`, `REVIEW_TAIL`): its draft and its speech block's state kept
  apart from the person's own add page, the steps after the transcript hidden, and the bar *For <device> · … Leave it
  for later · Done: send it to <device>*. The person reviews with every tool of the add page, *Use this transcript*,
  corrects the box if they like, then *Done* sends the box's text with the word times the page kept as it edited.
  Without review evidence (an old job) the plain text page is still there.
* **The word times go through the review** where the words did not change (`syncjobs._times_through`: the times the
  review kept, else Whisper's matched to the reviewed text by `wordtimes.sync`, bound to it by its hash); the device
  takes them in (`jobsdoors.transcript`). A review that changed one word used to drop them all.
* **The videos library's dashed amber card** *A transcript from <device> to review* is built (`ytpages.index_page`,
  from `jobsdoors.to_review()`), beside *Continue pending transcription*; it leaves when the review is sent.
* **The editor and an exercise's LaTeX field send** their drawings (and the editor its PDF): see 3D's and 3C's
  "As built (a0.7.1, fixes B)". `latexlend.js` gives the device's way to any box (`ParsehLatexLend.attach`,
  `attachText`); the document page's frames are as they were.
* **Tests.** `tests/test_jobs_device.py` (the word times through a review); `tests/app_jobs.mjs` part A (the library's
  card, the add page's review, Use, a correction, Done, the times arriving), part B (the editor's drawing and PDF, the
  form's drawing). The partner of the launcher suites now answers the add page's speech slice from its stand-in
  (`tests/app_device.py`).

<!-- end a0.7.1, lane 4B (design) -->

## The independent review (a0.7.1)

An outside look at every app-mode surface at the four forms, light and dark, right to left and Japanese, with the
findings, the before-and-after map and the build lanes in `.claude/a071-build/ux-review/REVIEW.md`. It found one
blocker (studying and cramming showed no card: the studio's old `dk-sheet` class met the kit's) and asked nine
questions.

### Decided with the owner (review, 2026-11-27)

All nine were put to the owner with the recommendation first. He took every recommendation. They are rules now, and
where one changes an earlier decision, that decision is changed by this block.

1. **One app bar on every app-mode page**, a kit piece: `←` to the parent (named for TalkBack: *Back to Books*) · the
   page's title · at most two page actions · ⚙. The brand only on the hub. On the reader and the player:
   `←` (its shelf) · ☰ · title · ✎ · ⚙. *Aa* goes (it is the ⚙ sheet's *Text*); the theme "○" goes from the bars
   (⚙ → *Colours*, Settings → *Languages and look*); the two homes become one `←` to the shelf. *✎ Edit* stays in
   the top bar (3E decision 1), at the end beside ⚙. On the editor, *Layout* moves from the bar into ⋯ (**this
   changes 3D decision 2**: the layout switch is offered on every form, one tap deeper). **"?"** (*explain the
   buttons*) becomes a row at the end of the ⚙ sheet, beside *The guide to this page*.
2. **One select bar on every shelf** (books, videos, documents, decks): *Done* first, then *Remove from this device*
   (when a partner holds the thing) and *Delete…* (asks; to the bin, *Put back* for 30 days), neither filled red,
   every action disabled at nothing selected. This adds *Delete* to three shelves (4A decision 6 and 3E decision 8
   both hold).
3. **The videos shelf shows the videos**, under their channel as a heading, as books are under their language. A
   channel's own page stays for a channel's whole list.
4. **A book's vocabulary is edited as rows** (word · transliteration · meaning, each with ✎ and ×, *＋ word* adds
   one), written back as the same macros unchanged; the raw source stays behind *More → Edit the source*.
5. **A right-to-left book with a side sheet on a tablet**: the sheet stays on the right (part one, decision 4,
   unchanged); while it is open the reading column narrows to the space beside it and the marked chunk is scrolled
   into view.
6. **The transcript step puts the computer first** when a paired computer can make the transcript; when none can,
   its card is greyed with the reason (as *Fetch* is when the partner is away), and the paste box is the second way.
7. **A tap on a choice goes on**: on the add flows' choice steps a card is the answer, and the next step comes;
   *Next* stays for steps with fields. The choice shows on the next step's head, and *Back* changes it.
8. **Words under the insert row's glyphs**: the same buttons as 3D decision 1, each with a small word under its glyph
   (*Undo · Translit · Colour · Note · ZWNJ · More*), 48 px kept.
9. **The words of sync**: Settings' *Devices* is called *Your computers*, with one sentence of what it does for the
   person ("Your books, videos, documents and decks stay the same here and on these computers. Parseh brings them up
   to date when it opens and when you tap *Sync now*."); *Jobs* is called *Work sent to a computer*.

The rest of the review mends agreed rules or plain faults and is built without a question: A1, A2, A4–A6, B5, C3,
C4, C5, D3, D4, E3, F1, F2, F5, G1, G2, H1, H3, H4 and the small items of its section I.

### As built (a0.7.1, review)

Built by nine lanes (A, C, D, E, F1, F2, G, H, I; lane B's two items went to F1 and H) and merged on `a071-ux`. Every
change hangs off the app mode (`html[data-app]`, the kit, or a file only the app mode loads); the computer's own pages
were shot at 1280×800 before (445382e) and after, and differ only by clocks, ports, paths and a quiz's shuffled
choices. After shots: `.claude/a071-build/ux-review/after/<lane>/<item>--<form>.png`.

**What each item became.**

* **A1 (the blocker).** The kit marks all it makes with `data-dkit` (`el()`, and the steps and step boxes it adopts);
  every `lib/devkit.css` rule that names one of the nine class names the studio also uses (`dk-current dk-done dk-grip
  dk-held dk-label dk-now dk-off dk-row dk-sheet`) asks for the mark (`.dk-sheet:where([data-dkit])`, no added
  specificity), and the kit's own queries ask `.dk-sheet[data-dkit]`. A kit piece written by hand with one of those
  names carries `data-dkit`. Studying and cramming show their card in every form again.
* **A2.** The deck's rows take the theme's card colour: the kit's `--dk-*` tokens are worked out again on `<body>`
  (the studio puts its theme on `body[data-theme]`); the small lines use `--graytx` (≥ 4.5:1 in light, dark, sepia).
* **A3.** Counts in words: *5 new · 0 learning · 0 due* on the decks shelf and the study bar (numbers only on a phone
  sideways, the spoken line kept), *To study now: …* on the deck.
* **A4 / D1 (decision 2).** One select bar from the kit on books, videos (and a channel), documents and decks: *Done*
  first · the count · the actions in one row · *More* (what does not fit goes there; `keep: true` pins one), every
  action greyed at 0, a primary filled only once something is selected. The shelves' actions are *Remove from this
  device* (only with a computer paired; live when the selection holds something a computer holds) and *Delete…*
  (asks; to the bin; *Put back* for 30 days in Settings → What this device holds, with new *Recently deleted* bins for
  books and documents; a document deleted on a device goes to `library/.trash`), neither red. The deck's bar: *Done ·
  count · Cram · Move…* (*Delete…* in More on a phone upright).
* **A5.** The type picker and the form's head say *Vocabulary card*, *Opposites card*, *Two-field card*.
* **A6.** The deck page's *+ Exercise* goes through `Devkit.addDoor`: a floating *+ Add* (named *Add an exercise*) on
  narrow and short, the bar's first action *+ Add an exercise* on medium and wide; the same element, id and handlers.
* **B1–B4, F4, G1, G2, H4 (decision 1).** `Devkit.bar` on every app page (lane C; `lib/appbar.js`/`.css`, the editor's
  `appedit.js`, the add flows' `AddFlow.bar`): `←` named *Back to <parent>* (the brand on the hub only) · title (two
  lines, then an ellipsis) · at most two actions (a third folds into ⋯) · ⚙. Reader: `← Books · ☰ · title · ✎ · ⚙`;
  player: `← Videos · title · ✎ · ⚙`; *Aa*, ○, پ, ▤ and **?** gone from the bars; the reader's *⚑ later* is a *Review
  later* group in the ⚙ sheet when something is flagged. The document: the bar and one row *Contents · Glosses · ⋯*
  (⋯ starts with *↩ Linked from (n)*; *PDF…*, *Make a copy*); its h1 wraps (G1); *Check exercises* 48 px (G2). The
  editor: `← · title (tap → Title and languages) · Preview/Text · Save · ⋯` with *＋ Add at the cursor…* and *Layout…*
  in ⋯, *Not saved* under the title (F4). Settings' bar spans the window; a section's ← says *Back to Settings* (H4).
* **B5.** The ⚙ sheet is a side sheet at the right on medium, wide and short (`min(480px, max(400px, 40%))`; short:
  half the width, at least 340), full height, not modal, one height (no grab line), at the right in a right-to-left
  book too; the bottom sheet on narrow. While it is open on a tablet, a book's reader narrows its body beside it.
* **Decision 1's "?".** *Explain the buttons* is the ⚙ sheet's last row, under *The guide to this page*, wherever the
  pagesettings gear is: it closes the sheet and turns `lib/explain.js`'s mode on quietly under a kit band placed below
  the bar (`Devkit.band({under})`) — *Done ✓* or back ends it.
* **C1 (decision 5).** While any kit side sheet is open, `<html>` carries `data-dk-side` and `--dk-side-open`; a
  book's reader takes it as right padding, its column narrows beside the sheet, and the chunk being edited is scrolled
  into view. With the ⚙ sheet and a chunk's sheet open at once the column narrows once, by the wider (integration).
* **C2 (decision 4).** A book's vocabulary in the chunk sheet is `Devkit.rows`: each entry as the reader draws it, ✎
  and × (48 px, named), *＋ word* / *＋ verb* under them; ✎ opens plain fields (word · transliteration · meaning; a
  verb's two stems by the language's `vb_forms`). Cut at its top-level `;` and joined back byte for byte, only changed
  parts rewritten; the raw line behind *More → Edit the source of the vocabulary…*. Entries the rows cannot show as
  fields (11 in the six seeded books) are edited as their source in their row's sheet.
* **C3.** One band (`Devkit.band`): title first, the actions, *Done ✓* **last**, in the interface's direction whatever
  the page's; ✱ n only on a video with notes. **This reverses kit item 5** (✓ Done at the start).
* **C4.** The reader's contents: every row and button 48 px, the play dock hidden while it is open, back closes it,
  the focus on the panel; a subparagraph's number is 48 px while reading too.
* **C5.** A book without its reader (since a0.8.11: one whose reader this device could not make; every other gets one
  here, docs/app.md) is a button opening a sheet: *Have <computer> build it* (a `book-build` job,
  `what: html`, its waiting state on the card, followed again after a reload) and *Remove from this device*; with no
  capable computer it says why, with none paired it says so.
* **D2 (decision 3).** `/m/videos/` shows the videos by language, each channel a 48-px heading linking to its page
  (*No channel* when needed); the channel page stays, its crumb *‹ all videos* in the accent (I).
* **D3.** One shelf head (`Devkit.shelfHead`) on the four shelves: the h1 drawn alike (*Exercises*, *Documents*),
  language chips in one sideways-scrolling row (48 px, a fade only where chips are hidden), *+ Add* floating on a
  phone (named *Add a book / a video / a document / a deck*), *+ Add a book …* beside the title on a tablet.
* **D4.** The library's search behind 🔍 in the head: the field (focused), *Search in the text too* as a 48-px switch
  and *Order*, moved not copied; a dot on 🔍 when a search is on and the panel shut; one date per card in words
  (*changed 3 h ago*, or *made …* when sorted by creation), both full dates in the tooltip.
* **E1 (decision 6).** The transcript step asks `/__jobs/who`: *Have <name> make it* first when a computer can (or
  has not been heard from), then *Or paste it yourself*; when none can, the card is greyed with the reason and a tap
  only says it. "Whisper" became "speech to text" in the person's words (card, done line, send sheet, job card).
* **E2 (decision 7).** Steps marked `data-choice` have no *Next*: a tap on a card goes on (`AddFlow.goOn`), the next
  heads say what was chosen; the head names the step (*Step 2 · The address*), never *n / total*; no *Back* on the
  first step (its rail place kept on short); the half-way card says *step 4 · The transcript*.
* **E3.** Every language choice: *On this device* (from the shelves; for glosses what videos are glossed in and
  documents written in), then *More languages*, each once (`/__add/languages` answers `here`, `gloss_here`).
* **F1.** Each line of the source takes its own first strong letter's direction (`unicode-bidi: plaintext`); the
  override is one ⋯ entry *⇄ Direction of the lines…* with *Each line its own way* (default) · *Every line right to
  left* · *Every line left to right*, kept per document. **This replaces 3D's "one direction for the whole text"**;
  a two-way toggle could not return to the default, hence the sheet.
* **F2.** The editor follows light, dark and sepia (the kit's tokens declared again on `body.ae`; `--dk-dim` is
  `--graytx`).
* **F3 (decision 8).** `Devkit.keybar` buttons take a `word`: *Undo · Translit · Colour · Note · ZWNJ* (*Quotes*
  outside Persian) *· More*, 48 px; the ZWNJ glyph is `|`.
* **F5.** The preview head says *Preview*; the status is empty while the preview is the text, *shows the text of
  HH:MM* only when stale (2 s) or a draw failed.
* **H1.** One "free" number, from `ParsehBridge.freeSpace()` (the app's, else `/m/settings/api/free`): *13 MB here ·
  17.2 GB free*.
* **H2 (decision 9).** *Your computers* with its sentence; *Work sent to a computer* (and the send sheet's *Follow it
  in Settings → Work sent to a computer.*); About says where Parseh runs (*in a test window* in the launcher, *The
  Android app <version>* in the app). Ids and addresses unchanged.
* **H3.** Reading help: one fold per language (*فارسی · Persian / 0 of 3 · 74 MB to get*), this device's languages
  first, the others under *Other languages · N*; an open fold stays open across redraws.
* **I.** The channel crumb in the accent, 48 px; the floating *+ Add* hidden while a select bar is up
  (`html.dk-selecting-on`); the hub's Studio door says *Documents you read and write* in the app mode.

**The kit's new pieces and their API** (`lib/devkit.js`/`.css`, each in its lane's commented block):
`data-dkit` (the mark, above); `Devkit.bar(o)` — `back {to, href|run}`, `brand`, `title`, `titleLang/titleDir`,
`heading`, `sub`, `big` (the page's h1 it watches), `lead` (the reader's ☰), `actions [{id, label, name, title,
run|href|el|proxy, primary}]`, `more`, `gear`, `place {into|before}`; `Devkit.bar.current().add(a, {lead, first})`;
event `devkit:bar`, `--dk-bar-h`; `Devkit.select` (the one select bar: `done`, actions with `keep`, More rows with
`free`); `Devkit.band({…, under, dir})` (Done ✓ last; `under` = at an element's foot); `Devkit.sideOpen()`,
`html[data-dk-side]`, `--dk-side-open`, event `devkit:side`; `Devkit.rows(box, {items, draw, edit, remove, editLabel,
removeLabel, adds, empty}) → {el, set, items}`; `Devkit.keybar(…, {buttons: [{…, word}], moreWord})`;
`Devkit.steps` (`data-choice`, *Step n · title*, `dk-first`); `Devkit.shelfHead({title, add, tools, chips, place})`,
`Devkit.addDoor(el, {phone, wide, name})`, `Devkit.chips`; the send sheet's `book-build` `what: html` line.

**Tests added.** `tests/lib/kitmark.mjs` (the namespace); app-pages and app-sheets walk every app
page in every form for one bar in one row, a named ←, whole h1s, the ⚙ sheet's place and its *Explain the buttons*,
the contents as a sheet; exercises-app-deck (study and cram card on the screen, A2–A6); app-edit (band, side, rows,
the ⚙ and chunk sheets at once, computer); `tests/smart/page/kit.mjs` (side sheet, rows, band order); app_add and app_jobs (E1–E3);
studio-app-editor (F1–F5); app_settings (D3, D4, H1–H3); sync-holds-shelves (C5, D1, D2, I); unit tests
`test_app_shelves_review.py`, `test_appadd.py`, `settings-app.py`, `app-drafts.py`.

**Found in the integration, mended.** The ⚙ sheet's margin (lane D) and a kit side sheet's padding (lane E) added up
when both were open; *Explain the buttons*' band said *✓ Done* (now *Done ✓* like every band); lane D's checks tapped
the page's `#toc`, which lane C's bar hides behind its ☰; the note page's unit tests read the app mode's kit tags
inside an inline script as tags it loads (red before the review too); a drive script lacked its licence line;
the test of what a device holds opened the ⚙ after a fixed wait and, on a busy computer, before the device had answered what it
holds, so the *On this device* group was not there yet (the red of "the five forms", already red on 445382e): it now
waits for the group; the exercises' test did not fill 3D's `APP_EDIT_HEAD`/`APP_EDIT_FOOT` and the words' (now `tests/smart/page/languages-strip.mjs`)
answered scripts `lib/parseh.js` has learnt to load with its HTML page (both red on 445382e too).

**Mended after four verifiers drove the build (2026-11-28).** Their 32 reports (P1–P12, T1–T10, LT1–LT10) all
reproduced; each is mended, with a check in the suite of its surface (after shots in `after/mend/`):

* **Side sheets and the column (P1, LT4, T6, T8, LT5; decision 5).** A page's own side sheet carries
  `data-dk-side-sheet` in the app mode — the ⚙ sheet (`lib/pagesettings.js`) and a book's contents
  (`lib/mobilereader.js`) — and the kit counts it as one of its side sheets (`html[data-dk-side]`,
  `--dk-side-open`), so the reader's column narrows beside it on short too (a phone sideways), not only on a tablet;
  `lib/mobile.css`'s own margin for the ⚙ sheet is gone (one rule, `lib/appmedia.css`, narrows for every sheet). The
  ⚙ sheet on short is half the width, at least 340 (its rule had been outweighed: it was 400). The contents takes the
  kit's side width (400–480; half on short) instead of 520. The player narrows beside a side sheet on medium and wide;
  side by side, the video's column and the transcript share what is left (half each at most). On a phone held
  sideways the player is **not** narrowed — half of 422 px each was a 211-px video beside a 211-px transcript — so
  the ⚙ sheet lies over the transcript there, as before.
* **T2.** The floating ✎ is not drawn while the ⚙ sheet, a side sheet or the contents is open.
* **LT1, LT2.** The contents gives the focus back to ☰ when it closes (back or ✕); a chunk's sheet gives it back to
  the chunk (the ✎ that opened it is gone with its mark).
* **P2.** A band `under` an element makes its own room: a spacer as tall as the band, in the page's flow after that
  element (`.dk-band-room`), so a document's *☰ Contents* and ⋯, a deck's first lines and a book's first heading move
  down beside the band and can be tapped (and explained).
* **P4, T5, P5.** ⛶ is the player's second page action, in the bar's row before ✎ (sideways only, as before); the
  header is one row again and the edit band is the bar's height (58, was 97–105).
* **P9.** The shelves, *Review later*, the licences and *Not on this device* mount a gear of their own from
  `lib/appbar.js` (Zoom, Colours, *The guide to this page*, *Explain the buttons*), so their bar ends with ⚙. The hub
  keeps its brand and no ⚙.
* **The Words door (a0.8.0 UX review, finding 1; the owner's decision 1 of 2026-12-05).** No page under the bar keeps
  its own Parseh bar (the logo and the theme button): `lib/appbar.css` puts away `body > .parseh-bar`,
  `header.m-topbar` and `header.topbar` on every page the bar draws, the reader's and the player's header (the bar's
  home) apart. The Words door's pages say their title at once: *Words* on the door, *Words · Italian* on a pair, a word
  and studying; they get the shelves' gear (Zoom, Colours), so the theme is one tap away there as it is in Settings →
  Languages and look. Studying words, the head row under the bar drops its ‹ and its title and keeps the counts, at
  its end, as a deck's study page does. `tests/smart/page/app-pages.mjs` walks every bar page for a second bar, a theme button
  or a second way back.
* **P8, T9, LT9.** *Not on this device* (`lib/appframe.py`) draws no header of its own; `<html data-app-absent>`
  gives it the app bar (← *Back to the hub* · its title · ⚙).
* **P7.** `Devkit.bar(…).setBig(el)`: Settings' bar title is drawn once the list's h1, or a section's h2, has gone
  under the bar.
* **T1.** Studying sideways, the answer rail starts under the bar (its *Skip* was under the bar's title).
* **P3, T7, LT6, P12.** A card's head buttons (*Hide transliterations*, *⤢ Enlarge*, ✎, + to a deck, the drag switch)
  and a one-letter choice are 48 px in the app mode; a subparagraph's number and the player's time of a line take
  `--dim` (≥ 4.5 : 1 in the three themes; they were `--faint`, 2.3–3.1) and the time is 48 px. The card's head
  buttons reach 12 px into the card's padding above and below (`margin-block: -12px`), so the card is no taller than
  before (a taller card pushed the next one's first line off a tablet held sideways). A note's pill in a book's seam
  (`.gap .mark`, 66 × 21) is 48 px too, found by the new walk at font 1.
* **T3.** The select bar on medium and wide is as wide as its one row (`width: max-content`, up to the window less
  32): on a tablet upright the deck's bar is *Done · count · Cram · Move… · Delete… · More* in one row.
* **T4.** The library's h1 is made once, by whichever of `lib/appshelf.js` and `lib/appbar.js` comes first.
* **P6, LT10.** The deck page's first line is *5 exercises · 0 learnt*; new, learning and due are said once, on the
  next line (*To study now: …*), in A3's words.
* **P10.** The document's ⋯ sheet lists its entries (*↩ Linked from*, *Make a copy*, *✎ Edit*, *PDF…*) as rows of its
  body (`dk-menu`), not as buttons at the foot of an empty body.
* **P11.** A language whose own name is its English one is named once (*English*, not *English · English*).
* **LT3.** In sepia the studio's quiet grey (`--chrome-mut` #7a7057, 3.91 : 1) is #655c4a everywhere since a0.8.8 (it was #6f6653, 4.52, in the app mode only),
  and the kit's `--dk-dim` on the studio's pages prefers `--graytx`.
* **LT7.** The checked theme chip in Settings takes the theme's ink on its accent (`--accent-fg`; 7.77 : 1 in dark).

`tests/smart/page/app-pages.mjs` now walks every tap area at font 1 and zoom 100 % too (it walked them only at font 2 and zoom
200 %, where the card's buttons had grown past 48), adds the pages *studying*, *the player* and *Not on this device*,
and checks the bar's title not said twice, ⛶ in the bar, ⚙ on the shelves, the column beside the ⚙ sheet and the
contents, the focus back on ☰, the band's room and the study rail.

**Not done.** The kit rules for the
shelf title and chips outweigh the studio's own with `:root:root` and doubled classes rather than removing those
studio rules in the app mode; a Persian line that ends in English still shows its trailing punctuation by the
browser's own bidi; the *Reading help* row in Settings' list has no line under its name; no What's new entry (the
app mode has none yet). Red before the review and left: `tests/smart/page/studio-prompt.mjs` (the studio run alone answers 404
for `/lib/appbridge.js`, which its templates have loaded on every page since 2B).

## As built (a0.7.2)

**Adding a YouTube video.** In the transcript step, **Get YouTube’s subtitles** reads the tracks
from the video’s public player on the device itself. It fills the selected language’s first
person-made track, or an automatic one if that is what YouTube has. The track selector identifies
automatic captions. Use the selector to choose another original track. If no track matches the
language, the person chooses before Parseh replaces anything. Pasting, opening a subtitle file
and sending a job to a computer remain available. A changed player response, empty track, refusal
or timeout is reported beside the control. Edits to the fetched lines carry the surviving word
times with them. The computer’s add page has the same controls.

The public watch page for Google Developers’ *Google I/O 2011: The YouTube Caption API, Speech
Recognition, and WebVTT captions for HTML5* listed two English tracks on 29 November 2026.
Its signed web track URLs returned empty HTTP 200 responses. The public Android player’s signed
`timedtext` addresses returned srv3 XML. The finished reader retrieved 1,369 manual lines
and 1,499 automatic lines. Its timing file has 10,545 starts from YouTube and 12 inferred
starts inside multiword segments. The network-free tests replay short excerpts
and drive both pages, including the five device forms, Persian and Japanese, and the final
`wordtimes.json` on the shelf. [Video](https://www.youtube.com/watch?v=tua3DdacgOo)

**Starting and syncing.** The hub paints its doors immediately. The tags and counts fill in as
they arrive. A reader’s summary is reused until the file changes. The background scan gives the first
page time to load. Requesting a sync starts the scan immediately. It yields between batches. The app hub and **Your computers**
show what sync is doing, the shelf title, item count, file bytes and resumption. The same progress
is visible in the computer’s **Settings → Devices**. On a fresh app install, the first
HTML response supplies sepia. An existing choice supplies its own colour on that first frame.
The page’s preferences request records the default for sync. The server also records it after
startup for a visit with JavaScript disabled. Both check the saved choice under the
preferences lock, so a preference changed or received in the meantime wins. **Colours**
still offers *Follow the system*.

**Sync time (W2, "never slower").** The launcher's seeded device was paired with its partner computer
(`tests/lib/applaunch.mjs`, `tree: 'seeded'`, `partner: true`), told **Sync now**, and timed from pairing until
the device was idle with its send's summary written; then five more syncs with nothing new were timed.
Every launch ran alone under the test lock on the same Linux host, the versions alternating, on 30 November 2026.

| Version | First sync (20–21 shelf items sent), median (range) | Nothing new, median of all |
|---|---:|---:|
| main `8ae258f` (a0.7.1 + "Open a0.7.2"), 6 launches | 17.5 s (16.1–20.1) | 1.1 s |
| a0.7.2 integration `2ad3cf0`, 6 launches | 18.1 s (15.9–19.3) | 0.85 s |
| a0.7.2 with the review's sync fixes, 12 launches | 19.1 s (17.0–22.3) | 1.0 s |

The ranges overlap and the spread of one version is larger than the gap between the medians. A
copy of the final version with the old scan joining put back took 19.3–21.4 s in the same session,
so the follow-up scan is not the cost. A sync with nothing new is no slower than in a0.7.1. The first
sync's median is 1.5 s (9 %) above main's; these three samples per pair cannot tell that from the host.

The startup benchmark seeds 50 books with built readers, 50 videos, 50 documents and 50 decks.
It drives the real computer pages and the launcher on the same host. The hub gets its counts from
`GET /__hub/counts`, and the books’ shelf gets the reader summaries from `GET /books/__glossing`.
Reading a large reader stops at the end of its META block. Parseh keeps the result in memory
and, for large readers, in the installation’s disposable `.cache/reader-meta/` directory.
Each cache record belongs to a reader path. File identity, size and nanosecond timestamps
invalidate it when the reader changes or is replaced. The indexer and the server reuse it
across launches.

| Surface | Start to first doors | Hub | Books | Videos |
|---|---:|---:|---:|---:|
| Computer | 431 → 279 ms | 65 → 2 ms | 2 → 2 ms | 30 → 28 ms |
| Launcher device | 2,203 → 1,419 ms | 72 → 21 ms | 68 → 28 ms | 33 → 33 ms |

Each pair gives the opening revision and the final integration. The versions alternated under
one test lock on the same Linux host. Five freshly seeded launches per version measured process
start to the first visible door. Fifteen visits per page measured document time to first byte,
including the first visit. The first device hub request alone fell from a median 64 to 2 ms.

Device launches ranged from 1,454 to 3,381 ms before and 839 to 5,645 ms after. The median
time to the launcher’s ready browser context, including server startup and the readiness poll,
was 1,966 → 1,262 ms. In the slowest final launch, 5,485 ms elapsed before the browser
navigated. Its first books visit took 766 ms. The other 14 device books visits took 18–33 ms.
All 15 final device hub requests took 2–31 ms. The first hub door and the first book kept
their exact position and height when the counts arrived on both the computer and the launcher.

The earlier five-launch cohorts show how sensitive the launcher was to the host and to the
work done before the first page. Times are medians with minimum and maximum in parentheses.

| Device launch cohort | Opening revision, ms | Integration at that stage, ms |
|---|---:|---:|
| Before moving the reader cache out of book folders | 3,829 (1,433–23,166) | 2,039 (1,507–2,813) |
| External reader cache with the original reminder and palette reads | 2,327 (1,923–7,812) | 3,170 (1,677–3,537) |
| Reminder and default palette persistence moved off the first page | 2,098 (1,836–2,751) | 1,110 (1,095–4,777) |

The external-cache cohort’s first device hub request took a median 575 ms. A traced request
spent 583 ms waiting for sync’s new TLS identity. A second trace found a 429 ms SQLite schema
wait and a 178 ms write of the initial palette. The hub now reads committed change history,
shows a known backup warning immediately and refreshes it when the inventory finishes.
In the third cohort,
four immediate device hub revisits took 151–861 ms, and the computer’s books median was
1 → 20 ms. A traced reload waited 75 ms during a 244 ms preferences write. On POSIX, HTML headers
now read the last atomically committed preferences file. The palette cache includes its path,
file identity and timestamps. In a repeat trace, three hub requests took 0.89, 1.52 and
0.83 ms on the server while the default palette took 240 ms to write.

The original step-by-step measurements used one cold launch per stage and three visits per surface.
The entries give milliseconds in the order **start / hub / books / videos**.

| Last change included | Computer | Launcher device |
|---|---:|---:|
| Initial baseline | 450 / 65 / 15 / 31 | 1,931 / 74 / 73 / 41 |
| Cheap readiness request | 448 / 65 / 1 / 35 | 2,592 / 72 / 68 / 38 |
| Counts requested after the page | 317 / 2 / 1 / 30 | 1,968 / 2 / 32 / 41 |
| Scan waits and yields | 282 / 2 / 17 / 33 | 2,459 / 24 / 26 / 29 |
| Reader META reused | 278 / 1 / 1 / 30 | 1,420 / 2 / 16 / 28 |
| Housekeeping deferred | 285 / 1 / 1 / 26 | 1,418 / 2 / 27 / 31 |

**What the Android validation found.** The launcher reproduced the lost selection, silent completions,
missing receipt and incorrect About text independently of Android. The page regressions are exercised
in `tests/app_android_findings.mjs`, `tests/app_jobs.mjs` and `tests/app_settings.mjs`.

1. A visibility-triggered draft restore could overwrite a Markdown file while its upload was in
   flight. The add flow records the selection as an edit when the picker returns. The same timing
   matters for a picked subtitle that is still being read.
2. A finished job could be acknowledged even when the bridge returned `{shown:false}`. The
   foreground page shows the result and a link in a dismissible kit notice before acknowledging it. The notices never
   lie over what is open (a0.8.8): while they would cover a dialog, a sheet, a panel or a button that closes one, they
   wait unseen, unacknowledged, and come when it is closed (`lib/devkit.js` `railCovers`; `tests/app_notices.mjs`).
   Opening that link is the person’s choice. It leaves an active editor and its draft in place.
3. Review later retains the per-file result of a share for two minutes, including duplicate counts
   and refusals. Whichever page or startup pass consumed the file, the share receiver can still
   match the receipt by the unique name it wrote.
4. A successful submission dispatches `parseh:job-sent` with the job’s id and kind. The shell
   can use the first event to request notification permission.
5. A fresh Books page and a retained one now both present unseen job results. The Activity pill
   by itself did not tell the person what had finished or where to find it. The pill's brief
   *Done* is meant to differ: it marks an end that happened while the page was open, as on the
   computer, so a page opened later shows none. Only the notice must match on every page, and
   the check drives both a retained page whose job ends while it is open and one opened later.
6. A device build that cannot read a HEIC image suggests a JPEG. If the Chinese word analyzer
   is unavailable it offers hand division. Both messages describe actions available on the device.
7. The Android shell recorded a foreground low-memory kill at 535 MiB RSS on a 2.5 GB emulator.
   For the release model, host peak RSS was 409,224 KiB with the segmenter and pinyin alone and
   410,316 KiB through Parseh. The seeded launcher grew from 85,900 to 467,336 KiB across two
   requests for 学习中文 (xuéxí zhōngwén), loading one model. Development builds also include optional
   part-of-speech weights. Requesting word division used to load those weights and discard the tags.
   The same direct Parseh proposal fell from 476,948 to 410,100 KiB after deferring the tagger.
   Asking explicitly for parts of speech then reached 476,916 KiB and returned the verb and noun tags.
   With the development weights installed, the launcher's peak fell from 534,204 to 467,948 KiB
   (64.7 MiB saved). Both proposals returned the same words and pinyin, and the second request did
   not increase the peak. These are host process measurements. The Android report records the
   emulator’s own RSS and kill. In the release build Parseh loads one model once and segments one
   chunk at a time, so the remaining ~400 MiB peak is spacy-pkuseg’s own, and running on a device
   short of memory is the shell’s matter.
   [Android embedding report](https://github.com/parseh-io/Parseh-android/blob/android-a0.7.1-2/docs/embedding.md)
8. **About** identifies a real shell version such as `a0.7.1 (1)` as **The Android app**. Only
   the exact bridge value `launcher` identifies a test window. An empty version identifies a browser.

Build 1 was published with a waiver for the Markdown race. The same race then blocked build 2’s
release checks. All four tagged Android screen-lock tests passed on the pinned a0.7.1 engine.
The shell owns its foreground service and warm return. Hosted-emulator YouTube embedded playback
also remains the Android project’s investigation. [Android validation](https://github.com/parseh-io/Parseh-android/blob/785a649961a796ba4bbda8192e82560e31c6c0a2/docs/validation.md) · [Tagged screen-lock checks](https://github.com/parseh-io/Parseh-android/blob/785a649961a796ba4bbda8192e82560e31c6c0a2/docs/screen-lock.md#tagged-candidate)

## No Nastaliq in the app (a0.7.3)

Measured on another device in the app (a0.7.2), a page that had to shape Noto Nastaliq Urdu again held its renderer
for about 15 s: taps, back and home waited behind it. Two changes, the second the owner's decision (2026-12-01:
"simply never render level 4 on app-mode, the setting does not appear in app-mode, it does not influence and syncs
with the settings on the computer regarding the visualisation of level 4 on the computer"):

* **The interface's own Persian words are already shaped**, everywhere, computer included: the پ of the home links,
  the brand پارسه and the hubs' doors are one glyph each of `lib/fonts/ParsehNastaliqWords.woff2`, drawn by
  `lib/nastaliqwords.py` from Chromium's shaping of the same font. Their look does not change (same metrics, the
  same glyphs in the same places; `tests/nastaliq_words.mjs` part A).
* **In the app, no Nastaliq at all** (`lib/parseh.css`, `html[data-app]`): Persian's alternate face is its main face
  there (`--tl-alt-fa`), so a shelf's Persian titles, a document's `{tl font=nastaliq}` and a video's title are set
  in Vazirmatn; and a Persian reader has **no fourth level**: the `.p4` lines and their button are not drawn, and the
  gear leaves the level out (`lib/gear-reader.js`, `appDrops`: a font level whose face is `nastaliq`, or Persian's
  for a reader built before the face was carried). Built readers follow without a rebuild: both files are live.
* **What is kept is left alone.** The levels are layers, each shown or hidden on its own (`body.noN`, kept per
  device in `bk_noN`), not one chosen value: a fourth level kept as shown has no effect in the app, the other levels
  show as they are set (the third, **Plain**, as before), and `bk_no4` is never written there. The levels shown do
  not travel in a sync (`lib/prefs.py` `KEYS`); a level's NAME does (`bk_lvl:fa:alt`), untouched. So the computer
  keeps its own fourth level whatever the app does (`tests/nastaliq_words.mjs` part E).
* **Nothing fetches the face in the app**: no page draws in it, and the app has no service worker (`lib/appbridge.js`
  unregisters one), so `lib/offline.py`'s lists, which do name it for a browser on another device, are not asked
  for. The computer is unchanged: its readers keep their fourth level and their Nastaliq.

## The vocabulary list's door (a0.8.5)

The list (`lib/vocab.js`) was on every reader's and player's page in the app and nothing opened it: its row was in
the ⚙ sheet's *Interface* group, which the app mode does not draw, and the header's door is not on the app's bar.
The row *Vocabulary* is now FIRST IN THE SHEET'S FIRST THEME — *Levels & reading* in a reader, *Watching & reading*
in a player — in the app and on a phone in a browser alike (a computer's gear has it there too). It opens the list
as a sheet from the foot; a tap on a word takes the sheet down and lights the place; no cards (as on a phone). The
list is read from what the page holds, so it opens in a book or a video the device holds with no computer to ask.

**No door on the app's bar, on a tablet either.** The bar is the review's decision 1 (2026-11-27): ← · title · at
most two page actions · ⚙, and the reader's two are ☰ and ✎. A third would undo that decision, so the door is the
sheet's row in every form. Held by `tests/smart/page/reader-vocab.mjs`: phone, phone sideways, tablet, tablet sideways, split
screen, light and dark, by a finger.

