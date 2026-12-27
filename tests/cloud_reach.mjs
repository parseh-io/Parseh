// SPDX-License-Identifier: GPL-3.0-or-later
// Needs: dict:fa
// EVERY PART OF THE DICTIONARY PANEL CAN BE REACHED (a0.8.7; the browser-tests lane's mt_choice found the machine's
// reading and its credit past the panel's edge at 1280x900).  The panel is filled with the longest answer a word can
// give: the server's own answer for a word of the fixture book and video (core's dictionaries, bare install), each word
// three times over with its entries three times over, and the translated sentences three times (the page's own
// renderer draws it: the answer is changed on its way to the page, never the page).  Then, in the reader and the
// player, on a computer's browser at 1280x900 and 1024x640 and in the mobile sheet at 390, light and dark:
//   - the cloud (the sheet) is inside the window, nothing of it drawn outside;
//   - its panel scrolls only when the cloud already takes the room on its side of the word (it grows to the window
//     first, then scrolls: a0.8.7's 44vh held it short of the room it had);
//   - the panel's last element, scrolled into the panel's own box, is inside it and is what a pointer there hits.
//     CHROME_BIN=… PARSEH_PYTHON=… [CLOUD_DATA=<dir with dict/>] deno run --allow-all tests/cloud_reach.mjs
//     (the dictionaries: CLOUD_DATA's, else the checkout's own dict/ -- the full set-up's)
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, helper, onPage, still, skip, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const isFile = f => { try { return Deno.statSync(f).isFile; } catch (_e) { return false; } };
const DATA = Deno.env.get('CLOUD_DATA') || (isFile(ROOT + '/dict/fa.db') ? ROOT : '');
const SHOTS = Deno.env.get('SHOTS') || '';
// a soft check, as the suite's own ok() was: a failure is said with what was seen and the suite goes on
const ok = (c, m, d) => check(c, m, c || !d ? undefined : d);
if (!DATA) skip('no Persian dictionary here (dict/fa.db, the full set-up\'s), and CLOUD_DATA unset');
const TMP = await Deno.makeTempDir({prefix: 'parseh-cloud-reach-'});
const b = await helper('the tree built (tests/glossjob_harness.py build)', PY, ['tests/glossjob_harness.py', 'build', TMP]);
const MADE = JSON.parse(b.out.trim().split('\n').pop());
// every gloss blanked, so a word's cloud is the dictionary's panel
await helper('every gloss blanked, the reader built again', PY, ['-c', String.raw`
import json, sys
sys.path[:0] = ['tests', 'lib', 'markdown/exlex']
import texwrite as X, mobile_harness
from pathlib import Path
b = Path(sys.argv[1]); p = str(b / 'ch1.tex')
for k, r in enumerate(X.read_chunks(p)):
    if r['macro'] != 'chp':
        X.edit_chunk(p, k, {f: '' for f in ('kana', 'tr', 'voc', 'en') if f in r['fields']})
mobile_harness.built_reader(b)
a = Path(sys.argv[2]) / 'annotations.json'; d = json.loads(a.read_text())
for sg in d['segments']:
    for c in sg.get('chunks') or []:
        if isinstance(c, dict):
            for f in ('en', 'voc', 'tr', 'note'):
                c.pop(f, None)
a.write_text(json.dumps(d, ensure_ascii=False))
`, MADE.book_dir, MADE.video_dir]);
const hub = await startServer({harness: 'tests/glossjob_harness.py', args: ['serve', TMP, '{port}', '--data', DATA, '--dict-only'],
                               ready: '/', stdout: 'null'});
