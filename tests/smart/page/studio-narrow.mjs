// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STUDIO IN A NARROW WINDOW, its ordinary pages (static/app.css, static/app.js bindBarHide): the editor's bar, the two sides of a
   flashcard, and the two bars of a document's page, which go as it is read down and come back on the smallest move up.  The mobile
   pages' own bars: page/settings-studio.mjs.  Scenes: scenes/studio-narrow.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/narrow: ' + scene, open: true, ...more});

/* ---------------- the editor's bar */
/* what of these is off the screen, or under something else (one that rests lets a tap through to its own bar) */
const lost = (t, sel) => t.see(sel => [...document.querySelectorAll(sel)].filter(b => b.getClientRects().length).filter(b => {
  const q = b.getBoundingClientRect(), h = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
  return q.left < 0 || q.top < 0 || q.right > document.documentElement.clientWidth || q.bottom > innerHeight || !h || !(b.disabled ? b.closest('.topbar').contains(h) : b.contains(h));
}).map(b => (b.id || b.textContent).trim().slice(0, 20)), sel);
const BAR = '.topbar :is(a, button, label, summary):not(.menu *)', EXERCISES = '.topbar details.dropdown:has(#btn-exercise)', COLOURS = '.topbar details.colour-pick';
/* the bar, then each of its two menus open: what is lost, and how far the page can go sideways */
const across = async t => {
  const bad = await lost(t, BAR);
  for (const d of [EXERCISES, COLOURS]) {
    await t.see(d => { document.querySelector(d).open = true; }, d);
    bad.push(...await lost(t, d + ' .menu :is(button, label)'));
    if (await t.sideways() > 0) bad.push('the page goes sideways, open: ' + d);
    await t.see(d => { document.querySelector(d).open = false; }, d);
  }
  if (await t.sideways() > 0) bad.push('the page goes sideways');
  return bad;
};
for (const [name, form, from, to, step] of [['the editor of a Japanese document', 'desk', 280, 1440, 10], ['the editor', 'phone', 280, 800, 20]])
  page(`${name}, at every width, ${form === 'desk' ? 'with a mouse' : 'with a finger'}`, at(name, {form}), async t => {
    t.eq([await t.shown('#ins-kana'), await t.see(BAR => [...document.querySelectorAll(BAR)].filter(b => b.getClientRects().length).length >= 25, BAR)], [form === 'desk', true], 'its bar holds all the editor does');
    const bad = [];
    for (let w = from; w <= to; w += step) { await t.page.setViewportSize({width: w, height: 900}); await t.drawn(); for (const x of await across(t)) bad.push(`${w} px: ${x}`); }
    t.eq(bad, [], `from ${from} to ${to} px every button, and every entry of its two menus, is on the screen and in reach, and the page never goes sideways`);
    if (form !== 'desk') return;
    await t.resize(1400, 900);
    t.eq(await t.see(() => { const [a, b] = ['.topbar .hublink', '.topbar .topbar-actions'].map(s => document.querySelector(s).getBoundingClientRect()); return [a.right <= b.left, a.top < b.bottom && b.top < a.bottom]; }), [true, true], 'in a wide window its buttons stand beside the name, not under it');
  });
page('saved from a phone', at('the editor', {form: 'phone'}), async t => {
  for (const w of [320, 400]) {
    await t.resize(w, 860);
    await t.press(EXERCISES + ' > summary');
    t.eq([await lost(t, EXERCISES + ' .menu button'), await t.count(EXERCISES + ' .menu button'), await t.see(() => scrollX)], [[], 3, 0], `${w} px: a tap on “Exercises ▾” opens its three entries on the screen`);
    await t.press(EXERCISES + ' > summary');
    await t.fill('#src', (await t.see(() => document.querySelector('#src').value)).replace(/^Some text.*$/m, `Some text, saved at ${w} px.`));
    await t.press('#btn-save');
    t.has((await t.get('/studio/api/docs/' + t.notes.doc)).markdown, `saved at ${w} px.`, `${w} px: a tap on Save saves`);
  }
});

