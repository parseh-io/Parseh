// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STUDIO'S LIBRARY PAGE: its bar and the three menus of it, what each entry does, and the row of the documents shown
   (templates/index.html, static/app.js).  Scenes: scenes/studio-home.py.  A document deleted: page/studio-delete.mjs; a file
   opened from the computer: page/studio-openfile.mjs. */
import { page } from '../stage.mjs';
import { Buffer } from 'node:buffer';

const FIVE = {scene: 'studio/home: five documents', open: true};
const BAR = ['Parseh', 'Studio', '+ New', 'With an LLM ▾', 'Open / import ▾', 'Backup ▾', 'Stop server'];
const MENUS = {
  '#menu-llm': ['With an LLM ▾', [['btn-llm-prompt', 'LLM prompt'], ['btn-paste-answer', 'Paste LLM answer']]],
  '#menu-open': ['Open / import ▾', [['btn-upload', 'Upload .md / .zip'], ['btn-open-file', 'Open a file…']]],
  '#menu-backup': ['Backup ▾', [['btn-backup', 'Backup the whole library'], ['btn-restore', 'Load from backup']]],
};
/* the bar as it is drawn: its rows of names, from the top and the left; what is over something else or past the window; whether the
   page begins under it */
const bar = t => t.see(() => {
  const b = document.querySelector('header.topbar[data-layout="browser"]'), W = document.documentElement.clientWidth, rows = {}, wrong = [];
  const things = [...b.querySelectorAll('.hublink, .brand, #btn-new, summary.btn, #btn-stop, .px-ask')].filter(e => e.getClientRects().length).map(e => {
    const r = e.getBoundingClientRect();
    return {name: e.textContent.replace(/[پف]/g, '').trim(), x: r.left, r: r.right, y: Math.round((r.top + r.height / 2) / 6)};
  }).sort((a, b) => a.y - b.y || a.x - b.x);
  for (const [i, x] of things.entries()) {
    (rows[x.y] = rows[x.y] || []).push(x.name);
    if (x.x < 0 || x.r > W) wrong.push(x.name + ' is past the window');
    if (i && things[i - 1].y === x.y && things[i - 1].r > x.x) wrong.push(x.name + ' is over ' + things[i - 1].name);
  }
  if (document.documentElement.scrollWidth > W) wrong.push('the page is wider than the window');
  if (document.querySelector('.searchrow').getBoundingClientRect().top < b.getBoundingClientRect().bottom) wrong.push('the bar covers the page');
  const stop = things.find(x => x.name === 'Stop server'), before = things.find(x => x.name === 'Backup ▾');
  return {rows: Object.values(rows), wrong, apart: Math.round(stop.x - before.r), end: Math.round(b.getBoundingClientRect().right - stop.r)};
});
const menu = (t, sel) => t.see(sel => {
  const d = document.querySelector(sel), m = d.querySelector('.menu').getBoundingClientRect(), s = d.querySelector('summary').getBoundingClientRect(), W = document.documentElement.clientWidth;
  return {inside: m.left >= 0 && m.right <= W && m.bottom <= innerHeight && m.top >= s.bottom - 1 && document.documentElement.scrollWidth <= W,
    entries: [...d.querySelector('.menu').children].filter(e => e.getClientRects().length).map(e => [e.id, e.firstChild.textContent.trim()]),
    silent: [...d.querySelectorAll('.menu > *')].filter(e => e.title.length < 10 || (d.matches('.bar-menu') && (e.querySelector('small') || {textContent: ''}).textContent.trim().length < 10)).map(e => e.id)};
}, sel);
const open = t => t.see(() => [...document.querySelectorAll('details.dropdown[open]')].map(d => '#' + d.id));
const focus = t => t.see(() => document.activeElement.id || document.activeElement.textContent.trim());
const shown = t => t.count('#cards .card:not([hidden])');
const at = t => t.see(() => location.pathname + location.search);

