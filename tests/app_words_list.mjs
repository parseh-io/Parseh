// SPDX-License-Identifier: GPL-3.0-or-later
/* YOUR WORDS ON A DEVICE, WITH A PAIRED COMPUTER (a0.8.4; docs/words.md "Your words, forgetting a word, resetting a
   pair", docs/sync.md "A reset, a forgotten word, and bringing them back" and "On this device only").

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode at a phone's width, and a COMPUTER beside it over
   TLS, paired through Settings -> Devices.  The practice pack is tests/words_fixture.py's (app_device.py words-pack),
   put on both; the computer's words were studied BY A SCRIPT (tests/words_list_harness.py studied: schedules in every
   stage, a placement marker), and come to the device with the first sync.

     1  the list on the device: the phone's two-line rows, every word the sync brought; the filters in a sheet that
        Android's back closes, the page staying where it was;
     2  a word forgotten ON THIS DEVICE ONLY from its page: gone here, the computer keeps it after a sync, and it
        stays forgotten here after another; studied on the computer later, it comes back here;
     3  a word forgotten ON EVERY DEVICE: gone on the computer after a sync;
     4  the pair RESET ON EVERY DEVICE from "Forget all words…" at the foot of Your words (a0.8.5), a search on: the
        sheet is the pair's settings' one, with the whole pair's numbers and the partner's choice (two presses); the
        list then holds only the words added by hand; after a sync the computer has no schedule and no placement
        marker, and its pair's page says where it can be undone;
     5  BRING BACK on the device, from Your words: the list has every word again; after a sync the computer has every
        word again, as it was.

     deno run --allow-all tests/app_words_list.mjs */
import { startDevice } from './lib/applaunch.mjs';

const SHOTS = Deno.env.get('SHOTS') || '';
const sleep = ms => new Promise(r => setTimeout(r, ms));
let n = 0;
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(300);
  }
}
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return JSON.parse(new TextDecoder().decode(out.stdout).trim().split('\n').pop());
}
const read = async p => { try { return await Deno.readTextFile(p); } catch (_) { return null; } };
const json = async p => { const t = await read(p); return t == null ? null : JSON.parse(t); };
// a word's schedule files: the key's own file, or its senses' (tests: plain ASCII keys, as lib/wordstore.py file_of has them)
const holds = (files, key) => files.some(x => x === key + '.json' || x.startsWith(key + '%7C'));
async function names(dir) {
  const out = [];
  try { for await (const e of Deno.readDir(dir)) if (e.name.endsWith('.json')) out.push(e.name); } catch (_) { /* none */ }
  return out.sort();
}

