// SPDX-License-Identifier: GPL-3.0-or-later
/* NOTHING IS READ UNDER THE NOTCH (docs/app-ui.md 3.7).  A device held sideways has its camera at the left or at the right.
   In the app's WebView env(safe-area-inset-*) is 0: the app says how much is taken (lib/appbridge.js, setInsets).  Every
   page of the app is opened, and from each every page it leads to that is none of those: a page added later is walked
   because something leads to it.  No words and no control may be drawn in the strip, whichever side it is on. */
import { page } from '../stage.mjs';
import { book, look, shownIn, ABSENT, GROUPS, OPENED, goTo } from './app-looks.mjs';
import { NO_WAVE, youtube } from '../scenes/books-hands.mjs';

const TAKEN = 52;
const SIDES = {left: {top: 0, right: 0, bottom: 21, left: TAKEN}, right: {top: 0, right: TAKEN, bottom: 21, left: 0}};
const REFUSED = [/\/timings\.json$/, /__add\/book\?book=$/, ABSENT];

/* the words and the controls drawn in the strip, all down the page, and how many were looked at.  What a box that scrolls
   or hides keeps out of sight is not drawn; what stands wholly off the window is a sheet that waits there */
const under = t => t.see(() => {
  const W = innerWidth, cs = getComputedStyle(document.documentElement), L = parseFloat(cs.getPropertyValue('--app-inset-left')) || 0, R = W - (parseFloat(cs.getPropertyValue('--app-inset-right')) || 0);
  const out = new Set(), held = new Map(); let of = 0;
  /* what may be seen of an element's insides, from side to side */
  const room = e => { if (!e || e === document.body || e === document.documentElement) return [0, W]; if (held.has(e)) return held.get(e);
    const s = getComputedStyle(e), b = e.getBoundingClientRect(); let [l, r] = s.position === 'fixed' ? [0, W] : room(e.parentElement);
    if (+s.opacity === 0) l = W; else if (s.overflowX !== 'visible') { l = Math.max(l, b.left); r = Math.min(r, b.right); }
    held.set(e, [l, r]); return [l, r]; };
  const say = (e, what, l, r) => out.add(`${e.tagName.toLowerCase()}${e.id ? '#' + e.id : ''}${[...e.classList].slice(0, 2).map(c => '.' + c).join('')} «${what.trim().replace(/\s+/g, ' ').slice(0, 24)}» ${Math.round(l)}–${Math.round(r)}`);
  const look = (e, rects, what) => { const [l, r] = room(e);
    for (const b of rects) { const from = Math.max(b.left, l), to = Math.min(b.right, r); if (b.height <= 1 || to - from <= 1) continue; of++; if (from < L - .5 || to > R + .5) { say(e, what, from, to); return; } } };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), range = document.createRange();
  for (let n; (n = walk.nextNode());) { const e = n.parentElement; if (!n.data.trim() || e.closest('script,style,template,svg') || !e.checkVisibility({visibilityProperty: true})) continue;
    range.selectNodeContents(n); look(e, range.getClientRects(), n.data); }
  for (const e of document.querySelectorAll('button,input:not([type=hidden]),select,textarea,video,iframe,[role=button]')) if (e.checkVisibility({visibilityProperty: true})) look(e, [e.getBoundingClientRect()], e.getAttribute('aria-label') || e.placeholder || '');
  return {out: [...out].slice(0, 6), of};
});
/* each side in turn; the page is then left with none */
async function bothSides(t, b, where) {
  for (const [side, e] of Object.entries(SIDES)) {
    await t.see(e => { ParsehPage.setInsets(e); }, e); await t.settle();
    const {out, of} = await under(t);
    b.add(`the notch at the ${side}: nothing is under it`, where, out, of);
  }
  await t.see(() => ParsehPage.setInsets({top: 0, right: 0, bottom: 0, left: 0})); await t.settle();
}
const FORMS = ['phone-sideways', 'tablet-sideways'];
/* opened once, then turned and looked at; then its ⚙ sheet, which stands at the right edge */
async function walk(t, b, name, open) {
  await t.turn(FORMS[0]); await open();
  for (const form of FORMS) { await t.turn(form); await t.settle(); await bothSides(t, b, `${name}, ${form}`); }
  if (OPENED[name] || !await t.count('.dk-bar-gear')) return;
  await t.turn(FORMS[0]); await shownIn(t, '.dk-bar-gear'); await bothSides(t, b, `${name}, its ⚙`);
}
/* what is no page of Parseh's own frame: a licence's text, a font's, and the guide, which is told by a
   ParsehPage of its own (html-guide/assets/guide.js; page/settings-guide.mjs, "in the app") */
const NOT_OURS = /^\/(guide\/|lib\/|licences\/LICENSE)/;

for (const [group, names] of Object.entries(GROUPS)) page(`under the notch: ${group}`, {scene: 'app', form: 'phone-sideways', refusals: REFUSED}, async t => {
  const b = book(), known = new Set(Object.values(t.notes.at)), todo = [];
  const leads = async () => { for (const l of (await look(t, 'shows')).links) if (!known.has(l) && !NOT_OURS.test(l)) { known.add(l); todo.push(l); } };
  for (const name of names) { await walk(t, b, name, () => goTo(t, name)); await leads(); }
  for (let l; (l = todo.shift());) { await walk(t, b, l, () => t.open(l)); await leads(); }
  b.say(t);
});

/* (the shelf's own video is Italian: a right-to-left line begins at the other edge) */
page('under the notch: a player whose captions are Persian', {scene: 'sending/video', form: 'phone-sideways', refusals: [NO_WAVE]}, async t => {
  await youtube(t);
  const b = book(); await walk(t, b, 'a Persian video', () => t.open(t.notes.thing)); b.say(t);
  t.eq(await t.see(() => getComputedStyle(document.querySelector('#segs .seg .fa')).direction), 'rtl', 'its lines are written from the right');
});

page('every kind of page the app may show is among those walked', {scene: 'app', form: 'phone-sideways'}, async t => {
  const walked = Object.values(GROUPS).flat().map(n => t.notes.at[(OPENED[n] || [n])[0]]);
  t.ok(t.notes.kinds.length > 10, 'the app says which pages it may show', t.notes.kinds);
  t.eq(t.notes.kinds.filter(k => !walked.some(p => new RegExp(k).test(p.split(/[?#]/)[0]))), [], 'each of them is walked: a new kind goes into scenes/app.py (everywhere) and GROUPS');
});
