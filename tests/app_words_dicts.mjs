// SPDX-License-Identifier: GPL-3.0-or-later
/* "IN THE DICTIONARY" IN THE APP (a0.8.5, TODOs/PROMPT-a0.8.5-words-meanings.md H; docs/words.md "The dictionary's
   entries on the pages"): a DEVICE in the app mode (tests/lib/applaunch.mjs), its computer away, holding the Italian
   fixture pack with the dictionary's entries as the builder writes them (tests/words_dicts_fixture.py), in every form
   -- phone upright and sideways, tablet upright and sideways, split screen -- light and dark:

     - before the answer no block; after a wrong meaning choice the block, cane's line "dog" marked "this card's
       meaning", the fourth and fifth entries folded;
     - Next stays in reach: the answer bar fixed at the foot, inside the screen, whatever the block's height;
     - the asked word tapped after the answer: its cloud ends with the same block;
     - all of it from the pack on the device: no computer, no page error.

     deno run --allow-all tests/app_words_dicts.mjs        FORMS=phone,split  THEMES=light,dark  SHOTS=<dir> */
import { startDevice, FORMS as ALL } from './lib/applaunch.mjs';

let n = 0;
const errors = [];
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
const eq = (a, b, words) => check(JSON.stringify(a) === JSON.stringify(b), `${words}${JSON.stringify(a) === JSON.stringify(b) ? '' : `\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`}`);
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(100);
  }
}
async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
}
const forms = (Deno.env.get('FORMS') || Object.keys(ALL).filter(f => !ALL[f].extra).join(',')).split(',');
const themes = (Deno.env.get('THEMES') || 'light,dark').split(',');
const SHOTS = Deno.env.get('SHOTS') || '';
const old = '2026-01-10T09:00:00+00:00';
const mature = (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
  state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
  history: Array.from({length: k}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});

const dev = await startDevice({tree: 'empty', partner: false, form: forms[0]});
const page = dev.page;
page.on('pageerror', e => errors.push(`${dev.form}: ${e.message}`));
const api = (path, body) => page.evaluate(async ([path, body]) => (await fetch(path, body ? {method: 'POST',
  headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {})).json(), [path, body]);
try {
  const DT = dev.tree, PACK = DT + '/corpus/it-en.words.db', SCHED = DT + '/words/it-en/schedule';
  await Deno.mkdir(DT + '/corpus', {recursive: true});
  await py(['-c', `import sys; sys.path[:0] = ['tests', 'lib']; import words_fixture; words_fixture.italian(${JSON.stringify(PACK)}).close()`]);
  await py(['tests/words_dicts_fixture.py', PACK]);
  await dev.open('/words/it-en/');
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'comprehension'}});
  async function drawn() {
    try { await Deno.remove(SCHED, {recursive: true}); } catch (_) {}
    await Deno.mkdir(SCHED, {recursive: true});
    for (let k = 0; k < 80; k++) {
      await Deno.writeTextFile(`${SCHED}/cane.json`, JSON.stringify(mature('cane', k)));
      const r = await api('/words/api/next', {code: 'it', gloss: 'en', filter: {}});
      if (r && r.unit === 'cane' && r.form === 5) return r;
    }
    throw Error('FAIL: cane\'s meaning choice was never drawn');
  }
  for (const form of forms) {
    await dev.turn(form);
    for (const theme of themes) {
      const at = `${form} ${theme}`;
      console.log(`\n== ${ALL[form].label}, ${theme}`);
      await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t); } catch (e) {} }, theme);
      await drawn();
      await dev.open('/words/it-en/study');
      await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 10000, 'the exercise');
      eq(await page.evaluate(() => [document.documentElement.getAttribute('data-app'), document.documentElement.dataset.theme]),
         ['android', theme], `${at}: the app mode, ${theme}`);
      eq(await page.locator('[data-wd-dicts]').count(), 0, `${at}: before the answer, no block`);
      await page.locator('#study-stage .ex-option[data-correct="0"]').first().tap();
      await page.locator('#btn-check').tap().catch(() => {});
      await until(() => page.locator('[data-wd-dicts-after] [data-wd-dicts]').count(), 8000, 'the block');
      eq(await page.locator('[data-wd-dicts-after] [data-wd-dl="this"] .wd-dl-t').allTextContents(), ['dog'], `${at}: after the answer, "dog" marked`);
      eq(await page.locator('[data-wd-dicts-after] [data-wd-dicts-more]').evaluate(d => [d.open, d.querySelector('summary').textContent]),
         [false, '2 more entries'], `${at}: the fourth and fifth entries folded`);
      const next = await page.evaluate(() => {
        const b = document.querySelector('#btn-next'), r = b.getBoundingClientRect(), bar = document.querySelector('.dk-answerbar');
        return {fixed: getComputedStyle(bar).position, inside: r.top >= 0 && r.bottom <= innerHeight, shown: !b.hidden && r.height > 0,
                tall: document.documentElement.scrollHeight > innerHeight};
      });
      check(next.shown && next.inside && next.fixed === 'fixed', `${at}: Next in reach, the bar fixed at the foot (${JSON.stringify(next)})`);
      if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-dicts-${form}-${theme}.png`, fullPage: true}); }
      await page.locator('[data-wd-dicts-after]').scrollIntoViewIfNeeded();
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-dicts-${form}-${theme}-view.png`});
      // the asked word's cloud after the answer
      await page.locator('#study-stage [data-wd-sentence] [data-wd-asked], #study-stage [data-wd-sentence] .wd-asked').first().tap();
      await until(() => page.locator('[data-wd-cloud] [data-wd-dicts]').count(), 5000, 'the cloud\'s entries');
      eq(await page.locator('[data-wd-cloud] [data-wd-dl="this"] .wd-dl-t').allTextContents(), ['dog'], `${at}: the tapped word's cloud ends with the block`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-dicts-${form}-${theme}-cloud.png`});
    }
  }
  eq(errors, [], 'no page error');
  console.log(`\napp_words_dicts: ${n} checks passed`);
} catch (e) {
  console.error(String(e.stack || e));
  if (errors.length) console.error('page errors: ' + JSON.stringify(errors));
  await dev.close();
  Deno.exit(1);
}
await dev.close();
