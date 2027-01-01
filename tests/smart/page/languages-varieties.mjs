// SPDX-License-Identifier: GPL-3.0-or-later
/* A TEXT IN A DIALECT (docs/languages.md, varieties), wherever it is said and wherever it is seen: chosen in the dictionary of a
   book's and a video's cloud, where the words, their sounds and the translated sentences are then the dialect's; on a page
   of the studio, a deck, a new video and a new book; on every card; in Settings.  Scenes: scenes/languages-varieties.py. */
import { page } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
/* global setHover, DICT, dictSwitch, dictBtn, openChunk, sideShow, closeChunk */

const FIVE = ['Modern Standard Arabic', 'Egyptian Arabic', 'Levantine Arabic', 'Gulf Arabic', 'Moroccan Arabic'];
const O = {scene: 'languages-varieties', refusals: [...PLAYER.refusals, /\/mt\/[^/]+\/meta\.json$/, /film\/wave$/], storage: PLAYER.storage};
const options = (t, sel) => t.see(s => [...document.querySelectorAll(s + ' option')].map(o => o.textContent), sel), value = (t, sel) => t.see(s => document.querySelector(s).value, sel);
const MENU = '#cloud .ddict .dvariety select';

/* the cards of a word in the open cloud: [the entry, its sound, its note] */
const cards = (t, word) => t.see(w => { const d = [...document.querySelectorAll('#cloud .ddict .dw')].find(d => d.querySelector('.dwd').firstChild.textContent.trim() === w), x = (h, s) => (h.querySelector(s) || {textContent: ''}).textContent.trim();
  return d && [...d.querySelectorAll(':scope > .dhit')].map(h => [x(h, '.dhead2').split(' ')[0], x(h, '.dhead2').split(' ').slice(1).join(' '), x(h, '.dnote')]); }, word);
/* the translated sentences: what is said of them, and each one's translation and why it is there */
const pairs = t => t.see(() => { const b = document.querySelector('#cloud .dpairs'), x = (h, s) => (h.querySelector(s) || {textContent: ''}).textContent; return b && [x(b, '.dpvar'), ...[...b.querySelectorAll('.dpair')].map(p => x(p, '.pdst').split(':')[0] + ' | ' + x(p, '.pwhy'))]; });
const say = async (t, v) => { await t.over(MENU); await t.choose(MENU, v); t.has(await t.text('#cloud .dvariety'), 'saved', `${v || 'the standard'} chosen: it says that it is kept`); };

