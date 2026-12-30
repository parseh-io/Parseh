// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW A DOCUMENT IS PRINTED: “PDF options ▾” in the bar of its page, what is built with them, and what the page says of the PDF
   there is (static/app.js).  XeLaTeX is stood in for (scenes/studio-pdf-options.py); the PDFs a real one makes of the same options:
   tests/test_studio_pdf_print.py; what the zip of the LaTeX holds: tests/test_studio_files.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/pdf options: ' + scene, open: true, ...more});
const DONE = 'a document printed large, in black and white', OPEN = '#pdf-options > summary', size = v => `input[name="pdf-size"][value="${v}"]`;
const chosen = t => t.see(() => [Number(document.querySelector('input[name="pdf-size"]:checked').value), document.querySelector('#ck-pdf-mono').checked]);
const badges = t => t.texts('#buildinfo .badge');
const greyed = t => t.see(() => ['#dl-tex', '#dl-texzip', '#dl-pdf'].map(s => document.querySelector(s).classList.contains('disabled')));
const stale = t => t.attr('#pdf-options-stale', 'title');
/* what of the open menu is off the screen or under something else */
const out = t => t.see(() => [document.querySelector('#pdf-options .menu'), ...document.querySelectorAll('#pdf-options .menu input')].filter(e => {
  const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return r.left < 0 || r.top < 0 || r.right > document.documentElement.clientWidth || r.bottom > innerHeight || e.matches('input') && !(h && e.closest('label').contains(h));
}).map(e => e.value || e.id || 'the menu'));

page('a PDF built with the options chosen', at('a document with no PDF yet'), async t => {
  t.eq([await greyed(t), await badges(t)], [[true, true, true], ['no PDF built yet']], 'with no PDF yet, the LaTeX, its zip and the PDF are greyed among the downloads');
  await t.press(OPEN);
  t.eq([await chosen(t), await out(t)], [[11, false], []], 'the menu opens on the screen at Normal, in colour, every choice of it in reach');
  await t.press(size(17));
  await t.press('#ck-pdf-mono');
  t.eq([await chosen(t), await t.shown('#pdf-options .menu')], [[17, true], true], 'large print, black and white; the menu stays open meanwhile');
  const frame = t.holdAnswer(/GET \/studio\/pdf\//, {lose: 'before'});      // (what draws a PDF is the browser's own page)
  await t.press('#btn-build');
  t.eq(t.wrote(/\/build/).map(w => [w.body.size, w.body.mono]), [[17, true]], 'Build PDF asks for what was chosen');
  t.has((await badges(t))[0], /^PDF ✓ 1 pages · scale 1\.52 · 17 pt · B&W$/, 'the page says what the PDF was built with');
  t.eq([await stale(t), await greyed(t)], [null, [false, false, false]], 'and nothing against it; the downloads are there');
  const b = (await t.get('/studio/api/docs/' + t.notes.doc)).meta.build;
  t.eq([b.status, b.size, b.mono], ['ok', 17, true], 'the document keeps what it was built with');
  const tex = await t.see(p => fetch(p).then(r => r.text()), `/studio/download/${t.notes.doc}/tex`);
  t.eq([tex.includes('\\documentclass[17pt,a4paper]{extarticle}'), tex.includes('\\definecolor{accent}{HTML}{000000}'), tex.includes('\\textcolor[HTML]'), tex.includes('\\expaperbool{')], [true, true, false, true],
    'the LaTeX given is at that size, with no colour in it, its true and false in a column of their own');
  t.eq(await t.see(p => fetch(p).then(async r => [r.headers.get('content-type'), /-latex\.zip"/.test(r.headers.get('content-disposition')), [...new Uint8Array(await r.arrayBuffer())].slice(0, 2)]), `/studio/download/${t.notes.doc}/texzip`),
    ['application/zip', true, [0x50, 0x4b]], 'and its zip comes away');
  t.eq(frame.seen, 1, 'the page takes the new PDF in, for “View PDF”');
  await frame.go();
  t.eq(await t.see(p => fetch(p).then(async r => [r.headers.get('content-type'), (await r.text()).slice(0, 5)]), '/studio/pdf/' + t.notes.doc), ['application/pdf', '%PDF-'], 'and is given it');
});
page('the options changed after the PDF', at(DONE), async t => {
  t.eq([await chosen(t), await stale(t)], [[17, true], null], 'a browser where nothing was chosen starts from what the PDF was built with');
  await t.press(OPEN);
  await t.press(size(11));
  t.eq([await t.text('#pdf-options-stale'), await stale(t)], ['built with other options — rebuild', 'This PDF was built at 17 pt, black and white; the PDF options now say 11 pt, black and white. Build PDF again to use them.'], 'changed, the page says that the PDF is of other options, and of which');
  await t.reload();
  t.eq([await chosen(t), await t.shown('#pdf-options-stale')], [[11, true], true], 'the choice is this document\'s, and is there the next time');
  await t.post('/studio/api/docs', {markdown: '---\ntitle: Another\n---\n\nText.\n'}).then(r => t.open('/studio/doc/' + r.meta.id));
  t.eq(await chosen(t), [11, false], 'and not another document\'s');
});
page('the options on a phone', at(DONE, {form: 'phone'}), async t => {
  for (const [w, h] of [[390, 844], [320, 568]]) {
    await t.resize(w, h);
    await t.reload();
    await t.press(OPEN);
    t.eq([await out(t), await t.sideways()], [[], 0], `${w} px: the menu is on the screen whole, every choice under a finger, and the page does not go sideways`);
    await t.press(size(14));
    t.eq((await chosen(t))[0], 14, `${w} px: a tap chooses`);
    await t.press(OPEN);
    const b = await t.see(() => [...document.querySelectorAll('#buildinfo .badge')].map(e => { const r = e.getBoundingClientRect(); return [e.id, r.left >= 0 && r.right <= document.documentElement.clientWidth && r.width > 0]; }));
    t.eq([b.length >= 3, b.some(x => x[0] === 'pdf-options-stale'), b.filter(x => !x[1])], [true, true, []], `${w} px: what is said of the PDF is on the screen, that its options were others too`);
    await t.see(() => localStorage.clear());
  }
});
