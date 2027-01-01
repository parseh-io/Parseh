// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT THE DICTIONARY SHOWS FOR A WORD OF SPOKEN PERSIAN (lib/parseh.js Parseh.spoken): every case of tests/fixtures/
   fa_colloquial/panel.json, in the cloud of a book and of a video, as it is drawn; then the editors' sources, and the sheet
   over a book on another device.  Scene: scenes/dictionary-spoken.py. */
import { page } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
/* global setHover, DICT, dictSwitch, dictBtn, openChunk, sideShow, rowOf */

const O = {scene: 'dictionary-spoken', refusals: [...PLAYER.refusals, /\/mt\/[^/]+\/meta\.json$/], storage: PLAYER.storage};
const norm = s => String(s || '').replace(/[\u200c\u200d]/g, '').replace(/\s+/g, ' ').trim();

/* the row of a word in the open cloud, as drawn */
const row = (t, word) => t.see(word => {
  const n = s => String(s || '').replace(/[\u200c\u200d]/g, '').replace(/\s+/g, ' ').trim(), x = (e, s) => { const f = e && e.querySelector(s); return f ? f.textContent : null; };
  const d = [...document.querySelectorAll('#cloud .ddict .dw')].find(d => n(x(d, '.dwd') && d.querySelector('.dwd').firstChild.textContent) === n(word)); if (!d) return null;
  return {header: x(d, '.dsreadings'), cards: [...d.querySelectorAll(':scope > .dhit')].map(h => {
    const c = getComputedStyle(h), b = h.querySelector('.dspoken:not(.dsame)'), two = h.querySelector('.dspoken.dsame'), head = h.querySelector('.dhead2');
    return {head: (x(h, '.dhead2') || '').trim().split(' ')[0], closed: !!head && getComputedStyle(head).display === 'none', num: x(h, '.dsnum'), small: h.classList.contains('dsmall'), tint: h.classList.contains('dspk'), edge: c.borderInlineStartStyle, bg: c.backgroundColor,
      pill: x(h, '.dspill'), was: x(b, '.dwas'), as: x(b, '.das'), why: x(b, '.dwhy'), parts: x(b, '.dparts .dptext'), roles: b ? [...b.querySelectorAll('.dpiece .drole')].map(p => p.textContent) : [], sound: x(b, '.dsound'), said: x(b, '.dsound .dsnd'),
      two: x(two, '.das'), text: b ? b.textContent : '', senses: [...h.querySelectorAll(':scope > .dsense')].map(e => e.textContent)};
  })};
}, word);

/* what a case asks, held against the row */
function holds(t, where, c, r) {
  const s = c.shows, at = c.word + ': ', first = r && r.cards[0];
  if (s.cards === 0) return t.eq(r ? r.cards.length : 0, 0, at + 'laughter is not looked up');
  t.ok(!!first, at + 'it has a row with a card', r); if (!first) return;
  if ('cards' in s) t.eq(r.cards.length, s.cards, at + 'so many cards');
  if (s.small_in === where) {
    t.eq([r.cards.some(k => k.small), r.cards.filter(k => k.small && !(k.closed && k.pill))], [true, []], at + 'what else it can be is in small closed rows, each with its pill');
    t.eq([first.small, first.pill, first.closed, r.header], [false, null, false, null], at + 'and the entry stands as ever');
  }
  if (s.badge === null) t.eq([r.header, ...r.cards.filter(k => k.pill || k.tint || k.text || k.two)], [null], at + 'as any word: no pill, no tint, no reading');
  if (s.badge === 'spoken') { t.has(first.pill, /^spoken/, at + 'a pill says that it is spoken'); t.eq([first.tint, first.edge, first.bg !== 'rgba(0, 0, 0, 0)'], [true, 'dotted', true], at + 'tinted, its edge dotted: a guess is not taken for an entry'); }
  if (s.label_has) t.has(norm(first.pill).replace(/’/g, "'"), s.label_has, at + 'the pill says whose the reading is');
  if (s.written) t.eq(norm(first.was), norm(s.written), at + 'the word as written');
  if (s.reads_as) t.eq(norm(first.as), norm(s.reads_as), at + 'the word it is read as');
  if (s.reason_has) t.has(norm(first.why), norm(s.reason_has), at + 'why, in words');
  if (s.senses) t.eq(first.senses, c.senses, at + 'the meanings of that entry');
  if ('sound' in s) t.eq(first.said, s.sound, at + 'how it is said');
  if ('sound_label' in s) { if (s.sound_label === null) { t.ok(!!first.sound, at + 'a sound is there', first.sound); t.lacks(first.sound, 'formal', at + 'and is not called formal'); } else t.has(first.sound, s.sound_label, at + 'the formal word\'s sound says that it is'); }
  if (s.pieces_line) t.eq(norm(first.parts), norm(s.pieces_line), at + 'its pieces, as they were read');
  if (s.header_has) t.has(r.header, s.header_has, at + 'over the cards it says how many readings');
  if (s.numbered) t.eq(r.cards.map(k => k.num), r.cards.map((_k, i) => i + 1 + '.'), at + 'numbered');
  if (s.first) t.eq(norm(first.head), norm(s.first), at + 'first');
  if (s.second) t.eq(norm((r.cards[1] || {}).head), norm(s.second), at + 'second');
  if (s.second_line_has) t.has(r.cards.map(k => norm(k.two)).join('|'), norm(s.second_line_has), at + 'read two ways, one card with a second line');
  if (s.names_piece) t.has(first.roles.join('|'), s.names_piece, at + 'a piece is named, not dropped');
  if (s.line_has) t.has(norm(first.text), s.line_has, at + 'and it says that it has no formal word');
}

