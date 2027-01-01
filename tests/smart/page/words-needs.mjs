// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT THIS DECK NEEDS, ON THE PAIR'S PAGE (lib/words.js; a0.8.11): one card, a part a row, each with its button, and "Get everything".  Which parts: tests/smart/fn/words-needs.py. */
import { page } from '../stage.mjs';

const CARD = '[data-wd-needs]', ALL = '[data-wd-needs-all]', flat = x => (x || '').replace(/\s+/g, ' ').trim();
const at = (scene, form) => ({scene: 'words/' + scene, form, open: true});
const states = t => t.see(() => Object.fromEntries([...document.querySelectorAll('[data-need]')].map(e => [e.dataset.need, e.dataset.needState])));
const open = async t => { if (!await t.see(s => document.querySelector(s).open, CARD)) await t.press(CARD + ' > summary'); };
for (const form of ['desk', 'mobile']) {
  page('needs: a pair with nothing here, ' + form, at('de-en', form), async t => {
    t.eq([await t.count(CARD), await t.see(s => document.querySelector(s).open, CARD)], [1, true], form + ': one card, open where there is no pack');
    const s = await states(t);
    t.eq([s.dictionary, s.sentences, s.freq, s.pictures], ['missing', 'missing', 'missing', 'here'], form + ': the dictionary, the sentences and the list are not here; the pictures are');
    t.eq(await t.see(() => [...document.querySelectorAll('[data-need-state="missing"]')].filter(e => e.querySelectorAll('button').length !== 1).map(e => e.dataset.need)), [], form + ': each with its own button');
    t.eq([await t.count('[data-status] [data-get-corpus]'), await t.sideways(), await t.small(CARD)], [0, 0, form === 'desk' ? await t.small(CARD) : []], form + ': said in this card alone, nothing past the side');
    t.has(await t.text(ALL), /^Get everything and build · [\d.]+ [MG]B( and more)?…$/, form + ': Get everything, with what it comes to');
    await t.press(ALL);
    t.has(flat(await t.text('[data-wd-needs-list]')), /the dictionary for German · .*the sentences, with the collections you have not left out.*the frequency list for German · /, form + ': what it gets is said first');
    t.eq(t.wrote(/words\/api\/build/).length, 0, form + ': and nothing has started');
  });
  page('needs: a pack here, ' + form, at('ca-en', form), async t => {
    await open(t);
    t.has(await t.text('[data-need="dictionary"]'), /no dictionary for Catalan/, form + ': what is missing, in its row');
    t.eq(await t.count('[data-status] [data-wd-build-dict]'), 0, form + ': and on no other card');
    t.has(flat(await t.text('[data-wd-build-first]')), /^The build first gets the dictionary( and the frequency list)?: see What this deck needs\.$/, form + ': the build\'s button says what it gets first');
  });
}
page('needs: everything got, and the pack built', at('ca-en', 'desk'), async t => {
  await open(t);
  await t.press(ALL);
  await t.press('[data-wd-needs-go]', {settle: false});
  await t.move(500);
  t.has(await t.text('[data-wd-build-line] span'), /Getting everything, 1 of \d: the dictionary/, 'pressed: one bar, which says what it gets');
  t.eq(await t.count(ALL), 0, 'and the button is not there while it does');
  await t.move(20000);
  await t.settle();
  t.ok(await t.count('[data-levels] li') > 0, 'the pack is built after it');
  t.eq((await states(t)).dictionary, 'here', 'and the dictionary is here');
});
page('needs: a piece of English\'s material by itself', at('bridge', 'mobile'), async t => {
  await open(t);
  await t.press('[data-wd-piece-get="english:sentences:fa-en"]');
  t.has(flat(await t.text('.wd-sheet')), /Persian–English sentences: \d+ MB will be downloaded.*This computer has .* free\./, 'its sheet says how much, and the room');
  await t.press('[data-wd-piece-go]', {settle: false});
  await t.move(100);
  t.eq(t.wrote(/getcorpus/).length, 1, 'and it alone is asked for');
});
page('needs: what can be got again is not in Get everything', at('it-en', 'desk'), async t => {
  await open(t);
  await t.press(ALL);
  t.eq(flat(await t.text('[data-wd-needs-not]')), 'Not the dictionary and the sentences, here already: each is got again from its own button.', 'and its sheet says so');
});
page('needs: on a device', at('app/it-en', 'phone'), async t => {
  t.eq([await t.count(CARD), await t.count(ALL)], [0, 0], 'a device builds nothing, and needs nothing');
});
