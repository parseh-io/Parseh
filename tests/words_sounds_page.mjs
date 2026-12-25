// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_sounds_page.mjs
//      WORDS_SHOTS=<dir> saves the pictures
//
// A LIST OF SOUNDS ON THE WORDS PAGES (a0.8.5, more Persian sounds), DRIVEN on the real hub over
// tests/words_sounds_harness.py's tree: the sentence «با ادوارد احساس می‌کنم کنارت هستم.», احساس asked; ادوارد is in no
// dictionary and KaamelDict says edvārd; مهر is in the dictionary with a meaning and no sound, KaamelDict says mehr.
// The mark is ONE, the readers' own: "sound from KaamelDict", upright, outlined, never italic.
//
//  a) the line: ادوارد read edvārd from the list, its sheet saying whose; the tapped word's cloud: ادوارد, edvārd,
//     the mark, "no meaning: not in Parseh's dictionary"
//  b) once answered, a tap on ادوارد opens the readers' dictionary door: the same sound, the same mark, no meaning
//  c) the Words list: مهر's Sound column says mehr with the mark; the word's page "In the dictionary": mehr, the mark
//  d) a computer (1280, light and dark), a narrow window (700) and a phone (390), the cloud inside the screen
//  e) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until } from './lib/words_f_common.mjs';

