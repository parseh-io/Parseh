# Smart tests

A check lives at the lowest place that can see its fault.

| kind | where | what it has | what it is for |
|---|---|---|---|
| **A, the function** | `fn/*.py`, `fn/*.mjs` | Parseh's own functions, called; a folder in memory; a clock that stands | what a rule says: which word comes next, what an answer is worth, what a job's card says, what a route answers |
| **B, the page alone** | `page/*.mjs`, on a scene of `scenes/*.py` | a real page in a real browser, answered by the server's real handler with no server; the page's clock and the server's move together, when the test says | what is on the screen, where, how large; what a press, a key, a turn of the device changes |
| **C, the journey** | `journey/*.mjs` | a real server and a real browser | only what the joining of real parts can show: the server killed, a device that goes silent, a service worker, two computers |

```bash
python3 tests/smart/run.py
```

runs every A and B. Words after it name files (`words`, `kit`), `--only "part of a test's name"` one test, `-v` says the
green checks too, `--journeys` adds the journeys, `--record file.json` keeps what was said and how long it took.

## Why a red means that Parseh is wrong

- **No test of A or B waits.** The clocks stand. `t.move(ms)` moves them, and what falls due in between has run, in its
  order, when it returns; `t.settle()` moves them until the page stands still. After a press the page is settled already.
  A computer ten times slower gives the same answers later.
- **No answer is typed.** What a page is answered comes from `serve.Handler` itself, over a tree of the test's own. A page
  and a server that no longer agree are red, and nobody keeps a list of answers.
- **Nothing is shared.** Each test has a context of the browser, a process and a folder of its own. There is no port.
- **The lint** (`lint.py`, at the start of every run) refuses in A and B: a server, a program, the network, a sleep or a wait
  in JavaScript, the real clock, an answer written by hand, chance, a check whose list may be empty. No line can switch it
  off. **The guard** (`fn.py`) refuses the same while the test runs, whoever asks, Parseh's own code included.
  It refuses BEFORE anything starts.  Where Parseh is made to go on without the program (openssl, the Books page written anew), it says so in a
  line that begins with `!!` and holds "the tests' guard refused …": in a green run that line is expected, and no fault.
