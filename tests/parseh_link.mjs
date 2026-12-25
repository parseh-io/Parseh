// SPDX-License-Identifier: GPL-3.0-or-later
// THE PARSEH LINK EXTENSION (extensions/parseh-link, a0.8.3), in a real Firefox, against stand-in pages.
//   PARSEH_PYTHON=python3 deno run --allow-all tests/parseh_link.mjs
//   (Firefox and geckodriver: tests/lib/firefox_webdriver.mjs says where they are looked for)
//
// The extension is installed as a temporary add-on in a fresh profile.  YouTube's page is a stand-in served
// here under YouTube's own name (a <video> inside #movie_player, as YouTube's page has it), and so is a
// Parseh page on each loopback name and on a name that is not one.  Held:
//   a) a Parseh page on a loopback address is told the extension is there (protocol 1, its version, its
//      access), and is linked to the YouTube tab it opened, playing its video;
//   b) the YouTube tab reports its state on every change and about ten times a second while it plays, and
//      obeys the four commands (play, pause, seek, speed) -- and nothing outside them;
//   c) while YouTube says an ad plays, the report says "ad" with no time, and every command is ignored;
//   d) the YouTube tab going to another video ends the link ("moved"); coming back links again; closing the
//      tab ends it ("closed"); Firefox refusing a play is said ("refused");
//   e) a page that is not on a loopback address hears nothing and moves nothing;
//   f) the extension writes nothing to either page;
//   g) the REAL video door, served by the real hub, with the real extension: no player of YouTube's in it,
//      linked to a YouTube tab already open on its video, a tap on a line seeks and plays that tab, the
//      line being said follows it, the speed goes to it, and a closed tab is said.
import {launch, youtubeCert, silentWav, ranged} from './lib/firefox_webdriver.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
const EXT = `${root}/extensions/parseh-link`;
const sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0;
const assert = (v, m) => { if (!v) throw new Error('FAIL: ' + m); passed++; console.log('  ok', m); };

const WORK = await Deno.makeTempDir({prefix: 'parseh-link-'});
const ID = 'AbCdEfGhIjK', OTHER = 'ZyXwVuTsRqP';
const WAV = silentWav(60);
const {key, cert} = await youtubeCert(WORK);

// ---- YouTube's stand-in: https://www.youtube.com:<port>/watch?v=<id>
const YT_PAGE = `<!doctype html><html><head><meta charset="utf-8"><title>stand-in</title></head><body>
<div id="movie_player" class="html5-video-player"><video class="html5-main-video" src="/media.wav" preload="auto"></video></div>
<script>
window.__mut = [];
new MutationObserver(function (l) { l.forEach(function (m) { window.__mut.push(m.type + ' ' + (m.attributeName || '') + ' ' + m.target.nodeName); }); })
  .observe(document, {subtree: true, childList: true, attributes: true, characterData: true});
window.__go = function (id) { history.pushState({}, '', '/watch?v=' + id); };
</script></body></html>`;
const ytServer = Deno.serve({hostname: '127.0.0.1', port: 0, cert, key, onListen() {}}, req => {
  const u = new URL(req.url);
  if (u.pathname === '/media.wav') return ranged(req, WAV, 'audio/wav');
  if (u.pathname === '/watch') return new Response(YT_PAGE, {headers: {'content-type': 'text/html'}});
  return new Response('', {status: 404});
});
const YT = `https://www.youtube.com:${ytServer.addr.port}`;

// ---- Parseh's stand-in: a page that speaks the extension's protocol and records what it hears
const DOOR = `<!doctype html><html><head><meta charset="utf-8"><title>door</title><script>
window.__got = [];
window.__mut = [];
addEventListener('message', function (e) {
  if (e.source === window && e.data && e.data.from === 'parseh-link') window.__got.push(e.data);
});
window.__send = function (m) { m.to = 'parseh-link'; postMessage(m, location.origin); };
window.__send({kind: 'ask'});
document.addEventListener('DOMContentLoaded', function () {
  new MutationObserver(function (l) { l.forEach(function (m) { window.__mut.push(m.type + ' ' + (m.attributeName || '') + ' ' + m.target.nodeName + ' ' + [].map.call(m.addedNodes, function (n) { return n.nodeName; }).join()); }); })
    .observe(document, {subtree: true, childList: true, attributes: true, characterData: true});
});
</script></head><body><a id="open" target="_blank" rel="noreferrer" href="${YT}/watch?v=${ID}">Play on YouTube</a></body></html>`;
const doorHandler = () => new Response(DOOR, {headers: {'content-type': 'text/html'}});
const door4 = Deno.serve({hostname: '127.0.0.1', port: 0, onListen() {}}, doorHandler);
const P = door4.addr.port;
let door6 = null;
try { door6 = Deno.serve({hostname: '::1', port: P, onListen() {}}, doorHandler); } catch (_) { door6 = null; }

