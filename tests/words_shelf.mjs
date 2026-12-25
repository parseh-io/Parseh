// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_shelf.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// WHICH BOOKS AND VIDEOS A PACK USES (a0.8.3, item 8; docs/words.md), DRIVEN on the real hub over
// tests/words_shelf_harness.py's Italian-English pack, built by the real builder from a book ("Il cane e il gatto") and
// two videos ("Un buon film", and "Un film tradotto male", glossed badly).  Each step is read in the study page's
// exercises: the page is opened and every word it asks is read (its sentence's reference and the text it shows), Skip
// after Skip, to the end.
//
//  a) the card "Your books and videos": the three, ticked by default, in both parts; the bad video's sentences are
//     asked (its own sentences only, from the study page)
//  b) at study time, Books only: no video's sentence asked, "1 word has no sentence left"; Use every video: back
//  c) at the build, the bad video unticked, Build again: none of its sentences in the pack nor asked
//  d) afterwards, the other video switched off: none of its sentences asked, at once, the pack file untouched; on again
//  e) at the build, Books only: a video glossed later is left out too, and Use every video brings every video back
//  f) the card on a phone, dark; nothing went wrong, the checkout's config/ as it was
import { assert, eq, until, failed, done } from './lib/check.mjs';
import { hubUp, browserUp, ctxOf, shot, cur, run, PY } from './lib/words_f_common.mjs';

const env = await hubUp('parseh-wshelf-', 'tests/words_shelf_harness.py');
const {B, TMP} = env;
const BOOK = 'book:cane-gatto', GOOD = 'video:vgood', BAD = 'video:vbad';
// what each video's sentences show, in either direction of an exercise
const BAD_TEXT = ['palla rossa', 'beve il latte', 'pesce di Tom', 'porta il pesce', 'pesce del vicino', 'blue house',
  'sings a song', 'flies over the sofa', 'to the moon', 'sings all day'];
const GOOD_TEXT = ['salta sopra il muro', 'guarda la pioggia', 'jumps over the high wall', 'watches the rain'];
const PACK = `${TMP}/corpus/it-en.words.db`;
let browser, failure;