- There is **no second try, no list of known reds and no longer limit**. The one real-time stop (30 s for the browser to do
  what it was told, 120 s of the processor's time for a process) ends what would never end, and says what was missing.

### And a journey's red, on a computer with much to do

A journey runs in real time, so the computer's load reaches it. What keeps its red to Parseh's own faults:

- **It goes only where a person can go**: `t.open`, `t.press`, no state written into the browser's stores by hand. A state
  no person can bring about is a state Parseh may well be wrong in.
- **It presses only a page at rest** (`t.press` waits for it): loaded, and everything it asked answered. Pressed earlier,
  which came first, the press or a late answer, would be the load's to say.
- **It waits for a state, never for a time**, and between two steps it asks nothing about how long something took.
- **A red says what was going on**: what the page shows and keeps, its last 60 requests and answers with their seconds, what
  the server printed. A page that waits for nothing and stands in the wrong place is Parseh's fault; a request that never
  came back says which.

**The limit, plainly**: each wait ends after 30 seconds of real time. A computer that gives the server or the browser no
turn for 30 seconds makes a journey red with nothing wrong in Parseh, and nothing here can prevent it: the trace then
shows requests going out and coming back slowly. A and B have no such limit. So a journey asks little, and whatever A or B can see
is not asked in one.

## Each check can fail

A check is written so that it can fail: it names what a person would meet. No lane writes a fault for each check, and
`--prove` and `--find` are asked of nobody: they are for whoever puts the lanes together, over the merged files.

    python3 tests/smart/run.py --prove words            each fault of faults/*words*.json put into Parseh: its checks must go red
    python3 tests/smart/run.py --prove words --find 5   and one looked for, for each check that has none

The files on the disk are not touched. A fault that makes the page or the server fall down is not counted.

## Several at once

**There is no lock.** Any number of lanes run what they like when they like. A run uses two browsers, up to eight pages, and
one process for each page and each file of functions, all of which end with it: few enough for eight runs on one computer.
Each is slower for the others. The only limits of the wall's are stops for what never comes (30 s for one word of the browser,
30 s for a thread that never rests), not waits for something to be done in time. A run says every half a minute how far it is. A test that
stands still for a minute and a half, with nothing asked and nothing answered, is red and says what it asked last.

What a run must have for itself is its checkout: a file changed while it runs is a red of a journey's, and an old suite that
builds readers writes `books/index.html`.

**Shared lists.** A lane that takes a suite away leaves `tiers_table.py`, `lib/tiers.json` and `baseline/` alone, and keeps
its own list of dropped checks. Whoever puts the lanes together runs `python3 tests/smart/run.py --rows <lane's list> ...`. A lane
may change lines outside `tests/` that only name a deleted file (a comment in `lib/`, a line of `docs/`): the name and the
command only, in a commit of their own.

## The whole check

    python3 tests/smart/run.py --all

The lint, the functions, the pages, the plain Python modules, the old suites that are still there, the journeys, and one
summary at the end: how many checks of each kind, what was red, how long, and a line `NOT RUN HERE: which: why` for what this
computer could not be asked (no translator, no dictionary, no WebKit). A word chooses among all of them by name, as ever, and one
that names nothing ends the run red before it starts. `--modules`, `--old` and `--journeys` are the parts.

The plain modules, `tests/test_*.py`, are run as they are by their own runner (`tests/run.py`), and its record is read
(`modules.py`): those of its tiers gate, full and installed at once, those that ask for a time after them, one at a time.

Each part says what was red in it, and its line, as it ends; a part that breaks is a red, and the others go on. With `--record FILE`,
`FILE.lines` has what each test said as soon as it said it, so a run that dies has still told what it had asked.

**What is installed.** Nothing has to be. The dictionaries' entries and the programs' answers that tests ask are in the repository
(`tests/small`, `tests/smallparts.py`). `PARSEH_TEST_STORE=FOLDER` names the few real programs that are asked whether they start
(`python3 tests/laystore.py FOLDER` fetches them on any computer; `tests/README.md`, *What is installed*): they are only read, through links, and a file
of them written meanwhile is a red. Without it each says what it wanted, as NOT RUN HERE, and the last line counts them. The functions and
the pages play in a process of their own: the clock of the tests is never in the one that waits for the rest.

A run takes half the processors that are free when it starts (2 to 8 tests at once; `--at-once N` says otherwise). Ended in
any way, also by `kill -9`, it takes all it started with it.

## An old suite on this clock

    deno run -A --preload tests/smart/under.mjs tests/words_sets.mjs

Not a line of the suite changes. Its own `Date` and `setTimeout`, its pages and the server it starts read one clock, which
goes on only when all of them wait (`under.mjs` says how, `under.py` is the half in the server). So a limit in it is of this
clock, and a slow computer runs none down. Servers, ports and folders are the real ones. `PARSEH_UNDER_TELL=1` says what the
clock cost. Not on this clock: a program that Parseh starts and that sleeps by itself, a service worker's own timers.
A finger that drags comes to a stand before it is lifted (`stillFor` in `stage.mjs`): no swipe rolls on by itself here.
One that stands still for a minute (no step, nobody at work) says who is waited for, and is red.

**`carries.txt`** is the list of those that belong to the check, a line for each: the suite's name; `real` where it must run in real
time (it runs alone then); `NAME=value` for what it finds in its environment, so that a suite can be there in two parts; `never` and why, where no run may
start it (one that installs an extension into a real Firefox): it is a line NOT RUN HERE. A
suite enters on the clock when it is green on it word for word and at most 15 s slower than without, or a tenth, the two started together. Each runs in a copy of the
checkout of its own (`riding.py`): what it writes there is nobody else's, and a change it leaves behind is a red.

## Writing one

**A function.** `fn/words.py`, `fn/kit.mjs` are examples. `t.tmp` is a folder, `t.shelf("words")` a copy of a made tree,
`t.door().get("/words/api/state?...")` a route answered with no server, `t.clock.move(86400)` a day later.
In JavaScript `script('lib/devkit.js').Devkit` is a page's script read with no page behind it.

**A page.** A scene says how things stand:

```python
@scene("words/pair", shelf="words")          # scenes/words.py
def pair(s):
    s.door()                                  # app=True: the app mode
    s.opens("/words/it-en/")

@pair.later("the pack is built")              # what the test sets going: await t.later('the pack is built')
def built(s): ...
```

and the test what is seen there:

```js
page('words: a pair', {scene: 'words/pair', form: 'phone', open: true}, async t => {
  await t.press('[data-wd-add]');                              // a finger, or a mouse on 'desk': refused where a finger would miss
  t.eq(await t.text('.wd-sheet h2'), 'Add a word', 'the sheet opens');
});
```

- Forms: `phone`, `phone-sideways`, `tablet`, `tablet-sideways`, `split`, `tablet-768`, `tablet-1133`, `tablet-mouse`, `mobile`
  (a phone's browser), `desk`. `dark: true`. `zone: 'Europe/Rome'` (UTC where nothing is said). A loop over forms names the form in the test and in the check (`phone: …`).
- Chance: `chance: 0.5`, or a list taken in its order, is what `Math.random` gives the page; `await t.chance(0.1)` changes it in the
  open page. With neither it is one sequence, the same at every run. Python's `random` starts from one seed in each test too.
- Options: `storage`, `cookies`, `allow` (permissions), `refusals` (answers of 400 and over that are meant).
- Sound and film play in the page's time (`playing.mjs`): `t.move(3000)` is three seconds of them. `t.heard()` is what was
  heard, `[[file, from, to], …]`; `t.player('#a')` where it stands. While something plays, `settle` gives the page 300 ms.
- `youtube: {ID: {length: 45}}` puts one stand-in in the place of YouTube's player (`youtube.mjs`): `t.tube.calls()`, `state()`,
  `person('pause')`; `{error: 150}` a refusal, `{script: 'away'}` or `'waits'` a YouTube that is not reached, or late.
- `const b = await t.second('/words/')` is another tab of the same browser, with all that `t` has; `t.opened()` the one a page opened.
- The clipboard: `t.copied()` is what the page copied, `t.clipboard('words')` what another program left there, `t.paste('words')` or
  a file. As in Firefox and Safari a page copies only within 5 seconds of a touch; `clipboard: 'refused'`, or `'plain'` (none but
  the older way, as over http). `t.gave()` is the files handed over, `[{name, type, text, bytes}]`; `share: 'taken'` (`taking.mjs`).
- Seeing: `text`, `texts`, `count`, `attr`, `shown`, `box`, `sideways`, `small` (under a finger's size), `see(fn)` for the rest.
- Doing: `press`, `hold`, `type`, `fill`, `key`, `choose`, `drag`, `compose` (an IME), `turn`, `keyboard`, `back`, `reload`.
- A script of Parseh's that a test runs itself (the worker's, in a page): `t.source('lib/sw.js')`, never read from the disk,
  so that `--prove` can put a fault in it (a0.8.11).
- Answers: `t.holdAnswer(/POST .*answer/)` keeps one back until `go()`; `{lose: 'before'}` or `'after'` loses it; `t.wrote(/…/)`
  is what the page sent. `t.get(path)` asks the server what is kept now.
- Every page test ends with four checks of its own: no other computer asked, no error thrown or logged, no traceback
  printed, nothing left running.
- A check is named once, says what a person would see, and its test is about one thing. **One look at a page is one look**:
  what can be read together is read together, not opened again.
- **Every language**: a scene takes the language as a value. A rule is a function's test over the eleven; a page is drawn
  once for each direction or script that changes the drawing, not eleven times.

**A stand-in** is for what is not Parseh's: `s.web((r"^https://…", b"…", seconds), …)` for the network (`web.py`), a function
of the test's in place of a model or a long build. Not for a part of Parseh another check does not cover.

- **The models** (`models.py`): `s.models.speech([(0, 2, "uno due")])`, `.analyzer({"gatti": ("gatto", "NOUN")})`,
  `.translator(fn)`, `.glossing(score=…, write=…)`, `.program("xworker.py", fn)` for any other, `.stops(name)`, `.asked`. They count as
  installed, and Parseh talks to them as it does to the real ones: only the program at the other end is a function. In a
  function's test `t.models`. `journey/models.mjs` holds each to the real one, where `PARSEH_KEPT_MODELS` names a folder that has it.
- **A second computer** (`partner.py`): `p = s.partner("Anna's", fill)`, paired already; `p.post(…)`, `p.sync()`, `p.gone()`, `p.silent()`,
  `p.back()`, `p.loses(step)`. It is a process of its own with files of its own, and the two sync by Parseh's own code; the wire alone is stood in for.

**A journey** is written last, when neither of the others can see the fault. It asks little on its way. `t.open(path)`,
`t.press(sel)`, `t.until('what is waited for', () => …)`; `journey/words.mjs` is the shortest example.
It stands on a scene, as a page test does (`scene: 'words/door'`), with a whole server behind it (`house.py`): `await t.off()`,
`t.silent()`, `t.on()` for a computer that goes away and comes back, `await t.worker()` where the page's service worker is what is
tried (`journey/away.mjs`). `engine: 'firefox'` is the same journey in the Firefox Playwright keeps; without one it is
NOT RUN HERE, unless `PARSEH_TEST_SYSTEM_FIREFOX=1` lets the tests start the computer's own, for what an engine does its own way.

## The files

`run.py` starts everything: it reads Parseh once, then each file of A and each page is a fork of it. `run.mjs` is its
browser side, `stage.mjs` the page (`page`, `t`), `playing.mjs` and `youtube.mjs` what plays in it, `taking.mjs` what it copies and gives to save, `scene.py` and `door.py` what answers it, `fn.py` and `fn.mjs` the functions,
`tree.py` where Parseh's files are for a test,
`clock.py` the time, `web.py` the network, `models.py` the models, `partner.py` another computer, `prove.py` and `broken.py` the faults, `journey.mjs`, `journeys.*` the journeys, `house.py` and `firefox.mjs` what they run on.
Their own tests are `fn/tools.py` and `page/tools.mjs`. It needs a system that can fork: Linux or macOS.
