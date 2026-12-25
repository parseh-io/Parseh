// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_translit_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE TRANSLITERATION LINE: THE MOST PLAUSIBLE READING, THE OTHERS ON THE WORD, THE SPOKEN FORM (a0.8.5,
// TODOs/PROMPT-a0.8.5-words-transliteration.md B and C), DRIVEN on the real hub over tests/words_translit_harness.py's
// tree: the owner's sentence «با این کار احساس می‌کنم کنارت هستم.», احساس asked.  Each part fails on the page before it:
//
//  a) a computer: the line word by word, کنارت read kenārat with a light mark, the cloze's gap plain and marked by
//     nothing; hovering the word opens its sheet (the reading's reason, konārat with its meaning, how it is said),
//     Esc closes it; the keyboard opens and closes it too, and gives the focus back
//  b) a phone 320 px wide: a tap opens the sheet inside the screen, one sheet at a time, a tap elsewhere closes it
//  c) "Written | Spoken": Spoken shows kenāret; kept per pair (pair.json) and drawn so after a reload; Written back
//  d) the answer given: the whole line, word by word, still with its sheet
//  e) Italian, a Latin-script pair: no line and no switch
//  g) THE LINE'S CONTROLS (a0.8.5, the seven points, point 3; tests/lib/words_line_geom.mjs): on a computer wide and narrow
//     and on a phone 390 and 320 px wide, light and dark, studying from the word and from the meaning, before and after
//     the answer (d): the card's label whole, Hide transliterations and Written | Spoken one group, one height, one type
//  f) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until } from './lib/words_f_common.mjs';
import { lineControls } from './lib/words_line_geom.mjs';

