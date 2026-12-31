// SPDX-License-Identifier: GPL-3.0-or-later
/* THE VERDICT AND THE BUTTONS OF A CARD HELD SIDEWAYS, at each size Android gives its letters: the buttons stand in a column
   beside the exercise, the verdict lies on none of them and is read whole.  Upright: words-study.mjs, app-large.mjs. */
import { page, FORMS } from '../stage.mjs';
import { letters, book } from './app-looks.mjs';

const SIZES = [1, 1.3, 1.5, 1.8, 2], SIDEWAYS = Object.keys(FORMS).filter(f => FORMS[f].kit && FORMS[f].w > FORMS[f].h);
const see = t => t.see(() => {
  const box = e => e.getBoundingClientRect(), shown = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
  const r = document.querySelector('#study-result'), g = document.createRange(); g.selectNodeContents(r); const v = box(r), w = g.getBoundingClientRect(), bar = document.querySelector('.dk-answerbar'), b = box(bar), roof = box(document.querySelector('.dk-bar')).bottom;
  const keys = [...bar.querySelectorAll('button')].filter(shown), meet = (a, c) => Math.min(a.right, c.right) - Math.max(a.left, c.left) > 0 && Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top) > 0;
  return {side: b.left > innerWidth / 2, answered: !document.querySelector('#btn-next').hidden || !document.querySelector('#rating-bar').hidden, said: shown(r), keys: keys.length, on: shown(r) ? keys.filter(k => meet(v, box(k))).map(k => k.textContent.trim()) : [],
    // one as tall as the screen scrolls with the page: its beginning is in view
    whole: r.scrollHeight <= r.clientHeight + 1 && r.scrollWidth <= r.clientWidth + 1 && w.top >= roof - 1 && w.right <= b.left + 1 && (w.bottom <= innerHeight + 1 || w.height > (innerHeight - roof) * .55 && getComputedStyle(r).position === 'static' && w.top < innerHeight * .7), at: [w.left, w.top, w.right, w.bottom].map(Math.round),
    under: Math.round(roof - b.top)};
});
/* answered upright and then turned, so that a verdict already there finds its place too.  The button is pressed by the page: with
   Parseh's zoom on, the stage's finger falls beside what it aims at */
const press = t => t.see(() => { const b = ['#btn-check', '#btn-show'].map(s => document.querySelector(s)).find(e => e.getClientRects().length); b.click(); });
for (const zoom of ['100', '200']) for (const [what, scene, where, field] of [
  ['a missing word', 'words/app/typed blank', '/words/it-en/study', '.ex-typed-input'], ['a sentence, and its four ratings', 'words/app/full sentence', '/words/it-en/study', '.ex-translate-input'],
  ['a sentence recalled', 'words-after/app/recall', '/words/en-it/study'], ['a deck’s card', 'app', 'studying'],
]) page(`held sideways, the verdict and the buttons: ${what}, Parseh at ${zoom} %`, {scene, form: 'phone', storage: {parseh_theme: 'light', parseh_zoom: zoom}, refusals: [/\/timings\.json$/]}, async t => {
  const b = book(), deck = where === 'studying';
  for (const size of SIZES) { await t.turn('phone'); await letters(t, size); await t.open(deck ? t.notes.at[where] : where);
    if (field) await t.fill('#study-stage ' + field, 'xyz.'); await press(t); await t.settle();
    for (const form of SIDEWAYS) { await t.turn(form); await t.settle(); const m = await see(t), at = `letters ${size}, ${form}`;
      b.is('it is answered, and its buttons are a column at the side', at, m.answered && m.said === !deck && m.side && m.keys > 1, m); b.add('the verdict lies on no button', at, m.on, m.keys);
      if (!deck) b.is('and is read whole, beside the column', at, m.whole, m.at); b.is('the column begins under the page\'s bar', at, m.under <= 1, m.under);
      if (Deno.env.get('SHOTS')) await Deno.writeFile(`${Deno.env.get('SHOTS')}/${what.slice(0, 14).replace(/\W+/g, '-')}-${zoom}-${form}-${size}.png`, await t.page.screenshot()); } }
  b.say(t);
});
/* with the keyboard up the column is as tall as what the keyboard leaves, and the first press on "Check" takes the field's
   focus away: nothing may move under the finger */
for (const [what, scene, field] of [['a missing word', 'words/app/typed blank', '.ex-typed-input'], ['a sentence', 'words/app/full sentence', '.ex-translate-input']])
  page(`held sideways, the keyboard up: ${what}`, {scene, form: 'phone', refusals: [/\/timings\.json$/]}, async t => {
    const b = book();
    for (const size of SIZES) for (const form of SIDEWAYS.filter(f => FORMS[f].kb)) { await t.turn('phone'); await letters(t, size); await t.open('/words/it-en/study'); await t.turn(form);
      const at = `letters ${size}, ${form}`; await t.press('#study-stage ' + field); await t.keyboard(true); await t.settle(); await t.fill('#study-stage ' + field, 'xyz.');
      const before = await t.box('#btn-check'); let why = ''; await t.press('#btn-check', {scroll: false}).catch(e => { why = e.message; });
      b.is('one press of "Check" answers', at, await t.see(() => document.querySelector('#btn-check').hidden && !document.querySelector('#study-result').hidden), [why, before]);
      await t.keyboard(false); await t.settle(); await t.move(1000); b.is('and with the keyboard gone the buttons it had put away are back', at, await t.shown('#btn-origin')); }
    b.say(t);
  });
