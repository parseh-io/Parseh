// SPDX-License-Identifier: GPL-3.0-or-later
/* THE COMPUTER'S SHELVES WHILE SYNC TAKES A THING AWAY (docs/sync.md, «The delete box»): the page left open is drawn again when it is shown
   again (lib/parseh.js); a card still drawn, whose thing was deleted on the other computer, says so when it is deleted here
   (lib/syncpage.js), and the box says where a thing is.  The other computer is a whole Parseh, paired and synced: scenes/sync-shelves.py.
   The device's shelves: hub-synced.mjs. */
import { page } from '../stage.mjs';

const CARD = {books: id => `a.book[href="${id}/reader/index.html"]`, videos: id => `[data-del][data-body*="${id.split('/')[1]}"]`, docs: id => `a.card[data-id="${id}"]`, decks: id => `article.dk-card[data-path="${id}"]`};
const BIN = {books: id => CARD.books(id) + ' .card-del', videos: CARD.videos, docs: id => CARD.docs(id) + ' .card-del', decks: id => CARD.decks(id) + ' [data-x="delete"]'};
const AT = {books: '/books/', videos: '/youtube/', docs: '/studio/', decks: '/exercises/'};
const notice = t => t.see(() => { const g = document.querySelector('[data-sync-gone]'), box = g || document.querySelector('[data-sync-delete]');
  return box && {gone: !!g, text: box.textContent, buttons: [...box.querySelectorAll('button')].map(b => b.textContent), red: [...box.querySelectorAll('button')].some(b => getComputedStyle(b).backgroundColor === 'rgb(179, 38, 30)')}; });
/* the bin of a card is there under the pointer */
const bin = async (t, sel) => { await t.bring(sel); await t.see(s => document.querySelector(s).click(), sel); await t.move(1000); return notice(t); };
/* a tab come back to: the browser says so with this event */
const again = async t => { await t.see(() => { document.dispatchEvent(new Event('visibilitychange')); }); await t.move(2000); };
const toasts = t => t.see(() => [...document.querySelectorAll('#parseh-toast, .toast, #toast, #dk-toast, [role=status]')].map(e => e.textContent).join(' '));

async function gone(t, kind, id, sel) {
  const n = await bin(t, BIN[kind](id));
  t.has(n && n.text || '', 'already deleted on Desk', `to delete a card whose thing is gone (${kind}): it was already, on the computer, by its name`);
  t.eq(n && [n.gone, n.buttons, n.red], [true, ['OK'], false], 'one button, OK, and none that deletes');
  await t.press('[data-sync-gone] button');
  await t.move(300);
  const said = await toasts(t);
  t.has(said, /already (deleted|gone)/, 'then the shelf says so');
  t.lacks(said, /^Deleted|not found|refused|404/, 'and nothing of an error, or of a deletion this page did not do');
  await t.move(3000);
  t.eq(await t.count(sel), 0, 'and its card goes');
}

for (const [form, dark] of [['desk', false], ['mobile', true]]) page(`shelves: the Books page, ${form}${dark ? ', dark' : ''}`, {scene: 'shelves/two computers', form, dark, open: true, storage: {parseh_theme: dark ? 'dark' : 'light'}}, async t => {
  const [one, two] = t.notes.on.books, card = CARD.books;
  t.eq(t.notes.same, true, '(all of it is on both computers)');
  await t.open('/books/');
  t.eq([await t.count(card(one)), await t.count(card(two))], [1, 1], 'both books are on the shelf');
  t.eq(await t.later('deleted there: books 0'), [200, false], 'one is deleted on the other computer, and with a sync here');
  await again(t);
  t.eq([await t.count(card(one)), await t.count(card(two))], [0, 1], 'the page shown again has not its card; the other is there');
  t.eq(await t.later('deleted there: books 1'), [200, false], 'the other is deleted there too');
  await t.move(1500);
  t.eq(await t.count(card(two)), 1, 'the page that is open still has its card');
  await gone(t, 'books', two, card(two));
});

