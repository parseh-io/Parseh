// SPDX-License-Identifier: GPL-3.0-or-later
/* A SHELF OF THE APP LEFT OPEN WHILE SYNC TAKES A THING AWAY (docs/sync.md, «The delete box»): shown again it is drawn again (lib/parseh.js); and a card that is still there, whose thing was
   already deleted on the computer, says so when it is deleted here (lib/appholds.js).  The computer is a whole Parseh, paired and synced: scenes/hub-synced.py. */
import { page } from '../stage.mjs';

const CARD = {books: id => `[data-ah-del="book:${id}"]`, videos: id => `[data-ah-del="video:${id.split('/')[1]}"]`, decks: id => `article.dk-card[data-path="${id}"]`};
const AT = {books: '/m/books/', videos: '/m/videos/', decks: '/exercises/'};
const open = t => t.see(() => [...document.querySelectorAll('.dk-dialog.dk-in, .dk-sheet.dk-in')].map(e => e.textContent.replace(/\s+/g, ' ')).join(' | '));
for (const [form, dark] of [['phone', false], ['phone-sideways', true], ['tablet', true], ['tablet-sideways', false]]) for (const kind of ['books', 'videos', 'decks']) {
  page(`a shelf after a sync: ${kind}, ${form}${dark ? ', dark' : ''}`, {scene: 'synced/device', form, dark, storage: {parseh_theme: dark ? 'dark' : 'light'}}, async t => {
    const [one, two] = t.notes.on[kind], card = CARD[kind];
    t.eq(t.notes.there, true, '(all of it is on the computer too)');
    await t.open(AT[kind]); await t.move(1000);
    t.eq([await t.count(card(one)), two ? await t.count(card(two)) : 1], [1, 1], 'they are on the shelf');
    t.eq(await t.later(`the computer deletes: ${kind} 0`), [200, false], 'one is deleted on the computer, and with a sync here');
    await t.move(1000); t.eq(await t.count(card(one)), 1, 'the shelf that is open still has its card');
    await t.hide(); await t.move(300); await t.resume(); await t.move(2000);
    t.eq([await t.count(card(one)), two ? await t.count(card(two)) : 1], [0, 1], 'shown again, it has not; the other is there');
    if (!two) return;
    t.eq(await t.later(`the computer deletes: ${kind} 1`), [200, false], 'the other is deleted there too');
    t.eq(await t.count(card(two)), 1, 'its card is still there');
    await t.hold(card(two)); await t.press('#ah-sel-delete'); await t.move(600);
    const said = await open(t);
    t.has(said, 'already deleted on Desk', 'to delete it: it was already, on the computer, by its name'); t.lacks(said, /\bbin\b/, 'and no bin is spoken of');
    await t.see(() => { [...document.querySelectorAll('.dk-dialog.dk-in .dk-primary, .dk-sheet.dk-in .dk-primary')].at(-1).setAttribute('data-here', ''); }); await t.press('[data-here]'); await t.settle();
    t.has(await t.text('.ah-toast'), /already deleted/, 'which the shelf says'); t.lacks(await t.text('.ah-toast'), 'bin for 30 days', 'and nothing of a bin');
    t.eq(await open(t), '', 'nothing says that it was not deleted');
    await t.move(2000); t.eq(await t.count(card(two)), 0, 'and its card goes');
  });
}