/* ---------------- a card, both of its sides shown */
/* its sides: joined (side by side on one line, touching) or apart */
const sides = (t, sel) => t.see(sel => [...document.querySelectorAll(sel)].filter(c => c.getClientRects().length).map(c => {
  const [f, b] = ['front', 'back'].map(s => c.querySelector(':scope > .ex-card-' + s).getBoundingClientRect()), line = b.top < f.bottom && f.top < b.bottom, gap = Math.max(b.left - f.right, f.left - b.right);
  return [c.dataset.cardType, !!c.querySelector('.ex-card-blocks'), line && Math.abs(gap) <= 1 ? 'joined' : !line || gap >= 20 ? 'apart' : 'neither'];
}), sel);
const OLD = [['jolly', false, 'joined'], ['vocab', false, 'joined'], ['opposites', false, 'joined']];
page('cards of one line and a card of blocks', at('old cards in the editor'), async t => {
  for (const w of [1400, 400]) {
    await t.resize(w, 900);
    t.eq(await sides(t, '#sheet .ex-flashcard'), [...OLD, ['jolly', true, 'apart']], `${w} px: the sides of a card of one line are side by side and touch; those of a card with blocks stand apart`);
  }
});
page('cards of one line, in a deck on a phone', at('old cards in a deck', {form: 'phone'}), async t => {
  for (const n of [1, 2, 3]) await t.press(`.dk-row:nth-of-type(${n}) .dk-row-toggle`);
  t.eq((await sides(t, '.dk-row-preview .ex-flashcard')).sort(), [...OLD].sort(), 'opened in their rows, front and back are side by side and touch');
});

/* ---------------- the bars of a document's page */
const DOWNLOAD = '.topbar details.dropdown:has(#dl-html) > summary';
/* the bar's row of buttons, moved sideways to one of them */
const inRow = async (t, sel) => { await t.see(s => document.querySelector(s).scrollIntoView({block: 'nearest', inline: 'nearest'}), sel); await t.settle(); };
const PHONES = [[390, 844], [320, 568]];
const bars = t => t.see(() => {
  const box = s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom)]; };
  const reach = s => { const e = document.querySelector(s), r = e.getBoundingClientRect(), y = r.top + r.height / 2, h = y >= 0 && y <= innerHeight && document.elementFromPoint(r.left + r.width / 2, y); return !!h && e.contains(h); };
  const over = document.elementFromPoint(innerWidth / 2, 8);
  return {y: Math.round(scrollY), top: box('.topbar'), tool: box('#typobar'), taps: [reach('.topbar .hublink'), reach('#btn-toc')], text: !!over && !over.closest('.topbar, .toolbar, .metabar')};
});
/* they stand, one under the other at the top of the screen, and a tap reaches them; or both are off it, and a tap there reaches the text */
const stand = b => b.top[0] === 0 && Math.abs(b.tool[0] - b.top[1]) <= 1 && b.taps.every(Boolean) && !b.text;
const away = b => b.top[1] <= 0 && b.tool[1] <= 0 && !b.taps.some(Boolean) && b.text;
/* read down by so much, or back up: the page moved, as a finger moves it */
const swipe = async (t, dy) => { await t.see(dy => scrollBy(0, dy), dy); await t.settle(); };
const heading = (t, n) => t.see(n => Math.round([...document.querySelectorAll('.sheet h2')].find(h => h.textContent.trim().endsWith('Section ' + n)).getBoundingClientRect().top), n);
const phones = (name, fn) => { for (const [w, h] of PHONES) page(`${name}, ${w} px`, at('a long note', {form: 'phone'}), async t => { await t.resize(w, h); await t.reload(); await fn(t, w, h); }); };

