// SPDX-License-Identifier: GPL-3.0-or-later
/* THE ARABIC LINE ON A DEVICE (a0.8.5, the seven points, TODOs/PROMPT-a0.8.5-seven-line-arabic.md, the page part), in
   the app mode (tests/lib/applaunch.mjs), on a phone and a tablet, light and dark, over the device's own Arabic-English
   pack built without the analyzer (tests/words_arabic_line_harness.py device: «كتبت رسالة طويلة إلى كريمو في المساء.»):

     a) the sentence right to left, its line left to right; the verb and the name drawn as guesses;
     b) the page says once, under the line and inside the card, that Arabic is written without its short vowels;
        the card's head whole (tests/lib/words_line_geom.mjs); nothing wider than the screen;
     c) a tap on the verb opens its sheet (A guess, its other persons); Android's back closes it, the exercise stays;
     d) no page threw.

     CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_words_arabic_line.mjs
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
    const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-warl-${crypto.randomUUID().slice(0, 8)}`;
    await py(['tests/words_arabic_line_harness.py', 'device', RUN + '/device']);
    const dev = await startDevice({tree: 'empty', partner: false, form, run: RUN});
    try {
      const page = dev.page || await dev.newPage(form);
      dev.page = page;
      page.on('pageerror', e => errors.push(`${name}: ${e.message}`));
      await dev.open('/words/ar-en/');
      await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t === 'dark' ? 'dark' : 'sepia'); localStorage.removeItem('parseh_exercise_hide_transliteration'); } catch (e) {} }, theme);
      await dev.open('/words/ar-en/study');
      await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'an exercise');
      await page.locator(`${LINE}[data-wd-line]`).first().waitFor({timeout: 10000});
      await sleep(400);
      check(await page.evaluate(() => document.documentElement.getAttribute('data-app')) === 'android', `${name}: the page is in the app mode`);
      const g = await page.evaluate(line => {
        const l = document.querySelector(line), n = document.querySelector('#study-stage [data-wd-line-note]');
        const card = document.querySelector('#study-stage .exercise');
        const src = card && [...card.querySelectorAll('[dir="rtl"], [lang="ar"]')].find(x => /[\u0600-\u06ff]/.test(x.textContent));
        const cr = card.getBoundingClientRect(), nr = n && n.getBoundingClientRect();
        return {line: l.textContent.trim(), lineDir: getComputedStyle(l).direction, srcDir: src ? getComputedStyle(src).direction : null,
                guessed: [...l.querySelectorAll('.wd-lw-guessed')].map(x => x.textContent),
                note: n && n.textContent, noteInside: !!(nr && nr.width && nr.left >= cr.left - 0.5 && nr.right <= cr.right + 0.5),
                overflow: document.documentElement.scrollWidth > innerWidth + 1};
      }, LINE);
      console.log('  RAW ' + JSON.stringify(g));
      check(g.srcDir === 'rtl' && g.lineDir === 'ltr', `${name}: the sentence right to left, its line left to right`);
      check(g.guessed.some(t => /katab/.test(t)) && g.guessed.some(t => /karīmū/.test(t)), `${name}: the verb and the name drawn as guesses`);
      check(/without its short vowels/.test(g.note || '') && g.noteInside, `${name}: said under the line, inside the card`);
      check(!g.overflow, `${name}: nothing wider than the screen`);
      const ctl = await lineControls(page);
      check(ctl.ok, `${name}: the card's head whole, the line's controls one group ` + (ctl.ok ? '' : '-- ' + ctl.why.join('; ')));
      if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-arline.png`}); }
      const before = await page.evaluate(() => [location.pathname, performance.timeOrigin]);
      await page.locator(`${LINE} .wd-lw-more`, {hasText: 'katab'}).first().tap();
      await page.locator('.wd-line-pop').waitFor({timeout: 5000});
      const t = await page.locator('.wd-line-pop').textContent();
      console.log('  RAW sheet: ' + JSON.stringify(t));
      check(/A guess:/.test(t) && /katabat/.test(t), `${name}: the verb's sheet, a guess and its other persons`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-arline-sheet.png`});
      await dev.back();
      await sleep(600);
      const after = await page.evaluate(() => [location.pathname, performance.timeOrigin, document.querySelectorAll('.wd-line-pop').length]);
      check(after[2] === 0 && after[0] === before[0] && after[1] === before[1], `${name}: Android's back closes the sheet, the exercise stays`);
    } catch (e) {
      failed.push(name + ': ' + String(e.message || e).split('\n')[0]);
      console.log('  FAIL', e.message);
    } finally { await dev.close(); }
  }
}
check(!errors.length, 'no page threw: ' + errors.join(' | '));
if (failed.length) { console.log(`\n${failed.length} failed:\n  ` + failed.join('\n  ')); Deno.exit(1); }
console.log(`\nall ${n} checks passed`);
