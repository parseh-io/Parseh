// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK READ IN PARTS (lib/tex2html.py): two recordings, each a file with a clock of its own; the player goes from one to the other, and the sheet of the recordings does its work on the one it is
   asked about.  The times by ear on their own sheet: reader-timings.mjs; what a recording covers in a book of chapters: reader-outline.mjs. */
/* global SUBS, NARR, earPaint */
import { page } from '../stage.mjs';
import { inHand } from '../scenes/timing-hands.mjs';
import { recording } from '../scenes/cloud-hands.mjs';

const book = (name, fn, o = {}) => page('a book read in parts: ' + name, {scene: 'recorded/parts-en', form: 'desk', ...o}, async t => { await recording(t); await t.open('/books/english/parts-en/reader/'); await fn(t); });
const file = t => t.see(() => document.getElementById('audio').src.split('/').pop()), now = t => t.see(() => document.getElementById('audio').currentTime), sub = k => `.sub[data-s="${k}"]`;
const item = n => `#nlist .nitem:nth-of-type(${n})`, button = async (t, n, words) => { await t.see(([n, w]) => { document.querySelectorAll('[data-the]').forEach(e => e.removeAttribute('data-the')); [...document.querySelectorAll('#nlist .nitem')[n].querySelectorAll('button')].find(b => b.textContent.trim() === w).dataset.the = ''; }, [n, words]); return '[data-the]'; };
const status = async t => (await t.get('/books/english/parts-en/reader/__narration/status')).narrations, sent = async (t, door) => t.wrote(new RegExp('__narration/' + door)).map(a => a.body);