// the real hub, for part g: one YouTube video on a temporary tree (tests/cardkit_harness.py's serve_it)
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('SHOTS') || '';
let hub = null;
async function startHub() {
  const SERVE = String.raw`
import json, os, sys
from pathlib import Path
tmp, port, vid = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
repo = Path.cwd()
sys.path[:0] = [str(repo / p) for p in ('markdown/exlex', 'markdown/app', 'youtube/lib', 'lib', 'tests', '.')]
root = tmp / 'root'
(root / 'youtube').mkdir(parents=True)
os.symlink(str(repo / 'lib'), str(root / 'lib'))
os.symlink(str(repo / 'youtube' / 'lib'), str(root / 'youtube' / 'lib'))
for d in ('library', 'exercises', 'anki'):
    (tmp / d).mkdir()
dst = root / 'youtube' / 'videos' / 'english' / vid
dst.mkdir(parents=True)
(dst / 'video.json').write_text(json.dumps({'id': vid, 'url': 'https://www.youtube.com/watch?v=' + vid, 'title': 'Market',
    'title_native': 'Market', 'channel': 'Somebody', 'language': 'en', 'gloss': 'en', 'duration': '1:00'}), encoding='utf-8')
segs = [{'start': 0, 'text': 'Hello there.'}, {'start': 16, 'text': 'The market opens early.'}, {'start': 30, 'text': 'Bring a bag.'}]
(dst / 'annotations.json').write_text(json.dumps({'video': vid, 'language': 'en', 'segments': segs}), encoding='utf-8')
import cardkit_harness
cardkit_harness.serve_it(tmp, port, False, 'tray')
`;
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
  const hubDir = `${WORK}/hub`;
  await Deno.mkdir(hubDir);
  hub = new Deno.Command(PY, {args: ['-c', SERVE, hubDir, String(port), ID], cwd: root, stdout: 'null', stderr: 'null'}).spawn();
  for (const t = Date.now();;) {
    try { const r = await fetch(`http://127.0.0.1:${port}/`); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    if (Date.now() - t > 90000) throw Error('the hub did not start');
    await sleep(250);
  }
  return port;
}

const ff = await launch({work: WORK});
const got = (kind) => ff.js(`var k = arguments[0]; return window.__got.filter(function (m) { return m.kind === k; });`, kind);
const lastState = () => ff.js(`var s = window.__got.filter(function (m) { return m.kind === 'state'; }); return s.length ? s[s.length - 1].s : null;`);
const send = (m) => ff.js(`window.__send(arguments[0]);`, m);
const ytVideo = () => ff.js(`var v = document.querySelector('video'); return {paused: v.paused, t: v.currentTime, rate: v.playbackRate};`);
let seq = 0;
const cmd = (c) => send({kind: 'cmd', c: Object.assign({seq: ++seq}, c)});
const waitState = (pred, what, ms = 8000) => ff.waitFor(
  `var s = window.__got.filter(function (m) { return m.kind === 'state'; }); var x = s.length ? s[s.length - 1].s : null;
   return x && (${pred}) ? x : null;`, what, ms);

try {
  await ff.install(EXT);
  console.log('a) a Parseh page on a loopback address, told and linked');
  await ff.go(`http://127.0.0.1:${P}/door`);
  const doorTab = await ff.handle();
  const hello = await ff.waitFor(`var h = window.__got.filter(function (m) { return m.kind === 'hello'; }); return h.length ? h[h.length - 1] : null;`, 'the hello');
  assert(hello.v === 1, 'the hello carries protocol 1');
  assert(hello.version === JSON.parse(await Deno.readTextFile(`${EXT}/manifest.json`)).version, 'and the extension\'s version');
  assert(hello.access === true, 'and says it may read YouTube\'s pages');
  await send({kind: 'want', video: ID});
  await ff.waitFor(`return window.__got.some(function (m) { return m.kind === 'waiting'; });`, 'waiting');
  assert(true, 'with no YouTube tab yet, it is waiting');
  const before = await ff.handles();
  await ff.click('#open');
  let ytTab = null;
  for (let k = 0; k < 50 && !ytTab; k++) { ytTab = (await ff.handles()).find(h => !before.includes(h)); await sleep(100); }
  assert(ytTab, 'a click on the page\'s own link opens YouTube\'s page in a new tab');
  await ff.waitFor(`return window.__got.some(function (m) { return m.kind === 'linked'; });`, 'linked');
  // WebDriver's own click marks the link it pressed (a style attribute): what is counted is what follows
  await ff.js(`window.__mut = [];`);
  const linked = (await got('linked'))[0];
  assert(linked.opened === true, 'linked to the tab this page opened (Firefox\'s openerTabId)');
  await ff.to(ytTab);
  await ff.waitFor(`return document.querySelector('video').readyState >= 1;`, 'the stand-in video loading');
  const ytHtml = await ff.js(`return document.documentElement.outerHTML;`);
  await ff.to(doorTab);
  const s0 = await waitState(`x.video === '${ID}' && x.d > 59`, 'a state with the length');
  assert(s0.st === 'paused' || s0.st === 'unstarted', 'it reports the video as not playing: ' + s0.st);
  assert(s0.ad === false && s0.t === 0 && s0.rate === 1, 'with its time, speed and no ad');

  console.log('b) reports, and the four commands');
  await cmd({cmd: 'play'});
  const s1 = await waitState(`x.st === 'playing' && x.ack >= ${seq}`, 'playing');
  assert(s1.ack === seq, 'play: the report says it plays, and acknowledges the command');
  const n0 = (await got('state')).length;
  await sleep(1000);
  const n1 = (await got('state')).length;
  assert(n1 - n0 >= 6 && n1 - n0 <= 14, `about ten reports a second while it plays (${n1 - n0} in 1 s)`);
  await ff.to(ytTab);
  assert(!(await ytVideo()).paused, 'the YouTube tab\'s video really plays');
  await ff.to(doorTab);
  await cmd({cmd: 'seek', t: 20});
  const s2 = await waitState(`x.ack >= ${seq} && x.t >= 20 && x.t < 22`, 'the seek');
  assert(s2.t >= 20, 'seek: the video goes to 20 s');
  await cmd({cmd: 'rate', r: 1.5});
  await waitState(`x.ack >= ${seq} && x.rate === 1.5`, 'the speed');
  await ff.to(ytTab);
  assert((await ytVideo()).rate === 1.5, 'speed: the video plays at 1.5×');
  await ff.to(doorTab);
  await cmd({cmd: 'pause'});
  await waitState(`x.ack >= ${seq} && x.st === 'paused'`, 'the pause');
  await ff.to(ytTab);
  const atPause = await ytVideo();
  assert(atPause.paused, 'pause: the video is paused');
  await ff.to(doorTab);
  // nothing outside the four, and nothing out of range
  for (const bad of [{cmd: 'eval', code: 'alert(1)'}, {cmd: 'seek', t: -5}, {cmd: 'seek', t: '5'}, {cmd: 'rate', r: 100},
                     {cmd: 'rate', r: 'fast'}, {cmd: 'mute'}, {cmd: 'stop'}])
    await send({kind: 'cmd', c: bad});
  await send({kind: 'navigate', url: 'https://example.com/'});
  await sleep(600);
  await ff.to(ytTab);
  const after = await ytVideo();
  assert(after.paused && Math.abs(after.t - atPause.t) < 0.01 && after.rate === 1.5,
         'commands outside the four, or out of range, do nothing');
  assert(await ff.js(`return location.pathname + location.search;`) === `/watch?v=${ID}`, 'and the tab stays where it is');

  console.log('c) an ad');
  assert((await ff.js(`return window.__mut.length;`)) === 0, 'the extension has written nothing to YouTube\'s page');
  assert(await ff.js(`return document.documentElement.outerHTML;`) === ytHtml, 'its page is byte for byte as it was');
  await ff.js(`document.getElementById('movie_player').classList.add('ad-showing');`);
  await ff.to(doorTab);
  const sa = await waitState(`x.ad === true`, 'the ad');
  assert(sa.t === null && sa.d === null && sa.rate === null, 'during an ad: "ad", and no time, length or speed');
  await cmd({cmd: 'play'});
  await cmd({cmd: 'seek', t: 50});
  await cmd({cmd: 'rate', r: 2});
  await waitState(`x.ack >= ${seq}`, 'the ad\'s acknowledgements');
  await sleep(300);
  await ff.to(ytTab);
  const duringAd = await ytVideo();
  assert(duringAd.paused && Math.abs(duringAd.t - atPause.t) < 0.01 && duringAd.rate === 1.5,
         'every command is ignored while the ad plays');
  await ff.js(`document.getElementById('movie_player').classList.remove('ad-showing');`);
  await ff.to(doorTab);
  await waitState(`x.ad === false && x.t !== null`, 'the end of the ad');
  assert(true, 'the ad over, the time is reported again');

  console.log('d) another video, back again, a refused play, a closed tab');
  await ff.to(ytTab);
  await ff.js(`window.__go(arguments[0]);`, OTHER);
  await ff.to(doorTab);
  await ff.waitFor(`return window.__got.some(function (m) { return m.kind === 'lost' && m.why === 'moved'; });`, 'lost: moved');
  assert(true, 'the YouTube tab going to another video ends the link: "moved"');
  const linksBefore = (await got('linked')).length;
  await ff.to(ytTab);
  await ff.js(`window.__go(arguments[0]);`, ID);
  await ff.to(doorTab);
  await ff.waitFor(`return window.__got.filter(function (m) { return m.kind === 'linked'; }).length > ${linksBefore};`, 'linked again');
  assert(true, 'back on the video, the tab is linked again');
  // Firefox refusing a play: every autoplay blocked, and the YouTube page loaded afresh with no press on it
  await ff.chrome(`Services.prefs.setIntPref('media.autoplay.default', 5);`);
  await ff.to(ytTab);
  await ff.go(`${YT}/watch?v=${ID}`);
  await ff.waitFor(`return document.querySelector('video').readyState >= 1;`, 'the reloaded stand-in');
  await ff.to(doorTab);
  await ff.waitFor(`var l = window.__got.filter(function (m) { return m.kind === 'linked'; }); return l.length > ${linksBefore + 1};`, 'linked after the reload');
  await cmd({cmd: 'play'});
  await ff.waitFor(`return window.__got.some(function (m) { return m.kind === 'refused' && m.cmd === 'play'; });`, 'refused');
  assert(true, 'a play Firefox refuses is said: "refused"');
  await ff.chrome(`Services.prefs.setIntPref('media.autoplay.default', 0);`);
  await ff.to(ytTab);
  await ff.closeTab();
  await ff.to(doorTab);
  await ff.waitFor(`return window.__got.some(function (m) { return m.kind === 'lost' && m.why === 'closed'; });`, 'lost: closed');
  assert(true, 'the YouTube tab closed ends the link: "closed"');
  const dmut = await ff.js(`return window.__mut;`);
  assert(dmut.length === 0, 'the extension has written nothing to Parseh\'s page ' + JSON.stringify(dmut));

  console.log('e) the loopback names, and a page that is not on one');
  for (const host of ['localhost', door6 ? '[::1]' : null].filter(Boolean)) {
    await ff.go(`http://${host}:${P}/door`);
    await ff.waitFor(`return window.__got.some(function (m) { return m.kind === 'hello'; });`, 'hello on ' + host);
    assert(true, 'told on ' + host);
  }
  // a YouTube tab playing ID, and a page on parseh.example (this machine, but not a loopback name)
  await ff.go(`${YT}/watch?v=${ID}`);
  await ff.waitFor(`return document.querySelector('video').readyState >= 1;`, 'the stand-in video');
  const yt2 = await ff.handle();
  const pe = await ff.newTab();
  await ff.to(pe);
  await ff.go(`http://parseh.example:${P}/door`);
  await sleep(1500);
  assert((await ff.js(`return window.__got.length;`)) === 0, 'a page that is not on a loopback address hears nothing');
  await ff.js(`window.__send({kind: 'want', video: arguments[0]}); window.__send({kind: 'cmd', c: {cmd: 'seek', t: 33, seq: 1}});
               window.__send({kind: 'cmd', c: {cmd: 'play', seq: 2}});`, ID);
  await sleep(800);
  await ff.to(yt2);
  const untouched = await ytVideo();
  assert(untouched.paused && untouched.t < 1, 'and its commands move nothing');
  if (!door6) console.log('  (no IPv6 loopback on this machine: [::1] not tried)');

  console.log('g) the real door');
  // part e's YouTube tab closed: it plays the same video, and would be linked first
  await ff.closeTab();
  await ff.to(pe);
  const hubPort = await startHub();
  await ff.go(`http://127.0.0.1:${hubPort}/youtube/v/${ID}/`);
  const door = await ff.handle();
  await ff.waitFor(`return window.ParsehPlayer && ParsehPlayer.ready() && document.querySelectorAll('#segs .seg').length === 3;`, 'the door', 30000);
  assert(await ff.js(`return document.documentElement.classList.contains('ytl-tab') && !document.querySelector('script[src*="iframe_api"]') &&
                      !document.querySelector('#vid iframe') && !window.YT;`), 'the door plays in a YouTube tab: no IFrame API, no frame');
  // a YouTube tab already open on the video (YouTube's own address is on port 443, the stand-in's is not,
  // so the tab is opened here rather than by the panel's link): the door links to it
  const yt3 = await ff.newTab();
  await ff.to(yt3);
  await ff.go(`${YT}/watch?v=${ID}`);
  await ff.waitFor(`return document.querySelector('video').readyState >= 1;`, 'the stand-in video');
  await ff.to(door);
  await ff.waitFor(`return /Linked to YouTube/.test(document.querySelector('.ytl-say').textContent);`, 'the door linked');
  assert(true, 'the door links to the tab that is already there');
  await ff.click('.seg[data-i="1"] .lab');
  await ff.waitFor(`return document.querySelector('.seg[data-i="1"]').classList.contains('on-air') && !ParsehPlayer.paused();`, 'the line followed');
  await ff.to(yt3);
  const v3 = await ytVideo();
  assert(!v3.paused && v3.t >= 16 && v3.t < 20, `a tap on a line plays the YouTube tab from it (${v3.t.toFixed(2)} s)`);
  await ff.to(door);
  await ff.js(`ParsehPlayer.setRate(1.25);`);
  await ff.waitFor(`return ParsehPlayer.rate() === 1.25 && /playing/.test(document.querySelector('.ytl-say').textContent);`, 'the speed');
  await ff.to(yt3);
  assert((await ytVideo()).rate === 1.25, 'the speed chip\'s speed goes to the YouTube tab');
  await ff.to(door);
  await ff.js(`ParsehPlayer.pause();`);
  await ff.waitFor(`return ParsehPlayer.paused() && /paused/.test(document.querySelector('.ytl-say').textContent);`, 'paused');
  if (SHOTS) await ff.shot(`${SHOTS}/d-firefox-door-linked.png`);
  await ff.to(yt3);
  assert((await ytVideo()).paused, 'pause from the door pauses the YouTube tab');
  await ff.closeTab();
  await ff.to(door);
  await ff.waitFor(`return /was closed/.test(document.querySelector('.ytl-say').textContent);`, 'the lost line');
  assert(await ff.js(`return !document.querySelector('#vid iframe') && !window.YT;`), 'a closed tab is said, and nothing starts here by itself');
} finally {
  await ff.quit();
  if (hub) { try { hub.kill('SIGTERM'); } catch (_) {} try { await hub.status; } catch (_) {} }
  await ytServer.shutdown();
  await door4.shutdown();
  if (door6) await door6.shutdown();
  try { await Deno.remove(WORK, {recursive: true}); } catch (_) {}
}
console.log(`\nparseh_link: ${passed} checks passed`);