const SURFACES = {
  book: {open: async t => { await t.open(t.notes.reader); await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle(); },
    point: async (t, k) => { await t.page.mouse.move(1, 1); await t.settle(); await t.over(`.p1 [data-c="${k}"]`); },
    sources: async t => { await t.see(() => { openChunk(1, document.querySelector('.row[data-c="1"]')); sideShow(true); }); await t.settle(); }, column: '#chsrcbody', shut: async t => { await t.see(() => { sideShow(false); closeChunk(); }); await t.settle(); }},
  video: {open: async t => { await film(t); await t.open(t.notes.film); if (!await t.count('#dictmode.on')) await t.press('#dictmode'); },
    point: async (t, k) => { await t.page.mouse.move(1, 1); await t.settle(); const at = await t.see(k => { const l = [...document.querySelectorAll('#segs .seg')], e = l[l.length - 2 + k]; e.scrollIntoView({block: 'center'}); scrollBy(0, -150); return `#segs .seg[data-i="${e.dataset.i}"] .fa .w[data-j="0"]`; }, k); await t.settle(); const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle(); },
    sources: async t => { await t.press('#cloud .mkedit'); if (!await t.count('#cloud .esrc.on')) await t.press('#cloud .esrc'); }, column: '#cloud .esrcbody', shut: t => t.press('#cloud .ecancel')},
};
for (const [what, S] of Object.entries(SURFACES))
  page(`varieties: said in the cloud of a ${what}`, O, async t => {
    const standard = async when => {
      t.eq([await cards(t, 'دلوقتي'), await cards(t, 'هيكتب')], [[], []], when + ': the Egyptian words are not found');
      t.eq([(await cards(t, 'قلب')).map(c => c[1]), (await cards(t, 'كتابا')).map(c => c[1])], [['qalb'], ['kitāban']], when + ': the others sound as standard Arabic does');
      t.eq(await pairs(t), ['', 'STANDARD | shares هيكتب'], when + ': the translated sentences are standard Arabic\'s, and nothing is said of it');
    };
    await S.open(t); await S.point(t, 0);
    t.eq([await value(t, MENU), await options(t, MENU)], ['', FIVE], 'the text is in standard Arabic until somebody says otherwise');
    await standard('at first');
    await say(t, 'egy');
    t.eq((await t.later('the files'))[what], 'egy', 'and it is in its file');
    await S.point(t, 1);
    t.eq(await value(t, MENU), 'egy', 'the next phrase is in Egyptian');
    const [[head, , note]] = await cards(t, 'دلوقتي'); t.eq(head, 'دلوقتي', 'a word of Egyptian is found'); t.has(note, 'Egyptian Arabic', 'and the entry says whose it is');
    t.eq((await cards(t, 'هيكتب'))[0][0], 'كتب', 'a verb with Egyptian\'s future is found under its verb');
    t.eq([(await cards(t, 'قلب')).map(c => c[1]), (await cards(t, 'كتابا')).map(c => c[1])], [['ʾalb'], ['kitāb']], 'standard Arabic\'s entries sound as in Cairo, without their case endings');
    t.eq(await pairs(t), ['', 'EGYPTIAN | Egyptian Arabic · shares دلوقتي', 'STANDARD | Modern Standard Arabic · shares هيكتب'], 'Egyptian\'s sentences come first, then standard Arabic\'s, each named');
    await S.sources(t);
    t.eq(await t.texts(S.column + ' .spfrom'), ['Egyptian Arabic', 'Modern Standard Arabic'], 'and so in the editor\'s sources');
    await S.shut(t);
    await S.point(t, 0); await say(t, 'lev'); await S.point(t, 1);
    t.eq(await pairs(t), ['no sentences translated from Levantine Arabic here yet: Settings → Reading help gets Tatoeba’s 321 — the sentences here are Modern Standard Arabic’s', 'STANDARD | Modern Standard Arabic · shares هيكتب'], 'Levantine\'s sentences are not here: it says where they are got');
    await S.point(t, 0); await say(t, 'gulf'); await S.point(t, 1);
    const few = 'no translated sentences for Gulf Arabic yet: Tatoeba has only 81 translated into English, too few to offer — the sentences here are Modern Standard Arabic’s';
    t.eq((await pairs(t))[0], few, 'Gulf\'s are too few: it says so');
    await S.sources(t); t.has(await t.text(S.column + ' .spvar'), 'no translated sentences for Gulf Arabic yet', 'and so do the editor\'s sources'); await S.shut(t);
    await S.point(t, 0); await say(t, ''); await S.point(t, 1);
    await standard('standard Arabic again');
    t.eq((await t.later('the files'))[what], null, 'and nothing of it is left in the file');
  });
page('varieties: a language that has none', O, async t => {
  await t.open(t.notes.italian); await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle(); await t.over('.p1 [data-c="0"]');
  t.eq([await t.count('#cloud .ddict .dw') > 0, await t.count(MENU), t.asked.filter(a => /variety$/.test(a.path)).length], [true, 0, 0], 'an Italian book\'s cloud asks nothing of varieties');
});

