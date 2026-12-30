// SPDX-License-Identifier: GPL-3.0-or-later
/* EDITING INSIDE A VIDEO AND A BOOK ON A DEVICE (lib/appmedia.js; docs/app-ui.md, "Editing inside a video and a book (3E)"): what is on the screen, by touch, in the five forms.  What is written:
   page/app-edit-saved.mjs.  Scenes: scenes/app-edit.py. */
/* global Devkit, ParsehAppMedia, ParsehGear, ParsehPlayer */
import { page } from '../stage.mjs';
import { band, button, chunk, CHUNK, cloud, DB, enter, fits, FORMS, isOn, KINDS, mark, more, one, PEN, phrase, seen, sheet } from '../scenes/edit-hands.mjs';

const NONE = [/timings\.json$/];                             // (the seeded book is not read out)
for (const form of FORMS) for (const kind of KINDS) page(`editing a ${kind}, ${form}`, {scene: 'app-edit', form, refusals: NONE}, async t => {
  const film = kind === 'video';
  await t.open(t.notes[kind]);
  t.eq([await seen(t, '.gap .plus'), await seen(t, '#notesbtn, #am-notes')], [false, false], 'reading: no ＋ in the seams and no ✱');
  await enter(t);
  const b = await t.see(() => { const r = s => document.querySelector(s).getBoundingClientRect(), h = r('header'), b = r('.dk-band'), p = [...document.querySelectorAll('.gap .plus')].filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect());
    return {over: Math.abs(b.top - h.top) <= 2 && b.height >= Math.max(48, h.height - 1), plus: p.length > 0 && p.every(r => Math.min(r.width, r.height) >= 47.5), at: [h.top, h.height, b.top, b.height]}; });
  t.ok(b.over && b.plus, 'the band covers the top bar, as tall as it, and the seams have their ＋', b);
  await fits(t, 'the edit mode');
  const sel = await one(t, kind);
  await mark(t, sel); t.eq([await t.shown(PEN), await cloud(t)], [true, false], 'a tap marks it with a ✎, and does not open its gloss');
  await t.press(PEN);
  const g = await t.see(() => { const s = document.querySelector('.am-chunk'), r = s.getBoundingClientRect(), h = s.querySelector('.dk-sheet-head'), v = document.querySelector('#vid'), at = x => Math.round(x);
    return {top: at(r.top), left: at(r.left), w: at(r.width), h: at(r.height), film: v && at(v.getBoundingClientRect().bottom), head: h.tagName !== 'HEADER' && h.querySelector('h2').getBoundingClientRect().height >= 16, W: innerWidth, H: innerHeight,
      scrim: [...document.querySelectorAll('.dk-scrim')].filter(x => getComputedStyle(x).display !== 'none').length, band: at(document.querySelector('.dk-band').getBoundingClientRect().right), words: s.querySelector('[data-k=fa]').value.length > 0}; });
  t.eq([g.head, g.words], [true, true], 'its sheet has its head, and the words are a field');
  if (form === 'phone-sideways') t.ok(g.left >= g.W / 2 - 2 && g.h >= g.H - 2, 'the sheet is the right half', g);
  else if (form === 'tablet-sideways') t.ok(g.scrim === 0 && g.band <= g.left + 1, 'the sheet is a panel beside the page, with no scrim, and the band ends at its edge', g);
  else if (film) t.ok(g.film > 0 && Math.abs(g.top - g.film) <= 2 && g.w === g.W, 'the sheet sits under the video, the whole width', g);
  if (film) t.ok(g.film > 0 && g.film <= g.H + 1, 'the video stays in sight', g);
  await fits(t, 'its sheet');
  await t.press(CHUNK + ' [data-k=en]'); await t.keyboard(true);
  const k = await t.see(() => { const f = document.activeElement, r = f.getBoundingClientRect(), v = visualViewport, h = s => { const e = document.querySelector('.am-chunk ' + s); return e.getClientRects().length ? Math.round(e.getBoundingClientRect().height) : 0; };
    return {field: f.dataset.k, up: document.documentElement.dataset.keyboard, over: r.top >= 0 && r.bottom <= v.height + v.offsetTop, alone: h('.dk-sheet-head') + h('.dk-sheet-foot') === 0}; });
  t.eq(k, {field: 'en', up: 'up', over: true, alone: form === 'phone-sideways'}, 'the keyboard up: the field is over it' + (form === 'phone-sideways' ? ', alone' : ''));
  await t.blur(); await t.keyboard(false);
  await button(t, 'More…', '.am-chunk'); await fits(t, 'More'); await t.back(); await t.back();
  t.eq([await t.count('.dk-sheet.dk-in'), await isOn(t)], [0, true], 'Back closes one sheet after the other, and the mode stays on');
  await button(t, '⋯', '.dk-band'); await fits(t, 'the band\'s ⋯'); await t.back();
  await sheet(t, film ? phrase(1, 2) : sel); await more(t, '✂ Cut in two'); t.ok(await t.count('.am-divide .am-cut') > 0, 'cut in two: its places'); await fits(t, 'cut in two');
  while (await t.count('.dk-sheet.dk-in')) await t.back();
  await band(t, 'Gloss a stretch'); await mark(t, film ? phrase(1, 0) : 'main .sub[data-s="1"] [data-c]'); await mark(t, film ? phrase(2, 0) : 'main .sub[data-s="2"] [data-c]');
  t.has(await t.text('.dk-pickbar'), /From (caption|sentence) 2 to (caption|sentence) 3/, 'a stretch picked by tapping on the text'); await fits(t, 'the stretch bar');
  await button(t, 'Next', '.dk-pickbar'); t.eq(await t.shown('.am-llmsheet.dk-in'), true, 'its sheet, for a chatbot'); await fits(t, 'the chatbot\'s sheet');
  while (await t.count('.dk-sheet.dk-in')) await t.back();
  await t.back(); t.eq(await isOn(t), false, 'and the last Back leaves the edit mode');
});

