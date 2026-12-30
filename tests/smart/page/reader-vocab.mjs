// SPDX-License-Identifier: GPL-3.0-or-later
/* THE VOCABULARY LIST (lib/vocablist.js, lib/vocabreader.js) of a book and of a video: its door in the app's gear, its sheet, a word's
   place.  Scenes: scenes/reader-vocab.py. */
import { APP_FORMS, page } from '../stage.mjs';
import { gear, row } from '../scenes/reader-hands.mjs';

const LIST = '.vocab-wrap:not([hidden]) .vocab-panel';
const at = (scene, form = 'desk', more = {}) => ({scene, form, open: true, refusals: [/\/timings\.json$/], ...more});   // a book with no narration has no timings
const visible = `e => e.getClientRects().length && !e.hidden && getComputedStyle(e).visibility !== 'hidden'`;

/* ---------------- its door on a device: the gear's first theme, a sheet from the foot, Android's back */
const KINDS = [
  {what: 'a book', scene: 'vocab/app/book', theme: 'Levels & reading', group: 'levels', words: 4},
  {what: 'a video', scene: 'vocab/app/video', theme: 'Watching & reading', group: 'watching', words: 5},
];
async function openList(t, {group, theme}, where) {
  await t.press('[data-parseh-gear]');
  const index = `.pg-irow[data-pg-index="${group}"]`;
  if (await t.shown(index)) {
    t.ok((await t.text(index)).trim().startsWith(theme), `${where}: the gear's index has the theme ${theme}`, await t.text(index));
    await t.press(index);
  }
  const rows = await t.see(g => [...document.querySelectorAll(`[data-pg-group="${g}"] button`)].filter(b => b.getClientRects().length).slice(0, 2).map(b => b.textContent.trim().replace(/\s+/g, ' ')), group);
  t.eq(rows.map(r => r.split(' ')[0]), ['Names', 'Vocabulary'], `${where}: ${theme} begins with «Names», then «Vocabulary»`);
  t.eq(await t.count('[data-pg-group="interface"]'), 0, `${where}: the gear has no Interface group`);
  await t.see(g => [...document.querySelectorAll(`[data-pg-group="${g}"] button`)].find(b => /^Vocabulary/.test(b.textContent.trim())).setAttribute('data-here', ''), group);
  await t.press('[data-here]');
}
for (const k of KINDS) for (const form of APP_FORMS.slice(0, 5))
  page(`vocabulary: its door on a device, ${k.what}, ${form}`, at(k.scene, form), async t => {
    const w = `${form}: ${k.what}`;
    await openList(t, k, w);
    t.ok(await t.count(LIST + ' .vr') >= k.words, `${w}: the list has its words`, await t.count(LIST + ' .vr'));
    const b = await t.box(LIST);
    t.eq([await t.count('.vocab-wrap.lp-sheet'), Math.round(b.bottom), b.left >= -1 && b.right <= b.W + 1], [1, b.H, true], `${w}: it is a sheet from the foot of the screen, inside it`);
    t.eq(await t.see(v => [...document.querySelectorAll('.pg-panel, .pg-sheet')].filter(eval(v)).length, visible), 0, `${w}: the gear's own sheet went down`);
    const at = () => t.see(() => [location.pathname, performance.timeOrigin, Math.round(scrollY)]), was = await at();
    await t.back();
    t.eq(await t.count(LIST), 0, `${w}: Android's back closes the list`);
    t.eq(await at(), was, `${w}: and the page stays where it was`);
    await t.see(() => scrollTo(0, 0));                         // a sideways book hides its bar while it is scrolled down
    await t.settle();
    await t.press('[data-parseh-gear]');
    if (await t.shown(`.pg-irow[data-pg-index="${k.group}"]`)) await t.press(`.pg-irow[data-pg-index="${k.group}"]`);
    await t.press('[data-here]');
    await t.see(() => document.querySelectorAll('.vocab-wrap .vr-go')[1].setAttribute('data-second', ''));
    await t.press('[data-second]', {settle: false});
    await t.move(400);
    t.eq([await t.count(LIST), await t.count('.later-flash') > 0], [0, true], `${w}: a word pressed takes the list down and its place is lit`);
  });

