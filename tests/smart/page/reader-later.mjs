// SPDX-License-Identifier: GPL-3.0-or-later
/* REVIEW LATER IN A BOOK AND IN A VIDEO: the four ways to flag a chunk (the cloud's button, L, the ⚑ beside the pencil, a held finger), its dotted line, the
   list beside the page, going to a flag, and making cards of the flags one after another (lib/later-reader.js, lib/later-cards.js, the player's own section). */
import { page } from '../stage.mjs';
import { hover, NO_WAVE } from '../scenes/books-hands.mjs';
import { flip, gear, NO_SOUND } from '../scenes/reader-hands.mjs';
import { faint } from '../scenes/speech-hands.mjs';

const REF = {refusals: [...NO_SOUND, NO_WAVE, /\/mt\/.*meta\.json$/, /anki\/cards$/], expect: [/Blocked script execution in 'about:srcdoc'/], allow: ['clipboard-read', 'clipboard-write']};
const later = (name, scene, o, fn) => page('review later: ' + name, {scene: 'flags/' + scene, open: true, ...REF, ...o}, fn);
const flags = t => t.see(() => ParsehLater.list()), texts = async t => (await flags(t)).map(r => r.text), marks = t => t.count('.later-mark');
const w = n => `main .p1 .w[data-c="${n}"]`, seg = (i, j = 0) => `#segs .seg[data-i="${i}"] .w[data-j="${j}"]`;
const door = async t => ((await t.see(() => document.querySelector('.later-btn').innerText)) || '').replace(/\s+/g, ' ').trim();
const toast = t => t.see(() => { const e = document.getElementById('parseh-toast'); return e && e.classList.contains('show') ? e.textContent : ''; });
const lay = async (t, ...sels) => { for (const s of sels) await t.see(s => { const n = document.querySelector(s), p = window.ParsehLaterReader ? ParsehLaterReader.record(n) : ParsehPlayer.later.record(n); return ParsehLater.add(ParsehLater.record(p)).then(r => r.id); }, s); await t.settle(); };
const list = async t => { if (!await t.shown('.lp-wrap')) await t.press('.later-btn'); };
const rows = t => t.see(() => [...document.querySelectorAll('.lp-body li.lr')].map(li => { const q = s => li.querySelector(s); return {id: li.dataset.id, state: li.dataset.state, text: q('.lr-text').textContent, dir: q('.lr-text').getAttribute('dir'), place: q('.lr-place')?.textContent || '',
  go: !!q('.lr-go') && !q('.lr-go').disabled, card: !!q('.lr-card') && !q('.lr-card').disabled, why: [q('.lr-go')?.title || '', q('.lr-card')?.title || '', !!q('.lr-why')]}; }));
const li = (n, what) => `.lp-body li.lr:nth-child(${n}) ${what}`;
const hovering = async (t, sel) => { if (!await t.see(() => document.body.classList.contains('hovermode'))) await t.press('#hovermode'); await t.over(sel); };
const VOWELS = /[\u064b-\u0652]/;

