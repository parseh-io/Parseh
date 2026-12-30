// SPDX-License-Identifier: GPL-3.0-or-later
/* THE GLOSSES OF A STRETCH REVIEWED BY AN AI ASSISTANT (lib/parseh-review.js, lib/glossreview.py): opened from "gloss a
   stretch", for the stretch picked there or for the whole; the folder it prepares; the dialog as it is drawn; and what a
   device is told.  A review answered and taken in is page/dictionary-door.mjs's. */
import { page } from '../stage.mjs';
import { contrast, film, PLAYER } from './dictionary-kit.mjs';
import { caption } from './glosses-kit.mjs';
/* global rgRange, Parseh */

const BOX = '.pr-box', opts = {scene: 'glosses-review', refusals: [...PLAYER.refusals, /film\/wave$/, /region\/prompt$/, /__review\/prepare$/, /api\/review\/prepare$/], storage: PLAYER.storage};
const numbers = async t => { const m = /unsure of (\d+) of the (\d+) glosses/.exec(await t.text(BOX)); return m && [+m[1], +m[2]]; };
const button = async (t, words) => { const n = await t.see(w => { document.querySelectorAll('[data-asked]').forEach(e => e.removeAttribute('data-asked')); const b = [...document.querySelectorAll('.pr-box button')].find(b => b.textContent.includes(w)); if (b) b.setAttribute('data-asked', ''); return !!b; }, words); if (!n) throw Error('no button ' + words); await t.press('[data-asked]'); };

/* a stretch picked as a person picks it -> what the sheet calls it, and which doubts are in it */
const PICK = {
  async book(t) {
    await t.open(t.notes.reader);
    await t.see(() => document.querySelector('#rgn').click()); await t.settle();
    const ch = '#rgbox .oltree > li.ol-ch';
    if (await t.attr(ch, 'aria-expanded') === 'false') { await t.see(s => document.querySelector(s + ' > .olr > .oltw').click(), ch); await t.settle(); }
    for (let k = 0; k < 60 && await t.count(ch + ' li[aria-expanded="false"]'); k++) { await t.see(s => document.querySelector(s + ' li[aria-expanded="false"] > .olr > .oltw').click(), ch); await t.settle(); }
    await t.press(ch + ' li.ol-p > .olr > .olt');
    const r = await t.see(() => rgRange());
    return {said: (await t.text('#rgbox .olsay')).trim().slice(0, 12), within: x => x.at >= r.first && x.at <= r.last};
  },
  async video(t) {
    await film(t); await t.open(t.notes.film);
    await t.press('#rgn');
    const i = t.notes.doubts.video[0].at, only = async () => [(await t.text('#rgfrom')).split(',')[0], (await t.text('#rgto')).split(',')[0], await t.see(() => [...document.querySelectorAll('#segs .seg.rgpick')].map(x => +x.dataset.i))];
    await caption(t, i);
    const v = await t.see(() => document.querySelector('#rgfromt').value), put = async (id, v) => { await t.press(id); await t.key('Control+a'); await t.type(null, v); await t.key('Enter'); };
    t.has(v, /^\d+:\d\d$/, 'a caption clicked: its time is in the field');
    await put('#rgfromt', v); await put('#rgtot', v);
    t.eq(await only(), [`caption ${i}`, `caption ${i}`, [i]], 'the time typed as both ends: that caption alone, marked');
    await put('#rgtot', '7:75');
    t.eq(await t.attr('#rgtot', 'aria-invalid'), 'true', 'a time that is none is refused'); t.has(await t.text('#rgsum'), 'm:ss or h:mm:ss', 'and it says how one is written');
    await put('#rgtot', v);
    t.eq(await only(), [`caption ${i}`, `caption ${i}`, [i]], 'the stretch is kept');
    return {said: 'caption ' + i, within: x => x.at === i};
  }};