const env = await hubUp('parseh-wtl-', 'tests/words_translit_harness.py');
const {B, TMP} = env;
const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
let browser;
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}
const LINE = '#study-stage .ex-card-transliteration';
async function study(ctx, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/fa-en/study`);
  await until(() => cur(page), 10000, 'the first exercise');
  await page.locator(`${LINE}[data-wd-line]`).waitFor({timeout: 10000});
  return page;
}
const words = page => page.locator(`${LINE} .wd-lw`).allTextContents();
const pairJson = async () => JSON.parse(await Deno.readTextFile(`${TMP}/words/fa-en/pair.json`).catch(() => '{}'));

try {
  browser = await browserUp();
  await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production'}});

  await part('a) a computer: the line word by word, the mark, the sheet by hover and by the keyboard', async () => {
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await study(ctx, 'fa desk');
    const r = await cur(page);
    check(r.unit === 'احساس' && r.form === 1, `احساس asked on the bank (${r.unit}, form ${r.form})`);
    check(JSON.stringify(await words(page)) === JSON.stringify(['bā', 'in', 'kār', '___', 'mi-konam', 'kenārat', 'hastam.']),
          'the line, word by word: ' + (await words(page)).join(' '));
    const marked = page.locator(`${LINE} .wd-lw-more`);
    check(await marked.count() === 1 && (await marked.textContent()) === 'kenārat', 'one word marked: kenārat');
    const gap = page.locator(`${LINE} [data-wd-blank]`);
    check(await gap.count() === 1 && !(await gap.getAttribute('role')) && !(await gap.getAttribute('tabindex')),
          'the gap is plain: no button, nothing to open');
    await gap.click();
    check(await page.locator('.wd-line-pop').count() === 0, 'a click on the gap opens nothing');
    await marked.hover();
    const pop = page.locator('.wd-line-pop');
    await pop.waitFor({timeout: 5000});
    const text = (await pop.textContent()) || '';
    check(/what most of the dictionary says/.test(text), 'the sheet says why this reading: ' + text);
    check(await pop.locator('[data-wd-lp-alt="konārat"]').count() === 1 && /Ziziphus/.test(text),
          'the other reading, konārat, with its meaning');
    check(/Said kenāret, in everyday speech in Tehran/.test(text), 'and how it is said in Tehran');
    check(await marked.getAttribute('aria-expanded') === 'true' && await pop.getAttribute('role') === 'dialog',
          'the word says its sheet is open; the sheet is a dialog');
    await shot(page, 'translit-desk-sheet');
    await page.keyboard.press('Escape');
    check(await page.locator('.wd-line-pop').count() === 0, 'Esc closes it');
    await marked.focus();
    await page.keyboard.press('Enter');
    check(await page.locator('.wd-line-pop').count() === 1, 'Enter opens it from the keyboard');
    await page.keyboard.press('Escape');
    check(await page.locator('.wd-line-pop').count() === 0 &&
          await page.evaluate(() => document.activeElement && document.activeElement.textContent) === 'kenārat',
          'Esc closes it and the focus is back on the word');
    await ctx.close();
  });

  await part('b) a phone 320 px wide: a tap, inside the screen, one at a time', async () => {
    const ctx = await ctxOf(browser, B, 'phone');
    const page = await study(ctx, 'fa phone');
    await page.setViewportSize({width: 320, height: 640});
    const marked = page.locator(`${LINE} .wd-lw-more`);
    await marked.tap();
    const pop = page.locator('.wd-line-pop');
    await pop.waitFor({timeout: 5000});
    const box = await pop.boundingBox();
    check(box && box.x >= 0 && box.x + box.width <= 320, `the sheet inside the screen (${box && Math.round(box.x)}..${box && Math.round(box.x + box.width)})`);
    check(await page.locator('.wd-line-pop').count() === 1, 'one sheet');
    await shot(page, 'translit-phone-sheet');
    await page.locator('#study-stage .ex-kicker, #study-counts').first().tap();
    check(await page.locator('.wd-line-pop').count() === 0, 'a tap elsewhere closes it');
    const sw = page.locator('#study-stage .wd-sound-switch button').first();
    const h = (await sw.boundingBox() || {}).height || 0;
    check(h >= 44, `the switch a finger's size on a phone (${h} px)`);
    // nothing of the head out of the card, nothing squeezed: the switch and Hide transliterations whole on a 320 px screen
    const card = await page.locator('#study-stage .exercise').first().boundingBox();
    for (const sel of ['.wd-sound-switch', '.ex-translit-switch']) {
      const b = await page.locator('#study-stage ' + sel).first().boundingBox();
      check(b && card && b.x >= card.x && b.x + b.width <= card.x + card.width + 0.5, `${sel} inside the card`);
    }
    const hideH = ((await page.locator('#study-stage .ex-translit-switch').boundingBox()) || {}).height || 0;
    check(hideH <= 72, `Hide transliterations on at most two lines (${hideH} px)`);
    await ctx.close();
  });

  await part('c) Written | Spoken, kept per pair', async () => {
    const ctx = await ctxOf(browser, B, 'desk');
    let page = await study(ctx, 'fa switch');
    const spoken = page.locator('#study-stage .wd-sound-switch [data-wd-sound="spoken"]');
    check(await spoken.getAttribute('aria-pressed') === 'false', 'the line is written at first');
    const saved = page.waitForResponse(q => q.url().endsWith('/words/api/settings'));
    await spoken.click();
    await saved;
    check((await words(page)).includes('kenāret') && !(await words(page)).includes('kenārat'), 'Spoken: kenāret');
    check(await page.locator(`${LINE}`).getAttribute('data-wd-line-sound') === 'spoken', 'the line says it is spoken');
    check(((await pairJson()).settings || {}).line_sound === 'spoken', 'kept in the pair (pair.json, which sync carries)');
    await shot(page, 'translit-spoken');
    await page.close();
    page = await study(ctx, 'fa switch again');
    check((await words(page)).includes('kenāret'), 'opened again: still spoken');
    await page.locator('#study-stage .wd-sound-switch [data-wd-sound="written"]').click();
    check((await words(page)).includes('kenārat'), 'Written: kenārat again');
    await until(async () => ((await pairJson()).settings || {}).line_sound === 'written', 5000, 'written stored');
    check(true, 'and Written kept in the pair');
    await ctx.close();
  });

  await part('c2) the sheet in the dark theme', async () => {
    const ctx = await ctxOf(browser, B, 'desk', true);
    const page = await study(ctx, 'fa dark');
    await page.locator(`${LINE} .wd-lw-more`).hover();
    await page.locator('.wd-line-pop').waitFor({timeout: 5000});
    // the contrast of the sheet's text on its own background, by the WCAG formula: 4.5 at least
    const ratio = await page.locator('.wd-line-pop').evaluate(e => {
      const rgb = c => c.match(/[\d.]+/g).slice(0, 3).map(Number);
      const lum = c => { const [r, g, b] = rgb(c).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
                         return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
      const a = lum(getComputedStyle(e).backgroundColor), b = lum(getComputedStyle(e).color);
      return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    });
    check(ratio >= 4.5, `the sheet readable in the dark (contrast ${ratio.toFixed(1)})`);
    await shot(page, 'translit-dark-sheet');
    await ctx.close();
  });

  await part('g) the line\'s controls, one group, on every form', async () => {
    const FORMS = [['desk', 1280], ['narrow', 700], ['phone', 390], ['phone', 320]];
    for (const direction of ['production', 'comprehension']) {
      await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction}});
      for (const dark of [false, true]) {
        for (const [kind, w] of FORMS) {
          const label = `${kind} ${w} ${dark ? 'dark' : 'light'} ${direction}`;
          const ctx = await ctxOf(browser, B, kind, dark);
          const page = await study(ctx, 'fa ' + label);
          await page.setViewportSize({width: w, height: kind === 'phone' ? 700 : 900});
          await page.waitForTimeout(200);
          let g = await lineControls(page);
          check(g.ok, `${label}: the label whole, the line's controls one group ` + (g.ok ? JSON.stringify(g.said.buttons.map(b => [b.t, b.h])) : '-- ' + g.why.join('; ')));
          await shot(page, `line-ctl-${kind}${w}-${dark ? 'dark' : 'light'}-${direction}`);
          await ctx.close();
        }
      }
    }
    await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production'}});
  });

  await part('d) once answered: the whole line, word by word', async () => {
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await study(ctx, 'fa answer');
    await page.locator('#study-stage .ex-blank').first().click();
    await page.waitForSelector('#study-stage .ex-cloud .ex-cloud-pick');
    const picks = page.locator('#study-stage .ex-cloud .ex-cloud-pick');
    const texts = (await picks.allTextContents()).map(x => x.trim());
    await picks.nth(Math.max(0, texts.indexOf('احساس'))).click();
    await page.locator('#btn-check').click();
    await until(async () => (await words(page)).includes('ehsās'), 10000, 'the answered word in the line');
    check(JSON.stringify(await words(page)) === JSON.stringify(['bā', 'in', 'kār', 'ehsās', 'mi-konam', 'kenārat', 'hastam.']),
          'the whole line: ' + (await words(page)).join(' '));
    check(await page.locator(`${LINE} .wd-lw-more`).count() === 1, 'kenārat still opens its sheet');
    for (const w of [1280, 320]) {
      await page.setViewportSize({width: w, height: 800});
      await page.waitForTimeout(200);
      const g = await lineControls(page);
      check(g.ok, `answered, ${w} px: still one group, the label whole ` + (g.ok ? '' : '-- ' + g.why.join('; ')));
      await shot(page, `line-ctl-answered-${w}`);
    }
    await ctx.close();
  });

  await part('e) Italian: no line, no switch', async () => {
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'it');
    await page.goto(`${B}/words/it-en/study`);
    await until(() => cur(page), 10000, 'the first exercise');
    check(await page.locator('#study-stage [data-wd-line]').count() === 0, 'no line drawn word by word');
    check(await page.locator('#study-stage .wd-sound-switch').count() === 0, 'no Written | Spoken');
    await ctx.close();
  });

  await part('f) nothing went wrong', async () => {
    check(!env.errors.length, 'no page error: ' + env.errors.join(' | '));
    check(await env.configSame(), "the checkout's config/ as it was");
  });
} finally {
  if (browser) await browser.close();
  await env.close();
}
if (failed.length) {
  console.log(`\n${failed.length} failed:\n  ` + failed.join('\n  '));
  Deno.exit(1);
}
console.log(`\nall ${counter.passed} checks passed`);
