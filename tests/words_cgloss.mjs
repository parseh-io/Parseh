// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_cgloss.mjs
//      WORDS_SHOTS=<dir> saves the screenshots; WORDS_DARK=1 draws every page dark
//
// A WORD TAPPED IN A SENTENCE OPENS THE COMPOUND IT STANDS IN (a0.8.5, TODOs/PROMPT-a0.8.5-words-compound-gloss.md;
// docs/words.md "A compound in a sentence"), DRIVEN on the real hub over packs the real builder made
// (tests/words_cgloss_harness.py).  a0.8.4's tests were green while the page did nothing: every check here opens a real
// page and reads what a tap shows.
//
//  a) the owner's sentence «من سه ساعت پیش با شما تماس گرفتم.», پیش's card: before the answer and after it, a tap on
//     تماس and on گرفتم each opens "تماس گرفتن … to call" first, both words lit, then the word alone; never
//     اندازه گرفتن; the word asked says it opens after the answer.  By mouse on a computer, by a finger on a phone,
//     by the keyboard; the cloud inside the screen at 320 px; "Add to my words…" offers the compound
//  b) فکر می کنم written with a space, as the pack holds it (mended: «می‌کنم»): both pieces marked, either opens فکر کردن; the second
//     compound (تماس گرفت) marked too
//  c) فکر می‌کنم with the non-joiner, and the same compound twice: every piece marked, each place its own group
//  d) a compound the pack refused here (its translation says "got in touch"): the word alone first, the compound
//     under it ("Also, with گرفتم")
//  e) a sentence of one's own holding تماس گرفتم: the compound through the dictionary's neighbours, both words lit;
//     German, a sentence of one's own with «rufe … an»: anrufen, the pieces apart
//  f) nothing went wrong: no page error, the checkout's config/ as it was
import { run, PY, hubUp, browserUp, ctxOf, shot, cur, verdict, SCHED, fileOf }
  from './lib/words_f_common.mjs';
import { assert, done, eq, failed, sleep, still, until } from './lib/check.mjs';

const HARNESS = 'tests/words_cgloss_harness.py';
const DARK = !!Deno.env.get('WORDS_DARK');
const env = await hubUp('parseh-wcg-', HARNESS);
const {B, TMP} = env;
let browser, failure;

const OWNER = 'من سه ساعت پیش با شما تماس گرفتم.';
// the fixture writes «می کنم» apart; the build mends a sentence's text before it stores it (a0.8.5, the line lane,
// wordpack.mend_texts), so the pack holds «می‌کنم»: b) asks the sentence as the pack holds it.  A piece the build
// leaves apart («مسخره ای», «نخورده ام») opening its whole word, both pieces lit, is words_funcwords' to guard
const SPACED = 'فکر می\u200cکنم او با شما تماس گرفت.';
const ZWNJ = 'فکر می‌کنم شما سه ساعت پیش آنجا بودید.';
const TWICE = 'او دو ساعت پیش با ما تماس گرفت و با شما هم تماس گرفت.';
const REFUSED = 'من دو ساعت پیش با او تماس گرفتم.';
const CALL = 'تماس گرفتن', THINK = 'فکر کردن';

