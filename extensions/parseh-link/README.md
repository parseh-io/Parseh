# Parseh link — the Firefox extension

Links Parseh's video door, in Firefox on the computer Parseh runs on, to the video's own page on YouTube in
another tab: the video plays on YouTube's page, and Parseh's transcript follows it and drives it. The user's
side is explained in the guide, *Videos → A YouTube video beside Parseh, in Firefox*
(`html-guide/markdown/videos/firefox-link.md`); the door's side is `youtube/lib/ytlink.js` and
`lib/ytbridge.js`.

Plain JavaScript, no bundler, no minifier, no remote code: what is in this folder is what Mozilla signs.

## What is here

| File | What it does |
|---|---|
| `manifest.json` | Manifest V3, Gecko id `link@parseh.io`, a plain numeric version (`0.8.3` for a0.8.3) |
| `common.js` | the protocol's version, the four commands and the checks every message passes (loaded first everywhere) |
| `background.js` | the wire: pairs one Parseh tab with one YouTube tab, carries commands and reports between them |
| `youtube.js` | on YouTube's page: reads the video element, reports, obeys the four commands, leaves ads alone |
| `parseh.js` | on Parseh's pages at a loopback address: says hello, passes messages to and from the page |
| `access.html`, `access.js` | its own page (Preferences): whether it may read the two kinds of page, and a button to allow it |
| `sign.sh` | signs it with Mozilla for self-distribution and writes `signed/parseh-link.xpi` |
| `signed/parseh-link.xpi` | the signed file Parseh serves at `/extensions/parseh-link.xpi` (absent until signed) |

## Permissions, and why

- **No API permission at all** (`"permissions": []`): no `tabs`, no `storage`, no `webRequest`, no history.
  Which tab opened which is `tab.openerTabId`, which needs none; the pairing lives in memory.
- **`https://www.youtube.com/*`**: the content script that reads the video element of a watch page.
- **`*://localhost/*`, `*://127.0.0.1/*`, `*://[::1]/*`** (any port): the content script on Parseh's pages on
  this computer. Nothing on any other site, and a page reaching Parseh over the network is never one of them.
- **`data_collection_permissions: {"required": ["none"]}`**: it collects nothing (Mozilla's declaration).

In Manifest V3 the sites are the user's to grant and to take back. Firefox grants the ones asked for at
install, and its add-on page can withdraw them. The extension never goes on silently without them: when
access is missing at install or at Firefox's start, the background opens `access.html` with a button that
asks again; and a Parseh page's hello carries whether YouTube's pages may be read, so the door keeps its own
player and its ⚙ says why.

## The protocol

Page ⇄ content script by `window.postMessage` on the page's own origin (`{to: 'parseh-link'}` one way,
`{from: 'parseh-link'}` the other): `ask` → `hello {v: 1, version, access}`; `want {video}` → `waiting` |
`linked {opened}`; `state {s}`; `lost {why: 'closed' | 'moved'}`; `refused {cmd: 'play'}`; `cmd {c}`; `bye`.
The four commands: `play`, `pause`, `seek {t}`, `rate {r}`, each with a `seq` the YouTube side echoes as
`ack`. A report: `{video, st: unstarted|playing|paused|buffering|ended, t, d, rate, ad, ack}`; during an ad,
`t`, `d` and `rate` are null and every command is ignored.

Pairing: a Parseh tab is linked to one YouTube tab whose watch page shows its video and that no other Parseh
tab holds, preferring the tab it opened; the link ends when either tab goes or the YouTube tab moves to
another video, and is made again when a tab with the video is there. While a linked tab plays, the
background asks it for a report ten times a second (a background tab's own timers run once a second).

## Testing it

- `web-ext lint` (Mozilla's tool, run with npm or Deno, never installed into the system):
  `deno run -A npm:web-ext@10.9.0 lint -s extensions/parseh-link --ignore-files sign.sh README.md`
- `tests/parseh_link.mjs`: the extension in a real Firefox (a temporary add-on in a fresh profile, driven by
  geckodriver), against stand-in YouTube and Parseh pages and the real video door
  (`tests/firefox_webdriver.mjs` says where Firefox and geckodriver are looked for).
- `tests/youtube_tab_door.mjs`: the door with the extension announced; `tests/test_parseh_link.py`: the files.
- By hand: `about:debugging` → *This Firefox* → *Load Temporary Add-on…* → this folder's `manifest.json`.

## Signing (the owner)

Firefox installs only what Mozilla signed. The extension is self-distributed (not listed in Mozilla's store):

```sh
# once: an API key at https://addons.mozilla.org/developers/addon/api/key/
# each time: raise "version" in manifest.json (Mozilla signs a version once)
WEB_EXT_API_KEY='user:…' WEB_EXT_API_SECRET='…' extensions/parseh-link/sign.sh
git add extensions/parseh-link/signed/parseh-link.xpi extensions/parseh-link/manifest.json
git commit -m "[yt-firefox-link] Parseh link: the signed extension"
```

`sign.sh` lints, signs on the unlisted channel, refuses a file without Mozilla's signature, and copies it to
`signed/parseh-link.xpi`. The file is committed, so a release carries it (`lib/release.py` ships what is
committed), and Parseh serves it at `/extensions/parseh-link.xpi` as `application/x-xpinstall` — only when it
is there, signed and of this extension (`lib/linkext.py`); otherwise that address is a 404 and nothing offers
an install.

## Later, for Chrome

The scripts use `browser` or `chrome`, whichever is there, and nothing Firefox-only but
`browser_specific_settings` and `background.scripts` (Chrome wants a `service_worker`). No Chrome version is
built or shipped.
