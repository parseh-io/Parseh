// SPDX-License-Identifier: GPL-3.0-or-later
/* STUDYING WITH ANDROID'S LETTERS LARGE (docs/app-ui.md 3.12): a card of a deck, a cram and a sentence of Words, at each
   size Android gives, on the app's phone and on two narrower ones, with Parseh's own zoom at 100 and at 200 %.  The measure
   is the SCREEN: a page wider than it is drawn smaller by the browser, and its innerWidth is then its own.  */
import { page, FORMS } from '../stage.mjs';
import { letters, book } from './app-looks.mjs';

const NARROW = {'a phone 360 wide': {...FORMS.phone, w: 360, h: 740}, 'a phone 320 wide': {...FORMS.phone, w: 320, h: 640}};
Object.assign(FORMS, NARROW);
const PHONES = ['phone', ...Object.keys(NARROW), 'phone-sideways'], SIZES = [1, 1.3, 1.5, 1.8, 2];

/* what of the page is past the screen, what of a button's words is out of it, and what of a card's head lies over the rest */
const see = (t, W, H) => t.see(([W, H]) => {
  const shown = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden', name = e => (e.id && '#' + e.id) || e.tagName.toLowerCase() + '.' + String(e.className).split(' ')[0];
  const words = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const past = [...document.querySelectorAll('body *')].filter(e => shown(e) && !e.closest('.sr-only,.dk-sr')).filter(e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && (r.right > W + 1 || r.left < -1); }).map(e => name(e) + ' to ' + Math.round(e.getBoundingClientRect().right));
  const out = [...document.querySelectorAll('.dk-answerbar button,#cram-actions button,.ex-head button')].filter(shown).filter(e => { const r = e.getBoundingClientRect(), w = words(e); return w.left < r.left - .5 || w.right > r.right + .5 || w.top < r.top - 1 || w.bottom > r.bottom + 1; }).map(e => `${name(e)} "${e.textContent.trim()}"`);
  const over = [...document.querySelectorAll('.ex-head')].filter(shown).flatMap(h => { const k = [...h.children].filter(shown).map(e => [e, e.matches('button') ? e.getBoundingClientRect() : words(e)]);
    return k.flatMap(([a, r], i) => k.slice(i + 1).filter(([, q]) => Math.min(r.right, q.right) - Math.max(r.left, q.left) > 1 && Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top) > 1).map(([b]) => `${name(a)} and ${name(b)}`)); });
  const bar = [...document.querySelectorAll('.dk-answerbar,#cram-actions')].find(shown), b = bar && bar.getBoundingClientRect(), keys = bar ? [...bar.querySelectorAll('button')].filter(shown) : [];
  const small = keys.filter(e => { const r = e.getBoundingClientRect(); return r.width < 48 || r.height < 48; }).map(name);
  const away = keys.filter(e => { const r = e.getBoundingClientRect(); return r.left < -1 || r.right > W + 1 || (bar.scrollHeight <= bar.clientHeight + 1 && (r.top < b.top - 1 || r.bottom > H + 1)); }).map(name);
  return {wide: document.scrollingElement.scrollWidth - document.documentElement.clientWidth, seen: innerWidth, past: past.slice(0, 4), out, over, small, away, keys: keys.length, low: b && b.height > H * .75 && b.width > W * .6 ? Math.round(b.height) : 0};
}, [W, H]);

/* the last line of the exercise, read above the bar when the page is scrolled to its end */
const end = t => t.see(() => { const y = scrollY; scrollTo(0, 1e6); const s = document.querySelector('#study-stage,#cram-stage'), bar = [...document.querySelectorAll('.dk-answerbar,#cram-actions')].find(e => e.getClientRects().length);
  if (!bar) return 0; const r = s.getBoundingClientRect(), b = bar.getBoundingClientRect(), under = b.width > innerWidth * .6 ? Math.round(r.bottom - b.top) : 0; scrollTo(0, y); return under; });

const go = {scene: 'app', form: 'phone', refusals: [/\/timings\.json$/]};
for (const zoom of ['100', '200']) for (const [who, scene, names] of [['a deck', go, ['studying', 'studying Persian', 'cramming']], ['Words', {scene: 'words/app/study', form: 'phone'}, ['']]])
  page(`studying with large letters: ${who}, Parseh at ${zoom} %`, {...scene, storage: {parseh_zoom: zoom, parseh_theme: 'light'}}, async t => {
    const b = book();
    for (const size of SIZES) { await letters(t, size);
      for (const name of names) {
        await t.turn('phone');
        await t.settle();
        await t.open(name === 'cramming' ? t.notes.at['a deck'] : name ? t.notes.at[name] : '/words/it-en/study');
        if (name === 'cramming') { await t.press(await t.see(() => { const e = [...document.querySelectorAll('button,a')].find(e => /^Cram all/.test(e.textContent.trim()) && e.getClientRects().length); e.setAttribute('data-cram', ''); return '[data-cram]'; })); await t.settle(); }
        for (const side of ['the question', 'the answer']) {
          if (side === 'the answer') { await t.turn('phone'); await t.settle();
            await t.press(await t.see(() => { const e = ['#btn-show', '#btn-check', '#cram-show', '#cram-check'].map(s => document.querySelector(s)).find(e => e && e.getClientRects().length && !e.disabled); return e && '#' + e.id; }));
            await t.settle();
            const left = await t.see(() => ['#btn-show', '#btn-check', '#cram-show', '#cram-check'].filter(s => { const e = document.querySelector(s); return e && e.getClientRects().length && !e.disabled; }));
            b.add('the card is answered: what asked for its answer is gone', `letters ${size}, ${name || 'Words'}`, left, 1); }
          for (const form of PHONES) { await t.turn(form); await t.settle();
            const {w, h} = FORMS[form], at = `letters ${size}, ${form}, ${name || 'Words'}, ${side}`, m = await see(t, w, h);
            b.is('the buttons are there', at, m.keys > 0); b.is('the page is as wide as the screen', at, m.wide <= 1 && m.seen <= w + 1, [m.wide, m.seen]); b.add('nothing of it is past the screen', at, m.past, 1);
            b.add('a button holds its own words', at, m.out, m.keys); b.add('nothing of a card\'s head lies over the rest of it', at, m.over, 1);
            b.add('every button of the bar is 48 px and on the screen', at, [...m.small, ...m.away], m.keys);
            b.is('the bar leaves room for the card', at, !m.low, m.low);
            const under = await end(t); b.is('the exercise can be read to its end above the bar', at, under <= 0, under);
          }
        }
      }
    }
    b.say(t);
  });
