// SPDX-License-Identifier: GPL-3.0-or-later
/* THE SENTENCE OF AN EXERCISE (lib/words.js) AND THE HELP AFTER THE ANSWER (lib/wordsafter.js): the sentence, the question and the
   translation each by itself, a word of the sentence opened, copied, read by a machine here or on a linked computer; the
   types of exercise; recall.  The entry of a word and what a job carries: tests/test_words_after.py. */
import { page } from '../stage.mjs';
import { current, learnt } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-after/' + scene, form, open: true, refusals: [/\/mt\/synonyms/]});
const S = '#study-stage ', SENT = S + '[data-wd-sentence]', CLOUD = '[data-wd-cloud]', CHECK = '#btn-check', RESULT = '#study-result', LIVE = '[data-wd-live-line]';
const said = async t => (await t.text(RESULT)).trim();
const flat = async (t, s) => (await t.text(s)).replace(/\s+/g, ' ').trim();
const block = (t, s) => t.see(s => { const e = document.querySelector('#study-stage .exercise ' + s); return e && [e.lang, e.dir, e.textContent.replace(/\s+/g, ' ').trim()]; }, s);
const cue = t => t.see(() => { const e = document.querySelector('#study-stage .exercise').querySelector('[data-wd-gloss],[data-wd-cue]'), b = document.querySelector('#study-stage [data-wd-sentence]'); return e && [e.lang, e.dir, e.textContent.replace(/\s+/g, ' ').trim(), !!b && (b.contains(e) || e.contains(b))]; });
const wrong = async (t, f) => {
  if (f === 5) await t.press(S + '.ex-option[data-correct="0"]');
  else if (f === 2) await t.fill(S + '.ex-typed-input', 'zzz');
  else if (f === 4) await t.fill(S + '.ex-translate-input', 'zzz');
  await t.press(CHECK);
};
// one word of the sentence, pressed
const word = async (t, w) => { await t.see(([s, w]) => { document.querySelectorAll('[data-here]').forEach(e => e.removeAttribute('data-here')); const e = [...document.querySelectorAll(s + ' .wd-w')].find(e => e.textContent === w); if (!e) throw Error('no word ' + w); e.setAttribute('data-here', ''); }, [SENT, w]); await t.press('[data-here]'); };
const entry = async t => [await t.text(CLOUD + ' .wd-cloud-word'), await t.text(CLOUD + ' .wd-cloud-means li')];
const LANG = {fa: [['fa', 'rtl'], /[؀-ۿ]/], it: [['it', 'ltr'], /\b(il|la|cane|dorme|banca|cani)\b/i], en: [['en', 'ltr'], /\b(dog|sleeps|sofa)\b/]};

