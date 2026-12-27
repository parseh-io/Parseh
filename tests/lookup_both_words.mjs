// SPDX-License-Identifier: GPL-3.0-or-later
// tests/lookup_both_words.mjs -- both lookups at hand in the Words door's cloud (a0.8.7, the owner's order of 12-26;
// lib/lookupboth.js, lib/wordsafter.js).  Driven on the real hub of tests/words_after_harness.py (an Italian-English
// pack and an Italian dictionary in a temporary tree), with a mouse at 1280 and a finger at 390, light and dark: after
// the answer, a tap on a word the pack has no entry for opens the readers' entries; under each of the three states the
// cloud's answer is the chosen lookup's, "What the other lookup finds" asks the other there and then (established,
// new), and "both" draws the other's answer under it only where they differ.  Every text readable (4.5:1).  The word
// tapped is the one tests/words_after.mjs taps; its two answers are read from the server, never written here.
// Shots into SHOTS (default ~/.cache/parseh-a087-lookup-both/shots).
//
//   CHROME_BIN=<chromium> PARSEH_PYTHON=<python> deno run --allow-all tests/lookup_both_words.mjs
import { chromium } from 'npm:playwright-core@1.52.0';
import { startServer } from './lib/server.mjs';
import { until } from './lib/check.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const SHOTS = Deno.env.get('SHOTS') || Deno.env.get('HOME') + '/.cache/parseh-a087-lookup-both/shots';
await Deno.mkdir(SHOTS, {recursive: true});
let passed = 0, failed = 0;
const ok = (c, m) => { if (c) { passed++; console.log('ok   ' + m); } else { failed++; console.log('FAIL ' + m); } };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';
const hub = await startServer({harness: 'tests/words_after_harness.py', build: ['build', '{tree}'],
  args: ['serve', '{tree}', '{port}'], ready: '/__activity', ms: 90000});
const TMP = hub.tree, B = hub.base;
const errors = [];
const api = async (path, body) => {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  return r.json().catch(() => null);
};
const choose = v => api('/__prefs', {settings: {'dict_lookup:it': {v, at: Date.now() / 1000}}, by: 'test'});
const old = '2026-01-10T09:00:00+00:00';
const mature = (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
  state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
  history: Array.from({length: k}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))});
const SENT = 'Il cane dorme sul divano rosso.', WORD = 'dorme';
async function drawn() {
  await Deno.remove(`${TMP}/words/it-en/schedule`, {recursive: true}).catch(() => {});
  await Deno.mkdir(`${TMP}/words/it-en/schedule`, {recursive: true});
  for (let k = 0; k < 80; k++) {
    await Deno.writeTextFile(`${TMP}/words/it-en/schedule/cane.json`, JSON.stringify(mature('cane', k)));
    const r = await api('/words/api/next', {code: 'it', gloss: 'en', filter: {}});
    if (r && r.unit === 'cane' && r.form === 5 && r.sentence_view && r.sentence_view.text === SENT) return r;
  }
  throw Error('the wanted exercise was never drawn');
}
const lum = c => { const v = c.match(/[\d.]+/g).slice(0, 3).map(Number).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; });
  return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
