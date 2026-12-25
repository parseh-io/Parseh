// SPDX-License-Identifier: GPL-3.0-or-later
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_own_study.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// a0.8.5, YOUR OWN SENTENCES ON THE STUDY PAGE AND THE PAIR'S PAGE (the seven points: 6, the hooks), DRIVEN on the real
// hub over tests/words_another_harness.py's Spanish pack (perro: four sentences), with one sentence of his saved for
// perro -- "Mi perro come pan.", perro meaning "doggy" (typed by him), tied to "dog" -- on a computer (1280) and a phone
// at 320 px, light and dark:
//
//  a) THE PAIR'S PAGE: Your sentences (1), Add a sentence…, the tick Your sentences first, on; nothing wider than 320
//  b) THE STUDY PAGE: perro's card says five sentences; Another sentence draws his among them (one draw, never twice)
//  c) ANSWERED: his sentence shows its translation and its ⓘ like any other, and the ⓘ says "Your own sentence" with
//     Edit… in place of Bad sentence
//  d) THE CLOUD: perro tapped in his sentence says Here: doggy -- his meaning, not the pack's
//  e) EDIT…: his page, opened for the study page; Cancel comes back to it
//  f) + ADD A WORD's sheet holds "add a sentence of your own…" (no new button beside Another sentence or the line
//     "Studying: …"), its link back to the study page
//  g) THE TICK off: saved in the pair's settings; on again
//  h) nothing went wrong: no page error, no failed request, the checkout's config/ as it was
import { assert, eq, until, sleep, failed, done } from './lib/check.mjs';
import { hubUp, browserUp, ctxOf, cur, SHOTS } from './lib/words_f_common.mjs';

