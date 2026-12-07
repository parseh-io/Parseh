// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_filter.mjs
//      BROWSER=webkit for Safari's engine; WORDS_SHOTS=<dir> saves the screenshots
//
// A LEVEL INSIDE A TOPIC, LEVELS TICKED SEVERAL AT ONCE, A VIDEO'S OWN SENTENCES AS THE QUESTIONS (a0.8.1, workstream
// 10, lane F), DRIVEN on the real hub over tests/words_f_fixture.py's Spanish pack (levels 1-3, "food", the video
// "Mi vídeo"):
//
//  a) the pair's page: a box a level, none ticked, "No level ticked: every level is studied."; the topics' folded
//     menu right under it; two levels ticked: "Studying levels 1 and 3." and Study these carries levels=1,3
//  b) a topic chosen: each level's count is the topic's ("8 words in food"); the video's topic offers "Only sentences
//     from this video", off
//  c) Study these with the video, levels 2 and 3, only its sentences: the study page names it over the exercise
//     ("Studying: Mi vídeo · Levels 2 and 3. Only its own sentences: 10 of its 20 words have none there and are not
//     asked here.") and asks from the video's chunks; every word asked of those levels and the video
//  d) the choice is remembered on this device when the page is drawn again; light and dark, a phone and a tablet
//  e) nothing went wrong: no page error, the checkout's config/ as it was
import { assert, eq, counter, ENGINE, hubUp, browserUp, ctxOf, shot, cur, until } from './words_f_common.mjs';

// the fixture's words and their levels (tests/words_f_fixture.py word_of)
const SYL = ['ma', 'pe', 'lo', 'si', 'ru', 'ta', 'no', 've'];
const word_levels = {};
for (let i = 1; i <= 36; i++) word_levels[SYL[Math.floor((i - 1) / 8) % 8] + SYL[(i - 1) % 8] + (i <= 8 ? '' : SYL[Math.floor((i - 1) / 8)])] = 1 + Math.floor((i - 1) / 12);

const env = await hubUp('parseh-wfilter-');
const {B} = env;
let browser, failure;

