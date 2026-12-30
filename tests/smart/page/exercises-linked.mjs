// SPDX-License-Identifier: GPL-3.0-or-later
/* A CARD THAT ASKS BOTH SIDES IS TWO CARDS, LINKED (decks.py, static/decks.js): made from a document or in the form, told
   apart in the deck, asked about when one is edited or deleted, and never both studied on one day.
   Scenes: scenes/exercises-desk.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'exercises/desk: ' + scene, open: true, ...more});
const api = t => '/exercises/api/decks/' + t.notes.deck;
const items = async t => (await t.get(api(t))).items;
const toast = t => t.text('#toast');
const badges = t => t.texts('.dk-row .dk-linked');
const asked = t => t.see(() => { const a = document.querySelector('.dk-ask'); return a && {head: a.querySelector('h3').textContent, says: a.querySelector('p').textContent, others: [...a.querySelectorAll('li')].map(l => l.textContent), buttons: [...a.querySelectorAll('.row .btn')].map(b => b.textContent)}; });
const press = async (t, words, scope = '.dk-ask') => t.press(await t.see(([s, w]) => { const b = [...document.querySelectorAll(s + ' button')].find(b => b.textContent.startsWith(w)); b.id = 'said-' + w.replace(/\W/g, ''); return '#' + b.id; }, [scope, words]));
const field = (t, label, sel = 'textarea') => t.see(([label, sel]) => { const f = [...document.querySelectorAll('.ex-form-modal .ex-author-field')].find(l => (l.querySelector(':scope > span') || {}).textContent === label).querySelector(sel); f.id = 'the-' + label.replace(/\W/g, ''); return '#' + f.id; }, [label, sel]);
const act = (t, id, what) => t.press(`.dk-row[data-id="${id}"] [data-x="${what}"]`);
const save = t => t.press('.ex-form-modal [data-x="save"]');
const meaning = async (t, words) => t.fill(await field(t, 'Meaning'), words);
/* the choice of which side comes first, as the form shows it */
const side = t => t.see(() => [...document.querySelectorAll('.ex-form-modal select')].filter(s => [...s.options].every(o => /^(forward|reverse|both-random|both-repeat)$/.test(o.value)))
  .map(s => ({offers: [...s.options].map(o => o.value), disabled: s.disabled, note: (s.closest('label').querySelector('.dk-fixed-side') || {textContent: ''}).textContent})));