const at = (form, more) => ({scene: 'app-edit', form, refusals: NONE, ...more});
const paused = t => t.see(() => ParsehPlayer.paused());
const play = async t => { await t.press('.nc-dock .nc-play', {scroll: false}); await t.move(1000); };
page('a video: a tap while reading, and the pause of the edit mode', at('phone'), async t => {
  await t.open(t.notes.video); await mark(t, phrase(1, 1)); t.eq([await cloud(t), await t.shown(PEN)], [true, false], 'reading: a tap opens the gloss, and there is no ✎');
  await t.see(() => ParsehPlayer.ungloss()); await play(t); const on = !await paused(t); await enter(t); t.eq([on, await paused(t)], [true, true], 'the video pauses as the edit mode turns on');
  await sheet(t, phrase(1, 1)); const c = await t.see(() => { const g = ParsehPlayer.edit.segs(); return [g[1].start, g[2].start]; }), was = (await t.heard()).length;
  await t.press('.am-chunk .dk-headbtn'); await t.move(Math.ceil((c[1] - c[0]) * 1000) + 2000);
  const h = (await t.heard()).slice(was), [, from, to] = h.length ? [0, h[0][1], h[h.length - 1][2]] : []; t.ok(h.length && Math.abs(from - c[0]) < 0.3 && to > from && to <= c[1] + 0.6 && await paused(t), 'the sheet’s ▶ plays this caption once, and stops at its end', {h, c});
  await t.back(); await t.back(); t.eq([await isOn(t), await paused(t)], [false, true], 'the mode left, it stays paused');
});
page('a book: what a tap is while reading, and while editing', at('phone'), async t => {
  await t.open(t.notes.book); const sel = await one(t, 'book');
  await t.see(() => { window.HEARD = 0; for (const e of ['pointerup', 'click', 'touchend']) document.addEventListener(e, x => { if (x.target.closest && x.target.closest('[data-c]')) window.HEARD++; }, true); });
  await mark(t, sel); t.eq([await t.see(() => window.HEARD) >= 2, await t.shown(PEN)], [true, false], 'reading: it reaches the reader, and there is no ✎');
  await enter(t); await t.see(() => { document.querySelector('#cloud').hidden = true; window.HEARD = 0; }); await mark(t, sel); t.eq([await t.see(() => window.HEARD), await t.shown(PEN), await cloud(t)], [0, true, false], 'editing: none of it does, and the chunk is marked');
});

