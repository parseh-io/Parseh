// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LIST OF NAMES of a book or a video (lib/names.js, lib/namespage.py): its door from the reader and the player, a name added, shown
   otherwise, taken off and put back, and the passages that hold it glossed again.  Scenes: scenes/books-glossing.py. */
import { page } from '../stage.mjs';
import { gear, NO_SOUND, row } from '../scenes/reader-hands.mjs';
import { NO_WAVE, youtube } from '../scenes/books-hands.mjs';
import { faint, said } from '../scenes/speech-hands.mjs';

const SARA = 'سارا', ROW = `.nm-row[data-name="${SARA}"]`, WORDS = '.nm-intro,.nm-backlink,#nm label,#nm button,#nm-empty,.nm-said,.nm-kept,.nm-met,.nm-sp,.nm-at,.nm-est,.nm-job-line';
const names = (name, scene, o, fn) => page('names: ' + name, {scene: 'names/' + scene, refusals: [...NO_SOUND, NO_WAVE], ...o}, fn);
const add = async (t, name, shown) => { await t.fill('#nm-add-name', name); await t.fill('#nm-add-shown', shown); await t.press('#nm-add button[type=submit]'); };
const past = t => t.see(() => [...document.querySelectorAll('#nm *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < -1 || r.right > innerWidth + 1); }).map(e => e.className || e.id || e.tagName));
const path = t => t.see(() => location.pathname);
const opens = async t => t.open(t.notes.names);

for (const what of ['book', 'video']) {
  names(`the door, ${what}`, what, {}, async t => {
    await youtube(t);
    await t.open(t.notes.thing);
    t.eq([await t.shown('#nmdoor'), await t.attr('#nmdoor', 'href')], [true, t.notes.names], '«names» in the header goes to this list');
  });
  names(`the door in the app, ${what}`, 'app/' + what, {form: 'phone'}, async t => {
    await youtube(t);
    await t.open(t.notes.thing);
    await gear(t);
    const group = await t.see(s => document.querySelector(s).closest('[data-pg-group]').getAttribute('data-pg-group'), row('names'));
    t.eq(await t.see(() => document.querySelector('.pg-panel .pg-irow').getAttribute('data-pg-index')), group, '«Names» is in the first theme of the gear');
    const sum = await said(t, `.pg-irow[data-pg-index="${group}"]`);
    t.lacks(sum, 'object Object', 'which still says what it holds');
    await gear(t, group);
    await t.press(row('names') + ' button');
    t.eq(await path(t), t.notes.names, 'and opens the list');
    await t.back();
    t.eq(await path(t), t.notes.thing, 'Android\'s back goes back to the ' + what);
  });
}

for (const [scene, form] of [['book', 'desk'], ['app/book', 'phone']]) for (const theme of ['light', 'dark'])      // (sepia's accent on its paper: decided as it is)
  names(`added, shown otherwise, taken off, put back: ${form}, ${theme}`, scene, {form, dark: theme === 'dark', storage: {parseh_theme: theme}}, async t => {
    await opens(t);
    t.has(await said(t, '#nm-empty'), /No names yet\. Parseh keeps here the names it meets while glossing this book/, 'an empty list says what will be in it');
    const [r, g, b] = (await t.see(() => getComputedStyle(document.body).backgroundColor)).match(/\d+/g);
    t.eq(+r + +g + +b < 384, theme === 'dark', 'the page is drawn in the ' + theme + ' theme');
    t.eq(await faint(t, WORDS, 4.5), [], 'every word can be read on its ground');
    await add(t, SARA, 'Sara');
    const [met, glossed] = await t.later('the passages that hold the name'), notice = await said(t, '#nm-notice');
    t.eq([met, glossed], [3, 2], 'the book has the name in three passages, two of them glossed');
    t.has(notice, `«${SARA}» is now a name of this book: from the next glossing it is glossed as a name, shown as “Sara”.`, 'the page says what the name changes');
    t.has(notice, 'The glosses already made are kept as they are: 2 glossed passages hold this word. Nothing is rewritten unless you ask.', 'and what it does not');
    t.has(await said(t, ROW), /In a gloss: Sara.*Met in 3 passages; 2 of them are glossed\. First met: passage 1\.1/, 'its row says how it is shown and where it was met');
    t.eq(await t.attr(ROW + ' a.nm-at', 'href'), '/books/persian/names-fa/reader/#parseh-chunk-0', 'the place is a link into the book');
    t.eq(await t.see(() => [document.getElementById('nm-add-name').value, document.getElementById('nm-add-shown').value]), ['', ''], 'the form is empty again');
    if (scene.startsWith('app')) {
      t.eq(await t.count('#nm-again'), 0, 'a device glosses nothing');
      t.has(notice, /This device glosses nothing itself\. To gloss them again, open the book, choose “gloss a stretch” there and send it to a computer of yours\./, 'and says who does');
      t.eq(await past(t), [], 'all of it is inside the window');
      t.eq(await t.small('#nm'), [], 'and large enough for a finger');
    } else t.eq(await said(t, '#nm-again'), 'Gloss those 2 passages again', 'they can be glossed again');
    t.eq(await faint(t, WORDS, 4.5), [], 'with a name in it every word can be read too');
    await t.press(ROW + ' .nm-correct');
    t.eq(await t.see(s => document.activeElement === document.querySelector(s), ROW + ' .nm-edit input'), true, 'the way it is shown can be typed at once');
    await t.fill(ROW + ' .nm-edit input', 'Sarah');
    await t.press(ROW + ' .nm-edit button[type=submit]');
    t.has(await said(t, ROW), 'In a gloss: Sarah (yours)', 'corrected, it is the person\'s own');
    t.has(await said(t, '#nm-notice'), `«${SARA}» is shown as “Sarah” from the next glossing.`, 'and the page says from when');
    await t.press(ROW + ' .nm-off');
    t.eq([await t.count('#nm-list'), await t.count('#nm-offlist ' + ROW), await t.count('#nm-empty')], [0, 1, 1], '«Not a name» puts it among the ordinary words');
    t.has(await said(t, '#nm-notice'), /is no longer a name for Parseh: from the next glossing it is glossed as an ordinary word\..*2 glossed passages hold this word/, 'and says what that changes');
    await t.press('#nm-offlist .nm-back');
    t.eq([await t.count('#nm-list ' + ROW), await t.count('#nm-offlist')], [1, 0], 'and back');
    await t.reload();
    t.has(await said(t, '#nm-list ' + ROW), 'In a gloss: its own sound, as Parseh hears it', 'opened again it is there, shown as Parseh hears it: taken off, a name loses what was typed for it');
  });

names('a change that did not arrive', 'book', {}, async t => {
  await opens(t);
  const held = await t.holdAnswer(/POST .*names\/api\/change/, {lose: 'before'});
  await add(t, SARA, 'Sara');
  await held.go();
  await t.settle();
  t.has(await said(t, '#nm-add .nm-bad'), 'Not saved: this page cannot reach Parseh now. What you typed is kept here; try again.', 'it says so');
  t.eq(await t.see(() => [document.getElementById('nm-add-name').value, document.getElementById('nm-add-shown').value]), [SARA, 'Sara'], 'and keeps what was typed');
});

names('«Not a name» that did not arrive', 'book', {}, async t => {
  await opens(t);
  await add(t, SARA, 'Sara');
  const held = await t.holdAnswer(/POST .*names\/api\/change/, {lose: 'before'});
  await t.press(ROW + ' .nm-off');
  await held.go();
  await t.settle();
  t.has(await said(t, ROW + ' .nm-pressbad'), 'Not saved', 'its row says so');
  await t.press(ROW + ' .nm-off');
  t.eq([await t.count('#nm-offlist ' + ROW), await t.count('.nm-pressbad')], [1, 0], 'pressed again it is taken off, and the words go');
});

names('the question of the end, found again', 'book', {}, async t => {
  await opens(t);
  await add(t, SARA, 'Sara');
  await t.press('#nm-again');
  await t.press('#nm-start');
  await t.move(8000);
  await t.reload();
  await t.move(1500);
  t.has(await said(t, '#nm-confirm'), /^Replace \d+ gloss/, 'the page read again, it is asked again');
  t.lacks(await t.text('#nm'), 'No glossed passage', 'and nothing false is said beside it');
  await t.press('#nm-close');
  t.eq(await t.shown('#nm-confirm'), false, 'not wanted, it goes');
});

for (const what of ['book', 'video']) names(`Back, ${what}`, what, {}, async t => {
  await youtube(t);
  await t.open(t.notes.names);
  await t.press('.nm-backlink');
  t.eq(await path(t), t.notes.thing, 'opened on its own, its «Back» goes to the ' + what);
});

names('its passages glossed again', 'book', {}, async t => {
  await opens(t);
  await add(t, SARA, 'Sara');
  const book = () => t.later('look at the book'), was = await book(), last = s => s.slice(s.indexOf('\\parnum{۱.۳}'));
  await t.press('#nm-again');
  t.has(await said(t, '#nm-est'), /for 2 sentences on this computer/, 'how long it takes is said first');
  await t.press('#nm-start');
  await t.move(800);
  t.has(await said(t, '#nm-job-line'), / of 2/, 'it says how far it is');
  t.eq(await said(t, '#nm-stop'), 'Stop', 'and can be stopped');
  await t.press('#nm-stop');
  await t.move(4000);
  t.eq([await said(t, '#nm-goon'), await said(t, '#nm-job-landed')], ['Go on', 'Nothing was replaced so far.'], 'stopped, nothing was replaced, and it can go on');
  await t.press('#nm-goon');
  await t.move(8000);
  t.has(await said(t, '#nm-confirm'), /^Replace \d+ gloss(es)?$/, 'at its end it asks before it replaces a gloss');
  t.eq(await book() === was, true, 'and until then nothing of the book has changed');
  await t.press('#nm-confirm');
  await t.move(8000);
  t.has(await said(t, '#nm-job-line'), /^Done/, 'it ends');
  t.eq(await said(t, '#nm-job-landed'), '4 glosses were replaced.', 'and says how many it replaced');
  const now = await book();
  t.eq([now !== was, last(now) === last(was)], [true, true], 'those passages are glossed again, the third is as it was');
  await t.press('#nm-close');
  t.eq(await t.count('#nm-job'), 0, 'closed, it goes');
});

for (const [scene, form] of [['video', 'desk'], ['app/video', 'phone']]) names('of a video, ' + form, scene, {form}, async t => {
  await opens(t);
  t.has(await said(t, '#nm-empty'), 'while glossing this video', 'an empty list speaks of the video');
  await add(t, t.notes.word, '');
  t.has(await said(t, '.nm-row .nm-met'), /Met in \d+ captions?;/, 'a word of it is counted in captions');
  t.has(await t.attr('.nm-row a.nm-at', 'href'), /\/youtube\/v\/fA6bK2mQ8sT\/#t=\d+$/, 'its place is a moment of the video');
  if (form === 'phone') t.has(await said(t, '#nm-notice'), 'This device glosses nothing itself. To gloss them again, open the video', 'a device says who glosses it');
  t.eq(await past(t), [], 'all of it is inside the window');
});

names('a place opened in the reader', 'book', {}, async t => {
  await t.open('/books/persian/names-fa/reader/#parseh-chunk-2');
  t.eq(await t.see(() => document.documentElement.getAttribute('data-names-went')), '2', 'the reader goes to that chunk');
  const b = await t.box('.row[data-c="2"]');
  t.ok(b && b.top >= 0 && b.bottom <= b.H, 'which is in the window', b);
  t.has(await t.see(() => [...document.querySelectorAll('main *')].filter(e => !e.children.length && e.getClientRects().length && /^\s*[\d۰-۹]+\.[\d۰-۹]+\s*$/.test(e.textContent)).map(e => e.textContent.trim()).join(' ')), '1.2', 'whose passages have the numbers the list gives them');
});