const readable = async (p, sel, what) => {
  const i = await p.evaluate(s => {
    const e = document.querySelector(s); if (!e) return null;
    let g = e, bg = 'rgba(0, 0, 0, 0)';
    while (g && /rgba\(0, 0, 0, 0\)|transparent/.test(bg)) { bg = getComputedStyle(g).backgroundColor; g = g.parentElement; }
    return {ink: getComputedStyle(e).color, bg: /rgba\(0, 0, 0, 0\)/.test(bg) ? 'rgb(255, 255, 255)' : bg};
  }, sel);
  if (!i) { ok(false, `${what}: ${sel} is there to be read`); return; }
  const x = lum(i.ink), y = lum(i.bg), r = (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
  ok(r >= 4.5, `${what}: readable, ${r.toFixed(1)}:1`);
};

const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
try {
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'comprehension'}});
  // the word's two answers, read from the server as the cloud asks them
  await choose('established');
  const j = await api('/words/api/dict', {code: 'it', gloss: 'en', text: WORD, sentence: SENT, lookup: 'other'});
  const L = (j && j.lookups) || {};
  ok(L.has === true && L.reads === true, `the cloud's answer read the choice (has ${L.has}, reads ${L.reads})`);
  const differs = !!(j && j.also && !j.also.same);
  // a word of the sentence the pack has, other than the one asked (a0.8.7, 27 December: the control on every tap);
  // the fixture's sentences hold one pack word each, so this suite gives its own copy of the pack a second one (never divano: the fixture gives it a help button instead)
  const DECK = 'rosso';
  const put = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args: ['-c',
    "import sqlite3,sys\nc=sqlite3.connect(sys.argv[1])\nc.execute(\"INSERT INTO word(key,head,pos,rank,level,gloss) VALUES('rosso','rosso','adj',100,1,'red')\")\nc.commit()",
    `${TMP}/corpus/it-en.words.db`]}).output();
  const dk = await api('/words/api/look', {code: 'it', gloss: 'en', text: DECK, sentence: SENT, at: SENT.indexOf(DECK), closed: 'cane'});
  ok(put.success && dk && dk.state === 'ok' && dk.entries[0].from === 'pack', `a word of the sentence the pack has: ${DECK}`);
  console.log(`the word's two answers ${differs ? 'differ' : 'agree'} (the established one: ${JSON.stringify((j.words || []).map(w => (w.hits || []).map(h => h.headword)))})`);
  for (const t of ['light', 'dark']) {
    for (const phone of [false, true]) {
      const where = `${phone ? 'phone 390' : 'computer 1280'} ${t}`;
      const ctx = await br.newContext(phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
                                               userAgent: ANDROID, colorScheme: t} : {viewport: {width: 1280, height: 800}, colorScheme: t});
      await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
      await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
      await ctx.addInitScript(([m, th]) => { try { localStorage.setItem('parseh_mode', m); localStorage.setItem('parseh_theme', th); } catch (e) {} },
                              [phone ? 'mobile' : 'browser', t]);
      await api('/__prefs', {settings: {parseh_theme: {v: t, at: Date.now() / 1000}}, by: 'test'});
      for (const state of ['established', 'new', 'both']) {
        await choose(state);
        const r = await drawn();
        const p = await ctx.newPage();
        p.on('pageerror', e => errors.push(`${where} ${state}: ${e.message}`));
        await p.goto(`${B}/words/it-en/study`);
        await until(() => p.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 'the exercise', {ms: 10000});
        const press = loc => phone ? loc.tap() : loc.click();
        // THE CONTROL ON EVERY TAP: before the answer on a word the pack has not and on one it has, after it on that one
        const tapped = async (word, when) => {
          await press(p.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: new RegExp('^' + word + '$')}).first());
          const cl = p.locator('[data-wd-cloud]'), what = `words ${where} "${state}" ${when}, ${word}`;
          await cl.locator('[data-wd-entry]').first().waitFor({timeout: 8000}).catch(() => {});
          if (state === 'both') { await sleep(300); ok(await cl.locator('.lkb-ask').count() === 0, `${what}: under "both" nothing to ask`); }
          else {
            const b = cl.locator('.lkb-ask');
            const has = await b.waitFor({timeout: 5000}).then(() => true, () => false);
            ok(has && await b.count() === 1, `${what}: "What the other lookup finds", once`);
            if (has) {
              await readable(p, '[data-wd-cloud] .lkb-ask', `${what}: the control`);
              await press(b);
              ok(await cl.locator('.lkb-same, .lkb-head').first().waitFor({timeout: 20000}).then(() => true, () => false), `${what}: pressed, it says what the other finds`);
            }
          }
          await p.keyboard.press('Escape');
          await until(() => cl.count().then(n => !n), 'the cloud closed', {ms: 4000});
        };
        await tapped(WORD, 'before the answer');
        await tapped(DECK, 'before the answer');
        await press(p.locator(`#study-stage .ex-option[data-correct="0"]`).first());
        await press(p.locator('#btn-check'));
        await until(() => p.locator('#study-result').textContent().then(x => /^(Not quite|Right)/.test(x)).catch(() => false), 'the verdict', {ms: 8000});
        await p.keyboard.press('Escape').catch(() => {});
        await tapped(DECK, 'after the answer');
        await press(p.locator('#study-stage [data-wd-sentence] .wd-w', {hasText: WORD}).first());
        const c = p.locator('[data-wd-cloud]');
        const got = await until(() => c.locator('[data-wd-dict]').count(), 'the readers\' entries', {ms: 8000}).then(() => true, () => false);
        ok(got, `words ${where} "${state}": the tap opens the readers' entries (form ${r.form})`);
        const used = state === 'new' ? 'new' : 'established', other = used === 'new' ? 'established' : 'new';
        const wrap = c.locator('[data-lookup-both]').first();
        if (state !== 'both' || differs) ok(await wrap.waitFor({timeout: 10000}).then(() => true, () => false) && await wrap.getAttribute('data-lookup-both') === used,
           `words ${where} "${state}": the answer is the ${used} lookup's`);
        if (state === 'both') {
          await sleep(300);
          if (differs) ok(await c.locator('.lkb[data-lookup-also="new"] .lkb-head').count() === 1, `words ${where} "both": the new lookup's answer under it`);
          else ok(await c.locator('.lkb-head, .lkb-same').count() === 0, `words ${where} "both": they agree, nothing more`);
        } else {
          const ask = c.locator('.lkb-ask').first();
          const has = await ask.waitFor({timeout: 10000}).then(() => true, () => false);
          ok(has, `words ${where} "${state}": "What the other lookup finds" under the answer`);
          if (has) {
            await readable(p, '[data-wd-cloud] .lkb-ask', `words ${where} "${state}": the control`);
            await press(ask);
            await c.locator('.lkb-same, .lkb-head').first().waitFor({timeout: 30000}).catch(() => {});
            const cap = other === 'new' ? 'The new lookup' : 'The established lookup';
            const said = await c.locator(differs ? '.lkb-head' : '.lkb-same').first().innerText().catch(() => '');
            ok(said === cap + (differs ? ' finds:' : ' finds the same.'), `words ${where} "${state}": pressed, "${said}"`);
            await readable(p, differs ? '[data-wd-cloud] .lkb-head' : '[data-wd-cloud] .lkb-same', `words ${where} "${state}": the answer`);
            const bx = await c.locator('.lkb').first().boundingBox();
            ok(bx && bx.x >= 0 && bx.x + bx.width <= (phone ? 390 : 1280), `words ${where} "${state}": inside the window`);
          }
        }
        await c.locator('.lkb').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/words-cloud-${phone ? 'app-390' : 'computer-1280'}-${t}-${state}.png`});
        await p.close();
      }
      await ctx.close();
    }
  }
  await choose('established');
  ok(!errors.length, 'no page errors' + (errors.length ? ': ' + errors.join(' | ') : ''));
} finally {
  await br.close();
  await hub.stop();
}
console.log(`\nlookup_both_words: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
if (failed) Deno.exit(1);