/* ---------------- the bar */
page('the bar, in a window of every width', FIVE, async t => {
  for (const [w, rows] of [[1280, 1], [1000, 1], [700, 1], [480, 2], [430, 2], [390, 2], [360, 2]]) {
    await t.resize(w, 800);
    const b = await bar(t);
    t.eq(b.rows, rows === 1 ? [BAR] : [['Parseh', 'Studio', 'Stop server'], BAR.slice(2, 6)], `${w} px: ${rows === 1 ? 'one row, everything in its order' : 'two rows, what makes and brings in together on the second'}`);
    t.eq(b.wrong, [], `${w} px: nothing over anything else, past the window or over the page`);
    if (w >= 1000) t.ok(b.end < 20 && b.apart > 60, `${w} px: Stop server is at the far end, apart from the rest`, b);
  }
});
page('the bar on a screen with no mouse, in the browser\'s pages', {...FIVE, form: 'tablet'}, async t => {
  for (const [w, rows] of [[1024, 1], [760, 1], [759, 2], [700, 2], [480, 2], [390, 2], [360, 2]]) {
    await t.resize(w, 844);
    const b = await bar(t);
    t.eq(b.rows, rows === 1 ? [[...BAR, '?']] : [['Parseh', 'Studio', 'Stop server', '?'], BAR.slice(2, 6)], `touch, ${w} px: the "?" is the last thing of the first row, and there are ${rows} rows`);
    t.eq(b.wrong, [], `touch, ${w} px: nothing over anything else, past the window or over the page`);
    await t.press('#menu-backup > summary');
    t.eq([await open(t), (await menu(t, '#menu-backup')).inside], [['#menu-backup'], true], `touch, ${w} px: a tap opens Backup, whole inside the window`);
    await t.press('#menu-backup > summary');
  }
});

/* ---------------- the menus */
page('the menus of the bar', FIVE, async t => {
  for (const w of [1280, 700, 480]) {
    await t.resize(w, 800);
    for (const [sel, [name, entries]] of Object.entries(MENUS)) {
      const before = await open(t);
      await t.press(sel + ' > summary');
      const m = await menu(t, sel);
      t.eq([before, await open(t), await t.text(sel + ' > summary'), m.entries], [[], [sel], name, entries], `${w} px, ${name}: a click opens it on its own entries`);
      t.eq([m.silent, m.inside], [[], true], `${w} px, ${name}: each says what it does, and the menu hangs under its button inside the window`);
      await t.key('Escape');
      t.eq([await open(t), await focus(t)], [[], name], `${w} px, ${name}: Escape shuts it, and the keyboard is back on its button`);
      await t.key('Enter');
      await t.key('Tab');
      t.eq([await open(t), await focus(t)], [[sel], entries[0][0]], `${w} px, ${name}: Enter opens it, and Tab goes to its first entry`);
      await t.page.mouse.click(3, 700);
      await t.settle();
      t.eq(await open(t), [], `${w} px, ${name}: a click beside it shuts it`);
    }
  }
  await t.resize(1280, 800);
  const seen = [];
  for (const sel of ['#menu-llm', '#menu-open', '#menu-backup', '#download-shown', '#menu-llm']) { await t.press(sel + ' > summary'); seen.push(await open(t)); }
  t.eq(seen, [['#menu-llm'], ['#menu-open'], ['#menu-backup'], ['#download-shown'], ['#menu-llm']], 'opening one shuts the one that was open, the documents shown\'s too');
  await t.key('Tab');
  await t.key('Tab');
  t.eq([await focus(t), await open(t)], ['btn-paste-answer', ['#menu-llm']], 'Tab walks the entries of an open menu');
  await t.key('Tab');
  t.eq([await focus(t), await open(t)], ['Open / import ▾', []], 'past the last it goes to the next button, and the menu is shut behind it');
  await t.key('Enter');
  await t.key('Shift+Tab');
  t.eq([await focus(t), await open(t)], ['With an LLM ▾', []], 'and so it is when the keyboard walks back out');
  await t.press('#menu-llm > summary');
  const {x, y} = await t.at('#btn-paste-answer');
  await t.page.mouse.move(x, y);
  await t.page.mouse.down();
  await t.settle();
  t.eq(await open(t), ['#menu-llm'], 'a press on an entry leaves the menu open until the finger is up');
  await t.page.mouse.move(3, 700);
  await t.page.mouse.up();
});
for (const theme of ['dark', 'sepia']) page('the menus and the row, ' + theme, {...FIVE, storage: {parseh_theme: theme}}, async t => {
  await t.press('#menu-open > summary');
  const c = await t.see(() => { const of = (s, k) => getComputedStyle(document.querySelector(s))[k], bg = 'backgroundColor';
    return {bar: of('header.topbar', bg), menu: of('#menu-open .menu', bg), row: of('#shown-row', bg), ink: of('#btn-upload', 'color'), theme: document.body.dataset.theme || document.documentElement.dataset.theme}; });
  t.ok(c.theme === theme && c.menu === c.bar && c.row === c.bar && c.menu !== 'rgb(255, 255, 255)' && c.ink !== c.menu, `${theme}: both are drawn in the theme's own colours`, c);
});

