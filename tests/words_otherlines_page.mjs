// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_otherlines_page.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE LINE IN HINDI, CHINESE AND JAPANESE ON THE PAGE (a0.8.5, the seven points, TODOs/PROMPT-a0.8.5-seven-line-hi-zh-ja.md,
// the page part), DRIVEN on the real hub over tests/words_otherlines_harness.py's tree:
//
//  a) every width (a computer 1280 and 700 px, a phone 390 and 320 px), light and dark, each language: the line drawn
//     word by word (Hindi kampyūṭar a guess, in the line's italic; Chinese péngyou, zhèr, yīhuìr; Japanese スペインご,
//     さんにん, 一 left as written), every word whole on its row, nothing wider than the screen, the line's controls
//     one group, no note under the line (Arabic's only)
//  b) the sheets: the Hindi guess says "A guess: read by its letters"; Chinese 的's says its other readings
//  c) a kana word in the guess's look (no Japanese word is a guess today): its face slanted, kept for the reader
//  d) nothing went wrong: no page error, the checkout's config/ as it was
import { counter, hubUp, browserUp, ctxOf, shot, cur, until } from './lib/words_f_common.mjs';
import { lineControls } from './lib/words_line_geom.mjs';
const env = await hubUp('parseh-wol-', 'tests/words_otherlines_harness.py');
const {B} = env;
const failed = [];
const check = (v, m) => { if (v) { counter.passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
let browser;
async function part(name, f) {
  console.log(name);
  try { await f(); } catch (e) { failed.push(name + ': ' + e.message); console.log('  FAIL', e.message); }
}
const LANGS = {
  hi: {line: '#study-stage .ex-card-transliteration', has: ['merā', 'kampyūṭar', 'kartā'], guess: 'kampyūṭar'},
  zh: {line: '#study-stage .ex-card-transliteration', has: ['péngyou', 'zhèr', 'yīhuìr']},
  ja: {line: '#study-stage .ex-said-reading', has: ['スペインご', 'さんにん', '一']},
};
const look = (page, line) => page.evaluate(line => {
  const l = document.querySelector(line);
  return {words: l ? [...l.querySelectorAll('.wd-lw')].map(w => w.textContent) : [],
          guessed: l ? [...l.querySelectorAll('.wd-lw-guessed')].map(g => g.textContent) : [],
          broken: l ? [...l.querySelectorAll('.wd-lw')].filter(w => w.getClientRects().length > 1).map(w => w.textContent) : [],
          note: !!document.querySelector('#study-stage [data-wd-line-note]'),
          overflow: document.documentElement.scrollWidth > innerWidth + 1};
}, line);
try {
  browser = await browserUp();
  for (const [code, L] of Object.entries(LANGS)) {
    for (const [kind, w] of [['desk', 1280], ['narrow', 700], ['phone', 390], ['phone', 320]]) {
      for (const dark of [false, true]) {
        const tag = `${code} ${w}-${dark ? 'dark' : 'light'}`;
        await part(`a, b) ${tag}`, async () => {
          const ctx = await ctxOf(browser, B, kind, dark);
          const page = await ctx.newPage();
          env.watch(page, tag);
          if (w === 320) await page.setViewportSize({width: 320, height: 700});
          await page.goto(`${B}/words/${code}-en/study`);
          await until(() => cur(page), 10000, 'the first exercise');
          await page.locator(`${L.line}[data-wd-line]`).waitFor({timeout: 10000});
          const g = await look(page, L.line);
          console.log('  RAW ' + JSON.stringify(g));
          check(L.has.every(t => g.words.some(x => x.replace(/[.,。、]$/, '') === t)), tag + ': the line word by word: ' + L.has.join(', '));
          if (L.guess) check(g.guessed.includes(L.guess), tag + ': the guess in the line\'s italic');
          else check(!g.guessed.length, tag + ': no guess drawn');
          check(!g.broken.length, tag + ': every word whole on its row (broken: ' + g.broken.join(', ') + ')');
          check(!g.overflow, tag + ': nothing wider than the screen');
          check(!g.note, tag + ': no note under the line (Arabic\'s only)');
          const hasSwitch = await page.locator('#study-stage :is(.ex-translit-switch, .wd-sound-switch)').count();
          console.log('  RAW the card\'s Hide or Written | Spoken switch: ' + hasSwitch);
          if (code === 'ja') check(await page.locator('#study-stage .ex-head .wd-line-ctl .wd-sound-switch').count() === 1,
            tag + ': Japanese\'s Written | Spoken in the card\'s head, in the one group');
          const ctl = hasSwitch ? await lineControls(page) : {ok: true, why: []};
          check(ctl.ok, tag + ': the line\'s controls one group ' + (ctl.ok ? '' : '-- ' + ctl.why.join('; ')));
          await shot(page, `ol-${code}-${w}-${dark ? 'dark' : 'light'}`);
          if (!dark && (code === 'hi' || code === 'zh')) {
            const word = code === 'hi' ? 'kampyūṭar' : 'de';
            const s = page.locator(`${L.line} .wd-lw-more`, {hasText: word}).first();
            if (kind === 'phone') await s.tap(); else await s.hover();
            const t = await until(() => page.locator('.wd-line-pop').textContent().catch(() => ''), 5000, 'the sheet of ' + word);
            console.log('  RAW sheet: ' + JSON.stringify(t));
            await shot(page, `ol-${code}-${w}-sheet`);
            check(code === 'hi' ? /A guess: read by its letters/.test(t) : /Also read|other/i.test(t) && /dì|dí/.test(t),
                  tag + ': the sheet of ' + word);
            await page.keyboard.press('Escape').catch(() => {});
          }
          if (code === 'ja' && w === 1280 && !dark) {
            const k = await page.evaluate(line => {
              const s = [...document.querySelectorAll(line + ' .wd-lw')].find(x => x.textContent === 'スペインご');
              const plain = s.getBoundingClientRect().width;
              s.classList.add('wd-lw-guessed');
              const cs = getComputedStyle(s);
              return {style: cs.fontStyle, family: cs.fontFamily, plain, slanted: s.getBoundingClientRect().width};
            }, L.line);
            console.log('  RAW kana in the guess\'s look: ' + JSON.stringify(k));
            check(k.style === 'italic', tag + ': a kana word in the guess\'s look is italic (see the picture)');
            await page.locator(`${L.line}`).screenshot({path: `${Deno.env.get('WORDS_SHOTS') || '/dev/null'}/kana-guess-look.png`}).catch(() => {});
          }
          await ctx.close();
        });
      }
    }
  }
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
