// SPDX-License-Identifier: GPL-3.0-or-later
/* THE SHELVES: FINDING THINGS (lib/shelffind.js, docs/app-ui.md): a search that looks past accents, spellings and joins; the order; the channels that fold and are jumped to; what the language
   picked hides; on the computer, on another device and in the app.  And the pills of the first page's doors (serve.py), as tall as their text. */
/* global ParsehFind */
import { page } from '../stage.mjs';

const shelf = (name, fn, o = {}) => page('the shelves: ' + name, {scene: 'shelves/computer', form: 'desk', open: true, ...o}, fn);
const Q = '.sf-q', SORT = '.sf-sort', CHAN = '.sf-chan', fold = h => `[data-find-head="${h}"] .sf-fold`, opened = t => t.see(() => Object.keys(JSON.parse(localStorage.getItem('parseh_opened') || '{}')));
const shown = (t, sel) => t.see(s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e => e.getAttribute('data-find-head') || e.getAttribute('href') || e.getAttribute('data-find-title') || ''), sel);
const items = async t => (await shown(t, '[data-find-item]')).map(h => h.split('/').filter(Boolean).pop()), heads = async (t, lang) => (await shown(t, '[data-find-head]')).filter(h => !lang || h.startsWith(lang + ':')).map(h => lang ? h.split(':')[1] : h);
const type = async (t, words) => { await t.fill(Q, words); await t.settle(); }, says = t => t.text('.sf-say');
const vid = (t, chan, i) => t.notes.videos.filter(v => v.channel === chan)[i].id;
const EN = ['kitchen-stories', 'street-talk', 'easy-english'], AZ = ['easy-english', 'kitchen-stories', 'street-talk'];

const reads = async (t, sel, props) => t.see(([s, ps]) => { const e = document.querySelector(s); return ps.map(p => p.startsWith('aria') ? e.getAttribute(p) : e[p]); }, [sel, props]);
/* the row of the bar: nothing outside the window, and each a finger's height where there is a finger */
const fits = async (t, where, finger) => t.eq([await t.sideways(), finger ? await t.small('.sf-q, .sf-sort, .sf-chan, .sf-fold', finger) : []], [0, []], where + ': all in the window' + (finger ? ', each to be hit with a finger' : ''));

