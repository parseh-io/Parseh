// SPDX-License-Identifier: GPL-3.0-or-later
/* "YOUR BOOKS AND VIDEOS" ON A PAIR'S PAGE (lib/words.js, lib/wordspage.py shelf_view): which of them the pack uses -- now, and at its next build.  What is
   asked after each choice is asked of the door itself, every exercise to the end. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-shelf/' + scene, form, open: true});
const BOOK = 'book:cane-gatto', GOOD = 'video:vgood', BAD = 'video:vbad', LATER = 'video:vlater';
const BAD_TEXT = ['palla rossa', 'beve il latte', 'pesce di Tom', 'porta il pesce', 'pesce del vicino', 'blue house', 'sings a song', 'flies over the sofa', 'to the moon', 'sings all day'];
const GOOD_TEXT = ['salta sopra il muro', 'guarda la pioggia', 'jumps over the high wall', 'watches the rain'];
const rows = (t, part) => t.see(p => [...document.querySelectorAll(`[data-part="${p}"]`)].map(l => [l.dataset.shelfTopic, l.querySelector('input').checked, l.querySelector('input').disabled, l.textContent.replace(/\s+/g, ' ').trim()]), part);
const ticks = async (t, part) => Object.fromEntries((await rows(t, part)).map(r => [r[0], r[1]]));
const box = (part, topic) => `[data-part="${part}"][data-shelf-topic="${topic}"] span`, videos = (part, to) => `[data-wd-shelf-part="${part}"] [data-wd-shelf-videos="${to}"]`;
const open = async t => { await t.press('[data-wd-shelf] summary'); };
const REBUILD = '[data-wd-shelf-rebuild]', LATE = part => `[data-wd-shelf-part="${part}"] [data-wd-shelf-later]`;
// what the door asked: whose sentences, and whose words are anywhere in what the page is given
const from = (got, v) => got.filter(x => x[1].startsWith(`chunk:${v}`)).length, holds = (got, texts) => got.filter(x => texts.some(s => x[2].includes(s))).length;
const words = got => ['cane', 'gatto', 'pesce'].filter(w => !got.some(x => x[0] === w));

page('shelf: every one is used until it is left out', at('pair'), async t => {
  await open(t);
  const all = {[BOOK]: true, [GOOD]: true, [BAD]: true};
  t.eq([await ticks(t, 'study'), await ticks(t, 'build')], [all, all], 'the book and the videos are ticked, now and at the next build');
  t.eq((await rows(t, 'study')).map(r => r[3]), ['Il cane e il gatto book · 2 sentences in the pack', 'Un buon film video · 2 sentences in the pack', 'Un film tradotto male video · 5 sentences in the pack'], 'each says what it is and how much it gives');
  t.eq([await t.text('[data-wd-shelf-gone="study"]'), await t.count(REBUILD)], ['Every word still has a sentence.', 0], 'nothing is missing, and nothing to build');
  t.eq(await t.texts('[data-wd-shelf-videos="off"]'), ['Books only: leave out every video now', 'Books only: leave out every video at the next build'], 'Books only says when it counts');
  const got = await t.later('the bad video');
  t.eq([got.length >= 3, from(got, 'vbad') === got.length, holds(got, BAD_TEXT) === got.length], [true, true, true], 'the badly glossed video is asked from');
  await t.open('/words/it-en/study?topic=video%3Avbad&only=1');
  t.ok(holds([['', '', await t.text('#study-stage')]], BAD_TEXT) === 1, 'and the study page shows its sentence', await t.text('#study-stage'));
});
page('shelf: books only, now', at('pair'), async t => {
  await open(t);
  await t.press(videos('study', 'off'));
  t.eq((await rows(t, 'study')).map(r => r.slice(0, 3)), [[BOOK, true, false], [GOOD, false, true], [BAD, false, true]], 'every video is unticked, and held so');
  t.eq(Object.values(await ticks(t, 'build')), [true, true, true], 'the next build keeps its own choice');
  t.eq([await t.text('[data-wd-shelf-gone="study"]'), await t.shown(LATE('study'))], ['1 word has no sentence left: it is asked without one where this pair allows the word alone, else not at all.', true], 'a word that had no other sentence is counted; a video glossed later is spoken of');
  const got = await t.later('every exercise');
  t.eq([words(got), from(got, 'v'), holds(got, [...BAD_TEXT, ...GOOD_TEXT])], [[], 0, 0], 'the words are asked, and nothing of any video');
  t.eq(got.filter(x => x[0] === 'pesce').map(x => x[1]), [''], 'the word with no sentence left is asked by itself');
  await t.press(videos('study', 'on'));
  t.eq(Object.values(await ticks(t, 'study')), [true, true, true], 'Use every video: all ticked again');
  t.ok(from(await t.later('the bad video'), 'vbad') >= 3, 'and asked from again');
});
page('shelf: one video, now', at('pair'), async t => {
  await open(t);
  const file = await t.later("the pack's file");
  await t.press(box('study', GOOD));
  t.eq(await ticks(t, 'study'), {[BOOK]: true, [GOOD]: false, [BAD]: true}, 'one video unticked');
  const got = await t.later('every exercise');
  t.eq([words(got), from(got, 'vgood'), holds(got, GOOD_TEXT), from(await t.later('the good video'), 'vgood')], [[], 0, 0, 0], 'the words are asked, and nothing of it, not even by its topic');
  await t.press(box('study', GOOD));
  t.eq(Object.values(await ticks(t, 'study')), [true, true, true], 'ticked again, all three are ticked');
  t.ok(from(await t.later('the good video'), 'vgood') >= 2, 'ticked again, its sentences come back');
  t.eq(await t.later("the pack's file"), file, 'the pack was not built again for it');
});
page('shelf: one video, at the next build', at('a build held'), async t => {
  await open(t);
  await t.press(box('build', BAD));
  t.eq([await ticks(t, 'build'), await t.text(REBUILD + ' .wd-warn'), await t.text('[data-wd-shelf-build]')], [{[BOOK]: true, [GOOD]: true, [BAD]: false}, 'The pack does not follow this choice yet.', 'Build it again'], 'unticked, the pack is to be built again');
  await t.press('[data-wd-shelf-build]', {settle: false});
  await t.settle();
  t.eq([await t.text('[data-pack-state="building"]'), await t.count('[data-pack-state="current"], [data-pack-state="behind"]')], ['Building the practice pack again. The pack here still works until the new one is ready.', 0], 'while it is built the page says so');
  t.eq([await t.count(REBUILD + '[data-building]'), await t.count('[data-wd-shelf-build]')], [1, 0], 'here too, with no second button');
  await t.later('the build may end');
  await t.move(30000);
  await t.reload();
  await t.settle();
  if (!await t.shown('[data-wd-shelf-part]')) await open(t);
  t.eq([await ticks(t, 'study'), await t.count(REBUILD)], [{[BOOK]: true, [GOOD]: true}, 0], 'built: the pack has the others only');
  t.eq((await rows(t, 'build')).find(r => r[0] === BAD)[3], 'Un film tradotto male video · 5 glossed chunks · not in the pack now', 'and the video is said not to be in it');
  const got = await t.later('every exercise');
  t.eq([from(got, 'vbad'), holds(got, BAD_TEXT), from(await t.later('the bad video'), 'vbad'), from(await t.later('the good video'), 'vgood') >= 2], [0, 0, 0, true], 'nothing of it is asked, and the other video still is');
});
page('shelf: books only at the build, and a video glossed later', at('a video glossed later'), async t => {
  await open(t);
  t.eq([await ticks(t, 'study'), await ticks(t, 'build')], [{[BOOK]: true}, {[BOOK]: true, [GOOD]: false, [LATER]: false, [BAD]: false}], 'the pack has the book alone, and the new video is left out too');
  t.eq([await t.count(REBUILD), await t.shown(LATE('build')), from(await t.later('every exercise'), 'v')], [0, true, 0], 'nothing to build for it, and nothing of a video is asked');
  await t.press(videos('build', 'on'));
  t.eq([Object.values(await ticks(t, 'build')), await t.shown(REBUILD)], [[true, true, true, true], true], 'Use every video: the pack is to be built again');
  await t.press('[data-wd-shelf-build]');
  await t.move(30000);
  await t.reload();
  if (!await t.shown('[data-wd-shelf-part]')) await open(t);
  t.eq(await ticks(t, 'study'), {[BOOK]: true, [GOOD]: true, [LATER]: true, [BAD]: true}, 'built, all four are in it');
});
page('shelf: on a narrow screen', at('pair', 'mobile'), async t => {
  await open(t);
  t.eq([await t.sideways(), (await rows(t, 'study')).length], [0, 3], 'the card fits');
});
page('shelf: books only, at the next build', at('pair'), async t => {
  await open(t);
  await t.press(videos('build', 'off'));
  t.eq([await ticks(t, 'build'), await t.shown(LATE('build'))], [{[BOOK]: true, [GOOD]: false, [BAD]: false}, true], 'every video is unticked for the next build, and one glossed later is spoken of');
  await t.reload();
  if (!await t.shown('[data-wd-shelf-part]')) await open(t);
  t.eq([await ticks(t, 'build'), Object.values(await ticks(t, 'study'))], [{[BOOK]: true, [GOOD]: false, [BAD]: false}, [true, true, true]], 'the choice is kept, and now nothing changes');
});
