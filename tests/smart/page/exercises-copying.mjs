// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAGE'S EXERCISES COPIED INTO A DECK: + Deck beside each, and + Add all exercises (static/app.js copyToDeck, addAll,
   deckPicker).  A chain made of them: page/exercises-followup.mjs.  Scenes: scenes/exercises-copying.py. */
import { page } from '../stage.mjs';
import { pressNamed, toast } from '../scenes/exercises-hands.mjs';

const at = more => ({scene: 'exercises/copying: a document and its decks', open: true, refusals: [/\/copy$/, /images\/cat\.png/], ...more});
const ONE = '.ex-to-deck-modal', ALL = '.ex-all-modal', DECK = m => m + ' [data-x="deck"]', NAME = m => m + ' [data-x="name"]';
const plus = (t, n) => t.press(`#sheet .exercise[data-exercise="${n}"] .ex-to-deck`);
const items = async (t, path) => (await t.get('/exercises/api/decks/' + path)).items.map(i => i.subtype);
const named = async t => (await t.get('/exercises/api/decks?lang=fa')).decks.map(d => d.name).sort();
const offered = (t, m) => t.see(s => [...document.querySelectorAll(s + ' option')].map(o => o.dataset.name || o.textContent), DECK(m));
const chosen = (t, m) => t.see(s => document.querySelector(s).value, DECK(m));
const VERBS = 'persian/verbs', BASICS = 'persian/persian-basics';
/* the document changed by another tab, or another device */
const changed = async t => { const d = '/studio/api/docs/' + t.notes.doc, was = await t.get(d); t.eq((await t.see(([d, markdown]) => fetch(d, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({markdown})}).then(r => r.status), [d, was.markdown + '\nOne line more.\n'])), 200, '(the document changed elsewhere)'); };
const answers = (t, words) => { const said = []; t.page.on('dialog', d => { said.push(d.message()); if (words) d.accept(); else d.dismiss(); }); return said; };

