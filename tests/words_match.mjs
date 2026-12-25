// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_match.mjs
//      BROWSER=webkit for Safari's engine; WORDS_SHOTS=<dir> saves the screenshots
//
// A MATCH IN WORDS (a0.8.1, workstream 11, lane F), DRIVEN on the real hub over tests/words_f_fixture.py's packs:
//
//  a) Spanish: eight words of "food" met, the card's word due: the server draws a match now and then; the study page
//     shows the studio's matching engine with four pictures, no topic named (a0.8.3, fixes.md 8), the pictograms credited; filled by the
//     place first (a tap on a place, then the word in its cloud) -- and on a computer one by dragging -- it is Right;
//     only the card's word is written in its schedule, the others' files untouched
//  b) a wrong row of another word: the card's word Right, "Of the others, not right: …", nothing of theirs changed
//  c) "Match with pictures" unticked in Types of exercise: the match is of meanings; both unticked: never drawn
//  d) Arabic: right to left beside the English meanings, light and dark, a phone and a tablet
//  b2) "IN THE DICTIONARY" after the match (a0.8.5, the meanings brief H): the card's word's entries open, its line
//      marked; each other row's word one press away (tests/words_dicts_fixture.py writes the entries into the pack)
//  e) nothing went wrong: no page error, the checkout's config/ as it was
import { assert, eq, until, failed, done } from './lib/check.mjs';
import { ENGINE, hubUp, browserUp, ctxOf, shot, cur, verdict, SCHED, fileOf } from './lib/words_f_common.mjs';

const env = await hubUp('parseh-wmatch-');
const {B, TMP} = env;
{
  const o = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3',
    {args: ['tests/words_dicts_fixture.py', `${TMP}/corpus/es-en.words.db`, '--all'], stdout: 'piped', stderr: 'piped'}).output();
  if (o.code) throw Error('the entries could not be added: ' + new TextDecoder().decode(o.stderr));
}
let browser, failure;

const SYL = ['ma', 'pe', 'lo', 'si', 'ru', 'ta', 'no', 've'];
const W = i => SYL[Math.floor((i - 1) / 8) % 8] + SYL[(i - 1) % 8] + (i <= 8 ? '' : SYL[Math.floor((i - 1) / 8)]);
const ARABIC = ['خبز', 'ماء', 'تفاح', 'حليب', 'أرز', 'شاي'];
const later = '2027-12-01T09:00:00+00:00';

// the words met (a schedule each, not due) and the card's word due, written again with more answers behind it until
// the server's own `next` draws a match of the kind wanted
async function drawnMatch(pair, card, met, want = r => r.form === 10) {
  const [code, gloss] = pair.split('-');
  const dir = `${TMP}/words/${pair}/schedule`;
  try { await Deno.remove(dir, {recursive: true}); } catch (_) {}
  await Deno.mkdir(dir, {recursive: true});
  for (const k of met) if (k !== card) {
    const s = SCHED.mature(k, 2);
    s.state.due = later;
    await Deno.writeTextFile(`${dir}/${fileOf(k)}`, JSON.stringify(s));
  }
  for (let k = 0; k < 120; k++) {
    await Deno.writeTextFile(`${dir}/${fileOf(card)}`, JSON.stringify(SCHED.mature(card, k)));
    const r = (await env.api('/words/api/next', {code, gloss, filter: {}})).json;
    if (r && r.unit === card && want(r)) return r;
  }
  return null;
}
async function study(ctx, pair, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/${pair}/study`);
  await until(() => cur(page), 'the first exercise of ' + label, {ms: 10000});
  return page;
}
// each place filled by the place first: a tap on it, then its word in the cloud (`swap`: two other rows crossed)
async function fill(page, r, touch, swap = false) {
  const rows = r.match.rows, order = rows.map((_x, i) => i);
  if (swap) {
    const others = order.filter(i => !rows[i].card);
    [order[others[0]], order[others[1]]] = [order[others[1]], order[others[0]]];
  }
  for (let i = 0; i < rows.length; i++) {
    const drop = page.locator(`#study-stage .ex-match-drop[data-answer="p${i}"]`);
    if (await drop.locator(`.ex-item[data-item="p${order[i]}"]`).count()) continue;     // (dragged there already)
    await (touch ? drop.tap() : drop.click());
    const pick = page.locator(`#study-stage .ex-cloud .ex-cloud-pick[data-pick="p${order[i]}"]`);
    await (touch ? pick.tap() : pick.click());
    await until(() => drop.locator('.ex-item').count(), 'the word in place ' + i, {ms: 4000});
  }
}
const schedOf = async (pair, k) => await Deno.readTextFile(`${TMP}/words/${pair}/schedule/${fileOf(k)}`);

