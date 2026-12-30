// SPDX-License-Identifier: GPL-3.0-or-later
/* THE GLOSS CLOUDS ON A PHONE (lib/mobileplayer.js, lib/mobilereader.js, Parseh.dictSheet in lib/parseh.js): the lines around the one said on the whole screen, the dictionary in a sheet from the
   foot of the screen, a phrase nobody has glossed, the mark of a book or video with few glosses, and the size of a video's words.  The narration that waits under a cloud: reader-pause.mjs. */
import { page } from '../stage.mjs';
import { hover, NO_WAVE, youtube } from '../scenes/books-hands.mjs';
import { flip, gear, NO_SOUND, shut } from '../scenes/reader-hands.mjs';
import { beside, caption, cloud, CLOSED, dictionary, lines, open, row, seg, sheet, shows, swipe, theme, w, written } from '../scenes/cloud-hands.mjs';

const clouds = (name, at, o, fn) => page('clouds: ' + name, {scene: 'clouds/' + at, form: 'mobile', open: true, refusals: [...NO_SOUND, NO_WAVE, /\/mt\/.*meta\.json$/], ...o}, fn);
const SIDE = {form: 'phone-sideways', mobile: true}, MOUSE = {form: 'desk', mobile: true}, THEMES = ['light', 'dark', 'sepia'];
const full = async t => { await t.press('.m-vfull'); await t.move(600); };
const hovers = async t => { if (!await t.see(() => document.body.classList.contains('hovermode'))) { await flip(t, 'hover'); await shut(t); } };
const looks = async t => { await gear(t); await flip(t, await t.count('.pg-panel [data-pg-row=dictmode]') ? 'dictmode' : 'dict'); await shut(t); };                    // the dictionary switched on
const near = t => t.see(() => [...document.querySelectorAll('.m-subs .seg')].map(s => { const fa = s.querySelector('.fa, .en-line'), r = s.getBoundingClientRect(); return {i: +s.dataset.i, near: s.classList.contains('m-subnear'), size: parseFloat(getComputedStyle(fa).fontSize), colour: getComputedStyle(s.querySelector('.w') || fa).color, top: r.top, bottom: r.bottom, text: fa.textContent.replace(/\s+/g, ' ').trim()}; }));
const beyond = async (t, act) => { await act(); await t.settle(); };                      // a way to shut the sheet
const back = async t => { await beyond(t, () => t.page.goBack()); await t.move(600); };