phones('a note read on a phone', async (t, w, h) => {
  let b = await bars(t);
  const head = b.tool[1];
  t.eq([b.top[0], b.tool[0] >= b.top[1], b.taps], [0, true, [true, true]], 'its two bars are at the top, the way home and Contents in reach');
  t.ok(b.top[1] - b.top[0] + b.tool[1] - b.tool[0] <= h * .33, 'and take a third of the screen at most', b);
  await swipe(t, 100);
  b = await bars(t);
  t.eq([b.y > 60 && b.y < head, b.top[0], b.taps[0]], [true, 0, true], 'moved a little, with the head of the page still in sight, they stand');
  await swipe(t, h * .7);
  b = await bars(t);
  t.ok(b.y > 300 && away(b), 'read down, both are gone and a tap at the top reaches the text', b);
  await swipe(t, -60);
  b = await bars(t);
  t.ok(b.y > 200 && stand(b), 'the smallest move up brings both back, in reach', b);
  await inRow(t, DOWNLOAD);
  await t.press(DOWNLOAD, {scroll: false});
  const m = await t.box('.topbar details[open] .menu');
  t.ok(m && m.top >= 0 && m.left >= 0 && m.right <= m.W && m.bottom <= m.H, '“Download ▾” opens on the screen', m);
  await swipe(t, h * .5);
  t.eq([away(await bars(t)), await t.count('.topbar details[open], .toolbar details[open]')], [true, 0], 'read on, it closes and goes with the bars');
  await t.see(() => scrollTo(0, 0));
  await t.settle();
  b = await bars(t);
  t.eq([b.top[0], b.tool[1], b.taps], [0, head, [true, true]], 'at the top of the page they are where they were');
});
phones('the bars of a note, button by button', async (t, w, h) => {
  /* each control brought into its own row's sight: what a tap still misses */
  const missed = sel => t.see(sel => [...document.querySelectorAll(sel)].filter(e => !e.disabled && !e.closest('[hidden], .menu') && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden').map(e => {
    e.scrollIntoView({block: 'nearest', inline: 'nearest'});
    const r = e.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return [e.id || e.textContent.trim().slice(0, 20), !!hit && (e.contains(hit) || [...e.labels || []].some(l => l.contains(hit)))];
  }), sel);
  const top = await missed('.topbar a, .topbar summary, .topbar button');
  t.eq([top.length >= 8, top.filter(x => !x[1])], [true, []], 'every button of the upper bar can be brought into its row and tapped');
  await t.see(() => { document.querySelector('.topbar-actions').scrollLeft = 0; });
  t.eq(await t.see(() => ['[data-parseh-theme]', '[data-parseh-gear]'].map(s => { const e = document.querySelector('.topbar ' + s), r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.width >= 47.5 && r.height >= 47.5 && e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); })), [true, true],
    '◐ and ⚙ need no bringing: they stand at the row\'s end, a finger wide');
  t.eq(await missed('#typobar button, #typobar input, #typobar select'), [['btn-toc', true], ['btn-glosses', true], ['btn-backlinks', true], ['btn-typo', true]], 'the lower bar has Contents, Glosses, Linked from and Aa, and no more');
  await t.see(() => document.querySelector('.topbar .hublink').focus());
  const cut = [], met = [];
  for (let i = 0; i < 9; i++) {
    await t.key('Tab');
    const f = await t.see(() => { const e = document.activeElement, row = e.closest('.topbar-actions'); if (!row) return null; const r = e.getBoundingClientRect(), q = row.getBoundingClientRect(); return [e.id || e.textContent.trim().slice(0, 12), r.left >= q.left - 1 && r.right <= q.right + 1]; });
    if (f) (f[1] ? met : cut).push(f[0]);
  }
  t.eq([met.length >= 5, cut], [true, []], 'gone through with Tab, each is brought into sight');
  await t.see(() => document.activeElement.blur());
  const tall = (await bars(t)).tool[1];
  await t.press('#btn-typo');
  const g = await t.see(() => { const p = document.querySelector('.pg-panel'), r = p.getBoundingClientRect(), text = p.querySelector('[data-pg-group=text]'), b = p.querySelector('.pg-body').getBoundingClientRect();
    return [Math.round(r.bottom) === innerHeight && r.height < innerHeight * .7, Math.abs(text.getBoundingClientRect().top - b.top) < 40, [...p.querySelectorAll('input[type=range]')].filter(i => i.getClientRects().length && getComputedStyle(i).visibility !== 'hidden').map(i => i.closest('.pg-row').dataset.pgRow)]; });
  t.eq(g, [true, true, ['fa', 'base', 'width', 'lead', 'voce']], 'Aa opens the settings of the text at the foot of the screen, their five sliders there');
  t.eq((await missed('.pg-panel input, .pg-panel button, .pg-panel select')).filter(x => !x[1]), [], 'each in reach');
  t.eq((await bars(t)).tool[1], tall, 'and the bars are no taller for it');
  await swipe(t, 400);
  t.eq([away(await bars(t)), await t.shown('.pg-panel')], [true, true], 'the text read on above them, the bars go and the settings stay');
  await t.press('.pg-panel .pg-x', {scroll: false});
  t.eq([await t.shown('.pg-panel'), await t.attr('#btn-typo', 'aria-expanded')], [false, 'false'], 'until they are closed');
});
phones('from place to place in a note', async (t, w, h) => {
  const to = async n => { await t.press('#btn-toc', {scroll: false}); await t.see(n => { [...document.querySelectorAll('.toc-list a')].find(a => a.textContent.trim().endsWith('Section ' + n)).id = 'to-' + n; }, n); await t.press('#to-' + n); return bars(t); };
  let b = await to(9), y = await heading(t, 9);
  t.eq([away(b), y >= 0 && y <= 40], [true, true], 'further down by the contents: the heading is at the top of the screen, the bars gone');
  await swipe(t, -60);
  b = await to(3); y = await heading(t, 3);
  t.eq([stand(b), y >= b.tool[1] - 1 && y <= b.tool[1] + 40], [true, true], 'further up: the bars are back, and the heading just under them');
  await swipe(t, -60);
  b = await bars(t);
  await t.resize(h, w);
  t.near((await bars(t)).y, b.y, 5, 'the phone turned on its side, the page stays where it was');
  await t.resize(w, h);
  await t.open('/lib/devkit.css');
  // (the stage's clock takes away what the browser says of how a page was come to: said again here, as it says it)
  await t.page.addInitScript(() => { const type = sessionStorage.getItem('opened') ? 'reload' : 'navigate'; sessionStorage.setItem('opened', '1'); performance.getEntriesByType = k => k === 'navigation' ? [{type}] : []; });
  await t.page.addInitScript(() => { const f = Element.prototype.scrollIntoView; window.__placed = 0; Element.prototype.scrollIntoView = function (...a) { if (this.id === 'sec-7') window.__placed++; return f.apply(this, a); }; });
  await t.open(`/studio/doc/${t.notes.doc}#sec-7`);
  y = await heading(t, 7);
  t.eq([away(await bars(t)), y >= 0 && y <= 40], [true, true], 'a link to a heading opens at it, the bars gone');
  // (where the page was read to is the browser's to find again, which keeps it in its own time: what is Parseh's is not to undo it)
  const placed = [await t.see(() => window.__placed)];
  await t.reload();
  t.eq([...placed, await t.see(() => window.__placed)], [1, 0], 'and opened again, the page does not take its reader back to that heading');
});
page('a tag typed on a phone', at('a long note', {form: 'phone'}), async t => {
  await t.resize(320, 568);
  await t.press('#tag-input');
  await t.resize(320, 330);                                  // the keyboard is up, and the page has moved a little
  await swipe(t, 60);
  await t.see(() => document.querySelector('#tag-input').scrollIntoView({block: 'nearest'}));
  await t.type(null, 'abc');
  t.eq(await t.see(() => { const e = document.querySelector('#tag-input'), r = e.getBoundingClientRect(); return [e.value, document.elementFromPoint(r.left + 10, r.top + r.height / 2) === e]; }), ['abc', true], 'the field is in sight, not under the bar');
});
page('the bars of a note on a desk', at('a long note'), async t => {
  let b = await bars(t);
  const {top, tool} = b;
  await t.page.mouse.move(640, 500);
  await t.page.mouse.wheel(0, 700);
  await t.settle();
  b = await bars(t);
  t.eq([b.y > 300, b.top[1] < 0, b.tool, b.taps[1]], [true, true, [0, tool[1] - tool[0]], true], 'read down, the upper bar goes with the page and the lower one stays at the top');
  await t.page.mouse.wheel(0, -60);
  await t.settle();
  t.eq([(await bars(t)).top[1] < 0, (await bars(t)).tool[0]], [true, 0], 'a little way up brings nothing back');
  await t.press('#btn-bars', {scroll: false});
  const there = () => t.see(() => ['.topbar', '.metabar', '#typobar', '#btn-bars-show'].map(s => document.querySelector(s).getClientRects().length > 0));
  t.eq(await there(), [false, false, false, true], '“hide bars” takes all three away');
  await t.see(() => scrollTo(0, 0));
  await t.settle();
  const y = await t.see(() => document.querySelector('#sheet').getBoundingClientRect().top);
  t.ok(y >= 0 && y < 60, 'and the text begins at the top of the window', y);
  await t.see(() => { location.hash = '#sec-5'; });
  await t.settle();
  t.near(await heading(t, 5), 10, 3, 'where a heading gone to stands too');
  const other = (await t.post('/studio/api/docs', {markdown: '---\ntitle: Another\n---\n\nText.\n'})).meta.id;
  await t.open('/studio/doc/' + other);
  t.eq(await there(), [false, false, false, true], 'another document is read the same way');
});
page('the name in the bar', at('a long note', {form: 'phone'}), async t => {
  await t.cdp.send('DOM.enable');
  await t.cdp.send('CSS.enable');
  const {root} = await t.cdp.send('DOM.getDocument', {depth: 0});
  const faces = async selector => (await t.cdp.send('CSS.getPlatformFontsForNode', {nodeId: (await t.cdp.send('DOM.querySelector', {nodeId: root.nodeId, selector})).nodeId})).fonts.map(f => f.familyName);
  t.eq([await faces('.topbar .hublink'), (await faces('.topbar .hublink .glyph')).includes('TeX Gyre Chorus')], [['TeX Gyre Chorus'], false], 'is painted in TeX Gyre Chorus, the letter beside it is not');
});
/* the settings of the text over the foot of the screen, the page read on behind them */
const shuts = {'its ✕': t => t.press('.pg-panel .pg-x', {scroll: false}), 'the way back of the phone': async t => { await t.see(() => history.back()); await t.settle(); },
  'the page itself': async t => { await t.see(() => ParsehGear.mounted().close()); await t.settle(); }};
