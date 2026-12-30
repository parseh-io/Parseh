// SPDX-License-Identifier: GPL-3.0-or-later
/* CHECK AS I ANSWER: the switch of a document's ⚙ (app.js autocheckIsOn), and which exercise is checked when.  That the switch
   is in a document's panel and in no other page's: page/settings-studio.mjs.  Scene: scenes/exercises-autocheck.py. */
import { page } from '../stage.mjs';

const KINDS = ['SINGLE', 'TWOQ', 'BLANKS', 'MATCH', 'ALL', 'ORDER', 'CHAIN', 'binario'], S = {scene: 'exercises/autocheck', open: true};
// each exercise of the page gets its word as a name of its own, for the hand to find it
const names = t => t.see(kinds => { for (const e of document.querySelectorAll('.exercise')) if (!e.parentElement.closest('.exercise')) e.dataset.kind = kinds.find(k => e.textContent.includes(k)); }, KINDS);
const ex = kind => `.exercise[data-kind=${kind}]`;
// what stands in an exercise with these very words
const press = async (t, kind, sel, words) => {
  await t.see(([s, sel, words]) => { document.querySelectorAll('[data-hand]').forEach(e => e.removeAttribute('data-hand')); [...document.querySelectorAll(`${s} ${sel}`)].find(e => e.textContent.trim().replace(/^[^a-z]*/i, '').startsWith(words)).dataset.hand = '1'; }, [ex(kind), sel, words]);
  await t.press('[data-hand]');
};
const state = (t, sel) => t.see(s => { const e = document.querySelector(s); return [e.classList.contains('correct') ? 'right' : e.classList.contains('incorrect') ? 'wrong' : 'not checked',
  [...e.querySelectorAll('.ex-explanation')].filter(x => !x.hidden).map(x => x.textContent.trim()), e.querySelectorAll('.answer-missed').length]; }, sel);
const is = async (t, kind) => (await state(t, ex(kind)))[0];
const own = t => t.see(() => [...document.querySelectorAll('.exercise[data-kind]')].filter(e => e.querySelector('.ex-check-one')).map(e => e.dataset.kind));
const score = t => t.text('[data-exercise-results] .ex-score');
const ROW = '.pg-panel [data-pg-row=autocheck]', gear = async t => { await t.see(() => ParsehGear.mounted().open('exercises')); await t.settle(); await t.move(300); }, shut = async t => { await t.see(() => ParsehGear.mounted().close()); await t.settle(); await t.move(300); };
const flip = async t => { await gear(t); await t.press(ROW + ' [role=switch]'); await shut(t); };

