// SPDX-License-Identifier: GPL-3.0-or-later
// "OPEN IN THE DICTIONARY" ON THE TEXTS SHELF (a0.8.7, lib/texts.js through lib/dictlink.js): a text's chunk, opened,
// has the control the readers have, with the chunk, its sentence and its place there -- driven on the real page over
// tests/glossjob_harness.py (no dictionary needed: the control is the page's), a text kept through its own door and
// its sentences written into the tree's store:
//   * the computer's browser at 1280, light and dark: the chunk «dorme.» of «Il gatto dorme.» -> /dictionary/it/
//     ?q=dorme&s=Il gatto dorme.&at=9 (the full stop is not the word), a new tab (target _blank);
//   * the app at 390, light and dark: a tap opens the Dictionary in the sheet (its address + &frame=sheet), "← Back to
//     the text" closes it and the chunk's sheet is still open;
//   * no page error, nothing asked off this computer.
//     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/texts_dictlink.mjs
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, helper, onPage, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const KEY = 'glossjob-test-key-0123456789abcdefghij';
// a soft check, as the suite's own ok() was: a failure is said with what was seen and the suite goes on
const ok = (c, m, d) => check(c, m, c || !d ? undefined : d);

const TMP = await Deno.makeTempDir({prefix: 'parseh-txdl-'});
await helper('the tree built (tests/glossjob_harness.py build)', PY, ['tests/glossjob_harness.py', 'build', TMP]);
// two servers over the one tree, through the one launcher: the computer's, and the app's (--app answers the app alone)
const up = app => startServer({harness: 'tests/glossjob_harness.py', args: ['serve', TMP, '{port}'].concat(app ? ['--app'] : []),
                               ready: '/', stdout: 'null'}).then(hub => ({hub, B: hub.base}));
const HUBS = {computer: await up(false), app: await up(true)};
const B = HUBS.computer.B;
const nt = await (await fetch(B + '/texts/api/new', {method: 'POST', headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({text: 'Il gatto dorme. Il cane abbaia.', code: 'it', gloss: 'en', title: 'Gatto'})})).json();
ok(nt.ok, 'a text kept on the shelf through its own door');
await helper("the text's two sentences kept in the tree's store", PY, ['-c', String.raw`
import sys
sys.path[:0] = ['lib', 'tests']
import texts
from test_glossdoubt import doubt
texts.STORE = sys.argv[1]
texts.keep_sentence("it", "en", "Il gatto dorme.", {"chunks": [{"fa": "Il gatto", "en": "the cat"},
    {"fa": "dorme.", "en": "is asleep", "voc": r"\dw{dormire}{} to sleep", "doubt": doubt(silent=True)}], "by": "parseh"}, None)
texts.keep_sentence("it", "en", "Il cane abbaia.", {"chunks": [{"fa": "Il cane", "en": "the dog", "doubt": doubt()},
    {"fa": "abbaia.", "en": "barks", "doubt": doubt(silent=True), "reviewed": {"by": "x", "outcome": "kept", "dv": 1}}], "by": "parseh"}, None)
`, TMP + '/texts']);
// a text in each right-to-left language, with a romanised line that ends in a full stop
const RTL = [];
for (const [code, fa, tr, en] of [['fa', 'او رفت.', 'u raft.', 'He left.'], ['ar', 'ذهب الولد.', 'dhahaba l-waladu.', 'The boy left.']]) {
  const k = await (await fetch(B + '/texts/api/new', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({text: fa, code, gloss: 'en', title: code})})).json();
  await helper(`a ${code} text kept`, PY, ['-c', String.raw`
import sys
sys.path[:0] = ['lib']
import texts
texts.STORE = sys.argv[1]
texts.keep_sentence(sys.argv[2], "en", sys.argv[3], {"chunks": [{"fa": sys.argv[3], "tr": sys.argv[4], "en": sys.argv[5]}], "by": "parseh"}, None)
`, TMP + '/texts', code, fa, tr, en]);
  RTL.push([code, `/texts/${k.text.folder}/${k.text.id}/`]);
}
const PATH0 = `/texts/${nt.text.folder}/${nt.text.id}/`;

