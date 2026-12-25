// SPDX-License-Identifier: GPL-3.0-or-later
/* ANOTHER SENTENCE ON A DEVICE (a0.8.5, TODOs/PROMPT-a0.8.5-seven-study-page.md, point 7), in the app mode
   (tests/lib/applaunch.mjs) on a phone and a tablet, light and dark, over the device's own copy of
   tests/words_another_harness.py's packs (perro: four sentences), held by a finger:

     a) the meaning chosen in a sentence offers Another sentence, a finger's height, never under the answer bar;
     b) tapped twice: the sentences before stay above the card one at a time, "2 of 2" and a stepper;
     c) answered: every sentence with its translation, the list scrolling inside its box; an earlier sentence's ⓘ
        opens its sheet and Android's back closes it, the page staying;
     d) no page threw.

     CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_words_another.mjs
     FORMS=phone,tablet THEMES=light,dark (the default); SHOTS=<dir> saves each form's sheet */
import { startDevice } from './lib/applaunch.mjs';

let n = 0;
const failed = [];
const check = (v, m) => { if (v) { n++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(150);
  }
}
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
}
const SHOTS = Deno.env.get('SHOTS') || '';
const forms = (Deno.env.get('FORMS') || 'phone,tablet').split(',');
const themes = (Deno.env.get('THEMES') || 'light,dark').split(',');
const errors = [];
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
// a part the page draws again (the line after a save) is looked up again, never tapped stale
async function tap(page, sel) {
  for (let i = 0; ; i++) {
    try {
      const l = page.locator(sel).first();
      await l.waitFor({state: 'visible', timeout: 8000});
      await l.scrollIntoViewIfNeeded({timeout: 3000});
      const b = await l.boundingBox();
      await page.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2);
      return;
    } catch (e) { if (i >= 2 || !/not attached|boundingBox|null/.test(String(e.message || e))) throw e; await sleep(300); }
  }
}

for (const form of forms) {
  for (const theme of themes) {
    const name = `${form} ${theme}`;
    console.log(`\n== ${name}`);
    const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wanother-${crypto.randomUUID().slice(0, 8)}`;
    await Deno.mkdir(RUN + '/device', {recursive: true});
    await py(['tests/words_another_harness.py', 'device', RUN + '/device']);
    const dev = await startDevice({tree: 'empty', partner: false, form, run: RUN});
    try {
      const page = dev.page || await dev.newPage(form);
      dev.page = page;
      page.on('pageerror', e => errors.push(`${name}: ${e.message}`));
      await dev.open('/words/es-en/');
      await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t === 'dark' ? 'dark' : 'sepia'); } catch (e) {} }, theme);
      const set = await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({code: 'es', gloss: 'en', changes: {direction: 'comprehension', study_choice: {topic: '', levels: [1]}}})}).then(r => r.status));
      check(set === 200, `${name}: the pair studies level 1, the meaning chosen (${set})`);
      await dev.open('/words/es-en/study');
      await until(() => cur(page), 15000, 'an exercise');
      // a) the button
      const g = await page.evaluate(() => {
        const b = document.querySelector('[data-wd-another]');
        b.scrollIntoView({block: 'center'});
        const r = b.getBoundingClientRect(), at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        const bar = document.querySelector('.dk-answerbar, #study-buttons');
        return {text: b.textContent.trim(), h: Math.round(r.height), mine: !!(at && b.contains(at)),
                above: !bar || r.bottom <= bar.getBoundingClientRect().top + 1};
      });
      check(g.text === 'Another sentence · 3 more' && g.h >= 44 && g.mine && g.above,
            `${name}: Another sentence, a finger's height, nothing over it (${JSON.stringify(g)})`);
      // b) twice
      for (const n of [1, 2]) {
        await tap(page, '[data-wd-another]');
        await until(() => page.evaluate(k => document.querySelectorAll('[data-wd-earlier-item]').length === k, n), 8000, 'earlier ' + n);
      }
      const s = await page.evaluate(() => ({at: document.querySelector('[data-wd-earlier-at]').textContent,
        shown: [...document.querySelectorAll('[data-wd-earlier-item]')].filter(d => d.getClientRects().length).length,
        wide: document.scrollingElement.scrollWidth <= innerWidth + 1,
        small: [...document.querySelectorAll('[data-wd-earlier] button')].filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 44).length}));
      check(s.at === '2 of 2' && s.shown === 1 && s.wide && !s.small, `${name}: one earlier sentence at a time, its count and stepper (${JSON.stringify(s)})`);
      if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-another-before.png`}); }
      // c) answered
      const r = await cur(page);
      await tap(page, `#study-stage .ex-option:text-is("${r.answer}")`);
      await tap(page, '#btn-check');
      await page.waitForSelector('[data-wd-earlier].wd-earlier-after');
      const a = await page.evaluate(() => ({tr: document.querySelectorAll('[data-wd-earlier-translation]').length,
        ov: getComputedStyle(document.querySelector('[data-wd-earlier-list]')).overflowY,
        shown: [...document.querySelectorAll('[data-wd-earlier-item]')].filter(d => d.getClientRects().length).length}));
      check(a.tr === 2 && a.ov === 'auto' && a.shown === 2, `${name}: answered, every sentence with its translation, the list scrolling inside (${JSON.stringify(a)})`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-another-after.png`});
      await tap(page, '[data-wd-earlier-item] [data-wd-earlier-origin]');
      await page.waitForSelector('.wd-sheet [data-bad]');
      const before = await page.evaluate(() => [location.pathname, performance.timeOrigin]);
      await dev.back();
      await sleep(500);
      const after = await page.evaluate(() => [location.pathname, performance.timeOrigin, document.querySelectorAll('.wd-sheet').length]);
      check(after[2] === 0 && after[0] === before[0] && after[1] === before[1], `${name}: Android's back closes the sentence's ⓘ, the page stays (${JSON.stringify(after)})`);
    } catch (e) {
      failed.push(name + ': ' + String(e.message || e).split('\n')[0]);
      console.log('  FAIL', e.message);
    } finally { await dev.close(); }
  }
}
check(!errors.length, 'no page threw: ' + errors.join(' | '));
if (failed.length) { console.log(`\n${failed.length} failed:\n  ` + failed.join('\n  ')); Deno.exit(1); }
console.log(`\nall ${n} checks passed`);
