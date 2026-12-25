// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_filter.mjs
//      BROWSER=webkit for Safari's engine; WORDS_SHOTS=<dir> saves the screenshots
//
// WHAT TO STUDY: A TOPIC AND ITS LEVELS CHOSEN TOGETHER, IN ONE PLACE (a0.8.5, the seven points, point 5; before it,
// a0.8.1's workstream 10: levels ticked several at once inside a topic, a video's own sentences as the questions),
// DRIVEN on the real hub over tests/words_f_fixture.py's Spanish pack (levels 1-3, "food", the video "Mi vídeo"):
//
//  a) the pair's page: the Study card says what Study studies, "Studying: Every topic, every level: 36 words, 36
//     new." with Change…; the Levels card says the levels (no checkbox, no Topic select, no Study these) and offers
//     "Choose what to study…"; a topic's row offers Study…, which opens the chooser on that topic
//  b) the chooser: every topic a row with its counts, the chosen row's levels each with its words; food's are 8, 8, 6;
//     levels 1 and 3 pressed: "food, levels 1 and 3: 14 words, 14 new."; the video's row offers "Only sentences from
//     this video"; a computer draws a table (every row's cells), a phone the chosen row's levels only, a finger's
//     height, inside the screen at 390 and 320 px
//  c) chosen (Mi vídeo, levels 2 and 3, only its sentences): kept in the pair (pair.json, which sync carries), said on
//     the pair's page and over the exercise, and every word asked is of those levels and from the video's chunks
//  d) the choice is the pair's: another page, a reload, another context say it
//  e) a crossing that runs out says so and offers the nearest widening; pressed, the page studies it
//  f) an old link (?topic=food&levels=1) becomes the choice, and the address loses its filter
//  g) nothing went wrong: no page error, the checkout's config/ as it was
import { assert, eq, counter, ENGINE, hubUp, browserUp, ctxOf, shot, cur, until } from './lib/words_f_common.mjs';

// the fixture's words and their levels (tests/words_f_fixture.py word_of)
const SYL = ['ma', 'pe', 'lo', 'si', 'ru', 'ta', 'no', 've'];
const word_levels = {};
for (let i = 1; i <= 36; i++) word_levels[SYL[Math.floor((i - 1) / 8) % 8] + SYL[(i - 1) % 8] + (i <= 8 ? '' : SYL[Math.floor((i - 1) / 8)])] = 1 + Math.floor((i - 1) / 12);

const env = await hubUp('parseh-wfilter-');
const {B, TMP} = env;
let browser, failure;
const pairJson = async () => JSON.parse(await Deno.readTextFile(`${TMP}/words/es-en/pair.json`).catch(() => '{}'));
const reset = () => env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {study_choice: null}});

