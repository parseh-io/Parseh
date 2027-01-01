// SPDX-License-Identifier: GPL-3.0-or-later
/* «GLOSS A STRETCH», BY PARSEH ITSELF, in a book and a video: the job from its press to its end, what is asked before a gloss is replaced, the
   dialog that chooses what is reviewed; and in the app, where a paired computer does it.  What it says when it cannot start: page/mend-b.mjs.
   Scenes: scenes/books-glossing.py, whose stand-in glosses a sentence a second. */
import { page } from '../stage.mjs';
import { gear, NO_SOUND, row } from '../scenes/reader-hands.mjs';
import { NO_WAVE, below, youtube } from '../scenes/books-hands.mjs';
import { said } from '../scenes/speech-hands.mjs';

const gloss = (name, scene, o, fn) => page('gloss a stretch: ' + name, {scene, refusals: [...NO_SOUND, NO_WAVE], ...o}, async t => { await youtube(t); await t.open(t.notes.thing); await fn(t); });
const CHAPTER = '#rgbox .oltree > li.ol-ch > .olr', disabled = (t, s) => t.see(s => document.querySelector(s).disabled, s), high = t => t.see(() => document.querySelector('header').offsetHeight);
/* a caption pressed, brought to where neither the video nor the panel stands over it */
const caption = async (t, n) => { const s = `#segs .seg[data-i="${n}"] .fa`; await below(t, s); if (t.form === 'phone') await t.see(s => scrollBy(0, document.querySelector(s).getBoundingClientRect().bottom - document.querySelector('#rgpanel').getBoundingClientRect().top + 8), s); await t.press(s, {scroll: false}); };
const picks = async (t, what) => { if (what === 'book') await t.press(CHAPTER); else { await caption(t, 2); await caption(t, 4); } await t.move(1500); };

for (const what of ['book', 'video']) gloss(`from its press to its end, ${what}`, 'names/' + what, {}, async t => {
  const look = await t.see(() => ['#nmdoor', '#rgn'].map(s => { const c = getComputedStyle(document.querySelector(s)); return [c.color, c.backgroundColor, c.borderTopWidth, c.fontSize, c.textDecorationLine].join(' '); }));
  t.eq(look[0], look[1], '«names» is drawn as the button beside it');
  const h = await high(t);
  t.eq(await t.see(() => { const d = document.querySelector('#nmdoor'), h = document.querySelector('header'); d.style.display = 'none'; const v = h.offsetHeight; d.style.display = ''; return v; }), h, 'and costs the header no line');
  await t.press('#rgn');
  await t.press('#rgwayown');
  await picks(t, what);
  if (what === 'book') {                                       // (the video is glossed already)
    t.has(await said(t, '#rgownest'), /less than|about/i, 'how long it takes is said');
    await t.press('#rgowngo');
    await t.move(500);
    t.eq([await t.shown('#rgownstop'), await high(t)], [true, h], 'while it runs it can be stopped, and the header keeps its height');
    await t.move(12000);
    t.has(await said(t, '#rgownline'), 'Done on this computer — ', 'at its end it says so, and where');
    t.lacks(await said(t, '#rgownline'), 'last stretch', 'and not that it was the last stretch');
  }
  t.has(await said(t, '#rgownest'), /^Nothing/, 'nothing is left to gloss there');
  t.eq(await disabled(t, '#rgowngo'), true, 'so there is no button to press');
  await t.press('#rgregloss');
  await t.move(1500);
  t.eq([await disabled(t, '#rgowngo'), /less than|about/i.test(await said(t, '#rgownest'))], [false, true], '«re-gloss» ticked, the button is back with its time');
  await t.press('#rgowngo');
  await t.move(500);
  t.eq([await t.shown('#rgownstop'), await high(t)], [true, h], 'glossing again, the header keeps its height too');
  await t.move(12000);
  t.has(await said(t, '#rgownconfirm'), /^[Rr]eplace \d+ gloss/, 'it asks before it replaces a gloss');
  t.eq(await said(t, '#rgownclose'), 'keep the old glosses', 'and the other button says what it does');
  await t.press('#rgownclose');
  t.eq(await t.shown('#rgownconfirm'), false, 'pressed, the question goes');
});

gloss('what is reviewed', 'names/book', {}, async t => {
  await t.press('#rgn');
  await t.press('#rgwayown');
  await picks(t, 'book');
  await t.press('#rgowngo');
  await t.move(12000);
  await t.reload();                                              // glossed by Parseh, some of it is worth a look
  if (!await t.shown('#rgbox')) await t.press('#rgn');
  await t.press('#rgreview');
  t.has(await said(t, '.pr-box'), 'pick the stretch first', 'with no stretch picked it says how a part is had');
  const N = '.pr-box input[aria-label="number of passages"]';
  await t.fill(N, '3');
  await t.key('Tab');
  t.eq(await t.see(n => [document.querySelector('#pr-kcount').checked, document.querySelector(n).value], N), [true, '3'], 'a number of passages typed is the way chosen, and is kept');
});