book('the player', async t => {
  t.eq(await t.see(() => [NARR.map(n => [n.src.split('/').pop(), n.lo, n.hi]), SUBS.map(s => s[3])]), [[['n1.wav', 0, 1], ['n2.wav', 2, 3]], ['n1', 'n1', 'n2', 'n2']], 'the page has both, what each is of, and which one each piece is in');
  t.eq(await file(t), 'n1.wav', 'it starts on the first');
  await t.press(sub(1)); await t.move(300); t.eq([await file(t), await now(t)], ['n1.wav', 3], 'a piece of the first part: the same file, at its second');
  await t.press(sub(2)); await t.move(300); t.eq([await file(t), await now(t)], ['n2.wav', 1], 'a piece of the second: the other file, and the second is that file\'s own');
  await t.press(sub(0)); await t.move(300); t.eq([await file(t), await now(t), await t.shown('#warn')], ['n1.wav', 1, false], 'and back, with no warning');
});
book('the times by ear, from the header', async t => {
  const sheet = async () => { await t.press('#editbyear'); const r = [await t.text('.tl-title'), await inHand(t), await t.texts('.tl-blab')]; await t.key('Escape'); return r; };
  t.eq(await t.see(() => { const b = document.getElementById('editbyear'); return [b.textContent, b.previousElementSibling.id, b.disabled]; }), ['edit times by ear', 'editmode', false], 'its button is beside “edit times”');
  await t.press(sub(3)); await t.move(300); t.ok(/\bn2\b/.test(await t.attr('#editbyear', 'title')) && /it opens at the subparagraph you are on/.test(await t.attr('#editbyear', 'title')), 'it says which recording it is about');
  let [title, at, all] = await sheet(); t.eq([/n2 · n2\.wav/.test(title), at, all], [true, '2.2', ['2.1', '2.2']], 'the second, at the piece the mark is on');
  await t.press(sub(1)); await t.move(300); [title, at, all] = await sheet(); t.eq([/n1 · n1\.wav/.test(title), at, all], [true, '1.2', ['1.1', '1.2']], 'and the first, gone back to it');
  await t.see(() => { for (const s of SUBS) if (s[3] === 'n1') s[0] = s[1] = null; earPaint(); }); t.eq([await t.see(() => document.getElementById('editbyear').disabled), /has a time yet — align it/.test(await t.attr('#editbyear', 'title'))], [true, true], 'none of its pieces with a time, it is grey and says why');
}, {refusals: [/__clip/]});
book('the sheet of the recordings', async t => {
  await t.later('a third, with no transcript'); await t.press('#narr');
  t.eq(await t.count('#nlist .nitem'), 3, 'a row for each'); const said = await t.text('#nlist .nitem'); t.eq(['n1.wav', 'covers', 'timed'].filter(w => !said.includes(w)), [], 'its file, what it covers and what has a time');
  await button(t, 2, 'align'); t.eq(await t.see(() => document.querySelector('[data-the]').disabled), true, 'with no transcript there is nothing to align it by');
  await t.press('#naddbtn'); t.eq(await t.text('#naddpick .olsay'), 'the whole book', 'one more is of the whole book, till one says otherwise');
  t.eq(await t.see(() => [...document.querySelectorAll('#naddpick li.ol-p')].map(li => [...li.querySelectorAll(':scope > .olr .oltag')].map(x => x.textContent).join())), ['n1', 'n2'], 'and which is of what already is shown; one of the whole book is not');
  await t.press('#naddbtn');
  const two = '#nlist .nitem:nth-child(2) '; await t.press(two + '.ntog'); t.eq(await t.text(two + '[data-x="covsay"]'), 'chapter 1, ¶ 2 · 2 subparagraphs', 'a row opened says what it covers, in words');
  await t.press(two + '[data-x="covchg"]'); t.eq(await t.text(two + '.olsay'), 'chapter 1, ¶ 2 · 2 subparagraphs', 'and its outline opens there');
  await t.press(two + '.oltree li.ol-p:nth-of-type(2) > .olr > .oltw'); await t.press(two + '.oltree li.ol-p:nth-of-type(2) li.ol-s:first-child > .olr'); await t.press(two + '[data-x="savecovers"]');
  t.eq((await status(t)).map(n => [n.id, n.lo, n.hi]), [['n1', 0, 1], ['n2', 2, 2], ['n3', 0, 3]], 'changed there, it is that one\'s that changes');
});
book('what a row does', async t => {
  await t.later('a third, with no transcript'); await t.press('#narr');
  await t.press(await button(t, 1, 'align')); t.eq([await t.shown('#naskbox'), t.wrote(/__narration\/align/).length], [true, 0], 'aligned again, it asks first'); await t.press('#naskok');
  t.eq([await t.shown('#naskbox'), (await sent(t, 'align')).map(b => b.narration)], [false, ['n2']], 'and that recording alone is aligned');
  if (!await t.shown('#nlist')) await t.press('#narr');
  await t.press(await button(t, 2, 'estimate times')); t.eq((await sent(t, 'spread')).map(b => b.narration), ['n3'], 'one with no transcript is given a first guess');
  if (!await t.shown('#nlist')) await t.press('#narr');
  await t.press(await button(t, 1, 'remove')); t.eq([await t.shown('#naskbox'), (await status(t)).length], [true, 3], 'taken off the book, it asks'); await t.press('#naskok'); t.eq((await status(t)).map(n => n.id), ['n1', 'n3'], 'and it is gone, and only it');
});
book('what is downloaded, and how large', async t => {
  await t.press('header .dl'); const size = n => 'about ' + (n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : Math.round(n / 1000) + ' kB'), {bundle: b} = await t.get('/books/english/parts-en/reader/__narration/status');
  const says = () => t.see(() => Object.fromEntries([...document.querySelectorAll('.dlsheet .dlsz')].map(e => [e.dataset.shape, e.textContent])));
  t.eq([b.full.media, b.full.media_bytes, b.text.media], [2, 2 * (44 + 96000), 0], 'every recording is in “all of it”');
  t.eq(await says(), {text: size(b.text.bytes), linked: size(b.linked.bytes), full: size(b.full.bytes) + ', nearly all of it the 2 recordings'}, 'each shape says its size, and the last how much of it is sound');
});
page('a book read whole: what is downloaded', {scene: 'recorded/whole-en', form: 'desk', open: true}, async t => { await t.press('header .dl'); t.has(await t.text('.dlsz[data-shape="full"]'), /^about 1\.\d MB, 640 kB of it the recording$/, 'with much beside it: its share; and one is “the recording”'); });
