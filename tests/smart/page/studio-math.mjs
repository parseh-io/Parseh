// SPDX-License-Identifier: GPL-3.0-or-later
/* MATHEMATICS IN A DOCUMENT AND IN AN EXERCISE: `[a^2]{math}` in a line, a `:::math` fence on its own, drawn by MathJax in the
   page (lib/mathjax.js), and the sheet that writes one (static/exform.js openMathOverlay).  On paper: tests/test_studio_pdf_print.py;
   in an exported page: page/studio-export.mjs.  Scenes: scenes/studio-math.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/math: ' + scene, open: true, ...more});
const source = t => t.see(() => document.querySelector('#src').value);
/* each formula: its notation, whether it stands on its own, whether it is a picture one can see, and what is drawn beside the picture */
const formulae = t => t.see(() => [...document.querySelectorAll('.math')].map(e => {
  const svg = e.querySelector('svg'), mml = e.querySelector('mjx-assistive-mml'), r = svg && svg.getBoundingClientRect(), block = e.classList.contains('mathblock');
  return {tex: e.dataset.tex, block, drawn: !!svg && r.width > 8 && r.height > 6, read: !!mml && !!mml.querySelector('math'),
    twice: !!mml && getComputedStyle(mml).position !== 'absolute' || !block && !!svg && e.getBoundingClientRect().width > r.width + 4, dir: getComputedStyle(e).direction};
}));
const status = t => t.see(() => { const s = document.querySelector('.math-status'); return [s.textContent, s.classList.contains('err')]; });
const TEX = ['E=mc^2', 'x \\in [0,1]', '\\int_0^1 x^2\\,dx = \\tfrac13', 'x^2', '2x'];

/* ---------------- read */
page('the formulae of a document', at('an Italian document'), async t => {
  const f = await formulae(t);
  t.eq(f.map(x => x.tex), TEX, 'every formula is there, in its line, on its own and in the exercise, an interval with its brackets');
  t.all(f, x => x.drawn, 'each is drawn as a picture');
  t.eq(f.filter(x => x.block).map(x => x.tex), [TEX[2]], 'the one of a fence stands on its own');
  t.all(f, x => !x.twice, 'and is drawn once, with no second copy beside it');
  t.all(f, x => x.read, 'the copy a screen reader reads is kept');
  t.eq(await t.count('#sheet .ex-fill .ex-blank'), 1, 'and the exercise still has its blank');
});
page('a formula in a right-to-left line', at('a document in Persian'), async t => {
  t.eq(await t.see(() => getComputedStyle(document.querySelector('.math').parentElement).direction), 'rtl', 'the line it stands in is written right to left');
  t.eq((await formulae(t)).map(x => [x.tex, x.drawn, x.dir]), [['x^2+1', true, 'ltr'], ['2x', true, 'ltr']], 'the formula in it is drawn left to right');
});

/* ---------------- written */
page('a formula in the line, by its button', at('the editor'), async t => {
  await t.press('#src');
  await t.key('Control+End');
  const was = await source(t);
  await t.press('#ins-math');
  t.eq([await source(t), await t.see(() => { const s = document.querySelector('#src'); return s.value.length - s.selectionStart; })], [was + '[]{math}', 7], 'the mark is put in empty, the caret between its brackets');
  await t.type(null, 'a[0,1]');
  await t.see(() => { const s = document.querySelector('#src'), i = s.value.lastIndexOf('a[0,1]'); s.setSelectionRange(i - 1, s.value.length); });
  await t.type(null, 'b_[1]');
  await t.see(() => { const s = document.querySelector('#src'); s.setSelectionRange(s.value.length - 5, s.value.length); });
  await t.press('#ins-math');
  t.eq(await source(t), was + '[b_[1]]{math}', 'over a selection it goes round it, brackets and all');
});
page('the maths sheet', at('the editor'), async t => {
  await t.press('#src');
  await t.key('Control+End');
  await t.press('#btn-math-editor');
  t.eq(await status(t), ['Nothing to draw yet.', false], 'an empty sheet says there is nothing to draw');
  await t.fill('.mathbox', '\\frac{-b \\pm \\sqrt{b^2-4ac}}{2a}');
  t.eq([await t.count('.math-stage svg'), await status(t)], [1, ['', false]], 'the picture is drawn under the notation as it is typed, with no complaint');
  await t.fill('.mathbox', '\\frac{1}{');
  const [said, fault] = await status(t);
  t.eq([/missing close brace/i.test(said), fault, await t.count('.math-stage svg')], [true, true, 0], 'a mistake is said in its place, in MathJax\'s own words');
  await t.fill('.mathbox', 'a^2+b^2=c^2');
  t.eq(await t.count('.math-stage .mathblock'), 0, 'at first the formula is for the line');
  await t.press('.math-opts input[value="block"]');
  t.eq(await t.count('.math-stage .mathblock svg'), 1, '“on its own” draws it again as a block');
  await t.press('.math-modal [data-x="ok"]');
  t.eq(await t.count('.math-modal'), 0, 'Insert closes the sheet');
  t.has(await source(t), ':::math\na^2+b^2=c^2\n:::', 'and a fence is in the document');
  await t.move(1000);
  t.ok((await formulae(t)).some(x => x.tex === 'a^2+b^2=c^2' && x.block && x.drawn), 'which the preview draws');
  await t.press('#btn-math-editor');
  await t.key('Escape');
  t.eq([await t.count('.math-modal'), await t.see(() => document.activeElement.id)], [0, 'src'], 'Escape leaves it, the caret back in the document');
});
page('a formula in an exercise\'s form', at('the editor'), async t => {
  await t.press('details.dropdown:has(#btn-exercise) > summary');
  await t.press('#btn-exercise');
  await t.press(await t.see(() => { const b = [...document.querySelectorAll('.ex-type')].find(b => /fill/i.test(b.textContent)); b.id = 'the-kind'; return '#the-kind'; }));
  const FIELD = '#the-field';
  await t.see(() => { document.querySelector('.ex-form-body textarea, .ex-form-body input[type=text]').id = 'the-field'; });
  await t.fill(FIELD, 'Completa ');
  await t.press('.ex-form-modal [data-x="math"]');
  t.eq([await t.shown('.math-modal .mathbox'), await t.shown('.math-opts')], [true, false], 'the same sheet opens, and does not ask whether the formula stands on its own: a field has no room for that');
  await t.fill('.mathbox', 'x^2');
  await t.press('.math-modal [data-x="ok"]');
  t.eq(await t.see(() => { const e = document.querySelector('#the-field'); return [e.value, document.activeElement === e]; }), ['Completa [x^2]{math}', true], 'the formula goes into the field it was asked from, and the caret is there again');
});
