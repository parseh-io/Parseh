// SPDX-License-Identifier: GPL-3.0-or-later
/* THE JOBS A DEVICE SENDS (a0.7.1, lane 4B; docs/app-ui.md "The jobs a device sends (4B)" and its eight decisions):

     deno run --allow-all tests/app_jobs.mjs              (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     JOBS_PART=A|B|N|C   one part only (N: a computer with no speech to text, review lane G);   JOBS_SHOTS=<dir>  photographs the screens, with an index.html

   Through the launcher's harness (tests/lib/applaunch.mjs): the device in a seeded tree, its limits on, headless, BY
   TOUCH, PAIRED WITH A REAL PARTNER INSTALL (a computer, over TLS) -- the real job protocol both ways (1D: a device
   that only calls; it follows by jobs.state and brings results home by pulling).  Whisper on the partner is
   tests/addstt_fakes.py's (the real job and worker, the faster-whisper stand-in); its YouTube is a tone this server
   plays (PARSEH_JOBREC_FAKE: lib/jobsdoors.py), recorded through youtube/lib/tabcapture.js as the real take is.
     A  the partner records BY ITSELF (a headless Chromium it starts, 1E's recipe): a YouTube transcript asked with
        "Review it on <partner> first" -- the computer's hub lists the review first, amber; the person there edits and
        says Done; the REVIEWED text arrives in the add flow's field; the review choice remembered (decision 1);
        the send sheet and the card in the five forms (>= 48 px, no sideways scroll, Send in view); back closes the
        cancel dialog and leaves the card; a cancel.
     B  the partner has no recorder: the job waits for a person -- "Record it now" from the computer's Activity, the
        recording page, Whisper; the device is elsewhere, so the end is NOTIFIED (ParsehBridge.notify) and its tap
        lands on the add flow, filled; "Not this one" fails a job in words (Send it again, Paste a transcript
        instead); Settings → Work sent to a computer (no send switch, Under way, The last day, a job's sheet, Remove);
        a document's LaTeX drawing drawn there and back in its frame; a document's PDF and a book's PDF made there (the PDF sheet, the
        shelf's chip); a film's transcript, the film sent in pieces; the working pill off the editor's bar (alone: JOBS_PART=P).
   Last, the suite's own check: a broken kit (the review choice never remembered, served through page.route) must
   make its check fail. */
import { startDevice, settle, FORMS, PY } from './lib/applaunch.mjs';
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, counts, done, failed, until, still, sleep, tap as press } from './lib/check.mjs';

// the suite's checks are SOFT (each counted, the run goes on to say every failure): the toolbox's check, answering
// whether it held, as this suite's own did, with what was seen beside a red
const ok = (name, v, detail = '') => { check(!!v, name, detail === '' ? undefined : String(detail).slice(0, 400)); return !!v; };
const tmpRoot = Deno.env.get('TMPDIR') || Deno.env.get('HOME') + '/.cache/parseh-tests-tmp';
await Deno.mkdir(tmpRoot, {recursive: true});
// Each concurrent repeat needs its own paired installs, including the launcher's saved identity.
const TMP = await Deno.makeTempDir({dir: tmpRoot, prefix: 'app-jobs-'});
const PART = Deno.env.get('JOBS_PART') || 'all';
const SHOTS = Deno.env.get('JOBS_SHOTS') || '';
const SHOTLIST = [];
const URL1 = 'https://youtu.be/Xk3p9aQ2mTs';
console.log('Job suite files: ' + TMP);

let dev, p, desk, partnerName = 'Desk computer';

async function rect(sel) {
  return await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length && !x.closest('[hidden]'));
    if (!e) return null; e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }, sel);
}
// WHAT IS TAPPED STANDS STILL FIRST.  A sheet slides in, and a finger that comes down while it slides ends the slide
// at once (lib/devkit.js, "a tap while it slides in"): a point read while it moved -- two reads 60 ms apart both can
// be, on a busy computer -- is no longer the button's, and the tap falls on nothing (the send never sent, the
// "Save, then go on" never saved).  Measured once it has kept its place for six frames and its sheet is in, as
// tests/app_restart.mjs does
async function standing(sel) {
  const stood = await p.evaluate(sel => new Promise(done => {
    const at = () => { const e = [...document.querySelectorAll(sel)].find(x => x.getClientRects().length && !x.closest('[hidden]'));
                       if (!e) return ''; const sh = e.closest('.dk-sheet'); if (sh && !sh.classList.contains('dk-in')) return '';
                       const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height].join(','); };
    let last = at(), same = 0, frames = 0;
    const look = () => { const now = at(); same = now && now === last ? same + 1 : 0; last = now;
                         if (same >= 6) done(true); else if (++frames > 1200) done(false); else requestAnimationFrame(look); };
    requestAnimationFrame(look);
  }), sel).catch(() => false);
  if (!stood) throw Error('never stood still: ' + sel + ' on ' + p.url());
}
async function tap(sel) {
  const r = await rect(sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await standing(sel);
  // the toolbox's finger: never on what covers it.  The page acts on a tap a moment after it: what the tap leads to is
  // waited for where it is used
  await press(p, p.locator(sel).filter({visible: true}).first(), 'a tap on ' + sel);
}
// a field tapped and holding the focus: what is typed next goes into it
async function tapField(sel) {
  await tap(sel);
  await waitFor(s => document.activeElement === document.querySelector(s), sel, 10000, sel + ' with the focus');
}
async function tapText(sel, text) {
  const found = await p.evaluate(([s, t]) => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length && x.textContent.includes(t));
    if (!e) return false; e.setAttribute('data-t', '1'); return true; }, [sel, text]);
  if (!found) throw Error('nothing to tap: ' + sel + ' "' + text + '" on ' + p.url());
  await tap('[data-t="1"]');
  await p.evaluate(() => document.querySelectorAll('[data-t]').forEach(e => e.removeAttribute('data-t')));
}
// the page's state, read in the page until it holds (a page that navigates meanwhile is read again); throws
const waitFor = (fn, arg, ms = 30000, what = '') =>
  until(() => p.evaluate(fn, arg), (what || String(fn).replace(/\s+/g, ' ').slice(0, 120)) + ' on ' + p.url(), {ms, every: 200});
// a wait whose timeout is the soft check's red that follows: said, and null
const maybe = pr => pr.catch(e => { console.log('    (' + String(e.message).split('\n')[0].slice(0, 400) + ')'); return null; });
// the kit's sheets: none of them in (back closed the last), and the page's animations at rest
const calm = () => waitFor(() => document.getAnimations().every(a => a.playState !== 'running' ||
  !Number.isFinite(a.effect && a.effect.getComputedTiming().endTime)), null, 10000, 'the animations at rest');
