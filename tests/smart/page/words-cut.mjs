// SPDX-License-Identifier: GPL-3.0-or-later
/* SENTENCES AN OLDER PARSEH CUT INTO WORDS (Japanese, Chinese), cut again where they are, from the pair's page and from Settings: nothing is
   downloaded, and the pack is built again after.  How it is done: tests/test_corpus_cut.py. */
import { page } from '../stage.mjs';

const SAY = /^An older Parseh cut these sentences into words differently, and took some words for others\. They can be cut again here: nothing is downloaded\./;
const flat = x => (x || '').replace(/\s+/g, ' ').trim();

for (const form of ['desk', 'phone']) page('cut: the pair\'s page cuts them again, ' + form, {scene: 'words-cut/pair, a pack', form, open: true}, async t => {
  const at = '[data-wd-needs] [data-wd-cut]';
  t.has(flat(await t.text(at)), SAY, form + ': said in what the deck needs');
  t.has(flat(await t.text(at)), 'The practice pack is built again after.', form + ': and what follows');
  t.eq([await t.shown('[data-wd-cut-go]'), await t.shown('[data-wd-cut-stop]'), await t.sideways()], [true, false, 0], form + ': with its button, and it fits');
  await t.press('[data-wd-cut-go]', {settle: false});
  await t.move(8000);
  await t.settle();
  await t.move(8000);
  await t.settle();
  t.eq([await t.count(at), await t.later('built')], [0, [['ja', 'en', 2]]], form + ': cut, and the pack made once from the words as they are now');
});

page('cut: with no pack yet', {scene: 'words-cut/pair', open: true}, async t => {
  t.eq(/built again after/.test(await t.text('[data-wd-cut]')), false, 'nothing is promised of a pack that is not there');
});

for (const form of ['desk', 'mobile']) page('cut: Settings cuts them again, ' + form, {scene: 'words-cut/Settings', form, open: true}, async t => {
  const R = '[data-row="corpus:ja-en"]';
  await t.see(() => { const b = document.querySelector('[data-open="ja"]'); if (b) b.click(); });
  await t.settle();
  t.has(flat(await t.text(R + ' [data-corpus-cut]')), SAY, form + ': the row says it');
  t.eq([await t.attr(R + ' button[data-cut]', 'class'), await t.sideways()], ['go', 0], form + ': its button stands out, and it fits');
  await t.press(R + ' button[data-cut]', {settle: false});
  await t.move(8000);
  await t.settle();
  t.eq([await t.count(R + ' [data-corpus-cut]'), await t.count(R + ' button[data-get]')], [0, 1], form + ': cut, and nothing more is said');
});
