// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_another.mjs
//      WORDS_SHOTS=<dir> saves the screenshots; FORMS=desk,narrow,phone,phone320 (the default) THEMES=light,dark
//
// ANOTHER SENTENCE FOR THE SAME WORD (a0.8.5, the seven points, point 7; TODOs/PROMPT-a0.8.5-seven-study-page.md),
// DRIVEN on the real hub over tests/words_another_harness.py's packs (perro: four sentences, one his own video's;
// gato: one; كلب right to left: three), on a computer wide and narrow and a phone at 390 and 320 px, light and dark:
//
//  a) the meaning chosen in a sentence (its translation held back) offers "Another sentence · 3 more"
//  b) pressed (the key A on a computer, a tap on a phone): another sentence of perro, of the same kind; the one before
//     stays above the card, in Spanish only, its words tappable, no translation anywhere on the page
//  c) pressed until none is left: "No other sentence", not pressable; a computer stacks the sentences, a phone shows
//     one at a time with "n of m" and a stepper; nothing wider than the screen, every control a finger's height on a
//     phone
//  d) answered once, on the sentence in front: one verdict; every sentence drawn shows its translation, its ⓘ, its
//     copy buttons, the word marked; on a phone the list scrolls inside its box
//  e) the schedule: one answer, the earlier sentences as `also`
//  f) an earlier sentence's ⓘ → Bad sentence blocks that one
//  g) gato (one sentence): "No other sentence" from the start
//  h) right to left: كلب's earlier sentence says its language and direction
//  i) a cram: Another sentence works, nothing is written
//  j) nothing went wrong: no page error, the checkout's config/ as it was
import { hubUp, browserUp, ctxOf, shot, cur, fileOf } from './lib/words_f_common.mjs';
import { assert, done, eq, failed, sleep, until } from './lib/check.mjs';

const env = await hubUp('parseh-wanother-', 'tests/words_another_harness.py');
const {B, TMP} = env;
let browser, failure;
const forms = (Deno.env.get('FORMS') || 'desk,narrow,phone,phone320').split(',');
const themes = (Deno.env.get('THEMES') || 'light,dark').split(',');
const sched = async (pair, key) => JSON.parse(await Deno.readTextFile(`${TMP}/words/${pair}/schedule/${fileOf(key)}`).catch(() => 'null'));
const blocked = async pair => JSON.parse(await Deno.readTextFile(`${TMP}/words/${pair}/blocked.json`).catch(() => '{}'));
async function resetPair(pair) {
  // a fresh pair for every form: its schedules and blocked list gone (the pack stays)
  for (const sub of ['', '/schedule']) {
    let it;
    try { it = [...Deno.readDirSync(`${TMP}/words/${pair}${sub}`)]; } catch (_) { continue; }
    for (const f of it) {
      if (f.isFile && f.name !== 'pair.json') await Deno.remove(`${TMP}/words/${pair}${sub}/${f.name}`);
    }
  }
}
async function press(page, sel, touch) {
  const l = page.locator(sel).first();
  await l.scrollIntoViewIfNeeded();
  await (touch ? l.tap() : l.click());
}
const sentenceNow = page => page.locator('#study-stage .exercise [data-wd-sentence]').first().textContent();
const earlierTexts = page => page.locator('[data-wd-earlier-item] [data-wd-earlier-sentence]').allTextContents();
const visibleEarlier = page => page.$$eval('[data-wd-earlier-item]', ds => ds.filter(d => d.getClientRects().length).length);
const DST = ['My dog sleeps on the sofa.', 'The dog runs in the park.', 'I have a very small dog.', 'Look, the dog is here now.'];
async function noTranslation(page) {
  const t = await page.evaluate(() => document.body.innerText);
  return DST.filter(d => t.includes(d));
}
async function geometry(page, phone) {
  return await page.evaluate(ph => {
    const vis = e => e.getClientRects().length;
    const box = document.querySelector('[data-wd-earlier]'), card = document.querySelector('#study-stage');
    const b = box && box.getBoundingClientRect(), c = card.getBoundingClientRect();
    const small = ph ? [...document.querySelectorAll('[data-wd-earlier] button, [data-wd-another]')].filter(vis)
      .filter(x => x.getBoundingClientRect().height < 44).map(x => x.textContent.trim()) : [];
    return {wide: document.scrollingElement.scrollWidth <= innerWidth + 1,
            inside: !b || (b.left >= c.left - 1 && b.right <= c.right + 1), small};
  }, phone);
}

