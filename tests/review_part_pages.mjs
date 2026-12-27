// SPDX-License-Identifier: GPL-3.0-or-later
// THE REVIEW ON A PART (a0.8.7, the owner 2026-12-26: "focus on part of the book instead of reviewing it all"),
// DRIVEN in the reader and the player on a computer's browser at 1280, light and dark, each theme checked drawn:
// "gloss a stretch" opened, a stretch picked (the book's first paragraph; the video's first caption), the review
// opened from there: the stretch is the choice made, the dialog's numbers are the stretch's (fewer than the whole's),
// "the whole" gives the whole's; the folder prepared holds in chunks.jsonl the stretch's doubtful chunks only, and
// REVIEW.md names the part; a second part while the first is open is refused in words.
// SET-UP: no dictionary, analyzer or model (tests/glossjob_harness.py over the fixture book and video), the doubt
// records written in their stored form (test_glossdoubt's): the book's first three glossed chunks and its last two,
// the video's first caption's chunks and its last caption's.
//     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/review_part_pages.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOTS = Deno.env.get('SHOTS') || '';
async function shot(p, name) { if (!SHOTS) return; await Deno.mkdir(SHOTS, {recursive: true}); await p.screenshot({path: `${SHOTS}/${name}.png`}); console.log('  shot ' + SHOTS + '/' + name + '.png'); }
let passed = 0, failed = 0;
const ok = (c, m, d) => { if (c) passed++; else failed++; console.log(`${c ? 'ok  ' : 'FAIL'} ${m}${c || !d ? '' : '  ' + d}`); };
async function run(args) {
  const o = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(td.decode(o.stderr).slice(-800));
  return td.decode(o.stdout);
}

const TMP = await Deno.makeTempDir({prefix: 'parseh-review-part-'});
const made = JSON.parse((await run(['tests/glossjob_harness.py', 'build', TMP])).trim().split('\n').pop());
const FIX = JSON.parse((await run(['-c', String.raw`
import json, os, sys
sys.path[:0] = ['lib', 'youtube/lib', 'tests']
import glossjob, glossland
import test_glossdoubt as D
out = {}
for surface, where in (("book", sys.argv[1]), ("video", sys.argv[2])):
    first, last = glossjob.whole(surface, where)
    _c, units = glossland._units(surface, where, first, last)
    if surface == "book":
        chs = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]
        pick = chs[:3] + chs[-2:]
        out["book"] = [{"n": c["n"], "fa": c["fa"]} for _u, c in pick]
    else:
        us = [u for u in units if any(c["fa"].strip() and c["vals"]["en"].strip() for c in u["chunks"])]
        pick = [(u, c) for u in (us[0], us[-1]) for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()]
        out["video"] = [{"i": u["i"], "fa": c["fa"]} for u, c in pick]
    doc = {"v": 1, "chunks": {"%s#%s" % (u["key"], c["j"]): D.record(c, D.doubt(silent=True)) for u, c in pick}}
    with open(os.path.join(where, glossjob.RECORD), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
print(json.dumps(out, ensure_ascii=False))
`, made.book_dir, made.video_dir])).trim().split('\n').pop());
const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port)], stdout: 'null', stderr: 'null'}).spawn();
const B = `http://127.0.0.1:${port}`;
for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
// the app's own server over the same tree (a device: the review is refused there, in words)
const l2 = Deno.listen({hostname: '127.0.0.1', port: 0}); const port2 = l2.addr.port; l2.close();
const hubApp = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port2), '--app'], stdout: 'null', stderr: 'null'}).spawn();
const A = `http://127.0.0.1:${port2}`;
for (let i = 0; i < 300; i++) { try { await (await fetch(A + '/')).text(); break; } catch (_e) { await sleep(300); } }

