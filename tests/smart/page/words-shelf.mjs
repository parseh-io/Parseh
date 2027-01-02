// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PERSON'S BOOKS AND VIDEOS IN THE DECK, READ BY THE DOOR ITSELF (lib/words.js shelfCard over lib/wordown.py, a0.8.11): what each choice leaves to be
   asked is asked of the door, every exercise to the end; a video glossed, a book changed and one removed while the page is open, with no build. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-shelf/' + scene, form, open: true});
const BOOK = 'book:cane-gatto', GOOD = 'video:vgood', BAD = 'video:vbad', LATER = 'video:vlater';
const BAD_TEXT = ['palla rossa', 'beve il latte', 'pesce di Tom', 'porta il pesce', 'pesce del vicino', 'blue house', 'sings a song', 'flies over the sofa', 'to the moon', 'sings all day'];
const GOOD_TEXT = ['salta sopra il muro', 'guarda la pioggia', 'jumps over the high wall', 'watches the rain'];
const rows = t => t.see(() => [...document.querySelectorAll('.wd-shelf-item')].map(l => [l.dataset.shelfTopic, l.querySelector('input').checked, l.querySelector('input').disabled, l.querySelector('label').textContent.replace(/\s+/g, ' ').trim()]));
const ticks = async t => Object.fromEntries((await rows(t)).map(r => [r[0], r[1]]));
const box = topic => `[data-shelf-topic="${topic}"] label`, videos = to => `[data-wd-shelf-videos="${to}"]`;
// the card open, and every title read
const read = async t => {
  if (!await t.see(() => document.querySelector('[data-wd-shelf]').open)) await t.press('[data-wd-shelf] summary');
  await t.later('everything is read');
  await t.move(20000);
  await t.settle();
};
// what the door asked: whose sentences, and whose words are anywhere in what the page is given
const from = (got, v) => got.filter(x => x[1].startsWith(`chunk:${v}`)).length, holds = (got, texts) => got.filter(x => texts.some(s => x[2].includes(s))).length;
const words = got => ['cane', 'gatto', 'pesce'].filter(w => !got.some(x => x[0] === w));

page('shelf: every one is used until it is left out', at('pair'), async t => {
  await read(t);
  t.eq(await ticks(t), {[BOOK]: true, [GOOD]: true, [BAD]: true}, 'the book and the videos are ticked');
  t.eq((await rows(t)).map(r => r[3]), ['Il cane e il gatto book · 2 glossed chunks · 2 sentences the deck can ask', 'Un buon film video · 2 glossed chunks · 2 sentences the deck can ask', 'Un film tradotto male video · 5 glossed chunks · 5 sentences the deck can ask'], 'each says what it is and how much it gives');
  const got = await t.later('the bad video');
  t.eq([got.length >= 3, from(got, 'vbad') === got.length, holds(got, BAD_TEXT) === got.length], [true, true, true], 'the badly glossed video is asked from');
  await t.open('/words/it-en/study?topic=video%3Avbad&only=1');
  t.ok(holds([['', '', await t.text('#study-stage')]], BAD_TEXT) === 1, 'and the study page shows its sentence', await t.text('#study-stage'));
});
page('shelf: books only', at('pair'), async t => {
  await read(t);
  await t.press(videos('off'));
  t.eq((await rows(t)).map(r => r.slice(0, 3)), [[BOOK, true, false], [GOOD, false, true], [BAD, false, true]], 'every video is unticked, and held so');
  t.ok(await t.shown('[data-wd-shelf-later]'), 'a video glossed later is spoken of');
  const got = await t.later('every exercise');
  t.eq([from(got, 'v'), holds(got, [...BAD_TEXT, ...GOOD_TEXT])], [0, 0], 'nothing of any video is asked');
  await t.later('one more video is glossed');
  await read(t);
  t.eq([(await ticks(t))[LATER], from(await t.later('every exercise'), 'v')], [false, 0], 'a video glossed after it is left out too');
  await t.press(videos('on'));
  await read(t);
  t.eq(await ticks(t), {[BOOK]: true, [GOOD]: true, [LATER]: true, [BAD]: true}, 'Use every video: all ticked again');
  t.ok(from(await t.later('the bad video'), 'vbad') >= 3, 'and asked from again');
});
page('shelf: one video', at('pair'), async t => {
  await read(t);
  const file = await t.later("the pack's file");
  await t.press(box(GOOD));
  t.eq(await ticks(t), {[BOOK]: true, [GOOD]: false, [BAD]: true}, 'one video unticked');
  const got = await t.later('every exercise');
  t.eq([words(got), from(got, 'vgood'), holds(got, GOOD_TEXT), from(await t.later('the good video'), 'vgood')], [[], 0, 0, 0], 'the words are asked, and nothing of it, not even by its topic');
  await t.press(box(GOOD));
  await read(t);
  t.ok(from(await t.later('the good video'), 'vgood') >= 2, 'ticked again, its sentences come back');
  t.eq(await t.later("the pack's file"), file, 'the pack was not built again for it');
});
page('shelf: glossed, changed and removed with the page open', at('pair'), async t => {
  await read(t);
  const file = await t.later("the pack's file");
  await t.later('one more video is glossed');
  await read(t);
  t.eq((await rows(t)).find(r => r[0] === LATER)?.[3], 'Un film nuovo video · 2 glossed chunks · 2 sentences the deck can ask', 'a video glossed comes into the card, and the deck');
  t.ok(from(await t.later('the new video'), 'vlater') >= 2, 'it is asked from');
  await t.later('the book is changed');
  await read(t);
  const got = await t.later('the book');
  t.eq([holds(got, ['watches the cows']) >= 1, holds(got, ['watches the sheep'])], [true, 0], 'a meaning changed in the book is the one asked');
  await t.later('the video is removed');
  await read(t);
  t.eq([LATER in await ticks(t), from(await t.later('every exercise'), 'vlater')], [false, 0], 'removed, nothing of it is left');
  t.eq([await t.later("the pack's file"), await t.count('[data-pack-state="behind"], [data-pack-state="building"]')], [file, 0], 'and all of it with no build, nor the deck called behind');
});
page('shelf: on a narrow screen', at('pair', 'mobile'), async t => {
  await read(t);
  t.eq([await t.sideways(), (await rows(t)).length], [0, 3], 'the card fits');
});
page('shelf: a video that cannot be read says why, on the card and in Study', at('pair', 'mobile'), async t => {
  await t.resize(320, 700);
  await t.later('one more video is glossed');
  await t.later('the video loses its text');
  await read(t);
  const why = 'ts file annotations.json is missing. Put it back, or bring the video here again from a good copy.';
  t.eq([(await t.text(`[data-shelf-topic="${LATER}"] [data-shelf-failed]`)).trim(), await t.sideways()], ['It could not be read into the deck: i' + why, 0], 'the card, in plain words, inside the screen');
  await t.open('/words/it-en/study?topic=video%3Avlater&only=1');
  t.eq([(await t.text('#study-next-due')).trim(), await t.sideways()], ['I' + why + ' Once that is mended, Study goes on by itself.', 0], 'and Study');
});
