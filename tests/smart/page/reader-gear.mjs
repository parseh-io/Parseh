// SPDX-License-Identifier: GPL-3.0-or-later
/* THE GEAR ⚙ OF A BOOK'S READER (lib/gear-reader.js on lib/pagesettings.js): what each of its rows does to the page, on a
   computer and on a phone, for books of every kind and for readers built before it was.  The chunks side by side:
   reader-flow.mjs.  Scenes: scenes/reader-shelf.py. */
import { page, ROOT } from '../stage.mjs';
import { drawn, flip, gear, groups, isOn, kept, NO_SOUND, PANEL, pick, reach, row, rowsOf, said, say, shut, stage } from '../scenes/reader-hands.mjs';

const ROWS = JSON.parse(Deno.readTextFileSync(`${ROOT}/lib/languages.json`));
const passes = code => ROWS[code].passes, NUM = {vocal: 1, chunks: 2, bare: 3, alt: 4, aloud: 5};
const LOCKED = 'Hover mode shows the glosses in the cloud instead.';
const at = (code, more = {}) => ({scene: `reader/${code}`, form: 'desk', open: true, refusals: NO_SOUND, ...more});
const on = (t, sel) => t.see(s => document.querySelector(s).classList.contains('on'), sel);
const has = (t, cls) => t.see(c => document.body.classList.contains(c), cls);
const lv = (key, more = '') => `${row('levels')} .pg-lv[data-pg-level=${key}] ${more}`;
const face = (t, key) => t.text(`[data-toggle=no${NUM[key]}]`);
/* a name typed: it is taken when the typing stops */
const named = async (t, sel, words) => { await t.fill(sel, words); await t.move(600); };
const rests = (t, id) => t.see(s => document.querySelector(s).disabled, row(id) + ' button.pg-switch, ' + row(id) + ' select');

/* ---------------------------------------------------------------- on a computer */
page('the gear on a computer: its place, the levels and their names', at('fa'), async t => {
  const b = await t.see(() => { const b = document.querySelector('[data-parseh-gear]'); return [[...b.parentNode.children].filter(c => c.getClientRects().length).pop() === b, b.textContent, b.getAttribute('aria-label'), b.getAttribute('aria-expanded')]; });
  t.eq(b, [true, '⚙page', 'Settings of this page', 'false'], 'its button ends the first row of the header');
  const under = (await t.box('[data-parseh-gear]')).bottom;
  await gear(t);
  const p = await t.box(PANEL);
  t.ok(await t.count('.pg-panel.pg-popover') === 1 && p.top >= under - 1 && p.left >= 0 && p.right <= p.W && p.bottom <= p.H, 'it opens a popover under the button, inside the window', p);
  t.eq([await t.attr('[data-parseh-gear]', 'aria-expanded'), await t.text('.pg-panel .pg-title')], ['true', 'This page'], 'and says that it is open');
  t.eq(await groups(t), ['levels', 'looking', 'text', 'colours', 'interface'], 'the themes of a book with no recording: no Listening');
  t.eq(await t.see(s => [...document.querySelectorAll(s)].map(l => l.querySelector('input[type=checkbox]').checked), row('levels') + ' .pg-lv'), [true, true, true, true], 'every level is ticked');
  await t.press(lv('bare', '.pg-lvcheck'));
  t.eq([await t.shown('.p3'), await on(t, '[data-toggle=no3]'), await kept(t, 'bk_no3')], [false, false, '1'], 'a level unticked goes from the page, and is kept so');
  await t.press(lv('bare', '.pg-lvcheck'));
  t.eq([await t.shown('.p3'), await on(t, '[data-toggle=no3]')], [true, true], 'ticked, it is back');
  await t.see(() => document.querySelector('[data-toggle=no4]').click());
  await t.settle();
  t.eq(await t.see(s => document.querySelector(s).checked, lv('alt', 'input[type=checkbox]')), false, 'a level put away on the page is unticked in the open gear');
  await named(t, lv('vocal', '.pg-lvname'), 'Mine');
  t.eq([await face(t, 'vocal'), await kept(t, 'bk_lvl:fa:vocal'), await t.attr('#hovermode', 'title')], ['Mine', 'Mine', 'the text alone (the levels Mine and Plain), the glosses in a hover cloud over it (H)'], 'a name typed is on the level\'s button, and hover mode says it');
  await t.move(2000);
  t.eq((await t.get('/__prefs')).settings['bk_lvl:fa:vocal'].v, 'Mine', 'and the toolbox keeps it for the person');
  await named(t, lv('chunks', '.pg-lvname'), 'abcdefghijklmnop');
  t.eq([await face(t, 'chunks'), await t.see(s => document.querySelector(s).value, lv('chunks', '.pg-lvname'))], ['abcdefghijkl', 'abcdefghijkl'], 'a name is twelve letters at the most');
  await named(t, lv('chunks', '.pg-lvname'), '');
  await t.press('.pg-panel .pg-title');
  t.eq([await face(t, 'chunks'), await t.see(s => document.querySelector(s).value, lv('chunks', '.pg-lvname'))], ['Chunks', 'Chunks'], 'emptied, it is the usual name again');
});