for (const [pair, f, form] of [['it-en', 5, 'desk'], ['it-en', 5, 'mobile'], ['it-en', 1, 'desk'], ['it-en', 2, 'mobile'], ['it-en', 3, 'desk'], ['it-en', 4, 'desk'], ['fa-en', 5, 'mobile'], ['fa-en', 1, 'desk'], ['fa-en', 2, 'desk'], ['en-fa', 5, 'desk'], ['en-fa', 1, 'mobile']])
  page(`after: the sentence and its translation, ${pair} ${f}, ${form}`, at(`${pair} ${f}`, form), async t => {
    const n = `${pair}, type ${f}: `, [code, gloss] = pair.split('-'), r = await current(t), [look, words] = LANG[code], tr = r.translation, open = [1, 2, 5].includes(f), ask = await t.text(S + '.ex-prompt');
    t.eq([r.form, tr.lang, tr.dir], [f, ...LANG[gloss][0]], n + 'the exercise has the translation a person wrote');
    const b = await block(t, '[data-wd-sentence]');
    if (open) t.eq([b.slice(0, 2), b[2].includes(r.sentence_view.text.split(' ').at(-1))], [look, true], n + 'the sentence stands by itself, in its language and direction');
    else t.eq(b, null, n + 'the sentence is the answer: it is not in the page yet');
    t.eq([words.test(ask), ask.includes(tr.text.slice(0, 12))], [false, false], n + 'the question has no word of the language learned, nor the translation');
    if (f === 5) t.eq(await t.see(x => document.documentElement.innerHTML.includes(x), tr.text), false, n + 'the translation is nowhere in the page before the answer');
    else t.eq(await cue(t), [tr.lang, tr.dir, tr.text, false], n + 'the translation is what is asked from, by itself, in its language and direction');
    await wrong(t, f);
    if (f === 5) {
      t.eq([...await block(t, '[data-wd-translation]'), await t.shown(S + '[data-wd-translation]')], [tr.lang, tr.dir, tr.text, true], n + 'after the answer the translation is shown, whole');
      t.eq(await t.see(() => document.querySelector('#study-stage [data-wd-translation]').matches('.ex-explanation')), true, n + 'where a deck puts its explanation');
    } else t.eq([await t.count(S + '[data-wd-translation]'), (await cue(t))[2]], [0, tr.text], n + 'after the answer it stays where it was, and is not shown twice');
    if (!open) t.eq([await block(t, '[data-wd-sentence]'), await t.texts(SENT + ' .wd-asked')], [[...look, r.sentence_view.text], r.sentence_view.marks.map(m => r.sentence_view.text.slice(m[0], m[0] + m[1]))], n + 'and the sentence is shown, the word asked marked');
    if (f !== 4) t.eq(await t.see(() => { const a = document.querySelector('#study-result [data-wd-answer]'); return [a.lang, a.dir]; }), LANG[r.judge_lang][0], n + 'the right answer is said in its language and direction');
  });
page('after: a sentence nobody has translated', at('no translation'), async t => {
  const r = await current(t), c = await cue(t);
  t.eq([r.translation, c.slice(0, 2), c[2].includes('finestra')], [null, ['it', 'ltr'], true], 'the word\'s meaning is asked from, in its language');
  t.eq((await t.text(S + '.ex-prompt')).includes('finestra'), false, 'and stands apart from the question');
  await wrong(t, r.form);
  t.eq(await t.count(S + '[data-wd-translation]'), 0, 'after the answer no translation is made up');
});

