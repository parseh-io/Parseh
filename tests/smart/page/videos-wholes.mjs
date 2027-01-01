// SPDX-License-Identifier: GPL-3.0-or-later
/* THE MOVE CARD SAYS WHAT A BOUNDARY WOULD PART (a0.8.11): an expression the dictionary knows, a name of the video's own list, a word where
   no spaces are written; and the move can still be made.  Scenes: scenes/videos-wholes.py. */
import { page } from '../stage.mjs';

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
