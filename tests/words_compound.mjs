// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_compound.mjs
//      BROWSER=webkit for Safari's engine; WORDS_SHOTS=<dir> saves the screenshots
//
// A COMPOUND ASKED AS ONE THING ON THE WORDS STUDY PAGE (a0.8.1, workstream 3's page side, lane F), DRIVEN on the real
// hub over packs the real builder made from fixtures (tests/words_f_harness.py):
//
//  a) Persian, the meaning choice on «دوستت دارم و همیشه با تو هستم.»: both words of دوست داشتن in colour, each closed
//     before the answer (a tap says it opens after it), neither a word of its own; after the answer a tap on either
//     opens the compound's entry (دوست داشتن, "to love"), never دوست "friend"
//  b) German, the typed cloze on «Ich rufe dich morgen früh wieder an.»: a field for each piece ("rufe", "an"), nothing
//     of the verb left in view; Copy the sentence gives both gaps; "rufe" + "an" is Right; a wrong answer says
//     "rufe … an"; after it a tap on "an" opens anrufen
//  c) Persian, the bank cloze on «دوستت دارم …»: one gap for the compound, its words nowhere in the sentence
//  d) nothing went wrong: no page error, the checkout's config/ as it was
import { run, PY, ENGINE, hubUp, browserUp, ctxOf, shot, cur, verdict, SCHED, fileOf }
  from './lib/words_f_common.mjs';
import { assert, done, eq, failed, has, until } from './lib/check.mjs';

const env = await hubUp('parseh-wcomp-');
const {B, TMP} = env;
let browser, failure;

