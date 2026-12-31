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
/* THE SAME WITH ANDROID'S KEYBOARD UP AND ITS CLOCK OVER THE PAGE'S TOP.  The first press on "Check" takes the field's focus away, and
   nothing may move under the finger; what is read and written is never under the clock, whether the bar is there or away.  An
   answer sent at once has the field's own scroll (250 ms after the focus) still to come */
const CLOCK = 28, KEYS = SIDEWAYS.filter(f => FORMS[f].kb);
const place = (t, sel) => t.see(([sel, clock]) => { const r = document.querySelector(sel).getBoundingClientRect(); return {seen: r.top >= clock && r.bottom <= innerHeight + 1, at: [r.top, r.bottom, innerHeight].map(Math.round)}; }, [sel, CLOCK]);
for (const [what, scene, field] of [['a missing word', 'words/app/typed blank', '#study-stage .ex-typed-input'], ['a sentence', 'words/app/full sentence', '#study-stage .ex-translate-input']])
  page(`held sideways, the keyboard up: ${what}`, {scene, form: 'phone', refusals: [/\/timings\.json$/]}, async t => {
    const b = book();
    for (const how of ['given', 'override']) for (const size of how === 'given' ? SIZES : [1]) for (const form of KEYS) for (const wait of [600, 0]) {
      await t.turn('phone'); await letters(t, size); await t.open('/words/it-en/study'); await t.turn(form);
      if (how === 'given') await t.see(top => ParsehPage.setInsets({top, right: 0, bottom: 24, left: 0}), CLOCK); else await t.cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: {top: CLOCK, bottom: 24, left: 0, right: 0}});
      const at = `letters ${size}, ${form}, ${wait ? '' : 'at once, '}insets ${how}`; await t.press(field); await t.keyboard(true); if (wait) { await t.move(wait); await t.settle(); }
      if (wait) { const f = await place(t, field); b.is('the field is seen while one writes', at, f.seen, f.at); }
      await t.fill(field, 'xyz.'); let why = ''; await t.press('#btn-check', {scroll: false}).catch(e => { why = e.message; });
      b.is('one press of "Check" answers', at, await t.see(() => document.querySelector('#btn-check').hidden && !document.querySelector('#study-result').hidden), why);
      await t.keyboard(false); await t.settle(); await t.move(1000); await t.settle(); b.is('and with the keyboard gone the buttons it had put away are back', at, await t.shown('#btn-origin'));
      const s = await place(t, '#study-stage .wd-sentence'); b.is('answered, the sentence is seen', at, s.seen, s.at); }
    // it comes held sideways, and its field takes the focus with no keyboard: what the page scrolls to begins under the bar
    for (const size of SIZES) for (const form of KEYS) { await t.turn(form); await letters(t, size); await t.cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: {top: CLOCK, bottom: 24, left: 0, right: 0}}); await t.open('/words/it-en/study'); await t.move(1000); await t.settle();
      const m = await t.see(f => [document.querySelector(f).getBoundingClientRect().top, document.querySelector('.dk-bar').getBoundingClientRect().bottom].map(Math.round), field); b.is('it comes, and is not under the bar', `letters ${size}, ${form}`, m[0] >= m[1], m); }
    b.say(t);
  });
/* ANDROID'S LETTERS IN THE APP ARE NOT A BROWSER'S LARGER FONT: they widen every word and leave what is measured in rem, so the column
   stays as narrow as it was (196 px on a phone; seen in the emulator).  text-size-adjust does the same here */
const wide = (t, scale) => t.see(s => { document.head.insertAdjacentHTML('beforeend', `<style>html{-webkit-text-size-adjust:${s * 100}%!important}</style>`); }, scale);
for (const [what, scene, where, field, zoom] of [['a sentence', 'words/app/full sentence', '/words/it-en/study', '#study-stage .ex-translate-input'], ['a deck’s card', 'app', 'studying'], ['a sentence, Parseh at 200 %', 'words/app/full sentence', '/words/it-en/study', '#study-stage .ex-translate-input', '200']])
  page(`the ratings' words in their buttons: ${what}`, {scene, form: 'phone', storage: zoom ? {parseh_zoom: zoom} : {}, refusals: [/\/timings\.json$/]}, async t => {
    const b = book();
    for (const size of SIZES) { await t.turn('phone'); await t.open(field ? where : t.notes.at[where]); await wide(t, size); if (field) await t.fill(field, 'xyz.'); await press(t); await t.settle();
      for (const form of ['phone', ...SIDEWAYS]) { await t.turn(form); await t.settle();
        const m = await t.see(() => [...document.querySelectorAll('.dk-rate')].filter(e => e.getClientRects().length).map(e => { const r = document.createRange(), q = e.getBoundingClientRect(); r.selectNodeContents(e); const w = r.getBoundingClientRect(); return {said: e.textContent.trim().replace(/\s+/g, ' '), in: w.left >= q.left && w.right <= q.right, at: [w.width, q.width].map(x => Math.round(x)), size: parseFloat(getComputedStyle(e.querySelector('.dk-word')).fontSize)}; }));
        const at = `letters ${size}, ${form}`; b.is('the four ratings are there', at, m.length === 4, m.length); b.add('each says its words inside itself', at, m.filter(x => !x.in).map(x => [x.said, ...x.at]), m.length);
        b.is('and all four in one size', at, new Set(m.map(x => x.size)).size === 1, m.map(x => x.size)); if (size === 1 && !zoom) b.is('which is the page\'s own at the usual letters', at, m.every(x => x.size >= 15.9), m.map(x => x.size)); } }
    b.say(t);
  });
