// SPDX-License-Identifier: GPL-3.0-or-later
/* AN EDIT LANDS ON THE COPY OF THE WORD IT WAS OPENED ON: the cloud over a word (static/app.js) and the ✎ of a block (editor.js) name
   what they change by its place among its equals.  Which place is which in the source: tests/test_run_occurrences.py; the words
   coloured: fn/studio-occurrences.py.  Scenes: scenes/studio-occurrences.py. */
import { page } from '../stage.mjs';

const at = scene => ({scene: 'studio/occurrences: ' + scene, open: true});
const buffer = t => t.see(() => document.querySelector('#src').value);
const saved = async t => (await t.get('/studio/api/docs/' + t.notes.doc)).markdown;
// the lines that are not as they were
const changed = (t, now) => { const a = t.notes.source.split('\n'), b = now.split('\n'); return a.length === b.length ? b.filter((l, i) => l !== a[i]) : [`${a.length} lines are ${b.length}`]; };
/* pointed at, given a transliteration by its cloud */
const says = async (t, sel, tr) => {
  await t.see(s => { const all = document.querySelectorAll(s); if (all.length !== 1) throw Error(`${all.length} words are ${s}`); all[0].id = 'the-word'; }, sel);
  await t.over('#the-word');
  await t.press('.fapal .tr-edit[data-kind="translit"] .tr-add', {scroll: false});             // (a page that scrolls puts the cloud away)
  await t.fill('.fapal .tr-edit[data-kind="translit"] .tr-in', tr);
  await t.key('Enter');
};
const word = (w, n) => `#sheet [data-fa="${w}"][data-occ="${n}"]`;

page('the second of two equal words, in a document', at('the French starter'), async t => {
  await says(t, word("l'homme", 1), 'lɔm');
  t.eq(changed(t, await saved(t)), ["- [le]{tl} + [homme]{tl} \\=> [l'homme]{translit:lɔm}, because the h is silent. => true"], 'the one pointed at is given its transliteration, not the one in the note above it');
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet [data-fa="l\'homme"]')].filter(e => e.closest('[data-translit]')).map(e => e.dataset.occ)), ['1'], 'and on the page it alone says it');
});
page('a pair of a matching exercise', at('a matching exercise'), async t => {
  const left = '#sheet .ex-pair-left [data-fa="کتاب"]';
  t.eq(await t.see(() => { const all = [...document.querySelectorAll('#sheet [data-fa="کتاب"]')]; return [all.length, !!all[0].closest('.ex-pair-left')]; }), [2, true], 'the left side of the second pair is drawn before the right side of the first');
  await says(t, left, 'ketāb');
  t.eq(changed(t, await saved(t)), ['- [کتاب]{translit:ketāb} => book'], 'and pointed at, it is the one that changes');
});
page('a word of an explanation, in the preview', at('the Persian starter, in the editor'), async t => {
  await says(t, word('می‌روم', 1), 'miravam');
  t.eq([changed(t, await buffer(t)), await saved(t) === t.notes.source], [['explanation-correct: Right: با اتوبوس *bā otobus*, by bus, and [می‌روم]{translit:miravam} *mi-ravam*, I go.'], true],
    'the text being written changes there, not in the note above it, and nothing is saved yet');
});
page('a word of a row whose explanation is written above it', at('an explanation above its rows, in the editor'), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet [data-fa="کتاب"]')].map(e => !!e.closest('.ex-option'))), [true, false], 'the preview draws the row first');
  await says(t, '#sheet .ex-option [data-fa="کتاب"]', 'ketāb');
  t.eq(changed(t, await buffer(t)), ['- [x] [کتاب]{translit:ketāb}'], 'and the row\'s word is the one that changes');
});
page('a block of a row whose explanation holds the same', at('a block in an explanation and in a row, in the editor'), async t => {
  await t.see(() => { document.querySelector('#sheet .ex-option [data-tl-src="کتاب!"]').id = 'the-block'; });
  await t.over('#the-block');
  await t.see(() => { [...document.querySelectorAll('.rtl-edit-btn')].find(b => b.getClientRects().length).id = 'the-pencil'; });
  await t.press('#the-pencil', {scroll: false});
  t.eq(await t.see(() => document.querySelector('.modal.rtl-modal textarea').value), 'کتاب!', 'its ✎ opens it in the sheet');
  await t.fill('.modal.rtl-modal textarea', 'کتابها!');
  await t.press('.modal.rtl-modal [data-x="ok"]');
  await t.move(1000);
  t.eq(changed(t, await buffer(t)), ['- [x] [کتابها!]{tl}'], 'and the row\'s is the one replaced');
  t.eq(await t.see(() => [document.querySelectorAll('#sheet .ex-option [data-tl-src="کتاب!"]').length, document.querySelector('#sheet .ex-explanation [data-tl-src="کتاب!"]').dataset.tlOcc]), [0, '0'], 'the preview drawn again counts the explanation\'s, now alone, as the first');
});