page('an exercise copied into a deck', at(), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet .exercise')].map(e => [e.querySelectorAll('.ex-to-deck').length, e.querySelectorAll('.ex-edit').length].join())), ['1,0', '1,0', '1,0', '1,0', '1,0', '1,0', '0,0'], 'every exercise has + Deck, but the one with something wrong in it, and nothing to edit here');
  await plus(t, 6);
  t.eq(await t.count('#sheet .ex-flashcard.flipped'), 0, '+ Deck on a card does not turn it');
  t.eq([(await offered(t, ONE)).sort(), await t.shown(ONE + ' [data-x="new-field"]')], [['+ New deck…', 'Persian basics', 'Verbs'], false], 'it offers the decks of the page\'s language, and a new one, whose name is asked only for a new one');
  await t.choose(DECK(ONE), VERBS);
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([await t.count(ONE), await toast(t)], [0, 'Copied into “Verbs” — images/cat.png is missing from the document; the path was kept'], 'copied, it says where, and what is missing from it');
  t.eq(await items(t, VERBS), ['single-choice', 'flashcard'], 'and it is in that deck');
  const said = answers(t, true);
  await plus(t, 2);
  t.eq([await chosen(t, ONE), await t.count('#sheet .ex-option.selected')], [VERBS, 0], 'the next time the deck used last is chosen, and + Deck answers nothing');
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([said, await items(t, VERBS)], [['This exercise is already in “Verbs” — add it again?'], ['single-choice', 'flashcard', 'single-choice']], 'one that is there already is added again only when that is wanted');
});
page('an exercise already in the deck, and left at that', at(), async t => {
  const said = answers(t, false);
  await plus(t, 2);
  await t.choose(DECK(ONE), VERBS);
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([said.length, await items(t, VERBS), await t.count(ONE)], [1, ['single-choice'], 1], 'not added again, and the choice of deck is still open');
});
page('an exercise copied into a new deck', at(), async t => {
  await plus(t, 1);
  await t.choose(DECK(ONE), '');
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([await toast(t), await named(t)], ['Give the new deck a name', ['Persian basics', 'Verbs']], 'a new deck needs a name');
  await t.fill(NAME(ONE), 'New one');
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([await toast(t), await items(t, 'persian/new-one')], ['Copied into “New one”', ['fill-blanks']], 'named, it is made, with the exercise in it');
});
page('the exercises of a note beside a book', at({scene: 'exercises/copying: a note beside a book'}), async t => {
  await plus(t, 2);
  await t.press(ONE + ' [data-x="copy"]');
  await t.press('#btn-add-all');
  await add(t);
  t.eq((await t.get('/exercises/api/decks/' + BASICS)).items.map(i => [i.subtype, i.origin.source, i.origin.doc_id]).sort(), [['fill-blanks', t.notes.shelf, t.notes.doc], ['single-choice', t.notes.shelf, t.notes.doc]], 'copied one alone or all at once, each knows the book whose note it came from');
});
page('a copy the deck refuses', at(), async t => {
  await plus(t, 4);
  await t.choose(DECK(ONE), '');
  await t.fill(NAME(ONE), 'Refused');
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([await toast(t), await t.count(ONE)], ['the exercise is larger than 64 KB', 1], 'the reason is said, and the choice of deck stays open');
  t.eq([await named(t), (await offered(t, ONE)).includes('Refused'), await chosen(t, ONE), await t.shown(ONE + ' [data-x="new-field"]')], [['Persian basics', 'Verbs'], false, '', true], 'the deck made for it is gone again, and a new one can be named');
});
page('a copy lost on its way, and a deck that could not be taken back', at(), async t => {
  await plus(t, 1);
  await t.choose(DECK(ONE), '');
  await t.fill(NAME(ONE), 'Kept');
  const copy = t.holdAnswer(/POST .*\/copy$/, {lose: 'before'}), gone = t.holdAnswer(/DELETE .*\/kept$/, {lose: 'before'});
  await t.press(ONE + ' [data-x="copy"]');
  t.eq(copy.seen, 1, '(the copy was on its way)');
  await copy.go();
  await gone.go();
  t.eq([await chosen(t, ONE), await items(t, 'persian/kept')], ['persian/kept', []], 'the deck that is there now stays chosen');
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([await named(t), await items(t, 'persian/kept')], [['Kept', 'Persian basics', 'Verbs'], ['fill-blanks']], 'and copying again puts the exercise into it: no second deck is made');
});
page('a copy from a page out of date', at(), async t => {
  await changed(t);
  await plus(t, 2);
  await t.choose(DECK(ONE), '');
  await t.fill(NAME(ONE), 'Stale');
  await t.press(ONE + ' [data-x="copy"]');
  t.eq([await toast(t), await t.count(ONE), await named(t)], ['This page is out of date — reload it, then copy', 0, ['Persian basics', 'Verbs']], 'it is said to be out of date, nothing is copied, and the deck made for it is gone again');
});

