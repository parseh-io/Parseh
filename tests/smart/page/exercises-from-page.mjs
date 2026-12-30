// SPDX-License-Identifier: GPL-3.0-or-later
/* FROM A DOCUMENT INTO A DECK, AND BACK (static/app.js "+ Deck", editor.js "Load from a deck…"): the exercises of a document
   or of notes beside a book copied into a deck, with where they came from; an exercise of a deck put into a document with
   its picture and its note.  Scenes: scenes/exercises-desk.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'exercises/desk: ' + scene, open: true, ...more});
const items = async (t, path) => (await t.get('/exercises/api/decks/' + path)).items;
const toast = t => t.text('#toast');
const M = '.ex-to-deck-modal ', F = '.ex-from-deck-modal ';
const offered = (t, m) => t.see(m => [...document.querySelectorAll(m + 'select option')].map(o => o.value), m);
/* the questions the browser asks, each answered in turn */
const answers = (t, ...said) => { const asked = []; t.page.on('dialog', d => { asked.push(d.message()); return said.shift() ? d.accept() : d.dismiss(); }); return asked; };
const plus = (t, kind) => t.press(`#sheet .exercise[data-subtype="${kind}"] .ex-to-deck`);
const DRILLS = 'italian/italian-drills';

page('the exercises of a document copied into a deck', at('a document with exercises', {refusals: [/\/copy$/]}), async t => {
  const asked = answers(t, false, true);
  t.eq(await t.see(() => ['.exercise', '.ex-to-deck', '.ex-edit', '.box .exercise .ex-head .ex-to-deck'].map(s => document.querySelectorAll('#sheet ' + s).length)), [4, 4, 0, 1], '“+ Deck” stands on each exercise, the one in a box too, and no Edit');
  await plus(t, 'match-translations');
  t.eq([await offered(t, M), await t.shown(M + '[data-x="new-field"]')], [[''], true], 'with no deck in its language, a new one is offered and its name asked');
  t.has(await t.text(M + 'p'), 'your Italian decks', 'the language is named');
  await t.fill(M + '[data-x="name"]', 'Italian drills');
  await t.press(M + '[data-x="copy"]');
  t.eq([await toast(t), await t.count('.ex-to-deck-modal')], ['Copied into “Italian drills”', 0], 'made and copied into');
  t.eq((await t.get('/exercises/api/decks?lang=it')).decks.map(d => [d.name, d.lang, d.counts.total]), [['Italian drills', 'it', 1]], 'the deck is Italian, and holds it');
  t.eq(await t.count('#sheet .exercise[data-subtype="match-translations"] :is(.ex-item.picked, .ex-match-drop .ex-item)'), 0, 'the exercise itself is not answered by it');
  const boxed = async () => t.press('#sheet .box .exercise .ex-to-deck');
  await boxed();
  t.eq([await t.see(m => document.querySelector(m + 'select').value, M), await t.shown(M + '[data-x="new-field"]')], [DRILLS, false], 'the deck used last is the one offered');
  await t.press(M + '[data-x="copy"]');
  await boxed();
  await t.press(M + '[data-x="copy"]');
  t.eq([asked, await t.count('.ex-to-deck-modal'), (await items(t, DRILLS)).length], [['This exercise is already in “Italian drills” — add it again?'], 1, 2], 'one already there is asked about; no: nothing is copied, and the choice stays open');
  await t.press(M + '[data-x="copy"]');
  t.eq([asked.length, (await items(t, DRILLS)).length], [2, 3], 'yes: it is copied again');
  for (const kind of ['flashcard', 'single-choice']) { await plus(t, kind); await t.press(M + '[data-x="copy"]'); }
  const all = await items(t, DRILLS);
  t.eq(all.map(i => [i.subtype, i.origin.ordinal, i.origin.doc_id === t.notes.doc, i.origin.title, i.errors]), [['match-translations', 1], ['true-false', 3], ['true-false', 3], ['flashcard', 2], ['single-choice', 4]].map(([k, n]) => [k, n, true, 'Saluti e case', []]), 'the deck has them in the order copied, each with its document and its place in it');
  t.ok(!/^>/m.test(all[1].markdown) && all[1].markdown.startsWith(':::exercise true-false'), 'the one in a box comes without the box', all[1].markdown);
  t.eq([all[4].footnotes, all[0].footnotes], ['[^n2]: said to anyone, at any hour', ''], 'one that calls a note brings that note, and only it');
  t.has(all[0].markdown, '- [x]{tl} => the letter x', 'a pair whose word is x is copied as written');
  t.eq((await t.get('/studio/api/docs/' + t.notes.doc)).meta.updated, t.notes.updated, 'the document is not changed');
});
page('a document\'s exercises in its editor', at('a document with exercises'), async t => {
  await t.open(`/studio/doc/${t.notes.doc}/edit`);
  t.eq(await t.see(() => ['.exercise', '.ex-edit', '.ex-to-deck'].map(s => document.querySelectorAll('#sheet ' + s).length)), [4, 3, 0], 'in the editor\'s preview the exercises have Edit (the one in a box has not), and no “+ Deck”');
});
page('a document\'s way back to its top', at('a document with exercises'), async t => {
  t.eq([await t.count('#btn-top'), await t.shown('#btn-top')], [1, false], '↑ Top is not shown at the top');
  await t.see(() => { document.querySelector('#sheet').style.minHeight = '3000px'; scrollTo(0, 1500); }); await t.settle();
  t.eq(await t.shown('#btn-top'), true, 'and is once the page has been scrolled');
  await t.press('#btn-top', {scroll: false}); await t.move(1500);
  t.ok(await t.see(() => scrollY) < 5, 'a press goes back to the top');
});
page('an exercise already in the deck, and a deck made from the page', at('a document already copied', {refusals: [/\/copy$/]}), async t => {
  const asked = answers(t, true), P = t.notes.practice;
  await plus(t, 'true-false');
  const decks = await offered(t, M);
  t.ok(decks.includes(P) && !decks.some(v => v.startsWith('arabic/')), 'only the decks of the document\'s language are offered', decks);
  await t.choose(M + 'select', P);
  await t.press(M + '[data-x="copy"]');
  t.eq([asked.length, (await items(t, P)).length, (await items(t, P)).at(-1).origin.title], [1, 6, 'Greetings doc'], 'copied before, it is asked about, and copied again');
  t.eq(await t.see(() => { const e = document.querySelector('#sheet .exercise'); return [e.querySelectorAll('.ex-option.selected').length, e.classList.contains('correct')]; }), [0, false], '“+ Deck” does not answer the exercise');
  await plus(t, 'true-false');
  await t.choose(M + 'select', '');
  await t.fill(M + '[data-x="name"]', 'From the page');
  await t.press(M + '[data-x="copy"]');
  t.eq([await toast(t), asked.length], ['Copied into “From the page”', 1], 'a new deck is made with it, and nothing asked');
});