shelf('the videos\' one', async t => {
  t.eq([await t.see(() => [...document.querySelector('.sf-sort').options].map(o => o.textContent)), await t.see(() => document.querySelector('.sf-sort').value)], [['Recently added', 'Recently opened', 'Title'], 'added'], 'three orders, the newest first');
  const list = await t.see(() => [...document.querySelector('.sf-chan').options].map(o => o.textContent));
  t.eq([list.length, list[0], ['Easy English (10)', 'دختر ایران (9)', 'Nihongo Now (7)'].filter(x => !list.includes(x)), /Find a video/.test(await t.attr(Q, 'aria-label'))], [9, 'Channels (8)…', [], true], 'every channel with its count');
  t.eq([(await heads(t)).length, await items(t)], [8, []], 'the channels are shut');
  t.eq([await heads(t, 'en'), (await heads(t, 'fa'))[1]], [EN, 'persian-pod'], 'in the order of their newest video, a language at a time');
  t.ok((await t.box('.sf-row')).h < 50, 'the bar takes one row'); await fits(t, 'a computer');
  await t.resize(390, 844); await t.settle(); await fits(t, 'a narrow window'); t.eq(await t.see(() => document.querySelector('.sf-sort').getBoundingClientRect().top >= document.querySelector('.sf-q').getBoundingClientRect().bottom - 1), true, 'narrow, the words to look for have a row of their own');
});
shelf('what is typed and what is found', async t => {
  t.eq(await t.see(l => l.map(([x]) => ParsehFind.fold(x)), t.notes.folds), t.notes.folds.map(f => f[1]), 'the page compares as Parseh does, in every writing');
  for (const [words, chan, i, what] of [['cafe creme', 'Kitchen Stories', 1, 'without its accents'], ['کتاب علی', 'Persian Pod', 2, 'Persian letters for Arabic ones'], ['میخواهم', 'Persian Pod', 3, 'without the joins'], ['猫', 'Nihongo Now', 4, 'one character'],
    ['lighthouse', 'Street Talk', 5, 'what it is about'], ['  STREET   night ', 'Street Talk', 5, 'its channel and its title']]) { await type(t, words); t.eq(await items(t), [vid(t, chan, i)], `“${words}”: ${what}`); }
  await type(t, 'cafe creme'); t.eq([await heads(t), (await shown(t, '.lang-head')).length, /^1 video found/.test(await says(t))], [['en:kitchen-stories'], 1, true], 'it is under its channel, the rest away');
  for (const w of ['persian', 'فارسی']) { await type(t, w); t.eq((await items(t)).length, 22, `“${w}”: a language by its name`); }
  await type(t, 'zzqx'); t.eq([await items(t), /Nothing on this shelf matches “zzqx”/.test(await says(t))], [[], true], 'nothing found is said');
  await t.press('.sf-say .sf-btn'); t.eq([(await heads(t)).length, await items(t), await t.see(() => document.activeElement.classList.contains('sf-q'))], [8, [], true], 'cleared, the channels are back, shut, and one can type again');
});
shelf('the language picked, and the words', async t => {
  await t.press('.parseh-langs .chip[data-pick="fa"]'); await type(t, 'easy');
  t.eq([await items(t), /Nothing in the language picked matches “easy”; 10 videos in other languages do/.test(await says(t))], [[], true], 'none in Persian, and ten elsewhere are said');
  await t.see(() => { [...document.querySelectorAll('.sf-say .sf-btn')].find(b => b.textContent === 'Show every language').dataset.every = ''; }); await t.press('[data-every]'); t.eq((await items(t)).length, 10, '“Show every language” shows them');
  await t.press('.parseh-langs .chip[data-pick="ja"]'); await type(t, 'lesson'); t.eq([(await items(t)).length, /^6 videos found/.test(await says(t))], [6, true], 'Japanese and “lesson”: both decide');
});
shelf('the order, and a channel opened', async t => {
  await t.choose(SORT, 'title'); t.eq(await heads(t, 'en'), AZ, 'by title'); await t.reload(); t.eq([await t.see(() => document.querySelector('.sf-sort').value), await heads(t, 'en')], ['title', AZ], 'kept on this device'); await t.choose(SORT, 'added');
  const F = fold('en:street-talk'); await t.press(F);
  let l = await items(t); t.eq([await t.see(() => location.pathname), l.length, l[0]], ['/youtube/', 8, vid(t, 'Street Talk', 7)], 'its button opens it where it is, the newest first');
  t.eq([await t.attr(F, 'aria-expanded'), /8 videos/.test(await t.text(F))], ['true', true], 'and says so'); await t.reload(); t.eq((await items(t)).length, 8, 'kept too'); await t.press(F); t.eq(await items(t), [], 'and shut again');
  await t.choose(CHAN, 'nihongo-now'); await t.settle(); const h = await t.see(() => document.querySelector('[data-find-head="ja:nihongo-now"]').getBoundingClientRect().top);
  t.eq([h >= 0 && h < 200, (await items(t)).length, await t.see(() => document.querySelector('.sf-chan').value)], [true, 7, ''], 'chosen from the list, a channel comes to the top of the window, open');
  await t.press(fold('ja:nihongo-now')); await t.press(fold('en:easy-english')); const v = vid(t, 'Easy English', 2); await t.press(`a[href="/youtube/v/${v}/"] .lat`);
  t.eq([await t.see(() => location.pathname), (await opened(t)).includes(`/youtube/v/${v}/`)], [`/youtube/v/${v}/`, true], 'a video followed is written down');
  await t.open('/youtube/'); await t.choose(SORT, 'opened'); t.eq([(await heads(t, 'en'))[0], (await items(t))[0]], ['easy-english', v], '“Recently opened”: its channel first, and it first in it');
}, {refusals: [/\/waveform\.json$/]});
shelf('the keys', async t => {
  await t.press('h1'); await t.key('/'); t.eq(await t.see(() => document.activeElement.classList.contains('sf-q')), true, '/ goes to the search'); await t.type('', 'cafe'); t.eq((await items(t)).length, 1, 'typed there');
  await t.key('Escape'); t.eq([await t.see(() => document.querySelector('.sf-q').value), await items(t)], ['', []], 'Escape clears it');
});
for (const [path, form] of [['/youtube/c/', 'desk'], ['/m/videos/', 'mobile']]) shelf('a channel\'s page: ' + form, async t => {
  await t.open(path + 'persian-pod/'); const l = await items(t); t.eq([l.length, l[0]], [7, vid(t, 'Persian Pod', 6)], 'its videos, the newest first');
  t.eq(await t.see(() => [...document.querySelector('.sf-chan').options].filter(o => o.disabled).map(o => /Persian Pod/.test(o.textContent))), [true], 'itself in the list, not to be chosen'); await type(t, 'علي'); t.eq((await items(t)).length, 1, 'searched');
  await t.choose(CHAN, 'easy-english'); t.eq(await t.see(() => location.pathname), path + 'easy-english/', 'another chosen is another page');
}, {form});
for (const [path, form] of [['/books/', 'desk'], ['/m/books/', 'mobile']]) shelf('the books\': ' + form, async t => {
  await t.open(path); t.eq((await items(t)).length, 4, 'four books');
  for (const [words, n, what] of [['sugar', 1, 'a title translated'], ['yagmurlu kis', 1, 'Turkish without its letters'], ['japanese', 1, 'a language'], ['momotaro', 1, 'a title in Latin letters'], ['nothing like this', 0, 'nothing']]) { await type(t, words); t.eq((await items(t)).length, n, `“${words}”: ${what}`); }
  await fits(t, path, form === 'mobile' && 44);
  if (form === 'desk') { const R = '/books/persian/mini-fa/reader/'; await t.open(R); t.eq((await opened(t)).includes(R), true, 'a book opened is written down'); }
}, {form, refusals: [/\/timings\.json$/]});
shelf('the videos\', on another device', async t => {
  await t.open('/m/videos/'); t.eq([(await heads(t)).length, await items(t)], [8, []], 'the channels, shut'); await fits(t, 'another device', 44);
  await type(t, 'کتاب علی'); t.eq([await t.see(() => document.querySelector('.sf-q').matches(':dir(rtl)')), (await items(t)).length], [true, 1], 'Persian is typed from the right, and found'); await type(t, '');
  await t.choose(CHAN, 'arabic-with-laila'); await t.settle(); t.eq((await items(t)).length, 6, 'chosen from the list, it opens'); await fits(t, 'with one open', 44);
  await t.press(fold('ar:arabic-with-laila')); t.eq([await items(t), await t.see(() => location.pathname)], [[], '/m/videos/'], 'tapped, it shuts, and its page is not gone to');
}, {form: 'mobile'});

