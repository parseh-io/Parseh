// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK WRITTEN AND KEPT BY HAND, from its pages alone: the signs LaTeX takes for its own typed in a book's text and in a meaning (lib/texesc.py); a book or a video brought back from its file
   (lib/make_index.py's panel); and the pencil that opens a chunk, with no way of editing to turn on first.  Scenes: scenes/books-glossing.py, reader-shelf.py. */
/* global SRC, chOpen, chN, closeChunk, setHover, cloudC */
import { page } from '../stage.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';
import { said } from '../scenes/speech-hands.mjs';

const path = t => t.see(() => location.pathname);

/* ================================================================ % & # $ _ { } ~ ^ \ */
const MEANING = 'half & half, 100% {sure} ~ ^ _ # $ \\ done', KEPT = 'half \\& half, 100\\% \\{sure\\} \\textasciitilde{} \\textasciicircum{} \\_ \\# \\$ \\textbackslash{} done';
const rows = t => t.see(() => [...document.querySelectorAll('.pass.p2 .row[data-c]')].map(r => [r.querySelector('.fa'), r.querySelector('.gl .en')].map(e => e ? e.textContent.replace(/\s+/g, ' ').trim() : '')));
for (const [code, folder, name, first, rest] of [
  ['en', 'english', 'Fifty', 'It costs 50% of the R&D budget.', 'Item #1 costs $5 and a_b is {here}.'], ['fa', 'persian', 'Panjah', 'پنجاه درصد یعنی 50% و R&D هم هست.', 'این {متن} و $5 و #1 است.'],
  ['ar', 'arabic', 'Khamsun', 'خمسون بالمئة 50% و R&D هنا.', 'هذا {النص} و $5 و #1.'], ['ja', 'japanese', 'Gojuu', '予算の50%とR&Dです。', '一つ目#1は$5でa_bは{ここ}です。'], ['zh', 'chinese', 'Wushi', '预算的50%和R&D。', '第一#1是$5，a_b在{这里}。'],
  ['hi', 'hindi', 'Pachas', 'यह 50% और R&D है।', 'यह {पाठ} और $5 और #1 है।'], ['fr', 'french', 'Cinquante', 'Il coûte 50% du budget R&D.', 'Le #1 coûte $5 et a_b est {ici}.'], ['tr', 'turkish', 'Elli', 'Bütçenin 50% ve R&D kısmı.', 'Bu #1 ve $5 ve a_b {burada}.'],
  ['de', 'german', 'Fuenfzig', 'Es kostet 50% des R&D Budgets.', 'Das #1 kostet $5 und a_b ist {hier}.'], ['it', 'italian', 'Cinquanta', 'Costa il 50% del budget R&D.', 'Il #1 costa $5 e a_b è {qui}.'],
  ['es', 'spanish', 'Cincuenta', 'Cuesta el 50% del R&D.', 'El #1 cuesta $5 y a_b está {aquí}.'], ['ca', 'catalan', 'Cinquantaca', 'Costa el 50% del R&D.', 'El #1 costa $5 i a_b és {aquí}.']])
  page('signs LaTeX takes for its own: ' + code, {scene: 'adding/book', form: 'desk', open: true, refusals: NO_SOUND}, async t => {
    await t.press('#paths .path[data-path="new"]'); await t.choose('#lang', code); if (code === 'en') await t.choose('#gloss', 'it');
    await t.fill('#title', name); await t.fill('#title_latin', name); await t.fill('#chtext', first + '\n\n' + rest); await t.press('#mkempty'); await t.move(5000);
    const slug = name.toLowerCase(); t.eq(await path(t), `/books/${folder}/${slug}/reader/`, 'a text with them is taken, and its book opens');
    let b = (await t.later('look at the chapters'))[slug]; const n = b.chunks.findIndex(c => c[0] === first);
    t.eq([n >= 0, b.tex.includes('50\\%') && b.tex.includes('R\\&D'), b.right], [true, true, [0, true]], 'in the file they are written as LaTeX wants them, and the book is its text');
    let r = await rows(t); t.eq([r[n][0], r.filter(x => /\\[%&$#_{}]/.test(x[0]))], [first, []], 'the reader shows them as they were typed');
    await t.over(`.pass.p2 .row[data-c="${n}"] .fa`); await t.press('#chpen', {scroll: false}); t.eq(await t.see(() => document.getElementById('chfa').value), first, 'and so does the sheet of a chunk');
    await t.fill('#chen', MEANING); await t.press('#chsave'); await t.move(500); t.has(await t.text('#chstat'), /^saved en/, 'a meaning with every one of them is kept');
    b = (await t.later('look at the chapters'))[slug]; t.eq([b.chunks[n], b.tex.includes(KEPT), b.right], [[first, MEANING], true, [0, true]], 'written as LaTeX wants, read as it was typed');
    t.eq((await rows(t))[n], [first, MEANING], 'on the page too'); await t.reload(); t.eq((await rows(t))[n], [first, MEANING], 'and in the reader opened again');
  });

/* ================================================================ brought back from a file */
const back = (t, name, b64) => t.see(([name, b]) => { const i = document.querySelector('#takefile'), d = new DataTransfer(); d.items.add(new File([Uint8Array.from(atob(b), c => c.charCodeAt(0))], name, {type: 'application/zip'})); i.files = d.files; i.dispatchEvent(new Event('change', {bubbles: true})); }, [name, b64]);
for (const form of ['desk', 'mobile']) page('brought back from a file: ' + form, {scene: 'adding/library', form, open: true, refusals: [...NO_SOUND, /books\/__upload\?name=a-video/]}, async t => {
  await back(t, 'blank-fa.zip', t.notes.zip); await t.move(1500); const says = await said(t, '#takemsg');
  t.has(says, /on the shelf now, not built yet: reload the list and press build on its card/, 'a book: it says that it is on the shelf, and what there is to do'); t.lacks(says, /build\.sh|terminal/, 'with nothing to type in a terminal');
  t.eq([await t.count('#takebuild'), await t.count('#takemsg a.btn'), t.wrote(/__build/).length, await t.sideways()], [0, 0, 0, 0], 'nothing is built from there, and no reader is offered that is not made');
  await t.press('#takereload'); const card = '[data-build*="persian/blank-fa/"]'; t.eq(await t.count('button.card-build' + card), 1, 'the list again: it is there, its button on its card');
  const film = await t.later('a video packed as a file'); await back(t, 'a-video.zip', film); await t.move(1500);
  t.has(await said(t, '#takemsg'), 'that is a video bundle; this is where a book goes', 'a video is not taken among the books, and that is said'); await t.open('/youtube/'); await back(t, 'a-video.zip', film); await t.move(1500);
  t.eq([await t.attr('#takemsg a.btn', 'href'), await t.shown('#takereload'), await t.count('#takebuild')], ['/youtube/v/aB3dE5fG7hI/', true, 0], 'on its own page it is, and its player is a press away');
});

/* ================================================================ the pencil */
const row = n => `.pass.p2 .row[data-c="${n}"]`, word = n => `.p1 .w[data-c="${n}"]`, sheet = t => t.see(() => chOpen ? chN : null), shut = t => t.see(() => { closeChunk(); document.activeElement.blur(); });
const aside = async t => { await t.page.mouse.move(1, 1); await t.move(600); };
page('the pencil: with a mouse', {scene: 'reader/en', form: 'desk', open: true, refusals: NO_SOUND, storage: {bk_hover: '0'}}, async t => {
  t.eq(await t.count('#edittext'), 0, 'there is no editing to turn on');
  await t.over(row(3) + ' .fa'); const inside = () => t.see(s => { const p = document.querySelector('#chpen').getBoundingClientRect(), w = document.querySelector(s).getBoundingClientRect(); return p.width > 0 && p.top >= w.top && p.bottom <= w.bottom && p.left >= w.left && p.right <= w.right; }, row(3));
  t.eq(await inside(), true, 'it is in the corner of the row the mouse is on'); await t.page.mouse.wheel(0, 40); await t.settle(); t.eq(await inside(), true, 'and goes with it when the page is scrolled');
  await t.over('#chpen'); await t.move(900); t.eq(await t.shown('#chpen'), true, 'it waits while the mouse is on it'); await t.press('#chpen', {scroll: false}); t.eq([await sheet(t), await t.see(() => document.getElementById('chfa').value === SRC[3][1]), await t.shown('#chpen')], [3, true, false], 'pressed, that chunk opens, and it goes'); await shut(t);
  await aside(t); await t.press(row(3) + ' .fa'); await t.move(600); t.eq(await sheet(t), null, 'the chunk itself pressed opens nothing');
  await aside(t); await t.over(row(4) + ' .fa'); await t.key('e'); t.eq(await sheet(t), 4, 'E is the same'); await shut(t); await t.see(() => setHover(true));
  await aside(t); await t.over(word(5)); await t.move(300); t.eq([await t.see(() => cloudC), await t.count('#cloud .mkedit'), await t.shown('#chpen')], [5, 1, false], 'over a phrase of the text, the cloud has it, and there is no second one'); await t.press('#cloud .mkedit', {scroll: false}); t.eq(await sheet(t), 5, 'pressed there'); await shut(t);
  await aside(t); await t.over(word(6)); await t.move(300); await t.key('E'); t.eq(await sheet(t), 6, 'and E');
});
page('the pencil: with a finger', {scene: 'reader/en', form: 'tablet', open: true, refusals: NO_SOUND}, async t => {
  await t.press(row(2) + ' .fa'); await t.move(300); t.eq([await t.shown('#chpen'), await sheet(t)], [true, null], 'it comes to the chunk tapped, and nothing else opens'); await t.press('#chpen', {scroll: false}); t.eq(await sheet(t), 2, 'tapped, it opens it');
});
