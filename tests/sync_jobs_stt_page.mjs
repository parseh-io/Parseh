// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/sync_jobs_stt_page.mjs
//
// A TRANSCRIPTION LENT BY ITS SOUND, from the add page (a0.7.0, lane D2; lib/jobs.js,
// lib/syncjobs.py "transcribe", lib/sttjobs.py), driven in Chromium.
// Two real installs paired over TLS (tests/sync_harness.py).  B has no speech to text and
// "send" on; A has it (SYNC_JOBS_FAKE "stt": tests/addstt_fakes.py, the real job and worker with
// the faster-whisper stand-in) and "accept" on.  On B's add page, with a YouTube link:
//   the block offers A's model (B has none), the choice above the button says why B cannot and starts on A ->
//   Transcribe -> the video is put in its frame and "Start recording" records
//   it -> the pieces go to B as always -> the page says "Waiting for A…" / "On A…" ->
//   the transcript A made is in B's USUAL review -> "Use" puts it in the box.
// FAKED: Whisper (above), and THE TAB CAPTURE: youtube/lib/tabcapture.js is answered by a
// stand-in whose embed() gives a player that does nothing and whose record() hands the page
// four seconds of a tone in two pieces, a mark and the peaks, then "ended" -- the page's own
// sending of the pieces, marks, wave and seal are the real ones.  YouTube is never reached.
import { startServer } from './lib/server.mjs';
import { check, done, failed as fail, until } from './lib/check.mjs';
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const TURBO = 'large-v3-turbo';
const FAKE = {deadline: 20, caps_ttl: 1, timeout: 4};
async function start(name, stt) {
  const srv = await startServer({harness: 'tests/sync_harness.py', args: ['serve', '{tree}', '{port}'],
    env: {SYNC_JOBS_FAKE: JSON.stringify({...FAKE, stt}), PARSEH_PARENT_PID: String(Deno.pid)}});
  return {name, tree: srv.tree, port: srv.port, srv};
}
async function post(inst, route, body) {
  const r = await fetch(`http://127.0.0.1:${inst.port}${route}`, {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  return {status: r.status, j: await r.json()};
}
async function up(inst) {
  await until(async () => { const r = await post(inst, '/settings/api/devices/state'); return r.status === 200 && r.j.this.key; },
              inst.name + ' to answer with its key', {ms: 90000, every: 300});
}
const write = (p, t) => { Deno.mkdirSync(p.replace(/\/[^/]*$/, ''), {recursive: true}); Deno.writeTextFileSync(p, t); };

// the tab capture's stand-in (see the head of this file)
const FAKE_CAPTURE = `
(function () {
  function player() {
    var t = 0, state = 5;
    return {getCurrentTime: function () { return t; }, getDuration: function () { return 4; },
      getPlayerState: function () { return state; }, seekTo: function (s) { t = s; },
      playVideo: function () { state = 1; }, pauseVideo: function () { state = 2; },
      mute: function () {}, unMute: function () {}, isMuted: function () { return false; },
      setVolume: function () {}, getVolume: function () { return 100; }, destroy: function () {},
      getIframe: function () { return document.createElement('iframe'); }};
  }
  function tone(n, from) {
    var a = new Int16Array(n);
    for (var i = 0; i < n; i++) a[i] = Math.round(12000 * Math.sin(2 * Math.PI * 440 * (from + i) / 16000));
    return a;
  }
  window.__captured = 0;
  window.ParsehTabCapture = {
    capability: function () { return {ok: true, why: ''}; }, problem: function () { return ''; },
    busy: function () { return false; }, release: function () {}, share: function () { return Promise.resolve(); },
    embed: function (box) { box.appendChild(document.createElement('div')); return Promise.resolve(player()); },
    record: function (o) {
      var ctl = {state: 'recording', stop: function () {}};
      ctl.promise = Promise.resolve().then(function () {
        if (o.onStart) o.onStart();
        var half = 32000, a = tone(half, 0), b = tone(half, half);
        return o.onChunk(a, 0, null).then(function () {
          if (o.onProgress) o.onProgress(2, 4);
          return o.onChunk(b, half, null);
        }).then(function () {
          window.__captured = 2 * half;
          if (o.onMark) { o.onMark(0, 0); o.onMark(64000, 4); }
          if (o.onPeaks) o.onPeaks([0.1, 0.5, 0.9, 0.5, 0.1, 0.5, 0.9, 0.5], 2);
          ctl.state = 'ended';
          return {reason: 'ended'};
        });
      });
      return ctl;
    }
  };
})();`;

let browser, A, B;
try {
  A = await start('A', {runtime: true, models: [TURBO], segments: [[0.0, 1.5, ' uno due tre'], [2.0, 3.5, ' quattro cinque']]});
  B = await start('B', {runtime: false, models: []});
  await up(A); await up(B);
  const offer = (await post(A, '/settings/api/devices/pair-start')).j;
  const paired = await post(B, '/settings/api/devices/pair-enter',
    {code: offer.said, address: `127.0.0.1:${A.port}`, fingerprint: offer.fingerprint});
  check(paired.status === 200, 'B paired with A');
  write(`${B.tree}/config/sync/jobs-switches.json`, JSON.stringify({send: true}));
  write(`${A.tree}/config/sync/jobs-switches.json`, JSON.stringify({accept: true}));
  // the server's own lib/ and youtube/lib/, as the toolbox serves them from its root (tests/add_stt.mjs does the same)
  Deno.symlinkSync(`${root}/lib`, `${B.tree}/root/lib`);
  Deno.symlinkSync(`${root}/youtube/lib`, `${B.tree}/root/youtube/lib`);

  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  const context = await browser.newContext({viewport: {width: 1280, height: 900}});
  await context.route(/^https?:\/\/(?!127\.0\.0\.1|localhost)/, r => r.abort());
  await context.route(/\/youtube\/lib\/tabcapture\.js(\?.*)?$/, r => r.fulfill({status: 200,
    contentType: 'text/javascript', body: FAKE_CAPTURE}));
  const page = await context.newPage();
  const errors = [], calls = [];
  page.on('pageerror', e => errors.push(String(e)));
  page.on('dialog', d => d.accept());
  page.on('request', q => { const u = new URL(q.url()); if (/transcribe\//.test(u.pathname)) calls.push(u.pathname.replace(/^.*transcribe\//, '')); });
  page.on('response', r => { if (r.status() >= 400 && !(r.status() === 409 && /transcribe\/start$/.test(r.url()))) errors.push(r.status() + ' ' + r.url()); });
  await page.goto(`http://localhost:${B.port}/youtube/add/?src=yt&by=empty`);
  await page.waitForSelector('#transcript', {state: 'visible'});
  await page.fill('#url', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ');
  await page.selectOption('#lang', 'it');
  await page.waitForFunction(() => { const s = document.getElementById('stt'); return s && !s.hidden; }, null, {timeout: 20000});
  const ph = () => page.evaluate(() => document.getElementById('stt').getAttribute('data-state'));
  await until(async () => (await ph()) === 'idle', 'the block offers transcription', {ms: 20000, every: 150});
  const models = await page.$$eval('#stt_model option', os => os.map(o => o.value));
  check(models.includes(TURBO), "the block offers A's model though B has none: " + models.join(','));
  // WHERE, before the press (a0.8.8): B says why it cannot, A what it has, and A alone is chosen
  const where = page.locator('#stt_where'), name = () => where.getAttribute('data-pj-place');
  await until(async () => (await name()) && (await name()) !== 'here', 'the one computer that can is chosen', {ms: 20000, every: 150});
  const said = (await where.innerText()).replace(/\s+/g, ' ');
  check(/This computer: .*speech to text is not installed/.test(said), 'the choice says why B cannot: ' + said);
  check(/: Whisper large-v3-turbo/.test(said), 'and what A has');
  check(/The sound goes from here to that computer/.test(await page.textContent('#stt')), 'it says where the sound goes');
  await page.click('#stt_go');
  const panel = page.locator('.pj-panel');
  await until(async () => (await ph()) === 'ready', 'the video in its frame, waiting for "Start recording"', {ms: 20000, every: 150});
  check(!(await panel.isVisible().catch(() => false)), 'no panel: the page follows its own job');
  await page.click('#stt_rec');
  const seen = new Set();
  await until(async () => {
    const s = (await page.textContent('#stt_say').catch(() => '')) || (await page.evaluate(() => {
      const e = document.querySelector('#stt [role=status]'); return e ? e.textContent : ''; }));
    if (s) seen.add(s.replace(/:.*$/, '').trim());
    return (await ph()) === 'review';
  }, 'the transcript in the review', {ms: 120000, every: 150});
  console.log('  the page said:', [...seen].join(' | '));
  check([...seen].some(s => /^(Waiting for |On |Receiving the recording)/.test(s)),
        'the page said where the work was ("waiting for A" / "on A")');
  check(calls.filter(c => /^audio/.test(c)).length >= 2, 'the recording went to B in pieces: ' + calls.join(','));
  const review = await page.textContent('#stt_workspace');
  check(/uno/.test(review) && /quattro/.test(review), "A's transcript is in B's review");

  await page.click('#stt_use');
  await until(async () => (await ph()) === 'idle', 'Use finishes the review', {ms: 20000, every: 150});
  const box = await page.inputValue('#transcript');
  check(/uno due tre/.test(box) && /quattro cinque/.test(box), 'Use puts it in the box: ' + box.replace(/\s+/g, ' ').slice(0, 80));
  check(/Transcribed on /.test(await page.textContent('#stt')), 'once used, the page says where it was transcribed');
  check(errors.length === 0, 'no error in the page: ' + errors.join(' / '));
} catch (e) {
  fail(String(e && e.stack || e));
} finally {
  if (browser) await browser.close();
  for (const i of [A, B]) if (i) await i.srv.stop().catch(e => fail(String(e && e.message || e)));
}
done();