for (const code of Object.keys(ROWS).filter(k => !k.startsWith('_')))
  page(`the levels' names, ${code}`, at(code), async t => {
    const want = passes(code).map(p => ['no' + NUM[p.key], p.name, p.title]);
    t.eq(await t.see(() => [...document.querySelectorAll('.pgrp [data-toggle^=no]:not([data-toggle=nogloss])')].map(b => [b.dataset.toggle, b.textContent, b.title])), want, 'the buttons say what each level is');
    await gear(t);
    t.eq(await t.see(s => [...document.querySelectorAll(s)].map(l => ['no' + ({vocal: 1, chunks: 2, bare: 3, alt: 4, aloud: 5})[l.dataset.pgLevel], l.querySelector('.pg-lvname').value, l.querySelector('.pg-lvhelp').textContent]), row('levels') + ' .pg-lv'), want, 'and so does the gear');
    t.eq(await t.see(() => ['main .p1', 'header', '.pg-panel'].map(s => getComputedStyle(document.querySelector(s)).direction)), [ROWS[code].dir === 'rtl' ? 'rtl' : 'ltr', 'ltr', 'ltr'], 'the text reads its own way, the header and the gear left to right');
    const k = passes(code)[0];
    await named(t, lv(k.key, '.pg-lvname'), 'نام');
    t.eq([await face(t, k.key), await kept(t, `bk_lvl:${code}:${k.key}`)], ['نام', 'نام'], 'a name in any script is taken, for this language');
  });

page('the gear on a computer: glosses, the cloud, the bars', at('fa'), async t => {
  await gear(t);
  t.eq([await isOn(t, 'gloss'), await isOn(t, 'hover')], [true, false], 'to begin with the glosses are beside the chunks, not in a cloud');
  await flip(t, 'gloss');
  t.eq([await t.shown('.row .gl'), await on(t, '[data-toggle=nogloss]')], [false, false], 'Glosses off: none beside the chunks');
  await flip(t, 'gloss');
  t.ok(await t.shown('.row .gl'), 'and on again');
  await flip(t, 'hover');
  t.eq([await on(t, '#hovermode'), await t.shown('.pass.p2'), await rests(t, 'gloss'), (await said(t, 'gloss')).why], [true, false, true, LOCKED], 'the cloud on: the Chunks level is put away, and Glosses rests, saying why');
  t.eq([await t.see(s => document.querySelector(s).disabled, lv('chunks', 'input[type=checkbox]')), await t.text(row('levels') + ' .pg-why')], [true, LOCKED], 'the tick of Chunks rests too, saying why');
  await shut(t);
  await t.over('.p1 .w[data-c="1"]');
  t.eq([await t.shown('#cloud'), await t.see(() => (document.querySelector('#cloud .en') || {}).textContent)], [true, await t.see(() => document.querySelector('.row[data-c="1"] .gl .en').textContent)], 'a chunk pointed at opens the cloud with its meaning');
  await t.page.mouse.move(2, 2);
  await t.settle();
  await flip(t, 'hover');
  t.eq([await t.shown('.pass.p2'), await rests(t, 'gloss')], [true, false], 'the cloud off: nothing rests');
  await flip(t, 'bars');
  t.eq([await drawn(t, 'header', '#barsback'), await t.text('#barsback'), await t.count(PANEL)], [[false, true], '⌄ show bars', 1], 'Hide the bars: the header goes, a corner button brings it back, and the gear stays');
  await flip(t, 'bars');
  t.eq(await drawn(t, 'header', '#barsback'), [true, false], 'turned off, the bars are back');
  await t.see(() => document.getElementById('bars').click());
  await t.settle();
  t.eq([await isOn(t, 'bars'), await t.count(PANEL)], [true, 1], 'the page\'s own "hide bars": the row follows');
  await shut(t);
  await t.press('#barsback');
  await gear(t);
  t.eq([await isOn(t, 'bars'), await t.shown('header')], [false, true], 'and its "show bars"');
});