page('answers not checked till they are asked to be', S, async t => {
  await names(t);
  await press(t, 'SINGLE', '.ex-option', 'right');
  t.eq([await state(t, ex('SINGLE')), await own(t)], [['not checked', [], 0], []], 'an answer is not checked, and no exercise has a Check of its own');
  await t.press('.ex-correct-all');
  t.eq([await score(t), await is(t, 'SINGLE'), await is(t, 'TWOQ')], ['1 / 8 correct', 'right', 'wrong'], 'Check exercises judges them all, and says the score');
});
page('check as I answer', S, async t => {
  await names(t);
  await gear(t);
  t.eq([await t.text(ROW + ' .pg-nametext'), await t.attr(ROW + ' [role=switch]', 'aria-checked')], ['Check as I answer', 'false'], 'the ⚙ offers it, off');
  t.has(await t.text(ROW + ' .pg-help'), 'instead of waiting for Check exercises', 'and says what it does');
  await shut(t);
  await flip(t);
  t.eq(await own(t), ['ALL', 'ORDER'], 'turned on: the two kinds that have no last answer get a Check of their own');
  await press(t, 'SINGLE', '.ex-option', 'wrong');
  t.eq(await state(t, ex('SINGLE')), ['wrong', ['SINGLE-WRONG said.'], 1], 'a wrong pick is checked at once: the right one is shown, and why');
  await press(t, 'SINGLE', '.ex-option', 'right');
  t.eq(await state(t, ex('SINGLE')), ['right', ['SINGLE-RIGHT said.'], 0], 'another pick is checked again');
  t.eq(await score(t), '1 / 8 correct · 7 not checked yet', 'and the score follows, with what is not checked yet');
  await t.press(ex('TWOQ') + ' .ex-choice-group .ex-option:first-of-type');
  const half = await is(t, 'TWOQ');
  await t.see(s => { document.querySelectorAll(s + ' .ex-choice-group')[1].querySelectorAll('.ex-option')[1].id = 'second'; }, ex('TWOQ'));
  await t.press('#second');
  t.eq([half, await is(t, 'TWOQ')], ['not checked', 'right'], 'two questions are checked when both have an answer');
  const place = async (word, i) => { await press(t, 'BLANKS', '.ex-item', word); await t.see(([s, i]) => { document.querySelectorAll('#blank').forEach(e => e.removeAttribute('id')); document.querySelectorAll(s + ' .ex-blank')[i].id = 'blank'; }, [ex('BLANKS'), i]); await t.press('#blank'); };
  await place('cat', 0);
  const one = await is(t, 'BLANKS');
  await place('dog', 1);
  t.eq([one, await is(t, 'BLANKS')], ['not checked', 'right'], 'blanks when each holds a word');
  const seen = [];
  for (const i of [0, 1]) {
    await t.press(ex('MATCH') + ' .ex-bank .ex-item');
    await t.see(([s, i]) => { document.querySelectorAll('#drop').forEach(e => e.removeAttribute('id')); document.querySelectorAll(s + ' .ex-match-drop')[i].id = 'drop'; }, [ex('MATCH'), i]);
    await t.press('#drop');
    seen.push(await is(t, 'MATCH') === 'not checked');
  }
  t.eq(seen, [true, false], 'a matching when each place is taken');
  await press(t, 'ALL', '.ex-option', 'yes one');
  const some = await is(t, 'ALL');
  await press(t, 'ALL', '.ex-option', 'yes two');
  const both = await is(t, 'ALL');
  await t.press(ex('ALL') + ' .ex-check-one');
  t.eq([some, both, await is(t, 'ALL')], ['not checked', 'not checked', 'right'], 'several right answers when its Check is pressed');
  const before = await is(t, 'ORDER');
  await t.press(ex('ORDER') + ' .ex-check-one');
  t.eq([before, await is(t, 'ORDER') === 'not checked'], ['not checked', false], 'and so an ordering');
  await t.press(ex('CHAIN') + ' .ex-step[data-step="1"] .ex-option');
  t.eq([(await state(t, ex('CHAIN') + ' .ex-step[data-step="1"] > .exercise'))[0], await t.shown(ex('CHAIN') + ' .ex-step-check')], ['not checked', true], 'a step of a chain waits for its Check step');
  t.has(await score(t), 'not checked yet', 'what is left is said');
  await t.press('.ex-correct-all');
  t.has(await score(t), /^\d \/ 8 correct$/, 'and Check exercises judges it');
});
page('check as I answer is kept', S, async t => {
  await names(t);
  await flip(t);
  await t.reload();
  await names(t);
  await press(t, 'SINGLE', '.ex-option', 'right');
  t.eq([await is(t, 'SINGLE'), await own(t)], ['right', ['ALL', 'ORDER']], 'opened again, answers are checked still');
  await t.open(`/studio/doc/${t.notes.doc}/edit`);
  t.eq([await t.count('#sheet .exercise') > 7, await t.count('#sheet .ex-check-one')], [true, 0], 'the editor\'s preview is not changed by it');
  await t.open('/studio/doc/' + t.notes.doc);
  await names(t);
  await flip(t);
  await press(t, 'SINGLE', '.ex-option', 'wrong');
  const off = [await is(t, 'SINGLE'), await own(t)];
  await t.reload();
  await names(t);
  await press(t, 'SINGLE', '.ex-option', 'wrong');
  t.eq([off, [await is(t, 'SINGLE'), await own(t)]], [['not checked', []], ['not checked', []]], 'turned off, they are not, nor when the page is opened again');
});
