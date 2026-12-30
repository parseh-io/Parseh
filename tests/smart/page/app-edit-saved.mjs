// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A DEVICE'S EDIT MODE WRITES, IN A VIDEO AND IN A BOOK (lib/appmedia.js), by touch, and read back from their own files.  What is on the screen: page/app-edit.mjs.  Android ending Parseh meanwhile:
   journey/videos-edit.mjs.  Scenes: scenes/app-edit.py. */
/* global ParsehAppMedia, ParsehPlayer, META, SRC, srcOf */
import { page } from '../stage.mjs';
import { band, button, chosen, chunk, CHUNK, DB, draft, enter, field, files, fits, FORMS, isOn, KINDS, mark, more, one, PEN, phrase, seen, sheet, write } from '../scenes/edit-hands.mjs';

const NONE = [/timings\.json$/], at = (form = 'phone', more) => ({scene: 'app-edit', form, refusals: NONE, ...more});
const save = t => button(t, 'Save', '.am-chunk'), said = t => t.text('.am-chunk .am-said'), open = t => t.shown(CHUNK), state = (t, k) => t.see(k => ParsehAppMedia.state[k], k);
/* how many times the page was loaded: a book's cut, a detail, a name load it again */
const loads = t => t.asked.filter(a => a.method === 'GET' && /^\/(youtube\/v\/[^/]+|books\/[^/]+\/[^/]+\/reader)\/$/.test(a.path)).length;

page('a video: the meaning, a colour, the words', at('phone', {refusals: [/api\/edit/]}), async t => {
  const now = async () => (await files(t)).video.segments[1].chunks[1];
  await enter(t, t.notes.video); await sheet(t, phrase(1, 1)); const was = await now();
  await write(t, field('en'), 'excuse me, written on the device'); await button(t, 'Red', '.am-chunk'); await save(t);
  t.eq([await open(t), await now()], [false, {...was, en: 'excuse me, written on the device', col: 'red'}], 'the meaning and the colour are in its file, and nothing else is changed');
  t.has(await t.attr(phrase(1, 1), 'class'), 'red', 'and the phrase is drawn again');
  await sheet(t, phrase(1, 1)); await write(t, field('fa'), was.fa + ' جان'); await save(t); t.has(await said(t), /transcript|reproduce/i, 'words the transcript has not are refused, in words'); t.eq((await now()).fa, was.fa, 'and not written');
  await t.press('.am-chunk .am-free'); await save(t); const c = await now(); t.eq([c.fa, c.free, await open(t)], [was.fa + ' جان', true, false], '“need not reproduce” ticked, they are');
});
page('a book: the meaning, the words', at('phone', {refusals: [...NONE, /__edit/]}), async t => {
  await enter(t, t.notes.book); const n = await chosen(t), src = await t.see(n => srcOf(n), n), was = (await files(t)).book, one = chunk(n), k = loads(t);
  await sheet(t, one); await write(t, field('en'), 'MEANING FROM THE DEVICE'); await save(t);
  t.eq((await files(t)).book, was.replace(src.en, 'MEANING FROM THE DEVICE'), 'the meaning is in the chapter’s source, and nothing else is changed');
  t.eq([loads(t) - k, await isOn(t), (await t.text(`.row[data-c="${n}"]`)).includes('MEANING FROM THE DEVICE')], [0, true, true], 'the chunk is drawn again, the page not loaded again');
  await sheet(t, one); await write(t, field('fa'), src.fa + 'ی'); await save(t); t.eq([(await said(t)).length > 10, (await files(t)).book.includes(src.fa + 'ی')], [true, false], 'words the original has not are refused, in words');
  await t.press('.am-chunk .am-free'); await save(t); t.eq([(await files(t)).book.includes(src.fa + 'ی'), await open(t)], [true, false], '“need not reproduce” ticked, they are written');
});

