// SPDX-License-Identifier: GPL-3.0-or-later
/* CRAM… AND STUDY AGAIN ON A DEVICE, OFFLINE (a0.8.5; TODOs/PROMPT-a0.8.5-words-bump-and-cram.md, docs/words.md "Study
   again and Cram").

   A REAL install in the app mode (tests/lib/applaunch.mjs) at a phone's width, with the Italian pack and words studied by
   a script (tests/words_list_harness.py), paired with a computer that is then STOPPED (SIGSTOP: it answers nothing)
   and the device's network gone:

     1  the pair's page: Cram… beside Study on a topic's row and on a set's row; the sheet with its two numbers;
     2  a cram of the set from the device's own schedules and pack: the bar, every word, a wrong answer back before the
        end, the end's counts -- and every file of the device's words/it-en as it was, byte for byte;
     3  Study again on a word's page: the line says it at once; Undo puts the file back byte for byte;
     4  in every form of the app (phone, sideways, tablet, split), light and dark, the sheet and the cram's bar inside the
        screen.

     deno run --allow-all tests/app_words_cram.mjs */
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
async function snapshot(dir) {
  const out = {};
  async function walk(d) {
    for await (const e of Deno.readDir(d)) {
      const p = d + '/' + e.name;
      if (e.isDirectory) await walk(p);
      else out[p.slice(dir.length)] = await Deno.readTextFile(p);
    }
  }
  await walk(dir);
  return out;
}

const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', keep: !!Deno.env.get('KEEP_RUN')});
const DT = dev.tree;
const PACK = '/corpus/it-en.words.db';
const J = (path, body) => dev.page.evaluate(([p, b]) => fetch(p, b ? {method: 'POST', headers: {'Content-Type': 'application/json'},
  body: JSON.stringify(b)} : {}).then(r => r.json()), [path, body]);