async function closeSheets() {
  // the sheets in, and which pane each shows: over a form's preview, back goes to its fields first (lib/devkit.js, panes)
  const seen = () => JSON.stringify([...document.querySelectorAll('.dk-sheet.dk-in')].map(s => [...s.querySelectorAll('[data-pane]')].map(e => e.className)));
  for (let was = await p.evaluate(seen), n = 0; was !== '[]'; was = await p.evaluate(seen), n++) {
    if (n === 8) throw Error('eight backs and a sheet still stands: ' + was);
    await dev.back();
    // back took one step: a sheet closed, or its fields shown again
    await waitFor(([w, f]) => new Function('return (' + f + ')()')() !== w, [was, String(seen)], 10000, 'a sheet closed by back, or its fields shown');
  }
  await calm();
}
// the page laid out in the form it was turned to (lib/devkit.js formOf), the sheet on it standing still
const formOf = (w, h) => h < 500 ? 'short' : w < 600 ? 'narrow' : w < 960 ? 'medium' : 'wide';
async function laidOut(form) {
  await waitFor(([f, w]) => innerWidth === w && document.documentElement.getAttribute('data-form') === f,
                [formOf(FORMS[form].w, FORMS[form].h), FORMS[form].w], 15000, 'the page in the form ' + form);
  await still(() => p.evaluate(() => { const e = document.querySelector('.dk-sheet.dk-in') || document.body, r = e.getBoundingClientRect();
    return [innerWidth, innerHeight, document.documentElement.scrollWidth, r.top, r.height].map(Math.round); }), 'the page laid out as ' + form, {quiet: 200});
}
// what a wait for a job's end saw: the PDF sheet's words and the device's jobs, each as it stands
async function jobsSeen() {
  const sheet = await p.evaluate(() => ((document.querySelector('.dk-pdf-sheet') || {}).textContent || '').replace(/\s+/g, ' ').slice(0, 300)).catch(e => String(e));
  const open = await p.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in')].map(e => e.className.replace(/\s+/g, '.') + ': ' + e.textContent.replace(/\s+/g, ' ').slice(0, 80))).catch(e => String(e));
  const jobs = ((await get('/__jobs/list').catch(() => ({json: null}))).json || {}).jobs || [];
  return 'saw the sheet: ' + JSON.stringify(sheet) + '; sheets open: ' + JSON.stringify(open) + '; jobs: ' + JSON.stringify(jobs.slice(0, 4)).slice(0, 2000);
}
async function get(path) {
  const r = await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}});
  const t = await r.text();
  let j = null; try { j = JSON.parse(t); } catch (_) {}
  return {status: r.status, text: t, json: j};
}
async function open(path) { await dev.open(path); await settle(p, 1200); }
async function fresh(path) {
  await p.goto('about:blank');
  // the page left: its drafts' last writes (the kit's keepalive PUT on pagehide) have landed, the list standing
  await still(async () => (await get('/__drafts')).text.replace(/"now": ?[\d.]+/, ''),   // but for its clock, which never stands still
              'the drafts once the page is left', {quiet: 300, ms: 10000});
  for (const k of ['add:video', 'addup:video', 'addtask:video'])
    await fetch(dev.base + '/__drafts/' + encodeURIComponent(k), {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}});
  await open(path);
}
async function measure(label, opts = {}) {
  const m = await p.evaluate(o => {
    const sel = 'a[href],button,input,select,textarea,[role=button],[role=radio],summary';
    const small = [];
    const scope = o.scope ? document.querySelector(o.scope) : document;
    for (const el of (scope ? scope.querySelectorAll(sel) : [])) {
      const cs = getComputedStyle(el);
      if (!el.getClientRects().length || cs.visibility === 'hidden' || el.type === 'hidden' || el.closest('[hidden]')) continue;
      if (el.closest('[aria-hidden=true],.pa-pill,#parseh-activity')) continue;
      if (el.tagName === 'A' && el.parentElement.closest('p,li,.af-say') && !el.classList.contains('af-way') && !el.classList.contains('dk-btn')) continue;
      let box = el.getBoundingClientRect();
      if ((el.type === 'checkbox' || el.type === 'radio') && el.closest('label')) box = el.closest('label').getBoundingClientRect();
      if (box.bottom < 0 || box.top > innerHeight) continue;
      if (box.width < 47.5 || box.height < 47.5) small.push((el.id || el.className || el.tagName) + ' ' + Math.round(box.width) + 'x' + Math.round(box.height));
    }
    const send = document.querySelector('.dk-send-sheet .dk-sheet-foot .dk-primary');
    const sr = send ? send.getBoundingClientRect() : null;
    return {small, sideways: document.documentElement.scrollWidth - innerWidth,
            sendIn: !sr || (sr.bottom <= innerHeight + 1 && sr.top >= 0 && sr.width > 0)};
  }, opts);
  ok(label + ': no sideways scroll', m.sideways <= 1, String(m.sideways));
  ok(label + ': every tap target >= 48 px', !m.small.length, m.small.join(', '));
  if (opts.send) ok(label + ': Send in view without a scroll', m.sendIn);
  return m;
}
async function shot(name, caption) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await p.screenshot({path: `${SHOTS}/${name}.png`});
  SHOTLIST.push({name, caption});
}
async function deskShot(page, name, caption) {
  if (!SHOTS) return;
  await page.screenshot({path: `${SHOTS}/${name}.png`});
  SHOTLIST.push({name, caption, desk: true});
}

/* the add flow up to its transcript step, a YouTube address and Persian */
async function toTranscript(url = URL1) {
  await fresh('/m/videos/add/');
  await waitFor(() => !!document.querySelector('#src [data-v=youtube]'), null, 15000, 'the add flow');
  await tap('#src [data-v=youtube]');
  await waitFor(() => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id === 's-url'; }, null, 15000, 'the address step');
  await p.evaluate(u => { const f = document.querySelector('#v-url'); f.value = u; f.dispatchEvent(new Event('input', {bubbles: true})); }, url);
  await tap('#flow [data-dk=next]');
  await waitFor(() => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id === 's-lang'; }, null, 15000, 'the languages step');
  await p.evaluate(() => { const s = document.querySelector('#v-lang'); s.value = [...s.options].some(o => o.value === 'fa') ? 'fa' : s.options[0].value;
    s.dispatchEvent(new Event('change', {bubbles: true})); });
  await tap('#flow [data-dk=next]');
  await waitFor(() => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id === 's-tr'; }, null, 15000, 'the transcript step');
}
const cardState = () => p.evaluate(() => { const c = document.querySelector('#job-card .dk-job, .dk-job');
  return c ? {state: c.dataset.state, stage: c.dataset.stage, title: c.querySelector('.dk-job-title').textContent,
              line: c.querySelector('.dk-job-line').textContent} : null; });
const waitCard = (fn, ms, what) => until(async () => { const c = await cardState(); return c && fn(c) ? c : null; },
                                         'the card ' + what, {ms, every: 300});
async function deskPage() {
  if (!desk) {
    desk = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true,
      args: ['--auto-accept-this-tab-capture', '--autoplay-policy=no-user-gesture-required', '--disable-audio-output'],
      ignoreDefaultArgs: ['--mute-audio']});
  }
  const ctx = await desk.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 860}});
  return await ctx.newPage();
}
const deskBase = () => 'https://127.0.0.1:' + dev.partnerPort;

async function boot(name, fake) {
  Deno.env.set('SYNC_JOBS_FAKE', JSON.stringify({...fake, hold_build: TMP + '/hold-book-build'}));
  Deno.env.set('PARSEH_JOBREC_FAKE', '4');
  dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true, run: TMP + '/run-' + name, keep: !!Deno.env.get('JOBS_KEEP')});
  p = dev.page;
  p.on('pageerror', e => console.log('    pageerror', e.message.slice(0, 200)));
  await p.context().grantPermissions(['clipboard-read', 'clipboard-write'], {origin: dev.base});
  await dev.partnerPost('/settings/api/devices/rename', {name: partnerName});
  await dev.pair();
  // the device knows the computer it paired with, by its new name and with what it can (its answer to /__jobs/who)
  await until(async () => (((await get('/__jobs/who?kind=record-transcribe&lang=fa')).json || {}).partners || [])
                .some(x => x.name === partnerName && typeof x.can === 'boolean'), 'the paired computer known to the device', {ms: 30000, every: 200});
}

/* NOTHING OF PARSEH'S OUTLIVES IT (a0.8.8, lib/ownprograms.py).  Both installs are stopped as a person stops them, and
   every program seen running under them just before -- its children, theirs, and their process groups', which a hidden
   Chrome's helpers stay in -- is gone, by process id and the moment it started.  Linux's list of programs. */
function programs() {
  const all = new Map();
  if (Deno.build.os === 'linux') for (const e of Deno.readDirSync('/proc')) if (/^\d+$/.test(e.name)) try {
    const s = Deno.readTextFileSync(`/proc/${e.name}/stat`), f = s.slice(s.lastIndexOf(')') + 2).split(' ');
    if (!'ZX'.includes(f[0])) all.set(+e.name, {parent: +f[1], group: +f[2], born: f[19],
      line: Deno.readTextFileSync(`/proc/${e.name}/cmdline`).replaceAll('\0', ' ').trim().slice(0, 160)});
  } catch (_) { /* gone meanwhile */ }
  return all;
}
function under(pids) {
  const all = programs(), own = new Set(pids), groups = new Set();
  for (let n = -1; n !== own.size;) {
    n = own.size;
    for (const [pid, q] of all) if (own.has(pid) || own.has(q.parent) || groups.has(q.group)) {
      own.add(pid);
      if (!pids.includes(pid) && q.group !== all.get(Deno.pid)?.group) groups.add(q.group);
    }
  }
  return [...own].filter(pid => all.has(pid) && !pids.includes(pid)).map(pid => [pid, all.get(pid)]);
}
async function stopAll(part) {
  const were = under([dev.server, dev.partner].map(s => s.proc.pid));
  // where nothing was running there is nothing to have gone, and that is no check
  console.log(`   stopped with ${were.length} programs of its own running` + (were.length ? ': ' + [...new Set(were.map(([, q]) => q.line.split(' ')[0].split('/').pop()))].join(', ') : ''));
  await dev.close();
  const left = () => { const now = programs(); return were.filter(([pid, q]) => now.get(pid)?.born === q.born); };
  await maybe(until(() => !left().length, 'every program of its own gone', {ms: 3000, every: 50}));      // as long as the runner gives a program that is ending
  const stay = left();
  if (were.length) ok(part + ': Parseh stopped, no program it started is left running', !stay.length, stay.map(([pid, q]) => pid + ' ' + q.line).join(' | '));
  for (const [pid] of stay) try { Deno.kill(pid, 'SIGKILL'); } catch (_) { /* gone */ }      // a red run leaves none behind either
  return were;
}