page('the gear on a computer: looking a word up', at('fa'), async t => {
  await gear(t, 'looking');
  t.eq(await rowsOf(t, 'looking'), ['dictmode', 'lookupset'], 'with no dictionary: the entries Parseh ships, and the way to get one');
  t.has((await said(t, 'dictmode')).help, 'the written entries (AI model)', 'which is said');
  t.has(await t.see(s => new URL(document.querySelector(s).href).pathname, row('lookupset') + ' a'), /^\/settings\/reading-help\/$/, 'it goes to Parseh\'s own settings');
  await t.see(() => { DICT.ready = DICT.words = DICT.defines = MT.ready = true; document.getElementById('dictmode').hidden = false; showDefs(); });
  await t.settle();
  t.eq(await rowsOf(t, 'looking'), ['dictmode', 'defmode', 'defmt', 'lookupset'], 'with a dictionary that defines, and a translator: their rows');
  t.eq([await rests(t, 'defmode'), (await said(t, 'defmode')).why, (await said(t, 'defmt')).name], [true, 'Turn the dictionary on first.', 'Translate the definitions into English'], 'the definitions rest while the dictionary is off, saying so');
  await flip(t, 'dictmode');
  t.eq([await on(t, '#dictmode'), await t.see(() => DICT.on), await rests(t, 'defmode')], [true, true, false], 'the dictionary on: the definitions wake');
  await flip(t, 'defmode');
  t.eq([await t.see(() => DICT.defs), await rests(t, 'defmt')], [true, false], 'the definitions on: their translation wakes');
  t.eq(await drawn(t, '#stopbnd', '#hoverpause', '#defmode', '#defmt', '#lookupset'), [false, false, false, false, false], 'what the gear holds is not on the page as well');
});

page('the gear on a computer: the text, Aa', at('fa'), async t => {
  await gear(t, 'text');
  t.eq(await t.see(() => [...document.querySelectorAll('.pg-panel [data-pg-group=text] [data-pg-row]')].map(r => (r.querySelector('.pg-nametext') || r.querySelector('button')).textContent)),
       ['Persian text size', 'Gloss size', 'Text width', 'Line spacing', 'Put the text back to normal'], 'its sliders, named');
  const size = () => t.see(() => parseFloat(getComputedStyle(document.querySelector('.p1 .w')).fontSize));
  const usual = await size(), lines = () => t.see(() => parseFloat(getComputedStyle(document.querySelector('.p1')).lineHeight)), high = await lines(), slide = (id, v) => t.fill(`${row('typo-' + id)} input[type=range]`, String(v));
  await slide('fa', 30);
  t.eq([usual, await size(), JSON.parse(await kept(t, 'bk_typo')).fa, await t.text(row('typo-fa') + ' output')], [20, 30, 30, '30 px'], 'the text grows, and is kept so on this device');
  const wide = await lines();
  await slide('lead', 1.4);
  t.near(await lines() / wide, 1.4, 0.05, 'the lines stand further apart');
  await t.press(row('typo-reset') + ' button');
  t.eq([await size(), await t.see(s => document.querySelector(s).value, row('typo-fa') + ' input'), await lines()], [20, '20', high], '"back to normal" puts them back, on the page and in the gear');
  await shut(t);
  await t.press('#typo');
  const top = async () => { const g = await t.box('.pg-panel [data-pg-group=text]'), b = await t.box('.pg-panel .pg-body'); return Math.abs(g.top - b.top) < 40; };
  t.eq([await top(), await t.shown('.parseh-typo'), await t.see(() => (document.activeElement.closest('[data-pg-group]') || {dataset: {}}).dataset.pgGroup)], [true, false, 'text'], 'Aa opens the gear at Text');
  await t.press('#typo');
  t.eq(await t.count(PANEL), 0, 'and shuts it');
  await t.press('#typo');
  await t.see(() => { document.querySelector('.pg-panel .pg-body').scrollTop = 0; });
  await t.settle();
  await t.press('#typo');
  t.eq([await t.count(PANEL), await top()], [1, true], 'pressed while the gear shows something else, it goes to Text');
  await t.key('Escape');
  t.eq(await t.count(PANEL), 0, 'Esc shuts it');
});