page('a video: a phrase cut in two and joined', at(), async t => {
  const g = async () => (await files(t)).video.segments[2].chunks, there = () => t.count('#segs .seg[data-i="2"] .fa .w');
  await enter(t, t.notes.video); const was = await g(), n = await there(), k = loads(t);
  await sheet(t, phrase(2, 0)); await more(t, '✂ Cut in two'); await button(t, 'Cut it here', '.am-divide'); t.eq([(await g()).length, await there(), await isOn(t)], [was.length + 1, n + 1, true], 'cut in two, in its file and on the page');
  await sheet(t, phrase(2, 0)); await more(t, 'Join it to the next'); t.eq(await t.shown('.am-divide [data-k=en]'), true, 'joining: the joined fields are shown first'); await button(t, 'Join them', '.am-divide');
  const c = await g(); t.eq([c.length, c.map(x => x.fa), await there(), loads(t) - k], [was.length, was.map(x => x.fa), n, 0], 'joined, the words are as they were, and the page was not loaded again');
});
page('a book: a chunk cut in two and joined', at(), async t => {
  await enter(t, t.notes.book); const n = await chosen(t), len = await t.see(() => SRC.length), k = loads(t), was = await t.see(n => srcOf(n).fa, n);
  await sheet(t, chunk(n)); await more(t, '✂ Cut in two'); await button(t, 'Cut it here', '.am-divide'); await t.settle();
  t.eq([await t.see(() => SRC.length), loads(t) - k, await isOn(t), (await state(t, 'cameBack')).said], [len + 1, 1, true, 'Cut in two'], 'cut in two: the reader loaded again, in the edit mode, saying what was done');
  const b = await t.box(chunk(n)); t.ok(b.top >= 0 && b.bottom <= b.H, 'and at the same chunk', b);
  await sheet(t, chunk(n)); await more(t, 'Join it to the next'); await button(t, 'Join them', '.am-divide'); await t.settle();
  t.eq([await t.see(() => SRC.length), (await state(t, 'cameBack')).said, await t.see(n => srcOf(n).fa, n)], [len, 'Joined', was], 'joined again');
});

for (const kind of KINDS) page(`a ${kind}: a stretch given to a chatbot`, at('phone', {allow: ['clipboard-read', 'clipboard-write']}), async t => {
  const film = kind === 'video', [a, z] = film ? [phrase(1, 0), phrase(2, 0)] : ['main .sub[data-s="0"] [data-c]', 'main .sub[data-s="1"] [data-c]'];
  await enter(t, t.notes[kind]); const k = loads(t); await band(t, 'Gloss a stretch'); await mark(t, a); await mark(t, z); await button(t, 'Next', '.dk-pickbar');
  await button(t, 'Gloss again', '.am-llmsheet'); await button(t, 'Copy the prompt', '.am-llmsheet'); const p = await state(t, 'prompt'); t.ok(p.ok && p.fill > 0 && /Parseh prompt/.test(p.prompt), 'the prompt is made', p); t.eq(await t.see(() => navigator.clipboard.readText()), p.prompt, 'and copied');
  const doc = JSON.parse(p.prompt.slice(p.prompt.lastIndexOf('```json') + 7, p.prompt.lastIndexOf('```'))); let n = 0; for (const u of doc[film ? 'captions' : 'sentences']) for (const c of u.chunks || []) if (c.todo) { c.en = `CHATBOT ${n++}.`; c.tr = c.tr || 'tr'; }
  await t.fill('.am-llmsheet.dk-in textarea', '```json\n' + JSON.stringify(doc, null, 1) + '\n```'); await button(t, 'Fill from the answer', '.am-llmsheet'); t.eq(await t.shown(DB), true, 'what is there already is asked about'); await button(t, 'Replace them', DB); await t.settle();
  const f = await files(t), has = [...Array(n).keys()].filter(i => (film ? JSON.stringify(f.video.segments.slice(1, 3)) : f.book).includes(`CHATBOT ${i}.`)).length; t.eq([n > 1, has, await isOn(t), loads(t) - k], [true, n, true, film ? 0 : 1], film ? 'every meaning of the answer is in its file, and the page not loaded again' : 'every meaning of the answer is in the source, and the reader loaded again in the edit mode');
  if (film) t.has(await t.see(() => JSON.stringify(ParsehPlayer.edit.segs().slice(1, 3))), 'CHATBOT 0.', 'and the page has them');
});