/* ---- flagging, with a mouse */
later('the cloud\'s button in a book', 'book', {}, async t => {
  t.eq([await t.see(() => document.getElementById('toc').nextElementSibling === document.querySelector('header .later-btn')), await door(t)], [true, '⚑ later'], 'the door stands after «contents», with no count');
  await hovering(t, w(0));
  t.eq(await t.texts('#cloud .mkrow button'), ['+ card', '⨉ copy', '✎ edit', 'review later'], 'the cloud offers it beside the card, the copy and the edit');
  await t.press('#cloud .mklater', {scroll: false});
  t.eq([await t.text('#cloud .mklater'), await door(t)], ['✓ marked', '⚑ later 1'], 'pressed: it says so, and the door counts it');
  const [r] = await flags(t);
  t.eq([r.kind, r.ref, r.text, r.lang, r.glossLang, r.where.k, r.where.label, r.where.chapter, r.where.para, !!r.where.sub, r.en, r.tr], ['book', t.notes.url, 'The old man', 'en', 'en', 0, '1.1', 'chapter 1', '1:1', true, 'the old man', 'ðə oʊld mæn'], 'the flag is the chunk: its words, its place, its meaning and its reading');
  t.eq([/old/.test(r.voc), /put it down/.test(r.sentence)], [true, true], 'its vocabulary and its sentence too');
  t.eq((await t.get('/__later?all=1')).items.map(x => x.text), ['The old man'], 'and the computer has it');
  t.eq(await t.see(s => { const e = document.querySelector(s), c = getComputedStyle(e), p = document.createElement('i'); p.style.color = 'var(--accent)'; document.body.append(p); const a = getComputedStyle(p).color; p.remove();
    return [c.textDecorationLine, c.textDecorationStyle, c.textDecorationThickness, c.textDecorationColor === a, new Set([...document.querySelectorAll('.later-mark')].map(x => x.closest('.pass')?.className)).size >= 2]; }, w(0)),
    ['underline', 'dotted', '2px', true, true], 'the chunk has a dotted line in the accent, on every level that has it');
  await t.press('#cloud .mklater', {scroll: false});
  t.eq([await texts(t), await t.text('#cloud .mklater'), await marks(t), /removed/.test(await t.text('#later-snack.ls-show'))], [[], 'review later', 0, true], 'pressed again, the flag and its line go, and a line says so');
  await t.press('#later-snack .ls-undo');
  t.eq([await texts(t), await marks(t) >= 2], [['The old man'], true], 'Undo puts both back');
  await t.reload();
  t.eq([await door(t), await marks(t) >= 2], ['⚑ later 1', true], 'and the page opened again has them');
});
later('L in a book', 'book', {}, async t => {
  await hovering(t, w(1));
  await t.key('l');
  t.eq([await texts(t), await t.text('#cloud .mklater')], [['wound the clock'], '✓ marked'], 'on the chunk the open cloud is for');
  await t.key('L');
  t.eq(await texts(t), [], 'a capital takes it off');
  await t.press('#hovermode');
  for (const [sel, text, what] of [[w(2), 'and put it down.', 'the chunk under the pointer'], ['main .row[data-c="1"] .fa', 'wound the clock', 'a row of the chunks level']]) {
    await t.over(sel); await t.key('l');
    t.eq([await texts(t), /marked to review later/.test(await toast(t))], [[text], true], what + ', and a line says so');
    await t.key('l');
    t.eq(await texts(t), [], 'and off again');
  }
  await t.page.mouse.move(8, 500); await t.move(700); await t.key('l');
  t.eq([await texts(t), await toast(t)], [[], 'point at a chunk first, then press L'], 'on nothing it says what to do');
  await t.over(w(2)); await t.key('Control+l'); await t.key('Alt+l');
  t.eq(await texts(t), [], 'with a modifier it is not this key');
  await t.key('c'); await t.type('#tocq', 'l');
  t.eq([await texts(t), await t.see(() => tocq.value)], [[], 'l'], 'in a field it is a letter');
  await t.key('Escape');
  await hovering(t, w(2)); await t.press('#cloud .mkcard', {scroll: false}); await t.blur();
  t.eq(await t.shown('#anki'), true, 'a card\'s sheet is open');
  await t.key('l');
  t.eq(await texts(t), [], 'and it does nothing there');
});
later('the ⚑ beside the pencil', 'book', {}, async t => {
  await t.over('main .row[data-c="3"] .fa');
  const p = await t.box('#chpen'), f = await t.box('.later-flag');
  t.eq([f.right <= p.left + 1, Math.abs(f.top - p.top) < 3, await t.text('.later-flag')], [true, true, '⚑'], 'it stands at the pencil\'s left, on its line');
  await t.page.mouse.move(f.left + f.w / 2, f.top + 5); await t.move(600);
  t.eq([await t.shown('.later-flag'), await t.shown('#chpen')], [true, true], 'and stays with the pointer on it');
  await t.press('.later-flag', {scroll: false});
  t.eq([await texts(t), await t.text('.later-flag')], [["He hadn't slept,"], '✓⚑'], 'pressed, it flags the pencil\'s chunk');
  await t.press('.later-flag', {scroll: false});
  t.eq(await texts(t), [], 'and pressed again takes it off');
  await t.over('main .row[data-c="3"] .fa'); await t.press('#chpen', {scroll: false});
  t.eq(await t.shown('#chbox'), true, 'the pencil still opens the chunk\'s sheet');
});
later('the cloud\'s button and L in a video', 'video', {}, async t => {
  t.eq([await t.see(() => document.querySelector('header .ttl').nextElementSibling === document.querySelector('.later-btn')), await door(t)], [true, '⚑'], 'the door stands after the title, without its word at 1280');
  await hover(t, seg(1));
  t.eq((await t.texts('#cloud .mkrow button')).slice(-1), ['review later'], 'the cloud\'s row ends with it');
  await t.press('#cloud .mklater', {scroll: false});
  const [r] = await flags(t);
  t.eq([r.kind, r.ref, r.text, r.where.start, r.where.j, r.where.text, r.lang, r.glossLang, r.title, r.en, /market/.test(r.voc)], ['video', t.notes.made.en_video, 'The market', 2, 0, 'The market opens early.', 'en', 'en', 'Four lines', 'the place of the stalls', true], 'the flag is the phrase, its caption and its time');
  t.eq([await t.text('#cloud .mklater'), await t.see(s => { const c = getComputedStyle(document.querySelector(s)); return [c.textDecorationLine, c.textDecorationStyle, c.textDecorationThickness]; }, seg(1))], ['✓ marked', ['underline', 'dotted', '2px']], 'it says so, and the phrase has its line');
  await t.press('#cloud .mklater', {scroll: false});
  t.eq([await texts(t), await marks(t)], [[], 0], 'pressed again, both go');
  await hover(t, seg(2, 1)); await t.key('l');
  t.eq(await texts(t), ['today.'], 'L on the phrase the cloud is for');
  await t.see(() => document.body.click()); await t.settle();
  t.eq(await t.shown('#cloud'), false, 'the cloud shut');
  await t.key('l');
  t.eq(await texts(t), [], 'it is on the phrase under the pointer');
  await t.page.mouse.move(40, 300); await t.move(700); await t.key('l');
  t.eq([await texts(t), await toast(t)], [[], 'point at a phrase first, then press L'], 'on nothing it says what to do');
  await hover(t, seg(1, 1)); await t.key('Control+l');
  t.eq(await texts(t), [], 'with a modifier it is not this key');
  await t.press('#cloud .mkcard', {scroll: false}); await t.type('#afa', 'l');
  t.eq([await texts(t), /l$/.test(await t.see(() => afa.value))], [[], true], 'in a card\'s sheet it is a letter');
});