page('the gear on a computer: colours, browser and mobile pages', at('fa'), async t => {
  const chosen = () => t.text(row('theme') + ' .pg-chip[aria-checked=true]'), paper = () => t.see(() => getComputedStyle(document.body).backgroundColor);
  await gear(t, 'colours');
  const light = await paper();
  await say(t, row('theme') + ' .pg-chip', 'Dark');
  const dark = await paper();
  t.eq([light === dark, await kept(t, 'parseh_theme')], [false, 'dark'], 'Dark: the page changes its colours');
  await t.see(() => Parseh.theme.set('sepia'));
  await t.settle();
  t.eq([await chosen(), [light, dark].includes(await paper())], ['Sepia', false], 'a theme set from the page shows in the open gear');
  await say(t, row('theme') + ' .pg-chip', 'Follow my device');
  t.eq([await paper(), await kept(t, 'parseh_theme')], [light, 'auto'], 'and "Follow my device" lets go of it');
  await t.see(() => { localStorage.setItem('parseh_theme', 'dark'); document.dispatchEvent(new CustomEvent('parseh:pref', {detail: {key: 'parseh_theme', value: 'dark'}})); });
  await t.settle();
  t.eq(await chosen(), 'Dark', 'a theme that came from the toolbox shows there too');
  await gear(t, 'interface');
  await say(t, row('mode') + ' button', 'Mobile');
  t.eq([await t.attr('html', 'data-mode'), await kept(t, 'parseh_mode')], ['mobile', 'mobile'], 'the pages for a phone can be asked for');
  await gear(t, 'interface');
  await say(t, row('mode') + ' button', 'Browser');
  t.eq(await t.attr('html', 'data-mode'), 'browser', 'and left again');
});

/* ---------------------------------------------------------------- a book with a recording */
page('the gear on a computer: listening', at('en'), async t => {
  await gear(t);
  t.eq([await groups(t), await rowsOf(t, 'listening')], [['levels', 'listening', 'looking', 'text', 'colours', 'interface'], ['speed', 'skip', 'cont', 'loop', 'gap', 'stopbnd', 'listen']], 'a book with a recording has Listening, with its rows');
  await pick(t, 'speed', '1.5×');
  t.eq(await t.see(() => [document.getElementById('audio').playbackRate, document.getElementById('speed').value, document.querySelector('header .nc-chip').textContent, localStorage.getItem('bk_rate')]), [1.5, '1.5', '1.5×', '1.5'], 'the speed: the sound, the header and what is kept');
  await t.see(() => ParsehNarr.setRate(1.25));
  await t.settle();
  t.eq(await t.see(s => document.querySelector(s).selectedOptions[0].textContent, row('speed') + ' select'), '1.25×', 'a speed set on the page shows in the open gear');
  await pick(t, 'skip', '5 s');
  t.eq([await t.see(() => ParsehNarr.secs()), await t.texts('header .nc-skip'), await kept(t, 'bk_skip')], [5, ['↺ 5', '5 ↻'], '5'], 'the skip: the header\'s two buttons say it');
  t.eq(await isOn(t, 'cont'), true, 'the recording goes on into the next line to begin with');
  await flip(t, 'cont');
  await shut(t);
  await t.reload();
  t.eq([await on(t, '#cont'), await t.see(() => cont)], [false, false], 'turned off, it is still off when the book is opened again');
  await gear(t);
  t.eq([await isOn(t, 'loop'), await rests(t, 'gap'), (await said(t, 'gap')).why], [false, true, 'Turn on “Repeat this line” first.'], 'the pause between repeats rests while nothing is repeated');
  await flip(t, 'loop');
  t.eq([await t.see(() => loop), await t.shown('#gapwrap'), await rests(t, 'gap')], [true, true, false], 'Repeat this line: the page repeats, and its pause can be chosen');
  await pick(t, 'gap', '2 s');
  t.eq(await t.see(() => [gap, document.getElementById('gap').value, localStorage.getItem('bk_gap')]), [2, '2', '2'], 'and is');
  await flip(t, 'loop');
  t.eq([await t.shown('#gapwrap'), await rests(t, 'gap')], [false, true], 'Repeat off: it rests again');
  await flip(t, 'stopbnd');
  t.eq([await t.see(() => stopBound), await kept(t, 'bk_stopbnd')], [true, '1'], 'Wait at each new chapter');
  const LINE = ['#listenfollow', '#listenscroll', '#seekwrap'];
  t.eq(await drawn(t, ...LINE), [false, false, false], 'what belongs to listening on its own is not on the page');
  await flip(t, 'listen');
  t.eq([await t.see(() => listening), await drawn(t, ...LINE), await t.text('#listenfollow'), await t.text('#listenscroll')], [true, [true, true, true], 'highlight', 'keep in view'], 'Listen on its own: a seek bar, "highlight" and "keep in view"');
  await shut(t);
  await t.press('#listenfollow');
  t.eq(await on(t, '#listenfollow'), true, 'which can be pressed');
  await flip(t, 'listen');
  t.eq(await drawn(t, ...LINE), [false, false, false], 'turned off, they go');
  t.eq(await t.see(s => { const r = document.querySelector(s); return [r.previousElementSibling.dataset.pgRow, r.querySelector('.pg-nametext').textContent]; }, row('hoverpause')), ['hover', 'Pause while a gloss is open'], 'the pause while a gloss is open stands under the cloud');
  await flip(t, 'hoverpause');
  t.eq([await on(t, '#hoverpause'), await kept(t, 'bk_hoverpause')], [true, '1'], 'and is kept on this device');
});

