# Who may reach Parseh

*The contract behind **Settings → Network**: what the doors mean, what is
written where, and what a VPN other than Tailscale needs. Decided with the
owner on 2026-09-23 (TO-DO §0, §1.1, §3.3, §3.4).*

Parseh is one person's toolbox on one person's computer, and every route in
it can delete a book, overwrite an edition or stop the server. Until this
page existed it bound every interface and asked nobody who they were: anyone
on the same Wi-Fi could do all three. This is the door.

## The three places a knock can come from

(and three doors: a VPN, the Wi-Fi, and — for other Parseh installs only —
paired computers, below)

| Where | What counts as it | What Parseh does |
|---|---|---|
| **This computer** | `127.0.0.0/8`, `::1` | always served, never asked anything, and the only place the settings can be *changed* |
| **A VPN** | Tailscale's `100.64.0.0/10` and `fd7a:115c:a1e0::/48`, plus every range and name you add | served when the VPN door is open (it is, on a fresh install); **no code** |
| **The Wi-Fi** | `10/8`, `172.16/12`, `192.168/16`, `169.254/16`, `fc00::/7`, `fe80::/10` | served when the Wi-Fi door is open **and** the device has been let in with a code |

Anything else — a public address — is refused at the socket, before a byte of
HTTP is read.

**A fresh install answers this computer and a VPN. The Wi-Fi door is shut.**

## Two questions, asked in two places

The **range** question is asked of the *connection*, in
`Server.verify_request` (`serve.py`), before any HTTP: a refusal costs a
closed socket and nothing else, and a port scan on the Wi-Fi finds a door
that does not open rather than a toolbox that answers.

The **"has this device been let in"** question is asked of the *request*, in
`Handler._gate`, because the answer is a cookie and a cookie arrives in a
request. A device that has not been let in is served one page at every
address it asks for — one sentence, one field, one button, carrying its own
style and its own script, because it cannot fetch `/lib/parseh.css` either —
and the one route that page posts to, `POST /settings/api/pair`.

**"This computer only" is not a rule; it is a closed socket.** With all
three doors shut — a VPN, the Wi-Fi and paired computers — Parseh binds
`127.0.0.1`, and there is nothing on the network to knock at, even with
partners paired. That is the one position of this door that does not depend
on a line of Parseh's code being right.

## The third door: paired computers (a0.7.0)

Sync between computers ([sync.md](sync.md)) needs another Parseh to reach
this one. Lane A first let it in quietly, whatever the doors said; the owner
made it a door of its own (2026-11-24), the third switch on
**Settings → Network**, kept as `"paired"` in `config/network.json` beside
`"vpn"` and `"lan"` and saved the same way (a change that moves the socket
answers `"moving": true` and the server re-binds).

- **What it lets in: only a paired Parseh.** A partner asks for the name
  `sync.parseh.invalid` in its TLS hello, which no browser ever does, and
  shows the certificate pinned at pairing (`Server.finish_request`,
  `syncpeer.serve`). A browser that gets past `verify_request` only because
  this door is open is closed after the peek, with nothing said. And only
  from this computer, a VPN range or the local network: a public address is
  refused at the socket (`syncpeer.may_knock`), whichever doors are open.
- **Shut on a fresh install; it opens by itself** when a computer is paired —
  on both sides, since a partner that cannot reach back syncs one way only —
  **and when a pairing code is shown.** A code is something another computer
  must come and type; a code shown behind a shut door could never be used,
  so showing one is the person asking to be reached, and the door opens with
  it (the socket moves, the Devices answer says `"moving"`).
- **It can be shut at any time.** Shut, no partner is served from anywhere —
  not even through a VPN or Wi-Fi door that is open for browsers: the partner's
  hello is answered nothing until it gives up (`syncpeer.TRY_EACH`) and then
  closed, which the partner reads as silence (`Unreachable`). A handshake cut
  short would read as "it no longer counts this computer: pair them again",
  which is not true. A pairing code being shown is
  thrown away with the door. The partners are kept; Settings → Devices says
  that sync from them is paused, with a link back here. What this computer
  asks of its partners still goes out: the door is about who reaches *this*
  computer.
- **The bind.** `network.bind_host`: `0.0.0.0` when the VPN or the Wi-Fi
  door is open; otherwise `0.0.0.0` only when this door is open **and**
  somebody is behind it (`network.BIND_WANTED`: a partner, or a live code);
  otherwise `127.0.0.1`. An open door with nobody paired binds nothing.