page('a video: its information and its level', at(), async t => {
  await enter(t, t.notes.video); await band(t, 'Information and level'); await fits(t, 'the information'); t.eq(await t.count('.am-info.dk-in .am-reorders'), 0, 'Persian: nothing about the order it is read in');
  await t.choose('.am-info select[data-k=level]', 'advanced'); await button(t, 'Save', '.am-info'); await t.settle(); t.eq([(await files(t)).about.level, await isOn(t), !!await state(t, 'cameBack')], ['advanced', true, true], 'the level is in its file, and the page is back in the edit mode');
});
page('a Japanese video: read out of its written order', at(), async t => {
  const pressed = () => t.attr('.am-info.dk-in .am-reorders', 'aria-pressed'); await enter(t, t.notes.japanese); await band(t, 'Information and level'); t.eq(await pressed(), 'false', 'the switch is there, and off'); await fits(t, 'the information');
  await button(t, 'Read out of its written order', '.am-info'); await button(t, 'Save', '.am-info'); await t.settle(); t.eq([(await files(t))['japanese about'].reorders, await isOn(t)], [true, true], 'saved, back in the edit mode');
  await band(t, 'Information and level'); t.eq(await pressed(), 'true', 'and on, opened again');
});
page('a Japanese phrase’s line of words', at(), async t => {
  await enter(t, t.notes.japanese); await sheet(t, phrase(2, 0)); t.eq(await t.shown(CHUNK + ' .wordstrip'), true, 'its words are in the sheet, one by one'); await fits(t, 'the words');
  await t.press(CHUNK + ' .ws-astext'); await write(t, CHUNK + ' .ws-text', '今日(きょう) は'); await t.blur(); await save(t); t.eq([(await files(t)).japanese.segments[2].chunks[0].words, await open(t)], ['今日(きょう) は', false], 'saved with the phrase');
});
page('a book: its details, and a chapter’s name', at(), async t => {
  const contents = () => t.shown('#tocwrap .tocedit[data-kind=chapter]');
  await t.open(t.notes.book); await t.see(() => document.querySelector('#toc').click()); await t.settle(); t.eq([await t.shown('#tocwrap'), await contents()], [true, false], 'reading: the contents have no ✎'); await t.see(() => document.querySelector('#toc').click()); await t.settle();
  await enter(t); await band(t, 'The book’s details'); await write(t, '.am-info ' + '[data-k="year"]', '1999'); await button(t, 'Save', '.am-info'); await t.settle(); t.eq([await t.see(() => META.editable.year), JSON.stringify((await files(t))['book about']).includes('1999') || (await files(t)).book.includes('1999'), await isOn(t)], ['1999', true, true], 'the year is saved, and the reader loaded again in the edit mode');
  await band(t, 'Name the chapters'); t.eq([await contents(), await t.shown('#tocwrap .tocedit[data-kind=section], #tocsecs')], [true, false], 'the contents: a ✎ for each chapter, none for a section'); await fits(t, 'the contents');
  await t.press('#tocwrap .tocedit[data-kind=chapter]'); await write(t, DB + ' input', 'فصل آزمایشی'); await button(t, 'Save', DB); await t.settle(); t.eq([(await t.texts('#tocwrap .tocchn')).some(x => x.includes('فصل آزمایشی')), (await files(t)).book.includes('فصل آزمایشی')], [true, true], 'the name is in the contents and in the chapter’s source');
});

page('a note made in a seam', at(), async t => {
  await enter(t, t.notes.video); await t.see(() => document.querySelectorAll('.gap .plus')[2].setAttribute('data-seam', '')); await t.press('[data-seam]'); const url = await t.see(() => location.pathname); t.has(url, /\/notes\/doc\/[^/]+\/edit$/, 'its editor opens');
  await t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); }); await t.type(null, '\nA note in a seam.'); await t.blur(); await t.press('#ae-save');
  const [, book, id] = url.match(/^(.*)\/doc\/([^/]+)\/edit$/); t.has((await t.get(`${book}/api/docs/${id}`)).markdown, 'A note in a seam.', 'it is saved'); await t.press('#ae-back'); t.eq([await t.see(() => location.pathname), await t.see(() => !!(window.ParsehAppMedia && ParsehAppMedia.ready))], [t.notes.video, true], '← goes back to the player');
});

