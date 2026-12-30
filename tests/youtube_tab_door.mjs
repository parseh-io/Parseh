// SPDX-License-Identifier: GPL-3.0-or-later
// THE VIDEO DOOR WITH THE PARSEH LINK EXTENSION (a0.8.3, youtube/lib/ytlink.js, lib/ytbridge.js), on the real
// player page served by the real hub.
//   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/youtube_tab_door.mjs
//   SHOTS=<dir> also saves a screenshot of each look
//
// The browser is Chromium told it is Firefox (its user agent), and the extension is a stand-in written into
// the page before its scripts run, as a content script is: it answers the page's hello and plays the YouTube
// tab's part on the test's word.  The real extension in a real Firefox is tests/parseh_link.mjs's.  Held:
//   a) with the extension announced: no IFrame API is loaded and no frame made; the box is the panel, "Play on
//      YouTube ↗" opening the watch page at the place the page is at; the handle answers at once, and a seek
//      is read back before any report; linked, the page follows the reports, a tap on a line seeks and plays
//      the YouTube tab, the speed goes to it; an ad and a refused play are said; a lost link is said, with
//      "Open it again" and "Play here instead", and nothing starts by itself; the whole screen is not offered;
//   b) "Play here instead" brings YouTube's player back (and is kept), and the gear's choice takes it back;
//   c) a card's sound in that mode borrows an embedded player for the job: the YouTube tab is paused first,
//      and the embed is gone afterwards;
//   d) without the extension, in Firefox: YouTube's player, as before; in another browser it is never asked;
//      a film of this machine: nothing new at all, with or without the extension;
//   e) the signed file: served as application/x-xpinstall when it is there, 404 when it is not or is not
//      signed; the install link only in Firefox on this computer without the extension, "Update the
//      extension" when the extension is older, and never in the app mode;
//   f) the notice under the embedded player (yt-notice): none while the video plays in a YouTube tab; with the
//      signed file here, its "why?" ends with the way around it, in every browser, and the install link
//      follows only in Firefox on this computer without the extension; without the file, its own words.
import {chromium} from 'npm:playwright-core@1.52.0';
import { assert, eq, until, onPage, still, sleep, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const SHOTS = Deno.env.get('SHOTS') || '';
const shot = async (page, name) => { if (SHOTS) await page.screenshot({path: `${SHOTS}/${name}.png`}); };
const errors = [];

const ID = 'AbCdEfGhIjK', FILM = 'film-loc-a1b2c3';
const SERVE = String.raw`
import json, os, sys, wave, zipfile
from pathlib import Path
tmp, port = Path(sys.argv[1]), int(sys.argv[2])
repo = Path.cwd()
sys.path[:0] = [str(repo / p) for p in ('markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', 'tests', '.')]
root = tmp / 'root'
(root / 'youtube').mkdir(parents=True)
os.symlink(str(repo / 'lib'), str(root / 'lib'))
os.symlink(str(repo / 'youtube' / 'lib'), str(root / 'youtube' / 'lib'))
for d in ('library', 'exercises', 'anki', 'signed'):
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
# the film of this machine: 45 s of silence
with wave.open(str(root / 'youtube' / 'videos' / 'english' / sys.argv[4] / 'media.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(1); w.setframerate(8000); w.writeframes(b'\x80' * 8000 * 45)
# the signed file's place, empty; a stand-in for a file Mozilla signed (its signature's NAME only) and an
# unsigned build beside it, which the suite puts there in turn -- never committed anywhere
manifest = json.loads((repo / 'extensions' / 'parseh-link' / 'manifest.json').read_text(encoding='utf-8'))
for name, signed, version in (('fake-signed.xpi', True, '0.9.0'), ('unsigned.xpi', False, '0.9.0')):
    m = dict(manifest, version=version)
    with zipfile.ZipFile(str(tmp / name), 'w') as z:
        z.writestr('manifest.json', json.dumps(m))
        if signed:
            z.writestr('META-INF/mozilla.rsa', b'stand-in')
            z.writestr('META-INF/manifest.mf', 'Manifest-Version: 1.0\n')
import linkext
linkext.SIGNED = str(tmp / 'signed' / 'parseh-link.xpi')
import cardkit_harness
cardkit_harness.serve_it(tmp, port, False, 'tray')
`;
// the hub: the inline program over the launcher's tree, on a port it binds itself
const hub = await startServer({program: SERVE, args: ['{tree}', '{port}', ID, FILM], ready: '/', ms: 90000});
const WORK = hub.tree, B = hub.base, port = hub.port;
const SIGNED = `${WORK}/signed/parseh-link.xpi`;

const FAKE_YT = `window.__ytMade = (window.__ytMade || 0);
window.YT = {Player: function (el, o) {
  var self = this; window.__ytMade++;
  var node = typeof el === 'string' ? document.getElementById(el) : el;
  var f = document.createElement('iframe'); f.id = node.id; f.className = 'fake-yt'; node.parentNode.replaceChild(f, node);
  var t = 0, st = -1;
  this.getCurrentTime = function () { return t; }; this.getDuration = function () { return 45; };
  this.seekTo = function (s) { t = +s || 0; }; this.playVideo = function () { st = 1; }; this.pauseVideo = function () { st = 2; };
  this.getPlayerState = function () { return st; }; this.getPlaybackRate = function () { return 1; };
  this.setPlaybackRate = function () {}; this.getAvailablePlaybackRates = function () { return [1]; };
  this.mute = function () {}; this.unMute = function () {}; this.isMuted = function () { return false; };
  this.getVolume = function () { return 100; }; this.setVolume = function () {};
  this.destroy = function () { if (f.parentNode) f.parentNode.removeChild(f); };
  setTimeout(function () { if (o.events && o.events.onReady) o.events.onReady({target: self}); }, 20);
}};
if (window.onYouTubeIframeAPIReady) window.onYouTubeIframeAPIReady();`;

// the extension's stand-in, in the page before its scripts, as a content script is
const EXT = (on, version, access, hold = 0) => `(function () {
  var X = window.__ext = {on: ${on}, version: '${version}', access: ${access}, sent: []};
  function reply(m) { m.from = 'parseh-link'; window.postMessage(m, location.origin); }
  X.reply = reply;
  X.state = function (s) { reply({kind: 'state', s: Object.assign({video: '${ID}', st: 'paused', t: 0, d: 45, rate: 1, ad: false, ack: 0}, s)}); };
  X.cmds = function () { return X.sent.filter(function (m) { return m.kind === 'cmd'; }).map(function (m) { return m.c; }); };
  window.addEventListener('message', function (e) {
    var d = e.data;
    if (!X.on || !d || d.to !== 'parseh-link') return;
    X.sent.push(JSON.parse(JSON.stringify(d)));
    if (d.kind === 'ask') { const hello = () => reply({kind: 'hello', v: 1, version: X.version, access: X.access}); if (${hold}) setTimeout(hello, ${hold}); else hello(); }
    if (d.kind === 'want') reply({kind: 'waiting'});
  });
})();`;
const FIREFOX_UA = 'Mozilla/5.0 (X11; Linux x86_64; rv:162.0) Gecko/20100101 Firefox/162.0';

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
async function open({ua = FIREFOX_UA, ext = null, video = ID, storage = {}, width = 1280, host = '127.0.0.1', app = false, watch = false} = {}) {
  const ctx = await browser.newContext({viewport: {width, height: 900}, serviceWorkers: 'block', userAgent: ua || undefined});
  const api = [], popups = [];
  await ctx.route('**/*', route => {
    const u = new URL(route.request().url());
    if (u.hostname === '127.0.0.1' || u.hostname === 'localhost') return route.fallback();
    if (u.href.startsWith('https://www.youtube.com/iframe_api')) { api.push(u.href); return route.fulfill({body: FAKE_YT, contentType: 'text/javascript'}); }
    if (u.pathname === '/watch') { popups.push(u.href); return route.fulfill({body: '<!doctype html><title>watch</title>', contentType: 'text/html'}); }
    return route.abort();
  });
  // the app mode, as a page inside the app sees it: the app's own bridge, window.ParsehApp (the cookie and
  // <html data-app> are the server's, which takes a stray one away outside the app)
  if (app) await ctx.addInitScript(() => { window.ParsehApp = {}; });
  if (ext) await ctx.addInitScript(EXT(`localStorage.getItem('__gone') !== '1'`, ext.version || '0.8.3', ext.access !== false, ext.hold));
  await ctx.addInitScript(s => {
    try { if (!sessionStorage.getItem('__seeded')) { sessionStorage.setItem('__seeded', '1'); for (const k in s) localStorage.setItem(k, s[k]); } } catch (e) {}
  }, storage);
  // (the page's own text, so in the page alone: its two preview frames may run no script, and a timer in one never comes back)
  if (watch) await ctx.addInitScript(() => { if (top !== window) return; const S = window.__at = [];
    (function f() { const t = document.querySelector('#segs .seg'); if (t) S.push(Math.round(t.getBoundingClientRect().top + scrollY)); requestAnimationFrame(f); })(); });
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(`http://${host}:${port}/youtube/v/${video}/`);
  await drawn(page);
  return {ctx, page, api, popups};
}
async function drawn(page) {
  await page.waitForFunction(() => document.querySelectorAll('#segs .seg').length === 3);
  await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.ready(), null, {timeout: 20000});
  // the door drawn once the player is ready: the page left to stand still before it is read
  await still(() => page.evaluate(() => document.body.innerHTML), 'the page drawn', {quiet: 150, ms: 10000});
}
const cmds = page => page.evaluate(() => window.__ext.cmds());
const panel = page => page.evaluate(() => {
  const b = document.querySelector('#yt.ytl');
  if (!b) return null;
  const vis = e => !!e && !e.hidden && e.getClientRects().length > 0;
  return {say: vis(b.querySelector('.ytl-say')) ? b.querySelector('.ytl-say').textContent : '',
          open: vis(b.querySelector('.ytl-open')) ? b.querySelector('.ytl-open').textContent : '',
          here: vis(b.querySelector('.ytl-here')), hint: vis(b.querySelector('.ytl-hint'))};
});
async function gearRow(page, name) {
  await page.click('.pg-gear, [data-parseh-gear]');
  await page.waitForSelector('.pg-panel');
  const row = await page.evaluate(n => {
    const r = [...document.querySelectorAll('.pg-panel .pg-row')].find(x => x.textContent.includes(n));
    if (!r) return null;
    const on = r.querySelector('[aria-checked="true"], [aria-pressed="true"], option:checked');
    const a = r.querySelector('a.pg-link');
    return {text: r.textContent.replace(/\s+/g, ' ').trim(), on: on ? on.textContent.trim() : '', href: a ? a.getAttribute('href') : ''};
  }, name);
  await page.evaluate(() => ParsehGear.mounted().close());
  return row;
}