/* ---------------- what the list is, as it is drawn */
const rows = t => t.see(() => [...document.querySelectorAll('.vocab-wrap .vr')].map(li => [li.querySelector('.vr-w').textContent, li.querySelector('.vr-n').textContent, (li.querySelector('.vr-mean') || {}).textContent ?? null]));
const words = async t => (await rows(t)).map(r => r[0] + ' ' + r[1]);
const status = t => t.text('.vocab-wrap .lp-status');
const heads = t => t.texts('.vocab-wrap .vr-head');
/* a button of the list, or of the gear, by its own words */
const pressed = async (t, scope, words) => {
  await t.see(([s, w]) => { document.querySelectorAll('[data-by-words]').forEach(e => e.removeAttribute('data-by-words')); const b = [...document.querySelectorAll(s)].find(b => b.textContent.includes(w) && b.getClientRects().length); if (b) b.setAttribute('data-by-words', ''); }, [scope, words]);
  await t.press('[data-by-words]');
};
const tool = (t, words) => pressed(t, '.vocab-wrap .lp-tools button', words);
const go = async (t, n) => { await t.see(n => { document.querySelectorAll('[data-row]').forEach(e => e.removeAttribute('data-row')); document.querySelectorAll('.vocab-wrap .vr-go')[n].setAttribute('data-row', ''); }, n); await t.press('[data-row]', {settle: false}); await t.move(400); };
/* the chunks lit by the last jump, and whether one is on the screen under the header */
const lit = t => t.see(() => {
  const es = [...document.querySelectorAll('.later-flash')], h = document.querySelector('header'), top = h ? h.getBoundingClientRect().bottom : 0;
  return [[...new Set(es.map(e => +(e.closest('[data-c]') || e).getAttribute('data-c')))], es.filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect()).some(r => r.top >= top - 2 && r.bottom <= innerHeight + 2 && r.height > 0)];
});
/* is what is at the middle of the first one drawn that very one? */
const inReach = (t, sel) => t.see(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length); if (!e) return false; const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!h && e.contains(h); }, sel);
const scopes = t => t.see(() => [...document.querySelectorAll('.vocab-scope .lp-sc')].map(b => b.textContent + (b.getAttribute('aria-pressed') === 'true' ? '*' : '')));

