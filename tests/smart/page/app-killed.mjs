// SPDX-License-Identifier: GPL-3.0-or-later
/* PARSEH KILLED WHILE IT ADDS (lib/addflow.js, lib/addflow/*.html; docs/app-ui.md): the system stops the app at any moment, and the
   page opened again must say how the add stands: over ("Added: … — Open"), or not ("It did not finish"), or gone on with, and what
   the person chose for the one already here goes with it: replaced, or asked again, never decided by the page.  Each state a kill can
   leave on the disk is a scene of its own, on each of the four pages (scenes/app-killed.py). */
import { page } from '../stage.mjs';

const NEXT = '#flow [data-dk=next]', MINE = 'the device\'s own copy is still here';
const stands = t => t.see(() => {
  const seen = x => x && x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden', s = document.querySelector('#flow > .dk-current');
  const said = [...document.querySelectorAll('.af-added,.af-error,#s-ready #r-title')].filter(seen).map(e => e.innerText.trim().replace(/\s+/g, ' '));
  return seen(s) ? said.join(' | ') || 'nothing said, at ' + s.id : 'an empty page';
});
/* page: the way chosen first, the button of the file, the choice; what the add is called once it is over */
const PAGES = {book: [null, '#choose', '#dup', 's-what'], deck: ['zip', '#choose', '#dup', 's-what'], doc: ['backup', '#choose-backup', '#b-dup', 's-backup'], video: ['zip', '#choose-zip', '#zip-dup', 's-zip']};
const O = {form: 'phone', open: true};
for (const [kind, [way, choose, dup, step]] of Object.entries(PAGES)) {
  const at = name => ({...O, scene: `app/killed while adding: ${kind}, ${name}`}), REPLACE = `${dup} .af-way[data-v=replace]`;
  for (const name of ['at the work, told', 'at the work, not told', 'at the file, told', 'nothing drafted, told'])
    page(`killed while adding, over: ${kind}, ${name}`, at('over, ' + name), async t => {
      t.has(await stands(t), /^Added: (?!Add ).+ — Open$/, 'the page says that it was added, by its own name, and opens it');
      t.eq([await t.later(MINE), await t.shown(choose) || await t.shown(`#flow .af-way[data-v=${way}]`)], [true, true], 'nothing is added a second time, and another can be');
    });
  page(`killed while adding, cut: ${kind}, at the work, told`, at('cut, at the work, told'), async t => {
    t.has(await stands(t), /^It did not finish/, 'the page says that it did not finish');
    t.eq([await t.later('what was asked'), await t.shown(NEXT), await t.attr(REPLACE, 'aria-checked')], [[], true, 'true'], 'and offers to start it again, the choice as it was, and starts nothing itself');
    await t.press(NEXT);
    t.eq([await t.later('what was asked'), await t.later(MINE)], [[['replace', step === 's-backup' ? 's-restoring' : 's-adding']], false], 'started again, the one already here is replaced, as was chosen');
  });
  page(`killed while adding, cut: ${kind}, at the work, not told`, at('cut, at the work, not told'), async t => {
    t.eq([(await t.later('what was asked')).map(x => x[0]), await t.later(MINE)], [['replace'], false], 'nothing names the work: it is asked for again with what was chosen, and the one already here is replaced');
    await t.settle(); t.lacks(await stands(t), 'nothing said', 'and the page says how it stands');
  });
  page(`killed while adding, cut: ${kind}, at the file, told`, at('cut, at the file, told'), async t => {
    t.has(await stands(t), /^It did not finish/, 'the page says that it did not finish');
    if (await t.shown(NEXT)) await t.press(NEXT);
    t.eq([await t.later('what was asked'), await t.later(MINE)], [[], true], 'the choice was not kept: nothing is started without it');
    await t.press(REPLACE); await t.press(NEXT);
    t.eq([(await t.later('what was asked')).map(x => x[0]), await t.later(MINE)], [['replace'], false], 'made again, it is what is done');
  });
  page(`killed while adding, cut: ${kind}, nothing drafted, told`, at('cut, nothing drafted, told'), async t => {
    t.has(await stands(t), /^It did not finish/, 'the page says that it did not finish');
    t.eq(await t.shown(choose) || await t.shown(`#flow .af-way[data-v=${way}]`), true, 'and the file can be chosen again');
  });
  page(`killed while adding, cut: ${kind}, the choice lost`, at('cut, the choice lost'), async t => {
    t.eq([await t.later('what was asked'), await t.later(MINE), await t.shown(REPLACE)], [[], true, true], 'the page asks what to do with the one already here, and decides nothing');
    t.lacks(await stands(t), 'nothing said', 'in words');
  });
  page(`added and replaced: ${kind}`, {...O, scene: 'app/to add and replace: ' + kind}, async t => {
    t.app.files.push({name: 'given.zip', type: 'application/zip', data: t.notes.zip});
    if (way) await t.press(`#flow .af-way[data-v=${way}]`);
    await t.press(choose); await t.press(REPLACE); await t.press(NEXT);
    t.eq([await t.later('what was asked'), await t.later(MINE)], [[['replace', step === 's-backup' ? 's-restoring' : 's-adding']], false], 'the page\'s step is written before the work is asked for: a kill from then on finds the page where it was');
  });
}