async function sentsOf(code, gloss, key) {
  const r = await run(PY, [HARNESS, 'sents', TMP, code, gloss, key]);
  if (r.code) throw Error(r.err);
  return JSON.parse(r.out);
}
// THE SENTENCE WANTED (tests/words_compound.mjs's way): every other sentence of the word blocked, and the schedule
// written until the server's own `next` draws the form wanted on it
async function drawn(pair, key, src, want, make) {
  const [code, gloss] = pair.split('-');
  const dir = `${TMP}/words/${pair}`;
  try { await Deno.remove(`${dir}/schedule`, {recursive: true}); } catch (_) {}
  await Deno.mkdir(`${dir}/schedule`, {recursive: true});
  const refs = {};
  for (const s of await sentsOf(code, gloss, key)) if (s.src !== src) refs[s.ref] = {at: '2026-12-01T00:00:00+00:00', src: s.src};
  await Deno.writeTextFile(`${dir}/blocked.json`, JSON.stringify({refs}));
  for (let k = 0; k < 80; k++) {
    if (make) await Deno.writeTextFile(`${dir}/schedule/${fileOf(key)}`, JSON.stringify(make(key, k)));
    const r = (await env.api('/words/api/next', {code, gloss, filter: {}})).json;
    if (r && r.unit === key && want(r)) return r;
    if (!make) break;
  }
  throw Error(`FAIL: ${pair} ${key}: the wanted exercise was never drawn on ${src}`);
}
// the card of `src` with compounds: whichever word's card holds it
async function cardOf(code, src, not = []) {
  for (const k of ['پیش', 'ساعت', 'شما', 'او', 'ما', 'سه', 'دو', 'هم', 'و', 'آنجا', 'من', 'با']) {
    if (not.includes(k)) continue;
    if ((await sentsOf(code, 'en', k)).some(s => s.src === src)) return k;
  }
  throw Error('FAIL: no card holds ' + src);
}
async function study(ctx, pair, label) {
  const page = await ctx.newPage();
  env.watch(page, label);
  await page.goto(`${B}/words/${pair}/study`);
  await until(() => cur(page), 'the first exercise of ' + label, {ms: 10000});
  return page;
}
const tap = (page, loc, how) => how === 'touch' ? loc.tap() : how === 'key' ? loc.focus().then(() => page.keyboard.press('Enter')) : loc.click();
const word = (page, text, n = 0) => page.locator('#study-stage [data-wd-sentence] .wd-w').filter({hasText: new RegExp('^' + text + '$')}).nth(n);
async function cloud(page) {
  await until(() => page.locator('[data-wd-cloud] [data-wd-entry], [data-wd-cloud] [data-wd-cloud-none], [data-wd-cloud] [data-wd-cloud-closed]')
    .first().isVisible().catch(() => false), 'the cloud', {ms: 8000});
  return page.evaluate(() => {
    const c = document.querySelector('[data-wd-cloud]');
    const heads = sel => [...c.querySelectorAll(sel)].map(x => x.textContent.trim());
    return {first: heads(':scope > [data-wd-entry] .wd-cloud-word'), alone: heads('[data-wd-cloud-alone] .wd-cloud-word'),
            also: heads('[data-wd-cloud-also] .wd-cloud-word'), label: heads('.wd-cloud-label'),
            means: heads(':scope > [data-wd-entry] .wd-cloud-means li'), closed: !!c.querySelector('[data-wd-cloud-closed]'),
            text: c.innerText, lit: [...document.querySelectorAll('#study-stage .wd-w[aria-expanded="true"], #study-stage .wd-w.wd-cpd-on')].map(x => x.textContent),
            box: (r => [r.left, r.right, innerWidth])(c.getBoundingClientRect())};
  });
}
const onIt = src => x => [1, 2, 5].includes(x.form) && (x.sentence_view || {}).text === src;
const close = async page => { await page.keyboard.press('Escape'); await sleep(100); };