const B = hub.base;
const FAKE_YT = `window.YT = {Player: function (el, o) { var p = this; this.getCurrentTime = function () { return 0; };
  this.getDuration = function () { return 600; }; this.getPlayerState = function () { return 2; };
  ['playVideo','pauseVideo','seekTo','setPlaybackRate','mute','unMute','setVolume'].forEach(function (n) { p[n] = function () {}; });
  setTimeout(function () { o && o.events && o.events.onReady && o.events.onReady({target: p}); }, 50); }};
  if (window.onYouTubeIframeAPIReady) setTimeout(window.onYouTubeIframeAPIReady, 0);`;
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], away = [];
const longest = j => {
  if (!j || !j.ok || !Array.isArray(j.words) || !j.words.length) return j;
  const three = a => [].concat(a, a, a);
  j.words = three(j.words).map(w => Object.assign({}, w, {hits: three(w.hits || [])}));
  if (Array.isArray(j.pairs) && j.pairs.length) j.pairs = three(j.pairs).slice(0, 9);
  return j;
};
// the measure, in the page: the cloud or the sheet, its scrolling panel, and the panel's last element
const MEASURE = () => {
  const vh = innerHeight, vw = innerWidth;
  const c = [...document.querySelectorAll('#cloud, .m-dsheet')].find(e => e.offsetParent !== null || getComputedStyle(e).position === 'fixed' && !e.hidden && e.getClientRects().length);
  if (!c) return null;
  const panel = c.querySelector('.dict') || c;
  const sc = panel.scrollHeight > panel.clientHeight + 1 ? panel : (c.scrollHeight > c.clientHeight + 1 ? c : panel);
  let last = panel;
  while (last.lastElementChild) {
    const kids = [...last.children].filter(k => k.getClientRects().length && k.getBoundingClientRect().height > 0);
    if (!kids.length) break;
    last = kids[kids.length - 1];
  }
  const cr = c.getBoundingClientRect();
  return {vh, vw, cloud: [cr.left, cr.top, cr.right, cr.bottom].map(Math.round), scrolls: sc.scrollHeight > sc.clientHeight + 1,
          panelH: Math.round(panel.clientHeight), full: Math.round(panel.scrollHeight), last: last.className || last.tagName,
          lastText: (last.textContent || '').trim().slice(0, 40), sheet: c.classList.contains('m-dsheet')};
};
const REACH = () => {
  const c = [...document.querySelectorAll('#cloud, .m-dsheet')].find(e => !e.hidden && e.getClientRects().length);
  const panel = c.querySelector('.dict') || c;
  let last = panel;
  while (last.lastElementChild) {
    const kids = [...last.children].filter(k => k.getClientRects().length && k.getBoundingClientRect().height > 0);
    if (!kids.length) break;
    last = kids[kids.length - 1];
  }
  last.scrollIntoView({block: 'nearest', inline: 'nearest'});
  return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() => {
    const r = last.getBoundingClientRect(), box = (panel.scrollHeight > panel.clientHeight + 1 ? panel : c).getBoundingClientRect();
    const x = r.left + Math.min(12, r.width / 2), y = r.top + Math.min(r.height / 2, 8);
    const at = document.elementFromPoint(x, y);
    res({inside: r.top >= box.top - 1 && r.bottom <= box.bottom + 1 && r.top >= 0 && r.bottom <= innerHeight,
         hit: !!at && (at === last || last.contains(at)), r: [r.top, r.bottom].map(Math.round), box: [box.top, box.bottom].map(Math.round),
         by: at ? (at.className || at.tagName) : null});
  })));
};
// THE WORD AT THE WINDOW'S FOOT: the room is all above it, as for mt_choice's word (the cloud opens above a word)
async function low(p, x) {
  await x.scrollIntoViewIfNeeded().catch(() => {});
  await x.evaluate(e => e.scrollIntoView({block: 'end'})).catch(() => {});
  await x.evaluate(e => { const r = e.getBoundingClientRect(); if (r.bottom > innerHeight - 24) scrollBy(0, r.bottom - innerHeight + 24); }).catch(() => {});
  // the old 300 ms: the word standing still where the scrolls left it (a smooth scroll still moving it)
  await still(() => x.evaluate(e => { const r = e.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.left), scrollY]; }),
              'the word at rest at the window\'s foot', {quiet: 200, ms: 10000});
}
// THE PANEL OPEN AND AT REST: its cloud or sheet drawn with the dictionary's answer, and its measure (place, panel,
// last part) standing still -- what the old 1.2 s after the first .ddict waited for; '' or what was seen
const rest = (p, tag) => p.waitForSelector('#cloud .ddict, .m-dsheet .ddict', {timeout: 30000})
  .then(() => still(() => p.evaluate(MEASURE), `${tag}: the panel at rest`, {quiet: 500, ms: 15000}))
  .then(() => '', e => String(e.message).split('\n')[0]);