page('vocabulary: a book on a computer', at('vocab/book'), async t => {
  const door = await t.box('.vocab-btn');
  t.ok(door && door.top >= 0 && door.bottom <= 120, 'the door «vocabulary» is in the header', door);
  t.ok(await t.count('.later-btn + .vocab-btn'), 'beside «⚑ later»');
  await t.press('.vocab-btn');
  const b = await t.box(LIST);
  t.eq([b.right, b.left >= b.W - 421, b.top >= 60, b.bottom <= b.H], [b.W, true, true, true], 'the list is a panel at the right of the window');
  t.ok(await inReach(t, '.vocab-wrap .vr-go'), 'its first word is in reach of the mouse');
  t.ok(await t.see(() => !!document.elementFromPoint(300, 400).closest('main')), 'the page beside it is not covered');
  t.eq(await scopes(t), ['This chapter*', 'Whole book'], 'it opens on This chapter, beside Whole book');
  t.eq(await rows(t), [['جا', '×10', 'place'], ['تر', '×1', 'wet'], ['مثل', '×1', 'like'], ['سال', '×1', 'year']], 'the chapter\'s words as they come, each with its count and meaning');
  t.eq(await t.see(() => { const h = document.querySelector('.vocab-wrap .vr-head'), w = h.querySelector('.vr-w'); return [h.dir, w.lang, w.getBoundingClientRect().right > h.querySelector('.vr-rom').getBoundingClientRect().right]; }),
    ['rtl', 'fa', true], 'a word runs right to left, its romanisation after it');
});
page('vocabulary: a word\'s places, one after another', at('vocab/book'), async t => {
  await t.press('.vocab-btn');
  await go(t, 0);
  t.eq(await lit(t), [[0], true], 'pressed, its first place is lit, on the screen');
  await go(t, 0);
  t.eq(await lit(t), [[4], true], 'pressed again, the next');
  t.eq(await t.count(LIST), 1, 'and the list stays beside the text');
  t.has(await status(t), 'place 2 of 10', 'which says the place and how many there are');
  const far = 'section.chapter[data-ch="2"][data-part]';
  t.eq(await t.count(far), 1, 'chapter 3 has not been fetched');
  await tool(t, 'Whole book');
  t.eq(await words(t), ['جا ×30', 'تر ×3', 'مثل ×3', 'سال ×3'], 'the whole book: the same words, with three chapters\' counts');
  const at3 = []; for (let k = 0; k < 4; k++) { await go(t, 1); at3.push(await lit(t)); }
  t.eq(at3, [[[1], true], [[41], true], [[81], true], [[1], true]], 'a word\'s places in three chapters, then round to the first again');
  t.eq(await t.count(far), 0, 'chapter 3 was fetched to show it');
  await go(t, 1); await go(t, 1);
  await tool(t, 'This chapter');
  t.eq((await words(t))[0], 'جا ×10', 'This chapter again');
  await go(t, 0);
  t.eq((await lit(t))[0], [80], 'and it is chapter 3, where the reading place went');
});
page('vocabulary: ordered, sought, copied, hidden, printed', at('vocab/book'), async t => {
  await t.press('.vocab-btn');
  await tool(t, 'A–Z');
  t.eq(await words(t), ['تر ×1', 'جا ×10', 'سال ×1', 'مثل ×1'], 'A–Z, in the Persian alphabet');
  await tool(t, 'Most frequent');
  t.eq((await words(t))[0], 'جا ×10', 'the most frequent first');
  await tool(t, 'As they come');
  const found = async x => { await t.fill('.vocab-find', x); return (await rows(t)).map(r => r[0]); };
  t.eq([await found('sāl'), await found('wet'), await found('جا')], [['سال'], ['تر'], ['جا']], 'a word is found by its sound, its meaning or itself');
  t.eq(await found('nothing like it'), [], 'nothing where nothing matches');
  t.has(await status(t), '0 words of 4 match', 'and it says so');
  t.eq((await found('')).length, 4, 'emptied, every word again');
  await t.see(() => { window.__copied = []; Object.defineProperty(navigator, 'clipboard', {value: {writeText: x => { __copied.push(x); return Promise.resolve(); }}}); });
  await tool(t, 'Copy');
  t.eq(await t.see(() => __copied), ['جا\tjā\tplace\nتر\ttar\twet\nمثل\tmesl\tlike\nسال\tsāl\tyear\n'], 'Copy gives a table: word, sound, meaning');
  await tool(t, 'Test myself');
  t.eq([await t.count('.vocab-wrap .vr-mean'), await t.count('.vocab-wrap .vr-show')], [0, 4], 'Test myself puts every meaning behind a button');
  await t.see(() => document.querySelectorAll('.vocab-wrap .vr-show')[1].setAttribute('data-one', ''));
  await t.press('[data-one]');
  t.eq((await rows(t)).map(r => r[2]), [null, 'wet', null, null], 'which shows that word\'s alone');
  await tool(t, 'Test myself');
  await t.see(() => { window.print = () => { const p = document.querySelector('.vocab-print'); window.__printed = [p ? p.querySelectorAll('tr').length : 0, document.documentElement.classList.contains('vocab-printing'), p ? p.querySelector('tr').innerText.replace(/\s+/g, ' ') : '']; }; });
  await tool(t, 'Print');
  const [n, alone, first] = await t.see(() => window.__printed || []);
  t.eq([n, alone, /جا/.test(first) && /place/.test(first)], [4, true, true], 'Print prints the four words as a table, the page put away for it');
});
page('vocabulary: its keys, the panel beside it, its cards', at('vocab/book'), async t => {
  await t.page.mouse.move(300, 400);
  await t.key('v');
  t.eq(await t.count(LIST), 1, 'V opens it');
  await t.key('Escape');
  t.eq(await t.count(LIST), 0, 'Esc closes it');
  await t.press('.vocab-btn');
  const later = '.lp-wrap:not(.vocab-wrap):not([hidden])';
  await t.press('.later-btn');
  t.eq([await t.count(later), await t.count(LIST)], [1, 0], 'Review later opened takes its place: one panel at a time');
  await t.press('.vocab-btn');
  t.eq([await t.count(later), await t.count(LIST)], [0, 1], 'and the other way round');
  await tool(t, 'Make cards one after another');
  const card = () => t.see(() => [AN.fa.value, AN.tr.value, AN.en.value, document.querySelector('#anki .lq-n').textContent]);
  t.eq(await card(), ['جا', 'jā', 'place', 'item 1 of 4'], 'cards one after another: the sheet opens on the first word, with its own sound and meaning');
  await t.press('#anki .lq-skip');
  t.eq(await card(), ['تر', 'tar', 'wet', 'item 2 of 4'], 'Skip opens the next');
  await t.press('#anki .lq-stop');
  t.ok(await t.see(() => document.getElementById('anki').hidden), 'Stop ends it');
});