/* ---------------------------------------------------------------- the vowel marks */
for (const [code, marks] of [['lazy-fa', '[\u064B-\u0652]'], ['lazy-ar', '[\u064B-\u0652\u0670]']])
  page(`the vowel marks, ${code.slice(5)}`, at(code), async t => {
    const re = new RegExp(marks), all = new RegExp(marks, 'g');
    const look = () => t.see(() => { const x = s => [...document.querySelectorAll(s)].map(e => e.textContent).join('|'); return {p1: x('.p1 .w'), p2: x('.row .fa'), p3: x('.p3'),
      made: [...document.querySelectorAll('.p1 .w, .row .fa, .wd')].map(e => e.className + (e.dataset.w || '')).join('|'), to: document.querySelectorAll('section.chapter[data-part]').length}; });
    const was = await look();
    t.eq([re.test(was.p1), re.test(was.p2), re.test(was.p3), was.to], [true, true, false, 2], 'the book has them on its first two levels, and two chapters still to come');
    await gear(t);
    t.eq([await isOn(t, 'marks'), /“Plain” is the same text without the hover/.test((await said(t, 'marks')).help)], [true, true], 'shown to begin with; the row says which level has none');
    await flip(t, 'marks');
    const off = await look();
    t.eq([off.p1, off.p2], [was.p1.replace(all, ''), was.p2.replace(all, '')], 'off: the two levels are the same text without them');
    t.eq([off.p3, off.made], [was.p3, was.made], 'and no word has moved');
    await shut(t);
    const first = was.p1.split('|')[1];
    await t.see(() => { window.__said = []; Parseh.copy = x => { __said.push(x); return true; }; document.getElementById('hovermode').click(); });
    await t.over('.p1 .w[data-c="1"]');
    t.eq([await t.shown('#cloud'), await t.see(() => document.querySelector('#cloud .en').textContent === document.querySelector('.row[data-c="1"] .gl .en').textContent)], [true, true], 'the cloud opens on a bare chunk with its gloss');
    await t.press('#cloud .mkcopy', {scroll: false});
    await t.page.mouse.move(2, 2);
    await t.see(() => document.getElementById('hovermode').click());
    await t.settle();
    await t.page.keyboard.down('Shift');
    await t.press('.p1 .w[data-c="1"]');
    await t.page.keyboard.up('Shift');
    t.eq(await t.see(() => __said), [first, first], 'the cloud\'s copy and a shift-click copy the chunk as the book writes it');
    await t.see(m => [...document.querySelectorAll('.p1 .wd')].find(e => new RegExp(m).test(Parseh.baseText(e))).setAttribute('data-marked', ''), marks);
    await t.page.keyboard.down('Alt');
    await t.press('[data-marked]');
    await t.page.keyboard.up('Alt');
    t.eq([await t.shown('#anki'), re.test(await t.see(() => document.getElementById('afa').value)), re.test(await t.see(() => document.getElementById('actx').value))], [true, true, true], 'and so does a card, its word and its sentence');
    await t.press('#acancel');
    await t.see(async () => { for (const s of document.querySelectorAll('section.chapter[data-part]')) await needChapters(+s.dataset.ch); });
    await t.settle();
    const later = await look();
    t.eq([later.to, re.test(later.p1), re.test(later.p2), later.p3.length > was.p3.length], [0, false, false, true], 'a chapter that comes later comes bare');
    await t.reload();
    t.eq([re.test((await look()).p1), await kept(t, 'bk_marks')], [false, '0'], 'the book opened again is still bare');
    await gear(t);
    t.eq(await isOn(t, 'marks'), false, 'and the gear says so');
    await flip(t, 'marks');
    const back = await look();
    t.eq([back.p1.split('|').slice(0, was.p1.split('|').length).join('|'), back.p2.startsWith(was.p2)], [was.p1, true], 'on again: every word as the book has it');
  });

/* ---------------------------------------------------------------- on a phone's browser */
const FIRST = ['hub', 'shelf', 'toc', 'typo', 'gear', 'px-ask'];
const line = t => t.see(() => [...document.querySelectorAll('header a[href], header button, header select, header input, header label[for]')].filter(e => e.getClientRects().length)
  .map(e => [e.id || (e.hasAttribute('data-parseh-gear') ? 'gear' : e.classList.contains('home') ? (e.classList.contains('glyph') ? 'hub' : 'shelf') : e.className), Math.round(e.getBoundingClientRect().top), e.getBoundingClientRect().left]).sort((a, b) => a[1] - b[1] || a[2] - b[2]));
