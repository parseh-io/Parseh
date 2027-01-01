// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAIR WITH FEW SENTENCES SAYS SO ON ITS PAGE (lib/words.js), with its figures and the reason, on a computer and on a device.  Which pair has few:
   tests/test_words_few.py. */
import { page } from '../stage.mjs';

const at = (scene, form) => ({scene: 'words-few/' + scene, form, open: true});
const FEW = '[data-status] [data-few-sentences]', flat = x => x.replace(/\s+/g, ' ').trim();
const BUILDS = '[data-wd-build], [data-wd-build-freq], [data-wd-build-dict], [data-get-corpus], [data-get-again], [data-get-again-failed], [data-corpus-collections], [data-wd-freq-get], [data-wd-dict-get]';
for (const [form, a] of [['desk', ''], ['mobile', ''], ['phone', 'app/']]) {
  page('few: Hindi, ' + form, at(a + 'hi-en', form), async t => {
    const w = flat(await t.text(FEW));
    t.eq([await t.count(FEW), await t.shown(FEW)], [1, true], form + ': the pair says that it has few sentences');
    t.has(w, '18 of the 20 words of levels 1 to 3 (90 %) have three sentences or more', form + ': with its figures');
    t.has(w, 'Few sentences in Hindi with a translation are free to use', form + ': and the reason');
    t.eq(await t.see(s => { const l = document.querySelector(s), after = (a, b) => !b || !!(a.compareDocumentPosition(b) & 4); return [after(document.querySelector('[data-study]'), l), after(l, document.querySelector('[data-wd-levels-card]'))]; }, FEW), [true, true], form + ': under the Study card, above the levels');
    t.eq(await t.sideways(), 0, form + ': nothing goes past the side');
    if (a) {
      t.has(flat(await t.text('[data-status] [data-pack-state]')), /^Ready, built on The study computer and fetched/, 'a device: the pack came from a computer');
      return t.eq(await t.count(BUILDS), 0, 'and nothing is offered that a device cannot do');
    }
    const TIE = '[data-wd-needs] [data-wd-build-freq], [data-wd-needs] [data-wd-build-dict]';
    t.eq([await t.count(TIE), (await t.text('[data-wd-needs] [data-wd-build-freq]')).includes('gets the frequency list for Hindi (438 KB)')], [2, true], form + ': building again gets the frequency list, with its size, and the dictionary first');
    if (await t.count('[data-wd-freq]')) t.eq(await t.attr('[data-wd-freq]', 'data-freq'), 'none', form + ': the frequency list\'s row says that it is not here');
    t.lacks((await t.texts(TIE + ', [data-wd-freq]')).join(' '), /\bfew\b/i, form + ': that line does not say "few" again');
  });
  page('few: Italian, ' + form, at(a + 'it-en', form), async t => {
    t.eq([await t.count('[data-few-sentences]'), await t.count('[data-status] [data-pack-state]') > 0], [0, true], form + ': a pair with enough says nothing');
    if (a) t.eq(await t.count(BUILDS), 0, 'and on a device nothing is offered that it cannot do');
  });
}
