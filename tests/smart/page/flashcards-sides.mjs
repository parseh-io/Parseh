// SPDX-License-Identifier: GPL-3.0-or-later
/* A FLASHCARD'S TWO SIDES: which is shown first (`direction`), and where its example, notes and source are: on the side the
   flip reveals, unless `<field>-side: question` puts one on the side shown first.  The rule itself, over the eleven
   languages and on paper, is a function's test (fn/exercises-card-sides.py, fn/exercises-card-direction.py); here is
   what the page does with it: the draw, the turn, Enlarge, the editor, a deck, an exported file. */
import { page } from '../stage.mjs';

const CARDS = ['random', 'mixed', 'reverse', 'asked', 'forward', 'opposites', 'sound', 'jolly', 'repeat'];
const NOTE = 'When exported to a deck, both sides will be asked.';
const WORD = 0.4999, MEANING = 0.5;                            // the draw is even: under a half the word is shown first
const EXTRAS = ['she wound the clock', 'past of wind', 'Oxford'];

/* every card under `root` as it stands: [what the side shown first says, what the other says, ...] */
const sides = (t, root = '#sheet') => t.see(root => [...document.querySelectorAll(root + ' .ex-flashcard')].map(c => {
  const side = s => [...c.querySelector(':scope > ' + s).children];
  const fields = s => side(s).filter(x => x.classList.contains('ex-card-field')).map(x => x.textContent.trim());
  return {first: fields('.ex-card-front'), second: fields('.ex-card-back'),
    marked: ['.ex-card-front', '.ex-card-back'].map(s => side(s).filter(x => x.dataset.extra).map(x => x.dataset.extra).join()),
    sound: ['.ex-card-front', '.ex-card-back'].map(s => [...c.querySelectorAll(':scope > ' + s + ' audio')].map(a => a.getAttribute('src').split('/').pop().replace(/#.*/, '')).join()),
    seen: [...c.children].filter(x => /ex-card-(front|back)/.test(x.className) && !x.hidden).map(x => x.className).join(),
    order: [...c.children].slice(0, 2).map(x => x.className).join(), flipped: c.classList.contains('flipped'), hint: (c.querySelector('small') || {}).textContent};
}), root);
const said = c => [c.first, c.second];
const name = (t, root = '#sheet') => t.see(([root, names]) => document.querySelectorAll(root + ' .exercise').forEach((e, i) => { e.dataset.card = names[i]; }), [root, CARDS]);
const card = k => `#sheet [data-card="${k}"] .ex-flashcard`;

/* ---------------- on a document's page */
for (const [chance, first] of [[WORD, 'the word'], [MEANING, 'the meaning']])
  page(`flashcards: a card asked from either side, ${first} drawn`, {scene: 'flashcards/en', chance, open: true}, async t => {
    const c = Object.fromEntries((await sides(t)).map((c, i) => [CARDS[i], c])), m = first === 'the meaning', turned = (a, b) => m ? [b, a] : [a, b];
    const with_ = (own, a, b) => { const [x, y] = turned(own[0], own[1]); return [[...x, ...a], [...y, ...b]]; };
    t.eq(said(c.random), with_([['wound', 'waund'], ['turned a key']], [], EXTRAS), `${first} first: the example, the notes and the source are on the side the card turns to`);
    t.eq([c.random.seen, c.random.order, ...c.random.marked], ['ex-card-front', 'ex-card-front,ex-card-back', '', 'context,notes,source'], `${first} first: one side is seen, and it is the first`);
    t.eq([...said(c.mixed), ...c.mixed.marked], [...with_([['coil'], ['a spiral']], ['also a verb'], ['a coil of rope', 'Collins']), 'notes', 'context,source'], `${first} first: notes put on the side shown first stay there, the other two do not`);
    t.eq(said(c.opposites), with_([['hot'], ['cold']], [], ['of weather', 'Roget']), `${first} first: a card of opposites too`);
    t.eq([...said(c.sound), ...c.sound.sound], [...with_([['bell'], ['a ringing thing']], [], ['it rings']), ...turned('bell-word.mp3', 'bell-meaning.mp3')], `${first} first: each recording stays on its own side`);
    t.eq([...said(c.jolly), ...c.jolly.marked], [...turned(['front'], ['back', 'more']), '', ''], `${first} first: a free card turns whole`);
  });

page('flashcards: a card that is not drawn never moves', {scene: 'flashcards/en', chance: MEANING, open: true}, async t => {
  const c = Object.fromEntries((await sides(t)).map((c, i) => [CARDS[i], c]));
  t.eq([...said(c.reverse), c.reverse.seen], [['a way in'], ['door', 'open the door', 'a noun', 'Longman'], 'ex-card-front'], 'back first: the meaning alone asks, the example, notes and source come with the word');
  t.eq(said(c.asked), [['a way through', 'shut the gate', 'a noun too', 'Cambridge'], ['gate']], 'back first, all three put on the side shown first');
  t.eq([...said(c.forward), c.forward.seen], [['wall'], ['a barrier', 'a high wall', 'of stone', 'Merriam'], 'ex-card-front'], 'front first');
  t.eq([...said(c.repeat), c.repeat.seen], [['clock'], ['a thing that tells the time'], 'ex-card-front'], 'asked both ways in a deck: front first on the page');
});

page('flashcards: a card turned, and turned back', {scene: 'flashcards/en', chance: MEANING, open: true}, async t => {
  await name(t);
  const was = await sides(t);
  await t.press(card('random'));
  const now = (await sides(t))[0];
  t.eq([now.flipped, now.seen, now.hint, ...said(now)], [true, 'ex-card-back', 'tap to see front', ...said(was[0])], 'pressed, the card shows its other side, and what was on it');
  await t.press(card('random'));
  t.eq((await sides(t))[0], was[0], 'pressed again, it is as it was');
  await t.see(() => bindExercises(document.querySelector('#sheet')));
  t.eq((await sides(t)).map(said), was.map(said), 'the page binding its cards again draws none a second time');
});

for (const [chance, first] of [[WORD, 'the word'], [MEANING, 'the meaning']])
  page(`flashcards: every combination of sides, ${first} drawn`, {scene: 'flashcards/every', chance, open: true}, async t => {
    const want = t.notes.every.map(c => {
      const word = ['WORD', 'READING', 'TRANSLIT'], meaning = c.kind === 'vocab' ? ['MEANING'] : ['OPPOSITE', 'OREADING', 'OTRANSLIT'], [a, b] = first === 'the word' ? [word, meaning] : [meaning, word];
      return [[...a, ...c.keys.filter(k => c.asked.includes(k))], [...b, ...c.keys.filter(k => !c.asked.includes(k))]];
    });
    t.eq([want.length, (await sides(t)).map(said)], [12, want], `${first} first: on each of the twelve cards an extra is on the side its card says, in order`);
  });

page('flashcards: a word coloured in parts goes to the other side whole', {scene: 'flashcards/parts', chance: MEANING, open: true}, async t => {
  t.eq((await sides(t)).map(said), [[['a root'], ['stem', 'unbreakable', 'coloured in parts']]], 'the example is on the revealed side');
  t.eq(await t.see(() => [...document.querySelectorAll('.ex-card-back .segmented-colour-run .seg-colour')].map(p => p.dataset.color + ':' + p.textContent)), ['crimson:break'], 'with its colour on the same part');
});

page('flashcards: Enlarge', {scene: 'flashcards/en', chance: MEANING, open: true}, async t => {
  await name(t);
  const was = await sides(t), at = k => was[CARDS.indexOf(k)];
  for (const k of ['random', 'mixed', 'reverse', 'repeat']) {
    await t.press(`#sheet [data-card="${k}"] .ex-card-zoom`);
    const big = (await sides(t, '.ex-zoom-stage'))[0];
    t.eq([...said(big), big.marked, big.seen, await t.count('.ex-zoom-stage .ex-card-note')], [...said(at(k)), at(k).marked, 'ex-card-front', 0], `${k}: enlarged, the same side is first, and each has what it had`);
    await t.press('.ex-zoom-stage .ex-flashcard');
    const turned = (await sides(t, '.ex-zoom-stage'))[0];
    t.eq([turned.seen, ...said(turned)], ['ex-card-back', ...said(at(k))], `${k}: enlarged and turned, it shows the other`);
    await t.key('Escape');
  }
});

/* ---------------- as they look: each field in its card and covered by nothing, asked and turned */
const amiss = t => t.see(() => {
  const bad = [];
  document.querySelectorAll('#sheet .ex-flashcard').forEach((c, i) => {
    c.scrollIntoView({block: 'center'});
    const C = c.getBoundingClientRect();
    if (C.right > innerWidth + 1 || C.left < -1) bad.push(`card ${i} is outside the window`);
    for (const f of c.querySelectorAll('.ex-card-field')) {
      if (f.closest('[hidden]')) continue;
      const r = f.getBoundingClientRect(), at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2), n = `card ${i}: ${f.textContent.trim()}`;
      if (!r.width || !r.height) bad.push(n + ' has no box');
      if (r.left < C.left - 1 || r.right > C.right + 1 || r.top < C.top - 1 || r.bottom > C.bottom + 1) bad.push(n + ' sticks out');
      if (!at || !f.contains(at)) bad.push(n + ' is covered by ' + (at && at.className));
      if (getComputedStyle(f).textAlign !== 'center') bad.push(n + ' is not centred');
    }
  });
  return bad;
});
for (const which of ['en', 'fa', 'ja']) for (const form of ['desk', 'mobile'])
  page(`flashcards: as they look, ${which}, ${form}`, {scene: 'flashcards/' + which, form, chance: MEANING, open: true}, async t => {
    t.eq([await amiss(t), await t.sideways()], [[], 0], `${form}: ${which}: asked, every field is in its card, centred and uncovered`);
    await t.see(() => document.querySelectorAll('#sheet .ex-flashcard').forEach(c => c.click()));
    await t.settle();
    t.eq([await amiss(t), await t.sideways(), await t.count('#sheet .ex-flashcard:not(.flipped)')], [[], 0, 0], `${form}: ${which}: and turned`);
  });
const ELSEWHERE = {
  fa: [[['a book'], ['کتاب', 'ketâb', 'یک کتاب = a book', 'plural کتاب‌ها', 'Dehkhoda']], [['hello'], ['سلام', 'سلام دوست من', 'a greeting', 'Dehkhoda']], [['باران'], ['rain']]],
  ja: [[['cat'], ['猫', 'ねこ', '猫が好きです。', 'a pet', 'Jisho']], [['dog'], ['犬', 'いぬ']]],
  zh: [[['thanks'], ['谢谢', 'xièxie']]]};
for (const which of ['fa', 'ja', 'zh'])
  page(`flashcards: the sides in ${which}`, {scene: 'flashcards/' + which, chance: MEANING, open: true}, async t => {
    t.eq((await sides(t)).map(said), ELSEWHERE[which], `${which}: the meaning asks; the word, how it is read, the example, the notes and the source answer, in that order`);
  });

/* ---------------- "both sides will be asked", in the exercise's head */
const note = t => t.see(() => {
  const n = document.querySelector('#sheet .ex-card-note'), h = n.parentElement, k = h.querySelector(':scope > .ex-kicker'), e = n.closest('.exercise'), c = e.querySelector('.ex-flashcard');
  const R = x => x.getBoundingClientRect(), S = x => getComputedStyle(x), N = R(n), K = R(k), E = R(e), kids = [...h.children].filter(x => x.offsetParent).map(R);
  const over = (a, b) => a.left < b.right - .5 && b.left < a.right - .5 && a.top < b.bottom - .5 && b.top < a.bottom - .5;
  const hint = S(c.querySelector('.ex-card-hint'));
  return {says: n.textContent, after: n.previousElementSibling === k && h.classList.contains('ex-head'), above: N.bottom <= R(c).top,
    where: N.left >= K.right && N.top < K.bottom && N.bottom > K.top ? 'beside' : N.top >= K.bottom && Math.abs(N.left - K.left) < 1 ? 'under' : 'elsewhere',
    lines: Math.round(N.height / parseFloat(S(n).lineHeight)), clear: kids.filter((a, i) => a.left < E.left || a.right > E.right || kids.some((b, j) => j > i && over(a, b))).length,
    dir: S(n).direction, hints: S(n).color === hint.color && S(n).fontFamily === hint.fontFamily, kickers: S(n).color === S(k).color || S(n).textTransform === S(k).textTransform, small: parseFloat(S(n).fontSize) < parseFloat(S(e).fontSize) * .8};
});
const STANDS = {says: NOTE, after: true, above: true, where: 'beside', lines: 1, clear: 0, dir: 'ltr', hints: true, kickers: false, small: true};
page('flashcards: the note of a card asked both ways', {scene: 'flashcards/en', chance: MEANING, open: true}, async t => {
  await name(t);
  t.eq([await t.count('#sheet .ex-card-note'), await note(t)], [1, STANDS], 'beside FLASHCARD on one line, above the card, small and grey as the card\'s hint');
  await t.press('#sheet .ex-card-note');
  t.eq((await sides(t))[8].flipped, false, 'a press on the note does not turn the card');
});
for (const [form, where] of [['desk', 'beside'], ['mobile', 'under']])
  page(`flashcards: the note on a Persian card, ${form}`, {scene: 'flashcards/fa', form, chance: MEANING, open: true}, async t => {
    t.eq(await note(t), {...STANDS, where}, `${form}: the note runs left to right on a Persian card, ${where} FLASHCARD, clear of the buttons`);
  });

/* ---------------- the editor */
const FORM = '.ex-form-modal';
const box = label => `${FORM} [data-t="${label}"]`;
/* the form of a card opened, each field's label a name to press by */
async function form(t, k) {
  await t.move(1000);                                          // the sheet is drawn again a moment after the source changed
  await name(t);
  await t.press(`#sheet [data-card="${k}"] .ex-edit`);
  await t.see(F => document.querySelectorAll(F + ' label.ex-author-field').forEach(l => { const s = l.querySelector(':scope > span'); if (s) l.dataset.t = s.textContent; }), FORM);
}
const source = (t, word) => t.see(w => { const s = document.querySelector('#src').value, i = s.indexOf(`target: [${w}]{tl}`); return s.slice(i, s.indexOf('\n:::', i)); }, word);
const preview = async t => said((await sides(t, FORM + ' .ex-form-preview'))[0]);
page('flashcards: the editor\'s preview', {scene: 'flashcards/editor', chance: MEANING, open: true}, async t => {
  const c = await sides(t);
  t.eq([...said(c[0]), c[0].seen, c[0].flipped], [['wound', 'waund'], ['turned a key', ...EXTRAS], 'ex-card-front,ex-card-back', true], 'a card asked from either side is shown whole, word first, and nothing is drawn');
  t.eq([...said(c[2]), c[2].seen], [['a way in'], ['door', 'open the door', 'a noun', 'Longman'], 'ex-card-front,ex-card-back'], 'a card shown back first is shown whole, meaning first');
  t.eq(await note(t), {...STANDS, lines: 2}, 'the note is in the head here too, beside FLASHCARD and clear of the buttons');
});

page('flashcards: the form\'s box for the side of a field', {scene: 'flashcards/editor', chance: MEANING, open: true}, async t => {
  await form(t, 'forward');
  const boxes = () => t.see(F => [...document.querySelectorAll(F + ' .ex-side-toggle')].map(l => [l.closest('[data-t]').dataset.t, l.textContent.trim(), l.querySelector('input[type=checkbox]').checked, l.closest('details').open]), FORM);
  t.eq(await boxes(), ['Example or context', 'Notes', 'Source'].map(x => [x, 'Show on the side shown first', false, false]), 'a word\'s card has it under the example, the notes and the source, unticked, in Text appearance, which is shut');
  t.eq(await t.see(s => document.querySelector(s).checkVisibility(), box('Notes') + ' .ex-side-toggle'), false, 'shut, it is not seen');
  await t.press(box('Notes') + ' summary');
  const g = await t.see(s => { const l = document.querySelector(s), i = l.querySelector('input').getBoundingClientRect(); return [i.width < 24, i.height < 24, l.parentElement.querySelector(':scope > small').textContent]; }, box('Notes') + ' .ex-side-toggle');
  t.eq(g, [true, true, 'Unticked, it goes on the other side, the one the card turns to.'], 'opened: a box of its own size, and what unticked means');
  t.eq(await preview(t), [['wall'], ['a barrier', 'a high wall', 'of stone', 'Merriam']], 'the form\'s preview is the card as it is');
  await t.press(box('Notes') + ' .ex-side-toggle input');
  t.eq(await preview(t), [['wall', 'of stone'], ['a barrier', 'a high wall', 'Merriam']], 'ticked, the notes are on the side shown first in the preview');
  await t.press(box('Source') + ' summary');
  const ticked = () => t.see(s => document.querySelector(s).checked, box('Source') + ' .ex-side-toggle input');
  await t.press(box('Source') + ' .ex-side-toggle');
  t.eq(await ticked(), true, 'its words tick it as the box does');
  await t.key('Space');
  t.eq(await ticked(), false, 'and the space bar');
  await t.key('Space');
  t.eq(await preview(t), [['wall', 'of stone', 'Merriam'], ['a barrier', 'a high wall']], 'the source after the notes');
  await t.press(FORM + ' [data-x="save"]');
  t.eq((await source(t, 'wall')).split('\n').filter(l => /-side/.test(l)), ['notes-side: question', 'source-side: question'], 'saved, the card says so of the two, and nothing of the example');
  await form(t, 'forward');
  t.eq((await boxes()).map(b => b[2]), [false, true, true], 'opened again, the form shows what the card says');
  for (const f of ['Notes', 'Source']) { await t.press(box(f) + ' summary'); await t.press(box(f) + ' .ex-side-toggle input'); }
  await t.press(FORM + ' [data-x="save"]');
  t.lacks(await source(t, 'wall'), '-side', 'unticked and saved, nothing is written of a side');
  await form(t, 'opposites');
  t.eq((await boxes()).map(b => b[0]), ['Notes', 'Source'], 'a card of opposites has it under the notes and the source');
  await t.press(FORM + ' [data-x="cancel"]');
  await form(t, 'jolly');
  t.eq(await boxes(), [], 'a free card has none');
});

page('flashcards: a side the form does not know', {scene: 'flashcards/editor, a side that is neither', open: true}, async t => {
  t.has(await t.text('#sheet .ex-invalid'), 'notes-side must be answer or question', 'the card says on the page what is wrong with it');
  await form(t, 'random');
  t.eq(await t.see(s => document.querySelector(s).checked, box('Notes') + ' .ex-side-toggle input'), false, 'the box is unticked');
  await t.press(FORM + ' [data-x="save"]');
  t.eq([await t.text('#toast'), await t.count(FORM)], ['The side of the notes must be answer or question: tick or untick its box under Text appearance', 1], 'it is not saved: which field is said, and the form stays');
  await t.press(box('Notes') + ' summary');
  await t.press(box('Notes') + ' .ex-side-toggle input');
  await t.press(box('Notes') + ' .ex-side-toggle input');
  await t.press(FORM + ' [data-x="save"]');
  t.eq([await t.count(FORM), /-side/.test(await source(t, 'lamp'))], [0, false], 'ticked and unticked, it is saved and mended');
  t.eq(await t.see(() => { const m = parseExerciseSource(':::exercise flashcard\ncard-type: vocab\ntarget: [x]{tl}\nmeaning: y\nnotes: n\nnotes-side: answer\ncontext: c\ncontext-side: banana\nsource: s\nsource-side: Question\n:::');
    return exerciseSource(m, definitionFor(m)).split('\n').filter(l => /-side/.test(l)); }), ['context-side: banana', 'source-side: Question'], 'what is written by hand is kept as it is; "answer", which is what unsaid means, is not');
});

page('flashcards: the form\'s "Which side appears first"', {scene: 'flashcards/editor', open: true}, async t => {
  const ALL = [['forward', 'Front'], ['reverse', 'Back'], ['both-random', 'Both (random)'], ['both-repeat', 'Both (repeat)']];
  await form(t, 'random');
  const pick = box('Which side appears first') + ' select', offered = () => t.see(s => { const e = document.querySelector(s); return [e.value, [...e.options].map(o => [o.value, o.textContent])]; }, pick);
  t.eq(await offered(), ['both-random', ALL], 'the four, the card\'s own chosen');
  await t.choose(pick, 'both-repeat');
  t.eq([await t.count(FORM + ' .ex-form-preview .ex-head > .ex-kicker + .ex-card-note'), await t.count(FORM + ' .ex-form-preview .ex-flashcard.flipped')], [1, 1], 'Both (repeat) chosen, the form\'s preview has the note');
  await t.press(FORM + ' [data-x="save"]');
  t.has(await source(t, 'wound'), 'direction: both-repeat', 'and the card says it, saved');
  const deck = v => t.see(([v, F]) => { const def = EXERCISE_DEFINITIONS.find(d => d.subtype === 'flashcard' && d.cardType === 'vocab'), m = newExerciseModel(def); if (v) m.fields.direction = v;
    openExerciseForm({model: m, def, mode: 'edit', onSave: () => {}, ...(v === 'both' ? {} : {directions: ['forward', 'reverse', 'both-random']})});
    const e = [...document.querySelectorAll(F + ' label')].find(l => l.textContent.startsWith('Which side appears first')).querySelector('select'), out = [e.value, [...e.options].map(o => o.value)];
    document.querySelector(F + ' [data-x="cancel"]').click(); return out; }, [v, FORM]);
  const three = ['forward', 'reverse', 'both-random'];
  t.eq([await deck(''), await deck('both-repeat')], [['forward', three], ['both-repeat', [...three, 'both-repeat']]], 'in a deck Both (repeat) is offered only to a card that has it');
  t.eq(await deck('both'), ['forward', [...three, 'both-repeat']], 'a direction nobody knows is read as Front');
});

for (const [f, theme] of [['desk', 'light'], ['desk', 'dark'], ['desk', 'sepia'], ['mobile', 'light']])
  page(`flashcards: the box for the side of a field, as it looks, ${f}, ${theme}`, {scene: 'flashcards/editor', form: f, storage: {parseh_theme: theme}, open: true}, async t => {
    await form(t, 'reverse');
    await t.press(box('Notes') + ' summary');
    await t.press(box('Notes') + ' .ex-side-toggle input');
    const s = box('Notes') + ' .ex-side-toggle';
    t.eq([await t.sideways(), ...await t.see(([s, F]) => { const l = document.querySelector(s), r = l.getBoundingClientRect(), b = document.querySelector(F + ' .ex-form-body').getBoundingClientRect();
      return [l.querySelector('input').checked, r.left >= b.left && r.right <= b.right + 1, r.top >= b.top && r.bottom <= b.bottom, document.elementFromPoint(r.left + 40, r.top + r.height / 2).closest('.ex-side-toggle') === l]; }, [s, FORM])],
      [0, true, true, true, true], `${f}: ${theme}: ticked by a press, the box and its words are inside the form and uncovered, and nothing scrolls sideways`);
    const c = await t.see(s => { const rgb = x => x.match(/[\d.]+/g).map(Number), lum = c => c.slice(0, 3).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0);
      let e = document.querySelector(s); const ink = lum(rgb(getComputedStyle(e).color)); while (rgb(getComputedStyle(e).backgroundColor)[3] === 0) e = e.parentElement;
      const paper = lum(rgb(getComputedStyle(e).backgroundColor)); return [(Math.max(ink, paper) + .05) / (Math.min(ink, paper) + .05), paper < .2]; }, s);
    t.ok(c[0] >= 4.5 && c[1] === (theme === 'dark'), `${f}: ${theme}: its words stand out from the form`, c);
  });

/* ---------------- in a deck */
for (const [where, stage, show] of [['study', '#study-stage', '#btn-show'], ['cram', '#cram-stage', '#cram-show']]) {
  for (const [chance, first] of [[WORD, 'the word'], [MEANING, 'the meaning']])
    page(`flashcards: a deck's ${where} page, ${first} drawn`, {scene: `flashcards/${where} random`, chance, open: true}, async t => {
      const want = first === 'the word' ? [['wound', 'waund'], ['turned a key', ...EXTRAS]] : [['turned a key'], ['wound', 'waund', ...EXTRAS]];
      const c = (await sides(t, stage))[0];
      t.eq([...said(c), c.seen], [...want, 'ex-card-front'], `${where}: ${first} asks, and the example, the notes and the source are on the other side`);
      await t.press(show);
      t.eq([(await sides(t, stage))[0].seen, (await sides(t, stage))[0].flipped], ['ex-card-back', true], `${where}: ${first} first: Show answer turns to them`);
    });
}
page('flashcards: a card back first, studied', {scene: 'flashcards/study reverse', chance: MEANING, open: true}, async t => {
  const c = (await sides(t, '#study-stage'))[0];
  t.eq([...said(c), c.seen], [['a way in'], ['door', 'open the door', 'a noun', 'Longman'], 'ex-card-front'], 'the meaning alone asks');
});
page('flashcards: a card in the list of a deck', {scene: 'flashcards/deck reverse', chance: MEANING, open: true}, async t => {
  await t.press('.dk-row-toggle');
  const c = (await sides(t, '.dk-row-preview'))[0];
  t.eq([...said(c), c.seen], [['a way in'], ['door', 'open the door', 'a noun', 'Longman'], 'ex-card-front,ex-card-back'], 'a row opened shows both sides at once, the side shown first above');
});

/* ---------------- an exported file, opened by itself */
async function exported(t, method, path, body) {
  await t.open('/lib/parseh.css');                              // a page of no script: the file is read, then opened in its place
  await t.see(async ([method, path, body]) => { const r = await fetch(path, {method, ...(body ? {headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {})}); const a = document.body.appendChild(document.createElement('a')); a.id = 'the-file'; a.textContent = 'the file'; a.href = URL.createObjectURL(new Blob([await r.blob()], {type: 'text/html'})); }, [method, path, body]);
  await t.press('#the-file');                                   // (a page that left from inside t.see would take its answer with it)
}
// what the file would have to ask for: it is opened where nobody answers
const wants = t => t.see(() => [...document.querySelectorAll('[src],link[href],source[srcset]')].map(e => e.getAttribute('src') || e.getAttribute('href') || e.getAttribute('srcset')).filter(u => !/^(data:|blob:|#)/.test(u)));
for (const [chance, first] of [[WORD, 'the word'], [MEANING, 'the meaning']]) {
  page(`flashcards: an exported page, ${first} drawn`, {scene: 'flashcards/en', chance}, async t => {
    await exported(t, 'GET', `/studio/download/${t.notes.docs.en}/html`);
    const c = await sides(t, 'body'), m = first === 'the meaning', put = (a, b) => m ? [b, a] : [a, b];
    const [r0, r1] = put(['wound', 'waund'], ['turned a key']), [x0, x1] = put(['coil'], ['a spiral']);
    t.eq([...said(c[0]), c[0].seen], [r0, [...r1, ...EXTRAS], 'ex-card-front'], `exported, ${first} first: the example, notes and source are on the other side`);
    t.eq(said(c[1]), [[...x0, 'also a verb'], [...x1, 'a coil of rope', 'Collins']], `exported, ${first} first: notes put on the side shown first stay there`);
    t.eq([said(c[2]), said(c[8])], [[['a way in'], ['door', 'open the door', 'a noun', 'Longman']], [['clock'], ['a thing that tells the time']]], `exported, ${first} drawn: a card that is not drawn does not move`);
    t.eq([await t.count('.ex-card-note'), (await t.text('body')).includes(NOTE)], [0, false], `exported, ${first} first: nothing about a deck`);
    await t.press('.ex-flashcard');
    t.eq((await sides(t, 'body'))[0].seen, 'ex-card-back', `exported, ${first} first: the card turns`);
    if (m) t.eq([await wants(t), await t.see(() => { const has = JSON.parse(document.querySelector('#parseh-media').textContent); return [...document.querySelectorAll('audio[data-media]')].map(a => String(has[a.dataset.media]).slice(0, 11)); })], [[], ['data:audio/', 'data:audio/']], 'exported: all it needs is in the file, the recordings too');
  });
  page(`flashcards: an exported deck, ${first} drawn`, {scene: 'flashcards/en', chance}, async t => {
    await exported(t, 'POST', `/exercises/api/decks/${t.notes.decks.random}/export-html`, {ids: t.notes.items.random});
    const c = (await sides(t, 'body'))[0];
    t.eq([...said(c), c.seen, await wants(t)], [...(first === 'the word' ? [['wound', 'waund'], ['turned a key', ...EXTRAS]] : [['turned a key'], ['wound', 'waund', ...EXTRAS]]), 'ex-card-front', []], `an exported deck, ${first} first: the same, and all it needs is in the file`);
  });
}