/* ---------------- a word of the sentence, and the copies */
const copies = t => t.see(() => { window.__copied = []; Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: x => { window.__copied.push(x); return Promise.resolve(); }}}); });
const copied = async (t, b, want, name) => { await t.press(S + b); t.eq(await t.see(() => window.__copied.at(-1)), want, name); };
const clear = 'rgba(0, 0, 0, 0)', back = (t, s) => t.see(s => getComputedStyle(document.querySelector(s)).backgroundColor, s);
page('after: a word of a Persian sentence', at('fa-en 5', 'mobile'), async t => {
  const r = await current(t), ASKED = SENT + ' .seg-colour';
  await copies(t);
  await word(t, 'خانه');
  t.eq([await entry(t), await t.see(s => document.querySelector(s).dir, CLOUD + ' .wd-cloud-word')], [['خانه', 'a word'], 'rtl'], 'a tap on a word opens its entry, the word right to left');
  t.eq([await back(t, SENT + ' .fa'), await t.see(() => String(getSelection()))], [clear, ''], 'the sentence is neither lit nor selected');
  await t.press(S + '.ex-kicker');
  t.eq(await t.count(CLOUD), 0, 'a tap elsewhere closes it');
  await t.press(ASKED);
  t.eq([await t.count(CLOUD + ' [data-wd-entry]'), await t.text(CLOUD + ' [data-wd-cloud-closed]')], [0, 'This is the word the exercise asks: it opens after the answer.'], 'the word asked does not open before the answer, and says so');
  t.eq((await t.post('/words/api/look', {code: 'fa', gloss: 'en', text: 'سگ', closed: 'سگ'})).state, 'closed', 'nor does the server give it');
  await t.key('Escape');
  await copied(t, '[data-wd-copy]', r.sentence_view.text, 'Copy the sentence copies it as it is shown');
  await t.press(S + '.ex-option[data-correct="1"]');
  await t.press(CHECK);
  t.has(await said(t), /^Right\. /, 'the taps do not count as a hint');
  t.eq([await t.shown(S + '[data-wd-translation]'), await t.text(S + '[data-wd-translation]')], [true, r.translation.text], 'answered right, the translation is in view too');
  await t.press(ASKED);
  t.eq(await entry(t), ['سگ', 'dog'], 'after the answer the word asked opens');
  await t.key('Escape');
  await copied(t, '[data-wd-copy-tr]', r.translation.text, 'Copy the translation');
});
page('after: a word of a sentence with a hole', at('it-en 1'), async t => {
  await copies(t);
  await t.see(s => [...document.querySelectorAll(s + ' .wd-w')].find(e => e.textContent === 'sul').id = 'sul', SENT);
  await t.over('#sul');
  t.eq([await back(t, SENT + ' .fa') === clear, await back(t, '#sul') === clear], [true, false], 'the pointer lights the word it is on, not the sentence');
  for (const [w, e, what] of [['sul', ['su', 'on'], 'a short word the pack leaves out'], ['dorme', ['dormire', 'to sleep'], 'a form, under its dictionary word'], ['rosso', ['rosso', 'red'], 'a word of the dictionary']]) {
    await t.key('Escape');
    await word(t, w);
    t.eq(await entry(t), e, `${w} opens: ${what}`);
  }
  t.eq(await t.text(CLOUD + ' [data-wd-cloud-add]'), 'Add to my words…', 'its entry offers to add it');
  await t.press(CLOUD + ' [data-wd-cloud-add]');
  t.eq([await t.see(() => document.querySelector('.wd-sheet [data-add-q]').value), await t.count('.wd-sheet [data-add-found] .wd-chip, .wd-sheet [data-add-found] [data-add-go]') > 0], ['rosso', true], 'and Add a word opens on it, looked up');
  await t.key('Escape');
  t.eq(await t.count(SENT + ' .ex-blank.wd-w'), 0, 'the hole opens nothing before the answer');
  await copied(t, '[data-wd-copy]', 'Il ___ dorme sul divano rosso.', 'Copy the sentence leaves the hole');
  await wrong(t, 1);
  await copied(t, '[data-wd-copy]', 'Il cane dorme sul divano rosso.', 'after the answer it copies it whole');
  await word(t, 'rosso');
  t.eq(await entry(t), ['rosso', 'red'], 'the words still open');
  await t.key('Escape');
  await t.press(SENT + ' .ex-blank');
  t.eq((await entry(t))[0], 'cane', 'and the hole opens the word asked');
  t.eq(await t.see(s => { const b = document.querySelector(s); return b.inert || !!b.closest('[inert]'); }, S + '.ex-bank'), true, 'the words to choose from stay locked');
});
page('after: the copies of a full sentence, and a word nothing knows', at('it-en 4'), async t => {
  const r = await current(t), COPY = S + '[data-wd-copyrow] button';
  await copies(t);
  t.eq(await t.texts(COPY), [], 'nothing to copy before the answer: the sentence is the answer');
  await wrong(t, 4);
  t.eq(await t.texts(COPY), ['Copy the sentence', 'Copy the translation'], 'and both after it');
  await copied(t, '[data-wd-copy]', r.sentence_view.text, 'the sentence is copied whole');
  const none = [];
  for (const w of await t.texts(SENT + ' .wd-w')) if (!none.length) { await t.key('Escape'); await word(t, w); if (await t.count(CLOUD + ' [data-wd-cloud-none]')) none.push(await t.text(CLOUD + ' [data-wd-cloud-none]')); }
  t.eq(none, ['Neither the practice pack nor the dictionary knows this word.'], 'a word that nothing knows says so');
});
page('after: a word inside a Japanese sentence', at('ja-en 5', 'mobile'), async t => {
  await word(t, 'は');
  t.eq((await entry(t))[1], 'topic marker', 'は is a word by itself, and opens');
});