/* ============================================================ A: by itself, reviewed there */
async function partA() {
  console.log('A: the partner records by itself; reviewed there');
  await boot('a', {caps: {recorder: true, aligners: ['fa']}, stt: {runtime: true, models: ['large-v3-turbo'],
    segments: [[0.0, 1.5, ' salam donya'], [1.5, 3.0, ' khodahafez']]}});
  await toTranscript();
  ok('the transcript step offers the job by the partner\'s name',
        (await p.textContent('#job-b')) === 'Have ' + partnerName + ' make it');
  /* YouTube first, then the paste box, then the computer that can make a transcript. */
  await waitFor(() => document.querySelector('#job').getAttribute('aria-disabled') === 'false', null, 15000, 'the card asked about');
  const firstA = await p.evaluate(() => {
    const card = document.querySelector('#job-place'), box = document.querySelector('#s-tr .af-bigfield');
    return {after: !!(card.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_PRECEDING), first: !!(document.querySelector('#youtube-subtitles').compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING), or: !document.querySelector('#tr-or').hidden,
            sub: document.querySelector('#job-sub').textContent, text: document.querySelector('#s-tr').innerText};
  });
  ok('YouTube subtitles, then the paste box, then the paired computer', firstA.first && firstA.after && !firstA.or, JSON.stringify(firstA));
  ok('E1: its words say "speech to text", never "Whisper" or "phone"', /speech to text/.test(firstA.sub) && !/Whisper|phone/i.test(firstA.text), firstA.text);
  await measure('the transcript step');
  await shot('a01-transcript-step', 'The transcript step: "Have Desk computer make it", the tile the job is sent from.');
  await tap('#job');
  await waitFor(() => !!document.querySelector('.dk-send-sheet .dk-send-line'), null, 15000, 'the send sheet');
  const sheet = await p.evaluate(() => ({line: document.querySelector('.dk-send-line').textContent,
    asis: document.querySelector('.dk-send-review [data-v=asis]').getAttribute('aria-checked'),
    send: document.querySelector('.dk-send-sheet .dk-sheet-foot .dk-primary').textContent,
    models: [...document.querySelectorAll('.dk-send-more .dk-tile')].map(t => t.dataset.v),
    ownMarked: document.querySelector('.dk-send-more .dk-tile[data-v=""]').getAttribute('aria-checked'),
    exact: document.querySelector('.dk-send-exact input').checked,
    note: (document.querySelector('.dk-send-sheet .dk-send-note') || {}).textContent || ''}));
  const sheetWords = await p.evaluate(() => document.querySelector('.dk-send-sheet').innerText);
  ok('E1: the send sheet says "speech to text", never "Whisper"', /speech to text/.test(sheetWords) && !/Whisper/.test(sheetWords), sheetWords);
  ok('the sheet says where to follow it by the section\'s name (review lane I, decision 9): Settings → Work sent to a computer',
        /Follow it in Settings → Work sent to a computer\.$/.test(sheet.note), sheet.note);
  ok('the sheet says how before sending: recorded by itself there', sheet.line === 'Recorded by itself on ' + partnerName + '.', sheet.line);
  ok('the review choice: "Receive it as it is" marked the very first time (decision 1)', sheet.asis === 'true');
  ok('the primary button names the computer', sheet.send === 'Send to ' + partnerName, sheet.send);
  ok('the More fold lists the computer\'s Whisper models, its own choice marked (decision 7)',
        sheet.models.join(',') === ',large-v3-turbo' && sheet.ownMarked === 'true', JSON.stringify(sheet));
  ok('exact word times on where the computer has the aligner', sheet.exact === true);
  for (const f of Object.keys(FORMS)) {
    await dev.turn(f);
    await laidOut(f);
    await measure('the send sheet (' + f + ')', {send: true, scope: '.dk-send-sheet'});
    await shot('a02-send-sheet-' + f, 'The send sheet, ' + FORMS[f].label + '.');
  }
  await dev.turn('phone');
  await laidOut('phone');
  await tap('.dk-send-review [data-v=review]');
  await waitFor(() => document.querySelector('.dk-send-review [data-v=review]').getAttribute('aria-checked') === 'true', null, 10000, 'the review chosen');
  await shot('a03-review-chosen', 'Review it on Desk computer first, chosen.');
  await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
  await waitFor(() => !!document.querySelector('#job-card .dk-job'), null, 10000, 'the card');
  const held = await p.evaluate(() => ({next: document.querySelector('#flow [data-dk=next]').textContent,
    held: document.querySelector('#flow [data-dk=next]').getAttribute('aria-disabled'),
    field: !!document.querySelector('#v-tr').getClientRects().length}));
  ok('sent: the step waits ("Waits for the transcript", Next shut, the field hidden; decision 6)',
        held.next === 'Waits for the transcript' && held.held === 'true' && !held.field, JSON.stringify(held));
  await shot('a04-sent', 'Sent: the job\'s card at the top of the step.');
  const rec = await waitCard(c => c.stage === 'recording' || c.stage === 'transcribing' || c.stage === 'review', 60000, 'recorded');
  ok('the device is told it is recorded by itself there', /^(Recording|Transcribing|Waiting for the review) on /.test(rec.title), rec.title);
  if (rec.stage === 'recording') await shot('a05-recording', 'Recording on Desk computer, by itself.');
  const rv = await waitCard(c => c.stage === 'review', 90000, 'reached the review');
  ok('Whisper done: "Waiting for the review on <partner>"', rv.title === 'Waiting for the review on ' + partnerName, rv.title);
  await shot('a06-waiting-for-the-review', 'Waiting for the review on Desk computer.');
  await measure('the waiting card');

  // the computer: its hub lists the review first, amber; the review page; Done
  const d = await deskPage();
  await d.goto(deskBase() + '/');
  await d.waitForSelector('.pa-hub:not([hidden]) .pa-row.pa-waits', {timeout: 20000});
  const hub = await d.evaluate(() => ({first: document.querySelector('.pa-hub .pa-row .pa-lbl').textContent,
    amber: document.querySelector('.pa-hub .pa-row').classList.contains('pa-waits'),
    acts: [...document.querySelectorAll('.pa-hub .pa-row .pa-act')].map(a => a.textContent),
    ttl: document.querySelector('.pa-hub .pa-hubttl').textContent}));
  ok('the computer\'s hub lists "A transcript from <device> to review" first, amber, with Review it (decision 8)',
        /^A transcript from .+ to review$/.test(hub.first) && hub.amber && hub.acts.join() === 'Review it', JSON.stringify(hub));
  ok('the hub says "Waiting for you"', /^Waiting for you: 1/.test(hub.ttl), hub.ttl);
  await deskShot(d, 'desk-01-hub-review-first', 'The computer\'s hub: the review waiting for a person, first, amber.');
  // fix B: the videos library's dashed amber card, beside "Continue pending transcription" (docs/app-ui.md 4B)
  await d.goto(deskBase() + '/youtube/');
  const libCard = await d.evaluate(() => { const a = document.querySelector('a.jb-toreview');
    return a ? {t: a.textContent, href: a.getAttribute('href'), dashed: getComputedStyle(a).borderStyle} : null; });
  ok('the computer\'s videos library: a dashed card "A transcript from <device> to review" (fix B)',
        !!libCard && /^A transcript from .+ to review/.test(libCard.t) && /^\/__jobs\/review\//.test(libCard.href) && /dashed/.test(libCard.dashed),
        JSON.stringify(libCard));
  ok('… and it is not a "Continue pending transcription" card of the computer\'s own',
        await d.evaluate(() => ![...document.querySelectorAll('a.book.add')].some(a => /Continue pending transcription/.test(a.textContent))));
  await deskShot(d, 'desk-01b-library-to-review', 'The computer\'s videos library: the transcript from the device to review.');
  await d.click('a.jb-toreview');
  // THE ADD PAGE'S REVIEW on that result (fix B): its own tools, Use this transcript, the box, then Done
  await d.waitForSelector('#jb-bar', {timeout: 20000});
  const bar = await d.textContent('.jb-bar');
  ok('the review\'s bar: "For <device> … not added here" and "Done: send it to <device>"',
        /For .+ · .*it is not added here/.test(bar) && /Done: send it to/.test(bar), bar);
  let tools = true;
  try { await d.waitForSelector('#stt_use:not([disabled])', {timeout: 40000}); } catch (e) { tools = false; }
  ok('the add page\'s own review opens on Whisper\'s result (Use this transcript, the words to look at)', tools &&
        await d.evaluate(() => /salam/.test(document.querySelector('#stt').textContent) && !!document.querySelector('[data-review-word]')),
        await d.evaluate(() => (document.querySelector('#stt') || document.body).textContent.slice(0, 300)));
  ok('… and not its steps after the transcript (no answer, no adding here)', await d.evaluate(() =>
        !['#step-llm-4', '#step-empty-3', '#q2'].some(s => { const e = document.querySelector(s); return e && e.getClientRects().length; })));
  ok('… nor the person\'s own add page draft: it is kept apart', await d.evaluate(() =>
        Object.keys(localStorage).every(k => k !== 'yt_add_draft')));
  await deskShot(d, 'desk-02-review-page', 'The review on the computer, for the device: the add page\'s own tools.');
  await d.click('#stt_use');
  await d.waitForFunction(() => /salam donya/.test(document.querySelector('#transcript').value), null, {timeout: 15000});
  // a correction in the box, as a person makes it after Use; the words around it keep their times
  await d.evaluate(() => { const t = document.querySelector('#transcript'); t.value = t.value.replace('salam donya', 'salam jahan (reviewed)');
    t.dispatchEvent(new Event('input', {bubbles: true})); });
  await deskShot(d, 'desk-02b-review-used', 'Used: the transcript in the box, corrected; Done sends it.');
  await d.click('#done');
  await d.waitForFunction(() => /^Sent/.test(document.querySelector('#say').textContent), null, {timeout: 10000});
  const left = await d.evaluate(() => fetch('/youtube/').then(r => r.text()).then(t => /jb-toreview/.test(t)));
  ok('sent: the library\'s card is gone', !left);
  await d.context().close();

  // the device: the reviewed text in the field
  await waitFor(() => /reviewed/.test(document.querySelector('#v-tr').value), null, 60000, 'the reviewed transcript');
  const took = await p.evaluate(() => ({line: document.querySelector('#job-took').textContent,
    next: document.querySelector('#flow [data-dk=next]').getAttribute('aria-disabled'),
    field: document.querySelector('#v-tr').value}));
  ok('the REVIEWED transcript arrives in the field', /salam jahan \(reviewed\)/.test(took.field), took.field.slice(0, 200));
  ok('the green line says where and how it was made', took.line.startsWith('Made on ' + partnerName + ' by speech to text') && /reviewed there/.test(took.line), took.line);
  const tj = (await get('/__jobs/list')).json.jobs.find(j => j.state === 'done' && j.kind === 'record-transcribe');
  const tr = tj ? (await get('/__jobs/transcript?id=' + tj.id)).json : null;
  ok('the reviewed transcript keeps its word times where the words did not change (fix B: a change dropped them all)',
        !!tr && tr.reviewed && tr.words && tr.words.count > 0 && /with word times/.test(took.line), JSON.stringify(tr && tr.words) + ' ' + took.line);
  ok('Next opens', took.next === 'false');
  ok('no notification while the job\'s own page is in front (decision 2)', !dev.notices.length, JSON.stringify(dev.notices));
  ok('… and its end marked seen', ((await get('/__jobs/news')).json.news || []).length === 0);
  await shot('a07-done', 'Back: the reviewed transcript in the field, the green line.');

  // the review choice remembered; back closes the dialog first; a cancel
  dev.partnerAway();
  await tap('#job');
  await waitFor(() => !!document.querySelector('.dk-send-review'), null, 15000, 'the send sheet again');
  ok('the review choice last made is marked (decision 1)',
        await p.getAttribute('.dk-send-review [data-v=review]', 'aria-checked') === 'true');
  await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
  // The send sheet and its scrim still cover the newly drawn card during their closing transition.
  const cancel = p.locator('#job-card .dk-job-cancel');
  const question = p.getByRole('alertdialog', {name: 'Cancel the transcript?'});
  const confirm = question.getByRole('button', {name: 'Cancel the job', exact: true});
  await cancel.tap({timeout: 10000});
  await question.waitFor({timeout: 5000});
  // Photograph the whole question once its buttons have finished sliding onto the screen.
  if (SHOTS) await confirm.tap({trial: true, timeout: 5000});
  await shot('a08-cancel-asked', 'Cancel the transcript? asked once.');
  await dev.back();
  await question.waitFor({state: 'detached', timeout: 5000});
  ok('back closes the dialog and leaves the job', await cancel.isVisible());
  await cancel.tap({timeout: 5000});
  await question.waitFor({timeout: 5000});
  await confirm.tap({timeout: 5000});
  await waitFor(() => !document.querySelector('#job-card .dk-job') && !!document.querySelector('#v-tr').getClientRects().length, null, 15000, 'the field back');
  const jl = (await get('/__jobs/list')).json.jobs;
  ok('cancelled: the job taken back, the field and its tools back', jl[0].state === 'cancelled', JSON.stringify(jl[0]));
  dev.partnerBack();
  // the offer of the job was on its way to the computer when it stopped answering; it answers now, and what was
  // cancelled stays cancelled: never taken, never recorded there (the thing held: its state for 12 s, asked every 0.3 s)
  const again = new Set();
  for (const t = Date.now(); Date.now() - t < 12000; await sleep(300))
    again.add(((await get('/__jobs/list')).json.jobs.find(j => j.id === jl[0].id) || {}).state);
  ok('cancelled while the computer did not answer: it stays cancelled once it does', [...again].join() === 'cancelled', [...again].join(' -> '));
  // PARSEH IS STOPPED WHILE IT RECORDS: one more transcript sent, and both installs stopped as soon as the computer's
  // hidden browser is up.  (Until a0.8.8 that browser, 11 to 15 programs, played on with nobody listening.)
  await tap('#job');
  await waitFor(() => !!document.querySelector('.dk-send-sheet.dk-in, .dk-send-sheet .dk-sheet-foot .dk-primary'), null, 15000, 'the send sheet once more');
  await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
  const recorder = () => under([dev.partner.proc.pid]).filter(([, q]) => q.line.includes('--user-data-dir=') && q.line.includes('/parseh-rec-'));
  await maybe(until(() => recorder().length, 'the computer\'s hidden browser up', {ms: 60000, every: 50}));
  const were = await stopAll('A');
  ok('A: it was recording when it was stopped: its hidden browser was running', were.some(([, q]) => q.line.includes('/parseh-rec-')),
        were.map(([, q]) => q.line.slice(0, 60)).join(' | '));
}