## The pairing code

Six characters from an alphabet with no `I`, `O`, `0` or `1` in it, shown as
`KP4-R7M`. It is:

- **printed when the server starts** (when the Wi-Fi door is open) and shown
  on **Settings → Network**, where a button makes a fresh one;
- **good for fifteen minutes**, and replaced by a new one the moment the page
  asks for it after that — so the page always shows one that works, and the
  line printed at start is good for a quarter of an hour;
- **spent when it is used**: it lets *one* device in;
- **thrown away at the eighth wrong guess**. A six-character code is a
  billion guesses deep, and a billion guesses is an afternoon for a program.

A device that types it right is remembered in `config/network.json` by a
random token it carries in a cookie (`parseh_device`, ten years, `HttpOnly`,
`Secure` wherever there is TLS), and named by what it says it is — "Android
phone · Chrome", exactly as `lib/prefs.js` names one. Each device has its own
line on the page, with its own **Forget this device** button, and there is a
**Forget every device** beside them.

## Only the computer may save

A phone may **read** the page — it is useful to see which door let you in
from the device that came through it — and every control on it is drawn
disabled, with a line saying why. Every `POST /settings/api/…` but the
pairing one is refused unless it comes from loopback. One device that has
been let in must never be able to let the whole network in, or move the port
out from under the others.

## A change takes effect at once

No restart, no terminal. The save answers **before** anything is re-bound,
because the page that asked is about to lose the address it asked from:

1. the settings are checked (the port is free, the ranges parse, a
   certificate of your own loads) and written;
2. the answer goes out, carrying the addresses that will work;
3. a thread waits for it to reach the page, writes the new address into
   `RUN` and asks the server to stop;
4. `main`'s loop — the only place in Parseh that binds or closes a socket —
   closes the old socket and opens the new one, refreshes the printed
   addresses, and serves again;
5. the page knocks at each address it was given until one answers, and goes
   there.

If the new address cannot be bound after all, the loop says so on the
terminal, **goes back to the address that was working** and writes the old
settings back, so the page that saved can be reached and told why.

## The port

`7654`, out of AnkiConnect's `8765` (TO-DO §2.14): an Anki user with the
add-on running could not start Parseh at all. Moving it:

- changes **every address**, so a bookmark on a phone stops working until it
  is made again, and the mobile interface **installed as an app** has to be
  installed again from its new address;
- is refused, in words, when something else already holds the port, or when
  it is below 1024 (which the operating system will not give a
  double-clicked toolbox).

`serve.sh`, `Parseh.command` and `lib/launcher.py` **read** the port from
`config/network.json`; a number on their command line wins for that one
start. Nothing but the Settings page writes it.

## The certificate

Parseh's own, signed by an authority it makes for this machine alone, is the
default: a phone told to trust that authority once (`/m/install/`) never sees
a warning again, and **a fresh certificate under it costs the phone nothing**
— which is why Parseh now makes one again by itself when the machine's
addresses have changed (`.tls/names.txt` against `cert_names()`, TO-DO §3.6).
Opening a door can add an address to it; the Settings page says when a device
will have to accept something again, which is only when there is no authority
— a certificate put in `.tls/` by hand, or one made before authorities
existed.

**Use my own certificate** points Parseh at a certificate and a key of your
own. It is tried before it is saved, and Parseh **never writes to either
file**: renewing it is yours to do. Leave both empty to go back to Parseh's
own.

## This computer on plain `http://localhost` (a0.7.0)

The certificate is for **other devices** only. A browser counts
`http://localhost` and `http://127.0.0.1` as secure contexts — clipboard, tab
and screen capture, a service worker, an installed app all work there — so the
computer itself is served plain HTTP, with no certificate and no warning, at
`http://localhost:<port>/`. Every address Parseh writes for itself on this
computer (the launcher, `serve.sh`, `serve.bat`, `Parseh.command`, the printed
lines, the hub, the guide) is that one. The design is in `lib/localhttp.py`:

- **One port, sniffed.** `Server.finish_request` peeks at each connection's
  first byte: `0x16` starts a TLS handshake; anything else is plain HTTP, which
  is **served only to loopback**; from any other address it gets a redirect to
  the `https://` address and nothing else. A second plain listener on
  `127.0.0.1` was not chosen: it needs a second port (`127.0.0.1:7654` cannot be
  bound beside `0.0.0.0:7654` on Linux), a second socket for every re-bind, and
  a second one for the updater's progress page, which sniffs the same way.