const ASKS = a => /\/words\/api\/(dict|live-)|\/mt\/api\/translate/.test(a.path);
/* ---------------- the help after the answer: the readers' dictionary, a sentence read by a machine */
for (const [f, form, scene] of [[5, 'desk', 'it-en 5'], [1, 'mobile', 'it-en 1'], [2, 'desk', 'it-en 2'], [5, 'phone', 'app/it-en 5']])
  page(`after: helped as in a reader, type ${f}, ${form}`, at(scene, form), async t => {
    const n = `type ${f}, ${form}: `, h = t.holdAnswer(/\/words\/api\/(dict|live-)|\/mt\/api\/translate/), place = form === 'phone' ? 'device' : 'computer';
    t.eq(t.asked.filter(ASKS).map(a => a.path), [], n + 'opened: neither the dictionary\'s door, nor a translator, nor a job is asked');
    await word(t, 'dorme');
    t.eq([await t.count('[data-wd-live]'), await t.count(CLOUD + ' [data-wd-entry]') > 0, await t.count(CLOUD + ' [data-wd-dict], ' + CLOUD + ' [data-wd-pairs]'), h.seen], [0, true, 0, 0], n + 'before the answer a word has its short entry only, and neither the dictionary\'s door nor a translator is asked');
    await t.key('Escape');
    await h.go();
    await wrong(t, f);
    t.eq(await t.texts('[data-wd-live-go]'), [`Translate it on this ${place}`], n + 'after it the sentence can be translated here, and nowhere else');
    if (form !== 'desk') t.ok((await t.box('[data-wd-live-go]')).h >= 48, n + 'the button is as high as a finger', await t.box('[data-wd-live-go]'));
    await t.press('[data-wd-live-go="here"]');
    t.eq([await t.text(LIVE + ' bdi'), await t.text(LIVE + ' .wd-machine-tag'), await t.text(LIVE + ' [data-wd-live-by]'), await t.text(LIVE + ' [data-wd-live-warn]')],
      ['THE FIXED LINE OF THE MADE-UP TRANSLATOR', 'A machine’s reading', `Made by The made-up translator of the tests on this ${place}, when you asked.`, "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY."], n + 'its line says that a machine made it, which, where, and how far to trust it');
    await word(t, 'dorme');
    t.eq([await t.text(CLOUD + ' .wd-dict-head'), await t.text(CLOUD + ' [data-wd-dict] .wd-cloud-word'), await t.text(CLOUD + ' [data-wd-dict] .wd-cloud-means li')], ['The dictionary — not a gloss', 'dormire', 'to sleep'], n + 'dorme opens the dictionary, as in a reader');
    t.eq([(await t.texts(CLOUD + ' [data-wd-pair] .wd-pair-src')).sort(), await t.text(CLOUD + ' [data-wd-pairs-src]'), await t.count(CLOUD + ' [data-wd-cloud-add]')], [['Il bambino dorme già.', 'Il gatto dorme sul divano.'], 'Tatoeba (a fixture) · CC BY 2.0 FR', 1], n + 'with other sentences that have it, and where they are from');
    await t.key('Escape');
    await t.press(SENT + ' [data-wd-asked-open]');
    t.eq([await t.count(CLOUD + ' [data-wd-dict]'), await t.text(CLOUD + ' .wd-cloud-from')], [0, `From the practice pack on this ${place}.`], n + 'the word asked opens the pack\'s own entry');
    if (f !== 2) return;
    await t.key('Escape');
    await t.press('#btn-origin');
    await t.press('[data-bad]');
    const sent = JSON.stringify(t.asked.filter(a => a.path.includes('/words/api/block')));
    t.eq([sent.includes('dorme'), sent.includes('FIXED LINE')], [true, false], 'a sentence called bad is kept without the machine\'s line');
  });
