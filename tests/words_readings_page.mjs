// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_readings_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE TRANSLITERATION LINE READS MORE WORDS (a0.8.3, the owner's answers of 2026-12-11, workstream A), DRIVEN on the
// real hub over tests/words_readings_harness.py's tree.  Each part fails on the page before it:
//
//  a) the study page, on a computer and at a phone's width: a Persian sentence's line reads a word by the pack's
//     reading (besyār), and the word nobody reads (زیبا) by its letters, drawn as a guess whose sheet says so --
//     never "…" (a0.8.7: the Words line is the sound line of books and videos, a8417b4a, and that line reads a word
//     no source has by its letters, glosssound RULE_LETTERS_FOR_A_GAP); the answer's gap stays its own; Hide
//     transliterations still hides the whole line
//  b) the pair's page of the Persian pack: how many of its sentences have such a word, what the line does with it, and nothing of an analyzer
//     (it reads no Persian sound); of the Arabic pack built without the analyzer: the same, and the way to the
//     analyzer (Settings → Linguistic analysis), which the link opens
//  c) nothing went wrong: no page error, the checkout's config/ as it was
import { until, check, failed, done } from './lib/check.mjs';
import { hubUp, browserUp, ctxOf, shot, cur } from './lib/words_f_common.mjs';

const env = await hubUp('parseh-wread-', 'tests/words_readings_harness.py');
const {B} = env;
let browser;
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed(name + ': ' + e.message); }
}

try {
  browser = await browserUp();
  await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production'}});

  for (const kind of ['desk', 'phone']) {
    await part(`a) ${kind}: the line reads the pack's reading, and the word nobody reads by its letters, a guess`, async () => {
      const ctx = await ctxOf(browser, B, kind);
      const page = await ctx.newPage();
      env.watch(page, 'fa study ' + kind);
      await page.goto(`${B}/words/fa-en/study`);
      await until(() => cur(page), 'the first exercise', {ms: 10000});
      const r = await cur(page);
      check(r.form === 1, `${kind}: a new word is a bank cloze (form ${r.form})`);
      const tl = page.locator('#study-stage .ex-said.ex-card-transliteration');
      await tl.locator('[data-wd-guess]').first().waitFor({timeout: 10000});
      const line = (await tl.textContent()).trim();
      check(line === '___ man besyār dar xāne zibā xāb ast.', `${kind}: the line, word for word under the sentence: ${line}`);
      check(await tl.locator('[data-wd-unread]').count() === 0, `${kind}: no "…" left for a word its letters read`);
      const guess = tl.locator('[data-wd-guess]');
      check(await guess.count() === 1, `${kind}: one word drawn as a guess`);
      check((await guess.first().textContent()) === 'zibā', `${kind}: the guess is زیبا's letters, zibā`);
      check(/^zibā: a guess/.test(await guess.first().getAttribute('aria-label') || ''), `${kind}: it says it is a guess`);
      if (kind === 'desk') await guess.first().hover(); else await guess.first().tap();
      const why = await until(() => page.locator('[data-wd-lp-guess]').textContent().catch(() => ''), 'the sheet', {ms: 5000});
      check(why === 'A guess: read by its letters alone: no source has this word', `${kind}: the sheet says why: ${why}`);
      await page.keyboard.press('Escape');
      check(!/___/.test(await guess.first().textContent()), `${kind}: the answer's gap is another sign`);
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
    check(faText === '1 of the pack’s 1 sentence has a word no source reads: the transliteration line reads it by its letters and marks it as a guess, and shows “…” only where the letters cannot be read at all.',
          'Persian: the count, and nothing of an analyzer: ' + faText);
    await page.goto(`${B}/words/ar-en/`);
    const ar = page.locator('[data-pack-unread]');
    await ar.waitFor({timeout: 10000});
    const arText = (await ar.textContent()).trim();
    check(/^1 of the pack’s 1 sentence has a word no source reads: the transliteration line reads it by its letters and marks it as a guess, and shows “…” only where the letters cannot be read at all\. Installing the analyzer \(Settings → Linguistic analysis\) and building the pack again reads more of them\.$/.test(arText),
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
done();