/* ---- a held finger, on a phone */
for (const [at, first, second, says] of [['book', w(0), w(1), ['Copy “The old man”', 'Copy the sentence', 'Review later: “The old man”']], ['video', seg(2), seg(1), ['Copy “Bring a bag”', 'Copy the caption', 'Review later: “Bring a bag”']]]) later('a finger, in a ' + at, at, {form: 'mobile'}, async t => {
  t.eq(await t.shown('.later-btn'), false, 'nothing flagged: no door on the first line');
  await t.hold(first);
  t.eq(await t.texts('.wt-menu button'), says, 'held, the phrase offers it beside the copies');
  await t.press('.wt-menu button:last-child');
  const b = await t.box('.later-btn');
  t.eq([(await texts(t)).length, await marks(t) >= 1, b.w >= 48 && b.h >= 48, await door(t), /marked to review later/.test(await toast(t))], [1, true, true, '⚑ 1', true], 'flagged, with its line; the door is there, a finger high, and a line says so');
  await t.hold(first);
  t.has(await t.text('.wt-menu button:last-child'), /^Take “.*” off review later$/, 'held again, it offers to take it off');
  await t.press('.wt-menu button:last-child');
  t.eq([await texts(t), await t.shown('.later-btn')], [[], false], 'and the flag and the door go');
  if (at === 'book' && !await t.see(() => document.body.classList.contains('hovermode'))) { await flip(t, 'hover'); await t.press('.pg-panel .pg-x'); }
  await t.press(second);
  t.eq([await t.text('#cloud .mklater'), (await t.box('#cloud .mklater')).h >= 48], ['review later', true], 'the cloud has it too, a finger high');
  await t.press('#cloud .mklater', {scroll: false});
  t.eq((await texts(t)).length, 1, 'and it flags');
  await t.see(() => document.body.click()); await lay(t, first);
  await list(t);
  t.eq([await t.shown('.lp-wrap.lp-sheet'), await t.count('.lr-card'), await t.shown('.lp-cards'), await t.count('.lr-go'), (await t.small('.lp-panel')).filter(x => !/^lr-gl /.test(x))], [true, 0, false, 2, []], 'the list is a sheet: going there and removing, no cards, every button a finger high (a gloss, which a tap opens, is a line of text)');
  await t.press(li(2, '.lr-go'));
  t.eq(await t.shown('.lp-wrap'), false, 'going there puts it away');
  if (at === 'book') t.eq(await t.count('.later-flash') > 0, true, 'and lights the chunk');
});
later('a held finger on the whole screen\'s subtitles', 'video', {form: 'phone-sideways', mobile: true}, async t => {
  await t.press('.m-vfull');
  await t.see(() => { ParsehPlayer.pause(); ParsehPlayer.seek(4.5); }); await t.move(1500);
  t.eq([await t.see(() => document.documentElement.classList.contains('m-vfullon')), /Bring a bag/.test(await t.text('.m-subs')), await t.shown('.later-btn')], [true, true, false], 'the whole screen: a caption, and no door on it');
  await t.hold('.m-subs .w');
  t.has((await t.texts('.wt-menu button')).at(-1), /^Review later: “/, 'the phrase offers it');
  await t.press('.wt-menu button:last-child');
  const [r] = await flags(t);
  t.eq([r.where.start, r.where.text, await t.count('.m-subs .w.later-mark') > 0, await t.count('#segs .w.later-mark') > 0], [4, 'Bring a bag today.', true, true], 'the flag is the caption\'s own phrase, and its line is under it in both places');
});
const head = t => t.see(() => [...document.querySelectorAll('header a[href], header button')].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return [e.classList.contains('later-btn') ? 'later' : e.id, Math.round(r.top), r.width >= 47.5 && r.height >= 47.5 && r.right <= innerWidth]; }));
for (const [at, sel] of [['book', w(0)], ['video', seg(1)]]) for (const width of [320, 360, 390]) later(`the first line of a phone, ${at}, ${width}`, at, {form: 'mobile'}, async t => {
  await lay(t, sel); await t.resize(width, 800); await t.reload();
  const b = await head(t);
  t.eq([b.some(x => x[0] === 'later'), new Set(b.map(x => x[1])).size, b.every(x => x[2]), await t.sideways() <= 0], [true, 1, true, true], 'the door and the rest on one line, each a finger high, nothing past the side');
  if (at !== 'book') return;
  t.eq(b.some(x => x[0] === 'typo'), width >= 360, 'Aa gives its place up under 360 px');
  if (width < 360) { await gear(t, 'text'); t.eq(await t.shown('.pg-panel [data-pg-group=text] input[type=range]'), true, 'its sliders are in the gear'); }
});
for (const [at, sel] of [['book', w(0)], ['video', seg(1)]]) later(`nothing sideways on a computer, ${at}`, at, {}, async t => {
  await lay(t, sel);
  for (const width of [768, 1024, 1280, 1600]) {
    await t.resize(width, 800);
    t.ok(await t.sideways() <= 0, `${width} px`);
    if (at === 'video' && width >= 1280) t.eq([await door(t), await t.see(() => { const h = document.querySelector('header'), m = [...h.children].filter(e => e.getClientRects().length && !e.matches('.ttl, .kp-off, .kp-again, .kp-wait') && !(innerWidth < 1760 && e.matches('.vocab-btn, #reflow'))).map(e => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; }); return Math.max(...m) - Math.min(...m) < 12 && h.offsetHeight < 100; })],
      [width >= 1480 ? '⚑ later 1' : '⚑ 1', true], `${width} px: the door as wide as there is room for, the bar's buttons in one row`);
  }
});