const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [];
async function page(t, w = 1280, h = 900, app = false) {
  const ctx = await br.newContext(w < 600 ? {viewport: {width: w, height: h}, colorScheme: t, isMobile: true, hasTouch: true}
                                          : {viewport: {width: w, height: h}, colorScheme: t});
  // the app: its server answers the app alone, which carries its key (tests/glossjob_harness.py serve --app)
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: 'glossjob-test-key-0123456789abcdefghij', url: A}]);
  const p = await ctx.newPage();
  p.on('pageerror', e => errs.push(`${t}: ${e.message}`));
  p.on('dialog', d => d.dismiss());
  p.on('load', () => p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
    if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t).catch(() => {}));
  return p;
}
async function drawn(p, t, tag) {
  await p.waitForFunction(x => document.documentElement.getAttribute('data-theme') === x, t, {timeout: 8000}).catch(() => {});
  const d = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
  const lum = (d[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
  ok(d[0] === t && (lum < 100) === (t === 'dark'), `${tag}: drawn ${t} (${d.join(', ')})`);
}
const numbers = p => p.evaluate(() => {
  const m = /Parseh was unsure of (\d+) of its (\d+) glosses/.exec(document.querySelector('.pr-box').textContent);
  return m ? [+m[1], +m[2]] : null;
});
// the dialog opened from the sheet: the stretch's numbers, the whole's, the folder of the stretch
// THE DIALOG IN THE PAGE'S LOOK: its ink on its own ground at least 4.5:1, every button the page's (not the browser's
// bare one: rounded, on the theme's ground or the accent), the one that goes on in the accent, the fields on its ground;
// nothing of it outside the window sideways
async function looks(p, tag) {
  const m = await p.evaluate(() => {
    const rgb = c => (c.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
    const lum = c => { const v = rgb(c).map(x => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
                       return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return Math.round((Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) * 10) / 10; };
    const box = document.querySelector('.pr-box'), bs = getComputedStyle(box), root = getComputedStyle(document.documentElement);
    const accent = getComputedStyle(document.body).getPropertyValue('--accent').trim() || root.getPropertyValue('--accent').trim();
    const probe = document.createElement('i'); probe.style.color = accent; document.body.appendChild(probe);
    const acc = getComputedStyle(probe).color; probe.remove();
    const bt = [...box.querySelectorAll('button')].filter(b => b.getClientRects().length).map(b => {
      const c = getComputedStyle(b);
      return {t: b.textContent.trim().slice(0, 26), radius: parseFloat(c.borderTopLeftRadius), bg: c.backgroundColor, primary: b.classList.contains('primary'),
              ink: ratio(c.color, c.backgroundColor), h: Math.round(b.getBoundingClientRect().height)};
    });
    const inputs = [...box.querySelectorAll('input[type=number]')].map(i => getComputedStyle(i).backgroundColor);
    const r = box.getBoundingClientRect();
    return {ink: ratio(bs.color, bs.backgroundColor), bg: bs.backgroundColor, acc, bt, inputs, sideways: r.left < 0 || r.right > innerWidth + 1,
            wide: document.documentElement.scrollWidth > innerWidth + 1};
  });
  ok(m.ink >= 4.5, `${tag}: the dialog's words on its ground ${m.ink}:1 (${m.bg})`);
  const bare = m.bt.filter(b => b.radius < 5 || (!b.primary && b.bg !== m.bg) || (b.primary && b.bg !== m.acc) || b.ink < 4.5);
  ok(m.bt.length && !bare.length, `${tag}: its ${m.bt.length} buttons in the page's look, the one that goes on in the accent`, JSON.stringify(bare));
  ok(m.inputs.every(x => x === m.bg), `${tag}: its fields on its ground`, JSON.stringify(m.inputs));
  ok(!m.sideways && !m.wide, `${tag}: nothing of it outside the window sideways`);
  const dir = await p.evaluate(() => { const b = document.querySelector('.pr-box'), h = b.querySelector('h2, p');
    return {dir: getComputedStyle(b).direction, page: getComputedStyle(document.body).direction, align: h ? getComputedStyle(h).textAlign : ''}; });
  ok(dir.dir === 'ltr' && !/right|end/.test(dir.align), `${tag}: the dialog reads left to right over a ${dir.page} page (${JSON.stringify(dir)})`);
  return m;
}
async function dialog(p, tag, inside, outside, said) {
  await p.waitForSelector('.pr-box');
  await p.waitForFunction(() => /Parseh was unsure of/.test(document.querySelector('.pr-box').textContent), null, {timeout: 20000});
  await looks(p, tag);
  ok(await p.isChecked('#pr-ppart'), `${tag}: the stretch picked is the choice made`);
  ok(new RegExp(said).test(await p.textContent('label[for=pr-ppart]')), `${tag}: said as the sheet says it (${await p.textContent('label[for=pr-ppart]')})`);
  await shot(p, `${tag.replace(' ', '-')}-dialog`);
  const part = await numbers(p);
  await p.check('#pr-pwhole');
  await p.waitForFunction(n => { const m = /unsure of (\d+) of its (\d+)/.exec(document.querySelector('.pr-box').textContent);
    return m && +m[2] !== n; }, part && part[1], {timeout: 15000}).catch(() => {});
  const whole = await numbers(p);
  ok(part && whole && part[0] === inside.length && whole[0] === inside.length + outside.length && part[1] < whole[1],
     `${tag}: the stretch's numbers (${part}), the whole's (${whole})`);
  await p.check('#pr-ppart');
  await p.waitForFunction(n => /unsure of (\d+)/.exec(document.querySelector('.pr-box').textContent)[1] === String(n), inside.length, {timeout: 15000}).catch(() => {});
  await p.click('.pr-box button:has-text("Prepare the folder")');
  await p.waitForSelector('.pr-box .pr-path', {timeout: 20000});
  const folder = (await p.textContent('.pr-box .pr-path')).trim();
  // the path is said as soon as the folder is named; its passages are written by the Prepare just pressed
  for (let i = 0; i < 100 && !(await Deno.stat(folder + '/chunks.jsonl').then(() => true, () => false)); i++) await sleep(200);
  const asked = (await Deno.readTextFile(folder + '/chunks.jsonl')).trim().split('\n').filter(Boolean).map(x => JSON.parse(x).fa);
  // the dialog's budget asks some of them (its own default); none outside the stretch, ever
  ok(asked.length && asked.every(x => inside.includes(x)) && !asked.some(x => outside.includes(x)),
     `${tag}: chunks.jsonl holds the stretch's doubtful chunks only (${asked.length} of ${inside.length}: ${asked.join(' | ')})`);
  const md = await Deno.readTextFile(folder + '/REVIEW.md');
  ok(/^Part of the (book|video) asked: /m.test(md) && !/asked: the whole/.test(md), `${tag}: REVIEW.md names the part (${(md.match(/^Part of.*$/m) || [''])[0]})`);
  // the whole now, while the stretch's folder waits: refused in words, the folder as it was
  await p.check('#pr-pwhole');
  await sleep(600);
  await p.click('.pr-box button:has-text("Prepare the folder again")');
  await p.waitForFunction(() => /still open/.test(document.querySelector('.pr-box').textContent), null, {timeout: 10000}).catch(() => {});
  await shot(p, `${tag.replace(' ', '-')}-refused`);
  ok(/still open/.test(await p.textContent('.pr-box')), `${tag}: another part while one is open is refused, in words`);
  ok((await Deno.readTextFile(folder + '/chunks.jsonl')).trim().split('\n').length === asked.length, `${tag}: the stretch's folder as it was`);
  await p.click('.pr-box button:has-text("Remove this review folder")').catch(() => {});
  await sleep(500);
}

try {
  for (const t of ['light', 'dark']) {
    // the reader: the first paragraph picked
    let p = await page(t);
    await p.goto(B + made.book + '/reader/');
    await drawn(p, t, `reader ${t}`);
    await p.waitForSelector('#rgn');
    await p.evaluate(() => document.querySelector('#rgn').click());
    await p.waitForSelector('#rgbox .oltree > li.ol-ch');
    const ch = p.locator('#rgbox .oltree > li.ol-ch').first();
    if ((await ch.getAttribute('aria-expanded')) === 'false') await ch.locator(':scope > .olr > .oltw').click();
    for (let g = 0; g < 60; g++) { const shut = ch.locator('li[aria-expanded="false"]'); if (!(await shut.count())) break; await shut.first().locator(':scope > .olr > .oltw').click(); }
    await ch.locator('li.ol-p > .olr > .olt').first().click();
    const r = await p.evaluate(() => rgRange());
    const said = (await p.textContent('#rgbox .olsay')).trim();
    const inside = FIX.book.filter(x => r && x.n >= r.first && x.n <= r.last).map(x => x.fa);
    const outside = FIX.book.filter(x => !(r && x.n >= r.first && x.n <= r.last)).map(x => x.fa);
    ok(r && inside.length && outside.length, `reader ${t}: a stretch picked (${said}; chunks ${r && r.first}–${r && r.last}): ${inside.length} doubtful in it, ${outside.length} outside`);
    await p.click('#rgreview');
    await dialog(p, `reader ${t}`, inside, outside, said.slice(0, 12).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    await p.context().close();
    // the player: the first caption picked
    p = await page(t);
    await p.goto(B + '/youtube/v/' + made.video + '/');
    await drawn(p, t, `player ${t}`);
    await p.waitForSelector('#rgn');
    await p.evaluate(() => document.querySelector('#rgn').click());
    await sleep(500);
    const i0 = FIX.video[0].i;
    await p.locator(`#segs .seg[data-i="${i0}"] .fa`).first().scrollIntoViewIfNeeded();
    await p.locator(`#segs .seg[data-i="${i0}"] .fa`).first().click();
    // THE TIME FIELDS (2(d)): the click filled "from" with its caption's time; that time typed in both picks it alone
    const v = await p.inputValue('#rgfromt');
    ok(/^\d+:\d\d$/.test(v), `player ${t}: the click filled the time field (${v})`);
    for (const id of ['#rgfromt', '#rgtot']) { await p.fill(id, v); await p.press(id, 'Enter'); }
    const vr = await p.evaluate(() => [document.querySelector('#rgfrom').textContent, document.querySelector('#rgto').textContent,
      [...document.querySelectorAll('#segs .seg.rgpick')].map(x => +x.dataset.i)]);
    ok(vr[0].startsWith('caption ' + i0 + ',') && vr[1].startsWith('caption ' + i0 + ',') && JSON.stringify(vr[2]) === JSON.stringify([i0]),
       `player ${t}: ${v} typed as from and to: caption ${i0} alone, marked (${JSON.stringify(vr)})`);
    await p.fill('#rgtot', '7:75'); await p.press('#rgtot', 'Enter');
    ok(await p.getAttribute('#rgtot', 'aria-invalid') === 'true' && /m:ss or h:mm:ss/.test(await p.textContent('#rgsum')),
       `player ${t}: a time that is none is refused, said, and the stretch kept`);
    await p.fill('#rgtot', v); await p.press('#rgtot', 'Enter');
    const vin = FIX.video.filter(x => x.i === i0).map(x => x.fa), vout = FIX.video.filter(x => x.i !== i0).map(x => x.fa);
    ok(vin.length && vout.length, `player ${t}: caption ${i0} picked (${JSON.stringify(vr)}): ${vin.length} doubtful in it, ${vout.length} outside`);
    await p.click('#rgreview');
    await dialog(p, `player ${t}`, vin, vout, 'caption ' + i0);
    await p.context().close();
    // AT 390 AND IN THE APP: the reader's header ✎ (gloss a stretch), its panel's review button, the dialog
    for (const [where, app] of [['computer 390', false], ['app 390', true]]) {
      const tag = `${where} reader ${t}`;
      p = await page(t, 390, 844, app);
      await p.goto((app ? A : B) + made.book + '/reader/');
      await drawn(p, t, tag);
      const opened = await p.waitForSelector('#rgn', {timeout: 15000}).then(() => true, () => false);
      if (opened) await p.evaluate(() => document.querySelector('#rgn').click());
      const btn = p.locator('#rgreview');
      const there = opened && await btn.waitFor({state: 'visible', timeout: 10000}).then(() => true, () => false);
      if (!there) { ok(app, `${tag}: the review offered from gloss a stretch` + (app ? ' (not on a device: nothing to check)' : '')); await p.context().close(); continue; }
      await btn.scrollIntoViewIfNeeded(); await btn.tap();
      await p.waitForSelector('.pr-box', {timeout: 15000});
      if (app) {
        await p.waitForFunction(() => /on the computer Parseh runs on/.test(document.querySelector('.pr-box').textContent), null, {timeout: 15000}).catch(() => {});
        ok(/on the computer Parseh runs on/.test(await p.textContent('.pr-box')), `${tag}: a device is told where the review is done`);
      } else {
        await p.waitForFunction(() => /Parseh was unsure of/.test(document.querySelector('.pr-box').textContent), null, {timeout: 20000}).catch(() => {});
        ok(await p.waitForSelector('.pr-box button.primary', {timeout: 20000}).then(() => true, () => false),
           `${tag}: the dialog's state is in (its button that goes on drawn)`);
      }
      await looks(p, tag);
      const close = await p.locator('.pr-box button:has-text("Close")').boundingBox();
      ok(close && close.height >= 44, `${tag}: Close is a finger's target (${close && Math.round(close.height)} px)`);
      await shot(p, `${where.replace(' ', '-')}-reader-${t}-dialog`);
      await p.context().close();
    }
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
} finally {
  await br.close();
  try { hub.kill('SIGTERM'); } catch (_e) {}
  try { hubApp.kill('SIGTERM'); } catch (_e) {}
  await hub.status; await hubApp.status;
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\nreview_part_pages: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped: 0}));
Deno.exit(failed ? 1 : 0);
