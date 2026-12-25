// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT TO STUDY ON A DEVICE (a0.8.5, TODOs/PROMPT-a0.8.5-seven-study-page.md, point 5), in the app mode
   (tests/lib/applaunch.mjs) on a phone and a tablet, light and dark, over the device's own copy of
   tests/words_f_fixture.py's Spanish pack (levels 1-3, "food", the video "Mi vídeo"), held by a finger:

     a) the pair's page says what Study studies, with Change…;
     b) Change… opens "What to study" as a sheet from the foot, inside the screen, the chosen row's levels a finger's
        height, the other rows' not drawn; food, levels 1 and 3 said with their count;
     c) Android's back closes the sheet and the page stays; opened again, Study this keeps the choice in the pair and
        the study page says it over the exercise;
     d) no page threw.

     CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_words_choice.mjs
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
    const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wchoice-${crypto.randomUUID().slice(0, 8)}`;
    await Deno.mkdir(RUN + '/device/corpus', {recursive: true});
    await py(['-c', 'import sys; sys.path.insert(0, "tests"); import words_f_fixture as f; f.spanish(sys.argv[1]).close()',
              RUN + '/device/corpus/es-en.words.db']);
    const dev = await startDevice({tree: 'empty', partner: false, form, run: RUN});
    try {
      const page = dev.page || await dev.newPage(form);
      dev.page = page;
      page.on('pageerror', e => errors.push(`${name}: ${e.message}`));
      await dev.open('/words/es-en/');
      await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t === 'dark' ? 'dark' : 'sepia'); } catch (e) {} }, theme);
      await page.reload();
      // a) the line
      const line = await until(() => page.locator('[data-wd-choice-line] [data-wd-choice-said]').textContent(), 15000, 'the line');
      check(line === 'Studying: Every topic, every level: 36 words, 36 new.', `${name}: the pair's page says what Study studies (${line})`);
      // b) the sheet
      await tap(page, '[data-wd-choice-line] [data-wd-choose]');
      await page.waitForSelector('[data-wd-what] .wd-wt-row[data-topic="food"]');
      await tap(page, '[data-wd-what] .wd-wt-row[data-topic="food"] .wd-wt-topic');
      for (const lv of [1, 3]) await tap(page, `[data-wd-what] .wd-wt-row[data-topic="food"] .wd-wt-cell[data-level="${lv}"]`);
      const said = await page.locator('[data-wd-ch-said]').textContent();
      check(said === 'food, levels 1 and 3: 14 words, 14 new.', `${name}: food, levels 1 and 3, said with its count (${said})`);
      const g = await page.evaluate(() => {
        const vis = s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length);
        const sh = document.querySelector('.wd-sheet').getBoundingClientRect();
        const mine = vis('.wd-wt-row.wd-on .wd-wt-cell'), ctl = vis('.wd-sheet button');
        return {other: vis('.wd-wt-row:not(.wd-on)[data-topic] .wd-wt-cell').length, mine: mine.length,
                small: ctl.filter(b => b.getBoundingClientRect().height < 44).map(b => b.textContent.trim()),
                inside: sh.left >= -0.5 && sh.right <= innerWidth + 0.5 && Math.abs(sh.bottom - innerHeight) <= 1,
                wide: document.scrollingElement.scrollWidth <= innerWidth + 1};
      });
      check(g.other === 0 && g.mine === 4 && g.inside && g.wide && !g.small.length,
            `${name}: a sheet from the foot, inside the screen, the chosen row's levels only, every control a finger's height (${JSON.stringify(g)})`);
      if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-chooser.png`}); }
      // c) the back, then Study this
      const before = await page.evaluate(() => [location.pathname, performance.timeOrigin]);
      await dev.back();
      await sleep(500);
      const after = await page.evaluate(() => [location.pathname, performance.timeOrigin, document.querySelectorAll('[data-wd-what]').length]);
      check(after[2] === 0 && after[0] === before[0] && after[1] === before[1], `${name}: Android's back closes the sheet and the page stays (${JSON.stringify(after)})`);
      await tap(page, '[data-wd-choice-line] [data-wd-choose]');
      await page.waitForSelector('[data-wd-what] .wd-wt-row[data-topic="food"]');
      await tap(page, '[data-wd-what] .wd-wt-row[data-topic="food"] .wd-wt-topic');
      await tap(page, '[data-wd-what] .wd-wt-row[data-topic="food"] .wd-wt-cell[data-level="2"]');
      await tap(page, '[data-wd-ch-go]');
      await until(async () => /food, level 2/.test(await page.locator('[data-wd-choice-line] [data-wd-choice-said]').textContent()), 8000, 'the line again');
      await tap(page, '[data-study]');
      await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'an exercise');
      const over = await page.locator('#study-filter [data-wd-choice-said]').textContent();
      check(over === 'Studying: food, level 2: 8 words, 8 new.', `${name}: the study page says it over the exercise (${over})`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-study.png`});
    } catch (e) {
      failed.push(name + ': ' + String(e.message || e).split('\n')[0]);
      console.log('  FAIL', e.message);
    } finally { await dev.close(); }
  }
}
check(!errors.length, 'no page threw: ' + errors.join(' | '));
if (failed.length) { console.log(`\n${failed.length} failed:\n  ` + failed.join('\n  ')); Deno.exit(1); }
console.log(`\nall ${n} checks passed`);
