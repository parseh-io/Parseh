// SPDX-License-Identifier: GPL-3.0-or-later
/* FOLLOW-UP QUESTIONS, exercises answered one after the other (static/app.js bindChain; static/decks.js; static/exform.js):
   on a page, in the editor's preview, studied and crammed in a deck, and made.  In the app: page/exercises-app-deck.mjs;
   on paper: the print tests.  Scenes: scenes/exercises-followup.py. */
import { page } from '../stage.mjs';
import { pressNamed, toast } from '../scenes/exercises-hands.mjs';

const at = (scene, more) => ({scene: 'exercises/followup: ' + scene, open: true, ...more});
const STEP = n => `.ex-step[data-step="${n}"]`;
/* what is seen of the chain: what it says, which steps, its dots, how many are folded away, its result, where the focus is */
const look = t => t.see(() => { const c = document.querySelector('.ex-chain'), vis = e => !!e && e.getClientRects().length > 0 && (e.matches('details') || !e.closest('details:not([open])')); if (!vis(c)) return null;
  const e = c.querySelector('.ex-earlier'), r = c.querySelector('.ex-chain-result'), f = document.activeElement.closest('.ex-step');
  return {says: c.querySelector('.ex-strip-say').textContent, steps: [...c.querySelectorAll('.ex-step')].filter(vis).map(s => s.dataset.step).join(), dots: [...c.querySelectorAll('.ex-dot')].map(d => d.textContent + (d.classList.contains('on') ? '*' : '')).join(' '),
    earlier: vis(e) ? e.querySelector('summary').textContent.replace(/\s+/g, ' ').trim() : '', result: vis(r) ? r.textContent : '', focus: f ? f.dataset.step : ''}; });
const step = (t, n) => t.see(s => { const e = document.querySelector(s), vis = x => !!x && x.getClientRects().length > 0, x = e.querySelector(':scope > .exercise').classList;
  return {offers: [...e.querySelectorAll('.ex-step-bar button')].filter(vis).map(b => b.textContent).join(), says: e.querySelector('.ex-step-result').textContent, marked: x.contains('correct') ? 'right' : x.contains('incorrect') ? 'wrong' : '', why: [...e.querySelectorAll('.ex-explanation')].filter(vis).map(b => b.textContent).join(), locked: e.querySelector('.ex-body').inert}; }, STEP(n));
/* what the chain itself explains at its end */
const own = t => t.see(() => [...document.querySelectorAll('.ex-chain > .ex-explanation')].filter(e => e.getClientRects().length).map(e => e.textContent));
/* every question of a step answered: right, or the first of them wrong */
const answer = async (t, n, right = true) => {
  const ids = await t.see(([s, want]) => [...document.querySelectorAll(s + ' .ex-choice-group')].map((g, i) => { const o = g.querySelector(`[data-correct="${want}"]`); o.id = `a-${s.replace(/\D/g, '')}-${i}`; return '#' + o.id; }), [STEP(n), right ? 1 : 0]);
  for (const id of ids) await t.press(id);
};
const go = (t, n, what) => t.press(`${STEP(n)} .ex-step-${what}`);

