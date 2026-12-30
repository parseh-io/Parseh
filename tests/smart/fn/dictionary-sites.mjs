// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT THE PARSEH LINK EXTENSION READS OF A DICTIONARY'S PAGE (extensions/parseh-link/sites.js): the one site it knows and the
   address of a word there, which page is the one asked, and what is taken from it -- on pages written in the structure of
   Dehkhoda's (tests/fixtures/dehkhoda/, invented content), parsed by linkedom; no request to the site is made. */
import { parseHTML } from 'npm:linkedom@0.18.13';
import { fn, script } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

const {ParsehLinkSites: S} = script('extensions/parseh-link/sites.js');
const WORD = 'نوا', D = 'dehkhoda', AT = 'https://dehkhoda.ut.ac.ir', doc = html => parseHTML(html).document;
const read = (name, word = WORD) => S.capture(doc(Deno.readTextFileSync(`${ROOT}/tests/fixtures/dehkhoda/${name}.html`).replaceAll('{{WORD}}', word)), D);
const marks = s => (s.match(/\|\|/g) || []).length, copy = x => JSON.parse(JSON.stringify(x)), u = S.address(D, WORD);
const block = (k, n) => ({key: String(k), dictionary: 'd', headword: WORD, pron: '', source: '', pos: '', body: 'ب'.repeat(n)});
const answer = blocks => S.answer(D, WORD, u, 'entry', {summary: null, blocks});

