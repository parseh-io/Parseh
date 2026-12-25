// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_arabic_line_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE ARABIC LINE ON THE PAGE (a0.8.5, the seven points, TODOs/PROMPT-a0.8.5-seven-line-arabic.md, the page part),
// DRIVEN on the real hub over tests/words_arabic_line_harness.py's tree: «كتبت رسالة طويلة إلى كريمو في المساء.»,
// a pack built without the analyzer.
//
//  a) every width (a computer 1280 and 700 px, a phone 390 and 320 px), light and dark: the sentence right to left,
//     its line left to right; the verb katabtu and the name karīmū drawn as guesses (the line's italic); the page
//     says ONCE, under the line, that Arabic is written without its short vowels; the note inside the card, the
//     line's controls one group, nothing wider than the screen; the next card of the same visit does not say it again
//  b) the sheets: the verb's says "A guess:" and its other persons, the name's "A guess: a name, read from its letters"
//  c) the analyzer's choices given to the sentence (`choose`): the word's sheet says its full form, and the page
//     says nothing of a line drawn without it
//  d) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until, run, PY } from './lib/words_f_common.mjs';
import { lineControls } from './lib/words_line_geom.mjs';
const env = await hubUp('parseh-wal-', 'tests/words_arabic_line_harness.py');
const {B} = env;
const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
let browser;
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}
const LINE = '#study-stage .ex-card-transliteration';
const NOTE = '#study-stage [data-wd-line-note]';
const look = page => page.evaluate(([line, note]) => {
  const l = document.querySelector(line), n = document.querySelector(note);
  const card = document.querySelector('#study-stage .exercise');
  const src = card && [...card.querySelectorAll('[dir="rtl"], [lang="ar"]')].find(x => /[\u0600-\u06ff]/.test(x.textContent));
  const cr = card && card.getBoundingClientRect(), nr = n && n.getBoundingClientRect();
  return {line: l && l.textContent.trim(), lineDir: l && getComputedStyle(l).direction,
          srcDir: src ? getComputedStyle(src).direction : null,
          guessed: l ? [...l.querySelectorAll('.wd-lw-guessed')].map(g => g.textContent) : [],
          note: n ? n.textContent : null, noteVisible: !!(n && n.getClientRects().length),
          noteInside: !!(nr && cr && nr.left >= cr.left - 0.5 && nr.right <= cr.right + 0.5 && nr.width > 0),
          noteAfterLine: !!(n && l && (l.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING)),
          overflow: document.documentElement.scrollWidth > innerWidth + 1,
          // a word of the line never broken inside itself (the 320 px picture: `fī l-` | `masāʾ.`): one box each
          broken: l ? [...l.querySelectorAll('.wd-lw')].filter(w => w.getClientRects().length > 1).map(w => w.textContent) : []};
}, [LINE, NOTE]);
const sheetOf = async (page, kind, word) => {
  const w = page.locator(`${LINE} .wd-lw-more`, {hasText: word}).first();
  if (kind === 'desk' || kind === 'narrow') await w.hover(); else await w.tap();
  const t = await until(() => page.locator('.wd-line-pop').textContent().catch(() => ''), 5000, 'the sheet of ' + word);
  await shot(page, `arline-sheet-${word}-${kind}`);
  await page.keyboard.press('Escape').catch(() => {});
  await page.mouse.move(1, 1).catch(() => {});
  return t;
};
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
        await page.goto(`${B}/words/ar-en/study`);
        await until(() => cur(page), 10000, 'the first exercise');
        await page.locator(`${LINE}[data-wd-line]`).waitFor({timeout: 10000});
        const g = await look(page);
        console.log('  RAW ' + JSON.stringify(g));
        check(g.srcDir === 'rtl' && g.lineDir === 'ltr', tag + ': the sentence right to left, its line left to right');
        check(g.guessed.some(t => /katab/.test(t)) && g.guessed.some(t => /karīmū/.test(t)),
              tag + ': the verb and the name drawn as guesses');
        check(g.noteVisible && /without its short vowels/.test(g.note || ''), tag + ': the page says how the line reads');
        check(g.noteInside && g.noteAfterLine, tag + ': under the line, inside the card');
        check(!g.overflow, tag + ': nothing wider than the screen');
        check(!g.broken.length, tag + ': every word of the line whole on its row (broken: ' + g.broken.join(', ') + ')');
        // the note reached by scrolling, not under the bottom bar (the reader's pictures: full-page shots draw the
        // fixed bar over it)
        const seen = await page.evaluate(sel => {
          const n = document.querySelector(sel);
          if (!n) return false;
          n.scrollIntoView({block: 'center'});
          const r = n.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
          const at = document.elementFromPoint(x, y), last = document.elementFromPoint(x, r.bottom - 2);
          return !!(at && n.contains(at) && last && n.contains(last));
        }, NOTE);
        check(seen, tag + ': the note reached by scrolling, nothing over it');
        await page.evaluate(() => scrollTo(0, 0));
        const ctl = await lineControls(page);
        check(ctl.ok, tag + ': the line\'s controls one group, the label whole ' + (ctl.ok ? '' : '-- ' + ctl.why.join('; ')));
        await shot(page, `arline-${tag}`);
        if (!dark) {
          const verb = await sheetOf(page, kind, 'katab');
          console.log('  RAW verb sheet: ' + JSON.stringify(verb));
          check(/A guess: nothing in the sentence says which person/.test(verb) && /Also read/.test(verb) && /katabat/.test(verb),
                tag + ': the verb\'s sheet says it is a guess and its other persons');
          const name = await sheetOf(page, kind, 'karīmū');
          console.log('  RAW name sheet: ' + JSON.stringify(name));
          check(/A guess: a name, read from its letters/.test(name), tag + ': the name\'s sheet says how it was read');
        }
        // the same visit, another card of the sentence: said once
        await page.reload();
        await until(() => cur(page), 10000, 'the exercise again');
        await page.locator(`${LINE}[data-wd-line]`).waitFor({timeout: 10000});
        const again = await look(page);
        check(!again.noteVisible, tag + ': said once a visit, not on the next card');
        await ctx.close();
      });
    }
  }

  await part('c) built with the analyzer', async () => {
    const r = await run(PY, ['tests/words_arabic_line_harness.py', 'choose', env.TMP]);
    check(!r.code, 'the analyzer\'s choices given to the sentence ' + (r.code ? r.err : ''));
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'chosen');
    await page.goto(`${B}/words/ar-en/study`);
    await until(() => cur(page), 10000, 'the exercise');
    await page.locator(`${LINE}[data-wd-line]`).waitFor({timeout: 10000});
    const g = await look(page);
    console.log('  RAW ' + JSON.stringify(g));
    check(!g.noteVisible, 'a line the analyzer chose: the page says nothing of a line drawn without it');
    const w = page.locator(`${LINE} .wd-lw-more`, {hasText: 'ṭawīla'}).first();
    await w.hover();
    const t = await until(() => page.locator('.wd-line-pop').textContent().catch(() => ''), 5000, 'the sheet of ṭawīla');
    console.log('  RAW full sheet: ' + JSON.stringify(t));
    check(/ṭawīlatun/.test(t), 'the word\'s sheet says its full form');
    await shot(page, 'arline-full-sheet');
    await ctx.close();
  });

  await part('d) nothing went wrong', async () => {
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
