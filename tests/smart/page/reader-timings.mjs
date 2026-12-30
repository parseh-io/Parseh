// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TIMINGS BY EAR (lib/timeline.js): where one piece of text stops being said and the next starts, moved over a picture of the sound.  One sheet for a book's subparagraphs (two numbers
   each, which may be split) and a video's captions (one each, which may not).  «Estimate the rest»: reader-estimate.mjs. */
import { page } from '../stage.mjs';
import { NO_WAVE, youtube } from '../scenes/books-hands.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';
import { band, BOOK, box, inHand, lines, off, on, put, secs, sheet, shut, span, stat, step, tall, X } from '../scenes/timing-hands.mjs';

const timings = (name, at, fn, o = {}) => page('the timings: ' + name, {scene: 'timings/' + at, form: 'desk', open: true, refusals: [...NO_SOUND, NO_WAVE], ...o}, fn);
const ROW = '#nlist .nitem [data-x="byear"]';
const book = async t => { if (!await t.shown('#nlist')) await t.press('#narr'); await sheet(t, ROW); };
const labels = t => t.see(() => [...document.querySelectorAll('.seg .lab')].map(b => b.textContent.trim().split(':').reduce((a, c) => a * 60 + +c, 0)));

timings('where they open in a book', 'book', async t => {
  await t.press('.sub[data-s="3"]'); await t.press('#editbyear');
  t.eq([/^by ear — /.test(await t.text('.tl-title')), await inHand(t), await t.see(() => document.getElementById('editbyear').previousElementSibling.id)], [true, '2.2', 'editmode'], 'from the header, at the subparagraph the mark is on');
  await shut(t); await t.press('#narr');
  t.eq([await t.texts('#nlist .nitem .nacts button'), await t.see(s => document.querySelector(s).disabled, ROW)], [['align', 'estimate times', 'by ear', 'remove'], false], 'and from the recording\'s own row, before “remove”');
  await sheet(t, ROW);
  t.eq([await t.texts('.tl-blab'), await t.count('.tl-edge'), await lines(t)], [['1.1', '1.2', '2.1', '2.2'], 5, BOOK], 'a block for each subparagraph, named, and a line where each two meet');
  const [here, before, after] = await Promise.all(['now', 'prev', 'next'].map(k => t.text(`.tl-${k} .tl-say`)));
  t.eq([here.startsWith('1.1') && here.length > 8, /nothing before/.test(before), after.startsWith('1.2')], [true, true, true], 'the words of the piece in hand, and of the one on either side');
  await t.press(X('fit')); t.ok(await t.count('.tl-band') < 4, 'fitted, the piece and its neighbours alone');
});
timings('the sound drawn, and nearer and farther', 'book', async t => {
  await book(t); const [loud, quiet] = await tall(t, 3.3, 3.85);
  t.eq([loud > .3, quiet < loud / 3, Math.abs(await span(t) - 8) < .4], [true, true, true], 'a tone stands tall where it sounds and a silence flat; “all” is the whole recording');
  const all = await span(t); await t.press(X('in')); t.ok(await span(t) < all, 'nearer, less of it at once'); await t.press(X('all'));
  await t.key('f'); const byKey = await span(t); await t.press(X('all')); await t.press(X('fit'));
  t.eq([byKey < all, await span(t) === byKey, /\(F\)/.test(await t.attr(X('fit'), 'title'))], [true, true, true], 'F brings it back to the piece in hand, as the button that names it does');
  await t.press(X('all')); await t.key('Control+f'); t.eq(await span(t), all, 'Ctrl+F is left to the browser');
});
timings('a boundary moved', 'book', async t => {
  await book(t); await t.press(band(0));
  const at = await t.see(() => { const s = document.querySelector('.tl-strip').getBoundingClientRect(), e = [...document.querySelectorAll('.tl-edge')].find(n => n.dataset.i === '0' && n.dataset.who === 'e').getBoundingClientRect(), [a, b] = [...document.querySelectorAll('.tl-t')].map(n => n.textContent.split(':').reduce((x, y) => x * 60 + +y, 0)); return {x: (e.left + e.right) / 2, y: (e.top + e.bottom) / 2, sec: (b - a) / s.width}; });
  await t.drag([at.x, at.y], [at.x + 40, at.y]);
  let l = await lines(t); t.near(l.t1[0], 3.9 + 40 * at.sec, .1, 'dragged, the first ends where it was let go');
  t.eq([l.t0[1] === l.t1[0], l.t0[0], l.t1.slice(1)], [true, .8, BOOK.t1.slice(1)], 'the second starts at that same number, and nothing else moved');
  await t.press(band(0)); await t.press(X('split')); await t.press(step('e', '-5')); const cut = l.t1[0]; l = await lines(t);
  t.eq([l.gaps, await t.count('.tl-edge'), await t.text(X('split')), Math.round((l.t0[1] - l.t1[0]) * 100) / 100, l.t0[1]], [1, 6, 'join to the next', .5, cut], 'split, the silence between them is nobody\'s: two lines, and it may be joined again');
  await t.press(X('split')); l = await lines(t); t.eq([l.gaps, l.t1[0] === l.t0[1]], [0, true], 'joined, one number again');
});
timings('the keys', 'book', async t => {
  await book(t); await t.press(band(0));
  for (const [back, on, what] of [[',', '.', 'the comma and the full stop'], ['PageUp', 'PageDown', 'the page keys'], ['[', ']', 'the brackets']]) {
    const seen = []; for (const k of [on, on, back, back]) { await t.key(k); seen.push(await inHand(t)); } t.eq(seen, ['1.2', '2.1', '1.2', '1.1'], what + ' go from piece to piece');
  }
  await t.key(','); t.eq(await inHand(t), '1.1', 'none before the first'); for (let i = 0; i < 6; i++) await t.key('.', {settle: false}); t.eq(await inHand(t), '2.2', 'none after the last');
  await t.press(band(1)); await t.press('.tl-at'); const all = await span(t); for (const k of ['.', ',', 'f', 's', 'e']) await t.key(k);
  t.eq([await inHand(t), await span(t), await t.see(() => document.activeElement.classList.contains('tl-at')), await lines(t)], ['1.2', all, true, BOOK], 'in a box of a time they are letters'); await t.blur();
  t.ok(/take up the piece before and after/.test((await t.texts('.tl-hint')).join(' ')), 'and the sheet says them');
});
timings('into the nearest quiet', 'book', async t => {
  await book(t); await t.press(band(0));
  for (const [from, to] of [['0:03.40', 3.8], ['0:04.40', 4.8], ['0:02.20', 1.8]]) { await put(t, 'e', from); await t.key('s'); t.near(await secs(t, 'e'), to, .06, `from ${from}, S: the middle of the quiet at ${to}`); }
  await put(t, 'e', '0:03.15'); await t.press(X('quiet')); t.near(await secs(t, 'e'), 2.8, .06, 'its button does the same'); t.ok(/nearest stretch where the sound drops away/.test(await t.attr(X('quiet'), 'title')), 'and says so');
  await put(t, 'e', '0:03.90'); await put(t, 's', '0:01.30'); await t.key('s'); t.near(await secs(t, 's'), 1.8, .06, 'the start in hand, the start moves'); t.eq(await secs(t, 'e'), 3.9, 'and the end does not');
  await t.press(box('e')); await t.key('s'); t.eq([/s/.test(await t.see(s => document.querySelector(s).value, box('e'))), (await lines(t)).t1[0]], [true, 3.9], 'typed in the box, s is a letter'); await t.blur(); t.eq(await secs(t, 'e'), 3.9, 'and what is no time goes back to what it was');
});
timings('kept, in a book', 'book', async t => {
  await book(t); await t.press(band(0)); await put(t, 'e', '0:03.40'); await t.press(X('save'));
  const sent = t.wrote(/subtimes\.json/), kept = Object.values((await t.get('/books/english/mini-en/timings.json')).subs).sort((a, b) => a.t0 - b.t0);
  t.eq([await t.count('.tl-root'), sent.length], [0, 1], 'saved, the sheet shuts; one question to the computer');
  t.eq([await t.see(() => SUBS.map(s => [s[0], s[1]])), kept.map(s => [s.t0, s.t1])], Array(2).fill([[.8, 3.4], [3.4, 5.2], [5.2, 6.5], [6.5, 7.8]]), 'the page and the file have both numbers');
  t.eq([kept[0].src, kept[0].conf], ['manual', 1], 'as put right by hand');
});