async function card(ctx, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/it-en/`);
  await page.waitForSelector('[data-wd-shelf] summary');
  await page.locator('[data-wd-shelf] summary').click();
  await page.waitForSelector('[data-wd-shelf-part]');
  return page;
}
const rows = (page, part) => page.locator(`[data-part="${part}"]`).evaluateAll(ls => ls.map(l => ({
  topic: l.getAttribute('data-shelf-topic'), on: l.querySelector('input').checked, off: l.querySelector('input').disabled,
  says: l.textContent.replace(/\s+/g, ' ').trim()})));
const ticks = async (page, part) => Object.fromEntries((await rows(page, part)).map(r => [r.topic, r.on]));
const goneSaid = (page, part) => page.locator(`[data-wd-shelf-gone="${part}"]`).textContent();
/* A tap on the card, then the card drawn again from what was saved (every row a new one), as `want` says. */
async function act(page, selector, part, want, what) {
  await page.evaluate(() => document.querySelectorAll('[data-shelf-topic]').forEach(l => l.setAttribute('data-old', '')));
  await page.locator(selector).click();
  await until(async () => !(await page.locator('[data-old]').count()) && (await page.locator('[data-shelf-topic]').count()) > 0 &&
    JSON.stringify(await ticks(page, part).catch(() => null)) === JSON.stringify(want), what, {ms: 15000});
  eq(await ticks(page, part), want, what);
}
const box = (part, topic) => `[data-part="${part}"][data-shelf-topic="${topic}"] span`;
const videos = (part, to) => `[data-wd-shelf-part="${part}"] [data-wd-shelf-videos="${to}"]`;

/* Every exercise the study page gives, Skip after Skip, to the end: {unit, ref, text}. */
async function study(ctx, query = '') {
  const page = await ctx.newPage();
  env.watch(page, 'study ' + query);
  await page.goto(`${B}/words/it-en/study${query}`);
  const out = [];
  let seq = 0;
  for (let k = 0; k < 150; k++) {
    await until(() => page.evaluate(s => {
      const st = window.ParsehWords && ParsehWords.study, d = document.querySelector('#study-done');
      return !!st && ((d && !d.hidden) || (st.seq() > s && !!st.current()));
    }, seq).catch(() => false), 'an exercise or the end', {ms: 15000});
    if (await page.locator('#study-done').isVisible()) { await page.close(); return out; }
    seq = await page.evaluate(() => ParsehWords.study.seq());
    const r = await cur(page);
    out.push({unit: r.unit, ref: String(r.sentence || ''), text: await page.locator('#study-stage').innerText()});
    await page.locator('#btn-skip').click();
  }
  throw Error('FAIL: the study never ended');
}
const fromIt = (got, name) => got.filter(x => x.ref.startsWith(`chunk:${name}:`));
const shows = (got, texts) => got.filter(x => texts.some(t => x.text.includes(t)));

async function buildAgain(page, said = false) {
  const was = (await env.api('/words/api/build?code=it&gloss=en')).json.build || {};
  await page.locator('[data-wd-shelf-build]').click();
  if (said) {
    // WHILE IT BUILDS THE PAGE SAYS SO (the phase-2 review's A 5): not "Ready" nor "does not follow this choice yet"
    // with a live Build it again -- the practice pack's card says it is building, the books card that it will follow
    await until(() => page.locator('[data-pack-state="building"]').isVisible(), 'the card saying it builds', {ms: 20000});
    eq(await page.locator('[data-pack-state="building"]').textContent(),
       'Building the practice pack again. The pack here still works until the new one is ready.', 'building: the card says so');
    eq(await page.locator('[data-pack-state="current"], [data-pack-state="behind"]').count(), 0, 'building: no "Ready", no "behind"');
    await until(() => page.locator('[data-wd-shelf-rebuild][data-building]').isVisible(), 'the books card saying it follows', {ms: 20000});
    eq(await page.locator('[data-wd-shelf-build]').count(), 0, 'building: no second Build it again');
  }
  await until(async () => {
    const b = (await env.api('/words/api/build?code=it&gloss=en')).json.build || {};
    if (b.state === 'failed') throw Error('FAIL: the build failed: ' + (b.error || b.line));
    return b.state === 'done' && b.id !== was.id;
  }, 'the build', {ms: 180000});
}

try {
  browser = await browserUp();
  await env.api('/words/api/settings', {code: 'it', gloss: 'en', changes: {new_per_day: 500}});
  const ctx = await ctxOf(browser, B, 'desk');

  console.log('a)  every book and video, ticked by default');
  let page = await card(ctx, 'pair');
  eq(await ticks(page, 'study'), {[BOOK]: true, [GOOD]: true, [BAD]: true}, 'in the pack now: the three, ticked');
  eq(await ticks(page, 'build'), {[BOOK]: true, [GOOD]: true, [BAD]: true}, 'at the next build: the three, ticked');
  eq((await rows(page, 'study')).map(r => r.says), ['Il cane e il gatto book · 2 sentences in the pack',
    'Un buon film video · 2 sentences in the pack', 'Un film tradotto male video · 5 sentences in the pack'],
     'each says what it gives');
  eq(await goneSaid(page, 'study'), 'Every word still has a sentence.', 'nothing left out yet');
  // one label for one control (the phase-2 review's A 11): each part's Books only says when it acts
  eq(await page.locator('[data-wd-shelf-videos="off"]').allTextContents(),
     ['Books only: leave out every video now', 'Books only: leave out every video at the next build'], 'each Books only says when');
  assert(await page.locator('[data-wd-shelf-rebuild]').count() === 0, 'the pack follows the choice: no Build again');
  await shot(page, 'shelf-default');
  let got = await study(ctx, '?topic=video%3Avbad&only=1');
  assert(got.length >= 3 && fromIt(got, 'vbad').length === got.length, `the bad video's own sentences are asked (${got.length})`);
  assert(shows(got, BAD_TEXT).length === got.length, 'and the study page shows them');

  console.log('b)  at study time: Books only, then back');
  await act(page, videos('study', 'off'), 'study', {[BOOK]: true, [GOOD]: false, [BAD]: false}, 'every video unticked');
  eq(await page.locator('[data-part="study"][data-kind="video"] input:disabled').count(), 2, 'and held out while Books only is on');
  eq(await goneSaid(page, 'study'), '1 word has no sentence left: it is asked without one where this pair allows the word alone, else not at all.',
     'the word whose sentences were all the bad video\'s, counted');
  assert(await page.locator('[data-wd-shelf-part="study"] [data-wd-shelf-later]').isVisible(), 'a video glossed later: said');
  await shot(page, 'shelf-study-books-only');
  got = await study(ctx);
  assert(['cane', 'gatto', 'pesce'].every(w => got.some(x => x.unit === w)), `the study asks cane, gatto, pesce (${got.map(x => x.unit)})`);
  eq(got.filter(x => x.ref.startsWith('chunk:v')).map(x => x.ref), [], 'no video\'s sentence asked');
  eq(shows(got, BAD_TEXT.concat(GOOD_TEXT)).map(x => x.unit), [], 'none shown');
  const pesce = got.filter(x => x.unit === 'pesce');
  eq(pesce.map(x => x.ref), [''], 'pesce, left with no sentence, is asked alone');
  await act(page, videos('study', 'on'), 'study', {[BOOK]: true, [GOOD]: true, [BAD]: true}, 'Use every video: all three again');
  got = await study(ctx, '?topic=video%3Avbad&only=1');
  assert(got.length >= 3 && fromIt(got, 'vbad').length === got.length, 'the bad video\'s sentences are asked again');

  console.log('c)  at the build: the bad video unticked, Build again');
  await act(page, box('build', BAD), 'build', {[BOOK]: true, [GOOD]: true, [BAD]: false}, 'kept unticked');
  eq(await page.locator('[data-wd-shelf-rebuild] .wd-warn').textContent(), 'The pack does not follow this choice yet.', 'Build again offered');
  eq(await page.locator('[data-wd-shelf-build]').textContent(), 'Build it again', 'named as the practice pack\'s own button (A 10)');
  await shot(page, 'shelf-build-untick');
  await buildAgain(page, true);
  await page.close();
  page = await card(ctx, 'pair after the build');
  eq(await ticks(page, 'study'), {[BOOK]: true, [GOOD]: true}, 'the pack holds the book and the good video only');
  eq((await rows(page, 'build')).find(r => r.topic === BAD).says, 'Un film tradotto male video · 5 glossed chunks · not in the pack now',
     'the bad video: not in the pack');
  assert(await page.locator('[data-wd-shelf-rebuild]').count() === 0, 'the pack follows the choice');
  got = await study(ctx);
  eq(fromIt(got, 'vbad').map(x => x.ref), [], 'none of the bad video\'s sentences asked');
  eq(shows(got, BAD_TEXT).map(x => x.unit), [], 'nor shown');
  got = await study(ctx, '?topic=video%3Avbad&only=1');
  eq(fromIt(got, 'vbad').length, 0, 'asked for the bad video\'s own sentences: there are none');
  got = await study(ctx, '?topic=video%3Avgood&only=1');
  assert(got.length >= 2 && fromIt(got, 'vgood').length === got.length && shows(got, GOOD_TEXT).length === got.length,
         `the good video's sentences are asked (${got.length})`);

  console.log('d)  afterwards: the other video switched off, at once, no rebuild');
  const before = (await Deno.stat(PACK)).mtime.getTime();
  await act(page, box('study', GOOD), 'study', {[BOOK]: true, [GOOD]: false}, 'the good video switched off');
  await shot(page, 'shelf-study-off');
  got = await study(ctx);
  assert(['cane', 'gatto', 'pesce'].every(w => got.some(x => x.unit === w)), `the study asks cane, gatto, pesce (${got.map(x => x.unit)})`);
  eq(fromIt(got, 'vgood').map(x => x.ref), [], 'none of its sentences asked');
  eq(shows(got, GOOD_TEXT).map(x => x.unit), [], 'nor shown');
  got = await study(ctx, '?topic=video%3Avgood&only=1');
  eq(fromIt(got, 'vgood').map(x => x.ref), [], 'not even through its old topic');
  eq((await Deno.stat(PACK)).mtime.getTime(), before, 'the pack file was not touched: no rebuild');
  await act(page, box('study', GOOD), 'study', {[BOOK]: true, [GOOD]: true}, 'on again');
  got = await study(ctx, '?topic=video%3Avgood&only=1');
  assert(got.length >= 2 && fromIt(got, 'vgood').length === got.length, 'switched back on, its sentences return');

  console.log('e)  at the build: Books only, a video glossed later, Use every video');
  await act(page, videos('build', 'off'), 'build', {[BOOK]: true, [GOOD]: false, [BAD]: false}, 'Books only at the build');
  assert(await page.locator('[data-wd-shelf-part="build"] [data-wd-shelf-later]').isVisible(), 'a video glossed later: said');
  await buildAgain(page);
  const added = await run(PY, ['tests/words_shelf_harness.py', 'video', TMP, 'vlater', 'Un film nuovo']);
  assert(!added.code, 'a video glossed after the choice ' + added.err);
  await page.close();
  page = await card(ctx, 'pair, books only');
  eq(await ticks(page, 'study'), {[BOOK]: true}, 'the pack holds the book alone');
  eq(await ticks(page, 'build'), {[BOOK]: true, [GOOD]: false, 'video:vlater': false, [BAD]: false},
     'the video glossed later is left out too');
  assert(await page.locator('[data-wd-shelf-rebuild]').count() === 0, 'nothing to build again for it');
  got = await study(ctx);
  eq(got.filter(x => x.ref.startsWith('chunk:v')).map(x => x.ref), [], 'no video\'s sentence asked');
  await act(page, videos('build', 'on'), 'build', {[BOOK]: true, [GOOD]: true, 'video:vlater': true, [BAD]: true},
            'Use every video: every one');
  assert(await page.locator('[data-wd-shelf-rebuild]').isVisible(), 'Build again offered');
  await buildAgain(page);
  await page.close();
  page = await card(ctx, 'pair, every video');
  eq(await ticks(page, 'study'), {[BOOK]: true, [GOOD]: true, 'video:vlater': true, [BAD]: true}, 'all four in the pack');
  await shot(page, 'shelf-every-video');
  await ctx.close();

  console.log('f)  a phone, dark');
  const phone = await ctxOf(browser, B, 'phone', true);
  page = await card(phone, 'phone');
  const wide = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  assert(wide, 'no sideways scroll on a phone');
  await shot(page, 'shelf-phone-dark');
  await phone.close();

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
  failed(failure.message);
}
done();