/* ---- the lines around the one being said */
clouds('the lines around the one being said', 'video-en', SIDE, async t => {
  await caption(t, 2); await full(t);
  const c = await t.box('.m-vctx'), out = await t.box('.m-vout');
  t.eq([c.w >= 48 && c.h >= 48, c.right <= out.left - 4, Math.abs(c.top - out.top) < 1, await t.attr('.m-vctx', 'aria-pressed')], [true, true, true, 'false'], 'their switch is beside the way out, a finger\'s size, off');
  t.eq((await near(t)).map(l => [l.i, l.near]), [[2, false]], 'off, the subtitle is the one line');
  const one = await t.box('.m-subs .m-subline');
  await t.press('.m-vctx');
  const [a, b, d] = await near(t), box = await t.box('.m-subs .m-subctx'), corner = await t.box('.m-vctx'), rgb = x => x.match(/[\d.]+/g).map(Number);
  t.eq([await t.attr('.m-vctx', 'aria-pressed'), [a, b, d].map(l => [l.i, l.text, l.near])], ['true', [[1, 'The market opens early.', true], [2, 'Bring a bag today.', false], [3, 'We buy fresh bread.', true]]], 'on: the caption before over it, the one after under it');
  t.eq([a.bottom <= b.top + .5 && b.bottom <= d.top + .5, [a, d].map(l => l.size < b.size && l.size > b.size * .7), b.colour, [a, d].map(l => { const [r, , , o = 1] = rgb(l.colour); return r * o < 230 && r * o > 120; })], [true, [true, true], 'rgb(255, 255, 255)', [true, true]], 'one under another, the two a little smaller and a little greyer');
  t.eq([await t.see(() => { const b = document.querySelector('.m-subs .m-subctx'), g = e => getComputedStyle(e).backgroundColor === 'rgba(0, 0, 0, 0)'; return [b.children.length, g(b), g(b.querySelector('.m-subline'))]; }), box.h > one.h * 1.8, box.bottom <= box.H, box.top >= corner.bottom || box.right <= corner.left], [[3, false, true], true, true, true], 'all three on one dark ground, on the screen and clear of the corner\'s buttons');
  for (const [at, says] of [['.m-subprev', 'the place of the stalls'], ['.m-subnext', 'we pay for'], ['.m-subline', 'come with something to carry']]) {
    await t.see(() => { ParsehPlayer.ungloss(); }); await t.press(`.m-subs ${at} .w`);
    t.has(await cloud(t), says, 'a tap on a phrase of ' + at + ' opens its own gloss');
  }
  for (const [n, want, what] of [[3, [[2, true], [3, false]], 'the last caption has none after it'], [0, [[0, false], [1, true]], 'the first none before']]) { await caption(t, n); t.eq((await near(t)).map(l => [l.i, l.near]), want, what); }
  t.eq((await near(t))[0].colour, 'rgb(255, 255, 255)', 'a line of the video\'s own framing is as white as any');
  await t.reload(); await caption(t, 1); await full(t);
  t.eq([await t.attr('.m-vctx', 'aria-pressed'), (await near(t)).map(l => l.i), (await near(t))[0].colour], ['true', [0, 1, 2], 'rgba(255, 255, 255, 0.7)'], 'opened again, they are as they were left, that line as grey as a neighbour');
  await t.press('.m-vctx');
  t.eq((await near(t)).map(l => l.i), [1], 'off again, the one line');
  await t.reload(); await caption(t, 1); await full(t);
  t.eq((await near(t)).map(l => l.i), [1], 'and that is remembered too');
});
clouds('the lines around, with a mouse', 'video-en', MOUSE, async t => {
  await caption(t, 2); await full(t); await t.press('.m-vctx');
  for (const [at, says] of [['.m-subnext', 'we pay for'], ['.m-subprev', 'the place of the stalls']]) {
    await t.over(`.m-subs ${at} .w`); t.has(await cloud(t), says, 'at rest on a phrase of ' + at + ', its gloss');
    if (at === '.m-subprev') { await t.press(`.m-subs ${at} .w`); await t.move(400); t.has(await cloud(t), says, 'a click there leaves it open'); }
    await t.page.mouse.move(640, 40); await t.move(500); t.eq(await cloud(t), '', 'the mouse gone, it goes');
  }
});
clouds('the sheet over the whole screen', 'video-en', SIDE, async t => {
  const whole = () => t.see(() => [document.documentElement.classList.contains('m-vfullon'), !!document.querySelector('.m-dback'), !document.getElementById('cloud').hidden, ParsehPlayer.paused()]);
  await caption(t, 1); await full(t); await t.see(() => ParsehPlayer.play()); await t.press('.m-subs .m-subline .w'); await dictionary(t);
  t.eq([await shows(t, 'market noun'), await whole(), (await sheet(t)).foot], [true, [true, true, false, true], true], 'the dictionary opens in a sheet over the subtitles; the video waits');
  t.eq(await t.see(() => { const r = document.querySelector('.m-subs .m-subline').getBoundingClientRect(); return !!document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2).closest('.m-dback'); }), true, 'the subtitles are under it');
  await back(t);
  t.eq(await whole(), [true, false, false, false], 'going back shuts the sheet alone, and the video goes on');
  await t.see(() => ParsehPlayer.pause()); await back(t);
  t.eq((await whole())[0], false, 'going back again leaves the whole screen');
  const home = await t.see(() => [location.href, JSON.stringify(history.state)]);
  await caption(t, 1); await full(t); await t.see(() => ParsehPlayer.play()); await t.press('.m-subs .m-subline .w'); await dictionary(t);
  t.eq([await t.see(() => !!document.fullscreenElement), await whole()], [true, [true, true, false, true]], 'the browser\'s own full screen, and the sheet over it');
  await t.see(() => document.exitFullscreen()); await t.move(600);
  t.eq([await whole(), await t.see(() => Object.keys(history.state)[0])], [[true, false, false, false], 'parsehVideoFull'], 'the browser leaves its full screen: the sheet goes and nothing else');
  await t.see(() => ParsehPlayer.pause()); await back(t);
  t.eq([(await whole())[0], await t.see(() => [location.href, JSON.stringify(history.state)])], [false, home], 'and one going back is where the page stood before');
});