/* ---- the list, and going there */
later('the list and the contents', 'book', {}, async t => {
  await lay(t, w(0)); await list(t);
  t.eq((await rows(t)).map(r => [r.text, r.state]), [['The old man', 'found']], 'the list opens');
  await t.press('#toc');
  t.eq([await t.shown('.lp-wrap'), await t.shown('#tocwrap')], [false, true], 'the contents shut it');
  await t.press('.later-btn');
  t.eq([await t.shown('.lp-wrap'), await t.shown('#tocwrap')], [true, false], 'and it shuts the contents');
  await t.key('Escape');
  t.eq(await t.shown('.lp-wrap'), false, 'Esc shuts it');
});
const PART3 = 'section.chapter[data-ch="2"] .p1 .w[data-c="85"]';
later('a chapter that has not come', 'three chapters', {}, async t => {
  const files = () => t.count('section.chapter[data-part]');
  t.eq(await files(), 2, 'the book comes with its first chapter; two are files');
  await t.see(() => { needChapters(2); }); await t.settle(); await t.over(PART3); await t.key('l');
  const [r] = await flags(t);
  t.eq([r.where.para, r.where.k, !!r.where.label, r.lang, r.glossLang, VOWELS.test(r.text)], [await t.see(s => document.querySelector(s).closest('.para').dataset.p, PART3), 1, true, 'fa', 'en', true], 'a chunk of the third, by its paragraph and its place, with its vowels');
  await lay(t, w(0)); await t.over(w(0)); await t.reload();
  t.eq([await files(), await marks(t) >= 2, await t.count('section.chapter[data-ch="2"] .later-mark')], [2, true, 0], 'opened again: the first chapter\'s flag has its line, the third is a file');
  await list(t);
  const b = await rows(t);
  t.eq([b.map(x => [x.state, x.dir, /[\d۰-۹]/.test(x.place)]), await t.see(() => getComputedStyle(document.querySelector('.lp-body .lr-text')).direction), await files()], [[['found', 'rtl', true], ['found', 'rtl', true]], 'rtl', 2], 'both are found, right to left, with their places, and no chapter was fetched for it');
  await t.press(li(2, '.lr-go')); await t.move(600);
  const at = await t.see(() => { const e = document.querySelector('.later-flash'), r = e.getBoundingClientRect(), sub = +e.closest('.sub').dataset.s; return [Math.abs(r.top + r.height / 2 - innerHeight / 2) < 140, cur === sub, !!document.querySelector('.on-air'), document.getElementById('audio').paused,
    JSON.parse(localStorage.getItem(Object.keys(localStorage).find(k => /^bk_pos/.test(k)))).i === sub]; });
  t.eq([at, await t.shown('.lp-wrap'), await t.count('section.chapter[data-ch="2"] .later-mark') > 0], [[true, true, true, true, true], false, true], 'going there brings the chapter: the chunk lit in the middle, the reading place on it and kept, nothing playing, the list aside, its line drawn');
});
for (const at of ['three chapters', 'video']) later('a flag whose place changed, or is gone, ' + at, at, {}, async t => {
  const book = at !== 'video', sel = book ? w(2) : seg(2, 1);
  const [moved, gone] = await t.see(async ([sel, book]) => { const p = (book ? ParsehLaterReader : ParsehPlayer.later).record(document.querySelector(sel)), add = more => ParsehLater.add(ParsehLater.record({...p, ...more})).then(r => r.id);
    return book ? [await add({sub: '9.9-deadbeefdead'}), await add({sub: '9.9-deadbeefdead', para: '9:9', text: 'یک چیزِ دیگر'})] : [await add({start: 4.5}), await add({start: 99, cap: 'a caption that is not there', text: 'not a phrase of this video'})]; }, [sel, book]);
  await t.settle(); await list(t);
  const b = Object.fromEntries((await rows(t)).map(r => [r.id, r]));
  t.eq([b[moved].state, b[moved].go], ['found', true], 'one whose place changed is found by its words');
  t.eq([b[gone].state, b[gone].go, b[gone].card, b[gone].why.map(x => x === true || /no longer where it was/.test(x))], ['adrift', false, false, [true, true, true]], 'one whose words are gone is listed, shut, and says why');
});
later('the vowels hidden', 'three chapters', {}, async t => {
  await flip(t, 'marks'); await t.press('.pg-panel .pg-x');
  t.eq(VOWELS.test(await t.text(w(1))), false, 'the page draws none');
  await t.over(w(1)); await t.key('l');
  const [text] = await texts(t);
  t.eq([VOWELS.test(text), await marks(t) > 0], [true, true], 'the flag has the book\'s own words, and the line is under the bare ones');
  await t.reload();
  t.eq(await t.count(w(1) + '.later-mark'), 1, 'found again when the page opens');
  await list(t);
  t.eq((await rows(t)).map(r => r.state), ['found'], 'and by the list');
  await t.press(li(1, '.lr-card'));
  t.eq(await t.see(() => afa.value), text, 'the card has the vowels');
});
later('going there while a recording plays', 'book', {}, async t => {
  await lay(t, w(0), w(3)); await list(t); await t.press(li(2, '.lr-go')); await t.move(1000);
  const at = () => t.see(() => [cur, document.getElementById('audio').paused]);
  t.eq(await at(), [1, true], 'stopped, it stays stopped, and the reading place is there');
  await t.press('#play');
  t.eq((await at())[1], false, 'it plays');
  await list(t); await t.press(li(1, '.lr-go'));
  t.eq([await at(), await t.see(() => { const s = document.getElementById('audio').currentTime; return s >= .7 && s < 3.9; })], [[0, false], true], 'and goes to the chunk\'s sentence and on from there');
  await t.press('#play');
});
later('the list of a video', 'video', {}, async t => {
  await lay(t, seg(1), seg(2), seg(3, 1)); await list(t);
  t.eq((await rows(t)).map(r => [r.text, r.place, r.state]), [['The market', '0:02', 'found'], ['Bring a bag', '0:04', 'found'], ['fresh bread.', '0:06', 'found']], 'the phrases in the order of the video, each with its time');
  await t.press(li(1, '.lr-x'));
  t.eq(await texts(t), ['Bring a bag', 'fresh bread.'], 'one removed');
  await t.press('#later-snack .ls-undo');
  t.eq((await texts(t)).length, 3, 'and put back');
  await t.press(li(3, '.lr-go')); await t.move(600);
  t.eq([await t.shown('.lp-wrap'), await t.see(() => [ParsehPlayer.paused(), ParsehPlayer.time() >= 6, document.querySelector('#segs .seg.on-air')?.dataset.i]), (await t.box(seg(3, 1))).top > 60], [false, [false, true, '3'], true], 'going there plays the video from the caption, on the screen, the list aside');
  await t.see(() => ParsehPlayer.pause());
});