const bar = t => t.see(() => { const b = document.querySelector('.dk-band'), r = b.getBoundingClientRect(), of = s => b.querySelector(s).getBoundingClientRect();
  return {says: [...b.querySelectorAll('button')].filter(x => x.getClientRects().length).map(x => x.textContent.trim()), end: r.right - of('.dk-band-done').right <= 24, start: of('.dk-band-title').left - r.left <= 24, dir: getComputedStyle(b).direction}; });
for (const form of ['phone', 'tablet-sideways']) page(`one band on a video and a book, ${form}`, at(form), async t => {
  await enter(t, t.notes.video); t.eq(await bar(t), {says: ['✱ 2', '⋯', 'Done ✓'], end: true, start: true, dir: 'ltr'}, 'a video: ✱ with how many phrases have a note, ⋯, and Done ✓ at the end');
  await enter(t, t.notes.book); t.eq([await bar(t), await t.see(() => getComputedStyle(document.body).direction)], [{says: ['⋯', 'Done ✓'], end: true, start: true, dir: 'ltr'}, 'rtl'], 'a Persian book: the same, without ✱, and not from right to left');
});
page('the walk over the phrases with a note', at('phone'), async t => {
  await enter(t, t.notes.video); await t.press('#am-notes');
  const w = () => t.see(() => ({lit: document.querySelectorAll('.am-hasnote').length, walk: (document.querySelector('.am-walk').textContent.match(/\d of \d/) || [])[0], at: (document.querySelector('.dk-picked') || {dataset: {}}).textContent}));
  const a = await w(); t.eq([a.lit, a.walk, await t.shown(PEN)], [2, '1 of 2', true], '✱: the two are lit, and the first is marked'); await fits(t, 'the walk');
  await t.press('.am-walk button:last-child'); const b = await w(); t.eq([b.walk, b.at !== a.at], ['2 of 2', true], '› goes to the next');
});
page('✱ comes with the first note', at('phone', {scene: 'app-edit/no notes'}), async t => {
  await enter(t, t.notes.video); t.eq((await bar(t)).says, ['⋯', 'Done ✓'], 'no note, no ✱');
  await sheet(t, phrase(1, 1)); await t.fill(CHUNK + ' [data-k=note]', 'A NOTE FROM THE DEVICE'); await button(t, 'Save', '.am-chunk'); t.eq((await bar(t)).says, ['✱ 1', '⋯', 'Done ✓'], 'one saved, and it is there');
});

