// SPDX-License-Identifier: GPL-3.0-or-later
// THE INTERFACE'S NASTALIQ WORDS, ALREADY SHAPED (lib/nastaliqwords.py, a0.7.3; lane R3 of the responsiveness work).
//
// Measured on another device in the app (a0.7.2): a hub whose Persian brand and doors had to be shaped again in
// Noto Nastaliq Urdu held the page's renderer for 15 s, and every tap, back and home waited behind it.  The interface's
// Nastaliq words are now ONE glyph each of lib/fonts/ParsehNastaliqWords.woff2.  This suite drives the real pages:
//
//   A. the words: each drawn in the words' face is as wide and as tall as Nastaliq draws it, with the same ink in the
//      same place (to a device pixel), at the sizes the pages use -- the look did not change;
//   B. the computer's pages (the real serve.main over tests/shelffind_harness.py's tree): the hub, the studio, the
//      videos, the settings, the device pages a browser opens -- not one of them asks for Nastaliq; every element in
//      the words' face holds one of the words; what is still drawn in Nastaliq anywhere is content (a book's title in
//      its own language), never the interface;
//   C. on the computer, a reader with its fourth level on still asks for Nastaliq and draws that level in it;
//   D. the app (tests/lib/applaunch.mjs, the app mode over a copy of the same tree): its hub, settings, shelves, the same,
//      and NO NASTALIQ AT ALL there -- a Persian reader has no fourth level (the owner, 2026-12-01): not drawn, no
//      button, no line in the gear, even with a fourth level kept as shown; the rest as it would be without it;
//   E. a device that changes another reader setting and syncs leaves the computer's fourth level as it is.
//
//   deno run --allow-all tests/nastaliq_words.mjs        (CHROME_BIN, PARSEH_PYTHON)
import {chromium} from 'npm:playwright-core@1.52.0';
import {startDevice, ROOT, PY} from './lib/applaunch.mjs';
import {gearOpen, gearClose} from './lib/gear_driver.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0;
function check(ok, what, detail) {
  if (ok) { passed++; console.log('  ok  ', what); }
  else { failed++; console.log('  FAIL', what, detail === undefined ? '' : '-- ' + (typeof detail === 'string' ? detail : JSON.stringify(detail))); }
}
const td = new TextDecoder();
async function run(args) {
  const r = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  if (!r.success) throw Error(args.join(' ') + ': ' + td.decode(r.stderr));
  return td.decode(r.stdout);
}
const WORDS = JSON.parse(await run(['-c', 'import sys, json; sys.path.insert(0, "lib"); import nastaliqwords as n; ' +
                                         'print(json.dumps([w for _k, w in n.WORDS], ensure_ascii=False))']));
