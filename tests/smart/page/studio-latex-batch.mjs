// SPDX-License-Identifier: GPL-3.0-or-later
/* ALL THE LATEX DRAWINGS OF THE DOCUMENTS SHOWN, made from the library in the background (markdown/app/static/app.js, lib/latexbatch.py):
   how far it is, on the button, on the pill of every page and on the hub, and how it is said to have ended.  Which documents the button
   takes, its Stop, and a page that finds the work on its way: page/studio-home.mjs. */
import { page } from '../stage.mjs';

const SIX = {scene: 'studio/latex-batch: six documents, nothing drawn', open: true};
const button = t => t.text('#btn-make-drawings');
const toast = t => t.text('#toast');
const pill = t => t.see(() => { const p = document.querySelector('#parseh-activity'); return !p || p.hidden ? [] : [p.querySelector('.pa-say').textContent, p.querySelector('.pa-pct').textContent]; });
/* the work from its button to its end, looked at every second */
const follow = async (t, look) => { const seen = []; await t.press('#btn-make-drawings');
  for (let i = 0; i < 80 && !/^Make drawings of/.test(await button(t)); i++) { seen.push(await look()); await t.move(1000); } return seen; };
const rises = xs => xs.every((x, i) => !i || x >= xs[i - 1]);

page('every drawing of the documents shown, made from the library', SIX, async t => {
  const seen = await follow(t, async () => [await button(t), ...await pill(t), await t.shown('#make-drawings-bar')]);
  const reading = seen.filter(s => /^Looking/.test(s[0])), making = seen.filter(s => /^Making/.test(s[0])), n = s => +s[0].match(/(\d+) of \d+$/)[1], pct = s => parseInt(s[2]);
  t.all(reading, s => / of 6$/.test(s[0]), 'first the documents are looked through, and the button counts them');
  t.all(making, s => / of 11$/.test(s[0]), 'then the drawings are made, one for what two documents share, and the button counts those');
  t.ok(rises(reading.map(n)) && new Set(reading.map(n)).size >= 2 && rises(making.map(n)) && new Set(making.map(n)).size >= 7, 'one after the other, never backwards', seen.map(s => s[0]));
  const own = making.filter(s => /^Working: Making the LaTeX drawings of 6 documents/.test(s[1]));
  t.ok(own.length >= 7 && own[0] && pct(own[0]) <= 20 && rises(own.map(pct)) && new Set(own.map(pct)).size >= 7, 'and so does the pill, in hundredths', seen.map(s => s.slice(1, 3)));
  t.ok(reading.some(s => /^Working: Looking through 6 documents for LaTeX drawings/.test(s[1])), 'which says what is being done', seen.map(s => s[1]));
  t.all(seen, s => !s[3], 'the page draws no second bar of its own');
  t.has(await toast(t), /^Made 10 of 11 LaTeX drawings; 1 could not be made — open “Broken” to see why\.$/, 'at the end the page says how many were made, and which document to open for the one that was not');
  t.eq([await button(t), await t.shown('#btn-make-stop')], ['Make drawings of 6 shown', false], 'and the button is back');
  await t.move(10000);
  await t.press('#btn-make-drawings');
  await t.move(12000);
  t.has(await toast(t), /^Every LaTeX drawing of the 6 documents shown is made already; 1 cannot be drawn — open the document to see why\.$/, 'pressed again, there is nothing to make, and that is said');
  t.eq(/Working/.test((await pill(t)).join()), false, 'and nothing says that work goes on');
  await t.move(30000);
  t.eq(await pill(t), [], 'nor is anything left on the screen for it');
  await t.open('/studio/doc/' + t.notes['gamma-1']);
  t.eq(await t.see(() => [document.querySelectorAll('[data-latex-pending], .latex-waiting').length, ...['#sheet figure.latex img', '#sheet img.latex-inline'].map(s => [...document.querySelectorAll(s)].filter(i => i.complete && i.naturalWidth > 1).length)]), [0, 2, 2], 'a document opened then has its blocks and its marks drawn, with none to wait for');
});
page('the drawings being made, seen from the hub', SIX, async t => {
  await t.press('#btn-make-drawings');
  await t.move(13000);
  await t.open('/');
  const now = () => t.see(() => { const w = document.querySelector('#parseh-working'); return w && !w.hidden ? w.textContent.replace(/\s+/g, ' ') : ''; });
  const first = await now();
  t.has(first, /Making the LaTeX drawings of 6 documents.*\d+ of 11/, 'the hub says what is being made, and how far it is');
  await t.move(3000);
  t.ok(+(await now()).match(/(\d+) of 11/)?.[1] > +first.match(/(\d+) of 11/)?.[1], 'and goes on with it', [first, await now()]);
});
page('the drawings being made, in a studio with no hub', SIX, async t => {
  await t.see(() => { delete window.ParsehActivity; });
  const seen = await follow(t, () => t.see(() => { const b = document.querySelector('#make-drawings-bar'), s = document.querySelector('#make-drawings-say'); return [!!b.getClientRects().length, b.value, s.textContent]; }));
  const bar = seen.filter(s => / of 11$/.test(s[2]));
  t.all(bar, s => s[0], 'the page draws a bar itself');
  t.ok(bar.length > 8 && rises(bar.map(s => s[1])) && new Set(bar.map(s => s[1])).size >= 7, 'and it moves', seen);
});
