// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A DEVICE HOLDS, driven on the launcher's device PAIRED WITH A REAL PARTNER (a0.7.1, lane 4A; docs/app-ui.md
   "What a device holds (4A)", docs/sync.md "What a device holds").  By touch (taps, a finger drawn with CDP touch
   events), under the device's limits, in the five forms.

   The partner (a computer, tests/app_device.py partner) is given a narrated book with six recordings and a video
   whose "film" is a 40 MB sound (WAV: Chromium decodes it; a test Chromium has no H.264).  The device syncs and
   takes both WITHOUT their heavy files.  Then, for real:
     * the light take: the recordings and the film are absent, named in the record, and the hashes are the partner's;
     * the reader's ⚙ -> On this device -> Choose…: the recordings sheet, rows four fifths wide, a finger drawn down
       rows 2-5 ticks exactly those, a stroke in the strip ticks nothing; Fetch 4 -> they are on the device;
     * the narration reaching a recording not here stops with "Fetch and go on", which fetches it and plays;
     * the player: the cover, ▶ Watch from <partner>: the film plays by range through the device's own server and
       NOTHING of it is written on the device; the partner SIGSTOPped mid-film -> "cannot be reached" -> SIGCONT ->
       "is back" -> ▶ Go on from;
     * Remove from this device: the shelf's dashed card says both sizes; the partner still has the book and its log
       never hears of a deletion or of any change from the device; Fetch brings it back;
     * Settings -> What this device holds: kinds biggest first, the three switches, the bins under one heading,
       a deleted deck put back;
     * the shelf's floating "+ Add" is not drawn on an add page (3B's fault).
   Every screen: targets >= 48 px, no sideways scroll; back closes a sheet first.

     CHROME_BIN=… PARSEH_PYTHON=… flock ~/.cache/parseh-suite.lock deno run --allow-all tests/app_holds.mjs [gallery dir] */
import { startDevice, FORMS, PY } from './lib/applaunch.mjs';
import { check, counts, done, failed, until, still, sleep, tap as press } from './lib/check.mjs';

// the suite's checks are SOFT (each counted, the run goes on to say every failure): the toolbox's check; `ok` is the
// same, answering whether it held, for the few places that then say more
const ok = (v, m) => { check(!!v, m); return !!v; };
const same = (got, want, m) => ok(JSON.stringify(got) === JSON.stringify(want),
  m + (JSON.stringify(got) === JSON.stringify(want) ? '' : ': got ' + JSON.stringify(got) + ' want ' + JSON.stringify(want)));
const GALLERY = Deno.args[0] || '';
if (GALLERY) await Deno.mkdir(GALLERY, {recursive: true});
const shots = [];
const dec = new TextDecoder();
function sh(cmd) {
  const o = new Deno.Command('bash', {args: ['-c', cmd]}).outputSync();
  if (!o.success) throw Error(cmd + ': ' + dec.decode(o.stderr));
  return dec.decode(o.stdout);
}
function pyRun(code, ...args) {
  const o = new Deno.Command(PY, {args: ['-c', code, ...args]}).outputSync();
  if (!o.success) throw Error('python: ' + dec.decode(o.stderr));
  return JSON.parse(dec.decode(o.stdout));
}
const SQL = 'import json,sqlite3,sys\nc=sqlite3.connect(sys.argv[1])\nprint(json.dumps(c.execute(sys.argv[2]).fetchall()))';
const sql = (db, q) => pyRun(SQL, db, q);
/* A WAIT WHOSE TIMEOUT IS THE RED OF THE CHECK WRITTEN RIGHT AFTER IT (soft, so the run goes on): fn's first truthy
   answer; run out, it says so and gives fn's last answer, which that check then finds wrong.  Every other wait is the
   toolbox's until, which throws.  (A page that navigates while it is asked is asked again: until reads on after an error.) */
async function seen(fn, ms = 30000, every = 300) {
  let last;
  return until(async () => (last = await fn()), String(fn).replace(/\s+/g, ' ').slice(0, 140), {ms, every})
    .catch(e => { console.log('    (' + String(e.message).split('\n')[0].slice(0, 400) + ')'); return last; });
}