/* every language's own little book: the page's list against the computer's reading of the same sources */
for (const code of ['ar', 'ca', 'de', 'en', 'es', 'fa', 'fr', 'hi', 'it', 'ja', 'tr', 'zh'])
  page('vocabulary: a book in ' + code, at('vocab/mini ' + code), async t => {
    await t.press('.vocab-btn');
    const L = t.notes.lang, want = {}, got = await t.see(() => [...document.querySelectorAll('.vocab-wrap .vr')].map(li => ({key: li.getAttribute('data-key'), n: +li.querySelector('.vr-n').textContent.slice(1), lang: li.querySelector('.vr-w').lang, dir: li.querySelector('.vr-head').dir, head: li.querySelector('.vr-head').textContent})));
    const said = (await t.get(t.notes.path.replace(/reader\/$/, '__vocab'))).chunks.flatMap(c => c.entries);
    for (const e of said) want[e.key] = (want[e.key] || 0) + 1;
    t.eq(got.map(g => [g.key, g.n]), Object.entries(want), `${code}: the words and counts the computer reads from the book`);
    t.all(got, g => g.lang === code && g.dir === L.dir, `${code}: each word in its language and direction`);
    if (said.some(e => e.kind === 'vb' && e.head.length > 2)) t.ok(got.some(g => L.vb_labels.some(x => g.head.includes(x))), `${code}: a verb wears the language's own labels`, L.vb_labels);
    t.ok(await inReach(t, '.vocab-wrap .vr-go'), `${code}: the first word is in reach`);
    t.ok(await t.see(() => { const b = document.querySelector('.vocab-panel'); return b.scrollWidth - b.clientWidth <= 1; }), `${code}: nothing in the list runs sideways`);
  });