/* ============================================================ B: by a person, notified, the other kinds */
async function partB() {
  console.log('B: nobody records by itself: a person; the notification; Settings; the PDFs and drawings');
  await boot('b', {caps: {recorder: false}, run_seconds: 1, stt: {runtime: true, models: ['large-v3-turbo'],
    segments: [[0.0, 2.0, ' yek do se']]}});
  await toTranscript();
  await tap('#job');
  await waitFor(() => !!document.querySelector('.dk-send-sheet .dk-send-line'), null, 15000, 'the send sheet');
  const line = await p.evaluate(() => ({t: document.querySelector('.dk-send-line').textContent,
    warn: document.querySelector('.dk-send-line').classList.contains('dk-warn-line')}));
  ok('no recorder there: the sheet says in amber that somebody must record it (decision 4)',
        line.t === 'Somebody at ' + partnerName + ' records it.' && line.warn, JSON.stringify(line));
  await p.evaluate(() => { window.sentEvents = []; window.addEventListener('parseh:job-sent', e => sentEvents.push(e.detail)); });
  await shot('b01-send-sheet-by-a-person', 'The send sheet: somebody at the computer records it (amber).');
  await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
  const w = await waitCard(c => c.stage === 'person', 40000, 'waited for a person');
  const events = await p.evaluate(() => window.sentEvents);
  const cardId = await p.locator('.dk-job[data-job]').first().getAttribute('data-job');
  ok('successful submission signals the shell once, with the real job id and kind',
        events.length === 1 && events[0].id === cardId && events[0].kind === 'record-transcribe', JSON.stringify(events));
  ok('the card: "Waiting for somebody at <partner>"', w.title === 'Waiting for somebody at ' + partnerName, w.title);
  await shot('b02-waiting-for-a-person', 'Waiting for somebody at Desk computer.');
  // the device goes elsewhere: the shelf's half-way card carries the job's line
  await open('/m/videos/');
  await waitFor(() => !!document.querySelector('.dk-halfway-job'), null, 10000, 'the half-way card\'s job line');
  const hw = await p.textContent('.dk-halfway-job');
  ok('the half-way card carries the job: "Transcript: waiting for somebody at …"', /^Transcript: waiting for somebody at /.test(hw), hw);
  await shot('b03-shelf-half-way', 'The videos shelf: the half-way card with the job\'s line.');

  // the computer: the pill amber, Record it now
  const d = await deskPage();
  await d.goto(deskBase() + '/');
  await d.waitForSelector('.pa-hub:not([hidden]) .pa-row.pa-waits', {timeout: 20000});
  const row = await d.evaluate(() => ({lbl: document.querySelector('.pa-hub .pa-row .pa-lbl').textContent,
    acts: [...document.querySelectorAll('.pa-hub .pa-row .pa-act')].map(a => a.textContent),
    pill: document.querySelector('#parseh-activity').classList.contains('pa-waiting')}));
  ok('Activity: "Record a YouTube video for <device>" with Record it now and Not this one',
        /^Record a YouTube video for /.test(row.lbl) && row.acts.join() === 'Record it now,Not this one', JSON.stringify(row));
  ok('the pill turns amber', row.pill);
  await d.evaluate(() => scrollTo(0, 99999));
  await deskShot(d, 'desk-03-record-it-now', 'The computer: a recording waiting for a person, Record it now.');
  await d.click('.pa-hub .pa-row a.pa-act');
  await d.waitForSelector('#go');
  // the page's player ready: the tone this server plays for YouTube (PARSEH_JOBREC_FAKE) loaded to play through
  await d.waitForFunction(() => { const a = document.querySelector('#yt audio'); return !!a && a.readyState >= 4 && !document.querySelector('#go').disabled; }, null, {timeout: 20000});
  await d.click('#go');
  await d.waitForFunction(() => /^Recorded/.test(document.querySelector('#say').textContent), null, {timeout: 40000});
  const said = await d.textContent('#say');
  ok('the person\'s recording page recorded the tab', /^Recorded/.test(said), said);
  await deskShot(d, 'desk-04-recorded', 'Recorded by a person; Whisper next.');
  await d.context().close();
  // the device is on the shelf, not the job's page: the end is NOTIFIED, its tap lands on the add flow
  await maybe(until(() => dev.notices.length, 'the end notified', {ms: 90000, every: 500}));
  const n = dev.notices[0] || {};
  ok('the end is notified (ParsehBridge.notify) while elsewhere (decision 2)', n.title === 'Transcript ready', JSON.stringify(dev.notices));
  ok('… its text names the computer, its link is the add flow (decision 3)', /made on Desk computer/.test(n.text || '') && n.link === '/m/videos/add/', JSON.stringify(n));
  await sleep(16000); // the thing held: for 16 s after the first notification no second one comes (the device's follow-up rounds)
  ok('… once only', dev.notices.length === 1, JSON.stringify(dev.notices));
  await open(n.link || '/m/videos/add/');
  await waitFor(() => /yek do se/.test((document.querySelector('#v-tr') || {}).value || ''), null, 20000, 'the transcript filled');
  ok('the tap lands on the transcript step, filled', await p.evaluate(() => document.querySelector('#flow > [data-step].dk-current').id) === 's-tr');
  await shot('b04-back-from-the-notification', 'The notification\'s tap: the add flow at its transcript step, filled.');

  // "Not this one": the job fails, in words
  await p.evaluate(() => { const f = document.querySelector('#v-tr'); f.value = ''; f.dispatchEvent(new Event('input', {bubbles: true})); });
  await tap('#job');
  await waitFor(() => !!document.querySelector('.dk-send-sheet .dk-send-line'), null, 15000, 'the send sheet');
  await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
  await waitCard(c => c.stage === 'person', 40000, 'waited for a person');
  const jid = (await get('/__jobs/list')).json.jobs.find(j => j.state === 'taken').id;
  await dev.partnerPost('/__jobs/decline', {id: jid});
  const f = await waitCard(c => c.state === 'failed', 30000, 'failed');
  ok('failed: "Not made" with the computer\'s reason', f.title === 'Not made' && /Nobody at Desk computer recorded it/.test(f.line), JSON.stringify(f));
  const ways = await p.evaluate(() => [...document.querySelectorAll('.dk-job-row button')].map(b => b.textContent));
  ok('… and the ways on: Send it again, Paste a transcript instead', ways.join() === 'Send it again,Paste a transcript instead', ways.join());
  await shot('b05-failed', 'Not made: Desk computer said why; Send it again, Paste a transcript instead.');
  await measure('the failed card');
  await tapText('.dk-job-row button', 'Paste a transcript instead');
  await maybe(waitFor(() => !!document.querySelector('#v-tr').getClientRects().length && !document.querySelector('#job-card .dk-job'), null, 10000, 'the field back'));
  ok('Paste a transcript instead: the field is back', await p.evaluate(() => !!document.querySelector('#v-tr').getClientRects().length && !document.querySelector('#job-card .dk-job')));

  // Settings → Work sent to a computer
  await open('/m/settings/jobs/');
  await waitFor(() => !!document.querySelector('[data-jobs-done] .as-jobrow'), null, 15000, 'the jobs list');
  const sj = await p.evaluate(() => ({send: !!document.querySelector('[data-send]'),
    open: [...document.querySelectorAll('[data-jobs-open] .as-jobrow')].length,
    ended: [...document.querySelectorAll('[data-jobs-done] .as-jobrow')].map(r => r.dataset.state)}));
  ok('Settings → Work sent to a computer: no send switch on a device (decision 5)', !sj.send);
  ok('… The last day lists the ended ones, done and failed', sj.ended.includes('done') && sj.ended.includes('failed'), JSON.stringify(sj));
  await measure('Settings → Work sent to a computer');
  await shot('b06-settings-jobs', 'Settings → Work sent to a computer: Under way, The last day.');
  await tap('[data-jobs-done] .as-jobrow[data-state=failed]');
  await waitFor(() => !!document.querySelector('.dk-sheet .dk-job'), null, 8000, 'the job\'s sheet');
  await shot('b07-job-sheet', 'A job\'s sheet in Settings.');
  await tapText('.dk-sheet-foot button', 'Remove from the list');
  // the list drawn again without it: waited for, and what it holds said if it does not come
  let removed = true;
  try { await waitFor(() => !document.querySelector('[data-jobs-done] .as-jobrow[data-state=failed]'), null, 15000, 'the failed row gone'); }
  catch (e) { removed = false; }
  ok('Remove from the list', removed, removed ? '' : JSON.stringify(await p.evaluate(() => ({
    rows: [...document.querySelectorAll('[data-jobs-done] .as-jobrow')].map(r => r.dataset.state + ' ' + r.dataset.job + ' ' + r.textContent.replace(/\s+/g, ' ').slice(0, 60)),
    sheets: [...document.querySelectorAll('.dk-sheet.dk-in')].map(e => e.textContent.replace(/\s+/g, ' ').slice(0, 80))}))) +
    ' jobs: ' + JSON.stringify((((await get('/__jobs/list')).json || {}).jobs || []).map(j => [j.id, j.kind, j.state])));

  // a document's LaTeX drawing, drawn there
  const made = await dev.devicePost('/studio/api/docs', {markdown: '---\ntitle: Drawn there\nlang: en\n---\n# Drawn there\n\n::::latex\n\\fbox{\\Large drawn there: $x^2+y^2=1$}\n::::\n'});
  const docId = made.body && (made.body.id || (made.body.meta || {}).id || (made.body.doc || {}).id);
  ok('a document with a drawing written on the device', !!docId, JSON.stringify(made).slice(0, 300));
  if (docId) {
    await open('/studio/doc/' + docId);
    let framed = true;
    try { await waitFor(() => !!document.querySelector('.latex-fail [data-latex-lend]'), null, 20000, 'the frame\'s button'); }
    catch (e) { framed = false; }
    if (ok('the frame not drawn says who draws it', framed && /^Have Desk computer draw it$/.test(await p.textContent('.latex-fail [data-latex-lend]')))) {
      await shot('b08-drawing-frame', 'A drawing not drawn on the device: Have Desk computer draw it.');
      await tap('.latex-fail [data-latex-lend]');
      await waitFor(() => !!document.querySelector('.dk-send-sheet .dk-sheet-foot .dk-primary'), null, 15000, 'the drawing\'s send sheet');
      await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
      await waitFor(() => !!document.querySelector('.latex-fail .dk-job'), null, 10000, 'the card in the frame');
      await shot('b09-drawing-sent', 'Being drawn on Desk computer: the card in its frame.');
      let drawn = true;
      try { await waitFor(() => !document.querySelector('.latex-fail') && !!document.querySelector('.latex-block svg, .latex-block img, figure img, img[src*="latex"], object'), null, 120000, 'the drawing'); }
      catch (e) { drawn = false; console.log('    ' + e.message); }
      ok('the drawing came back into its place', drawn);
      await shot('b10-drawn', 'Drawn: the picture in its place.');
    }
    // the document's PDF
    await open('/studio/doc/' + docId + '?pdf=1');
    await waitFor(() => !!document.querySelector('.dk-pdf-sheet .dk-pdf-none, .dk-pdf-sheet .dk-pdf-here'), null, 15000, 'the PDF sheet');
    ok('a document\'s PDF sheet: not made here, a tile to have it made', await p.evaluate(() => !!document.querySelector('.dk-pdf-sheet .dk-pdf-none') && !!document.querySelector('.dk-pdf-sheet .dk-tile')));
    await shot('b11-doc-pdf-sheet', 'A document\'s PDF: not made on this device; Have Desk computer make it.');
    await tap('.dk-pdf-sheet .dk-tile');
    await waitFor(() => !!document.querySelector('.dk-send-sheet .dk-sheet-foot .dk-primary'), null, 15000, 'the PDF send sheet');
    await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
    let here = true;
    try { await waitFor(() => !!document.querySelector('.dk-pdf-sheet .dk-pdf-here'), null, 240000, 'the PDF here'); } catch (e) { here = false; console.log('    ' + e.message + ' -- ' + await jobsSeen()); }
    ok('the document\'s PDF made there and back here', here);
    if (here) {
      const u = await p.evaluate(() => (document.querySelector('.dk-pdf-sheet .dk-send-sub') || {}).textContent);
      ok('… "Made on Desk computer today at …"', /^Made on Desk computer today at /.test(u || ''), u);
      const pdfr = await get('/studio/pdf/' + docId);
      ok('… and the device serves it', pdfr.status === 200 && pdfr.text.startsWith('%PDF'), String(pdfr.status));
      await shot('b12-doc-pdf-here', 'Its PDF is here.');
      await open('/studio/');
      let chip = '';
      try { chip = await waitFor(() => (document.querySelector('.dk-chip') || {}).textContent, null, 8000, 'the chip'); } catch (_) {}
      ok('the documents shelf: a chip "✓ PDF made on <partner>" on its card', chip === '✓ PDF made on ' + partnerName, chip);
      await shot('b12b-studio-chip', 'The documents shelf: the chip on the document\'s card.');
    }
  }
  // fix B: the editor (3D) and an exercise's LaTeX field (3C) send theirs too
  await editorPill();
  await editorJobs();
  await exformDrawing();
  // a book's PDF (the partner's book build is the harness's stand-in)
  await bookPdf();
  await stopAll('B');
}