/* ---- cards */
const sheet = t => t.see(() => [!anki.hidden, afa.value, aen.value, /^(The old man wound the clock|The market opens early\.)/.test(actx.value), /old|market/.test(anotes.value)]);
const strip = t => t.see(() => [document.querySelector('.lq-n')?.textContent || '', anki.hidden ? '' : afa.value]);
const SAVES = {anki: ['#atanki', 'Later::Cards'], 'an exercise deck': ['#atdeck', 'Later deck'], markdown: ['#atmd', '']};
for (const [at, sels, first] of [['book', [w(0), w(1), w(2)], ['The old man', 'the old man']], ['video', [seg(1), seg(1, 1), seg(2)], ['The market', 'the place of the stalls']]]) {
  for (const [name, [tab, deck]] of Object.entries(SAVES)) later(`a card of a flag, ${at}, ${name}`, at, {}, async t => {
    await lay(t, ...sels); await list(t); await t.press(li(1, '.lr-card'));
    t.eq([await sheet(t), await t.shown('.lp-wrap')], [[true, ...first, true, true], true], 'the card\'s sheet on that chunk, the list behind it');
    await t.press('#acancel');
    t.eq([(await texts(t)).length, (await rows(t))[0].card], [3, true], 'not saved, the flag stays');
    await t.press(li(1, '.lr-card')); await t.press(tab);
    if (deck) { await t.see(() => { const s = document.getElementById('adeck'); if ([...s.options].some(o => o.value === '')) { s.value = ''; s.dispatchEvent(new Event('change', {bubbles: true})); } }); await t.type('#adecknew', deck); }
    await t.press('#asave');
    t.eq([(await texts(t)).includes(first[0]), (await texts(t)).length], [false, 2], 'saved, it leaves the list');
    if (name === 'markdown') t.has(await t.see(() => navigator.clipboard.readText()), /:::exercise flashcard/, 'the card is on the clipboard');
    else t.has((await t.text('#astat')) + await t.text('#later-snack'), /saved|added/, 'and a line says so');
  });
  later('one after another, ' + at, at, {}, async t => {
    const all = await t.see(s => s.map(x => document.querySelector(x).textContent.trim()), sels);
    await lay(t, ...sels); await list(t); await t.press('.lp-cards');
    t.eq([await strip(t), await t.see(() => document.querySelector('.lq-strip').parentNode.id)], [['item 1 of 3', all[0]], 'anki'], 'the first, and where it stands');
    await t.press('#atanki'); await t.see(() => { const s = document.getElementById('adeck'); if ([...s.options].some(o => o.value === '')) { s.value = ''; s.dispatchEvent(new Event('change', {bubbles: true})); } }); await t.type('#adecknew', 'Later::Row');
    await t.press('#asave'); await t.move(1500);
    t.eq([await strip(t), await texts(t)], [['item 2 of 3', all[1]], all.slice(1)], 'saved, the next opens by itself');
    await t.press('.lq-skip');
    t.eq([await strip(t), (await texts(t)).length], [['item 3 of 3', all[2]], 2], 'skipped, it stays flagged');
    await t.press('#asave'); await t.move(1500);
    t.eq([await t.shown('#anki'), await t.count('.lq-strip'), await texts(t), /1 skipped/.test(await t.text('#parseh-toast'))], [false, 0, [all[1]], true], 'at the end the sheet goes, only the skipped one is left, and a line says what came of it');
    await lay(t, sels[0]);
    for (const [how, act] of [['Stop', () => t.press('.lq-stop')], ['Esc', () => t.key('Escape')]]) {
      await t.press('.lp-cards'); await act(); await t.move(700);
      t.eq([await t.shown('#anki'), await t.count('.lq-strip'), (await texts(t)).length], [false, 0, 2], how + ' ends it, every flag still there');
    }
    await t.press('.lp-cards'); await t.press('#asave');
    t.eq([await strip(t), /add it again/.test(await t.text('#astat'))], [['item 1 of 2', all[0]], true], 'a card the deck has already is asked about, and the queue waits');
  });
}

