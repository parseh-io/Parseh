// SPDX-License-Identifier: GPL-3.0-or-later
/* FLASHCARDS THAT HOLD BLOCKS AND RECORDINGS: headings, tables, lists, links and players on a card (static/app.js flipCard,
   openCardZoom; static/sheet.css).  What plays, and what is hushed: journey/exercises-cards.mjs.  Scenes: scenes/exercises-kinds.py. */
import { page } from '../stage.mjs';
import { toast } from '../scenes/exercises-hands.mjs';

const at = (scene, more) => ({scene: 'exercises/cards: ' + scene, open: true, ...more});
const JOLLY = '#sheet .ex-flashcard[data-card-type="jolly"]', VOCAB = '#sheet .ex-flashcard[data-card-type="vocab"]';
const side = (t, card) => t.see(s => { const c = document.querySelector(s), on = x => !c.querySelector(':scope > ' + x).hidden; return [on('.ex-card-front') ? 'front' : '', on('.ex-card-back') ? 'back' : '', c.getAttribute('aria-pressed'), c.querySelector(':scope > .ex-card-hint').textContent].filter(Boolean).join(', '); }, card);
const FRONT = 'front, false, tap to reveal', BACK = 'back, true, tap to see front';
// a link pressed opens nothing here
const noLinks = t => t.see(() => document.addEventListener('click', e => { if (e.target.closest('a')) e.preventDefault(); }, true));
const paragraph = (t, card) => t.see(s => { const b = document.querySelector(s + ' .ex-card-back'), p = getComputedStyle(b.querySelector('.ex-card-blocks > p')), td = getComputedStyle(b.querySelector('td'));
  return [+(parseFloat(p.fontSize) / parseFloat(td.fontSize)).toFixed(2), p.color === td.color, +(parseFloat(p.marginBottom) / parseFloat(p.fontSize)).toFixed(2)]; }, card);

