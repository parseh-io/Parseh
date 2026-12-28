// SPDX-License-Identifier: GPL-3.0-or-later
// ONLY A PART, ON ADDING (a0.8.7, the owner 2026-12-26), DRIVEN:
//   the computer's book page (/books/add/?path=new): "Make it, and pick a part for Parseh" beside the whole-gloss
//     button; the reader opens on its sheet, on Parseh's way, and NO job starts; a paragraph picked, the estimate
//     is the paragraph's ("… for 2 sentences"), the whole chapter's larger (2(c));
//   the computer's video page (/youtube/add/): "Start it, and pick a part for Parseh" under "Parseh itself"; the
//     player opens on its panel, on Parseh's way, no job; a caption clicked, its time in the FROM field, the estimate
//     "for 1 caption"; a time typed in TO, the stretch grows to the caption holding it and the estimate follows (2(d));
//   the device's video flow (/m/videos/add/, the app mode, a paired computer that can gloss the pair): "How much of
//     it?" -> "Only a part"; started empty, nothing sent; Ready opens the player on its panel.
//   the empty way's line on every page says a part can be glossed later ("gloss a stretch").
// At 1280 (computer) and 390 (device), light and dark, each theme checked drawn.  No dictionary or model: the
// stand-in seam (tests/glossjob_harness.py --fake); the server started through a wrapper that answers YouTube's
// title ask with nothing and refuses every connection off the computer, each refusal written down: none may happen.
//     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/add_part_pages.mjs
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, helper, onPage, sleep, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const SHOTS = Deno.env.get('SHOTS') || '';
async function shot(p, name) { if (!SHOTS) return; await Deno.mkdir(SHOTS, {recursive: true}); await p.screenshot({path: `${SHOTS}/${name}.png`}); console.log('  shot ' + SHOTS + '/' + name + '.png'); }
// a soft check, as the suite's own ok() was: a failure is said with what was seen and the suite goes on
const ok = (c, m, d) => check(c, m, c || !d ? undefined : d);
const run = async args => (await helper(`${PY} ${args[0]}`, PY, args)).out;
const TMP = await Deno.makeTempDir({prefix: 'parseh-add-part-'});
const MADE = JSON.parse((await run(['tests/glossjob_harness.py', 'build', TMP])).trim().split('\n').pop());
// bundles of a book someone made, with its chapter's glosses still blank: one for each pass of the device's book page
const ZIPS = JSON.parse((await run(['-c', String.raw`
import json, os, shutil, sys
sys.path[:0] = ['lib']
import bundle, texwrite as X
src, out = sys.argv[1], sys.argv[2]
made = []
for k in range(3):
    d = os.path.join(out, 'src', 'persian', 'part-fa-%d' % k)
    shutil.copytree(src, d, ignore=shutil.ignore_patterns('reader', 'main.pdf', '*.aux', '*.log', '.parseh-*'))
    p = os.path.join(d, 'ch1.tex')
    for i, r in enumerate(X.read_chunks(p)):
        if r['macro'] != 'chp':
            X.edit_chunk(p, i, {f: '' for f in ('kana', 'tr', 'voc', 'en') if f in r['fields']})
    z = os.path.join(out, 'part-fa-%d.zip' % k)
    bundle.pack_book(d, 'text', to=z)
    made.append(z)
print(json.dumps(made))
`, MADE.book_dir, TMP])).trim().split('\n').pop());
Deno.mkdirSync(TMP + '/config', {recursive: true});
Deno.writeTextFileSync(TMP + '/config/fake-partner.json', JSON.stringify([{name: 'Study computer', can: true, levels: ['dictionary']}]));
const OFF = TMP + '/off-the-computer.txt';
const WRAP = String.raw`
import os, runpy, socket, sys
off = sys.argv.pop(1)
real = socket.create_connection
def guard(addr, *a, **k):
    if str(addr[0]) not in ("127.0.0.1", "localhost", "::1"):
        with open(off, "a") as f:
            f.write("%s:%s\n" % addr[:2])
        raise OSError("refused: off the computer")
    return real(addr, *a, **k)
socket.create_connection = guard
sys.path[:0] = ["lib", "youtube/lib"]
import ytpages
ytpages.oembed = lambda vid: {}
ytpages.oembed_why = lambda vid: ({}, "not asked in this drive")
sys.argv = ["tests/glossjob_harness.py"] + sys.argv[1:]
runpy.run_path("tests/glossjob_harness.py", run_name="__main__")
`;
// the wrapper above, as the launcher's program: the same port, guard and log as any harness
const up = app => startServer({program: WRAP, args: [OFF, 'serve', TMP, '{port}', '--fake=0'].concat(app ? ['--app', '--partner'] : []),
                               ready: '/__version', stdout: 'null'}).then(hub => ({hub, B: hub.base}));
