// SPDX-License-Identifier: GPL-3.0-or-later
/* SETS OF YOUR OWN ON A DEVICE, WITH A PAIRED COMPUTER (a0.8.4, the second brief; docs/words.md "Sets of your own",
   docs/sync.md "Sets of your own").

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode at a phone's width, and a COMPUTER beside it over
   TLS, paired through Settings -> Devices.  The practice pack is tests/words_list_harness.py's, put on both; the
   computer's words were studied BY A SCRIPT and come to the device with the first sync.

     1  on the device: "New set…" on the pair's page makes Colours; three words put in from their pages (the sheet
        from the foot); a word of one's own typed with its meaning in + Add a word, its chooser on Colours; the card
        counts them;
     2  a sync: the computer has the set, its words in the order put in, and its pair's page lists it; a fifth word
        put in ON THE COMPUTER comes to the device with the next sync;
     3  the set STUDIED ON THE DEVICE to its end, its new words in the order put in; after a sync the computer counts
        the set's words as studied;
     4  the set DELETED ON THIS DEVICE ONLY: gone here, the computer keeps it after a sync, and every schedule stays.

     deno run --allow-all tests/app_words_sets.mjs */
import { startDevice } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
let n = 0;
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
function eq(got, want, words) {
  check(JSON.stringify(got) === JSON.stringify(want), words + (JSON.stringify(got) === JSON.stringify(want) ? '' :
    '\n   got  ' + JSON.stringify(got) + '\n   want ' + JSON.stringify(want)));
}
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(300);
  }
}
// ANY EXERCISE ANSWERED as a person who does not know the word would: "Show answer" where the exercise has it; else a
// guess typed or the first choice taken, then Check; then Next (the study page's own buttons, as words_door.mjs drives)
async function answerAny(page, how) {
  const vis = sel => page.locator(sel).first().isVisible().catch(() => false);
  const press = sel => how === 'tap' ? page.locator(sel).first().tap() : page.locator(sel).first().click();
  if (await vis('#btn-show')) await press('#btn-show');
  else {
    if (await vis('#study-stage input[type=text], #study-stage textarea')) await page.locator('#study-stage input[type=text], #study-stage textarea').first().fill('xyz');
    else if (await vis('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]')) await press('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]');
    if (await vis('#btn-check')) await press('#btn-check');
  }
  try { await page.locator('#btn-next').waitFor({state: 'visible', timeout: 8000}); }
  catch (_) {
    throw Error('FAIL: an exercise this suite cannot answer: ' + JSON.stringify(await page.evaluate(() => ({
      r: window.ParsehWords.study.current(), buttons: [...document.querySelectorAll('#study-stage button, .dk-answerbar button')]
        .filter(b => b.getClientRects().length).map(b => b.id || b.className + ':' + b.textContent.trim().slice(0, 20))}))));
  }
  await press('#btn-next');
}
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return JSON.parse(new TextDecoder().decode(out.stdout).trim().split('\n').pop());
}
async function names(dir) {
  const out = [];
  try { for await (const e of Deno.readDir(dir)) if (e.name.endsWith('.json')) out.push(e.name); } catch (_) { /* none */ }
  return out.sort();
}

