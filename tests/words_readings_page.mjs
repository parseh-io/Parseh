// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_readings_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE TRANSLITERATION LINE READS MORE WORDS (a0.8.3, the owner's answers of 2026-12-11, workstream A), DRIVEN on the
// real hub over tests/words_readings_harness.py's tree.  Each part fails on the page before it:
//
//  a) the study page, on a computer and at a phone's width: a Persian sentence's line reads a word by the pack's
//     reading (besyār), keeps one gap for the word nobody reads, distinct from the answer's gap, and the gap says
//     what it is on itself (its title); Hide transliterations still hides the whole line
//  b) the pair's page of the Persian pack: how many of its sentences keep such a word, and nothing of an analyzer
//     (it reads no Persian sound); of the Arabic pack built without the analyzer: the same, and the way to the
//     analyzer (Settings → Linguistic analysis), which the link opens
//  c) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until } from './lib/words_f_common.mjs';

const env = await hubUp('parseh-wread-', 'tests/words_readings_harness.py');
const {B} = env;
const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
const TITLE = 'A word not read: neither the dictionary nor the analyzer gives its own sound.';
let browser;
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}

try {
  browser = await browserUp();
  await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production'}});

  for (const kind of ['desk', 'phone']) {
    await part(`a) ${kind}: the line reads the pack's reading, and one titled gap for the word nobody reads`, async () => {
      const ctx = await ctxOf(browser, B, kind);
      const page = await ctx.newPage();
      env.watch(page, 'fa study ' + kind);
      await page.goto(`${B}/words/fa-en/study`);
      await until(() => cur(page), 10000, 'the first exercise');
      const r = await cur(page);
      check(r.form === 1, `${kind}: a new word is a bank cloze (form ${r.form})`);
      const tl = page.locator('#study-stage .ex-said.ex-card-transliteration');
      const line = (await tl.textContent()).trim();
      check(line === '___ man besyār dar xāne … xāb ast.', `${kind}: the line, word for word under the sentence: ${line}`);
      const signs = tl.locator('[data-wd-unread]');
      check(await signs.count() === 1, `${kind}: one sign for the one word nobody reads`);
      check(await signs.first().getAttribute('title') === TITLE, `${kind}: the sign says what it means, on itself`);
      check(await signs.first().textContent() === '…', `${kind}: the sign is the gap itself`);
      check(!/___/.test(await signs.first().textContent()), `${kind}: the answer's gap is another sign`);
      await page.locator('#study-stage .ex-translit-switch').click();
      check(!(await tl.isVisible()), `${kind}: Hide transliterations hides the line, gap and all`);
      await shot(page, `readings-${kind}`);
      await ctx.close();
    });
  }

  await part('b) the pair pages say how many sentences keep a gap, and the way to the analyzer for Arabic', async () => {
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'pair pages');
    await page.goto(`${B}/words/fa-en/`);
    const fa = page.locator('[data-pack-unread]');
    await fa.waitFor({timeout: 10000});
    const faText = (await fa.textContent()).trim();
    check(faText === '1 of the pack’s 1 sentence has a word the transliteration line cannot read: it shows … in its place.',
          'Persian: the count, and nothing of an analyzer: ' + faText);
    await page.goto(`${B}/words/ar-en/`);
    const ar = page.locator('[data-pack-unread]');
    await ar.waitFor({timeout: 10000});
    const arText = (await ar.textContent()).trim();
    check(/^1 of the pack’s 1 sentence has a word the transliteration line cannot read: it shows … in its place\. Installing the analyzer \(Settings → Linguistic analysis\) and building the pack again reads more of them\.$/.test(arText),
          'Arabic, built without the analyzer: the count and the way there: ' + arText);
    await ar.locator('a').click();
    await page.waitForURL(/\/settings\/analysis\/$/, {timeout: 10000});
    check(true, 'the link opens Settings → Linguistic analysis');
    await shot(page, 'readings-analysis');
    await ctx.close();
  });

  await part('c) nothing went wrong', async () => {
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