/* fix B: THE EDITOR sends a drawing typed in it (not saved: the text itself goes) and the document's PDF (its changes
   saved first, when the person says so) -- the brief's "from the mobile document page, the editor (3D) and an
   exercise's LaTeX field (3C)" */
async function editorJobs() {
  const made = await dev.devicePost('/studio/api/docs', {markdown: '---\ntitle: Edited here\nlang: en\n---\n# Edited here\n\nSome text.\n'});
  const id = made.body && (made.body.id || (made.body.meta || {}).id);
  if (!ok('a document to edit on the device', !!id, JSON.stringify(made).slice(0, 200))) return;
  await open('/studio/doc/' + id + '/edit');
  await waitFor(() => window.__appEdit && document.querySelector('#sheet [data-src-line]'), null, 20000, 'the editor');
  await p.evaluate(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await p.keyboard.insertText('\n::::latex\n\\fbox{drawn from the editor, fix B}\n::::\n');
  await p.evaluate(() => document.activeElement.blur());
  // the text taken in (the editor's state and draft follow its input) and the keyboard gone
  await waitFor(() => /drawn from the editor/.test(document.querySelector('#src').value) && !document.documentElement.hasAttribute('data-keyboard'), null, 10000, 'the text in, the keyboard gone');
  await tap('#ae-switch');
  let framed = true;
  try { await waitFor(() => !!document.querySelector('#sheet .latex-fail [data-latex-lend]'), null, 25000, 'the frame\'s button in the editor\'s preview'); }
  catch (e) { framed = false; console.log('    ' + e.message); }
  if (ok('the editor\'s preview: a drawing typed (not saved) carries "Have <partner> draw it"', framed &&
            /^Have Desk computer draw it$/.test(await p.textContent('#sheet .latex-fail [data-latex-lend]')))) {
    await shot('b14-editor-drawing-frame', 'The editor\'s preview: a drawing typed on the device, Have Desk computer draw it.');
    await tap('#sheet .latex-fail [data-latex-lend]');
    await waitFor(() => !!document.querySelector('.dk-send-sheet.dk-in .dk-sheet-foot .dk-primary'), null, 15000, 'the send sheet');
    await tap('.dk-send-sheet.dk-in .dk-sheet-foot .dk-primary');
    await waitFor(() => !!document.querySelector('#sheet .latex-fail .dk-job'), null, 10000, 'the card in the frame');
    await shot('b15-editor-drawing-sent', 'Being drawn on Desk computer: the card in the editor\'s preview.');
    let drawn = true;
    try { await waitFor(() => !document.querySelector('#sheet .latex-fail') && !!document.querySelector('#sheet img[src*="latex"], #sheet .latex-block img, #sheet figure img, #sheet svg'), null, 150000, 'the drawing in the preview'); }
    catch (e) { drawn = false; console.log('    ' + e.message); }
    ok('… drawn there and back in the editor\'s preview, the text not saved for it', drawn &&
          !/drawn from the editor/.test(((await get('/studio/api/docs/' + id)).json || {}).markdown || ''));
    await shot('b16-editor-drawn', 'Drawn: the picture in the editor\'s preview.');
    await tap('#ae-switch');
  }
  // the PDF from the editor's ⋯: the changes are saved first, when the person says so
  await tap('#ae-more'); await waitFor(() => !!document.querySelector('.ae-moresheet.dk-in'), null, 8000, 'More');
  ok('⋯ has PDF… with a computer paired', !!(await rect('#ae-m-pdf')));
  await tap('#ae-m-pdf');
  await waitFor(() => !!document.querySelector('.dk-sheet.dk-dialog.dk-in'), null, 8000, 'Save first?');
  ok('unsaved changes: "Save the changes first?" is asked', /Save the changes first/.test(await p.textContent('.dk-sheet.dk-dialog.dk-in')));
  await tapText('.dk-sheet.dk-dialog.dk-in button', 'Save, then go on');
  try { await waitFor(() => !!document.querySelector('.dk-pdf-sheet .dk-tile'), null, 20000, 'the PDF sheet'); }
  catch (e) { throw Error(e.message + ' -- ' + await jobsSeen()); }
  ok('… saved, then the PDF sheet: not made here, a tile to have it made',
        /drawn from the editor/.test(((await get('/studio/api/docs/' + id)).json || {}).markdown || '') &&
        await p.evaluate(() => !!document.querySelector('.dk-pdf-sheet .dk-pdf-none')));
  await shot('b17-editor-pdf-sheet', 'The editor\'s ⋯ → PDF…: Have Desk computer make it.');
  await tap('.dk-pdf-sheet .dk-tile');
  await waitFor(() => !!document.querySelector('.dk-send-sheet.dk-in .dk-sheet-foot .dk-primary'), null, 15000, 'the PDF send sheet');
  await tap('.dk-send-sheet.dk-in .dk-sheet-foot .dk-primary');
  let here = true;
  try { await waitFor(() => !!document.querySelector('.dk-pdf-sheet .dk-pdf-here'), null, 240000, 'the PDF here'); } catch (e) { here = false; console.log('    ' + e.message + ' -- ' + await jobsSeen()); }
  const pdfr = await get('/studio/pdf/' + id);
  ok('the document\'s PDF, asked from the editor, made there and kept here', here && pdfr.status === 200 && pdfr.text.startsWith('%PDF'), String(pdfr.status));
  await shot('b18-editor-pdf-here', 'The editor: its PDF is here.');
  await closeSheets();
}

/* THE WORKING PILL AND THE EDITOR'S BAR (a0.8.8).  The pill of a running task (lib/activity.js) keeps off the page's
   controls by going up over them, and the editor's text fills the window: it went over the bar and lay on the ⋯ for as
   long as the task ran.  A task runs, the text shows: the pill is over no button of the bar, and a finger on the ⋯ opens
   More -- in each form the editor is drawn in, light and dark.  The task is the page's own (no job sent), so it runs
   exactly as long as the check wants it to. */
async function editorPill() {
  const made = await dev.devicePost('/studio/api/docs', {markdown: '---\ntitle: Under the pill\nlang: en\n---\n# Under the pill\n\nSome text.\n'});
  const id = made.body && (made.body.id || (made.body.meta || {}).id);
  const was = dev.form;
  await open('/studio/');
  for (const theme of ['light', 'dark']) {
    await p.evaluate(t => localStorage.setItem('parseh_theme', t), theme);       // the studio's pages wear it as they load
    await open('/studio/doc/' + id + '/edit');
    await waitFor(t => window.__appEdit && document.querySelector('#sheet [data-src-line]') && (document.body.dataset.theme || 'light') === t,
                  theme, 20000, 'the editor, ' + theme);
    for (const form of ['phone', 'phone-sideways', 'tablet']) {
      await dev.turn(form);
      await calm();
      await p.evaluate(() => { window.__pillTask = ParsehActivity.local('Draw the LaTeX of “Under the pill”'); });
      const at = await still(() => p.evaluate(() => {
        const box = e => { const r = e.getBoundingClientRect(); return r.width && r.height ? {l: r.left, t: r.top, r: r.right, b: r.bottom} : null; };
        const pill = box(document.querySelector('#parseh-activity .pa-pill')), src = box(document.querySelector('#src'));
        const over = b => !!(pill && b && b.l < pill.r && b.r > pill.l && b.t < pill.b && b.b > pill.t);
        const bar = [...document.querySelectorAll('.ae-bar button, .ae-bar a')].filter(e => box(e));
        return {pill: pill && [pill.l, pill.t, pill.r, pill.b].map(Math.round), text: !!src, buttons: bar.map(e => e.id || e.className),
                under: bar.filter(e => over(box(e))).map(e => e.id || e.className)};
      }), 'the pill of the task, placed', {quiet: 700});      // it is placed as it is drawn, and again twice a second
      ok(form + ', ' + theme + ': a task runs and the text shows: its pill is over no button of the editor\'s bar',
         at.pill && at.text && at.buttons.includes('ae-more') && !at.under.length, JSON.stringify(at));
      let more = '';
      try { await tap('#ae-more'); await waitFor(() => !!document.querySelector('.ae-moresheet.dk-in'), null, 8000, 'More'); }
      catch (e) { more = e.message; }
      ok(form + ', ' + theme + ': … and a finger on the ⋯ opens More', !more, more);
      await closeSheets();
      await p.evaluate(() => window.__pillTask.end(false));
    }
  }
  await p.evaluate(() => localStorage.setItem('parseh_theme', 'light'));
  await dev.turn(was);
}

/* fix B: AN EXERCISE'S LATEX FIELD (3C): the form's preview frame sends the card's drawing; drawn, the preview shows it */
async function exformDrawing() {
  await open('/exercises/deck/english/everyday-english/');
  await waitFor(() => !!document.querySelector('#ad-rows'), null, 15000, 'the deck');
  await tap('#ad-add'); await waitFor(() => !!document.querySelector('.exa-pickersheet.dk-in'), null, 8000, 'the picker');
  await tap('.exa-tile[data-type="flashcard:jolly"]'); await waitFor(() => !!document.querySelector('.exa-sheet.dk-in'), null, 8000, 'the form');
  // the form's fields drawn, and its sheet at rest
  await waitFor(() => !!document.querySelector('.exa-sheet textarea.ex-jolly-text'), null, 8000, 'the card\'s fields');
  await calm();
  await p.evaluate(() => { document.querySelector('.exa-sheet textarea.ex-jolly-text').id = 'jb-jolly'; });
  await tapField('#jb-jolly');
  await p.keyboard.insertText('::::latex\n\\fbox{drawn for a card, fix B}\n::::');
  // a Jolly card needs its back too
  const n = await p.evaluate(() => { const t = [...document.querySelectorAll('.exa-sheet textarea.ex-jolly-text')]; t.forEach((x, i) => { x.id = 'jb-jolly-' + i; }); return t.length; });
  for (let i = 1; i < n; i++) { await tapField('#jb-jolly-' + i); await p.keyboard.insertText('Side ' + i + ' of the card.'); }
  await p.evaluate(() => document.activeElement.blur());
  // the field's note drawn on its input (markdown/app/static/exform.js exAppLatexNote)
  await maybe(waitFor(() => !!document.querySelector('.exa-latexnote'), null, 10000, 'the LaTeX field\'s note'));
  const note = await p.evaluate(() => (document.querySelector('.exa-latexnote') || {}).textContent || '');
  ok('the LaTeX field says how it is drawn: "Have <partner> draw it", in the preview', /Have Desk computer draw it/.test(note) && !/when it is next reached/.test(note), note);
  await tap('#exa-preview-btn');
  let framed = true;
  try { await waitFor(() => !!document.querySelector('.exa-preview .latex-fail [data-latex-lend]'), null, 25000, 'the preview frame\'s button'); }
  catch (e) { framed = false; console.log('    ' + e.message); }
  if (!ok('the form\'s preview frame carries "Have <partner> draw it"', framed, await p.evaluate(() => JSON.stringify({
      lend: !!window.ParsehLatexLend, frames: [...document.querySelectorAll('.exa-preview .latex-fail, .exa-preview [data-latex-kind]')].map(f => f.outerHTML.slice(0, 160)),
      pv: (document.querySelector('.exa-preview') || {}).textContent.slice(0, 200)})))) return;
  await shot('b19-exform-drawing-frame', 'An exercise\'s preview: its drawing waits; Have Desk computer draw it.');
  await tap('.exa-preview .latex-fail [data-latex-lend]');
  await waitFor(() => !!document.querySelector('.dk-send-sheet.dk-in .dk-sheet-foot .dk-primary'), null, 15000, 'the send sheet');
  await tap('.dk-send-sheet.dk-in .dk-sheet-foot .dk-primary');
  await waitFor(() => !!document.querySelector('.exa-preview .latex-fail .dk-job'), null, 10000, 'the card in the frame');
  let drawn = true;
  try { await waitFor(() => !document.querySelector('.exa-preview .latex-fail') && !!document.querySelector('.exa-preview img, .exa-preview svg'), null, 150000, 'the card\'s drawing'); }
  catch (e) { drawn = false; console.log('    ' + e.message); }
  ok('the card\'s drawing made there and shown in the form\'s preview', drawn);
  await shot('b20-exform-drawn', 'Drawn: the card\'s drawing in the form\'s preview.');
  await closeSheets();
  for (const k of ((await get('/__drafts')).json || {}).drafts || [])
    if (/^exercise:/.test(k.key)) await fetch(dev.base + '/__drafts/' + encodeURIComponent(k.key), {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}});
}
const waitForWork = test => until(async () => { const c = (await get('/__work')).json; return c && test(c) ? c : null; },
  'the headless work door in the state wanted', {ms: 90000, every: 100, show: async () => 'work: ' + (await get('/__work')).text + ', jobs: ' + (await get('/__jobs/list')).text});