const env = await hubUp('parseh-wsnd-', 'tests/words_sounds_harness.py');
const {B} = env;
const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
let browser;
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}
const MARK = el => el ? (() => {
  const m = el.querySelector('.p-src');
  if (!m) return null;
  const s = getComputedStyle(m);
  return {text: m.textContent, italic: s.fontStyle, border: s.borderTopStyle, px: parseFloat(s.fontSize)};
})() : null;
async function study(ctx, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/fa-en/study`);
  await until(() => cur(page), 10000, 'the first exercise');
  await page.locator('#study-stage .ex-card-transliteration[data-wd-line]').waitFor({timeout: 10000});
  return page;
}
const cloud = page => page.locator('[data-wd-cloud]');
async function tap(page, text, phone) {
  await page.keyboard.press('Escape').catch(() => {});
  const w = page.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: text}).first();
  await (phone ? w.tap() : w.click());
  await until(() => cloud(page).count(), 5000, 'the cloud of ' + text);
  await page.waitForTimeout(250);
}
async function inside(page) {
  return await cloud(page).evaluate(c => { const r = c.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth + 0.5; });
}

try {
  browser = await browserUp();
  for (const [kind, dark] of [['desk', false], ['desk', true], ['narrow', false], ['phone', false], ['phone', true]]) {
    const tag = `${kind}-${dark ? 'dark' : 'light'}`, phone = kind === 'phone';
    await part(`a) ${tag}: the line and the tapped word's cloud`, async () => {
      const ctx = await ctxOf(browser, B, kind, dark);
      const page = await study(ctx, tag);
      const lw = await page.locator('#study-stage .ex-card-transliteration .wd-lw').allTextContents();
      check(lw.map(x => x.trim()).includes('edvārd'), `${tag}: the line reads ادوارد edvārd: ${lw.join(' ')}`);
      await tap(page, 'ادوارد', phone);
      const c = await cloud(page).evaluate(c => {
        const b = c.querySelector('[data-wd-cloud-listed]');
        const m = b && b.querySelector('.p-src'), s = m && getComputedStyle(m);
        return b && {word: b.querySelector('.wd-cloud-word').textContent, sound: b.querySelector('.wd-cloud-sound').firstChild.textContent.trim(),
                     mark: m && m.textContent, italic: s && s.fontStyle, border: s && s.borderTopStyle, px: s && parseFloat(s.fontSize),
                     none: b.querySelector('.wd-cloud-nomean').textContent};
      });
      check(c && c.word === 'ادوارد' && c.sound === 'edvārd', `${tag}: the cloud says ادوارد edvārd: ` + JSON.stringify(c));
      check(c && c.mark === 'sound from KaamelDict' && c.italic === 'normal' && c.border === 'solid' && c.px >= 11.4,
            `${tag}: the one mark, upright and outlined, at least 11.5 px`);
      check(c && /^no meaning: not in Parseh.s dictionary$/.test(c.none), `${tag}: and no meaning`);
      check(await inside(page), `${tag}: the cloud inside the screen`);
      await shot(page, `cloud-${tag}`);
      await ctx.close();
    });
  }

  await part('b) once answered: the readers\' dictionary door', async () => {
    // (the pair's one new word: answered once, then the same page drawn light and dark)
    const ctx = await ctxOf(browser, B, 'desk', false);
    const page = await study(ctx, 'answered');
    await page.locator('#study-stage .ex-blank').first().click();
    await page.waitForSelector('#study-stage .ex-cloud .ex-cloud-pick');
    const picks = page.locator('#study-stage .ex-cloud .ex-cloud-pick');
    const texts = (await picks.allTextContents()).map(x => x.trim());
    await picks.nth(Math.max(0, texts.indexOf('احساس'))).click();
    await page.locator('#btn-check').click();
    await page.waitForTimeout(600);
    for (const dark of [false, true]) {
      const tag = dark ? 'dark' : 'light';
      await page.emulateMedia({colorScheme: dark ? 'dark' : 'light'});
      await tap(page, 'ادوارد', false);
      await until(() => cloud(page).locator('[data-wd-dict-listed], [data-wd-cloud-listed]').count(), 8000, 'the listed entry after the answer');
      const d = await cloud(page).evaluate(c => {
        const b = c.querySelector('[data-wd-dict-listed]') || c.querySelector('[data-wd-cloud-listed]');
        const m = b.querySelector('.p-src');
        return {door: !!c.querySelector('[data-wd-dict-listed]'), sound: b.querySelector('.wd-cloud-sound').firstChild.textContent.trim(),
                mark: m && m.textContent, italic: m && getComputedStyle(m).fontStyle, text: b.textContent,
                gap: m && parseFloat(getComputedStyle(m).marginInlineStart),
                src: (c.querySelector('[data-wd-dict-src]') || {}).textContent || ''};
      });
      check(d.sound === 'edvārd' && d.mark === 'sound from KaamelDict' && d.italic === 'normal',
            `answered (${tag}): ادوارد edvārd with the one mark` + (d.door ? ', in the readers\' door' : ', in the cloud') + ': ' + JSON.stringify(d));
      check(/no meaning/.test(d.text), `answered (${tag}): no meaning`);
      check(d.gap >= 4, `answered (${tag}): a gap between the sound and the mark (${d.gap} px)`);
      check(!d.door || /^Sounds from KaamelDict/.test(d.src), `answered (${tag}): the block credits the list, not "a dictionary": ${d.src}`);
      await shot(page, `answered-${tag}`);
    }
    await ctx.close();
  });

  await part('c) the Words list\'s Sound column and "In the dictionary"', async () => {
    for (const [kind, dark] of [['desk', false], ['desk', true], ['phone', false]]) {
      const tag = `${kind}-${dark ? 'dark' : 'light'}`;
      const ctx = await ctxOf(browser, B, kind, dark);
      const page = await ctx.newPage();
      env.watch(page, 'list ' + tag);
      await page.goto(`${B}/words/fa-en/list`);
      await page.waitForSelector('[data-wl-table] tbody tr, .wl-one', {timeout: 15000});
      await until(() => page.evaluate(() => !!document.querySelector('.p-src')), 10000, 'a sound with the mark in the list');
      const row = await page.evaluate(() => {
        const m = document.querySelector('.p-src'), cell = m.parentElement, s = getComputedStyle(m);
        return {cell: cell.firstChild.textContent.trim(), mark: m.textContent, italic: s.fontStyle, border: s.borderTopStyle};
      });
      check(row.cell === 'mehr' && row.mark === 'sound from KaamelDict' && row.italic === 'normal' && row.border === 'solid',
            `list (${tag}): مهر said mehr, the one mark, upright: ` + JSON.stringify(row));
      await shot(page, `list-${tag}`);
      await page.goto(`${B}/words/fa-en/word/${encodeURIComponent('مهر')}`);
      await page.waitForSelector('[data-wd-dicts]', {timeout: 15000});
      const e = await page.evaluate(() => {
        const s = document.querySelector('.wd-dent-sound'), m = s && s.parentElement.querySelector('.p-src');
        return {sound: s && s.textContent, mark: m && m.textContent, italic: m && getComputedStyle(m).fontStyle};
      });
      check(e.sound === 'mehr' && e.mark === 'sound from KaamelDict' && e.italic === 'normal',
            `"In the dictionary" (${tag}): mehr with the one mark: ` + JSON.stringify(e));
      await shot(page, `dictionary-${tag}`);
      await ctx.close();
    }
  });

  await part('e) nothing went wrong', async () => {
    check(!env.errors.length, 'no page error, no refused request' + (env.errors.length ? ':\n    ' + env.errors.slice(0, 8).join('\n    ') : ''));
    check(await env.configSame(), "the checkout's config/ as it was");
  });
} finally {
  if (browser) await browser.close();
  await env.close();
}
if (failed.length) { console.log(`\n${failed.length} FAILED:\n  ` + failed.join('\n  ')); Deno.exit(1); }
console.log(`\nall ${counter.passed} checks passed`);
