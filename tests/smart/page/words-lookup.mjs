// SPDX-License-Identifier: GPL-3.0-or-later
/* BOTH LOOKUPS AT HAND IN A WORD'S CLOUD of the study page (lib/words.js, lib/wordsafter.js, lib/lookupboth.js; docs/lookup-by-language.md): the answer is the
   chosen lookup's, one press asks the other, and under "both" the other's stands there where it differs.  What each finds: tests/test_lookup_both.py. */
import { page } from '../stage.mjs';
import { faint, theme } from '../../lib/words_read.mjs';

const CLOUD = '[data-wd-cloud]', ASK = CLOUD + ' .lkb-ask', SAME = CLOUD + ' .lkb-same', HEAD = CLOUD + ' .lkb-head', USED = CLOUD + ' [data-lookup-both]';
const cap = {new: 'The new lookup', established: 'The established lookup'};
const answer = async t => { await t.press('#study-stage .ex-option[data-correct="0"]'); await t.press('#btn-check'); };
const tap = async (t, w) => {
  if (await t.count(CLOUD)) await t.key('Escape');
  await t.see(w => { document.querySelectorAll('[data-here]').forEach(e => e.removeAttribute('data-here')); [...document.querySelectorAll('#study-stage [data-wd-sentence] .wd-w')].find(e => e.textContent === w).setAttribute('data-here', ''); }, w);
  await t.press('[data-here]');
};
for (const form of ['desk', 'mobile', 'phone']) for (const ch of ['established', 'new', 'both'])
  page(`lookup: ${ch}, ${form}`, {scene: 'words-lookup/' + (form === 'phone' ? 'app/' : '') + ch, form, open: true, refusals: [/\/mt\/synonyms/]}, async t => {
    const other = ch === 'new' ? 'established' : 'new';
    for (const when of ['before the answer', 'after the answer']) {
      if (when === 'after the answer') { if (await t.count(CLOUD)) await t.key('Escape'); await answer(t); }
      for (const w of ['dorme', 'rosso']) {
        const n = `${ch}, ${form}, ${when}, ${w}: `;
        await tap(t, w);
        t.ok((await t.text(CLOUD)).includes(w === 'dorme' ? 'sleep' : 'red'), n + 'its entry opens', await t.text(CLOUD));
        if (w === 'dorme') t.eq(await t.count(CLOUD + ' [data-wd-dict]') > 0, when === 'after the answer', n + 'the readers\' entries are there after the answer only');
        if (ch === 'both') { t.eq([await t.count(ASK), await t.count(SAME), await t.count(HEAD)], [0, 0, 0], n + 'they agree: nothing is asked, nothing is added'); continue; }
        t.eq([await t.count(ASK), await t.texts(ASK), await t.attr(USED, 'data-lookup-both')], [1, ['What the other lookup finds'], ch], n + 'the answer is the chosen lookup\'s, and the other can be asked, once');
        if (w === 'dorme') for (const th of ['light', 'dark']) { await theme(t, th); t.eq(await faint(t, ASK), [], n + `the button reads well, ${th}`); }
        if (form === 'phone') t.ok((await t.box(ASK)).h >= 44, n + 'the button is a finger\'s size', await t.box(ASK));
        await t.press(ASK);
        t.eq([await t.texts(SAME), await t.count(ASK)], [[cap[other] + ' finds the same.'], 0], n + 'pressed, it says what the other finds');
        if (w === 'dorme') for (const th of ['light', 'dark']) { await theme(t, th); t.eq(await faint(t, SAME), [], n + `the answer reads well, ${th}`); }
        const b = await t.box(CLOUD);
        t.ok(b.left >= 0 && b.right <= b.W, n + 'and the cloud stays in the window', b);
        const o = await t.box(CLOUD + ' .lkb');
        t.ok(o.left >= 0 && o.right <= o.W, n + 'the other\'s answer too', o);
      }
    }
  });
for (const ch of ['established', 'new', 'both']) page(`lookup: ${ch}, they differ`, {scene: `words-lookup/${ch}, they differ`, form: 'desk', open: true, refusals: [/\/mt\/synonyms/]}, async t => {
  await answer(t);
  await tap(t, 'dorme');
  if (ch !== 'both') await t.press(ASK);
  t.eq(await t.texts(HEAD), [cap[ch === 'new' ? 'established' : 'new'] + ' finds:'], ch + ': what the other finds is told apart, under its name');
  const rows = (await t.text(CLOUD + ' [data-lookup-also]')).replace(/\s+/g, ' ');
  t.ok((ch === 'new' ? /dormire.*to sleep/ : /su.*upon/).test(rows), ch + ': and what it finds is there', rows);
});
