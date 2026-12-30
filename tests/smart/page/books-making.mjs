// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK MADE BY AN AGENT, IN PLACE: the page that makes its folder (/books/add/, way 3), its card in the library, and what its reader
   adds to itself while the agent works (lib/making.js) -- the panel, the chunk that cannot be edited, the asks, the text given in parts,
   Finish.  What stands behind it: scenes/books-making.py. */
import { page } from '../stage.mjs';
import { NO_SOUND, say } from '../scenes/reader-hands.mjs';

const PANEL = '#mkbox', WHERE = PANEL + ' .mk-where', BOXES = '#chfa,#chtr,#chvoc,#chen', JSONED = f => JSON.parse(f['making.json']);
const TEXT = 'The old man wound the clock.\n\nA child came in.\n';
const books = (name, scene, o, fn) => page(o.form ? `${name}, ${o.form}` : name, {scene: 'making/' + scene, open: true, refusals: NO_SOUND, ...o}, fn);
const press = (t, words) => say(t, PANEL + ' button', words);
const button = t => `.mk-btn[data-layout=${t.form === 'mobile' ? 'mobile' : 'browser'}]`;
const panel = async t => { if (!await t.shown(PANEL)) await t.press(button(t)); };
const panelSays = t => t.see(s => document.querySelector(s).innerText, PANEL);
const look = async t => { const f = (await t.later('look at the folder')); return {...f.files, opened: f.opened}; };
const copied = async t => { await t.see(() => { window.__copied = []; Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: x => { __copied.push(x); return Promise.resolve(); }}}); }); return () => t.see(() => __copied); };
/* a file of these words chosen in the box `sel` */
const give = async (t, sel, name, words) => { await t.see(([s, n, w]) => { const i = document.querySelector(s), d = new DataTransfer(); d.items.add(new File([w.b64 ? Uint8Array.from(atob(w.b64), c => c.charCodeAt(0)) : w], n)); i.files = d.files;
  i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); }, [sel, name, words]); await t.settle(); };
/* what of these lies past the window's edge */
const past = (t, ...sels) => t.see(sels => sels.flatMap(s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e => [s, e.getBoundingClientRect()])
  .filter(([, r]) => r.left < -1 || r.right > document.documentElement.clientWidth + 1).map(([s, r]) => `${s} ${Math.round(r.left)}..${Math.round(r.right)}`)), sels);
const sideways = t => t.see(() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth));
const inWindow = async (t, sel, name) => { const b = await t.box(sel); t.ok(b && b.left >= -1 && b.top >= -1 && b.right <= b.W + 1 && b.bottom <= b.H + 1 && b.w > 0, name, b); };
const chunk = async t => { await t.over('main .pass.p2 .row[data-c="0"] .fa'); };
const FORMS = ['desk', 'mobile'], STEP = "the agent's next step";

/* ---------------------------------------------------------------- the page that makes the folder */
const LANE = '#lane-llm', way3 = async t => { await t.press('.path[data-path="llm"]'); };
const facts = async (t, o) => { for (const [k, v] of Object.entries(o)) await (k === 'lang' ? t.choose('#lang', v) : t.fill('#' + k, v)); };
const CLOCK = {lang: 'en', title: 'The Clock', title_latin: 'The Clock', author: 'a fable', author_latin: 'a fable'};

books('making a folder: what the page asks for', 'add', {}, async t => {
  await way3(t);
  const said = await t.see(() => document.body.innerText);
  t.has(said, /Let an agent make it/, 'the way is the agent’s');
  t.lacks(said, /terminal|conda|setup script|return script|copy the setup|bring it back|PROMPT\.md|working folder/i, 'no terminal and no script is asked of the person');
  t.eq(await t.see(() => { const r = document.querySelector('#ref'); return [r.value, r.options.length, r.options[0].textContent]; }), ['', 1, 'none'], 'Learn from is none, and with no finished book there is none to pick');
  t.eq(await t.see(() => [document.querySelector('#examples').checked, document.querySelector('#alltext').checked]), [false, false], 'my own books are not shown to it, and more text may come, unless a box is ticked');
  t.eq(await t.see(() => [document.querySelector('#mkfolder').disabled, document.querySelector('#mkfolder').title]), [true, 'the title comes first'], 'the button waits, and says for what');
  t.eq((await t.attr('#original', 'accept')).split(',').map(s => s.trim()).filter(s => s[0] === '.').sort(), ['.epub', '.pdf', '.txt'], 'the kinds of original there can be are the ones the box offers');
  await facts(t, CLOCK);
  t.eq(await t.attr('#mkfolder', 'title'), 'choose the original first', 'then for the original');
  await give(t, '#original', 'the-clock.txt', TEXT);
  t.has(await t.text('#originalnote'), 'the-clock.txt, 1 kB', 'the chosen file is named with its size');
  t.eq(await t.see(() => document.querySelector('#mkfolder').disabled), false, 'and the button can be pressed');
  await t.fill('#pages', 'nine');
  t.has(await t.text('#pagesnote'), /ignored/, 'a page range that is none is said to be ignored');
});

