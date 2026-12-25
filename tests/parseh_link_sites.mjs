// SPDX-License-Identifier: GPL-3.0-or-later
// THE PARSEH LINK EXTENSION'S DICTIONARY TABLE AND ITS READING (extensions/parseh-link/sites.js, a0.8.7),
// without a browser: the capture runs on stand-in pages written for this test in the structure of the
// dictionary's own pages (tests/fixtures/dehkhoda/, invented content), parsed by linkedom.
//   deno run --cached-only --allow-read tests/parseh_link_sites.mjs
// Held:
//   a) the table: one row, Dehkhoda's; the address of a word is built from the row and nothing else;
//   b) only the site's own https pages are the site; the page asked is told from any other page of it;
//   c) an entry page gives each entry's key, headword, sound, part of speech and body (the long text where
//      the page hides one behind "more", unsplit, the site's || kept), the summary, and the container's text
//      -- and nothing outside the container;
//   d) "No results found." is "absent"; a check page, or a page still loading, gives nothing;
//   e) the capture the door posts is the seam's one shape (docs/dictionary.md "Dehkhoda: the seam"), rebuilt
//      field by field, under 200,000 characters of whole blocks only (the ones left out said as
//      truncated {kept, of}; a first block over the limit is "unreadable"), and holds no link, no markup and
//      no cookie.
import {parseHTML} from 'npm:linkedom@0.18.13';

