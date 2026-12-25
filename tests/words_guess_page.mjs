// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_guess_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE SEVEN POINTS, PART C (a0.8.5, TODOs/PROMPT-a0.8.5-seven-line-ezafe-pos.md), DRIVEN on the real hub over
// tests/words_guess_harness.py's tree: «با این کار احساس می‌کنم کنارت هستم.», احساس asked as a noun (it is a verb too).
//
//  a) a guessed sound, every width (a computer 1280 and 700 px, a phone 390 and 320 px), light and dark: kār-e's -e
//     alone drawn as a guess (the line's italic, in its colour: still text, contrast 4.5 or more), kār as usual; the
//     word's sheet says "A guess:" and why; the line's controls (Hide transliterations, Written | Spoken) one group
//  b) the card says the part of speech, "noun", beside what is asked, inside the card at 320 px
//  c) the word's page says it on the schedule's rows: feeling noun, sense verb
//  d) the pair page: the share of words the line cannot read, beside the sentences (4.6 %, 46 of 1,000)
//  e) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until, fileOf } from './lib/words_f_common.mjs';
import { lineControls } from './lib/words_line_geom.mjs';
const env = await hubUp('parseh-wgu-', 'tests/words_guess_harness.py');
const {B} = env;
const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
let browser;
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}
const LINE = '#study-stage .ex-card-transliteration';
const look = page => page.evaluate(line => {
  const g = document.querySelector(line + ' .wd-lw-guessed');
  if (!g) return null;
  const rgb = c => { const v = (c.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
    return /^color\(srgb/.test(c) ? v.map(x => x * 255) : v; };
  const lum = c => { const v = rgb(c).map(x => x / 255).map(x => x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
  let bg = 'rgb(255, 255, 255)';
  for (let x = g; x; x = x.parentElement) {
    const b = getComputedStyle(x).backgroundColor;
    if (b && !/rgba\(.*, 0\)|transparent/.test(b)) { bg = b; break; }
  }
  const L1 = lum(getComputedStyle(g).color), L2 = lum(bg);
  const pos = document.querySelector('#study-stage [data-wd-pos]');
  const card = document.querySelector('#study-stage .exercise');
  const pr = pos && pos.getBoundingClientRect(), cr = card && card.getBoundingClientRect();
  return {text: g.textContent, word: g.parentElement.textContent, italic: getComputedStyle(g).fontStyle,
          wordItalic: getComputedStyle(g.parentElement).fontStyle,
          ratio: Math.round((Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05) * 100) / 100,
          pos: pos ? pos.textContent : null,
          posInside: !!(pr && cr && pr.left >= cr.left - 0.5 && pr.right <= cr.right + 0.5 && pr.width > 0),
          overflow: document.documentElement.scrollWidth > innerWidth + 1};
}, LINE);
try {
  browser = await browserUp();

  for (const [kind, w] of [['desk', 1280], ['narrow', 700], ['phone', 390], ['phone', 320]]) {
    for (const dark of [false, true]) {
      const tag = `${w}-${dark ? 'dark' : 'light'}`;
      await part(`a, b) ${tag}`, async () => {
        const ctx = await ctxOf(browser, B, kind, dark);
        const page = await ctx.newPage();
        env.watch(page, tag);
        if (w === 320) await page.setViewportSize({width: 320, height: 700});
        await page.goto(`${B}/words/fa-en/study`);
        await until(() => cur(page), 10000, 'the first exercise');
        await page.locator(`${LINE}[data-wd-line]`).waitFor({timeout: 10000});
        const g = await look(page);
        console.log('  RAW ' + JSON.stringify(g));
        check(g && g.text === '-e' && g.word === 'kār-e', tag + ': only the ezafe of kār-e is drawn as a guess');
        check(g && g.italic === 'italic' && g.wordItalic !== 'italic', tag + ': in the line\'s italic, its word upright');
        check(g && g.ratio >= 4.5, tag + ': still text (contrast ' + (g && g.ratio) + ')');
        check(g && g.pos === 'noun' && g.posInside, tag + ': the card says "noun", inside the card');
        check(g && !g.overflow, tag + ': nothing wider than the screen');
        const ctl = await lineControls(page);
        check(ctl.ok, tag + ': the line\'s controls one group, the label whole ' + (ctl.ok ? '' : '-- ' + ctl.why.join('; ')));
        await shot(page, `guess-${tag}`);
        const kar = page.locator(`${LINE} [data-wd-guess]`).first();
        if (kind === 'desk' || kind === 'narrow') await kar.hover(); else await kar.tap();
        const why = await until(() => page.locator('[data-wd-lp-guess]').textContent().catch(() => ''), 5000, 'the sheet');
        console.log('  RAW sheet: ' + JSON.stringify(why));
        check(/^A guess: the ezafe is the parse/.test(why), tag + ': the sheet says why it is a guess');
        await shot(page, `guess-sheet-${tag}`);
        await ctx.close();
      });
    }
  }

  await part('c) the word\'s page', async () => {
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'word');
    // the noun's part answered once more (the split was made by part a's study page)
    const r = await env.api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}});
    console.log('  RAW next: ' + JSON.stringify(r.json && {unit: r.json.unit, pos_label: r.json.pos_label}));
    check(r.json && r.json.pos_label === 'noun', 'the study door says pos_label "noun" for ' + (r.json && r.json.unit));
    await env.api('/words/api/answer', {code: 'fa', gloss: 'en', unit: r.json.unit, reps: r.json.post.reps,
      outcome: {form: r.json.post.form, result: 'right', ref: r.json.post.ref, trans: r.json.post.trans}});
    await page.goto(`${B}/words/fa-en/word/${fileOf('احساس').replace(/\.json$/, '')}`);
    const rows = await page.locator('.wd-list li').evaluateAll(ls => ls.map(l => l.textContent));
    console.log('  RAW rows: ' + JSON.stringify(rows));
    check(rows.some(t => /^feeling noun: (?!new)/.test(t) && !/0 answers/.test(t)), 'feeling, a noun, keeps the schedule and its answers (the store rule)');
    check(rows.some(t => /^sens verb: new .* 0 answers/.test(t)), 'sense, a verb, starts as new');
    await shot(page, 'guess-word-page');
    await ctx.close();
  });

  await part('d) the pair page', async () => {
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'pair');
    await page.goto(`${B}/words/fa-en/`);
    const t = await until(() => page.locator('[data-pack-unread-words]').textContent().catch(() => ''), 10000, 'the share');
    console.log('  RAW share: ' + JSON.stringify(t));
    check(t === 'In words: 4.6 % of the pack’s words (46 of 1,000).', 'the share of words beside the sentences');
    await shot(page, 'guess-pair-page');
    await ctx.close();
  });

  await part('e) nothing went wrong', async () => {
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
