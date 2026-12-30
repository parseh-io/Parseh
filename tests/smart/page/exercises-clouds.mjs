// SPDX-License-Identifier: GPL-3.0-or-later
/* A BLANK AND A PLACE FILLED (static/app.js bindExercises; static/export.js in an exported file): from the cloud of the
   bank's words, by a word dragged, by a word picked and then its place, and by the keyboard.  Scenes: scenes/exercises-clouds.py. */
import { page } from '../stage.mjs';
import { drawn, exported, named, pressNamed } from '../scenes/exercises-hands.mjs';

const at = (scene, more) => ({scene: 'exercises/clouds: ' + scene, open: true, ...more});
const FILL = '.exercise[data-subtype="fill-blanks"]', MATCH = '.exercise[data-primitive="matching"]', BLANK = n => `${FILL} [data-the-blank="${n}"]`;
const words = async (t, sel) => (await t.see(s => [...document.querySelectorAll(s)].map(x => x.textContent.trim()), sel));
const marks = t => t.see(f => document.querySelectorAll(f + ' .ex-blank').forEach((b, i) => { b.dataset.theBlank = i + 1; }), FILL);
/* the two blanks, what the bank still has, and whether the cloud is open */
const now = async t => [await words(t, FILL + ' .ex-blank'), (await words(t, FILL + ' .ex-bank .ex-item')).sort(), await drawn(t, FILL + ' .ex-cloud')];
const cloud = (t, w, ex = FILL) => pressNamed(t, ex + ' .ex-cloud button', w), inBank = (t, w, ex = FILL) => named(t, ex + ' .ex-bank .ex-item', w, 'the-word');
const middle = async (t, sel) => { const b = await t.box(sel); return [b.left + b.w / 2, b.top + b.h / 2]; };
const drag = async (t, from, to) => { await t.see(s => document.querySelector(s).scrollIntoView({block: 'center'}), to); await t.drag(await middle(t, from), await middle(t, to)); };
const focused = (t, sel) => t.see(s => document.activeElement === document.querySelector(s), sel);