/* ---- the sheet, over a video */
clouds('a glossed phrase of a video', 'video-en', {}, async t => {
  t.eq([await t.count('#segs .gap .plus') > 0, await t.shown('#segs .gap .plus')], [true, false], 'no + between the captions: a phone writes nothing');
  await t.press(seg(1));
  const c = await t.box('#cloud .mkcopy'), d = await t.box('#cloud .mkdict');
  t.eq([Math.abs(c.top - d.top) < 2, d.left >= c.right - 1 && d.left - c.right < 24, c.h >= 48 && d.h >= 48, await t.text('#cloud .mkdict'), await t.shown('#cloud .colrow, #cloud .cstat')], [true, true, true, 'dictionary', false], 'its cloud has the dictionary beside “copy”, both a finger high, and no colour marks');
  t.eq([await lines(t), await beside(t), await t.count('.m-dback, #cloud .dict')], [[['voc', 'market: where things are sold'], ['en', 'the place of the stalls']], true, 0], 'the cloud is the gloss, at its phrase, and nothing of the dictionary');
  await t.press(seg(1)); t.eq(await cloud(t), '', 'tapped again, it goes');
  await t.see(() => { ParsehPlayer.seek(2.2); return ParsehPlayer.play(); }); await t.press(seg(1), {settle: false}); await t.move(100);
  t.eq([await cloud(t) !== '', await t.see(() => ParsehPlayer.paused())], [true, false], 'a cloud leaves a video playing');
  await dictionary(t);
  t.eq([await shows(t, 'market noun'), await sheet(t)], [true, {size: 'whole', word: 'clear', foot: true, scrolls: [], gloss: ['voc', 'en'], cloud: false, inCloud: false, paused: true}], 'the sheet: as tall as its entry, the gloss over it, the phrase seen above it, no cloud, the video paused');
  t.eq(await t.see(() => { const s = document.querySelector('.m-dsheet'), b = getComputedStyle(s.querySelector('.m-dsbody')); return [s.getAttribute('role'), s.getAttribute('aria-modal'), b.overflowY, b.overscrollBehaviorY, s.closest('[lang]').lang]; }), ['dialog', 'true', 'auto', 'contain', 'en'], 'a dialog in English, which keeps its scrolling to itself');
  await t.see(() => { const d = document.getElementById('dictmode'); d.click(); d.click(); }); await t.move(300);
  t.eq((await sheet(t)).cloud, false, 'the page drawing its cloud again leaves it out of sight');
  await t.press('.m-dstitle'); await t.move(400);
  t.eq([await open(t), (await sheet(t)).paused], [{...CLOSED, sheet: true, lit: true, marked: true, entry: true}, true], 'a tap in the sheet changes nothing');
  await t.tapAt(20, 20); await t.move(600);
  t.eq([await open(t), await t.see(() => ParsehPlayer.paused())], [CLOSED, false], 'a tap beside it shuts it all, and the video goes on');
  await t.see(() => ParsehPlayer.pause()); await t.press(seg(1)); await dictionary(t);
  const x = await t.box('.m-dsx'); await t.see(() => { Parseh.toast('a line over the sheet'); }); await t.settle();
  t.eq([x.w >= 48 && x.h >= 48, await t.see(() => { const e = document.getElementById('parseh-toast'), r = e.getBoundingClientRect(); e.style.pointerEvents = 'auto'; const a = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); e.style.pointerEvents = ''; return e.contains(a); })], [true, true], '✕ is a finger\'s size, and a line said meanwhile is over the sheet');
  await t.press('.m-dsx'); t.eq([await open(t), await t.see(() => ParsehPlayer.paused())], [CLOSED, true], '✕ shuts it, and a video that was paused stays so');
});
clouds('the sheet of a video held sideways', 'video-en', SIDE, async t => {
  for (const [i, j] of [[1, 0], [3, 1]]) {
    await t.press(seg(i, j)); await dictionary(t);
    const s = await sheet(t);
    t.eq([/^(whole|most)$/.test(s.size), /^(clear|covered)$/.test(s.word), s.foot], [true, true, true], `phrase ${i}:${j}: as tall as its entry, the video beside the transcript (${s.size}, ${s.word})`);
    await back(t);
    t.eq([await open(t), await t.see(s => { const e = document.querySelector(s), r = e.getBoundingClientRect(); return e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); }, seg(i, j))], [CLOSED, true], 'and after it the phrase is in sight');
  }
});
clouds('a YouTube video still loading', 'video-youtube', {open: false}, async t => {
  await youtube(t);
  await t.page.addInitScript(() => { const P = window.YT.Player; window.YT.Player = function (el, o) { const p = new P(el, o), {playVideo, pauseVideo} = p; window.__yt = {state: 0, calls: []}; const real = p.getPlayerState;
    return Object.assign(p, {getPlayerState: () => window.__yt.state || real(), playVideo: () => { window.__yt.state = 0; window.__yt.calls.push('play'); playVideo(); }, pauseVideo: () => { window.__yt.state = 0; window.__yt.calls.push('pause'); pauseVideo(); }}); }; });
  await t.open('/youtube/v/yTbUfFeR1ng/'); await t.press(seg(1)); await t.see(() => { __yt.state = 3; __yt.calls = []; });
  await dictionary(t); t.eq(await t.see(() => __yt.calls), ['pause'], 'the sheet pauses it, as one that plays');
  await t.press('.m-dsx'); await t.move(600); t.eq(await t.see(() => __yt.calls), ['pause', 'play'], 'and it goes on after');
});

/* ---- a computer with a touch screen and a mouse */
for (const [at, sel] of [['book-fa', w(0)], ['video-en', seg(1)]]) clouds('a finger where there is a mouse too, ' + at, at, {form: 'desk'}, async t => {
  if (at === 'book-fa') await t.press('#hovermode');
  await hover(t, sel); t.eq(await cloud(t) !== '', true, 'the mouse at rest opens the cloud');
  await t.page.mouse.move(640, 12); await t.move(600); t.eq(await cloud(t), '', 'and gone, shuts it');
  await t.page.mouse.click(640, 12); await t.settle();
  const {x, y} = await t.at(sel); await t.cdp.send('Emulation.setTouchEmulationEnabled', {enabled: true, maxTouchPoints: 1});
  await t.cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [{x, y}]}); await t.cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []}); await t.move(1000);
  t.eq(await cloud(t) !== '', true, 'a finger\'s cloud stays open, the mouse elsewhere');
});