async function pairPage(ctx, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/es-en/`);
  await page.waitForSelector('[data-levels] li');
  await page.waitForSelector('[data-wd-choice-line] [data-wd-choice-said]');
  return page;
}
const lineOf = page => page.locator('[data-wd-choice-line] [data-wd-choice-said]').textContent();
const chSaid = page => page.locator('[data-wd-ch-said]').textContent();
async function press(page, loc, touch) { await loc.scrollIntoViewIfNeeded(); await (touch ? loc.tap() : loc.click()); }
const rowSel = t => `[data-wd-what] .wd-wt-row[data-topic="${t}"]`;
async function openChooser(page, touch, from = '[data-wd-choice-line] [data-wd-choose]') {
  await press(page, page.locator(from).first(), touch);
  await page.waitForSelector('[data-wd-what] .wd-wt-row[data-topic=""]');
}
// the sheet inside the screen, nothing wider than it
const inside = page => page.evaluate(() => {
  const s = document.querySelector('.wd-sheet').getBoundingClientRect();
  return {ok: s.left >= -0.5 && s.right <= innerWidth + 0.5 && document.scrollingElement.scrollWidth <= innerWidth + 1,
          l: Math.round(s.left), r: Math.round(s.right), w: innerWidth};
});

try {
  browser = await browserUp();
  const kinds = ENGINE === 'webkit' ? ['phone', 'tablet'] : ['desk', 'phone', 'tablet'];
  for (const kind of kinds) {
    const touch = kind !== 'desk';
    for (const dark of [false, true]) {
      if (dark && kind === 'tablet') continue;
      const tag = `${kind}${dark ? '-dark' : ''}`;
      await reset();
      const ctx = await ctxOf(browser, B, kind, dark);
      let page = await pairPage(ctx, 'pair ' + tag);

      console.log(`a)  ${tag}: the pair's page says what Study studies`);
      eq(await lineOf(page), 'Studying: Every topic, every level: 36 words, 36 new.', `${tag}: Every topic, every level, with its count`);
      eq(await page.locator('[data-levels] input[type=checkbox]').count(), 0, `${tag}: the Levels card chooses nothing of its own`);
      eq(await page.locator('select[data-topic], [data-range]').count(), 0, `${tag}: no Topic select, no Study these`);
      eq(await page.locator('[data-levels] .wd-rname').allTextContents(), ['Level 1', 'Level 2', 'Level 3'], `${tag}: the levels said`);
      assert(await page.locator('[data-wd-levels-card] [data-wd-choose]').isVisible(), `${tag}: Choose what to study… under them`);

      console.log(`b)  ${tag}: the chooser`);
      await openChooser(page, touch);
      eq((await page.locator('.wd-sheet h2').textContent()).trim(), 'What to study', `${tag}: one sheet, What to study`);
      const names = await page.locator('[data-wd-what] .wd-wt-row[data-topic] .wd-wt-name').allTextContents();
      assert(names[0] === 'Every topic' && names.includes('food') && names.includes('Mi vídeo'), `${tag}: every topic a row (${names.join(', ')})`);
      await press(page, page.locator(rowSel('food') + ' .wd-wt-topic'), touch);
      const cells = await page.locator(rowSel('food') + ' .wd-wt-cell[data-level]:not([data-level=""]) small').allTextContents();
      eq(cells, ['8', '8', '6'], `${tag}: food's levels, each with its words`);
      for (const n of [1, 3]) await press(page, page.locator(rowSel('food') + ` .wd-wt-cell[data-level="${n}"]`), touch);
      eq(await chSaid(page), 'food, levels 1 and 3: 14 words, 14 new.', `${tag}: the crossing said with its count`);
      eq(await page.locator(rowSel('food') + ' .wd-wt-cell[aria-pressed=true]').count(), 2, `${tag}: the two levels pressed`);
      const geo = await page.evaluate(() => {
        const vis = s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length);
        const other = vis('.wd-wt-row:not(.wd-on)[data-topic] .wd-wt-cell');
        const mine = vis('.wd-wt-row.wd-on .wd-wt-cell');
        return {other: other.length, mine: mine.length, h: Math.min(...mine.map(e => e.getBoundingClientRect().height))};
      });
      if (kind === 'desk') assert(geo.other > 0, `${tag}: a computer draws a table, every row's levels (${JSON.stringify(geo)})`);
      else assert(geo.other === 0 && geo.mine === 4 && geo.h >= 44,
                  `${tag}: a phone draws the chosen row's levels only, a finger's height (${JSON.stringify(geo)})`);
      const box = await inside(page);
      assert(box.ok, `${tag}: the sheet inside the screen (${JSON.stringify(box)})`);
      await shot(page, `choose-food-${tag}`);
      if (kind === 'phone') {
        await page.setViewportSize({width: 320, height: 640});
        await page.waitForTimeout(150);
        const b320 = await inside(page);
        assert(b320.ok, `${tag}: and at 320 px (${JSON.stringify(b320)})`);
        await shot(page, `choose-food-${tag}-320`);
        await page.setViewportSize({width: 390, height: 844});
      }
      // the video: its own sentences offered
      await press(page, page.locator(rowSel('video:v1') + ' .wd-wt-topic'), touch);
      eq(await page.locator('[data-wd-ch-only] span').textContent(), 'Only sentences from this video', `${tag}: the video offers its own sentences only`);
      eq(await page.locator('[data-wd-ch-only] input').isChecked(), false, `${tag}: off at first`);
      for (const n of [2, 3]) await press(page, page.locator(rowSel('video:v1') + ` .wd-wt-cell[data-level="${n}"]`), touch);
      await press(page, page.locator('[data-wd-ch-only] input'), touch);
      eq(await chSaid(page), 'Mi vídeo, levels 2 and 3: 10 words, 10 new.', `${tag}: the video's crossing said, only the words with a sentence there`);
      await shot(page, `choose-video-${tag}`);

      console.log(`c)  ${tag}: chosen`);
      await press(page, page.locator('[data-wd-ch-go]'), touch);
      await page.waitForSelector('[data-wd-what]', {state: 'detached'});
      await until(async () => /Mi vídeo, levels 2 and 3/.test(await lineOf(page).catch(() => '')), 8000, 'the line again');
      eq((await pairJson()).settings.study_choice, {topic: 'video:v1', levels: [2, 3], only: true}, `${tag}: kept in the pair (pair.json)`);
      await press(page, page.locator('[data-study]'), touch);
      await page.waitForURL(/\/study$/);
      await until(() => cur(page).catch(() => null), 10000, 'the first exercise');
      const line = (await page.locator('#study-filter [data-wd-choice-said]').textContent()).trim();
      eq(line, 'Studying: Mi vídeo, levels 2 and 3: 10 words, 10 new. Only its own sentences: 10 of its 20 words have none there and are not asked here.',
         `${tag}: the study page names the choice with its count`);
      assert(await page.locator('#study-filter [data-wd-choose]').isVisible(), `${tag}: with its Change…`);
      const r = await cur(page);
      assert(String(r.sentence || '').startsWith('chunk:v1:'), `${tag}: asked from the video's own sentence (${r.sentence})`);
      assert([2, 3].includes(word_levels[r.unit]), `${tag}: a word of level 2 or 3 (${r.unit})`);
      await shot(page, `choose-study-${tag}`);

      console.log(`d)  ${tag}: the pair's, everywhere`);
      page = await pairPage(ctx, 'pair again ' + tag);
      eq(await lineOf(page), line, `${tag}: another page says it, as the study page says it`);
      // a topic's own Study… opens the chooser on it
      await press(page, page.locator('[data-wd-tp-toggle]'), touch);
      await press(page, page.locator('[data-wd-topics-card] li[data-topic="food"] [data-wd-study-topic]'), touch);
      await page.waitForSelector(rowSel('food') + '.wd-on');
      eq(await chSaid(page), 'food, every level: 22 words, 22 new.', `${tag}: a topic's Study… opens the chooser on it, every level`);
      await page.keyboard.press('Escape');
      await page.waitForSelector('[data-wd-what]', {state: 'detached'});
      await ctx.close();
    }
  }

  // every word asked with the choice is one of the video's, of levels 2 and 3, with a chunk of it (the server's own next)
  await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {study_choice: {topic: 'video:v1', levels: [2, 3], only: true}}});
  const asked = new Set(), skip = [];
  for (let k = 0; k < 40; k++) {
    const r = (await env.api('/words/api/next', {code: 'es', gloss: 'en', skip, filter: {}})).json;
    if (r.state !== 'ok') break;
    asked.add(r.unit); skip.push(r.unit);
    assert(String(r.sentence).startsWith('chunk:v1:') && [2, 3].includes(word_levels[r.unit]),
           `${r.unit}: level ${word_levels[r.unit]}, from the video`);
  }
  eq(asked.size, 10, 'the ten words of levels 2-3 with a sentence of the video, and no other');

  console.log('e)  a crossing that runs out');
  {
    // food at level 3: its six words met once each, so none is new and none due now
    await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {study_choice: {topic: 'food', levels: [3]}}});
    for (const w of Object.keys(word_levels).filter(w => word_levels[w] === 3)) {
      await env.api('/words/api/answer', {code: 'es', gloss: 'en', unit: w, outcome: {form: 1, result: 'right'}});
    }
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'runs out');
    await page.goto(`${B}/words/es-en/study`);
    await page.waitForSelector('#study-done:not([hidden]) [data-wd-widen] button');
    eq(await page.locator('[data-wd-widen] p').first().textContent(), 'food, level 3 has nothing more to study now. Study wider?',
       'said, and the choice not left by itself');
    const offers = await page.locator('[data-wd-widen] button').allTextContents();
    assert(offers.length >= 1 && /^food, every level · /.test(offers[0]), 'the nearest widening first: ' + offers.join(' | '));
    await shot(page, 'choose-runs-out');
    await page.locator('[data-wd-widen] button').first().click();
    await until(() => cur(page).catch(() => null), 10000, 'an exercise of the wider choice');
    eq((await pairJson()).settings.study_choice, {topic: 'food', levels: [], only: false}, 'pressed: the wider choice is the pair\'s');
    await ctx.close();
  }

  console.log('f)  an old link');
  {
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'old link');
    await page.goto(`${B}/words/es-en/study?topic=food&levels=1`);
    await until(() => cur(page).catch(() => null), 10000, 'an exercise');
    eq((await pairJson()).settings.study_choice, {topic: 'food', levels: [1], only: false}, 'the link\'s topic and level are the choice');
    eq(new URL(page.url()).search, '', 'and the address keeps no filter of its own');
    assert(word_levels[(await cur(page)).unit] === 1, 'a word of level 1');
    await ctx.close();
  }

  eq(env.errors, [], 'no page error, no failed request');
  assert(await env.configSame(), 'the checkout\'s config/ is as it was');
} catch (e) {
  failure = e;
} finally {
  try { await browser?.close(); } catch (_) {}
  await env.close();
}
if (failure) {
  console.log(env.log.join('').split('\n').slice(-30).join('\n'));
  console.error(failure.message);
  Deno.exit(1);
}
console.log(`words_filter (${ENGINE}): ${counter.passed} passed`);