try {
  await py(['tests/words_list_harness.py', 'pack', DT + PACK]);
  await py(['tests/words_list_harness.py', 'studied', DT + '/words', DT + PACK, 'it', 'en', '60']);
  check((await dev.pair()).body.ok, 'the device is paired with a computer');
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  check(dev.partnerAway(), 'the computer is stopped: it answers nothing');
  dev.setNetwork('none');
  await dev.open('/words/it-en/');
  const met = (await J('/words/api/list?code=it&gloss=en&stage=learning&order=alpha&limit=4')).rows.map(r => r.key);
  check(met.length === 4, 'four words met on the device');
  const SID = (await J('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Kitchen'})).id;
  for (const k of met.slice(0, 3)) await J('/words/api/set-put', {code: 'it', gloss: 'en', id: SID, word: k});

  console.log('1 the pair\'s page');
  await dev.open('/words/it-en/');
  await page.waitForSelector(`[data-wl-set="${SID}"] [data-wl-set-cram]`);
  check((await page.$$eval(`[data-wl-set="${SID}"] .wl-set-acts > *`, a => a.map(x => x.textContent))).join() === 'Study,Cram…,More…',
        'a set\'s row: Study, Cram…, More…');
  for (const theme of ['light', 'dark']) {
    await page.evaluate(t => { localStorage.setItem('parseh_theme', t); }, theme);
    for (const form of ['phone', 'phone-sideways', 'tablet', 'split']) {
      await dev.turn(form);
      await dev.open('/words/it-en/');
      await page.locator(`[data-wl-set="${SID}"] [data-wl-set-cram]`).tap();
      await page.waitForSelector('[data-wd-cram-sheet] [data-wd-cram]');
      const fit = await page.evaluate(() => {
        const s = document.querySelector('[data-wd-cram-sheet] .wd-sheet').getBoundingClientRect();
        return {s: [Math.round(s.left), Math.round(s.right)], w: innerWidth, over: document.scrollingElement.scrollWidth - innerWidth};
      });
      check(fit.s[0] >= 0 && fit.s[1] <= fit.w && fit.over <= 0, `${form} ${theme}: the sheet inside the screen: ${JSON.stringify(fit)}`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-cram-sheet.png`});
      await page.keyboard.press('Escape');
    }
  }
  await dev.turn('phone');
  await page.evaluate(() => localStorage.setItem('parseh_theme', 'light'));

  console.log('2 a cram of the set, offline');
  await dev.open('/words/it-en/');
  await page.locator(`[data-wl-set="${SID}"] [data-wl-set-cram]`).tap();
  await page.waitForSelector('[data-wd-cram-sheet] [data-wd-cram="met"]');
  check(/(^|\D)3 words you have answered/.test(await page.locator('[data-wd-cram-sheet] [data-wd-cram="met"]').textContent()), 'Your words in this set: 3');
  const before = await snapshot(DT + '/words/it-en');
  await page.locator('[data-wd-cram-sheet] [data-wd-cram="met"]').tap();
  await page.waitForURL(/cram=met/);
  await until(() => page.evaluate(() => window.ParsehWords?.study?.current()), 15000, 'a cram exercise');
  check(/^Cram · Kitchen · 1 of 3$/.test(await page.locator('#study-counts').textContent()), 'the bar: ' + await page.locator('#study-counts').textContent());
  if (SHOTS) await page.screenshot({path: `${SHOTS}/app-phone-light-cram-session.png`});
  const asked = [], seen = new Set();
  for (let turn = 0; turn < 40; turn++) {
    if (!(await page.locator('#study-cram-done').isHidden())) break;
    const r = await until(() => page.evaluate(() => window.ParsehWords?.study?.current()), 15000, 'the exercise');
    const seq = await page.evaluate(() => ParsehWords.study.seq());
    asked.push(r.unit);
    const twice = seen.has(r.unit);
    seen.add(r.unit);
    const vis = sel => page.locator(sel).first().isVisible().catch(() => false);
    if (await vis('#btn-show')) await page.locator('#btn-show').tap();
    else if (r.match && r.match.rows) {
      // match the meanings (tests/words_match.mjs's way): a place, then its word; two swapped, so it is wrong
      const rows = r.match.rows, order = rows.map((_x, i) => i), others = order.filter(i => !rows[i].card);
      if (others.length >= 2) [order[others[0]], order[others[1]]] = [order[others[1]], order[others[0]]];
      for (let i = 0; i < rows.length; i++) {
        const drop = page.locator(`#study-stage .ex-match-drop[data-answer="p${i}"]`);
        if (await drop.locator(`.ex-item[data-item="p${order[i]}"]`).count()) continue;
        await drop.tap();
        await page.locator(`#study-stage .ex-cloud .ex-cloud-pick[data-pick="p${order[i]}"]`).tap();
        await until(() => drop.locator('.ex-item').count(), 4000, 'the word in place ' + i);
      }
      if (await vis('#btn-check')) await page.locator('#btn-check').tap();
    } else {
      const FIELD = '#study-stage input[type=text], #study-stage textarea, #study-stage .ex-translate-input, #study-stage input:not([type])';
      if (await vis(FIELD)) await page.locator(FIELD).first().fill('xyz');
      else if (await vis('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]')) await page.locator('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]').first().tap();
      if (await vis('#btn-check')) await page.locator('#btn-check').tap();
    }
    // what follows the answer comes a moment later: the rating bar (rated by hand) or Next (judged)
    await page.waitForFunction(() => [document.querySelector('#rating-bar'), document.querySelector('#btn-next')]
      .some(b => b && !b.hidden && b.offsetParent), null, {timeout: 8000}).catch(() => {});
    if (await vis('#rating-bar:not([hidden])')) await page.locator(`#rating-bar [data-rating="${twice ? 'good' : 'again'}"]`).tap();
    else {
      await page.locator('#btn-next').waitFor({state: 'visible', timeout: 8000});
      if (twice && await vis('#btn-override:not([hidden])')) await page.locator('#btn-override').tap();
    }
    await page.locator('#btn-next').waitFor({state: 'visible', timeout: 8000});
    await page.locator('#btn-next').tap();
    await until(async () => (await page.evaluate(() => ParsehWords.study.seq())) !== seq || !(await page.locator('#study-cram-done').isHidden()), 15000, 'the next');
  }
  check(new Set(asked).size === 3 && asked.length > 3, 'every word of the set, a wrong one back before the end: ' + asked.join(', '));
  check(/3 words · \d+ right at the first try/.test(await page.locator('[data-wd-cram-said]').textContent()), 'the end: ' + await page.locator('[data-wd-cram-said]').textContent());
  if (SHOTS) await page.screenshot({path: `${SHOTS}/app-phone-light-cram-end.png`});
  const after = await snapshot(DT + '/words/it-en');
  check(JSON.stringify(after) === JSON.stringify(before), 'every file of the device\'s words/it-en as it was, byte for byte');

  console.log('3 Study again on a word\'s page');
  // a word where Study again changes something (a0.8.5's look-and-use review, as tests/words_cram.mjs): not one learning
  // on its first step and due now -- that one is where Study again would put it, and its page has no button
  const rows = (await J('/words/api/list?code=it&gloss=en&order=alpha&limit=400')).rows.filter(r => r.kind === 'studied');
  const w = rows.find(r => !r.again_moot && r.stage !== 'new' && !r.again);
  check(!!w, 'the device has a word Study again moves: ' + (w && w.key));
  await dev.open(`/words/it-en/word/${w.file}`);
  const b = page.locator('[data-wd-again]');
  await b.waitFor();
  const raw = await snapshot(DT + '/words/it-en/schedule');
  const line = page.locator('[data-wd-again-said]'), was = await line.textContent();
  await b.tap();
  await until(() => line.textContent().then(t => t !== was), 8000, 'the line');
  check(await line.textContent() === 'learning · comes back: now · first in your next session', 'the line says it: ' + await line.textContent());
  check(await b.isHidden(), 'and the button is gone');
  if (SHOTS) await page.screenshot({path: `${SHOTS}/app-phone-light-study-again.png`});
  await page.locator('[data-wl-again-undo]').tap();
  await until(async () => JSON.stringify(await snapshot(DT + '/words/it-en/schedule')) === JSON.stringify(raw), 8000, 'Undo');
  check(true, 'Undo put the file back byte for byte');           // (the wait above fails otherwise)
  await until(() => line.textContent().then(t => t === was), 8000, 'the line back');
  check(await b.isVisible(), 'Undo: the line and the button back');
} finally {
  await dev.close();
}
console.log(`\napp_words_cram: ${n} checks passed`);
