// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LIST TO REVIEW LATER ITSELF (lib/later.js, lib/later.css): beside a book, as a sheet on a phone, on its own page /later/ and on the hub's door; Undo, Test myself, Copy the
   list, everything or this book only, two devices, and the computer away.  Flagging a chunk and going to it: reader-later.mjs. */
import { page } from '../stage.mjs';
import { NO_WAVE } from '../scenes/books-hands.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';
import { faint } from '../scenes/speech-hands.mjs';

const REF = {refusals: [...NO_SOUND, NO_WAVE, /__later$/], expect: [/Blocked script execution in 'about:srcdoc'/], allow: ['clipboard-read', 'clipboard-write']};
const list = (name, scene, o, fn) => page('the list to review later: ' + name, {scene: 'flags/' + scene, open: true, ...REF, ...o}, fn);
const BOOK = 'book', FA = '/books/persian/mini-fa/reader/', ALL = ['The old man', 'wound the clock', 'and put it down.'];
const PERSIAN = {kind: 'book', ref: FA, lang: 'fa', glossLang: 'en', title: 'Persian one', sub: '1.1-dddddddddddd', k: 0, para: '1:1', label: '1.1', chapter: 'فصل ۱', text: 'کتاب‌ها را خواندم', tr: 'ketâb-hâ râ khândam', en: 'I read the books'};
const w = n => `main .p1 .w[data-c="${n}"]`, li = (n, what) => `.lp-body li.lr:nth-child(${n}) ${what}`;
const lay = async (t, ...what) => { for (const x of what) { await t.see(x => ParsehLater.add(ParsehLater.record(typeof x === 'string' ? ParsehLaterReader.record(document.querySelector(x)) : x)).then(() => 1), typeof x === 'number' ? w(x) : x); await t.move(50); } await t.settle(); };
const rows = t => t.texts('.lp-body li.lr .lr-text'), door = async t => (await t.see(() => document.querySelector('.later-btn').innerText)).replace(/\s+/g, ' ').trim();
const flags = t => t.see(() => ParsehLater.list().map(r => r.text)), kept = async t => (await t.get('/__later?all=1')).items.map(r => r.text).sort(), open = t => t.shown('.lp-wrap'), snack = t => t.see(() => { const s = document.getElementById('later-snack'); return s && s.classList.contains('ls-show') ? s.textContent : ''; });
const clip = t => t.see(() => navigator.clipboard.readText()), waits = t => t.see(() => ParsehLater.pending()), online = async t => { await t.see(() => { dispatchEvent(new Event('online')); }); await t.move(1000); };

