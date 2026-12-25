// SPDX-License-Identifier: GPL-3.0-or-later
// THE PARSEH LINK EXTENSION'S DICTIONARY TABLE AND ITS READING (extensions/parseh-link/sites.js, a0.8.7),
// without a browser: the capture runs on stand-in pages written for this test in the structure of the
// dictionary's own pages (tests/fixtures/dehkhoda/, invented content), parsed by linkedom.
//   deno run --cached-only --allow-read tests/parseh_link_sites.mjs
// Held:
//   a) the table: one row, Dehkhoda's; the address of a word is built from the row and nothing else;
//   b) only the site's own https pages are the site; the page asked is told from any other page of it;
//   c) an entry page gives each entry's headword, sound, part of speech and senses (the long text where the
//      page hides one behind "more"), the summary, and the main content's text -- and nothing outside it;
//   d) "No results found." is the verdict "none"; a check page, or a page still loading, gives nothing;
//   e) what is handed over holds no link, no markup and no cookie.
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
for (const k of ['container', 'entry', 'none', 'fields', 'body', 'sep']) assert(k in row, `the row says ${k}`);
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
let r = S.capture(await page('entry'), 'dehkhoda');
assert(r.state === 'entry', 'one entry: "entry"');
let c = r.content;
assert(c.blocks.length === 1, 'one block');
let b = c.blocks[0];
assert(b.headword === WORD && b.pron === '[بَ لو]' && b.pos === 'اِ', 'its headword, sound and part of speech');
assert(b.dictionary === 'لغت‌نامۀ آزمون' && b.source === 'لغت‌نامه آزمون', 'which dictionary, and its source');
assert(b.senses.length === 2, 'two senses, parted at "||": ' + b.senses.length);
assert(b.senses[0].startsWith('[ بَ لو ] (اِ) میوه‌ای ساختگی'), 'sense 1 as the page writes it: ' + b.senses[0]);
assert(b.senses[1] === 'گیاهی که آن میوه را دهد. (یادداشت آزمون).', 'sense 2: ' + b.senses[1]);
assert(c.summary && c.summary.shown === 1 && c.summary.total === 1, 'the summary: 1 of 1');
assert(c.text.includes('Definition of ' + WORD) && c.text.includes('میوه‌ای ساختگی'), 'the main content\'s text');
for (const out of ['Footer', 'Courses', 'منوی دسترسی', 'Stand-in dictionary', 'Home'])
  assert(!c.text.includes(out), 'nothing outside the main content: ' + out);

r = S.capture(await page('several'), 'dehkhoda');
c = r.content;
assert(r.state === 'entry' && c.blocks.length === 3, 'three entries for one spelling: three blocks');
assert(c.blocks.map(x => x.pron).join(' ') === '[نَ وا] [نِ وا] [نُ وّا]', 'each with its own sound');
assert(c.blocks[1].senses.length === 3, 'the second\'s long text, hidden behind "more", is read whole');
assert(!c.blocks[1].senses.join(' ').includes('...'), 'not its cut short text');
assert(c.summary.shown === 3 && c.summary.total === 3, 'the summary: 3 of 3');

r = S.capture(await page('long', 'گزاردن'), 'dehkhoda');
b = r.content.blocks[0];
assert(r.state === 'entry' && b.senses.length === 13, 'a long entry: thirteen senses: ' + b.senses.length);
assert(b.senses[12].includes('باد آمد و برگ زرد بگذشت') && b.senses[12].endsWith('(کتاب آزمون ص 12).'), 'its verses and sources kept');
assert(b.senses.every(s => s === s.trim() && !/\s\s/.test(s)), 'each sense with its spaces made plain');

console.log('d) no entry, a check, a page still loading');
r = S.capture(await page('none', 'قژمپل'), 'dehkhoda');
assert(r.state === 'none' && r.content === null, '"No results found." is the verdict "none", with nothing else');
r = S.capture(await page('challenge'), 'dehkhoda');
assert(r.state === 'wait' && !('content' in r && r.content), 'a check page gives nothing: wait');
for (const html of ['<html><body></body></html>',
                    '<html><body><div class="words-container"><div class="list-view"></div></div></body></html>',
                    '<html><body><p>No results found.</p></body></html>'])
  assert(S.capture(parseHTML(html).document, 'dehkhoda').state === 'wait', 'nothing to read yet: wait');
assert(S.capture(await page('entry'), 'other').state === 'wait', 'a site not in the table: nothing read');

console.log('e) nothing but text');
for (const name of ['entry', 'several', 'long']) {
  const j = JSON.stringify(S.capture(await page(name), 'dehkhoda'));
  assert(!/href|<[a-z]|\/en\/|https?:|cookie|secret/i.test(j), name + ': no link, no markup, no cookie');
}

console.log(`parseh_link_sites: ${passed} passed`);