/* ---------------- on a page */
page('a chain answered, step by step', at('a chain of four'), async t => {
  t.eq([await look(t), await t.text('.ex-chain .ex-kicker'), await t.attr('.ex-strip-say', 'role')], [{says: 'Step 1 of 4', steps: '1', dots: '1* 2 3 4', earlier: '', result: '', focus: ''}, 'Follow-up questions', 'status'], 'it opens on its first step alone, with a dot for each, and a new step is said to a screen reader');
  t.eq((await step(t, 1)).offers, 'Check step', 'which can be checked, and not passed over');
  await answer(t, 1, false);
  await go(t, 1, 'check');
  t.eq(await step(t, 1), {offers: 'Next step', says: 'Not quite', marked: 'wrong', why: 'Look at the sign again.', locked: true}, 'checked, a wrong step says so and why, takes no other answer, and offers the next');
  t.eq([(await look(t)).steps, (await look(t)).dots, await t.see(() => document.activeElement.textContent)], ['1', '✓* 2 3 4', 'Next step'], 'the next one is not shown yet: its button has the focus');
  await go(t, 1, 'next');
  t.eq(await look(t), {says: 'Step 2 of 4', steps: '1,2', dots: '✓ 2* 3 4', earlier: '', result: '', focus: '2'}, 'it comes under the first, with the focus');
  t.ok(await t.see(s => { const r = document.querySelector(s).getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }, STEP(2)), 'and in sight');
  await answer(t, 2);
  await t.see(s => document.querySelector(s).focus(), STEP(2));
  await t.key('Enter');
  t.eq(await step(t, 2), {offers: 'Next step', says: 'Correct', marked: 'right', why: 'The announcement said eight.', locked: true}, 'Enter checks a step; a right one says so, and why');
  await t.key('Enter');
  t.eq(await look(t), {says: 'Step 3 of 4', steps: '2,3', dots: '✓ ✓ 3* 4', earlier: 'Earlier steps (1)', result: '', focus: '3'}, 'Enter again goes on, and only the step before stays unfolded');
  await t.press('.ex-earlier > summary');
  t.eq([(await look(t)).steps, (await step(t, 1)).why], ['1,2,3', 'Look at the sign again.'], 'the earlier ones open at a press, as they were left');
  await t.press('.ex-earlier > summary');
  await answer(t, 3);
  await go(t, 3, 'check');
  await go(t, 3, 'next');
  t.eq([(await look(t)).earlier, (await step(t, 4)).offers, await t.count(STEP(4) + ' .flipped')], ['Earlier steps (2)', 'Show answer', 0], 'a step that is a card has Show answer');
  await go(t, 4, 'show');
  t.eq([await t.count(STEP(4) + ' .ex-flashcard.flipped'), (await step(t, 4)).offers, await look(t)], [1, '', {says: 'All 4 steps', steps: '3,4', dots: '✓ ✓ ✓ ✓', earlier: 'Earlier steps (2)', result: '2 of 3 steps right', focus: (await look(t)).focus}], 'which turns it; after the last step the chain says how many were right, the card not counted');
  t.eq(await own(t), ['Read the dialogue once more, slowly.'], 'and its own explanation, that of a wrong answer');
});
page('Check exercises, a chain half-way', at('a chain of four'), async t => {
  await answer(t, 1);
  await go(t, 1, 'check');
  await t.press('.ex-correct-all');
  t.eq([await t.text('.ex-score'), (await look(t)).result, (await look(t)).steps], ['1 / 4 correct', '1 of 4 steps answered', '1'], 'every step that is scored counts as an exercise, and the chain says how far it got');
  t.eq(await t.see(() => ['.correct', '.incorrect'].map(c => document.querySelectorAll(`.ex-step:not([data-step="1"]) .exercise${c}`).length)), [0, 0], 'a step not come to is not marked: that would tell its answer');
  await go(t, 1, 'next');
  t.eq((await look(t)).says, 'Step 2 of 4', 'and the chain goes on');
});
page('a chain in the editor\'s preview', at('a chain of four, in the editor'), async t => {
  t.eq([(await look(t)).steps, await t.count(STEP(1) + ' .answer-correct'), (await step(t, 1)).offers], ['1', 1, 'Next step'], 'it shows its first step with the answer in it, and nothing to check');
  await go(t, 1, 'next');
  t.eq((await look(t)).says, 'Step 2 of 4', 'Next step goes on');
  await pressNamed(t, '.ex-showall', 'Show every step');
  t.eq([(await look(t)).steps, (await look(t)).earlier, await t.attr('.ex-showall', 'aria-pressed')], ['1,2,3,4', '', 'true'], 'Show every step shows them all, none folded, and says it is on');
  await t.press('.ex-showall');
  t.eq((await look(t)).steps, '1,2', 'pressed again, the chain is where it was');
});
for (const [where, scene] of [['on its page', 'a chain of one'], ['in the editor\'s preview', 'a chain of one, in the editor']]) page('a chain of one step, ' + where, at(scene), async t => {
  t.eq([await t.count('.ex-chain'), await t.count('#sheet .ex-invalid')], [0, 1], `${where}: it is drawn as an exercise that needs attention`);
  t.has(await t.text('#sheet .ex-invalid'), 'follow-up needs at least two steps', `${where}: with what is wrong`);
  if (scene === 'a chain of one') { await t.press('#sheet .exercise[data-scored="1"] .ex-option[data-correct="1"]'); await t.press('.ex-correct-all'); t.eq(await t.text('.ex-score'), '1 / 1 correct', 'the exercise after it is answered as any'); }
});