async function bookPdf() {
  const book = '/books/persian/mini-fa/reader/';
  await open(book + '?pdf=1');
  await waitFor(() => !!document.querySelector('.dk-pdf-sheet .dk-tile'), null, 15000, 'the book\'s PDF sheet');
  await tap('.dk-pdf-sheet .dk-tile');
  await waitFor(() => !!document.querySelector('.dk-send-sheet .dk-sheet-foot .dk-primary'), null, 15000, 'the book\'s send sheet');
  ok('the book\'s sheet: "<partner> makes its PDF with LaTeX"', /makes its PDF with LaTeX/.test(await p.textContent('.dk-send-line')));
  const sentAt = dev.calls.length;
  const hold = TMP + '/hold-book-build';
  await Deno.writeTextFile(hold, 'Wait until the book is observed while its reader is closed.');
  try {
    await tap('.dk-send-sheet .dk-sheet-foot .dk-primary');
    const taken = await waitForWork(s => s.work.some(w => w.what === 'job' && w.kind === 'book-build' && w.phase === 'job'));
    console.log('    accepted build:', JSON.stringify(taken.work));
    await maybe(until(() => dev.calls.slice(sentAt).some(c => c.method === 'busy' && c.args.includes('book-build')), 'the shell told busy', {ms: 5000, every: 50}));
    ok('visible reader reports the accepted book build to the shell',
          dev.calls.slice(sentAt).some(c => c.method === 'busy' && c.args.includes('book-build')),
          JSON.stringify(dev.calls.slice(sentAt).filter(c => c.method === 'busy')));
    await p.goto('about:blank');
    const work = (await get('/__work')).json;
    const active = work.work.find(j => j.what === 'job' && j.kind === 'book-build');
    ok('headless worker sees the accepted build while no Parseh page is open',
          work.busy && active && active.partner_name === partnerName && !!active.title, JSON.stringify(work));
    // a0.7.3 P4: the computer's stage named, so the notification says what it is doing even with no count
    ok('the followed job names its stage (what the computer said, or that it took it)',
          active && typeof active.stage === 'string' && active.stage.length > 0, JSON.stringify(active));
  } finally {
    await Deno.remove(hold);
  }
  await open(book + '?pdf=1');
  let bh = true;
  try { await waitFor(() => !!document.querySelector('.dk-pdf-sheet .dk-pdf-here'), null, 120000, 'the book\'s PDF here'); } catch (e) { bh = false; console.log('    ' + e.message + ' -- ' + await jobsSeen()); }
  ok('the book\'s PDF made there and kept with the book here', bh);
  await waitForWork(s => !s.busy);
  const busyIndex = dev.calls.findIndex((c, i) => i >= sentAt && c.method === 'busy' && c.args.includes('book-build'));
  await maybe(until(() => busyIndex >= 0 && dev.calls.slice(busyIndex + 1).some(c => c.method === 'idle'), 'the shell told idle', {ms: 5000, every: 50}));
  ok('the receiver returns to idle after the finished job',
        busyIndex >= 0 && dev.calls.slice(busyIndex + 1).some(c => c.method === 'idle'));
  await shot('b13-book-pdf-here', 'The book\'s PDF is here.');
  const rd = await get('/books/persian/mini-fa/reader/');
  ok('the book keeps a reader after its PDF came back (a device that holds little lost it: lib/syncbuilds.py)', rd.status === 200, String(rd.status));
}