/* ---- the sheet in a book, right to left */
const PHRASE = 'هیچ جایِ دُنیا', fa = x => [x, 'fa', 'rtl', 'isolate', true];
clouds('a glossed chunk of a Persian book', 'book-fa', {}, async t => {
  await hovers(t); await t.press(w(0));
  const gloss = await t.see(() => [...document.querySelector('main .p2 .row[data-c="0"] .gl').children].map(c => [c.className, c.textContent.replace(/\s+/g, ' ').trim()])), html = () => t.see(() => document.getElementById('cloud').innerHTML.replace(/<div class="arrow"[^>]*><\/div>/, '')), first = await html();
  t.eq([await lines(t), await beside(t), await t.count('.m-dback, #cloud .dict'), (await t.box('#cloud .mkdict')).h >= 48], [gloss, true, 0, true], 'its cloud is the row\'s own gloss, at the word');
  await dictionary(t);
  t.eq([await shows(t, 'جا jā noun'), await sheet(t)], [true, {size: 'most', word: 'clear', foot: true, scrolls: ['m-dsbody'], gloss: ['tr', 'voc', 'en'], cloud: false, inCloud: false, paused: null}], 'the sheet, the gloss over the entry, the word above it');
  const x = await written(t);
  t.eq([x.title, x.words], [fa(PHRASE), ['هیچ', 'جایِ', 'دُنیا'].map(fa)], 'its head and each word in Persian\'s face, right to left, isolated');
  t.eq(x.hits, [['هیچ', 'hič', 'det', ['1. no, none', '2. nothing']], ['جا', 'jā', 'noun', ['1. place', '2. room, space', '3. seat']], ['دنیا', 'donyā', 'noun', ['1. world', '2. the earth']]].map(([h, tl, pos, senses]) => ({head: fa(h), tl, pos, label: true, senses, apart: true})), 'each entry: its headword, its reading, the part of speech a label, the senses numbered, one to a line');
  t.eq(await t.see(() => [getComputedStyle(document.querySelector('.m-dsheet')).direction, ...[...document.querySelectorAll('.m-dsheet .dhead, .m-dsx')].map(e => e.closest('[lang]').lang)]), ['ltr', 'en', 'en'], 'its own words say they are English, left to right');
  await swipe(t, '.m-dshead', 40, {ms: 60}); t.eq([(await open(t)).sheet, await t.see(() => document.querySelector('.m-dsheet').style.transform)], [true, ''], 'pulled a little, it springs back');
  await swipe(t, '.m-dshead', 320); t.eq(await open(t), CLOSED, 'swiped down by its head, it goes');
  await t.press(w(0)); t.eq(await html(), first, 'the chunk has the very cloud it had'); await dictionary(t); await swipe(t, '.m-dsbody', 320); t.eq(await open(t), CLOSED, 'swiped down by its body too');
});
clouds('an answer that comes late', 'book-fa', {}, async t => {
  await hovers(t);
  for (const again of [false, true]) {
    const n = again ? 3 : 1, held = t.holdAnswer(/__lookup/);
    await t.press(w(n), {settle: false}); await t.drawn(); await t.see(() => { document.querySelector('#cloud .mkdict').click(); }); await t.drawn();
    t.eq(await t.count('.m-dsheet .dwait'), 1, 'the sheet waits for it');
    if (again) { await t.see(() => { const s = cloudFor; cloudFor = null; openCloud(s); }); t.eq((await sheet(t)).cloud, false, 'the page opening its cloud again keeps it out of sight'); }
    for (const s of ['.m-dstitle', '.m-dsgl']) { await t.press(s, {settle: false, scroll: false}); await t.drawn(); }
    await held.go();
    t.eq([await t.count('.m-dsheet .dwait'), await t.count('.m-dsheet .ddict .dw') > 0, await t.count('.w.hot.m-dword')], [0, true, 1], 'tapped in meanwhile, the answer comes all the same, the word marked');
    if (!again) { await t.tapAt(20, 20); t.eq(await open(t), CLOSED, 'and it shuts'); }
  }
  const entries = await t.see(() => history.length);
  await t.see(() => { const b = document.createElement('div'); b.className = 'dict m-dict'; Parseh.dictSheet({box: b, lang: {code: 'fa', dir: 'rtl'}, title: 'دوم'}); }); await t.settle();
  t.eq([await t.see(() => history.length) - entries, await t.count('.m-dsheet')], [0, 1], 'a sheet over a sheet takes its place');
  const url = t.page.url(); await back(t); t.eq([await open(t), t.page.url() === url], [CLOSED, true], 'and one going back shuts it, on the page');
});
clouds('the sheet by the keyboard, and the header', 'book-fa', {}, async t => {
  await hovers(t); await t.press(w(0)); await t.see(() => document.querySelector('#cloud .mkdict').focus()); await t.key('Enter');
  t.eq(await shows(t, 'جا jā noun'), true, 'Enter opens it');
  const inside = []; for (const k of ['Tab', 'Tab', 'Tab', 'Shift+Tab', 'Shift+Tab', 'Shift+Tab']) { await t.key(k); inside.push(await t.see(() => !!document.activeElement.closest('.m-dsheet'))); }
  t.eq(inside, Array(6).fill(true), 'Tab goes round inside it'); await t.key('Escape'); t.eq(await open(t), CLOSED, 'Esc shuts it');
  await t.see(() => { scrollTo(0, 0); }); await t.settle();
  const low = await t.see(() => { const l = [...document.querySelectorAll('main .p1 .w')].filter(e => { const r = e.getBoundingClientRect(); return r.top > 420 && r.bottom < 760; }).pop(); l.setAttribute('data-low', ''); return document.body.classList.contains('barhidden'); });
  await t.press('[data-low]', {scroll: false}); await dictionary(t);
  t.eq([low, await t.see(() => [scrollY > 56, document.body.classList.contains('barhidden')]), (await sheet(t)).word], [false, [true, false], 'clear'], 'a word low on the screen is brought up over the sheet, the header staying where it was');
});
clouds('an Arabic book', 'book-ar', {}, async t => {
  await hovers(t); await t.press(w(0)); await dictionary(t);
  const ar = x => [x, 'ar', 'rtl', 'isolate', true], x = await written(t);
  t.eq([x.title.slice(1), x.hits.map(h => [h.head, h.senses])], [ar('').slice(1), [[ar('خرج'), ['1. to go out', '2. to leave', '3. to emerge']], [ar('ثعلب'), ['1. fox']]]], 'in Arabic\'s face, right to left, its senses numbered');
});
clouds('a language with nothing set up', 'book-hi', {}, async t => {
  await hovers(t); await t.press(w(0)); await dictionary(t);
  t.eq([/Nothing is set up to look Hindi words up/.test(await t.text('.m-dsheet .dict')), await t.attr('.m-dsheet .dict a[href]', 'href')], [true, '/settings/reading-help/'], 'it says so, and where to set one up');
  await t.tapAt(20, 20); t.eq(await open(t), CLOSED, 'and shuts');
});
clouds('the question of where another device stopped', 'book-fa', {}, async t => {
  await hovers(t); await t.press(w(0)); await dictionary(t);
  await t.see(() => { ParsehPrefs.ask({by: 'Linux computer', label: '۱ · ۱.۲', at: Date.parse('2026-01-15T07:00:00Z') / 1000, i: 1}); }); await t.move(1500);
  t.eq(await t.count('.pf-bar'), 0, 'it waits while the sheet is up'); await t.tapAt(20, 20); await t.move(1500);
  t.eq([await t.shown('.pf-bar'), await open(t)], [true, CLOSED], 'and is asked after'); await t.press(w(0)); await dictionary(t);
  t.eq([await t.count('.pf-bar'), await t.shown('.pf-bar'), await t.see(() => { const r = document.querySelector('.m-dsheet').getBoundingClientRect(); return [.6, .75, .9].map(k => !!document.elementFromPoint(r.left + r.width / 2, r.top + r.height * k).closest('.m-dsheet')); })], [1, false, [true, true, true]], 'a sheet opened over it, it gives way');
  await t.tapAt(20, 20); t.eq(await t.shown('.pf-bar'), true, 'and is there again after');
});
clouds('a long entry, sideways', 'book-fa', SIDE, async t => {
  await hovers(t); await t.press(w(0)); await dictionary(t);
  const s = await sheet(t); t.eq([s.size, s.word, s.scrolls], ['most', 'covered', ['m-dsbody']], 'at most 86% of the screen, over the word; its body alone scrolls');
  const at = () => t.see(() => [scrollY, document.querySelector('.m-dsbody').scrollTop]), [y0] = await at();
  await swipe(t, '.m-dsbody', -160, {ms: 60, at: .75}); const [y1, b1] = await at(); t.eq([y1 === y0, b1 > 40], [true, true], 'a finger scrolls the entry, not the page');
  await swipe(t, '.m-dsbody', 60, {ms: 40, at: .5}); t.eq((await open(t)).sheet, true, 'pulled down inside it, it scrolls back and stays');
  await back(t); t.eq([await open(t), await t.see(s => { const e = document.querySelector(s), r = e.getClientRects()[0]; return e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); }, w(0))], [CLOSED, true], 'and after it the word is in sight where it was');
});
clouds('a Persian video', 'video-fa', {}, async t => {
  await t.press(seg(0)); t.eq(await lines(t), [['tr', 'hič jā-ye donyā'], ['voc', 'جا jā place'], ['en', 'nowhere in the world']], 'a glossed phrase: its cloud'); await dictionary(t);
  const s = await sheet(t), x = await written(t);
  t.eq([s.size, s.word, x.title, x.hits.map(h => [h.head, h.senses.length])], ['most', 'covered', fa(PHRASE), [[fa('هیچ'), 2], [fa('جا'), 3], [fa('دنیا'), 2]]], 'its sheet as tall as it may be, no room for the phrase under the video; the entry as in a book');
  await swipe(t, '.m-dshead', 320); t.eq(await open(t), CLOSED, 'swiped down, it goes');
});