const env = await hubUp('parseh-ownstudy-', 'tests/words_another_harness.py');
const {B, TMP} = env;
let browser, failure;
const SRC = 'Mi perro come pan.', DST = 'My dog eats bread.';
async function press(page, sel, touch) {
  const l = page.locator(sel).first();
  await l.scrollIntoViewIfNeeded();
  await (touch ? l.tap() : l.click());
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
const wide = page => page.evaluate(() => document.scrollingElement.scrollWidth <= innerWidth + 1);
const pairJson = async () => JSON.parse(await Deno.readTextFile(`${TMP}/words/es-en/pair.json`).catch(() => '{}'));
async function resetPair() {
  for (const sub of ['', '/schedule']) {
    let it;
    try { it = [...Deno.readDirSync(`${TMP}/words/es-en${sub}`)]; } catch (_) { continue; }
    for (const f of it) if (f.isFile && f.name !== 'pair.json') await Deno.remove(`${TMP}/words/es-en${sub}/${f.name}`);
  }
}

try {
  browser = await browserUp();
  // "doggy", typed by him: Another sentence keeps to the meaning in front, so his comes after the pack's "dog" ones
  // and is the card in front at the end; "dog", the pack's meaning: his is drawn among them, an earlier sentence
  const save = async (meaning, own, id) => {
    const r = await env.api('/words/api/own-save', {code: 'es', gloss: 'en', src: SRC, dst: DST, id,
      words: [{at: 3, len: 5, meaning, own, ties: [[3, 3]]}]});
    eq(r.status, 200, `his sentence saved, perro "${meaning}": ` + JSON.stringify(r.json));
    return r.json.id;
  };
  const sid = await save('doggy', true);
  for (const [form, theme, meaning] of [['desk', 'light', 'doggy'], ['phone320', 'light', 'doggy'], ['phone320', 'dark', 'doggy'],
                                        ['desk', 'dark', 'dog'], ['phone320', 'light', 'dog']]) {
    const tag = `${form}-${theme}-${meaning}`, phone = form !== 'desk', touch = phone;
    await save(meaning, meaning === 'doggy', sid);
    await resetPair();
    await env.api('/words/api/settings', {code: 'es', gloss: 'en', changes: {direction: 'comprehension', new_per_day: 50,
      own_sentences_first: true, study_choice: {topic: '', levels: [1]}}});
    const ctx = await ctxOf(browser, B, phone ? 'phone' : 'desk', theme === 'dark');
    const page = await ctx.newPage();
    env.watch(page, tag);
    if (phone) await page.setViewportSize({width: 320, height: 640});

    console.log(`a)  ${tag}: the pair's page`);
    await page.goto(`${B}/words/es-en/`);
    await page.waitForSelector('[data-wl-sents-card]');
    eq((await page.locator('[data-wl-sents-open]').textContent()).trim(), 'Your sentences (1)', `${tag}: Your sentences (1)`);
    eq(await page.locator('[data-wl-sents-add]').getAttribute('href'), '/words/es-en/sentences/new', `${tag}: Add a sentence…`);
    assert(await page.locator('[data-wl-sents-first]').isChecked(), `${tag}: Your sentences first, on`);
    assert(await wide(page), `${tag}: nothing wider than the screen`);
    await page.locator('[data-wl-sents-card]').scrollIntoViewIfNeeded();
    if (SHOTS) await page.locator('[data-wl-sents-card]').screenshot({path: `${SHOTS}/study-pair-card-${tag}.png`});

    console.log(`b)  ${tag}: the study page, Another sentence draws his`);
    await page.goto(`${B}/words/es-en/study`);
    await until(() => cur(page), 'an exercise', {ms: 15000});
    let r = await cur(page);
    eq([r.unit, r.form], ['perro', 5], `${tag}: perro, the meaning chosen in a sentence`);
    eq((await page.locator('[data-wd-another]').textContent()).trim(), 'Another sentence · 4 more', `${tag}: five sentences, his among them`);
    assert(await wide(page), `${tag}: the card, the line and Another sentence fit`);
    await shot(page, `study-card-${tag}`);
    const shown = [r.sentence];
    for (let i = 0; i < 4; i++) {
      await press(page, '[data-wd-another]', touch);
      await until(async () => { const x = await cur(page); return x && !shown.includes(x.sentence) && x; }, 'another sentence', {ms: 8000});
      shown.push((await cur(page)).sentence);
    }
    eq(new Set(shown).size, 5, `${tag}: five sentences, none twice`);
    assert(shown.some(x => x.startsWith('mine:' + sid)), `${tag}: his among them (${shown.join(', ')})`);

    console.log(`c)  ${tag}: answered`);
    r = await cur(page);
    const front = r.sentence.startsWith('mine:');
    if (front) eq(r.answer, meaning, `${tag}: in front, the answer is his meaning`);
    else assert(shown.some(x => x.startsWith('mine:' + sid) && x !== r.sentence), `${tag}: his sentence is an earlier one`);
    await press(page, `#study-stage .ex-option:text-is("${r.answer}")`, touch);
    await press(page, '#btn-check', touch);
    await until(() => page.locator('#btn-next').isVisible(), 'Next', {ms: 8000});
    const item = front ? null : page.locator('[data-wd-earlier-item]').filter({hasText: SRC});
    if (!front) {
      eq(await item.count(), 1, `${tag}: his sentence among the earlier ones`);
      eq((await item.locator('[data-wd-earlier-translation]').textContent()).includes(DST), true, `${tag}: with its translation`);
      await item.locator('[data-wd-earlier-origin]').scrollIntoViewIfNeeded();
      await (touch ? item.locator('[data-wd-earlier-origin]').tap() : item.locator('[data-wd-earlier-origin]').click());
    } else {
      await press(page, '#btn-origin', touch);
    }
    await page.waitForSelector('.wd-sheet [data-wd-mine-edit]');
    assert((await page.locator('.wd-sheet').textContent()).includes('Your own sentence'), `${tag}: ⓘ says "Your own sentence"`);
    eq(await page.locator('.wd-sheet [data-bad]').count(), 0, `${tag}: no Bad sentence for his own`);
    await shot(page, `study-origin-${tag}`);
    await page.keyboard.press('Escape');
    await page.waitForSelector('.wd-sheet [data-wd-mine-edit]', {state: 'detached'});

    console.log(`d)  ${tag}: the cloud says his meaning`);
    // (the earlier sentences sit inside the stage too: the front one is the card's own [data-wd-sentence])
    const scope = front ? '#study-stage [data-wd-sentence]' : '[data-wd-earlier-item]:has-text("' + SRC + '")';
    if (phone && !front) {
      // one earlier sentence at a time on a phone: step to his
      for (let i = 0; i < 4 && !(await page.locator(scope).isVisible()); i++) await press(page, '[data-wd-earlier-prev]', true);
    }
    // the card's word: the marked one, open after the answer (form 5 marks it in colour); in an earlier sentence, its .wd-asked
    await press(page, `${scope} [data-wd-asked-open], ${scope} .wd-asked`, touch);
    await page.waitForSelector('[data-wd-cloud] [data-wd-cloud-here]');
    eq((await page.locator('[data-wd-cloud] [data-wd-cloud-here]').first().textContent()).replace(/\s+/g, ' ').trim(), 'Here ' + meaning,
       `${tag}: Here: ${meaning}`);
    await shot(page, `study-cloud-${tag}`);
    await page.keyboard.press('Escape');
    await page.waitForSelector('[data-wd-cloud]', {state: 'detached'}).catch(() => {});

    console.log(`e)  ${tag}: Edit… and back`);
    if (front) await press(page, '#btn-origin', touch);
    else await (touch ? item.locator('[data-wd-earlier-origin]').tap() : item.locator('[data-wd-earlier-origin]').click());
    await press(page, '.wd-sheet [data-wd-mine-edit]', touch);
    await page.waitForURL(u => u.pathname === `/words/es-en/sentences/${sid}`);
    eq(new URL(page.url()).search, '?from=study', `${tag}: his page, for the study page`);
    await page.waitForSelector('[data-ws-src-row] [data-ws-w]');
    await press(page, '[data-ws-cancel]', touch);
    await page.waitForURL(u => u.pathname === '/words/es-en/study');
    assert(true, `${tag}: Cancel comes back to the study page`);
    // perro answered, the session has nothing more: the page says so
    await until(async () => (await cur(page)) || await page.locator('#study-done').isVisible(), 'the study page again', {ms: 15000});

    console.log(`f)  ${tag}: + Add a word's sheet`);
    await press(page, '[data-wd-add]:visible', touch);
    await page.waitForSelector('[data-wd-add-sentence]');
    eq(await page.locator('[data-wd-add-sentence]').getAttribute('href'), '/words/es-en/sentences/new?from=study',
       `${tag}: add a sentence of your own…, back to the study page`);
    assert(await wide(page), `${tag}: the sheet fits`);
    await shot(page, `study-add-${tag}`);
    await page.keyboard.press('Escape');

    console.log(`g)  ${tag}: the tick`);
    await page.goto(`${B}/words/es-en/`);
    await page.waitForSelector('[data-wl-sents-first]');
    await press(page, '[data-wl-sents-first]', touch);
    await until(async () => ((await pairJson()).settings || {}).own_sentences_first === false, 'the tick saved off', {ms: 8000});
    assert(true, `${tag}: off, saved in the pair's settings`);
    await page.reload();
    await page.waitForSelector('[data-wl-sents-first]');
    assert(!(await page.locator('[data-wl-sents-first]').isChecked()), `${tag}: off after a reload`);
    await press(page, '[data-wl-sents-first]', touch);
    await until(async () => ((await pairJson()).settings || {}).own_sentences_first === true, 'on again', {ms: 8000});
    assert(true, `${tag}: on again`);
    await ctx.close();
  }

  console.log('h)  nothing went wrong');
  eq(env.errors, [], 'no page error, no failed request');
  assert(await env.configSame(), 'the checkout\'s config/ as it was');
} catch (e) {
  failure = e;
} finally {
  try { await browser?.close(); } catch (_) {}
  await env.close();
}
if (failure) { console.log(String(failure.stack || failure)); console.log('\n' + env.log.slice(-30).join('')); failed(failure.message); }
done();