const goBack = async t => { await t.see(() => history.back()); await t.settle(); };

page('the gear on a phone: the sheet and its index', at('en', {form: 'mobile'}), async t => {
  const l = await line(t);
  t.eq([l.map(x => x[0]).filter(x => x !== 'rgn'), new Set(l.map(x => x[1])).size], [FIRST, 1], 'the header is one line: the hub, the shelf, the contents, Aa, the gear, the ?');
  await gear(t);
  const b = await t.box(PANEL);
  t.ok(b.h / b.H > 0.45 && b.h / b.H < 0.65 && Math.round(b.bottom) === b.H, 'the gear is a sheet over the lower half of the screen', b);
  t.eq(await stage(t), 'index', 'it opens on the index of its themes');
  const idx = await t.see(() => { const b = document.querySelector('.pg-panel .pg-body').getBoundingClientRect(); return [...document.querySelectorAll('.pg-panel .pg-irow')].filter(r => r.getClientRects().length).map(r => { const q = r.getBoundingClientRect();
    return {id: r.dataset.pgIndex, name: r.querySelector('.pg-iname').textContent, sum: r.querySelector('.pg-isum').textContent, tall: q.height, inside: q.top >= b.top - 0.5 && q.bottom <= b.bottom + 0.5}; }); });
  t.eq(idx.map(r => [r.id, r.name]), [['levels', 'Levels & reading'], ['listening', 'Listening'], ['looking', 'Looking a word up'], ['text', 'Text'], ['zoom', 'Zoom'], ['colours', 'Colours'], ['interface', 'On this device']], 'the themes');
  t.all(idx, r => r.tall >= 48 && r.inside, 'each a finger high, all in sight with no scrolling');
  t.eq(idx.map(r => r.sum), ['Sentence, Chunks', '1×, skip 10 s · keeps going', 'get one →', `English text ${await t.see(() => Parseh.typo.last.get().fa)} px`, '100 %', 'Follow my device', 'not kept here · Mobile pages'], 'each says what it is set to');
  await gear(t, 'levels');
  t.eq(await t.see(() => [...document.querySelectorAll('.pg-panel [data-pg-group]')].filter(g => g.getClientRects().length && getComputedStyle(g).visibility !== 'hidden').map(g => g.dataset.pgGroup)), ['levels'], 'a theme pressed is on the sheet alone');
  for (const g of ['levels', 'listening', 'looking', 'text', 'colours', 'interface']) {
    await gear(t, g);
    t.eq(await t.see(g => [...document.querySelectorAll(`.pg-panel [data-pg-group=${g}] :is(button, select, a, .pg-lvcheck), .pg-panel .pg-back, .pg-panel .pg-x`)].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return [e.className, Math.round(r.width), Math.round(r.height)]; }).filter(([, w, h]) => w < 44 || h < 44), g), [], `${g}: every control is a finger's size`);
  }
  await flip(t, 'cont');
  t.eq([await t.see(() => cont), await kept(t, 'bk_cont')], [false, '0'], 'a switch pressed does what it says');
  t.eq(await t.count('.pg-panel .kp-btn'), 0, 'while another theme is up, "Keep on this device" is not in the sheet');
  await gear(t, 'interface');
  t.eq([await t.shown(row('keep')), await t.text(row('keep') + ' .kp-keep')], [true, 'Keep on this phone'], 'it is under "On this device"');
  await t.press('.pg-panel .pg-back');
  t.eq([await stage(t), await t.count('.pg-panel .kp-btn'), await t.count('header .kp-btn') > 0], ['index', 0, true], '‹ goes back to the index, and the page has its buttons back');
  await t.press('.pg-panel .pg-x');
  t.eq([await t.count(PANEL), await t.shown('.kp-btn'), await t.shown('.m-rskip')], [0, false, false], '✕ shuts it; what the gear holds is not on the page as well');
});

page('the gear on a phone: what shuts it', at('en', {form: 'mobile'}), async t => {
  const here = await t.see(() => location.pathname);
  await gear(t);
  await t.key('Escape');
  t.eq(await t.count(PANEL), 0, 'Esc');
  await gear(t);
  await goBack(t);
  t.eq([await t.count(PANEL), await t.see(() => location.pathname)], [0, here], 'the back gesture, and the book stays');
  await gear(t, 'text');
  await goBack(t);
  t.eq([await t.count(PANEL), await stage(t)], [1, 'index'], 'from a theme it goes back to the index first');
  await goBack(t);
  t.eq([await t.count(PANEL), await t.see(() => location.pathname)], [0, here], 'then it shuts');
  await gear(t, 'looking');
  await t.key('Escape');
  t.eq(await t.count(PANEL), 0, 'Esc from a theme shuts the whole sheet');
  await t.press('#typo');
  t.eq([await stage(t), await t.text('.pg-panel .pg-title'), await t.shown('.parseh-typo')], ['text', 'Text', false], 'Aa opens it at Text');
  await t.press('#typo');
  t.eq(await t.count(PANEL), 0, 'and shuts it');
  await gear(t);
  await t.press('#typo');
  t.eq([await t.count(PANEL), await stage(t)], [1, 'text'], 'pressed over the index, Aa goes to Text');
  await t.see(() => { const b = document.createElement('div'); b.className = 'pf-bar'; b.textContent = 'a question'; document.body.appendChild(b); });
  t.eq(await t.shown('.pf-bar'), false, 'a question of the page waits while the sheet is up');
  await shut(t);
  t.eq(await t.shown('.pf-bar'), true, 'and is asked after it');
});