const book = async t => { await t.open(t.notes.reader); await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle(); };
const phrase = async (t, k) => { await t.page.mouse.move(1, 1); await t.settle(); await t.over(`.p1 [data-c="${t.notes.base + k}"]`); };
const caption = async (t, k) => {
  await t.page.mouse.move(1, 1); await t.settle();
  const at = await t.see(([k, n]) => { const l = [...document.querySelectorAll('#segs .seg')], e = l[l.length - n + k]; e.scrollIntoView({block: 'center'}); scrollBy(0, -150); return `#segs .seg[data-i="${e.dataset.i}"] .fa .w[data-j="0"]`; }, [k, t.notes.cases.length]);
  await t.settle(); const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle();
};
const looked = t => t.wrote(/lookup$/).filter(a => a.body.text && !a.body.about).map(a => a.body), HOUSE = 'spoken-by-rule';

page('spoken: in a book', O, async t => {
  await book(t);
  for (const [k, c] of t.notes.cases.entries()) {
    await phrase(t, k); holds(t, 'reader', c, await row(t, c.word));
    if (c.shows.small_in) { await t.press('#cloud .dsmall .dsline'); t.eq((await row(t, c.word)).cards.find(x => x.small).closed, false, c.word + ': the small row, pressed, opens'); }
  }
  const asks = looked(t); t.eq([asks.length >= t.notes.cases.length, asks.filter(b => 'register' in b)], [true, []], 'a book does not say that its text is speech');
  await t.see(n => { openChunk(n, document.querySelector(`.row[data-c="${n}"]`) || rowOf(n)); sideShow(true); }, t.notes.base + t.notes.cases.findIndex(c => c.id === HOUSE)); await t.settle();
  t.has((await t.texts('#chsrcbody .srow .dspoken .das')).map(norm), 'خانه', 'the editor\'s sources say what a word is read as');
});
page('spoken: in a video', O, async t => {
  await film(t); await t.open(t.notes.film); if (!await t.count('#dictmode.on')) await t.press('#dictmode');
  for (const [k, c] of t.notes.cases.entries()) { await caption(t, k); holds(t, 'player', c, await row(t, c.word)); }
  const asks = looked(t); t.eq([asks.length >= t.notes.cases.length, asks.filter(b => b.register !== 'spoken')], [true, []], 'a video says that its captions are speech');
  await caption(t, t.notes.cases.findIndex(c => c.id === HOUSE)); await t.press('#cloud .mkedit'); if (!await t.shown('#cloud .eside')) await t.press('#cloud .esrc');
  t.has((await t.texts('#cloud .eside .srow .dspoken .das')).map(norm), 'خانه', 'and so do the sources of its editor');
});
page('spoken: a book on another device', {...O, form: 'mobile'}, async t => {
  await book(t); await t.press(`.p1 [data-c="${t.notes.base + t.notes.cases.findIndex(c => c.id === HOUSE)}"]`);
  if (!await t.count('.m-dsheet .dspoken')) await t.press('.m-dsheet .mkdict');
  const b = await t.box('.m-dsheet .dspoken'); t.ok(b.w > 0 && b.left >= 0 && b.right <= await t.see(() => innerWidth) + .5, 'its sheet has the same block, inside the screen', b);
  t.ok(await t.sideways() <= 0, 'and nothing is wider than the screen', await t.sideways());
});