fn('sites: the one site, and the address of a word there', t => {
  t.eq(S.SITES.map(s => [s.key, s.origin, s.match]), [[D, AT, AT + '/*']], 'one site: others are the owner\'s to allow');
  t.eq(['container', 'entry', 'none', 'fields', 'body', 'keyAttr'].filter(k => !(k in S.site(D))), [], 'its row says how its pages are read');
  t.eq(['wiktionary', '', undefined].map(k => S.site(k)), [null, null, null], 'no other site');
  t.eq([S.address(D, 'کتاب'), S.address(D, '  کتاب ')], Array(2).fill(AT + '/en/dictionary/' + encodeURIComponent('کتاب')), 'a word\'s address, the word trimmed');
  t.eq([S.address(D, 'دست زدن'), S.address(D, '../../en/page/1')], [AT + '/en/dictionary/%D8%AF%D8%B3%D8%AA%20%D8%B2%D8%AF%D9%86', AT + '/en/dictionary/..%2F..%2Fen%2Fpage%2F1'], 'a word of two parts; a slash that cannot leave the word\'s page');
  t.eq(['', '   ', 'x'.repeat(65), 'a\nb', 'a\u0000b', 42, null, {}, ['کتاب']].filter(w => S.address(D, w) !== null), [], 'what is no word has no address');
  t.eq(S.address('other', 'کتاب'), null, 'nor has a word on another site');
  t.eq(['w-1.a:b_C', 'a b', 'x'.repeat(65), 7].map(i => S.validId(i)), ['w-1.a:b_C', null, null, null], 'the name of a request: 64 plain characters at most');
});
fn('sites: is it the site, is it the page asked', t => {
  const asked = S.address(D, 'کتاب');
  t.eq(S.siteOf(asked), D, 'the word\'s page is the site\'s');
  t.eq(['http://dehkhoda.ut.ac.ir/en/dictionary/x', AT + '.example.com/x', 'https://www.dehkhoda.ut.ac.ir/x', 'https://ut.ac.ir/x', 'https://www.youtube.com/watch?v=x', 'nonsense'].filter(x => S.siteOf(x) !== null), [], 'no other address is');
  t.eq([asked, asked + '?x=1#top', asked.replace('%DA%A9', '%da%a9')].filter(x => !S.sameAsked(x, asked)), [], 'the page asked, whatever the site adds to its address or however it writes it');
  t.eq([S.address(D, 'شیر'), AT + '/en/dictionary/detail/' + encodeURIComponent('کتاب'), AT + '/en'].filter(x => S.sameAsked(x, asked)), [], 'another word\'s, a detail page and the home page are not');
});
fn('sites: a page with one entry', t => {
  const r = read('entry'), [b] = r.content.blocks;
  t.eq([r.state, r.content.blocks.length, Object.keys(b)], ['entry', 1, ['key', 'dictionary', 'headword', 'pron', 'source', 'pos', 'body']], 'one entry, in the shape that Parseh takes');
  t.eq([b.key, b.headword, b.pron, b.pos, b.dictionary, b.source], ['700001', WORD, '[بَ لو]', 'اِ', 'لغت‌نامۀ آزمون', 'لغت‌نامه آزمون'], 'its key, word, sound and part of speech, which dictionary and its source');
  t.has(b.body, /^\[ بَ لو \] \(اِ\) میوه‌ای ساختگی/, 'its body from its first words'); t.has(b.body, /گیاهی که آن میوه را دهد\. \(یادداشت آزمون\)\.$/, 'to its last');
  t.eq([marks(b.body), b.body.includes('. (فرهنگ ساختگی). || گیاهی')], [1, true], 'the site\'s own || where it stands');
  t.eq([r.content.summary.shown, r.content.summary.total], [1, 1], 'how many of how many');
  t.has(r.text, 'میوه‌ای ساختگی', 'the text of the entries is there'); t.has(r.text, 'Showing 1-1 of 1', 'with the site\'s own count');
  t.eq(['Footer', 'Courses', 'منوی دسترسی', 'Stand-in dictionary', 'Home', 'Definition of'].filter(x => (r.text + JSON.stringify(r.content)).includes(x)), [], 'and nothing of the page around them');
});
fn('sites: several entries, and a long one', t => {
  const r = read('several'), b = r.content.blocks;
  t.eq([r.state, b.map(x => x.key), b.map(x => x.pron)], ['entry', ['700002', '700003', '700004'], ['[نَ وا]', '[نِ وا]', '[نُ وّا]']], 'three words of one spelling, each with its key and its sound');
  t.eq([marks(b[1].body), b[1].body.includes('...')], [2, false], 'a text that the page hides behind "more" is read whole');
  t.eq([r.content.summary.shown, r.content.summary.total], [3, 3], 'three of three');
  const l = read('long', 'گزاردن'), body = l.content.blocks[0].body;
  t.eq([l.state, marks(body)], ['entry', 12], 'a long one has all its thirteen senses'); t.has(body, 'باد آمد و برگ زرد بگذشت', 'its verses'); t.has(body, /\(کتاب آزمون ص 12\)\.$/, 'and its sources');
  t.lacks(body, /^\s|\s$|\s\s/, 'its spaces made plain');
});
fn('sites: no entry, a check, a page still loading', t => {
  const none = read('none', 'قژمپل'); t.eq([none.state, none.content], ['absent', null], '"No results found.": the word is not there');
  const wait = [read('challenge'), ...['<html><body></body></html>', '<html><body><div class="words-container"><div class="list-view"></div></div></body></html>', '<html><body><p>No results found.</p></body></html>'].map(h => S.capture(doc(h), D))];
  t.eq(wait.map(r => [r.state, !!r.content]), Array(4).fill(['wait', false]), 'a check, an empty page, an empty list, and those words outside the list: nothing is read yet');
  t.eq(S.capture(doc('<html><body></body></html>'), 'other').state, 'wait', 'on a site it does not know nothing is read');
});
fn('sites: what is handed to Parseh', t => {
  const r = read('several'), cap = S.answer(D, WORD, u, r.state, r.content), odd = 'قژمپل';
  t.eq(copy(cap), {state: 'entry', source: D, word: WORD, url: u, content: copy(r.content)}, 'which word, from which address, and what was read');
  t.eq(S.answer(D, odd, S.address(D, odd), 'absent', null), {state: 'absent', source: D, word: odd, url: S.address(D, odd), content: null}, 'a word that is not there: no content');
  t.eq([S.answer(D, WORD, 'https://example.com/en/dictionary/x', 'entry', r.content), S.answer(D, '', u, 'entry', r.content), S.answer(D, WORD, u, 'wait', null), S.answer('other', WORD, u, 'entry', r.content)], [null, null, null, null], 'from another address, of no word, with no answer or of another site: nothing');
  const dirty = copy(cap); Object.assign(dirty.content.blocks[0], {html: '<a href="x">x</a>', body: 7}); dirty.extra = 'x'; dirty.content.more = 1;
  const clean = S.cleanCapture(dirty);
  t.eq([clean.content.blocks[0].body, 'html' in clean.content.blocks[0], 'extra' in clean, 'more' in clean.content], ['', false, false, false], 'made again field by field: whatever else is in it is left out');
  for (const name of ['entry', 'several', 'long']) { const x = read(name); t.lacks(JSON.stringify([S.answer(D, WORD, u, x.state, x.content), x.text]), /href|<[a-z]|\/en\/page|cookie|secret/i, name + ': no link, no markup, no cookie'); }
});
fn('sites: how much at most', t => {
  const big = {summary: {shown: 3, total: 3}, blocks: [0, 1, 2].map(k => block(k, 90000))}, cap = S.answer(D, WORD, u, 'entry', big), size = JSON.stringify(cap).length;
  t.eq(S.MAX_CAPTURE, 200000, 'two hundred thousand characters'); t.ok(size < 200000, 'it is under them', size);
  t.eq([cap.state, cap.content.blocks.map(b => b.body.length), cap.truncated, cap.content.summary], ['entry', [90000, 90000], {kept: 2, of: 3}, {shown: 3, total: 3}], 'whole entries only: the third is left out, and it says so, beside the site\'s own count');
  t.lacks(JSON.stringify(cap), '…', 'none is cut short');
  t.eq('truncated' in answer([block(0, 10)]), false, 'with nothing left out it says nothing');
  const mid = answer([block(0, 10), block(1, 250000), block(2, 10)]); t.eq([mid.content.blocks.length, mid.truncated], [1, {kept: 1, of: 3}], 'one too long ends the list there');
  t.eq(answer([block(0, 250000)]), {state: 'unreadable', source: D, word: WORD, url: u, content: null}, 'the first too long: it cannot be read, and nothing is cut');
  const across = S.cleanCapture(copy(cap)); t.eq([across.truncated, across.content.blocks.length], [{kept: 2, of: 3}, 2], 'handed on, it still says so');
  t.eq('truncated' in S.cleanCapture({state: 'entry', source: D, word: WORD, url: u, truncated: {kept: 9, of: 2}, content: {summary: null, blocks: [block(0, 10)]}}), false, 'a count that does not add up is not believed');
  t.eq(S.cleanCapture({state: 'unreadable', source: D, word: WORD, url: u, content: {blocks: [block(0, 1)]}}).content, null, 'one that cannot be read has no content');
  const many = S.capture(doc('<html><body><div class="words-container"><div class="list-view">' + Array.from({length: 105}, (_, i) => `<div data-key="${i}"><div class="word-wrapper"><span class="word">${WORD}</span><div class="definitions"><div class="short-text"><p>معنی ${i}</p></div></div></div></div>`).join('') + '</div></div></body></html>'), D);
  const hundred = S.answer(D, WORD, u, many.state, many.content, many.found); t.eq([many.found, hundred.content.blocks.length, hundred.truncated], [105, 100, {kept: 100, of: 105}], 'a page of 105 entries: the first hundred, and it says so');
});