/* ---------------- + Add all exercises */
const rows = t => t.see(() => [...document.querySelectorAll('.ex-all-item')].filter(r => r.getClientRects().length).map(r => [r.querySelector('input').checked, r.querySelector('.ex-all-num').textContent, r.querySelector('.ex-all-kind').textContent, r.querySelector('.ex-all-text').textContent]));
const tick = (t, n) => t.press(`.ex-all-item:nth-of-type(${n}) input`);
const add = t => t.press(ALL + ' [data-x="add"]'), says = t => t.see(() => ['count', 'add'].map(x => document.querySelector(`.ex-all-modal [data-x=${x}]`).textContent));
page('all the exercises of a page into a deck', at(), async t => {
  await t.press('#btn-add-all');
  const all = await rows(t);
  t.eq(all.map(r => r.slice(0, 3)), await t.see(() => [...document.querySelectorAll('#sheet .exercise')].slice(0, 6).map((e, i) => [true, String(i + 1), e.querySelector('.ex-kicker').textContent])), 'they are listed in the page\'s order, each by its kind, all ticked');
  t.eq([all[1][3], all[3][3].length <= 90 && all[3][3].endsWith('…'), all[5][3].includes('گربه')], ['Pick one.', true, true], 'and by its first words, or by what its card shows first');
  t.has(await t.text(ALL + ' p'), '1 exercise that needs attention is not offered', 'the one with something wrong in it is not offered, and that is said');
  t.eq(await says(t), ['6 of 6 selected', 'Add 6 exercises'], 'it says how many');
  await pressNamed(t, ALL + ' button', 'Select none');
  t.eq([await says(t), await t.see(() => document.querySelector('.ex-all-modal [data-x=add]').disabled)], [['0 of 6 selected', 'Add 0 exercises'], true], 'with none ticked there is nothing to add');
  await pressNamed(t, ALL + ' button', 'Select all');
  await tick(t, 3);
  await t.choose(DECK(ALL), VERBS);
  await add(t);
  t.eq(await items(t, VERBS), ['single-choice', 'fill-blanks', 'construct-sentence', 'flashcard'], 'those ticked go in, but the one that was there already');
  t.eq(await toast(t), 'Added 3 exercises to “Verbs” — 1 already there, left out · 1 refused (4: the exercise is larger than 64 KB) — images/cat.png is missing from the document; the path was kept', 'and it says all of it: how many, which were left out and why, and what is missing');
  t.eq(await t.count(ALL), 0, 'the list is closed');
});
page('exercises a deck has already', at(), async t => {
  await t.press('#btn-add-all');
  await pressNamed(t, ALL + ' button', 'Select none');
  await tick(t, 2);
  await t.choose(DECK(ALL), VERBS);
  await add(t);
  t.eq([await toast(t), await t.count(ALL), await items(t, VERBS)], ['That exercise is already in “Verbs” — tick “Add again” to add them anyway', 1, ['single-choice']], 'nothing is added, what to do is said, and the list stays');
  await t.press(ALL + ' [data-x="again"]');
  await add(t);
  t.eq([await toast(t), await items(t, VERBS)], ['Added 1 exercise to “Verbs”', ['single-choice', 'single-choice']], 'with Add again ticked it goes in once more');
  await t.press('#btn-add-all');
  t.eq(await chosen(t, ALL), VERBS, 'and that deck is chosen the next time');
  await t.press(ALL + ' [data-x="cancel"]');
  t.eq(await t.count(ALL), 0, 'Cancel closes the list');
});
page('all the exercises of a page out of date', at(), async t => {
  await changed(t);
  await t.press('#btn-add-all');
  await t.choose(DECK(ALL), '');
  await t.fill(NAME(ALL), 'Bulk new');
  await add(t);
  t.eq([await toast(t), await t.count(ALL), await named(t)], ['this page is out of date — reload it, then add', 0, ['Persian basics', 'Verbs']], 'the run stops, says so, and the deck made for it is gone again');
  t.eq(t.wrote(/\/copy$/).length, 1, 'after the first exercise: every one after it could be the wrong one');
});
page('the glossed words of a page into a deck', at(), async t => {
  await t.press('#btn-add-all');
  await pressNamed(t, ALL + ' button', 'Show gloss flashcards (1)');
  t.eq((await rows(t)).slice(6), [[true, 'G1', 'Gloss flashcard', 'کتاب — book']], 'the words glossed on the page can be shown in the list too, a card each');
  await pressNamed(t, ALL + ' button', 'Select none');
  await tick(t, 7);
  await t.choose(DECK(ALL), BASICS);
  await add(t);
  t.has((await t.get('/exercises/api/decks/' + BASICS)).items.map(i => i.markdown).join(), /target: کتاب\n[^]*meaning: book/, 'and one goes into a deck as a card of the word and its meaning');
});