/* ================================================================ the studio's */
shelf('the studio\'s', async t => {
  const [, fa] = t.notes.docs, docs = () => t.see(() => [...document.querySelectorAll('a.card')].filter(c => c.getClientRects().length).map(c => c.dataset.id));
  await t.open('/studio/'); t.eq(await t.see(() => [...document.querySelectorAll('#sort option')].map(o => o.textContent)), ['Last modified', 'Recently added', 'Recently opened', 'Title A–Z'], 'its orders');
  await t.open(await t.attr(`a.card[data-id="${fa}"]`, 'href')); await t.open('/studio/'); await t.choose('#sort', 'opened'); await t.move(400); t.eq((await docs())[0], fa, 'a document opened comes first');
  for (const [words, id] of [['cafe', t.notes.docs[0]], ['کتاب', fa]]) { await t.fill('#search', words); await t.move(400); t.eq(await docs(), [id], `“${words}”`); }
});

/* ================================================================ the app's */
page('the shelves: in the app', {scene: 'shelves/app', form: 'phone', open: '/m/videos/'}, async t => {
  t.eq([(await heads(t)).length, (await items(t)).length], [8, 60], 'the channels are open'); await fits(t, 'a phone', 48);
  await t.press(fold('en:easy-english')); t.eq((await items(t)).length, 50, 'one shut'); for (const w of ['cafe', 'easy 3']) { await type(t, w); t.eq((await items(t)).length, 1, `“${w}”: found, in a shut one too`); }
  await type(t, ''); await t.choose(CHAN, 'easy-english'); await t.settle(); t.eq((await items(t)).length, 60, 'chosen from the list, it opens again');
  await t.resize(844, 390); await fits(t, 'on its side'); await t.open('/m/books/'); await type(t, 'sugar'); t.eq((await items(t)).length, 1, 'its books');
});

/* ================================================================ the pills of the first page's doors */
const pills = (t, sel) => t.see(s => [...document.querySelectorAll(s + ' .tag')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && e.textContent.trim()).map(e => {
  const c = getComputedStyle(e), r = document.createRange(); r.selectNodeContents(e); const line = c.lineHeight === 'normal' ? Math.max(...[...r.getClientRects()].map(x => x.height)) : parseFloat(c.lineHeight);
  return [e.textContent.trim(), e.getBoundingClientRect().height <= Math.ceil(line + ['paddingTop', 'paddingBottom', 'borderTopWidth', 'borderBottomWidth'].reduce((a, k) => a + parseFloat(c[k]), 0) + 1)]; }), sel);
for (const [name, scene, form, sel, mode] of [['a computer', 'computer', 'desk', '.hub-browser .doors', 'browser'], ['the mobile interface', 'computer', 'mobile', '.m-door', 'mobile'], ['the app', 'app', 'phone', '.m-door', null]])
  page('the counts on the doors: ' + name, {scene: 'shelves/' + scene, form, open: '/', storage: mode ? {parseh_mode: mode} : {}}, async t => {
    const tall = () => t.see(s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e => Math.round(e.getBoundingClientRect().height)), mode === 'browser' ? '.hub-browser .doors > a.door' : '.m-door');
    let p = await pills(t, sel); t.ok(p.length >= 6, 'they are there', p); t.eq(p.filter(x => !x[1]), [], 'each as tall as its text'); const was = await tall();
    await t.see(() => document.querySelectorAll('template[data-hub-count]').forEach(e => e.removeAttribute('data-filled'))); await t.settle(); p = await pills(t, sel);
    t.eq([p.filter(x => !x[1]), await tall()], [[], was], 'while a count is awaited too, and nothing moves when it comes');
  });
