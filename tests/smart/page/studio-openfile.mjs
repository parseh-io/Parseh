// SPDX-License-Identifier: GPL-3.0-or-later
/* A FILE FROM THE COMPUTER, OPEN IN THE STUDIO (static/openfile.js): the browser of the disk on the library page, the bar of the
   file's own pages, the editor's Save that writes the file, and the questions asked before anything is lost.
   The doors behind them, one by one: fn/studio-openfile.py.  Scenes: scenes/studio-openfile.py. */
import { page } from '../stage.mjs';

const LIB = {scene: 'studio/openfile: the library', open: true};
const disk = t => t.later('what is on the disk');
// the button, the row or the link of `sel` that says these words
const press = async (t, sel, words) => {
  await t.see(([sel, words]) => {
    const was = document.querySelector('[data-the-one]'), one = [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).find(e => e.textContent.includes(words));
    if (was) delete was.dataset.theOne;
    if (!one) throw Error(`no ${sel} says ${words}: ${[...document.querySelectorAll(sel)].map(e => e.textContent)}`);
    one.dataset.theOne = '';
  }, [sel, words]);
  await t.press('[data-the-one]');
};
const answer = (t, words) => press(t, '.of-modal:last-of-type .of-buttons button, .modal .row button', words);
const title = t => t.see(() => { const all = [...document.querySelectorAll('.of-modal h3, .modal h3')]; return all.length ? all.pop().textContent : null; });
const listed = t => t.texts('.of-list .of-n');
const path = t => t.see(() => document.querySelector('.of-path').value);
const toast = t => t.see(() => { const e = document.querySelector('#toast'); return e.hidden ? '' : e.textContent; });
const bar = t => t.see(() => { const b = document.querySelector('#filebar'), of = s => b.querySelector(s), save = of('.fb-save');
  return {name: of('.fb-name').textContent, where: of('.fb-where').textContent, state: of('.fb-state').textContent, tone: b.dataset.tone, save: [save.classList.contains('primary'), save.disabled], again: !of('.fb-reload').hidden}; });
const source = t => t.see(() => document.querySelector('#src').value);
const add = async (t, words) => t.fill('#src', await source(t) + words);
const at = t => t.see(() => location.pathname);
const COPY = /^\/studio\/open\/[0-9a-f]{12}\/doc\/[a-z0-9-]+$/;
const browser = async t => { await t.press('#menu-open > summary'); await t.press('#btn-open-file'); };
const go = async (t, where) => { await t.fill('.of-path', where); await t.key('Enter'); };
const file = (t, name) => t.notes.mine + '/' + name;
// a file opened by its path, from the library
const opened = async (t, name) => { await browser(t); await go(t, file(t, name)); };
const edit = t => press(t, 'a.btn', 'Edit');
const tag = async (t, word) => { await t.type('#tag-input', word); await t.key('Enter'); };
const entry = (zip, name) => zip.find(e => e[0] === name);
const library = async t => t.eq([await at(t), (await disk(t)).library], ['/studio/', []], 'closing goes to the library, which was never written to');