async function pairPage(ctx, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/es-en/`);
  await page.waitForSelector('[data-levels] li');
  return page;
}
const said = page => page.locator('[data-wd-lv-said]').textContent();
const href = page => page.locator('[data-range]').getAttribute('href');

try {
  browser = await browserUp();
  const kinds = ENGINE === 'webkit' ? ['phone', 'tablet'] : ['desk', 'phone', 'tablet'];
  for (const kind of kinds) {
    const touch = kind !== 'desk';
    for (const dark of [false, true]) {
      if (dark && kind === 'tablet') continue;
      const tag = `${kind}${dark ? '-dark' : ''}`;
      const ctx = await ctxOf(browser, B, kind, dark);
      let page = await pairPage(ctx, 'pair ' + tag);
      console.log(`a)  ${tag}: the levels ticked`);
      const boxes = page.locator('[data-levels] input[type=checkbox]');
      eq(await boxes.count(), 3, `${tag}: a box a level`);
      eq(await boxes.evaluateAll(bs => bs.map(b => b.checked)), [false, false, false], `${tag}: none ticked`);
      eq(await said(page), 'No level ticked: every level is studied.', `${tag}: and it says what that means`);
      eq(await href(page), 'study', `${tag}: Study these takes every level`);
      eq(await page.evaluate(() => { const l = document.querySelector('[data-wd-levels-card]');
        return l.nextElementSibling && l.nextElementSibling.hasAttribute('data-wd-topics-card'); }), true,
         `${tag}: the topics' folded menu sits right under the levels`);
      const tick = async n => { const b = page.locator(`[data-levels] li[data-level="${n}"] label`); await (touch ? b.tap() : b.click()); };
      await tick(1); await tick(3);
      eq(await said(page), 'Studying levels 1 and 3.', `${tag}: two ticked, said`);
      eq(await href(page), 'study?levels=1%2C3', `${tag}: and carried by Study these`);
      await shot(page, `filter-levels-${tag}`);

      console.log(`b)  ${tag}: inside a topic`);
      await page.locator('select[data-topic]').selectOption('food');
      eq(await page.locator('[data-levels] .wd-rcount').allTextContents(),
         ['8 words in food', '8 words in food', '6 words in food'], `${tag}: each level counts the topic's words`);
      eq(await said(page), 'Studying levels 1 and 3, in food.', `${tag}: the topic named with the levels`);
      assert(await page.locator('[data-wd-only]').isHidden(), `${tag}: no "only" for a topic that is no book or video`);
      await page.locator('select[data-topic]').selectOption('video:v1');
      eq(await page.locator('[data-levels] .wd-rcount').allTextContents(),
         ['4 words in Mi vídeo', '12 words in Mi vídeo', '8 words in Mi vídeo'], `${tag}: the video's words per level`);
      assert(await page.locator('[data-wd-only]').isVisible(), `${tag}: the video's topic offers its own sentences only`);
      eq(await page.locator('[data-wd-only] span').textContent(), 'Only sentences from this video', `${tag}: in words`);
      eq(await page.locator('[data-wd-only-box]').isChecked(), false, `${tag}: off by default`);
      await tick(1); await tick(2);              // 1 off, 2 on: levels 2 and 3
      const only = page.locator('[data-wd-only] span');
      await (touch ? only.tap() : only.click());
      eq(await said(page), 'Studying levels 2 and 3, in Mi vídeo, only with its own sentences.', `${tag}: all of it said`);
      eq(await href(page), 'study?levels=2%2C3&topic=video%3Av1&only=1', `${tag}: and carried`);
      await shot(page, `filter-video-only-${tag}`);
      // the folded topics' heading names the topic chosen
      eq((await page.locator('[data-wd-tp-chosen] b').textContent()).trim(), 'Mi vídeo', `${tag}: the folded topics name it`);

      console.log(`d)  ${tag}: remembered`);
      await page.reload();
      await page.waitForSelector('[data-levels] li');
      eq(await boxes.evaluateAll(bs => bs.map(b => b.checked)), [false, true, true], `${tag}: the levels ticked are kept`);
      eq(await page.locator('select[data-topic]').inputValue(), 'video:v1', `${tag}: and the topic`);
      eq(await page.locator('[data-wd-only-box]').isChecked(), true, `${tag}: and "only"`);

      console.log(`c)  ${tag}: the study page`);
      await (touch ? page.locator('[data-range]').tap() : page.locator('[data-range]').click());
      await page.waitForURL(/\/study\?/);
      await page.waitForSelector('#study-stage .exercise');
      await until(() => cur(page).catch(() => null), 10000, 'the first exercise');
      const line = (await page.locator('#study-filter').textContent()).trim();
      eq(line, 'Studying: Mi vídeo · Levels 2 and 3. Only its own sentences: 10 of its 20 words have none there and are not asked here.',
         `${tag}: the study page names what is studied`);
      const r = await cur(page);
      assert(String(r.sentence || '').startsWith('chunk:v1:'), `${tag}: asked from the video's own sentence (${r.sentence})`);
      assert([2, 3].includes(word_levels[r.unit]), `${tag}: a word of level 2 or 3 (${r.unit})`);
      await shot(page, `filter-study-${tag}`);
      // back to none, for the next case
      await page.evaluate(() => { for (const k of Object.keys(localStorage)) if (k.startsWith('parseh_words_filter_')) localStorage.removeItem(k); });
      await ctx.close();
    }
  }

  // every word asked with the filter is one of the video's, of levels 2 and 3, with a chunk of it (the server's own next)
  const asked = new Set(), skip = [];
  for (let k = 0; k < 40; k++) {
    const r = (await env.api('/words/api/next', {code: 'es', gloss: 'en', skip,
                                                 filter: {topic: 'video:v1', levels: '2,3', only: '1'}})).json;
    if (r.state !== 'ok') break;
    asked.add(r.unit); skip.push(r.unit);
    assert(String(r.sentence).startsWith('chunk:v1:') && [2, 3].includes(word_levels[r.unit]),
           `${r.unit}: level ${word_levels[r.unit]}, from the video`);
  }
  eq(asked.size, 10, 'the ten words of levels 2-3 with a sentence of the video, and no other');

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
