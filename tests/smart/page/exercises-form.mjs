// SPDX-License-Identifier: GPL-3.0-or-later
/* THE FORM AN EXERCISE IS WRITTEN IN (static/exform.js): in a document's editor (static/editor.js) and in a deck
   (static/decks.js).  On a device: page/exercises-app-deck.mjs.  A follow-up's form: page/exercises-followup.mjs.
   Scenes: scenes/exercises-form.py. */
import { Buffer } from 'node:buffer';
import { page, ROOT } from '../stage.mjs';
import { pressNamed, toast } from '../scenes/exercises-hands.mjs';

const at = (scene, more) => ({scene: 'exercises/form: ' + scene, open: true, ...more});
const FORM = '.ex-form-modal', SAVE = FORM + ' [data-x="save"]', source = t => t.see(() => document.querySelector('#src').value);
/* the n-th field of the form that is called so, by its box */
const field = async (t, label, n = 0, tag = 'textarea,input:not([type=file]),select') => {
  const found = await t.see(([label, n, tag]) => { const old = document.getElementById('the-field'); if (old) old.removeAttribute('id');
    const all = [...document.querySelectorAll('.ex-form-modal label.ex-author-field')].filter(l => l.querySelector(':scope > span').textContent.startsWith(label)); if (all[n]) all[n].querySelector(tag).id = 'the-field'; return all.length; }, [label, n, tag]);
  if (found <= n) throw Error(`the form has ${found} fields called ${label}`);
  return '#the-field';
};
const write = async (t, label, words, n) => t.fill(await field(t, label, n), words);
const pick = async (t, label, v, n) => t.choose(await field(t, label, n, 'select'), v);
const says = async (t, label, n) => t.see(s => document.querySelector(s).value, await field(t, label, n));
/* a file handed to the n-th button that asks for one, in the field called so */
const PICTURE = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64'), SVG = Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"><rect width="4" height="4"/></svg>');
const RECORDING = Buffer.from(Deno.readFileSync(ROOT + '/markdown/exlex/starters/assets/audio/starter-chime.mp3')), NONE = Buffer.from('not one');
const hand = async (t, label, kind, name, buffer) => {
  await field(t, label, 0, `input[type=file][accept*="${kind === 'images' ? '.png' : '.mp3'}"]`);
  await t.page.setInputFiles('#the-field', {name, mimeType: kind === 'images' ? 'image/png' : 'audio/mpeg', buffer});
  await t.settle();
};
const opens = async (t, kind) => { await t.press('details.dropdown:has(#btn-exercise) > summary'); await t.press('#btn-exercise'); await pressNamed(t, '.ex-type strong', kind); };
const sound = async t => t.lacks((await t.post('/studio/api/preview', {markdown: await source(t)})).doc.html, 'Exercise needs attention', 'and Parseh reads what the form wrote with nothing to say about it');
/* ✎ Edit of the n-th exercise, or of the one that has `what`: the preview is drawn a moment after the text changed */
const again = async (t, n, what) => { await t.move(1000); await t.settle(); if (what) n = await t.see(s => { const e = document.querySelector(`#sheet .exercise:has(${s})`); return e && e.dataset.exercise; }, what); await t.press(`#sheet .exercise[data-exercise="${n}"] .ex-edit`); };