for (const form of FORMS) books('making a folder: the folder is made', 'add', {form}, async t => {
  const said = await copied(t);
  await way3(t);
  await facts(t, CLOCK);
  await give(t, '#original', 'the-clock.txt', TEXT);
  await t.press('#ishow summary');
  const shown = await t.text('#itext'), dir = t.notes.books + '/english/the-clock';
  t.has(shown, dir, 'the instructions name the folder it will be');
  t.has(shown, t.notes.lib, 'and this Parseh’s own tools, by their full path');
  t.has(await t.text('#ilen'), /^about \d[\d,]* characters \(about \d[\d,]* tokens\)/, 'their length is said before the copy');
  await t.press('#icopy');
  t.eq(await said(), [shown], 'what is copied is what is shown');
  const fits = async when => { t.eq(await past(t, LANE + ' *', '#mkresult *'), [], when + 'nothing of the way lies past the window’s edge'); t.eq(await sideways(t), 0, when + 'and the page does not scroll sideways'); };
  await fits('');
  await t.press('#mkfolder');
  t.eq(await t.text('.bigpath'), dir, 'the page says where the folder is');
  t.has(await t.text('#mkresult'), /read AGENTS\.md and begin/, 'and what to tell the agent');
  t.lacks(await t.text('#mkresult'), /Parseh (?:starts|has started|is starting)/i, 'whom Parseh does not start');
  await fits('made, ');
  await t.press('#mkcopy');
  t.eq((await said()).at(-1), dir, 'copy the path copies it');
  await t.press('#mkopen');
  const f = await look(t);
  t.eq(f.opened, [dir], 'open the folder asks the computer’s file manager for it');
  t.eq(f['original/the-clock.txt'], TEXT, 'the original is the file that was chosen');
  t.eq(f['AGENTS.md'], shown, 'the agent is given the text the page showed');
  t.eq(JSONED(f).more_coming, true, 'and more text may come');
  t.eq(await t.see(() => document.querySelector('#mkfolder').disabled), true, 'a second press is shut');
  t.has(await t.text('#mkfwhy'), 'a book is already at books/english/the-clock/', 'since that name is taken now');
  await t.open('/books/english/the-clock/reader/');
  t.has(await t.text('#mktocome'), /Nothing to read yet/, 'its reader is there at once');
  await t.open('/books/');
  t.has(await t.text('a.book[data-making="english/the-clock"] [data-making-tag]'), /being made · not started yet/, 'and its card in the library');
});

books('making a folder: this is all the text', 'add', {}, async t => {
  await way3(t);
  await facts(t, CLOCK);
  await give(t, '#original', 'the-clock.txt', TEXT);
  await t.press('#alltext');
  await t.press('#mkfolder');
  t.eq(JSONED(await look(t)).more_coming, false, 'ticked before the folder is made, the agent waits for no more');
});

books('making a folder: in Persian, with its two choices', 'add', {}, async t => {
  await way3(t);
  await facts(t, {lang: 'fa', title: 'فارسی شکر است', title_latin: 'Farsi shekar ast', author: 'محمدعلی جمال‌زاده', author_latin: 'Mohammad-Ali Jamalzadeh'});
  t.eq(await t.see(() => getComputedStyle(document.querySelector('#title')).direction), 'rtl', 'the title is written right to left');
  await give(t, '#original', 'farsi.txt', 'فارسی شکر است.\n');
  const opt = n => `#instrmount .llmrow-opt[data-option="${n}"] select`;
  t.eq(await t.see(s => document.querySelector(s).value, opt('marks')), 'marks', 'the short vowels are written unless it is told otherwise');
  await t.press('#ishow summary');
  t.has(await t.text('#itext'), /The short vowels are written/, 'and the instructions say so');
  await t.choose(opt('marks'), 'nomarks');
  await t.choose(opt('translit'), 'ipa');
  await t.move(500);
  const shown = await t.text('#itext');
  t.has(shown.split('\n')[0], /· IPA · no marks$/, 'the choices made are in the first line of the instructions');
  t.has(shown, /The short vowels are left alone/, 'and in their text');
  await t.press('#mkfolder');
  const f = await t.later('look at the Persian folder'), b = JSON.parse(f['book.json']);
  t.eq([b.title, b.author, b.translit], ['فارسی شکر است', 'محمدعلی جمال‌زاده', 'ipa'], 'the book keeps the Persian letter for letter, and its scheme');
  t.eq(f['AGENTS.md'], shown, 'the agent is given the text the page showed');
  t.eq(JSONED(f).instructions.marks, 'nomarks', 'the choice is kept for when they are written again');
});

