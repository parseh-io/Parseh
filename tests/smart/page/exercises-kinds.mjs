// SPDX-License-Identifier: GPL-3.0-or-later
/* EACH KIND OF EXERCISE, ANSWERED ON A DOCUMENT'S PAGE (static/app.js, bindExercises).  The clouds: page/exercises-clouds.mjs;
   follow-ups: page/exercises-followup.mjs; cards with blocks and recordings: page/exercises-cards.mjs; the form they are
   written in: page/exercises-form.mjs; into a deck: page/exercises-copying.mjs.  Scenes: scenes/exercises-kinds.py. */
import { page } from '../stage.mjs';
import { answer } from '../scenes/exercises-hands.mjs';

const at = (scene, more) => ({scene: 'exercises/kinds: ' + scene, open: true, ...more});
const of = kind => `#sheet .exercise[data-subtype="${kind}"]`;
const LINE = of('construct-sentence') + ' .ex-sequence';
const arrow = (list, n, way) => `${list} .ex-item:nth-of-type(${n}) .ex-move[data-move="${way}"]`;
const order = (t, list) => t.see(s => [...document.querySelectorAll(s + ' .ex-item')].map(x => x.dataset.item), list);
const wanted = (t, list) => t.see(s => document.querySelector(s).dataset.answer.split(','), list);
// put right with the arrows alone
async function ordered(t, list) {
  const want = await wanted(t, list);
  for (let k = 0; k < want.length; k++) for (let i = (await order(t, list)).indexOf(want[k]); i > k; i--) await t.press(arrow(list, i + 1, 'earlier'));
  return want;
}
const glyphs = (t, list) => t.see(s => ['earlier', 'later'].map(w => getComputedStyle(document.querySelector(`${s} .ex-move[data-move="${w}"]`), '::before').content.replace(/"/g, '')), list);
const why = (t, kind) => t.see(s => [...document.querySelectorAll(s + ' .ex-explanation')].filter(e => e.getClientRects().length).map(e => e.textContent.trim()), of(kind));
const marked = (t, sel) => t.see(s => { const c = document.querySelector(s).classList; return c.contains('correct') ? 'right' : c.contains('incorrect') ? 'wrong' : ''; }, sel);

page('a page of exercises answered and checked', at('six exercises'), async t => {
  t.eq(await t.see(() => ['construct-sentence', 'match-translations'].map(k => { const e = document.querySelector(`#sheet .exercise[data-subtype="${k}"] .fa, #sheet .exercise[data-subtype="${k}"] .ex-sequence`); return getComputedStyle(e).direction; })), ['rtl', 'rtl'], 'what is Arabic runs right to left');
  t.eq(await t.see(s => { const q = document.querySelector(s), c = getComputedStyle(q), i = [...q.querySelectorAll('.ex-item')]; return [c.flexDirection, c.flexWrap, i.filter(x => x.getBoundingClientRect().width > q.getBoundingClientRect().width / 2).length]; }, LINE), ['row', 'wrap', 0], 'the words of a sentence stand in a line, each as wide as it is');
  // the word picked, then its place
  await t.press(of('fill-blanks') + ' .ex-bank [data-item="i0"]');
  await t.press(of('fill-blanks') + ' .ex-blank');
  await answer(t, of('single-choice'));
  await answer(t, of('choose-all'));
  for (const [i, item] of (await t.see(s => [...document.querySelectorAll(s + ' .ex-match-drop')].map((d, i) => { d.id = 'place' + i; return [i, d.dataset.answer]; }), of('match-translations')))) { await t.press(`${of('match-translations')} .ex-bank [data-item="${item}"]`); await t.press('#place' + i); }
  const want = await ordered(t, LINE);
  t.eq(await order(t, LINE), want, 'the sentence is built with the arrows alone');
  await t.press('.ex-correct-all');
  t.eq([await t.text('.ex-score'), await t.count('#sheet .exercise.correct')], ['5 / 5 correct', 5], 'Check exercises says how many are right, the card not counted');
  t.eq([await why(t, 'fill-blanks'), await t.count(of('fill-blanks') + ' .ex-explanation-neutral')], [['Read is correct.'], 1], 'one explanation alone is said whatever the answer, in no colour of right or wrong');
  t.eq(await why(t, 'single-choice'), ['The second answer is right.'], 'where there are two, a right answer has its own');
  await answer(t, of('single-choice'), false);
  t.eq([await t.shown('.ex-score'), await marked(t, of('single-choice')), await why(t, 'single-choice')], [false, '', []], 'an answer changed takes away the count, the mark and the explanation');
  await t.press('.ex-correct-all');
  t.eq([await marked(t, of('single-choice')), await why(t, 'single-choice'), await t.text('.ex-score')], ['wrong', ['The first answer is wrong because it contradicts the page.'], '4 / 5 correct'], 'a wrong one is marked wrong, with the other explanation');
});
page('the arrows of a line', at('six exercises'), async t => {
  const ends = () => t.see(s => [...document.querySelectorAll(s + ' .ex-item')].map(i => [...i.querySelectorAll('.ex-move')].map(b => !b.disabled)), LINE);
  t.eq(await ends(), [[false, true], [true, true], [true, false]], 'the first word cannot go earlier and the last cannot go later');
  t.eq(await glyphs(t, LINE), ['→', '←'], 'in a line that runs right to left the arrows point the way the word will go');
  t.eq(await t.see(s => [...document.querySelectorAll(s + ' .ex-item')].map(i => [i.getAttribute('role'), i.tabIndex]), LINE), [['button', 0], ['button', 0], ['button', 0]], 'each word is a button to the keyboard and to a screen reader');
  const was = await order(t, LINE);
  await t.press(arrow(LINE, 2, 'earlier'));
  t.eq(await order(t, LINE), [was[1], was[0], was[2]], 'an arrow moves the word one place, and nothing else');
  t.eq(await t.see(() => [document.activeElement.className, document.activeElement.dataset.move]), ['ex-move', 'later'], 'the focus stays on the word, on the arrow it can still use');
});
page('arrows in a line and in a list, left to right', at('a line and a list in Spanish'), async t =>
  t.eq([await glyphs(t, LINE), await glyphs(t, of('order-sentences') + ' .ex-sequence')], [['←', '→'], ['↑', '↓']], 'a line that runs left to right points along it, a list of sentences up and down'));
page('a sentence longer than its line', at('a long sentence in Arabic', {form: 'mobile'}), async t => {
  const seen = await t.see(s => { const q = document.querySelector(s), r = [...q.children].map(i => i.getBoundingClientRect()), next = r.find(x => x.top > r[0].top + 2); return [getComputedStyle(q).direction, next ? Math.abs(r[0].right - next.right) : 'one row']; }, LINE);
  t.eq(seen[0], 'rtl', 'the words of an Arabic sentence run right to left, whatever the exercise around them does');
  t.ok(seen[1] <= 2, 'and its second row begins at the right edge too', seen[1]);
});
page('a passage in a prompt', at('a passage in a prompt'), async t => {
  const s = await t.see(() => { const q = s => document.querySelector(s), look = e => { const c = getComputedStyle(e); return [c.fontWeight, c.fontFamily, c.fontSize]; }, block = q('.ex-prompt .ex-target-block');
    return {said: +look(q('.ex-prompt .ex-field-line'))[0], passage: look(q('.ex-prompt .ex-no-bold .fa')), question: look(q('.ex-question .fa')), dir: getComputedStyle(block).direction, breaks: block.querySelectorAll('br').length}; });
  t.eq(s.passage, s.question, 'a passage that is not to be bold is drawn as the questions are');
  t.ok(s.said > +s.passage[0], 'what the learner is told stays bold', s);
  t.eq([s.dir, s.breaks], ['rtl', 1], 'it runs right to left and keeps its line break');
});

/* ---------------- a finger */
page('the arrows on a touch screen', at('six exercises', {form: 'mobile'}), async t => {
  const SW = of('construct-sentence') + ' .ex-drag-switch', state = () => t.see(([sw, l]) => { const b = document.querySelector(sw); return [b.textContent, b.getAttribute('aria-pressed'), [...document.querySelectorAll(l + ' .ex-item')].map(i => i.draggable)]; }, [SW, LINE]);
  t.eq([await t.shown(SW), await state(), await t.count(of('fill-blanks') + ' .ex-drag-switch')], [true, ['✥ dragging off', 'false', [false, false, false]], 0], 'under a finger the words of a sentence are not dragged, a switch says so, and an exercise without arrows has none');
  const was = await order(t, LINE), spot = await t.box(LINE + ' .ex-item');
  await t.tapAt(spot.left + 4, spot.top + 4);
  t.eq([await t.count('#sheet .picked'), await order(t, LINE)], [0, was], 'a tap on a word picks nothing up');
  await t.press(arrow(LINE, 2, 'earlier'));
  t.eq(await order(t, LINE), [was[1], was[0], was[2]], 'and the arrows move it');
  await t.press(SW);
  t.eq(await state(), ['✥ dragging on', 'true', [true, true, true]], 'the switch lets the words be dragged again');
  await t.reload();
  t.eq(await state(), ['✥ dragging on', 'true', [true, true, true]], 'and the choice is kept for the next page');
});

/* ---------------- cards */
page('a card turned and enlarged', at('six exercises'), async t => {
  const CARD = '#sheet .ex-flashcard', BIG = '.ex-zoom-overlay .ex-flashcard';
  const turned = () => t.see(([a, b]) => [a, b].map(s => { const c = document.querySelector(s); return c && [c.classList.contains('flipped'), !c.querySelector('.ex-card-back').hidden].join(); }), [CARD, BIG]);
  await t.press(CARD);
  t.eq(await turned(), ['true,true', null], 'a card turns at a press');
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet .ex-card-zoom')].map(z => z.closest('.exercise').dataset.primitive)), ['flashcard'], 'the card, and nothing else, can be enlarged');
  await t.see(() => { window.__heard = 0; document.addEventListener('keydown', () => { window.__heard++; }); });
  await t.press('#sheet .ex-card-zoom');
  const [win, small, big] = [await t.box('.ex-zoom-modal'), await t.box(CARD), await t.box(BIG)];
  t.ok(win.w >= win.W * 0.9 && win.h >= win.H * 0.85, 'Enlarge opens it over nearly the whole screen', win);
  t.ok(big.w > small.w * 1.3 && big.h > small.h * 1.3, 'the card drawn larger, words and all', [small, big]);
  t.eq(await turned(), ['true,true', 'true,true'], 'on the side it was on');
  await t.press(BIG);
  t.eq(await turned(), ['false,false', 'false,false'], 'turned there, it is turned on the page');
  await t.key(' ');
  t.eq(await turned(), ['true,true', 'true,true'], 'the space bar turns it');
  await t.key('x');
  await t.key('Escape');
  t.eq([await t.count('.ex-zoom-overlay'), await t.see(() => window.__heard)], [0, 0], 'Escape closes it, and the page underneath hears no key');
});
page('transliterations hidden on every card', at('three cards in Persian'), async t => {
  const seen = () => t.see(() => ({buttons: [...document.querySelectorAll('.ex-translit-switch')].map(b => b.textContent), said: [...document.querySelectorAll('.ex-card-transliteration')].map(x => getComputedStyle(x).display !== 'none'),
    reading: getComputedStyle(document.querySelector('.ex-card-front .ex-card-field.secondary:not(.ex-card-transliteration)')).display !== 'none'}));
  t.eq(await seen(), {buttons: ['Hide transliterations', 'Hide transliterations'], said: [true, true, true], reading: true}, 'a card that has a transliteration has the button, a card without has none');
  await t.press('.ex-translit-switch');
  t.eq(await seen(), {buttons: ['Show transliterations', 'Show transliterations'], said: [false, false, false], reading: true}, 'one press hides them on every card, and nothing else of the card');
  await t.press('#sheet .exercise[data-exercise="2"] .ex-translit-switch');
  t.eq((await seen()).said, [true, true, true], 'and the button of another card shows them again');
});

/* ---------------- answers typed */
const FILL = of('fill-blanks'), FIELD = FILL + ' .ex-typed-input';
const quiet = (t, sel) => t.see(s => ['autocomplete', 'autocorrect', 'autocapitalize', 'spellcheck', 'lang', 'dir'].map(a => document.querySelector(s).getAttribute(a)), sel);
// (a field brings its sentence back into sight a moment after it was entered: that is over before the hand goes elsewhere)
const checked = async (t, n = 1) => { await t.move(400); await t.press('.ex-correct-all'); return t.see(n => { const ex = document.querySelectorAll('#sheet .exercise[data-subtype="fill-blanks"]')[n - 1], b = ex.querySelector('.ex-typed'), said = b.querySelector('.ex-typed-expected'); return [ex.classList.contains('correct'), said.hidden ? '' : said.textContent]; }, n); };
page('a word typed in its blank', at('typed answers'), async t => {
  t.eq([await quiet(t, FIELD), await t.count(FILL + ' .ex-bank')], [['off', 'off', 'off', 'false', 'ar', 'rtl'], 0], 'the field is Arabic, no keyboard mends or guesses in it, and there is no bank');
  await t.type(FIELD, 'أقرا');
  t.eq(await checked(t), [false, 'one letter off: أَقْرَأُ'], 'one letter off is wrong, and said to be one letter off');
  await t.fill(FIELD, '');
  t.eq([await marked(t, FILL), await t.shown(FILL + ' .ex-typed-expected')], ['', false], 'typing again takes the mark and the answer away');
  await t.fill(FIELD, 'كتب');
  t.eq(await checked(t), [false, 'أَقْرَأُ'], 'another word is wrong, and the answer is shown');
  await t.fill(FIELD, 'أقرأ');
  t.eq(await checked(t), [true, ''], 'typed without its vowel marks it is right');
  await t.fill(FIELD, ' أطالع. ');
  t.eq(await checked(t), [true, ''], 'the other answer is right too, whatever stands around it');
  t.eq(await t.text('.ex-score'), '1 / 1 correct', 'and a translation, for the learner to judge, is not counted');
  await t.press(FILL + ' .ex-hint');
  t.eq([await t.text(FILL + ' .ex-typed-hint'), await t.shown(FILL + ' .ex-typed-hint'), await t.see(s => [document.querySelector(s + ' .ex-hint').disabled, document.querySelector(s).dataset.hintUsed], FILL)], ['أ…', true, [true, '1']], 'Hint shows the first letter, once, and is remembered');
  await checked(t);
  t.eq(await t.attr(FILL, 'data-hint-used'), '1', 'after the check too');
});
page('a sentence translated', at('typed answers'), async t => {
  const ex = n => `#sheet .exercise[data-exercise="${n}"]`;
  await t.see(() => { window.__said = []; document.addEventListener('parseh:translated', e => window.__said.push(e.detail)); });
  const seen = n => t.see(s => { const e = document.querySelector(s), q = x => e.querySelector(x); return {right: e.classList.contains('correct'), shown: !q('.ex-translate-reveal').hidden, verdict: q('.ex-translate-verdict').textContent, kept: [q('.ex-translate-input').value, q('.ex-translate-input').readOnly],
    mine: q('.ex-translate-typed').textContent, known: [...e.querySelectorAll('.ex-translate-known li')].map(l => l.textContent.trim()), check: !q('.ex-translate-bar').hidden}; }, ex(n));
  t.eq(await quiet(t, ex(2) + ' .ex-translate-input'), ['off', 'off', 'off', 'false', 'ar', 'rtl'], 'the box is Arabic, and no keyboard mends or guesses in it');
  await t.type(ex(2) + ' .ex-translate-input', 'أنا أقرأ  الكتاب');
  await t.key('Enter');
  t.eq(await seen(2), {right: true, shown: true, verdict: 'Right: this is a known translation.', kept: ['أنا أقرأ  الكتاب', true], mine: 'أنا أقرأ  الكتاب', known: ['أنا أقرأ الكتاب.'], check: false}, 'a known translation is right, a double space and a full stop aside, and Enter compares it');
  await t.type(ex(3) + ' .ex-translate-input', 'قرأت.');
  await t.press(ex(3) + ' .ex-translate-check');
  t.eq(await seen(3), {right: false, shown: true, verdict: 'Compare the two, then rate your answer.', kept: ['قرأت.', true], mine: 'قرأت.', known: ['أقرأ.', 'أنا أقرأ.'], check: false}, 'another one is not marked: it is shown with the known ones, for the learner to judge');
  const [a, b] = [await t.box(ex(3) + ' .ex-translate-yours'), await t.box(ex(3) + ' .ex-translate-known')];
  t.ok(Math.abs(a.top - b.top) < 2 && a.w > 0 && b.w > 0, 'the two side by side', [a, b]);
  t.eq(await t.see(() => window.__said), [{match: true, typed: 'أنا أقرأ  الكتاب'}, {match: false, typed: 'قرأت.'}], 'and the pages that study with it are told which it was');
});
// what is one word in each language, and what is not: [document, blank, typed, right, what is said]
const SAME = {fa: [[1, 'میکنم', true, '']], tr: [[1, 'istanbul', true, ''], [1, 'Istanbul', false, 'one letter off: İstanbul'], [2, 'ILIK', true, '']], it: [[1, 'CITTÀ', true, ''], [2, 'citta', false, 'one letter off: città']], de: [[1, 'STRASSE', true, '']]};
for (const [code, tries] of Object.entries(SAME)) page(`a word typed as ${code} writes it`, at('a typed blank, ' + code), async t => {
  for (const [n, typed, right, said] of tries) {
    await t.fill(`#sheet .exercise[data-exercise="${n}"] .ex-typed-input`, typed);
    t.eq(await checked(t, n), [right, said], `${code}: ${typed} is ${right ? 'right' : 'not right, by a letter'}`);
  }
});
page('typed answers on a phone', at('typed answers', {form: 'mobile'}), async t => {
  t.ok(await t.sideways() <= 0, 'nothing is wider than the screen', await t.sideways());
  t.all(await t.see(() => [...document.querySelectorAll('.ex-typed-input, .ex-translate-input')].map(f => [f.getBoundingClientRect().right, innerWidth])), ([r, w]) => r <= w, 'every field ends on the screen');
  const last = '#sheet .exercise[data-exercise="3"] ';
  await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), last + '.ex-translate-input');
  await t.press(last + '.ex-translate-input', {settle: false, scroll: false});
  await t.keyboard(true);
  const [say, box] = [await t.box(last + '.ex-translate-text'), await t.box(last + '.ex-translate-input')];
  t.ok(say.top > -1 && box.bottom <= box.H, 'with the keyboard up the sentence and its box are both above it', [say, box]);
});

/* ---------------- the pictures and the recordings of a question */
page('what a question shows, and what it keeps for the answer', at('a question with its own pictures and recordings'), async t => {
  const Q = of('single-choice'), after = () => t.see(q => ['.ex-image-answer', '.ex-audio-answer'].map(s => document.querySelector(q + ' ' + s).getClientRects().length > 0), Q);
  const place = await t.see(q => { const e = document.querySelector(q); return [...e.querySelectorAll('.ex-prompt,.ex-image-prompt,.ex-audio-prompt,.ex-body,.ex-image-answer,.ex-audio-answer,[data-explanation-for=correct]')].map(x => x.dataset.explanationFor ? 'why' : /ex-(image-prompt|audio-prompt|image-answer|audio-answer|prompt|body)/.exec(x.className)[1]); }, Q);
  t.eq(place, ['prompt', 'image-prompt', 'audio-prompt', 'body', 'image-answer', 'audio-answer', 'why'], 'the question\'s come before the answers, the answer\'s after them and before the explanation');
  const measure = s => t.see(([q, s]) => { const f = document.querySelector(q + ' ' + s), i = f.querySelector('img'), c = f.getBoundingClientRect(), r = i.getBoundingClientRect(); return {drawn: i.naturalWidth > 0 && r.height > 0, part: Math.round(100 * r.width / c.width), left: r.left - c.left, right: c.right - r.right}; }, [Q, s]);
  const map = await measure('.ex-image-prompt');
  t.eq([map.drawn, map.part], [true, 40], 'the question\'s picture is drawn, as wide as it asks');
  t.near(map.left, map.right, 3, 'in the middle, as it asks');
  t.eq(await t.see(q => { const b = document.querySelector(q + ' .ex-audio-prompt'), a = b.querySelector('audio'); return [a.getAttribute('src').split('/').pop(), b.dataset.start, b.dataset.end]; }, Q), ['where.mp3#t=0.2,0.6', '0.2', '0.6'], 'its recording is the stretch it names');
  t.eq(await after(), [false, false], 'what is kept for the answer is not shown before it');
  await answer(t, Q);
  await t.press('.ex-correct-all');
  t.eq([await after(), await why(t, 'single-choice')], [[true, true], ['Yes, north.']], 'a right answer shows both, and its explanation');
  const key = await measure('.ex-image-answer');
  t.eq([key.drawn, key.part, key.left <= 3], [true, 60, true], 'a picture that says nothing of its size takes 60 %, on the left');
  await answer(t, Q, false);
  t.eq(await after(), [false, false], 'the answer changed keeps them back again');
  await t.press('.ex-correct-all');
  t.eq([await after(), await why(t, 'single-choice')], [[true, true], ['No, north.']], 'a wrong answer shows them too, with the other explanation');
});