const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', keep: !!Deno.env.get('KEEP_RUN')});
const PT = dev.run + '/partner', DT = dev.tree;
const PACK = '/corpus/it-en.words.db', SCHED = '/words/it-en/schedule/';
const P = 'code=it&gloss=en';
let desk;
try {
  for (const root of [DT, PT]) await py(['tests/words_list_harness.py', 'pack', root + PACK]);
  await py(['tests/words_list_harness.py', 'studied', PT + '/words', PT + PACK, 'it', 'en', '60']);
  check((await dev.pair()).body.ok, 'paired the device with the computer');
  const PC = (await dev.partnerPost('/settings/api/devices/state')).body.this.name;
  const PB = 'https://127.0.0.1:' + dev.partnerPort;
  const devGet = async path => (await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
  async function syncNow() {
    const before = Date.now() / 1000;
    const r = await dev.devicePost('/settings/api/devices/sync-now', {});
    if (r.status !== 200) throw Error('sync-now: ' + JSON.stringify(r));
    return await until(async () => {
      const st = (await dev.devicePost('/settings/api/devices/overview')).body.status;
      const ps = Object.values((st && st.partners) || {});
      return ps.length && ps.every(p => p.state !== 'running' && (p.last_ok || 0) >= before) ? ps[0] : null;
    }, 120000, 'a sync to its end');
  }
  await syncNow();
  // the computer's GET doors, read from its own page in a browser (tests/app_device.py post only POSTs)
  desk = await (await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 800}})).newPage();
  desk.errors = [];
  desk.on('pageerror', e => desk.errors.push(e.message));
  await desk.goto(PB + '/words/it-en/');
  const pcGet = path => desk.evaluate(u => fetch(u).then(r => r.json()), path);
  const pcSets = () => pcGet('/words/api/sets?' + P);

  /* ---------------- 1: a set made and filled on the device ---------------- */
  console.log('1 a set made and filled on the device');
  const known = (await devGet(`/words/api/list?${P}&stage=known&order=alpha&limit=50`)).rows;
  check(known.length >= 4, 'words counted as known by the placement test, to put in: ' + known.length);
  const pick = [...known].sort((a, b) => b.rank - a.rank).slice(0, 4);       // the curriculum's order reversed
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  await dev.open('/words/it-en/');
  await page.waitForSelector('[data-wl-sets-card]');
  await page.locator('[data-wl-set-new]').tap();
  await page.waitForSelector('[data-wl-new-set-sheet]');
  await page.fill('[data-wl-set-new-name]', 'Colours');
  await page.locator('[data-wl-set-new-go]').tap();
  await page.waitForSelector('[data-wl-set]');
  const SID = await page.getAttribute('[data-wl-set]', 'data-wl-set');
  check(/^[0-9a-f]{8}$/.test(SID), 'Colours is made on the device: ' + SID);
  for (const w of pick.slice(0, 3)) {
    await dev.open('/words/it-en/word/' + w.file);
    await page.waitForSelector('[data-wl-set-open]');
    await page.locator('[data-wl-set-open]').tap();
    await page.waitForSelector('[data-wl-set-sheet]');
    if (w === pick[0]) {
      const g = await page.evaluate(() => { const r = document.querySelector('[data-wl-set-sheet] .wd-sheet').getBoundingClientRect(); return {b: Math.round(r.bottom), h: innerHeight}; });
      check(Math.abs(g.b - g.h) <= 2, 'the sheet comes from the foot: ' + JSON.stringify(g));
      // Android's back closes it, the page staying
      await dev.back();
      await page.waitForSelector('[data-wl-set-sheet]', {state: 'detached', timeout: 5000});
      check(/\/word\//.test(page.url()), 'Android\'s back closes the sheet, the word\'s page stays');
      await page.locator('[data-wl-set-open]').tap();
      await page.waitForSelector('[data-wl-set-sheet]');
    }
    await page.locator('[data-wl-set-add]').tap();
    await page.waitForSelector('[data-wl-in-set]');
    check(true, w.head + ' put in Colours from its page');
  }
  // + Add a word, its chooser "Put it in a set"
  await dev.open('/words/it-en/');
  await page.waitForSelector('[data-wd-add-here]');
  await page.locator('[data-wd-add-here]').tap();
  await page.waitForSelector('[data-add-set] select[data-wl-set-choose]');
  await page.selectOption('[data-add-set] select[data-wl-set-choose]', SID);
  eq(await page.textContent('[data-add-set-says]'), 'It comes when you study Colours.', 'Add a word: "It comes when you study Colours."');
  await page.fill('[data-add-q]', 'arancione');
  await page.locator('[data-add-look]').tap();
  await page.waitForSelector('.wd-cand [data-own]');
  await page.fill('.wd-cand [data-own]', 'orange');
  await page.locator('.wd-cand [data-add-go]').tap();
  await until(async () => (await devGet(`/words/api/sets?${P}&id=${SID}`)).set.words.some(w => w.key === 'arancione'), 8000, 'arancione in Colours');
  check(true, 'arancione (orange), a word of one\'s own, put in Colours from Add a word');
  await dev.open('/words/it-en/');
  await page.waitForSelector('[data-wl-set]');
  check(/4 words · 4 not studied yet/.test(await page.textContent('[data-wl-set]')), 'the card counts 4 words, 4 not studied yet');

  /* ---------------- 2: a sync, and a word put in on the computer ---------------- */
  console.log('2 the set on the computer');
  await syncNow();
  let pc = await pcSets();
  eq(pc.sets.map(s => [s.id, s.name, s.words]), [[SID, 'Colours', 4]], PC + ' has the set after a sync');
  eq((await pcGet(`/words/api/sets?${P}&id=${SID}`)).set.words.map(w => w.key),
    [...pick.slice(0, 3).map(w => w.key), 'arancione'], 'its words in the order put in');
  await desk.reload();
  await desk.waitForSelector('[data-wl-set]');
  eq(await desk.locator('[data-wl-set] .wl-set-name').textContent(), 'Colours', PC + '\'s pair\'s page lists it');
  check((await dev.partnerPost('/words/api/set-put', {code: 'it', gloss: 'en', id: SID, word: pick[3].key})).body.ok,
    'a fifth word put in on ' + PC);
  await syncNow();
  const order = (await devGet(`/words/api/sets?${P}&id=${SID}`)).set.words.map(w => w.key);
  eq(order, [...pick.slice(0, 3).map(w => w.key), 'arancione', pick[3].key], 'the device has the five, in the order put in');

  /* ---------------- 3: studied on the device ---------------- */
  console.log('3 the set studied on the device');
  await dev.open('/words/it-en/');
  await page.waitForSelector('[data-wl-set-study]');
  await page.locator('[data-wl-set-study]').tap();
  await page.waitForURL(/\/study\?topic=set%3A/);
  const cur = () => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
  const seq = () => page.evaluate(() => window.ParsehWords && ParsehWords.study ? ParsehWords.study.seq() : 0);
  await until(cur, 15000, 'the set\'s first exercise');
  const met = [];
  for (let i = 0; i < 40; i++) {
    const x = await cur();
    if (!x) break;
    if (x.kind === 'ahead') break;                       // the set's own words done: the session offers to study ahead
    const k = x.unit.split('|')[0];
    if (!met.includes(k)) met.push(k);
    const s = await seq();
    await answerAny(page, 'tap');
    await until(async () => (await seq()) > s || !(await cur()), 8000, 'the next exercise');
  }
  eq(met, order, 'the set\'s words came in the order put in, every one');
  await syncNow();
  pc = await pcSets();
  eq([pc.sets[0].words, pc.sets[0].studied], [5, 5], PC + ' counts the set\'s five words as studied after a sync');

  /* ---------------- 4: deleted on this device only ---------------- */
  console.log('4 the set deleted on this device only');
  const schedBefore = await names(DT + SCHED);
  await dev.open('/words/it-en/');
  // Delete… is in the set's More… sheet (a0.8.5, the UI review D4)
  await page.waitForSelector('[data-wl-set-more]');
  await page.locator('[data-wl-set-more]').tap();
  await page.locator('[data-wl-set-more-sheet] [data-wl-set-delete]').tap();
  await page.waitForSelector('[data-wl-set-delete-sheet] [data-wl-where=here]');
  const here = page.locator('[data-wl-set-delete-sheet] [data-wl-where=here]');
  check(!(await here.isDisabled()), '"Remove from this device only" is offered (the shelves\' wording): ' +
    (await page.textContent('[data-wl-set-delete-sheet]')).replace(/\s+/g, ' ').slice(0, 220));
  await here.tap();
  await page.waitForSelector('.wl-sets-none');
  check(true, 'the device\'s pair\'s page has no set');
  eq(await names(DT + SCHED), schedBefore, 'every schedule stays on the device');
  for (let i = 0; i < 2; i++) {
    await syncNow();
    eq((await pcSets()).sets.map(s => s.name), ['Colours'], PC + ' keeps the set after sync ' + (i + 1));
    eq((await devGet('/words/api/sets?' + P)).sets, [], 'and it stays deleted on the device');
  }

  check((page.errors || []).length === 0, 'no page error on the device: ' + JSON.stringify(page.errors || []));
  check(desk.errors.length === 0, 'no page error on the computer: ' + JSON.stringify(desk.errors));
  console.log(`\nall ${n} checks passed`);
} finally {
  if (desk) await desk.context().close().catch(() => {});
  await dev.close();
}
