// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LINE IN HINDI, CHINESE AND JAPANESE ON A DEVICE (a0.8.5, the seven points, TODOs/PROMPT-a0.8.5-seven-line-hi-zh-ja.md,
   the page part), in the app mode (tests/applaunch.mjs), on a phone and a tablet, light and dark, over the device's own
   packs (tests/words_otherlines_harness.py device):

     a) each language's line word by word: Hindi kampyūṭar a guess in the line's italic, Chinese péngyou, zhèr,
        yīhuìr, Japanese スペインご, さんにん, 一 left as written; every word whole on its row; nothing wider than the
        screen; no note under the line (Arabic's only);
     b) a tap on the Hindi guess opens its sheet ("A guess: read by its letters"); Android's back closes it;
     c) no page threw.

     CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_words_otherlines.mjs
     FORMS=phone,tablet THEMES=light,dark (the default); SHOTS=<dir> saves each form's card */
import { startDevice } from './applaunch.mjs';
import { lineControls } from './words_line_geom.mjs';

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
const LANGS = {
  hi: {line: '#study-stage .ex-card-transliteration', has: ['merā', 'kampyūṭar', 'kartā'], guess: 'kampyūṭar'},
  zh: {line: '#study-stage .ex-card-transliteration', has: ['péngyou', 'zhèr', 'yīhuìr']},
  ja: {line: '#study-stage .ex-said-reading', has: ['スペインご', 'さんにん', '一']},
};
const errors = [];

for (const form of forms) {
  for (const theme of themes) {
    const name = `${form} ${theme}`;
    console.log(`\n== ${name}`);
    const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wol-${crypto.randomUUID().slice(0, 8)}`;
    await py(['tests/words_otherlines_harness.py', 'device', RUN + '/device']);
    const dev = await startDevice({tree: 'empty', partner: false, form, run: RUN});
    try {
      const page = dev.page || await dev.newPage(form);
      dev.page = page;
      page.on('pageerror', e => errors.push(`${name}: ${e.message}`));
      for (const [code, L] of Object.entries(LANGS)) {
        const tag = `${name} ${code}`;
        await dev.open(`/words/${code}-en/`);
        await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t === 'dark' ? 'dark' : 'sepia'); localStorage.removeItem('parseh_exercise_hide_transliteration'); } catch (e) {} }, theme);
        await dev.open(`/words/${code}-en/study`);
        await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'an exercise');
        await page.locator(`${L.line}[data-wd-line]`).first().waitFor({timeout: 10000});
        await sleep(400);
        check(await page.evaluate(() => document.documentElement.getAttribute('data-app')) === 'android', `${tag}: the page is in the app mode`);
        const g = await page.evaluate(line => {
          const l = document.querySelector(line);
          return {words: [...l.querySelectorAll('.wd-lw')].map(w => w.textContent),
                  guessed: [...l.querySelectorAll('.wd-lw-guessed')].map(x => x.textContent),
                  broken: [...l.querySelectorAll('.wd-lw')].filter(w => w.getClientRects().length > 1).map(w => w.textContent),
                  note: !!document.querySelector('#study-stage [data-wd-line-note]'),
                  overflow: document.documentElement.scrollWidth > innerWidth + 1};
        }, L.line);
        console.log('  RAW ' + JSON.stringify(g));
        check(L.has.every(t => g.words.some(x => x.replace(/[.,。、]$/, '') === t)), `${tag}: the line word by word: ` + L.has.join(', '));
        check(L.guess ? g.guessed.includes(L.guess) : !g.guessed.length, `${tag}: ` + (L.guess ? 'the guess in the line\'s italic' : 'no guess drawn'));
        check(!g.broken.length, `${tag}: every word whole on its row (broken: ${g.broken.join(', ')})`);
        check(!g.overflow, `${tag}: nothing wider than the screen`);
        check(!g.note, `${tag}: no note under the line`);
        if (await page.locator('#study-stage .ex-translit-switch').count()) {
          const ctl = await lineControls(page);
          check(ctl.ok, `${tag}: the card's head whole, the line's controls one group ` + (ctl.ok ? '' : '-- ' + ctl.why.join('; ')));
        }
        if (SHOTS) {
          await Deno.mkdir(SHOTS, {recursive: true});
          await page.locator(L.line).scrollIntoViewIfNeeded();
          await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-${code}.png`});
        }
        if (L.guess) {
          const before = await page.evaluate(() => [location.pathname, performance.timeOrigin]);
          await page.locator(`${L.line} .wd-lw-more`, {hasText: L.guess}).first().tap();
          await page.locator('.wd-line-pop').waitFor({timeout: 5000});
          const t = await page.locator('.wd-line-pop').textContent();
          console.log('  RAW sheet: ' + JSON.stringify(t));
          check(/A guess: read by its letters/.test(t), `${tag}: the guess's sheet`);
          if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-${code}-sheet.png`});
          await dev.back();
          await sleep(600);
          const after = await page.evaluate(() => [location.pathname, performance.timeOrigin, document.querySelectorAll('.wd-line-pop').length]);
          check(after[2] === 0 && after[0] === before[0] && after[1] === before[1], `${tag}: Android's back closes the sheet, the exercise stays`);
        }
      }
    } catch (e) {
      failed.push(name + ': ' + String(e.message || e).split('\n')[0]);
      console.log('  FAIL', e.message);
    } finally { await dev.close(); }
  }
}
check(!errors.length, 'no page threw: ' + errors.join(' | '));
if (failed.length) { console.log(`\n${failed.length} failed:\n  ` + failed.join('\n  ')); Deno.exit(1); }
console.log(`\nall ${n} checks passed`);
