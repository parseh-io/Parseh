// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PAGE THAT GOES AFTER WHAT IS PLAYED, AND THE PHRASE SOMEBODY IS AT (youtube/lib/player.js tick, lib/mobileplayer.js paintSubs, lib/tex2html.py hl): while a phrase's cloud is open, or
   the phrase is pointed at, held or edited, nothing moves under the hand; let go, the page catches up.  The film and the narration are taken to their seconds by the test. */
/* global playSub */
import { page } from '../stage.mjs';
import { reaches, recording, seg, w } from '../scenes/cloud-hands.mjs';

const ID = 'kL9mN1oP3qR', LAST = 6, FAR = 30;              // the last line begins at 28 s
const how = t => t.see(() => { const c = document.getElementById('cloud'), a = document.querySelector('.seg.on-air'), r = a && a.getBoundingClientRect(), b = document.querySelector('#playerwrap').getBoundingClientRect();
  return {cloud: !c.hidden, line: a && +a.dataset.i, seen: !!r && r.top < innerHeight - 20 && r.bottom > b.bottom + 20, at: Math.round(scrollY)}; });
const video = (name, o, fn) => page('a video: ' + name, {scene: 'cards', youtube: {[ID]: {length: 45}}, storage: {yt_hoverpause: '0', ...o.storage}, form: o.form || 'desk', mobile: o.mobile, refusals: [/waveform\.json$/]}, async t => {
  await t.open(`/youtube/v/${ID}/`); if (o.size) await t.resize(...o.size); await t.tube.person('play'); await t.tube.person(['seek', 7]); await t.move(1500); await fn(t); });
/* a phrase brought under what is pinned over the text, with a line of room over it */
const middle = async (t, sel) => { await t.see(s => { const e = document.querySelector(s).getBoundingClientRect(), roof = Math.max(...[...document.querySelectorAll('header, #playerwrap')].map(x => x.getBoundingClientRect()).filter(r => r.top < innerHeight / 2 && r.left < e.right && r.right > e.left).map(r => r.bottom), 0); scrollBy({top: e.top - roof - 40, behavior: 'instant'}); }, sel); await t.settle(); };
/* (the stage's own `over` and `press` bring a thing to the middle first, which is under the film) */
const over = async (t, sel) => { await middle(t, sel); const {x, y} = await t.at(sel); await t.page.mouse.move(x, y); await t.settle(); };
const taps = async (t, sel) => { await middle(t, sel); await t.press(sel, {scroll: false}); };
const away = async t => { await t.page.mouse.move(2, 2); await t.settle(); };
const goes = async (t, s = FAR) => { await t.tube.person(['seek', s]); await t.move(1500); };
const SMALL = {size: [900, 600]};
const stays = (t, was, now, what) => t.eq([now.line, now.cloud, now.at], [LAST, true, was.at], what);
const catches = async (t, what) => { await t.move(2000); const h = await how(t); t.eq([h.line, h.cloud, h.seen], [LAST, false, true], what); };