const HUBS = {computer: await up(false), app: await up(true)};
const FAKE_YT = `window.YT = {Player: function (el, o) { var t = 0, self = this;
  this.getCurrentTime = function () { return t; }; this.getDuration = function () { return 600; };
  this.seekTo = function (s) { t = +s || 0; }; this.playVideo = function () {}; this.pauseVideo = function () {};
  this.getPlayerState = function () { return 2; }; this.getPlaybackRate = function () { return 1; }; this.setPlaybackRate = function () {};
  this.mute = function () {}; this.unMute = function () {}; this.isMuted = function () { return false; };
  setTimeout(function () { if (o.events && o.events.onReady) o.events.onReady({target: self}); }, 20); }};
if (window.onYouTubeIframeAPIReady) window.onYouTubeIframeAPIReady();`;
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], starts = [];
async function page(t, app) {
  const B = HUBS[app ? 'app' : 'computer'].B;
  const ctx = await br.newContext(app ? {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, deviceScaleFactor: 2, colorScheme: t}
                                      : {viewport: {width: 1280, height: 900}, colorScheme: t});
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: B}]);
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => route.request().url() === 'https://www.youtube.com/iframe_api'
    ? route.fulfill({contentType: 'text/javascript', body: FAKE_YT}) : route.abort());
  const p = await ctx.newPage();
  p.on('pageerror', e => errs.push(`${app ? 'app' : 'computer'} ${t}: ${e.message}`));
  p.on('dialog', d => d.dismiss());
  p.on('request', r => { if (/glossjob\/start$/.test(r.url())) starts.push(`${app ? 'app' : 'computer'} ${t}: ${r.url()}`); });
  await p.addInitScript(x => { try { localStorage.setItem('parseh_theme', x); } catch (_e) {} }, t);
  p.on('load', () => p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
    if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t).catch(() => {}));
  return {p, B};
}
async function drawn(p, t, tag) {
  const late = await onPage(p, x => document.documentElement.getAttribute('data-theme') === x, t, `${tag}: the page wearing ${t}`, {ms: 8000})
    .then(() => '', e => e.message);
  const d = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
  const lum = (d[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
  ok(d[0] === t && (lum < 100) === (t === 'dark'), `${tag}: drawn ${t} (${d.join(', ')})`, late);
}
// a state of the page within its time: true or false, read by the check it stands in
const soon = (p, fn, arg, ms = 30000) => onPage(p, fn, arg, 'the state the check reads', {ms}).then(() => true, () => false);
// THE ADD FLOW AT REST after a tap: the kit's step moving in (its animations) has ended -- what the old 250 ms waited for
// (finite ones only: a spinner's endless turn is not a step moving)
const flowRests = p => onPage(p, () => !document.getAnimations().some(a => a.playState === 'running' && a.effect &&
                                                                     a.effect.getComputedTiming().endTime !== Infinity),
                              null, 'the add flow at rest', {ms: 10000});
const text = (p, s) => p.evaluate(x => { const e = document.querySelector(x); return e ? e.textContent.replace(/\s+/g, ' ').trim() : ''; }, s);
const stamp = () => String(Date.now()).slice(-7);

async function computerBook(t) {
  const {p, B} = await page(t, false), tag = `computer book ${t}`;
  await p.goto(B + '/books/add/?path=new');
  await drawn(p, t, tag);
  await p.waitForSelector('#lane-new:not([hidden])');
  await p.selectOption('#lang', 'fa');
  ok(await soon(p, () => /Parseh has/.test(document.querySelector('#mkownsay').textContent)), `${tag}: the page says what Parseh has for the pair: ${await text(p, '#mkownsay')}`);
  const n = stamp();
  await p.fill('#title', 'کتاب پاره ' + n);
  await p.fill('#title_latin', 'Ketab-e pare ' + n);
  await p.fill('#chtext', 'من کتاب را خواندم. او به خانه رفت.\n\nهوا سرد بود. ما چای نوشیدیم.');
  await p.evaluate(() => document.getElementById('step-new-3').scrollIntoView());
  ok(await p.isVisible('#mkpart') && !(await p.isDisabled('#mkpart')), `${tag}: "${await text(p, '#mkpart')}" beside "${await text(p, '#mkown')}"`);
  await shot(p, `book-add-${t}`);
  ok(/gloss a stretch/.test(await text(p, '#mkpartsay')), `${tag}: the line says a part can be glossed later: ${await text(p, '#mkpartsay')}`);
  await p.click('#mkpart');
  await p.waitForURL(/\/reader\/(#parseh-gloss)?$/, {timeout: 120000});
  const reader = p.url().replace(/#.*$/, '');
  ok(await soon(p, () => !!document.querySelector('#rgbox') && document.querySelector('#rgbox').getClientRects().length > 0 && getComputedStyle(document.querySelector('#rgbox')).visibility !== 'hidden' &&
                         typeof RGOWN === 'object' && RGOWN.way === 'own'), `${tag}: the reader opened its sheet on Parseh's way`);
  await shot(p, `book-reader-${t}`);
  const st = await (await fetch(reader + '__glossjob/state', {method: 'POST', body: '{}'})).json();
  ok(st.ok && (!st.job || !/running|waiting/.test(st.job.state || '')), `${tag}: no job started (${JSON.stringify(st.job || null)})`);
  // 2(c): the first paragraph picked -- its two sentences timed, not the chapter's four
  const ch = p.locator('#rgbox .oltree > li.ol-ch').first();
  if ((await ch.getAttribute('aria-expanded')) === 'false') await ch.locator(':scope > .olr > .oltw').click();
  for (let g = 0; g < 60; g++) { const shut = ch.locator('li[aria-expanded="false"]'); if (!(await shut.count())) break; await shut.first().locator(':scope > .olr > .oltw').click(); }
  await ch.locator('li.ol-p > .olr > .olt').first().click();
  const est = await soon(p, () => /for \d+ sentence/.test(document.querySelector('#rgownest').textContent), null, 20000) && await text(p, '#rgownest');
  ok(/ for 2 sentences /.test(est || ''), `${tag}: the paragraph's time: ${est}`);
  await ch.locator(':scope > .olr > .olk').click();
  const est2 = await soon(p, () => / for 4 sentences /.test(document.querySelector('#rgownest').textContent), null, 20000) && await text(p, '#rgownest');
  await shot(p, `book-estimate-${t}`);
  ok(/ for 4 sentences /.test(est2 || ''), `${tag}: the chapter's: ${est2 || await text(p, '#rgownest')}`);
  await p.context().close();
}

async function computerVideo(t) {
  const {p, B} = await page(t, false), tag = `computer video ${t}`;
  await p.goto(B + '/youtube/add/?src=yt');
  await drawn(p, t, tag);
  await p.waitForSelector('#q2 .path[data-by="own"]');
  ok(/gloss a stretch/.test(await text(p, '#q2 .path[data-by="empty"]')), `${tag}: the empty way's card says a part can be glossed later`);
  await p.click('#q2 .path[data-by="own"]');
  await p.waitForSelector('#step-empty-3:not([hidden])');
  await p.selectOption('#lang', 'fa');
  ok(await soon(p, () => /Parseh has/.test(document.querySelector('#ownsay').textContent)), `${tag}: the page says what Parseh has for the pair: ${await text(p, '#ownsay')}`);
  const id = 'Pt' + stamp() + (t === 'dark' ? 'dk' : 'lt');
  await p.fill('#url', 'https://www.youtube.com/watch?v=' + id);
  await p.evaluate(() => { for (const [i, v] of [['ov_title', 'A part only'], ['ov_channel', 'Nobody']]) {
    const el = document.getElementById(i); el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); } });
  await p.fill('#transcript', '0:01\nسلام دنیا\n0:05\nخداحافظ دوست من\n0:09\nمن کتاب را خواندم\n');
  ok(await p.isVisible('#emptypart') && !(await p.isDisabled('#emptypart')), `${tag}: "${await text(p, '#emptypart')}" beside "${await text(p, '#empty')}"`);
  await shot(p, `video-add-${t}`);
  await p.click('#emptypart');
  await p.waitForURL(/\/youtube\/v\/[^/]+\/(#parseh-gloss)?$/, {timeout: 60000});
  await p.waitForSelector('#segs .seg');
  // the player's state lives in its own closure: the way chosen is read where the page says it (#rgwayown pressed)
  ok(await soon(p, () => !document.querySelector('#rgpanel').hidden && (document.querySelector('#rgwayown') || {}).getAttribute?.('aria-pressed') === 'true'),
     `${tag}: the player opened its panel on Parseh's way`);
  await sleep(800);  // the thing held: no job starts in the 0.8 s after the player opened on Parseh's way (read below)
  const vid = p.url().match(/\/youtube\/v\/([^/#]+)/)[1];
  const vst = await p.evaluate(v => fetch('/youtube/api/glossjob/state', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({video: v})}).then(r => r.json()), vid);
  ok(vst.ok && (!vst.job || !/running|waiting/.test(vst.job.state || '')), `${tag}: no job started (${JSON.stringify(vst.job || null)})`);
  // 2(c) and 2(d): the first caption clicked, then a time typed for the end
  await p.locator('#segs .seg[data-i="0"] .fa').first().click();
  ok(await p.inputValue('#rgfromt') === '0:01', `${tag}: the click put its caption's time in "from" (${await p.inputValue('#rgfromt')})`);
  const one = await soon(p, () => / for 1 caption /.test(document.querySelector('#rgownest').textContent), null, 20000);
  ok(one, `${tag}: one caption's time: ${await text(p, '#rgownest')}`);
  await p.fill('#rgtot', '0:10'); await p.press('#rgtot', 'Enter');
  const marked = await p.evaluate(() => [...document.querySelectorAll('#segs .seg.rgpick')].map(x => +x.dataset.i));
  ok(JSON.stringify(marked) === '[0,1,2]' && /caption 2/.test(await text(p, '#rgto')),
     `${tag}: 0:10 typed in "to": the caption holding it, the stretch marked (${JSON.stringify(marked)}, ${await text(p, '#rgto')})`);
  await shot(p, `video-typed-times-${t}`);
  const three = await soon(p, () => / for 3 captions /.test(document.querySelector('#rgownest').textContent), null, 20000);
  ok(three, `${tag}: the stretch's time follows: ${await text(p, '#rgownest')}`);
  await p.context().close();
}

async function deviceVideo(t) {
  const {p, B} = await page(t, true), tag = `device video ${t}`;
  const tap = async s => { await p.waitForSelector(s, {state: 'visible', timeout: 20000}); await p.locator(s).first().tap(); await flowRests(p); };
  const step = id => soon(p, i => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id === i; }, id, 30000);
  const next = () => tap('#flow [data-dk=next]');
  // the page reads the field in its input handler, in the same moment (no time needed after)
  const type = async (s, v) => { await p.evaluate(([s, v]) => { const f = document.querySelector(s); f.value = v; f.dispatchEvent(new Event('input', {bubbles: true})); }, [s, v]); };
  await p.goto(B + '/m/videos/add/');
  await drawn(p, t, tag);
  await tap('.af-way[data-v=youtube]');
  await step('s-url');
  await type('#v-url', 'https://youtu.be/Dv' + stamp() + (t === 'dark' ? 'dk' : 'lt'));
  await next(); await step('s-lang');
  await p.waitForSelector('#v-lang option[value=fa]', {state: 'attached'});
  await p.selectOption('#v-lang', 'fa');
  await next(); await step('s-tr');
  await type('#v-tr', '0:00\nسلام، امروز می‌خواهیم درباره‌ی زندگی در تهران صحبت کنیم\n0:05\nاین یک ویدیوی کوتاه است\n');
  await next(); await step('s-gl');
  ok(await soon(p, () => !document.querySelector('#gl-parseh-li').hidden), `${tag}: "Parseh, on a computer of yours" offered (a paired computer can gloss the pair)`);
  ok(/gloss a stretch/.test(await text(p, '#gl .af-way[data-v=none]')), `${tag}: the empty way's card says a part can be glossed later`);
  await tap('#gl .af-way[data-v=parseh]');
  ok(await step('s-much'), `${tag}: "How much of it?" asked`);
  await tap('#much .af-way[data-v=part]');
  await shot(p, `device-video-much-${t}`);
  ok(await step('s-own'), `${tag}: then the step that starts it`);
  ok(/pick the minutes/.test(await text(p, '#own-say')) && /Nothing is sent/.test(await text(p, '#own-say')),
     `${tag}: its line says the part is picked in the player: ${await text(p, '#own-say')}`);
  await next();
  ok(await step('s-ready'), `${tag}: added`);
  ok(/gloss a stretch/.test(await text(p, '#r-say')), `${tag}: Ready says where the part is picked: ${await text(p, '#r-say')}`);
  await shot(p, `device-video-ready-${t}`);
  const href = await p.getAttribute('#r-open', 'href');
  ok(/#parseh-gloss$/.test(href || ''), `${tag}: "Open it in the player" opens on the stretch (${href})`);
  ok(!starts.some(x => x.startsWith('app ' + t)), `${tag}: nothing sent to the computer`);
  await tap('#r-open');
  await p.waitForURL(/\/youtube\/v\//, {timeout: 30000});
  await p.waitForSelector('#segs .seg');
  // the old 800 ms before the picture: the stretch sheet open is what it waited for
  ok(await soon(p, () => !document.querySelector('#rgpanel').hidden && document.documentElement.classList.contains('m-gloss-own')),
     `${tag}: the player opened its stretch sheet`);
  await shot(p, `device-video-player-${t}`);
  await p.context().close();
}

// the device's book page (the coordinator, 12-26, answer A): it adds a .zip as before; a book with blank glosses has,
// on Ready, "Have <computer> gloss it": all of it / only a part; with no paired computer that can, the sheet's words
async function deviceBook(t, zip, partner) {
  Deno.writeTextFileSync(TMP + '/config/fake-partner.json', JSON.stringify(partner ? [{name: 'Study computer', can: true, levels: ['dictionary']}] : []));
  const {p, B} = await page(t, true), tag = `device book ${t}${partner ? '' : ', no computer'}`;
  const tap = async s => { await p.waitForSelector(s, {state: 'visible', timeout: 30000}); await p.locator(s).first().tap(); await flowRests(p); };
  const step = id => soon(p, i => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id === i; }, id, 60000);
  await p.goto(B + '/m/books/add/');
  await drawn(p, t, tag);
  const chooser = p.waitForEvent('filechooser', {timeout: 20000});
  await tap('#choose');
  await (await chooser).setFiles(zip);
  ok(await step('s-what'), `${tag}: the .zip looked at`);
  // a second add of the same .zip: the look says it is on the shelf already, and asks first (Keep both)
  if (await p.waitForSelector('#exists:not([hidden])', {timeout: 4000}).then(() => true, () => false))
    await tap('#dup .af-way[data-v=both]');
  await tap('#flow [data-dk=next]');
  const added = await step('s-ready');
  ok(added, `${tag}: added`);
  if (!added) console.log('   on', await p.evaluate(() => { const s = document.querySelector('#flow > [data-step].dk-current');
    return (s ? s.id : '(no step)') + ' | ' + document.body.innerText.replace(/\s+/g, ' ').slice(0, 300); }), '| errors', errs.join(' | '));
  const offered = await soon(p, () => !document.querySelector('#r-gloss').hidden, null, 20000);
  ok(offered, `${tag}: Ready speaks of the blank glosses: ${await text(p, '#r-gsay')}`);
  if (!offered) console.log('   the reader\'s state:', await p.evaluate(() => { const a = document.querySelector('#r-open');
    return a ? fetch(a.getAttribute('href') + '__glossjob/state', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({todo: true, layer: 'mobile'})}).then(async r => r.status + ' ' + r.url + ' ' + (await r.text()).slice(0, 500)).catch(e => String(e)) : 'no #r-open'; }));
  await shot(p, `device-book-ready-${t}${partner ? '' : '-none'}`);
  if (!partner) {
    ok(/still blank/.test(await text(p, '#r-gsay')) && /No paired computer/.test(await text(p, '#r-gsay')) && !(await p.$('#r-gpart')),
       `${tag}: said in the sheet's words, nothing offered`);
    await p.context().close();
    return;
  }
  ok(/still blank\. Have Study computer gloss it/.test(await text(p, '#r-gsay')) && await p.isVisible('#r-gall') && await p.isVisible('#r-gpart'),
     `${tag}: "All of it" and "Only a part" offered`);
  const href = await p.getAttribute('#r-gpart', 'href');
  ok(/\/reader\/#parseh-gloss$/.test(href || ''), `${tag}: "Only a part" opens the reader on the stretch (${href})`);
  await tap('#r-gpart');
  await p.waitForURL(/\/reader\//, {timeout: 30000});
  ok(await soon(p, () => !!document.querySelector('#rgbox') && document.querySelector('#rgbox').getClientRects().length > 0 && getComputedStyle(document.querySelector('#rgbox')).visibility !== 'hidden', null, 30000),
     `${tag}: the reader opened its stretch sheet`);
  // (a timeout here is the lead's check's red, said with it)
  const unsent = await onPage(p, () => /^gloss on (?!this)/.test((document.querySelector('#rgowngo') || {}).textContent || ''), null,
                              `${tag}: the sheet's button names the computer it sends to`, {ms: 15000}).then(() => '', e => e.message);
  // THE SHEET UNDER THE HEADER: it began over the header's foot and covered a two-line title's second line
  const top = await p.evaluate(() => {
    const h = document.querySelector('header').getBoundingClientRect(), b = document.querySelector('#rgbox').getBoundingClientRect();
    const t = document.querySelector('header .dk-bar-title') || document.querySelector('header');
    const r = t.getBoundingClientRect(), at = document.elementFromPoint(r.left + r.width / 2, r.bottom - 4);
    return {header: Math.round(h.bottom), sheet: Math.round(b.top), sheetEnd: Math.round(b.bottom), vh: innerHeight, title: !!at && t.contains(at)};
  });
  ok(top.sheet >= top.header && top.sheetEnd <= top.vh && top.title, `${tag}: the sheet starts under the header, its title whole (${JSON.stringify(top)})`);
  const lead = await p.evaluate(() => (document.querySelector('#rgownlead') || {}).textContent || '');
  ok(!unsent && /choose the computer that glosses it/.test(lead) && !/on this computer/.test(lead),
     `${tag}: the sheet says a computer of yours glosses it: ${lead.replace(/\s+/g, ' ').slice(0, 120)}`, unsent || undefined);
  await shot(p, `device-book-reader-${t}`);
  ok(!starts.some(x => x.startsWith('app ' + t)), `${tag}: nothing sent to the computer`);
  await p.context().close();
}

try {
  await deviceBook('light', ZIPS[2], false);
  for (const t of ['light', 'dark']) {
    await deviceBook(t, ZIPS[t === 'light' ? 0 : 1], true);
    await computerBook(t);
    await computerVideo(t);
    await deviceVideo(t);
  }
  ok(!starts.length, 'no job asked for anywhere', starts.join(' | '));
  let off = '';
  try { off = Deno.readTextFileSync(OFF); } catch (_e) { /* none */ }
  ok(!off.trim(), 'nothing asked off the computer', off.trim());
  ok(!errs.length, 'no page error', errs.join(' | '));
} catch (e) {
  ok(false, 'the drive ran to its end', String(e && e.stack || e).slice(0, 600));
} finally {
  await br.close();
  for (const h of Object.values(HUBS)) await h.hub.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
done();