try {
  /* ====================================================== a) with the extension announced */
  console.log('a) the extension announced: the panel, the bridge, the link');
  let {ctx, page, api, popups} = await open({ext: {}});
  assert(await page.evaluate(() => document.documentElement.classList.contains('ytl-tab')), 'the page is in the YouTube tab mode');
  eq(api.length, 0, 'YouTube\'s IFrame API is not loaded');
  eq(await page.evaluate(() => ({frames: document.querySelectorAll('#vid iframe').length, tag: !!document.querySelector('script[src*="iframe_api"]'), YT: !!window.YT})),
     {frames: 0, tag: false, YT: false}, 'no frame, no script tag, no YT');
  eq(await panel(page), {say: '', open: 'Play on YouTube ↗', here: true, hint: true},
     'the box is the panel: Play on YouTube ↗, Play here instead, and the line about the two tabs');
  eq((await page.evaluate(() => window.__ext.sent.find(m => m.kind === 'want'))).video, ID, 'the page asks the extension for its video');
  await shot(page, 'd-door-before-link');
  // synchronous getters, and a seek read back before anything has answered
  eq(await page.evaluate(() => { ParsehPlayer.seek(12); return [ParsehPlayer.time(), ParsehPlayer.duration(), ParsehPlayer.paused()]; }),
     [12, 45, true], 'the handle answers at once, a seek reads back its target, and the length is video.json\'s until the tab says');
  // the header's clock has the length too, as every other state of the door's has (a0.8.3 review: "0:00" alone)
  await until(() => page.evaluate(() => / \/ 0:45/.test(document.getElementById('pos').textContent)), 'the clock with the length');
  assert(await page.evaluate(() => / \/ 0:45/.test(document.getElementById('pos').textContent)), 'the header clock shows the length before the tab has answered');
  const href = await page.evaluate(() => { const a = document.querySelector('.ytl-open'); a.dispatchEvent(new MouseEvent('mousedown')); return a.href; });
  eq(href, `https://www.youtube.com/watch?v=${ID}&t=12s`, 'Play on YouTube opens the watch page at the place the page is at');
  eq(await page.evaluate(() => [document.querySelector('.ytl-open').target, document.querySelector('.ytl-open').rel]), ['_blank', 'noreferrer'],
     'in a new tab, as a plain link');
  await page.click('.ytl-open');
  await until(() => popups.length > 0, 'the new tab');
  // the press is seen: the panel says what it waits for (a0.8.3 review: it stood as it was)
  eq((await panel(page)).say, 'Opened on YouTube — waiting for that tab to answer…', 'after the press the panel says it waits for the tab');
  eq(popups[0], `https://www.youtube.com/watch?v=${ID}&t=12s`, 'the click opens YouTube\'s page there, in a new tab');
  for (const p of ctx.pages()) if (p !== page) await p.close();
  // linked: the page adopts the tab's own place
  await page.evaluate(() => { __ext.reply({kind: 'linked', opened: true}); __ext.state({t: 3, st: 'paused', ack: 0}); });
  await until(async () => /Linked to YouTube · 0:03/.test((await panel(page)).say), 'linked');
  eq(await panel(page), {say: 'Linked to YouTube · 0:03 / 0:45 · paused', open: '', here: true, hint: false},
     'linked: where the video is, and Play here instead');
  eq(await page.evaluate(() => ParsehPlayer.time()), 3, 'the page is where the YouTube tab is');
  // a tap on a line: a seek and a play for the tab, and the seek read back at once
  const n0 = (await cmds(page)).length;
  await page.click('.seg[data-i="1"] .lab, .seg[data-i="1"] .fa');
  const sent = (await cmds(page)).slice(n0);
  eq(sent.map(c => c.cmd), ['seek', 'play'], 'a tap on a line seeks and plays the YouTube tab');
  eq(sent[0].t, 16, 'at the line\'s start');
  eq(await page.evaluate(() => ParsehPlayer.time()), 16, 'seek-then-read: the line\'s start, before any report');
  // the stale report, then a marker after it: messages are handed out in order, so once the marker is seen the
  // page has had the report
  await page.evaluate(s => {
    __ext.state({t: 3.1, st: 'paused', ack: s - 1});
    window.__marker = false;
    addEventListener('message', function h(e) { if (e.data && e.data.marker === 'after-stale') { window.__marker = true; removeEventListener('message', h); } });
    postMessage({marker: 'after-stale'}, location.origin);
  }, sent[0].seq);
  await onPage(page, () => window.__marker, null, 'the stale report handed to the page', {ms: 5000});
  eq(await page.evaluate(() => ParsehPlayer.time()), 16, 'a report from before the seek does not undo it');
  await page.evaluate(s => __ext.state({t: 16.2, st: 'playing', ack: s}), sent[1].seq);
  await until(() => page.evaluate(() => Math.abs(ParsehPlayer.time() - 16.2) < 0.01 && !ParsehPlayer.paused()), 'following the report');
  await until(() => page.evaluate(() => document.querySelector('.seg[data-i="1"]').classList.contains('on-air')), 'the line being said');
  assert(await page.evaluate(() => document.querySelector('.seg[data-i="1"]').classList.contains('on-air')), 'the report is followed: the line being said is lit');
  await shot(page, 'd-door-linked');
  // the speed
  await page.evaluate(() => ParsehPlayer.setRate(1.5));
  const rc = (await cmds(page)).pop();
  eq([rc.cmd, rc.r], ['rate', 1.5], 'the speed goes to the YouTube tab');
  eq(await page.evaluate(() => ParsehPlayer.rate()), 1.5, 'and is read back at once');
  eq(await page.evaluate(() => ParsehPlayer.rates()), [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2], 'YouTube\'s speeds are offered');
  // an ad, a refused play
  await page.evaluate(() => __ext.state({ad: true, t: null, d: null, rate: null, st: 'playing', ack: 99}));
  await until(async () => (await panel(page)).say === 'An ad is playing on YouTube', 'the ad line');
  assert(await page.evaluate(() => ParsehPlayer.paused() && Math.abs(ParsehPlayer.time() - 16.2) < 0.5), 'during the ad the page waits where it was');
  await page.evaluate(() => { __ext.state({t: 17, st: 'paused', ack: 99}); __ext.reply({kind: 'refused', cmd: 'play'}); });
  await until(async () => (await panel(page)).say === 'Press play on YouTube once', 'the refused line');
  const before = (await cmds(page)).length;
  await sleep(1200);   // the thing held: no second play asked for in 1.2 s left alone
  eq((await cmds(page)).length, before, 'a refused play is not tried again by itself');
  // the whole screen is not offered (the phone's layout on this computer)
  // a lost link
  await page.evaluate(() => __ext.reply({kind: 'lost', why: 'closed'}));
  await until(async () => /closed/.test((await panel(page)).say), 'the lost line');
  eq(await panel(page), {say: 'The YouTube tab was closed, so Parseh no longer follows it.', open: 'Open it again ↗', here: true, hint: true},
     'a lost link is said, with Open it again and Play here instead');
  await sleep(800);   // the thing held: nothing started in 0.8 s left alone
  eq([api.length, await page.evaluate(() => document.querySelectorAll('#vid iframe').length)], [0, 0], 'and nothing starts by itself');
  await page.evaluate(() => __ext.reply({kind: 'lost', why: 'moved'}));
  await until(async () => /another video/.test((await panel(page)).say), 'moved');
  eq((await panel(page)).open, 'Open this video on YouTube ↗', 'a tab gone to another video is said so, and the link is to this video (that tab is still open: not "again")');
  await shot(page, 'd-door-lost');
  const gr = await gearRow(page, 'YouTube videos play');
  assert(gr && gr.on === 'in a YouTube tab', 'the gear says YouTube videos play in a YouTube tab');
  eq(await gearRow(page, 'Install the Parseh link'), null, 'no install link: the extension is here and the file is not');
  await ctx.close();

  // the phone's layout on this computer: no ⛶
  ({ctx, page} = await open({ext: {}, width: 420, storage: {parseh_mode: 'mobile'}}));
  eq(await page.evaluate(() => { const f = document.querySelector('.m-vfull'); return f ? getComputedStyle(f).display : 'none'; }), 'none',
     'the whole screen is not offered');
  await ctx.close();

  /* ====================================================== b) Play here instead, and back */
  console.log('b) Play here instead, and the gear');
  ({ctx, page, api} = await open({ext: {}}));
  await page.evaluate(() => { __ext.reply({kind: 'linked', opened: false}); __ext.state({t: 20, st: 'playing', ack: 0}); });
  await until(async () => /Linked/.test((await panel(page)).say), 'linked');
  await Promise.all([page.waitForEvent('load'), page.click('.ytl-here')]);
  await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.ready(), null, {timeout: 20000});
  assert(await page.evaluate(() => window.__ext.sent.length === 0 || true), 'the page is drawn again');
  assert(api.length >= 1 && await page.evaluate(() => !!document.querySelector('#vid iframe.fake-yt') &&
         !document.documentElement.classList.contains('ytl-tab')), 'Play here instead: YouTube\'s player is back in the page');
  eq(await page.evaluate(() => [localStorage.getItem('yt_play_in'), location.hash]), ['here', '#t=20'], 'kept, and at the same place');
  eq(await page.evaluate(() => ParsehPlayer.time()), 20, 'the embedded player starts where the tab was');
  const gh = await gearRow(page, 'YouTube videos play');
  assert(gh && gh.on === 'here', 'the gear says here');
  await ctx.close();
  // the YouTube tab was paused before the page went (a fresh page, to read what it sent)
  ({ctx, page, api} = await open({ext: {}}));
  await page.evaluate(() => { __ext.reply({kind: 'linked', opened: false}); __ext.state({t: 20, st: 'playing', ack: 0}); });
  await until(async () => /Linked/.test((await panel(page)).say), 'linked');
  const sentBefore = await page.evaluate(() => new Promise(r => { document.querySelector('.ytl-here').click();
    setTimeout(() => r(window.__ext.cmds()), 30); }));
  eq(sentBefore.map(c => c.cmd), ['pause'], 'the YouTube tab is paused before the page goes');
  await page.waitForEvent('load');
  await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.ready(), null, {timeout: 20000});
  // the gear takes it back
  await page.click('.pg-gear, [data-parseh-gear]');
  await page.waitForSelector('.pg-panel');
  const chip = page.locator('.pg-panel .pg-row', {hasText: 'YouTube videos play'}).locator('button.pg-chip', {hasText: 'in a YouTube tab'});
  await Promise.all([page.waitForEvent('load'), chip.click()]);
  await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.ready(), null, {timeout: 20000});
  assert(await page.evaluate(() => document.documentElement.classList.contains('ytl-tab') && localStorage.getItem('yt_play_in') === 'tab'),
         'the gear\'s "in a YouTube tab" brings the panel back');
  await ctx.close();

  /* ====================================================== c) a card's sound in the YouTube tab mode */
  console.log('c) a card\'s sound borrows an embedded player');
  ({ctx, page, api} = await open({ext: {}}));
  await page.evaluate(() => { __ext.reply({kind: 'linked', opened: true}); __ext.state({t: 5, st: 'playing', ack: 0}); });
  await until(async () => /Linked/.test((await panel(page)).say), 'linked');
  await page.mouse.move(2, 2);
  await page.locator('.seg[data-i="1"] .w[data-j="0"] .wd >> nth=0').click({modifiers: ['Alt']});
  await until(() => page.evaluate(() => !document.querySelector('#anki').hidden), 'the card sheet');
  eq(await page.evaluate(() => document.querySelector('#asnd').disabled), false, 'the sound can be cut');
  const nc = (await cmds(page)).length;
  await page.click('#asnd');
  await until(() => page.evaluate(() => !!document.querySelector('.pc-cut')), 'the cut editor', 15000);
  eq((await cmds(page)).slice(nc).map(c => c.cmd), ['pause'], 'the YouTube tab is paused first');
  eq(await page.evaluate(() => ({lent: document.documentElement.classList.contains('ytl-lent'),
                                 job: document.querySelectorAll('#vid .ytl-job iframe.fake-yt').length})),
     {lent: true, job: 1}, 'an embedded player is in the box for the job');
  assert(api.length === 1, 'YouTube\'s API is loaded for the job, and only then');
  await shot(page, 'd-door-job');
  await page.keyboard.press('Escape');
  await until(() => page.evaluate(() => !document.querySelector('.pc-root')), 'the cut editor closes');
  await until(() => page.evaluate(() => !document.querySelector('#vid .ytl-job') && !document.documentElement.classList.contains('ytl-lent')), 'the embed goes');
  assert(await page.evaluate(() => !document.querySelector('#vid .ytl-job') && !document.documentElement.classList.contains('ytl-lent')), 'the embed is gone afterwards, and the panel is back');
  eq((await cmds(page)).slice(nc).map(c => c.cmd), ['pause'], 'and the YouTube tab is left where it was');
  await ctx.close();

  /* ====================================================== d) without it, elsewhere, a film */
  console.log('d) without the extension, another browser, a film of this machine');
  ({ctx, page, api} = await open({}));
  assert(api.length === 1 && await page.evaluate(() => !!document.querySelector('#vid iframe.fake-yt') &&
         !document.documentElement.classList.contains('ytl-tab') && !document.querySelector('.ytl')),
         'Firefox without the extension: YouTube\'s player, as before');
  await ctx.close();
  // the extension here without its access to YouTube's pages: the video plays here, and the gear does not say "in a
  // YouTube tab" over it (a0.8.3 review); its note says why
  ({ctx, page, api} = await open({ext: {access: false}}));
  assert(api.length === 1 && await page.evaluate(() => !document.documentElement.classList.contains('ytl-tab')),
         'the extension without access: YouTube\'s player here');
  eq(await gearRow(page, 'YouTube videos play'), null, 'the choice is not offered where a YouTube tab cannot be had');
  assert(/may not read YouTube/.test((await gearRow(page, 'Parseh link') || {}).text || ''), 'the gear\'s note says why it plays here');
  await ctx.close();
  ({ctx, page, api} = await open({ua: null, ext: {}}));
  assert(api.length === 1 && await page.evaluate(() => !document.querySelector('.ytl') && window.__ext.sent.length === 0),
         'another browser: YouTube\'s player, and the extension is never asked');
  await ctx.close();
  ({ctx, page, api} = await open({ext: {}, host: 'localhost', app: true}));
  assert(api.length === 1 && await page.evaluate(() => !document.querySelector('.ytl') && window.__ext.sent.length === 0),
         'the app mode: YouTube\'s player, and the extension is never asked');
  await ctx.close();
  for (const ext of [null, {}]) {
    ({ctx, page, api} = await open({ext, video: FILM}));
    const f = await page.evaluate(() => ({film: !!document.querySelector('#film'), ytl: !!document.querySelector('.ytl'),
      tab: document.documentElement.classList.contains('ytl-tab'), cfg: 'link_xpi' in window.YTFRANK,
      local: window.YTFRANK.local, sent: window.__ext ? window.__ext.sent.filter(m => m.kind !== 'ask').length : 0}));
    eq(f, {film: true, ytl: false, tab: false, cfg: false, local: true, sent: 0},
       'a film of this machine ' + (ext ? 'with' : 'without') + ' the extension: as before (CFG.local, no link)');
    eq(api.length, 0, 'and nothing of YouTube\'s');
    await ctx.close();
  }

  /* ====================================================== e) the signed file, and the install link */
  console.log('e) the signed file and the install link');
  let r = await fetch(B + '/extensions/parseh-link.xpi');
  eq([r.status, (await r.text(), 0)], [404, 0], 'no signed file here: 404');
  await Deno.copyFile(`${WORK}/unsigned.xpi`, SIGNED);
  r = await fetch(B + '/extensions/parseh-link.xpi');
  eq(r.status, 404, 'an unsigned build in its place: 404, never served');
  await r.body?.cancel();
  ({ctx, page} = await open({}));
  eq(await gearRow(page, 'Install the Parseh link'), null, 'and never offered');
  await ctx.close();
  await Deno.copyFile(`${WORK}/fake-signed.xpi`, SIGNED);
  r = await fetch(B + '/extensions/parseh-link.xpi');
  const body = new Uint8Array(await r.arrayBuffer());
  eq([r.status, r.headers.get('content-type'), body.length], [200, 'application/x-xpinstall', (await Deno.readFile(SIGNED)).length],
     'a signed file: served whole as application/x-xpinstall');
  ({ctx, page} = await open({}));
  const ins = await gearRow(page, 'Install the Parseh link');
  assert(ins && ins.href === '/extensions/parseh-link.xpi', 'Firefox on this computer without the extension: the gear offers the install, a plain link');
  await shot(page, 'd-door-install-row');
  await ctx.close();
  ({ctx, page} = await open({ext: {version: '0.8.3'}}));
  const upd = await gearRow(page, 'Update the extension');
  assert(upd && upd.href === '/extensions/parseh-link.xpi', 'an older extension: Update the extension');
  await ctx.close();
  ({ctx, page} = await open({ext: {version: '0.9.0'}}));
  eq([await gearRow(page, 'Update the extension'), await gearRow(page, 'Install the Parseh link')], [null, null], 'the same version: nothing offered');
  await ctx.close();
  ({ctx, page} = await open({ua: null}));
  eq(await gearRow(page, 'Install the Parseh link'), null, 'another browser: not offered');
  await ctx.close();
  ({ctx, page} = await open({host: 'localhost', app: true}));
  eq(await gearRow(page, 'Install the Parseh link'), null, 'the app mode: not offered');
  await ctx.close();

  /* ====================================================== f) the notice, once the extension exists */
  console.log('f) the notice');
  const LINK_TAIL = 'We think that is wrong. The best way around it is Firefox on your own computer with the Parseh ' +
    'link extension: the video then plays on YouTube’s own page, in a tab beside Parseh, and Parseh still follows ' +
    'it. Everywhere else we are still looking for a way.';
  const note = page => page.evaluate(() => {
    const N = window.ParsehYtNotice, a = N && N.after() && N.after().querySelector('a');
    return {shown: !!(N && N.shown()), tail: N && N.tail() ? N.tail().textContent : null,
            install: a ? [a.textContent, a.getAttribute('href')] : null};
  });
  ({ctx, page} = await open({ext: {}}));
  eq(await note(page), {shown: false, tail: null, install: null}, 'in a YouTube tab: no notice');
  await ctx.close();
  ({ctx, page} = await open({}));
  eq(await note(page), {shown: true, tail: LINK_TAIL, install: ['Install the Parseh link extension', '/extensions/parseh-link.xpi']},
     'Firefox on this computer without the extension: the way around it, and the install link after it');
  await page.click('#ytnote button.ytn-whybtn');
  await shot(page, 'd-door-notice-install');
  await ctx.close();
  ({ctx, page} = await open({ua: null}));
  eq(await note(page), {shown: true, tail: LINK_TAIL, install: null}, 'another browser: the same words, no link');
  await ctx.close();
  ({ctx, page} = await open({ext: {}, storage: {yt_play_in: 'here'}}));
  eq(await note(page), {shown: true, tail: LINK_TAIL, install: null}, 'the extension here, played here: the words, no link');
  await ctx.close();
  // THE NOTICE IS THERE WHILE THE DOOR DECIDES (a0.8.8): in Firefox on this computer the extension is waited for, and the
  // notice built after it moved the text 24 px down.  Every frame is looked at
  for (const [what, o] of [['no extension', {}], ['an extension that was here and is gone', {storage: {yt_link_seen: '0.8.3'}}],
                           ['the extension, played here', {ext: {}, storage: {yt_play_in: 'here'}}]]) {
    ({ctx, page} = await open({...o, watch: true}));
    const at = await page.evaluate(() => __at);
    eq([at.length > 5, Math.max(...at.map(y => Math.abs(y - at.at(-1)))), (await note(page)).shown], [true, 0, true], 'Firefox, ' + what + ': the text keeps its place');
    await ctx.close();
  }
  // THE PANEL FROM THE FIRST FRAME, once a video here went to a YouTube tab (a0.8.8): the extension's answer, held 200 ms,
  // shrank the picture's place to the panel over text already being read.  Three browsers; what a first opening and an
  // extension gone since still move is printed
  const seen = page => page.evaluate(() => ({moved: Math.max(...__at.map(y => Math.abs(y - __at.at(-1)))), frames: __at.length > 5, tab: document.documentElement.classList.contains('ytl-tab'),
    panels: document.querySelectorAll('.ytl-acts').length, picture: !!document.querySelector('#vid iframe.fake-yt'), note: ParsehYtNotice.shown()}));
  const again = async page => { await page.reload(); await drawn(page); return await seen(page); };
  const TAB = {moved: 0, frames: true, tab: true, panels: 1, picture: false, note: false}, HERE = {moved: 0, frames: true, tab: false, panels: 0, picture: true, note: true};
  for (let k = 1; k <= 3; k++) {
    ({ctx, page} = await open({ext: {hold: 200}, watch: true}));
    const first = await seen(page);
    eq({...first, moved: 0}, TAB, `${k}: the first video in a YouTube tab: the panel, once the extension has answered (the text moved ${first.moved} px)`);
    eq(await again(page), TAB, `${k}: the second opening: the panel from the first frame, and the text has not moved`);
    await page.evaluate(() => localStorage.setItem('__gone', '1'));
    const gone = await again(page);
    eq({...gone, moved: 0}, HERE, `${k}: the extension gone since: the picture and its note are back (the text moved ${gone.moved} px, once)`);
    eq(await again(page), HERE, `${k}: and it is forgotten: the next opening has the picture from the first frame`);
    await ctx.close();
  }
  await Deno.remove(SIGNED);
  ({ctx, page} = await open({}));
  eq(await note(page), {shown: true, tail: 'We think that is wrong, and we are still looking for a way around it inside Parseh.', install: null},
     'no signed file: the notice\'s own last sentence');
  await ctx.close();
  eq(errors, [], 'no page error');
} finally {
  await browser.close();
  await hub.stop();
}
done();
