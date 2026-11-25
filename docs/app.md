# Parseh as an app: the app mode, the bridge, the launcher

An Android app is coming (its own repository, built after a0.7.1). It carries its own Python, starts Parseh's
server inside the app on `127.0.0.1`, and shows the mobile pages in a WebView, on phones and tablets. Everything
the app needs from Parseh is built in this repository and seen working here, on a computer, through an internal
launcher. This page says how the app mode is switched on, what the bridge between the page and the app is, and how
to run the launcher.

## The switch

The app mode is a state the server is started in; nothing else turns it on. The app sets four environment variables
before it starts the server, and `lib/appmode.py` reads them once, at start (`on()`, `platform()`, `key()`,
`device_id()`; nothing else reads them). Nothing is written to disk, so nothing stale survives.

| variable | meaning |
|---|---|
| `PARSEH_APP` | the platform, e.g. `android`. Set and not empty: the app mode is on. Unset or empty: off, exactly a0.7.0. |
| `PARSEH_APP_KEY` | the launch key, 32 characters at the least. Required when `PARSEH_APP` is set: the server refuses to start without it. |
| `PARSEH_APP_DEVICE` | the device's identity, as the app gives it (`ParsehApp.deviceId()`), for the fingerprint by which sync tells a copied install. |
| `PARSEH_APP_PORT` | the port, if the app chooses one; otherwise serve.py's usual port argument. |

In the app mode the server sets the cookie `parseh_app=<platform>` on every answer, and the pages carry
`<html data-app="android">` before the first paint. The launch key travels as the cookie `parseh_app_key=<key>`,
which the app puts into its WebView before the first page: a request without the right key is refused (403, one line,
nothing read). With the app mode off nothing changes: the phone's browser on a computer and the installed web app
work as in a0.7.0. The server's side of the switch is described in `docs/network.md`.

## The bridge

<!-- lane 2B: window.ParsehApp, the page's side (ParsehPage.onBack, onResume, ...), and what each call answers. -->

To be written by 2B. Until then, the launcher's stand-in (`tests/app_bridge.js`) is the working definition:
`scanCode()`, `pickFile(accept, multiple)`, `save(name, mime, bytes)`, `share(name, mime, bytes, text)`,
`notify(title, text, link)`, `backgroundSync()`, `setBackgroundSync("hourly-wifi" | "hourly-any" | "open-only")`,
`deviceId()` and `version()`; and, the other way, the app calls `ParsehPage.onBack()` (true when the page took it)
and `ParsehPage.onResume()` when the page has them.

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

That starts a **device**: Parseh's server in the app mode (the four variables above, a random key, an identity the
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

The suites use the same setup without the window (`tests/applaunch.mjs`):

```js
import { startDevice } from './applaunch.mjs';
const dev = await startDevice({form: 'phone', tree: 'seeded', partner: false, limits: true, headless: true});
await dev.open('/m/books/');
await dev.turn('phone-sideways');
await dev.keyboard(true);
// dev.page, dev.calls, dev.limitsLog(), dev.queueFiles([...]) for pickFile, dev.paste(payload) for scanCode, ...
await dev.close();
```

`tests/app_launcher.mjs` is the launcher's own test: a device in each form, the hub, a screenshot, the bridge's
stand-in, a turn without a reload, the keyboard, the insets, and the limits refusing a Python subprocess on a real
path of the server.
