// SPDX-License-Identifier: GPL-3.0-or-later
/* NOTHING LOST TO A RESTART, ON THE PAGES (a0.7.5, P4.5 and P4.6): Parseh killed (SIGKILL) in the middle of its work
   and started again, and the page that started the work driven by touch -- its row's one sentence and its own buttons.

     deno run --allow-all tests/app_restart.mjs        (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)

   ON A DEVICE (the app mode, tests/lib/applaunch.mjs, paired with a real computer):
     R  two dictionaries being fetched, the server killed, the shell's report "metered": each row says "Waiting for
        Wi-Fi — N MB left" with Go on over mobile data and Cancel; /__work/pending needs an unmetered network;
        Cancel takes one away and its bytes stop; Go on over mobile data lets the other go -- "Resumed after Parseh
        restarted", with Stop (a0.8.3) -- and it ends whole (its hash), every byte fetched once (the test's server counts them)
     M  Your computers: Resume large downloads on mobile data, off, turned on and off by touch, kept over a reload
     B  a backup of everything loaded from Settings → Backups, killed after two of its four parts and its file taken
        away: the row says which parts were loaded, Choose the backup again picks the file and loads the other two
        only; a second one, Cancel
     J  Settings → Work sent to a computer: two films' jobs left open by the kill, a metered network: a sheet says
        "Resumed after Parseh restarted · Waiting for Wi-Fi — N KB left" with Go on over mobile data; pressed, that
        film goes to the computer and only that one; Wi-Fi again, the other goes too, its sheet "Resumed after Parseh
        restarted" with no such button
   ON A COMPUTER (the app mode off, tests/appmode_harness.py with --http --local):
     C  a dictionary being fetched, the server killed: Settings → Reading help says "Resumed after Parseh restarted"
        with Stop (a computer cannot tell the network: it never waits for Wi-Fi), and it ends whole; Settings →
        Network's Resume large downloads on mobile data turned on and off and kept; the word analyzers' install
        stopped by a kill on Settings → Linguistic analysis (a computer's page: a device installs none): the plain
        sentence, Start again (a stand-in that installs nothing: APPTEST_FAKE_ANALYSIS), and Cancel on another */
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';
import { scrollTopIntoView, check, until, still, failed, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
import { chromium } from 'npm:playwright-core@1.52.0';

const sleep = ms => new Promise(r => setTimeout(r, ms));
// the toolbox's soft check, words first as this suite writes them: a failure is said, red at done(), and it goes on
const said = (words, ok, detail) => check(!!ok, words, detail === undefined || detail === '' ? undefined : String(detail).slice(0, 500));
const MB = 1 << 20;
const SIZE = 6 * MB;
const RATE = 2 * MB;            // bytes a second the test's server sends

/* ---------------- the test's own file server: ETag, Range, a rate, every byte counted ---------------- */
const files = {}, sent = {}, asks = [];
function random(n) {
  const out = new Uint8Array(n);
  for (let i = 0; i < n; i += 65536) crypto.getRandomValues(out.subarray(i, Math.min(n, i + 65536)));
  return out;
}
for (const n of ['de.bin', 'fr.bin', 'it.bin']) { files[n] = random(SIZE); sent[n] = 0; }
async function hex(buf) {
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256', buf))].map(b => b.toString(16).padStart(2, '0')).join('');
}
const etags = {};
for (const n in files) etags[n] = '"' + (await hex(files[n])).slice(0, 16) + '"';
const fileServer = Deno.serve({port: 0, hostname: '127.0.0.1', onListen() {}}, req => {
  const name = new URL(req.url).pathname.slice(1);
  const data = files[name];
  if (!data) return new Response('no', {status: 404});
  let start = 0;
  const rng = req.headers.get('range'), ifr = req.headers.get('if-range');
  if (rng && rng.startsWith('bytes=') && (!ifr || ifr === etags[name])) start = parseInt(rng.slice(6)) || 0;
  const ask = [name, start, 0];          // [file, first byte asked, bytes sent in answer to this ask]
  asks.push(ask);
  const headers = {'ETag': etags[name], 'Accept-Ranges': 'bytes', 'Content-Length': String(data.length - start)};
  if (start) headers['Content-Range'] = `bytes ${start}-${data.length - 1}/${data.length}`;
  if (req.method === 'HEAD') return new Response(null, {status: start ? 206 : 200, headers});
  let pos = start;
  const body = new ReadableStream({
    async pull(c) {
      if (pos >= data.length) { c.close(); return; }
      const chunk = data.subarray(pos, pos + 32768);
      pos += chunk.length;
      sent[name] += chunk.length;
      ask[2] += chunk.length;
      await sleep(1000 * chunk.length / RATE);   // the rate this server sends at (RATE): the downloads must last
      c.enqueue(chunk);
    },
  });
  return new Response(body, {status: start ? 206 : 200, headers});
});
const FILES_URL = `http://127.0.0.1:${fileServer.addr.port}`;

Deno.env.set('APPTEST_FAKE_READING', FILES_URL);
Deno.env.set('APPTEST_FAKE_READING_SIZE', String(SIZE));
Deno.env.set('APPTEST_SLOW_RESTORE', '1.5');
Deno.env.set('APPTEST_FAKE_ANALYSIS', '2');
Deno.env.set('APPTEST_REPORT_GRACE', '60');
// the computer transcribes (tests/addstt_fakes.py's stand-in): a film's job is taken there once its film is sent
Deno.env.set('SYNC_JOBS_FAKE', JSON.stringify({stt: {runtime: true, models: ['large-v3-turbo']}}));      // the shell's report is sent by the test, after the page reopens

async function size(path) { try { return (await Deno.stat(path)).size; } catch (_) { return 0; } }
// the toolbox's wait (it throws on its timeout), this suite's 60 s by default
const waitFor = (fn, what, ms = 60000) => until(fn, what, {ms});

/* ---------------- touch ---------------- */
async function tap(p, sel) {
  // scrollIntoView moves nothing in the emulated app form: the shared scrollTop way (tests/lib/check.mjs)
  const el = await p.$(sel);
  if (!el) throw Error('nothing to tap: ' + sel);
  await el.evaluate(scrollTopIntoView);
  await sleep(120);
  const r = await el.evaluate(e => { const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; });
  if (!r || !r.w) throw Error('nothing to tap: ' + sel);
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await sleep(200);
}
// A SHEET'S BUTTON, TAPPED WHERE IT STANDS: a sheet slides in, and on a busy computer its slide is long; a button
// measured while it moves is tapped where it was (a finger that comes down ends the slide at once, devkit's "a tap
// while it slides in", and the sheet is then elsewhere under it).  Measured once it has stood still for six frames
async function stoodStill(p, sel) {
  // (page.evaluate awaits the page's promise; a waitForFunction given one would take the promise itself for a yes)
  const ok = await p.evaluate(sel => new Promise(done => {
    const at = () => { const e = document.querySelector(sel); if (!e) return ''; const b = e.getBoundingClientRect();
                       return [b.x, b.y, b.width, b.height].join(','); };
    let last = at(), same = 0, frames = 0;
    const look = () => { const now = at(); same = now && now === last ? same + 1 : 0; last = now;
                         if (same >= 6) done(true); else if (++frames > 1200) done(false); else requestAnimationFrame(look); };
    requestAnimationFrame(look);
  }), sel);
  if (!ok) throw Error('never stood still: ' + sel);
}
async function tapStill(p, sel) {
  await (await p.$(sel)).evaluate(scrollTopIntoView);
  await stoodStill(p, sel);
  await tap(p, sel);
}
// the Load of a backup's sheet tapped, and the load seen asked for (its answer), not trusted to have landed
async function tapLoad(p) {
  const asked = p.waitForResponse(r => r.url().endsWith('/m/settings/api/backup-load'), {timeout: 20000});
  await tapStill(p, '[data-t-load]');
  const r = await asked.catch(() => null);
  if (!r) throw Error('the Load was tapped and no load was asked for');
  return r;
}
async function click(p, sel) {
  await p.locator(sel).first().scrollIntoViewIfNeeded();
  await p.locator(sel).first().click();
  await sleep(200);
}
// the rows of work left open on the page: [{label, say, state, offers: [labels]}]
const rows = p => p.evaluate(() => [...document.querySelectorAll('[data-tasks-left] [data-task]')].map(r => ({
  id: r.getAttribute('data-task'), state: r.getAttribute('data-task-state'),
  label: (r.querySelector('.ptask-what b') || {}).textContent, say: (r.querySelector('.ptask-say') || {}).textContent,
  offers: [...r.querySelectorAll('[data-task-do]')].map(b => b.textContent)})));
const rowFor = async (p, labelPart) => (await rows(p)).find(r => (r.label || '').includes(labelPart));
const btn = (id, what) => `[data-task="${id}"] [data-task-do="${what}"]`;

// =========================================================================================== THE DEVICE
const dev = await startDevice({tree: 'empty', partner: true, headless: true, keep: !!Deno.env.get('KEEP_RUN')});
const tree = dev.run + '/device';
const fetched = tree + '/fake-reading';
const post = (path, body) => dev.page.evaluate(([path, body]) => fetch(path, {method: 'POST', credentials: 'same-origin',
  headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).then(r => r.status), [path, body]);
const getj = path => dev.page.evaluate(path => fetch(path, {credentials: 'same-origin', cache: 'no-store'}).then(r => r.json()), path);
async function section(id) {
  await dev.open('/m/settings/' + id + '/');
  await dev.page.waitForFunction(id => { const s = document.querySelector('#as-' + id + '.as-open .as-body');
    return s && s.children.length > 0; }, id, {timeout: 20000});
  // the section drawn and done: its rows come from the server after the frame (the jobs, the tasks)
  await still(() => dev.page.evaluate(id => (document.querySelector('#as-' + id + ' .as-body') || {}).innerHTML || '', id),
              'the section ' + id + ' drawn', {quiet: 400, ms: 15000});
}
async function tasksDir() { return tree + '/config/tasks'; }
async function records() {
  const out = [];
  for await (const e of Deno.readDir(await tasksDir())) {
    if (e.name.endsWith('.json')) out.push(JSON.parse(await Deno.readTextFile((await tasksDir()) + '/' + e.name)));
  }
  return out;
}
async function killedAndStarted(between) {
  const url = dev.page.url();
  await dev.server.stop('SIGKILL');
  if (between) await between();
  await dev.server.start();
  await dev.page.goto(url, {timeout: 60000});
}

try {
  const paired = await dev.pair();
  said('the device is paired with a computer', paired.status === 200 && paired.body.ok !== false, JSON.stringify(paired));
  // (asked of the server directly: no page is open yet)
  const partners = async () => ((await dev.devicePost('/settings/api/devices/state', {})).body.partners || []).length;
  said('...and Settings lists it', !!(await waitFor(async () => await partners() > 0, 'the partner listed', 30000).catch(() => false)),
        JSON.stringify(await dev.devicePost('/settings/api/devices/state', {})).slice(0, 300));

  // ------------------------------------------------------------------------------------------- R
  console.log('R  two downloads, a kill, a metered network');
  await section('reading');
  for (const code of ['de', 'fr']) said('a dictionary started from the page: ' + code, await post('/lookup/api/getdict', {code}) === 200);
  await waitFor(async () => await size(fetched + '/de.bin.part') >= 0.3 * SIZE && await size(fetched + '/fr.bin.part') >= 0.3 * SIZE,
              'both a third fetched');
  // what the kill left on the disk, read while Parseh is down: the resume asks from there
  let keptDe = 0, keptFr = 0;
  await killedAndStarted(async () => { keptDe = await size(fetched + '/de.bin.part'); keptFr = await size(fetched + '/fr.bin.part'); });
  said('the shell says the network is metered: 204', await post('/__network', {metered: true}) === 204);
  await section('reading');
  const waiting = await waitFor(async () => { const r = await rows(dev.page); return r.length === 2 && r.every(x => x.state === 'waiting') && r; },
                              'two rows waiting for Wi-Fi', 30000).catch(e => e);
  said('two rows, both waiting', Array.isArray(waiting), JSON.stringify(await rows(dev.page)));
  const de = await rowFor(dev.page, 'German'), fr = await rowFor(dev.page, 'French');
  said('a row says "Waiting for Wi-Fi — N MB left"', de && /^Waiting for Wi-Fi — \d+ MB left$/.test(de.say), JSON.stringify(de));
  said('its buttons: Go on over mobile data, Cancel', de && JSON.stringify(de.offers) === '["Go on over mobile data","Cancel"]', JSON.stringify(de));
  const pending = await getj('/__work/pending');
  said('/__work/pending: two to resume, all waiting for an unmetered network', pending.pending === 2 && pending.needs_unmetered === true,
        JSON.stringify(pending));
  const sentWhileWaiting = sent['de.bin'] + sent['fr.bin'];
  await sleep(1500);   // the thing held: in a second and a half of waiting for Wi-Fi, not a byte is fetched
  said('nothing moves while they wait', sent['de.bin'] + sent['fr.bin'] === sentWhileWaiting &&
        await size(fetched + '/de.bin.part') === keptDe);
  await tap(dev.page, btn(fr.id, 'cancel'));
  await waitFor(async () => !(await rowFor(dev.page, 'French')), 'the cancelled row gone', 15000).catch(() => {});
  said('Cancel: the row goes', !(await rowFor(dev.page, 'French')), JSON.stringify(await rows(dev.page)));
  await tap(dev.page, btn(de.id, 'mobile'));
  const going = await waitFor(async () => { const r = await rowFor(dev.page, 'German'); return r && r.state === 'running' && r; },
                            'German going on', 20000).catch(() => null);
  // a download going on: Stop, which keeps what arrived for Start again (a0.8.3 item 6)
  said('Go on over mobile data: "Resumed after Parseh restarted", with Stop only',
        going && going.say.startsWith('Resumed after Parseh restarted') && JSON.stringify(going.offers) === '["Stop"]', JSON.stringify(going));
  await waitFor(async () => await size(fetched + '/de.bin') === SIZE, 'German whole', 60000);
  said('German whole: its hash', await hex(await Deno.readFile(fetched + '/de.bin')) === await hex(files['de.bin']));
  // EVERY BYTE KEPT IS FETCHED ONCE: the second ask begins at the last byte the kill left on the disk, and only the rest
  // is sent.  What the first ask's answer had sent beyond that was in flight when Parseh was killed -- in the sockets'
  // buffers, which on a busy computer hold seconds of a stream (Linux lets a loopback socket grow to 32 MB) -- and is
  // never on the disk to be kept: it is said, not bounded by a guess
  const deAsks = asks.filter(a => a[0] === 'de.bin');
  said('German asked twice, the second from the very byte the kill left on the disk',
        deAsks.length === 2 && deAsks[1][1] === keptDe, JSON.stringify({deAsks, keptDe}));
  said('every byte of German after it fetched once (' + ((deAsks[0] || [])[2] - keptDe) + ' bytes were in flight at the kill)',
        deAsks.length === 2 && deAsks[1][2] === SIZE - keptDe, JSON.stringify({deAsks, keptDe}));
  said('French stopped: no more of it asked after Cancel', asks.filter(a => a[0] === 'fr.bin').length === 1 &&
        await size(fetched + '/fr.bin.part') === keptFr && !(await size(fetched + '/fr.bin')));
  const over = await waitFor(async () => { const r = await rowFor(dev.page, 'German'); return r && r.state === 'done' && r; },
                           'the German row over', 20000).catch(() => null);
  said('over, its row says so for a while, with no button: "Done — it went on after Parseh restarted"',
        over && over.say === 'Done \u2014 it went on after Parseh restarted' && over.offers.length === 0, JSON.stringify(await rows(dev.page)));
  await post('/__network', {metered: false});

  // ------------------------------------------------------------------------------------------- M
  console.log('M  the setting, on the device');
  await section('devices');
  const box = '[data-mobile-data] [data-mobile-resume]';
  await dev.page.waitForSelector(box, {timeout: 10000});
  said('Your computers: "Resume large downloads on mobile data", off by default',
        /Resume large downloads on mobile data/.test(await dev.page.locator('[data-mobile-data]').innerText()) &&
        !(await dev.page.locator(box).isChecked()));
  await tap(dev.page, box);
  await waitFor(async () => (await getj('/settings/api/mobile-data')).on === true, 'saved on', 10000).catch(() => {});
  said('turned on by touch, saved', (await getj('/settings/api/mobile-data')).on === true);
  await section('devices');
  await dev.page.waitForSelector(box, {timeout: 10000});
  await waitFor(async () => await dev.page.locator(box).isChecked(), 'checked after a reload', 5000).catch(() => {});
  said('kept over a reload', await dev.page.locator(box).isChecked());
  await tap(dev.page, box);
  await waitFor(async () => (await getj('/settings/api/mobile-data')).on === false, 'saved off', 10000).catch(() => {});
  said('turned off again', (await getj('/settings/api/mobile-data')).on === false);

  // ------------------------------------------------------------------------------------------- B
  console.log('B  a backup load, its file taken away');
  const zip = dev.run + '/everything.zip';
  // the tests' modules need tests/paths.py's path (tests-py bb0284a0); a backup that could not be made is said, not tapped on
  const made = await new Deno.Command(PY, {args: ['-c', 'import sys; sys.path.insert(0, "tests"); import paths; paths.put(); ' +
    'from test_restart_resume import everything_zip; open(sys.argv[1], "wb").write(everything_zip())', zip], cwd: ROOT,
    stdout: 'piped', stderr: 'piped'}).output();
  if (!made.success) throw Error('the backup file could not be made: ' + new TextDecoder().decode(made.stderr).trim().split('\n').pop());
  async function startLoad() {
    await section('backups');
    dev.queueFiles([zip]);
    await tap(dev.page, '[data-load]');
    await dev.page.waitForFunction(() => [...document.querySelectorAll('.dk-sheet.dk-in button')].some(b => /^Load ·/.test(b.textContent)),
                                   null, {timeout: 20000});
    await dev.page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in button')].find(b => /^Load ·/.test(b.textContent))
      .setAttribute('data-t-load', '1'));
    await tapLoad(dev.page);
    return await waitFor(async () => (await records()).find(r => (r.resume || {}).kind === 'backup-load' && r.state === 'running'), 'the load running');
  }
  let rec = await startLoad();
  await waitFor(async () => ((await records()).find(r => r.id === rec.id).loaded || []).length >= 2, 'two parts loaded');
  await killedAndStarted(async () => { await Deno.remove(rec.resume.path); });
  await post('/__network', {metered: false});
  await section('backups');
  const gone = await waitFor(async () => { const r = (await rows(dev.page)).find(x => x.id === rec.id); return r && r.state === 'stopped' && r; },
                           'the stopped load', 30000).catch(() => null);
  said('the row says which parts were loaded and that the file is gone',
        gone && gone.say === 'Loaded the books and the videos; the studio’s documents and the exercise decks were not loaded: the backup file is not here any more.'
              .replace('’', "'"), JSON.stringify(gone));
  said('its buttons: Choose the backup again, Cancel', gone && JSON.stringify(gone.offers) === '["Choose the backup again","Cancel"]',
        JSON.stringify(gone));
  dev.queueFiles([zip]);
  await tap(dev.page, btn(rec.id, 'choose'));
  await dev.page.waitForFunction(() => [...document.querySelectorAll('.dk-sheet.dk-in button')].some(b => /^Load ·/.test(b.textContent)),
                                 null, {timeout: 20000});
  await dev.page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in button')].find(b => /^Load ·/.test(b.textContent))
    .setAttribute('data-t-load', '1'));
  await tapLoad(dev.page);
  await waitFor(async () => (await records()).find(r => r.id === rec.id).state === 'done', 'the load done', 30000)
    .catch(async e => { throw Error(e.message + ': ' + JSON.stringify((await records()).find(r => r.id === rec.id)).slice(0, 1500) +
                                    ' rows ' + JSON.stringify(await rows(dev.page).catch(() => null))); });
  const restored = (await Deno.readTextFile(tree + '/restored.log')).split('\n').filter(Boolean);
  said('Choose the backup again: only the two missing parts loaded, each once',
        JSON.stringify(restored) === JSON.stringify(['books', 'videos', 'studio', 'decks']), JSON.stringify(restored));
  await section('backups');
  said('no row left for it', !(await rows(dev.page)).find(x => x.id === rec.id), JSON.stringify(await rows(dev.page)));
  // a second load, stopped the same way, and Cancel
  rec = await startLoad();
  await waitFor(async () => ((await records()).find(r => r.id === rec.id).loaded || []).length >= 1, 'one part loaded');
  await killedAndStarted(async () => { await Deno.remove(rec.resume.path); });
  await post('/__network', {metered: false});
  await section('backups');
  await waitFor(async () => (await rows(dev.page)).find(x => x.id === rec.id && x.state === 'stopped'), 'the stopped load', 30000);
  await tap(dev.page, btn(rec.id, 'cancel'));
  await waitFor(async () => !(await rows(dev.page)).find(x => x.id === rec.id), 'the row gone', 15000).catch(() => {});
  said('Cancel: the row goes, and stays gone after a reload', !(await rows(dev.page)).find(x => x.id === rec.id) &&
        (await section('backups'), !(await rows(dev.page)).find(x => x.id === rec.id)));

  // ------------------------------------------------------------------------------------------- A and J
  console.log('J  jobs left open');
  const film = tree + '/film-talk.mp4';
  await Deno.writeFile(film, random(300000));
  const jobs = {one: 'c1c1c1c1c1c1c1c1', two: 'd2d2d2d2d2d2d2d2'};
  await killedAndStarted(async () => {
    const jp = tree + '/config/sync/jobs.json';
    let doc = {asked: {}, doing: {}};
    try { doc = JSON.parse(await Deno.readTextFile(jp)); } catch (_) {}
    const now = Date.now() / 1000;
    const sha = await hex(await Deno.readFile(film));
    for (const [what, id] of Object.entries(jobs)) {
      // a film's job as lib/jobsdoors.py send() asks it, left waiting when Parseh was killed
      doc.asked[id] = {id, kind: 'transcribe', title: 'The transcript of talk.mp4 (' + what + ')',
        args: {lang: 'it', source: {kind: 'film'}, film_name: 'talk.mp4', film_size: 300000, review: false, exact: false},
        unit: null, unit_hash: null, asked_by: 'me', asked_by_name: 'Phone', state: 'waiting', say: 'waiting for a computer',
        taken_by: null, taken_by_name: null, reason: '', at: now, asked_at: now, heard: null, asked_of: null, prefer: null,
        drops: [], result: null, note: '', inputs: {'film.mp4': {path: film, sha, size: 300000}}, deliver: null,
        meta: {thing: 'talk.mp4 (' + what + ')'}};
    }
    await Deno.writeTextFile(jp, JSON.stringify(doc));
  });
  said('the shell says the network is metered', await post('/__network', {metered: true}) === 204);
  const jobOf = async id => (await getj('/__jobs/list')).jobs.find(j => j.id === id);
  await waitFor(async () => (await jobOf(jobs.one)).wifi && (await jobOf(jobs.two)).wifi, 'both films waiting for Wi-Fi', 40000)
    .catch(() => {});
  said('both films\' jobs wait for Wi-Fi', (await jobOf(jobs.one)).wifi && (await jobOf(jobs.two)).wifi,
        JSON.stringify([await jobOf(jobs.one), await jobOf(jobs.two)]));
  await section('jobs');
  async function jobSheet(id) {
    await dev.page.waitForSelector(`.as-jobrow[data-job="${id}"]`, {timeout: 20000});
    await tap(dev.page, `.as-jobrow[data-job="${id}"]`);
    await dev.page.waitForSelector('.dk-sheet.dk-in', {timeout: 10000});
    await stoodStill(dev.page, '.dk-sheet.dk-in');
    return dev.page.evaluate(() => { const s = document.querySelector('.dk-sheet.dk-in');
      return {said: (s.querySelector('[data-job-resumed]') || {}).textContent || '',
              buttons: [...s.querySelectorAll('button')].map(b => b.textContent.trim())}; });
  }
  const s1 = await jobSheet(jobs.one);
  said('its sheet: "Resumed after Parseh restarted · Waiting for Wi-Fi — N KB left", with Go on over mobile data',
        /^Resumed after Parseh restarted · Waiting for Wi-Fi — \d+ KB left$/.test(s1.said) && s1.buttons.includes('Go on over mobile data'),
        JSON.stringify(s1));
  await dev.page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in button')].find(b => b.textContent.trim() === 'Go on over mobile data')
    .setAttribute('data-t-go', '1'));
  const acted = dev.page.waitForResponse(r => r.url().endsWith('/settings/api/tasks/act'), {timeout: 10000}).catch(() => null);
  await tapStill(dev.page, '[data-t-go]');
  const resp = await acted;
  said('Go on over mobile data on a job: taken (200)', resp && resp.status() === 200 && (await resp.json()).ok === true);
  const sentOne = await waitFor(async () => { const j = await jobOf(jobs.one); return j.state !== 'waiting' && j; },
                              'the forced film sent and its job taken', 40000).catch(() => null);
  said('that film is sent and its job taken by the computer', sentOne && sentOne.state !== 'waiting' && !sentOne.wifi,
        JSON.stringify(sentOne));
  await sleep(2500);   // the thing held: two and a half seconds on, the other job is still not taken or sent
  const stillTwo = await jobOf(jobs.two);
  // ...and only that one.  The other waits: for Wi-Fi when the computer has asked for its film (lib/syncjobs.py
  // _wifi_wait), or -- when the computer, busy with the first, answers that it is transcribing something else and
  // asks for nothing -- for the computer (syncjobs: "it waits for one, not for Wi-Fi"); which of the two depends on
  // whether its offer reached the computer before or after the first was taken (lib/syncjobs.py says the computer busy
  // in two ways: its speech to text busy, or a job already taken).  Either way it is neither taken nor being sent
  said('...and only that one: the other still waits, for Wi-Fi or for the busy computer, its film not sent',
        stillTwo.state === 'waiting' && !stillTwo.taken_by && stillTwo.stage !== 'sending' &&
        (stillTwo.wifi || /^waiting for a computer: .+ is (transcribing something else|busy with another job)$/.test(stillTwo.say)), JSON.stringify(stillTwo));
  said('Wi-Fi again: 204', await post('/__network', {metered: false}) === 204);
  const sentTwo = await waitFor(async () => { const j = await jobOf(jobs.two); return j.state !== 'waiting' && j; },
                              'the other film sent', 40000).catch(() => null);
  said('the other goes by itself', sentTwo && !sentTwo.wifi, JSON.stringify(sentTwo));
  if (sentTwo && sentTwo.state === 'taken') {
    await section('jobs');
    const s2 = await jobSheet(jobs.two);
    said('its sheet: "Resumed after Parseh restarted", no Go on over mobile data',
          s2.said === 'Resumed after Parseh restarted' && !s2.buttons.includes('Go on over mobile data'), JSON.stringify(s2));
  } else {
    console.log('  (the other job was ' + (sentTwo || {}).state + ' before its sheet could be opened)');
  }
} catch (e) {
  console.log(e && e.stack || e);
  failed('CRASHED (device) ' + String(e && e.message || e).split('\n')[0]);
} finally {
  await dev.close();
}