/* a video from its address or a film is one request, with no record: the page asks whether one has come since */
for (const [name, says] of [['it is on the shelf', /^Added: .+ — Open$/], ['the one before it is on the shelf', 'It did not finish; nothing was added. Start it again.'],
                            ['nothing is on the shelf', 'It did not finish; nothing was added. Start it again.'], ['a film', 'It is not known whether it was added: look on your shelf before you start it again.']])
  page('killed while adding: a video with no zip, ' + name, {...O, scene: 'app/killed while adding: a video with no zip, ' + name}, async t => {
    t.has(await stands(t), says, 'the page opened again says how the add stands');
  });
page('added: a video from its address', {...O, scene: 'app/to add: a video from its address'}, async t => {
  const i = () => t.see(() => document.querySelector('#flow > .dk-current').id);
  await t.press('#flow .af-way[data-v=youtube]'); await t.fill('#v-url', t.notes.url); await t.press(NEXT);
  if (await i() === 's-lang') await t.press(NEXT);
  await t.fill('#v-tr', t.notes.transcript); await t.press(NEXT); await t.press('#flow .af-way[data-v=none]'); await t.press(NEXT);
  const asked = t.asked.filter(a => /^\/youtube\/api\/empty|^\/__drafts\/add%3Avideo$/.test(a.path) && a.method !== 'GET'), at = asked.findIndex(a => /empty/.test(a.path));
  t.eq(await i(), 's-ready', 'it is added');
  t.has(JSON.stringify(asked[at - 1] || ''), /sent\\*":true/, 'and that it was asked for is written before it is asked for');
});
page('killed while copying a document\'s exercises', {...O, scene: 'app/killed while copying a document\'s exercises'}, async t => {
  t.eq([t.notes.first, t.notes.ordinals.length], [201, 3], '(one of three was copied)');
  t.eq(await t.later('how many cards the deck has'), 3, 'the page opened again goes on with the rest, each once');
  t.has(await stands(t), /^Added: .+ — Open$|3 exercises in/, 'and says so');
});

/* KEEP BOTH (a book, a deck; a document of a backup is the same one by its id, and has no such choice): cut after its copy had
   landed, a person told "nothing was added" adds a third.  Told what is on the shelf, or that it is not known */
for (const [kind, two] of [['book', ['MINE', '(2)']], ['deck', ['Travel words', 'Travel words (copy)']]]) {
  const [, , dup] = PAGES[kind], at = how => ({...O, scene: `app/killed while keeping both: ${kind}, ${how}`});
  const shelf = async t => (await t.later('what is on the shelf')).map((x, i) => x.includes(two[i]) ? two[i] : x);
  for (const how of ['landed', 'landed, not told', ...(kind === 'book' ? ['landed, not named yet'] : [])])
    page(`killed while keeping both: ${kind}, ${how}`, at(how), async t => {
      if (kind === 'book') {
        t.has(await t.text('#flow > .dk-current'), 'Making the reader', 'the book is there and its reader is not: the page says that it is being made');
        t.lacks(await stands(t), 'Added', 'and not that the book is added');
        await t.later('the start makes the reader'); await t.settle(3000);
        t.has(await t.text('#s-ready'), /\(2\) is on your shelf[^]+Its reader was made on this device/, 'made, the page says so');
        t.has(await t.attr('#r-open', 'href'), /^\/books\/german\/.+\/reader\/$/, 'and opens it');
        await t.open('/m/books/add/');
      }
      t.has(await stands(t), kind === 'book' ? /^Added: .+\(2\) — Open$/ : 'Added: Travel words (copy) — Open', 'the page says that it was added, by the copy\'s own name');
      t.eq(await shelf(t), two, 'and there are two on the shelf, never a third');
    });
  if (kind === 'book') page('killed while keeping both: book, landed, and its reader cannot be made', at('landed'), async t => {
    await t.later('the start cannot make the reader'); await t.settle(3000);
    t.has(await t.text('#s-ready'), 'Its reader could not be made here (ValueError: line 3 is not closed)', 'the page says that it could not be made, and why');
    t.eq(await t.shown('#r-open'), false, 'and offers no reader to open');
    await t.open('/m/books/add/');
    t.has(await stands(t), /^Added: .+\(2\)\. Its reader could not be made here \(ValueError: line 3 is not closed\)\. The shelf$/, 'opened again, it says what was added, and what is wanting and why');
    t.eq(await t.attr('.af-added-open', 'href'), '/m/books/', 'and leads to the shelf, not to a reader that is not there');
  });
  page(`killed while keeping both: ${kind}, not landed`, at('not landed'), async t => {
    t.eq([await stands(t), (await t.later('what is on the shelf')).length], ['It did not finish; nothing was added. Add it again.', 1], 'nothing was added, and that is what the page says');
    t.eq([await t.later('what was asked'), await t.attr(`${dup} .af-way[data-v=both]`, 'aria-checked')], [[], 'true'], 'the choice as it was, and nothing started');
    await t.press(NEXT); await t.later(MINE);
    t.eq(await shelf(t), two, 'started again, the copy is beside the one that was here');
  });
  page(`killed while keeping both: ${kind}, an older Parseh's record`, at('an older Parseh\'s record'), async t => {
    t.eq([await stands(t), await t.later('what was asked')], ['It is not known whether it was added: look on your shelf before you start it again.', []], 'where it cannot be known, the page says that, and starts nothing');
  });
}
