// SPDX-License-Identifier: GPL-3.0-or-later
/* YOUR OWN SENTENCES IN THE APP (a0.8.5, the seven points: 6; docs/words.md "Your own sentences").

   A REAL install in the app mode (tests/lib/applaunch.mjs), on a PHONE and on a TABLET, light and dark, with the Italian
   practice pack of tests/words_list_harness.py on it:

     1  Add a sentence: the two sides typed, Show the words; cane and pane proposed ticked; a word tapped opens its
        sheet from the foot; ANDROID'S BACK closes the sheet and leaves the page as it was;
     2  the word tied tap-then-tap inside the sheet, a meaning of his own typed; Done; Save; the list shows it;
     3  Edit…, a change, then Android's back: it asks once before leaving;
     4  every control a finger's height, nothing wider than the screen, in both themes.

     deno run --allow-all tests/app_words_own_sentences.mjs        (WORDS_SHOTS=<dir> keeps the pictures) */
import { startDevice } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
let n = 0;
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
function eq(got, want, words) {
  const same = JSON.stringify(got) === JSON.stringify(want);
  check(same, words + (same ? '' : '\n   got  ' + JSON.stringify(got) + '\n   want ' + JSON.stringify(want)));
}
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(200);
  }
}
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return new TextDecoder().decode(out.stdout);
}
const small = (page, scope) => page.evaluate(s => [...document.querySelectorAll(s + ' button, ' + s + ' a.wd-btn, ' + s + ' input[type=text]')]
  .filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 47.5)
  .map(b => b.tagName + '«' + (b.textContent || b.placeholder).trim().slice(0, 20) + '» ' + Math.round(b.getBoundingClientRect().height)), scope);
const widest = page => page.evaluate(() => {
  const W = document.documentElement.clientWidth;
  return [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length)
    .map(e => ({e: e.tagName + '.' + e.className, r: Math.round(e.getBoundingClientRect().right)})).filter(x => x.r > W + 1).slice(0, 5);
});
async function theme(page, want) {
  for (let i = 0; i < 4; i++) {
    const now = await page.evaluate(() => document.documentElement.getAttribute('data-theme') || 'auto');
    if (now === want) return true;
    await page.evaluate(() => { const b = [...document.querySelectorAll('[data-parseh-theme]')].find(x => x.getClientRects().length); b && b.click(); });
    await sleep(150);
  }
  return (await page.evaluate(() => document.documentElement.getAttribute('data-theme'))) === want;
}