page('after: answered right, it can be translated too', at('it-en 5'), async t => {
  await t.press(S + '.ex-option[data-correct="1"]');
  await t.press(CHECK);
  t.eq([/^Right/.test(await said(t)), await t.texts('[data-wd-live-go]')], [true, ['Translate it on this computer']], 'the same button as after a wrong one');
});
page('after: no translator here', at('no translator'), async t => {
  const NONE = '[data-wd-live-none]';
  await wrong(t, 5);
  t.eq([await t.text(NONE), await t.attr(NONE + ' a', 'href'), await t.count('[data-wd-live-go]')], ['No translator reads Persian into English on this computer: Settings → Reading help gets one.', '/settings/reading-help/', 0], 'no button, and the page says where to get one');
  await t.press('#btn-next');
  await wrong(t, (await current(t)).form);
  t.eq([/^(Not quite|One letter off)/.test(await said(t)), await t.count(NONE)], [true, 0], 'after the next answer it is not said again');
});
const PC = '[data-wd-live-go="pc"]', STATUS = '[data-wd-live-status]';
page('after: a linked computer reads it', at('app/a computer reads', 'phone'), async t => {
  t.eq([t.asked.filter(ASKS).map(a => a.path), await t.count('[data-wd-live]')], [[], 0], 'before the answer nothing is asked, and nothing offered');
  await wrong(t, 5);
  t.eq(await t.texts('[data-wd-live-go]'), ['Translate it on this device', 'Translate it on study-pc'], 'both places are offered, each by its name');
  t.ok((await t.box(PC)).h >= 48, 'each as high as a finger', await t.box(PC));
  await t.press(PC, {settle: false});
  await t.move(1000);
  t.eq(await t.count(LIVE), 0, 'a second later the computer is still at it');
  await t.move(3000);
  t.eq([await t.text(LIVE + ' bdi'), await t.text(LIVE + ' [data-wd-live-by]'), await t.text(LIVE + ' [data-wd-live-warn]'), await t.text(LIVE + ' .wd-machine-tag')], ['THE LINE OF STUDY-PC', 'Made by The computer\'s translator on study-pc, when you asked.', 'ITS OWN CAUTION.', 'A machine’s reading'], 'its line says that a machine made it, who made it, and on which computer');
  t.eq((await t.later('the jobs')).map(j => [j.kind, j.to, j.args]), [['translate', 'pc', {from: 'it', to: 'en'}]], 'one job, to that computer, and once read it keeps no sentence');
  await t.press('[data-wd-live-go="here"]');
  t.eq([await t.text(LIVE + ' bdi'), await t.text(LIVE + ' [data-wd-live-by]')], ['THE PAGE LINE OF THE MADE-UP TRANSLATOR', 'Made by The made-up translator that runs in the page on this device, when you asked.'], 'the device\'s own takes its place when it is asked');
});
page('after: a linked computer that accepts nothing', at('app/a computer accepts nothing', 'phone'), async t => {
  await wrong(t, 5);
  t.eq([await t.count(PC), await t.count('[data-wd-live-go="here"]')], [0, 1], 'only the device itself is offered');
  t.eq(await t.text('[data-wd-live-why]'), 'study-pc does not accept jobs: turn on “Accept jobs from paired devices” in its Settings → Devices, under Jobs.', 'and it says why, and what to do');
});
page('after: a linked computer that says nothing', at('app/a computer says nothing', 'phone'), async t => {
  await wrong(t, 5);
  await t.press(PC, {settle: false});
  await t.move(28000);
  t.eq([await t.count(LIVE), /did not answer/.test((await t.texts(STATUS)).join())], [0, false], 'after 28 seconds the page still waits');
  await t.move(4000);
  t.eq(await flat(t, STATUS), 'study-pc did not answer in 30 seconds: it may be off, asleep or out of reach of this device, so the job was taken back. Translate it on this device instead, if you like.', 'after 30 it stops, says so, and offers the device');
  t.eq([(await t.later('the jobs')).map(j => j.off), await t.see(() => document.querySelector('[data-wd-live-go="here"]').disabled)], [[true], false], 'the job is taken back');
});