page('a blank filled from its cloud', at('a document'), async t => {
  await marks(t);
  t.eq(await now(t), [['', ''], ['bought', 'goed', 'went'], false], 'two blanks, and three words in the bank');
  await t.press(BLANK(1));
  t.eq([(await words(t, FILL + ' .ex-cloud-pick')).sort(), await drawn(t, FILL + ' .ex-cloud')], [['bought', 'goed', 'went'], true], 'a press on a blank opens a cloud of the words of the bank');
  const geo = await t.see(([f, b]) => { const r = s => document.querySelector(s).getBoundingClientRect(), c = r(f + ' .ex-cloud'), e = r(f), k = document.querySelector(b), br = k.getBoundingClientRect();
    return {inside: c.left >= e.left - .5 && c.right <= e.right + .5, screen: c.top >= 0 && c.left >= 0 && c.bottom <= innerHeight && c.right <= innerWidth, clear: c.top >= br.bottom - 1 || c.bottom <= br.top + 1, says: k.getAttribute('aria-expanded'), hand: getComputedStyle(k).cursor,
      high: [...document.querySelectorAll(f + ' .ex-cloud-pick')].map(p => p.getBoundingClientRect().height)}; }, [FILL, BLANK(1)]);
  t.eq([geo.inside, geo.screen, geo.clear, geo.says, geo.hand], [true, true, true, 'true', 'pointer'], 'inside the exercise and the window, beside its blank, which says that it is open');
  t.all(geo.high, h => h > 24 && h < 48, 'for a mouse its words are as small as the bank\'s');
  await t.over(FILL + ' .ex-cloud-pick');
  await t.move(1000);
  t.eq(await drawn(t, '.fapal'), false, 'no cloud of the language opens over a word to choose');
  await cloud(t, 'went');
  t.eq([await now(t), await focused(t, BLANK(1))], [[['went', ''], ['bought', 'goed'], false], true], 'the word chosen is in the blank and no more in the bank; the cloud is away, the focus on the blank');
  await t.press(BLANK(1));
  t.eq(await words(t, FILL + ' .ex-cloud button'), await t.see(f => [...document.querySelectorAll(f + ' .ex-bank .ex-item')].map(x => x.textContent.trim()).concat('Empty this blank'), FILL), 'a filled blank\'s cloud has the words left, and Empty this blank');
  await cloud(t, 'goed');
  t.eq(await now(t), [['goed', ''], ['bought', 'went'], false], 'another word takes its place, and the first goes back to the bank');
  await t.press(BLANK(1));
  await cloud(t, 'Empty this blank');
  t.eq(await now(t), [['', ''], ['bought', 'goed', 'went'], false], 'emptied, its word is in the bank again');
  await t.press(BLANK(1));
  await t.press(FILL + ' .ex-prompt');
  t.eq(await now(t), [['', ''], ['bought', 'goed', 'went'], false], 'a press anywhere else puts the cloud away, and changes nothing');
});
page('a blank filled by a word dragged, or picked first', at('a document'), async t => {
  await marks(t);
  t.eq(await t.shown(FILL + ' .ex-bank-hint'), false, 'with a mouse no line under the bank says to tap');
  await t.over(await inBank(t, 'bought') + ' [data-fa]');
  await t.move(1000);
  t.eq([await drawn(t, '.fapal'), await t.count('.fapal .tr-add') > 0], [true, true], 'a word of the bank pointed at has the cloud of the language, as any word of the page');
  await t.over(FILL + ' .ex-prompt');
  await t.move(1000);
  await drag(t, await inBank(t, 'bought'), BLANK(2));
  t.eq(await now(t), [['', 'bought'], ['goed', 'went'], false], 'a word dragged into a blank is there');
  await t.press(await inBank(t, 'went'));
  t.eq([await words(t, FILL + ' .picked'), await drawn(t, FILL + ' .ex-cloud')], [['went'], false], 'a word pressed is picked up, and opens nothing');
  await t.press(BLANK(1));
  t.eq([await now(t), await t.count(FILL + ' .picked')], [[['went', 'bought'], ['goed'], false], 0], 'the blank pressed then takes it, and opens nothing');
  await t.press(BLANK(2));
  await drag(t, await inBank(t, 'goed'), BLANK(2));
  t.eq(await now(t), [['went', 'goed'], ['bought'], false], 'a word dragged while a cloud is open is placed, and the cloud goes');
});
page('a blank filled from the keyboard', at('a document'), async t => {
  await marks(t);
  await t.see(s => document.querySelector(s).focus(), BLANK(2));
  await t.key('Enter');
  const first = (await words(t, FILL + ' .ex-cloud-pick'))[0];
  t.eq(await t.see(() => document.activeElement.closest('.ex-cloud') && document.activeElement.textContent.trim()), first, 'Enter on a blank opens its cloud, on its first word');
  await t.key('Escape');
  t.eq([await drawn(t, FILL + ' .ex-cloud'), await focused(t, BLANK(2))], [false, true], 'Escape puts it away, and the focus is on the blank');
  await t.key('Enter');
  await t.key('Enter');
  t.eq((await now(t))[0], ['', first], 'Enter on a word puts it in the blank');
});
const RIGHT = {flat: 'apartment', lift: 'elevator', biscuit: 'cookie'};
/* three words matched: one from its cloud, one dragged, one picked and then its place */
async function matched(t) {
  const terms = await t.see(m => [...document.querySelectorAll(m + ' .ex-pair-row')].map((r, i) => { r.querySelector('.ex-match-drop').id = 'place-' + i; return r.querySelector('.ex-pair-left').textContent.trim(); }), MATCH);
  await t.press('#place-0');
  const offered = (await words(t, MATCH + ' .ex-cloud-pick')).sort();
  await cloud(t, RIGHT[terms[0]], MATCH);
  await drag(t, await inBank(t, RIGHT[terms[1]], MATCH), '#place-1');
  await t.press(await inBank(t, RIGHT[terms[2]], MATCH));
  await t.press('#place-2');
  return [offered, await words(t, MATCH + ' .ex-match-drop'), await drawn(t, MATCH + ' .ex-cloud'), await t.count(MATCH + ' .ex-bank .ex-item'), terms.map(w => RIGHT[w])];
}
const all = async (t, where) => { const [offered, places, open, left, want] = await matched(t); t.eq([offered, places, open, left], [['apartment', 'cookie', 'elevator'], want, false, 0], `${where}: a word goes to its place from the cloud, dragged, and picked first`); };
const filled = async t => { await marks(t); await t.press(BLANK(1)); await cloud(t, 'went'); await drag(t, await inBank(t, 'bought'), BLANK(2)); return now(t); };
page('words matched, and all of it checked', at('a document'), async t => {
  await t.see(() => { window.__said = []; const x = document.querySelector('#toast'); new MutationObserver(() => window.__said.push(x.textContent)).observe(x, {childList: true, characterData: true, subtree: true}); });
  t.eq(await t.see(m => getComputedStyle(document.querySelector(m + ' .ex-match-drop'), '::after').content, MATCH), '"drop or click to choose"', 'an empty place says how it is filled');
  await all(t, 'on a page');
  t.eq(await filled(t), [['went', 'bought'], ['goed'], false], 'and the blanks filled beside it');
  t.eq(await t.see(() => window.__said), [], 'answering says nothing: no word is copied by a press on it');
  await t.press('.ex-correct-all');
  t.eq([await t.text('.ex-score'), await t.count('#sheet .exercise.correct')], ['2 / 2 correct', 2], 'both are right');
});
page('blanks filled in a deck studied', at('blanks, studied'), async t => {
  t.eq(await filled(t), [['went', 'bought'], ['goed'], false], 'from the cloud and dragged, as on a page');
  await t.press('#btn-check');
  t.eq(await t.text('#study-result'), 'Correct', 'and it is right');
});
page('words matched in a deck crammed', at('words to match, crammed'), async t => {
  await all(t, 'crammed');
  await t.press('#cram-check');
  t.eq(await t.text('#cram-result'), 'Correct', 'and it is right');
});
page('blanks and words in the file for a website', at('a document', {open: false}), async t => {
  await exported(t, t.notes.file);
  await all(t, 'exported');
  t.eq(await filled(t), [['went', 'bought'], ['goed'], false], 'and the blanks fill as on Parseh\'s page');
  await t.press('.ex-correct-all');
  t.eq(await t.text('.ex-score'), '2 / 2 correct', 'both are right');
});
page('a blank under a finger', at('a document', {form: 'mobile'}), async t => {
  await marks(t);
  t.eq(await t.see(f => { const b = document.querySelector(f + ' .ex-bank'), h = document.querySelector(f + ' .ex-bank-hint'); return [h.textContent.trim(), h.getBoundingClientRect().top >= b.getBoundingClientRect().bottom - 1, h.getClientRects().length > 0]; }, FILL), ['Tap a blank to choose its word.', true, true], 'a line under the bank says that the blanks are tapped');
  await t.press(await inBank(t, 'went'));
  t.eq(await t.count(`${FILL} .picked, ${FILL} .ex-cloud`), 0, 'a word of the bank tapped picks up nothing');
  await drag(t, await inBank(t, 'went'), BLANK(1));
  t.eq((await now(t))[0], ['', ''], 'and dragged goes nowhere');
  await t.press(BLANK(1));
  t.all(await t.see(f => [...document.querySelectorAll(f + ' .ex-cloud-pick')].map(p => p.getBoundingClientRect().height), FILL), h => h >= 47.5, 'the cloud\'s words are a finger high');
  await cloud(t, 'went');
  t.eq((await now(t))[0], ['went', ''], 'and the one tapped is in the blank');
});
