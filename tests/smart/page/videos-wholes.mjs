// SPDX-License-Identifier: GPL-3.0-or-later
/* global ParsehAsrReview */
/* THE MOVE CARD SAYS WHAT A BOUNDARY WOULD PART (a0.8.11): an expression the dictionary knows, a name of the video's own list, a word where
   no spaces are written; and the move can still be made.  And the names of the transcript check.  Scenes: scenes/videos-wholes.py. */
import { page } from '../stage.mjs';
import { ready } from '../scenes/review-hands.mjs';

const card = t => t.see(() => [...document.querySelectorAll('#rfpop .rfgo')].map(b => {
  const one = b.querySelector('.rfone');
  return [b.dataset.edge, b.disabled, one && !one.hidden ? one.textContent : ''];
}));
/* the word `n` of line `i` pressed, in the mode */
async function at(t, i, n) {
  await t.see(([i, n]) => {
    document.querySelectorAll('[data-here]').forEach(e => e.removeAttribute('data-here'));
    const line = document.querySelector(`.seg[data-i="${i}"]`);
    line.scrollIntoView({block: 'start', behavior: 'instant'});
    const words = line.querySelectorAll('.fa .wd');
    (words.length ? words : line.querySelectorAll('.fa .w'))[n].setAttribute('data-here', '');
  }, [i, n]);
  await t.settle();
  await t.press('[data-here]', {scroll: false});
  return card(t);
}
const says = one => `This parts “${one}”, which belongs together.`;

page('moving text: Spanish, an expression and a name', {scene: 'wholes/es', form: 'desk', open: true, refusals: [/\/api\/peaks/]}, async t => {          // (the film has no sound to draw)
  await t.press('#reflow');
  t.eq((await at(t, 0, 2))[0], ['end', false, says('de vez en cuando')], 'to end the line after «de» would part the expression: the card says so, and the choice can be pressed');
  t.eq((await at(t, 0, 1))[0][2], '', 'nor of ending the line before the expression');
  t.eq((await at(t, 1, 1))[1], ['start', false, says('Ana Belén')], 'to start a line at «Belén» would part the name the video’s own list has');
  t.eq((await at(t, 0, 3))[0][2], says('de vez en cuando'), 'the end of a phrase is no matter: the expression goes on in the next');
  const look = await t.see(() => { const e = document.querySelector('#rfpop .rfone:not([hidden])'); if (!e) return 'nothing'; const s = getComputedStyle(e), b = e.getBoundingClientRect(), p = document.querySelector('#rfpop').getBoundingClientRect(); return [s.color === getComputedStyle(document.body).color, b.left >= p.left && b.right <= p.right, e.querySelector('bdi').lang]; });
  t.eq(look, [true, true, 'es'], 'it is written in the ink of the text, inside the card, its words in their own language');
  await t.press('#rfpop .rfgo[data-edge="end"]');
  await t.settle();
  t.eq(await t.see(() => [...document.querySelectorAll('.seg')].map(s => [...s.querySelectorAll('.fa .w')].map(e => e.textContent.trim()).join(' '))), ['hoy salimos de vez', 'en cuando con Ana Belén hoy.'], 'pressed all the same, the text moves');
  t.eq((await at(t, 1, 4))[1][2], says('Ana Belén'), 'the lines drawn anew are asked about anew: a name of the video’s own list');
});

page('moving text: Persian, written to the left', {scene: 'wholes/fa', form: 'desk', open: true, dark: true}, async t => {
  await t.press('#reflow');
  t.eq((await at(t, 0, 1))[0], ['end', false, says('گفت و گو')], 'an expression of three words');
  t.eq(await t.see(() => { const b = document.querySelector('#rfpop .rfone:not([hidden]) bdi'); return b && [b.dir, b.lang]; }), ['rtl', 'fa'], 'its words run their own way in the English sentence');
  t.eq((await at(t, 1, 2))[1][2], says('سارا احمدی'), 'and a name, where a line would start inside it');
});

page('moving text: Chinese, no spaces', {scene: 'wholes/zh', form: 'desk', open: true}, async t => {
  await t.press('#reflow');
  const all = [await at(t, 0, 0), await at(t, 0, 1)].flat();
  t.eq(all.map(x => x[2]).filter(Boolean), [], 'the text moves by whole phrases there: none of these places is inside a word');
});

/* a transcript of six words: a name the dictionary lacks, the same one written otherwise, a word that is none */
const SHOW = () => {
  const STATE = {Canelli: {dictionary_state: 'name'}, Kanelli: {dictionary_state: 'missing', dictionary_miss: true, near_name: 'Canelli'}, vvino: {dictionary_state: 'missing', dictionary_miss: true}};
  const caption = 'Oggi Canelli parla con Kanelli, vvino', text = '0:00\n' + caption + '\n';
  let at = 0;
  const words = caption.split(' ').map((surface, i) => {
    const a = caption.indexOf(surface, at); at = a + surface.length;
    return {segment_id: 's0', word_id: 's0w' + i, text: surface, start: i, end: i + .5, asr_confidence: .95, low_asr_score: false, dictionary_miss: false, dictionary_state: 'found',
      alternatives_available: false, asr_alternatives: [], reviewable: true, span_start: 5 + a, span_end: 5 + at, ...STATE[surface.replace(/\W/g, '')]};
  });
  const nothing = () => {};
  ParsehAsrReview.mount(document.querySelector('#review'), {cancel: nothing, choose: nothing, select: nothing, use: nothing, save: () => Promise.resolve(), retry: nothing, external: () => new Promise(() => {})})
    .show({text, model: 'large-v3', review: {choice: null, evidence: {source_sha256: 'src', language: 'it', low_score_threshold: .5, segments: [{segment_id: 's0', start: 0, end: 7, text: caption, words}]}}}, 'review', {likelihood: null});
};
for (const form of ['desk', 'mobile'])
  page(`transcript check: names, ${form}`, {scene: 'speech-adding/installed', form, open: true, refusals: [/prompts\/list/]}, async t => {
    await ready(t);
    await t.see(SHOW);
    await t.settle();
    const marked = () => t.see(() => [...document.querySelectorAll('#review .asr-dictionary')].map(e => e.textContent.replace(/[^\p{L}]/gu, '')));
    t.eq(await marked(), ['Kanelli', 'vvino'], `${form}: the name is not marked; the one written otherwise and the word that is none are`);
    t.has(await t.text('#review'), '2 dictionary misses · 1 name the dictionary does not have (not listed)', `${form}: both are counted`);
    await t.press('#review [data-review-word=s0w1]');
    t.has(await t.text('#review .stt-review-details'), 'Read as a name', `${form}: pressed, the name says what it was taken for`);
    await t.press('#review [data-review-word=s0w4]');
    t.has(await t.text('#review .stt-review-details'), 'This transcript writes “Canelli” more often', `${form}: and the other which name it may be`);
  });