list('beside the book', BOOK, {}, async t => {
  const b = sel => t.attr('.later-btn', sel);
  await lay(t, 1, 0, 2);
  t.eq([await door(t), await b('aria-expanded'), await b('aria-haspopup'), /3 chunks/.test(await b('aria-label'))], ['⚑ later 3', 'false', 'dialog', true], 'the door counts them, for the eye and for a screen reader');
  await t.press('.later-btn');
  const p = await t.box('.lp-panel'), back = await t.box('.lp-back'), head = await t.box('header'), W = t.size.w, H = t.size.h;
  t.eq([await b('aria-expanded'), await t.attr('.lp-panel', 'role'), await t.count('.lp-sheet')], ['true', 'dialog', 0], 'pressed, a panel');
  t.eq([Math.abs(p.right - W) < 1, p.w > 400 && p.w <= 420.5, Math.abs(p.top - head.bottom) < 1.5, Math.abs(back.top - head.bottom) < 1.5, Math.abs(p.bottom - H) < 1], [true, true, true, true, true], 'down the right side, from the foot of the header to the foot of the window');
  t.eq([await rows(t), await t.text('.lp-title'), await t.text('.lp-count'), await t.text('.lp-status')], [ALL, 'Review later', '3', '3 chunks'], 'in the order of the book, not of the flagging, and counted');
  t.eq(await t.see(() => { const l = document.querySelector('.lp-body li.lr'), q = s => l.querySelector(s), x = q('.lr-text'); return [x.lang, getComputedStyle(x).direction, q('.lr-place').textContent, q('.lr-age').textContent, q('.lr-gl').textContent, [...l.querySelectorAll('.lr-acts .lr-b')].map(b => b.className.replace('lr-b ', ''))]; }),
    ['en', 'ltr', '1.1 · chapter 1', 'a moment ago', 'ðə oʊld mæn · the old man · old oʊld having lived a long time', ['lr-go', 'lr-card', 'lr-x']], 'a row: its language, its place, when, its reading, meaning and words in one line, and what can be done with it');
  await t.press(li(1, '.lr-gl'));
  t.eq([await t.shown(li(1, '.lr-more')), /put it down/.test(await t.text(li(1, '.lr-more')))], [true, true], 'a tap on the meaning opens the rest, its sentence with it');
  await t.press(li(1, '.lr-fold'));
  t.eq(await t.shown(li(1, '.lr-more')), false, '“less” folds it');
  await t.key('Escape');
  t.eq([await open(t), await t.see(() => document.activeElement === document.querySelector('.later-btn'))], [false, true], 'Esc shuts it, and the keyboard is back on the door');
  for (const [how, act] of [['a click on the page', async () => { await t.page.mouse.click(100, 300); await t.settle(); }], ['✕', () => t.press('.lp-x')]]) { await t.press('.later-btn'); t.eq(await open(t), true, 'open'); await act(); t.eq(await open(t), false, how + ' shuts it'); }
  await t.press('.later-btn');
  await t.see(() => { document.addEventListener('keydown', e => e.preventDefault(), {capture: true, once: true}); }); await t.key('Escape');
  t.eq(await open(t), true, 'an Esc another layer has used is not its own');
});
list('taken off, and Undo', BOOK, {}, async t => {
  await lay(t, 0, 1, 2); await t.press('.later-btn'); await t.press(li(1, '.lr-x'));
  t.eq([await rows(t), await door(t), await snack(t)], [ALL.slice(1), '⚑ later 2', 'removed · Undo'], '✕ takes one off the list and the count, and says so');
  await t.press('.ls-undo');
  t.eq([await rows(t), await door(t), await snack(t)], [ALL, '⚑ later 3', ''], 'Undo puts it back in its place');
  await t.press(li(3, '.lr-x')); await t.page.mouse.move(100, 300); await t.move(4000);
  t.eq(await snack(t), 'removed · Undo', 'four seconds on it is still offered');
  await t.move(3000);
  t.eq([await snack(t), (await rows(t)).length], ['', 2], 'after six it goes');
  await t.press(li(1, '.lr-x')); await t.press(li(1, '.lr-x'));
  t.eq([/Point at a chunk and press L, or use «review later» in its cloud/.test(await t.text('.lp-empty')), await t.shown('.lp-test'), await t.shown('.lp-copy'), await door(t)], [true, false, false, '⚑ later'], 'emptied, it says how to flag one, with nothing to test or copy');
  await lay(t, PERSIAN);
  t.has(await t.text('.lp-empty'), '1 chunk flagged elsewhere', 'and that another book has one');
});
list('this book, or everything', BOOK, {}, async t => {
  await lay(t, 0, 1, PERSIAN); await t.press('.later-btn');
  t.eq([await door(t), await rows(t), await t.text('.lp-sc'), await t.count('.lp-gh')], ['⚑ later 2', ALL.slice(0, 2), 'this book only', 0], 'another book\'s flag is not in this one\'s list or count');
  await t.press('.lp-sc:nth-child(2)');
  const heads = await t.texts('.lp-gh');
  t.eq([heads.length, /English · 2 chunks$/.test(heads[0]), heads[1].replace(/\s+/g, '')], [2, true, 'PersianonePersian·1chunk'], 'everything: under a heading a book, this one first');
  const far = await t.see(() => { const l = [...document.querySelectorAll('.lp-body li.lr')].find(l => /کتاب/.test(l.textContent)), x = l.querySelector('.lr-text'), g = l.querySelector('.lr-go'), r = document.createRange(), b = l.querySelector('.lr-body').getBoundingClientRect(); r.selectNodeContents(x); const c = r.getBoundingClientRect();
    return [g.tagName, g.getAttribute('href') === '/books/persian/mini-fa/reader/#later=' + encodeURIComponent(l.dataset.id), !!l.querySelector('.lr-card'), x.lang, getComputedStyle(x).direction, b.right - c.right < c.left - b.left, /Vazirmatn|Naskh|Nastaliq/i.test(getComputedStyle(x).fontFamily), l.querySelector('.lr-place').textContent]; });
  t.eq(far, ['A', true, false, 'fa', 'rtl', true, true, '1.1 · فصل ۱'], 'the other\'s row is a link to its chunk, with no card; right to left, in its own face');
  await t.reload(); await t.press('.later-btn');
  t.eq((await rows(t)).length, 3, 'the choice is remembered');
  await t.press('.lp-sc:nth-child(1)');
  t.eq([await rows(t), await t.count('.lp-gh')], [ALL.slice(0, 2), 0], 'and changed back');
});
list('Test myself', BOOK, {}, async t => {
  await lay(t, 0, 1, 2); await t.press('.later-btn'); await t.press('.lp-test');
  const now = () => t.see(() => [document.querySelectorAll('.lp-body .lr-gloss').length, document.querySelectorAll('.lp-body .lr-tap').length, document.querySelectorAll('.lp-body .lr-know').length]);
  t.eq([await now(), await t.text('.lp-test'), await t.attr('.lp-test', 'aria-pressed')], [[0, 3, 0], 'Stop testing', 'true'], 'every meaning is hidden');
  t.has(await t.text('.lp-status'), '3 chunks to go', 'and it says how many are left');
  await t.press(li(1, '.lr-hit'));
  t.eq([(await now())[0], /the old man/.test(await t.text(li(1, '.lr-gloss'))), await t.shown(li(1, '.lr-know')), await t.shown(li(1, '.lr-again'))], [1, true, true, true], 'a tap shows that one, with «I know it» and «again»');
  await t.press(li(1, '.lr-again'));
  t.eq([(await now())[0], (await rows(t)).length], [0, 3], 'again: hidden, and kept');
  await t.press(li(1, '.lr-hit')); await t.press(li(1, '.lr-know'));
  t.eq([(await rows(t)).length, await door(t), await snack(t)], [2, '⚑ later 2', 'known · removed from the list · Undo'], 'known: off the list, with an Undo');
  await t.press('.ls-undo'); await t.press('.lp-test');
  t.eq([(await rows(t)).length, (await now())[0]], [3, 3], 'which puts it back; and the test stopped, every meaning is there');
});
list('Copy the list', BOOK, {}, async t => {
  await lay(t, {kind: 'book', ref: t.notes.url, lang: 'en', glossLang: 'fa', title: 'Mini', sub: '1.1-b', k: 0, para: '1:1', label: '1.1', chapter: 'Chapter 1', text: 'wound the clock', en: 'bound the watch', tr: 'wownd'},
    {kind: 'book', ref: t.notes.url, lang: 'en', glossLang: 'fa', title: 'Mini', sub: '2.1-c', k: 0, para: '2:1', label: '2.1', chapter: 'Chapter 2', text: 'opens early', en: 'starts soon', voc: 'open — start\nearly — soon'});
  const MD = '- **wound the clock** — wownd · bound the watch (1.1 · Chapter 1)\n- **opens early** — starts soon · open — start; early — soon (2.1 · Chapter 2)\n';
  await t.press('.later-btn'); await t.press('.lp-copy'); await t.press('.lp-fmt:nth-child(1)');
  const md = await clip(t);
  t.eq([/^## .+ \(English\)\n\n/.test(md), md.split('\n\n')[1]], [true, MD], 'as a list, under the book\'s name');
  t.has(await t.text('.lp-status'), 'copied 2 chunks as a list', 'and it says so');
  await t.press('.lp-copy'); await t.press('.lp-fmt:nth-child(2)');
  const table = (await clip(t)).split('\n').map(l => l.split('\t'));
  t.eq([table[0], table.map(l => l.length)], [['chunk', 'reading', 'transliteration', 'meaning', 'vocabulary', 'sentence', 'place', 'title', 'language', 'flagged', 'sentence translation', 'group'], [12, 12, 12, 1]], 'as a table: its twelve columns');
  t.eq([[0, 2, 3, 6, 8].map(i => table[1][i]), /^\d{4}-\d\d-\d\d$/.test(table[1][9]), table[2][4]], [['wound the clock', 'wownd', 'bound the watch', '1.1 · Chapter 1', 'English'], true, 'open — start early — soon'], 'a row a flag, with its day, two lines of vocabulary in one cell');
  await t.see(() => { Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true}); document.execCommand = c => { const a = document.activeElement; if (c === 'copy') window.__copied = a.value.slice(a.selectionStart, a.selectionEnd); return true; }; });
  await t.press('.lp-copy'); await t.press('.lp-fmt:nth-child(1)');
  t.eq([await t.see(() => window.__copied), /copied 2 chunks/.test(await t.text('.lp-status'))], [md, true], 'where the browser gives a page no clipboard it is copied all the same');
});
list('four hundred of them', BOOK, {}, async t => {
  await t.see(ref => { for (let i = 0; i < 400; i++) ParsehLater.add(ParsehLater.record({kind: 'book', ref, lang: 'en', glossLang: 'fa', title: 'Mini', sub: `${1 + (i >> 5)}.${i & 31}-x`, k: i % 3, para: `${1 + (i >> 5)}:${1 + (i & 31)}`, label: `${i}`, chapter: 'c', text: `chunk number ${i}`, en: `meaning ${i}`})); }, t.notes.url);
  await t.settle(); await t.press('.later-btn'); await t.move(1000);
  const all = await rows(t);
  t.eq([await door(t), all.length, all.slice(0, 3)], ['⚑ later 400', 400, ['chunk number 0', 'chunk number 1', 'chunk number 2']], 'all are listed, in their order');
  await t.see(() => { document.querySelector('.lp-body').scrollTop = 3000; });
  t.eq(await t.see(() => [document.querySelector('.lp-body').scrollTop > 2000, scrollY]), [true, 0], 'the list scrolls, not the page');
});

