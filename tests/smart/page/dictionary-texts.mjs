// SPDX-License-Identifier: GPL-3.0-or-later
/* A CHUNK OF A TEXT, OPENED (lib/texts.js, lib/dictlink.js): what Parseh was not sure of, its words, and each word's way to the
   Dictionary -- a new tab on a computer, a sheet over the text in the app.  The address of a word, exact, in every language:
   fn/dictionary-link.mjs.  Scenes: scenes/dictionary-texts.py. */
import { page } from '../stage.mjs';

const SHEET = '.tx-sheet:not([hidden])', LINK = SHEET + ' .pz-dictlink', flat = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ').trim();
const chunk = async (t, words) => { await t.see(w => { document.querySelectorAll('[data-asked]').forEach(e => e.removeAttribute('data-asked')); [...document.querySelectorAll('.tx-c')].find(c => c.textContent.includes(w)).setAttribute('data-asked', ''); }, words); await t.press('[data-asked]'); };
const links = t => t.see(s => [...document.querySelectorAll(s)].map(a => { const u = new URL(a.href); return [u.pathname, u.searchParams.get('q'), u.searchParams.get('s'), u.searchParams.get('at')].join('|'); }), LINK);

for (const [form, app] of [['desk', ''], ['phone', '/the app']]) {
  const o = {scene: 'dictionary-texts' + app, form, open: true};
  page(`texts: a chunk and the Dictionary, ${form}`, o, async t => {
    t.eq(await t.see(() => [...document.querySelectorAll('.tx-doubt')].map(e => e.querySelector('.tx-fa').textContent)), ['dorme.'], 'the chunk Parseh was not sure of is marked; one it was sure of, and one a review settled, are not');
    t.has(await t.attr('.tx-doubt', 'title'), 'name none of its words', 'with the reason');
    await chunk(t, 'dorme.');
    const said = await flat(t, SHEET);
    t.has(said, 'dormire to sleep', 'its sheet: its vocabulary, drawn'); t.lacks(said, '\\dw', 'and not as it is written in the file');
    t.has(said, /not sure of this gloss: .*name none of its words/, 'and the reason in words');
    t.eq(await links(t), ['/dictionary/it/|dorme|Il gatto dorme.|9'], 'the way to the Dictionary: the word without its full stop, its sentence, its place');
    if (form === 'desk') t.eq(await t.attr(LINK, 'target'), '_blank', 'in a new tab');
    else {
      const href = await t.attr(LINK, 'href');
      await t.press(LINK);
      t.eq(await t.attr('.pz-dlsheet iframe', 'src'), href + '&frame=sheet', 'pressed: the Dictionary in a sheet over the text');
      await t.press('.pz-dlsheet [data-pz-dlback]');
      t.eq([await t.count('.pz-dlsheet'), await t.count(SHEET)], [0, 1], '"Back to the text" closes it, and the chunk is still open');
    }
    await chunk(t, 'Il gatto');
    t.eq((await links(t)).map(l => l.split('|')).map(l => l[1] + '@' + l[3]), ['Il@0', 'gatto@3'], 'a chunk of two words: a way for each');
    if (form === 'phone') t.eq(await t.small(SHEET), [], 'and every tap area of the sheet is a finger\'s size');
  });
  page(`texts: right to left, ${form}`, o, async t => {
    for (const code of ['fa', 'ar']) {
      await t.open(t.notes[code]);
      const [line, first, last] = await t.see(() => { const n = document.querySelector('.tx-tr').firstChild, x = i => { const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 1); return r.getBoundingClientRect().left; }; return [n.data, x(0), x(n.length - 1)]; });
      t.ok(line.endsWith('.') && last > first, code + ': the line in our letters ends in its full stop, at its right', [line, first, last]);
    }
    if (form === 'phone') { t.eq(await t.see(() => window.ParsehPage.onBack()), true, 'Android\'s back is the page\'s'); await t.settle(); t.eq(await t.see(() => location.pathname), '/texts/', 'and goes to Texts'); }
  });
}