Deno.env.set('TEST_FETCH_BOUNDARY', '1');
const dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true});
const D = dev.run + '/device', Pt = dev.run + '/partner';
const BOOK = 'book:english/mini-far', VID = 'video:english/far-market-c0ffee';
try {
  console.log('\n== the partner holds a narrated book and a video; the device syncs');
  // the partner's things: copies of the device's seeded book (its reader built) and video, under names of their own
  sh(`mkdir -p ${Pt}/root/books/english ${Pt}/root/youtube/videos/english
      cp -r ${D}/root/books/english/mini-en ${Pt}/root/books/english/mini-far
      rm -f ${Pt}/root/books/english/mini-far/audio/slow.wav
      for i in 2 3 4 5 6; do cp ${Pt}/root/books/english/mini-far/audio/part1.mp3 ${Pt}/root/books/english/mini-far/audio/far$i.mp3; printf "%0${'$'}{i}d" 0 >> ${Pt}/root/books/english/mini-far/audio/far$i.mp3; done
      V=$(ls -d ${D}/root/youtube/videos/english/*/ | head -1); cp -r "$V" ${Pt}/root/youtube/videos/english/far-market-c0ffee
      rm -f ${Pt}/root/youtube/videos/english/far-market-c0ffee/media.*
      cp -r "$V" ${Pt}/root/youtube/videos/english/far-other-c0ffee
      rm -f ${Pt}/root/youtube/videos/english/far-other-c0ffee/media.*`);
  pyRun(`import json,sys,wave,math,struct
b=sys.argv[1]+'/root/books/english/mini-far/book.json'; m=json.load(open(b))
m.update(title='A Book Far Away', title_latin='A Book Far Away', slug='mini-far', audio='audio/part1.mp3')
subs=['1.1','1.2','2.1','2.2','2.2','2.2']
m['narrations']=[{'id':'n%d'%(i+1),'audio':'audio/part1.mp3' if i==0 else 'audio/far%d.mp3'%(i+1),'transcript':'','from':subs[i],'to':''} for i in range(6)]
json.dump(m,open(b,'w'))
v=sys.argv[1]+'/root/youtube/videos/english/far-market-c0ffee/video.json'; m=json.load(open(v))
m.update(id='far-market-c0ffee', title='Far market', kind='audio'); json.dump(m,open(v,'w'))
o=sys.argv[1]+'/root/youtube/videos/english/far-other-c0ffee/video.json'; m=json.load(open(o))
m.update(id='far-other-c0ffee', title='Far other', channel='Another channel far away'); json.dump(m,open(o,'w'))
w=wave.open(sys.argv[1]+'/root/youtube/videos/english/far-market-c0ffee/media.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
one=b''.join(struct.pack('<h',int(8000*math.sin(2*math.pi*440*i/16000))) for i in range(16000))
for s in range(1250): w.writeframes(one)
w.close(); print('1')`, Pt);
  const paired = await dev.pair();
  same(paired.status, 200, 'paired with the real partner');
  const pid = (await dev.devicePost('/settings/api/devices/state')).body.partners[0].id;
  const pname = (await dev.devicePost('/settings/api/devices/state')).body.partners[0].name;
  async function syncNow() {
    const t0 = Date.now() / 1000;
    await dev.devicePost('/settings/api/devices/sync-now', {});
    return await until(async () => {
      const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
      return s.sent && s.sent.at > t0 && s.state === 'idle' ? s : null;
    }, 'a sync sent and the partner idle again', {ms: 120000, every: 700});
  }
  const s1 = await syncNow();
  check(s1 && s1.last && s1.last.complete, 'the device synced with the partner: pulled and sent');
  // lane G lends a computer's reader to the device; this partner never ran a build, so its reader is copied in (a
  // stand-in for the lent build; a reader is a build, never a unit's file: it changes no hash)
  sh(`cp -r ${Pt}/root/books/english/mini-far/reader ${D}/root/books/english/mini-far/`);

  // -- the light take
  const held = rel => { try { Deno.statSync(D + '/root/' + rel); return true; } catch (_) { return false; } };
  same([held('books/english/mini-far/book.json'), held('books/english/mini-far/audio/part1.mp3'), held('books/english/mini-far/audio/far3.mp3'),
      held('youtube/videos/english/far-market-c0ffee/annotations.json'), held('youtube/videos/english/far-market-c0ffee/media.wav')],
     [true, false, false, true, false], 'the book and the video came WITHOUT their recordings and film (decision 2)');
  const rec = JSON.parse(Deno.readTextFileSync(D + '/root/books/english/mini-far/.held-without.json'));
  same(Object.keys(rec.files).sort(), ['audio/far2.mp3', 'audio/far3.mp3', 'audio/far4.mp3', 'audio/far5.mp3', 'audio/far6.mp3', 'audio/part1.mp3'],
     'each absent recording is named in the unit\'s record, by sha and size');
  const hashOf = (root, uid) => (sql(root + '/config/sync/log.sqlite', `SELECT hash FROM units WHERE unit='${uid}'`)[0] || [null])[0];
  same(hashOf(D, BOOK), hashOf(Pt, BOOK), 'the book held light has exactly the partner\'s hash');
  same(hashOf(D, VID), hashOf(Pt, VID), 'the video held without its film has exactly the partner\'s hash');
  const devId = (await dev.devicePost('/settings/api/devices/state')).body.me?.id ||
                sql(D + '/config/sync/log.sqlite', "SELECT install FROM changes WHERE op='put' LIMIT 1")[0][0];

  const page = dev.page;
  const errors = [];
  page.on('pageerror', e => { errors.push(e.message); console.log('  pageerror:', e.message.slice(0, 300), (e.stack || '').split('\n').slice(0, 3).join(' / ')); });
  const cdp = await page.context().newCDPSession(page);
  const vis = sel => page.locator(sel).filter({visible: true}).first();
  // a finger on the drawn target's middle once it stands in view, never on what covers it (the toolbox's tap); what
  // the tap leads to is waited for where it is used
  const tap = sel => press(page, vis(sel), 'a tap on ' + sel);
  // every animation of the page that ends (a sheet sliding up, the gear's stage) has ended
  const calm = () => until(() => page.evaluate(() => document.getAnimations().every(a => a.playState !== 'running' ||
    !Number.isFinite(a.effect && a.effect.getComputedTiming().endTime))), 'every slide of the page to end', {ms: 10000});
  // the sheet on top (the kit's .dk-sheet.dk-in) saying `re`, come to rest: its text (soft: the check after it reads it)
  const sheetUp = async (re, ms = 20000) => {
    let text = '';
    await seen(async () => { text = await page.evaluate(() => ([...document.querySelectorAll('.dk-sheet.dk-in')].pop() || {}).textContent || '');
      return re.test(text); }, ms, 150);
    await calm();
    return text;
  };
  const sheetGone = what => until(() => page.evaluate(() => !document.querySelector('.dk-sheet.dk-in')), what + ': the sheet closed', {ms: 10000});
  const recsheetUp = async () => { await until(() => page.evaluate(() => !!document.querySelector('.ah-recsheet.dk-in')), 'the recordings sheet up', {ms: 20000}); await calm(); };
  const gearUp = async () => { await until(() => page.evaluate(() => { const p = document.querySelector('.pg-panel'); return !!p && !p.hidden; }), 'the gear\'s panel up', {ms: 10000}); await calm(); };
  const smallTargets = () => page.evaluate(() => {
    const out = [];
    for (const e of document.querySelectorAll('.dk-sheet button, .dk-sheet .ah-row, .app-else button, .dk-cover button, .ah-gear button, .ah-settings button, .ah-settings .ah-switchrow, .dk-pickbar button')) {
      const r = e.getBoundingClientRect();
      if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight) continue;
      if (r.height < 47.5 || r.width < 47.5) out.push((e.className || e.tagName) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
    }
    return out;
  });
  const hscroll = () => page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
  async function shot(name, form) {
    form = form || dev.form;
    if (GALLERY) { const f = `${name}--${form}.png`; await page.screenshot({path: GALLERY + '/' + f}); shots.push({f, name, form}); }
    const s = await smallTargets();
    check(!s.length, name + ' (' + form + '): every target of 4A at least 48 px' + (s.length ? ': ' + s.join(', ') : ''));
    check(!(await hscroll()), name + ' (' + form + '): no sideways scroll');
  }
  async function draw(x0, y0, x1, y1, steps = 14) {
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x: x0, y: y0}]});
    for (let i = 1; i <= steps; i++) { await cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x: x0 + (x1 - x0) * i / steps, y: y0 + (y1 - y0) * i / steps - (i === steps ? 1 : 0)}]}); await sleep(25); }   // the finger's own pace
    // the finger comes to rest, then lifts: lifted while it still moves it starts the browser's own fling, and for half a
    // second the next tap only stops that fling and is no click (measured in tests/phone_clouds.mjs, swipe())
    await sleep(120);
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: [{x: x1, y: y1}]});
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    // the sweep's ticks, standing (the sheet's rows are ticked as the finger passes them)
    await still(() => page.evaluate(() => [...document.querySelectorAll('.ah-recsheet .ah-row input')].map(i => i.checked)), 'the ticks after the stroke', {quiet: 200});
  }
  // the page's own state first: the ⚙'s *On this device* group is drawn once the device has answered what it holds of
  // this thing (lib/appholds.js loadUnit, an ask that may wait on the computer); a gear opened before that has no
  // such row on its index and is not moved to it when the row comes (review integration: the red of "the five
  // forms" and once of "Remove from this device", both on a busy computer)
  async function groupDrawn() {
    const n = await seen(() => page.evaluate(() => (document.getElementById('ah-gear') || {}).childElementCount || 0), 30000, 300);
    check(n > 0, 'the ⚙\'s On this device group is drawn (the device answered what it holds of the book)');
  }
  async function openGroup() {
    await groupDrawn();
    await tap('[data-parseh-gear]');            // the app bar's ⚙ (the review's lane C), which presses the gear
    await gearUp();
    const idx = page.locator('[data-pg-index=ondevice]').filter({visible: true});
    if (await idx.count()) {
      await idx.first().tap();
      // the sheet slid to the theme On this device
      await until(() => page.evaluate(() => document.querySelector('.pg-panel').getAttribute('data-pg-stage') === 'ondevice'), 'the gear at On this device', {ms: 10000});
      await calm();
    }
  }
  // Remove's answer: the page asks /m/holds/api/remove once and goes on (a reload, another page) only when it is
  // answered, after a sync with the partner; `act` is the tap that asks
  async function removeAnswered(act, ms = 180000) {
    const t = Date.now();
    const r = page.waitForResponse(x => new URL(x.url()).pathname === '/m/holds/api/remove' && x.request().method() === 'POST', {timeout: ms});
    r.catch(() => {});
    await act();
    const took = () => ((Date.now() - t) / 1000).toFixed(1);
    try { const x = await r; return {status: x.status(), took: took()}; }
    catch (_) { return {status: 'no answer in ' + ms / 1000 + ' s', took: took()}; }
  }
  // a page about to reload is marked; the mark gone and the page loaded = the reload came
  const markPage = () => page.evaluate(() => { window.__ahBefore = 1; });
  const reloaded = (ms = 30000) => seen(() => page.evaluate(() => !window.__ahBefore && document.readyState === 'complete'), ms);

  console.log('\n== the reader: ⚙ -> On this device -> the recordings sheet');
  await dev.open('/books/english/mini-far/reader/');
  await openGroup();
  const line = await page.evaluate(() => document.getElementById('ah-gear')?.textContent || '');
  check(/Recordings · 0 of 6 here/.test(line) && line.includes('more on ' + (pname || '')), 'the gear\'s group says "Recordings · 0 of 6 here" and what is on the partner: ' + line.slice(0, 120));
  await shot('gear-on-this-device');
  await tap('#ah-gear button:has-text("Choose")');
  await recsheetUp();
  const sheet = await page.evaluate(() => {
    const s = document.querySelector('.ah-recsheet'), l = s && s.querySelector('.ah-list'), r = s && s.querySelector('.ah-row');
    return s && {rows: s.querySelectorAll('.ah-row[data-sweep]').length, list: Math.round(l.getBoundingClientRect().width),
      row: Math.round(r.getBoundingClientRect().width), rowH: Math.round(r.getBoundingClientRect().height),
      gearOpen: !!(window.ParsehGear && ParsehGear.mounted() && ParsehGear.mounted().isOpen()),
      foot: s.querySelector('.dk-sheet-foot .dk-primary').textContent};
  });
  check(sheet && sheet.rows === 6, 'the sheet lists the six recordings');
  check(sheet && Math.abs(sheet.row - sheet.list * 0.8) <= 2 && sheet.rowH >= 56, 'rows are four fifths of the list (' + (sheet && sheet.row + ' of ' + sheet.list) + '), each at least 56 px');
  check(sheet && !sheet.gearOpen, 'opening the sheet closed the ⚙ (no two sheets at once)');
  same(sheet && sheet.foot, 'Nothing to change', 'the foot says what it will do: nothing yet');
  await shot('recordings-sheet');
  // the finger drawn down rows 2..5
  const boxes = await page.evaluate(() => [...document.querySelectorAll('.ah-recsheet .ah-row[data-sweep]')].map(r => { const b = r.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; }));
  const before = await page.evaluate(() => [...document.querySelectorAll('.ah-recsheet .ah-row input')].map(i => i.checked));
  await draw(boxes[1].x + 30, boxes[1].y + boxes[1].h / 2, boxes[4].x + 30, boxes[4].y + boxes[4].h / 2);
  const after = await page.evaluate(() => [...document.querySelectorAll('.ah-recsheet .ah-row input')].map(i => i.checked));
  same(after.map((v, i) => v !== before[i]), [false, true, true, true, true, false], 'a finger drawn down rows 2-5 ticked exactly those four');
  // a stroke in the strip ticks nothing
  const stripX = boxes[0].x + boxes[0].w + (sheet.list - sheet.row) / 2;
  await draw(stripX, boxes[0].y + 10, stripX, boxes[5].y + 10);
  const after2 = await page.evaluate(() => [...document.querySelectorAll('.ah-recsheet .ah-row input')].map(i => i.checked));
  same(after2, after, 'the same stroke in the strip ticked nothing');
  const foot = await page.evaluate(() => document.querySelector('.ah-recsheet .dk-sheet-foot .dk-primary').textContent);
  check(/^Fetch 4 · /.test(foot), 'the foot says "Fetch 4 · …": ' + foot);
  await shot('recordings-ticked');
  await tap('.ah-recsheet .dk-sheet-foot .dk-primary');
  const fetched = await seen(() => ['far2', 'far3', 'far4', 'far5'].every(n => held('books/english/mini-far/audio/' + n + '.mp3')), 40000);
  check(fetched, 'the four ticked recordings were fetched, one after another, onto the device');
  same([held('books/english/mini-far/audio/part1.mp3'), held('books/english/mini-far/audio/far6.mp3')], [false, false], 'the others stayed on the partner');
  same(hashOf(D, BOOK), hashOf(Pt, BOOK), 'the hash did not move: fetching is never a change');
  // the sheet asks again what is on the device while it fetches (lib/appholds.js poll, 1.5 s) and draws its rows anew:
  // waited for the four drawn as held: "here", or "done" while the fetch that brought it is still on the list
  // (lib/syncheavy.py; the finger had ticked them: the ticks alone would be true before any answer)
  await seen(() => page.evaluate(() => [...document.querySelectorAll('.ah-recsheet .ah-row[data-sweep]')].filter(r =>
    r.querySelector('input').dataset.was === '1' && /^(here|done)$/.test(r.getAttribute('data-state'))).length === 4), 20000, 200);
  const rows = await page.evaluate(() => [...document.querySelectorAll('.ah-recsheet .ah-row input')].map(i => i.checked));
  same(rows, [false, true, true, true, true, false], 'the sheet, read again, shows what is ON the device (checked by syncheavy)');
  await dev.back();
  await seen(() => page.evaluate(() => !document.querySelector('.ah-recsheet')), 10000, 100);
  same(await page.evaluate(() => !!document.querySelector('.ah-recsheet')), false, 'back closed the recordings sheet first');

  console.log('\n== the narration meets a recording not here (decision 5)');
  await dev.open('/books/english/mini-far/reader/');
  // the page knows what the device holds of the book (lib/appholds.js's unit) and its narration's ▶ is drawn
  await until(() => page.evaluate(() => !!(window.AppHolds && AppHolds.unit()) && !!document.querySelector('.nc-play')), 'what the device holds of the book, and its ▶', {ms: 30000});
  await tap('.nc-play');
  const bar = await seen(() => page.evaluate(() => document.querySelector('.dk-pickbar')?.textContent || ''), 10000);
  if (!ok(/is on .* · /.test(bar || '') && /Fetch and go on/.test(bar || ''), 'it stopped; the bar says the next recording is on the partner, with Fetch and go on: ' + (bar || '').slice(0, 100)))
    console.log(await page.evaluate(() => JSON.stringify({a: [...document.querySelectorAll('audio')].map(a => [a.currentSrc, a.src, a.paused, a.error && a.error.code]),
      u: window.AppHolds && AppHolds.unit() && AppHolds.unit().files.map(f => [f.inner, f.here])})));
  await shot('narration-bar');
  await tap('.dk-pickbar button:has-text("Fetch and go on")');
  const playing = await seen(() => page.evaluate(() => [...document.querySelectorAll('audio')].some(a => !a.paused && a.currentTime > 0.05)), 30000);
  check(held('books/english/mini-far/audio/part1.mp3') && playing, 'Fetch and go on fetched the recording and the narration went on');

  console.log('\n== the player: a film on the partner, watched streamed (decision 7)');
  const ranges = [];
  page.on('response', r => { if (r.url().includes('/m/holds/stream/')) ranges.push(r.status()); });
  await dev.open('/youtube/v/far-market-c0ffee/');
  // the cover drawn once the device has said where the film is
  await seen(() => page.evaluate(() => { const c = document.querySelector('.dk-cover'); return !!c && !c.hidden && /Watch from/.test(c.textContent); }), 30000, 200);
  const cov = await page.evaluate(() => { const c = document.querySelector('.dk-cover'); return c && !c.hidden ? c.textContent : ''; });
  check(/The film is on .* · 40 MB/.test(cov) && /Watch from/.test(cov), 'the cover says the film is on the partner, with its size: ' + cov.slice(0, 90));
  await shot('player-cover');
  await tap('.dk-cover button:has-text("Watch from")');
  const t1 = await seen(() => page.evaluate(() => { const f = document.getElementById('film'); return f && f.currentTime > 1 ? f.currentTime : 0; }), 30000);
  check(t1 > 1, 'it plays from the partner (' + t1 + ' s)');
  check(ranges.length && ranges.every(s => s === 206 || s === 200) && ranges.includes(206), 'by range through the device\'s own server: ' + ranges.join(','));
  const chip = await page.evaluate(() => document.querySelector('.ah-chip')?.textContent || '');
  check(/from .* · nothing kept here/.test(chip), 'the chip: ' + chip);
  await shot('player-streamed');
  const big = sh(`find ${D} -type f -size +1M -newer ${D}/seeded.json | grep -v -E '\\.sqlite|/reader/' || true`).trim();
  same([held('youtube/videos/english/far-market-c0ffee/media.wav'), big], [false, ''], 'NOTHING of the film was written on the device');
  // the partner gone mid-film: seek past what came, so a range must be asked
  dev.partnerAway();
  await page.evaluate(() => { const f = document.getElementById('film'); f.currentTime = 1000; f.play().catch(() => {}); });
  const lostSaid = await seen(() => page.evaluate(() => { const c = document.querySelector('.dk-cover'); return c && !c.hidden && /cannot be reached/.test(c.textContent) ? c.textContent : ''; }), 60000, 500);
  check(/cannot be reached.*Stopped at/.test(lostSaid), 'the partner SIGSTOPped mid-film: the cover says it cannot be reached and where it stopped: ' + lostSaid.slice(0, 100));
  await shot('player-lost');
  dev.partnerBack();
  const back = await seen(() => page.evaluate(() => { const c = document.querySelector('.dk-cover'); return c && !c.hidden && / is back$/.test(c.querySelector('.dk-cover-title').textContent) ? c.textContent : ''; }), 40000, 500);
  if (!/is back/.test(back)) console.log('reach now:', JSON.stringify(await page.evaluate(() => fetch('/m/holds/api/reach?owner=' + encodeURIComponent('video:english/far-market-c0ffee')).then(r => r.text()))));
  check(/is back.*Go on from/.test(back), 'SIGCONT: the cover says it is back, with Go on from, and nothing plays by itself: ' + back.slice(0, 80));
  same(await page.evaluate(() => document.getElementById('film').paused), true, 'it did not play by itself (decision 2)');
  await shot('player-back');
  await tap('.dk-cover button:has-text("Go on from")');
  const t2 = await seen(() => page.evaluate(() => { const f = document.getElementById('film'); return f && !f.paused && f.currentTime > 999 ? f.currentTime : 0; }), 30000);
  check(t2 > 999, 'Go on from played on from where it stopped (' + t2 + ')');

  // A real fetch survives leaving the page. The headless shell reads its byte count while
  // Chromium has no Parseh document, and a newly opened page learns when the worker went idle.
  const work = async () => (await fetch(dev.base + '/__work', {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
  const marker = dev.tree + '/hold-fetch';
  const localFilm = 'youtube/videos/english/far-market-c0ffee/media.wav';
  const filmBytes = (await Deno.stat(Pt + '/root/' + localFilm)).size;
  await dev.open('/youtube/v/far-market-c0ffee/');
  await Deno.writeTextFile(marker, 'pause at 1 MiB');
  const callsBefore = dev.calls.length;
  try {
    await page.getByRole('button', {name: /Fetch the film/}).tap();
    const live = await seen(async () => (await work()).work.find(w => w.what === 'fetch' && w.bytes_done === 1048576));
    check(live && live.title === 'Far market' && live.bytes_total === filmBytes,
           'headless door reports the real film and first committed chunk: ' + JSON.stringify(live));
    const busy = await seen(() => dev.calls.slice(callsBefore).find(c => c.method === 'busy' && c.args.includes('Far market')));
    check(busy, 'visible player delivered fetch progress to the bridge: ' + busy?.args);
    await page.goto('about:blank');
    const offscreen = await work();
    check(offscreen.busy && offscreen.work.some(w => w.what === 'fetch' && w.bytes_done === 1048576),
           'the headless worker still sees the held transfer without a page');
  } finally { await Deno.remove(marker); }
  const completed = await seen(async () => held(localFilm) && !(await work()).busy, 60000);
  check(completed && (await Deno.stat(D + '/root/' + localFilm)).size === filmBytes,
         'the complete film is local and the headless worker sees idle');
  const beforeReopen = dev.calls.length;
  await dev.open('/');
  check(await seen(() => dev.calls.slice(beforeReopen).some(c => c.method === 'idle')),
         'a reopened page delivers current idle to the shell');

  console.log('\n== Remove from this device, and the computer never hears of it');
  await dev.open('/books/english/mini-far/reader/');
  await openGroup();
  await tap('#ah-gear button:has-text("Where it is")');
  const dlg = await sheetUp(/where it is/);
  check(/“A Book Far Away” · where it is/.test(dlg) && /and on .* \(as of its sync/.test(dlg) && /nothing deleted anywhere/.test(dlg),
         'a0.8.1: Where it is says it is here and on the partner, as of its sync, and that Leave deletes nothing: ' + dlg.slice(0, 140));
  await shot('remove-dialog');
  const partnerBefore = sql(Pt + '/config/sync/log.sqlite', `SELECT hash, vv, deleted FROM units WHERE unit='${BOOK}'`);
  // the remove syncs with the partner first (syncexchange.remove_here): its answer, which comes after the folder is
  // gone, is what is waited for, then the shelf the page goes to -- never a time (15-20 s were seen; the old 20 + 1.5 s lost the race)
  const rmBook = await removeAnswered(() => tap('.dk-sheet button:has-text("Leave on")'));
  check(rmBook.status === 200, 'the remove was answered (' + rmBook.status + ', ' + rmBook.took + ' s)');
  check(await seen(() => page.evaluate(() => location.pathname === '/m/books/' && document.readyState === 'complete'), 30000),
         'the page went to the books\' shelf after the answer');
  if (!ok(!held('books/english/mini-far'), 'the device\'s copy went'))
    console.log('left in the folder:', sh(`find ${D}/root/books/english/mini-far | head -40`));
  const cardTxt = await seen(() => page.evaluate(() => document.querySelector('.app-else[data-owner="book:english/mini-far"]')?.textContent || ''), 10000);
  check(/On .* · \d+ (KB|MB), 6 recordings \d+ (KB|MB)/.test(cardTxt), 'the shelf shows it as a dashed "on <partner>" card with both sizes (decision 1): ' + cardTxt.replace(/\s+/g, ' ').slice(0, 120));
  await shot('shelf-elsewhere');
  await syncNow();
  await syncNow();
  const partnerAfter = sql(Pt + '/config/sync/log.sqlite', `SELECT hash, vv, deleted FROM units WHERE unit='${BOOK}'`);
  same(partnerAfter, partnerBefore, 'after two syncs the partner\'s row is unchanged: no tombstone, no put');
  same(sql(Pt + '/config/sync/log.sqlite', `SELECT count(*) FROM changes WHERE unit LIKE '%mini-far%' AND op!='adopt' AND install!=(SELECT install FROM changes WHERE unit='${BOOK}' ORDER BY seq LIMIT 1)`)[0][0], 0,
     'the partner\'s log has no change of the book from anyone else');
  check(Deno.statSync(Pt + '/root/books/english/mini-far/audio/far6.mp3').isFile, 'the partner still has the book, recordings and all');
  const pov = (await dev.partnerPost('/settings/api/devices/overview')).body;
  same([('questions' in pov), (pov.settled || []).length], [false, 0], 'nothing is asked or settled on the partner');

  console.log('\n== Fetch from the card');
  await tap('.app-else[data-owner="book:english/mini-far"] .ah-fetch');
  // the room free is the sheet's last line: it is written once the device has answered how much there is, after the rest
  const fsheet = await sheetUp(/free on this device/);
  check(/Take with everything/.test(fsheet) && /Take · /.test(fsheet) && /free on this device/.test(fsheet), 'Fetch\'s sheet: what comes, what stays, the room free: ' + fsheet.slice(0, 120));
  await shot('fetch-sheet');
  // the card goes when the page has seen the fetch's task done (it asks every 0.7 s) and drawn the shelf again
  // (lib/appholds.js track -> location.reload); book.json lands midway through the fetch, so that reload and the
  // shelf's own ask for what is elsewhere are waited for, not 2.5 s after book.json (too few once, on a busy computer)
  await markPage();
  let navAt = 0;
  const elseAt = [];
  const onNav = f => { if (f === page.mainFrame()) navAt = Date.now(); };
  const onElse = x => { if (new URL(x.url()).pathname === '/m/holds/api/elsewhere') x.finished().then(() => elseAt.push(Date.now()), () => {}); };
  page.on('framenavigated', onNav);
  page.on('response', onElse);
  await tap('.dk-sheet .dk-sheet-foot .dk-primary');
  const back2 = await seen(() => held('books/english/mini-far/book.json'), 90000);
  if (!back2) console.log('fetch state:', await page.evaluate(() => fetch('/m/holds/api/fetching').then(r => r.text())),
                          await page.evaluate(() => document.querySelector('.app-else')?.textContent || 'no card'));
  check(back2 && !held('books/english/mini-far/audio/far2.mp3'), 'Fetch brought it back, light as the first time');
  const t3 = Date.now();
  const drawn = await reloaded(60000) && await seen(() => navAt && elseAt.some(t => t > navAt), 20000);
  page.off('framenavigated', onNav);
  page.off('response', onElse);
  const cardNow = () => seen(() => page.evaluate(() => ({plain: !!document.querySelector('.tb-shelf .m-book[data-book="english/mini-far"], .m-shelf .m-book[data-book="english/mini-far"]'),
    dashed: !!document.querySelector('.app-else[data-owner="book:english/mini-far"]')})).then(c => c.plain && !c.dashed ? c : null), 10000);
  const became = drawn && await cardNow();
  if (!ok(became, 'its card became an ordinary card (the shelf drawn again ' + ((Date.now() - t3) / 1000).toFixed(1) + ' s after its book.json came' +
                      (drawn ? '' : '; the page never reloaded') + ')'))
    console.log('the card now:', JSON.stringify(await page.evaluate(() => [...document.querySelectorAll('[data-book="english/mini-far"], .app-else')].map(e => e.className + ' ' + (e.getAttribute('data-owner') || '')))),
                'elsewhere now:', JSON.stringify(await page.evaluate(() => fetch('/m/holds/api/elsewhere').then(r => r.text()))).slice(0, 600));
  sh(`cp -r ${Pt}/root/books/english/mini-far/reader ${D}/root/books/english/mini-far/`);   // lane G's lent build, again

  console.log('\n== Settings -> What this device holds');
  await dev.open('/m/settings/holds/');
  // drawn when the page has heard what is held: waited for, not a fixed 2.5 s (too few once, after other suites)
  // a0.8.3 item 5: one list under the take bar, its Kind filter standing for the rows by kind
  await until(() => page.evaluate(() => !!document.querySelector('.ah-holdlist .tb-item') && !!document.querySelector('[data-light]')), 'the list of what is held, drawn', {ms: 20000});
  const st = await page.evaluate(() => ({kinds: [...document.querySelectorAll('select[data-tb-f="kind"] option')].map(b => b.textContent),
    sw: [...document.querySelectorAll('[data-light]')].map(i => [i.getAttribute('data-light'), i.checked]),
    bins: !!document.querySelector('.ah-binhead') && document.querySelector('.ah-binhead').compareDocumentPosition(document.querySelector('[data-bin]')) === 4}));
  check(st.kinds.length >= 4 && /^Every kind · \d+$/.test(st.kinds[0]) && st.kinds.some(k => /^Books · \d+$/.test(k)), 'by kind: ' + st.kinds.join(' | '));
  same(st.sw, [['book', true], ['video', true], ['doc', true]], 'the three switches, on by default on a device (decision 2)');
  check(st.bins, 'the bins come under "Recently deleted, for 30 days"');
  await page.locator('select[data-tb-f="kind"]').selectOption('book');
  const shown = () => page.evaluate(() => [...document.querySelectorAll('.ah-holdlist .ah-thing:not(.tb-out):not(.tb-folded) .as-dim')].map(x => x.textContent));
  // the take bar's filter applied: the rows shown, standing
  await still(shown, 'the rows of the kind chosen', {quiet: 200});
  const order = await page.evaluate(() => [...document.querySelectorAll('.ah-holdlist .ah-thing:not(.tb-out):not(.tb-folded) .as-dim')].map(x => x.textContent));
  check(order.length >= 2 && order.every(x => /^Book · /.test(x)), 'the books shown, each with its size and state: ' + order.join(' | '));
  // T4 (the owner, 2026-12-11): one name for the kind, "Exercise decks", in the rows and the bin as in the Kind filter
  await page.locator('select[data-tb-f="kind"]').selectOption('deck');
  await still(shown, 'the rows of the kind chosen', {quiet: 200});
  const deckRows = await page.evaluate(() => [...document.querySelectorAll('.ah-holdlist .ah-thing:not(.tb-out):not(.tb-folded) .as-dim')].map(x => x.textContent));
  check(st.kinds.some(k => /^Exercise decks · [1-9]/.test(k)) && deckRows.length >= 1 && deckRows.every(x => /^Exercise deck · /.test(x)),
         'the decks\' rows say their kind "Exercise deck": ' + deckRows.slice(0, 3).join(' | ') + ' (kinds: ' + st.kinds.join(' | ') + ')');
  same(await page.evaluate(() => document.querySelector('[data-bin] h3').textContent), 'Recently deleted exercise decks', 'the decks\' bin says the kind\'s one name');
  await page.locator('select[data-tb-f="kind"]').selectOption('');
  await shot('settings-holds');

  console.log('\n== the hub\'s Studio door (review lane F1, section I)');
  await dev.open('/');
  await seen(() => page.evaluate(() => !!document.querySelector('.m-door[href="/studio/"] .m-dwhat')), 15000, 100);
  check(/Documents you read and write/.test(await page.evaluate(() => [...document.querySelectorAll('.m-door[href="/studio/"] .m-dwhat')].map(e => e.textContent).join('|'))),
         'the hub\'s Studio door says "Documents you read and write"');

  console.log('\n== the floating + Add is not drawn on an add page');
  await dev.open('/m/videos/add/');
  // the page made: the bridge's page side in (lib/appbridge.js, which adds the shelf's script where the address
  // looks like a shelf), the flow's steps built, and that script, if it was added, run (window.__appShelf: its
  // start runs at once on a page already loaded, and draws its + Add there or decides it is no shelf)
  await until(() => page.evaluate(() => !!window.ParsehBridge && document.readyState === 'complete' && !!document.querySelector('#flow > [data-step].dk-current') &&
                                       (!document.querySelector('script[data-appshelf]') || !!window.__appShelf)), 'the add page made, its scripts run', {ms: 20000});
  same(await page.evaluate(() => [...document.querySelectorAll('.app-add-fab')].filter(e => e.getBoundingClientRect().height).length), 0,
     '/m/videos/add/: no floating "+ Add" over Next');

  console.log('\n== a channel\'s page shows only its own "on <partner>" videos');
  {
    const seeded = pyRun(`import json,sys,glob,re
v=[p for p in glob.glob(sys.argv[1]+'/root/youtube/videos/english/*/video.json') if '/far-' not in p][0]
n=json.load(open(v)).get('channel') or 'Unknown channel'
print(json.dumps(re.sub(r'[^a-z0-9]+','-',n.lower()).strip('-')[:60]))`, D);
    const OTHER = 'video:english/far-other-c0ffee';
    const rm = await page.evaluate(owners => fetch('/m/holds/api/remove', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({owners, sync: true})}).then(r => r.json()), [VID, OTHER]);
    check(rm.answers && rm.answers[VID].ok && rm.answers[OTHER].ok, 'both partner videos removed from this device: ' + JSON.stringify(rm).slice(0, 200));
    const cards = async url => { await dev.open(url); await seen(() => page.evaluate(() => document.querySelectorAll('.app-else').length), 8000);
      // every card the shelf draws of what is elsewhere, once they stand
      return await still(() => page.evaluate(() => [...document.querySelectorAll('.app-else')].map(c => c.getAttribute('data-owner')).sort()), 'the cards of what is elsewhere', {quiet: 400}); };
    same(await cards('/m/videos/'), [VID, OTHER].sort(), '/m/videos/: every video on the partner is shown');
    // review lane F1 (D2, decision 3): the shelf shows the videos themselves under their channel's heading
    const d2 = await page.evaluate(() => ({cards: document.querySelectorAll('.tb-shelf .m-book[data-video], .m-shelf .m-book[data-video]').length,
      chancards: document.querySelectorAll('.m-chancard').length, heads: [...document.querySelectorAll('.m-chead, .tb-sub')].filter(h => h.getClientRects().length).map(h => h.textContent.replace(/\s+/g, ' ').trim()),
      // a0.8.3 item 5: with a computer paired the take bar draws the channels' names (.tb-sub), links to their pages
      links: [...document.querySelectorAll('.m-chead a, a.tb-sub')].map(a => a.getAttribute('href')), text: document.body.innerText}));
    // (here the device's own videos name no channel, so they stand under no heading of their own: the headings are
    // tests/test_app_shelves_review.py's and the after shots')
    check(d2.cards >= 1 && d2.chancards === 0 && d2.links.every(h => /^\/m\/videos\/[^/]+\/$/.test(h)) && !/Unknown channel/.test(d2.text),
           'D2: /m/videos/ shows the videos under their channel\'s heading (a link to its page), no channel cards, no "Unknown channel": ' + JSON.stringify(d2.heads));
    await shot('videos-by-channel');
    same(await cards('/m/videos/' + seeded + '/'), [VID], 'the seeded channel\'s page: only its own channel\'s video, not "Another channel far away"\'s');
    const crumb = await page.evaluate(() => { const a = document.querySelector('.m-tagline a'); return a && {c: getComputedStyle(a).color, h: a.getBoundingClientRect().height}; });
    check(crumb && crumb.c !== 'rgb(0, 0, 238)' && crumb.h >= 47.5, 'section I: the channel page\'s "‹ all channels" in the page\'s colours, 48 px: ' + JSON.stringify(crumb));
    await shot('channel-elsewhere');
  }

  console.log('\n== Remove from this device on the decks, a deck\'s ⋯ and the studio\'s library (fix A)');
  {
    const DECK = 'english/everyday-english', DOC = dev.seeded.docs[1].id;
    // decks and documents live beside root/ in a launcher's tree (exercises/, library/<folder>/<id>/)
    const at = (tree, rel) => { try { Deno.statSync(tree + '/' + rel); return true; } catch (_) { return false; } };
    const onDevice = rel => at(D, rel), onPartner = rel => at(Pt, rel);
    const docAt = tree => sh(`find ${tree}/library -maxdepth 2 -type d -name '${DOC}' | head -1`).trim();
    const docRel = docAt(D).slice(D.length + 1);
    check(onPartner('exercises/' + DECK + '/deck.json') && docRel && onPartner(docRel),
           'the partner holds the seeded deck and document (the first sync sent them)');
    // A LIST WITH THE TAKE BAR goes back to where it was left, and again 0.3, 0.8, 1.5 and 2.5 s later, until a finger
    // touches the page (lib/takebar.js restorePlace).  A script that scrolls touches nothing, and the list went back
    // from under the tap: so a finger drags the list a little first, as a person's does
    async function openList(path) {
      await dev.open(path);
      await until(() => page.evaluate(() => !!document.querySelector('.tb-list')), path + ': the list drawn by the take bar', {ms: 20000});
      const {width: w, height: h} = page.viewportSize(), at = dy => [{x: Math.round(w / 2), y: Math.round(h * 0.6) - dy}];
      await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: at(0)});
      for (const dy of [12, 24, 36]) await cdp.send('Input.dispatchTouchEvent', {type: 'touchMove', touchPoints: at(dy)});
      await sleep(120);          // the finger rests before it lifts: lifted while moving, the list would run on
      await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    }
    async function hold(sel) {
      // once it stands still: the lines of where each card is come after the cards, and the finger came down on another's
      const r = await still(() => page.evaluate(s => { const e = document.querySelector(s); e.scrollIntoView({block: 'center'}); const b = e.getBoundingClientRect();
        return {x: b.x + b.width / 2, y: b.y + 20}; }, sel), 'the card to hold', {quiet: 600});
      await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [r]});
      // the finger held until the kit's long press has fired (lib/devkit.js: 500 ms still, then the select mode with
      // this card ticked, and its bar), and lifted then: the check after each hold says what the bar holds
      await seen(() => page.evaluate(() => [...document.querySelectorAll('.dk-actionbar')].some(b => !b.hidden && /(^|\D)1 selected/.test(b.textContent))), 10000, 50);
      await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
      await calm();
    }
    // the decks' shelf: a hold on a card, then Remove from this device (a card's ⋯ menu is not drawn in the app)
    await openList('/exercises/');
    await until(() => page.evaluate(d => !!document.querySelector(`article[data-path="${d}"][data-ah-item]`), DECK), 'the deck\'s card, its state read', {ms: 10000});
    await hold(`article[data-path="${DECK}"] .badges`);
    const dbar = await page.evaluate(() => [...document.querySelectorAll('.dk-actionbar')].filter(b => !b.hidden).map(b => b.textContent).join('|'));
    check(/1 selected/.test(dbar) && /Where it is/.test(dbar) && !/Remove from this device/.test(dbar), 'the decks\' shelf: a hold selects, with Where it is… (a0.8.1): ' + dbar);
    await tap('.dk-actionbar:not([hidden]) button:has-text("Where it is")');
    const said = () => page.evaluate(() => [...document.querySelectorAll('[aria-live]')].map(s => s.textContent).filter(Boolean).join(' | '));
    const dd = await sheetUp(/where it is/, 90000);       // can-remove looks at every row of the deck first: it may take a moment
    check(/“Everyday English” · where it is/.test(dd) && /and on /.test(dd), 'the decks\' shelf: 4A\'s dialog, named: ' + dd.slice(0, 120) + (dd ? '' : ' / said: ' + await said()));
    await shot('decks-remove');
    // the select bar reloads the shelf once the remove is answered (after a sync with the partner): both waited for
    await markPage();
    const rmDeck = await removeAnswered(() => tap('.dk-sheet button:has-text("Leave on")'));
    check(rmDeck.status === 200 && await reloaded(), 'the deck\'s remove was answered (' + rmDeck.status + ', ' + rmDeck.took + ' s) and the shelf drawn again');
    check(!onDevice('exercises/' + DECK + '/deck.json'), 'the deck left the device');
    check(onPartner('exercises/' + DECK + '/deck.json'), 'and stays on the partner');
    await dev.open('/exercises/');
    const dcard = await seen(() => page.evaluate(() => document.querySelector('.app-else[data-owner="deck:english/everyday-english"]')?.textContent || ''), 10000);
    check(/On /.test(dcard || ''), 'the decks\' shelf shows it "On <partner>": ' + (dcard || '').replace(/\s+/g, ' ').slice(0, 80));
    // a deck's own ⋯
    await dev.open('/exercises/deck/persian/persian-words/');
    await until(() => page.evaluate(() => !!document.querySelector('#ad-deckmore')), 'the deck\'s ⋯', {ms: 20000});
    await tap('#ad-deckmore');
    await tap('#ad-rmdeck');
    const pd = await sheetUp(/where it is/);
    check(/“Persian words” · where it is/.test(pd), 'a deck\'s ⋯ has Where it is…, the same sheet: ' + pd.slice(0, 100));
    await tap('.dk-sheet button:has-text("Keep it")');
    await sheetGone('Keep it');
    check(onDevice('exercises/persian/persian-words/deck.json'), 'Keep it keeps it');
    // the studio's library: a hold, then Remove from this device
    await openList('/studio/');
    await until(() => page.evaluate(d => !!document.querySelector(`#cards a.card[data-id="${d}"][data-ah-item]`), DOC), 'the document\'s card, its state read', {ms: 10000});
    await hold(`#cards a.card[data-id="${DOC}"]`);
    const bar = await page.evaluate(() => [...document.querySelectorAll('.dk-actionbar')].filter(b => !b.hidden).map(b => b.textContent).join('|'));
    check(/1 selected/.test(bar) && /Where it is/.test(bar) && new URL(page.url()).pathname === '/studio/',
           'the studio\'s library: a hold selects, with Where it is…: ' + bar);
    await shot('studio-select');
    await tap('.dk-actionbar:not([hidden]) button:has-text("Where it is")');
    await sheetUp(/where it is/, 90000);
    // the library reloads once the remove is answered (8-15 s, a sync with the partner first): both waited for, so
    // that what follows is asked of the page drawn again, not of one going away
    await markPage();
    const rmDoc = await removeAnswered(() => tap('.dk-sheet button:has-text("Leave on")'));
    check(rmDoc.status === 200 && await reloaded(), 'the document\'s remove was answered (' + rmDoc.status + ', ' + rmDoc.took + ' s) and the library drawn again');
    check(!onDevice(docRel), 'the document left the device');
    check(onPartner(docRel), 'and stays on the partner');
    // the only copy: a document made here a moment ago is refused, never deleted.  The device sends a change by itself
    // 5 s after it (lib/syncexchange.py, CHANGE_DEBOUNCE), so the partner is away until the document is in the bin: with
    // it there, a run slow enough found the document already on it, and rightly removable
    dev.partnerAway();
    const made = await page.evaluate(() => fetch('/studio/api/docs', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({markdown: '---\nlang: en\ntitle: Only here\n---\n# Only here\n\nA line.\n'})}).then(r => r.json()));
    const newId = (made.meta || made.doc || made).id;
    await openList('/studio/');
    await until(() => page.evaluate(d => !!document.querySelector(`#cards a.card[data-id="${d}"][data-ah-item]`), newId), 'the new document\'s card, its state read', {ms: 10000});
    await hold(`#cards a.card[data-id="${newId}"]`);
    // review lane F1 (decision 2): Remove from this device is live only for a thing a computer holds; a document
    // no computer has yet greys it, and Delete… (to the bin) is the door that applies
    const only = await page.evaluate(() => { const r = document.querySelector('#ah-sel-where'), d = document.querySelector('#ah-sel-delete');
      return {remove: r && r.disabled, del: d && !d.disabled, first: [...document.querySelectorAll('.dk-actionbar')].find(b => !b.hidden).firstElementChild.getAttribute('data-dk')}; });
    same(only, {remove: true, del: true, first: 'seldone'}, 'a document no computer has yet: Where it is greyed, Delete… live, Done first');
    await shot('studio-only-copy');
    // the only-copy dialog is still what a thing's own page says (a deck's ⋯ above, Settings' Remove…)
    const said1 = await page.evaluate(id => fetch('/m/holds/api/can-remove', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({owners: [document.querySelector(`#cards a.card[data-id="${id}"]`).getAttribute('data-ah-item')]})}).then(r => r.json()), newId);
    check(Object.values(said1.answers || {}).every(a => a.ok === false && /only-copy|unsent/.test(a.reason)), 'and can-remove refuses it: ' + JSON.stringify(said1).slice(0, 160));
    // Delete… : asked, to the bin, put back from Settings
    await tap('#ah-sel-delete');
    const ask = await sheetUp(/Delete “/, 90000);
    check(/Delete “Only here”\?/.test(ask) && /bin on this device/.test(ask) && /30 days/.test(ask), 'Delete… asks, naming the bin and the 30 days: ' + ask.slice(0, 140));
    await markPage();
    await tap('.dk-dialog.dk-in .dk-primary');
    const inBin = await seen(() => sh(`ls ${D}/library/.trash 2>/dev/null | grep -c -- '--${newId}--' || true`).trim() === '1', 15000);
    check(inBin && sh(`find ${D}/library -mindepth 2 -maxdepth 2 -type d -name '${newId}' -not -path '*/.trash/*'`).trim() === '',
           'the document went to library/.trash/, not erased');
    // the library draws itself again once the delete is answered: another page opened before that is overtaken by it
    if (!await reloaded()) failed('the library was not drawn again after Delete…');
    dev.partnerBack();
    await openList('/m/settings/holds/');
    await until(() => page.evaluate(() => !!document.querySelector('[data-putback-doc]')), 'the documents\' bin with its Put back', {ms: 15000});
    const binOrder = await page.evaluate(() => [...document.querySelectorAll('.ah-binhead ~ .as-card h3')].map(h => h.textContent));
    check(binOrder[0] === 'Recently deleted books' && binOrder[1] === 'Recently deleted documents', 'Settings: the books\' and the documents\' bins under the heading: ' + binOrder.join(' | '));
    await shot('settings-doc-bin');
    await tap('[data-putback-doc]');
    check(await seen(() => sh(`find ${D}/library -mindepth 2 -maxdepth 2 -type d -name '${newId}' -not -path '*/.trash/*'`).trim() !== '', 10000),
           'Put back: the document is in the library again');

    console.log('\n== the one select bar on the books\' shelf, Delete… to the bin, Put back (review lane F1, decision 2)');
    await openList('/m/books/');
    await until(() => page.evaluate(() => !!document.querySelector('.m-book[data-ah-del]')), 'the shelf\'s cards made ready for the select mode', {ms: 10000});
    const UNB = dev.seeded.unbuilt.replace(/^\/books\//, '');          // italian/mini-it, no reader
    const hasB = rel => { try { Deno.statSync(D + '/root/books/' + rel + '/book.json'); return true; } catch (_) { return false; } };
    // C5: the card of a book with no reader is a button and opens its sheet
    await tap(`.m-book[data-unbuilt][data-book="${UNB}"]`);
    const c5 = await seen(() => page.evaluate(() => { const s = document.querySelector('.app-unbuilt-sheet.dk-in'); return s && /built yet/.test(s.textContent) && s.querySelector('#app-unbuilt-remove') ? s.textContent : ''; }), 10000);
    check(c5 && /Where it is/.test(c5) && /This device does not build a reader/.test(c5),
           'C5: a book without its reader opens a sheet saying what this device cannot do, with Where it is…: ' + (c5 || '').slice(0, 200));
    const canBuild = await page.evaluate(() => !!document.querySelector('#app-build'));
    check(canBuild ? /Have .* build it/.test(c5) : /cannot build it either/.test(c5),
           'C5: Have <partner> build it when the partner can, else the reason it cannot: ' + c5.slice(0, 200));
    await shot('c5-sheet');
    if (canBuild) {
      await tap('#app-build');
      const send = await seen(() => page.evaluate(() => (document.querySelector('.dk-send-sheet.dk-in') || {}).textContent || ''), 10000);
      check(/builds its reader/.test(send), 'C5: the send sheet says the partner builds its reader: ' + send.slice(0, 160));
      await dev.back();
    } else { await dev.back(); }
    // back closed the sheet (nothing of the kit's up any more)
    await sheetGone('back');
    await calm();
    // the select bar: Done first, Remove, Delete…, nothing filled, all greyed at 0
    await hold(`.m-book[data-unbuilt][data-book="${UNB}"]`);
    const sbar = await page.evaluate(() => { const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden);
      return {order: [...b.children].filter(c => c.getClientRects().length).map(c => c.getAttribute('data-dk') || c.className),
              text: b.textContent, filled: b.querySelectorAll('.dk-primary').length, oneRow: b.getBoundingClientRect().height < 90,
              fits: b.scrollWidth <= b.clientWidth + 1 && [...b.children].filter(c => c.getClientRects().length).every((c, i, k) => !i ||
                (c.getBoundingClientRect().left >= k[i - 1].getBoundingClientRect().right - 0.5 && k[i - 1].scrollWidth <= k[i - 1].clientWidth + 1))}; });
    check(sbar.order[0] === 'seldone' && /Where it is/.test(sbar.text) && !/Remove from this device/.test(sbar.text) && /Delete…/.test(sbar.text) && sbar.filled === 0 && sbar.oneRow && sbar.fits,
           'the books\' select bar: Done first, Where it is…, Delete…, neither filled, one row: ' + JSON.stringify(sbar));
    await shot('books-select');
    same(await page.evaluate(() => [...document.querySelectorAll('.app-add-fab')].filter(e => e.getBoundingClientRect().height).length), 0,
       'section I: the floating "+ Add" is not drawn behind the select bar');
    const barSays = n => until(() => page.evaluate(n => [...document.querySelectorAll('.dk-actionbar')].some(b => !b.hidden && new RegExp('(^|\\D)' + n + ' selected').test(b.textContent)), n),
                               'the select bar says ' + n + ' selected', {ms: 10000});
    await tap(`.m-book[data-unbuilt][data-book="${UNB}"]`);    // untick: nothing selected
    await barSays(0);
    const zero = await page.evaluate(() => [...document.querySelectorAll('.dk-actionbar:not([hidden]) [data-dk=selact]')].map(b => b.disabled));
    check(zero.length === 2 && zero.every(Boolean), 'nothing selected: both greyed: ' + JSON.stringify(zero));
    await tap(`.m-book[data-unbuilt][data-book="${UNB}"]`);
    await barSays(1);
    await tap('#ah-sel-delete');
    const askB = await sheetUp(/bin on this device/, 90000);
    check(/bin on this device/.test(askB), 'Delete… asks: ' + askB.slice(0, 120));
    await markPage();
    await tap('.dk-dialog.dk-in .dk-primary');
    check(await seen(() => !hasB(UNB), 15000), 'the book left the shelf');
    check(sh(`ls ${D}/root/books/.trash`).includes('mini-it-'), 'and is in books/.trash/');
    await until(() => page.evaluate(() => !window.__ahBefore && location.pathname === '/m/books/' && document.readyState === 'complete'), 'the books\' shelf drawn again', {ms: 10000});
    await openList('/m/settings/holds/');
    await until(() => page.evaluate(() => !!document.querySelector('[data-putback-book]')), 'the books\' bin with its Put back', {ms: 15000});
    await tap('[data-putback-book]');
    check(await seen(() => hasB(UNB), 10000), 'Put back: the book is on the shelf again');
    await dev.open('/m/books/');
    check(await seen(() => page.evaluate(u => !!document.querySelector(`.m-book[data-book="${u}"]`), UNB), 8000), 'and its card is back');
  }

  console.log('\n== the five forms: the shelf card, the recordings sheet');
  for (const form of Object.keys(FORMS)) {
    await dev.turn(form);
    await dev.open('/m/books/');
    await until(() => page.evaluate(() => !!document.querySelector('.m-shelf, .tb-shelf')), 'the books\' shelf', {ms: 20000});
    // the book is held again: Remove it once more is not wanted here; the gear sheet in each form instead
    await dev.open('/books/english/mini-far/reader/');
    // the ⚙ is opened by its handle in each form (on a phone turned sideways the reader's header button sits outside
    // the viewport in the harness: the reader's layout, not 4A's -- noted for the integrator); then by touch again
    await groupDrawn();
    await page.evaluate(() => ParsehGear.mounted().open('ondevice'));
    await gearUp();
    await tap('#ah-gear button:has-text("Choose")');
    await recsheetUp();
    const m = await page.evaluate(() => { const s = document.querySelector('.ah-recsheet'); const l = s.querySelector('.ah-list'), r = s.querySelector('.ah-row');
      return {list: Math.round(l.getBoundingClientRect().width), row: Math.round(r.getBoundingClientRect().width), sheet: Math.round(s.getBoundingClientRect().width)}; });
    check(Math.abs(m.row - m.list * 0.8) <= 2, form + ': rows four fifths (' + m.row + ' of ' + m.list + ', sheet ' + m.sheet + ')');
    await shot('recordings-sheet', form);
    await dev.back();
    await until(() => page.evaluate(() => !document.querySelector('.ah-recsheet')), form + ': back closed the recordings sheet', {ms: 10000});
  }
  await dev.turn('phone');
  same(errors.filter(e => /appholds|devkit|AppHolds/.test(e)), [], 'no page error from 4A\'s scripts');
} catch (e) {
  failed('the suite stopped: ' + (e.stack || e));
  console.log(e);
} finally {
  await dev.close();
}
if (GALLERY) {
  const rows = shots.map(s => `<figure><img src="${s.f}" loading="lazy" alt="${s.name} ${s.form}"><figcaption>${s.name} · ${s.form}</figcaption></figure>`).join('\n');
  await Deno.writeTextFile(GALLERY + '/index.html', `<!doctype html><meta charset="utf-8"><title>4A as built</title>
<style>body{font:15px system-ui;margin:16px;background:#f3eff1}figure{display:inline-block;margin:8px;vertical-align:top}img{max-width:300px;max-height:600px;border:1px solid #ccc}figcaption{font-size:13px}</style>
<h1>What a device holds (a0.7.1, 4A) — as built</h1><p>tests/app_holds.mjs, the launcher's device paired with a real partner, by touch. ${counts().passed} checks passed, ${counts().failed} failed.</p>
${rows}`);
}
done();
