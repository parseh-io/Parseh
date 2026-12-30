// SPDX-License-Identifier: GPL-3.0-or-later
/* THE ENTRIES AN AI MODEL WROTE, IN A READER'S PANEL (lib/written.js): under their own label and credit, after the
   dictionary's answer, its credit and the other lookup's button; never among a dictionary's rows.  Drawn for each script,
   on a computer and in the app, and in a book whose reader is older than they are.  What the door answers:
   tests/test_written_panel.py.  Scenes: scenes/dictionary-written.py. */
import { page } from '../stage.mjs';
import { READER, contrast, point, theme } from './dictionary-kit.mjs';

const PANEL = ':is(#cloud:not([hidden]), .m-dsheet)', BLOCK = PANEL + ' [data-written]';
const DARK = {dark: true, storage: {parseh_theme: 'dark'}};
const LOOKS = [['fa', 'desk', '', {}], ['fa', 'desk', '', DARK], ['fa', 'phone', ', the app', {}], ['fa', 'phone', ', the app', DARK],
               ['ar', 'desk', '', {}], ['ja', 'desk', '', {}], ['ja', 'phone', ', the app', {}]];

async function says(t, is) {
  await point(t, t.notes.phrase, BLOCK);
  t.eq(await t.count(BLOCK), 1, `${is}the written entries are there, once`);
  t.eq(await t.see(sel => { const b = document.querySelector(sel), box = b.closest('.ddict'); return [...box.querySelectorAll('.dw, .dsrc, .lkb')].filter(x => x.getClientRects().length && !(x.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)).map(x => x.className); }, BLOCK), [], `${is}after all that the dictionary says`);
  t.has(await t.text(BLOCK + ' .pw-head'), 'Written entries (AI model) — not a published dictionary', `${is}they are called what they are`);
  t.all(await t.texts(BLOCK + ' [data-written-id] .pw-m'), m => /\p{L}/u.test(m), `${is}each has its meaning`);
  t.eq((await t.text(BLOCK + ' [data-written-credit]')).trim(), 'Written by an AI model, checked by a second · Licences', `${is}who wrote them, in one line`);
  const box = await t.see(sel => { let sc = document.querySelector(sel).parentElement; while (sc && !/(auto|scroll)/.test(getComputedStyle(sc).overflowY)) sc = sc.parentElement; const r = (sc || document.body).getBoundingClientRect(); return {top: r.top, bottom: r.bottom, left: r.left, right: r.right, W: innerWidth, H: innerHeight, over: sc ? sc.scrollWidth - sc.clientWidth : 0}; }, BLOCK);
  t.ok(box.top >= -1 && box.bottom <= box.H + 1 && box.left >= -1 && box.right <= box.W + 1 && box.over <= 1, `${is}the panel stays in the window`, box);
  await t.bring(BLOCK + ' [data-written-credit] a');
  await t.at(BLOCK + ' [data-written-credit] a');
  const link = await t.box(BLOCK + ' [data-written-credit] a');
  t.ok(link.top >= 0 && link.bottom <= link.H && await t.attr(BLOCK + ' [data-written-credit] a', 'href'), `${is}scrolled to its end, the way to the licences can be taken`, link);
  for (const [sel, what] of [['.pw-m', 'a meaning'], ['.pw-head', 'their label'], ['.pw-credit', 'their credit']]) { const r = await contrast(t, `${BLOCK} ${sel}`); t.ok(r >= 4.5, `${is}${what} can be read`, r); }
}

for (const [code, form, app, more] of LOOKS) {
  const name = `${code}, ${form}${more.dark ? ', dark' : ''}`;
  page(`dictionary: the written entries in a book, ${name}`, {scene: `dictionary-written/${code}${app}`, form, ...READER, ...more}, async t => {
    await theme(t, more.dark ? 'dark' : 'light');
    await says(t, name + ': ');
  });
}
for (const form of ['desk', 'mobile'])
  page(`dictionary: the written entries in a book built by a0.8.6, ${form}`, {scene: 'dictionary-written/a reader of a0.8.6', form, ...READER}, async t => { await says(t, `a0.8.6's book, ${form}: `); });

page('dictionary: the written entries at the Dictionary, in the app', {scene: 'dictionary-written/door, the app', form: 'phone', open: true}, async t => {
  t.has(await t.text('#dd-root'), 'Written entries (AI model)', 'they have a section of their own, and its name');
  t.ok(await t.sideways() <= 1, 'nothing is wider than the window', await t.sideways());
});
