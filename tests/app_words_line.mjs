// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TRANSLITERATION LINE ON A DEVICE (a0.8.5, TODOs/PROMPT-a0.8.5-seven-study-page.md, sections 0 and 3), in the app
   mode (tests/lib/applaunch.mjs), on a phone and a tablet, light and dark, over the device's own Persian-English pack
   (tests/words_translit_harness.py device: the owner's sentence «با این کار احساس می‌کنم کنارت هستم.», کنارت with another
   reading and a spoken form).  Each part was red on a0.8.5-rc1:

     a) the card's head (his screenshot, a "Choose the meaning" card on his phone): the label whole, nothing over it;
        Hide transliterations and Written | Spoken one group, one height, one type, apart, aligned
        (tests/lib/words_line_geom.mjs), in each direction the pair studies;
     b) the transliterations hidden: Written | Spoken is not shown either; shown again, it is;
     c) ANDROID'S BACK CLOSES THE READINGS SHEET of a marked word (.wd-line-pop), and the exercise stays: on rc1 the
        back left /words/fa-en/study (the app session's pages_a085_device.py);
     c2) the same for the study page's own sheets (words.js sheet(): ⓘ, Add a word, and the new ones of a0.8.5);
     d) no page threw.

     CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_words_line.mjs
     FORMS=phone,tablet THEMES=light,dark (the default); SHOTS=<dir> saves each form's card */
import { startDevice } from './lib/applaunch.mjs';
import { lineControls } from './lib/words_line_geom.mjs';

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
async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
}
const SHOTS = Deno.env.get('SHOTS') || '';
const forms = (Deno.env.get('FORMS') || 'phone,tablet').split(',');
const themes = (Deno.env.get('THEMES') || 'light,dark').split(',');
const LINE = '#study-stage .ex-card-transliteration';
const errors = [];

for (const form of forms) {
  for (const theme of themes) {
    const name = `${form} ${theme}`;
    console.log(`\n== ${name}`);
    const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wline-${crypto.randomUUID().slice(0, 8)}`;
    await py(['tests/words_translit_harness.py', 'device', RUN + '/device']);
    const dev = await startDevice({tree: 'empty', partner: false, form, run: RUN});
    try {
      const page = dev.page || await dev.newPage(form);
      dev.page = page;
      page.on('pageerror', e => errors.push(`${name}: ${e.message}`));
      await dev.open('/words/fa-en/');
      await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t === 'dark' ? 'dark' : 'sepia'); localStorage.removeItem('parseh_exercise_hide_transliteration'); } catch (e) {} }, theme);
      for (const direction of ['production', 'comprehension']) {
        const st = await page.evaluate(d => fetch('/words/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({code: 'fa', gloss: 'en', changes: {direction: d}})}).then(r => r.status), direction);
        check(st === 200, `${name}: the pair studies ${direction}`);
        await dev.open('/words/fa-en/study');
        await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'an exercise');
        await page.locator(`${LINE}[data-wd-line]`).first().waitFor({timeout: 10000});
        await sleep(400);
        check(await page.evaluate(() => document.documentElement.getAttribute('data-app')) === 'android', `${name}: the page is in the app mode`);
        // a) the head
        const g = await lineControls(page);
        check(g.ok, `${name} ${direction}: the label whole, the line's controls one group, one height, one type, apart, aligned ` +
              (g.ok ? JSON.stringify(g.said) : '-- ' + g.why.join('; ') + ' ' + JSON.stringify(g.said)));
        if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-${direction}-head.png`}); }
        // b) hidden: no Written | Spoken
        await page.locator('#study-stage .ex-translit-switch').first().tap();
        await sleep(250);
        const hidden = await page.evaluate(() => {
          const sw = document.querySelector('#study-stage .wd-sound-switch');
          return {line: !document.querySelector('#study-stage .ex-card-transliteration').getClientRects().length,
                  sw: !sw || !sw.getClientRects().length,
                  label: (document.querySelector('#study-stage .ex-translit-switch') || {}).textContent};
        });
        check(hidden.line && hidden.sw && /Show/.test(hidden.label), `${name} ${direction}: hidden, no line and no Written | Spoken (${JSON.stringify(hidden)})`);
        const g2 = await lineControls(page);
        check(!g2.why.some(w => /label/.test(w)), `${name} ${direction}: hidden, the label still whole (${g2.why.join('; ')})`);
        if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-${direction}-hidden.png`});
        await page.locator('#study-stage .ex-translit-switch').first().tap();
        await sleep(250);
        check(await page.evaluate(() => { const sw = document.querySelector('#study-stage .wd-sound-switch'); return !!sw && sw.getClientRects().length > 0; }),
              `${name} ${direction}: shown again, Written | Spoken is back`);
      }
      // c) Android's back on the readings sheet
      const marked = page.locator(`${LINE} .wd-lw-more`).first();
      await marked.tap();
      await page.locator('.wd-line-pop').waitFor({timeout: 5000});
      check(await page.locator('.wd-line-pop').count() === 1, `${name}: a tap on kenārat opens its readings`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-readings.png`});
      const before = await page.evaluate(() => [location.pathname, performance.timeOrigin]);
      await dev.back();
      await sleep(600);
      const after = await page.evaluate(() => [location.pathname, performance.timeOrigin, document.querySelectorAll('.wd-line-pop').length]);
      check(after[2] === 0 && after[0] === before[0] && after[1] === before[1],
            `${name}: Android's back closes the readings and the exercise stays (${JSON.stringify(after)} was ${JSON.stringify(before)})`);
      // c2) the study page's own sheet (ⓘ, Where this exercise came from: words.js sheet()) closes on the back too
      await page.locator('#btn-origin').tap();
      await page.locator('.wd-sheet-back .wd-sheet').waitFor({timeout: 5000});
      await dev.back();
      await sleep(600);
      const after2 = await page.evaluate(() => [location.pathname, performance.timeOrigin, document.querySelectorAll('.wd-sheet-back').length]);
      check(after2[2] === 0 && after2[0] === before[0] && after2[1] === before[1],
            `${name}: Android's back closes the ⓘ sheet and the exercise stays (${JSON.stringify(after2)})`);
      // and a second back, with nothing open, is the page's own again (to the pair)
      await dev.back();
      await until(() => page.evaluate(() => !location.pathname.endsWith('/study')), 8000, 'the back to the pair');
      check(true, `${name}: with nothing open, the back leaves the study page`);
    } catch (e) {
      failed.push(name + ': ' + String(e.message || e).split('\n')[0]);
      console.log('  FAIL', e.message);
    } finally { await dev.close(); }
  }
}
check(!errors.length, 'no page threw: ' + errors.join(' | '));
if (failed.length) { console.log(`\n${failed.length} failed:\n  ` + failed.join('\n  ')); Deno.exit(1); }
console.log(`\nall ${n} checks passed`);