/* ============================================================ N: a computer with no speech to text (E1) */
async function partN() {
  console.log('N: the paired computer has no speech to text: its card greyed with the reason, the paste box first');
  await boot('n', {caps: {recorder: true}, stt: {runtime: false, models: []}});
  await toTranscript();
  await maybe(waitFor(() => document.querySelector('#job').getAttribute('aria-disabled') === 'true', null, 15000, 'the card greyed'));
  const n = await p.evaluate(() => {
    const card = document.querySelector('#job-place'), box = document.querySelector('#s-tr .af-bigfield'), b = document.querySelector('#job');
    return {shown: !!b.getClientRects().length, off: b.getAttribute('aria-disabled'), sub: document.querySelector('#job-sub').textContent,
            after: !!(card.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_PRECEDING), or: !document.querySelector('#tr-or').hidden,
            text: document.querySelector('#s-tr').innerText};
  });
  ok('E1: none can: the card is there, greyed (aria-disabled), after the paste box', n.shown && n.off === 'true' && n.after && !n.or, JSON.stringify(n));
  ok('E1: it says why: "' + partnerName + ' cannot make it now: it has no speech to text installed."',
        n.sub.startsWith(partnerName + ' cannot make it now: it has no speech to text installed.'), n.sub);
  ok('E1: no "Whisper", no "phone" on the step', !/Whisper|phone/i.test(n.text), n.text);
  await measure('the transcript step, none can');
  await shot('n01-transcript-none-can', 'The transcript step: the computer cannot (no speech to text), its card greyed with the reason.');
  await tap('#job');
  await sleep(1200);   // the thing held: for 1.2 s after a tap on the greyed card no send sheet opens
  ok('E1: a tap on the greyed card opens no sheet that then refuses', !(await p.$('.dk-send-sheet')));
  await stopAll('N');
}