page('the keyboard along a phone\'s bar', at('a long note', {form: 'phone'}), async t => {
  await t.see(() => document.querySelector('.topbar .hublink').focus());
  const seen = [];
  for (let i = 0; i < 12; i++) { await t.key('Tab'); const at = await t.see(() => { const e = document.activeElement, row = e.closest('.topbar-actions'); if (!row) return null; const r = e.getBoundingClientRect(), b = row.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return [e.textContent.trim().slice(0, 12), r.left >= b.left - 1 && r.right <= b.right + 1 && e.contains(h)]; }); if (at) seen.push(at); }
  t.ok(seen.length >= 6, 'reaches its buttons', seen);
  t.all(seen, ([, there]) => there, 'each is brought into the row\'s view, and nothing lies over it');
});
page('the settings of the text shut after reading on', at('a long note', {form: 'phone'}), async t => {
  for (const [how, shut] of Object.entries(shuts)) {
    await swipe(t, -20);                                                     // the bars, back
    await t.press('#btn-typo');
    await t.see(() => scrollBy(0, 700)); await t.settle();
    const was = await t.see(() => scrollY);
    await shut(t);
    if (await t.see(() => ParsehGear.mounted().isOpen())) await shut(t);                     // the list of all settings, then the page
    await t.move(200);
    t.eq([await t.see(() => ParsehGear.mounted().isOpen()), Math.round(await t.see(() => scrollY) - was)], [false, 0], how + ' leaves the page where it was read to');
    t.eq(await t.see(() => history.scrollRestoration), 'auto', how + ': and it is found there again after another page');
  }
});
