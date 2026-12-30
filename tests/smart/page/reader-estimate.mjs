// SPDX-License-Identifier: GPL-3.0-or-later
/* «ESTIMATE THE REST» (lib/timeline.js), BY THE TEXT OR BY THE SOUND, and over the next N seconds alone: everything after the line in hand laid afresh, nothing before it moved, nothing past
   the stretch moved, and nothing at all when it is refused, given up or overtaken by the hand.  The numbers are known to the hundredth: six pieces of the test's own (scenes/timing-hands.mjs
   SIX), and a book and a film whose sound and estimate are the scene's (scenes/reader-timings.py); lib/wavealign.py's own estimate once. */
import { page } from '../stage.mjs';
import { NO_WAVE } from '../scenes/books-hands.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';
import { answers, asked, band, BOOK, estimated, inHand, lines, off, on, put, seconds, sheet, shut, SIX, six, stat, step, X } from '../scenes/timing-hands.mjs';

const estimate = (name, at, fn, o = {}) => page('estimate the rest: ' + name, {scene: 'timings/' + at, form: 'desk', open: true, refusals: [...NO_SOUND, NO_WAVE, ...(o.refused || [])], ...o}, fn);
const SOUND = {storage: {tl_estimate_by: 'sound'}}, r2 = x => Math.round(x * 100) / 100, REST = X('rest');
const book = async t => { if (!await t.shown('#nlist')) await t.press('#narr'); await sheet(t, '#nlist .nitem [data-x="byear"]'); };
const asks = t => t.wrote(/\/(?:__clip|api)\/estimate/).map(a => a.body), nums = l => [l.t0, l.t1, l.gaps];
const STOPPED = ['stopped: nothing was estimated, and nothing moved', false];