/* ---------------- in a document */
page('an exercise opened from the preview', at('a document'), async t => {
  await again(t, 1);
  t.eq(await says(t, 'Prompt shown to the learner'), 'Existing question', '✎ Edit opens its form, its words in their fields');
  t.eq([await t.count(FORM + ' .ex-form-preview [data-subtype="single-choice"]'), await t.count(FORM + ' .ex-form-preview .ex-edit'), await t.text('.ex-form-preview-status')], [1, 0, 'Correct answer shown as it will appear in the editor preview.'], 'and draws it under them, solved, with nothing to edit twice');
});
page('every kind of exercise written in the form', at('a document'), async t => {
  await t.press('details.dropdown:has(#btn-exercise) > summary');
  await t.press('#btn-exercise');
  const kinds = await t.texts('.ex-type strong'), seen = [];
  for (const kind of kinds) {
    await pressNamed(t, '.ex-type strong', kind);
    seen.push(await t.see(kind => { const f = document.querySelector('.ex-form-modal'); return [kind, f.querySelector('h3').textContent === 'Add ' + kind, f.querySelectorAll('textarea,input,select').length > 0, [...f.querySelectorAll('textarea')].some(x => x.value.includes(':::exercise')), f.querySelector('[data-x=save]').textContent]; }, kind));
    await t.press(FORM + ' .ex-form-actions [data-x="cancel"]');
    await t.press('details.dropdown:has(#btn-exercise) > summary');
    await t.press('#btn-exercise');
  }
  t.eq([kinds.length, seen], [17, kinds.map(k => [k, true, true, false, 'Insert exercise'])], 'each opens a form named after it, made of fields and never of its Markdown');
});
page('a choice written in the form', at('a document'), async t => {
  await opens(t, 'Choose one answer');
  await write(t, 'Choice 1', 'Correct option');
  await write(t, 'Choice 2', 'Distractor');
  await write(t, 'Shown when the answer is correct', 'You understood the distinction.');
  await write(t, 'Shown when the answer is incorrect', 'Review the distinction in the note.');
  t.has(await t.text('.ex-form-preview'), 'Correct option', 'it is drawn as it is written');
  await t.press(SAVE);
  t.has(await source(t), ':::exercise single-choice\nprompt: Choose the correct answer.\n', 'it goes into the text, asking what its kind asks');
  const text = await source(t);
  t.eq(['- [x] Correct option', '- [ ] Distractor', 'explanation-correct: You understood the distinction.', 'explanation-incorrect: Review the distinction in the note.'].filter(l => !text.includes(l)), [], 'with its answers, the right one marked, and both explanations');
  await sound(t);
});
page('answers to be typed, written in the form', at('a document'), async t => {
  await opens(t, 'Translate a sentence');
  await write(t, 'The sentence, in the language', 'The dog barks.');
  await write(t, 'A translation the answer', '[الكلب ينبح.]{tl}');
  await pressNamed(t, FORM + ' button', '+ Add translation');
  await write(t, 'A translation the answer', '[ينبح الكلب.]{tl}', 1);
  await t.press(SAVE);
  t.has(await source(t), ':::exercise translate-sentence\nprompt: Translate the sentence.\ntext: The dog barks.\n- [x] [الكلب ينبح.]{tl}\n- [x] [ينبح الكلب.]{tl}\n:::', 'a sentence to translate is written with every translation it knows');
  await opens(t, 'Fill in blanks');
  await pick(t, 'How the blanks are answered', 'typed');
  await pick(t, 'Hint for typed blanks', 'first-letter');
  await write(t, 'Text that stays visible', 'I ');
  await write(t, 'Correct movable word or chunk', '[أقرأ]{tl}');
  await write(t, 'Other accepted answers', '[أطالع]{tl}');
  await write(t, 'Text that stays visible', ' books.', 1);
  t.eq(await t.count('.ex-form-preview .ex-typed-input'), 1, 'a blank to type in is drawn as one');
  await t.press(SAVE);
  const typed = ':::exercise fill-blanks\nprompt: Type the missing words.\nanswer-mode: typed\nhint: first-letter\ntext: I [[blank1]] books.\n- [blank1] [أقرأ]{tl}\n- [blank1] [أطالع]{tl}\n:::';
  t.has(await source(t), typed, 'and written with its hint and its other answer, the learner told to type');
  await sound(t);
  await again(t, 0, '.ex-typed-input');
  t.eq([await t.see(s => document.querySelector(s).value, await field(t, 'How the blanks are answered', 0, 'select')), await says(t, 'Other accepted answers')], ['typed', '[أطالع]{tl}'], 'opened again it says both');
  const was = await source(t);
  await t.press(SAVE);
  t.eq(await source(t), was, 'and saved as it is, not a letter of the text changes');
});
page('the answers in the editor\'s preview', at('four exercises'), async t => {
  t.eq(await t.see(() => { const q = s => [...document.querySelectorAll('#sheet ' + s)], words = e => e.textContent.trim(); return [q('.ex-match-drop').map(words), q('.ex-blank').map(words), q('[data-subtype="construct-sentence"] .ex-sequence .ex-item > :first-child').map(words), q('[data-subtype="true-false"] .ex-option.answer-correct').map(o => o.dataset.correct)]; }),
    [['hello', 'the letter x'], ['الآن'], ['first', 'middle', 'last'], ['1']], 'every exercise is shown answered: the pairs matched, the blank filled, the sentence in order, the right answer marked');
});
page('exercises a hand wrote, through the form', at('four exercises'), async t => {
  await again(t, 1);
  t.eq(await t.see(() => [...document.querySelectorAll('.ex-form-modal .ex-field-cols textarea')].map(x => x.value)), ['[سلام]{tl}', 'hello', '[x]{tl}', 'the letter x'], 'a pair whose left side opens with a bracket is a pair');
  const turn = await t.see(() => { const f = document.querySelector('.ex-form-modal'); return [f.querySelectorAll('.ex-author-field textarea, .ex-author-field input[type=text]').length, f.querySelectorAll('.ex-author-field > .ex-text-direction').length]; });
  t.eq([turn[0] > 0, turn[1]], [true, turn[0]], 'every box of words has its own ⇄');
  const P = await field(t, 'Prompt shown'), ways = () => t.see(p => [getComputedStyle(document.querySelector(p)).direction, getComputedStyle(document.querySelector('.ex-form-modal .ex-field-cols textarea')).direction, document.querySelector(p).value], P), was = await ways();
  await t.press('.ex-author-field:has(#the-field) .ex-text-direction');
  t.eq(await ways(), [was[0] === 'ltr' ? 'rtl' : 'ltr', was[1], was[2]], 'which turns that box alone');
  await t.press('.ex-author-field:has(#the-field) .ex-text-direction');
  t.eq(await ways(), was, 'and turns it back');
  await write(t, 'Prompt shown', 'Match again.');
  await t.press(SAVE);
  t.has(await source(t), 'prompt: Match again.\n- [سلام]{tl} => hello\n- [x]{tl} => the letter x\n:::', 'saved, the pairs are as they were');
  await again(t, 2);
  t.eq([await t.text(FORM + ' h3'), await says(t, 'Statement')], ['Edit True / False questions', 'The sky is green.'], 'an exercise whose kind stands in a line `type:` opens as that kind');
  await t.press(FORM + ' .ex-form-actions [data-x="cancel"]');
  t.eq(await t.attr('#sheet .ex-fill', 'dir'), 'rtl', 'a sentence marked whole is laid out in its own direction, its blank where it is read');
  await again(t, 3);
  t.eq(await says(t, 'Text that stays visible'), '[أنا هنا]{tl} ', 'in the form the words round the blank keep a whole mark');
  await t.press(SAVE);
  t.has(await source(t), 'text: [أنا هنا]{tl} [[blank1]]', 'and saved, they have it');
  await sound(t);
});
page('the order of a sentence', at('four exercises'), async t => {
  await again(t, 4);
  t.eq(await t.see(s => document.querySelector(s).value, await field(t, 'Direction of the answer', 0, 'select')), 'rtl', 'the way its answer runs is read');
  await pressNamed(t, FORM + ' button', 'Reverse order');
  t.eq([await says(t, 'Word or chunk'), await says(t, 'Word or chunk', 1), await says(t, 'Word or chunk', 2)], ['last', 'middle', 'first'], 'Reverse order turns the words round');
  await t.press(SAVE);
  const text = await source(t);
  t.has(text, '- [1] last\n- [2] middle\n- [3] first', 'and saved, that is the right order');
  t.eq([text.includes('content-direction: ltr'), text.includes('answer-direction: rtl')], [true, true], 'the way the answer runs and the way the exercise does are both kept');
});
page('an exercise pasted that is of no kind', at('a document'), async t => {
  await t.press('details.dropdown:has(#btn-exercise) > summary');
  await t.press('#btn-exercise');
  await t.press('.ex-picker [data-x="paste"]');
  await t.fill('.ex-paste', ':::exercise nonsense\n:::');
  await t.press('.ex-picker [data-x="open"]');
  t.has(await toast(t), 'not supported', 'a kind Parseh has not is said to be none');
  t.eq([await t.count(FORM), await t.see(() => document.querySelector('.ex-paste').value)], [0, ':::exercise nonsense\n:::'], 'no form opens, and what was pasted is still there');
});