/* ============================================================ the suite's own check: a broken kit */
async function broken() {
  console.log('the suite\'s own check: the review choice never remembered (a broken kit)');
  await boot('c', {caps: {recorder: false}, stt: {runtime: true, models: ['large-v3-turbo']}});
  await fetch(dev.base + '/__jobs/prefs', {method: 'POST', headers: {Cookie: 'parseh_app_key=' + dev.key, 'Content-Type': 'application/json'},
    body: JSON.stringify({review: true})});
  await p.route('**/lib/devkit.js*', async r => {
    const res = await r.fetch();
    const body = (await res.text()).replace("value: lastReview ? 'review' : 'asis'", "value: 'asis'");
    await r.fulfill({response: res, body});
  });
  await toTranscript();
  await tap('#job');
  await waitFor(() => !!document.querySelector('.dk-send-review'), null, 15000, 'the send sheet');
  const kept = await p.getAttribute('.dk-send-review [data-v=review]', 'aria-checked');
  ok('THE CHECK CATCHES IT: with the broken kit the last choice is not marked', kept !== 'true', kept);
  await stopAll('C');
}

try {
  if (PART === 'all' || PART === 'A') await partA();
  // a person's recording is the browser's own MediaRecorder, which hears in the computer's time: on the test's clock
  // (tests/smart/under.mjs) part B is left to tests/smart/journey/sync-recorded.mjs
  if (PART === 'all' && Deno.env.get('PARSEH_TEST_CLOCK')) console.log('B: not on the test\'s clock (journey/sync-recorded.mjs has it)');
  else if (PART === 'all' || PART === 'B') await partB();
  if (PART === 'all' || PART === 'N') await partN();
  if (PART === 'all' || PART === 'C') await broken();
  if (PART === 'D') { await boot('d', {caps: {recorder: false}, run_seconds: 1}); await bookPdf(); await stopAll('D'); }
  if (PART === 'E') { await boot('e', {caps: {recorder: false}, run_seconds: 1}); await editorJobs(); await exformDrawing(); await stopAll('E'); }
  if (PART === 'P') { await boot('p', {caps: {recorder: false}, run_seconds: 1}); await editorPill(); await stopAll('P'); }
} catch (e) {
  failed('the suite ran to its end: ' + (e.stack || e.message));
  try { if (p) await p.screenshot({path: TMP + '/failed.png'}); } catch (_) {}
  try { if (dev) await dev.close(); } catch (_) {}
}
if (desk) await desk.close();
if (SHOTS && SHOTLIST.length) {
  const rows = SHOTLIST.map(s => `<figure><img src="${s.name}.png" alt=""${s.desk ? ' class="desk"' : ''}><figcaption><b>${s.name}</b> ${s.caption}</figcaption></figure>`).join('\n');
  await Deno.writeTextFile(SHOTS + '/index.html', `<!doctype html><meta charset="utf-8"><title>4B built: the jobs a device sends</title>
<style>body{font:15px system-ui;margin:20px;background:#f3eff1}figure{display:inline-block;vertical-align:top;margin:8px;max-width:320px}
img{max-width:320px;border:1px solid #ccc}img.desk{max-width:640px}figure:has(img.desk){max-width:640px}</style>
<h1>a0.7.1 4B, as built: the jobs a device sends</h1><p>tests/app_jobs.mjs, the launcher's device paired with a real partner install, by touch.</p>
${rows}`);
}
if (!counts().failed && !Deno.env.get('JOBS_KEEP')) await Deno.remove(TMP);
done();