/* ---------------------------------------------------------------- in the app, done by a paired computer */
const SENT = {book: ['phone', 'phone-sideways'], video: ['phone', 'phone-sideways', 'tablet', 'tablet-sideways']};
/* who can gloss is asked of the computers, and one that does not answer holds that back: ⚙ opened meanwhile has the row once it is known */
for (const what of ['book', 'video']) gloss(`⚙ opened before a computer answered, ${what}`, 'sending/' + what, {form: 'phone'}, async t => {
  const held = t.holdAnswer(/POST .*glossjob\/state/, {early: true}), R = row('gloss-stretch');
  await t.reload(); await gear(t);
  t.ok(held.seen > 0 && await t.see(s => !!document.querySelector(s), R), '(the answer is still to come)', held.seen);
  await gear(t, await t.see(s => document.querySelector(s).closest('[data-pg-group]').getAttribute('data-pg-group'), R));
  t.eq([await t.shown(R), await t.shown(row('names'))], [false, true], 'the gear stands open on the theme of it, with no such row');
  await held.go();
  t.eq([await t.shown(R), await t.shown(row('names'))], [true, true], 'the answer come, the row is there, the gear where it stood');
  await t.press(R + ' button'); t.eq(await t.shown(what === 'book' ? '#rgbox' : '#rgpanel'), true, 'and it opens «Gloss a stretch»');
});
for (const what of ['book', 'video']) for (const form of SENT[what]) gloss(`sent to a computer, ${what}, ${form}`, 'sending/' + what, {form, dark: form === 'phone'}, async t => {
  t.ok(await high(t) <= 61, 'the header is one line', await high(t));
  await gear(t);
  const group = await t.see(s => { const r = document.querySelector(s); return r && r.closest('[data-pg-group]').getAttribute('data-pg-group'); }, row('gloss-stretch'));
  await gear(t, group);
  await t.press(row('gloss-stretch') + ' button');
  t.eq(await t.shown(what === 'book' ? '#rgbox' : '#rgpanel'), true, '«Gloss a stretch» is a row of the gear, and opens its sheet');
  if (what === 'book') t.eq(await said(t, '#rgowngoname'), await said(t, '#rgowngo'), 'its help calls the button by the name it has');
  else {
    await t.see(() => scrollTo(0, document.documentElement.scrollHeight));
    await t.settle();
    const [panel, last] = await t.see(() => [document.querySelector('#rgpanel'), [...document.querySelectorAll('#segs .seg')].pop()].map(e => { const r = e.getBoundingClientRect(); return {left: r.left, right: r.right, top: r.top, bottom: r.bottom}; }));
    t.ok(last.left >= panel.right || last.bottom <= panel.top, 'at the end of the page the last caption is clear of it', [panel, last]);
    await t.see(() => scrollTo(0, 0));
  }
  if (what === 'book') await picks(t, what); else { await caption(t, 1); await caption(t, 2); await t.move(1500); t.eq(await t.see(() => { const e = document.querySelector('#rgto'); return e.scrollWidth <= e.clientWidth; }), true, 'the caption picked is said whole'); }
  t.has(await said(t, '#rgownwhere'), /study computer/i, 'the computer it goes to is said above the button');
  t.eq(await said(t, '#rgowngo'), 'gloss on Study computer', 'and on it');
  for (const k of [1, 2]) {
    await t.press('#rgowngo');
    await t.move(1500);
    t.has(await said(t, '#rgownline'), /^Sent/, k === 1 ? 'pressed, it is sent' : 'and pressed again');
  }
  t.eq((await t.later('what was asked of the paired computers')).length, 1, 'which asks for it once');
});

/* ---------------------------------------------------------------- the gear where only the written entries are there */
page('the gear in the app: the written entries, and no dictionary', {scene: 'sending/book', open: true, form: 'phone', refusals: NO_SOUND}, async t => {
  const help = async () => { await gear(t); await gear(t, 'looking'); return said(t, row('dictmode')); };
  await gear(t);
  const sum = await said(t, '.pg-irow[data-pg-index="looking"]');
  t.has(sum, 'written entries off', 'the theme says what is off');
  t.lacks(sum, 'no dictionary', 'and no more');
  const was = await help();
  t.has(was, 'the written entries (AI model) for this language. No dictionary is installed for this language.', 'the switch says where it looks');
  t.lacks(was, 'the dictionary installed for this language', 'and names no dictionary');
  await t.later('a dictionary is there');
  await t.reload();
  t.has(await help(), 'in the dictionary installed for this language', 'with one, it does');
});