page('a video deleted and put back', at(), async t => {
  const gone = async () => (await files(t)).video === null, bin = async () => ((await t.get('/youtube/api/trash')).videos || []).map(v => t.notes.video.includes(v.id)), back = async what => { await t.open('/m/settings/holds/'); await fits2(t, what); await t.press('[data-vputback]'); t.eq([await t.count('[data-vputback]'), await gone()], [0, false], what + ': put back from Settings'); };
  await enter(t, t.notes.video); await band(t, 'Delete this video'); t.eq([await t.shown(DB), await gone()], [true, false], 'the edit mode asks first'); await button(t, 'Delete', DB); await t.settle(); t.eq([await t.see(() => location.pathname), await gone(), await bin()], ['/m/videos/', true, [true]], 'deleted: off the shelf, and in the bin'); await back('from its page');
  await t.open('/m/videos/'); const channel = await t.see(() => [...document.querySelectorAll('a[href^="/m/videos/"]')].find(a => /Fixture/.test(a.textContent)).getAttribute('href')); await t.open(channel);
  await t.hold(`.m-book[data-video="${t.notes.video.split('/')[3]}"]`); const b = await t.see(() => { const b = [...document.querySelectorAll('.dk-actionbar')].find(x => !x.hidden), d = b.querySelector('#ah-sel-delete'); return {first: b.firstElementChild.getAttribute('data-dk'), says: d.textContent, filled: d.classList.contains('dk-primary'), off: d.disabled, n: AppHolds.select.selected().length}; });
  t.eq(b, {first: 'seldone', says: 'Delete…', filled: false, off: false, n: 1}, 'its card held: it is chosen, and the bar is every shelf’s: Done first, then Delete…, not filled'); t.eq(await t.small('.dk-actionbar'), [], 'in a finger’s size');
  await button(t, 'Delete', '.dk-actionbar'); await button(t, 'Delete', DB); t.eq([await t.count('.m-book[data-video="' + t.notes.video.split('/')[3] + '"]'), await gone()], [0, true], 'deleted from the shelf'); await back('from the shelf');
});
const fits2 = async (t, what) => t.eq([await t.see(() => { const b = document.querySelector('[data-vputback]').getBoundingClientRect(); return b.width >= 47.5 && b.height >= 47.5 && b.right <= innerWidth; }), await t.sideways()], [true, 0], what + ': Put back is in a finger’s size, on the screen');

for (const form of FORMS) for (const kind of KINDS) page(`a ${kind}: what was typed and not saved, ${form}`, at(form), async t => {
  const film = kind === 'video', typed = () => t.see(s => { const f = document.querySelector(s); return f && f.value; }, CHUNK + ' [data-k=en]');
  await enter(t, t.notes[kind]); await sheet(t, await one(t, kind)); await write(t, field('en'), 'as typed'); await t.blur(); await t.move(1500); await t.reload(); t.eq([await isOn(t), await typed()], [true, 'as typed'], 'the page loaded again: in the edit mode, the sheet open, as it was typed');
  if (form !== 'phone') { await t.press(CHUNK + ' .dk-x'); t.eq([await t.see(() => { const a = document.activeElement; return a !== document.body && !!a.closest('main, #segs'); }), (await draft(t)).includes('as typed')], [true, false], '× throws it away, and the focus is in the text again'); return; }
  await write(t, field('en'), ' more', {add: true}); await t.hide({settle: false}); await t.drawn(); t.has(await draft(t), 'as typed more', 'the app put in the background: written at once'); await t.resume(); t.eq(await typed(), 'as typed more', 'in front again, it is as it was typed');
  await t.blur(); await t.back(); t.eq([await open(t), await isOn(t), (await draft(t)).includes('as typed more')], [false, true, true], 'Back closes the sheet and keeps what was typed');
  await mark(t, film ? phrase(2, 0) : chunk(await chosen(t) + 1)); await t.press(PEN); t.eq([await t.shown(DB), await open(t)], [true, false], 'another one opened: it asks what to do with it'); await button(t, 'Throw them away', DB); t.eq([await open(t), await typed() === 'as typed more'], [true, false], 'thrown away, the other one’s sheet opens');
  await t.back(); await t.back(); t.eq(await isOn(t), false, 'Back again leaves the edit mode');
});

for (const kind of KINDS) page(`a ${kind}: Look it up`, at('phone', {scene: 'app-edit/a dictionary'}), async t => {
  await enter(t, t.notes[kind]); const was = await files(t); await sheet(t, await one(t, kind)); const f = () => t.see(() => Object.fromEntries(['en', 'tr', 'voc'].map(k => [k, (document.querySelector('.am-chunk [data-k=' + k + ']') || {}).value || '']))), a = await f(); await more(t, 'Look it up');
  const rows = await t.texts('.am-lookup .am-ldict .am-lrow'), pairs = await t.texts('.am-lookup .am-lpairs .am-lrow'); t.eq([rows.length > 0, pairs.length > 0], [true, true], 'the dictionary’s rows and the sentences somebody translated'); await fits(t, 'Look it up');
  const [word, sound] = rows[0].split('romanisation')[0].split(' · '), [sense, theirs] = [await t.text('.am-lookup .am-ldict .am-lsense'), await t.text('.am-lookup .am-lpairs .am-lsense')];
  await button(t, 'romanisation →', '.am-lookup'); await button(t, 'meaning →', '.am-lookup'); await button(t, 'its meaning →', '.am-lookup'); await button(t, '→ vocabulary', '.am-lookup'); await t.back(); const b = await f();
  t.eq([b.tr.startsWith(a.tr) && b.tr.length > a.tr.length && sound.startsWith(b.tr.slice(a.tr.length).trim()), b.en.startsWith(a.en) && b.en.slice(a.en.length).includes(sense) && b.en.endsWith(theirs), b.voc.startsWith(a.voc) && b.voc.slice(a.voc.length).includes(word.trim())], [true, true, true], 'each put into the sheet after what was there');
  t.eq(await files(t), was, 'and nothing written before Save');
});

