// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_funcwords.mjs
//      WORDS_SHOTS=<dir> saves the screenshots; WORDS_DARK=1 draws every page dark
//
// A TAPPED WORD SAYS WHAT IT IS IN THIS SENTENCE (a0.8.5, TODOs/PROMPT-a0.8.5-words-function-words.md D and C's tap),
// DRIVEN on the real hub over a pack the real builder made with a stand-in analyzer (tests/words_funcwords_harness.py):
//
//  a) در in a sentence the pack files under "in": the cloud opens "in" first, marked as the meaning here, the others
//     under "Elsewhere it also means", and "Here: a preposition" (the analyzer's reading the pack kept)
//  b) را: "has no translation of its own", with what it is
//  c) «من خوب می دانم که دفتر اینجاست.»: a tap on می and on دانم opens دانستن first, both pieces lit, and says they are
//     one form; never می "wine" first
//  d) the pair's page says in one line that the pack was built with the analyzer
//  e) nothing went wrong: no page error, the checkout's config/ as it was
// On a computer by the mouse and on a phone by a finger.
import { assert, eq, until, sleep, failed, done } from './lib/check.mjs';
import { run, PY, hubUp, browserUp, ctxOf, shot, cur, SCHED, fileOf } from './lib/words_f_common.mjs';

const HARNESS = 'tests/words_funcwords_harness.py';
const DARK = !!Deno.env.get('WORDS_DARK');
const env = await hubUp('parseh-wfw-', HARNESS);
const {B, TMP} = env;
let browser, failure;

const IN_SENT = 'من در خانه هستم.';
const RA_SENTS = ['من کتاب را خواندم.', 'او نان را خورد.', 'شما کتاب را آوردید.'];
const APART = 'من خوب می دانم که دفتر اینجاست.';