for (const form of ['tablet-sideways', 'tablet', 'phone-sideways', 'phone']) page(`a Persian book beside the sheet, ${form}`, at(form), async t => {
  await enter(t, t.notes.book);
  // a chunk at the start of its line: the right-hand end, where the sheet comes
  const sel = chunk(await t.see(() => { const l = [...document.querySelectorAll('main .pass .w[data-c]')].filter(e => e.getClientRects().length); l.sort((a, b) => b.getBoundingClientRect().right - a.getBoundingClientRect().right); return +l[5].dataset.c; }));
  await sheet(t, sel);
  const room = () => t.see(() => ({side: Devkit.sideOpen(), pad: parseFloat(getComputedStyle(document.body).paddingRight), margin: parseFloat(getComputedStyle(document.body).marginRight), said: document.documentElement.hasAttribute('data-dk-side')}));
  const g = await t.see(sel => { const s = document.querySelector('.am-chunk').getBoundingClientRect(), b = [...document.querySelectorAll(sel)].find(e => e.getClientRects().length).getBoundingClientRect();
    return {right: s.right >= innerWidth - 1 && s.left > 0, under: [...document.querySelectorAll('main .pass .w[data-c], main .row')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.bottom > 0 && r.top < innerHeight && r.right > s.left + 1; }).length,
      seen: b.left >= 0 && b.right <= s.left + 1 && b.top >= document.querySelector('.dk-band').getBoundingClientRect().bottom - 2 && b.bottom <= innerHeight}; }, sel), r = await room();
  if (form === 'phone') t.eq([r.side, r.pad], [0, 0], 'the sheet is under the text: the column is as it was');
  else { t.eq(g, {right: true, under: 0, seen: true}, 'the sheet is at the right, no text is under it, and the chunk is in sight'); t.ok(r.side > 0 && r.pad === r.side, 'the column is narrower by the sheet', r); }
  if (/^tablet/.test(form)) {
    await t.see(() => ParsehGear.mounted().open()); await t.settle();
    const gear = await t.see(() => Math.round([...document.querySelectorAll('.pg-panel')].find(e => !e.hidden && e.getClientRects().length).getBoundingClientRect().width)), both = await room();
    t.ok(gear > 0 && both.side > 0 && both.margin === 0 && Math.abs(both.pad - Math.max(gear, both.side)) <= 1, 'the ⚙ sheet opened over it: the column is narrowed once, by the wider of the two', {gear, both});
    await t.see(() => ParsehGear.mounted().close()); await t.settle();
  }
  await t.press('.am-chunk .dk-x'); t.eq(await room(), {side: 0, pad: 0, margin: r.margin, said: false}, 'closed, the column is wide again');
});

const stroke = async (t, y, dy) => { const touch = (type, touchPoints) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints}); await touch('touchStart', [{x: 200, y}]); for (let i = 1; i <= 10; i++) { await touch('touchMove', [{x: 200, y: y + dy * i / 10}]); await t.move(16); } await touch('touchEnd', []); await t.move(500); };
page('the ✎ within reach while the video plays', at('phone'), async t => {
  await t.open(t.notes.video); t.eq(await seen(t, '#am-edit-float'), false, 'the top bar in sight: there is no second ✎');
  await play(t); for (let k = 0; k < 3; k++) await stroke(t, 700, -400);
  const f = await t.see(() => { const f = document.querySelector('#am-edit-float'), r = f.getBoundingClientRect(), at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2), dock = [...document.querySelectorAll('.nc-dock button')].filter(b => b.getClientRects().length);
    return {gone: document.querySelector('#am-edit').getBoundingClientRect().bottom <= 0, plays: !ParsehPlayer.paused(), finger: Math.min(r.width, r.height) >= 48 && r.bottom <= innerHeight, top: !!at && f.contains(at), dock: dock.length > 0,
      over: dock.filter(b => { const q = b.getBoundingClientRect(); return q.left < r.right && r.left < q.right && q.top < r.bottom && r.top < q.bottom; }).map(b => b.textContent.trim())}; });
  t.eq(f, {gone: true, plays: true, finger: true, top: true, dock: true, over: []}, 'the top bar scrolled away: a ✎ over the page, in a finger’s size, on none of the dock’s buttons');
  await t.press('#am-edit-float', {scroll: false}); t.eq([await isOn(t), await paused(t), await seen(t, '#am-edit-float')], [true, true, false], 'a tap on it turns the edit mode on, and it goes');
  await t.turn('tablet-sideways'); await t.open(t.notes.video); t.eq(await seen(t, '#am-edit-float'), false, 'on a tablet the top bar is in sight, and there is none');
});

page('a computer has none of it', {scene: 'app-edit/a computer', refusals: NONE}, async t => {
  for (const kind of KINDS) { await t.open(t.notes[kind]); t.eq(await t.see(() => ({app: document.documentElement.getAttribute('data-app'), kit: !!window.Devkit, layer: !!window.ParsehAppMedia, drawn: document.querySelectorAll('.dk-band, #am-edit').length, side: document.documentElement.hasAttribute('data-dk-side'),
    rules: [...document.styleSheets].filter(s => /appmedia|devkit/.test(s.href || '')).length})), {app: null, kit: false, layer: false, drawn: 0, side: false, rules: 0}, `a ${kind}: no kit, no edit mode, and no rule of it`); }
});