page('the gear on a phone: listening on its own', at('en', {form: 'mobile'}), async t => {
  const LINE = ['#listenfollow', '#listenscroll', '#seekwrap', '#pos'];
  t.eq(await drawn(t, ...LINE), [false, false, false, false], 'nothing of it on the page to begin with');
  await flip(t, 'listen');
  await shut(t);
  t.eq(await drawn(t, ...LINE), [true, true, true, true], 'on: the highlight, keeping it in view, the seek bar and where the recording is');
  t.ok(await t.sideways() <= 0, 'and the page is no wider for it', await t.sideways());
});

for (const code of ['fa', 'ja', 'zh'])
  page(`the gear on a phone: its index, ${code}`, at(code, {form: 'mobile'}), async t => {
    await gear(t);
    const names = passes(code).filter(p => NUM[p.key]).map(p => p.name);
    const r = await t.see(() => { const row = document.querySelector('.pg-panel .pg-irow[data-pg-index=levels]'), s = row.querySelector('.pg-isum'), q = row.getBoundingClientRect(), b = document.querySelector('.pg-panel .pg-body').getBoundingClientRect();
      return {bdi: [...s.querySelectorAll('bdi')].map(b => b.textContent), dir: getComputedStyle(s).direction, high: s.getBoundingClientRect().height, line: parseFloat(getComputedStyle(s).fontSize) * 2, inside: q.right <= innerWidth + 0.5, aria: row.getAttribute('aria-label'),
              seen: [...document.querySelectorAll('.pg-panel .pg-irow')].filter(x => x.getClientRects().length).map(x => { const q = x.getBoundingClientRect(); return q.height >= 48 && q.top >= b.top - 0.5 && q.bottom <= b.bottom + 0.5; })}; });
    t.eq([r.bdi, r.dir], [names, 'ltr'], 'the levels\' names in their order, the sheet left to right');
    t.ok(r.high < r.line && r.inside, 'on one line, inside the sheet', r);
    t.all(r.seen, x => x, 'every row a finger high and in sight');
    t.ok(r.aria.startsWith('Levels & reading, ' + names[0]), 'a screen reader hears the theme and what it is set to', r.aria);
  });

/* ---------------------------------------------------------------- what follows the person */
page('what was set on another device', at('en, set up elsewhere'), async t => {
  t.eq(await t.see(() => [document.getElementById('audio').playbackRate, ParsehNarr.secs(), gap, stopBound, cont, document.documentElement.getAttribute('data-theme'), document.querySelector('[data-toggle=no1]').textContent]),
       [1.5, 15, 2, true, false, 'sepia', 'Plainer'], 'the speed, the skip, the pause, waiting at a chapter, going on, the theme and a level\'s name are here');
  await gear(t);
  t.eq([await isOn(t, 'cont'), await isOn(t, 'stopbnd'), await t.see(s => document.querySelector(s).selectedOptions[0].textContent, row('skip') + ' select'), await t.see(s => document.querySelector(s).value, lv('vocal', '.pg-lvname'))], [false, true, '15 s', 'Plainer'], 'and in the gear');
  await t.later('renamed again on the other device');
  await t.reload();
  t.eq(await face(t, 'vocal'), 'Again', 'renamed there since, it is renamed here');
  await t.see(() => { localStorage.setItem('bk_lvl:en:vocal', 'Live'); document.dispatchEvent(new CustomEvent('parseh:pref', {detail: {key: 'bk_lvl:en:vocal', value: 'Live'}})); });
  await t.settle();
  t.eq(await face(t, 'vocal'), 'Live', 'a name that comes while the book is open is worn at once');
});
page('what is set here goes to the toolbox, and what is the device\'s does not', at('en'), async t => {
  await gear(t);
  await pick(t, 'speed', '1.5×');
  await flip(t, 'cont');
  await t.press(lv('chunks', '.pg-lvcheck'));
  await flip(t, 'hoverpause');
  await reach(t, 'flow');
  await say(t, row('flow') + ' .pg-chip', 'Side by side');
  await gear(t, 'text');
  await t.fill(`${row('typo-fa')} input[type=range]`, '26');
  await t.move(3000);
  const s = (await t.get('/__prefs')).settings;
  t.eq([s.bk_rate.v, s.bk_cont.v], ['1.5', '0'], 'the speed and going on are kept for the person');
  t.eq(Object.keys(s).filter(k => /bk_no2|bk_hoverpause|bk_typo|bk_flow|bk_marks/.test(k)), [], 'the level put away, the pause, the layout and the text\'s size are not');
  await t.reload();
  t.eq([await t.shown('.pass.p2'), await on(t, '#hoverpause'), await t.see(() => parseFloat(getComputedStyle(document.querySelector('.p1 .w')).fontSize)), await t.see(() => document.getElementById('audio').playbackRate)], [false, true, 26, 1.5], 'and all of it is here when the book is opened again');
});