for (const kind of KINDS) page(`a ${kind} changed on another computer`, at('phone', {scene: 'app-edit/a partner'}), async t => {
  await enter(t, t.notes[kind]); await sheet(t, await one(t, kind)); await write(t, field('en'), 'MY DRAFT'); await t.blur(); await t.move(1500); await t.back(); await t.back(); t.eq([await isOn(t), (await draft(t)).includes('MY DRAFT')], [false, true], 'what was typed is kept, and the mode is off');
  t.eq(await t.later(`the ${kind} changed there`), 'CHANGED ON THE PARTNER', 'its change has come'); await t.hide(); await t.resume(); await t.move(2000);
  const note = '[data-sync-changed]'; t.has(await t.text(note), new RegExp(`This ${kind} was changed on Study desk[^]*kept`), 'the page says where it was changed, and that what was typed is kept'); t.eq([await t.count(note + ' button') >= 2, await t.small(note)], [true, []], 'its buttons in a finger’s size');
  await t.press(note + ' [data-sc=primary]'); await t.move(3000); t.eq([await t.see(s => (document.querySelector(s) || {}).value, field('en')), await t.count(note)], ['MY DRAFT', 0], 'Reload: what was typed is in its sheet again, and it is not said twice');
  if (kind === 'video') t.has(await t.see(() => JSON.stringify(ParsehPlayer.edit.segs())), 'CHANGED ON THE PARTNER', 'and the other computer’s change is on the page');
});