/* ---- a phrase nobody has glossed, the dictionary on */
clouds('nothing written, in a video', 'video-fa', {}, async t => {
  await looks(t); await t.press(seg(1));
  t.eq([await shows(t, 'مثل mesl noun'), (({cloud, inCloud, gloss}) => [cloud, inCloud, gloss])(await sheet(t))], [true, [false, false, ['unwritten']]], 'the sheet at once, no cloud, saying that nothing is glossed yet'); await back(t); t.eq(await open(t), CLOSED, 'gone');
  for (const [i, j, want] of [[0, 0, ['tr', 'voc', 'en']], [1, 1, ['en']], [2, 0, ['tr']]]) { await t.press(seg(i, j)); t.eq([(await lines(t)).map(l => l[0]), await t.shown('#cloud .mkdict'), await t.count('.m-dback, #cloud .dict')], [want, true, 0], `a phrase with ${want}: its cloud, the dictionary a press away`); if (i < 2) await t.press(seg(i, j)); }
  await dictionary(t); t.eq((await sheet(t)).gloss, ['tr'], 'pressed, the reading stands over the entry');
});
clouds('nothing written, in a book', 'book-sparse-fa', {}, async t => {
  await looks(t); await t.press(row(2)); const s = await sheet(t);
  t.eq([await shows(t, 'مثل mesl noun'), s.cloud, s.gloss, s.word], [true, false, [], 'clear'], 'the sheet at once'); await t.tapAt(20, 20); t.eq(await open(t), CLOSED, 'gone');
  await t.press(row(5)); t.eq([await shows(t, 'سال sāl noun'), await cloud(t)], [true, ''], 'a chunk whose lines are all empty is one with nothing written'); await back(t);
  for (const [n, want] of [[3, [['en', 'do not burn']]], [4, [['tr', 'pas az']]]]) { await t.press(row(n)); t.eq([await lines(t), await t.shown('#cloud .mkdict'), await t.count('.m-dback, #cloud .dict'), await beside(t)], [want, true, 0, true], `one with its ${want[0][0]} alone: its cloud`); if (n === 4) break; await t.see(() => { closeCloud(); }); }
  await dictionary(t); t.eq((await sheet(t)).gloss, ['tr'], 'and the dictionary a press away');
});
clouds('nothing written, sideways, twice', 'book-sparse-fa', SIDE, async t => {
  await looks(t);
  for (const what of ['looked up', 'known already']) { await t.press(row(2)); t.eq([/^(whole|most)$/.test((await sheet(t)).size), await t.see(() => { const b = document.querySelector('.m-dsheet .dict'); return [b.style.maxHeight, b.scrollHeight > b.clientHeight + 1]; })], [true, ['', false]], what + ': the entry whole in the sheet'); await back(t); t.eq(await open(t), CLOSED, 'gone'); }
});
clouds('nothing written, with a mouse', 'book-sparse-fa', MOUSE, async t => {
  await hovers(t); await looks(t); await t.over(w(2)); t.eq([await t.count('#cloud:not([hidden]) .dict .dw') > 0, await t.count('.m-dback')], [true, 0], 'at rest on it, the cloud with the entry in it: no sheet springs up');
});