try {
  browser = await browserUp();
  const kinds = ENGINE === 'webkit' ? ['phone', 'tablet'] : ['desk', 'phone', 'tablet'];
  await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {direction: 'production'}});
  const FOODMET = [1, 2, 3, 4, 5, 6, 7, 8].map(W);

  for (const kind of kinds) {
    const touch = kind !== 'desk';
    console.log(`a)  ${kind}: a match with pictures, right`);
    const r = await drawnMatch('es-en', W(1), FOODMET);
    assert(r, `${kind}: the server draws a match for a word met, now and then`);
    eq([r.form, r.match.pictures, r.match.rows.length, r.match.topic], [10, true, 4, ''], `${kind}: four words of food, with pictures, no topic named (fixes.md 8)`);
    const ctx = await ctxOf(browser, B, kind);
    const page = await study(ctx, 'es-en', 'match ' + kind);
    eq(await page.locator('#study-stage .exercise').getAttribute('data-primitive'), 'matching', `${kind}: the studio's matching engine`);
    eq((await page.locator('#study-stage .ex-kicker').textContent()).trim(), 'Match the pictures', `${kind}: what it asks`);
    eq(await page.locator('#study-stage .ex-pair-left img').count(), 4, `${kind}: four pictures`);
    await until(() => page.locator('#study-stage .ex-pair-left img').evaluateAll(xs => xs.every(x => x.complete && x.naturalWidth > 1)), 'the pictures loaded', {ms: 5000});
    assert(true, `${kind}: the four pictures loaded`);
    assert(!(await page.locator('#study-stage .ex-prompt').textContent()).includes('food'), `${kind}: no topic named (fixes.md 8)`);
    assert(/Sergio Palao/.test(await page.locator('#study-stage').textContent()), `${kind}: the pictograms credited`);
    const before = {};
    for (const k of FOODMET) if (k !== W(1)) before[k] = await schedOf('es-en', k);
    await shot(page, `match-pictures-${kind}-before`);
    if (kind === 'desk') {
      // one by dragging, as a mouse would
      const card = r.match.rows.findIndex(x => x.card);
      await page.locator(`#study-stage .ex-bank .ex-item[data-item="p${card}"]`)
        .dragTo(page.locator(`#study-stage .ex-match-drop[data-answer="p${card}"]`));
      assert(await page.locator(`#study-stage .ex-match-drop[data-answer="p${card}"] .ex-item`).count(), 'desk: a word dragged into its place');
    }
    await fill(page, r, touch);
    await shot(page, `match-pictures-${kind}-filled`);
    await (touch ? page.locator('#btn-check').tap() : page.locator('#btn-check').click());
    await verdict(page, /^Right/);
    assert(/^Right/.test((await page.locator('#study-result').textContent()).trim()), `${kind}: every row right: Right`);
    await until(async () => JSON.parse(await schedOf('es-en', W(1))).history.slice(-1)[0].form === 10, 'the card scheduled', {ms: 5000});
    for (const k of Object.keys(before)) eq(await schedOf('es-en', k), before[k], `${kind}: ${k} untouched`);
    await shot(page, `match-pictures-${kind}-after`);
    await ctx.close();

    if (kind === 'desk' || kind === 'phone') {
      console.log(`b)  ${kind}: another word's row wrong`);
      const r2 = await drawnMatch('es-en', W(1), FOODMET);
      const ctx2 = await ctxOf(browser, B, kind);
      const p2 = await study(ctx2, 'es-en', 'match wrong ' + kind);
      await fill(p2, r2, touch, true);
      await (touch ? p2.locator('#btn-check').tap() : p2.locator('#btn-check').click());
      await verdict(p2, /^Right/);
      const others = await p2.locator('[data-wd-match-others]').textContent();
      assert(/^Of the others, not right: .+\. They were not due, and wait as they were\.$/.test(others), `${kind}: said: “${others}”`);
      const card = r2.match.rows.find(x => x.card);
      await until(() => p2.locator('[data-wd-dicts-after] [data-wd-dicts]').count(), 'the block', {ms: 8000});
      eq(await p2.locator('[data-wd-dicts-after] > [data-wd-dicts] [data-wd-dl="this"] .wd-dl-t').allTextContents(), [card.meaning],
         `${kind}: b2) after the match, the card's word's entries, its line marked`);
      const folds = p2.locator('[data-wd-dicts-after] [data-wd-dicts-fold]');
      eq(await folds.evaluateAll(ds => ds.map(d => [d.getAttribute('data-key'), d.open])),
         r2.match.rows.filter(x => !x.card).map(x => [x.key, false]), `${kind}: b2) each other row's word one press away`);
      await (touch ? folds.first().locator('summary').tap() : folds.first().locator('summary').click());
      await until(() => folds.first().locator('[data-wd-dicts]').count(), 'the other row\'s entries', {ms: 5000});
      eq(await folds.first().locator('[data-wd-dl="taught"] .wd-dl-t').allTextContents(), [r2.match.rows.filter(x => !x.card)[0].meaning],
         `${kind}: b2) one press: that word's entries, its taught line marked`);
      await shot(p2, `match-dicts-${kind}`);
      await shot(p2, `match-others-wrong-${kind}`);
      await ctx2.close();
    }
  }

  console.log('c)  the types menu');
  {
    const ctx = await ctxOf(browser, B, kinds[0]);
    const page = await ctx.newPage();
    env.watch(page, 'types');
    await page.goto(`${B}/words/es-en/`);
    await page.locator('details[data-wd-types] summary').click();
    const lines = page.locator('[data-wd-types] [data-type="match"], [data-wd-types] [data-type="match_pictures"]');
    eq(await lines.count(), 2, '"Match" and "Match with pictures" are lines of Types of exercise');
    eq(await lines.locator('input').evaluateAll(xs => xs.map(x => x.checked)), [true, true], 'ticked by default');
    await shot(page, 'match-types-menu');
    await page.locator('[data-wd-types] [data-type="match_pictures"] input').click();
    await page.locator('[data-wd-types-save]').click();
    await until(async () => ((await env.api('/words/api/state?code=es&gloss=en')).json.settings.types_off || []).includes('match_pictures'), 'kept', {ms: 5000});
    await ctx.close();
    const r = await drawnMatch('es-en', W(1), FOODMET);
    eq([r && r.form, r && r.match.pictures], [10, false], 'pictures unticked: the match is of meanings');
    await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {types_off: ['match', 'match_pictures']}});
    eq(await drawnMatch('es-en', W(1), FOODMET), null, 'both unticked: never drawn');
    await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {types_off: null}});
  }

  console.log('d)  right to left');
  await env.api('/words/api/settings', {code: 'ar', gloss: 'en', changes: {direction: 'comprehension'}});
  for (const kind of kinds.filter(k => k !== 'desk').concat(ENGINE === 'chromium' ? ['desk'] : [])) {
    for (const dark of [false, true]) {
      const tag = `${kind}${dark ? '-dark' : ''}`;
      const r = await drawnMatch('ar-en', ARABIC[0], ARABIC);
      assert(r && r.form === 10, `${tag}: an Arabic match`);
      const ctx = await ctxOf(browser, B, kind, dark);
      const page = await study(ctx, 'ar-en', 'ar match ' + tag);
      const left = await page.locator('#study-stage .ex-pair-left').first().evaluate(e => {
        const x = e.querySelector('[lang]'); return x ? [x.getAttribute('lang'), x.getAttribute('dir')] : null; });
      eq(left, ['ar', 'rtl'], `${tag}: the Arabic words are right to left`);
      await fill(page, r, kind !== 'desk');
      await shot(page, `match-arabic-${tag}`);
      await (kind !== 'desk' ? page.locator('#btn-check').tap() : page.locator('#btn-check').click());
      await verdict(page, /^Right/);
      await ctx.close();
    }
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