/* the book's vocabulary as rows: cut into them and joined again, byte for byte */
const ROWS = '.am-chunk .am-vocrows .dk-rows-row', ROW = '.am-vocsheet.dk-in', V = k => `${ROW} [data-v=${k}]`;
page('the vocabulary of every seeded book, cut into rows and joined', at('phone', {refusals: [/\/books\/.*\.(json|mp3)$/]}), async t => {
  for (const [code, path] of Object.entries(t.notes.books)) { await t.open(path); const r = await t.see(() => { const V = ParsehAppMedia.voc, bad = []; let n = 0;
    for (let i = 0; i < SRC.length; i++) { const c = srcOf(i); if (!c || !c.voc) continue; n++; const ps = V.pieces(c.voc); if (V.join(ps) !== c.voc) bad.push(i);
      for (const x of ps) if (x.kind !== 'blank' && x.kind !== 'other' && V.apply(x, Object.fromEntries(Object.keys(x.parts).map(k => [k, V.shown(x, k)]))) !== x.src) bad.push(x.src); }
    return {some: n > 0, bad}; }); t.eq(r, {some: true, bad: []}, code + ': the same bytes, also where every field is put back as it is shown'); }
});
page('a book: its vocabulary as rows', at(), async t => {
  const tex = async () => (await files(t)).book, last = () => t.see(s => [...document.querySelectorAll(s)].pop().innerText, ROWS);
  await enter(t, t.notes.book);
  const n = await t.see(() => { for (const e of document.querySelectorAll('main .pass .w[data-c]')) { const n = +e.dataset.c, c = srcOf(n); if (c && c.voc && ParsehAppMedia.voc.pieces(c.voc).filter(x => x.kind === 'dw').length >= 2 && rowOf(n) && rowOf(n).querySelector('.gl')) return n; } return null; }), voc = await t.see(n => srcOf(n).voc, n), was = await tex(), one = chunk(n);
  await sheet(t, one); const r = await t.see(s => { const box = document.querySelector('.am-chunk'), R = [...document.querySelectorAll(s)]; return {rows: R.length >= 2, macros: /\\/.test(box.querySelector('.am-vocrows').innerText) || [...box.querySelectorAll('textarea,input')].some(x => x.getClientRects().length && /\\[a-z]+\{/.test(x.value)),
    names: [...R[0].querySelectorAll('button')].map(b => b.getAttribute('aria-label').split(' ')[0]), adds: [...box.querySelectorAll('.dk-rows-adds button')].map(b => b.textContent.trim())}; }, ROWS);
  t.eq(r, {rows: true, macros: false, names: ['Change', 'Remove'], adds: ['＋ word', '＋ verb']}, 'a row for each word, with ✎ and ×, ＋ word and ＋ verb under them, and no macro in sight'); await fits(t, 'the rows');
  await t.press(`${ROWS}:nth-child(1) .dk-rows-edit`); const f = await t.see(s => [...document.querySelectorAll(s + ' [data-v]')].map(x => [x.dataset.v, /\\/.test(x.value)]), ROW); t.eq([f.length >= 3, f[0][0], f.some(x => x[1])], [true, 'w', false], 'a row’s sheet: its word, its sound, its meaning, as plain fields'); await fits(t, 'a row’s sheet');
  await button(t, 'Done', ROW); await save(t); t.eq([await said(t), await tex() === was], ['Nothing changed.', true], 'opened and saved with no change: nothing is written');
  const want = await t.see(() => { const V = ParsehAppMedia.voc, ps = V.pieces(document.querySelector('.am-chunk [data-k=voc]').value), i = ps.findIndex(x => x.kind === 'dw'); return {row: ps.filter(x => x.kind !== 'blank').indexOf(ps[i]) + 1, src: ps[i].src, all: ps.map((x, k) => k === i ? V.apply(x, {m: 'A MEANING, AND MORE'}) : x.src).join(';')}; });
  await t.press(`${ROWS}:nth-child(${want.row}) .dk-rows-edit`); await write(t, V('m'), 'A MEANING, AND MORE'); await button(t, 'Done', ROW); await save(t); const changed = await tex(); t.eq([want.all.includes('A MEANING, AND MORE'), want.all !== voc, changed === was.replace(voc, want.all)], [true, true, true], 'one meaning changed: that alone is changed in the source');
  await sheet(t, one); await button(t, '＋ word', '.am-chunk'); for (const [k, w] of [['w', 'کتاب'], ['t', 'ketāb'], ['m', 'book, pl. کتب']]) await t.type(V(k), w); await button(t, 'Done', ROW); await save(t); t.has(await tex(), '; \\dw{کتاب}{ketāb} book, pl. \\pw{کتب}', '＋ word: written as the book writes one, a word of the book in its meaning too');
  await sheet(t, one); await t.press(`${ROWS}:last-child .dk-rows-remove`); await save(t); t.eq(await tex() === changed, true, '× takes it away: the source as it was before, byte for byte');
  await sheet(t, one); await t.press(`${ROWS}:nth-child(1) .dk-rows-edit`); await write(t, V('m'), ' {x}', {add: true}); await button(t, 'Done', ROW); t.has(await t.text(ROW + ' .am-said'), 'Edit the source', 'a brace is refused in the row, which says where it can be written');
  await t.fill(V('m'), 'water & more'); await button(t, 'Done', ROW); t.has(await t.text(ROW + ' .am-said'), /“&”.*and|and.*“&”/, '“&” is refused in the row, with what to write'); await t.press(ROW + ' .dk-x');
  const SRC_ = '.am-vocsource-sheet.dk-in'; await more(t, 'Edit the source of the vocabulary'); t.eq(await t.see(([s, n]) => document.querySelector(s + ' textarea').value === srcOf(n).voc, [SRC_, n]), true, 'More, Edit the source: as the book writes it'); await fits(t, 'the source');
  await write(t, SRC_ + ' textarea', '; \\dw{آب}{āb} water', {add: true}); await button(t, 'Done', SRC_); t.eq([/آب[^]*water/.test(await last()), (await tex()).includes('{آب}')], [true, false], 'Done draws the rows again, and nothing is written before Save');
});
page('a book’s vocabulary as rows, beside the page', at('tablet-sideways'), async t => {
  await enter(t, t.notes.book); await sheet(t, chunk(await t.see(() => { for (const e of document.querySelectorAll('main .pass .w[data-c]')) { const n = +e.dataset.c, c = srcOf(n); if (c && c.voc && ParsehAppMedia.voc.pieces(c.voc).filter(x => x.kind === 'dw').length >= 2) return n; } return null; }))); await t.bring('.am-chunk .am-vocrows'); t.ok(await t.count(ROWS) >= 2, 'its rows'); await fits(t, 'the rows');
});