/* ---------------- the browser of the disk */
page('a file is found on the computer, and opened', LIB, async t => {
  await t.press('#menu-open > summary');
  t.eq([await t.shown('#btn-open-file'), await t.shown('#open-files')], [true, false], 'the menu offers "Open a file…", and no file is listed as open');
  await t.press('#btn-open-file');
  t.eq(await title(t), 'Open a file from this computer', 'a window with the computer\'s files opens');
  t.has((await t.texts('.of-place')).join(' | '), /^Home.*Computer/, 'with places to start from');
  await go(t, t.notes.mine + '/');
  t.eq(await listed(t), ['Up one folder', 'images', 'notes', 'course.zip', 'lesson.md', 'pictures.md', 'two.zip', 'windows.md', 'درس.md'],
    'a folder lists its folders first, then the files the studio opens, in natural order, and not the PDF');
  await press(t, '.of-row', 'notes');
  t.eq([await listed(t), await path(t)], [['Up one folder', 'deep.md'], file(t, 'notes/')], 'a click on a folder goes in, and the path follows');
  await t.press('.of-up');
  t.has(await listed(t), 'lesson.md', 'Up one folder comes back out');
  await press(t, '.of-row', 'notes');
  const inside = await path(t), {x, y} = await t.at('.of-up');
  await t.page.mouse.move(x, y);
  await t.page.mouse.down({clickCount: 2});
  await t.page.mouse.up({clickCount: 2});
  await t.settle();
  t.eq(await path(t), inside, 'the second click of a double-click does not land on the list just drawn');
  await t.press('.of-up');
  await press(t, '.of-row', 'lesson.md');
  t.eq(await t.text('.of-chosen'), 'lesson.md', 'a click on a file chooses it');
  await answer(t, 'Open');
  t.has(await at(t), COPY, 'it opens on pages of its own');
  t.eq((await disk(t)).copies, 1, 'on a working copy');
  await t.open('/studio/');
  await browser(t);
  await press(t, '.of-row', 'images');
  t.has(await path(t), file(t, ''), 'the window opens again on the folder it was in');
});
page('a path that cannot be opened', {...LIB, refusals: [/api\/file\/open/]}, async t => {
  await browser(t);
  await go(t, file(t, 'no/such/file.md'));
  t.has(await t.text('.of-status'), 'not there', 'a path that is not there says so');
  t.eq(await path(t), file(t, ''), 'and shows the nearest folder that is');
  await go(t, file(t, 'readme.pdf'));
  t.eq(await title(t), 'That file did not open', 'a file of another kind does not open');
  t.has(await t.text('.of-bad'), 'opens Markdown', 'and what the studio opens is said');
  await answer(t, 'Choose another file');
  t.eq(await title(t), 'Open a file from this computer', 'another can be chosen');
  await t.key('Escape');
  t.eq([await t.count('.of-modal'), (await disk(t)).copies], [0, 0], 'Escape closes the window, and nothing was opened');
  await browser(t);
  await t.fill('.of-path', file(t, 'pictures.md'));
  await answer(t, 'Open');
  t.eq((await bar(t)).name, 'pictures.md', 'a path typed and Open pressed opens that file');
  await t.press('.fb-close');
  await opened(t, 'درس.md');
  t.eq((await bar(t)).name, 'درس.md', 'a file with a Persian name opens under its own name');
  await t.press('.fb-close');
  await browser(t);
  t.eq((await t.texts('.of-recent')).slice(0, 2), ['درس.md', 'pictures.md'], 'the files opened lately are offered, the last one first');
  await press(t, '.of-recent', 'pictures.md');
  t.eq((await bar(t)).name, 'pictures.md', 'and one click opens one');
  await t.press('.fb-close');
  await library(t);
});

