// SPDX-License-Identifier: GPL-3.0-or-later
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
//     CHROME_BIN=… PARSEH_PYTHON=… CLOUD_DATA=<dir with dict/> deno run --allow-all tests/cloud_reach.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const DATA = Deno.env.get('CLOUD_DATA') || '/home/bruno/.cache/parseh-a087-core';
const SHOTS = Deno.env.get('SHOTS') || '';
const td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0, skipped = 0;
const ok = (c, m, d) => { if (c) passed++; else failed++; console.log(`${c ? 'ok  ' : 'FAIL'} ${m}${c || !d ? '' : '  ' + d}`); };
try { Deno.statSync(DATA + '/dict'); } catch (_e) {
  console.log(`skipped: no dictionaries at ${DATA}/dict`); console.log('COUNTS ' + JSON.stringify({passed: 0, failed: 0, skipped: 1})); Deno.exit(77);
}
const TMP = await Deno.makeTempDir({prefix: 'parseh-cloud-reach-'});
const b = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP], stdout: 'piped', stderr: 'piped'}).output();
if (!b.success) throw Error(td.decode(b.stderr));
const MADE = JSON.parse(td.decode(b.stdout).trim().split('\n').pop());
// every gloss blanked, so a word's cloud is the dictionary's panel
const blank = await new Deno.Command(PY, {args: ['-c', String.raw`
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
`, MADE.book_dir, MADE.video_dir], stdout: 'piped', stderr: 'piped'}).output();
if (!blank.success) throw Error(td.decode(blank.stderr));
const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port), '--data', DATA, '--dict-only'],
                                  stdout: 'null', stderr: 'null'}).spawn();
const B = `http://127.0.0.1:${port}`;
for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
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
  await sleep(300);
}
const OPEN = () => [...document.querySelectorAll('#cloud, .m-dsheet')].some(e => !e.hidden && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
// A TALL PANEL COVERS THE TOP BARS: it must still go away as it always did, by Escape and by a click outside it
async function closes(p, tag, x) {
  await p.keyboard.press('Escape'); await sleep(400);
  ok(!(await p.evaluate(OPEN)), `${tag}: Escape closes it`);
  await x.hover(); await p.waitForSelector('#cloud .ddict', {timeout: 15000}).catch(() => {}); await sleep(500);
  const at = await p.evaluate(() => { const c = document.querySelector('#cloud').getBoundingClientRect();
    return c.left > 60 ? [20, Math.round(innerHeight / 2)] : [innerWidth - 20, Math.round(innerHeight / 2)]; });
  await p.mouse.move(at[0], at[1]); await p.mouse.click(at[0], at[1]); await sleep(500);
  ok(!(await p.evaluate(OPEN)), `${tag}: a click outside it closes it (at ${at})`);
}
async function judge(p, tag) {
  const m = await p.evaluate(MEASURE);
  ok(!!m, `${tag}: the panel is open`);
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
  await p.waitForFunction(x => document.documentElement.getAttribute('data-theme') === x, t, {timeout: 8000}).catch(() => {});
  const d = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
  const lum = (d[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
  return d[0] === t && (lum < 100) === (t === 'dark');
}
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
    ok(await theme(p, t), `${tag0} reader: drawn ${t}`);
    const ready = await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready && DICT.words, null, {timeout: 30000}).then(() => true, () => false);
    ok(ready, `${tag0} reader: the dictionary is here`);
    await p.evaluate(() => { try { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); } catch (_e) {} });
    // a word the dictionary has, the tenth such or the last: a word a reader would point at
    const n = await p.evaluate(() => { const ns = []; for (let n = 0; n < SRC.length; n++) if ((SRC[n] || [])[1] && document.querySelector(`.p1 [data-c="${n}"]`)) ns.push(n); return ns.length ? ns[Math.min(9, ns.length - 1)] : -1; });
    const x = p.locator(`.p1 [data-c="${n}"]`).first();
    await low(p, x);
    if (phone) await x.tap(); else await x.hover();
    await p.waitForSelector('#cloud .ddict, .m-dsheet .ddict', {timeout: 30000}).catch(() => {});
    await sleep(1200);
    await judge(p, `${tag0} reader`);
    if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await p.screenshot({path: `${SHOTS}/cloud-reader-${w}-${t}.png`}); console.log(`  shot ${SHOTS}/cloud-reader-${w}-${t}.png`); }
    if (!phone) await closes(p, `${tag0} reader`, x);
    // THE PLAYER
    await p.goto(`${B}/youtube/v/${MADE.video}/`);
    ok(await theme(p, t), `${tag0} player: drawn ${t}`);
    await p.waitForSelector('#segs .seg .w', {timeout: 30000}).catch(() => {});
    await sleep(1500);
    const wv = p.locator('#segs .seg .w').nth(2);
    await low(p, wv);
    if (phone) await wv.tap(); else await wv.hover();
    await p.waitForSelector('#cloud .ddict, .m-dsheet .ddict', {timeout: 30000}).catch(() => {});
    await sleep(1200);
    await judge(p, `${tag0} player`);
    if (SHOTS) { await p.screenshot({path: `${SHOTS}/cloud-player-${w}-${t}.png`}); console.log(`  shot ${SHOTS}/cloud-player-${w}-${t}.png`); }
    if (!phone) await closes(p, `${tag0} player`, wv);
    await ctx.close();
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'nothing asked off the computer', away.join(' | '));
} finally {
  await br.close();
  try { hub.kill('SIGTERM'); } catch (_e) {}
  await hub.status;
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\ncloud_reach: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped}));
Deno.exit(failed ? 1 : 0);