/* ---------------- the types of exercise, and recall */
const state = (t, p = 'it-en') => t.get('/words/api/state?code=' + p.replace('-', '&gloss=')).then(d => d.settings);
const T = id => `[data-wd-types] [data-type="${id}"] input`;
for (const form of ['desk', 'mobile'])
  page('after: the types of exercise, ' + form, at('types', form), async t => {
    const FIVE = ['word', 'word_meaning', 'picture_word', 'picture_choice', 'picture_name'];
    await t.press('[data-wd-types] > summary');
    const r = await t.see(() => [...document.querySelectorAll('[data-wd-types] [data-type]')].map(l => ({id: l.dataset.type, on: l.querySelector('input').checked, says: !!l.querySelector('b').textContent && !!l.querySelector('small').textContent, h: l.getBoundingClientRect().height})));
    t.eq([r.map(x => x.id), r.filter(x => !x.on).map(x => x.id)], [['meaning', 'bank', 'typed', 'build', 'whole', ...FIVE, 'match', 'match_pictures'], ['build']], form + ': a box for each type, all ticked but Build the sentence');
    t.eq(r.filter(x => !x.says || x.h < 44).map(x => x.id), [], form + ': each says what it is, and is as high as a finger');
    t.eq(await t.count('.wd-settings [data-setting="build_sentence"], .wd-settings [data-setting="full_sentence"]'), 0, form + ': a type is chosen here only');
    for (const id of FIVE) await t.press(T(id));
    const w = await t.post('/words/api/types-check', {code: 'it', gloss: 'en', off: ['build', ...FIVE]});
    t.eq([w.left_out > 0, (await flat(t, '[data-wd-types-says]')).startsWith(`This leaves out ${w.left_out} word`), (await flat(t, '[data-wd-types-says]')).includes(` of ${w.of}`), (await state(t)).types_off], [true, true, true, []], form + ': it says how many words the choice leaves out before it is kept');
    await t.press('[data-wd-types-save]');
    t.eq([(await state(t)).types_off, (await state(t, 'fa-en')).types_off], [FIVE, []], form + ': Keep this choice keeps it, for this pair');
    for (const id of ['meaning', 'bank', 'whole', 'match', 'match_pictures']) if (await t.see(s => document.querySelector(s).checked, T(id))) await t.press(T(id));
    t.eq([await t.see(s => [document.querySelector(s).disabled, document.querySelector(s).checked], T('typed')), await t.text('[data-wd-types-last]'), await t.shown('[data-wd-types-last]')], [[true, true], 'One type stays ticked: with none, no word could be asked.', true], form + ': the last one cannot be taken off, and it says why');
    await t.press('[data-wd-types-undo]');
    t.eq([await t.count('[data-wd-types] [data-type] input:checked'), await t.shown('[data-wd-types-last]')], [6, false], form + ': Put it back puts back what was kept');
  });