/* ---------------- the file's own pages, and the editor that writes it */
page('a file read, and written by the editor', LIB, async t => {
  await opened(t, 'lesson.md');
  const was = await disk(t), first = was.files['lesson.md'];
  t.eq(await bar(t), {name: 'lesson.md', where: t.notes.mine, state: 'Saved — the file holds what this page holds.', tone: 'ok', save: [false, false], again: false},
    'the bar says which file it is, where it is, and that it holds what the page holds');
  t.eq([await t.text('.doc-title'), await t.shown('#btn-duplicate'), await t.shown('#btn-delete'), await t.shown('details:has(#btn-delete) > summary')], ['A lesson', false, false, false],
    'the page is the studio\'s own, without the library\'s Duplicate and Delete');
  t.eq(await t.see(() => [...document.querySelectorAll('a.btn.ghost')].filter(a => a.textContent.includes('Library')).map(a => a.pathname)), ['/studio/'], 'and its way back leads to the studio\'s library');
  await edit(t);
  t.has(await source(t), 'Hello there.', 'the editor holds the file\'s text');
  t.ok(await t.shown('#filebar'), 'and the bar is there too');
  await add(t, '\nAdded in the editor.\n');
  await t.move(3000);
  t.eq((await disk(t)).files['lesson.md'], first, 'nothing is written while a person types');
  await t.press('#btn-save');
  t.has(await toast(t), 'Saved to lesson.md.', 'Save says that the file is written');
  const then = await disk(t);
  t.eq([then.files, then.copies], [{...was.files, 'lesson.md': first + '\nAdded in the editor.\n'}, 1], 'the file holds the new text and only that, and no other file changed');
  await t.press('#btn-save');
  t.has(await toast(t), 'Nothing new to save', 'a save of nothing new says so');
  t.eq((await disk(t)).when['lesson.md'], then.when['lesson.md'], 'and does not touch the file');
  await add(t, 'By the bar.\n');
  await t.press('.fb-save');
  t.has(await toast(t), 'Saved to lesson.md.', '"Save to file" on the editor\'s page is the editor\'s own Save');
  t.eq((await disk(t)).files['lesson.md'], first + '\nAdded in the editor.\nBy the bar.\n', 'what was typed reaches the file');
  await t.press('.fb-close');
  t.eq((await disk(t)).copies, 0, 'a saved file closes at once, and its copy is deleted');
  await library(t);
});
page('a file from Windows', LIB, async t => {
  await opened(t, 'windows.md');
  await edit(t);
  const before = (await disk(t)).files['windows.md'];
  t.lacks(await source(t), '\r', 'the editor shows no line end of another system');
  await add(t, 'Third line.\n');
  await t.press('#btn-save');
  t.eq((await disk(t)).files['windows.md'], before + 'Third line.\r\n', 'the file keeps its mark and its line ends, the new line\'s too');
});
page('typed text, saved elsewhere or thrown away', LIB, async t => {
  await opened(t, 'notes/deep.md');
  await edit(t);
  await add(t, '\nA bit more.\n');
  await t.press('.fb-saveas');
  t.eq([await title(t), await t.see(() => document.querySelector('.of-name').value), await path(t)], ['Save as…', 'deep.md', file(t, 'notes/')], 'Save as… is the browser again, on the file\'s folder and name');
  await t.fill('.of-name', 'copy.md');
  await answer(t, 'Save');
  t.has(await toast(t), 'Saved to copy.md.', 'and says where it saved');
  const now = await disk(t);
  t.has(now.files['notes/copy.md'], 'A bit more.\n', 'what was typed is in the new file');
  t.lacks(now.files['notes/deep.md'], 'A bit more', 'and the first one is as it was');
  t.eq((await bar(t)).name, 'copy.md', 'the page stands for the new file from here');
  await add(t, 'Thrown away.\n');
  await t.press('.fb-close');
  t.eq(await title(t), 'Close copy.md?', 'closing with typed text asks first');
  await answer(t, 'Keep working');
  t.has(await source(t), 'Thrown away.', 'Keep working keeps the typing');
  await t.press('.fb-close');
  await answer(t, 'Close without saving');
  t.eq([(await disk(t)).files, (await disk(t)).copies], [now.files, 0], 'Close without saving leaves the file as it was, and deletes the copy');
  await library(t);
});

/* ---------------- what a Markdown file cannot hold */
page('a tag, which a Markdown file cannot hold', LIB, async t => {
  await opened(t, 'lesson.md');
  const was = await disk(t);
  await tag(t, 'verbs');
  await t.move(4000);
  const b = await bar(t);
  t.eq([b.state, b.tone, b.save], ['Changes not saved to the file yet.', 'warn', [true, false]], 'a tag is not in the file yet, and Save to file is the thing to press');
  await t.press('.fb-save');
  t.eq([await title(t), await t.texts('.of-left li')], ['lesson.md cannot hold all of this', ['Tags: verbs']], 'saving says what a Markdown file cannot hold');
  t.eq(await t.see(() => document.querySelector('.of-zip').value), file(t, 'lesson.zip'), 'and offers a zip beside it, with a name to change');
  await press(t, '.of-modal button', 'Browse');
  t.eq(await title(t), 'Save the zip as…', 'Browse opens the files over the question');
  await t.key('Escape');
  t.eq([await t.count('.of-modal'), await title(t)], [1, 'lesson.md cannot hold all of this'], 'Escape closes them alone, and the question stays');
  await answer(t, 'Save the text only');
  t.has(await toast(t), 'Nothing to write to lesson.md', 'the text alone was in the file already');
  t.eq([(await disk(t)).files, (await bar(t)).tone], [was.files, 'ok'], 'so nothing is written, and the page is at peace with it');
  await tag(t, 'a1');
  await t.move(4000);
  await t.press('.fb-save');
  await answer(t, 'Save as zip');
  t.has(await toast(t), 'Saved as lesson.zip', 'another tag asks again, and the zip can be chosen');
  const now = (await disk(t)).files, zip = now['lesson.zip'];
  t.eq([zip.map(e => e[0]).sort(), JSON.parse(entry(zip, 'lesson.tags.json')[2]).tags], [['lesson.md', 'lesson.tags.json'], ['a1', 'verbs']], 'the zip holds the text and its tags, in the library\'s own layout');
  t.eq([now['lesson.md'], (await bar(t)).name, (await bar(t)).tone], [was.files['lesson.md'], 'lesson.zip', 'ok'], 'the Markdown file is untouched, and the page stands for the zip');
  await edit(t);
  await add(t, '\nIn the zip now.\n');
  await t.press('#btn-save');
  t.has(entry((await disk(t)).files['lesson.zip'], 'lesson.md')[2], 'In the zip now.', 'a later save writes into the zip');
  await t.press('.fb-close');
  await library(t);
});