page('a card of blocks, turned', at('the page'), async t => {
  await noLinks(t);
  const f = await t.see(s => { const c = document.querySelector(s), b = c.querySelector('.ex-card-front .ex-card-blocks'), g = getComputedStyle(b); return [g.fontWeight, Math.abs(parseFloat(g.fontSize) - parseFloat(getComputedStyle(c).fontSize)) <= 0.5, g.textAlign]; }, JOLLY);
  t.eq(f, ['400', true, 'start'], 'blocks on a card are drawn as the page\'s text is');
  t.eq(await t.see(s => getComputedStyle(document.querySelector(s + ' .ex-card-field.primary')).fontWeight, VOCAB), '700', 'and one word alone is bold');
  await t.press(JOLLY + ' .ex-card-front .la-par');
  t.eq([await side(t, JOLLY), await t.see(() => [...document.querySelectorAll('.imgpanel')].filter(p => p.style.display === 'block').length)], [BACK, 0], 'a press on what the card says turns it, and opens no panel of the page\'s');
  const p = await paragraph(t, JOLLY);
  t.eq([p[0], p[1], p[2] > 0.5, await t.see(s => getComputedStyle(document.querySelector(s + ' .ex-card-back td')).fontWeight, JOLLY)], [1, true, true, '400'], 'on the back a paragraph and a table are the page\'s text too');
  await t.press(JOLLY + ' .ex-card-back a');
  t.eq(await side(t, JOLLY), BACK, 'a link on a card is followed, and turns nothing');
  await t.press(JOLLY + ' .ex-card-back td');
  t.eq(await side(t, JOLLY), FRONT, 'a press on the table turns it back');
  t.eq(await t.count('.ex-flashcard .audio-edit, .ex-flashcard .video-edit, .ex-flashcard figure[data-idx]'), 0, 'a recording on a card has no layout of its own to set');
});
page('a card turned from the keyboard', at('the page'), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet .ex-flashcard')].map(c => [c.getAttribute('role'), c.tabIndex])), [['button', 0], ['button', 0]], 'a card is a button to the keyboard and to a screen reader');
  await t.press(VOCAB);
  await t.press(VOCAB);
  await t.key('Shift+Tab');
  await t.see(s => document.querySelector(s).focus({preventScroll: true}), JOLLY);
  await t.key('Tab');
  await t.key('Shift+Tab');
  t.eq(await t.see(s => { const c = document.activeElement, g = getComputedStyle(c); return [c === document.querySelector(s), g.outlineStyle, parseFloat(g.outlineWidth) >= 1]; }, JOLLY), [true, 'solid', true], 'a card come to with the keyboard has a ring round it');
  const y = await t.see(() => scrollY);
  await t.key('Enter');
  t.eq(await side(t, JOLLY), BACK, 'Enter turns it');
  await t.key(' ');
  t.eq([await side(t, JOLLY), await t.see(() => scrollY)], [FRONT, y], 'the space bar too, and the page stays where it is');
});
page('a card of blocks, enlarged', at('the page'), async t => {
  await noLinks(t);
  await t.press(JOLLY + ' .ex-card-front h3');
  const was = await paragraph(t, JOLLY);
  await t.press('#sheet .exercise[data-exercise="1"] .ex-card-zoom');
  const BIG = '.ex-zoom-overlay .ex-flashcard';
  t.eq(await paragraph(t, BIG), was, 'its paragraph is drawn as on the page, not as a window\'s small print');
  await t.press(BIG + ' .ex-card-back td');
  t.eq([await side(t, BIG), await side(t, JOLLY)], [FRONT, FRONT], 'a press on its table turns it, and the card on the page');
  t.ok(await t.see(s => { const c = document.querySelector(s), r = e => e.getBoundingClientRect().right, f = c.querySelector('.ex-card-front figure.audio'); return r(f.querySelector('audio')) <= r(f) + 1 && r(f) <= r(c) + 1; }, BIG), 'and its player is inside it');
});
page('the layout of a recording on the page', at('the page'), async t => {
  const F = '#sheet > figure.audio', shown = () => t.see(() => { const p = [...document.querySelectorAll('.imgpanel')].find(p => p.style.display === 'block'); if (!p) return null; p.id = 'panel'; return [p.querySelector('.panel-head span').textContent, !p.querySelector('.times-row').hidden]; });
  await t.over(F);
  await t.press(F + ' .audio-edit');
  t.eq(await shown(), ['Recording layout', true], 'its ⚙ opens the layout, with the stretch that plays');
  await t.type('#panel [data-t="start"]', '1:00.5');
  await t.key('Tab');
  t.eq([await t.see(() => document.querySelector('#panel [data-t="start"]').value), await t.see(s => document.querySelector(s + ' audio').getAttribute('src').split('/').pop(), F)], ['1:00.5', 'word.mp3#t=60.5'], 'a start in hundredths is taken as it is written, and the player begins there');
  t.has((await t.get('/studio/api/docs/' + t.notes.doc)).markdown, /!\[A recording on the page\]\(audio\/word\.mp3\)\{width=50 align=center offset=0 start=60\.5\}/, 'and the document keeps it');
  await t.type('#panel [data-t="end"]', '1:00.5.5');
  await t.key('Tab');
  t.has(await toast(t), /^Time as seconds or m:ss, to the hundredth/, 'a time that is none is refused, with how it is written');
});
for (const [where, scene, more] of [['on a phone', 'the page', {form: 'mobile'}], ['in the editor\'s preview, as narrow', 'the editor', {}]]) page('cards of blocks ' + where, at(scene, more), async t => {
  if (scene === 'the editor') await t.resize(400, 800);
  const look = () => t.see(() => { const bad = []; let n = 0; for (const c of document.querySelectorAll('#sheet .ex-flashcard')) { const cr = c.getBoundingClientRect(); if (!cr.width) continue; if (cr.right > innerWidth + 1) bad.push('a card, wider than the window');
    for (const x of c.querySelectorAll('.ex-card-front,.ex-card-back,.ex-card-field,table,ul,figure,audio,.ex-card-play')) { if (!x.getClientRects().length) continue; n++; const r = x.getBoundingClientRect(), o = (x.matches('figure audio') ? x.closest('figure').getBoundingClientRect() : cr); if (r.left < o.left - 1 || r.right > o.right + 1) bad.push([x.tagName + '.' + x.className, r.left, r.right, o.left, o.right]); } } return [bad, n > 4]; });
  t.eq(await look(), [[], true], `${where}: every side, table, list and player is inside its card`);
  t.ok(await t.sideways() <= 1, `${where}: and the page does not go sideways`, await t.sideways());
  if (scene === 'the page') { await t.press(JOLLY + ' .ex-card-hint'); t.eq((await look())[0], [], 'the back of the card too'); }
});