/* the dialog in the page's look: its ink, its buttons, its fields, inside the window, read from the left */
async function looks(t, is) {
  const m = await t.see(() => {
    const box = document.querySelector('.pr-box'), S = getComputedStyle(box), i = document.createElement('i'); i.style.color = getComputedStyle(document.body).getPropertyValue('--accent'); document.body.appendChild(i); const accent = getComputedStyle(i).color; i.remove();
    const a = box.appendChild(document.createElement('a')); a.href = '/dictionary/'; a.textContent = 'x'; a.id = 'a-link'; const r = box.getBoundingClientRect();
    [...box.querySelectorAll('button')].filter(b => b.getClientRects().length).forEach((b, k) => { b.setAttribute('data-b', k); });
    return {link: getComputedStyle(a).color === accent, dir: S.direction, align: getComputedStyle(box.querySelector('h2, p')).textAlign, out: r.left < 0 || r.right > innerWidth + 1 || document.documentElement.scrollWidth > innerWidth + 1,
      bare: [...box.querySelectorAll('[data-b]')].filter(b => { const c = getComputedStyle(b); return parseFloat(c.borderTopLeftRadius) < 5 || c.backgroundColor !== (b.classList.contains('primary') ? accent : S.backgroundColor); }).map(b => b.textContent.trim()),
      n: box.querySelectorAll('[data-b]').length, fields: [...box.querySelectorAll('input[type=number]')].filter(f => getComputedStyle(f).backgroundColor !== S.backgroundColor).length};
  });
  const faint = []; for (const s of [BOX, '#a-link', ...Array.from({length: m.n}, (_, k) => `[data-b="${k}"]`)]) { const c = await contrast(t, s); if (c < 4.5) faint.push([s, c]); }
  await t.see(() => document.querySelector('#a-link').remove());
  t.eq([faint, m.link], [[], true], is + 'its words can be read, a link in it as the page\'s are');
  t.eq([m.bare, m.n > 0, m.fields], [[], true, 0], is + 'its buttons and its fields are the page\'s, the one that goes on in its colour');
  t.eq([m.out, m.dir, /right|end/.test(m.align)], [false, 'ltr', false], is + 'it is inside the window, and reads from the left over a page that may not');
}

for (const kind of ['book', 'video'])
  page(`glosses: a stretch of a ${kind} reviewed`, opts, async t => {
    const {said, within} = await PICK[kind](t), all = t.notes.doubts[kind], inside = all.filter(within).map(x => x.fa);
    t.ok(inside.length > 0 && inside.length < all.length, '(some of the doubts are in the stretch, and some are not)', [inside, all]);
    await t.press('#rgreview');
    t.has(await t.text('label[for=pr-ppart]'), said, 'the stretch is offered under the name the sheet has for it');
    t.eq(await t.see(() => document.querySelector('#pr-ppart').checked), true, 'and is the choice made');
    const part = await numbers(t);
    await t.press('#pr-pwhole');
    const whole = await numbers(t);
    t.eq([part[0], whole[0], part[1] < whole[1]], [inside.length, all.length, true], 'its numbers are the stretch\'s, and the whole\'s when that is asked for');
    await t.press('#pr-ppart');
    t.eq(await numbers(t), part, 'and back');
    await button(t, 'Prepare the folder');
    t.ok((await t.text(BOX + ' .pr-path')).trim().length > 0, 'prepared: where the folder is');
    const [f] = await t.later('the folder');
    t.eq([f.asked.length > 0, f.asked.filter(x => !inside.includes(x))], [true, []], 'which holds doubts of the stretch, and no other');
    t.has(f.says, new RegExp(`^Part of the ${kind} asked: (?!the whole)`, 'm'), 'and says which part it is of');
    await t.press('#pr-pwhole'); await button(t, 'Prepare the folder again');
    t.has(await t.text(BOX), 'still open', 'another part while one is open is refused, and it says why');
    t.eq((await t.later('the folder')).map(x => x.asked), [f.asked], 'the folder is as it was');
    t.page.once('dialog', d => d.accept());
    await button(t, 'Remove this review folder');
    t.eq(await t.later('the folder'), [], 'removed, it is gone');
  });
for (const dark of [false, true]) for (const width of [1280, 390])
  page(`glosses: the review's dialog, ${width} px, ${dark ? 'dark' : 'light'}`, {...opts, dark}, async t => {
    await t.resize(width, 844);
    await t.open(t.notes.reader); await t.see(d => { Parseh.theme.set(d ? 'dark' : 'light'); }, dark);
    await t.see(() => document.querySelector('#rgn').click()); await t.settle();
    await t.press('#rgreview');
    t.ok(await numbers(t), 'it says what Parseh was unsure of', await t.text(BOX));
    await looks(t, '');
    if (width < 600) { const h = await t.see(() => [...document.querySelectorAll('.pr-box button')].find(b => /Close/.test(b.textContent)).getBoundingClientRect().height); t.ok(h >= 44, 'Close is large enough for a finger', h); }
  });
page('glosses: a review, on a device', {...opts, scene: 'glosses-review/on a device', form: 'phone'}, async t => {
  await t.open(t.notes.reader); await t.see(() => { Parseh.theme.set('light'); });
  await t.settle(); await t.see(() => document.querySelector('#rgn').click()); await t.settle();                    // (a row of the app's gear)
  await t.press('#rgreview');
  t.has(await t.text(BOX), 'in a folder on a computer, so a computer you have paired prepares it', 'pressed in the sheet of a stretch, it says where a review is done');
  t.ok(await numbers(t), 'and what Parseh was unsure of', await t.text(BOX));
  await looks(t, '');
  const h = await t.see(() => [...document.querySelectorAll('.pr-box button')].find(b => /Close/.test(b.textContent)).getBoundingClientRect().height);
  t.ok(h >= 44, 'Close is large enough for a finger', h);
});
