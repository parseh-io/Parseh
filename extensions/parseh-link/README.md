# Parseh link — the Firefox extension

Links Parseh's video door, in Firefox on the computer Parseh runs on, to the video's own page on YouTube in
another tab: the video plays on YouTube's page, and Parseh's transcript follows it and drives it. The user's
side is explained in the guide, *Videos → A YouTube video beside Parseh, in Firefox*
(`html-guide/markdown/videos/firefox-link.md`); the door's side is `youtube/lib/ytlink.js` and
`lib/ytbridge.js`.

Since a0.8.7 it also reads, once, a page of the Dehkhoda dictionary (`https://dehkhoda.ut.ac.ir/*`) that
Parseh's Dictionary door opened in a new tab on the person's press, and hands its text to that Parseh page
(see *A dictionary page the Dictionary door opened* below; the door's side is `docs/dictionary.md`).

It reads and talks to three kinds of tab and nothing else: Parseh's own pages on this computer, the video's page
on YouTube, and a dictionary page that Parseh's Dictionary door opened.

Plain JavaScript, no bundler, no minifier, no remote code: what is in this folder is what Mozilla signs.

## What is here

| File | What it does |
|---|---|
| `manifest.json` | Manifest V3, Gecko id `link@parseh.io`, a plain numeric version (`0.8.7.1` for a0.8.7: 0.8.7 and its mend) |
| `common.js` | the protocol's version, the four commands and the checks every message passes (loaded first everywhere) |
| `sites.js` | the dictionary sites it may read, as data (one row: Dehkhoda), and the one reading of such a page |
| `background.js` | the wire: pairs one Parseh tab with one YouTube tab, carries commands and reports between them; opens the dictionary tab a press asks for and carries its one reading back |
| `dict.js` | on a dictionary site's page: reads it once, only if it is the page the door opened, and stops |
| `youtube.js` | on YouTube's page: reads the video element, reports, obeys the four commands, leaves ads alone |
| `parseh.js` | on Parseh's pages at a loopback address: says hello, passes messages to and from the page |
| `access.html`, `access.js` | its own page (Preferences): whether it may read the pages it works with, and a button to allow them |
| `sign.sh` | signs it with Mozilla for self-distribution and writes `signed/parseh-link.xpi` |
| `signed/parseh-link.xpi` | the signed file Parseh serves at `/extensions/parseh-link.xpi` (absent until signed) |

## Permissions, and why

- **No API permission at all** (`"permissions": []`): no `tabs`, no `storage`, no `webRequest`, no history.
  Which tab opened which is `tab.openerTabId`, which needs none; the pairing lives in memory.
- **`https://www.youtube.com/*`**: the content script that reads the video element of a watch page.
- **`https://dehkhoda.ut.ac.ir/*`** (a0.8.7): the content script that reads a dictionary page the Dictionary
  door opened. No `tabs` permission is needed to open it (`tabs.create`) or to hear it closed
  (`tabs.onRemoved`), and no `cookies` permission is asked.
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

Since a0.8.7 the hello also carries `dict: {v: 1, sites: ['dehkhoda'], access}`. A page that hears no hello has
no extension; a hello without `dict`, or without the site in `sites`, comes from an older extension (the door
offers the update, as the video door does); `access: false` means Firefox took away the access to the site.

Pairing: a Parseh tab is linked to one YouTube tab whose watch page shows its video and that no other Parseh
tab holds, preferring the tab it opened; the link ends when either tab goes or the YouTube tab moves to
another video, and is made again when a tab with the video is there. While a linked tab plays, the
background asks it for a report ten times a second (a background tab's own timers run once a second).

## A dictionary page the Dictionary door opened (a0.8.7)

The owner's choice of 2026-12-25: the Dehkhoda dictionary of the University of Tehran is read one word at a
time from the site's own page, in the person's own Firefox. A program cannot read that site: it answers a
program with a browser check, which a person's browser passes, by itself or with the person's press.

- **The press.** The door sends `lookup {site: 'dehkhoda', word, id}` inside the handler of the person's press.
  `parseh.js` passes it on only while the page has that press (`navigator.userActivation.isActive`), else
  `dict-refused {why: 'press'}`; the other refusals are `site`, `word`, `access` and `open` (Firefox would
  not open the tab). `id` is the door's: up to 64 of `[A-Za-z0-9_.:-]`.
- **One page.** The background builds the one address from the table's row,
  `https://dehkhoda.ut.ac.ir/en/dictionary/` + the word percent-encoded (1 to 64 characters, no control
  character), opens it with `tabs.create` next to the Parseh tab (`openerTabId`), keeps the new tab's id and
  says `dict-opened {id, url}`. A newer press from the same Parseh tab forgets the older tab
  (`dict-lost {why: 'replaced'}`).
- **Only that tab, only that page.** `dict.js` runs on every page of the site, but reads nothing until the
  background says `read`. The background says it only to a tab it opened for the door, on the page it asked
  for (the same origin and path; a query or a fragment the site adds is allowed). A Dehkhoda tab the person
  opened is never read. Another page of the site in that tab is not read either; the door is told
  `dict-waiting`.
- **Once.** On `read`, `dict.js` waits until the page is an entry page or the "No results found." page
  (`absent`). A
  browser check or a page still loading is neither, and is said as `dict-waiting {why: 'check'}`. It then reads
  the page once, hands the reading over and stops. The background forgets the tab before it passes anything
  on, so a second page in that tab is never read. A tab closed first is said as `dict-lost {why: 'closed'}`.
- **What is handed over** goes to the Parseh tab that asked, and nowhere else: `dict-result {id, at, capture,
  text}`. `capture` is the seam's one shape (`docs/dictionary.md`, *Dehkhoda: the seam*), which the door posts
  to `/dictionary/api/captured`: `{state: 'entry' | 'absent' | 'unreadable', source: 'dehkhoda', word, url,
  content, truncated?}`.
  - `content` is null for `absent`. For an entry it is `{summary: {shown, total} | null, blocks: [{key,
    dictionary, headword, pron, source, pos, body}]}`.
  - `key` is the entry's `data-key`. `body` is the entry's long text, or its short one where there is no long
    one, with its spaces made plain and the site's `||` kept where they stand: the door's reader parts the
    senses.
  - `text` is the container's whole text, beside the capture; the door may ignore it.
  - All of it is text, from inside `.words-container` only: no link, no markup. It is rebuilt field by field
    (`sites.js` `answer()`, `cleanCapture()`) in the background and again in `parseh.js`.
  - The capture stays under 200,000 characters of its JSON, with whole blocks only, in order: nothing is ever
    cut inside a block. Where blocks were left out (past that size, or past the 100 entries kept from one
    page) the capture carries `truncated: {kept, of}`, and the door says "Parseh read the first n of m
    entries" with the link. A first block over the limit is the one case that answers `state: 'unreadable'`,
    with no content. The app answers the same way.
  - Only the first page of a list is read: `summary.total > summary.shown` means there is more on the site's page.
- **It never** sends a request of its own, follows or presses anything, loads another page or word, or
  reads or keeps the site's cookies or any pass. Getting past the browser check is the person's, in that tab.
- **The table.** `sites.js` holds a row per site, and only Dehkhoda has one. A row gives the key, the origin
  and match, the address with `{word}`, the main content, the container, the entry and "no entry" parts, the
  fields of an entry, its body and the attribute of its key. Another site would be a row, plus the same match in
  `manifest.json`'s `host_permissions` and content script. Adding one is the owner's decision.
- If Firefox stops the background while a lookup waits, the door is told `dict-lost {why: 'reset'}`: press
  again. A port message every 20 seconds keeps the background awake while a person deals with the check.

## Testing it

- `web-ext lint` (Mozilla's tool, run with npm or Deno, never installed into the system):
  `deno run -A npm:web-ext@10.9.0 lint -s extensions/parseh-link --ignore-files sign.sh README.md`
- `tests/parseh_link.mjs`: the extension in a real Firefox (a temporary add-on in a fresh profile, driven by
  geckodriver), against stand-in YouTube and Parseh pages and the real video door
  (`tests/lib/firefox_webdriver.mjs` says where Firefox and geckodriver are looked for).
- `tests/youtube_tab_door.mjs`: the door with the extension announced; `tests/test_parseh_link.py`: the files.
- `tests/parseh_link_sites.mjs`: the dictionary table and its reading, without a browser, on stand-in pages
  written in the site's structure with invented content (`tests/fixtures/dehkhoda/`).
- `tests/parseh_link_dict.mjs`: the dictionary tab in a real Firefox. The same stand-in pages are served under
  the site's own name (`network.dns.localDomains`, a certificate of its own, and Firefox's port 443 sent to
  the stand-in's port). The real site is never contacted by any test.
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

"Signature has expired" from the signing service of addons.mozilla.org (an "Unauthorized" upload) means this
computer's clock is wrong: set it right (synchronised) and sign again; nothing was uploaded, so the version is not
used up.

## Later, for Chrome

The scripts use `browser` or `chrome`, whichever is there, and nothing Firefox-only but
`browser_specific_settings` and `background.scripts` (Chrome wants a `service_worker`). No Chrome version is
built or shipped.