// =========================================================================================== THE COMPUTER
console.log('C  the computer: reading help, Network, Linguistic analysis');
for (const n in sent) sent[n] = 0;
asks.length = 0;
const cenv = {...Deno.env.toObject(), APPTEST_ARGS: '--http --local', APPTEST_NO_SECOND_PYTHON: '1'};
for (const k of Object.keys(cenv)) if (/^PARSEH_APP/.test(k)) cenv[k] = '';   // the app mode off (an empty value is off)
// THE COMPUTER through the one launcher, over its own tree; its port then written into config/network.json and the
// computer started again ON THAT PORT, as a computer whose port is set: every later kill starts it again there
let comp = null, ctree = '', cport = 0;
async function bootComputer() {
  if (!comp) {
    comp = await startServer({harness: 'tests/appmode_harness.py', args: ['serve', '{tree}', '{port}'], env: cenv, stdout: 'null',
      build: async tree => { await Deno.mkdir(tree + '/config', {recursive: true});
        await Deno.writeTextFile(tree + '/config/network.json', JSON.stringify({lan: false, vpn: false})); }});
    ctree = comp.tree; cport = comp.port;
    await Deno.writeTextFile(ctree + '/config/network.json', JSON.stringify({lan: false, vpn: false, port: cport}));
  }
  await comp.restart({signal: 'SIGKILL'});
}
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
try {
  await bootComputer();
  const page = await (await browser.newContext({viewport: {width: 1200, height: 900}})).newPage();
  const base = `http://localhost:${cport}`;
  const cpost = (path, body) => page.evaluate(([path, body]) => fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)}).then(r => r.status), [path, body]);
  await page.goto(base + '/settings/reading-help/');
  said('computer: a dictionary started from its page', await cpost('/lookup/api/getdict', {code: 'it'}) === 200);
  await waitFor(async () => await size(ctree + '/fake-reading/it.bin.part') >= 0.3 * SIZE, 'a third of Italian');
  // killed (SIGKILL) and started again on its port; what the kill left is read while it is down
  let kept = 0;
  comp.pause();
  kept = await size(ctree + '/fake-reading/it.bin.part');
  await comp.restart({signal: 'SIGKILL'});
  await page.goto(base + '/settings/reading-help/');
  const r = await waitFor(async () => await rowFor(page, 'Italian'), 'the resumed row', 20000).catch(() => null);
  said('computer: "Resumed after Parseh restarted" with Stop (never waiting for Wi-Fi)',
        r && r.say.startsWith('Resumed after Parseh restarted') && r.state === 'running' && JSON.stringify(r.offers) === '["Stop"]', JSON.stringify(r));
  await waitFor(async () => await size(ctree + '/fake-reading/it.bin') === SIZE, 'Italian whole', 60000);
  said('computer: Italian whole, its hash', await hex(await Deno.readFile(ctree + '/fake-reading/it.bin')) === await hex(files['it.bin']));
  const itAsks = asks.filter(a => a[0] === 'it.bin');
  said('computer: asked again from the very byte the kill left, every byte after it once (' +
        ((itAsks[0] || [])[2] - kept) + ' bytes were in flight at the kill)',
        itAsks.length === 2 && itAsks[1][1] === kept && itAsks[1][2] === SIZE - kept, JSON.stringify({itAsks, kept}));

  await page.goto(base + '/settings/network/');
  const sw = '[data-mobile-resume]';
  said('Settings → Network: "Resume large downloads on mobile data", off', /Resume large downloads on mobile data/.test(await page.locator('main').innerText()) &&
        !(await page.locator(sw).isChecked()));
  await click(page, sw);
  await waitFor(async () => /Saved: work resumed here may use mobile data/.test(await page.locator('[data-doing]').innerText()), 'saved', 10000).catch(() => {});
  await page.reload();
  said('turned on, said, and kept over a reload', await page.locator(sw).isChecked());
  await click(page, sw);
  // the reload once the server holds it off (its answer), not 600 ms later: a busy computer saves later than that
  await waitFor(async () => (await page.evaluate(() => fetch('/settings/api/mobile-data', {cache: 'no-store'}).then(r => r.json()))).on === false,
              'saved off', 10000).catch(() => {});
  await page.reload();
  said('turned off again', !(await page.locator(sw).isChecked()));
  said('the network report is the app mode\'s alone: none on a computer', await cpost('/__network', {metered: true}) === 404);

  const STOPPED = 'The word analyzers were not installed: Parseh closed while they were being fetched, and an install ' +
                  'cannot go on from where it was.';
  comp.pause();   // down (stopped where it is; the restart below kills it): its tasks written as a kill would leave them
  await Deno.mkdir(ctree + '/config/tasks', {recursive: true});
  for (const id of ['e0e0e0e0e0e0e0e0', 'f0f0f0f0f0f0f0f0']) {
    await Deno.writeTextFile(ctree + '/config/tasks/' + id + '.json', JSON.stringify({
      id, kind: 'analysis', state: 'running', line: 'pip', label: 'Getting the word analyzers', done: 0, total: 1,
      at: Date.now() / 1000 - 30 - (id[0] === 'f' ? 60 : 0), act: null, fresh_only: true, again_label: 'Install again',
      closing_line: STOPPED, resume: {kind: 'analysis-install', items: ['udpipe'], manual: true}}));
  }
  await comp.restart({signal: 'SIGKILL'});
  await page.goto(base + '/settings/analysis/');
  const a = await waitFor(async () => (await rows(page)).find(x => x.id === 'e0e0e0e0e0e0e0e0'), 'the stopped install', 20000)
    .catch(() => null);
  said('computer: Linguistic analysis says it stopped, with Start again (one name for one action) and Cancel',
        a && a.say === STOPPED && JSON.stringify(a.offers) === '["Start again","Cancel"]', JSON.stringify(a));
  await click(page, btn('f0f0f0f0f0f0f0f0', 'cancel'));
  await waitFor(async () => !(await rows(page)).find(x => x.id === 'f0f0f0f0f0f0f0f0'), 'cancelled', 15000).catch(() => {});
  said('computer: Cancel takes the other one away', !(await rows(page)).find(x => x.id === 'f0f0f0f0f0f0f0f0'));
  await click(page, btn('e0e0e0e0e0e0e0e0', 'again'));
  await waitFor(async () => JSON.parse(await Deno.readTextFile(ctree + '/config/tasks/e0e0e0e0e0e0e0e0.json')).state === 'done', 'done', 30000)
    .catch(() => {});
  said('computer: Start again ran, and is over',
        JSON.parse(await Deno.readTextFile(ctree + '/config/tasks/e0e0e0e0e0e0e0e0.json')).state === 'done');
} catch (e) {
  console.log(e && e.stack || e);
  failed('CRASHED (computer) ' + String(e && e.message || e).split('\n')[0]);
} finally {
  await browser.close();
  if (comp) await comp.stop();
  await fileServer.shutdown();
}
done();