async function sentsOf(code, gloss, key) {
  const r = await run(PY, ['tests/words_f_harness.py', 'sents', TMP, code, gloss, key]);
  if (r.code) throw Error(r.err);
  return JSON.parse(r.out);
}
// THE SENTENCE WANTED: every other sentence of the word blocked (the pair's blocked.json, the door's own Bad sentence),
// and the schedule written with more answers behind it until the server's own `next` draws the form wanted.  `key` is
// the UNIT asked (a0.8.5, the meanings brief: a meaning the sentences earn is a unit of its own, دوست داشتن|love
// beside دوست داشتن|like), its sentences the word's
async function drawn(pair, key, src, want, make) {
  const [code, gloss] = pair.split('-');
  const dir = `${TMP}/words/${pair}`;
  await Deno.mkdir(`${dir}/schedule`, {recursive: true});
  try { await Deno.remove(`${dir}/schedule`, {recursive: true}); } catch (_) {}
  await Deno.mkdir(`${dir}/schedule`, {recursive: true});
  const refs = {};
  for (const s of await sentsOf(code, gloss, key.split('|')[0])) if (s.src !== src) refs[s.ref] = {at: '2026-12-01T00:00:00+00:00', src: s.src};
  await Deno.writeTextFile(`${dir}/blocked.json`, JSON.stringify({refs}));
  for (let k = 0; k < 60; k++) {
    const [head, trans = ''] = key.split('|');
    if (make) await Deno.writeTextFile(`${dir}/schedule/${fileOf(key)}`, JSON.stringify(Object.assign(make(head, k), {trans})));
    const r = (await env.api('/words/api/next', {code, gloss, filter: {}})).json;
    if (r && r.unit === key && want(r)) return r;
    if (!make) break;
  }
  throw Error(`FAIL: ${pair} ${key}: the wanted exercise was never drawn`);
}
async function study(ctx, pair, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/${pair}/study`);
  await until(() => cur(page), 'the first exercise of ' + label, {ms: 10000});
  return page;
}
const tap = (page, loc, touch) => touch ? loc.tap() : loc.click();
const cloudHead = page => until(() => page.locator('[data-wd-cloud] .wd-cloud-word').first().textContent().catch(() => ''),
                                'the cloud\'s entry', {ms: 8000});

try {
  browser = await browserUp();
  const kinds = ENGINE === 'webkit' ? ['phone', 'tablet'] : ['desk', 'phone'];

  /* ---------------- a) the meaning choice, Persian ---------------- */
  console.log('a)  دوستت دارم: both words marked, closed before the answer, the compound after it');
  const DUSTET = 'دوستت دارم و همیشه با تو هستم.';
  const LOVE = 'دوست داشتن|love';     // the unit «دوستت دارم» teaches: "like" is a unit of its own (a0.8.5)
  await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension'}});
  for (const kind of kinds) {
    const touch = kind !== 'desk';
    const r = await drawn('fa-en', LOVE, DUSTET, x => x.form === 5, SCHED.mature);
    const ctx = await ctxOf(browser, B, kind);
    const page = await study(ctx, 'fa-en', 'fa meaning ' + kind);
    eq([(await cur(page)).unit, (await cur(page)).form], [LOVE, 5], `${kind}: the meaning choice of دوست داشتن "love"`);
    const marks = page.locator('#study-stage [data-wd-sentence] .seg-colour');
    eq(await marks.allTextContents(), ['دوستت', 'دارم'], `${kind}: both words of the compound are in colour`);
    eq(await marks.evaluateAll(xs => xs.map(x => x.hasAttribute('data-wd-asked'))), [true, true],
       `${kind}: each is the word asked`);
    eq(await page.locator('#study-stage [data-wd-sentence] .wd-w').evaluateAll(xs => xs.map(x => x.textContent)
      .filter(t => /^(دوستت|دارم|دوست)$/.test(t))), [], `${kind}: neither is a word of its own to open`);
    await shot(page, `compound-fa-meaning-${kind}-before`);
    await tap(page, marks.nth(1), touch);
    await until(() => page.locator('[data-wd-cloud-closed]').isVisible(), 'the closed cloud', {ms: 5000});
    assert(true, `${kind}: a tap on دارم before the answer says it opens after the answer`);
    await page.keyboard.press('Escape');
    await tap(page, page.locator('#study-stage .ex-option[data-correct="1"]'), touch);
    await tap(page, page.locator('#btn-check'), touch);
    await verdict(page, /^Right/);
    await tap(page, page.locator('#study-stage [data-wd-sentence] .seg-colour').nth(1), touch);
    eq(await cloudHead(page), 'دوست داشتن', `${kind}: after the answer a tap on دارم opens the compound's entry`);
    const means = await page.locator('[data-wd-cloud] .wd-cloud-means li').allTextContents();
    assert(means.some(m => /love|like/.test(m)) && !means.some(m => /friend/.test(m)),
           `${kind}: with its meanings ("${means.join('; ')}"), never "friend"`);
    await shot(page, `compound-fa-meaning-${kind}-after`);
    await page.keyboard.press('Escape');
    await tap(page, page.locator('#study-stage [data-wd-sentence] .seg-colour').nth(0), touch);
    eq(await cloudHead(page), 'دوست داشتن', `${kind}: and a tap on دوستت the same`);
    await ctx.close();
  }

  /* ---------------- b) the typed cloze, German ---------------- */
  console.log('b)  rufe … an: a field for each piece');
  const RUFE = 'Ich rufe dich morgen früh wieder an.';
  await env.api('/words/api/settings', {code: 'de', gloss: 'en', changes: {direction: 'production'}});
  for (const kind of kinds) {
    const touch = kind !== 'desk';
    for (const how of ['right', 'wrong']) {
      const r = await drawn('de-en', 'anrufen', RUFE, x => x.form === 2, SCHED.learning);
      const ctx = await ctxOf(browser, B, kind);
      const page = await study(ctx, 'de-en', `de cloze ${how} ${kind}`);
      const fields = page.locator('#study-stage .ex-typed-input');
      eq(await fields.count(), 2, `${kind}: two fields, one for each piece of anrufen`);
      const line = (await page.locator('#study-stage [data-wd-sentence]').textContent()).replace(/\s+/g, ' ');
      assert(!/\brufe\b|\ban\b/.test(line), `${kind}: nothing of the verb left in view: “${line.trim()}”`);
      if (how === 'right') {
        await shot(page, `compound-de-cloze-${kind}-before`);
        if (ENGINE === 'chromium') {
          await page.evaluate(() => navigator.clipboard.writeText('(nothing)'));
          await tap(page, page.locator('#study-stage [data-wd-copy]'), touch);
          await until(async () => (await page.evaluate(() => navigator.clipboard.readText())) !== '(nothing)', 'the copy', {ms: 5000});
          eq(await page.evaluate(() => navigator.clipboard.readText()), 'Ich ___ dich morgen früh wieder ___.',
             `${kind}: Copy the sentence gives a gap for each piece`);
        }
        await fields.nth(0).fill('rufe');
        await fields.nth(1).fill('an');
        await tap(page, page.locator('#btn-check'), touch);
        await verdict(page, /^Right/);
        has(await page.locator('#study-result').textContent(), /^\s*Right/, `${kind}: "rufe" and "an" are Right`);
        await tap(page, page.locator('#study-stage [data-wd-sentence] .ex-typed').nth(1), touch);
        eq(await cloudHead(page), 'anrufen', `${kind}: after the answer a tap on the gap of "an" opens anrufen`);
        await shot(page, `compound-de-cloze-${kind}-after`);
      } else {
        await fields.nth(0).fill('rufe');
        await fields.nth(1).fill('auf');
        await tap(page, page.locator('#btn-check'), touch);
        await verdict(page, /^(Not quite|One letter off)/);
        eq((await page.locator('#study-result [data-wd-answer]').textContent()).trim(), 'rufe … an',
           `${kind}: a wrong answer says the whole verb, "rufe … an"`);
      }
      await ctx.close();
    }
  }

  /* ---------------- c) the bank cloze, Persian ---------------- */
  console.log('c)  دوستت دارم in the bank: one gap for the compound');
  await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production'}});
  {
    // a word kept on the bank cloze (wordstore.keep_on_form1) is asked there at every stage
    const r = await drawn('fa-en', LOVE, DUSTET, x => x.form === 1,
                          (h, k) => Object.assign(SCHED.mature(h, k), {form1: {on: true, at: '2026-01-10T09:00:00+00:00'}}));
    eq(r.form, 1, 'the bank cloze');
    const ctx = await ctxOf(browser, B, kinds[1]);
    const page = await study(ctx, 'fa-en', 'fa bank');
    const line = await page.locator('#study-stage [data-wd-sentence]').textContent();
    assert(!/دوست|دارم/.test(line), `one gap for the compound, none of its words in view: “${line.trim()}”`);
    eq(await page.locator('#study-stage [data-wd-sentence] .ex-blank').count(), 1, 'one gap');
    await shot(page, 'compound-fa-bank-phone');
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
  failed(failure.message);
}
done();
