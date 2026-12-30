// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STUDY PAGE KEEPS THE ANSWER TO ITSELF UNTIL IT IS GIVEN, AND JUDGES IT FAIRLY (lib/words.js): the picture and the credit that would tell it, an
   accent missed, a gap another word fills, a word of 126 answers, an answer that cannot be marked, the other words that fit. */
import { page } from '../stage.mjs';
import { current, learnt } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk', more) => ({scene: 'words-fixes/' + scene, form, open: true, ...more});
const S = '#study-stage ', FOOT = S + '.footnotes', CHECK = '#btn-check', RESULT = '#study-result', IN = S + 'input', RATE = k => `[data-wd-self-rate="${k}"]`;
const said = async t => (await t.text(RESULT)).trim();
const last = async (t, key) => (await learnt(t, 'es-en', key)).history.at(-1);
const answers = async (t, w) => { await t.fill(IN, w); await t.press(CHECK); };

page('fixes: a picture waits for the answer', at('meaning'), async t => {
  const PIC = '[data-wd-after-picture] img';
  t.eq((await current(t)).after.picture, 2317, 'the word has a picture');
  t.eq([await t.count(S + 'img[src*="/arasaac/"]'), await t.count(PIC), (await t.text(FOOT)).includes('Pictogram 2317')], [0, 0, false], 'which is neither shown nor credited before the answer');
  await t.press(S + '.ex-option');
  await t.press(CHECK);
  t.eq([await t.see(s => { const p = document.querySelector(s); return [p.getAttribute('src'), p.complete && p.naturalWidth > 1]; }, PIC), (await t.text(FOOT)).includes('Pictogram 2317')], [['/studio/arasaac/2317.png', true], true], 'after it the picture is there, and credited');
  const p = await t.box(PIC), r = await t.box(RESULT);
  t.ok(p.top >= r.bottom - 1, 'under the verdict', [p, r]);
});
page('fixes: a credit that names the word waits too', at('bank'), async t => {
  t.eq([/Wiktionary/.test(await t.text(FOOT)), /tilo/.test(await t.text(FOOT))], [true, false], 'before the answer it names Wiktionary, not the entry');
  await t.press(CHECK);
  t.eq([/Wiktionary, tilo/.test(await t.text(FOOT)), await t.count(FOOT)], [true, 1], 'after it, the entry, in the same line');
});
page('fixes: a gap another word may fill', at('typed'), async t => {
  t.eq((await current(t)).self_rate, 'gap', 'a typed gap is one the person may overrule');
  await answers(t, 'zzzz');
  t.has(await said(t), 'Not quite', 'missed: not quite');
  t.has(await t.text(RATE('gap')), /gap.*“I was right”/s, 'and it says when I was right applies');
  t.eq(await t.text('#btn-override'), 'I was right', 'which is offered');
  await t.press('#btn-override');
  t.eq([/Counted as right/.test(await said(t)), await t.count(RATE('gap'))], [true, 1], 'pressed, it is counted as right, and the line stays');
  await t.press('#btn-next');
  t.eq(await t.count('[data-wd-self-rate]'), 0, 'until the next exercise');
});
page('fixes: right but for an accent', at('typed'), async t => {
  await answers(t, 'mamá');
  t.has(await said(t), /^Right — mind the spelling\./, 'it is right, with a word on the spelling');
  t.eq([await t.text(RESULT + ' [data-wd-answer]'), await t.see(s => document.querySelector(s).classList.contains('ok'), RESULT)], ['mama', true], 'the word as it is written, in the colour of a right answer');
  t.eq((await last(t, 'mama')).result, 'right', 'and it is kept as right');
});
page('fixes: a sentence built in another order', at('build'), async t => {
  t.eq((await current(t)).self_rate, 'order', 'a sentence to build is one the person may overrule');
  await t.press(CHECK);
  t.has(await said(t), 'Not quite', 'missed: not quite');
  t.has(await t.text(RATE('order')), /order.*“I was right”/s, 'and it says that another order may be right too');
});
page('fixes: a word with 126 right answers', at('word'), async t => {
  t.ok((await current(t)).accept.length > 50, 'more answers than the door once took', (await current(t)).accept.length);
  await answers(t, 'rehablamos');
  t.eq([/^Right\./.test(await said(t)), await t.count('.wd-toast'), (await last(t, 'hablar')).result], [true, 0, 'right'], 'one of its forms is right, and kept as right');
});
page('fixes: an answer that cannot be marked', at('word', 'desk', {refusals: [/\/words\/api\/judge/, /status of 400/]}), async t => {
  await answers(t, 'hablo '.repeat(100));
  t.has(await said(t), 'could not be marked here: compare it with the answer, and say how well you knew it', 'it says so, and asks the person');
  t.eq([await t.count(RESULT + '[data-wd-unmarked]'), await t.text(RESULT + ' [data-wd-answer]'), await t.shown(CHECK)], [1, 'hablar', false], 'with the answer shown, and Check put away');
  t.eq((await t.texts('.wd-toast, ' + RESULT)).filter(x => /judge|accept|near/.test(x)), [], 'never in the door\'s own words');
  await t.press('#rating-bar [data-rating="good"]');
  t.has(await said(t), /^Good/, 'the person rates it');
  const h = await last(t, 'hablar');
  t.eq([h.result, h.rating], ['self', 'good'], 'and it is kept as they rated it');
});
const GO = '[data-wd-others-go]', LIST = '[data-wd-others-list]';
for (const [form, scene] of [['desk', 'typed'], ['phone', 'app/typed']])
  page('fixes: the other words that fit, ' + form, at(scene, form), async t => {
    const r = await current(t);
    t.eq(r.after.others.map(o => o.word).sort(), ['lumo', 'rizo'], form + ': two words have the same meaning');
    t.eq([await t.see(() => /rizo|lumo/.test(document.documentElement.outerHTML)), /rizo|lumo/.test(r.markdown || ''), await t.count('[data-wd-others]')], [false, false, 0], form + ': which are nowhere on the page before the answer');
    await t.press(await t.shown(S + '.ex-hint') ? S + '.ex-hint' : '#btn-hint');
    await answers(t, 'mama');
    t.eq([/^Right, after the hint/.test(await said(t)), await t.text(GO), await t.attr(GO, 'aria-expanded'), await t.count(LIST)], [true, 'Other words that fit', 'false', 0], form + ': after it a button offers them, closed');
    if (form === 'phone') t.ok((await t.box(GO)).h >= 47, form + ': as high as a finger', await t.box(GO));
    const kept = await last(t, 'mama');
    await t.press(GO);
    t.eq([(await t.texts(LIST + ' .wd-other-word')).sort(), /meaning 1/.test(await t.text(LIST + ' li'))], [['lumo', 'rizo'], true], form + ': opened, each stands with its meaning, the word asked left out');
    t.has(await t.text('[data-wd-others-said]'), 'Not every one suits every sentence', form + ': and what they are is said');
    t.eq([kept.result, await last(t, 'mama'), await t.sideways()], ['hint', kept, 0], form + ': opening them keeps the answer as it was given');
  });
page('fixes: another word of the same meaning typed', at('typed'), async t => {
  await answers(t, 'rizo');
  t.eq([/another word is wanted/.test(await said(t)), await t.count('[data-wd-others]')], [true, 0], 'another word is wanted, and nothing is told yet');
  await t.press('#btn-override');
  t.has(await said(t), 'Counted as right', 'I meant this one: counted as right');
  await t.press(GO);
  const mine = await t.texts(LIST + ' li:has([data-wd-other-mine])');
  t.eq([mine.length, /rizo/.test(mine[0])], [1, true], 'and in the list it is marked as the person\'s own');
});