books('making a folder: with a prompt of my own', 'add', {}, async t => {
  await t.post('/settings/api/prompts/save', {surface: 'book-new', kind: 'added', name: 'my book rules', text: 'Never gloss the names of people.'});
  await t.reload();
  await way3(t);
  await facts(t, CLOCK);
  await give(t, '#original', 'the-clock.txt', TEXT);
  const MENU = '#instrmount .llmrow-pm select';
  await t.choose(MENU, await t.see(s => ([...document.querySelectorAll(s + ' option')].find(o => o.textContent === 'my book rules') || {}).value, MENU));
  await t.press('#ishow summary');
  await t.move(500);
  const shown = await t.text('#itext');
  t.has(shown.split('\n')[0], '· custom: my book rules', 'the first line says whose they are');
  t.has(shown, /Write only inside this folder[\s\S]*Never gloss the names of people\.\s*$/, 'mine comes after Parseh’s');
  await t.press('#mkfolder');
  t.eq((await look(t))['AGENTS.md'], shown, 'and the agent is given both');
});

books('making a folder: from another device', 'add, another device', {form: 'mobile'}, async t => {
  await way3(t);
  t.lacks(await t.text(LANE), /computer only|computer's alone/i, 'nothing is said to be the computer’s alone');
  await facts(t, CLOCK);
  await give(t, '#original', 'the-clock.txt', TEXT);
  await t.press('#mkfolder');
  t.eq(await t.text('.bigpath'), t.notes.books + '/english/the-clock', 'it is made, and the path shown');
  t.eq(await t.count('#mkopen'), 0, 'no button opens a window on the computer’s screen');
  t.has(await t.text('#mkopensaid'), /screen of the computer Parseh runs on/, 'and why is said');
});

/* ---------------------------------------------------------------- the library */
books('the library: a book being made', 'the library', {}, async t => {
  const tag = slug => t.text(`a.book[data-making="${slug}"] [data-making-tag]`);
  t.has(await tag('english/not-started'), /^being made · not started yet/, 'its card says where the making stands');
  t.has(await tag('persian/farsi'), /^being made · batch 2 of 2/, 'each card its own');
  t.eq(await t.count('a.book[data-making="english/finished"]'), 0, 'a finished one says nothing of it');
  for (const w of [1280, 390]) { await t.resize(w, 844); t.eq([await sideways(t), await past(t, 'a.book', '[data-making-tag]')], [0, []], `at ${w} the page does not scroll sideways, and every card is in it`); }
  await t.later(STEP);
  await t.move(30000);
  t.has(await tag('english/not-started'), /source recovered/, 'the card follows the agent with no reload');
  await t.later('the making is over');
  await t.move(30000);
  t.has(await t.see(() => [...document.querySelectorAll('[data-making-tag]')].map(e => e.textContent).join('|')), /finished/, 'and says when the making is over');
  await t.reload();
  t.eq(await t.count('a.book[data-making="english/one-in"]'), 0, 'opened again, that card is an ordinary book’s');
});

/* ---------------------------------------------------------------- the panel */
for (const form of FORMS) books('a book not started: its reader', 'not-started', {form}, async t => {
  t.eq(await t.text(button(t) + ' .mk-txt'), 'being made · not started yet', 'the header’s button says where the making stands');
  t.has(await t.text('#mktocome'), /Nothing to read yet/, 'the page says there is nothing to read yet');
  await inWindow(t, button(t), 'the button is in the window');
  await panel(t);
  t.has(await panelSays(t), /The agent has not written anything yet\. Open the folder in the agent you use, and tell it: read AGENTS\.md and begin\./, 'the panel says what to do');
  t.has(await panelSays(t), /No ask has been written yet/, 'and that nothing was asked');
  await inWindow(t, PANEL, 'the panel is in the window');
  if (form === 'desk') { await t.resize(390, 844); await inWindow(t, button(t), 'in a narrow window too, the button'); await inWindow(t, PANEL, 'and the panel'); t.eq(await past(t, '#mktocome'), [], 'and what the page says'); }
  await t.later(STEP);
  await t.move(5000);
  t.has(await t.text(WHERE), /source recovered/, 'open, it follows the agent with no reload');
  await t.later(STEP);
  await t.move(5000);
  t.has(await panelSays(t), /The chapter table: 1 \(1 paragraph\), 2 \(1 paragraph\)\. No chapter is written yet\. Still to come: 1, 2\./, 'the chapters it decided on, and which are to come');
  await t.later(STEP);
  await t.move(5000);
  t.has(await t.text(WHERE), /batch 2 of 2/, 'then the batch it is at');
  t.eq(await t.texts(PANEL + ' ul li'), ['check_batch: 0 errors', 'assemble: ALL PARAGRAPHS CLEAN', 'the agent has not said it is done: its record says "batch 2 of 2", and what it writes next is lost once the book is finished'], 'with the tools’ own words, and that the agent is not done');
});

books('the panel: closed and opened', 'one-in', {}, async t => {
  await panel(t);
  await t.key('Escape');
  t.eq(await t.shown(PANEL), false, 'Escape closes it');
  await panel(t);
  await t.press(PANEL + ' .mk-x');
  t.eq(await t.shown(PANEL), false, 'and so does its ✕');
  await panel(t);
  await t.reload();
  t.eq(await t.shown(PANEL), true, 'left open, it is open after the page is read again');
});

books('the panel: a page older than the last batch', 'one-behind', {}, async t => {
  t.eq(await t.count('.row[data-c]'), 0, 'the page has no chunk of the new batch');
  t.has(await t.text('#mktocome'), /More is written than this page shows\. Look at it now brings it; still to come after that: chapter 2/, 'and says so under the text');
  await panel(t);
  t.has(await panelSays(t), /has written more since this page was built/, 'and in the panel');
  await press(t, 'look at it now');
  await t.move(3000);
  t.has(await t.text('main'), /The old man/, 'look at it now brings the batch');
  t.eq(await t.shown(PANEL), true, 'the panel comes back open');
  t.lacks(await panelSays(t), /has written more since/, 'and the page is current');
  t.has(await t.text('#mktocome'), /Still to come: chapter 2/, 'with what is still to come under it');
});

books('the panel: on a computer with no shell', 'one-behind, no shell', {refusals: [...NO_SOUND, /__build/]}, async t => {
  await panel(t);
  t.eq(await t.see(() => [...document.querySelectorAll('#mkbox button')].find(b => b.textContent === 'the PDF of these chapters').hidden), true, 'the PDF of these chapters is not offered');
  t.has(await panelSays(t), /not available on this computer, which has no shell to make it\. The reader is available/, 'and why is said');
  const no = await t.see(async () => { const r = await fetch('__build', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{"what": "draft"}'}); return [r.status, (await r.json()).error]; });
  await t.settle();
  t.eq([no[0], /not available on this computer/.test(no[1])], [409, true], 'asked all the same, it is refused in the same words');
  await press(t, 'look at it now');
  await t.move(3000);
  t.has(await t.text('main'), /The old man/, 'the reader is built all the same');
});

books('the panel: the PDF of these chapters', 'one-in', {}, async t => {
  await panel(t);
  await press(t, 'the PDF of these chapters');
  await t.move(5000);
  const a = await t.attr(PANEL + ' a.mk-a', 'href');
  t.has(a, /\/one-in\/frankdraft\.pdf\?t=/, 'made, it can be opened: a draft beside the book, never the book’s own PDF');
  t.has(await panelSays(t), /open the PDF — made just now/, 'and when it was made');
  await t.later(STEP);
  await t.move(5000);
  t.has(await panelSays(t), /older than the newest batch: make it again/, 'after the next batch it is said to be older');
});

books('the panel: what is wrong is said', 'one-in', {}, async t => {
  await panel(t);
  await t.later('made under an older Parseh');
  await t.move(5000);
  t.has(await panelSays(t), /Parseh was updated during the making: it began under a0\.1\.0 and this is a\d/, 'Parseh updated meanwhile, with both versions');
  await t.later('the record half written');
  await t.move(5000);
  t.has(await panelSays(t), /cannot be read just now/, 'a record half written');
  t.eq(await t.see(() => document.querySelector('#bookinfo').disabled), true, 'which does not let the book be edited');
  await t.later('the record whole again');
  await t.move(5000);
  t.lacks(await panelSays(t), /cannot be read just now/, 'and it goes when the record is whole');
});

/* ---------------------------------------------------------------- the bar has room for its button before it is there */
for (const [scene, form, width] of [...['one-in', 'farsi', 'parts', 'not-started'].flatMap(s => [[s, 'desk', 1280], [s, 'mobile', null]]), ['one-in', 'desk', 1000], ['one-in', 'desk', 700], ['finished', 'desk', 1280]])
  books(`the text stays where it is as the book opens: ${scene}, ${form}${width ? ', ' + width : ''}`, scene, {form, open: false}, async t => {
    if (width) await t.resize(width, 800);
    const top = () => t.see(() => Math.round(document.querySelector('main').getBoundingClientRect().top)), shown = () => t.see(() => [...document.querySelectorAll('.mk-btn')].filter(e => e.getClientRects().length).length);
    const h = t.holdAnswer(/__making$/);
    await t.open(t.notes.path);
    await t.move(3000);
    const before = [await shown(), await top()];
    await h.go();
    await t.move(3000);
    t.eq([before[0], await shown(), await top() - before[1]], [0, scene === 'finished' ? 0 : 1, 0], 'the text stands where it stood before the button came');
  });

/* ---------------------------------------------------------------- no editing, and the asks */
for (const [form, scene, ask, chunk0, address] of [['desk', 'one-in', 'Make it literal.', 'The old man', 'chapter 1, paragraph 1, subparagraph 1.1, chunk 0'], ['desk', 'farsi', 'معنی را تحت‌اللفظی بنویس', null, 'chapter 1, paragraph 1, subparagraph 1.1, chunk 0']])
  books('a chunk while the agent works: ' + scene, scene, {form}, async t => {
    const folder = await look(t);
    t.has(await t.attr('#rgn', 'title'), /being made by an agent/, 'gloss with an LLM is off, and says why');
    t.eq(await t.see(() => ['#rgn', '#bookinfo'].filter(s => !document.querySelector(s).disabled)), [], 'neither it nor the book’s facts can be pressed');
    await chunk(t);
    t.has(await t.attr('#chpen', 'title'), /editing is off while an agent makes this book/, 'the pencil says why');
    await t.press('#chpen', {scroll: false});
    t.has(await t.text('#chbox .mk-chnote'), /erased by its next batch/, 'so does the sheet');
    t.eq(await t.see(() => ['#chsave', '#chdel', '#chundo', '#chsplit', '#chjoin', '#chjoinp', '#chfree', '#chrgn', '#chins'].filter(s => { const e = document.querySelector(s); return e && e.getClientRects().length; })), [], 'nothing in it writes, divides or joins');
    t.eq(await t.see(s => [...document.querySelectorAll(s)].filter(e => !e.readOnly).map(e => e.id), BOXES), [], 'and no box can be typed in');
    t.ok(await t.shown('#chsrc'), 'the sources are still there');
    await inWindow(t, '#mkchask', 'ask about this chunk is in the window');
    t.eq(await past(t, '#chbox', '#chbox .mk-chnote', '#chbox .mk-ask'), [], 'the sheet lies in the window');
    await t.resize(390, 844);
    t.eq(await past(t, '#chbox', '#chbox .mk-chnote', '#chbox .mk-ask', '#mkchask'), [], 'in a narrow window too');
    const first = await t.see(() => document.querySelector('#chfa').value);
    if (chunk0) t.eq(first, chunk0, 'the chunk is shown');
    await t.fill('#chbox .mk-ask textarea', ask);
    await t.press('#mkchask');
    t.has(await t.text('#chbox .mk-said'), /written to ASKS\.md/, 'it says the ask is written');
    const f = await look(t);
    t.has(f['ASKS.md'].normalize(), `— about a chunk\n\n${address}:\n> ${first}\n\n${ask}\n`.normalize(), 'with the chunk’s address, its words and mine');
    t.has(f['ASKS.md'], ask, 'mine letter for letter');
    t.eq(f['ch1.tex'], folder['ch1.tex'], 'and the book’s own text is as the agent left it');
  });

books('a chunk while the agent works: the door', 'one-in', {refusals: [...NO_SOUND, /__edit\/chunk/]}, async t => {
  const was = (await look(t))['ch1.tex'];
  const r = await t.see(async () => { const r = await fetch('__edit/chunk', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({index: 0, fields: {en: 'mine'}})}); return [r.status, await r.json()]; });
  await t.settle();
  t.eq([r[0], r[1].making], [409, true], 'an edit is refused whatever the page does');
  t.has(r[1].error, /erased by its next batch/, 'in words');
  t.eq((await look(t))['ch1.tex'], was, 'and nothing is written');
});

books('an ask from now on', 'one-in', {}, async t => {
  await panel(t);
  await press(t, 'ask');
  t.has(await panelSays(t), /write what to change first/, 'an empty ask is not sent');
  await t.fill(PANEL + ' textarea[aria-label="what to change from now on"]', 'Please write the meanings in capitals from now on.');
  await press(t, 'ask');
  t.has(await panelSays(t), /written to ASKS\.md at .* — the agent reads it before its next batch/, 'it says where it went');
  t.has((await look(t))['ASKS.md'], /— what to change from now on\n\nPlease write the meanings in capitals from now on\.\n/, 'and it is there, dated');
  t.has(await panelSays(t), /1 ask written so far\./, 'the asks are counted');
  await t.fill(PANEL + ' textarea[aria-label="what to change from now on"]', 'And short.');
  await press(t, 'ask');
  t.has(await panelSays(t), /2 asks written so far\./, 'one and one are two');
  await t.later(STEP);
  await t.move(5000);
  await t.press(PANEL + ' details:not([id]) summary');
  t.has(await panelSays(t), /written in capitals/, 'what the agent did about it is in its notes');
  await press(t, 'look at it now');
  await t.move(3000);
  t.has(await t.text('main'), /A CHILD CAME IN/, 'and in the text');
  t.has(await t.text('#mktocome'), /Still being made\./, 'with every chapter in, the book is still being made');
});

/* ---------------------------------------------------------------- the folder, and another device */
books('the folder: from the panel', 'farsi', {}, async t => {
  const said = await copied(t);
  await panel(t);
  t.eq(await t.text(PANEL + ' code.mk-path'), t.notes.dir, 'its path is shown');
  await inWindow(t, button(t), 'in a book written right to left the button is in the window');
  await inWindow(t, PANEL, 'and the panel');
  await press(t, 'copy the path');
  t.eq(await said(), [t.notes.dir], 'and copied');
  await press(t, 'open the folder');
  t.eq((await look(t)).opened, [t.notes.dir], 'and opened');
  t.has(await panelSays(t), /were written (?:just now|\d+ (?:seconds?|minutes?|hours?) ago), with the short vowels left as the source has them and the transliteration in IPA\./, 'how the instructions were written is said');
  const before = await look(t);
  await t.later('the instructions are old ones');
  await press(t, 'write the instructions again');
  t.has(await panelSays(t), /tell it to read AGENTS\.md again/, 'written again, the person is told to tell the agent');
  const after = await look(t);
  t.has(after['AGENTS.md'].split('\n')[0], /· IPA · no marks$/, 'they are the book’s own again');
  t.eq(Object.keys(before).filter(n => !/AGENTS|CLAUDE|skills|opened/.test(n) && before[n] !== after[n]), [], 'and nothing the agent made is touched');
});

for (const form of FORMS) books('the folder: from another device', 'one-in, another device', {form, refusals: [...NO_SOUND, /__making\/open/]}, async t => {
  await panel(t);
  t.eq(await t.text(PANEL + ' code.mk-path'), t.notes.dir, 'the path is shown');
  t.lacks(await panelSays(t), /open the folder\n/, 'no button opens it');
  t.has(await panelSays(t), /shows it on the screen of the computer Parseh runs on/, 'and why is said');
  const r = await t.see(async () => { const r = await fetch('/books/english/one-in/__making/open', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}); return [r.status, await r.json()]; });
  await t.settle();
  t.eq([r[0], r[1].path], [403, t.notes.dir], 'asked all the same, it is refused with the path');
  t.eq((await look(t)).opened, [], 'and no window opens');
  await t.fill(PANEL + ' textarea[aria-label="what to change from now on"]', 'Keep it short.');
  await press(t, 'ask');
  t.has((await look(t))['ASKS.md'], 'Keep it short.', 'an ask is written from there');
});

/* ---------------------------------------------------------------- the text, a part at a time */
for (const form of FORMS) books('more text for the agent: a file', 'parts, another device', {form}, async t => {
  await panel(t);
  t.has(await t.text('#mkparts'), /part 1.*taken by the agent/, 'the first original is part 1, taken');
  t.has(await t.text('#mkmore'), /More text may still come/, 'more may come');
  await t.press('#mkadd summary');
  await press(t, 'add the text');
  t.has(await t.text('#mkpartsaid'), /paste some text, or choose a file, first/, 'nothing is sent when nothing is given');
  await give(t, '#mkpartfile', 'part2.txt', t.notes.part2);
  t.has(await t.text('#mkadd'), /part2\.txt, 1 kB\. The box above is not used\./, 'the file is named with its size');
  await t.choose('#mkpartwhere', 'new|');
  await t.fill('#mkpartlabel', 'second half');
  t.eq(await past(t, PANEL, PANEL + ' *'), [], 'the box lies in the window');
  await t.press('#mkpartadd');
  t.has(await t.text('#mkpartsaid'), /part 2 added: the agent takes it before its next batch/, 'it says what comes of it');
  t.has(await t.text('#mkparts'), /part 2 · second half · 1 kB · a new chapter\s*not taken by the agent yet/, 'and is listed as not taken');
  const f = await look(t);
  t.eq(f['original/part-002-part2.txt'], t.notes.part2, 'the file is in the folder as it was');
  t.has(f['ASKS.md'], /a part was added[\s\S]*part-002-part2\.txt/, 'and the agent is told');
  await t.later(STEP);
  await t.move(5000);
  t.has(await t.text('#mkparts'), /part 2.*taken by the agent — the agent decided: a new chapter/, 'taken before the next batch, with what the agent decided');
});

books('more text for the agent: pasted, and it is all', 'parts', {}, async t => {
  await panel(t);
  await t.press('#mkadd summary');
  await t.fill('#mkparttext', 'The end.');
  await t.press('#mkpartlast');
  await t.press('#mkpartadd');
  t.has(await t.text('#mkparts'), /part 2 · part-002-pasted\.txt.*the agent decides where it goes/, 'pasted words are a part too');
  t.has(await t.text('#mkmore'), /You said this is all the text/, 'and with the box ticked, the last');
  let f = await look(t);
  t.eq([f['original/part-002-pasted.txt'], JSONED(f).more_coming], ['The end.', false], 'both are kept');
  t.has(f['ASKS.md'], /this is all the text/, 'and told to the agent');
  await press(t, 'more text is coming');
  f = await look(t);
  t.has(await t.text('#mkmore'), /More text may still come/, 'which can be taken back');
  t.eq(JSONED(f).more_coming, true, 'and is');
});

/* ---------------------------------------------------------------- finish */
books('finish: what it waits for', 'parts', {}, async t => {
  await panel(t);
  t.has(await panelSays(t), /Before you finish:[\s\S]*the agent has not said it is done/, 'what stands in the way is said before the press');
  await press(t, 'finish…');
  t.has(await panelSays(t), /Finish anyway\?/, 'the press asks again');
  await t.resize(390, 844);
  t.eq(await past(t, PANEL, PANEL + ' *'), [], 'in a narrow window all of it lies inside');
  await press(t, 'not yet');
  t.lacks(await panelSays(t), /Finish anyway\?/, 'not yet takes the question away');
  t.eq(t.wrote(/__making\/finish/).length, 0, 'and nothing was finished');
});

books('finish: a paragraph that is not its source', 'all-in', {}, async t => {
  await t.later('the source is not what the book says');
  await panel(t);
  t.has(await t.text(WHERE), /waiting for the next part/, 'every part is in, and the agent waits');
  await press(t, 'finish…');
  t.has(await panelSays(t), /Has the agent stopped\?/, 'with nothing in the way it asks only whether the agent stopped');
  await press(t, 'yes, finish now');
  await t.move(10000);
  t.has(await panelSays(t), /1 paragraph does not reproduce its source[\s\S]*chapter 1 paragraph 1 does not reproduce its source \(it differs at character \d+\)/, 'it stops, and says which paragraph and where');
  t.has(await panelSays(t), /put what is said above right, then finish again/, 'and what to do');
  await t.resize(390, 844);
  t.eq(await past(t, PANEL, PANEL + ' *'), [], 'in a narrow window all of it lies inside');
  t.eq(await t.see(() => document.querySelector('#bookinfo').disabled), true, 'the book is still the agent’s');
  await t.later('the source is right again');
  await press(t, 'finish…');
  await press(t, 'yes, finish now');
  await t.move(15000);
  t.eq(await t.count('.mk-btn, #mkbox, #mktocome'), 0, 'put right, the making ends and the page is an ordinary book’s');
});

for (const [form, scene] of [['desk', 'all-in'], ['mobile', 'all-in, another device'], ['desk', 'all-in, no TeX']]) books('finish: ' + scene, scene, {form}, async t => {
  await panel(t);
  await press(t, 'finish…');
  await press(t, 'yes, finish now');
  await t.move(15000);
  t.eq(await t.count('.mk-btn, #mkbox, #mktocome'), 0, 'nothing of the making is left on the page');
  const f = await look(t);
  t.eq(JSONED(f).state, 'finished', 'the book is finished');
  t.eq('main.pdf' in f, !/TeX/.test(scene), 'its PDF is built where there is TeX');
  t.has(f['ASKS.md'], /— finished\n\nThe person finished this book from Parseh\. Stop:/, 'an agent still at work is told to stop');
  if (form === 'mobile') return;
  t.eq(await t.see(() => ['#bookinfo', '#rgn'].filter(s => document.querySelector(s).disabled)), [], 'what was off works again');
  await chunk(t);
  await t.press('#chpen', {scroll: false});
  t.eq(await t.count('#chbox .mk-ask'), 0, 'the chunk’s sheet offers no ask');
  await t.fill('#chen', 'the old fellow');
  await t.press('#chsave');
  t.has(await t.text('#chstat'), /saved en into ch1\.tex/, 'and saves');
  t.has((await look(t))['ch1.tex'], '{the old fellow}', 'into the book’s own text');
});

/* ---------------------------------------------------------------- text into a book that is made: /books/add/, "add to a book" */
const EXTEND = {open: '/books/add/?path=extend'};
books('more text for a finished book: the agent makes it', 'add, with books on the shelf', EXTEND, async t => {
  await t.choose('#addinto', '/books/english/finished');
  t.eq(await t.see(() => [document.querySelector('#addwho').hidden, document.querySelector('#addwho_me').checked]), [false, true], 'both ways are offered, and by hand is the one chosen');
  t.has(await t.text('#addwho_agent_note'), /reopens the making/, 'the other says it reopens the making');
  await t.press('#addwho_agent');
  t.eq(await t.see(() => [document.querySelector('#addwhere_auto').checked, document.querySelector('#addauto_row').hidden]), [true, false], 'the agent decides where it goes, unless told');
  await t.fill('#aptext', 'Chapter three begins here.');
  await t.press('#addto');
  t.has(await t.text('#addresult'), /Added as part 2\. The agent takes it before its next batch — the making was reopened: tell it to carry on\. It goes where the agent decides\./, 'it says all that came of it');
  for (const w of [1280, 390]) { await t.resize(w, 844); t.eq([await sideways(t), await past(t, '#addwho *', '#addresult')], [0, []], `at ${w} it lies in the window`); }
  const f = await look(t), m = JSONED(f);
  t.eq([m.state, m.parts.map(p => p.chapter), m.sources.done], ['making', ['new', 'auto'], [1]], 'the book is being made again, with what the agent recorded kept');
  t.has(f['ASKS.md'], /— finished[\s\S]*— reopened[\s\S]*is taken back/, 'the agent is told, after the word to stop');
  await t.open('/books/english/finished/reader/');
  await panel(t);
  t.has(await panelSays(t), /Before you finish:[\s\S]*part 2 has not been taken by the agent yet/, 'its reader waits for the new part');
  t.lacks(await panelSays(t), /the agent has not said it is done/, 'and not for an agent that had said it was done');
});

books('more text for a finished book: by hand', 'add, with books on the shelf', EXTEND, async t => {
  await t.choose('#addinto', '/books/english/finished');
  await give(t, '#apfile', 'more.txt', 'A dog barked.\n');
  await t.fill('#appages', '1-1');
  t.has(await t.text('#apfilenote'), /more\.txt, 1 kB\./, 'the file is named with its size');
  t.has(await t.text('#appagesnote'), /ignored/, 'pages are a PDF’s: here they are ignored, and it says so');
  await t.press('#addto');
  t.has(await t.text('#addresult'), /Added\. 1 paragraphs, 1 sentences, \d+ blank chunks, as chapter 3\./, 'the text is in as blank chunks');
  for (const w of [1280, 390]) { await t.resize(w, 844); t.eq([await sideways(t), await past(t, '#addwho *', '#addresult')], [0, []], `at ${w} it lies in the window`); }
  const f = await look(t);
  t.eq((f['source/paras/ch3_p00.txt'] || '').trim(), 'A dog barked.', 'its source is kept');
  t.eq(JSONED(f).state, 'finished', 'and no agent is called');
});

books('more text for a finished book: some pages of a PDF', 'add, with books on the shelf', EXTEND, async t => {
  await t.choose('#addinto', '/books/english/finished');
  await give(t, '#apfile', 'more.pdf', {b64: t.notes.pdf});
  await t.fill('#appages', '1-1');
  await t.press('#addto');
  t.has(await t.text('#addresult'), /Added\./, 'it is added');
  const f = await look(t), paras = Object.keys(f).filter(n => n.startsWith('source/paras/ch3')).map(n => f[n].trim());
  t.eq(paras, ['The second page is here.'], 'the page that was asked for (counted from 0, as the box says), and no other');
});