/* The reader's own script and those beside it (lib/mobilereader.js, lib/wordtouch.js) each hear a click, and any may be read first: here the document's listeners of a click are kept, and let in
   with the one whose words are `mine` first or last. */
const ordered = async (t, capture, mine, first) => {
  await t.page.addInitScript(([capture, mine, first]) => {
    const real = document.addEventListener, held = [];
    document.addEventListener = function (type, fn, o) { if (type === 'click' && !!o === capture) held.push(fn); else real.call(document, type, fn, o); };
    window.__letIn = () => { const layer = f => String(f).includes(mine); held.sort((a, b) => (layer(b) - layer(a)) * (first ? 1 : -1)); held.forEach(f => real.call(document, 'click', f, capture)); return held.length; };
  }, [capture, mine, first]);
  await t.open('/books/persian/sparse-fa/reader/'); t.ok(await t.see(() => __letIn()) > 3, '(the page\'s listeners, in that order)');
};
for (const first of [true, false]) {
  const how = ', the script read ' + (first ? 'first' : 'last');
  clouds('nothing written, the dictionary off' + how, 'book-sparse-fa', {open: false}, async t => {
    await ordered(t, false, 'hasGloss', first);
    await t.press(row(2)); t.has(await cloud(t), 'nothing glossed here yet', 'a tap opens its cloud, which says so');
    await t.press(row(2)); t.eq(await open(t), CLOSED, 'a second closes it');
    await t.press(row(2)); await dictionary(t); t.eq((await sheet(t)).cloud, false, 'its dictionary button opens the sheet'); await back(t);
    await t.press(row(0)); t.eq(await cloud(t), '', 'a chunk with its lines under it opens none');
  });
  clouds('a finger held on a word, and the click of its lifting' + how, 'book-sparse-fa', {open: false}, async t => {
    await ordered(t, true, 'swallow', first); await hovers(t);
    await t.press(w(0)); t.ok(await cloud(t) !== '', 'a tap opens its cloud'); await t.press(w(0)); t.eq(await cloud(t), '', 'and shuts it');
    await t.hold(w(0)); t.eq([await t.count('.wt-menu'), await cloud(t)], [1, ''], 'held, its menu is up, and nothing opens under it as the finger lifts');
  });
}
/* ---- a word opened in the Dictionary, from a reader built before it could be and from one built today */
for (const at of ['old-en', 'en']) for (const form of ['desk', 'mobile']) for (const dark of [false, true]) clouds(`open in the Dictionary, ${at === 'en' ? 'built today' : 'built by a0.4.4'}: ${form}${dark ? ', dark' : ''}`, 'book-' + (form === 'mobile' ? at : at === 'en' ? 'cloud-en' : 'old-bare-en'), {form, dark, storage: {parseh_theme: dark ? 'dark' : 'light'}}, async t => {
  t.eq(await t.see(() => /ParsehDictLink/.test(document.documentElement.innerHTML)), at === 'en', '(the page itself knows of the link only where it was built today)');
  await looks(t); await hovers(t);
  if (form === 'desk') { await t.over(w(0)); await t.move(1000); }   // (a phrase nobody glossed: its cloud is the entry)
  else { await t.press(w(0)); await dictionary(t); }
  const rows = await t.see(() => [...document.querySelectorAll('#cloud .ddict > .dw:not(.dcpd), .m-dsheet .ddict > .dw:not(.dcpd)')].filter(r => r.getClientRects().length).map(r => { const a = [...r.querySelectorAll('.pz-dictlink')]; return [r.querySelector('.dwd').firstChild.textContent.trim(), a.map(a => a.textContent), a[0] ? a[0].getAttribute('href') : '']; }));
  t.eq(rows.map(r => r[1].length), rows.map(() => 1), 'one link a word');
  t.has(rows.map(r => r[0]), 'old', 'the word looked up is among them');
  const {sentence, theme} = await t.see(() => ({sentence: chunkCtx(0).sentence, theme: document.documentElement.getAttribute('data-theme')})), [word, , href] = rows.find(r => r[0] === 'old') || ['', [], ''], u = new URL(href, 'http://x'), q = k => u.searchParams.get(k);
  t.eq([u.pathname, q('q'), q('s'), Array.from(sentence).slice(+q('at')).join('').startsWith(word), theme], ['/dictionary/en/', 'old', sentence, true, dark ? 'dark' : 'light'], 'its address: the word, its sentence, and where it stands in it');
});
/* ---- few glosses: the mark */
const marked = (t, ...sels) => t.see(sels => { const ink = v => { const p = document.createElement('i'); p.style.color = v; document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }, names = {[ink('var(--faint)')]: 'faint', [ink('var(--dim)')]: 'dim', [ink('var(--accent)')]: 'accent'};
  return sels.map(s => { const c = getComputedStyle(document.querySelector(s)); return c.textDecorationLine === 'none' ? 'none' : [c.textDecorationLine, c.textDecorationStyle, c.textDecorationThickness].join(' ').replace('underline dotted 1px', '') + (names[c.textDecorationColor] || c.textDecorationColor); }); }, sels);