try {
  browser = await browserUp();

  /* ---------------- a) the owner's sentence ---------------- */
  console.log('a)  «' + OWNER + '»: تماس گرفتن first, before and after the answer');
  await env.api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension'}});
  for (const [kind, how] of [['desk', 'mouse'], ['phone', 'touch'], ['narrow', 'key']]) {
    await drawn('fa-en', 'پیش', OWNER, x => x.form === 5, SCHED.mature);
    const ctx = await ctxOf(browser, B, kind, DARK);
    const page = await study(ctx, 'fa-en', 'owner ' + kind);
    const r = await cur(page);
    eq([r.unit, r.form], ['پیش', 5], `${kind}: the meaning choice of پیش on the owner's sentence`);
    eq((r.compounds || []).map(c => c.key), [CALL], `${kind}: the exercise reaches the page with its compound`);
    eq(await page.locator('#study-stage [data-wd-sentence] [data-wd-compound]').evaluateAll(xs => xs.map(x => [x.textContent, x.getAttribute('data-wd-compound')])),
       [['تماس', CALL], ['گرفتم', CALL]], `${kind}: both words of تماس گرفتن are marked`);
    for (const phase of ['before', 'after']) {
      if (phase === 'after') {
        await tap(page, page.locator('#study-stage .ex-option[data-correct="1"]'), how === 'key' ? 'mouse' : how);
        await tap(page, page.locator('#btn-check'), how === 'key' ? 'mouse' : how);
        await verdict(page, /^Right/);
      }
      for (const piece of ['تماس', 'گرفتم']) {
        await tap(page, word(page, piece), how);
        const c = await cloud(page);
        eq(c.first, [CALL], `${kind}, ${phase} the answer: a tap on ${piece} opens تماس گرفتن first`);
        assert(c.means.some(m => /call/.test(m)), `${kind}, ${phase}: "to call" (${c.means.join('; ')})`);
        eq(c.lit.sort(), ['تماس', 'گرفتم'].sort(), `${kind}, ${phase}: both words lit`);
        eq(c.label[0], 'The word alone', `${kind}, ${phase}: then "The word alone"`);
        eq(c.alone, [piece === 'تماس' ? 'تماس' : 'گرفتن'], `${kind}, ${phase}: the word alone is ${piece === 'تماس' ? 'تماس' : 'گرفتن'}`);
        assert(!/اندازه/.test(c.text), `${kind}, ${phase}: never اندازه گرفتن`);
        assert(c.box[0] >= 0 && c.box[1] <= c.box[2], `${kind}, ${phase}: the cloud is inside the screen (${c.box})`);
        if (piece === 'گرفتم') await shot(page, `cgloss-owner-${kind}-${phase}${DARK ? '-dark' : ''}`);
        await close(page);
      }
      if (phase === 'before') {
        await tap(page, page.locator('#study-stage [data-wd-sentence] .seg-colour').first(), how);
        assert((await cloud(page)).closed, `${kind}: the word asked (پیش) says it opens after the answer`);
        await close(page);
      }
    }
    if (kind === 'desk') {
      // "Add to my words…" from the compound's cloud: the door's own Add, on the compound
      await tap(page, word(page, 'تماس'), how);
      await cloud(page);
      await page.locator('[data-wd-cloud] [data-wd-cloud-add]').click();
      const dlg = await until(() => page.evaluate(() => {
        const t = [...document.querySelectorAll('dialog[open], [role=dialog]:not([hidden])')].map(x => x.innerText).join(' | ');
        return t.includes('تماس گرفتن') ? t : '';
      }), 'the add dialog with تماس گرفتن', {ms: 8000});
      assert(/تماس گرفتن/.test(dlg), 'Add to my words… opens on تماس گرفتن');
      await shot(page, 'cgloss-owner-add');
    }
    await ctx.close();
  }
  // at 320 px, by a finger
  {
    await drawn('fa-en', 'پیش', OWNER, x => x.form === 5, SCHED.mature);
    const ctx = await browser.newContext({viewport: {width: 320, height: 640}, deviceScaleFactor: 2, hasTouch: true, isMobile: true,
                                          colorScheme: DARK ? 'dark' : 'light'});
    await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: B}]);
    const page = await study(ctx, 'fa-en', 'owner 320');
    for (const piece of ['تماس', 'گرفتم']) {
      await word(page, piece).tap();
      const c = await cloud(page);
      eq(c.first, [CALL], `320 px: ${piece} opens تماس گرفتن`);
      assert(c.box[0] >= 0 && c.box[1] <= c.box[2], `320 px: the cloud inside the screen (${c.box})`);
      await shot(page, `cgloss-owner-320-${piece === 'تماس' ? 'tamas' : 'gereftam'}${DARK ? '-dark' : ''}`);
      await close(page);
    }
    await ctx.close();
  }

  /* ---------------- b) فکر می کنم with a space, and a second compound ---------------- */
  console.log('b)  «' + SPACED + '» (written «می کنم», mended by the build): می‌کنم opens فکر کردن, and the second compound');
  {
    const k = await cardOf('fa', SPACED);
    await drawn('fa-en', k, SPACED, onIt(SPACED), SCHED.mature);
    const ctx = await ctxOf(browser, B, 'desk', DARK);
    const page = await study(ctx, 'fa-en', 'spaced');
    eq(await page.locator('#study-stage [data-wd-sentence] [data-wd-compound]').evaluateAll(xs => xs.map(x => [x.textContent, x.getAttribute('data-wd-compound')])),
       [['فکر', THINK], ['می\u200cکنم', THINK], ['تماس', CALL], ['گرفت', CALL]], `${k}'s card: every piece marked, می‌کنم one word`);
    for (const piece of ['می\u200cکنم', 'فکر']) {
      await word(page, piece).click();
      const c = await cloud(page);
      eq(c.first, [THINK], `a tap on ${piece} opens فکر کردن`);
      eq(c.lit.sort(), ['فکر', 'می\u200cکنم'].sort(), `${piece}: its two words lit`);
      await close(page);
    }
    await word(page, 'گرفت').click();
    eq((await cloud(page)).first, [CALL], 'and گرفت, the second compound, opens تماس گرفتن');
    await shot(page, 'cgloss-spaced' + (DARK ? '-dark' : ''));
    await ctx.close();
  }

  /* ---------------- c) the non-joiner; the same compound twice ---------------- */
  console.log('c)  the non-joiner, and a compound twice');
  {
    const k = await cardOf('fa', ZWNJ);
    await drawn('fa-en', k, ZWNJ, onIt(ZWNJ), SCHED.mature);
    const ctx = await ctxOf(browser, B, 'desk', DARK);
    const page = await study(ctx, 'fa-en', 'zwnj');
    eq(await page.locator('#study-stage [data-wd-sentence] [data-wd-compound]').evaluateAll(xs => xs.map(x => x.textContent)),
       ['فکر', 'می‌کنم'], 'فکر می‌کنم: both pieces marked, the joined word one control');
    await word(page, 'می‌کنم').click();
    eq((await cloud(page)).first, [THINK], 'می‌کنم opens فکر کردن');
    await ctx.close();
  }
  {
    const k = await cardOf('fa', TWICE);
    await drawn('fa-en', k, TWICE, onIt(TWICE), SCHED.mature);
    const ctx = await ctxOf(browser, B, 'desk', DARK);
    const page = await study(ctx, 'fa-en', 'twice');
    eq(await page.locator('#study-stage [data-wd-sentence] [data-wd-compound]').evaluateAll(xs => xs.map(x => x.textContent)),
       ['تماس', 'گرفت', 'تماس', 'گرفت'], 'the same compound twice: all four words marked');
    await word(page, 'گرفت', 1).click();
    const c = await cloud(page);
    eq(c.first, [CALL], 'the second گرفت opens تماس گرفتن');
    const lit = await page.evaluate(() => {
      const all = [...document.querySelectorAll('#study-stage [data-wd-sentence] .wd-w')];
      return all.map((x, i) => x.getAttribute('aria-expanded') === 'true' ? i : -1).filter(i => i >= 0);
    });
    const all = await page.evaluate(() => [...document.querySelectorAll('#study-stage [data-wd-sentence] .wd-w')].map(x => x.textContent));
    eq(lit.map(i => all[i]), ['تماس', 'گرفت'], 'its own two words lit');
    assert(lit[0] > all.indexOf('گرفت'), `the second place's, not the first's (${lit})`);
    await shot(page, 'cgloss-twice' + (DARK ? '-dark' : ''));
    await ctx.close();
  }

  /* ---------------- d) a compound the pack refused ---------------- */
  console.log('d)  «' + REFUSED + '»: the word alone first, the compound under it');
  {
    await drawn('fa-en', 'پیش', REFUSED, x => x.form === 5, SCHED.mature);
    const ctx = await ctxOf(browser, B, 'phone', DARK);
    const page = await study(ctx, 'fa-en', 'refused');
    eq(await page.locator('#study-stage [data-wd-sentence] [data-wd-compound]').count(), 0, 'nothing marked: the pack has no row');
    await word(page, 'تماس').tap();
    const c = await cloud(page);
    eq(c.first, ['تماس'], 'تماس opens تماس first');
    eq(c.also, [CALL], 'and تماس گرفتن under it');
    assert(c.label.some(l => /^Also, with\s*گرفتم\s*:$/.test(l)), `labelled "Also, with گرفتم:" (${c.label})`);
    await shot(page, 'cgloss-refused-phone' + (DARK ? '-dark' : ''));
    await ctx.close();
  }

  /* ---------------- e) a sentence of one's own; German apart ---------------- */
  console.log('e)  a sentence of one\'s own: the dictionary by the neighbours');
  for (const [pair, w, meaning, sent, piece, want, lit] of [
      // (a word with no sentence in the pack: its own sentence is the one it is asked in, wordgen's `own:`)
      ['fa-en', 'مادر', 'mother', 'دیروز با مادر تماس گرفتم.', 'گرفتم', CALL, ['تماس', 'گرفتم']],
      ['de-en', 'Oma', 'grandma', 'Ich rufe meine Oma morgen an.', 'an', 'anrufen', ['rufe', 'an']]]) {
    const [code, gloss] = pair.split('-');
    try { await Deno.remove(`${TMP}/words/${pair}`, {recursive: true}); } catch (_) {}
    const a = await env.api('/words/api/add-confirm', {code, gloss, word: w, meaning, sentence: sent, own: true});
    assert(a.json && a.json.ok, `${pair}: ${w} added with the sentence «${sent}» (${JSON.stringify(a.json)})`);
    const ctx = await ctxOf(browser, B, 'desk', DARK);
    const page = await study(ctx, pair, 'own ' + pair);
    const r = await cur(page);
    eq((r.sentence_view || {}).text, sent, `${pair}: the card is on the sentence of one's own`);
    if (!r.answered) {
      // answer it, whatever it asks: then every word opens as after any answer
      const opt = page.locator('#study-stage .ex-option[data-correct="1"]');
      if (await opt.count()) { await opt.first().click(); await page.locator('#btn-check').click(); }
      else if (await page.locator('#btn-show').isVisible()) await page.locator('#btn-show').click();
      else { await page.locator('#study-stage .ex-typed-input').first().fill(w); await page.locator('#btn-check').click(); }
      // answered as the page shows it (lib/words.js: cur.answered set, Check and Show hidden), then its sentence drawn
      // again with every word open (current() is the card's record: it has no `answered` of the answer)
      await until(() => page.evaluate(() => ['#btn-check', '#btn-show'].every(s => { const b = document.querySelector(s); return !b || b.hidden; })),
                  'the card answered: Check and Show hidden', {ms: 8000});
      await still(() => page.evaluate(() => (document.querySelector('#study-stage [data-wd-sentence]') || {}).innerHTML || ''),
                  'the sentence drawn again after the answer', {quiet: 300});
    }
    await word(page, piece).click();
    const c = await cloud(page);
    eq(c.first, [want], `${pair}: «${piece}» opens ${want} through the dictionary`);
    eq(c.lit.sort(), lit.sort(), `${pair}: ${lit.join(' … ')} lit`);
    await shot(page, `cgloss-own-${code}` + (DARK ? '-dark' : ''));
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