video('the line played, with nobody at a phrase', SMALL, async t => {
  await away(t); const was = await how(t); await goes(t); const h = await how(t);
  t.eq([was.line, h.line, h.seen, h.at > was.at], [1, LAST, true, true], 'the page goes to it');
});
video('a cloud open under the mouse', SMALL, async t => {
  await over(t, seg(1)); const was = await how(t); await goes(t);
  stays(t, was, await how(t), 'the film is at another line, and the phrase and its cloud are where they were');
  await goes(t, 16); await goes(t); stays(t, was, await how(t), 'nor does the line after that one move them');
  await away(t); await catches(t, 'the cloud closed, the page catches up');
});
video('a cloud open, and the page moved by hand meanwhile', SMALL, async t => {
  await over(t, seg(1)); await goes(t); await t.page.mouse.wheel(0, 40); await t.settle(); const was = await how(t); await away(t); await t.move(4000);
  t.eq([(await how(t)).at, (await how(t)).cloud], [was.at, false], 'the page stays where the person has put it');
});
video('a phrase being written', SMALL, async t => {
  await over(t, seg(1)); await t.press('#cloud .mkedit'); await away(t); const was = await how(t); await goes(t);
  t.eq([(await how(t)).at, (await how(t)).line, await t.shown('#cloud .esave')], [was.at, LAST, true], 'the page does not leave the phrase its form is for');
  await t.press('#cloud .ecancel'); await away(t); await catches(t, 'the form closed, the page catches up');
});
video('the glosses under the line, and a phrase just pointed at', {...SMALL, storage: {yt_below: '1'}}, async t => {
  await over(t, '.seg[data-i="1"] .fa .w'); const was = await how(t);
  await t.tube.person(['seek', FAR]); await t.move(500); t.eq([(await how(t)).line, (await how(t)).at], [LAST, was.at], 'the row it lights is not taken away');
  await t.move(4000); t.eq((await how(t)).seen, true, 'a mouse left lying there does not keep the page for ever');
});
for (const form of ['phone', 'tablet']) video(`${form}: a cloud a finger opened`, {form, size: form === 'tablet' ? [768, 800] : undefined}, async t => {
  await taps(t, seg(1)); const was = await how(t); t.eq(was.cloud, true, `${form}: the tap opens it`); await goes(t);
  stays(t, was, await how(t), `${form}: it stays, and the phrase under it`);
  await t.press(seg(1), {scroll: false}); await catches(t, `${form}: closed, the page catches up`);
});
video('a finger down on a phrase', {form: 'phone'}, async t => {
  await middle(t, seg(1)); const b = await t.box(seg(1)), at = {x: b.left + b.w / 2, y: b.top + b.h / 2}, touch = (type, touchPoints) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints});
  const was = await how(t); await touch('touchStart', [at]); await t.move(300); await goes(t); const h = await how(t);
  t.eq([h.line, h.at, await t.count('.wt-menu')], [LAST, was.at, 1], 'the page waits, and the finger has its menu');
  await touch('touchEnd', []); await t.move(1500); t.eq([(await how(t)).at, await t.count('.wt-menu')], [was.at, 1], 'the finger lifted, the menu is still where the word is');
  await t.page.touchscreen.tap(20, b.H - 20); await t.settle(); await t.move(2500); t.eq([(await how(t)).seen, await t.count('.wt-menu')], [true, 0], 'the menu gone, the page catches up');
});
video('the line over the film, on the whole screen', {form: 'phone-sideways', mobile: true}, async t => {
  await t.press('.m-vfull'); await t.move(600); const phrase = '.m-subs .m-subline .w', line = () => t.see(() => [+document.querySelector('.m-subs .m-subline').dataset.i, !document.getElementById('cloud').hidden]);
  await t.press(phrase); t.eq(await line(), [1, true], 'a tap on it opens its cloud'); await goes(t); t.eq(await line(), [1, true], 'the line said moves on, and the one being looked at stays with its cloud');
  await t.press(phrase); await t.move(1000); t.eq(await line(), [LAST, false], 'closed, the line is the one being said');
});
for (const form of ['desk', 'mobile']) for (const by of form === 'desk' ? ['listened to', 'read on by itself'] : ['read on by itself']) page(`a book: ${form}: ${by}, with a cloud open`, {scene: 'recorded/whole-en', form}, async t => {
  const desk = form === 'desk', of = `${form}, ${by}: `, read = () => t.see(() => ({marked: [...document.querySelectorAll('.sub.on-air')].map(e => +e.dataset.s)[0], at: Math.round(scrollY), cloud: !document.getElementById('cloud').hidden,
    seen: [...document.querySelectorAll('.sub.on-air')].every(e => { const r = e.getBoundingClientRect(); return r.bottom > 60 && r.top < innerHeight - 60; })}));
  await recording(t); await t.open('/books/english/whole-en/reader/'); await t.resize(...desk ? [700, 300] : [412, 330]);
  await t.see(() => { document.body.classList.add('hovermode'); const p = document.createElement('p'); p.style.height = '900px'; document.querySelector('.sub[data-s="1"]').before(p); });      // (the next piece is far down the page)
  if (by === 'listened to') { for (const b of ['#listen', '#listenfollow', '#listenscroll', '#play']) await t.press(b); await reaches(t, 1); } else { await t.see(() => { playSub(0, false); }); await reaches(t, 1.2); }
  if (desk) await over(t, w(0)); else await taps(t, w(0)); const was = await read(); t.eq([was.marked, was.cloud], [0, true], of + 'the first piece is said, and a cloud is open on a phrase of it');
  await reaches(t, by === 'listened to' ? 4.2 : 3.6); await t.move(1500); let h = await read(); t.eq([h.marked, h.at, h.cloud], [1, was.at, true], of + 'the next one is said, far down the page, and the phrase and its cloud stay');
  if (desk) await away(t); else await t.press(w(0), {scroll: false}); await t.move(2500); h = await read(); t.eq([h.marked, h.cloud, h.seen], [1, false, true], of + 'the cloud closed, the page catches up');
});
video('a mouse that has left the phrase', SMALL, async t => {
  await over(t, seg(1)); const was = await how(t); await away(t); await t.tube.person(['seek', FAR]); await t.move(900); const h = await how(t); t.eq([h.line, h.at > was.at], [LAST, true], 'holds the page no more: it goes to the line at once');
});
for (const [what, move] of [['the scroll bar', t => t.see(() => scrollBy(0, 60))], ['a key', t => t.page.keyboard.press('PageDown')]]) video(`a cloud open, and the page moved with ${what}`, SMALL, async t => {
  await over(t, seg(1)); await goes(t); await move(t); let was = null; for (let same = 0; same < 3;) { await t.move(200); const h = await how(t); same = was && h.at === was.at ? same + 1 : 0; was = h; }      // (a key's scroll glides)
  await away(t); await t.move(4000); t.eq((await how(t)).at, was.at, `it stays where ${what} has put it`);
});