page('a card that asks both sides, taken from a document', at('a document with a pair', {refusals: [/\/copy$/]}), async t => {
  await t.press('#sheet .exercise[data-subtype="flashcard"] .ex-to-deck');
  await t.choose('.ex-to-deck-modal select', t.notes.deck);
  await t.press('.ex-to-deck-modal [data-x="copy"]');
  t.has(await toast(t), 'Copied into “Linked pairs” as two linked cards', 'it is said to have made two');
  const [a, b, ...more] = await items(t);
  t.eq([more.length, a.link === b.link && !!a.link, [a.direction, b.direction], [a.mates, b.mates], a.created < b.created], [0, true, ['forward', 'reverse'], [[b.id], [a.id]], true], 'the deck has two, front first and then back first, each knowing the other');
  t.eq([[a, b].map(i => /\ndirection: (\w+)\n/.exec(i.markdown)[1]), /both-repeat/.test(a.markdown + b.markdown)], [['forward', 'reverse'], false], 'each says which side it shows');
  t.eq([a, b].map(i => [i.origin.doc_id, i.origin.ordinal]), [[t.notes.doc, 1], [t.notes.doc, 1]], 'and the document it came from');
  const again = await t.post(api(t) + '/copy', {doc_id: t.notes.doc, ordinal: 1, subtype: 'flashcard'});
  t.eq([again.conflict, (await items(t)).length], ['duplicate', 2], 'the same card again is a duplicate: it is asked about');
});
page('two linked cards in the deck, edited', at('a pair', {refusals: [/\/items\//]}), async t => {
  const [front, back] = t.notes.pairs[0];
  t.eq([await t.count('.dk-row'), await badges(t)], [2, ['↔ linked · front first', '↔ linked · back first']], 'each row says it is linked, and which side it shows');
  await act(t, front, 'edit');
  t.eq(await side(t), [{offers: ['forward'], disabled: true, note: 'This card is one side of a pair: its side is fixed.'}], 'the side of a linked card is fixed, and the form says why');
  await meaning(t, 'the kitten');
  await save(t);
  const q = await asked(t);
  t.eq([q.head, q.buttons], ['This card has another side', ['Cancel', 'Change only this one (unlink them)', 'Change both cards']], 'saved, it is asked what becomes of the other');
  t.ok(q.says.includes('Is this change for both cards?') && q.others.length === 1 && q.others[0].includes('گربه') && q.others[0].includes('shows the back first'), 'and the other side is named', q);
  t.eq(await t.count('.ex-form-modal'), 1, 'the form stays under the question');
  await press(t, 'Cancel');
  t.eq([await toast(t), await t.count('.ex-form-modal'), (await items(t)).map(i => i.markdown.includes('meaning: the گربه'))], ['Not saved: the card is left as it was', 1, [true, true]], 'Cancel: neither card is changed, it says so, and the form stays');
  await save(t); await press(t, 'Change both cards');
  t.eq([await toast(t), await t.count('.ex-form-modal')], ['Exercise saved', 0], 'Change both cards saves');
  let now = await items(t);
  t.eq(now.map(i => [i.markdown.includes('meaning: the kitten'), i.direction, i.mates.length, i.schedule.state, i.reps]), [[true, 'forward', 1, 'new', 0], [true, 'reverse', 1, 'new', 0]], 'both are changed, each keeps its side and its schedule, and they are linked still');
  await act(t, front, 'edit'); await save(t);
  t.eq([await toast(t), await asked(t), await t.count('.ex-form-modal')], ['Exercise saved', null, 0], 'saved with nothing changed, nothing is asked');
  await act(t, back, 'edit');
  t.eq((await side(t))[0].offers, ['reverse'], 'the one that shows the back can show the back only');
  await meaning(t, 'the lion');
  await save(t); await press(t, 'Change only this one');
  now = await items(t);
  t.eq(now.map(i => [/meaning: (.*)/.exec(i.markdown)[1], i.link || null, i.mates]), [['the kitten', null, []], ['the lion', null, []]], 'Change only this one changes one, and they are linked no more');
  await t.reload();
  t.eq(await badges(t), [], 'their rows say nothing of a link');
  await act(t, front, 'edit');
  t.eq(await side(t), [{offers: ['forward', 'reverse', 'both-random'], disabled: false, note: ''}], 'a card alone may show either side, or one at random');
});
page('linked cards deleted', at('many pairs', {refusals: [/\/items/, /delete/]}), async t => {
  const [a, b, c, d, e] = t.notes.pairs, there = async () => (await items(t)).map(i => i.id), row = id => `.dk-row[data-id="${id}"]`;
  await act(t, a[0], 'delete');
  const q = await asked(t);
  t.eq(q.buttons, ['Cancel', 'Delete only this (the other stays, unlinked)', 'Delete both'], 'to delete one, it is asked what becomes of the other');
  t.has(q.says, 'Delete the other side too?', 'in plain words');
  await press(t, 'Cancel');
  t.eq([await t.count('#modal-root > .modal-overlay'), (await there()).length], [0, 10], 'Cancel deletes nothing');
  await act(t, a[0], 'delete'); await press(t, 'Delete only this');
  t.eq(await toast(t), 'Exercise deleted', 'Delete only this');
  const left = (await items(t)).find(i => i.id === a[1]);
  t.eq([await t.count(row(a[0])), left.link || null, left.mates, await t.count(row(a[1]) + ' .dk-linked')], [0, null, [], 0], 'the other stays, linked with nothing, and its row says so');
  await act(t, b[1], 'delete'); await press(t, 'Delete both');
  t.eq([await toast(t), (await there()).some(i => b.includes(i)), await t.count('.dk-row')], ['Both cards deleted', false, 7], 'Delete both takes the two');
  const refused = await t.see(async u => { const r = await fetch(u, {method: 'DELETE'}); return [r.status, await r.json()]; }, api(t) + '/items/' + c[0]);
  t.eq([refused[0], refused[1].conflict, refused[1].detail.mates.map(m => m.side), (await there()).length], [409, 'linked', ['back'], 7], 'Parseh deletes none that does not say what becomes of the other, and names it');
  const alone = await t.see(async u => (await fetch(u, {method: 'DELETE'})).status, api(t) + '/items/' + a[1]);
  t.eq(alone, 200, 'one that is linked with nothing is deleted as ever');
  await t.reload();
  // many at once: one side of each of two pairs
  await t.press(row(c[0]) + ' .dk-select'); await t.press(row(d[0]) + ' .dk-select');
  await t.press('#btn-bulk-delete');
  const many = await asked(t);
  t.eq([many.buttons, many.others.length], [['Cancel', 'Delete only the selected', 'Delete their other sides too'], 2], 'picked together, there is one question for all, and the other sides are listed');
  t.has(many.says, /^2 picked exercises are one side of a pair/, 'and counted');
  await press(t, 'Delete only the selected');
  t.eq([await toast(t), (await items(t)).filter(i => [c[1], d[1]].includes(i.id)).map(i => i.mates)], ['2 exercises deleted', [[], []]], 'Delete only the selected leaves the other sides, linked with nothing');
  await t.press(row(e[0]) + ' .dk-select'); await t.press('#btn-bulk-delete'); await press(t, 'Delete their other sides too');
  t.eq([await toast(t), (await there()).some(i => e.includes(i))], ['2 exercises deleted', false], 'Delete their other sides too takes both, and counts both');
});
page('both sides of a pair picked and deleted', at('a pair'), async t => {
  await t.press('#btn-select-all');
  await t.press('#btn-bulk-delete');
  t.eq([await asked(t), await t.text('.dk-modal h3')], [null, 'Delete 2 exercises?'], 'with both sides picked there is nothing to ask about the other');
  await press(t, 'Delete selected', '.dk-modal');
  t.eq([await toast(t), (await items(t)).length], ['2 exercises deleted', 0], 'and both are deleted');
});
page('a pair studied', at('a pair, studying', {refusals: [/\/items\//]}), async t => {
  const [front, back] = t.notes.pairs[0];
  await t.press('#btn-edit-card'); await meaning(t, 'the fish'); await save(t);
  t.eq((await asked(t)).head, 'This card has another side', 'edited where it is studied, the same is asked');
  await press(t, 'Change both cards');
  t.eq(await toast(t), 'Exercise saved: its scheduling is unchanged', 'and saved');
  t.has(await t.text('#study-stage'), 'fish', 'and shown');
  t.all(await items(t), i => i.markdown.includes('meaning: the fish'), 'both sides are changed');
  await t.press('#btn-show'); await t.press('[data-rating="easy"]');
  t.eq(await t.text('#study-done .dk-held'), '1 card held back until tomorrow: the other side of a card answered today.', 'one side answered, the other is not asked the same day, and the page says so');
  const next = await t.get(api(t) + '/next'), one = (await t.get('/exercises/api/decks?lang=fa')).decks[0];
  t.eq([next.done, next.item, next.buried], [true, null, 1], 'the deck has nothing more for today');
  t.eq([one.study.new, one.counts.new], [0, 1], 'it counts it as new, and as nothing to study today');
  t.eq((await t.post(api(t) + '/cram', {ids: [front, back]})).cards.length, 2, 'crammed, both sides are asked');
});
page('the other side, the next day', at('a pair, its front answered yesterday'), async t => {
  const next = await t.get(api(t) + '/next');
  t.eq([next.done, next.item.id, next.buried], [false, t.notes.pairs[0][1], 0], 'the day after, the other side is asked');
  t.has(await t.text('#study-stage .ex-card-front'), 'the ماهی', 'its back first');
  await t.press('#btn-show'); await t.press('[data-rating="easy"]');
  t.eq([await t.shown('#study-done'), await t.shown('#study-done .dk-held')], [true, false], 'answered, nothing is held back: the front is not due for days');
});
page('a card that asks both sides, made in the form', at('a deck of one card'), async t => {
  await t.press('#btn-add-exercise');
  await t.press(await t.see(() => { const b = [...document.querySelectorAll('.ex-type')].find(b => b.textContent.includes('Embedded vocabulary flashcard')); b.id = 'a-card'; return '#a-card'; }));
  await t.fill(await field(t, 'Word or expression'), '[کتاب]{tl}'); await meaning(t, 'book');
  await t.choose(await field(t, 'Which side appears first', 'select'), 'both-repeat');
  await save(t);
  t.eq(await toast(t), 'Added two linked cards to “A deck of one card”', 'it is said to have added two');
  const now = (await items(t)).slice(1);
  t.eq(now.map(i => [i.direction, i.link === now[0].link && !!i.link, i.markdown.includes('meaning: book')]), [['forward', true, true], ['reverse', true, true]], 'the deck has the two, linked, as written in the form');
  t.eq(await badges(t), ['↔ linked · front first', '↔ linked · back first'], 'and their rows say so');
});