/* ---------------- a video */
const clip = async t => ({at: await t.see(() => [...document.querySelectorAll('.later-flash')].map(e => [+e.closest('.seg').dataset.i, +e.dataset.j])[0]), time: await t.see(() => ParsehPlayer.time())});
page('vocabulary: a video\'s door at every width of a computer', at('vocab/video'), async t => {
  for (const w of [1024, 1280, 1440, 1920]) {
    await t.resize(w, 800);
    const got = await t.see(() => {
      const b = document.querySelector('header .vocab-btn'), rf = document.getElementById('reflow'), hd = document.querySelector('header');
      const reach = e => { const r = e.getBoundingClientRect(), x = r.width && document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!x && e.contains(x); };
      const lines = () => { const ys = []; for (const e of hd.children) { if (!e.getClientRects().length || e.classList.contains('sp')) continue; const r = e.getBoundingClientRect(), c = r.top + r.height / 2; if (!ys.some(y => Math.abs(y - c) < 12)) ys.push(c); } return [Math.round(hd.getBoundingClientRect().height), ys.length]; };
      const out = {door: reach(b) && b.querySelector('.vb-word').getClientRects().length > 0, move: reach(rf), size: lines()};
      b.style.display = rf.style.display = 'none'; out.without = lines(); b.style.display = rf.style.display = '';
      return out;
    });
    t.eq([got.door, got.move], [true, true], `${w}px: «vocabulary» and «move text» are in the header`);
    t.eq(got.size, got.without, `${w}px: and it is no taller and has no more lines for them`);
  }
  t.ok(await t.count('.later-btn + .vocab-btn'), '1920px: beside «⚑ later»');
});
page('vocabulary: a video on a computer', at('vocab/video'), async t => {
  await gear(t, 'watching');
  await t.press(row('vocab') + ' button');
  await t.move(500);                                             // on a computer nothing says the gear has gone: the list waits 0.4 s for it
  t.eq(await t.count(LIST), 1, 'the gear\'s «Vocabulary» opens the list');
  await t.key('Escape');
  await t.press('header .vocab-btn');
  t.eq(await scopes(t), ['Whole video*', 'Up to here'], 'it opens on Whole video, beside Up to here');
  t.eq(await rows(t), [['کتاب', '×2', 'book'], ['دیدن', '×3', 'to see · to meet'], ['دوست', '×1', 'friend'], ['خوب', '×1', 'good'], ['باز', '×1', 'again']],
    'one row a word, however it is spelt, and a verb\'s two meanings once each');
  const verb = (await heads(t))[1];
  t.ok(/pres\./.test(verb) && /بین/.test(verb) && /past/.test(verb), 'a verb is drawn with its stems', verb);
  const b = await t.box(LIST);
  t.eq([b.right, await inReach(t, '.vocab-wrap .vr-go')], [b.W, true], 'at the right, its first word in reach');
  const seen = []; for (let k = 0; k < 4; k++) { await go(t, 1); const c = await clip(t); seen.push([...c.at, Math.round(c.time)]); }
  t.eq(seen, [[0, 1, 0], [1, 1, 2], [3, 1, 6], [0, 1, 0]], 'a word pressed lights its phrase in each caption in turn, and the video goes there');
  await tool(t, 'Make cards one after another');
  t.eq(await t.see(() => [...['afa', 'atr', 'aen'].map(i => document.getElementById(i).value), document.querySelector('#anki .lq-n').textContent]), ['کتاب', 'ketāb', 'book', 'item 1 of 5'], 'its cards open on the first word, with its own sound and meaning');
  await t.press('#anki .lq-stop');
  await t.see(() => { ParsehPlayer.pause(); ParsehPlayer.seek(2.5); });
  await t.settle();
  await tool(t, 'Up to here');
  t.eq(await words(t), ['کتاب ×1', 'دیدن ×2', 'دوست ×1'], 'Up to here: the words of the captions so far');
});
page('vocabulary: a video in Arabic', at('vocab/video ar'), async t => {
  await t.press('header .vocab-btn');
  t.eq(await rows(t), [['خَرَجَ', '×1', 'to go out'], ['ثَعْلَب', '×2', 'fox, pl. ثَعَالِب · fox'], ['رَأَى', '×1', 'to see']], 'a word with and without its vowels is one, its two meanings once each');
  t.ok(/impf\./.test((await heads(t))[0]) && /masdar/.test((await heads(t))[0]), 'an Arabic verb wears Arabic\'s own labels', (await heads(t))[0]);
});
const sounds = t => t.see(() => [...document.querySelectorAll('.vocab-wrap .vr')].map(li => (li.querySelector('.vr-head > .vr-rom') || {}).textContent || ''));
page('vocabulary: a Persian video written plain', at('vocab/video fa plain'), async t => {
  await t.press('header .vocab-btn');
  t.eq(await rows(t), [['کتاب', '×2', 'book, + rā the object marker · volume'], ['خواندن', '×1', 'to read'], ['دست', '×1', 'hand'], ['من', '×1', 'I, me']], 'one row a word, a verb\'s stems kept out of its meaning');
  t.eq(await sounds(t), ['ketāb', 'xāndan', 'dast', 'man'], 'each with its sound');
  const verb = (await heads(t))[1];
  t.all(['pres.', 'خوان', 'past', 'خواند'], x => verb.includes(x), 'a plain verb is drawn with its stems');
  t.eq(await t.attr('.vocab-wrap .vr-head', 'dir'), 'rtl', 'right to left');
  t.eq(await status(t), '4 words, 5 entries in all; 1 line could not be read', 'the line it cannot read is counted, the note is not');
});
page('vocabulary: an Italian video written plain', at('vocab/video it plain'), async t => {
  await t.press('header .vocab-btn');
  t.eq(await rows(t), [['pane', '×1', 'bread'], ['buono', '×1', 'good, tasty'], ['andare', '×1', 'to go'], ['mercato', '×1', 'market'], ['al', '×1', '= a + il']], 'the word the caption holds, or the one before a separator');
  const verb = (await heads(t))[2];
  t.all(['pres.', 'vado', 'p.p.'], x => verb.includes(x), 'the verb wears its stems');
  t.eq(await status(t), '5 words, 5 entries in all; 1 line could not be read', 'where nothing shows the word\'s end it is counted, not guessed');
});
page('vocabulary: a sound in place of a video', at('vocab/sound', 'desk', {refusals: [/\/film\/wave$/]}), async t => {
  t.eq(await t.see(() => ParsehPlayer.kind()), 'film', 'it plays as a film of one\'s own does');
  await t.press('header .vocab-btn');
  t.eq((await rows(t)).length, 5, 'its door opens its list');
});
for (const form of ['desk', 'mobile'])
  page(`vocabulary: a video with no vocabulary line, ${form}`, at('vocab/video bare', form), async t => {
    if (form === 'desk') await t.press('header .vocab-btn'); else { await t.see(() => ParsehPlayer.vocab.panel().open()); await t.settle(); }
    const said = await t.text('.vocab-wrap .vocab-none');
    t.has(said, 'This video has no vocabulary lines yet', `${form}: it says so`);
    t.ok(/gloss a stretch/.test(said) && /✎ edit/.test(said), `${form}: and what gives it some`, said);
    if (form === 'mobile') t.has(said, 'made on the computer', 'a phone: that the glosses are made on the computer');
    t.ok(await inReach(t, '.vocab-wrap .vocab-none'), `${form}: in sight`);
    t.eq([await t.count('.vocab-wrap .vr'), await t.shown('.vocab-wrap .vocab-scope, .vocab-wrap .vocab-order, .vocab-wrap .vocab-find, .vocab-wrap .lp-tools .lp-row'), await status(t)], [0, false, ''], `${form}: with no empty list and no tools for it`);
  });