const inks = (t, ...sels) => t.see(sels => new Set(sels.map(s => getComputedStyle(document.querySelector(s)).color)).size, sels), few = t => t.see(() => [document.documentElement.classList.contains('m-sparse'), document.querySelectorAll('.m-gl').length]);
clouds('a book with few glosses', 'book-sparse-fa', {}, async t => {
  t.eq([await few(t), await t.see(() => [...new Set([...document.querySelectorAll('.m-gl')].map(e => e.dataset.c))])], [[true, 12], ['0', '3', '4']], 'three chunks of seven have a line of a gloss, and are marked at each of the four levels');
  for (const n of THEMES) { await theme(t, n); t.eq([await marked(t, row(0), row(3), row(4), w(0), row(2), w(2)), await inks(t, row(0), row(2)), await inks(t, w(0), w(2))], [['faint', 'faint', 'faint', 'faint', 'none', 'none'], 1, 1], n + ': a faint dotted line under them, none under the others, the text\'s colour the same'); }
  await hovers(t);
  for (const n of THEMES) { await theme(t, n); t.eq([await marked(t, w(0), w(3), w(4), w(2), w(6)), await inks(t, w(0), w(2))], [['dim', 'dim', 'dim', 'faint', 'faint'], 1], n + ', where every word wears the line: theirs is darker'); }
  await t.press(w(0)); t.eq(await marked(t, w(0)), ['accent'], 'tapped, it lights as any word');
});
for (const hovered of [false, true]) clouds('a chapter that comes later' + (hovered ? ', in hover mode' : ''), 'book-two-fa', {open: false}, async t => {
  const held = t.holdAnswer(/reader\/ch-1\.html/); await t.open('/books/persian/two-fa/reader/');
  if (hovered) await hovers(t);
  t.eq([await few(t), await t.count('section.chapter[data-part]')], [[true, 4], 1], 'counted over the whole book, its second chapter not here yet');
  await t.see(() => { document.querySelector('section.chapter[data-part]').scrollIntoView(); }); await held.go(); await t.move(600);
  t.eq([await t.count('section.chapter[data-part]'), await t.see(() => [...document.querySelectorAll('section.chapter[data-ch="1"] .m-gl')].map(e => e.dataset.c)), await marked(t, row(4), row(5), w(4), w(5))], [0, ['4', '4', '4', '4'], ['faint', 'none', hovered ? 'dim' : 'faint', hovered ? 'faint' : 'none']], 'it comes, its glossed chunk marked');
});
clouds('a book glossed from the front', 'book-front-fa', {open: false}, async t => {
  const held = t.holdAnswer(/reader\/ch-1\.html/); await t.open('/books/persian/front-fa/reader/');
  t.eq([await few(t), await t.count('section.chapter[data-part]')], [[true, 16], 1], 'its first chapter all glossed: few all the same, over the whole book');
  await t.see(() => { document.querySelector('section.chapter[data-part]').scrollIntoView(); }); await held.go(); await t.move(600);
  t.eq(await t.see(() => ['.pass .row[data-c]', '.m-gl'].map(s => document.querySelectorAll('section.chapter[data-ch="1"] ' + s).length)), [12, 0], 'and nothing marked in the second');
});
clouds('a video with few glosses', 'video-fa', {}, async t => {
  t.eq([await few(t), await t.see(() => [...document.querySelectorAll('#segs .w.m-gl')].map(w => w.closest('.seg').dataset.i + ':' + w.dataset.j))], [[true, 3], ['0:0', '1:1', '2:0']], 'three phrases of eight');
  for (const n of THEMES) { await theme(t, n); t.eq([await marked(t, seg(0), seg(1, 1), seg(2), seg(0, 1), seg(1), seg(2, 1)), await inks(t, seg(0), seg(0, 1))], [['dim', 'dim', 'dim', 'faint', 'faint', 'faint'], 1], n + ': their line is darker than the others\''); }
});
clouds('half glossed is not few', 'video-en', {}, async t => { t.eq([await few(t), await marked(t, seg(1), seg(1, 1))], [[false, 0], ['faint', 'faint']], 'no mark, every phrase with its line'); });
clouds('few glosses, over the whole screen', 'video-fa', SIDE, async t => { await caption(t, 0); await full(t); t.eq(await marked(t, '.m-subs .m-subline .w[data-j="0"]', '.m-subs .m-subline .w[data-j="1"]'), ['rgba(255, 255, 255, 0.82)', 'faint'], 'over the picture the glossed one\'s line is near white'); });