const b64 = async p => {
  const b = await Deno.readFile(ROOT + '/' + p);
  let s = ''; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s);
};

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
const HOME = Deno.env.get('HOME');
const TMP = `${HOME}/.cache/parseh-tests-tmp/nastaliq-words-${Math.random().toString(16).slice(2, 10)}`;
let hub = null;
try {
  // ---------------------------------------------------------------- A. the words, drawn both ways
  console.log('A. each word as Nastaliq draws it');
  {
    const nq = await b64('lib/fonts/NotoNastaliqUrdu.woff2'), pw = await b64('lib/fonts/ParsehNastaliqWords.woff2');
    const page = await browser.newPage({deviceScaleFactor: 2});
    const worst = {w: 0, h: 0, ink: 0, dx: 0, dy: 0};
    for (const size of [15, 16, 26, 28, 30, 44, 46]) {
      for (const w of WORDS) {
        await page.setContent(`<style>@font-face{font-family:NQ;src:url(data:font/woff2;base64,${nq})}
@font-face{font-family:PW;src:url(data:font/woff2;base64,${pw})}
body{margin:0;background:#fff}canvas{display:none}
div{position:absolute;left:20px;font-size:${size}px;line-height:1.9;color:#000;white-space:nowrap}
#a{top:0;font-family:NQ}#b{top:${size * 3}px;font-family:PW}</style><div id=a lang=fa dir=rtl></div><div id=b lang=fa dir=rtl></div>`);
        await page.evaluate(w => { a.textContent = w; b.textContent = w; }, w);
        await page.evaluate(() => document.fonts.ready);
        const r = await page.evaluate(() => [a, b].map(e => { const q = e.getBoundingClientRect(); return [q.width, q.height]; }));
        const W = Math.ceil(Math.max(r[0][0], r[1][0])) + 40, H = size * 3;
        const shots = [await page.screenshot({clip: {x: 0, y: 0, width: W, height: H}}),
                       await page.screenshot({clip: {x: 0, y: H, width: W, height: H}})];
        const m = await page.evaluate(async s => {
          const load = d => new Promise(res => { const i = new Image(); i.onload = () => res(i); i.src = 'data:image/png;base64,' + d; });
          const out = [];
          for (const d of s) {
            const i = await load(d), c = document.createElement('canvas');
            c.width = i.width; c.height = i.height;
            const x = c.getContext('2d'); x.drawImage(i, 0, 0);
            const px = x.getImageData(0, 0, c.width, c.height).data;
            let t = 0, sx = 0, sy = 0;
            for (let k = 0; k < px.length; k += 4) {
              const ink = 255 - (px[k] + px[k + 1] + px[k + 2]) / 3;
              if (!ink) continue;
              const p = k / 4, xx = p % c.width, yy = Math.floor(p / c.width);
              t += ink; sx += xx * ink; sy += yy * ink;
            }
            out.push([t, sx / t, sy / t]);
          }
          return out;
        }, shots.map(x => x.toString('base64')));
        const d = {w: Math.abs(r[0][0] - r[1][0]), h: Math.abs(r[0][1] - r[1][1]), ink: Math.abs(m[1][0] / m[0][0] - 1),
                   dx: Math.abs(m[1][1] - m[0][1]), dy: Math.abs(m[1][2] - m[0][2])};
        for (const k in worst) worst[k] = Math.max(worst[k], d[k]);
      }
    }
    await page.close();
    console.log('     the most apart, over ' + WORDS.length + ' words at 7 sizes: ' + JSON.stringify(
      Object.fromEntries(Object.entries(worst).map(([k, v]) => [k, +v.toFixed(4)]))));
    // the width is the shaped run's (the ligature formed: unjoined letters would be far wider); the line as tall;
    // the ink the same and in the same place, to a device pixel (Skia sets each of Nastaliq's glyphs on a whole
    // pixel of height; the one glyph keeps the shaping's own heights)
    check(worst.w < 0.05, 'every word as wide as Nastaliq makes it (the words joined in one glyph)', worst.w);
    check(worst.h === 0, 'every line as tall, its baseline where it was (Nastaliq\'s own metrics)', worst.h);
    // within 4 %: at 15-16 px the edges are most of a word's ink and fall a little differently; a dot missing or a
    // letter misplaced changes 10-20 % of it
    check(worst.ink < 0.04, 'the same ink, within 4 %', worst.ink);
    check(worst.dx < 0.5 && worst.dy < 1.0, 'the ink in the same place, within a device pixel', worst);
  }

  // ---------------------------------------------------------------- B. the computer's pages
  console.log('B. the pages: no interface word is shaped in Nastaliq');
  const TREE = TMP + '/tree';
  await run(['tests/shelffind_harness.py', 'build', TREE]);
  const port = 20000 + Math.floor(Math.random() * 20000);
  hub = new Deno.Command(PY, {args: ['tests/shelffind_harness.py', 'serve', TREE, String(port)], cwd: ROOT,
                              stdout: 'null', stderr: 'piped'}).spawn();
  const B = 'http://127.0.0.1:' + port;
  for (let i = 0; i < 150; i++) {
    try { const r = await fetch(B + '/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    await sleep(200);
  }
  // what a page draws in which face: the elements with text of their own, by the first family they are given
  async function look(page) {
    return await page.evaluate(() => {
      const out = [];
      for (const e of document.querySelectorAll('body *')) {
        const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
        if (!own || !e.getClientRects().length) continue;
        const fam = getComputedStyle(e).fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, '');
        if (/Nastaliq/.test(fam)) out.push({fam, text: own, tag: e.tagName.toLowerCase(), cls: String(e.className || ''),
                                            parent: String((e.parentElement && e.parentElement.className) || ''),
                                            inP4: !!e.closest('.p4')});
      }
      return out;
    });
  }
  // content: a book's or a video's title in its own language (a.book .fa, .m-book .m-btitle, the player's .fa-ttl),
  // a reader's fourth level and the words in it
  const CONTENT = el => el.inP4 || (/(^| )(fa|m-btitle|fa-ttl)( |$)/.test(el.cls) && /(^| )book( |$)|m-book|ttl/.test(el.parent));
  async function visit(base, path, o = {}) {
    const ctx = o.page ? null : await browser.newContext({viewport: o.vp || {width: 1280, height: 900}, colorScheme: o.scheme || 'light'});
    // another device's browser in the mobile interface (lib/mobile.py): the cookie its choice leaves
    if (ctx && o.mobile) await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: base}]);
    if (ctx && o.init) await ctx.addInitScript(o.init);
    const page = o.page || await ctx.newPage();
    const asked = [];
    const on = r => { const m = /\/fonts\/([^/?]+)/.exec(r.url()); if (m) asked.push(m[1]); };
    page.on('request', on);
    try {
      await page.goto(base + path, {waitUntil: 'load'});
      await page.evaluate(() => document.fonts.ready);
      await sleep(800);
      if (o.before) await o.before(page);
      await page.evaluate(() => document.fonts.ready);
      await sleep(400);
      const els = await look(page);
      const words = els.filter(e => e.fam === 'Parseh Nastaliq Words');
      const nastaliq = els.filter(e => e.fam === 'Noto Nastaliq Urdu');
      return {asked: [...new Set(asked)], words, nastaliq,
              loaded: await page.evaluate(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/["']/g, '')))};
    } finally {
      page.off('request', on);
      if (ctx) await ctx.close();
    }
  }
  function judge(where, got, o = {}) {
    const odd = got.words.filter(e => !WORDS.includes(e.text));
    check(!odd.length, where + ': every element in the words\' face holds one of the words', odd);
    const iface = got.nastaliq.filter(e => !CONTENT(e));
    check(!iface.length, where + ': nothing of the interface is drawn in Nastaliq', iface);
    if (o.noNastaliq) check(!got.asked.includes('NotoNastaliqUrdu.woff2') && !got.loaded.includes('Noto Nastaliq Urdu'),
                            where + ': Nastaliq is neither asked for nor loaded', got.asked);
    if (o.words) check(got.words.length >= o.words && got.loaded.includes('Parseh Nastaliq Words'),
                       where + ': its ' + o.words + '+ Persian words are in the words\' face', {n: got.words.length, loaded: got.loaded});
  }
  judge('the hub', await visit(B, '/'), {noNastaliq: true, words: 6});
  judge('the hub, dark', await visit(B, '/', {scheme: 'dark'}), {noNastaliq: true, words: 6});
  judge('the hub on a narrow window', await visit(B, '/', {vp: {width: 390, height: 844}}), {noNastaliq: true, words: 6});
  judge('the device hub in a browser', await visit(B, '/', {vp: {width: 390, height: 844}, mobile: true}), {noNastaliq: true, words: 6});
  judge('the studio', await visit(B, '/studio/'), {noNastaliq: true, words: 1});
  judge('the studio on a phone', await visit(B, '/studio/', {vp: {width: 390, height: 844}}), {noNastaliq: true, words: 1});
  // the video shelves: a Persian video's title is written in its own language's face there -- content, as a book's
  const vids = await visit(B, '/youtube/');
  judge('the videos', vids, {words: 1});
  check(vids.nastaliq.every(CONTENT), 'the videos: what is in Nastaliq there is a video\'s title', vids.nastaliq);
  judge('the device videos', await visit(B, '/m/videos/', {vp: {width: 390, height: 844}, mobile: true}));
  judge('the settings', await visit(B, '/settings/'), {noNastaliq: true, words: 1});
  judge('the exercises', await visit(B, '/exercises/'), {noNastaliq: true, words: 1});
  // the shelves: a Persian book's title is written in its own language's face -- content, said so
  const shelf = await visit(B, '/books/');
  judge('the books', shelf, {words: 1});
  check(shelf.nastaliq.every(CONTENT), 'the books: what is in Nastaliq there is a book\'s title', shelf.nastaliq);
  judge('the device books', await visit(B, '/m/books/', {vp: {width: 390, height: 844}}));

  // what a reader shows of its levels: each level is a layer of its own (body.noN hides level N; bk_noN keeps it on
  // this device), so a fourth level kept as shown and a page that draws no fourth level can both be read off here
  const READER = '/books/persian/mini-fa/reader/';
  const SAVED4 = () => { try { localStorage.setItem('bk_no4', '0'); localStorage.setItem('bk_no3', '0'); } catch (_) {} };
  async function levels(page) {
    await gearOpen(page, 'levels');
    const got = await page.evaluate(() => {
      const shown = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
      const p4 = [...document.querySelectorAll('main .p4')], p3 = [...document.querySelectorAll('main .p3')];
      return {gear: [...document.querySelectorAll('.pg-panel [data-pg-row=levels] .pg-lv[data-pg-level]')].map(e => e.getAttribute('data-pg-level')),
              p4: p4.length, p4shown: p4.filter(shown).length, p3: p3.length, p3shown: p3.filter(shown).length,
              button4: shown(document.querySelector('[data-toggle=no4]')), kept4: localStorage.getItem('bk_no4')};
    });
    await gearClose(page);
    return got;
  }

  // ---------------------------------------------------------------- C. a reader's fourth level, on the computer
  console.log('C. on the computer, a reader with its fourth level kept as shown');
  let cl = null;
  const rd = await visit(B, READER, {init: SAVED4, before: async page => { cl = await levels(page); }});
  judge('the reader', rd, {words: 1});
  check(rd.asked.includes('NotoNastaliqUrdu.woff2') && rd.nastaliq.some(e => e.inP4),
        'the computer\'s reader: its fourth level is drawn in Nastaliq, which it asks for', {asked: rd.asked, n: rd.nastaliq.length});
  check(cl && cl.p4 > 0 && cl.p4shown === cl.p4 && cl.button4 && cl.gear.includes('alt'),
        'the computer\'s reader: the fourth level shown, its button and its line in the gear there', cl);

  // ---------------------------------------------------------------- D. the app
  console.log('D. the app: no Nastaliq, and no fourth level');
  const dev = await startDevice({form: 'phone', tree: 'copy:' + TREE, run: TMP + '/app', browser});
  try {
    judge('the app\'s hub', await visit(dev.base, '/', {page: dev.page}), {noNastaliq: true, words: 6});
    judge('the app\'s settings', await visit(dev.base, '/m/settings/', {page: dev.page}), {noNastaliq: true});
    judge('the app\'s videos', await visit(dev.base, '/m/videos/', {page: dev.page}), {noNastaliq: true});
    judge('the app\'s exercises', await visit(dev.base, '/exercises/', {page: dev.page}), {noNastaliq: true});
    // a Persian book's title on the app's shelf: in the main face there, not Nastaliq
    judge('the app\'s books', await visit(dev.base, '/m/books/', {page: dev.page}), {noNastaliq: true});
    // a Persian reader with a fourth level kept as shown (by this device before, or ticked on a computer)
    await dev.page.addInitScript(SAVED4);
    let al = null;
    const ar = await visit(dev.base, READER, {page: dev.page, before: async page => { al = await levels(page); }});
    // (the app's reader has no home link of its own: the app's bar is the way home, its پ in the page's own face)
    judge('the app\'s reader, its fourth level kept as shown', ar, {noNastaliq: true});
    check(al && al.p4shown === 0 && !al.button4 && !al.gear.includes('alt'),
          'the app\'s reader: no fourth level -- not drawn, no button, no line in the gear', al);
    check(al && al.gear.includes('bare') && al.p3 > 0 && al.p3shown === al.p3,
          'the app\'s reader: the rest as it would be without it (the third level, Plain, shown; its line in the gear)', al);
    check(al && al.kept4 === '0', 'the app\'s reader: the fourth level kept on this device is left as it was (bk_no4)', al);
  } finally {
    await dev.close();
  }

  // ---------------------------------------------------------------- E. a sync leaves the computer's fourth level
  console.log('E. the app changes another reader setting and syncs: the computer keeps its fourth level');
  const two = await startDevice({form: 'phone', tree: 'copy:' + TREE, run: TMP + '/app2', browser, partner: true});
  try {
    const pc = await browser.newContext({viewport: {width: 1280, height: 900}, ignoreHTTPSErrors: true});
    const desk = await pc.newPage();
    const PC = 'http://localhost:' + two.partnerPort;
    await desk.goto(PC + '/');
    await desk.evaluate(() => { localStorage.setItem('bk_no4', '0'); localStorage.setItem('bk_no3', '0'); });
    await two.pair();
    await two.page.addInitScript(SAVED4);
    await two.page.goto(two.base + READER, {waitUntil: 'load'});
    const [now, speeds] = await two.page.evaluate(() => [document.querySelector('#speed').value,
      [...document.querySelectorAll('#speed option')].map(o => o.value)]);
    const rate = speeds.find(v => v !== now);
    // the app's reader sets its speed from the gear, through the page's own select (hidden there): its change
    await two.page.evaluate(r => { const sp = document.querySelector('#speed'); sp.value = r;
                                   sp.dispatchEvent(new Event('change', {bubbles: true})); }, rate);
    await two.page.waitForFunction(async r => ((await (await fetch('/__prefs')).json()).settings.bk_rate || {}).v === r,
                                   rate, {timeout: 30000});
    await two.devicePost('/settings/api/devices/sync-now', {});
    await desk.waitForFunction(async r => ((await (await fetch('/__prefs')).json()).settings.bk_rate || {}).v === r,
                               rate, {timeout: 120000});
    check(true, 'the speed chosen in the app reached the computer by the sync (' + rate + ')');
    await desk.reload({waitUntil: 'load'});
    await sleep(800);
    const after = await desk.evaluate(async () => ({kept4: localStorage.getItem('bk_no4'),
      synced: Object.keys((await (await fetch('/__prefs')).json()).settings).filter(k => /^bk_no/.test(k))}));
    check(after.kept4 === '0' && !after.synced.length,
          'the computer still shows its fourth level: nothing of the levels shown travels in the sync', after);
    check(await two.page.evaluate(() => localStorage.getItem('bk_no4')) === '0',
          'the app left its own kept fourth level as it was');
    await pc.close();
  } finally {
    await two.close();
  }
} catch (e) {
  failed++;
  console.log('  FAIL the suite ran to its end --', e && e.stack || e);
} finally {
  await browser.close().catch(() => {});
  if (hub) { try { hub.kill('SIGTERM'); } catch (_) {} await hub.status; }
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\n${passed} passed, ${failed} failed`);
Deno.exit(failed ? 1 : 0);