/* ---------------- a phone's browser */
page('vocabulary: a book on a phone', at('vocab/book', 'mobile'), async t => {
  t.ok(!await t.shown('.vocab-btn'), 'no door in the header');
  await t.press('[data-parseh-gear]');
  await t.see(() => ParsehGear.mounted().open('levels'));
  await t.settle();
  await pressed(t, 'button.pg-action', 'Vocabulary');
  const b = await t.box(LIST);
  t.eq([b.bottom, b.top > 0, b.left >= 0 && b.right <= b.W], [b.H, true, true], 'the gear\'s «Vocabulary» opens a sheet from the foot of the screen');
  t.ok(await inReach(t, '.vocab-wrap .vr-go'), 'its first word in reach');
  t.eq(await t.small('.vocab-wrap'), [], 'every control of it a finger\'s size');
  await t.press('.vocab-wrap .vocab-test');
  t.eq(await t.small('.vocab-wrap'), [], 'and «show the meaning» too, under Test myself');
  await t.press('.vocab-wrap .vocab-test');
  await go(t, 3);
  t.eq([...await lit(t), await t.count(LIST)], [[3], true, 0], 'a word tapped takes the sheet down and shows its place, lit');
  await t.see(() => ParsehVocabReader.panel.open());
  await t.settle();
  const url = t.page.url();
  await t.page.evaluate(() => history.back());
  await t.settle();
  t.eq([await t.count(LIST), t.page.url()], [0, url], 'the back gesture closes it and the page stays');
  await t.resize(320, 640);
  await t.see(() => ParsehVocabReader.panel.open());
  await t.settle();
  await t.see(() => document.querySelector('.vocab-wrap .vr-go').scrollIntoView({block: 'nearest'}));
  await t.settle();
  t.eq([(await t.box(LIST)).right <= 320, await t.see(() => { const p = document.querySelector('.vocab-panel'); return p.scrollWidth - p.clientWidth <= 1; }), await inReach(t, '.vocab-wrap .vr-go')], [true, true, true], '320px: nothing in it runs sideways, its first word in reach');
});
page('vocabulary: a video on a phone', at('vocab/video', 'mobile'), async t => {
  await gear(t, 'watching');
  await t.press(row('vocab') + ' button');
  t.eq([await t.count('.vocab-wrap.lp-sheet:not([hidden])'), (await rows(t)).length], [1, 5], 'the gear\'s «Vocabulary» opens the sheet with its five words');
  await go(t, 2);
  t.eq([(await clip(t)).at[0], await t.count(LIST)], [1, 0], 'a word tapped takes it down and lights its caption');
});