/* ---------------- zips, and pictures */
const drawn = t => t.see(() => [...document.images].filter(i => i.src.includes('/media/')).map(i => i.naturalWidth > 0));
page('a zip of one document', LIB, async t => {
  await opened(t, 'course.zip');
  const b = await bar(t);
  t.eq([b.name, b.where], ['course.zip', 'course.md in the zip · ' + t.notes.mine], 'the bar names the zip, and the document in it');
  t.eq([await t.see(() => [...document.querySelectorAll('#tag-chips *')].some(e => e.textContent.includes('verbs'))), await drawn(t)], [true, [true]], 'its tags and its picture are the document\'s');
  const was = (await disk(t)).files['course.zip'];
  await edit(t);
  await add(t, '\nMore.\n');
  await t.press('#btn-save');
  const now = (await disk(t)).files['course.zip'], others = z => z.filter(e => e[0] !== 'course.md');
  t.eq([now.map(e => e[0]), others(now)], [was.map(e => e[0]), others(was)], 'every other entry comes back in its place, byte for byte, with its date and its mode');
  t.has(entry(now, 'course.md')[2], 'More.', 'and the document changed');
});
page('a zip of several documents', LIB, async t => {
  await opened(t, 'two.zip');
  t.eq([await title(t), await t.texts('.dl-item .dl-t')], ['Which document in two.zip?', ['First one', 'Second one']], 'which one is asked, by their titles');
  const was = (await disk(t)).files['two.zip'];
  await press(t, '.dl-item', 'Second one');
  t.has((await bar(t)).where, 'second.md in the zip', 'the one chosen opens');
  await edit(t);
  await add(t, '\nChanged.\n');
  await t.press('#btn-save');
  const now = (await disk(t)).files['two.zip'];
  t.eq([now[0], now[2]], [was[0], was[2]], 'the other document and the data are as they were');
  t.has(entry(now, 'second.md')[2], 'Changed.', 'and only the one opened changed');
});
page('a picture beside a Markdown file, and a file another program changes', LIB, async t => {
  await opened(t, 'pictures.md');
  t.eq(await drawn(t), [true], 'the picture beside the file is shown');
  const was = await disk(t);
  await edit(t);
  await add(t, '\nAnd more.\n');
  await t.press('#btn-save');
  t.eq((await disk(t)).files, {...was.files, 'pictures.md': was.files['pictures.md'] + '\nAnd more.\n'}, 'it is saved with no question, and the picture is neither moved nor copied');
  await add(t, 'Mine.\n');
  await t.later('another program writes pictures.md');
  await t.press('#btn-save');
  t.eq(await title(t), 'pictures.md changed on disk', 'saving over another program\'s change asks first');
  await answer(t, 'Cancel');
  t.has(await toast(t), 'not to pictures.md yet', 'Cancel says that the file is not written');
  t.eq((await disk(t)).files['pictures.md'], 'Written by another program.\n', 'and it is not');
  await t.move(4000);
  t.eq((await bar(t)).state, 'The file changed on disk, and you have changes of your own.', 'the bar says that both changed');
  await t.press('.fb-save');
  await answer(t, 'Replace it with my version');
  t.has((await disk(t)).files['pictures.md'], /And more\.\nMine\.\n$/, 'a person can choose to replace it');
  await t.later('another program writes pictures.md again');
  await t.move(4000);
  const b = await bar(t);
  t.eq([b.state, b.again], ['The file changed on disk since you opened it.', true], 'a file changed while nothing is unsaved can be loaded again');
  await t.press('.fb-reload');
  t.eq([await t.text('.doc-title'), (await disk(t)).copies], ['Rewritten', 1], 'Load it again shows the file as it is now, in place of the old copy');
  await tag(t, 'x');
  await t.press('.fb-saveas');
  t.eq(await t.see(() => document.querySelector('.of-name').value), 'pictures.md', 'Save as… offers the file\'s name');
  await t.fill('.of-name', 'course.zip');
  await answer(t, 'Save');
  t.eq(await title(t), 'Replace course.zip?', 'a name already taken is asked about');
  await answer(t, 'Cancel');
  t.eq((await disk(t)).files['course.zip'], was.files['course.zip'], 'and not replaced when it is not wanted');
  await t.press('.fb-saveas');
  await t.fill('.of-name', 'copy.zip');
  await answer(t, 'Save');
  t.has(await toast(t), 'Saved as copy.zip', 'a zip can be the copy');
  t.eq([(await disk(t)).files['copy.zip'].map(e => e[0]).sort(), (await bar(t)).name], [['copy.md', 'copy.tags.json'], 'copy.zip'], 'and the page stands for it');
});
page('a file taken away while it is open', LIB, async t => {
  await opened(t, 'lesson.md');
  await t.later('lesson.md is taken away');
  await t.move(4000);
  t.eq([(await bar(t)).state, (await bar(t)).tone], ['The file is not where it was. Your work is safe here: Save as… puts it somewhere.', 'bad'], 'the bar says that the work is safe, and where to put it');
});