page('varieties: a page of the studio', O, async t => {
  const at = '/studio/doc/' + t.notes.doc;
  await t.open(at);
  t.eq([await t.shown('#variety-edit'), await options(t, '#doc-variety'), await value(t, '#doc-variety')], [true, FIVE, ''], 'its information asks which Arabic it is; at first, standard');
  await t.choose('#doc-variety', 'egy');
  t.has(await t.text('#variety-said'), 'saved', 'Egyptian: kept');
  const f = await t.later('the files'); t.eq([f.doc.slice(-2), f.meta], [['target: ar', 'variety: egy'], 'egy'], 'in the page\'s own first lines, and in what the library knows of it');
  await t.reload(); t.eq(await value(t, '#doc-variety'), 'egy', 'opened again, it says so');
  await t.open('/studio/'); t.eq(await t.text(`.card[data-id="${t.notes.doc}"] .badge.variety`), 'Egyptian Arabic', 'and so does its card');
  await t.open(at + '/edit'); const text = await value(t, '#src'); t.has(text, 'variety: egy', 'it is there to be edited');
  const ask = await t.post('/studio/api/exercise-prompt', {markdown: text});
  t.has(ask.prompt, 'This text is in Egyptian Arabic', 'an assistant asked for exercises is told'); t.has(ask.skill.text.split('\n')[0], '· variety: Egyptian Arabic (egy)', 'and so is the one with the skill');
  await t.open(at); await t.choose('#doc-variety', ''); t.lacks((await t.later('the files')).doc.join('\n'), 'variety', 'standard again: the line is gone');
});
page('varieties: the studio\'s request for a document', O, async t => {
  await t.open('/studio/prompt'); await t.choose('#prompt-target', 'ar');
  t.eq([await t.shown('#prompt-variety'), await options(t, '#prompt-variety')], [true, FIVE], 'about Arabic: which one is asked');
  await t.choose('#prompt-variety', 'lev');
  const p = await value(t, '#prompt-text'); t.has(p, 'This text is in Levantine Arabic', 'the request names it'); t.has(p, '`variety: lev`', 'and has it written in the document');
  await t.choose('#prompt-target', 'it');
  const q = await value(t, '#prompt-text'); t.eq(await t.shown('#prompt-variety'), false, 'about Italian: nothing is asked'); t.has(q, 'Italian', 'the request is about it'); t.lacks(q, 'This text is in', 'and of no variety');
});
page('varieties: a deck of exercises', O, async t => {
  const d = t.notes.deck; t.eq(d.variety, '', 'a new deck is in standard Arabic');
  await t.open(`/exercises/deck/${d.folder}/${d.slug}`); t.eq([await t.shown('#deck-variety'), await options(t, '#deck-variety')], [true, FIVE], 'its head asks which');
  await t.choose('#deck-variety', 'gulf'); t.eq((await t.later('the files')).deck, 'gulf', 'Gulf: kept');
  await t.reload(); t.eq(await value(t, '#deck-variety'), 'gulf', 'opened again, it says so');
  await t.open('/exercises/'); t.eq(await t.text('.dk-card .badge.variety'), 'Gulf Arabic', 'and so does its card');
});
page('varieties: the cards of a book and of a video', O, async t => {
  t.eq((await t.post(t.notes.reader + '__variety', {variety: 'mor'})).variety, 'mor', 'the book said to be in Moroccan');
  t.eq((await t.post('/youtube/api/variety', {video: 'aR5nJ3xW7yZ', variety: 'lev'})).variety, 'lev', 'and the video in Levantine');
  const said = async (path, v) => { await t.open(path); return t.text(`[data-variety="${v}"]`); }, link = sel => t.see(s => new URL(document.querySelector(s).href).pathname, sel);
  t.eq([await said('/books/', 'mor'), await said('/m/books/', 'mor')], ['Moroccan Arabic', 'Moroccan Arabic'], 'the book\'s card, on a computer and on a phone');
  t.eq(await said('/youtube/', 'lev'), 'Levantine Arabic', 'the channel\'s card'); t.eq(await said(await link('a.chan'), 'lev'), 'Levantine Arabic', 'the video\'s, on the channel\'s page');
  await t.open('/m/videos/'); t.eq(await said(await link('a[href^="/m/videos/"][href$="/"]:not([href="/m/videos/"])'), 'lev'), 'Levantine Arabic', 'and on a phone\'s');
});
page('varieties: a video to be added', O, async t => {
  await t.open('/youtube/add/?src=yt&by=empty'); await t.choose('#lang', 'ar');
  t.eq([await t.shown('#variety'), await t.shown('#tracknote')], [true, false], 'in Arabic: which one is asked; for standard Arabic there is nothing to say of its captions');
  await t.choose('#variety', 'egy'); const n = await t.text('#tracknote'); t.eq(await t.shown('#tracknote'), true, 'for Egyptian there is');
  t.has(n, 'Egyptian Arabic track (arz)', 'which captions to take'); t.has(n, 'Arabic’s otherwise', 'and which where there are none');
  await t.choose('#lang', 'it'); t.eq([await t.shown('#variety'), await t.shown('#tracknote')], [false, false], 'in Italian: neither');
});
page('varieties: a book made from its text', O, async t => {
  await t.open('/books/add/'); await t.press('#paths .path[data-path="new"]'); await t.choose('#lang', 'ar'); t.eq(await t.shown('#variety'), true, 'in Arabic: which one is asked'); await t.choose('#variety', 'mor');
  const i = await t.post('/books/__making/instructions', {book: {lang: 'ar', gloss: 'en', title: 'كتاب', title_latin: 'Ktab', variety: await value(t, '#variety'), original: 'a.txt'}});
  t.has(i.text, 'This text is in Moroccan Arabic', 'the instructions to the assistant that makes it say so'); t.has(i.skill.text.split('\n')[0], '· variety: Moroccan Arabic (mor)', 'and so does the request with the skill');
});
page('varieties: in Settings, Languages', O, async t => {
  await t.open('/settings/languages/'); const ar = 'details.lang[data-code="ar"]'; await t.press(ar + ' > summary');
  const v = await t.see(a => [...document.querySelectorAll(a + ' details.var')].map(d => ({name: d.querySelector('.nm').textContent, rows: Object.fromEntries([...d.querySelectorAll('.feats li')].map(li => [li.dataset.feature, li.className]))})), ar);
  t.eq(v.map(x => x.name), FIVE.slice(1), 'each has a row under Arabic'); t.eq(v.map(x => x.rows.dictionary), ['have', 'optional', 'optional', 'optional'], 'the dictionary of Egyptian is here, the others\' can be got');
  t.eq(v.map(x => x.rows['lookup-rules']), ['have', 'have', 'have', 'have'], 'and each has its own rules for finding a word'); t.eq(await t.count('details.lang[data-code="it"] details.var'), 0, 'Italian has none');
  await t.press(ar + ' details.var[data-variety="egy"] > summary'); t.eq(await t.shown(ar + ' details.var[data-variety="egy"] li[data-feature="captions"]'), true, 'Egyptian\'s opened'); t.has(await t.text(ar + ' details.var[data-variety="egy"] li[data-feature="captions"]'), 'arz', 'with the name of its captions');
});
page('varieties: in Settings, Reading help', O, async t => {
  await t.open('/settings/reading-help/'); const row = k => `[data-row="corpus:ar.${k}-en"]`; if (!await t.shown(row('egy'))) await t.press('[data-open="ar"]');
  const says = async k => (await t.text(row(k)) || '').replace(/\s+/g, ' '), [egy, lev, gulf, mor] = [await says('egy'), await says('lev'), await says('gulf'), await says('mor')];
  t.has(egy, 'Sentences people translated · Egyptian Arabic', 'the translated sentences of Egyptian have a row'); t.has(egy, 'Installed', 'they are here'); t.has(egy, '5 sentence pairs', 'and how many');
  t.has(lev, 'Get it', 'Levantine\'s can be got'); t.has(lev, /\d+ MB to download/, 'and it says how much that is');
  t.has(gulf, /Too few yet.*only 81 sentences in Gulf Arabic|only 81 sentences in Gulf Arabic.*Too few yet/, 'Gulf\'s are too few'); t.has(mor, 'only 76', 'and so are Moroccan\'s'); t.lacks(gulf + mor, 'Get it', 'with no button for either');
});
