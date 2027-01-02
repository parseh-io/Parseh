// SPDX-License-Identifier: GPL-3.0-or-later
/* "YOUR BOOKS AND VIDEOS": ONE CHOICE A TITLE, AND THE WORDS THE DECK DOES NOT HAVE (a0.8.11; lib/words.js shelfCard, missingWords) -- what the card
   says while a title is read, and when it cannot be; the deck following a change with the page open; a missing word added from its own button. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-titles/' + scene, form, open: true});
const BOOK = '[data-shelf-topic="book:cane-gatto"]', VIDEO = '[data-shelf-topic="video:vgood"]';
const open = async t => { if (!await t.see(() => document.querySelector('[data-wd-shelf]').open)) await t.press('[data-wd-shelf] summary'); await t.settle(); };
const text = async (t, sel) => (await t.text(sel)).replace(/\s+/g, ' ').trim();

page('titles: one box each, what it gives, and nothing to build', at('two titles'), async t => {
  await open(t);
  t.eq([await text(t, BOOK + ' label'), await text(t, VIDEO + ' label')],
    ['Il cane e il gatto book · 12 glossed chunks · 7 sentences the deck can ask', 'Un buon film video · 4 glossed chunks · 2 sentences the deck can ask'], 'each title once, with the sentences the deck can ask');
  t.eq([await t.count('[data-wd-shelf] input[type=checkbox]'), await t.count('[data-wd-shelf-build], [data-wd-shelf-rebuild]')], [2, 0], 'one choice a title, and no build asked for');
  t.ok(/there is nothing to build/.test(await text(t, '[data-wd-shelf-itself]')), 'the card says that a change comes in by itself');
  t.eq([await text(t, BOOK + ' [data-shelf-missing]'), await t.count(VIDEO + ' [data-shelf-missing]')], ['3 words the deck does not have', 0], 'the words the deck does not have are named where there are some');
});
page('titles: a title is left out, and Books only', at('two titles'), async t => {
  await open(t);
  await t.press(BOOK + ' label');
  t.eq([(await t.later('what was asked of it')).at(-1), await text(t, BOOK + ' label'), await t.count(BOOK + ' [data-shelf-missing]')],
    [['choose', {off: ['book:cane-gatto'], videos: true}], 'Il cane e il gatto book · 12 glossed chunks', 0], 'left out: one choice sent, and nothing said of what it would give');
  await t.press('[data-wd-shelf-videos="off"]');
  t.eq([(await t.later('what was asked of it')).at(-1)[1], await t.see(s => document.querySelector(s).disabled, VIDEO + ' input'), await t.shown('[data-wd-shelf-later]')],
    [{off: ['book:cane-gatto'], videos: false}, true, true], 'Books only keeps the other choice, holds the videos, and speaks of later ones');
  await t.press('[data-wd-shelf-videos="on"]');
  t.eq((await t.later('what was asked of it')).at(-1)[1], {off: ['book:cane-gatto'], videos: true}, 'Use every video');
});
page('titles: read while the page is open', at('two titles'), async t => {
  await open(t);
  await t.later('the book is being read');
  await t.move(20000);
  t.eq(await text(t, BOOK + ' [data-shelf-reading]'), 'Being read into the deck…', 'the title says it is being read');
  await t.later('the book has been read');
  await t.move(3000);
  await t.settle();
  t.eq([await text(t, BOOK + ' label'), await t.count('[data-shelf-reading]')], ['Il cane e il gatto book · 13 glossed chunks · 8 sentences the deck can ask', 0], 'and then what it gives now, with nothing pressed');
  await t.later('the book is gone');
  await t.move(20000);
  await t.settle();
  t.eq([await t.count(BOOK), await t.count(VIDEO)], [0, 1], 'a book removed leaves the card');
});
page('titles: one that could not be read', at('two titles'), async t => {
  await t.later('the book cannot be read');
  await open(t);
  t.eq(await text(t, BOOK + ' [data-shelf-failed]'), 'It could not be read into the deck: its chapter 2 is damaged.', 'it says why');
  await t.press(BOOK + ' [data-shelf-read]');
  t.eq([(await t.later('what was asked of it')).at(-1), await text(t, BOOK + ' [data-shelf-reading]')], [['wanted', 'book:cane-gatto'], 'Being read into the deck…'], 'Read it again asks for that title');
});
page('titles: a field being written in is left alone', at('two titles'), async t => {
  await open(t);
  await t.see(() => { const i = document.createElement('input'); i.id = 'hand'; document.querySelector('[data-wd-shelf]').before(i); i.focus(); i.value = 'half a wo'; });
  await t.later('the book has been read');
  await t.move(20000);
  await t.settle();
  t.eq(await t.see(() => (document.querySelector('#hand') || {}).value), 'half a wo', 'what is being typed on the page is not drawn away');
});
page('titles: a word the deck does not have is added from its button', at('two titles'), async t => {
  await open(t);
  await t.press(BOOK + ' [data-shelf-missing]');
  t.eq((await t.texts('.wd-missing-row')).map(x => x.replace(/\s+/g, ' ').trim()), ['parola000 3 timesLa parola000 del pastore.Add this word', 'parola001 twiceLa parola001 del pastore.Add this word', 'parola002 onceLa parola002 del pastore.Add this word'], 'each word with its number, its chunk and its own button');
  await t.press('.wd-missing-row [data-missing-add]');
  t.eq([await t.see(() => document.querySelector('[data-add-q]').value), await t.see(() => document.querySelector('[data-sent]').value), await text(t, '[data-wd-add-chunk]')],
    ['parola000', 'La parola000 del pastore.', "In Il cane e il gatto: La parola000 del pastore. The shepherd's word 0."], 'Add a word is filled in, the chunk as their own sentence');
  const to = await t.see(() => document.querySelector('[data-wd-add-sentence]').getAttribute('href'));
  t.eq(to, '/words/it-en/sentences/new?src=La%20parola000%20del%20pastore.&dst=The%20shepherd\'s%20word%200.', 'and its two sides go to a sentence of their own');
  await t.see(() => { document.querySelector('[data-own]').value = 'word'; });
  await t.press('[data-add-go]');
  await t.settle();
  t.eq((await t.texts('.wd-missing-word b')), ['parola001', 'parola002'], 'added, it leaves the list, which is there again');
  await t.press('.wd-sheet-acts .wd-primary');
  await t.settle();
  t.eq(await text(t, BOOK + ' [data-shelf-missing]'), '2 words the deck does not have', 'and the number');
});
page('titles: a long list', at('many words'), async t => {
  await open(t);
  await t.press(BOOK + ' [data-shelf-missing]');
  t.eq([await t.count('.wd-missing-row'), await text(t, '[data-missing-more]')], [100, 'Show 100 more of 150'], 'a hundred at a time');
  await t.press('[data-missing-more]');
  await t.press('[data-missing-more]');
  t.eq([await t.count('.wd-missing-row'), await t.shown('[data-missing-more]')], [250, false], 'to the last');
});
page('titles: on a narrow screen', at('two titles', 'mobile'), async t => {
  await open(t);
  t.eq([await t.sideways(), await t.count('.wd-shelf-item')], [0, 2], 'the card fits');
  await t.press(BOOK + ' [data-shelf-missing]');
  t.eq([await t.sideways(), await t.count('.wd-missing-row')], [0, 3], 'and the list');
});
page('titles: on a device', at('in the app', 'mobile'), async t => {
  await open(t);
  t.eq([await t.count('.wd-shelf-item'), await text(t, BOOK + ' [data-shelf-missing]')], [2, '3 words the deck does not have'], 'the same card, its own books and videos');
});
page('titles: a chunk made a sentence of their own', {scene: 'words-titles/two titles', open: '/words/it-en/sentences/new?src=Il%20cane%20dorme.&dst=The%20dog%20sleeps.'}, async t => {
  await t.settle();
  t.eq([await t.see(() => document.querySelector('[data-ws-src]').value), await t.see(() => document.querySelector('[data-ws-dst]').value), await t.shown('[data-ws-src-row]')], ['Il cane dorme.', 'The dog sleeps.', true], 'both sides filled in, and its words shown');
});
page('titles: nothing could be read', at('two titles'), async t => {
  await t.later('no title can be read');
  await open(t);
  t.eq([await text(t, '[data-wd-shelf-why]'), await t.texts('[data-shelf-reading]')],
    ['Your books and videos could not be read into the deck: there is no room left on the disk.', ['Its last change is not in the deck yet.', 'Not read into the deck yet.']], 'why, once, and no title says that it is about to be read');
  const asked = await t.later('how often');
  await t.move(15000);
  t.eq(await t.later('how often'), asked, 'and the page does not go on asking');
  await t.press('[data-wd-shelf-again]');
  t.eq([(await t.later('what was asked of it')).at(-1), await t.count('[data-wd-shelf-why]'), await t.texts('[data-shelf-reading]')],
    [['wanted', null], 0, ['Being read into the deck…', 'Being read into the deck…']], 'Read them again asks for all of them');
});
page('titles: one that waits and is never read', at('two titles'), async t => {
  await t.later('the book waits');
  await open(t);
  await t.move(9000);
  const soon = await t.later('how often');
  await t.move(60000);
  const late = await t.later('how often');
  await t.move(18000);
  t.eq([await text(t, BOOK + ' [data-shelf-reading]'), soon >= 3, await t.later('how often') - late <= 1], ['Waiting to be read into the deck…', true, true], 'asked often at first, and not for ever');
});
page('titles: where the words of a deck cannot be told', at('two titles'), async t => {
  await t.later('nobody can tell');
  await open(t);
  t.eq([await t.count('[data-shelf-missing]'), await text(t, '[data-wd-shelf-cannot-tell]')],
    [0, 'Parseh cannot tell which words of these titles the deck does not have: this language is written without spaces, and its dictionary, which shows where a word ends, is not on this computer.'], 'it is said, and not left to be taken for none');
});
page('titles: a session while the books are being read', {scene: 'words-titles/a session', open: true}, async t => {
  t.eq([await text(t, '#study-done h2'), await text(t, '#study-next-due'), await t.count('[data-wd-widen]')],
    ['Your books and videos are being read into the deck', 'Study goes on by itself as soon as they are.', 0], 'it is not called the end, and nothing else is offered in their place');
  t.has(await text(t, '#study-filter'), /^Studying: one of your books, every level\. /, 'a title not read yet is not named by its key, nor said to have no words');
  t.eq(await text(t, '#study-counts'), '', 'nor is it said that nothing waits');
  await t.move(3000);
  t.ok(await t.shown('#study-done'), 'it waits');
  await t.later('the books have been read');
  await t.move(3000);
  await t.settle();
  t.eq([await t.shown('#study-done'), await t.count('#study-stage .exercise')], [false, 1], 'and goes on by itself');
  const asked = await t.later('how often');
  await t.move(12000);
  t.eq(await t.later('how often'), asked, 'then it asks for nothing more');
});
page('titles: a session whose books could not be read', {scene: 'words-titles/a session', open: true}, async t => {
  const says = async () => [await text(t, '#study-done h2'), await text(t, '#study-next-due'), await t.count('[data-wd-widen]')];
  await t.later('the reading stopped');
  await t.move(3000);
  await t.settle();
  t.eq(await says(), ['Your books and videos could not be read into the deck', 'There is no room left on the disk. Once that is mended, Study goes on by itself.', 0],
    'it is not called the end: it says why, and what follows');
  await t.later('the reading goes on');
  await t.move(3000);
  await t.settle();
  t.eq((await says())[0], 'Your books and videos are being read into the deck', 'read again, it says that');
  await t.later('the reading stopped');
  await t.move(3000);
  await t.later('the books have been read');
  await t.move(3000);
  await t.settle();
  t.eq([await t.shown('#study-done'), await t.count('#study-stage .exercise')], [false, 1], 'and goes on by itself');
});
/* A REASON THAT NAMES A FILE, ON A SCREEN 320 px WIDE: a file's name is one long word.  `letters`: text-size-adjust widens every word and leaves what is
   measured in rem, as Android's larger letters do in the app */