/* ---- a phone's sheet */
list('a phone\'s sheet', BOOK, {form: 'mobile'}, async t => {
  await lay(t, 0, 1, 2);
  const hist = await t.see(() => history.length), url = t.page.url();
  await t.press('.later-btn');
  const p = await t.box('.lp-panel');
  t.eq([await t.shown('.lp-wrap.lp-sheet'), Math.abs(p.bottom - t.size.h) < 1, p.top >= t.size.h * .14 - 1, p.w <= t.size.w, await t.shown('.lp-grip'), await t.attr('.lp-panel', 'aria-modal'), await t.see(() => history.length) - hist], [true, true, true, true, true, 'true', 1], 'it stands on the foot of the screen, with a step back of its own');
  t.eq(await t.see(() => [...document.querySelectorAll('.lp-body li.lr')].map(l => l.getBoundingClientRect().height >= 48)), [true, true, true], 'every row is a finger high');
  for (const [how, act] of [['✕', () => t.press('.lp-x')], ['Esc', () => t.key('Escape')], ['a tap above it', () => t.tapAt(195, 40)], ['the back gesture', () => t.page.goBack()]]) {
    if (!await open(t)) await t.press('.later-btn');
    await act(); await t.move(500);
    t.eq([await open(t), t.page.url() === url, await t.see(() => !(history.state && history.state.parsehLater))], [false, true, true], how + ' shuts it: the page is where it was, and the step is given back');
  }
  await t.press('.later-btn'); await t.press(li(1, '.lr-x'));
  const u = await t.box('.ls-undo');
  t.eq([u.h >= 44, u.w >= 48, u.right <= t.size.w], [true, true, true], 'Undo is within a finger\'s reach');
  await t.press('.ls-undo'); await t.press('.lp-test'); await t.press(li(1, '.lr-hit'));
  t.eq([(await rows(t)).length, await t.see(() => [...document.querySelectorAll('.lp-body li.lr:nth-child(1) .lr-acts .lr-b')].map(b => { const r = b.getBoundingClientRect(); return r.width >= 48 && r.height >= 48; }))], [3, [true, true]], 'so are «I know it» and «again»');
  await t.press('.lp-test'); await t.press('.lp-x'); await t.move(500); await t.resize(320, 640); await lay(t, PERSIAN); await t.press('.later-btn'); await t.press('.lp-sc:nth-child(2)');
  t.eq([(await rows(t)).length, await t.sideways() <= 0, await t.see(() => [...document.querySelectorAll('.lp-wrap *')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth + .5).map(e => e.className))], [4, true, []], 'at 320 px everything fits');
});
const READ = ['.later-btn', '.lp-title', '.lp-status', '.lp-b', '.lp-sc', '.lr-text', '.lr-gl', '.lr-meta', '.lp-gt', '.lp-gm', '.lr-b:not(:disabled)', '.lr-know', '.lr-why', '.lr-fold', '.lr-tap', '.ls-text', '.ls-undo', '.lr-g'];
for (const theme of ['light', 'dark', 'sepia']) for (const form of ['desk', 'mobile']) list(`its words can be read, ${theme}, ${form}`, BOOK, {form, storage: {parseh_theme: theme}}, async t => {
  await lay(t, 0, 1, 2, PERSIAN, {kind: 'book', ref: t.notes.url, lang: 'en', glossLang: 'fa', title: 'Mini', sub: '9.9-x', k: 2, para: '9:9', label: '9.9', chapter: 'c', text: 'a lost one', en: 'x'});
  await t.press('.later-btn'); await t.press('.lp-sc:nth-child(2)'); await t.press(li(2, '.lr-gl')); await t.press(li(1, '.lr-x'));
  t.eq([await t.count('.lr-why') > 0, await t.count('.lr-more') > 0, await snack(t), await faint(t, READ, 4.5)], [true, true, 'removed · Undo', []], 'the list, one lost, one open, one taken off');
  await t.press('.lp-test'); await t.press(li(1, '.lr-hit'));
  t.eq([await t.count('.lr-know'), await faint(t, READ, 4.5)], [1, []], 'and Test myself');
});