/* ---- the size of a video's words */
const slide = async (t, sel, v) => { await t.see(([s, v]) => { const i = document.querySelector(s); i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); }, [sel, v]); await t.settle(); };
for (const [code, dir, more] of [['fa', 'rtl', []], ['ja', 'ltr', ['cjkSpace', 'kanaContrast', 'kanaSize']], ['zh', 'ltr', ['cjkSpace']]]) {
  clouds('the size of the subtitles, ' + code, 'video-' + code, SIDE, async t => {
    await caption(t, 1); await full(t);
    for (const n of THEMES) {
      await theme(t, n); await t.press('.m-vtxt'); await slide(t, '#st-sub', 34);
      const p = await t.box('.parseh-typo'), f = await t.box('.m-subs .m-subline .fa'), [l] = await near(t);
      t.eq([await t.see(() => { const e = document.querySelector('.parseh-typo'), p = document.createElement('i'), r = e.querySelector('.thead').getBoundingClientRect(); p.style.background = 'var(--card)'; document.body.append(p); const c = getComputedStyle(p).backgroundColor; p.remove(); return [getComputedStyle(e).backgroundColor === c, e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)), [...e.querySelectorAll('.trow')].filter(x => x.getClientRects().length).map(x => x.querySelector('input').id)]; }), p.top >= 0 && p.bottom <= p.H && p.right <= p.W], [[true, true, ['st-sub', 'st-gl']], true], n + ': Aa in the corner opens the two sizes over the picture, in the theme\'s colour');
      t.eq([l.size, await t.see(() => getComputedStyle(document.querySelector('.m-subs .m-subline .fa')).direction), f.left >= 0 && f.right <= f.W && f.bottom <= f.H], [34, dir, true], n + ': the subtitle is as large as the slider says, on the screen'); await t.press('.m-vtxt');
    }
    await caption(t, 2); await t.press('.m-vtxt'); await slide(t, '#st-sub', 48); await t.press('.m-vctx');
    const three = await near(t), c = await t.box('.m-subs .m-subctx'), b = await t.box('.m-vtxt');
    t.eq([three.map(l => Math.round(l.size * 10) / 10), c.bottom <= c.H, c.top >= b.bottom || c.right <= b.left], [[39.4, 48, 39.4], true, true], 'at the largest, the lines around are .82 of it, on the screen and clear of the corner');
  });
  clouds('the size of the transcript, ' + code, 'video-' + code, {}, async t => {
    const at = () => t.see(() => [parseFloat(getComputedStyle([...document.querySelectorAll('#segs .seg .fa')].find(e => e.querySelector('.w'))).fontSize), getComputedStyle(document.documentElement).getPropertyValue('--yt-sub').trim()]), P = '.pg-panel[data-pg-page=video]';
    for (const n of THEMES) {
      await theme(t, n); await t.press('#typo'); const p = await t.box(P);
      t.eq([await t.see(P => [...document.querySelectorAll(P + ' [data-pg-group=text] [data-pg-row]')].filter(r => !r.hidden && r.getClientRects().length).map(r => r.dataset.pgRow), P), p.top >= 0 && p.bottom <= p.H + .5, p.right <= p.W], [['fa', 'sub', 'gl', 'width', 'lead', ...more, 'reset'], true, true], n + ': Aa in the header opens the gear at Text');
      await slide(t, P + ' [data-pg-row=fa] input[type=range]', 32); t.eq(await at(), [31, '20px'], n + ': the transcript grows, a phone\'s 1 px less, and the subtitles do not'); await slide(t, P + ' [data-pg-row=fa] input[type=range]', 20); await t.press('.pg-panel .pg-x');
    }
  });
}
clouds('the size of the subtitles, a line in English', 'video-en', {...SIDE, storage: {yt_typo: '{"sub":36}', vd_subctx: '1'}}, async t => {
  for (const [n, want] of [[2, [.82, 1, .82]], [0, [.775, .82]], [1, [.64, 1, .82]]]) { await caption(t, n); if (n === 2) await full(t); t.eq((await near(t)).map(l => Math.round(l.size / 36 * 1000) / 1000), want, `caption ${n}: in proportion to the 36 px asked for`); }
});

/* ---- the browser interface has none of it */
clouds('on a computer, a video', 'video-en', {form: 'desk'}, async t => { await hover(t, seg(1)); t.eq([await t.shown('#cloud .mkcopy'), await t.count('#cloud .mkdict'), await t.shown('#segs .gap .plus')], [true, 0, true], 'the cloud has no such button, and a + stands between the captions'); });
clouds('on a computer, few glosses', 'video-fa', {form: 'desk'}, async t => { t.eq(await few(t), [false, 0], 'a video: no mark'); await t.open('/books/persian/sparse-fa/reader/'); t.eq([await few(t), await marked(t, row(0))], [[false, 0], ['none']], 'nor a book'); });
clouds('on a computer, a book\'s cloud', 'book-fa', {form: 'desk'}, async t => {
  await t.press('#hovermode'); await t.over(w(0)); t.eq([await t.shown('#cloud .mkcopy'), await t.count('#cloud .mkdict'), await t.count('.m-gl')], [true, 0, 0], 'no such button');
  t.eq(await lines(t), await t.see(() => [...document.querySelector('main .p2 .row[data-c="0"] .gl').children].map(c => [c.className, c.textContent.replace(/\s+/g, ' ').trim()])), 'and the same gloss as on a phone: the row\'s own');
});