try {
  browser = await browserUp();
  for (const form of forms) {
    for (const theme of themes) {
      const tag = `${form}-${theme}`, phone = form.startsWith('phone'), touch = phone;
      await resetPair('es-en');
      await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {direction: 'comprehension', new_per_day: 50,
        study_choice: {topic: '', levels: [1]}}});
      const ctx = await ctxOf(browser, B, phone ? 'phone' : form === 'narrow' ? 'narrow' : 'desk', theme === 'dark');
      const page = await ctx.newPage();
      env.watch(page, tag);
      if (form === 'phone320') await page.setViewportSize({width: 320, height: 640});
      await page.goto(`${B}/words/es-en/study`);
      await until(() => cur(page), 'an exercise', {ms: 15000});

      console.log(`a)  ${tag}: the meaning chosen, the button`);
      let r = await cur(page);
      eq([r.unit, r.form], ['perro', 5], `${tag}: perro, the meaning chosen in a sentence`);
      const b = page.locator('[data-wd-another]');
      eq((await b.textContent()).trim(), 'Another sentence · 3 more', `${tag}: Another sentence, three more`);
      eq(await noTranslation(page), [], `${tag}: no translation before the answer`);
      const shown = [(await sentenceNow(page)).trim()];

      console.log(`b)  ${tag}: another`);
      if (touch) await press(page, '[data-wd-another]', true);
      else { await page.locator('body').click({position: {x: 5, y: 5}}); await page.keyboard.press('a'); }
      await until(async () => (await earlierTexts(page)).length === 1, 'the earlier sentence', {ms: 8000});
      r = await cur(page);
      eq([r.unit, r.form], ['perro', 5], `${tag}: the same word, the same kind`);
      shown.push((await sentenceNow(page)).trim());
      assert(shown[1] !== shown[0], `${tag}: another sentence (${shown[1]})`);
      eq((await earlierTexts(page)).map(s => s.trim()), [shown[0]], `${tag}: the one before stays above the card`);
      eq(await noTranslation(page), [], `${tag}: still no translation`);
      eq((await b.textContent()).trim(), 'Another sentence · 2 more', `${tag}: two more`);
      // its words tappable: a word of the earlier sentence opens the dictionary
      await press(page, '[data-wd-earlier-item] .wd-w', touch);
      await page.waitForSelector('[data-wd-cloud]');
      assert(true, `${tag}: a word of the earlier sentence opens in the dictionary`);
      await page.keyboard.press('Escape');
      await page.waitForSelector('[data-wd-cloud]', {state: 'detached'});

      console.log(`c)  ${tag}: until none is left`);
      for (const left of ['1 more', null]) {
        await press(page, '[data-wd-another]', touch);
        await until(async () => (await earlierTexts(page)).length === shown.length, 'the earlier sentences', {ms: 8000});
        shown.push((await sentenceNow(page)).trim());
        if (left) eq((await b.textContent()).trim(), 'Another sentence · ' + left, `${tag}: ${left}`);
      }
      eq(new Set(shown).size, 4, `${tag}: four sentences, none twice`);
      eq([(await b.textContent()).trim(), await b.isDisabled()], ['No other sentence', true], `${tag}: none left, said, not pressable`);
      eq(await visibleEarlier(page), phone ? 1 : 3, phone ? `${tag}: one earlier sentence at a time` : `${tag}: the earlier sentences stacked`);
      if (phone) {
        eq(await page.locator('[data-wd-earlier-at]').textContent(), '3 of 3', `${tag}: the count`);
        await press(page, '[data-wd-earlier-prev]', true);
        eq(await page.locator('[data-wd-earlier-at]').textContent(), '2 of 3', `${tag}: the stepper steps back`);
      }
      const g1 = await geometry(page, phone);
      assert(g1.wide && g1.inside && !g1.small.length, `${tag}: inside the card and the screen, a finger's height (${JSON.stringify(g1)})`);
      await shot(page, `another-${tag}-before`);

      console.log(`d)  ${tag}: answered once`);
      r = await cur(page);
      await press(page, `#study-stage .ex-option:text-is("${r.answer}")`, touch);
      await press(page, '#btn-check', touch);
      await page.waitForSelector('[data-wd-earlier].wd-earlier-after');
      await until(() => page.locator('#btn-next').isVisible(), 'Next', {ms: 8000});
      eq(await page.locator('#study-result').count(), 1, `${tag}: one verdict`);
      const items = page.locator('[data-wd-earlier-item]');
      eq(await items.count(), 3, `${tag}: the three earlier sentences`);
      eq(await page.locator('[data-wd-earlier-item] [data-wd-earlier-translation]').count(), 3, `${tag}: each with its translation`);
      eq(await page.locator('[data-wd-earlier-item] [data-wd-earlier-origin]').count(), 3, `${tag}: each with its ⓘ`);
      eq(await page.locator('[data-wd-earlier-item] [data-wd-earlier-copy]').count(), 3, `${tag}: each with Copy the sentence`);
      eq(await page.locator('[data-wd-earlier-item] [data-wd-earlier-copy-tr]').count(), 3, `${tag}: and Copy the translation`);
      eq(await page.locator('[data-wd-earlier-item] .wd-asked[data-wd-asked-open]').count(), 3, `${tag}: the word marked in each, open`);
      eq((await noTranslation(page)).length, 4, `${tag}: every sentence's translation on the page now`);
      eq(await visibleEarlier(page), 3, `${tag}: all of them shown`);
      if (phone) {
        const ov = await page.$eval('[data-wd-earlier-list]', l => getComputedStyle(l).overflowY);
        eq(ov, 'auto', `${tag}: the list scrolls inside its box`);
      }
      const g2 = await geometry(page, phone);
      assert(g2.wide && g2.inside && !g2.small.length, `${tag}: after the answer, inside and a finger's height (${JSON.stringify(g2)})`);
      await shot(page, `another-${tag}-after`);

      console.log(`e)  ${tag}: one answer, every sentence counted`);
      const s = await until(() => sched('es-en', 'perro'), 'the schedule', {ms: 8000});
      eq(s.history.length, 1, `${tag}: one answer for the word`);
      const refs = [s.history[0].ref, ...(s.history[0].also || [])];
      eq([s.history[0].also.length, new Set(refs).size], [3, 4], `${tag}: the three earlier sentences as also`);

      console.log(`f)  ${tag}: an earlier sentence's Bad sentence`);
      await press(page, '[data-wd-earlier-item] [data-wd-earlier-origin]', touch);
      await press(page, '.wd-sheet [data-bad]', touch);
      await page.waitForSelector('[data-wd-earlier-item][data-wd-earlier-bad]');
      const bad = await page.locator('[data-wd-earlier-item][data-wd-earlier-bad]').getAttribute('data-ref');
      assert(Object.keys((await blocked('es-en')).refs || {}).includes(bad), `${tag}: ${bad} blocked`);
      await ctx.close();
    }
  }

  console.log('g)  gato: no other sentence');
  {
    await resetPair('es-en');
    await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {direction: 'comprehension', study_choice: {topic: 'animal', levels: [2]}}});
    const ctx = await ctxOf(browser, B, 'desk');
    const page = await ctx.newPage();
    env.watch(page, 'gato');
    await page.goto(`${B}/words/es-en/study`);
    await until(() => cur(page), 'an exercise', {ms: 15000});
    eq((await cur(page)).unit, 'gato', 'gato');
    const b = page.locator('[data-wd-another]');
    eq([(await b.textContent()).trim(), await b.isDisabled()], ['No other sentence', true], 'one sentence: said from the start');

    console.log('i)  a cram: nothing written');
    await page.goto(`${B}/words/es-en/study?topic=animal&cram=all`);
    // the cram's own order: gato may come first; Skip sends it to the end of the cram's queue
    for (let i = 0; i < 4; i++) {
      const c = await until(() => cur(page), 'a cram card', {ms: 15000});
      if (c.unit === 'perro') break;
      const seq = await page.evaluate(() => ParsehWords.study.seq());
      await press(page, '#btn-skip', false);
      await until(() => page.evaluate(k => ParsehWords.study.seq() > k && ParsehWords.study.current(), seq), 'the next cram card', {ms: 8000});
    }
    eq((await cur(page)).unit, 'perro', 'perro in the cram');
    await press(page, '[data-wd-another]', false);
    await until(async () => (await earlierTexts(page)).length === 1, 'the earlier sentence', {ms: 8000});
    const r = await cur(page);
    await press(page, `#study-stage .ex-option:text-is("${r.answer}")`, false);
    await press(page, '#btn-check', false);
    await page.waitForSelector('[data-wd-earlier].wd-earlier-after');
    await sleep(500);   // the time an answer's schedule takes to be written: a cram must write none
    eq(await sched('es-en', 'perro'), null, 'a cram writes nothing');
    await ctx.close();
  }

  console.log('h)  right to left');
  {
    await env.api('/words/api/settings', {code: 'ar', gloss: 'en', changes: {direction: 'comprehension', study_choice: {topic: '', levels: [1]}}});
    for (const kind of ['desk', 'phone']) {
      const ctx = await ctxOf(browser, B, kind);
      const page = await ctx.newPage();
      env.watch(page, 'ar ' + kind);
      await page.goto(`${B}/words/ar-en/study`);
      await until(() => cur(page), 'an exercise', {ms: 15000});
      await press(page, '[data-wd-another]', kind === 'phone');
      await until(async () => (await earlierTexts(page)).length === 1, 'the earlier sentence', {ms: 8000});
      const d = await page.$eval('[data-wd-earlier-sentence]', x => [x.lang, x.dir, getComputedStyle(x).direction]);
      eq(d, ['ar', 'rtl', 'rtl'], `ar ${kind}: the earlier sentence says Arabic, right to left`);
      const g = await geometry(page, kind === 'phone');
      assert(g.wide && g.inside && !g.small.length, `ar ${kind}: inside, a finger's height (${JSON.stringify(g)})`);
      await shot(page, `another-ar-${kind}`);
      await ctx.close();
    }
  }

  console.log('j)  nothing went wrong');
  eq(env.errors, [], 'no page error, no failed request');
  assert(await env.configSame(), 'the checkout\'s config/ as it was');
} catch (e) {
  failure = e;
} finally {
  try { await browser?.close(); } catch (_) {}
  await env.close();
}
if (failure) { failed(String(failure.stack || failure)); console.log('\n' + env.log.slice(-30).join('')); }
done();