for (const form of ['phone', 'tablet']) {
  const dev = await startDevice({tree: 'empty', form, keep: !!Deno.env.get('KEEP_RUN')});
  try {
    await py(['tests/words_list_harness.py', 'pack', dev.tree + '/corpus/it-en.words.db']);
    const page = dev.page || await dev.newPage(form);
    dev.page = page;
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('dialog', d => { page.dialogs = (page.dialogs || 0) + 1; d[page.answer || 'dismiss'](); });
    for (const look of ['light', 'dark']) {
      console.log(`${form}, ${look}`);
      /* ---------------- 1 ---------------- */
      await dev.open('/words/it-en/sentences/new');
      await page.waitForSelector('[data-ws-src]');
      check(await theme(page, look), `${form}: the ${look} theme`);
      check(await page.evaluate(() => document.documentElement.hasAttribute('data-app')), `${form}: the app mode`);
      eq(await page.getAttribute('#ws-root', 'data-ws-layout'), 'narrow', `${form}: the app takes the narrow layout`);
      await page.fill('[data-ws-src]', 'Il cane mangia il pane.');
      await page.fill('[data-ws-dst]', 'The dog eats the bread.');
      await page.locator('[data-ws-read]').tap();
      await page.waitForSelector('[data-ws-w="1"]');
      eq(await page.$$eval('[data-ws-src-row] .ws-on', bs => bs.map(b => b.firstChild.textContent)), ['cane', 'pane'], `${form}: cane and pane proposed`);
      await page.locator('[data-ws-w="2"]').tap();
      await page.waitForSelector('[data-ws-word-sheet]');
      await dev.back();
      await page.waitForSelector('[data-ws-word-sheet]', {state: 'detached', timeout: 5000});
      check(/\/sentences\/new$/.test(page.url()) && await page.locator('[data-ws-w="2"]').isVisible(), `${form}: Android's back closes the sheet, the page stays`);
      /* ---------------- 2 ---------------- */
      await page.locator('[data-ws-w="2"]').tap();
      await page.waitForSelector('[data-ws-word-sheet] [data-ws-panel="2"]');
      await page.fill('[data-ws-word-sheet] [data-ws-other]', 'to eat');
      await page.locator('[data-ws-word-sheet] [data-ws-pt="2"]').tap();
      await until(() => page.getAttribute('[data-ws-word-sheet] [data-ws-pt="2"]', 'aria-pressed').then(v => v === 'true'), 4000, 'the tie');
      check(true, `${form}: mangia tied to "eats" by two taps in the sheet`);
      eq(await small(page, '[data-ws-word-sheet]'), [], `${form}: every control of the sheet a finger's height`);
      const box = await page.locator('[data-ws-word-sheet] .wd-sheet').boundingBox();
      const vw = await page.evaluate(() => document.documentElement.clientWidth);
      check(box.x >= 0 && box.x + box.width <= vw + 1, `${form}: the sheet fits (${Math.round(box.width)} of ${vw} px)`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${look}-sheet.png`});
      await page.locator('[data-ws-done]').tap();
      await page.waitForSelector('[data-ws-word-sheet]', {state: 'detached'});
      eq(await small(page, '#ws-root'), [], `${form}: every control of the page a finger's height`);
      eq(await widest(page), [], `${form}: nothing wider than the screen`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${look}.png`, fullPage: true});
      await page.locator('[data-ws-save]').tap();
      await page.waitForURL(/\/sentences\?saved=/);
      await page.waitForSelector('[data-ws-row]');
      check((await page.textContent('[data-ws-row]')).includes('mangia — to eat'), `${form}: saved, the list shows it`);
      eq(await widest(page), [], `${form}: the list fits`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${look}-list.png`, fullPage: true});
      /* ---------------- 3 ---------------- */
      await page.locator('[data-ws-row] [data-ws-edit]').first().tap();
      await page.waitForSelector('[data-ws-w].ws-on');
      await page.fill('[data-ws-dst]', 'The dog eats the good bread.');
      page.dialogs = 0; page.answer = 'dismiss';
      await dev.back();
      await sleep(400);
      eq(page.dialogs, 1, `${form}: with a change, Android's back asks once`);
      check(/\/sentences\/[0-9a-f]{8}$/.test(page.url()), `${form}: and stays when the answer is no`);
      page.answer = 'accept';
      await dev.back();
      await until(async () => !/\/sentences\/[0-9a-f]{8}$/.test(page.url()), 5000, 'leaving');
      check(true, `${form}: and leaves when the answer is yes`);
      page.answer = 'dismiss';
      /* ---------------- 4: the pair's page and the study page (the hooks) ---------------- */
      await dev.open('/words/it-en/');
      await page.waitForSelector('[data-wl-sents-card]');
      eq((await page.textContent('[data-wl-sents-open]')).trim(), 'Your sentences (1)', `${form}: the pair's page, Your sentences (1)`);
      check(await page.isChecked('[data-wl-sents-first]'), `${form}: Your sentences first, on`);
      eq(await small(page, '[data-wl-sents-card]'), [], `${form}: the card's controls a finger's height`);
      eq(await widest(page), [], `${form}: the pair's page fits`);
      if (SHOTS) { await page.locator('[data-wl-sents-card]').scrollIntoViewIfNeeded();
        await page.locator('[data-wl-sents-card]').screenshot({path: `${SHOTS}/app-${form}-${look}-pair-card.png`}); }
      await dev.open('/words/it-en/study');
      // mangia, typed by him with his sentence, waits first in the session; its one sentence is his
      const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 15000, 'a card');
      eq([r.unit, String(r.sentence).slice(0, 5)], ['mangia', 'mine:'], `${form}: mangia's card, in his sentence`);
      eq(await widest(page), [], `${form}: the study page fits`);
      await page.locator('#btn-origin').tap();
      await page.waitForSelector('.wd-sheet [data-wd-mine-edit]');
      check((await page.textContent('.wd-sheet')).includes('Your own sentence'), `${form}: ⓘ says "Your own sentence", with Edit…`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${look}-study-origin.png`});
      await dev.back();
      await page.waitForSelector('.wd-sheet [data-wd-mine-edit]', {state: 'detached', timeout: 5000});
      await page.locator('[data-wd-add]:visible').first().tap();
      await page.waitForSelector('[data-wd-add-sentence]');
      eq(await page.getAttribute('[data-wd-add-sentence]', 'href'), '/words/it-en/sentences/new?from=study', `${form}: + Add's sheet: add a sentence of your own…`);
      eq(await widest(page), [], `${form}: the sheet fits`);
      if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${look}-study-add.png`});
      await dev.back();
      await page.waitForSelector('[data-wd-add-sentence]', {state: 'detached', timeout: 5000});
      check(true, `${form}: Android's back closes it`);
      // the next round starts clean
      const list = await page.evaluate(() => fetch('/words/api/own-list?code=it&gloss=en').then(r => r.json()));
      for (const r of list.sentences) {
        await page.evaluate(id => fetch('/words/api/own-delete', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({code: 'it', gloss: 'en', id, where: 'everywhere'})}), r.id);
      }
    }
    eq(errors, [], `${form}: no page error`);
  } finally {
    await dev.close();
  }
}
console.log(`app_words_own_sentences: ${n} passed`);