page('after: only typing ticked', at('only typed'), async t => {
  const got = [];
  for (let i = 0; i < 4; i++) { got.push((await current(t)).form); await t.press('#btn-skip'); }
  t.eq(got, [2, 2, 2, 2], 'every new word is typed in its sentence');
});
page('after: a pair practised as recall', at('recall, its pair'), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('[data-wd-practice] [data-practice]')].map(l => [l.dataset.practice, l.querySelector('input').checked, !!l.querySelector('small').textContent])), [['door', true, true], ['recall', false, true]], 'a pair is practised in the usual way until recall is chosen; each says what it is');
  t.eq(await t.texts('[data-wd-reach] li'), ['Level 1: 2 of 5 words cannot be practised for recall: no translated sentence.'], 'it says how much of a level recall reaches');
  await t.press('[data-practice="recall"] input');
  t.eq([(await state(t, 'en-it')).practice, (await state(t)).practice, await t.count('[data-wd-types-recall]')], ['recall', 'door', 1], 'chosen, it is kept for this pair, and the types say that recall has its own');
  await t.open('/words/en-it/study');
  const r = await current(t);
  t.eq([r.form, ['run', 'table', 'water'].includes(r.unit), await t.shown(S + '[data-wd-gloss]')], [2, true, true], 'a new word is typed in its sentence, from the translation');
});
for (const [form, scene, typed, found, says] of [['desk', 'recall', 'Yesterday she ran home.', 'yes', 'The word is in what you wrote: “ran”.'], ['mobile', 'recall', 'She jogs to school.', 'no', '“run” is not in what you wrote, in any of its forms.'], ['phone', 'app/recall', '', 'none', 'Nothing typed: compare the sentence you thought of.']])
  page('after: a sentence recalled, ' + form, at(scene, form), async t => {
    const r = await current(t), F = S + 'textarea', tr = (await t.text(S + '[data-wd-gloss]')).trim();
    t.eq([r.form, r.direction, r.label, tr], [9, 'production', 'Recall the sentence', r.translation.text], form + ': the translation is shown, the sentence is to be recalled');
    t.eq([(await t.see(() => document.querySelector('#study-stage').innerText)).includes(r.answer), await t.text(CHECK), await t.count(S + '.ex-translate-check')], [false, 'Show the answer', 0], form + ': the sentence is not on the page, and nothing would judge it');
    if (typed) await t.fill(F, typed);
    await t.press(CHECK);
    t.eq([await t.attr('[data-wd-found]', 'data-wd-found'), await t.text('[data-wd-found]')], [found, says], form + ': the answer says whether the word is in what was typed');
    const [a, l] = r.sentence_view.marks[0];
    t.eq([await t.text(SENT + ' .wd-asked'), await t.shown('#rating-bar [data-rating="good"]'), /Right\./.test((await t.texts(RESULT)).join())], [r.sentence_view.text.substr(a, l), true, false], form + ': the sentence is shown, its word marked, and the person rates it');
    if (typed) t.eq(await t.see(s => document.querySelector(s).value, F), typed, form + ': what was typed stays beside it');
    await t.press('#rating-bar [data-rating="good"]');
    const w = (await learnt(t, 'en-it', 'run')).history.at(-1);
    t.eq([w.form, w.rating], [9, 'good'], form + ': and the word comes back by that rating');
  });
page('after: a sentence recalled from Persian', at('recall en-fa', 'mobile'), async t => {
  t.eq(await t.see(() => { const e = document.querySelector('#study-stage [data-wd-gloss]'); return [e.lang, e.dir]; }), ['fa', 'rtl'], 'what is asked from is written right to left');
});

/* ---------------- on a device */
page('after: the study page of a device', at('app/it-en 1', 'phone'), async t => {
  t.ok(await t.see(async () => { ParsehPage.setInsets({top: 0, right: 0, bottom: 30, left: 0}); return innerHeight - document.querySelector('#btn-check').getBoundingClientRect().bottom; }) >= 30, 'the answer bar stands above the device\'s own bar');
  await word(t, 'sul');
  t.eq([await entry(t), await t.text(CLOUD + ' .wd-cloud-from')], [['su', 'on'], 'From the dictionary on this device.'], 'a word opens from what the device has');
  await t.see(() => { window.__same = 1; });
  await t.back();
  t.eq([await t.count(CLOUD), await t.see(() => [location.pathname, window.__same])], [0, ['/words/it-en/study', 1]], 'Android\'s back closes it, and the exercise stays, not loaded again');
  await copies(t);
  await copied(t, '[data-wd-copy]', 'Il ___ dorme sul divano rosso.', 'Copy the sentence works there too, with its hole');
  await t.turn('tablet-sideways');
  await t.settle();
  t.eq(await t.see(() => { const b = [...document.querySelectorAll('.dk-answerbar .btn')].filter(b => b.getClientRects().length); return [b.length > 0, b.filter(b => b.scrollWidth > b.clientWidth + 1).map(b => b.textContent.trim())]; }), [true, []], 'held sideways, every button of the bar holds its words');
});