const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], away = [];
try {
  for (const [w, h, app] of [[1280, 900, false], [390, 844, true]]) for (const t of ['light', 'dark']) {
    const tag = `${app ? 'app 390' : 'computer 1280'} ${t}`;
    const ctx = await br.newContext(app ? {viewport: {width: w, height: h}, isMobile: true, hasTouch: true, deviceScaleFactor: 2, colorScheme: t}
                                        : {viewport: {width: w, height: h}, colorScheme: t});
    const BB = HUBS[app ? 'app' : 'computer'].B;
    if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: BB}]);
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
    ctx.on('request', r => { const u = r.url(); if (!/^(https?:\/\/127\.0\.0\.1:\d+\/|data:|blob:|about:)/.test(u)) away.push(u); });
    const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(`${tag}: ${e.message}`));
    await p.goto(BB + PATH0);
    await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
      if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
    // a timeout here is the check's red: the check below says it, with the theme the page wore
    const late = await onPage(p, x => document.documentElement.getAttribute('data-theme') === x, t, `${tag}: the page wearing ${t}`,
                              {ms: 8000}).then(() => '', e => e.message);
    const drawn = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
    const lum = (drawn[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
    ok(drawn[0] === t && (lum < 100) === (t === 'dark'), `${tag}: drawn ${t} (${drawn.join(', ')})`, late);
    // the text drawn and the link's file loaded: a timeout is the check below's red (no control in the sheet)
    const unread = await onPage(p, () => !!(window.ParsehDictLink && document.querySelector('.tx-c')), null,
                                `${tag}: the text drawn and lib/dictlink.js loaded`, {ms: 15000}).then(() => '', e => e.message);
    // the reader's decision (lib/glossdoubt.py unsure): a sure chunk's record and a reviewed one's are no mark
    const unsure = await p.locator('.tx-doubt').evaluateAll(l => l.map(e => e.querySelector('.tx-fa').textContent + ' | ' + e.title));
    ok(unsure.length === 1 && /^dorme\. \| .*name none of its words/.test(unsure[0]), `${tag}: only the chunk Parseh was not sure of is marked, with its reason (${JSON.stringify(unsure)})`);
    const c = p.locator('.tx-c', {hasText: 'dorme.'}).first();
    if (app) await c.tap(); else await c.click();
    const sheetSays = await p.locator('.tx-sheet:not([hidden])').innerText();
    ok(/dormire to sleep/.test(sheetSays) && !/\\dw/.test(sheetSays), `${tag}: the sheet has the chunk's vocabulary line, drawn (${JSON.stringify(sheetSays)})`);
    ok(/not sure of this gloss: .*name none of its words/.test(sheetSays), `${tag}: and why Parseh was not sure, in words a finger can reach`);
    const link = p.locator('.tx-sheet:not([hidden]) .pz-dictlink').first();
    const none = await link.waitFor({timeout: 10000}).then(() => '', e => String(e.message).split('\n')[0]);
    ok(await link.count() === 1, `${tag}: the chunk's sheet has "Open in the Dictionary"`, [unread, none].filter(Boolean).join('; '));
    if (!(await link.count())) { await ctx.close(); continue; }
    const href = await link.getAttribute('href'), u = new URL(href, BB);
    ok(u.pathname === '/dictionary/it/' && u.searchParams.get('q') === 'dorme' && u.searchParams.get('s') === 'Il gatto dorme.' &&
       u.searchParams.get('at') === '9', `${tag}: its address: the chunk, its sentence, its place (${decodeURIComponent(u.search)})`);
    // a chunk of two words: a row a word, each with its own place in the sentence, never the chunk
    const two = p.locator('.tx-c', {hasText: 'Il gatto'}).first();
    if (app) await two.tap(); else await two.click();
    await p.locator('.tx-sheet:not([hidden]) .pz-dictlink').first().waitFor({timeout: 10000}).catch(() => {});
    const each = await p.locator('.tx-sheet:not([hidden]) .pz-dictlink').evaluateAll(l => l.map(a => { const u = new URL(a.href); return u.searchParams.get('q') + '@' + u.searchParams.get('at'); }));
    ok(each.join(' ') === 'Il@0 gatto@3', `${tag}: "Il gatto": a link a word (${each.join(' ')})`);
    if (app) await c.tap(); else await c.click();
    await link.waitFor({timeout: 10000}).catch(() => {});
    const q = await ctx.newPage();
    for (const [code, path] of RTL) {
      await q.goto(BB + path);
      await q.waitForSelector('.tx-tr', {timeout: 15000});
      const at = await q.evaluate(() => { const n = document.querySelector('.tx-tr').firstChild, x = i => { const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 1); return r.getBoundingClientRect().left; };
        return [n.data, x(0), x(n.length - 1)]; });
      check(/\.$/.test(at[0]) && at[2] > at[1], `${tag}: ${code}: the romanised line's full stop is at its right end (${at.join(', ')})`);
    }
    if (app) {
      const took = await q.evaluate(() => window.ParsehPage.onBack());
      await q.waitForURL(u => u.pathname !== RTL[1][1], {timeout: 15000}).catch(() => {});
      check(took === true && new URL(q.url()).pathname === '/texts/', `${tag}: the app's Back from a text goes to Texts (${new URL(q.url()).pathname})`);
    }
    await q.close();
    if (!app) {
      check(await link.getAttribute('target') === '_blank', `${tag}: a new tab on a computer`);
    } else {
      await link.tap();
      const noFrame = await p.locator('.pz-dlsheet iframe').waitFor({timeout: 10000}).then(() => '', e => String(e.message).split('\n')[0]);
      const src = noFrame ? '' : await p.locator('.pz-dlsheet iframe').getAttribute('src');
      check(src === href + '&frame=sheet', `${tag}: the Dictionary in the sheet, frame=sheet in its address`, src || noFrame);
      const noBack = await p.locator('.pz-dlsheet [data-pz-dlback]').tap({timeout: 10000}).then(() => '', e => String(e.message).split('\n')[0]);
      // the sheet gone is the state the old 300 ms waited for; a timeout is the check's red
      const stays = noBack || await onPage(p, () => !document.querySelector('.pz-dlsheet'), null, `${tag}: the Dictionary's sheet closed`,
                                           {ms: 5000}).then(() => '', e => e.message);
      check(!(await p.locator('.pz-dlsheet').count()) && await p.locator('.tx-sheet:not([hidden])').count() === 1,
         `${tag}: "← Back to the text" closes it, the chunk's sheet still open`, stays);
    }
    await ctx.close();
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'nothing asked off this computer', away.slice(0, 3).join(' '));
} finally {
  await br.close();
  for (const h of Object.values(HUBS)) await h.hub.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
done();
