// SPDX-License-Identifier: GPL-3.0-or-later
// THE VIDEO DOOR WITH THE ANDROID APP'S OWN PLAYER (a0.8.3, youtube/lib/ytapp.js, youtube/lib/appplayer.html,
// lib/ytbridge.js), on the real player page served by the real hub.
//   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_player_door.mjs
//   SHOTS=<dir> also saves a screenshot of each look
//
// The app is a stand-in written into the page before its scripts run, as the shell's bridge.js is: a
// window.ParsehApp.player that records what the door asks and answers as the shell would.  The shell itself, its
// WebViews and real touches are Parseh-android's (tests/android/app_player.py).  Held:
//   a) with the player offered: no IFrame API, no YouTube frame or YT.Player in the page; the bridge opens the
//      video with the door's ⛶ choice; #yt is the same box, see-through, and nothing behind it paints; the box
//      and what lies over it are told to the app, again when a sheet covers it and when it moves;
//   b) the bridge: the fixed command list; getters answer at once from the reports; a seek is read back before
//      any report; YouTube's error codes reach the door's notes; the slow-start and fetch notes are said and
//      "Try again" opens the player anew; a message posted to the window is not the app's and changes nothing;
//   c) the app's address is in nothing the page keeps: storage, cookies, the page, an export of the video;
//   d) without the offer (an older app, ParsehApp without `player`), outside the app, and for a film of this
//      machine: the door as before (YouTube's own player, no see-through box, nothing told to an app);
//   e) the player page itself, loaded at the app's address as the shell loads it: one player with the door's
//      player vars and nothing about where it is, no play of its own, commands obeyed with their seq
//      acknowledged, reports while it plays, a bad id refused, and "failed" when YouTube's script is not there.
import {chromium} from 'npm:playwright-core@1.52.0';