const root = new URL('..', import.meta.url);
await import(new URL('extensions/parseh-link/sites.js', root).href);
const S = globalThis.ParsehLinkSites;
let passed = 0;
const assert = (v, m) => { if (!v) throw new Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const WORD = 'نوا';
const page = async (name, word = WORD) => {
  const html = (await Deno.readTextFile(new URL(`tests/fixtures/dehkhoda/${name}.html`, root))).replaceAll('{{WORD}}', word);
  return parseHTML(html).document;
};

console.log('a) the table');
assert(S && Array.isArray(S.SITES), 'sites.js defines ParsehLinkSites.SITES');
assert(S.SITES.length === 1 && S.SITES[0].key === 'dehkhoda', 'one row, Dehkhoda\'s: other sites are the owner\'s to allow');
const row = S.site('dehkhoda');
assert(row.origin === 'https://dehkhoda.ut.ac.ir' && row.match === 'https://dehkhoda.ut.ac.ir/*', 'its origin and match');
for (const k of ['container', 'entry', 'none', 'fields', 'body', 'keyAttr']) assert(k in row, `the row says ${k}`);
assert(S.site('wiktionary') === null && S.site('') === null && S.site(undefined) === null, 'no other site');
assert(S.address('dehkhoda', 'کتاب') === 'https://dehkhoda.ut.ac.ir/en/dictionary/' + encodeURIComponent('کتاب'),
       'a word\'s address: the row\'s, the word percent-encoded');
assert(S.address('dehkhoda', '  کتاب ') === S.address('dehkhoda', 'کتاب'), 'the word trimmed');
assert(S.address('dehkhoda', 'دست زدن').endsWith('/%D8%AF%D8%B3%D8%AA%20%D8%B2%D8%AF%D9%86'), 'a word of two parts');
assert(S.address('dehkhoda', '../../en/page/1').endsWith('/..%2F..%2Fen%2Fpage%2F1'), 'a slash cannot leave the word\'s page');
for (const bad of ['', '   ', 'x'.repeat(65), 'a\nb', 'a\u0000b', 42, null, {}, ['کتاب']])
  assert(S.address('dehkhoda', bad) === null, 'no address for ' + JSON.stringify(bad));
assert(S.address('other', 'کتاب') === null, 'no address on a site not in the table');
assert(S.validId('w-1.a:b_C') === 'w-1.a:b_C' && S.validId('a b') === null && S.validId('x'.repeat(65)) === null &&
       S.validId(7) === null, 'a request id: up to 64 of [A-Za-z0-9_.:-]');

console.log('b) the site, and the page asked');
const asked = S.address('dehkhoda', 'کتاب');
assert(S.siteOf(asked) === 'dehkhoda', 'the word\'s page is the site\'s');
for (const u of ['http://dehkhoda.ut.ac.ir/en/dictionary/x', 'https://dehkhoda.ut.ac.ir.example.com/x',
                 'https://www.dehkhoda.ut.ac.ir/x', 'https://ut.ac.ir/x', 'https://www.youtube.com/watch?v=x', 'nonsense'])
  assert(S.siteOf(u) === null, 'not the site: ' + u);
assert(S.sameAsked(asked, asked), 'the page asked is the page asked');
assert(S.sameAsked(asked + '?x=1#top', asked), 'with a query or a fragment added by the site, still the page asked');
assert(S.sameAsked(asked.replace('%DA%A9', '%da%a9'), asked), 'whatever the case of its escapes');
assert(!S.sameAsked(S.address('dehkhoda', 'شیر'), asked), 'another word\'s page is not');
assert(!S.sameAsked('https://dehkhoda.ut.ac.ir/en/dictionary/detail/' + encodeURIComponent('کتاب'), asked), 'nor a detail page');
assert(!S.sameAsked('https://dehkhoda.ut.ac.ir/en', asked), 'nor the home page');

console.log('c) an entry page');
const marks = t => (t.match(/\|\|/g) || []).length;
let r = S.capture(await page('entry'), 'dehkhoda');
assert(r.state === 'entry', 'one entry: "entry"');
let c = r.content;
assert(c.blocks.length === 1, 'one block');
let b = c.blocks[0];
assert(JSON.stringify(Object.keys(b)) === '["key","dictionary","headword","pron","source","pos","body"]',
       'a block in the seam\'s shape: ' + Object.keys(b));
assert(b.key === '700001', 'its own key (data-key)');
assert(b.headword === WORD && b.pron === '[بَ لو]' && b.pos === 'اِ', 'its headword, sound and part of speech');
assert(b.dictionary === 'لغت‌نامۀ آزمون' && b.source === 'لغت‌نامه آزمون', 'which dictionary, and its source');
assert(b.body.startsWith('[ بَ لو ] (اِ) میوه‌ای ساختگی') && b.body.endsWith('گیاهی که آن میوه را دهد. (یادداشت آزمون).'),
       'the body as the page writes it: ' + b.body);
assert(marks(b.body) === 1 && b.body.includes('. (فرهنگ ساختگی). || گیاهی'), 'unsplit, the site\'s || where it stands');
assert(c.summary && c.summary.shown === 1 && c.summary.total === 1, 'the summary: 1 of 1');
assert(r.text.includes('میوه‌ای ساختگی') && r.text.includes('Showing 1-1 of 1'), 'the container\'s text');
for (const out of ['Footer', 'Courses', 'منوی دسترسی', 'Stand-in dictionary', 'Home', 'Definition of'])
  assert(!r.text.includes(out) && !JSON.stringify(c).includes(out), 'nothing outside the container: ' + out);

r = S.capture(await page('several'), 'dehkhoda');
c = r.content;
assert(r.state === 'entry' && c.blocks.length === 3, 'three entries for one spelling: three blocks');
assert(c.blocks.map(x => x.key).join() === '700002,700003,700004', 'each with its own key');
assert(c.blocks.map(x => x.pron).join(' ') === '[نَ وا] [نِ وا] [نُ وّا]', 'and its own sound');
assert(marks(c.blocks[1].body) === 2 && !c.blocks[1].body.includes('...'), 'the second\'s long text, hidden behind "more", read whole');
assert(c.summary.shown === 3 && c.summary.total === 3, 'the summary: 3 of 3');

r = S.capture(await page('long', 'گزاردن'), 'dehkhoda');
b = r.content.blocks[0];
assert(r.state === 'entry' && marks(b.body) === 12, 'a long entry: thirteen senses, twelve marks: ' + marks(b.body));
assert(b.body.includes('باد آمد و برگ زرد بگذشت') && b.body.endsWith('(کتاب آزمون ص 12).'), 'its verses and sources kept');
assert(b.body === b.body.trim() && !/\s\s/.test(b.body), 'its spaces made plain');

console.log('d) no entry, a check, a page still loading');
r = S.capture(await page('none', 'قژمپل'), 'dehkhoda');
assert(r.state === 'absent' && r.content === null, '"No results found." is "absent", with nothing else');
r = S.capture(await page('challenge'), 'dehkhoda');
assert(r.state === 'wait' && !r.content, 'a check page gives nothing: wait');
for (const html of ['<html><body></body></html>',
                    '<html><body><div class="words-container"><div class="list-view"></div></div></body></html>',
                    '<html><body><p>No results found.</p></body></html>'])
  assert(S.capture(parseHTML(html).document, 'dehkhoda').state === 'wait', 'nothing to read yet: wait');
assert(S.capture(await page('entry'), 'other').state === 'wait', 'a site not in the table: nothing read');

console.log('e) the capture the door posts, and nothing but text');
const u = S.address('dehkhoda', WORD);
r = S.capture(await page('several'), 'dehkhoda');
let cap = S.answer('dehkhoda', WORD, u, r.state, r.content);
assert(JSON.stringify(Object.keys(cap)) === '["state","source","word","url","content"]', 'the seam\'s shape: ' + Object.keys(cap));
assert(cap.state === 'entry' && cap.source === 'dehkhoda' && cap.word === WORD && cap.url === u, 'state, source, word, address');
assert(JSON.stringify(cap.content) === JSON.stringify(r.content), 'and the content as read');
assert(JSON.stringify(S.answer('dehkhoda', 'قژمپل', S.address('dehkhoda', 'قژمپل'), 'absent', null)) ===
       JSON.stringify({state: 'absent', source: 'dehkhoda', word: 'قژمپل', url: S.address('dehkhoda', 'قژمپل'), content: null}),
       'absent: no content');
assert(S.answer('dehkhoda', WORD, 'https://example.com/en/dictionary/x', 'entry', r.content) === null, 'an address off the site: none');
assert(S.answer('dehkhoda', '', u, 'entry', r.content) === null && S.answer('dehkhoda', WORD, u, 'wait', null) === null &&
       S.answer('other', WORD, u, 'entry', r.content) === null, 'no word, no answer, no site: none');
// rebuilt across a boundary: what is not of the shape is dropped
const dirty = JSON.parse(JSON.stringify(cap));
dirty.content.blocks[0].html = '<a href="x">x</a>'; dirty.content.blocks[0].body = 7; dirty.extra = 'x'; dirty.content.more = 1;
const again = S.cleanCapture(dirty);
assert(again.content.blocks[0].body === '' && !('html' in again.content.blocks[0]) && !('extra' in again) &&
       !('more' in again.content), 'rebuilt field by field: anything else dropped');
// THE LIMIT: whole blocks only, in order, up to 200,000 characters; never cut inside a block
const blk = (k, n) => ({key: String(k), dictionary: 'd', headword: WORD, pron: '', source: '', pos: '', body: 'ب'.repeat(n)});
const big = {summary: {shown: 3, total: 3}, blocks: [blk(0, 90000), blk(1, 90000), blk(2, 90000)]};
cap = S.answer('dehkhoda', WORD, u, 'entry', big);
assert(JSON.stringify(cap).length < S.MAX_CAPTURE && S.MAX_CAPTURE === 200000, 'under 200,000 characters: ' + JSON.stringify(cap).length);
assert(cap.state === 'entry' && cap.content.blocks.length === 2 && cap.content.blocks.every(x => x.body.length === 90000),
       'the first two blocks kept whole, the third left out');
assert(JSON.stringify(cap.truncated) === '{"kept":2,"of":3}', 'and the capture says so: truncated ' + JSON.stringify(cap.truncated));
assert(JSON.stringify(cap.content.summary) === '{"shown":3,"total":3}', 'the site\'s own summary left as the site says it');
assert(!('truncated' in S.answer('dehkhoda', WORD, u, 'entry', {summary: null, blocks: [blk(0, 10)]})), 'no truncated when nothing was left out');
cap = S.answer('dehkhoda', WORD, u, 'entry', {summary: null, blocks: [blk(0, 10), blk(1, 250000), blk(2, 10)]});
assert(cap.content.blocks.length === 1 && JSON.stringify(cap.truncated) === '{"kept":1,"of":3}',
       'a block too long stops the list there: what comes after is left out too, in order');
cap = S.answer('dehkhoda', WORD, u, 'entry', {summary: null, blocks: [blk(0, 250000)]});
assert(JSON.stringify(cap) === JSON.stringify({state: 'unreadable', source: 'dehkhoda', word: WORD, url: u, content: null}),
       'a first block over the limit: "unreadable", nothing cut: ' + JSON.stringify(cap).slice(0, 120));
assert(!JSON.stringify(S.answer('dehkhoda', WORD, u, 'entry', big)).includes('…'), 'nothing is ever cut with "…"');
// across a boundary the mark stays, and cannot be made up
const crossed = S.cleanCapture(JSON.parse(JSON.stringify(S.answer('dehkhoda', WORD, u, 'entry', big))));
assert(JSON.stringify(crossed.truncated) === '{"kept":2,"of":3}' && crossed.content.blocks.length === 2, 'rebuilt, truncated is kept');
const forged = S.cleanCapture({state: 'entry', source: 'dehkhoda', word: WORD, url: u, truncated: {kept: 9, of: 2},
                               content: {summary: null, blocks: [blk(0, 10)]}});
assert(!('truncated' in forged), 'a truncated that does not add up is dropped: ' + JSON.stringify(forged.truncated));
assert(S.cleanCapture({state: 'unreadable', source: 'dehkhoda', word: WORD, url: u, content: {blocks: [blk(0, 1)]}}).content === null,
       'unreadable carries no content');
// more entries on a page than the 100 kept: said the same way
const many = '<html><body><div class="words-container"><div class="list-view">' +
  Array.from({length: 105}, (_, i) => `<div data-key="${i}"><div class="word-wrapper"><span class="word">${WORD}</span>` +
  `<div class="definitions"><div class="short-text"><p>معنی ${i}</p></div></div></div></div>`).join('') + '</div></div></body></html>';
const rm = S.capture(parseHTML(many).document, 'dehkhoda');
cap = S.answer('dehkhoda', WORD, u, rm.state, rm.content, rm.found);
assert(rm.found === 105 && cap.content.blocks.length === 100 && JSON.stringify(cap.truncated) === '{"kept":100,"of":105}',
       'a page of 105 entries: the first 100, truncated {kept: 100, of: 105}');
for (const name of ['entry', 'several', 'long']) {
  const x = S.capture(await page(name), 'dehkhoda');
  const j = JSON.stringify({cap: S.answer('dehkhoda', WORD, u, x.state, x.content), text: x.text});
  assert(!/href|<[a-z]|\/en\/page|cookie|secret/i.test(j), name + ': no link, no markup, no cookie');
}

console.log(`parseh_link_sites: ${passed} passed`);