/* ---- all of the rest */
estimate('by the text', 'book', async t => {
  await book(t); await t.press(band(1)); await put(t, 'e', '0:04.70'); t.eq(await off(t, 'rest'), [false], 'there is something after it');
  const was = await lines(t); await t.press(band(1)); await t.press(step('e', '+1')); await t.press(step('e', '-1')); await t.key('e'); const l = await lines(t);
  t.eq([l.t0.slice(0, 3), l.t1.slice(0, 2), l.t1[3], l.gaps], [[.8, 3.9, 4.7], [3.9, 4.7], 7.8, 0], 'the pieces up to the line, and the end of all, are where they were');
  t.eq([l.t1[2] === l.t0[3], l.t1[2] !== was.t1[2], l.t1[2] - 4.7 >= .39, 7.8 - l.t0[3] >= .39], [true, true, true, true], 'the rest laid afresh, one against the other');
  await t.press(band(3)); await t.press(step('e', '-')); t.eq(await off(t, 'rest'), [true], 'at the very end there is nothing after'); await t.press(step('s', '+')); t.eq(await off(t, 'rest'), [false], 'at the last one\'s start there is');
});
estimate('the choice', 'book', async t => {
  await book(t);
  t.eq([await t.text(X('by-text')), await t.text(X('by-sound')), await on(t), await off(t, 'by-sound'), await t.see(() => ['by-text', 'by-sound', 'rest'].map(x => document.querySelector(`[data-x="${x}"]`).closest('.tl-est')).every((e, _, a) => e && e === a[0]))], ['by the text', 'by the sound', [true, false], [false], true], 'two ways beside the button, by the text to begin with');
  const seen = []; for (const x of ['by-text', 'by-sound', 'rest']) { const b = await t.box(X(x)); seen.push(b.top >= 0 && b.bottom <= b.H && b.left >= 0 && b.right <= b.W); } t.eq(seen, [true, true, true], 'all on the screen');
  t.eq([/picture of the sound/.test(await t.attr(X('by-sound'), 'title')), /by the text or by the sound/.test(await t.text('.tl-hint'))], [true, true], 'said in words');
  await t.press(X('by-sound')); t.eq([await on(t), await t.see(() => localStorage.getItem('tl_estimate_by')), /from the picture of the sound.*\(E\)/s.test(await t.attr(REST, 'title'))], [[false, true], 'sound', true], 'chosen, the button says which way it goes');
  await shut(t); await book(t); t.eq(await on(t), [false, true], 'and it is kept on this device');
});
estimate('by the sound, in a book', 'book-paused', async t => {
  await book(t); await t.press(band(1)); await t.key('e'); const [q, more] = asks(t);
  t.eq([more, q.narration, q.kind, q.start, q.end, q.texts.map(x => x.trim().length > 3)], [undefined, 'n1', 'span', 3.9, 7.8, [true, true, true]], 'one question: this recording, from the line to the end, the three pieces\' words');
  t.eq(nums(await lines(t)), [[.8, 3.9, 5.46, 6.44], [3.9, 5.07, 6.44, 7.6], 1], 'laid as answered: the pause it heard is nobody\'s, the rest meets');
  t.eq([await stat(t), /\(\d+\)/.test(await t.text(X('save')))], [['3 pieces after this estimated from the sound — 1 of the 2 boundaries sits in a pause it heard; nothing to the left of it moved', false], true], 'it says so, and waits to be saved');
}, SOUND);
estimate('by the sound, from the end of a split one', 'book-made', async t => {
  await book(t); await t.press(band(1)); await t.press(X('split')); await t.press(step('e', '-5')); await t.key('e'); const [q] = asks(t), m = r2(4.7 + 3.1 * .5 ** 1.5);
  t.eq([q.start, q.texts.length, nums(await lines(t)).slice(0, 2)], [4.7, 2, [[.8, 3.9, 4.7, m], [3.9, 4.7, m, 7.8]]], 'from that end, not from the next one\'s start; the piece in hand keeps both its numbers');
}, SOUND);
estimate('while the sound is read', 'book-made', async t => {
  await book(t); await t.press(band(0)); await t.press(step('e', '+')); const hand = await lines(t); await t.press(band(1));
  let held = t.holdAnswer(/__clip\/estimate/); await t.key('e', {settle: false}); await t.drawn();
  t.eq([await stat(t), await off(t, 'by-text', 'by-sound', 'quiet', 'split', 'save'), await t.text(REST), await off(t, 'rest'), /Escape/.test(await t.attr(REST, 'title'))], [['estimating from the sound…', false], Array(5).fill(true), 'stop estimating', [false], true], 'the sheet holds still; the button is the way to stop it');
  t.eq(await t.see(() => [[...document.querySelectorAll('.tl-step')].filter(b => !b.disabled).length, [...document.querySelectorAll('.tl-at')].filter(b => !b.readOnly).length]), [0, 0], 'no step and no box takes anything');
  for (const k of ['ArrowRight', 'e']) await t.key(k, {settle: false}); await t.drawn(); t.eq(await lines(t), hand, 'nor do the keys');
  await held.go(); await t.settle(); const l = await lines(t); t.eq([asks(t).length, l.t0, await off(t, 'by-text')], [1, [...hand.t0.slice(0, 3), 6.12], [false]], 'asked once; the answer is laid and the sheet is live');
  await shut(t); await book(t); await t.press(band(0)); await t.press(step('e', '+')); await t.press(band(1));
  for (const [how, stop] of [['Esc', () => t.key('Escape')], ['the button', () => t.press(REST)]]) {
    held = t.holdAnswer(/__clip\/estimate/); await t.key('e', {settle: false}); await t.drawn(); await stop();
    t.eq([await stat(t), await t.count('.tl-root'), await t.text(REST), await off(t, 'by-text')], [STOPPED, 1, 'estimate the rest', [false]], how + ' gives it up, the sheet stays'); await held.go(); await t.settle();
    t.eq([await lines(t), /\(\d+\)/.test(await t.text(X('save')))], [hand, true], 'its late answer lays nothing; what the hand moved is still to be saved');
  }
  held = t.holdAnswer(/__clip\/estimate/); await t.key('e', {settle: false}); await t.drawn(); await t.press(X('cancel')); await held.go(); await t.settle(); t.eq(await t.count('.tl-root'), 0, 'a sheet shut meanwhile stays shut'); await book(t); t.eq(await lines(t), BOOK, 'and nothing was laid anywhere');
}, SOUND);
estimate('refused by the computer', 'book', async t => {
  await book(t); await t.press(band(1)); await t.later('ffmpeg is gone'); await t.key('e');
  t.eq([await stat(t), await lines(t), await off(t, 'save', 'rest')], [['there is no picture of the sound to estimate from: ffmpeg, which reads the recording, is not installed on this computer', true], BOOK, [true, false]], 'in its own words; nothing moved, nothing to save, and it may be asked again');
}, {...SOUND, refused: [/__clip\/estimate/]});
estimate('where the sound cannot be drawn', 'book', async t => {
  await t.later('ffmpeg is gone'); await book(t);
  t.eq([await off(t, 'by-sound'), /no picture of the sound here.*ffmpeg/s.test(await t.attr(X('by-sound'), 'title')), await on(t)], [[true], true, [true, false]], 'by the sound is grey and says what draws one; by the text is in force');
  await t.press(band(1)); await t.key('e'); t.eq([/estimated afresh by the text/.test((await stat(t))[0]), asks(t).length, await t.see(() => localStorage.getItem('tl_estimate_by'))], [true, 0, 'sound'], 'E goes by the text, asks nothing and forgets no choice'); await shut(t);
  for (const [o, why] of [[{estimate: false}, /rebuild the reader/], [{peaks: 'none'}, /no picture of the sound here/], [{peaks: 'later', kind: 'point'}, /draw the sound first/]]) { await six(t, o); t.eq([await off(t, 'by-sound'), why.test(await t.attr(X('by-sound'), 'title')), await on(t)], [[true], true, [true, false]], `grey, and why: ${why.source}`); }
  await t.press(X('wave')); t.eq([await off(t, 'by-sound'), await on(t)], [[false], [false, true]], 'drawn, it is live, and the choice kept is back in force');
}, {...SOUND, refused: [/__clip\/peaks/]});
estimate('a picture too long to be drawn at once', 'book', async t => {
  await t.later('a picture is of seven seconds at most'); const held = t.holdAnswer(/__clip\/peaks/);
  await t.press('#narr'); await t.press('#nlist .nitem [data-x="byear"]', {settle: false}); for (let i = 0; i < 300 && !(held.seen && await t.count(X('all'))); i++) await t.drawn(); await t.see(() => { document.querySelector('[data-x="all"]').click(); }); await t.drawn(); await held.go(); await t.settle();
  const all = t.wrote(/__clip\/peaks/).map(a => r2(a.body.end - a.body.start));
  t.eq([await t.count('.tl-strip.tl-plain'), Math.max(...all) > 7, all.at(-1) <= 2], [1, true, true], 'all of it has no picture; a short stretch is asked for');
  t.eq([await off(t, 'by-sound'), /ffmpeg/.test(await t.attr(X('by-sound'), 'title')), await on(t)], [[false], false, [false, true]], 'and by the sound stays live: it can be drawn, only not all at once');
  await t.press(band(1)); await t.key('e'); t.eq([asks(t).length, /estimated from the sound/.test((await stat(t))[0])], [1, true], 'E goes by it');
}, {...SOUND, refused: [/__clip\/peaks/]});
estimate('Parseh\'s own estimate', 'book', async t => {
  await book(t); await t.press(band(1)); await t.key('e'); const l = await lines(t), flat = l.t0.flatMap((a, i) => [a, l.t1[i]]);
  t.eq([l.t0.slice(0, 2), l.t1[0], l.t1[3] <= 7.8, flat.map((x, i) => !i || x >= flat[i - 1]), /3 pieces after this estimated from the sound/.test((await stat(t))[0])], [[.8, 3.9], 3.9, true, Array(8).fill(true), true], 'laid in order inside the stretch, nothing before the line moved');
  await shut(t); await book(t); await t.press(band(1)); await seconds(t, '2.5'); await t.key('e'); const s = await lines(t);
  t.eq([s.t0.slice(0, 2), s.t0[3], s.t1[3], s.t1[2] <= 6.5, asks(t)[1].texts.length], [[.8, 3.9], 6.5, 7.8, true, 2], 'and over the next 2.5 seconds, nothing past them');
}, SOUND);