- **Host is checked on plain HTTP.** TLS used to stop DNS rebinding (a site
  whose name points at 127.0.0.1): no certificate matches such a name. Over
  plain HTTP a request from loopback must say `Host: localhost`, `127.x.y.z` or
  `[::1]`, or it is refused (421).
- **The move of origin.** `https://localhost:7654` and `http://localhost:7654`
  are two origins. Measured: the pages keep their device's settings, reading
  places, unsaved timing edits and studio choices in **localStorage** (the
  ones that follow a person are on the server already, `lib/prefs.py`); no page
  opens **IndexedDB**; the service worker's **caches** hold only copies of the
  server's files; **an installed app** opens the old address. A navigation over
  TLS from this computer to `localhost`/`127.x` is answered, once, by a page on
  the old origin that posts its whole localStorage to `/__move`, empties the
  old worker and caches, and goes to `http://localhost:<port>/__move?t=…`,
  where the new origin writes every key it does not have yet and goes on. A
  cookie (`parseh_moved_<port>`, `Secure`) then sends every later navigation
  on with a 302. Only when an app was in use (standalone display) or a worker
  existed is the person told, once, to install the app again.
- `Secure` stays on the `parseh_device` cookie: a device let in by code never
  uses loopback.

## A VPN other than Tailscale

Tailscale needs nothing: its ranges are built in. Another VPN — WireGuard,
Tailscale's own `fd7a:` aside, a company's, a router's — needs one line in
**Other networks that count as a VPN**, which takes either:

- **an address range**, `10.8.0.0/24` or `fd00:dead:beef::/48` — the range
  the VPN hands its clients, *not* the range of your Wi-Fi. A range that
  overlaps the Wi-Fi turns the Wi-Fi into a VPN and takes the code away from
  it, which is the one way to get this wrong;
- **a name**, `laptop.example.ts.net` — looked up again every five minutes,
  so a VPN that re-uses names as devices come and go is followed. A name
  this computer cannot look up at all is refused when it is typed, since
  Parseh could never tell whether a device is it.

An address in one of these is trusted **without a code**, on the same
reasoning as Tailscale's: a device is on that network only because you put it
there. If that is not true of your VPN, leave it out and let its devices in
by code, over the Wi-Fi door.

What a VPN cannot do is make the certificate name it: the certificate carries
`localhost`, this machine's name, its `.local` and `.ts.net` names and its
private and Tailscale addresses (the authority is name-constrained to exactly
those, TO-DO §3.5). Reaching Parseh by an address outside them warns about
the certificate as any other unknown address does, and is accepted the same
way.

## The file

`config/network.json`, written whole through a temporary file beside it, as
`config/prefs.json` is, and `chmod 600`:

```json
{"port": 7654,
 "vpn": true, "lan": false, "paired": false,
 "extra": ["10.8.0.0/24", "laptop.example.ts.net"],
 "cert": {"cert": "/etc/ssl/mine.pem", "key": "/etc/ssl/mine.key"},
 "devices": {"<token>": {"name": "Android phone · Chrome",
                         "at": 1758531600.0, "seen": 1758531600.0,
                         "ip": "192.168.1.20"}}}
```

It is **this machine's**: gitignored, in no bundle and in no backup. It says
who may reach *this* computer, which means nothing anywhere else, and the
tokens in it are as good as keys. The pairing code is **not** in it — a code
lives in the running process and for fifteen minutes.

## Only Parseh's own pages may write

The doors above ask *which device* is knocking. They cannot see a web page on
another site, open in a tab of this computer's own browser, making that
browser post to `http://localhost:7654/` — the request comes from this
computer, where the door is always open. So every request that is not a read
(anything but `GET` and `HEAD`, on every route) is asked where it came from,
once, before its body is read (`lib/crosssite.py`, TO-DO §3.1; decided with
the owner on 2026-09-25):

| The request says | Parseh |
|---|---|
| `Sec-Fetch-Site: same-origin` — one of Parseh's own pages | answers |
| `Sec-Fetch-Site: none` — the person typed the address | answers |
| `Sec-Fetch-Site: same-site` — another port on this computer, or a sibling name | refuses (403, in words) |
| `Sec-Fetch-Site: cross-site` — any other site | refuses |
| no `Sec-Fetch-Site` (an older browser), an `Origin` that is not this address, `null` included | refuses |
| no `Sec-Fetch-Site`, `Origin` this very address | answers |
| neither header — curl (`serve.sh stop`), the Windows launcher, the test suites | answers: none of them is a browser a page could drive |

