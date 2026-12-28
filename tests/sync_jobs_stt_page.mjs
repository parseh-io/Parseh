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
// Then again with a B that has Whisper too (a0.8.8): A is chosen, whose line says the sound is recorded here; A falls silent
// (SIGSTOP) as the recording is sent; the page and the list of tasks say since when it is waited for, also after a
// reload; chosen again, it runs on B with the recording already made.
// Then the exact word times alone sent to A, silent (wordTimes, below): kept as Whisper's own, or sent to D instead.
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
async function start(name, stt, more = {}) {
  const srv = await startServer({harness: 'tests/sync_harness.py', args: ['serve', '{tree}', '{port}'],
    env: {SYNC_JOBS_FAKE: JSON.stringify({...FAKE, ...more, stt}), PARSEH_PARENT_PID: String(Deno.pid)}});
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

let browser, A, B, D;
const SEG = [[0.0, 1.5, ' uno due tre'], [2.0, 3.5, ' quattro cinque']];
for (const again of [false, true]) try {
  browser = A = B = null;
  if (again) console.log('chosen again:');
  A = await start('A', {runtime: true, models: [TURBO], segments: SEG});
  B = await start('B', again ? {runtime: true, models: [TURBO], segments: SEG} : {runtime: false, models: []});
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
  if (again) { await silent(page, where, ph, context); check(errors.length === 0, 'no error in the page: ' + errors.join(' / ')); continue; }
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

async function silent(page, where, ph, context) {
  const flat = s => String(s || '').replace(/\s+/g, ' ').trim(), shots = Deno.env.get('SHOTS');
  const shot = async name => { if (shots) { Deno.mkdirSync(shots, {recursive: true}); await page.screenshot({path: `${shots}/${name}.png`}); } };
  const far = where.locator('label.pj-place:has(input:not([value=here]))');
  await until(async () => await far.count() === 1 && await far.locator('input').isEnabled(), 'both can: a choice', {ms: 20000, every: 150});
  check(/The sound is recorded on this computer as it plays; .+ transcribes it\./.test(flat(await far.innerText())), 'its line, before the press: ' + flat(await far.innerText()));
  check(!/recorded/.test(flat(await where.locator('label.pj-place:has(input[value=here])').innerText())), 'and nothing of it in this computer\'s');
  await far.click();
  await shot('youtube-before');
  await page.click('#stt_go');
  await until(async () => (await ph()) === 'ready', 'the video in its frame', {ms: 20000, every: 150});
  A.srv.pause();
  await page.click('#stt_rec');
  const line = async () => flat(await page.textContent('#stt_say'));
  await until(async () => /^Waiting for .+ since \d\d:\d\d: it does not answer/.test(await line()), 'silent: the page says since when', {ms: 60000, every: 200, show: line});
  await page.locator('#stt_again').waitFor({state: 'visible'});
  check(!(await page.locator('#stt_again button').first().isEnabled()), 'the computer that is silent is not a new place');
  await shot('youtube-silent');
  const other = await context.newPage();
  await other.goto(`http://localhost:${B.port}/books/`);
  const tasks = async () => await other.evaluate(() => fetch('/__activity').then(r => r.json()).then(j => j.running));
  const mine = (await tasks()).filter(t => /YouTube/.test(t.label));
  check(mine.length === 1 && /Waiting for .+ since \d\d:\d\d: it does not answer/.test(mine[0].stage) &&
        (mine[0].act || []).map(a => a.label).join() === 'Cancel,Choose again', 'the list of tasks says the same, on another page: ' + JSON.stringify(mine.map(t => [t.label, t.stage])));
  await other.close();
  await page.reload();
  await until(async () => await page.locator('#stt_again').isVisible(), 'after a reload it is still waited for, and can be chosen again', {ms: 30000, every: 200, show: async () => await ph() + ' ' + await line()});
  await page.locator('#stt_stuck label.pj-place:has(input[value=here])').click();
  await page.locator('#stt_again button', {hasText: 'Do it here instead'}).click();
  await until(async () => (await ph()) === 'review', 'chosen again, it is transcribed here with the recording already made', {ms: 60000, every: 200, show: async () => await ph() + ' ' + await line() + ' ' + flat(await page.textContent('#stt_note'))});
  check(/uno/.test(await page.textContent('#stt_workspace')), 'and its transcript is in the review');
  A.srv.resume();
}
/* THE EXACT WORD TIMES ALONE ON A PAIRED COMPUTER THAT FALLS SILENT (a0.8.8): B transcribes with its own Whisper and has no
   aligner for Italian; A and D have one (the harness's stand-in, "words").  A silent: the wait is said since when, on the
   page, in the list of tasks and after a reload; "Keep Whisper's own word times" ends it without them; done again,
   "Choose again" sends them to D, with the transcription already made. */
async function wordTimes() {
  console.log('exact word times on a silent computer:');
  const flat = s => String(s || '').replace(/\s+/g, ' ').trim(), shots = Deno.env.get('SHOTS');
  const aligner = {stt: {runtime: false, models: []}, words: true, caps: {aligners: ['it']}};
  A = await start('A', aligner.stt, aligner); D = await start('D', aligner.stt, aligner);
  B = await start('B', {runtime: true, models: [TURBO], segments: SEG});
  for (const i of [A, B, D]) await up(i);
  const id = {};
  for (const i of [A, D]) {
    const offer = (await post(i, '/settings/api/devices/pair-start')).j;
    const r = await post(B, '/settings/api/devices/pair-enter', {code: offer.said, address: `127.0.0.1:${i.port}`, fingerprint: offer.fingerprint});
    check(r.status === 200, 'B paired with ' + i.name); id[i.name] = r.j.partner.id;
    write(`${i.tree}/config/sync/jobs-switches.json`, JSON.stringify({accept: true}));
  }
  write(`${B.tree}/config/sync/jobs-switches.json`, JSON.stringify({send: true}));
  Deno.symlinkSync(`${root}/lib`, `${B.tree}/root/lib`);
  Deno.symlinkSync(`${root}/youtube/lib`, `${B.tree}/root/youtube/lib`);
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  const context = await browser.newContext({viewport: {width: 1280, height: 900}});
  await context.route(/^https?:\/\/(?!127\.0\.0\.1|localhost)/, r => r.abort());
  await context.route(/\/youtube\/lib\/tabcapture\.js(\?.*)?$/, r => r.fulfill({status: 200, contentType: 'text/javascript', body: FAKE_CAPTURE}));
  const errors = [];
  for (const way of ['without', 'again']) {
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(String(e)));
    page.on('dialog', d => d.accept());
    const ph = () => page.evaluate(() => document.getElementById('stt').getAttribute('data-state'));
    const line = async () => flat(await page.textContent('#stt_say'));
    const show = async () => await ph() + ' | ' + await line() + ' | ' + flat(await page.textContent('#stt_note'));
    const shot = async name => { if (shots) { Deno.mkdirSync(shots, {recursive: true}); await page.screenshot({path: `${shots}/words-${way}-${name}.png`}); } };
    await page.goto(`http://localhost:${B.port}/youtube/add/?src=yt&by=empty`);
    await page.fill('#url', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ');
    await page.selectOption('#lang', 'it');
    await until(async () => (await ph()) === 'idle', 'the block offers transcription', {ms: 20000, every: 150});
    const at = page.locator('#stt_where_words'), radio = n => page.locator(`#stt_where_words label.pj-place:has(input[value="${id[n]}"])`);
    await until(async () => await page.locator('#stt_exact').isEnabled(), 'exact word times can be asked for', {ms: 20000, every: 150});
    await page.locator('#stt_exact').check();
    await until(async () => await radio('A').count() === 1 && await radio('A').locator('input').isEnabled(), 'both aligners offered', {ms: 20000, every: 150});
    await radio('A').click();
    await shot('before');
    await page.click('#stt_go');
    await until(async () => (await ph()) === 'ready', 'the video in its frame', {ms: 20000, every: 150, show});
    A.srv.pause();
    await page.click('#stt_rec');
    await until(async () => /[Ww]aiting for .+ since \d\d:\d\d: it does not answer/.test(await line()), 'silent: the page says since when', {ms: 90000, every: 200, show});
    console.log('    the page:', await line());
    await page.locator('#stt_without').waitFor({state: 'visible'});
    check(await page.locator('#stt_move').isDisabled(), 'the silent computer is not a new place; Keep Whisper\'s own word times is offered');
    await shot('silent');
    const tasks = (await (await fetch(`http://localhost:${B.port}/__activity`)).json()).running.filter(t => /YouTube|word times/i.test(t.label + t.stage));
    console.log('    the list of tasks:', JSON.stringify(tasks.map(t => [t.label, t.stage, (t.act || []).map(a => a.label)])));
    check(tasks.length === 1 && /since \d\d:\d\d: it does not answer/.test(tasks[0].stage), 'the list of tasks says the same, once');
    if (way === 'without') {
      await page.click('#stt_without');
    } else {
      await page.reload();
      await until(async () => await page.locator('#stt_again').isVisible(), 'after a reload it is still waited for', {ms: 30000, every: 200, show});
      check(await page.locator('#stt_stuck label.pj-place:has(input[value=here]) input').isDisabled(), 'this computer, with no aligner, is no choice');
      await radio('D').click();
      await page.click('#stt_move');
    }
    await until(async () => (await ph()) === 'review', way + ': the transcript is in the review', {ms: 90000, every: 200, show});
    await shot('review');
    check(/uno/.test(await page.textContent('#stt_workspace')), way + ': the transcript is there');
    A.srv.resume();
    if (!(await page.locator('#stt_use').isVisible())) await page.getByRole('button', {name: 'Resume transcript review'}).click();
    await page.click('#stt_use');
    await until(async () => (await ph()) === 'idle', 'Use finishes the review', {ms: 20000, every: 150, show});
    const said = flat(await page.textContent('#stt_note'));
    check(way === 'again' ? new RegExp('Exact word times made on [^.]*\\(' + id.D.slice(0, 4) + '\\)').test(said)
      : /Exact word times were not made; Whisper's own times were kept/.test(said), way + ': once used, the page says it: ' + said);
    await page.close();
  }
  check(errors.length === 0, 'no error in the page: ' + errors.join(' / '));
}
try {
  await wordTimes();
} catch (e) {
  fail(String(e && e.stack || e));
} finally {
  if (browser) await browser.close();
  for (const i of [A, B, D]) if (i) await i.srv.stop().catch(e => fail(String(e && e.message || e)));
}
done();