/* ---------------- in a deck */
const deck = async t => (await t.get('/exercises/api/decks/' + t.notes.deck)).items;
page('a chain in the list of a deck', at('a deck with a chain'), async t => {
  t.eq([await t.count('.dk-row'), await t.texts('.dk-row .ex-kicker')], [2, ['Follow-up questions · 3 steps', 'Choose one answer']], 'a chain is one exercise of the deck, and its row says how many steps it has');
  t.has(await t.attr('.dk-row .dk-select', 'aria-label'), 'Follow-up questions, 3 steps', 'so does its tick to a screen reader');
  await t.press('.dk-row .dk-excerpt');
  t.eq(await t.see(() => { const vis = e => e.getClientRects().length > 0, n = s => [...document.querySelectorAll('.dk-row-preview ' + s)].filter(vis).length; return [document.querySelectorAll('.dk-row-preview .ex-step').length, n('.ex-step-check, .ex-step-show'), n('.ex-showall')]; }), [3, 0, 1], 'the row opened shows it, with nothing to check and every step a press away');
});
/* the one place of the buttons under an exercise studied (#btn-…) or crammed (#cram-…) */
const under = (t, all) => t.see(all => { const vis = e => !!e && e.getClientRects().length > 0; return {offers: all.filter(s => vis(document.querySelector(s))).map(s => s === '#rating-bar' ? 'ratings' : document.querySelector(s).textContent).join(), own: [...document.querySelectorAll('.ex-chain .ex-step-bar')].some(vis)}; }, all);
const STUDY = ['#btn-check', '#btn-show', '#btn-step', '#rating-bar'], CRAM = ['#cram-check', '#cram-show', '#cram-step', '#cram-next'];
const focus = t => t.see(() => document.activeElement.dataset.rating || document.activeElement.id);
const kept = async t => t.wrote(/\/review$/).map(w => [w.body.item, w.body.rating, w.body.result, w.body.steps]);
page('a chain studied', at('a deck with a chain, studied'), async t => {
  t.eq([await t.text('#study-counts .dk-new'), (await look(t)).says, await under(t, STUDY)], ['2', 'Step 1 of 3', {offers: 'Check step', own: false}], 'two are new: the chain counts once; it opens on its first step, with one button to check it and no rating');
  t.has(await t.text('.dk-keys'), /^Enter checks a step/, 'the line of the keys says what Enter does');
  await answer(t, 1, false);
  await t.press('#btn-check');
  t.eq([await t.text('#study-result'), await under(t, STUDY), await focus(t), (await step(t, 1)).why, await t.shown('#study-solution')], ['Not quite', {offers: 'Next step', own: false}, 'btn-step', 'Look at the sign again.', false], 'checked, it says so and why between the steps, and the same place offers the next');
  await t.press('#btn-step');
  t.eq([(await look(t)).says, (await under(t, STUDY)).offers, await t.shown('#study-result')], ['Step 2 of 3', 'Check step', false], 'the second step comes, to be checked');
  await answer(t, 2);
  await t.key('Enter');
  t.eq([await t.text('#study-result'), (await under(t, STUDY)).offers], ['Correct', 'Next step'], 'Enter checks it');
  await t.key('Enter');
  t.eq([(await look(t)).says, (await under(t, STUDY)).offers], ['Step 3 of 3', 'Show answer'], 'and goes on, to a card');
  await t.press('#btn-show');
  t.eq([await t.text('#study-result'), (await under(t, STUDY)).offers, await focus(t), await t.count('#rating-bar .dk-ivl')], ['1 of 2 steps right', 'ratings', 'again', 4], 'after the last step comes the rating, with how many were right, and Again has the focus');
  t.eq(await own(t), ['Read the dialogue once more, slowly.'], 'and the chain\'s own explanation');
  await t.key('1');
  t.eq(await kept(t), [[t.notes['deck-ids'][0], 'again', false, {right: 1, of: 2}]], 'the rating is sent with the steps that were right');
  t.eq([await look(t), await t.attr('#study-stage .exercise', 'data-subtype')], [null, 'single-choice'], 'and the next exercise comes');
});
page('a chain studied, every step right', at('a chain of two, studied'), async t => {
  await answer(t, 1);
  await t.press('#btn-check');
  await t.press('#btn-step');
  await answer(t, 2);
  await t.press('#btn-check');
  t.eq([await t.text('#study-result'), (await under(t, STUDY)).offers, await focus(t)], ['2 of 2 steps right', 'ratings', 'good'], 'Good has the focus');
  await t.key('Enter');
  t.eq(await kept(t), [[t.notes['deck-ids'][0], 'good', true, {right: 2, of: 2}]], 'and is what Enter rates it');
  t.eq([(await look(t)).says, (await under(t, STUDY)).offers], ['Step 1 of 2', 'Check step'], 'still being learnt, it comes round again from its first step');
});
page('a chain half-way: edited, skipped', at('a deck with a chain, studied'), async t => {
  await answer(t, 1);
  await t.press('#btn-check');
  await t.press('#btn-edit-card');
  t.eq([await t.count('.ex-form-modal .ex-step-row'), await t.see(() => [...document.querySelectorAll('.ex-form-modal textarea')].some(x => x.value.includes('::::exercise')))], [3, false], 'Edit opens its form, its steps in a list');
  await t.key('Escape');
  t.eq([await t.count('.ex-form-modal'), (await look(t)).says], [0, 'Step 1 of 3'], 'which Escape closes');
  await t.press('#btn-skip');
  t.eq([await look(t), await t.attr('#study-stage .exercise', 'data-subtype'), (await under(t, STUDY)).offers, await kept(t)], [null, 'single-choice', 'Check', []], 'Skip leaves it, rated nothing, for the next exercise');
});
page('a chain studied in the mobile layout', at('a deck with a chain, studied', {form: 'mobile'}), async t => {
  const spot = async s => { const b = await t.box(s); return [b.left, b.top, b.w, b.h].map(Math.round); }, first = await spot('#btn-check'), H = (await t.box('#btn-check')).H;
  t.ok(first[1] > H / 2 && first[2] > 100, 'Check step is at the foot of the screen', first);
  await answer(t, 1);
  await t.press('#btn-check');
  t.eq(await spot('#btn-step'), first, 'Next step comes where it was');
  await t.press('#btn-step');
  await answer(t, 2);
  await t.press('#btn-check');
  await t.press('#btn-step');
  t.eq(await spot('#btn-show'), first, 'and so does Show answer');
  await t.press('#btn-show');
  t.all(await t.see(() => [...document.querySelectorAll('#rating-bar [data-rating]')].map(b => { const r = b.getBoundingClientRect(); return [r.height, r.top > innerHeight / 2]; })), ([h, low]) => h >= 47.5 && low, 'the four ratings are at the foot too, each a finger high');
  t.ok(await t.sideways() <= 0, 'and nothing is wider than the screen', await t.sideways());
});
page('a chain crammed', at('a chain, crammed'), async t => {
  const says = async () => [(await look(t))?.says, (await under(t, CRAM)).offers, await t.text('#cram-progress')];
  t.eq(await says(), ['Step 1 of 3', 'Check step', '1 of 1'], 'it opens on its first step');
  const through = async right => { await answer(t, 1, right); await t.press('#cram-check'); await t.press('#cram-step'); await answer(t, 2); await t.press('#cram-check'); await t.press('#cram-step'); await t.press('#cram-show'); };
  await through(false);
  t.eq([await t.text('#cram-result'), await says(), await t.shown('#cram-skip')], ['1 of 2 steps right', ['All 3 steps', 'Next exercise', '1 of 2'], false], 'one step wrong, and it is put back whole');
  await t.press('#cram-next');
  t.eq(await says(), ['Step 1 of 3', 'Check step', '2 of 2'], 'it comes round again, from its first step');
  await through(true);
  t.eq([await t.text('#cram-result'), (await says())[1]], ['2 of 2 steps right', 'Finish'], 'every step right, it is done');
  await t.press('#cram-next');
  t.eq([await t.text('#cram-tally'), await t.texts('#cram-wrong-list .ex-kicker')], ['1 exercise: 1 wrong at least once.', ['Follow-up questions · 3 steps']], 'at the end it counts as one exercise, wrong once');
  await t.press('#cram-wrong-list .dk-cram-item');
  t.eq(await t.see(() => { const s = document.querySelector('#cram-wrong-list .dk-cram-solved'); return [s.querySelectorAll('.ex-step').length, [...s.querySelectorAll('.ex-step-check, .ex-step-show')].filter(b => b.getClientRects().length).length]; }), [3, 0], 'and can be looked at there, with nothing to check');
  t.eq(t.wrote(/\/review$/), [], 'cramming changes no date');
});