/* ---------------- an answer that comes after the list has drawn itself again: every answer in the test's hands */
page('vocabulary: what Parseh chose, answered late', at('vocab/book'), async t => {
  await t.see(() => {
    const held = () => { let go; const p = new Promise(r => { go = r; }); return {p, go}; };
    window.__t = {sounds: held(), asked: [], at: [], went: []};
    window.ParsehChoice = {block: cs => { const d = document.createElement('div'); d.className = 'vr-pchoice'; d.textContent = 'chose ' + cs[0].written; return d; }};
    __t.panel = ParsehVocab.panel({kind: 'book', lang: LANG, scopes: [{id: 'all', label: 'all'}, {id: 'far', label: 'far'}], scope: () => 'all',
      chunks: s => [{at: {s: s === 'far' ? 7 : 0, j: 0}, voc: '\\dw{سلام}{} hello; \\dw{کتاب}{} book; \\dw{آب}{} water', text: 'سلام کتاب آب', tr: ''}],
      goTo: at => { __t.went.push(at.s); }, sounds: () => __t.sounds.p, choose: at => { const h = held(); __t.asked.push(h); __t.at.push(at.s); return h.p; }});
    __t.panel.open();
  });
  await t.settle();
  t.eq(await t.see(() => __t.panel.words().map(w => w.rom || '')), ['', '', ''], 'three words whose line gives no sound');
  const row = n => t.see(n => { const li = document.querySelectorAll('.vocab-wrap .vr')[n], b = li.querySelector('.vr-pch'); return [b ? (b.disabled ? 'asked' : 'ready') : 'none', ...[...li.querySelectorAll('.vr-pchnone, .vr-pchoice')].map(e => e.textContent)]; }, n);
  const press = async n => { await t.see(n => { document.querySelectorAll('[data-ask]').forEach(e => e.removeAttribute('data-ask')); document.querySelectorAll('.vocab-wrap .vr')[n].querySelector('.vr-pch').setAttribute('data-ask', ''); }, n); await t.press('[data-ask]'); };
  const answer = async (k, a, why) => { await t.see(([k, a, why]) => { __t.asked[k].go(why ? Object.assign([], {why}) : a); }, [k, a, why]); await t.settle(); };
  await press(0);
  t.eq(await row(0), ['asked'], 'pressed: the button says its sentence is being read');
  await answer(0, null, 'No computer is paired with this device.');
  t.eq(await row(0), ['ready', 'No computer is paired with this device.'], 'nobody to ask: why, in the row, and the button is there again');
  await press(0);
  await answer(1, null, 'Desk does not answer.');
  t.eq(await row(0), ['ready', 'Desk does not answer.'], 'asked again: one line, the last answer');
  await press(1); await press(2);
  const second = await t.see(() => { const w = __t.panel.words(); __t.sounds.go(Object.fromEntries(w.map(x => [x.word, {sound: 'sedā', source: 'the dictionary'}]))); return w[1].word; });
  await t.settle();
  t.eq(await t.count('.vocab-wrap .vr-looked'), 3, 'the sounds come, and the list is drawn again with them');
  t.eq([await row(1), await row(2)], [['asked'], ['asked']], 'the rows asked are still asked, and not to be pressed twice');
  await answer(2, [{written: second}]);
  await answer(3, [{written: 'دیگر'}]);
  t.eq([await row(1), await row(2)], [['none', 'chose ' + second], ['none', 'Parseh has nothing of its own to say about this word there.']], 'an answer after that stands in its row');
  await tool(t, 'A–Z'); await tool(t, 'As they come');
  t.eq([(await row(0)).length, (await row(1)).length, (await row(2)).length], [2, 2, 2], 'put in another order and back, every answer is still there, once');
  await t.see(() => { for (const b of document.querySelectorAll('.vocab-wrap .vr button')) b.__was = true; });
  await pressed(t, '.vocab-wrap .vocab-scope .lp-sc', 'far');
  const kept = await t.see(() => { const li = document.querySelector('.vocab-wrap .vr'); return [li.querySelector('.vr-go').__was, li.querySelector('.vr-pch').__was]; });
  await press(0); await go(t, 1);
  t.eq([kept, await t.see(() => [__t.at.pop(), __t.went.pop()])], [[true, true], [7, 7]], 'a button kept from before acts on the word as it is now');
});