/* ---------------- what the entries do */
page('a new document, in the language of the chip', FIVE, async t => {
  const to = () => t.see(() => { const u = new URL(document.querySelector('#btn-new').href); return u.pathname + u.search; }), seen = [await to()];
  t.ok(await t.see(() => document.querySelector('#btn-new').classList.contains('primary')), '+ New is drawn as the main thing to press');
  for (const lang of ['fa', 'ja']) { await t.press(`.parseh-langs .chip[data-pick="${lang}"]`); seen.push(await to()); }
  t.eq(seen, ['/studio/new', '/studio/new?target=fa', '/studio/new?target=ja'], '+ New follows the language picked');
  await t.press('#btn-new');
  t.eq(await at(t), '/studio/new?target=ja', 'and a click opens it, in that language');
});
page('a chatbot asked, and its answer pasted', FIVE, async t => {
  await t.press('#menu-llm > summary');
  await t.press('#btn-llm-prompt');
  t.eq(await at(t), '/studio/prompt', 'LLM prompt goes to the prompt');
  await t.open('/studio/');
  await t.press('#menu-llm > summary');
  await t.press('#btn-paste-answer');
  t.eq([await open(t), await t.count('#modal-root .modal textarea')], [[], 1], 'Paste LLM answer opens a window, and the menu is shut behind it');
  await t.fill('#modal-root .modal textarea', '---\ntitle: Pasted from a chatbot\ntarget: en\n---\n\nWhat it answered.\n');
  await t.press('#modal-root .modal [data-x="ok"]');
  t.has(await at(t), /^\/studio\/doc\/pasted-from-a-chatbot-[0-9a-f]{6}/, 'what is pasted becomes a document, and the page goes to it');
});
page('a file brought in', FIVE, async t => {
  let chooser = null;
  t.page.on('filechooser', c => { chooser = c; });
  await t.press('#menu-open > summary');
  await t.press('#btn-upload');
  t.eq([await chooser.element().getAttribute('id'), chooser.isMultiple(), await open(t)], ['file-upload', true, []], 'Upload opens the chooser of files, for several at once, and the menu is shut');
  await chooser.setFiles({name: 'uploaded.md', mimeType: 'text/markdown', buffer: Buffer.from('---\ntitle: Uploaded through the menu\nsubtitle:\nnote:\nlang: en\ntarget: it\n---\n\nCaricato.\n')});
  await t.settle();
  t.has(await at(t), /^\/studio\/doc\/uploaded-through-the-menu-[0-9a-f]{6}/, 'the file chosen becomes a document, and the page goes to it');
  await t.open('/studio/');
  t.ok((await t.texts('#cards .card')).some(c => c.includes('Uploaded through the menu')), 'which is in the library');
  await t.press('#menu-open > summary');
  await t.press('#btn-open-file');
  t.eq([await t.count('.of-modal .of-path'), await open(t)], [1, []], 'Open a file… opens the computer\'s files, and the menu is shut');
  await t.key('Escape');
  t.eq([await t.count('.of-modal'), await focus(t), await open(t)], [0, 'Open / import ▾', []], 'the window closed, the keyboard is back on the menu\'s button');
});
page('the library backed up, and put back', FIVE, async t => {
  await t.press('#menu-backup > summary');
  const [href, as, zip] = await t.see(async () => { const a = document.querySelector('#btn-backup'), r = await fetch(a.href), b = new Uint8Array(await r.arrayBuffer()); let s = ''; for (const c of b) s += String.fromCharCode(c); return [new URL(a.href).pathname, r.headers.get('content-disposition'), btoa(s)]; });
  t.eq(href, '/studio/api/export', 'Backup is a plain link to the whole library');
  t.has(as, /^attachment; filename="?exlex-library-\d+-\d+\.zip/, 'which the browser saves as a zip with its day');
  await t.key('Escape');
  const lost = t.notes.ids.Greetings, card = `#cards .card[data-id="${lost}"]`;
  await t.see(id => fetch('/studio/api/docs/' + id, {method: 'DELETE'}).then(r => r.status), lost);
  await t.reload();
  t.eq([await t.count(card), await shown(t)], [0, 4], 'a document is deleted');
  let chooser = null;
  t.page.on('filechooser', c => { chooser = c; });
  await t.press('#menu-backup > summary');
  await t.press('#btn-restore');
  t.eq([await chooser.element().getAttribute('id'), chooser.isMultiple()], ['backup-file', false], 'Load from backup opens the chooser, for one file');
  await t.see(() => { window.__stay = true; });
  await chooser.setFiles({name: 'backup.zip', mimeType: 'application/zip', buffer: Buffer.from(zip, 'base64')});
  await t.settle();
  t.eq(await t.text('#modal-root h3'), '4 documents are already here', 'the documents that are still there are asked about');
  await t.press('#modal-root [data-x="keep"]');
  t.eq([await t.count(card), await shown(t), await t.see(() => window.__stay)], [1, 5, true], 'and the deleted one is back in the page, without a reload');
  t.has(await t.text('#toast'), '1 document restored, 4 left as they are', 'which says what was done');
});

/* ---------------- the documents shown */
page('what is done with the documents shown', FIVE, async t => {
  const row = () => t.see(() => [document.querySelector('#shown-say').textContent, document.querySelector('#btn-download-shown').textContent, document.querySelector('#btn-make-drawings').textContent,
    document.querySelector('#download-shown').classList.contains('disabled'), document.querySelector('#btn-make-drawings').disabled]);
  const says = n => [n ? `The ${n} document${n === 1 ? '' : 's'} shown:` : 'No documents shown:', `Download ${n} shown`, `Make drawings of ${n} shown`, !n, !n];
  t.eq(await row(), says(5), 'the row says how many documents are shown, and so do its buttons');
  t.eq(await t.see(() => { const y = s => document.querySelector(s).getBoundingClientRect(), r = y('#shown-row');
    return [['.searchrow', '.parseh-langs', '#tagbar'].map(s => y(s).bottom <= r.top), y('#cards').top >= r.bottom, [...document.querySelector('#shown-row').children].filter(k => k.getClientRects().length && k.getBoundingClientRect().width).map(k => k.id)]; }),
    [[true, true, true], true, ['shown-say', 'download-shown', 'btn-make-drawings']], 'it stands under the search, the chips and the tags, and above the documents');
  await t.fill('#search', 'greetings');
  t.eq([await shown(t), await row()], [3, says(3)], 'it follows the search');
  await t.press('.parseh-langs .chip[data-pick="ja"]');
  t.eq([await shown(t), await row()], [1, says(1)], 'and the chip of the language');
  t.has(await t.attr('#btn-make-drawings', 'title'), '1 document shown', 'one is one in the button\'s own words too');
  await t.press('.parseh-langs .chip[data-pick="all"]');
  await t.fill('#search', 'zzzz no such document');
  t.eq([await shown(t), await row()], [0, says(0)], 'with none shown both buttons are off');
  await t.fill('#search', 'greetings');
  for (const w of [1280, 700, 480]) {
    await t.resize(w, 800);
    await t.press('#btn-download-shown');
    const m = await menu(t, '#download-shown');
    t.eq([m.entries, m.silent, m.inside], [[['dl-shown-md', 'Markdown (.md)'], ['dl-shown-zip', 'Markdown + media (.zip)']], [], true], `${w} px: Download offers its two shapes, inside the window`);
    await t.key('Escape');
    t.eq(await open(t), [], `${w} px: and Escape shuts it`);
  }
  await t.press('#btn-download-shown');
  await t.press('#dl-shown-md');
  const sent = new URLSearchParams(t.wrote(/\/api\/download/).map(w => w.body)[0]), ids = t.notes.ids;
  t.eq([sent.get('ids').split(',').sort(), sent.get('shape'), await open(t)], [[ids.Greetings, ids['あいさつ'], ids['سلام و احوال‌پرسی']].sort(), 'md', []], 'the shape chosen is asked for the documents shown and no others, and the menu is shut');
  const slow = t.holdAnswer(/POST .*latex\/make/);
  await t.press('#btn-make-drawings', {settle: false});
  await t.drawn();
  t.eq([await t.text('#btn-make-drawings'), await t.shown('#shown-row #btn-make-stop')], ['Starting…', true], 'Make drawings answers at once, with its Stop in the row');
  await slow.go();
  await t.move(2000);
  t.eq([await t.text('#toast'), await row(), await t.shown('#btn-make-stop')], ['No document shown holds a LaTeX drawing.', says(3), false], 'and says so when there is none to make');
});
page('the drawings of the documents shown, on their way', {...FIVE, scene: 'studio/home: five documents, and drawings that take their time'}, async t => {
  await t.press('#btn-make-drawings');
  await t.move(1000);
  t.eq([await t.text('#btn-make-drawings'), await t.see(() => document.querySelector('#btn-make-drawings').disabled), await t.shown('#shown-row #btn-make-stop')], ['Making drawings… 1 of 4', true, true], 'the button counts them, and Stop stands beside it in the row');
  await t.reload();
  t.eq([await t.text('#btn-make-drawings'), await t.shown('#btn-make-stop')], ['Making drawings… 1 of 4', true], 'the page opened again picks the work up where it is');
  await t.press('#btn-make-stop', {settle: false});
  await t.drawn();
  t.eq(await t.text('#btn-make-stop'), 'Stopping…', 'Stop says at once that it was heard');
  await t.later('the program that makes the drawings comes to its end');
  await t.move(2000);
  t.eq([await t.text('#toast'), await t.text('#btn-make-drawings'), await t.shown('#btn-make-stop')], ['Stopped: 2 of 4 LaTeX drawings made.', 'Make drawings of 5 shown', false], 'and at the end how many were made is said, and the button is back');
});
page('the library in a phone\'s browser', {...FIVE, form: 'mobile'}, async t => {
  t.eq(await t.see(() => ['header.topbar', '.topbar-actions', '#btn-new', '#menu-llm', '#menu-open', '#menu-backup', '#btn-stop', '#shown-row', '#btn-download-shown', '#btn-make-drawings', '#btn-make-stop']
    .filter(s => [...document.querySelectorAll(s)].some(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'))), [], 'nothing that writes the library is there: no bar, no menu, no row');
  t.eq([await t.shown('#search'), await shown(t)], [true, 5], 'the search and the documents are');
});