`Sec-Fetch-Site` is written by the browser alone, so where it is present it
decides, and `Origin` is read only where it is absent (a page of Parseh's own
that asks for no referrer sends `Origin: null` on its own writes). Every page
Parseh serves writes to a relative address — on the computer, on a phone, in
the installed app — so every one is same-origin; the service worker writes
nothing; a page exported to one file and opened from the disk cannot reach the
server at all. The studio run on its own (`markdown/app/server.py`) asks the
same. The updater's routes also insist on their own kind of body
(`Handler._cross_site`).

## The app mode: one app, one key (a0.7.1)

Inside an app on a device (Android first), Parseh's server runs in the app's
own process and is reached only by the app's WebView. On Android **every app**
can open `127.0.0.1:<port>`, and everything above treats loopback as the person
— always served, never asked, the only place settings are saved, let through by
the cross-site check when a request carries no browser headers. So the app mode
adds one rule above all of them. It is on when the app starts the server with
these in its environment (`lib/appmode.py` is the only reader; nothing is
written to disk, so nothing outlives a start):

| variable | meaning |
|---|---|
| `PARSEH_APP` | the platform, e.g. `android`; set = the app mode, unset = everything as before |
| `PARSEH_APP_KEY` | the launch key, at least 32 characters, a cookie value; without it the server refuses to start |
| `PARSEH_APP_DEVICE` | the device's identity the app gives, used as `lib/syncid.py`'s machine fingerprint (a device's host name is `localhost` and its hardware address is random) |
| `PARSEH_APP_PORT` | the port, optionally |

- **The launch key.** The app makes a secret at each start, hands it to the
  server, and puts it into its WebView as the cookie `parseh_app_key` before the
  first page. **Every request** — a page, a static file, the API, the sync door —
  must carry it; without it, or with another, the answer is `403` and one line
  of text, the body is never read and the connection is closed. It is asked
  first in `Handler._dispatch`, before the sync door and the cross-site check,
  and compared in constant time (`hmac.compare_digest`). The `Host` check above
  stays. The calls a device makes to its partners are outgoing and do not
  carry it.
- **Only loopback, plain HTTP.** The server binds `127.0.0.1` whatever
  `config/network.json` says (`network.bind_host` answers `127.0.0.1`), a save
  on the Network page never re-binds it (`_rebind_soon` does nothing), it speaks
  plain HTTP only and makes no certificate (a device has no `openssl`;
  `--cert` is refused). A device's sync only calls (docs/sync.md).
- **What is not started.** No daily look for an update and no route that
  updates (an app is updated by its store), no TeX set-up
  (`ensure_build_env_async`), no stop route (`/__shutdown`, the studio's
  `/api/shutdown`: the app ends the server), no lines on a console.
- **The pages know.** Every answer carries the cookie `parseh_app=<platform>`
  (not `HttpOnly`); `lib/parseh.js` and the studio's head script
  (`deckroutes.MODE_SCRIPT`) put it on `<html data-app="android">` before the
  first paint, readers built long ago included. With the mode off a browser
  still carrying it (cookies ignore the port) is told to drop it.
- **One process.** An embedded Python cannot start another: Parseh's Python
  tools (`tex2html.py`, `make_index.py`, `timestamp.py`, `merge_parts.py`,
  `check_annotations.py`, the Python book build) run in the server's own process
  through `lib/inproc.py`, and `sh build.sh` is never chosen.
- **A writable tree.** The app runs Parseh from a copy it can write: start-up
  writes `lib/langs.css`, the studio's fonts under `markdown/app/static/`, and
  `config/` (sync's identity and log among them), and the shelves are folders of
  that tree.

## In the app, the video door's player tells YouTube the app's ID (a0.8.3)

Inside the Android app, a YouTube video in the video door plays in a WebView the app makes for it, underneath
the page, and not in a frame of the loopback page. The app loads Parseh's player page
(`youtube/lib/appplayer.html`, read from the tree) with `loadDataWithBaseURL("https://<application id>/", …)`,
so YouTube receives `https://io.parseh.app/` as the Referer of the embed request, and the IFrame API names that
same origin as the player's `origin`. **The loopback address is never sent to YouTube**: nothing in that WebView
is on it, the player page passes no `origin`, `widget_referrer` or other parameter of its own, and the app
answers any request from that WebView to `127.0.0.1` or `localhost` with `403`.

`.app` is a real top-level domain, so the app's ID could be somebody's host: **no request for it reaches the
network**. The app answers every request for that host inside itself (`404`, the favicon the WebView asks for
by itself included); the player page uses absolute YouTube addresses only. That WebView cannot leave its page:
a navigation of its main frame (YouTube's logo, a title, an end-screen link) is cancelled and opened outside
the app, as any outside link is. Its only door to the app is one message listener for its own origin and main
frame (YouTube's frame never gets it), with a fixed list of commands whose values are checked and passed as
data; it has none of `ParsehApp`'s other abilities. The page's own bridge stays on the loopback origin. The
app's address is in nothing Parseh stores, syncs or exports: the page never learns it (docs/app.md,
`ParsehApp.player`).

## The Parseh link extension talks to three kinds of tab and nothing else (a0.8.3, a0.8.7)

In Firefox on this computer, the Parseh link extension (`extensions/parseh-link/`, its README) reads and talks to
three kinds of tab: Parseh's own pages on this computer, the video's page on YouTube, and a dictionary page that
Parseh's Dictionary door opened.

- **Parseh's pages.** Its content script runs on Parseh's pages at the loopback names (`localhost`, `127.0.0.1`,
  `[::1]`, any port), and it accepts a request only from such a page. A page that reaches Parseh over the network
  is not one of them, so it never sees the extension: the video door keeps YouTube's embedded player, and the
  Dictionary door says that reading a Dehkhoda page needs the extension.
- **YouTube (a0.8.3).** A video can play on YouTube's own page (`https://www.youtube.com/*`) in a tab beside the
  video door. The background script carries messages between one such Parseh tab and one such YouTube tab,
  inside the browser.
- **A dictionary page (a0.8.7).** On a person's press in the Dictionary door, the extension opens the word's page
  of the Dehkhoda dictionary (`https://dehkhoda.ut.ac.ir/en/dictionary/<word>`) in a new tab. A press is the
  page's transient user activation; without one the request is refused.
  - **Which tabs are read.** It reads that tab once, on that page only, and hands its text to the Parseh tab
    that asked, then forgets the tab. It never reads a tab of that site the person opened.
  - **What it does not do.** It follows no link and loads no second word. It never reads, keeps or reuses the
    site's cookies or any pass: there is no `cookies` permission.
  - **The request to the site.** It is the tab's own page load in the person's browser, as on any visit. If the
    site shows a browser check, getting past it is the person's, in that tab.
  - **The site's row.** Dehkhoda is a row of data in `extensions/parseh-link/sites.js`. Another site would need
    the owner's choice and a new signed version.

It sends nothing to any server (Parseh's included), opens no connection of its own and keeps nothing. Mozilla's
declaration `data_collection_permissions: none` holds: what it reads goes from one tab to another inside the
browser, and from a dictionary page only to Parseh's page on this computer. The one thing Parseh's server adds is
the signed file itself, at `/extensions/parseh-link.xpi` (`lib/linkext.py`). That address answers only when the
file Mozilla signed is in this Parseh.

## What this is not

It is not authentication *between* the people using one Parseh: there is one
person, and a device that has been let in is that person's. It is not a
defence against somebody who has the computer itself, or against a program
running on it (which is not a browser, and is answered). And it does not yet
check the `Host` header against DNS rebinding (TO-DO §3.2).

## Where the code is

| What | Where |
|---|---|
| the store, the ranges, the code, the devices | `lib/network.py` |
| the pages: the section, Network, the locked page | `lib/settingspage.py` |
| the connection door, the request gate, the re-bind | `serve.py` (`Server.verify_request`, `Handler._gate`, `_settings_save`, `_rebind_soon`, `main`) |
| only Parseh's own pages may write | `lib/crosssite.py`, asked in `serve.py` `Handler._dispatch` and `markdown/app/server.py` `Handler._dispatch` |
| the door without a server | `tests/smart/fn/core-network.py` |
| the cross-site check, through the real server | `tests/smart/fn/core-crosssite.py` |
| the app mode: the switch, the key, one process | `lib/appmode.py`, `lib/inproc.py`, `serve.py` (`Handler._app_refused`, `main`); `tests/smart/fn/app-mode.py` |