const shut = (p, what) => onPage(p, OPEN_NOT, null, what, {ms: 5000}).then(() => '', e => e.message);
const OPEN = () => [...document.querySelectorAll('#cloud, .m-dsheet')].some(e => !e.hidden && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
const OPEN_NOT = () => ![...document.querySelectorAll('#cloud, .m-dsheet')].some(e => !e.hidden && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
// A TALL PANEL COVERS THE TOP BARS: it must still go away as it always did, by Escape and by a click outside it
async function closes(p, tag, x) {
  await p.keyboard.press('Escape');
  const stays = await shut(p, `${tag}: the panel closed by Escape`);
  ok(!(await p.evaluate(OPEN)), `${tag}: Escape closes it`, stays);
  // away from the word and back: the pointer still stands on it, and a hover that moves nothing opens nothing (the old
  // form let that wait fail in silence, and its click fell outside a panel already shut)
  await p.mouse.move(2, 2);
  await x.hover();
  const back = await rest(p, `${tag} (pointed at again)`);
  const at = await p.evaluate(() => { const c = document.querySelector('#cloud').getBoundingClientRect();
    return c.left > 60 ? [20, Math.round(innerHeight / 2)] : [innerWidth - 20, Math.round(innerHeight / 2)]; });
  await p.mouse.move(at[0], at[1]); await p.mouse.click(at[0], at[1]);
  const left = await shut(p, `${tag}: the panel closed by a click outside it`);
  ok(!back && !(await p.evaluate(OPEN)), `${tag}: a click outside it closes it (at ${at})`, [back, left].filter(Boolean).join('; '));
}
async function judge(p, tag, why) {
  const m = await p.evaluate(MEASURE);
  ok(!!m && !why, `${tag}: the panel is open, at rest`, why || undefined);
  if (!m) return;
  ok(m.full > m.panelH || m.full > 400, `${tag}: the longest answer drawn (${m.full} px of panel)`);
  ok(m.cloud[1] >= 0 && m.cloud[3] <= m.vh && m.cloud[0] >= 0 && m.cloud[2] <= m.vw,
     `${tag}: the ${m.sheet ? 'sheet' : 'cloud'} is inside the window (${m.cloud} in ${m.vw}x${m.vh})`);
  if (!m.sheet)
    ok(!m.scrolls || m.cloud[1] <= 12 || m.cloud[3] >= m.vh - 12,
       `${tag}: it scrolls only once it takes the room on its side (cloud ${m.cloud[1]}–${m.cloud[3]}, panel ${m.panelH} of ${m.full})`);
  const r = await p.evaluate(REACH);
  ok(r.inside && r.hit, `${tag}: its last part (${m.last}: ${m.lastText}) scrolled into the panel's box and hit (${JSON.stringify(r)})`);
}
async function theme(p, t) {
  await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
    if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
  // a timeout here is the check's red: the caller's check says it, with the theme the page wore
  const late = await onPage(p, x => document.documentElement.getAttribute('data-theme') === x, t, `the page wearing ${t}`,
                            {ms: 8000}).then(() => '', e => e.message);
  const d = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
  const lum = (d[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
  return [d[0] === t && (lum < 100) === (t === 'dark'), late || d.join(', ')];
}
const drawn = async (p, t, m) => { const [worn, seen] = await theme(p, t); ok(worn, m, seen); };
try {
  for (const [w, h] of [[1280, 900], [1024, 640], [390, 844]]) for (const t of ['light', 'dark']) {
    const phone = w < 600, tag0 = `${w}x${h} ${t}`;
    const ctx = await br.newContext(phone ? {viewport: {width: w, height: h}, isMobile: true, hasTouch: true, colorScheme: t}
                                          : {viewport: {width: w, height: h}, colorScheme: t});
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.request().url() === 'https://www.youtube.com/iframe_api'
      ? r.fulfill({contentType: 'text/javascript', body: FAKE_YT}) : (away.push(r.request().url()), r.abort()));
    await ctx.route(/\/(__lookup|youtube\/api\/lookup)$/, async route => {
      const r = await route.fetch(); let j = null;
      try { j = await r.json(); } catch (_e) { return route.fulfill({response: r}); }
      return route.fulfill({response: r, json: longest(j)});
    });
    await ctx.addInitScript(() => { try { localStorage.setItem('yt_dict', '1'); } catch (_e) {} });
    const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(`${tag0}: ${e.message}`));
    // THE READER
    await p.goto(`${B}${MADE.book}/reader/`);
    await drawn(p, t, `${tag0} reader: drawn ${t}`);
    const ready = await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready && DICT.words, null, {timeout: 30000}).then(() => true, () => false);
    ok(ready, `${tag0} reader: the dictionary is here`);
    await p.evaluate(() => { try { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); } catch (_e) {} });
    // a word the dictionary has, the tenth such or the last: a word a reader would point at
    const n = await p.evaluate(() => { const ns = []; for (let n = 0; n < SRC.length; n++) if ((SRC[n] || [])[1] && document.querySelector(`.p1 [data-c="${n}"]`)) ns.push(n); return ns.length ? ns[Math.min(9, ns.length - 1)] : -1; });
    const x = p.locator(`.p1 [data-c="${n}"]`).first();
    await low(p, x);
    if (phone) await x.tap(); else await x.hover();
    await judge(p, `${tag0} reader`, await rest(p, `${tag0} reader`));
    if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await p.screenshot({path: `${SHOTS}/cloud-reader-${w}-${t}.png`}); console.log(`  shot ${SHOTS}/cloud-reader-${w}-${t}.png`); }
    if (!phone) await closes(p, `${tag0} reader`, x);
    // THE PLAYER
    await p.goto(`${B}/youtube/v/${MADE.video}/`);
    await drawn(p, t, `${tag0} player: drawn ${t}`);
    // the old 1.5 s: the captions' words drawn and the column at rest (the player lays its lines out after its data)
    const unlaid = await p.waitForSelector('#segs .seg .w', {timeout: 30000})
      .then(() => still(() => p.evaluate(() => { const ws = document.querySelectorAll('#segs .seg .w'), w = ws[2];
                                               return [ws.length, w ? Math.round(w.getBoundingClientRect().top) : null]; }),
                        `${tag0} player: its words at rest`, {quiet: 400, ms: 15000}))
      .then(() => '', e => String(e.message).split('\n')[0]);
    const wv = p.locator('#segs .seg .w').nth(2);
    await low(p, wv);
    if (phone) await wv.tap(); else await wv.hover();
    await judge(p, `${tag0} player`, [unlaid, await rest(p, `${tag0} player`)].filter(Boolean).join('; '));
    if (SHOTS) { await p.screenshot({path: `${SHOTS}/cloud-player-${w}-${t}.png`}); console.log(`  shot ${SHOTS}/cloud-player-${w}-${t}.png`); }
    if (!phone) await closes(p, `${tag0} player`, wv);
    await ctx.close();
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'nothing asked off the computer', away.join(' | '));
} finally {
  await br.close();
  await hub.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
done();