const LONG = 'italian_text/capitolo_primo_il_cane_del_pastore_guarda_le_pecore_nel_prato.tex is missing. Put it back, or bring the book here again from a good copy.';
const letters = (t, k) => t.see(k => { document.head.insertAdjacentHTML('beforeend', `<style>html{-webkit-text-size-adjust:${k * 100}%!important}</style>`); }, k);
const fits = (t, css) => t.see(css => { const e = document.querySelector(css), r = document.createRange(), W = document.documentElement.clientWidth; r.selectNodeContents(e); const b = r.getBoundingClientRect();
  return [document.scrollingElement.scrollWidth - W, b.width > 0 && b.left >= 0 && b.right <= W]; }, css);
for (const [scene, form] of [['two titles', 'mobile'], ['in the app', 'phone']]) page('titles: a file of a long name, ' + form, at(scene, form), async t => {
  await t.resize(320, 700);
  await t.later('a file of a long name is missing');
  await t.later('the pair stops at a long name');
  await open(t);
  t.eq([await text(t, BOOK + ' [data-shelf-failed]'), await text(t, '[data-wd-shelf-why]')], ['It could not be read into the deck: its file ' + LONG, 'Your books and videos could not be read into the deck: its file ' + LONG], 'both lines say the whole of it');
  for (const k of [1, 2]) {
    await letters(t, k);
    await t.settle();
    for (const css of [BOOK + ' [data-shelf-failed]', '[data-wd-shelf-why]']) t.eq(await fits(t, css), [0, true], `letters ${k} times as large: ${css} is inside the screen`);
  }
});
page('titles: a file of a long name, in Study', {scene: 'words-titles/a session', form: 'mobile', open: true}, async t => {
  await t.resize(320, 700);
  await t.later('a file of a long name is missing');
  await t.move(3000);
  await t.settle();
  t.eq(await text(t, '#study-next-due'), 'Its file ' + LONG + ' Once that is mended, Study goes on by itself.', 'the line says the whole of it');
  for (const k of [1, 2]) {
    await letters(t, k);
    await t.settle();
    t.eq(await fits(t, '#study-next-due'), [0, true], `letters ${k} times as large: it is inside the screen`);
  }
});