/* ---- another device, a link, an old reader */
later('another device', 'book, one flagged elsewhere', {}, async t => {
  t.eq([await door(t), await marks(t) >= 2], ['⚑ later 1', true], 'its flag is here, with its line');
  await t.later('another device takes every flag off');
  await t.reload();
  t.eq([await texts(t), await marks(t), (await t.get('/__later?all=1')).items], [[], 0, []], 'its removal is not undone by this one, which still held the flag');
});
later('a link from the list of every book and video', 'the list, both', {}, async t => {
  const links = await t.see(() => [...document.querySelectorAll('li.lr a.lr-go')].map(a => a.getAttribute('href')));
  t.eq(links.map(h => h.split('#later=')[0]).sort(), [t.notes.made.multi_fa, `/youtube/v/${t.notes.made.en_video}/`].sort(), 'each flag is a link to its page');
  await t.open(links.find(h => h.startsWith('/books/'))); await t.move(1500);
  t.eq([await t.shown('.lp-wrap'), await t.count('section.chapter[data-ch="2"][data-part]'), await t.see(() => { const r = document.querySelector('section.chapter[data-ch="2"] .later-mark')?.getBoundingClientRect(); return !!r && Math.abs(r.top + r.height / 2 - innerHeight / 2) < 160; })], [true, 0, true], 'the book opens at the chunk, its chapter fetched, the list beside it');
  await t.open(links.find(h => h.startsWith('/youtube/'))); await t.move(1500);
  t.eq([await t.shown('.lp-wrap'), await t.see(() => ParsehPlayer.time() >= 4)], [true, true], 'and the video at its caption');
});
later('a reader built before it', 'an old reader', {}, async t => {
  const html = await t.see(async u => (await fetch(u)).text(), t.notes.url);
  t.eq(/later-btn|ParsehLater|later-reader|pg-reader|pagesettings/.test(html), false, 'its page names nothing of it');
  await t.over(w(1)); await t.key('l');
  t.eq([await t.count('header .later-btn'), (await flags(t)).map(r => [r.kind, r.ref, r.where.para]), await marks(t) > 0], [1, [['book', t.notes.url, '1:1']], true], 'it has the door, L and the line all the same');
  await list(t);
  t.eq((await rows(t)).map(r => r.state), ['found'], 'and the list');
  await t.press(li(1, '.lr-go'));
  t.eq(await t.count('.later-flash') > 0, true, 'which goes there');
});
for (const theme of ['light', 'dark', 'sepia']) later('its words can be read, ' + theme, 'book', {storage: {parseh_theme: theme}}, async t => {
  await lay(t, w(0), w(1)); await hovering(t, w(2));
  t.eq(await faint(t, ['.later-btn', '#cloud .mklater'], 4.5), [], 'the door and the cloud\'s button');
  await t.press('#hovermode'); await t.over('main .row[data-c="3"] .fa');
  t.eq(await faint(t, ['.later-flag'], 4.5), [], 'the ⚑');
  await list(t); await t.press('.lp-cards');
  t.eq([await t.count('.lq-n'), await faint(t, ['.lq-n', '.lq-b'], 4.5)], [1, []], 'and the line over the cards');
});