/* ---------------- notes beside a book */
page('notes beside a book, and a deck', at('notes beside a book'), async t => {
  const NOTES = '/books/arabic/grammar/notes', A = t.notes.arabic;
  t.eq(await t.see(() => [document.body.dataset.decksBase, document.body.dataset.notesSource, document.querySelectorAll('#sheet .ex-to-deck').length]), ['/exercises', NOTES, 2], 'notes have “+ Deck” on each exercise');
  await plus(t, 'single-choice');
  await t.choose(M + 'select', A);
  await t.press(M + '[data-x="copy"]');
  t.has(await toast(t), 'Copied into “Arabic basics”', 'one is copied');
  const mine = (await items(t, A)).find(i => i.subtype === 'single-choice' && i.origin);
  t.eq([mine.origin.source, mine.origin.doc_id, mine.origin.ordinal, mine.origin.title], [NOTES, t.notes.note, 2, 'Arabic grammar notes'], 'the deck knows the notes it came from');
  await t.open(`/exercises/deck/${A}/`);
  await t.press(`.dk-row[data-id="${mine.id}"] .dk-origin a`);
  t.eq([await t.see(() => location.pathname), await t.count('#sheet .exercise[data-subtype="single-choice"]')], [`${NOTES}/doc/${t.notes.note}`, 1], 'and its row opens them');
  // the other way: into the notes' own editor
  await t.open(`${NOTES}/doc/${t.notes.note}/edit`);
  await load(t, A, 'صورة');
  t.has(await toast(t), 'Exercise inserted', 'an exercise of a deck is put into the notes');
  t.has(await source(t), 'image: images/cat.png', 'with its picture');
  t.eq((await t.get(`${NOTES}/api/docs/${t.notes.note}/images`)).images.map(p => p.name), ['cat.png'], 'which is kept beside these notes');
});

/* ---------------- an exercise of a deck put into a document */
const source = t => t.see(() => document.querySelector('#src').value);
/* the caret at the end, Exercises ▾, Load from a deck…, the deck, the exercise, Insert */
async function load(t, deck, words, look = async () => {}) {
  await t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await t.press(await t.see(() => { const s = [...document.querySelectorAll('summary.btn')].find(s => s.textContent.includes('Exercises')); s.id = 'exercises-menu'; return '#exercises-menu'; }));
  await t.press('#btn-exercise-deck');
  await t.choose(F + '[data-x="deck"]', deck);
  await look();
  await t.press(await t.see(([f, w]) => { const i = [...document.querySelectorAll(f + '.dl-item')].find(i => i.textContent.includes(w)); i.id = 'the-one'; return '#the-one'; }, [F, words]));
  await t.press(F + '[data-x="insert"]');
}
page('an exercise loaded from a deck', at('a document to load into'), async t => {
  const pictures = async () => (await t.get(`/studio/api/docs/${t.notes.doc}/images`)).images.map(p => p.name).sort();
  t.eq(t.notes.copied, '[^n1]: the deck’s own note', 'the deck has the exercise with the note it calls');
  await load(t, t.notes.deck, 'Which cat', async () => {
    const o = await t.texts(F + '[data-x="deck"] option');
    t.ok(!(await offered(t, F)).includes('') && o.length > 1 && !o.some(x => /Arabic/.test(x)), 'the decks of the document\'s language are offered, and no new one', o);
    t.eq(await t.texts(F + '.dl-item'), ['Choose one answerWhich cat?'], 'then the deck\'s exercises, each with its kind');
    t.eq(await t.see(f => document.querySelector(f + '[data-x="insert"]').disabled, F), true, 'with none picked there is nothing to insert');
  });
  t.has(await toast(t), 'Exercise inserted', 'it is put in');
  t.eq(await t.count('.ex-from-deck-modal'), 0, 'and the choice closes');
  const now = await source(t);
  t.has(now, '\n:::exercise single-choice\nprompt: Which cat?\nimage: images/cat-2.png\n', 'its picture is given another name, for the document has one of that name');
  t.all(['- [x] this one[^n1-2]', '[^n1-2]: the deck’s own note', '[^n1]: the document’s own note'], x => now.includes(x), 'and so is its note, the document\'s own as it was');
  t.eq(await pictures(), ['cat-2.png', 'cat.png'], 'both pictures are the document\'s');
  await load(t, t.notes.deck, 'Which cat');
  t.eq([(await source(t)).split('image: images/cat-2.png').length - 1, await pictures()], [2, ['cat-2.png', 'cat.png']], 'put in twice, it is the same picture, kept once');
});