async function sentsOf(key) {
  const r = await run(PY, [HARNESS, 'sents', TMP, 'fa', 'en', key]);
  if (r.code) throw Error(r.err);
  return JSON.parse(r.out);
}
// the card that holds `src`, a word other than the ones tapped
async function cardOf(src, not) {
  return (await cardOfAny([src], not))[0];
}
async function cardOfAny(srcs, not) {
  for (const k of ['خانه', 'کتاب', 'نان', 'دفتر', 'من', 'او', 'شما', 'که', 'خوب', 'اینجا']) {
    if (not.includes(k)) continue;
    const got = (await sentsOf(k)).find(s => srcs.includes(s.src));
    if (got) return [k, got.src];
  }
  throw Error('FAIL: no card holds any of ' + srcs.join(' | '));
}
// THE SENTENCE WANTED (tests/words_cgloss.mjs's way): the word's other sentences blocked, its schedule written until
// the server's own `next` draws a card on it
async function drawn(key, src) {
  const dir = `${TMP}/words/fa-en`;
  try { await Deno.remove(`${dir}/schedule`, {recursive: true}); } catch (_) {}
  await Deno.mkdir(`${dir}/schedule`, {recursive: true});
  const refs = {};
  for (const s of await sentsOf(key)) if (s.src !== src) refs[s.ref] = {at: '2026-12-01T00:00:00+00:00', src: s.src};
  await Deno.writeTextFile(`${dir}/blocked.json`, JSON.stringify({refs}));
  for (let k = 0; k < 80; k++) {
    await Deno.writeTextFile(`${dir}/schedule/${fileOf(key)}`, JSON.stringify(SCHED.mature(key, k)));
    const r = (await env.api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}})).json;
    if (r && r.unit === key && (r.sentence_view || {}).text === src) return r;
  }
  throw Error(`FAIL: ${key}: no card was drawn on ${src}`);
}
const tap = (page, loc, how) => how === 'touch' ? loc.tap() : loc.click();
const word = (page, text) => page.locator('#study-stage [data-wd-sentence] .wd-w').filter({hasText: new RegExp('^' + text + '$')}).first();
async function answer(page) {
  if ((await cur(page)).answered) return;
  const opt = page.locator('#study-stage .ex-option[data-correct="1"]');
  if (await opt.count()) { await opt.first().click(); await page.locator('#btn-check').click(); }
  else if (await page.locator('#btn-show').isVisible().catch(() => false)) await page.locator('#btn-show').click();
  else {
    const r = await cur(page);
    await page.locator('#study-stage .ex-typed-input').first().fill(((r.answers || [])[0]) || 'x');
    await page.locator('#btn-check').click();
  }
  await until(() => page.locator('#study-result').textContent().then(t => t.trim()).catch(() => ''), 'the verdict after the answer', {ms: 8000});
}
async function cloud(page) {
  await until(() => page.locator('[data-wd-cloud] [data-wd-entry], [data-wd-cloud] [data-wd-cloud-none], [data-wd-cloud] [data-wd-cloud-noown], [data-wd-cloud] .wd-dict')
    .first().isVisible().catch(() => false), 'the cloud', {ms: 8000});
  await sleep(150);
  return page.evaluate(() => {
    const c = document.querySelector('[data-wd-cloud]');
    const all = sel => [...c.querySelectorAll(sel)].map(x => x.textContent.trim());
    return {first: all(':scope > [data-wd-entry] .wd-cloud-word'), here: all('[data-wd-cloud-here]'),
            elsewhere: all('[data-wd-cloud-elsewhere] li'), elseLabel: all('[data-wd-cloud-elsewhere] .wd-cloud-label'),
            role: all('[data-wd-cloud-role]'), one: all('[data-wd-cloud-one]'), noown: all('[data-wd-cloud-noown]'),
            text: c.innerText,
            lit: [...document.querySelectorAll('#study-stage .wd-w.wd-cpd-on')].map(x => x.textContent),
            box: (r => [r.left, r.right, innerWidth])(c.getBoundingClientRect())};
  });
}
const close = async page => { await page.keyboard.press('Escape'); await sleep(100); };
async function study(ctx, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/fa-en/study`);
  await until(() => cur(page), 'the first exercise of ' + label, {ms: 10000});
  return page;
}

try {
  browser = await browserUp();
  for (const [kind, how] of [['desk', 'mouse'], ['phone', 'touch']]) {
    /* ---------------- a) در here ---------------- */
    console.log(`a)  ${kind}: در in «${IN_SENT}»`);
    await drawn(await cardOf(IN_SENT, ['در']), IN_SENT);
    let ctx = await ctxOf(browser, B, kind, DARK);
    let page = await study(ctx, 'in ' + kind);
    await answer(page);
    await tap(page, word(page, 'در'), how);
    let c = await cloud(page);
    eq(c.here.length, 1, `${kind}: one meaning is said to be the word's here (${c.text})`);
    assert(/\bin\b/.test(c.here[0]), `${kind}: the meaning here is "in" (${c.here[0]})`);
    eq(c.elseLabel, ['Elsewhere it also means'], `${kind}: the others under "Elsewhere it also means"`);
    assert(c.elsewhere.some(m => /door/.test(m)), `${kind}: "door" is elsewhere (${c.elsewhere.join('; ')})`);
    assert(c.role.length === 1 && /a preposition/.test(c.role[0]), `${kind}: "a preposition" here, from the pack (${c.role})`);
    assert(c.box[0] >= 0 && c.box[1] <= c.box[2], `${kind}: the cloud is inside the screen (${c.box})`);
    await shot(page, `funcwords-dar-${kind}${DARK ? '-dark' : ''}`);
    await close(page);
    await ctx.close();

    /* ---------------- b) را ---------------- */
    const [raCard, RA_SENT] = await cardOfAny(RA_SENTS, ['را']);
    console.log(`b)  ${kind}: را in «${RA_SENT}»`);
    await drawn(raCard, RA_SENT);
    ctx = await ctxOf(browser, B, kind, DARK);
    page = await study(ctx, 'ra ' + kind);
    await answer(page);
    await tap(page, word(page, 'را'), how);
    c = await cloud(page);
    eq(c.noown.length, 1, `${kind}: را says it has no translation of its own (${c.text})`);
    assert(/no translation of its own/.test(c.noown[0]) && /a particle/.test(c.noown[0]), `${kind}: … and is a particle (${c.noown[0]})`);
    await shot(page, `funcwords-ra-${kind}${DARK ? '-dark' : ''}`);
    await close(page);
    await ctx.close();

    /* ---------------- c) the prefix written apart ---------------- */
    console.log(`c)  ${kind}: «${APART}»`);
    await drawn(await cardOf(APART, ['می', 'دانستن']), APART);
    ctx = await ctxOf(browser, B, kind, DARK);
    page = await study(ctx, 'apart ' + kind);
    for (const phase of ['before', 'after']) {
      if (phase === 'after') await answer(page);
      for (const piece of ['می', 'دانم']) {
        await tap(page, word(page, piece), how);
        c = await cloud(page);
        eq(c.first[0], 'دانستن', `${kind}, ${phase} the answer: a tap on ${piece} opens دانستن first (${c.first})`);
        eq(c.lit.sort(), ['دانم', 'می'].sort(), `${kind}, ${phase}: both pieces lit`);
        assert(c.one.length === 1 && c.one[0].includes('می دانم'), `${kind}, ${phase}: the two are said to be one form (${c.one})`);
        assert(!/wine/.test(c.text.split('The word alone')[0]), `${kind}, ${phase}: never "wine" first`);
        if (piece === 'می') await shot(page, `funcwords-apart-${kind}-${phase}${DARK ? '-dark' : ''}`);
        await close(page);
      }
    }
    await ctx.close();
  }

  /* ---------------- d) the pair's page ---------------- */
  console.log('d)  the pair page says the pack was built with the analyzer');
  const ctx = await ctxOf(browser, B, 'desk', DARK);
  const page = await ctx.newPage();
  env.watch(page, 'pair');
  await page.goto(`${B}/words/fa-en/`);
  const line = await until(() => page.evaluate(() => {
    const x = document.querySelector('[data-wd-analyzer-note]');
    return x ? x.textContent : null;
  }), 'the analyzer line', {ms: 10000});
  assert(/built with the word analyzer/.test(line), `the pair page: "${line}"`);
  await ctx.close();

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