/* ---- its own page, and the hub's door */
for (const form of ['desk', 'mobile']) list('its own page, ' + form, 'the list, both', {form}, async t => {
  t.eq((await t.texts('.lp-gh')).map(x => x.replace(/\s+/g, ' ')).map(x => /(English|Persian) · 1 chunk$/.exec(x)?.[0]), ['English · 1 chunk', 'Persian · 1 chunk'], 'a heading a book or video, the one flagged last first');
  t.eq(await t.see(() => [...document.querySelectorAll('.lp-gname')].map(a => a.getAttribute('href'))), [`/youtube/v/${t.notes.made.en_video}/`, t.notes.made.multi_fa], 'whose name opens it');
  t.eq([await t.text('.lp-body .lr-place'), await t.count('.lr-card'), await t.shown('.lp-cards'), await t.count('.lp-scope'), await t.see(() => getComputedStyle(document.querySelector('.lr-text[lang=fa]')).direction)], ['0:04', 0, false, 0, 'rtl'], 'a video\'s place is its time; no cards here, and nothing to choose');
  await t.press('.lp-test');
  t.eq([await t.count('.lp-body .lr-gloss'), await t.count('.lr-tap')], [0, 2], 'Test myself');
  await t.press('.lp-body li.lr .lr-hit'); await t.press('.lp-body .lr-know'); await t.move(1000);
  t.eq([(await rows(t)).length, (await kept(t)).length], [1, 1], '«I know it» takes it off the computer\'s list too');
  await t.press('.ls-undo'); await t.move(1000);
  t.eq([(await rows(t)).length, (await kept(t)).length], [2, 2], 'and Undo puts it back there');
  await t.press('.lp-test'); await t.press('.lp-copy'); await t.press('.lp-fmt:nth-child(1)');
  t.eq(((await clip(t)).match(/^## .* \((English|Persian)\)$/gm) || []).length, 2, 'copied, each under its own heading');
  if (form === 'mobile') {
    t.eq([(await t.small('.lp-main')).filter(x => !/^lr-gl |^lp-gname/.test(x)), await t.sideways() <= 0], [[], true], 'every button a finger high, nothing past the side');
    await t.resize(320, 640); t.eq(await t.sideways() <= 0, true, 'nor at 320 px');
  }
});
for (const theme of ['light', 'dark', 'sepia']) list('its own page can be read, ' + theme, 'the list, both', {form: 'mobile', storage: {parseh_theme: theme}}, async t => {
  await t.press('.lp-body li.lr .lr-x');
  t.eq([await snack(t), await faint(t, [...READ, 'p.sub', 'h1.idx', '.parseh-bar .where'], 4.5)], ['removed · Undo', []], 'its words');
});
list('the hub\'s door', 'the list, both', {open: '/'}, async t => {
  const says = () => t.text('.hub-browser a.door[href="/later/"] .tag');
  t.eq(await says(), '2 chunks', 'it counts them');
  await t.press('.hub-browser .parseh-langs .chip[data-pick="en"]');
  t.eq(await says(), '1 chunk', 'under a language, its own');
  await t.press('.hub-browser .parseh-langs .chip[data-pick="all"]');
  t.eq(await says(), '2 chunks', 'and all again');
});
list('the hub\'s door on a phone', 'the list, both', {open: '/', form: 'mobile'}, async t => {
  t.eq([await t.text('.hub-mobile a.m-door[href="/later/"] .tag'), (await t.box('.hub-mobile a.m-door[href="/later/"]')).h >= 72], ['2 chunks', true], 'it counts them, and is broad enough for a thumb');
  await t.press('.hub-mobile a.m-door[href="/later/"]'); await t.settle();
  t.eq([new URL(t.page.url()).pathname, (await rows(t)).length], ['/later/', 2], 'and opens the list');
});

/* ---- another device, and the computer away */
list('two devices', BOOK, {}, async t => {
  await lay(t, 0); await t.move(1000);
  const mine = (await t.get('/__later?all=1')).items[0], sync = async () => { await t.see(() => ParsehLater.sync().then(() => 1)); await t.settle(); };
  t.eq(mine.by, 'Linux computer · Chrome', 'a flag says which device made it');
  const say = (...ops) => t.post('/__later', {by: 'another device', ops});
  await say({op: 'add', record: {...mine, at: mine.at + 5}}); await sync();
  t.eq([await flags(t), await kept(t)], [ALL.slice(0, 1), ALL.slice(0, 1)], 'flagged on both, it is one');
  const cut = t.holdAnswer(/ \/__later(\?|$)/, {lose: 'before'});
  await t.move(10000); await lay(t, 1); await t.move(5000);
  t.eq([await waits(t) > 0, await kept(t)], [true, ALL.slice(0, 1)], 'this one is away, and flags a chunk');
  const own = await t.see(() => ParsehLater.list().find(r => r.text === 'wound the clock'));
  await say({op: 'add', record: {...own, at: own.at + 1}}); await say({op: 'remove', id: own.id, at: own.at + 2});
  await cut.go(); await online(t);
  t.eq([await flags(t), await waits(t), await kept(t)], [ALL.slice(0, 1), 0, ALL.slice(0, 1)], 'the other took the same chunk off after: back again, the removal stands on both');
});
list('the computer away', BOOK, {form: 'mobile'}, async t => {
  const cut = t.holdAnswer(/ \/__later(\?|$)/, {lose: 'before'});
  await lay(t, 0, 1); await t.reload();
  t.eq([await door(t), await waits(t), await kept(t)], ['⚑ 2', 2, []], 'flagged, and still there when the page is opened again');
  await t.press('.later-btn');
  t.has(await t.text('.lp-status'), '2 changes will be sent when the computer can be reached', 'the list says they wait');
  await t.press(li(1, '.lr-x')); await t.press('.ls-undo');
  t.eq([await waits(t), (await rows(t)).length], [2, 2], 'one taken off and put back is one change');
  await t.see(ref => { const k = 'parseh_later_out', o = JSON.parse(localStorage.getItem(k)); o.unshift({op: 'add', record: {id: `later:book:${ref}:9.9-f:0:z`, kind: 'book', ref, at: o[0].record.at, text: '', where: {}}}); localStorage.setItem(k, JSON.stringify(o)); }, t.notes.url);
  await cut.go(); await online(t);
  t.eq([await kept(t), await waits(t), /will be sent/.test(await t.text('.lp-status'))], [ALL.slice(0, 2).sort(), 0, false], 'the computer back, they arrive, though one before them is of a kind it refuses, and nothing is said to wait');
});