const root = await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOTS = Deno.env.get('SHOTS') || '';
const shot = async (page, name) => { if (SHOTS) await page.screenshot({path: `${SHOTS}/${name}.png`}); };
let passed = 0;
const errors = [];
const assert = (v, m) => { if (!v) throw new Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (got, want, m) => assert(JSON.stringify(got) === JSON.stringify(want),
  m + (JSON.stringify(got) === JSON.stringify(want) ? '' : ': got ' + JSON.stringify(got) + ' want ' + JSON.stringify(want)));
async function until(fn, what, ms = 10000) {
  const t = Date.now();
  for (;;) { if (await fn()) return; if (Date.now() - t > ms) throw new Error('timed out: ' + what); await sleep(60); }
}

const ID = 'AbCdEfGhIjK', FILM = 'film-loc-a1b2c3', APP_HOST = 'io.parseh.app';
const WORK = await Deno.makeTempDir({prefix: 'parseh-app-player-'});
const SERVE = String.raw`
import json, os, sys, wave
from pathlib import Path
tmp, port = Path(sys.argv[1]), int(sys.argv[2])
repo = Path.cwd()
sys.path[:0] = [str(repo / p) for p in ('markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', 'tests', '.')]
root = tmp / 'root'
(root / 'youtube').mkdir(parents=True)
os.symlink(str(repo / 'lib'), str(root / 'lib'))
os.symlink(str(repo / 'youtube' / 'lib'), str(root / 'youtube' / 'lib'))
for d in ('library', 'exercises', 'anki'):
    (tmp / d).mkdir()
segs = [{'start': 0, 'text': 'Hello there.', 'chunks': [{'fa': 'Hello', 'en': 'hello'}, {'fa': 'there.', 'en': 'there'}]},
        {'start': 16, 'text': 'The market opens early.', 'chunks': [{'fa': 'The market', 'en': 'the market'}, {'fa': 'opens early.', 'en': 'opens early'}]},
        {'start': 30, 'text': 'Bring a bag.', 'chunks': [{'fa': 'Bring', 'en': 'bring'}, {'fa': 'a bag.', 'en': 'a bag'}]}]
for vid, url in ((sys.argv[3], 'https://www.youtube.com/watch?v=' + sys.argv[3]), (sys.argv[4], '')):
    dst = root / 'youtube' / 'videos' / 'english' / vid
    dst.mkdir(parents=True)
    (dst / 'video.json').write_text(json.dumps({'id': vid, 'url': url, 'title': 'Market', 'title_native': 'Market',
        'channel': 'Somebody', 'language': 'en', 'gloss': 'en', 'duration': '0:45'}), encoding='utf-8')
    (dst / 'annotations.json').write_text(json.dumps({'video': vid, 'language': 'en', 'segments': segs}), encoding='utf-8')
    (dst / 'transcript.txt').write_text('[0:00]\nHello there.\n[0:16]\nThe market opens early.\n[0:30]\nBring a bag.\n', encoding='utf-8')
with wave.open(str(root / 'youtube' / 'videos' / 'english' / sys.argv[4] / 'media.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(1); w.setframerate(8000); w.writeframes(b'\x80' * 8000 * 45)
import cardkit_harness
cardkit_harness.serve_it(tmp, port, False, 'tray')
`;
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }
const port = freePort();
const log = [];
const hub = new Deno.Command(PY, {args: ['-c', SERVE, WORK, String(port), ID, FILM], cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
for (const s of [hub.stdout, hub.stderr]) (async () => { for await (const c of s.pipeThrough(new TextDecoderStream())) log.push(c); })();
const B = `http://127.0.0.1:${port}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}

// YouTube's IFrame API, as far as a player needs it: records how it was made
const FAKE_YT = `window.__ytMade = (window.__ytMade || []);
window.YT = {Player: function (el, o) {
  var self = this; window.__ytMade.push(JSON.parse(JSON.stringify({videoId: o.videoId, playerVars: o.playerVars, keys: Object.keys(o)})));
  var node = typeof el === 'string' ? document.getElementById(el) : el;
  var f = document.createElement('iframe'); f.id = node.id; f.className = 'fake-yt'; node.parentNode.replaceChild(f, node);
  var t = 0, st = 5, rate = 1, muted = false, vol = 100, timer = null;
  window.__yt = {calls: [], self: this};
  function rec(n, a) { window.__yt.calls.push(a === undefined ? n : n + ':' + a); }
  function change(s) { st = s; if (o.events.onStateChange) o.events.onStateChange({data: s, target: self}); }
  this.getCurrentTime = function () { return t; }; this.getDuration = function () { return 45; };
  this.seekTo = function (s) { rec('seekTo', s); t = +s || 0; };
  this.playVideo = function () { rec('playVideo'); change(1); clearInterval(timer); timer = setInterval(function () { t += 0.1; }, 100); };
  this.pauseVideo = function () { rec('pauseVideo'); clearInterval(timer); change(2); };
  this.getPlayerState = function () { return st; }; this.getPlaybackRate = function () { return rate; };
  this.setPlaybackRate = function (r) { rec('setPlaybackRate', r); rate = r; if (o.events.onPlaybackRateChange) o.events.onPlaybackRateChange({data: r}); };
  this.getAvailablePlaybackRates = function () { return [0.5, 1, 1.5, 2]; };
  this.mute = function () { rec('mute'); muted = true; }; this.unMute = function () { rec('unMute'); muted = false; };
  this.isMuted = function () { return muted; };
  this.getVolume = function () { return vol; }; this.setVolume = function (v) { rec('setVolume', v); vol = v; };
  this.destroy = function () {};
  setTimeout(function () { if (o.events && o.events.onReady) o.events.onReady({target: self}); }, 20);
}};
if (window.onYouTubeIframeAPIReady) window.onYouTubeIframeAPIReady();`;

// the shell's side of ParsehApp.player, as bridge.js and PlayerHost.java give it
const SHELL = () => {
  const A = window.__app = {opened: [], sent: [], placed: [], closed: 0, listener: null, refusePlay: false};
  A.tell = m => { if (A.listener) A.listener(JSON.parse(JSON.stringify(m))); };
  window.ParsehApp = Object.freeze({
    deviceId: () => 'stand-in', version: () => '0.0.0',
    player: Object.freeze({
      open: (video, fs) => { A.opened.push({video, fs}); return Promise.resolve(true); },
      send: c => { A.sent.push(JSON.parse(JSON.stringify(c))); return Promise.resolve(!(c.cmd === 'play' && A.refusePlay)); },
      place: (box, over) => { A.placed.push(JSON.parse(JSON.stringify({box, over}))); return Promise.resolve(null); },
      close: () => { A.closed++; return Promise.resolve(null); },
      listen: fn => { A.listener = fn; }
    })
  });
};

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
async function open({app = 'offer', video = ID, width = 412, height = 860, wait = true} = {}) {
  const ctx = await browser.newContext({viewport: {width, height}, serviceWorkers: 'block', isMobile: width < 600, hasTouch: width < 600});
  // a phone's mobile pages, as the app always shows (lib/parseh.js: the app fixes the mode to mobile)
  if (width < 600) await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: B}]);
  const api = [];
  await ctx.route('**/*', route => {
    const u = new URL(route.request().url());
    if (u.hostname === '127.0.0.1' || u.hostname === 'localhost') return route.fallback();
    if (u.href.startsWith('https://www.youtube.com/iframe_api')) { api.push(u.href); return route.fulfill({body: FAKE_YT, contentType: 'text/javascript'}); }
    return route.abort();
  });
  if (app === 'offer') await ctx.addInitScript(SHELL);
  if (app === 'older') await ctx.addInitScript(() => { window.ParsehApp = Object.freeze({deviceId: () => 'stand-in'}); });
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(`${B}/youtube/v/${video}/`);
  await page.waitForFunction(() => document.querySelectorAll('#segs .seg').length === 3);
  if (wait && app !== 'offer') await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.ready(), null, {timeout: 20000});
  return {ctx, page, api};
}
const A = (page, f, arg) => page.evaluate(f, arg);
const snap = (s) => Object.assign({t: 0, d: 45, state: 5, rate: 1, muted: false, volume: 100, rates: [0.5, 1, 1.5, 2], ack: 0}, s);

try {
  /* ====================================================== a) the player offered */
  console.log('a) the app offers its player: the bridge, the see-through box, the box told');
  let {ctx, page, api} = await open();
  await until(() => A(page, () => window.__app.opened.length === 1), 'the player opened');
  eq(await A(page, () => window.__app.opened), [{video: ID, fs: 0}], 'the app is asked for this video, YouTube\'s ⛶ off on a phone');
  eq(api.length, 0, 'YouTube\'s IFrame API is not loaded in Parseh\'s page');
  eq(await A(page, () => ({frames: document.querySelectorAll('#vid iframe').length, tag: !!document.querySelector('script[src*="iframe_api"]'),
                           YT: !!window.YT, yt: document.querySelector('#yt').tagName, yta: document.documentElement.classList.contains('yta')})),
     {frames: 0, tag: false, YT: false, yt: 'DIV', yta: true}, 'no frame, no script, no YT; #yt is the box, and the page says so');
  eq(await A(page, () => ['html', 'body', '#playerwrap', '#vid', '#yt'].map(s => getComputedStyle(document.querySelector(s)).backgroundColor)),
     Array(5).fill('rgba(0, 0, 0, 0)'), 'the box and everything behind it paint nothing');
  eq(await A(page, () => getComputedStyle(document.querySelector('header')).backgroundColor !== 'rgba(0, 0, 0, 0)'), true,
     'the page\'s other parts keep their background');
  const vid = await A(page, () => { const v = document.querySelector('#vid').getBoundingClientRect(), y = document.querySelector('#yt').getBoundingClientRect();
    return [Math.round(v.width - 2) === Math.round(y.width), Math.round(v.height - 2) === Math.round(y.height), y.width > 200]; });
  eq(vid, [true, true, true], '#yt fills the player\'s place, as YouTube\'s frame did');
  await until(() => A(page, () => window.__app.placed.length > 0), 'the box told');
  const told = await A(page, () => { const p = window.__app.placed.at(-1), r = document.querySelector('#yt').getBoundingClientRect();
    return {box: [p.box.x, p.box.y, p.box.w, p.box.h].map(Math.round), want: [r.left, r.top, r.width, r.height].map(Math.round)}; });
  eq(told.box, told.want, 'the box\'s place and size, in the page\'s CSS pixels');
  // the ready report: the door's own ready (its notes hidden, ParsehPlayer ready)
  await A(page, s => window.__app.tell({kind: 'ready', snap: s}), snap({}));
  await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.ready());
  assert(await A(page, () => ParsehPlayer.kind() === 'youtube'), 'ParsehPlayer is the YouTube player, through the bridge');
  // what lies over the box: a sheet laid over it is told
  const before = await A(page, () => window.__app.placed.at(-1).over.length);
  await A(page, () => { const d = document.createElement('div'); d.id = 'cover'; d.style.cssText = 'position:fixed;left:0;top:0;width:100vw;height:60vh;z-index:900;background:#fff';
    document.body.appendChild(d); });
  await until(() => A(page, () => { const o = window.__app.placed.at(-1).over; return o.some(r => r.w > 300); }), 'the sheet told');
  const cover = await A(page, () => window.__app.placed.at(-1).over.find(r => r.w > 300));
  const box = await A(page, () => window.__app.placed.at(-1).box);
  eq([Math.round(cover.x), Math.round(cover.y), Math.round(cover.w), Math.round(cover.h)], [Math.round(box.x), Math.round(box.y), Math.round(box.w), Math.round(box.h)],
     'a sheet over the whole box: all of it is Parseh\'s (was ' + before + ' rectangles)');
  await A(page, () => document.getElementById('cover').remove());
  await until(() => A(page, () => !window.__app.placed.at(-1).over.some(r => r.w > 300)), 'the sheet gone');
  // what lies behind the box is cut out of it: the transcript scrolled under the pinned video does not show
  await A(page, () => window.scrollTo(0, 200));
  await sleep(300);
  eq(await A(page, () => { const r = document.querySelector('#yt').getBoundingClientRect(), m = document.querySelector('main');
      return [/polygon\(evenodd/.test(m.style.clipPath), !m.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2))]; }),
     [true, true], 'the transcript under the pinned box has the box cut out of it, kept in step as it scrolls');
  await A(page, () => window.scrollTo(0, 0));
  await shot(page, 'a2-door-see-through-chromium');

  /* ====================================================== b) the bridge */
  console.log('b) the bridge: commands, getters, seek-then-read, errors, one channel');
  await A(page, () => { window.__app.sent.length = 0; });
  eq(await A(page, () => { ParsehPlayer.seek(12); return [ParsehPlayer.time(), ParsehPlayer.duration(), ParsehPlayer.paused()]; }),
     [12, 45, true], 'getters answer at once, and a seek is read back before any report');
  await A(page, () => document.querySelector('.seg[data-i="1"] .fa, .seg[data-i="1"] .lab').click());
  await until(() => A(page, () => window.__app.sent.some(c => c.cmd === 'play')), 'the tap on a line');
  const sent = await A(page, () => window.__app.sent);
  const fromLine = sent.filter(c => c.cmd !== 'rate');
  eq(fromLine.slice(-2).map(c => c.cmd), ['seek', 'play'], 'a tap on a line: a seek, then a play');
  eq(fromLine.at(-2).t, 16, 'at the line\'s start');
  assert(sent.every((c, i) => i === 0 || c.seq > sent[i - 1].seq), 'every command numbered, in order');
  await A(page, () => ParsehPlayer.pause());
  eq((await A(page, () => window.__app.sent)).every(c => ['play', 'pause', 'seek', 'rate', 'mute', 'unmute', 'volume'].includes(c.cmd)), true,
     'only the fixed command list reaches the app');
  // the reports: state, time, rate
  await A(page, s => window.__app.tell({kind: 'state', snap: s}), snap({t: 20.5, state: 1, rate: 1.5, ack: 999}));
  await until(() => A(page, () => !ParsehPlayer.paused()), 'playing from the report');
  eq(await A(page, () => [ParsehPlayer.time(), ParsehPlayer.paused()]), [20.5, false], 'the page follows the reports');
  // a message on the window is not the app's channel
  await A(page, s => window.postMessage({player: {kind: 'state', snap: s}}, '*'), snap({t: 40, state: 2, ack: 9999}));
  await A(page, s => window.postMessage(JSON.stringify({player: {kind: 'error', code: 150}}), '*'), null);
  await sleep(300);
  eq(await A(page, () => [ParsehPlayer.time(), ParsehPlayer.paused(), document.querySelector('#novid').hidden]), [20.5, false, true],
     'a message posted to the window changes nothing: only the app\'s own channel is heard');
  // YouTube's error codes reach the door's notes
  await A(page, () => window.__app.tell({kind: 'error', code: 150}));
  await until(() => A(page, () => !document.querySelector('#novid').hidden), 'the error said');
  assert(/does not allow it to be played outside YouTube/.test(await A(page, () => document.querySelector('#novid').textContent)),
         'error 150: the owner does not allow it outside YouTube');
  // ...and the way to youtube.com that the box speaks of is in the box: the app shows no note under the player, so the
  // box was a dead end (a0.8.3 review).  Seen on the box's black, the see-through box notwithstanding
  eq(await A(page, () => { const a = document.querySelector('#novid a.novid-out[href*="youtube.com/watch"]'), b = document.querySelector('#novid');
    return a && [a.textContent, a.target, !!a.getClientRects().length, getComputedStyle(b).backgroundColor]; }),
     ['Watch it on YouTube ↗', '_blank', true, 'rgb(0, 0, 0)'], 'with the link to watch it on YouTube, on the box\'s own black');
  await A(page, () => window.__app.tell({kind: 'error', code: 100}));
  await sleep(100);
  assert(/gone from YouTube/.test(await A(page, () => document.querySelector('#novid').textContent)), 'error 100: gone from YouTube');
  // the box is still the page's: leaving it closes the app's player
  const closedBefore = await A(page, () => window.__app.closed);
  await page.goto(`${B}/m/videos/`);
  await sleep(200);
  await ctx.close();
  assert(closedBefore === 0, 'the player was not closed while the page was there');

  // the slow start and the fetch failure, said as before, and "Try again" asks for the player anew
  ({ctx, page, api} = await open());
  await until(() => A(page, () => window.__app.opened.length === 1), 'opened');
  await A(page, () => window.__app.tell({kind: 'failed'}));
  await until(() => A(page, () => !document.querySelector('#novid').hidden), 'the fetch failure said');
  assert(/could not be fetched/.test(await A(page, () => document.querySelector('#novid').textContent)),
         'YouTube\'s script not fetched: said as before, over the box');
  // the app is a device: its words say no phone (a computer is not one either), and the tunnel's DNS is offered here
  eq(await A(page, () => { const t = document.querySelector('#novid').innerText; return [/this phone/.test(t), /Over Tailscale, this is usually DNS/.test(t)]; }),
     [false, true], 'the box speaks of no "phone", and says where to read about DNS over Tailscale');
  eq(await A(page, () => !!document.querySelector('#novid .novid-again')), true, 'with Try again');
  await A(page, () => document.querySelector('#novid .novid-again').click());
  await until(() => A(page, () => window.__app.opened.length === 2), 'opened again');
  eq(await A(page, () => document.querySelector('#novid').hidden), true, 'Try again: the note goes, and the player is opened anew');
  eq(api.length, 0, 'still no IFrame API in Parseh\'s page');
  await ctx.close();

  /* ====================================================== c) the app's address */
  console.log('c) the app\'s address is in nothing the page keeps');
  ({ctx, page} = await open());
  await until(() => A(page, () => window.__app.opened.length === 1), 'opened');
  await A(page, s => window.__app.tell({kind: 'ready', snap: s}), snap({}));
  await A(page, () => ParsehPlayer.seek(16));
  await sleep(600);
  const kept = await A(page, async () => {
    const all = [];
    for (let i = 0; i < localStorage.length; i++) all.push(localStorage.key(i), localStorage.getItem(localStorage.key(i)));
    for (let i = 0; i < sessionStorage.length; i++) all.push(sessionStorage.key(i), sessionStorage.getItem(sessionStorage.key(i)));
    all.push(document.cookie, document.documentElement.outerHTML);
    return all.join('\n');
  });
  assert(!kept.includes(APP_HOST), 'storage, cookies and the page hold no ' + APP_HOST);
  const zip = await (await fetch(`${B}/youtube/v/${ID}/__download`)).arrayBuffer().catch(() => new ArrayBuffer(0));
  assert(!new TextDecoder('latin1').decode(new Uint8Array(zip)).includes(APP_HOST), 'the video\'s download holds no ' + APP_HOST);
  const grep = new Deno.Command('grep', {args: ['-rl', APP_HOST, WORK]}).outputSync();
  eq(new TextDecoder().decode(grep.stdout).trim(), '', 'nothing the server wrote holds ' + APP_HOST);
  await ctx.close();

  /* ====================================================== d) without the offer */
  console.log('d) without the offer, outside the app, and for a film: the door as before');
  for (const [app, what] of [['older', 'an app without the player'], ['none', 'outside the app']]) {
    ({ctx, page, api} = await open({app}));
    eq(await A(page, () => ({frame: !!document.querySelector('#vid iframe#yt'), yta: document.documentElement.classList.contains('yta'),
                             vid: getComputedStyle(document.querySelector('#vid')).backgroundColor})),
       {frame: true, yta: false, vid: 'rgb(0, 0, 0)'}, what + ': YouTube\'s own frame, on the black box');
    eq(api.length, 1, what + ': the IFrame API loaded as before');
    eq(await A(page, () => window.__ytMade.map(m => m.playerVars)), [{rel: 0, playsinline: 1, fs: 0}], what + ': the same player vars');
    await ctx.close();
  }
  ({ctx, page, api} = await open({video: FILM, wait: false}));
  await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.ready(), null, {timeout: 20000});
  eq(await A(page, () => ({opened: window.__app.opened.length, yta: document.documentElement.classList.contains('yta'),
                           film: !!document.querySelector('#vid video, #vid audio')})),
     {opened: 0, yta: false, film: true}, 'a film of this machine: its own element, the app never asked');
  eq(api.length, 0, 'a film: no IFrame API');
  await ctx.close();

  /* ====================================================== e) the player page */
  console.log('e) the player page, at the app\'s address');
  const html = await Deno.readTextFile(`${root}/youtube/lib/appplayer.html`);
  async function playerPage({failApi = false} = {}) {
    const c = await browser.newContext({viewport: {width: 400, height: 225}});
    const requests = [];
    await c.route('**/*', route => {
      const u = new URL(route.request().url());
      requests.push(u.href);
      if (u.href === `https://${APP_HOST}/`) return route.fulfill({body: html, contentType: 'text/html'});
      if (u.href.startsWith('https://www.youtube.com/iframe_api') && !failApi) return route.fulfill({body: FAKE_YT, contentType: 'text/javascript'});
      return route.abort();
    });
    // the shell's listener: the channel to it, recorded
    await c.addInitScript(() => {
      const H = window.__host = {said: [], onmessage: null};
      window.ParsehPlayerHost = {postMessage: m => H.said.push(JSON.parse(m)), set onmessage(f) { H.onmessage = f; }, get onmessage() { return H.onmessage; }};
      H.send = m => H.onmessage({data: JSON.stringify(m)});
    });
    const p = await c.newPage();
    p.on('pageerror', e => errors.push(e.message));
    await p.goto(`https://${APP_HOST}/`);
    return {c, p, requests};
  }
  let {c, p, requests} = await playerPage();
  eq(await p.evaluate(() => window.__host.said), [{kind: 'hello'}], 'it says hello, and nothing else until it is asked');
  eq(await p.evaluate(() => !!window.YT), false, 'no script of YouTube\'s before the video is named');
  await p.evaluate(() => window.__host.send({cmd: 'load', id: 'bad id!', fs: 0}));
  await sleep(200);
  eq(await p.evaluate(() => !!window.YT), false, 'a bad id is refused');
  await p.evaluate(id => window.__host.send({cmd: 'load', id, fs: 0}), ID);
  await until(() => p.evaluate(() => window.__host.said.some(m => m.kind === 'ready')), 'ready');
  eq(await p.evaluate(() => window.__ytMade), [{videoId: ID, playerVars: {rel: 0, playsinline: 1, fs: 0}, keys: ['width', 'height', 'videoId', 'playerVars', 'events']}],
     'one player, the door\'s player vars, nothing about where it is (no origin, no widget_referrer)');
  assert(requests.every(u => u.startsWith('https://') && !/127\.0\.0\.1|localhost/.test(u)), 'every request absolute and off the loopback');
  await p.evaluate(id => window.__host.send({cmd: 'load', id, fs: 1}), ID);
  eq(await p.evaluate(() => window.__ytMade.length), 1, 'a second load is ignored');
  await sleep(500);
  eq(await p.evaluate(() => window.__yt.calls), [], 'it never plays, seeks or changes anything by itself');
  eq((await p.evaluate(() => window.__host.said.find(m => m.kind === 'ready'))).snap, {ack: 0, t: 0, d: 45, state: 5, rate: 1, muted: false, volume: 100, rates: [0.5, 1, 1.5, 2]},
     'the ready report carries the whole snapshot');
  await p.evaluate(() => { const s = window.__host.send; s({cmd: 'seek', t: 16, seq: 1}); s({cmd: 'rate', r: 1.5, seq: 2}); s({cmd: 'mute', seq: 3});
    s({cmd: 'volume', v: 40, seq: 4}); s({cmd: 'unmute', seq: 5}); s({cmd: 'play', seq: 6}); s({cmd: 'eval', seq: 7}); });
  eq(await p.evaluate(() => window.__yt.calls), ['seekTo:16', 'setPlaybackRate:1.5', 'mute', 'setVolume:40', 'unMute', 'playVideo'],
     'the commands, carried out; an unknown one ignored');
  await sleep(450);
  const reports = await p.evaluate(() => window.__host.said.filter(m => m.kind === 'state'));
  eq(reports.at(-1).snap.ack, 6, 'the report acknowledges the last command carried out');
  assert(reports.filter(m => m.snap.state === 1).length >= 3, 'reported about every 100 ms while it plays');
  await p.evaluate(() => window.__host.send({cmd: 'pause', seq: 8}));
  await sleep(400);
  const n = await p.evaluate(() => window.__host.said.length);
  await sleep(400);
  eq(await p.evaluate(() => window.__host.said.length), n, 'paused: no reports without a change');
  await c.close();
  // commands before ready: carried out once it is, the last of each kind
  ({c, p} = await playerPage());
  await p.evaluate(id => { window.__host.send({cmd: 'seek', t: 5, seq: 1}); window.__host.send({cmd: 'seek', t: 30, seq: 2});
    window.__host.send({cmd: 'load', id, fs: 1}); }, ID);
  await until(() => p.evaluate(() => window.__host.said.some(m => m.kind === 'ready')), 'ready');
  eq(await p.evaluate(() => [window.__yt.calls, window.__ytMade[0].playerVars.fs]), [['seekTo:30'], 1],
     'asked before ready: the last seek, once it is; fs as the door said');
  await c.close();
  ({c, p} = await playerPage({failApi: true}));
  await p.evaluate(id => window.__host.send({cmd: 'load', id, fs: 0}), ID);
  await until(() => p.evaluate(() => window.__host.said.some(m => m.kind === 'failed')), 'failed');
  assert(true, 'YouTube\'s script not there: "failed" is said');
  await c.close();
  // without the shell's channel the page does nothing at all
  {
    const c2 = await browser.newContext();
    await c2.route('**/*', route => route.request().url() === `https://${APP_HOST}/` ? route.fulfill({body: html, contentType: 'text/html'}) : route.abort());
    const p2 = await c2.newPage();
    p2.on('pageerror', e => errors.push(e.message));
    await p2.goto(`https://${APP_HOST}/`);
    await sleep(200);
    eq(await p2.evaluate(() => [!!window.YT, typeof window.onYouTubeIframeAPIReady]), [false, 'undefined'], 'no channel: nothing loaded');
    await c2.close();
  }
  eq(errors, [], 'no page error');
} finally {
  await browser.close();
  try { hub.kill('SIGTERM'); } catch (_) {}
  try { await hub.status; } catch (_) {}
  try { await Deno.remove(WORK, {recursive: true}); } catch (_) {}
}
console.log(`\napp_player_door: ${passed} checks passed`);