/* ---------------- pictures and recordings */
page('the pictures of a question', at('a document', {refusals: [/\/images\?/]}), async t => {
  await opens(t, 'Choose one answer');
  t.eq(await t.count(FORM + ' .ex-upload'), 4, 'a question takes a picture and a recording, and one more of each for its answer');
  await hand(t, 'Picture with the question', 'images', 'map.png', PICTURE);
  await hand(t, 'Picture shown after the answer', 'images', 'key.svg', SVG);
  t.eq([await says(t, 'Picture with the question'), await says(t, 'Picture shown after the answer')], ['images/map.png', 'images/key.svg'], 'each picture uploaded is in its field');
  t.eq(await t.see(() => [...document.querySelectorAll('.ex-form-preview img')].map(i => [i.src.split('/').pop(), i.naturalWidth > 0])), [['map.png', true], ['key.svg', true]], 'and drawn in the exercise under them');
  await hand(t, 'Picture with the question', 'images', 'broken.png', NONE);
  t.has(await toast(t), /^Could not upload the picture: ./, 'a file that is no picture is refused, with the reason');
  t.eq([await t.count(FORM), await says(t, 'Picture with the question'), await t.count(FORM + ' .ex-upload:disabled')], [1, 'images/map.png', 0], 'the form stays, its field as it was, its buttons ready');
  await write(t, 'Choice 1', 'north');
  await write(t, 'Choice 2', 'south');
  await write(t, 'Picture with the question', 'map.png');
  await t.press(SAVE);
  t.has(await toast(t), 'image must name a file under images/', 'a path that is not among the document\'s pictures is refused');
  await write(t, 'Picture with the question', 'images/map.png');
  await pressNamed(t, FORM + ' summary', 'Size and position');
  t.eq(await says(t, 'Width (% of the column)'), '60', 'a picture of which nothing is said is 60 % wide');
  await write(t, 'Width (% of the column)', '35');
  await pick(t, 'Where it sits', 'center');
  await t.press(SAVE);
  t.has(await source(t), '\nimage: images/map.png {width=35 align=center}\nimage-answer: images/key.svg\n', 'saved, the pictures are in the text, the first with its width and its side');
  await sound(t);
  await again(t, 0, 'img');
  t.eq([await says(t, 'Picture with the question'), await says(t, 'Width (% of the column)'), await t.see(s => document.querySelector(s).value, await field(t, 'Where it sits', 0, 'select'))], ['images/map.png', '35', 'center'], 'and opened again the form says all three');
});
page('the recordings of a question', at('a document'), async t => {
  await opens(t, 'Choose one answer');
  await hand(t, 'Recording with the question', 'audio', 'where.mp3', RECORDING);
  t.eq(await says(t, 'Recording with the question'), 'audio/where.mp3', 'a recording uploaded is in its field');
  await write(t, 'Choice 1', 'north');
  await write(t, 'Choice 2', 'south');
  await write(t, 'Recording played after the answer', 'where.mp3');
  await t.press(SAVE);
  t.has(await toast(t), 'audio-answer must name a file under audio/', 'a path that is not among the document\'s recordings is refused');
  await hand(t, 'Recording played after the answer', 'audio', 'slow.mp3', Buffer.concat([RECORDING, RECORDING]));
  t.eq(await says(t, 'Recording played after the answer'), 'audio/slow.mp3', 'and the answer has one of its own');
  await pressNamed(t, FORM + ' summary', 'Size, position and clip');
  await write(t, 'Play from', '1:05.2');
  await write(t, 'Play to', '1:09');
  t.has(await t.see(() => document.querySelector('.ex-form-preview .ex-audio-prompt audio').getAttribute('src')), /audio\/where\.mp3#t=65\.2,69$/, 'the stretch named is the one the exercise plays');
  await t.press(SAVE);
  t.has(await source(t), '\naudio: audio/where.mp3 {start=1:05.2 end=1:09}\naudio-answer: audio/slow.mp3\n', 'saved, the text has the recording and its stretch');
  await again(t, 0, 'audio');
  t.eq([await says(t, 'Recording with the question'), await says(t, 'Play from'), await says(t, 'Play to')], ['audio/where.mp3', '1:05.2', '1:09'], 'and opened again the form says them');
});
page('a picture for a document not saved yet', at('a document not saved yet'), async t => {
  await opens(t, 'Embedded vocabulary flashcard');
  await hand(t, 'Front image path', 'images', 'cat.png', PICTURE);
  t.eq([await toast(t), await says(t, 'Front image path')], ['Could not upload the picture: Save the document first', ''], 'it is said that the document is to be saved first');
});
page('the pictures and recordings of a card', at('the names of recordings', {refusals: [/\/(images|audio)\?/]}), async t => {
  await opens(t, 'Embedded vocabulary flashcard');
  const IMAGES = '.png,.jpg,.jpeg,.webp,.gif,.heic,.heif,.svg,.pdf';
  t.eq(await t.see(() => [...document.querySelectorAll('.ex-form-modal input[type=file]')].map(x => [x.accept, x.getClientRects().length])), [IMAGES, IMAGES, t.notes.accept, t.notes.accept].map(a => [a, 0]), 'each side takes a picture and a recording, of every kind Parseh reads');
  t.eq(await t.see(() => ({files: document.querySelectorAll('.ex-form-modal .ex-upload').length, play: document.querySelectorAll('.ex-form-modal .ex-audio-play').length})), {files: 4, play: 2}, 'with an Upload each, and a ▶ on the recordings');
  const js = await t.see(n => ({files: n.files.map(([f]) => [f, AUDIO_NAME_RE.test(f)]), paths: n.paths.map(([p]) => { const m = {subtype: 'flashcard', cardType: 'vocab', fields: {target: 'x', 'front-audio': p}, rows: []}; try { validateExercise(m, definitionFor(m)); return [p, true]; } catch (e) { return [p, e.message !== 'front-audio must name a file under audio/ (e.g. audio/word.mp3)']; } })}), t.notes);
  t.eq(js.files, t.notes.files, 'the page and the server know the same names for recordings');
  t.eq(js.paths, t.notes.paths, 'and take the same paths for one');
  await field(t, 'Front recording path');
  await t.press('.ex-author-field:has(#the-field) .ex-audio-play');
  t.eq(await toast(t), 'No recording named yet', '▶ with none named says so');
  t.eq(await t.count('.ex-author-field:has(#the-field) details'), 0, 'a recording has no size or colour of a text to set');
  await hand(t, 'Front recording path', 'audio', 'word.mp3', RECORDING);
  await hand(t, 'Front image path', 'images', 'cat.png', PICTURE);
  await hand(t, 'Back image path', 'images', 'cat.svg', SVG);
  await hand(t, 'Back recording path', 'audio', 'broken.mp3', NONE);
  t.has(await toast(t), /^Could not upload the recording: ./, 'a file that is no recording is refused, with the reason');
  t.eq([await says(t, 'Front recording path'), await says(t, 'Front image path'), await says(t, 'Back image path'), await says(t, 'Back recording path')], ['audio/word.mp3', 'images/cat.png', 'images/cat.svg', ''], 'what was uploaded is in its fields, and what was refused in none');
  await write(t, 'Word or expression', '[کتاب]{tl}');
  await write(t, 'Back recording path', 'sounds/word.mp3');
  await t.press(SAVE);
  t.eq(await toast(t), 'back-audio must name a file under audio/ (e.g. audio/word.mp3)', 'a path elsewhere is refused');
  await write(t, 'Back recording path', '');
  await t.press(SAVE);
  t.has(await source(t), '\nfront-audio: audio/word.mp3\n', 'saved, the card has its recording');
  t.lacks(await source(t), /-(audio|image)-(size|shade)/, 'and nothing of a text\'s size or colour for it');
});
page('an opposites card', at('a document'), async t => {
  await opens(t, 'Embedded opposites flashcard');
  t.eq([await says(t, 'Front recording path'), await says(t, 'Back recording path')], ['', ''], 'it takes a recording for each side too');
});
page('a card written in Markdown', at('a document'), async t => {
  await opens(t, 'Embedded Jolly flashcard');
  t.eq(await t.see(() => [...document.querySelectorAll('.ex-form-modal .ex-author-field:has(> textarea.ex-jolly-text)')].map(x => [x.querySelector(':scope > span').textContent, x.querySelector(':scope > small').textContent, x.querySelectorAll('.ex-insert-image').length, x.querySelectorAll('.ex-insert-audio').length])),
    ['Front — primary text', 'Front — secondary text', 'Back — primary text', 'Back — secondary text'].map(l => [l, 'Any studio markdown: paragraphs, lists, tables, > boxes, images, recordings', 1, 1]), 'its four fields take any Markdown, each with Image… and Recording…');
  const F = 'Front — primary text', cursor = async at => t.see(([s, at]) => { const x = document.querySelector(s), i = at < 0 ? x.value.length : at; x.setSelectionRange(i, i); }, [await field(t, F), at]);
  await write(t, F, '### سلام\nsaid on arriving');
  await cursor('### سلام'.length);
  await hand(t, F, 'audio', 'word.mp3', RECORDING);
  t.eq(await says(t, F), '### سلام\n![](audio/word.mp3)\nsaid on arriving', 'Recording… puts it in at the cursor, on a line of its own');
  await cursor(-1);
  await hand(t, F, 'images', 'cat.png', PICTURE);
  const front = '### سلام\n![](audio/word.mp3)\nsaid on arriving\n![](images/cat.png)', back = '- hello\n    - hi there\n\n| a | b |\n|---|---|\n| 1 | 2 |';
  t.eq(await says(t, F), front, 'and Image… a picture');
  await t.press(SAVE);
  t.eq([await toast(t), await t.count(FORM)], ['Fill in at least one field on the back', 1], 'a card with an empty back is refused, and the form stays');
  await write(t, 'Back — secondary text', back);
  await t.press(SAVE);
  t.eq(await t.count(FORM), 0, 'one field a side is enough');
  await again(t, 0, '[data-card-type="jolly"]');
  t.eq([await says(t, F), await says(t, 'Front — secondary text'), await says(t, 'Back — primary text'), await says(t, 'Back — secondary text')], [front, '', '', back], 'opened again, both are as they were written');
  await sound(t);
});
page('a card\'s Markdown, read by the form as Parseh reads it', at('a document'), async t => {
  for (const [name, card] of Object.entries(t.notes.cards)) {
    const what = name === 'blocks' ? 'written with |' : 'simply gone on writing', [raw, errors] = t.notes.read[name];
    const f = await t.see(text => { const fields = {...parseExerciseSource(text).fields}, {model, def} = prepareExerciseModel(parseExerciseSource(text)), out = exerciseSource(model, def); return {fields, out, again: {...parseExerciseSource(out).fields}}; }, card);
    const keys = Object.keys(raw).filter(k => /^(front|back)-/.test(k));
    t.eq([errors, keys.length > 1], [[], true], `a card ${what}: Parseh reads it with nothing to say about it`);
    t.eq(keys.map(k => f.fields[k]), keys.map(k => raw[k]), `a card ${what}: the form has the same words in the same fields`);
    t.eq(keys.map(k => f.again[k]), keys.map(k => raw[k]), `a card ${what}: and has them still after it wrote them`);
    const draw = async card => { const h = (await t.post('/studio/api/preview', {markdown: '---\ntitle: t\ntarget: fa\n---\n\n' + card})).doc.html; return h.slice(h.indexOf('<div class="ex-flashcard'), h.indexOf('<small class="ex-card-hint">')); };
    const was = await draw(card);
    t.eq(await draw(f.out), was, `a card ${what}: and the card is drawn the same`);
    t.has(was, name === 'blocks' ? '<ul><li>said on arriving</li><li>answered<ul><li>nested once' : '<table', `a card ${what}: ${name === 'blocks' ? 'a list in a list is one' : 'its table is a table'}`);
  }
});

/* ---------------- in a deck */
page('an exercise written into a deck', at('a deck'), async t => {
  await t.press('#btn-add-exercise');
  await pressNamed(t, '.ex-type strong', 'Odd one out');
  t.eq(await t.text(FORM + ' h3'), 'Add Odd one out', 'the same form opens');
  const all = await t.see(() => [...document.querySelectorAll('.ex-form-modal .ex-form-row textarea')].length);
  for (let i = 0; i < all; i++) await write(t, `Choice ${i + 1}`, 'word ' + (i + 1));
  t.has(await t.text('.ex-form-preview'), 'word 1', 'the deck draws it as it is written');
  t.eq(await t.see(() => [document.querySelectorAll('.ex-form-preview .ex-to-deck').length, document.querySelector('.ex-form-preview').children.length]), [0, 1], 'the exercise alone, with no button of a page\'s');
  const lost = t.holdAnswer(/POST .*\/items$/, {lose: 'before'});
  await t.press(SAVE);
  t.eq([await t.count(FORM), (await toast(t)).length > 0], [1, true], 'an exercise that did not reach the deck: it is said, and the form stays with it');
  await lost.go();
  const slow = t.holdAnswer(/POST .*\/items$/);
  await t.press(SAVE, {settle: false});
  await t.see(() => document.querySelector('.ex-form-modal [data-x=save]').click());
  await t.drawn();
  await slow.go();
  t.eq([await t.count(FORM), (await t.get('/exercises/api/decks/' + t.notes.deck)).items.map(i => i.subtype)], [0, ['single-choice', 'odd-one-out']], 'saved, and pressed twice, it is in the deck once, and the form is gone');
});
page('two pictures of one name in a deck', at('a deck'), async t => {
  await t.press('#btn-add-exercise');
  await pressNamed(t, '.ex-type strong', 'Embedded vocabulary flashcard');
  await hand(t, 'Front image path', 'images', 'cat.svg', SVG);
  await hand(t, 'Back image path', 'images', 'cat.svg', Buffer.from(String(SVG).replace('rect', 'rect x="1"')));
  const [a, b] = [await says(t, 'Front image path'), await says(t, 'Back image path')];
  t.eq([a, b !== a && /^images\/cat.*\.svg$/.test(b)], ['images/cat.svg', true], 'the second is kept under a name of its own, and the field has that name');
});