const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', keep: !!Deno.env.get('KEEP_RUN')});
const PT = dev.run + '/partner', DT = dev.tree;
const PACK = '/corpus/it-en.words.db', SCHED = '/words/it-en/schedule/', PAIRJ = '/words/it-en/pair.json';
let desk;
try {
  for (const root of [DT, PT]) await py(['tests/words_list_harness.py', 'pack', root + PACK]);
  const made = await py(['tests/words_list_harness.py', 'studied', PT + '/words', PT + PACK, 'it', 'en', '60']);
  const onPC = await names(PT + SCHED);
  check(onPC.length === made.learning + made.young + made.mature + made.added && onPC.length > 20,
    'the computer\'s words, studied by a script: ' + JSON.stringify(made));
  check((await dev.pair()).body.ok, 'paired the device with the computer');
  const PC = (await dev.partnerPost('/settings/api/devices/state')).body.this.name;
  const PB = 'https://127.0.0.1:' + dev.partnerPort;
  const devGet = async path => (await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();

  // ONE SYNC, started by the device as "Sync now" does, waited for to its end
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
  eq(await names(DT + SCHED), onPC, 'the first sync brought every word to the device');

  /* ---------------- 1: the list on the device ---------------- */
  console.log('1 the list on the device');
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  await dev.open('/words/it-en/');
  await page.waitForSelector('[data-wl-open]');
  const all = (await devGet('/words/api/list?code=it&gloss=en&limit=1')).counts.all;
  check(await page.textContent('[data-wl-open]') === `Your words (${all})`, 'the pair\'s page: "Your words (' + all + ')"');
  await page.locator('[data-wl-open]').tap();
  await page.waitForURL(/\/words\/it-en\/list$/);
  await page.waitForSelector('ul.wl-rows [data-wl-row]');
  check(await page.getAttribute('#wl-root', 'data-wl-layout') === 'rows', 'the app gets the rows');
  check(await page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth) === 0, 'nothing sideways');
  // a0.8.4 look: the app's bar on Your words (its ← back to the pair), and the search bar sticks UNDER it when the
  // list scrolls, never behind it
  await page.evaluate(() => scrollTo(0, 1200));
  await sleep(600);
  const bars = await page.evaluate(() => { const b = document.querySelector('.dk-bar'), s = document.querySelector('.wl-bar');
    return {bar: b ? Math.round(b.getBoundingClientRect().bottom) : null, back: b && b.querySelector('.dk-bar-back') ? b.querySelector('.dk-bar-back').getAttribute('aria-label') : null,
            search: Math.round(s.getBoundingClientRect().top)}; });
  check(bars.bar && /^Back to the pair/.test(bars.back || '') && bars.search >= bars.bar - 1,
        'Your words has the app\'s bar, and scrolled down its search bar sticks under it: ' + JSON.stringify(bars));
  await page.evaluate(() => scrollTo(0, 0));
  await page.locator('[data-wl-filter-open]').tap();
  await page.waitForSelector('[data-wl-filter-sheet]');
  check(true, 'Filters opens its sheet');
  await dev.back();
  await page.waitForSelector('[data-wl-filter-sheet]', {state: 'detached', timeout: 5000});
  check(/\/words\/it-en\/list$/.test(page.url()), 'Android\'s back closes the sheet, and the list stays: ' + page.url());

  /* ---------------- 2: forgotten on this device only ---------------- */
  console.log('2 forget on this device only');
  const studiedRows = (await devGet('/words/api/list?code=it&gloss=en&order=alpha&limit=200')).rows.filter(r => r.kind === 'studied');
  const [w1, w2] = [studiedRows[0], studiedRows[1]];
  await page.fill('[data-wl-q]', w1.head);
  await until(async () => (await page.$$eval('[data-wl-row]', as => as.map(a => a.getAttribute('data-wl-row')))).join() === w1.key,
    8000, 'the search to find ' + w1.head);
  await page.locator(`[data-wl-row="${w1.key}"]`).tap();
  await page.waitForSelector('[data-wl-forget]');
  await page.locator('#wd-root [data-wl-forget]').last().tap();
  await page.waitForSelector('[data-wl-forget-sheet] [data-wl-where=here]');
  const here = page.locator('[data-wl-forget-sheet] [data-wl-where=here]');
  check(!(await here.isDisabled()), '"Forget on this device only" is offered, the computer having every change: ' +
    (await page.textContent('[data-wl-forget-sheet]')).replace(/\s+/g, ' ').slice(0, 200));
  check((await page.textContent('[data-wl-forget-sheet]')).includes(PC + ' keeps it'), 'and says ' + PC + ' keeps it');
  // B1 (a0.8.5, the UI review): the two choices one under the other, of one width, each note inside its own button;
  // Cancel apart, after them, at the end, at a button's own height -- in the app, with the partner
  const b1 = await page.evaluate(() => {
    const s = document.querySelector('[data-wl-forget-sheet]'), R = e => e.getBoundingClientRect();
    const ch = [...s.querySelectorAll('[data-wl-where]')];
    const cancel = [...s.querySelectorAll('.wd-sheet-acts button')].find(b => /^Cancel$/.test(b.textContent.trim()));
    const acts = s.querySelector('.wd-sheet-acts');
    const edge = R(acts).right - parseFloat(getComputedStyle(acts).paddingRight);
    return {widths: ch.map(b => Math.round(R(b).width)), lefts: ch.map(b => Math.round(R(b).left)),
            notes: ch.map(b => { const n = document.getElementById(b.getAttribute('aria-describedby') || '-'); return !!n && b.contains(n); }),
            cancel: cancel ? [R(cancel).top >= Math.max(...ch.map(b => R(b).bottom)) - 0.5, Math.abs(R(cancel).right - edge) < 2,
                              R(cancel).height <= Math.min(...ch.map(b => R(b).height))] : null};
  });
  check(new Set(b1.widths).size === 1 && new Set(b1.lefts).size === 1 && b1.notes.every(Boolean) &&
        JSON.stringify(b1.cancel) === '[true,true,true]', 'B1: the two choices of one width, one under the other, each ' +
        'note inside its button; Cancel after them, at the end, no taller: ' + JSON.stringify(b1));
  await here.tap();
  await page.waitForFunction(() => document.body && /Not studied yet\./.test(document.body.textContent), null, {timeout: 10000});
  check(true, 'the word\'s page then says "Not studied yet."');
  check(!holds(await names(DT + SCHED), w1.key), 'gone from the device: ' + w1.key);
  await syncNow();
  check(holds(await names(PT + SCHED), w1.key), PC + ' keeps it after a sync');
  check(!holds(await names(DT + SCHED), w1.key), 'and it stays forgotten here');
  await syncNow();
  check(!holds(await names(DT + SCHED), w1.key), 'after another sync too');
  // studied on the computer later: it comes back here
  const ans = await dev.partnerPost('/words/api/answer', {code: 'it', gloss: 'en', unit: (w1.units && w1.units[0]) || w1.key, outcome: {form: 2, result: 'right'}});
  check(ans.body && ans.body.ok && ans.body.state === 'ok', 'answered on ' + PC + ' (its answer door): ' + JSON.stringify(ans.body).slice(0, 120));
  await syncNow();
  check(holds(await names(DT + SCHED), w1.key), 'studied on ' + PC + ' later, it comes back here');

  /* ---------------- 3: forgotten on every device ---------------- */
  console.log('3 forget on every device');
  await dev.open('/words/it-en/word/' + encodeURIComponent(w2.key));
  await page.waitForSelector('#wd-root [data-wl-forget]');
  await page.locator('#wd-root [data-wl-forget]').last().tap();
  await page.locator('[data-wl-forget-sheet] [data-wl-where=everywhere]').tap();
  await page.waitForFunction(() => document.body && /Not studied yet\./.test(document.body.textContent), null, {timeout: 10000});
  await syncNow();
  check(!holds(await names(PT + SCHED), w2.key), 'gone on ' + PC + ' after a sync: ' + w2.key);

  /* ---------------- 4: the pair reset on every device ---------------- */
  console.log('4 reset on every device');
  const before = {};
  for (const x of await names(PT + SCHED)) before[x] = await read(PT + SCHED + x);
  check(((await json(PT + PAIRJ)) || {}).placement, PC + ' holds a placement marker before the reset');
  await dev.open('/words/it-en/list');
  await page.waitForSelector('[data-wl-row]');
  // a search on: the button and the sheet still speak of the whole pair
  await page.locator('[data-wl-q]').fill('parola1');
  await until(async () => /found, of/.test(await page.textContent('[data-wl-said]')), 8000, 'the search');
  const plan = await page.evaluate(() => fetch('/words/api/reset-plan?code=it&gloss=en').then(r => r.json()));
  // "Forget all words…" at the foot of Your words (a0.8.5): the same sheet as the pair's settings' "Reset this pair…"
  const forgetAll = page.locator('[data-wl-forget-all]');
  await forgetAll.scrollIntoViewIfNeeded();
  const box = await forgetAll.boundingBox();
  check(box && box.height >= 48, 'Your words: "Forget all words…" at the foot, a finger\'s height (' + (box && Math.round(box.height)) + ' px)');
  if (SHOTS) await page.screenshot({path: SHOTS + '/app-forget-all-foot.png'});
  await forgetAll.tap();
  await page.waitForSelector('[data-wl-reset-sheet] [data-wl-where=everywhere]');
  const nums = await page.textContent('[data-wl-reset-sheet] .wl-numbers');
  check(nums === `Forget ${plan.words} words you have studied; the placement test is offered again, and the ${plan.known} words it counted as known are new again.`,
        'a search on, the sheet in the whole pair\'s numbers: ' + nums);
  check(await page.locator('[data-wl-reset-sheet] [data-wl-where=here]').count() === 1, 'with a partner, the choice: every device or this device only');
  if (SHOTS) await page.screenshot({path: SHOTS + '/app-forget-all-sheet.png'});
  await page.locator('[data-wl-reset-sheet] [data-wl-where=everywhere]').tap();
  const yes = page.locator('[data-wl-reset-confirm]');
  await yes.waitFor();
  check(await yes.textContent() === 'Yes, reset on every device', 'a second press is asked: ' + await yes.textContent());
  check((await names(DT + SCHED)).length > 0, 'nothing has gone before it');
  await yes.tap();
  await page.waitForSelector('#wl-root [data-wl-reset-line] [data-wl-bring-back]', {timeout: 15000});
  const line = await page.textContent('#wl-root [data-wl-reset-line]');
  check(/Reset on \d+ \w+/.test(line), 'Your words: ' + line.replace(/\s+/g, ' '));
  const kinds = await page.$$eval('[data-wl-row]', rs => [...new Set(rs.map(r => r.className))]);
  check(kinds.length === 1 && kinds[0] === 'wl-added' && await page.inputValue('[data-wl-q]') === '',
        'the list, its search emptied, holds only the words added by hand: ' + JSON.stringify(kinds));
  await syncNow();
  const left = [];
  for (const x of await names(PT + SCHED)) if (JSON.parse(await read(PT + SCHED + x)).history.length) left.push(x);
  check(left.length === 0, PC + ' after a sync: no word keeps an answer (' + left.join(' ') + ')');
  const pj = await json(PT + PAIRJ);
  check(pj && !pj.placement && pj.reset && pj.reset.by, PC + '\'s pair.json: no placement marker, the reset said by ' + (pj && pj.reset && pj.reset.by));
  desk = await (await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 800}})).newPage();
  desk.errors = [];
  desk.on('pageerror', e => desk.errors.push(e.message));
  await desk.goto(PB + '/words/it-en/');
  const there = await desk.waitForSelector('[data-wl-reset-elsewhere]', {timeout: 15000}).then(e => e.textContent());
  check(/it can be undone there/.test(there) && there.includes(pj.reset.by), PC + '\'s pair\'s page: ' + there.replace(/\s+/g, ' '));

  /* ---------------- 5: bring back on the device ---------------- */
  console.log('5 bring back');
  await page.locator('#wl-root [data-wl-reset-line] [data-wl-bring-back]').tap();
  await page.waitForSelector('#wl-root [data-wl-reset-line]', {state: 'detached', timeout: 15000});
  await until(async () => !/^0 /.test(await page.textContent('[data-wl-said]')) && (await page.$$eval('[data-wl-row]', rs => rs.filter(r => r.className !== 'wl-added').length)) > 0,
              10000, 'the list with its words again');
  check(true, 'brought back from Your words: the list has its studied words again');
  await syncNow();
  const after = await names(PT + SCHED);
  const lost = Object.keys(before).filter(x => !after.includes(x));
  check(lost.length === 0, PC + ' has every word again after a sync (' + Object.keys(before).length + ')');
  const changed = [];
  for (const x of Object.keys(before)) if (await read(PT + SCHED + x) !== before[x]) changed.push(x);
  check(changed.length === 0, 'each as it was before the reset (' + changed.join(' ') + ')');
  const pj2 = await json(PT + PAIRJ);
  check(pj2.placement && !pj2.reset, PC + '\'s placement marker is back, and the reset\'s mark gone');
  await desk.reload();
  await desk.waitForSelector('[data-wl-open]');
  check(await desk.locator('[data-wl-reset-elsewhere]').count() === 0, PC + '\'s pair\'s page no longer speaks of the reset');

  check((page.errors || []).length === 0, 'no page error on the device: ' + JSON.stringify(page.errors || []));
  check(desk.errors.length === 0, 'no page error on the computer: ' + JSON.stringify(desk.errors));
  console.log(`\nall ${n} checks passed`);
} finally {
  if (desk) await desk.context().close().catch(() => {});
  await dev.close();
}

function eq(got, want, words) {
  check(JSON.stringify(got) === JSON.stringify(want), words + (JSON.stringify(got) === JSON.stringify(want) ? '' :
    '\n   got  ' + JSON.stringify(got) + '\n   want ' + JSON.stringify(want)));
}