page('shelves: the box says where a book is', {scene: 'shelves/two computers', form: 'desk', open: true}, async t => {
  const [both, there] = t.notes.on.books, held = async () => { const w = await t.later('which are where'); return [w.here.includes(both), w.there.includes(both), w.here.includes(there), w.there.includes(there)]; };
  let n = await bin(t, BIN.books(both));
  t.ok(n && !n.gone && /trash here/.test(n.text) && /kept there for a day/.test(n.text), 'a book on both: to the trash here, kept there for a day', n);
  await t.key('Escape');
  await t.move(500);
  t.eq([await notice(t), await held()], [null, [true, true, true, true]], 'Escape closes it, and nothing is deleted');
  const unit = {kind: 'book', id: there};
  t.eq(((await t.post('/settings/api/devices/delete-choice', unit)).here || {}).ok, true, 'a book can be removed here only');
  await t.post('/settings/api/devices/remove-here', unit);
  t.eq(await held(), [true, true, false, true], 'and is: the other computer keeps it');
  n = await bin(t, BIN.books(there));
  t.ok(n && !n.gone && /not on this computer/.test(n.text) && n.text.includes('Desk'), 'its card, still drawn: the box says that it is on the other computer', n);
  t.ok(n && n.buttons.some(b => b.startsWith('Delete on every device')) && n.buttons.includes('Cancel') && !n.buttons.some(b => /this (computer|device) only/.test(b)), 'it can be deleted everywhere, or not; not "here only"', n);
  await t.key('Escape');
  await t.move(500);
  t.eq([await notice(t), await held()], [null, [true, true, false, true]], 'Escape: the other computer keeps it');
});

for (const kind of ['videos', 'docs', 'decks']) page(`shelves: ${kind} deleted on the other computer`, {scene: 'shelves/two computers', form: 'desk', refusals: [/api\/docs\//]}, async t => {
  const id = t.notes.on[kind][0], card = CARD[kind](id), b = await t.second(AT[kind]);
  await t.open(AT[kind]);
  await t.move(1500);
  t.eq([await t.count(card), await b.count(card)], [1, 1], 'it is on the shelf, in every tab');
  t.eq(await t.later(`deleted there: ${kind} 0`), [200, false], 'it is deleted on the other computer, and with a sync here');
  await again(b);
  t.eq(await b.count(card), 0, 'the tab shown again has not its card');
  await gone(t, kind, id, card);
});

for (const [scene, form] of [['shelves/two computers', 'desk'], ['shelves/a device and its computer', 'phone']]) page(`shelves: the documents’ list left open, ${form}`, {scene, form}, async t => {
  const card = CARD.docs, id = t.notes.on.docs[0];
  await t.open(AT.docs);
  await t.move(1500);
  const before = await t.count('a.card[data-id]');
  const made = await t.later('a document made there');
  t.eq(await t.count(card(made)), 0, 'a sync brings a document: the list that is open has not its card yet');
  await again(t);
  t.eq([await t.count(card(made)), await t.count('a.card[data-id]')], [1, before + 1], 'shown again, it has, and the others are there');
  t.eq(await t.later('deleted there: docs 0'), [200, false], 'another is deleted on the other computer, and with a sync here');
  t.eq(await t.count(card(id)), 1, 'the open list still has its card');
  await again(t);
  t.eq([await t.count(card(id)), await t.count(card(made))], [0, 1], 'shown again, it has not; the new one is there');
});

page('shelves: a set of words', {scene: 'shelves/two computers', form: 'desk', open: true}, async t => {
  const [made, still, again] = await t.later('a set of words made there, then deleted');
  t.eq([made, still], [true, false], 'made on the other computer it is here, and deleted there it is gone from here');
  t.lacks(JSON.stringify(again), /Traceback/, 'and who deletes it again here is answered');
});
