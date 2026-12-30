// SPDX-License-Identifier: GPL-3.0-or-later
/* EVERY PART OF THE DICTIONARY'S PANEL CAN BE REACHED, however long the answer (lib/tex2html.py, youtube/lib/style.css, lib/mobilereader.js):
   inside the window, as tall as the room before it scrolls, its last line brought into it; and it still goes away. */
import { page } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
/* global setHover, dictSwitch, DICT, dictBtn, SRC */

const PANEL = ':is(#cloud:not([hidden]), .m-dsheet)';
const WORD = {book: t => t.see(() => `.p1 [data-c="${SRC.findIndex(s => s && s[1] === 'The old man')}"]`), video: async () => '#segs .seg[data-i="2"] .w[data-j="1"]'};
/* the panel, what of it scrolls, its last line; then that line brought in, and what a pointer there meets */
const LAST = "(() => { const c = document.querySelector('" + PANEL + "'); let l = c.querySelector('.ddict') || c; while (l.lastElementChild) { const k = [...l.children].filter(k => k.getBoundingClientRect().height > 0); if (!k.length) break; l = k.at(-1); } return l; })()";
async function measure(t) {
  const was = await t.see(s => { const c = document.querySelector(s), over = e => e.scrollHeight > e.clientHeight + 1, p = [c, ...c.querySelectorAll('*')].find(e => over(e) && /auto|scroll/.test(getComputedStyle(e).overflowY)), r = c.getBoundingClientRect(); (p || c).setAttribute('data-scrolls', '');
    return {inside: r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth, long: (p || c).scrollHeight, scrolls: !!p, side: r.top <= 12 || r.bottom >= innerHeight - 12, at: [r.top, r.bottom].map(Math.round)}; }, PANEL);
  await t.page.evaluate(LAST + ".scrollIntoView({block: 'nearest', inline: 'nearest'})"); await t.settle();
  return {...was, ...await t.page.evaluate(`(() => { const last = ${LAST}, l = last.getBoundingClientRect(), b = document.querySelector('[data-scrolls]').getBoundingClientRect(), at = document.elementFromPoint(l.left + Math.min(12, l.width / 2), l.top + Math.min(8, l.height / 2));
    return {seen: l.top >= b.top - 1 && l.bottom <= b.bottom + 1 && Math.round(l.bottom) <= innerHeight, met: !!at && last.contains(at), line: [l.top, l.bottom, b.top, b.bottom, innerHeight], last: last.textContent.trim().slice(0, 40)}; })()`)};
}
for (const kind of ['book', 'video']) for (const [form, w, h] of [['desk', 1280, 900], ['desk', 1024, 640], ['mobile', 390, 844]]) for (const where of ['end', 'start'])
  page(`reach: ${kind}, ${w} × ${h}, a word near the ${where === 'end' ? 'foot' : 'top'}`, {scene: 'dictionary-defined/a long answer', form, storage: PLAYER.storage, refusals: [...PLAYER.refusals, /mt\/synonyms\.en\.json/]}, async t => {
    await t.resize(w, h);
    if (kind === 'video') await film(t);
    await t.open(kind === 'book' ? t.notes.reader : t.notes.film);
    if (kind === 'book') { await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle(); }
    const at = await WORD[kind](t), point = async () => {
      await t.see(([s, b]) => { document.querySelector(s).scrollIntoView({block: b}); if (b === 'start') scrollBy(0, -40 - (document.querySelector('#playerwrap') || document.querySelector('header')).getBoundingClientRect().bottom); }, [at, where]); await t.settle();
      if (form === 'mobile') { await t.press(at); if (!await t.count(PANEL + ' .ddict')) await t.press(PANEL + ' .mkdict'); }
      else { await t.page.mouse.move(2, 2); await t.move(1000); const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle(); }
    };
    await point();
    const m = await measure(t);
    t.ok(m.long > 900, '(the answer is long)', m);
    t.ok(m.inside, 'the panel is inside the window', m);
    if (form === 'desk') t.ok(!m.scrolls || m.side, 'it scrolls only once it has all the room on its side', m);
    t.ok(m.seen && m.met, 'its last line can be brought into sight, and pressed', m);
    if (form !== 'desk') return;
    await t.key('Escape');
    t.eq(await t.shown('#cloud'), false, 'Escape shuts it');
    await point();
    t.eq(await t.shown('#cloud'), true, 'pointed at again, it is there');
    const side = await t.see(() => { const c = document.querySelector('#cloud').getBoundingClientRect(); return [c.left > 60 ? 20 : innerWidth - 20, innerHeight / 2]; });
    await t.page.mouse.click(...side); await t.settle(); await t.move(1000);
    t.eq(await t.shown('#cloud'), false, 'a press outside shuts it');
  });