/* ---- the next N seconds */
estimate('the box of seconds', 'book', async t => {
  await book(t); const kept = () => t.see(() => Object.keys(localStorage).sort().join()), before = await kept(), b = await t.box('.tl-nx-in');
  t.eq([await t.see(() => document.querySelector('.tl-nx-in').closest('.tl-est') === document.querySelector('[data-x="rest"]').closest('.tl-est')), b.top >= 0 && b.bottom <= b.H && b.right <= b.W, await t.see(() => document.querySelector('.tl-nx-in').value), /seconds/.test(await t.attr('.tl-nx-in', 'aria-label')), await t.text(REST)], [true, true, '', true, 'estimate the rest'], 'beside the button, empty, saying what it takes');
  for (const [typed, says] of [['30', 'next 30 seconds'], ['1', 'next 1 second'], ['1.0', 'next 1 second'], ['1:30', 'next 90 seconds'], ['1,5', 'next 1.5 seconds'], ['0.25', 'next 0.25 seconds'], ['0.005', 'next 0.01 seconds'], ['', 'rest']]) { await t.fill('.tl-nx-in', typed); t.eq(await t.text(REST), 'estimate the ' + says, `“${typed}”`); }
  await t.fill('.tl-nx-in', '30'); const title = await t.attr(REST, 'title');
  t.eq([/in the next 30 seconds/, /boundary closest/, /Nothing outside that stretch/, /\(E\)/].map(x => x.test(title)), [true, true, true, true], 'the button says what it will do'); t.ok(/in the next 30 seconds, up to the boundary closest to them/.test(await t.text('.tl-hint')), 'and the sheet');
  for (const [typed, says] of [['30', 'next 30 seconds'], ['', 'rest']]) { await t.fill('.tl-nx-in', typed); for (const way of ['text', 'sound']) { await t.press(X('by-' + way)); t.eq((await stat(t))[0], `“estimate the ${says}” now goes by the ${way}`, 'the switch names the button as it reads'); } }
  await t.press(band(1)); await t.blur(); const BAD = 'the box must hold seconds (90 or 1:30) or be empty; nothing was estimated', ZERO = 'the seconds in the box must be above zero, or the box empty; nothing was estimated';
  for (const [typed, words] of [['abc', BAD], ['30 s', BAD], ['-3', BAD], ['1:2:3:4', BAD], ['0', ZERO], ['0.00', ZERO], ['0.004', ZERO]]) { await seconds(t, typed); const said = [await t.text(REST), await t.attr('.tl-nx-in', 'aria-invalid')]; await t.key('e'); t.eq([said, await stat(t), await lines(t)], [['estimate the rest', 'true'], [words, true], BOOK], `“${typed}” is refused, nothing moved`); }
  await t.press(REST); t.eq(asks(t).length, 0, 'nor did the button ask anything'); await t.fill('.tl-nx-in', ''); t.ok(await t.attr('.tl-nx-in', 'aria-invalid') !== 'true', 'emptied, it is right again');
  await t.fill('.tl-nx-in', '5'); await t.key('Enter'); await shut(t); await book(t); t.eq([await t.text(REST), await t.see(() => document.querySelector('.tl-nx-in').value), await kept()], ['estimate the rest', '', [...new Set([...before.split(','), 'tl_estimate_by'])].sort().join()], 'the seconds are kept nowhere');
});
estimate('the keys of the box', 'book', async t => {
  await six(t, {by: 'text'}); await t.key('.'); await t.press('.tl-nx-in'); await t.type('', '1.5'); await t.key(','); t.eq([await inHand(t), await t.see(() => document.querySelector('.tl-nx-in').value)], ['p1', '1.5,'], 'a comma typed there goes to no other piece');
  await seconds(t, '5'); t.eq(await t.see(() => document.activeElement.className.includes('tl-nx-in')), false, 'Enter takes the number'); await t.key('e'); t.ok(/\(\d+\)/.test(await t.text(X('save'))), 'and E lays it');
  await t.press('.tl-nx-in'); await t.key('Enter'); await t.press('.tl-nx-in'); await t.page.keyboard.down('Enter'); await t.page.keyboard.down('Enter'); await t.page.keyboard.up('Enter'); await t.settle();
  t.eq([await t.see(() => window.__saved), await t.count('.tl-root')], [0, 1], 'Enter there, even held down, saves nothing');
  await six(t, {by: 'text', set: {texts: [], t0: [], t1: [], dur: 5}}); await t.key('e'); t.eq(await stat(t), ['there is nothing after this one to estimate', true], 'a sheet with nothing on it says so');
});
/* the line at 3; the cuts after it 6, 8, 12, 13 and the end, 20 */
const CUTS = [[4, 6, 'as near to 6 as to 8: the earlier'], [5, 8, 'on it'], [5.4, 8, 'the nearer'], [7, 8, 'between 8 and 12: the earlier'], [7.1, 12, 'a hair past the middle'], [8.5, 12, 'beyond it'], [1, 6, 'less than a piece is a piece'], [.5, 6, 'so is half a second'], [10, 13, 'on it'], [16, 20, 'nearest the end: all the rest'], [500, 20, 'past the end']];
for (const kind of ['span', 'point']) estimate('where a stretch ends, ' + (kind === 'span' ? 'a book' : 'a video'), 'book', async t => {
  for (const [n, cut, why] of CUTS) t.eq((await estimated(t, {kind, n})).asked, [[3, cut, SIX.texts.slice(1, cut === 20 ? 6 : SIX.t0.indexOf(cut))]], `${n} s from 3 is up to ${cut}: ${why}`);
  const near = {...SIX, t0: [.5, 3, 3.3, 6, 12, 13], t1: [3, 3.3, 6, 12, 13, 20]}; t.eq((await estimated(t, {kind, n: .2, set: near})).asked, [[3, 6, ['aaaaaaaa', 'bbbb']]], 'a cut too near to hold a piece is passed over');
});
estimate('where a stretch ends, to the last decimal', 'book', async t => {
  const S = {texts: ['zero', 'aaaaaaaa', 'bbbb', 'cccc'], t0: [.8, 3.9, 5.2, 6.5], t1: [3.9, 5.2, 6.5, 7.8], dur: 8};
  for (const [n, cut] of [[1.95, 5.2], [3.25, 6.5]]) t.eq((await estimated(t, {n, set: S})).asked[0].slice(0, 2), [3.9, cut], `3.9 + ${n} is halfway: the earlier, ${cut}`);
  for (const [a, cut] of [[42.55, 42.95], [42.6, 43]]) t.eq((await estimated(t, {n: 2.21, set: {texts: SIX.texts, t0: [.5, a, cut, cut + 9.9, cut + 15, cut + 16], t1: [a, cut, cut + 9.9, cut + 15, cut + 16, cut + 30], dur: cut + 30}})).asked[0], [a, r2(cut + 9.9), ['aaaaaaaa', 'bbbb']], `a cut 0.4 s after ${a} is too near`);
  for (const by of ['text', 'sound']) { const N = {...SIX, t0: [.5, 3, 6, 8, 12, 19.7], t1: [3, 6, 8, 12, 19.7, 20]}, r = await estimated(t, {by, n: 5, sel: 5, set: N}); t.eq([r.said, r.bad, r.asked, r.t0, r.t1], ['there is no room between this line and the end', true, [], N.t0, N.t1], `no room before the end, by the ${by}: refused`); }
});
const S633 = [[.5, 3, 6.33, 8, 12, 13], [3, 6.33, 8, 12, 13, 20], 0], S55 = [[.5, 3, 5.5, 8, 12, 13], [3, 5.5, 8, 12, 13, 20], 0];
for (const kind of ['span', 'point']) estimate('a stretch laid, ' + (kind === 'span' ? 'a book' : 'a video'), 'book', async t => {
  for (const [n, want, said] of [[5, S633, '2 pieces in the next 5 s (to 0:08.00)'], [7.1, [[.5, 3, 6, 7.5, 12, 13], [3, 6, 7.5, 12, 13, 20], 0], '3 pieces in the next 9 s (to 0:12.00)'], [4, [SIX.t0, SIX.t1, 0], 'the one piece in the next 3 s (to 0:06.00)']]) { const r = await estimated(t, {kind, by: 'text', n}); t.eq([nums(r), r.said], [want, said + ' estimated afresh by the text; nothing outside that stretch moved'], `by the text, ${n} s: shared by the length of the words`); }
  const even = await estimated(t, {kind, n: 5}); t.eq([nums(even), even.said, await t.text(REST), await t.see(() => document.querySelector('.tl-nx-in').readOnly)], [S55, '2 pieces in the next 5 s (to 0:08.00) estimated from the sound — the boundary between them sits in a pause it heard; nothing outside that stretch moved', 'estimate the next 5 seconds', false], 'by the sound: as answered, and the sheet live');
  t.eq(nums(await estimated(t, {kind, n: 5, shape: 'tail'})), kind === 'span' ? [[.5, 3, 5, 8, 12, 13], [3, 5, 7, 12, 13, 20], 1] : [[.5, 3, 5, 8, 12, 13], [3, 5, 8, 12, 13, 20], 0], kind === 'span' ? 'a pause before the cut splits it there' : 'a caption runs until the cut');
  t.eq(nums(await estimated(t, {kind, n: 5, shape: 'over'})), S55, 'an answer past the cut ends at it');
  const rest = await estimated(t, {kind}), all = await estimated(t, {kind, n: 500}); t.eq([nums(all), all.asked, nums(await estimated(t, {kind, n: 500, shape: 'over'}))], [nums(rest), rest.asked, nums(rest)], 'past the end it is the rest, and ends at the end');
});
estimate('a stretch laid, the rest of it', 'book', async t => {
  const rest = await estimated(t, {by: 'text'}), all = await estimated(t, {by: 'text', n: 16});
  t.eq([nums(all), all.said], [nums(rest), rest.said + ' (the closest boundary to the next 16 seconds is the end, so this is the whole rest)'], 'up to the end it is the rest, and says so');
  t.eq(nums(await estimated(t, {by: 'text', n: 5, press: true})), S633, 'the button does what E does'); t.eq(nums(await estimated(t, {estimate: false, n: 5})), S633, 'with no sound to go by it goes by the text');
  t.eq(nums(await estimated(t, {by: 'text', n: .2, set: {...SIX, t0: [.5, 3, 3.3, 6, 12, 13], t1: [3, 3.3, 6, 12, 13, 20]}})), [[.5, 3, 5, 6, 12, 13], [3, 5, 6, 12, 13, 20], 0], 'two pieces share it where one had no room');
  const T = {...SIX, t1: [3, 6, 7.5, 11, 13, 20]};
  for (const [o, want, what] of [[{by: 'text'}, [[.5, 3, 6.33, 8, 12, 13], [3, 6.33, 8, 11, 13, 20], 1], 'split before: joined at the cut, the one past it as it was'], [{shape: 'tail'}, [[.5, 3, 5, 8, 12, 13], [3, 5, 7, 11, 13, 20], 2], 'by the sound, split again where it heard a pause'], [{}, [[.5, 3, 5.5, 8, 12, 13], [3, 5.5, 8, 11, 13, 20], 1], 'or joined where it heard none']]) t.eq(nums(await estimated(t, {n: 5, set: T, ...o})), want, what);
  const e = await estimated(t, {n: 4, edge: 'e'}); t.eq([e.asked, nums(e)], [[[6, 8, ['bbbb']]], [SIX.t0, SIX.t1, 0]], 'an end in hand: from there, the piece itself untouched');
  const s = await estimated(t, {n: 7, edge: 'e', set: {...SIX, t1: [3, 5, 8, 12, 13, 20]}}); t.eq([s.asked, s.t0, s.t1], [[[5, 12, ['bbbb', 'cccccccccccc']]], [.5, 3, 5, 8.5, 12, 13], [3, 5, 8.5, 12, 13, 20]], 'and from the end of a split one');
});
estimate('a stretch, while the sound is read', 'book', async t => {
  await six(t, {held: true}); await t.key('.'); await seconds(t, '5'); const was = await lines(t), start = async () => { await t.key('e', {settle: false}); await t.drawn(); };
  await start(); t.eq([(await stat(t))[0], await t.text(REST), await t.see(() => { const b = document.querySelector('.tl-nx-in'); return [b.readOnly, b.value]; })], ['estimating the next 5 s from the sound…', 'stop estimating', [true, '5']], 'it says which stretch; the box holds still');
  await t.key('Escape'); t.eq([await stat(t), await t.text(REST)], [STOPPED, 'estimate the next 5 seconds'], 'given up'); await answers(t); t.eq(await lines(t), was, 'its late answer lays nothing');
  const drag = async i => { const b = await t.box(`.tl-edge[data-i="${i}"][data-who="e"]`), x = (b.left + b.right) / 2, y = (b.top + b.bottom) / 2; await t.page.mouse.move(x, y); await t.page.mouse.down(); await start(); await t.page.mouse.move(x + 30, y, {steps: 6}); await t.page.mouse.up(); await answers(t); };
  const MOVED = ['the timings moved while the sound was being read, so nothing was laid', true];
  await drag(0); let l = await lines(t); t.eq([await stat(t), l.t0.slice(2), l.t1.slice(1), l.t0[1] > 3.05, await asked(t)], [MOVED, was.t0.slice(2), was.t1.slice(1), true, Array(2).fill([3, 8, ['aaaaaaaa', 'bbbb']])], 'a line dragged meanwhile: nothing laid, the hand\'s own move kept');
  await t.fill('.tl-nx-in', '7'); t.eq(await t.text(REST), 'estimate the next 7 seconds', 'and the sheet is live');
  await six(t, {held: true, set: {...SIX, t1: [2.5, 6, 8, 12, 13, 20]}}); await t.key('.'); await seconds(t, '5'); const w = await lines(t); await drag(0); l = await lines(t); t.eq([await stat(t), l.t0.slice(1), l.t1.slice(1), l.t1[0] > w.t1[0] + .05], [MOVED, w.t0.slice(1), w.t1.slice(1), true], 'nor when it lies before the stretch');
});
estimate('a stretch of the book itself', 'book-made', async t => {
  const once = async n => { await book(t); await t.press(band(1)); await seconds(t, n); await t.key('e'); const r = [asks(t).at(-1), nums(await lines(t)), (await stat(t))[0]]; await shut(t); return r; }, mid = r2(3.9 + 2.6 * .5 ** 1.5);
  const [q, l, said] = await once('2.5'); t.eq([[q.start, q.end, q.texts.length, q.narration], l, said], [[3.9, 6.5, 2, 'n1'], [[.8, 3.9, mid, 6.5], [3.9, mid, 6.5, 7.8], 0], '2 pieces in the next 2.6 s (to 0:06.50) estimated from the sound — the boundary between them sits in a pause it heard; nothing outside that stretch moved'], 'two and a half seconds: two pieces, up to the fourth');
  const [a, , one] = await once('1'); t.eq([a.end, a.texts.length, one], [5.2, 1, 'the one piece in the next 1.3 s (to 0:05.20) estimated from the sound; nothing outside that stretch moved'], 'one second: one piece');
  const [b, , whole] = await once('50'); t.eq([b.end, b.texts.length, whole.endsWith('(the closest boundary to the next 50 seconds is the end, so this is the whole rest)')], [7.8, 3, true], 'fifty: all the rest');
}, SOUND);
estimate('a film', 'film-made', async t => {
  const once = async n => { await sheet(t, '#captimes'); await t.press(band(1)); if (n) await seconds(t, n); await t.key('e'); const r = [asks(t).at(-1), nums(await lines(t)), (await stat(t))[0]]; await shut(t); return r; }, mid = r2(2 + 6 * .5 ** 1.5);
  const [q, l, said] = await once(); t.eq([q.video, q.kind, q.start, q.end, q.texts.length, 'wave' in q], ['street-market-a1b2c3', 'point', 2, 8, 2, false], 'by the sound: this film, its captions, no picture sent');
  t.eq([l, said], [[[0, 2, mid], [2, mid, 8], 0], '2 pieces after this estimated from the sound — the boundary between them sits in a pause it heard; nothing to the left of it moved'], 'one start a caption, each until the next');
  const [s, sl, one] = await once('1'); t.eq([s.start, s.end, s.texts.length, sl, one], [2, 5, 1, [[0, 2, 5], [2, 5, 8], 0], 'the one piece in the next 3 s (to 0:05.00) estimated from the sound; nothing outside that stretch moved'], 'over one second: the caption in hand alone');
  const [w, wl] = await once('100'); t.eq([w.end, w.texts.length, wl], [8, 2, l], 'over a hundred: the rest');
  await sheet(t, '#captimes'); await t.press(X('by-text')); await t.press(band(0)); await t.press(step('e', '+')); const line = (await lines(t)).t0[1]; await t.key('e'); const x = await lines(t); t.eq([x.t0.slice(0, 2), x.gaps, x.t0[2] !== 5], [[0, line], 0, true], 'by the text too: the caption before the line keeps its start, no silence between any two');
}, SOUND);