/* ---------------------------------------------------------------- a reader built before the gear was */
page('an old reader: the Persian book', at('old-fa'), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('.pgrp [data-toggle^=no]:not([data-toggle=nogloss])')].map(b => [b.textContent, b.title])), passes('fa').map(p => [p.name, p.title]), 'its levels, numbers when it was built, have their names');
  t.eq(await t.text('.pgrpc'), 'levels', 'and are called levels');
  await gear(t);
  t.eq(await groups(t), ['levels', 'looking', 'text', 'colours', 'interface'], 'it has the gear');
  await named(t, lv('bare', '.pg-lvname'), 'Bare');
  t.eq([await face(t, 'bare'), await t.attr('#hovermode', 'title')], ['Bare', 'the text alone (the levels With vowels and Bare), the glosses in a hover cloud over it (H)'], 'a level can be renamed');
  const M = /[\u064B-\u0652]/, look = () => t.see(() => [[...document.querySelectorAll('.p1 .w')].map(e => e.textContent).join(''), textOf(document.querySelector('.p1 .w'))]);
  const was = await look();
  await flip(t, 'marks');
  const now = await look();
  t.eq([M.test(was[0]), M.test(now[0]), now[1]], [true, false, was[1]], 'its vowel marks can be put away, and what is copied has them');
});
page('an old reader: the English book', at('old-en'), async t => {
  t.eq(await t.see(() => [...['cont', 'listenfollow', 'listenscroll', 'bars', 'barsback'].map(id => document.getElementById(id).textContent), document.getElementById('gapwrap').firstChild.nodeValue.trim()]),
       ['keep going', 'highlight', 'keep in view', '⌃ hide bars', '⌄ show bars', 'between repeats'], 'its controls say what a new reader\'s say');
  await flip(t, 'cont');
  await t.reload();
  t.eq([await t.see(() => cont), await on(t, '#cont')], [false, false], 'and going on is remembered');
});
page('an old reader on a phone', at('old-en', {form: 'mobile'}), async t => {
  const l = await line(t);
  t.eq([l.map(x => x[0]).filter(x => x !== 'rgn'), new Set(l.map(x => x[1])).size], [FIRST, 1], 'its header is the one line of a new reader\'s');
});
page('the names of the levels of a language somebody added', at('levels'), async t => {
  const said = await t.see(ls => ls.map(l => l.lang.passes.map(p => [ParsehGearReader.defaultName(l.lang, p), ParsehGearReader.levelDefault(l.lang, p).name])), t.notes.levels);
  t.notes.levels.forEach((l, i) => t.eq(said[i], l.written.map(n => [n, n]), `${l.code}: a reader that carries no names gives the registry's`));
  t.eq(t.notes.levels.map(l => l.rule), t.notes.levels.map(l => l.written), 'which are Python\'s own rule');
});

/* ---------------------------------------------------------------- nothing scrolls sideways */
for (const [code, mobile] of [['fa', false], ['en', true]])
  page(`the gear at every width, ${mobile ? 'mobile' : 'browser'} pages`, at(code, {mobile}), async t => {
    for (const w of [320, 360, 390, 430, 600, 768, 1024, 1280]) {
      await t.resize(w, 800);
      const shutWide = await t.sideways();
      await gear(t);
      const b = await t.box(PANEL), own = await t.see(() => { const p = document.querySelector('.pg-panel'); return p.scrollWidth - p.clientWidth; });
      t.ok(shutWide <= 0 && await t.sideways() <= 0 && own <= 0 && b.left >= -0.5 && b.right <= b.W + 0.5, `${w}: nothing goes past the window, the gear shut or open`, [shutWide, own, b]);
      await shut(t);
    }
  });