/* ---------------- made */
const steps = t => t.texts('.ex-form-modal .ex-step-row .ex-step-words');
const rowOf = async (t, words) => '.dk-row[data-id="' + await t.see(w => [...document.querySelectorAll('.dk-row')].find(r => r.textContent.includes(w)).dataset.id, words) + '"]';
page('a chain edited in its deck', at('a deck to make chains in'), async t => {
  await t.press(await rowOf(t, 'Read the short dialogue') + ' [data-x="edit"]');
  t.eq([await t.text('.ex-form-head h3'), (await steps(t)).length], ['Edit Follow-up questions', 3], 'its form lists its steps');
  await t.press('[data-x="from-page"]');
  t.eq([await t.text('.ex-from-page h3'), await t.texts('.ex-from-item .ex-from-words')], ['Steps from this deck', ['Qual è la stazione?', 'Vero o falso?', 'Sì o no?']], 'a step can be taken from the deck: every exercise of it but the chain itself');
  t.has(await t.text('.ex-from-remove'), 'Remove them from the deck once they are in the chain (their study history goes with them)', 'which then leaves the deck, and that is said with what is lost');
  await t.press('.ex-from-item input');
  await t.press('.ex-from-page [data-x="add"]');
  t.eq((await steps(t))[3], 'Qual è la stazione?', 'the one chosen is the last step');
  await t.press('.ex-form-modal .ex-step-row:nth-child(3) .ex-step-putback');
  await t.press('.ex-form-modal [data-x="save"]');
  const now = await deck(t), chain = now.find(i => i.subtype === 'follow-up');
  t.eq([chain.steps, chain.markdown.includes('Qual è la stazione?'), chain.markdown.includes('flashcard')], [3, true, false], 'saved, the chain has the new step, and not the one put back');
  t.eq(now.map(i => i.subtype).sort(), ['flashcard', 'follow-up', 'true-false', 'yes-no'], 'which is an exercise of the deck again; the one that became a step is not');
  t.has(now.find(i => i.subtype === 'flashcard').markdown, 'target: [binario]{tl}', 'and has all it had');
});
page('a chain made of exercises of a deck', at('a deck to make chains in'), async t => {
  const off = () => t.see(() => document.querySelector('#btn-bulk-chain').disabled), tick = async w => t.press(await rowOf(t, w) + ' .dk-select');
  const was = await off();
  await tick('Vero o falso?');
  await tick('Sì o no?');
  t.eq([was, await off()], [true, false], 'Make a follow-up chain needs exercises ticked');
  await t.press('#btn-bulk-chain');
  t.eq([await t.text('.ex-form-head h3'), await steps(t), await t.see(() => document.querySelector('.ex-steps-originals input').checked)], ['Add Follow-up questions', ['Vero o falso?', 'Sì o no?'], false], 'a new chain opens with them as its steps; that they leave the deck is to be ticked');
  await t.press('.ex-steps-originals input');
  await t.press('.ex-form-modal [data-x="save"]');
  t.eq((await deck(t)).map(i => [i.subtype, i.steps || 0]).sort(), [['follow-up', 2], ['follow-up', 3], ['single-choice', 0]], 'ticked and saved, the deck has the chain and not the two');
  await tick('Read the short dialogue');
  await tick('Qual è la stazione?');
  await t.press('#btn-bulk-chain');
  t.eq([/is a follow-up already/.test(await toast(t)), await t.count('.ex-form-modal')], [true, 0], 'a chain cannot be a step of another: it is said, and nothing opens');
});
page('the exercises of a page made one chain', at('three exercises, and a deck', {refusals: [/\/copy$/]}), async t => {
  const M = '.ex-all-modal ', tick = n => t.press(M + `.ex-all-item:nth-of-type(${n}) input`), off = () => t.see(() => document.querySelector('.ex-all-modal [data-x=chain]').disabled);
  await t.press('#btn-add-all');
  await tick(2);
  await tick(3);
  t.eq(await off(), true, 'one exercise ticked is no chain');
  await tick(3);
  await tick(2);
  await t.press(M + '[data-x="chain"]');
  t.eq([await toast(t), await t.count(M)], ['Added one follow-up of 3 steps to “Da una pagina”', 0], 'three are, and it says so');
  const [one, ...others] = await deck(t), places = ['Dove', 'Qual è la stazione?', 'Vero o falso?', 'Sì o no?'].map(w => one.markdown.indexOf(w)).slice(1);
  t.eq([others.length, one.subtype, one.steps, places.every((p, i) => p > (i ? places[i - 1] : 0))], [0, 'follow-up', 3, true], 'the deck has one exercise more, its steps in the page\'s order');
  t.eq(await t.see(p => fetch('/exercises/media/' + p + '/images/cat.png').then(r => r.status), t.notes.deck), 200, 'with the picture of a step');
  t.eq([one.origin.doc_id, one.origin.label], [t.notes.doc, 'Follow-up of 3 exercises'], 'and it knows the page it came from');
  await t.press('#btn-add-all');
  await t.press(M + '[data-x="chain"]');
  t.eq([/^That follow-up is already in “Da una pagina”/.test(await toast(t)), (await deck(t)).length], [true, 1], 'made again it is refused: it is there already');
});