/* ---- a video: a caption has a start, and runs until the next */
timings('a film', 'film', async t => {
  t.eq([await t.text('#captimes'), await t.see(() => document.getElementById('captimes').previousElementSibling.id), /it opens at the caption you are on/.test(await t.attr('#captimes', 'title'))], ['the timings', 'vidinfo', true], 'its button is beside “video info”');
  await sheet(t, '#captimes'); const [loud, quiet] = await tall(t, 3.3, 3.85);
  t.eq([await lines(t), await t.count(X('split')), loud > .3 && quiet < loud / 3], [{t0: [0, 2, 5], t1: [2, 5, 8], gaps: 0}, 0, true], 'a block a caption, each until the next, nothing to split, the film\'s own sound drawn');
  await t.press(band(1)); await t.press(step('s', '+1')); t.eq(await lines(t), {t0: [0, 3, 5], t1: [3, 5, 8], gaps: 0}, 'a second later, and the one before it follows');
  await t.key(','); const a = await inHand(t); await t.key('.'); t.ok(await inHand(t) !== a, 'the same keys');
  await t.press(X('in')); await t.press(X('in')); const near = await span(t); await t.key('f'); const byKey = await span(t); await t.press(X('fit')); t.eq([byKey !== near, await span(t)], [true, byKey], 'and F');
  await t.press(X('save'));
  t.eq([await t.count('.tl-root'), t.wrote(/api\/times/).length, await labels(t), (await t.get('/youtube/videos/english/street-market-a1b2c3/annotations.json')).segments.map(s => s.start)], [0, 1, [0, 3, 5], [0, 3, 5]], 'saved: the list of captions and the file have it');
});
timings('where they open in a video', 'film', async t => {
  for (const [at, i] of [[5.3, 2], [2.3, 1], [0, 0]]) { await t.see(at => { ParsehPlayer.seek(at); }, at); await t.move(500); await t.press('#captimes'); t.eq(await inHand(t), (await t.texts('.seg .lab'))[i], `at ${at} s, on caption ${i + 1}`); await shut(t); }
});
const YT = '/youtube/v/fA6bK2mQ8sT/';
const second = async t => { while (await t.see(() => document.querySelector('.tl-now .tl-say').textContent.split(' ')[0]) !== (await t.texts('.seg .lab'))[1]) await t.key('.'); };      // the second caption, by the keys: its block is under its own two lines
timings('a video of YouTube\'s', 'youtube', async t => {
  await youtube(t, 40); await t.open(YT); await t.press('#captimes');
  t.eq([await t.shown(X('wave')), await off(t, 'wave', 'by-sound'), /takes as long as the recording does/.test(await t.attr(X('wave'), 'title')), await t.count('.tl-strip.tl-plain')], [true, [false, true], true, 1], 'no sound to draw: it says so, and offers to draw it, naming the cost');
  t.eq([/draw the sound first/.test(await t.attr(X('by-sound'), 'title')), await on(t)], [true, [true, false]], 'by the sound is grey, asking for that first; by the text is in force, whatever was kept');
  await t.press(X('all')); t.eq([await off(t, 'by-sound'), /draw the sound first/.test(await t.attr(X('by-sound'), 'title'))], [[true], true], 'over all of it too');
  await second(t); await t.press(step('s', '+1')); t.eq((await lines(t)).t0, [0, 7, 12, 18, 24, 30], 'a caption moves by its steps all the same');
  await t.key('e'); t.eq([/estimated afresh by the text/.test((await stat(t))[0]), t.wrote(/api\/estimate/).length], [true, 0], 'and E goes by the text, asking nothing'); await shut(t);
  await t.see(() => { Object.defineProperty(navigator, 'userAgentData', {value: undefined, configurable: true}); }); await t.press('#captimes'); t.eq([await off(t, 'wave'), /only Chrome and Edge/.test(await t.attr(X('wave'), 'title'))], [[true], true], 'where a tab cannot be recorded, the offer is grey and says why');
}, {open: false, storage: {tl_estimate_by: 'sound'}});
timings('a sound of YouTube\'s, drawn once', 'youtube', async t => {
  const peaks = Array.from({length: 800}, (_, k) => k >= 200 && k < 240 ? 1 : 0);
  const kept = await t.post('/youtube/api/waveform', {video: 'fA6bK2mQ8sT', rate: 20, peaks}); t.eq([kept.ok, kept.buckets], [true, 800], 'it is kept');
  await youtube(t, 40); await t.open(YT); await sheet(t, '#captimes'); const [loud, quiet] = await tall(t, 11, 30);
  t.eq([await t.shown(X('wave')), loud > .3, quiet < loud / 3, await off(t, 'by-sound'), await on(t)], [false, true, true, [false], [false, true]], 'drawn as it was heard, never offered again, and by the sound is live');
  await second(t); await t.key('e');
  const [q] = t.wrote(/api\/estimate/).map(a => a.body), p = k => Math.round((6 + 34 * (k / 5) ** 1.5) * 100) / 100;
  t.eq([q.video, q.kind, q.texts.length, q.start, q.end, q.wave.rate, q.wave.start, q.wave.peaks], ['fA6bK2mQ8sT', 'point', 5, 6, 40, 20, 6, peaks.slice(120)], 'E: the captions after the line and the picture of that stretch');
  t.eq([(await lines(t)).t0, /^5 pieces after this estimated from the sound — /.test((await stat(t))[0])], [[0, 6, p(1), p(2), p(3), p(4)], true], 'and they start where the answer says');
  await shut(t); await sheet(t, '#captimes'); await second(t); await t.fill('.tl-nx-in', '10'); await t.key('Enter'); await t.key('e');
  const r = t.wrote(/api\/estimate/).map(a => a.body)[1];
  t.eq([r.texts.length, r.start, r.end, r.wave.start, r.wave.peaks], [2, 6, 18, 6, peaks.slice(120, 361)], 'over the next 10 seconds, that stretch\'s picture alone');
  t.eq([(await lines(t)).t0, (await stat(t))[0]], [[0, 6, Math.round((6 + 12 * .5 ** 1.5) * 100) / 100, 18, 24, 30], '2 pieces in the next 12 s (to 0:18.00) estimated from the sound — the boundary between them sits in a pause it heard; nothing outside that stretch moved'], 'the caption at its end, and all after, where they were');
}, {open: false, storage: {tl_estimate_by: 'sound'}});
