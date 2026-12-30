// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK LISTENED TO AND NOT READ (lib/tex2html.py, «listen»): the recording plays from wherever one likes and the text stays as it is; where a passage is folded away the recording waits, ready to
   go on after it; «highlight» marks what is being said and «keep in view» follows it.  The recording is taken to its seconds by the test: `reaches`. */
/* global cur, A, foldRanges, applyFold */
import { page } from '../stage.mjs';
import { reaches, recording } from '../scenes/cloud-hands.mjs';

const book = (name, fn, o = {}) => page('a book listened to: ' + name, {scene: 'recorded/whole-en', form: 'desk', ...o}, async t => { await recording(t); await t.open('/books/english/whole-en/reader/'); await fn(t); });
const how = t => t.see(() => ({at: A.currentTime, on: !A.paused, place: cur, marked: [...document.querySelectorAll('.sub.on-air')].map(e => +e.dataset.s)})), away = t => t.see(() => ['listenfollow', 'listenscroll'].map(i => document.getElementById(i).disabled));
/* the recording plays on from `a` to `b`, a quarter of a second at a time, as a player says it -> where it stopped by itself, or null */
const plays = async (t, a, b) => { for (let x = a; x <= b; x += .25) { await reaches(t, x); if (!(await how(t)).on) { await t.move(300); return x; } } return null; };
const seek = async (t, s) => { await t.see(s => { const e = document.getElementById('seek'); e.value = String(Math.round(s / A.duration * 1000)); e.dispatchEvent(new Event('change', {bubbles: true})); }, s); await t.move(300); };
const fold = (t, p) => t.see(p => { folded = [[p, p]]; foldRanges(); applyFold(); }, p);

book('to a passage folded away, and on after it', async t => {
  t.eq(await away(t), [true, true], 'not listening, “highlight” and “keep in view” are grey'); const {place} = await how(t);
  await t.press('#listen'); t.eq([await t.see(() => document.getElementById('listen').classList.contains('on')), await t.shown('#seekwrap'), await away(t)], [true, true, [false, false]], 'on, it has a bar to go anywhere by');
  await t.press('#play'); t.eq(await plays(t, .25, 20), 7, 'it plays through the pieces and stops where the passage folded away begins, no sooner and no later');
  t.eq(await how(t), {at: 12.5, on: false, place, marked: []}, 'waiting at its end; and in the text nothing has moved and nothing is marked');
  await t.press('#play'); t.eq([(await how(t)).on, await plays(t, 12.5, 39)], [true, null], 'pressed again, it goes on after it, to the end');
});
book('with what is said marked', async t => {
  await t.press('#listen'); await t.press('#listenfollow'); await t.press('#play'); const seen = [];
  for (const x of [1, 3, 4, 6]) { await reaches(t, x); const h = await how(t); seen.push([h.on, h.marked, h.place]); }
  t.eq(seen, [[true, [0], -1], [true, [0], -1], [true, [1], -1], [true, [1], -1]], 'the mark goes from piece to piece with the sound, which does not stop; the place one was reading is not touched');
  await t.press('#listenfollow'); t.eq((await how(t)).marked, [], 'off, there is no mark: nobody was reading anywhere'); await t.press('#play');
  await fold(t, '1:1'); await seek(t, 0); await t.press('#listenfollow'); await t.press('#play');
  t.eq([await plays(t, .25, 20), (await how(t)).marked], [1, []], 'the first passage folded, it waits there and marks nothing'); await t.press('#play'); await reaches(t, 7.25);
  let h = await how(t); t.eq([h.on, h.marked], [true, [2]], 'and after it marks what is said again'); await t.press('#play'); await t.press('#listen'); await fold(t, '1:2');
  await t.press('.sub[data-s="0"]'); await t.move(300); await t.press('#play'); await t.press('#listen'); await t.press('#listenfollow'); await t.press('#play'); await reaches(t, 4.5); h = await how(t); t.eq([h.marked, h.place], [[1], 0], 'a place being read, the mark leaves it');
  await t.press('#listenfollow'); t.eq((await how(t)).marked, [0], 'and goes back to it when it is off');
});
for (const keep of [false, true]) book(keep ? 'kept in view' : 'not kept in view', async t => {
  await t.resize(700, 260); await t.press('#listen'); await t.press('#listenfollow'); if (keep) await t.press('#listenscroll'); await t.see(() => scrollTo(0, 0)); await t.settle(); await t.press('#play');
  await t.see(() => scrollTo(0, 0)); await reaches(t, 1); await t.settle(); await t.see(() => scrollTo(0, 0)); await reaches(t, 4); await t.move(800);
  t.eq([(await how(t)).marked, await t.see(() => scrollY > 0)], [[1], keep], keep ? 'the page goes after the mark' : 'the mark goes on, the page stays');
});
book('from any moment', async t => {
  await t.press('#listen'); await seek(t, 20); t.eq((await how(t)).at, 20, 'the bar takes it there');
  await seek(t, 8); await t.press('#play'); t.eq([(await how(t)).at, await plays(t, 8, 12)], [8, null], 'into the passage folded away too: gone to on purpose, it plays');
  await t.press('#play'); await t.press('#listen'); t.eq([await t.see(() => document.getElementById('listen').classList.contains('on')), await t.shown('#seekwrap'), await away(t)], [false, false, [true, true]], 'off, its bar goes');
  await t.press('.sub[data-s="0"]'); await t.move(300); let h = await how(t); t.eq([h.at, h.on, h.place, h.marked], [1, true, 0, [0]], 'and a piece pressed is read as always: from its beginning');
  await t.press('#cont'); t.eq(await plays(t, 1, 9), 3.5, 'and it stops at its end');
});