/* ---------------- the two readers of a line, over lines nobody chose */
page('vocabulary: the page and the computer read a line alike', at('vocab/two readers'), async t => {
  const same = lines => t.see(([lines, langs]) => {
    const V = ParsehVocline, J = JSON.stringify, out = {n: lines.length, read: [], entries: [], plain: [], langs: new Set()};
    for (const x of lines) {
      const L = langs[x.lang], r = {macro: V.isMacro(x.voc)};
      try { Object.assign(r, {runs: V.parse(x.voc, L), html: V.render(x.voc, L), text: V.flatten(x.voc, L)}); } catch (e) { r.error = e.code; }
      let e; try { e = {entries: V.entries(x.voc, L)}; } catch (y) { e = {error: y.code}; }
      const p = x.plain && V.plainEntries(x.voc, L, x.text, x.tr);
      const order = o => J(o, (_k, v) => v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort()) : v);
      if (order(r) !== order(x.read)) out.read.push([x.lang, x.voc, r, x.read]);
      if (order(e) !== order(x.entries)) out.entries.push([x.lang, x.voc, e, x.entries]);
      if (x.plain && order(p) !== order(x.plain)) out.plain.push([x.lang, x.voc, p, x.plain]);
      if ((e.entries || []).length || (p || []).length) out.langs.add(x.lang);
    }
    for (const k of ['read', 'entries', 'plain']) out[k] = out[k].slice(0, 2);
    out.langs = [...out.langs].sort();
    return out;
  }, [lines, t.notes.langs]);
  const real = await same(t.notes.real), odd = await same(t.notes.odd);
  t.eq(real.langs, Object.keys(t.notes.langs).sort(), 'the books and videos have lines with words in every language');
  t.eq(real.read, [], 'every line of the books and videos is drawn alike');
  t.eq(real.entries, [], 'and cut into the same words');
  t.eq(real.plain, [], 'and so is every plain one');
  t.eq(odd.read, [], 'two and a half thousand odd lines are drawn alike, or refused for the same reason');
  t.eq(odd.entries, [], 'and cut alike');
});

/* ---------------- a chunk nobody glossed, asked of the dictionary: an entry of several words first (lookup.in_context) */
for (const [what, scene, forms] of [['a book', 'vocab/app/compound book', APP_FORMS], ['a video', 'vocab/app/compound video', APP_FORMS]]) for (const form of forms)
  page(`a compound in the reader's cloud, ${what}, ${form}`, at(scene, form), async t => {
    if (what === 'a book') await t.see(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
    else await t.see(() => { const b = document.querySelector('#dictmode'); if (!b.classList.contains('on')) b.click(); });
    await t.settle();
    await t.press(what === 'a book' ? '.p1 [data-c="0"]' : '.seg[data-i="0"] .w[data-j="0"]');
    // on a phone the entry is read in the dictionary's sheet, reached from the cloud's own "dictionary"
    if (!await t.shown('.ddict .dhead2') && await t.shown('.mkdict')) await t.press('.mkdict');
    t.eq(await t.see(() => { const d = [...document.querySelectorAll('.ddict')].find(e => e.getClientRects().length); return d && [...d.children].map(x => ['dcpd', 'dalone', 'dw'].find(c => x.classList.contains(c))).filter(Boolean); }),
      ['dcpd', 'dalone', ...(what === 'a book' ? ['dw', 'dw', 'dw'] : ['dw', 'dw'])], `${form}: ${what}: the entry of two words first, once, then each word alone`);
    t.ok(await t.see(() => { const r = [...document.querySelectorAll('.ddict')].find(e => e.getClientRects().length).getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1; }), `${form}: ${what}: the entry inside the screen`);
  });