/* ---------------- closing, and the files open now */
page('the files open now', {...LIB, refusals: [/\/open\/[0-9a-f]{12}\//]}, async t => {
  await opened(t, 'lesson.md');
  const reading = await at(t), was = await disk(t);
  await tag(t, 'unsaved');
  await t.press('.fb-close');
  t.eq(await title(t), 'Close lesson.md?', 'closing with something unsaved asks first');
  await answer(t, 'Keep working');
  t.eq([await at(t), (await disk(t)).copies], [reading, 1], 'Keep working stays on the page');
  await t.open('/studio/');
  t.eq([await t.text('.of-open-name'), await t.text('.of-open-s')], ['lesson.md', 'Has changes not saved to the file.'], 'the library lists the file open now, and what it holds that the file does not');
  await press(t, '.of-open a.btn', 'Read');
  t.eq(await at(t), reading, 'Read goes back to it');
  await t.later('Parseh stops, and starts again');
  await t.reload();
  t.has(await toast(t), 'your changes are still here', 'Parseh stopped and started again, the page says that the changes are still there');
  await t.open('/studio/');
  t.eq(await t.text('.of-open-s'), 'Parseh stopped before these changes were saved — they are all still here.', 'and so does the library');
  await press(t, '.of-open button', 'Close');
  t.eq(await title(t), 'Close lesson.md without saving?', 'Close asks there too');
  await answer(t, 'Close without saving');
  t.eq([await t.shown('#open-files'), (await disk(t)).files, (await disk(t)).copies], [false, was.files, 0], 'the list is empty, the file as it was, and the copy deleted');
  await opened(t, 'lesson.md');
  const there = await at(t);
  await t.post(there.replace(/\/doc\/.*/, '/api/file/close'), {discard: true});
  await t.move(4000);
  const b = await bar(t);
  t.eq([b.state, b.tone, b.save[1]], ['This file was closed in another window. Open it again from the library.', 'bad', true], 'a page whose file was closed elsewhere says so, and cannot save into nothing');
  await t.reload();
  t.has(await t.see(() => document.body.textContent), '404', 'and its address is not found any more');
  await t.open('/studio/');
  await library(t);
});

/* ---------------- from another device */
page('the computer\'s files, from another device', {scene: 'studio/openfile: the library, from another device', open: true}, async t => {
  await browser(t);
  t.eq(await title(t), 'Open a file on ' + t.notes.host, 'the window says whose files it shows');
  await go(t, file(t, 'lesson.md'));
  t.eq((await bar(t)).where, `${t.notes.mine} on ${t.notes.host}`, 'and the bar says on which computer the file is');
  await edit(t);
  const was = await source(t);
  await add(t, '\nFrom another device.\n');
  await t.press('#btn-save');
  t.eq((await disk(t)).files['lesson.md'], was + '\nFrom another device.\n', 'Save writes the file on that computer');
  await t.press('.fb-saveas');
  t.eq(await title(t), 'Save as… on ' + t.notes.host, 'Save as… says whose disk too');
});
